import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import core
from .web import PAGINA


def fazer_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, codigo, corpo, tipo="application/json; charset=utf-8"):
            dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _json(self, codigo, obj):
            self._enviar(codigo, json.dumps(obj, ensure_ascii=False))

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            try:
                if u.path == "/":
                    self._enviar(200, PAGINA, "text/html; charset=utf-8")
                elif u.path == "/api/health":
                    self._json(200, {"ok": True, "agente": "ARA 618 Ponte GitHub",
                                     "porta": 6180})
                elif u.path == "/api/demo":
                    self._json(200, core.demo())
                elif u.path == "/api/fluxo":
                    dados = core.carregar_arquivo(core.caminho_exemplo())
                    cartoes = core.fluxo(
                        dados, coluna=q.get("coluna", [None])[0] or None,
                        etiqueta=q.get("etiqueta", [None])[0] or None,
                        tipo=q.get("tipo", [None])[0] or None,
                        busca=q.get("busca", [None])[0] or None)
                    self._json(200, {"repo": dados["repo"],
                                     "referencia": dados["referencia"],
                                     "total": len(cartoes), "cartoes": cartoes,
                                     "simulacao_local": True})
                elif u.path == "/api/parados":
                    dias = int(q.get("dias", ["30"])[0])
                    self._json(200, core.analisar(
                        core.carregar_arquivo(core.caminho_exemplo()),
                        dias_parado=dias)["parados"])
                else:
                    self._json(404, {"erro": "rota não encontrada"})
            except (core.ErroPonte, ValueError) as e:
                self._json(400, {"erro": str(e)})

        def do_POST(self):
            u = urlparse(self.path)
            if u.path != "/api/analisar":
                return self._json(404, {"erro": "rota não encontrada"})
            try:
                tamanho = int(self.headers.get("Content-Length") or 0)
                if tamanho > core.LIMITE_BYTES:
                    raise core.ErroPonte("corpo grande demais")
                corpo = json.loads(self.rfile.read(tamanho) or b"{}")
                bruto = corpo.get("export", corpo)
                dados = core.normalizar(bruto, corpo.get("referencia"))
                self._json(200, core.analisar(dados))
            except (core.ErroPonte, ValueError) as e:
                self._json(400, {"erro": str(e)})

    return Handler


def servir(porta=6180):
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), fazer_handler())
    print(f"ARA 618 Ponte GitHub em http://127.0.0.1:{porta} "
          "(quadro local; Ctrl+C para parar)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
