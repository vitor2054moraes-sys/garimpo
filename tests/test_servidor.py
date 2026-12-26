"""O servidor da tela, com um cliente de mentira: nada sai do computador."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

import servidor
from tests.test_monitor import ClienteFalso, bloco_texto


class TestServidor(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        tela = Path(pasta.name) / "dist"
        tela.mkdir()
        (tela / "index.html").write_text("<p>tela</p>", encoding="utf-8")
        (Path(pasta.name) / "segredo.env").write_text("CHAVE", encoding="utf-8")
        self.cliente = ClienteFalso(*[SimpleNamespace(stop_reason="end_turn", content=[bloco_texto("oi")]) for _ in range(3)])
        self.s = servidor.Servidor(self.cliente, 0, tela)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def pedir(self, metodo="GET", caminho="/", corpo=None, **cabecalhos):
        con = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=10)
        self.addCleanup(con.close)
        con.request(metodo, caminho, None if corpo is None else corpo if isinstance(corpo, bytes) else json.dumps(corpo), cabecalhos)
        r = con.getresponse()
        return r.status, r.read().decode(), r

    def perguntar(self, corpo, **cabecalhos):
        return self.pedir("POST", "/api/perguntar", corpo, **{"X-Garimpo": "1", **cabecalhos})

    def test_serve_a_tela_e_nada_fora_dela(self):
        codigo, texto, r = self.pedir()
        self.assertEqual((codigo, texto), (200, "<p>tela</p>"))
        self.assertIn("default-src 'none'", r.headers["Content-Security-Policy"])
        for fora in ("/../segredo.env", "/%2e%2e/segredo.env", "/..%5csegredo.env", "/nada.js"):
            self.assertEqual(self.pedir(caminho=fora)[0], 404, fora)

    def test_pergunta_com_a_conversa(self):
        codigo, texto, _ = self.perguntar({"pergunta": " fone X1 ", "historico": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]})
        self.assertEqual((codigo, json.loads(texto)), (200, {"texto": "oi", "recusou": False, "cortada": False}))
        self.assertEqual([x["content"] for x in self.cliente.pedidos[0]["messages"]], ["a", "b", "fone X1"])

    def test_so_a_propria_tela_gasta_a_chave(self):
        certo = {"pergunta": "x"}
        self.assertEqual(self.pedir("POST", "/api/perguntar", certo)[0], 403, "sem o cabeçalho")
        self.assertEqual(self.perguntar(certo, Origin="https://site.exemplo")[0], 403, "de outro site")
        self.assertEqual(self.perguntar(certo, Host="site.exemplo")[0], 403, "com outro nome no endereço")
        self.assertEqual(self.pedir(Host="site.exemplo")[0], 403)
        self.assertEqual(self.pedir("OPTIONS", "/api/perguntar")[0], 501, "a pergunta prévia de outro site fica sem resposta")
        self.assertEqual(self.cliente.pedidos, [])
        self.assertEqual(self.perguntar(certo, Origin=f"http://127.0.0.1:{self.s.server_port}")[0], 200)

    def test_recusa_o_que_nao_espera(self):
        for ruim in (b"{", [], {}, {"pergunta": ""}, {"pergunta": "x" * 2001}, {"pergunta": "x", "historico": [{"role": "user", "content": "a"}]},
                     {"pergunta": "x", "historico": [{"role": "assistant", "content": "a"}, {"role": "user", "content": "b"}]},
                     {"pergunta": "x", "historico": [{"role": "user", "content": [{"type": "text"}]}, {"role": "assistant", "content": "b"}]}):
            self.assertEqual(self.perguntar(ruim)[0], 400, str(ruim)[:60])
        self.assertEqual(self.cliente.pedidos, [])

    def test_uma_busca_por_vez_e_o_erro_nao_prende_a_vez(self):
        self.s.vez.acquire()
        self.assertEqual(self.perguntar({"pergunta": "x"})[0], 429)
        self.s.vez.release()
        self.cliente.respostas = []                   # a próxima estoura dentro do cliente
        codigo, texto, _ = self.perguntar({"pergunta": "x"})
        self.assertEqual(codigo, 500)
        self.assertNotIn("IndexError", texto)
        self.assertFalse(self.s.vez.locked())


if __name__ == "__main__":
    unittest.main()
