# ARA 618 — Ponte GitHub

![Demonstração da Ponte GitHub](assets/demo.gif)

<img src="assets/logo.svg" width="96" align="left" alt="Logo do ARA 618">

**Issues, PRs e releases pendurados no quadro da oficina.**

A Ponte GitHub lê um export JSON no formato da API do GitHub (issues,
pull requests e releases), valida o arquivo e pendura cada item como um
cartão no **quadro de oficina**: colunas de fluxo (triagem → fazendo →
revisão → pronto → concluído), pinos coloridos por tipo, etiquetas,
responsáveis e revisores. Além do quadro, ela calcula o que interessa no
dia a dia: itens parados, revisões pendentes, carga por responsável,
cadência de releases e uma fila de prioridade pontuada e explicada.

> **Local e privado, sem fingir conexão viva.** Demo, testes e análise
> rodam 100% offline, sobre arquivos locais — a demo é uma simulação com
> o export de exemplo em `exemplo/export-exemplo.json`. O único comando
> com rede é `sincronizar`, e só para a URL que **você** indicar, com o
> token lido de uma variável de ambiente e exibido sempre mascarado
> (`••••1234`). Nada é enviado para nuvem alguma.

![Quadro de oficina da Ponte GitHub](assets/print.png)

## Como cada cartão ganha sua coluna

| Coluna | Regra |
|---|---|
| **Triagem** | issue aberta sem responsável |
| **Fazendo** | issue aberta com responsável · PR em rascunho |
| **Revisão** | PR aberto aguardando revisão (ou com mudanças pedidas) |
| **Pronto** | PR aberto aprovado · release em rascunho |
| **Concluído** | issue fechada · PR mergeado/fechado · release publicada |

## Exemplos reais (demo offline, valores conferidos)

A demo usa `exemplo/export-exemplo.json` (repositório fictício
`exemplo/oficina-demo`, referência 2026-12-15):

```
$ ./bin/ara618 demo
Repositório: exemplo/oficina-demo  (referência 2026-12-15)
Cartões: 26 = 12 issues (9 abertas) + 8 PRs (5 abertos, 2 mergeados) + 6 releases (5 publicadas)
Colunas: Triagem 4 · Fazendo 6 · Revisão 3 · Pronto 2 · Concluído 11
Parados >30d: 4 · PRs aguardando revisão: 3 (4 revisões pendentes) · aprovados: 1
Última release: v1.4.0-rc.1 em 2026-12-10 (há 5d) · cadência média 25d
Etiquetas abertas: bug 5, enhancement 3, docs 2, a11y 2, prioridade-alta 2, performance 1, question 1, maintenance 1
```

- **Parados há mais de 30 dias (4):** issue #112 há **76d**, issue #104
  há **56d**, issue #103 há **44d** e PR #203 há **40d**.
- **Topo da fila de prioridade:** issue #104 “Crash ao importar CSV
  grande” com **90 pts** (bug +30, sem responsável +10, parado +30,
  12 comentários +20), seguida das issues #110 (88 pts) e #101 (87 pts).
- **Releases:** intervalos de **30, 21, 30 e 19 dias** entre as 5
  publicadas — cadência média de **25 dias** (mediana 25,5); a v1.4.0
  ainda está em rascunho, pendurada na coluna Pronto.
- **Tempos:** fechamento médio de issue **18,3 dias**, merge médio de PR
  **7 dias**, **6 conclusões** nos últimos 30 dias.
- **Carga:** marina responde por 2 issues abertas; bruno é o autor com
  mais itens abertos (4).

![Gráfico de cartões por coluna](assets/grafico.svg)

## Como rodar

Só Python 3.10+ da biblioteca padrão — nenhuma dependência.

