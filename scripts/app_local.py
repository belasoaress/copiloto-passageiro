"""Tela de demonstração do Copiloto, com a IA no próprio computador. Sem nuvem e sem custo.

Uso: python scripts/app_local.py [--busca ampla|sentido|palavras] [--porta 8000]
     [--modelo gemma12|qwen4|qwen9]
Só atende este computador (127.0.0.1) e não guarda as perguntas.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import ausencia, citacoes, local, raio_x, retrieve  # noqa: E402
from copiloto.recusa import RESPONDEU, classificar  # noqa: E402
from corpus import versoes as vs  # noqa: E402
from scripts import vitrine  # noqa: E402
from scripts.paginas import em_json, pagina  # noqa: E402

VIGIA = RAIZ / ".cache/vigia.json"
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
    pergunta: str,
    buscador,
    modelo,
    normas: dict[str, dict],
    triagem: local.Triagem | None = None,
    versoes: vs.Versoes | None = None,
    data: dt.date | None = None,
) -> dict:
    """O buscador já traz só a redação da data. A IA não sabe que existe outra.

    Se a regra não aparece, a IA lê mais artigos antes de dizer que ela não existe.
    """
    com_ordem = getattr(buscador, "com_ordem", None)
    trechos, ordem = com_ordem(pergunta) if com_ordem else (buscador.buscar(pergunta), None)
    com_selo = not versoes or versoes.tudo_atual(data)

    def preparar(lista: list) -> list:
        return lista if com_selo else vs.sem_selo(lista)

    trechos = preparar(trechos)
    leitura = ausencia.ler(
        modelo,
        pergunta,
        trechos,
        lambda: preparar(ausencia.proximos(pergunta, trechos, ordem or [])),
        triagem.recusar if triagem else None,
    )
    texto = triagem.conferir(pergunta, leitura.texto) if triagem else leitura.texto
    if classificar(texto) != RESPONDEU and not leitura.ausente:
        return {"resposta": texto, "fontes": []}
    # Os números das citações valem só para os artigos da leitura que gerou a resposta.
    trechos = leitura.trechos
    usados = {raio_x.chave(t) for t in trechos}
    outros = [t for t in leitura.lidos if raio_x.chave(t) not in usados]
    conferida = citacoes.conferir(texto, trechos)
    texto = conferida.texto
    citados = trechos_citados(texto, trechos)
    fontes = []
    numerados = [*enumerate(trechos, 1), *((None, t) for t in outros)]
    for n, t in numerados:
        topo, _, corpo = t.texto.partition("\n\n")
        fonte = {"n": n, "topo": topo, "texto": corpo, "url": normas[t.doc_id]["url"]}
        fonte |= {"citado": n in citados, "chave": raio_x.chave(t)}
        mudanca = versoes.mudanca(t.doc_id, t.artigo) if versoes else None
        if mudanca:
            antiga = data < dt.date.fromisoformat(mudanca["desde"])
            fonte["mudanca"] = mudanca | {"por": normas[mudanca["por"]]["titulo"], "antiga": antiga}
            if antiga:
                fonte["url"] = vs.URL.replace("id_/", "/")
        fontes.append(fonte)
    saida = {"resposta": texto, "fontes": fontes, "nao_lidas": conferida.nao_lidas}
    saida["ausente"] = leitura.ausente
    return saida | {"posicoes": raio_x.posicoes(ordem)} if ordem else saida


def ler_data(valor: str | None) -> dt.date:
    """Sem data, vale hoje. Data antes da cópia conferida é erro, não palpite."""
    data = dt.date.fromisoformat(valor) if valor else dt.date.today()
    if data < vs.DIA_DA_COPIA:
        raise ForaDoPeriodo
    return data


class ForaDoPeriodo(Exception):
    pass


def ler_vigia() -> dict | None:
    """O último resumo de corpus/vigia.py. Relido a cada abertura da página."""
    return json.loads(VIGIA.read_text(encoding="utf-8")) if VIGIA.exists() else None


def criar_servidor(
    porta: int,
    atender,
    lida_em: str = "",
    lugares: list[dict] | None = None,
    viagem: str | None = None,
) -> ThreadingHTTPServer:
    fila = threading.Lock()

    def inicio() -> str:
        return pagina(
            "copiloto.html",
            desde=vs.DIA_DA_COPIA.isoformat(),
            lida=lida_em,
            lugares=em_json(lugares or []),
            vigia=em_json(ler_vigia()),
            sem_viagem="" if viagem else "hidden",
        )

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
            if self.path == "/":
                return self._enviar(200, "text/html", inicio().encode())
            if self.path == "/viagem" and viagem:
                return self._enviar(200, "text/html", viagem.encode())
            self._json(404, {"erro": "página não encontrada"})

        def do_POST(self) -> None:
            # Exigir JSON impede que outro site aberto no navegador mande perguntas para cá.
            if self.path != "/perguntar" or self.headers.get_content_type() != "application/json":
                return self._json(404, {"erro": "endereço inválido"})
            try:
                tamanho = min(int(self.headers.get("Content-Length", 0)), 10_000)
                pedido = json.loads(self.rfile.read(tamanho))
                pergunta = str(pedido["pergunta"]).strip()
                data = ler_data(pedido.get("data"))
            except ForaDoPeriodo:
                dia = f"{vs.DIA_DA_COPIA:%d/%m/%Y}"
                return self._json(400, {"erro": f"só conheço as regras a partir de {dia}"})
            except (ValueError, KeyError, TypeError):
                return self._json(400, {"erro": "pedido inválido"})
            if not 0 < len(pergunta) <= MAXIMO:
                return self._json(400, {"erro": f"escreva uma pergunta de até {MAXIMO} letras"})
            try:
                with fila:
                    self._json(200, atender(pergunta, data))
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
    versoes = vs.carregar(corpus)
    lida_em = max(li["acessado_em"] for li in normas.values())
    print("Ligando a IA local...")
    try:
        with local.servidores(ia, RAIZ):
            na_data = local.buscador_por_data(args.busca, versoes, ia, RAIZ / ".cache", 5)
            modelo = local.ModeloLocal(ia["gerador"])
            triagem = local.Triagem(modelo)
            tela = criar_servidor(
                args.porta,
                lambda p, d: responder(p, na_data(d), modelo, normas, triagem, versoes, d),
                lida_em,
                raio_x.lugares(corpus, list(normas)),
                vitrine.montar(versoes, normas, no_app=True),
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
