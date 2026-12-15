"""Núcleo do ARA 618 Ponte GitHub.

Lê um export JSON no formato da API do GitHub (issues, pull_requests e
releases), valida, classifica cada item numa coluna do quadro de oficina
(triagem → fazendo → revisão → pronto → concluído) e calcula estatísticas
do fluxo: etiquetas, autores, itens parados (stale), revisões pendentes,
cadência de releases e fila de prioridade.

Tudo local e determinístico: a data de referência vem do próprio export
(campo ``exportado_em``) ou de ``--referencia``; nunca do relógio, na demo
e nos testes. Rede só no comando ``sincronizar``, com URL e credencial
indicadas explicitamente pelo usuário.
"""
import json
import os
import statistics
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

COLUNAS = ["triagem", "fazendo", "revisao", "pronto", "concluido"]
ROTULOS_COLUNA = {
    "triagem": "Triagem", "fazendo": "Fazendo", "revisao": "Revisão",
    "pronto": "Pronto", "concluido": "Concluído",
}
LIMITE_BYTES = 5_000_000


class ErroPonte(ValueError):
    pass


# ---------------------------------------------------------------- datas
def _data(valor, campo):
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise ErroPonte(f"{campo}: data precisa ser texto ISO, veio {type(valor).__name__}")
    texto = valor.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError:
        try:
            d = date.fromisoformat(texto[:10])
            return d
        except ValueError:
            raise ErroPonte(f"{campo}: data inválida {valor!r}")
    return dt.date()


def _dias(a, b):
    return (b - a).days if a and b else None


# ---------------------------------------------------------------- parsing
def _login(valor):
    if isinstance(valor, dict):
        return str(valor.get("login") or "").strip()
    return str(valor or "").strip()


def _etiquetas(item):
    nomes = []
    for e in item.get("labels") or []:
        nome = e.get("name") if isinstance(e, dict) else e
        nome = str(nome or "").strip()
        if nome and nome not in nomes:
            nomes.append(nome)
    return nomes


def _numero(item, tipo):
    n = item.get("number")
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ErroPonte(f"{tipo}: 'number' precisa ser inteiro positivo, veio {n!r}")
    return n


def _titulo(item, tipo):
    t = str(item.get("title") or "").strip()
    if not t:
        raise ErroPonte(f"{tipo} #{item.get('number')}: título vazio")
    return t


def _estado(item, tipo):
    e = str(item.get("state") or "").strip().lower()
    if e not in ("open", "closed"):
        raise ErroPonte(f"{tipo} #{item.get('number')}: state precisa ser open/closed, veio {e!r}")
    return e


def _inteiro(item, campo, padrao=0):
    v = item.get(campo, padrao)
    if v is None:
        return padrao
    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
        raise ErroPonte(f"{campo}: precisa ser inteiro >= 0, veio {v!r}")
    return v


def _lista(bruto, *chaves):
    for chave in chaves:
        if chave in bruto:
            valor = bruto[chave]
            if not isinstance(valor, list):
                raise ErroPonte(f"'{chave}' precisa ser uma lista")
            return valor
    return []