```bash
./bin/ara618 demo                                   # demonstração offline
./bin/ara618 analisar exemplo/export-exemplo.json   # estatísticas completas
./bin/ara618 analisar meu-export.json --json        # idem, em JSON
./bin/ara618 fluxo meu-export.json --coluna revisao # só os cartões em revisão
./bin/ara618 fluxo meu-export.json --etiqueta bug   # filtro por etiqueta
./bin/ara618 parados meu-export.json --dias 14      # parados há mais de 14 dias
./bin/ara618 prioridades meu-export.json            # fila pontuada e explicada
./bin/ara618 releases meu-export.json               # cadência de releases
./bin/ara618 grafico                                # gera assets/grafico.svg
./bin/ara618 serve                                  # quadro em 127.0.0.1:6180
./bin/ara618 --help                                 # ajuda completa
```

A data de corte da análise vem do campo `exportado_em` do arquivo (ou de
`--referencia AAAA-MM-DD`) — nunca do relógio — para o resultado ser
determinístico e reproduzível.

### Sincronizar de verdade (opcional, só quando você manda)

```bash
export GITHUB_TOKEN=...   # seu token, na sua máquina
./bin/ara618 sincronizar --url https://seu-endpoint/export.json \
    --token-env GITHUB_TOKEN --saida meu-export.json
./bin/ara618 analisar meu-export.json
```

O `sincronizar` baixa um export JSON (formato `issues` /
`pull_requests` / `releases`) da URL indicada — https obrigatório (http
só para localhost) — valida antes de gravar e mostra o token apenas
mascarado. Demo, testes e CI nunca acessam a rede.

### Formato do export

```json
{
  "repo": "dono/repositorio",
  "exportado_em": "2026-12-15T12:00:00Z",
  "issues": [{"number": 101, "title": "...", "state": "open",
              "labels": [{"name": "bug"}], "user": {"login": "ana"},
              "assignees": [{"login": "marina"}],
              "created_at": "...", "updated_at": "...", "comments": 8}],
  "pull_requests": [{"number": 201, "title": "...", "state": "open",
                     "draft": false, "merged": false,
                     "requested_reviewers": [{"login": "ana"}],
                     "reviews": [{"state": "APPROVED"}],
                     "additions": 84, "deletions": 21, "changed_files": 6}],
  "releases": [{"tag_name": "v1.4.0", "name": "...", "draft": true,
                "prerelease": false, "published_at": null}]
}
```

Etiquetas e autores também são aceitos como texto simples, `pulls`/`prs`
valem como alias de `pull_requests`, e PRs misturados na lista de issues
(jeito da API do GitHub) são ignorados ali. Arquivos inválidos geram erro
claro: número duplicado, `state` fora de open/closed, data quebrada etc.

## Interface web

`./bin/ara618 serve` sobe o quadro de oficina em
**http://127.0.0.1:6180** (só localhost): pegboard com trilhos por
coluna, cartões pendurados por pinos (vermelho = issue, roxo = PR,
dourado = release), etiquetas coloridas, chapas de contadores, filtro
por tipo/etiqueta/busca chamando a API local e prancheta com detalhes do
cartão clicado e o topo da fila de prioridade.

## API JSON local

| Rota | O que devolve |
|---|---|
| `GET /api/health` | `{"ok": true, "agente": "ARA 618 Ponte GitHub", "porta": 6180}` |
| `GET /api/demo` | análise completa do export de exemplo (simulação local) |
| `GET /api/fluxo?coluna=&etiqueta=&tipo=&busca=` | cartões filtrados do quadro |
| `GET /api/parados?dias=30` | itens parados além do limite |
| `POST /api/analisar` | analisa um export enviado no corpo (`{"export": {...}}`) |

## Testes

```bash
make test    # 22 testes unittest: núcleo, CLI/demo e servidor — 100% offline
make demo
make grafico # regenera assets/grafico.svg (byte a byte determinístico)
make check   # testes + demo + gráfico + diff
```

## Privacidade

Tudo roda na sua máquina: sem nuvem, sem CDN, sem telemetria, só a
biblioteca padrão do Python. Segredos nunca são gravados em arquivo,
exemplo ou log — só aparecem mascarados (`••••1234`). O servidor escuta
apenas em `127.0.0.1:6180`.

## Licença

MIT — Copyright (c) 2026 allyxzs. Veja [LICENSE](LICENSE).
