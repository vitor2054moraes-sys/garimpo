"""
A tela do Garimpo no seu computador.

    npm ci && npm run build      # uma vez: monta a tela em dist/
    python servidor.py           # abre http://127.0.0.1:8780

O navegador nunca recebe a chave da API: ele fala com este servidor, e só este servidor fala com a Anthropic. Por isso ele também
não aceita qualquer pedido: cada busca custa dinheiro da sua conta.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import monitor_preco as m

anthropic = m.anthropic
PORTA = 8780
TELA = Path(__file__).with_name("dist")
MAX_CORPO = 300_000
MAX_CONVERSA = 40             # mensagens
MAX_PERGUNTA = 2_000          # letras
MAX_RESPOSTA = 60_000
TIPOS = {".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".svg": "image/svg+xml"}
CABECALHOS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    # a tela não carrega nada de fora; o estilo fica dentro do componente, e por isso o 'unsafe-inline' só nele
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                               "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
}


class PedidoRuim(Exception):
    pass


def conferir_pedido(dados) -> tuple[list[dict], str]:
    """(conversa, pergunta), só com o que esperamos. A tela não escolhe modelo, ferramenta nem instrução."""
    if not isinstance(dados, dict):
        raise PedidoRuim("Pedido inválido.")
    pergunta, historico = dados.get("pergunta"), dados.get("historico", [])
    if not isinstance(pergunta, str) or not pergunta.strip() or len(pergunta) > MAX_PERGUNTA:
        raise PedidoRuim(f"A pergunta precisa ter de 1 a {MAX_PERGUNTA} letras.")
    if not isinstance(historico, list) or len(historico) > MAX_CONVERSA or len(historico) % 2:
        raise PedidoRuim("Conversa longa demais. Recarregue a página para começar outra.")
    conversa = []
    for i, msg in enumerate(historico):
        papel = "assistant" if i % 2 else "user"
        texto = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(texto, str) or not texto.strip() or msg.get("role") != papel or len(texto) > MAX_RESPOSTA:
            raise PedidoRuim("Conversa inválida. Recarregue a página.")
        conversa.append({"role": papel, "content": texto})
    return conversa, pergunta.strip()


class Pedido(BaseHTTPRequestHandler):
    server: "Servidor"
    server_version, sys_version = "Garimpo", ""
    timeout = 30

    def log_message(self, *a):
        pass                                          # as perguntas não vão para registro nenhum

    def responder(self, codigo: int, corpo: bytes, tipo: str):
        self.send_response(codigo)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        for nome, valor in CABECALHOS.items():
            self.send_header(nome, valor)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corpo)

    def dizer(self, codigo: int, dados: dict):
        self.responder(codigo, json.dumps(dados, ensure_ascii=False).encode(), "application/json")

    def desta_tela(self) -> bool:
        """O nome no endereço tem de ser este computador: assim um site de fora não alcança o servidor trocando o DNS."""
        return self.headers.get("Host") in self.server.enderecos

    def do_GET(self):
        if not self.desta_tela():
            return self.dizer(403, {"erro": "Endereço não aceito."})
        caminho = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
        arquivo = (self.server.tela / caminho).resolve()
        if not arquivo.is_relative_to(self.server.tela.resolve()) or not arquivo.is_file():
            return self.dizer(404, {"erro": "Não existe."})
        self.responder(200, arquivo.read_bytes(), TIPOS.get(arquivo.suffix) or mimetypes.guess_type(arquivo.name)[0] or "application/octet-stream")

    do_HEAD = do_GET

    def do_POST(self):
        # um site de fora não consegue pôr o X-Garimpo sem perguntar antes, e aqui a pergunta não tem resposta
        origem = self.headers.get("Origin")
        if not self.desta_tela() or self.headers.get("X-Garimpo") != "1" or (origem and urlsplit(origem).netloc not in self.server.enderecos):
            return self.dizer(403, {"erro": "Pedido recusado."})
        if self.path != "/api/perguntar":
            return self.dizer(404, {"erro": "Não existe."})
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
            if not 0 < tamanho <= MAX_CORPO:
                raise PedidoRuim("Conversa longa demais. Recarregue a página para começar outra.")
            conversa, pergunta = conferir_pedido(json.loads(self.rfile.read(tamanho)))
        except PedidoRuim as erro:
            return self.dizer(400, {"erro": str(erro)})
        except ValueError:
            return self.dizer(400, {"erro": "Pedido inválido."})
        if not self.server.vez.acquire(blocking=False):
            return self.dizer(429, {"erro": "Já há uma busca em andamento. Espere ela terminar."})
        try:
            r = m.perguntar(self.server.cliente, conversa, pergunta)
        except anthropic.AnthropicError as erro:
            return self.dizer(502, {"erro": m.explicar_erro(erro)})
        except Exception as erro:                     # o motivo fica na janela do servidor; a tela só sabe que não deu
            print(f"  Erro na busca: {erro.__class__.__name__}: {erro}", file=sys.stderr)
            return self.dizer(500, {"erro": "Algo deu errado na busca. O motivo está na janela do servidor."})
        finally:
            self.server.vez.release()
        self.dizer(200, {"texto": r.texto, "recusou": r.recusou, "cortada": r.cortada})


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, cliente, porta: int = PORTA, tela: Path = TELA):
        super().__init__(("127.0.0.1", porta), Pedido)          # só este computador
        self.cliente, self.tela, self.vez = cliente, Path(tela), threading.Lock()
        self.enderecos = {f"{nome}:{self.server_port}" for nome in ("127.0.0.1", "localhost")}


def main():
    ap = argparse.ArgumentParser(description="A tela do Garimpo neste computador.")
    ap.add_argument("--porta", type=int, default=PORTA)
    ap.add_argument("--sem-abrir", action="store_true", help="não abre o navegador")
    op = ap.parse_args()
    if not (TELA / "index.html").is_file():
        sys.exit("Falta montar a tela. Rode uma vez: npm ci && npm run build")
    m.carregar_env()
    try:
        cliente = anthropic.Anthropic()
    except anthropic.AnthropicError:
        cliente = None
    if cliente is None or not (cliente.api_key or cliente.auth_token):
        sys.exit("Falta a chave da API: copie .env.example para .env e preencha ANTHROPIC_API_KEY.")
    try:
        servidor = Servidor(cliente, op.porta)
    except OSError:
        sys.exit(f"A porta {op.porta} já está em uso. Tente: python servidor.py --porta {op.porta + 1}")
    endereco = f"http://127.0.0.1:{servidor.server_port}"
    print(f"Garimpo em {endereco}  (Ctrl+C para parar). Cada busca é cobrada na sua conta da Anthropic.")
    if not op.sem_abrir:
        webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