def normalizar(bruto, referencia=None):
    """Valida o export e devolve cartões uniformes + metadados."""
    if not isinstance(bruto, dict):
        raise ErroPonte("export precisa ser um objeto JSON com issues/pull_requests/releases")
    repo = str(bruto.get("repo") or bruto.get("repository") or "repositório sem nome")
    if isinstance(bruto.get("repository"), dict):
        repo = str(bruto["repository"].get("full_name") or repo)
    ref = _data(referencia, "referencia") if referencia else _data(
        bruto.get("exportado_em") or bruto.get("exported_at"), "exportado_em")
    if ref is None:
        raise ErroPonte("informe 'exportado_em' no export ou --referencia AAAA-MM-DD "
                        "(a análise é determinística, sem depender do relógio)")

    cartoes, vistos = [], set()

    for item in _lista(bruto, "issues"):
        if not isinstance(item, dict):
            raise ErroPonte("issue precisa ser objeto")
        if item.get("pull_request"):  # API do GitHub mistura PRs em /issues
            continue
        n = _numero(item, "issue")
        if ("issue", n) in vistos:
            raise ErroPonte(f"issue #{n} duplicada no export")
        vistos.add(("issue", n))
        estado = _estado(item, "issue")
        responsaveis = [_login(a) for a in (item.get("assignees") or [])]
        responsaveis = [r for r in responsaveis if r]
        if not responsaveis and item.get("assignee"):
            responsaveis = [_login(item["assignee"])]
        criado = _data(item.get("created_at"), f"issue #{n} created_at")
        atualizado = _data(item.get("updated_at"), f"issue #{n} updated_at") or criado
        fechado = _data(item.get("closed_at"), f"issue #{n} closed_at")
        coluna = ("concluido" if estado == "closed"
                  else "fazendo" if responsaveis else "triagem")
        cartoes.append({
            "tipo": "issue", "numero": n, "titulo": _titulo(item, "issue"),
            "estado": estado, "coluna": coluna, "etiquetas": _etiquetas(item),
            "autor": _login(item.get("user") or item.get("author")) or "desconhecido",
            "responsaveis": responsaveis, "revisores": [],
            "criado_em": criado.isoformat() if criado else None,
            "atualizado_em": atualizado.isoformat() if atualizado else None,
            "fechado_em": fechado.isoformat() if fechado else None,
            "comentarios": _inteiro(item, "comments"),
            "idade_dias": _dias(criado, ref), "parado_dias": _dias(atualizado, ref),
            "duracao_dias": _dias(criado, fechado),
        })

    for item in _lista(bruto, "pull_requests", "pulls", "prs"):
        if not isinstance(item, dict):
            raise ErroPonte("pull request precisa ser objeto")
        n = _numero(item, "PR")
        if ("pr", n) in vistos:
            raise ErroPonte(f"PR #{n} duplicado no export")
        vistos.add(("pr", n))
        estado = _estado(item, "PR")
        rascunho = bool(item.get("draft"))
        mergeado = bool(item.get("merged")) or bool(item.get("merged_at"))
        revisoes = [str(r.get("state") or "").upper()
                    for r in (item.get("reviews") or []) if isinstance(r, dict)]
        revisores = [_login(r) for r in (item.get("requested_reviewers") or [])]
        revisores = [r for r in revisores if r]
        aprovado = "APPROVED" in revisoes and "CHANGES_REQUESTED" not in revisoes
        if estado == "closed":
            coluna = "concluido"
        elif rascunho:
            coluna = "fazendo"
        elif aprovado:
            coluna = "pronto"
        else:
            coluna = "revisao"
        criado = _data(item.get("created_at"), f"PR #{n} created_at")
        atualizado = _data(item.get("updated_at"), f"PR #{n} updated_at") or criado
        fechado = _data(item.get("merged_at") or item.get("closed_at"), f"PR #{n} merged_at")
        cartoes.append({
            "tipo": "pr", "numero": n, "titulo": _titulo(item, "PR"),
            "estado": estado, "coluna": coluna, "etiquetas": _etiquetas(item),
            "autor": _login(item.get("user") or item.get("author")) or "desconhecido",
            "responsaveis": [], "revisores": revisores,
            "rascunho": rascunho, "mergeado": mergeado, "aprovado": aprovado,
            "mudancas_pedidas": "CHANGES_REQUESTED" in revisoes,
            "criado_em": criado.isoformat() if criado else None,
            "atualizado_em": atualizado.isoformat() if atualizado else None,
            "fechado_em": fechado.isoformat() if fechado else None,
            "comentarios": _inteiro(item, "comments"),
            "adicoes": _inteiro(item, "additions"), "remocoes": _inteiro(item, "deletions"),
            "arquivos": _inteiro(item, "changed_files"),
            "idade_dias": _dias(criado, ref), "parado_dias": _dias(atualizado, ref),
            "duracao_dias": _dias(criado, fechado),
        })

    tags = set()
    for item in _lista(bruto, "releases"):
        if not isinstance(item, dict):
            raise ErroPonte("release precisa ser objeto")
        tag = str(item.get("tag_name") or item.get("tag") or "").strip()
        if not tag:
            raise ErroPonte("release sem tag_name")
        if tag in tags:
            raise ErroPonte(f"release {tag} duplicada no export")
        tags.add(tag)
        rascunho = bool(item.get("draft"))
        publicado = _data(item.get("published_at"), f"release {tag} published_at")
        criado = _data(item.get("created_at"), f"release {tag} created_at") or publicado
        cartoes.append({
            "tipo": "release", "numero": None, "tag": tag,
            "titulo": str(item.get("name") or tag).strip(),
            "estado": "draft" if rascunho else "published",
            "coluna": "pronto" if rascunho else "concluido",
            "etiquetas": ["prerelease"] if item.get("prerelease") else [],
            "autor": _login(item.get("author") or item.get("user")) or "desconhecido",
            "responsaveis": [], "revisores": [], "rascunho": rascunho,
            "prerelease": bool(item.get("prerelease")),
            "criado_em": criado.isoformat() if criado else None,
            "atualizado_em": (publicado or criado).isoformat() if (publicado or criado) else None,
            "fechado_em": publicado.isoformat() if publicado else None,
            "comentarios": 0, "idade_dias": _dias(criado, ref),
            "parado_dias": _dias(publicado or criado, ref), "duracao_dias": None,
        })

    ordem = {c: i for i, c in enumerate(COLUNAS)}
    cartoes.sort(key=lambda c: (ordem[c["coluna"]], -(c["parado_dias"] or 0),
                                c["tipo"], c["numero"] or 0, c.get("tag") or ""))
    return {"repo": repo, "referencia": ref.isoformat(), "cartoes": cartoes}


