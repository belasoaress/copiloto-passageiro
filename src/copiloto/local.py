"""Versão sem nuvem: IA aberta rodando no próprio computador, pelo llama.cpp.

Usa o mesmo prompt, o mesmo corpus e as mesmas métricas da versão da AWS. Trocar de uma para a
outra é trocar o buscador e o modelo. Os resultados de uma não valem para a outra.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

from copiloto.generate import PROMPT, Resposta, montar_mensagem
from copiloto.pricing import Uso
from copiloto.recusa import AVISO, RECUSA_1, RECUSA_2, inconclusiva, padronizar
from copiloto.retrieve import BuscadorLocal, Trecho
from copiloto.texto import normalizar

INSTRUCAO = "Encontre o artigo de norma da aviação civil que responde à pergunta do passageiro"
ESPERA_S = 180
# Valores usuais da fusão por posição (RRF), fixados antes de medir.
RRF_K = 60
RRF_FUNDO = 20
PROMPT_AVALIA = PROMPT.with_name("avalia_trecho_v1.md")
PROMPT_TRIAGEM = PROMPT.with_name("triagem_v1.md")
TRIAGEM = {"juridico": RECUSA_2, "contagem": RECUSA_1, "pessoal": RECUSA_1, "fora": RECUSA_1}
# Escolhido nas 130 perguntas já usadas: as recusas certas passaram de 0,999, e as erradas, não.
CERTEZA_MIN = 0.99
# A busca corretiva lê o dobro do que entrega, para trocar trecho ruim por um mais abaixo.
CORRETIVA_FUNDO = 10
# O que cabe, com folga, no contexto de 8192 tokens do gerador.
LETRAS_MAX = 20_000
NUMERO_ARTIGO = re.compile(r"\bart(?:igo|\.)? ?(\d+)(?: ?[ºo°])?(-[A-Z]\b)?", re.IGNORECASE)


class FalhaLocal(RuntimeError):
    pass


def _post(url: str, corpo: dict) -> dict:
    pedido = urllib.request.Request(
        url, json.dumps(corpo).encode(), {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(pedido, timeout=300) as saida:
            return json.load(saida)
    except urllib.error.HTTPError as erro:
        detalhe = erro.read().decode("utf-8", "replace")[:300]
        raise FalhaLocal(f"a IA local recusou o pedido: {detalhe}") from erro
    except OSError as erro:
        raise FalhaLocal(f"a IA local não respondeu em {url}: {erro}") from erro


class ModeloLocal:
    """Mesma interface de ModeloBedrock."""

    def __init__(self, config: dict):
        self.modelo, self.max_tokens = config["modelo"], config["max_tokens"]
        self._url = f"http://127.0.0.1:{config['porta']}/v1/chat/completions"
        self._temperatura = config["temperatura"]

    def _pedir(self, sistema: str, mensagem: str, **extra) -> dict:
        return _post(
            self._url,
            {
                "messages": [
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": mensagem},
                ],
                "max_tokens": self.max_tokens,
                "temperature": self._temperatura,
                "seed": 42,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            | extra,
        )

    def classificar(self, sistema: str, mensagem: str) -> tuple[str, float]:
        """Resposta de uma palavra e a chance que o modelo deu ao começo dela."""
        saida = self._pedir(sistema, mensagem, max_tokens=6, logprobs=True, top_logprobs=1)
        escolha = saida["choices"][0]
        certeza = math.exp(escolha["logprobs"]["content"][0]["logprob"])
        return escolha["message"]["content"].strip(), certeza

    def conversar(self, sistema: str, mensagem: str) -> Resposta:
        saida = self._pedir(sistema, mensagem)
        escolha = saida["choices"][0]
        uso = Uso(saida["usage"]["prompt_tokens"], saida["usage"]["completion_tokens"])
        return Resposta(escolha["message"]["content"].strip(), uso, escolha["finish_reason"])


class Triagem:
    """Decide, só pela pergunta, se ela deve ser recusada."""

    def __init__(self, modelo):
        self.modelo = modelo
        self._sistema = PROMPT_TRIAGEM.read_text(encoding="utf-8")

    def recusar(self, pergunta: str) -> str | None:
        """A recusa pronta, ou `None` para seguir. Na dúvida, segue."""
        palavra, certeza = self.modelo.classificar(self._sistema, montar_mensagem(pergunta, None))
        achada = re.match(r"\w+", normalizar(palavra))
        frase = TRIAGEM.get(achada[0]) if achada and certeza >= CERTEZA_MIN else None
        return f"{frase}\n\n{AVISO}" if frase else None

    def conferir(self, pergunta: str, resposta: str) -> str:
        """Só troca resposta que não concluiu. Recusar toda pergunta suspeita barrou 4 em 24."""
        resposta = padronizar(resposta)
        return (inconclusiva(resposta) and self.recusar(pergunta)) or resposta


def embedding(config: dict) -> Callable[[list[str]], list[list[float]]]:
    url = f"http://127.0.0.1:{config['porta']}/v1/embeddings"

    def calcular(textos: list[str]) -> list[list[float]]:
        dados = sorted(_post(url, {"input": textos})["data"], key=lambda d: d["index"])
        return [d["embedding"] for d in dados]

    return calcular


class BuscadorSentido:
    """Busca por significado. Guarda os vetores em disco, porque calcular todos leva minutos."""

    def __init__(
        self,
        trechos: list[Trecho],
        calcular,
        modelo: str,
        cache: Path,
        top_k: int = 5,
        max_letras: int | None = None,
    ):
        self.trechos, self.top_k, self._calcular = trechos, top_k, calcular
        # O corte vale só para o vetor: quem busca recebe o artigo inteiro.
        textos = [t.texto[:max_letras] for t in trechos]
        marca = hashlib.sha256("\0".join([modelo, *textos]).encode()).hexdigest()[:16]
        arq = cache / f"vetores-{marca}.json"
        if arq.exists():
            self._vetores = json.loads(arq.read_text(encoding="utf-8"))
            return
        self._vetores = []
        for i in range(0, len(textos), 8):
            self._vetores += calcular(textos[i : i + 8])
        cache.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(self._vetores), encoding="utf-8")

    def buscar(self, pergunta: str) -> list[Trecho]:
        # Os vetores já chegam com tamanho 1: o produto é a semelhança.
        (alvo,) = self._calcular([f"Instruct: {INSTRUCAO}\nQuery:{pergunta}"])
        notas = [sum(x * y for x, y in zip(alvo, v, strict=True)) for v in self._vetores]
        ordem = sorted(range(len(notas)), key=lambda i: -notas[i])[: self.top_k]
        return [replace(self.trechos[i], score=notas[i]) for i in ordem]


class BuscadorFiltrado:
    """Junta buscas feitas com a mesma IA e deixa só os artigos que valem.

    Cada parte precisa devolver todos os seus trechos. Assim a data muda sem recalcular vetores.
    """

    def __init__(self, partes: list, vale: Callable[[Trecho], bool], top_k: int):
        self.partes, self.vale, self.top_k = partes, vale, top_k

    def buscar(self, pergunta: str) -> list[Trecho]:
        achados = [t for parte in self.partes for t in parte.buscar(pergunta) if self.vale(t)]
        return sorted(achados, key=lambda t: -t.score)[: self.top_k]


class BuscadorAmplo:
    """Traz mais artigos e põe na frente o que a pergunta cita pelo número."""

    def __init__(self, buscador, top_k: int, max_letras: int = LETRAS_MAX):
        self.buscador, self.top_k, self.max_letras = buscador, top_k, max_letras

    def buscar(self, pergunta: str) -> list[Trecho]:
        return self.com_ordem(pergunta)[0]

    def com_ordem(self, pergunta: str) -> tuple[list[Trecho], list[Trecho]]:
        """O que a IA lê e a lista inteira de onde saiu, para o raio-X."""
        achados = self.buscador.buscar(pergunta)
        return self._escolher(pergunta, achados), achados

    def _escolher(self, pergunta: str, achados: list[Trecho]) -> list[Trecho]:
        pedidos = {f"art{n}{letra.upper()}" for n, letra in NUMERO_ARTIGO.findall(pergunta)}
        # O mesmo número existe em várias normas: ficam as duas mais parecidas com a pergunta.
        na_frente = [t for t in achados if t.artigo in pedidos][: 2 * len(pedidos)]
        saida, letras = [], 0
        for t in na_frente + [t for t in achados if t not in na_frente]:
            letras += len(t.texto)
            if len(saida) == self.top_k or (saida and letras > self.max_letras):
                break
            saida.append(t)
        return saida


class BuscadorHibrido:
    """Junta as listas pela posição (RRF): as notas de cada busca têm escalas diferentes."""

    def __init__(self, buscadores: list, top_k: int = 5):
        self.buscadores, self.top_k = buscadores, top_k

    def buscar(self, pergunta: str) -> list[Trecho]:
        notas: dict[tuple[str, str | None, str], float] = {}
        trechos = {}
        for buscador in self.buscadores:
            for posicao, t in enumerate(buscador.buscar(pergunta), 1):
                chave = (t.doc_id, t.artigo, t.texto)
                notas[chave] = notas.get(chave, 0.0) + 1 / (RRF_K + posicao)
                trechos[chave] = t
        ordem = sorted(notas, key=lambda c: -notas[c])[: self.top_k]
        return [replace(trechos[c], score=notas[c]) for c in ordem]


class BuscadorCorretivo:
    """Pergunta ao modelo se cada trecho serve e só entrega os que servem, na ordem da busca.

    Pode devolver lista vazia: aí a resposta certa é a recusa.
    """

    def __init__(self, buscador, modelo, top_k: int = 5):
        self.buscador, self.modelo, self.top_k = buscador, modelo, top_k
        self._sistema = PROMPT_AVALIA.read_text(encoding="utf-8")
        self._feitas: dict[str, list[Trecho]] = {}

    def buscar(self, pergunta: str) -> list[Trecho]:
        if pergunta not in self._feitas:
            servem: list[Trecho] = []
            for trecho in self.buscador.buscar(pergunta):
                nota = self.modelo.conversar(self._sistema, montar_mensagem(pergunta, [trecho]))
                if normalizar(nota.texto).startswith("sim"):
                    servem.append(trecho)
                if len(servem) == self.top_k:
                    break
            self._feitas[pergunta] = servem
        return list(self._feitas[pergunta])


class SemBusca:
    """Para medir o modelo sozinho."""

    def buscar(self, pergunta: str) -> list[Trecho]:
        return []


def montar_buscador(tipo: str, trechos: list[Trecho], config: dict, cache: Path, top_k: int):
    if tipo == "nenhuma":
        return SemBusca()
    if tipo == "hibrida":
        partes = [
            montar_buscador(t, trechos, config, cache, RRF_FUNDO) for t in ("palavras", "sentido")
        ]
        return BuscadorHibrido(partes, top_k)
    if tipo == "palavras":
        return BuscadorLocal(trechos, top_k)
    emb = config["embedding"]
    ampla = tipo == "ampla"
    sentido = BuscadorSentido(
        trechos,
        embedding(emb),
        emb["modelo"],
        cache,
        len(trechos) if ampla else top_k,
        emb.get("max_letras"),
    )
    return BuscadorAmplo(sentido, emb["top_k"]) if ampla else sentido


def buscador_por_data(tipo: str, versoes, config: dict, cache: Path, top_k: int) -> Callable:
    """Função que recebe a data e devolve a busca nas redações que valiam nela."""
    if tipo == "palavras":
        return lambda data: montar_buscador(tipo, versoes.em(data), config, cache, top_k)
    emb = config["embedding"]
    partes = [
        BuscadorSentido(ts, embedding(emb), emb["modelo"], cache, len(ts), emb.get("max_letras"))
        for ts in (versoes.atuais, versoes.antigos)
    ]

    def na_data(data):
        def vale(t: Trecho) -> bool:
            return versoes.vale(t, data)

        if tipo == "ampla":
            return BuscadorAmplo(BuscadorFiltrado(partes, vale, len(versoes.atuais)), emb["top_k"])
        return BuscadorFiltrado(partes, vale, top_k)

    return na_data


def escolher_busca(config: dict, tipo: str) -> dict:
    """A busca ampla usa outra IA de busca, com porta própria."""
    return config | {"embedding": config["embedding_ampla"]} if tipo == "ampla" else config


def escolher_modelo(config: dict, nome: str | None) -> dict:
    """Troca o gerador por uma das `alternativas`. A porta própria evita usar o modelo errado."""
    if not nome:
        return config
    alternativas = config.get("alternativas", {})
    if nome not in alternativas:
        raise SystemExit(f"{nome} não existe em `alternativas`: há {', '.join(alternativas)}")
    return config | {"gerador": config["gerador"] | alternativas[nome]}


def _no_ar(porta: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/health", timeout=2) as saida:
            return saida.status == 200
    except OSError:
        return False


@contextlib.contextmanager
def servidores(
    config: dict, raiz: Path, papeis: tuple[str, ...] = ("gerador", "embedding")
) -> Iterator[None]:
    """Liga o que ainda não estiver no ar e desliga no fim só o que ligou."""
    pasta = Path(os.environ.get("COPILOTO_IA_LOCAL", raiz.parent / "ia-local"))
    ligados: list[subprocess.Popen] = []
    try:
        for papel in papeis:
            c = config[papel]
            if _no_ar(c["porta"]):
                continue
            nomes = ("llama-server.exe", "llama-server")
            exe = next((a for n in nomes for a in pasta.glob(f"llama/**/{n}")), None)
            modelo = pasta / c["arquivo"]
            if not exe or not modelo.exists():
                raise FalhaLocal(f"falta o llama-server ou {modelo.name} em {pasta}: ver o README")
            comando = [str(exe), "-m", str(modelo), "--host", "127.0.0.1"]
            comando += ["--port", str(c["porta"]), *map(str, c["opcoes"])]
            with (pasta / f"{papel}.log").open("wb") as log:
                ligados.append(subprocess.Popen(comando, stdout=log, stderr=log))
            limite = time.monotonic() + ESPERA_S
            while not _no_ar(c["porta"]):
                if ligados[-1].poll() is not None or time.monotonic() > limite:
                    raise FalhaLocal(f"o {papel} não ligou: ver {pasta / (papel + '.log')}")
                time.sleep(1)
        yield
    finally:
        for processo in ligados:
            processo.terminate()
        for processo in ligados:
            processo.wait(timeout=20)
