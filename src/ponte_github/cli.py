import argparse
import json
import sys
from pathlib import Path

from . import __version__, core
from .server import servir

AJUDA = """ARA 618 Ponte GitHub — issues, PRs e releases pendurados no quadro da oficina.

Uso: ara618 <comando> [opções]

Comandos:
  demo                          demonstração offline (export de exemplo local)
  analisar ARQUIVO [--json]     estatísticas completas de um export JSON
  fluxo ARQUIVO [--coluna C] [--etiqueta E] [--tipo issue|pr|release]
                lista os cartões do quadro (triagem/fazendo/revisao/pronto/concluido)
  parados ARQUIVO [--dias N]    itens abertos sem atualização há mais de N dias (30)
  prioridades ARQUIVO           fila de prioridade pontuada e explicada
  releases ARQUIVO              cadência e última release
  sincronizar --url URL --token-env VAR [--saida ARQUIVO]
                                ÚNICO comando com rede: baixa um export JSON da
                                URL que VOCÊ indicar, com o token lido da variável
                                de ambiente VAR (exibido só mascarado, ••••1234)
  grafico [ARQUIVO]             gera assets/grafico.svg (ou o caminho dado)
  serve [--porta N]             quadro web em 127.0.0.1:6180
  --version / --help            versão / esta ajuda

Opção comum: --referencia AAAA-MM-DD (data de corte; padrão: exportado_em do arquivo).
Tudo roda na sua máquina; demo e testes são 100% offline.
"""


def _resumo(r):
    t = r["totais"]
    linhas = [
        f"Repositório: {r['repo']}  (referência {r['referencia']})",
        f"Cartões: {t['cartoes']} = {t['issues']} issues ({t['issues_abertas']} abertas) + "
        f"{t['prs']} PRs ({t['prs_abertos']} abertos, {t['prs_mergeados']} mergeados) + "
        f"{t['releases']} releases ({t['releases_publicadas']} publicadas)",
        "Colunas: " + " · ".join(f"{core.ROTULOS_COLUNA[c]} {r['por_coluna'][c]}"
                                  for c in core.COLUNAS),
        f"Parados >{r['parados']['limite_dias']}d: {r['parados']['total']} · "
        f"PRs aguardando revisão: {r['revisoes']['prs_aguardando']} "
        f"({r['revisoes']['revisoes_pendentes']} revisões pendentes) · "
        f"aprovados: {r['revisoes']['prs_aprovados']}",
        f"Última release: {r['releases']['ultima_tag']} em {r['releases']['ultima_em']} "
        f"(há {r['releases']['dias_desde_ultima']}d) · cadência média "
        f"{r['releases']['cadencia_media_dias']}d",
        "Etiquetas abertas: " + ", ".join(f"{k} {v}" for k, v in r["etiquetas_abertas"].items()),
        "Topo da fila de prioridade:",
    ]
    for f in r["fila_prioridade"][:5]:
        linhas.append(f"  {f['pontos']:>3} pts  {f['tipo']} #{f['numero']}  {f['titulo']}")
    return "\n".join(linhas)


def _cartao_linha(c):
    num = c["tag"] if c["tipo"] == "release" else f"#{c['numero']}"
    tags = " ".join(f"[{e}]" for e in c["etiquetas"])
    return (f"{core.ROTULOS_COLUNA[c['coluna']]:<10} {c['tipo']:<7} {num:<10} "
            f"{c['titulo']}  @{c['autor']} {tags}").rstrip()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("help", "-h", "--help"):
        print(AJUDA)
        return 0
    if argv[0] in ("version", "-V", "--version"):
        print(f"ara618 {__version__}")
        return 0
    comando, resto = argv[0], argv[1:]
    p = argparse.ArgumentParser(prog=f"ara618 {comando}")
    p.add_argument("--referencia", default=None)
    try:
        if comando == "demo":
            p.parse_args(resto)
            r = core.demo()
            print(_resumo(r))
            print(f"\n({r['simulacao_local']})")
        elif comando in ("analisar", "fluxo", "parados", "prioridades", "releases"):
            p.add_argument("arquivo")
            if comando == "analisar":
                p.add_argument("--json", action="store_true")
            if comando == "fluxo":
                p.add_argument("--coluna", choices=core.COLUNAS)
                p.add_argument("--etiqueta")
                p.add_argument("--tipo", choices=["issue", "pr", "release"])
                p.add_argument("--busca")
            if comando == "parados":
                p.add_argument("--dias", type=int, default=30)
            a = p.parse_args(resto)
            dados = core.carregar_arquivo(a.arquivo, a.referencia)
            if comando == "analisar":
                r = core.analisar(dados)
                print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else _resumo(r))
            elif comando == "fluxo":
                cartoes = core.fluxo(dados, a.coluna, a.etiqueta, a.tipo, a.busca)
                for c in cartoes:
                    print(_cartao_linha(c))
                print(f"\n{len(cartoes)} cartão(ões) no quadro.")
            elif comando == "parados":
                r = core.analisar(dados, dias_parado=a.dias)["parados"]
                for i in r["itens"]:
                    print(f"{i['parado_dias']:>3}d parado  {i['tipo']} #{i['numero']}  "
                          f"{i['titulo']}  ({core.ROTULOS_COLUNA[i['coluna']]})")
                print(f"\n{r['total']} item(ns) parado(s) há mais de {a.dias} dias.")
            elif comando == "prioridades":
                for f in core.analisar(dados)["fila_prioridade"]:
                    print(f"{f['pontos']:>3} pts  {f['tipo']} #{f['numero']}  {f['titulo']}")
                    print(f"         {'; '.join(f['motivos']) or 'sem sinais de urgência'}")
            else:  # releases
                r = core.analisar(dados)["releases"]
                print(f"Última release: {r['ultima_tag']} em {r['ultima_em']} "
                      f"(há {r['dias_desde_ultima']} dias)")
                print(f"Intervalos entre releases (dias): {r['intervalos_dias']}")
                print(f"Cadência média: {r['cadencia_media_dias']}d · "
                      f"mediana: {r['cadencia_mediana_dias']}d")
        elif comando == "sincronizar":
            p.add_argument("--url", required=True)
            p.add_argument("--token-env", default=None)
            p.add_argument("--saida", default="export-github.json")
            a = p.parse_args(resto)
            r = core.sincronizar(a.url, a.token_env, a.saida)
            print(f"Export baixado de {r['url']} (token {r['token']})")
            print(f"Gravado em {r['saida']}: {r['repo']}, {r['cartoes']} cartões.")
        elif comando == "grafico":
            p.add_argument("arquivo", nargs="?", default="assets/grafico.svg")
            a = p.parse_args(resto)
            Path(a.arquivo).parent.mkdir(parents=True, exist_ok=True)
            Path(a.arquivo).write_text(core.grafico_svg(), encoding="utf-8")
            print(f"Gráfico gerado em {a.arquivo}")
        elif comando == "serve":
            p.add_argument("--porta", type=int, default=6180)
            a = p.parse_args(resto)
            servir(a.porta)
        else:
            print(f"Comando desconhecido: {comando}\n\n{AJUDA}", file=sys.stderr)
            return 2
    except (core.ErroPonte, OSError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