def carregar_texto(texto, referencia=None):
    try:
        bruto = json.loads(texto)
    except json.JSONDecodeError as e:
        raise ErroPonte(f"JSON inválido: {e.msg} (linha {e.lineno}, coluna {e.colno})")
    return normalizar(bruto, referencia)


def carregar_arquivo(caminho, referencia=None):
    caminho = Path(caminho)
    if caminho.stat().st_size > LIMITE_BYTES:
        raise ErroPonte(f"arquivo maior que {LIMITE_BYTES // 1_000_000} MB")
    return carregar_texto(caminho.read_text(encoding="utf-8"), referencia)


# ---------------------------------------------------------------- análise
def _aberto(c):
    return c["estado"] == "open"


def prioridade(c):
    """Pontuação transparente da fila (só itens abertos)."""
    if not _aberto(c):
        return 0
    pontos, motivos = 0, []
    etiquetas = {e.lower() for e in c["etiquetas"]}
    if etiquetas & {"prioridade-alta", "critico", "crítico", "p0", "p1", "urgente"}:
        pontos += 40; motivos.append("etiqueta de prioridade (+40)")
    if "bug" in etiquetas:
        pontos += 30; motivos.append("bug (+30)")
    if c.get("mudancas_pedidas"):
        pontos += 15; motivos.append("mudanças pedidas na revisão (+15)")
    if c["tipo"] == "issue" and not c["responsaveis"]:
        pontos += 10; motivos.append("sem responsável (+10)")
    parado = min(c["parado_dias"] or 0, 30)
    if parado:
        pontos += parado; motivos.append(f"parado há {c['parado_dias']}d (+{parado})")
    conversa = min(c["comentarios"] * 2, 20)
    if conversa:
        pontos += conversa; motivos.append(f"{c['comentarios']} comentários (+{conversa})")
    return pontos, motivos


