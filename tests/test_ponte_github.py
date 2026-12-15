import io
import json
import os
import sys
import threading
import unittest
import urllib.request
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ponte_github import core  # noqa: E402
from ponte_github.cli import main  # noqa: E402
from ponte_github.server import fazer_handler  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
EXEMPLO = RAIZ / "exemplo" / "export-exemplo.json"


class TestNucleo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = core.carregar_arquivo(EXEMPLO)
        cls.r = core.analisar(cls.dados)

    def test_totais(self):
        t = self.r["totais"]
        self.assertEqual((t["cartoes"], t["issues"], t["prs"], t["releases"]),
                         (26, 12, 8, 6))
        self.assertEqual((t["issues_abertas"], t["prs_abertos"], t["prs_mergeados"]),
                         (9, 5, 2))
        self.assertEqual(t["prs_fechados_sem_merge"], 1)

    def test_colunas(self):
        self.assertEqual(self.r["por_coluna"], {"triagem": 4, "fazendo": 6,
                                                "revisao": 3, "pronto": 2,
                                                "concluido": 11})

    def test_classificacao(self):
        por_numero = {(c["tipo"], c["numero"]): c["coluna"]
                      for c in self.dados["cartoes"]}
        self.assertEqual(por_numero[("issue", 102)], "triagem")   # sem responsável
        self.assertEqual(por_numero[("issue", 101)], "fazendo")   # com responsável
        self.assertEqual(por_numero[("pr", 202)], "fazendo")      # rascunho
        self.assertEqual(por_numero[("pr", 201)], "revisao")
        self.assertEqual(por_numero[("pr", 204)], "pronto")       # aprovado
        self.assertEqual(por_numero[("pr", 205)], "concluido")    # mergeado
        release_draft = [c for c in self.dados["cartoes"]
                         if c.get("tag") == "v1.4.0"][0]
        self.assertEqual(release_draft["coluna"], "pronto")

    def test_etiquetas_e_autores(self):
        self.assertEqual(self.r["etiquetas_abertas"]["bug"], 5)
        self.assertEqual(self.r["etiquetas_abertas"]["prioridade-alta"], 2)
        self.assertEqual(self.r["autores_abertos"]["bruno"], 4)
        self.assertEqual(self.r["carga_responsaveis"]["marina"], 2)

    def test_parados(self):
        itens = self.r["parados"]["itens"]
        self.assertEqual(self.r["parados"]["total"], 4)
        self.assertEqual([(i["numero"], i["parado_dias"]) for i in itens],
                         [(112, 76), (104, 56), (103, 44), (203, 40)])

    def test_revisoes(self):
        self.assertEqual(self.r["revisoes"], {"prs_aguardando": 3,
                                              "revisoes_pendentes": 4,
                                              "prs_aprovados": 1,
                                              "prs_rascunho": 1})

    def test_cadencia_releases(self):
        rel = self.r["releases"]
        self.assertEqual(rel["ultima_tag"], "v1.4.0-rc.1")
        self.assertEqual(rel["dias_desde_ultima"], 5)
        self.assertEqual(rel["intervalos_dias"], [30, 21, 30, 19])
        self.assertEqual(rel["cadencia_media_dias"], 25.0)
        self.assertEqual(rel["cadencia_mediana_dias"], 25.5)

    def test_prioridade(self):
        fila = self.r["fila_prioridade"]
        self.assertEqual([(f["numero"], f["pontos"]) for f in fila[:3]],
                         [(104, 90), (110, 88), (101, 87)])
        self.assertTrue(all(f["motivos"] for f in fila[:5]))

    def test_tempos(self):
        # issues fechadas: 20d, 5d, 30d -> média 18.3; merges: 3d, 11d -> 7.0
        self.assertEqual(self.r["tempos"]["media_fechamento_issue_dias"], 18.3)
        self.assertEqual(self.r["tempos"]["media_merge_pr_dias"], 7.0)

    def test_fluxo_filtros(self):
        self.assertEqual(len(core.fluxo(self.dados, coluna="triagem")), 4)
        self.assertEqual(len(core.fluxo(self.dados, etiqueta="BUG")), 7)
        self.assertEqual(len(core.fluxo(self.dados, tipo="release")), 6)
        self.assertEqual(len(core.fluxo(self.dados, busca="safari")), 2)

    def test_demo_deterministica_e_offline(self):
        a, b = core.demo(), core.demo()
        self.assertEqual(a, b)
        self.assertIn("offline", a["simulacao_local"])
        self.assertEqual(a["referencia"], "2026-12-15")

    def test_grafico_deterministico(self):
        svg = core.grafico_svg()
        self.assertEqual(svg, core.grafico_svg())
        self.assertIn("26 cartões", svg)
        self.assertTrue(svg.startswith("<svg"))

    def test_validacao(self):
        with self.assertRaises(core.ErroPonte):
            core.carregar_texto("{quebrado")
        with self.assertRaises(core.ErroPonte):  # sem referência
            core.normalizar({"issues": []})
        with self.assertRaises(core.ErroPonte):  # número inválido
            core.normalizar({"exportado_em": "2026-12-15", "issues": [
                {"number": 0, "title": "x", "state": "open"}]})
        with self.assertRaises(core.ErroPonte):  # duplicada
            item = {"number": 1, "title": "x", "state": "open",
                    "created_at": "2026-12-01", "updated_at": "2026-12-02"}
            core.normalizar({"exportado_em": "2026-12-15", "issues": [item, item]})
        with self.assertRaises(core.ErroPonte):  # state inválido
            core.normalizar({"exportado_em": "2026-12-15", "issues": [
                {"number": 1, "title": "x", "state": "talvez"}]})

    def test_formatos_alternativos(self):
        # labels como texto, autor como texto, PR misturado em /issues é ignorado
        dados = core.normalizar({
            "exportado_em": "2026-12-15",
            "issues": [
                {"number": 1, "title": "A", "state": "open", "labels": ["bug"],
                 "user": "ana", "created_at": "2026-12-01", "updated_at": "2026-12-14"},
                {"number": 2, "title": "PR disfarçado", "state": "open",
                 "pull_request": {"url": "x"}}],
            "pulls": [{"number": 2, "title": "B", "state": "open",
                       "created_at": "2026-12-10", "updated_at": "2026-12-14"}]})
        self.assertEqual(len(dados["cartoes"]), 2)
        self.assertEqual(dados["cartoes"][0]["etiquetas"], ["bug"])

    def test_mascara_e_sync_sem_rede(self):
        self.assertEqual(core.mascarar("ghp_segredo1234"), "••••1234")
        self.assertEqual(core.mascarar("abc"), "••••")
        with self.assertRaises(core.ErroPonte):  # http externo recusado, sem rede
            core.sincronizar("http://exemplo.org/export.json", None, "/tmp/x.json")
        os.environ.pop("ARA618_TOKEN_TESTE", None)
        with self.assertRaises(core.ErroPonte):  # env vazia, sem rede
            core.sincronizar("https://exemplo.org/export.json",
                             "ARA618_TOKEN_TESTE", "/tmp/x.json")


