"""Tela de demonstração do Copiloto, com a IA no próprio computador. Sem nuvem e sem custo.

Uso: python scripts/app_local.py [--busca ampla|sentido|palavras] [--porta 8000]
     [--modelo gemma12|qwen4|qwen9]
Só atende este computador (127.0.0.1) e não guarda as perguntas.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src")]

from copiloto import generate, local, retrieve  # noqa: E402
from copiloto.recusa import RESPONDEU, classificar  # noqa: E402

PAGINA = Path(__file__).with_name("app_local.html")
MAXIMO = 500
ARTIGO = re.compile(r"\bart(?:igo|\.)? ?(\d+)(?: ?[ºo°])?(-[A-Z]\b)?", re.IGNORECASE)


def trechos_citados(texto: str, trechos: list) -> set[int]:
    """Números dos trechos citados: por "[2]" ou, sem número, por "[Resolução 400, art. 11]"."""
    citados: set[int] = set()
    for grupo in re.findall(r"\[([^\[\]]+)\]", texto):
        if re.fullmatch(r"\d+(?: ?(?:,|e) ?\d+)*", grupo):
            citados |= {int(n) for n in re.findall(r"\d+", grupo)}
            continue
        artigos = {f"art{n}{letra.upper()}" for n, letra in ARTIGO.findall(grupo)}
        numeros = set(re.findall(r"\d+", ARTIGO.sub("", grupo)))
        for n, t in enumerate(trechos, 1):
            norma = re.search(r"\d+", t.doc_id)
            if norma and norma[0] in numeros and t.artigo in artigos:
                citados.add(n)
    return citados


def responder(
    pergunta: str, buscador, modelo, normas: dict[str, dict], triagem: local.Triagem | None = None
) -> dict:
    trechos = buscador.buscar(pergunta)
    sistema = generate.PROMPT_EXCECOES.read_text(encoding="utf-8")
    texto = modelo.conversar(sistema, generate.montar_mensagem(pergunta, trechos)).texto
    if triagem:
        texto = triagem.conferir(pergunta, texto)
    if classificar(texto) != RESPONDEU:
        return {"resposta": texto, "fontes": []}
    citados = trechos_citados(texto, trechos)
    fontes = []
    for n, t in enumerate(trechos, 1):
        topo, _, corpo = t.texto.partition("\n\n")
        fontes.append(
            {"n": n, "topo": topo, "texto": corpo, "url": normas[t.doc_id]["url"]}
            | {"citado": n in citados}
        )
    return {"resposta": texto, "fontes": fontes}


def criar_servidor(porta: int, atender) -> ThreadingHTTPServer:
    fila = threading.Lock()

    class Tela(BaseHTTPRequestHandler):
        def _enviar(self, codigo: int, tipo: str, corpo: bytes) -> None:
            self.send_response(codigo)
            self.send_header("Content-Type", f"{tipo}; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def _json(self, codigo: int, dados: dict) -> None:
            self._enviar(codigo, "application/json", json.dumps(dados, ensure_ascii=False).encode())

        def do_GET(self) -> None:
            if self.path != "/":
                return self._json(404, {"erro": "página não encontrada"})
            self._enviar(200, "text/html", PAGINA.read_bytes())

        def do_POST(self) -> None:
            # Exigir JSON impede que outro site aberto no navegador mande perguntas para cá.
            if self.path != "/perguntar" or self.headers.get_content_type() != "application/json":
                return self._json(404, {"erro": "endereço inválido"})
            try:
                tamanho = min(int(self.headers.get("Content-Length", 0)), 10_000)
                pergunta = str(json.loads(self.rfile.read(tamanho))["pergunta"]).strip()
            except (ValueError, KeyError, TypeError):
                return self._json(400, {"erro": "pedido inválido"})
            if not 0 < len(pergunta) <= MAXIMO:
                return self._json(400, {"erro": f"escreva uma pergunta de até {MAXIMO} letras"})
            try:
                with fila:
                    self._json(200, atender(pergunta))
            except local.FalhaLocal as erro:
                print(erro, file=sys.stderr)
                self._json(503, {"erro": "a IA local não respondeu; veja o terminal"})

        def log_message(self, *_) -> None:
            """Sem registro: a pergunta pode trazer dado pessoal."""

    return ThreadingHTTPServer(("127.0.0.1", porta), Tela)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--busca", choices=["ampla", "sentido", "palavras"], default="ampla")
    ap.add_argument("--porta", type=int, default=8000)
    ap.add_argument(
        "--modelo", default="gemma12", help="IA local, de `alternativas` em configs.yaml"
    )
    args = ap.parse_args()
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))
    ia = local.escolher_busca(local.escolher_modelo(cfg["local"], args.modelo), args.busca)
    with (RAIZ / "corpus/manifest.csv").open(encoding="utf-8", newline="") as arq:
        normas = {li["doc_id"]: li for li in csv.DictReader(arq)}
    corpus = retrieve.carregar_corpus(RAIZ / "corpus/txt", "artigo")
    print("Ligando a IA local...")
    try:
        with local.servidores(ia, RAIZ):
            buscador = local.montar_buscador(args.busca, corpus, ia, RAIZ / ".cache", 5)
            modelo = local.ModeloLocal(ia["gerador"])
            triagem = local.Triagem(modelo)
            tela = criar_servidor(
                args.porta, lambda p: responder(p, buscador, modelo, normas, triagem)
            )
            print(f"Pronto: abra http://127.0.0.1:{args.porta} (Ctrl+C para fechar)", flush=True)
            tela.serve_forever()
    except KeyboardInterrupt:
        print("Fechado.")
    except local.FalhaLocal as erro:
        raise SystemExit(str(erro)) from erro
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