def analisar(dados, dias_parado=30):
    cartoes = dados["cartoes"]
    issues = [c for c in cartoes if c["tipo"] == "issue"]
    prs = [c for c in cartoes if c["tipo"] == "pr"]
    releases = [c for c in cartoes if c["tipo"] == "release"]
    abertos = [c for c in cartoes if _aberto(c)]

    por_coluna = {col: sum(1 for c in cartoes if c["coluna"] == col) for col in COLUNAS}
    etiquetas = Counter(e for c in abertos for e in c["etiquetas"])
    autores = Counter(c["autor"] for c in abertos)
    carga = Counter(r for c in abertos if c["tipo"] == "issue" for r in c["responsaveis"])

    parados = sorted(
        (c for c in abertos if (c["parado_dias"] or 0) > dias_parado),
        key=lambda c: -(c["parado_dias"] or 0))
    aguardando = [c for c in prs if _aberto(c) and not c["rascunho"] and not c["aprovado"]]
    revisoes_pendentes = sum(len(c["revisores"]) for c in aguardando)

    publicadas = sorted((c for c in releases if c["estado"] == "published"),
                        key=lambda c: c["fechado_em"] or "")
    intervalos = []
    for a, b in zip(publicadas, publicadas[1:]):
        intervalos.append((date.fromisoformat(b["fechado_em"])
                           - date.fromisoformat(a["fechado_em"])).days)
    ultima = publicadas[-1] if publicadas else None
    ref = date.fromisoformat(dados["referencia"])

    fila = []
    for c in abertos:
        pontos, motivos = prioridade(c)
        fila.append({"tipo": c["tipo"], "numero": c["numero"], "titulo": c["titulo"],
                     "coluna": c["coluna"], "pontos": pontos, "motivos": motivos})
    fila.sort(key=lambda f: (-f["pontos"], f["numero"] or 0))

    def media(valores):
        return round(statistics.mean(valores), 1) if valores else None

    fechadas = [c["duracao_dias"] for c in issues
                if c["estado"] == "closed" and c["duracao_dias"] is not None]
    mergeados = [c["duracao_dias"] for c in prs
                 if c["mergeado"] and c["duracao_dias"] is not None]
    concluidos_30d = sum(
        1 for c in cartoes if c["coluna"] == "concluido" and c["fechado_em"]
        and 0 <= (ref - date.fromisoformat(c["fechado_em"])).days <= 30)

    return {
        "repo": dados["repo"], "referencia": dados["referencia"],
        "totais": {
            "cartoes": len(cartoes), "issues": len(issues), "prs": len(prs),
            "releases": len(releases),
            "issues_abertas": sum(1 for c in issues if _aberto(c)),
            "issues_fechadas": sum(1 for c in issues if not _aberto(c)),
            "prs_abertos": sum(1 for c in prs if _aberto(c)),
            "prs_mergeados": sum(1 for c in prs if c["mergeado"]),
            "prs_fechados_sem_merge": sum(
                1 for c in prs if not _aberto(c) and not c["mergeado"]),
            "releases_publicadas": len(publicadas),
            "releases_rascunho": sum(1 for c in releases if c["rascunho"]),
        },
        "por_coluna": por_coluna,
        "etiquetas_abertas": dict(etiquetas.most_common()),
        "autores_abertos": dict(autores.most_common()),
        "carga_responsaveis": dict(carga.most_common()),
        "parados": {
            "limite_dias": dias_parado, "total": len(parados),
            "itens": [{"tipo": c["tipo"], "numero": c["numero"], "titulo": c["titulo"],
                       "coluna": c["coluna"], "parado_dias": c["parado_dias"]}
                      for c in parados],
        },
        "revisoes": {
            "prs_aguardando": len(aguardando),
            "revisoes_pendentes": revisoes_pendentes,
            "prs_aprovados": sum(1 for c in prs if _aberto(c) and c["aprovado"]),
            "prs_rascunho": sum(1 for c in prs if _aberto(c) and c["rascunho"]),
        },
        "releases": {
            "ultima_tag": ultima["tag"] if ultima else None,
            "ultima_em": ultima["fechado_em"] if ultima else None,
            "dias_desde_ultima": _dias(date.fromisoformat(ultima["fechado_em"]), ref)
            if ultima else None,
            "intervalos_dias": intervalos,
            "cadencia_media_dias": media(intervalos),
            "cadencia_mediana_dias": statistics.median(intervalos) if intervalos else None,
        },
        "tempos": {
            "media_fechamento_issue_dias": media(fechadas),
            "media_merge_pr_dias": media(mergeados),
            "concluidos_ultimos_30d": concluidos_30d,
        },
        "fila_prioridade": fila,
        "cartoes": cartoes,
    }


def fluxo(dados, coluna=None, etiqueta=None, tipo=None, busca=None):
    resultado = []
    for c in dados["cartoes"]:
        if coluna and c["coluna"] != coluna:
            continue
        if tipo and c["tipo"] != tipo:
            continue
        if etiqueta and etiqueta.lower() not in {e.lower() for e in c["etiquetas"]}:
            continue
        if busca and busca.lower() not in c["titulo"].lower():
            continue
        resultado.append(c)
    return resultado


# ---------------------------------------------------------------- demo
def caminho_exemplo():
    return Path(__file__).resolve().parents[2] / "exemplo" / "export-exemplo.json"


def demo():
    dados = carregar_arquivo(caminho_exemplo())
    resultado = analisar(dados)
    resultado["simulacao_local"] = (
        "demo 100% offline com export de exemplo local "
        "(exemplo/export-exemplo.json) — nenhuma conexão com o GitHub")
    return resultado


# ---------------------------------------------------------------- segredos / sync
def mascarar(segredo):
    segredo = str(segredo or "")
    if len(segredo) <= 4:
        return "••••"
    return "••••" + segredo[-4:]