class TestCLI(unittest.TestCase):
    def rodar(self, *args):
        saida = io.StringIO()
        with redirect_stdout(saida):
            codigo = main(list(args))
        return codigo, saida.getvalue()

    def test_demo(self):
        codigo, saida = self.rodar("demo")
        self.assertEqual(codigo, 0)
        self.assertIn("Cartões: 26", saida)
        self.assertIn("Triagem 4", saida)

    def test_analisar_e_fluxo(self):
        codigo, saida = self.rodar("analisar", str(EXEMPLO))
        self.assertEqual(codigo, 0)
        self.assertIn("cadência média 25", saida)
        codigo, saida = self.rodar("fluxo", str(EXEMPLO), "--coluna", "revisao")
        self.assertIn("3 cartão(ões)", saida)
        self.assertIn("#203", saida)

    def test_parados_prioridades_releases(self):
        _, saida = self.rodar("parados", str(EXEMPLO))
        self.assertIn("76d parado", saida)
        _, saida = self.rodar("prioridades", str(EXEMPLO))
        self.assertIn("90 pts", saida)
        _, saida = self.rodar("releases", str(EXEMPLO))
        self.assertIn("v1.4.0-rc.1", saida)

    def test_help_version_e_erro(self):
        self.assertIn("sincronizar", self.rodar("--help")[1])
        self.assertIn("ara618 1.0.0", self.rodar("--version")[1])
        self.assertEqual(self.rodar("nada")[0], 2)
        self.assertEqual(self.rodar("analisar", "/nao/existe.json")[0], 1)


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), fazer_handler())
        cls.porta = cls.servidor.server_address[1]
        cls.thread = threading.Thread(target=cls.servidor.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def get(self, rota):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.porta}{rota}",
                                    timeout=5) as r:
            return r.status, r.read().decode("utf-8")

    def test_health_e_pagina(self):
        status, corpo = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(corpo)["ok"])
        status, corpo = self.get("/")
        self.assertIn("OFICINA", corpo)
        self.assertIn("/api/fluxo", corpo)

    def test_fluxo_e_demo(self):
        _, corpo = self.get("/api/fluxo?coluna=triagem")
        dados = json.loads(corpo)
        self.assertEqual(dados["total"], 4)
        _, corpo = self.get("/api/fluxo?etiqueta=bug")
        self.assertEqual(json.loads(corpo)["total"], 7)
        _, corpo = self.get("/api/demo")
        self.assertEqual(json.loads(corpo)["totais"]["cartoes"], 26)

    def test_analisar_post(self):
        corpo_req = json.dumps({"export": json.loads(
            EXEMPLO.read_text(encoding="utf-8"))}).encode()
        pedido = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}/api/analisar", data=corpo_req,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(pedido, timeout=5) as r:
            dados = json.loads(r.read().decode("utf-8"))
        self.assertEqual(dados["por_coluna"]["concluido"], 11)


if __name__ == "__main__":
    unittest.main()