def sincronizar(url, token_env, saida):
    """Único caminho com rede: URL e credencial indicadas pelo usuário.

    Baixa um export JSON da URL dada (ex.: um endpoint seu que devolve o
    formato issues/pull_requests/releases) e grava localmente. O token é
    lido da variável de ambiente nomeada e só aparece mascarado.
    """
    if not (url.startswith("https://") or url.startswith("http://127.0.0.1")
            or url.startswith("http://localhost")):
        raise ErroPonte("URL precisa ser https:// (http só para 127.0.0.1/localhost)")
    token = os.environ.get(token_env, "") if token_env else ""
    if token_env and not token:
        raise ErroPonte(f"variável de ambiente {token_env} vazia ou inexistente")
    pedido = urllib.request.Request(url, headers={"Accept": "application/json",
                                                  "User-Agent": "ara618-ponte-github"})
    if token:
        pedido.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(pedido, timeout=30) as resposta:  # noqa: S310
        corpo = resposta.read(LIMITE_BYTES + 1)
    if len(corpo) > LIMITE_BYTES:
        raise ErroPonte("resposta maior que o limite de 5 MB")
    texto = corpo.decode("utf-8")
    dados = carregar_texto(texto)  # valida antes de gravar
    Path(saida).write_text(texto, encoding="utf-8")
    return {"url": url, "saida": str(saida),
            "token": mascarar(token) if token else "(sem token)",
            "repo": dados["repo"], "cartoes": len(dados["cartoes"])}


# ---------------------------------------------------------------- gráfico
def grafico_svg(resultado=None):
    r = resultado or demo()
    colunas = [(ROTULOS_COLUNA[c], r["por_coluna"][c]) for c in COLUNAS]
    cores = ["#c96f2e", "#2e7d5b", "#7a4fa3", "#b8860b", "#4a5568"]
    maior = max([v for _, v in colunas] + [1])
    largura, altura = 820, 460
    base, topo, x0, passo, larg_barra = 380, 110, 90, 140, 86
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" '
        f'viewBox="0 0 {largura} {altura}">',
        '<rect width="820" height="460" fill="#8a5a33"/>',
        '<defs><pattern id="furos" width="28" height="28" patternUnits="userSpaceOnUse">'
        '<circle cx="14" cy="14" r="3.2" fill="#5d3a1e"/></pattern></defs>',
        '<rect width="820" height="460" fill="url(#furos)"/>',
        '<rect x="30" y="24" width="760" height="412" rx="10" fill="#f7ead2" opacity="0.96"/>',
        '<text x="410" y="62" text-anchor="middle" font-family="monospace" '
        'font-size="24" font-weight="bold" fill="#3b2412">'
        'ARA 618 · Ponte GitHub — cartões por coluna</text>',
        f'<text x="410" y="88" text-anchor="middle" font-family="monospace" '
        f'font-size="14" fill="#6b4a2a">{escape(r["repo"])} · referência '
        f'{escape(r["referencia"])} · {r["totais"]["cartoes"]} cartões</text>',
    ]
    for i, ((rotulo, valor), cor) in enumerate(zip(colunas, cores)):
        x = x0 + i * passo
        h = round((base - topo) * valor / maior)
        partes.append(f'<rect x="{x}" y="{base - h}" width="{larg_barra}" height="{h}" '
                      f'rx="4" fill="{cor}"/>')
        partes.append(f'<circle cx="{x + larg_barra // 2}" cy="{base - h - 14}" r="6" '
                      f'fill="#c0392b"/>')
        partes.append(f'<text x="{x + larg_barra // 2}" y="{base - h - 30}" '
                      f'text-anchor="middle" font-family="monospace" font-size="22" '
                      f'font-weight="bold" fill="#3b2412">{valor}</text>')
        partes.append(f'<text x="{x + larg_barra // 2}" y="{base + 26}" text-anchor="middle" '
                      f'font-family="monospace" font-size="15" fill="#3b2412">{rotulo}</text>')
    partes.append(f'<line x1="60" y1="{base}" x2="760" y2="{base}" stroke="#8a5a33" '
                  'stroke-width="3"/>')
    partes.append(
        f'<text x="410" y="428" text-anchor="middle" font-family="monospace" font-size="13" '
        f'fill="#6b4a2a">parados &gt;{r["parados"]["limite_dias"]}d: {r["parados"]["total"]} · '
        f'revisões pendentes: {r["revisoes"]["revisoes_pendentes"]} · '
        f'cadência de releases: {r["releases"]["cadencia_media_dias"]} dias</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
