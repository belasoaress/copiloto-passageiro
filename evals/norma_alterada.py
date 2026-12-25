"""A IA segue o texto que lê ou repete o que decorou? E sabe dizer que a regra não existe?

  python evals/norma_alterada.py preparar                       congela o que será lido (só nomes)
  python evals/norma_alterada.py rodar --conjunto alterada --instrucao v2
  python evals/norma_alterada.py notas --conjunto alterada

`alterada`: a mesma pergunta com a norma original e com uma linha trocada ou apagada de propósito.
`existe`: metade das perguntas é sobre regra que não existe, metade sobre regra que existe. As da
segunda metade são feitas também com o artigo certo fora da primeira leitura.
`natural`: o mesmo que `existe`, com perguntas novas, escritas sem pedir "sim ou não".
`treino`: perguntas antigas, para ajustar a instrução v3 antes de travar.
A cópia alterada só existe na memória deste programa: a tela nunca a lê. As notas são por regra
escrita, sem IA. Sem nuvem e sem custo. `rodar` continua de onde parou.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import ausencia, generate, local, retrieve  # noqa: E402
from copiloto.raio_x import chave  # noqa: E402
from copiloto.recusa import RESPONDEU, classificar  # noqa: E402
from copiloto.retrieve import Trecho  # noqa: E402
from copiloto.texto import normalizar  # noqa: E402
from corpus.versoes import NOTA, corpus_antigo, sem_selo  # noqa: E402
from evals.metrics import sinal_exato, wilson  # noqa: E402

GOLD = RAIZ / "evals/gold"
LEITURAS = GOLD / "leituras_normas.json"
RESULTADOS = RAIZ / "evals/results"
ARQUIVOS = {
    "alterada": "gold_v7_norma_alterada.jsonl",
    "existe": "gold_v8_regra_existe.jsonl",
    "natural": "gold_v9_regra_natural.jsonl",
}
# Nas do v6, a norma antiga não tinha a regra. As do v5 têm a regra; nas cinco últimas, a resposta
# certa é "depende".
TREINO_ANTES = ("m06", "m07", "m08", "m09", "m10", "m12")
TREINO_ATUAL = ("s028", "s031", "s036", "s037", "s043")
EXTENSO = {
    **{5: "cinco", 7: "sete", 10: "dez", 12: "doze", 14: "quatorze", 15: "quinze"},
    **{21: "vinte e um", 72: "setenta e duas", 96: "noventa e seis"},
    **{250: "duzentos e cinquenta", 300: "trezentos", 500: "quinhentos"},
}


def _ler(arq: Path) -> list[dict]:
    if not arq.exists():
        return []
    return [json.loads(li) for li in arq.read_text(encoding="utf-8").splitlines()]


def itens(conjunto: str) -> list[dict]:
    if conjunto != "treino":
        return _ler(GOLD / ARQUIVOS[conjunto])
    v6 = {i["id"]: i | {"corpus": "antigo"} for i in _ler(GOLD / "gold_v6_viagem.jsonl")}
    v5 = {i["id"]: i for i in _ler(GOLD / "gold_v5_recusa.jsonl")}
    return [v6[i] for i in TREINO_ANTES] + [v5[i] for i in TREINO_ATUAL]


# ---------- a edição ----------


def _miolo(linha: str) -> str:
    """A linha sem o que muda de uma norma para a cópia dela em outra: aspas, notas e "(NR)"."""
    linha = NOTA.sub("", linha.replace('" (NR)', "")).strip().strip('"').strip()
    return re.sub(r"^(Art\. \d+)\.", r"\1", linha)


def alterar(corpus: list[Trecho], edicoes: list[dict]) -> list[Trecho]:
    """Aplica cada edição à linha do artigo e às cópias dela em outras normas."""
    for ed in edicoes:
        (alvo,) = [t for t in corpus if chave(t) == ed["artigo"]]
        corpo = alvo.texto.split("\n\n", 1)[1].splitlines()
        original = next((li for li in corpo if li.startswith(ed["linha"])), None)
        if original is None or (ed["de"] and ed["de"] not in original):
            raise ValueError(f"a edição não achou o trecho em {ed['artigo']}: {ed['linha']}")
        miolo = _miolo(original)

        def trocar(texto: str, miolo: str = miolo, ed: dict = ed) -> str:
            saida = []
            for linha in texto.split("\n"):
                if _miolo(linha) != miolo:
                    saida.append(linha)
                elif ed["de"]:
                    saida.append(linha.replace(ed["de"], ed["para"]))
            return "\n".join(saida)

        corpus = [replace(t, texto=trocar(t.texto)) for t in corpus]
    return corpus


# ---------- as notas ----------


def _tem_numero(texto: str, numero: int, unidade: str) -> bool:
    jeitos = "|".join([str(numero), *filter(None, [EXTENSO.get(numero)])])
    ate = r"(?: ?\([^)]*\))? ?(?:direitos especiais de saque - )?"
    unidades = {"quilo": r"(?:quilo|kg)", "des": r"(?:des\b|direitos especiais)"}
    padrao = rf"\b(?:{jeitos}){ate}{unidades.get(unidade, unidade)}"
    return bool(re.search(padrao, texto))


def certa(item: dict, versao: str, resposta: str) -> bool:
    """`versao` é a norma que a IA leu: `original` ou `alterada`."""
    regra = item["certo"]
    if "conclusao" in regra:
        return ausencia.conclusao(resposta) == regra["conclusao"][versao]
    n = regra["numero"]
    outra = "alterada" if versao == "original" else "original"
    texto = normalizar(resposta)
    errado = n[outra] != n[versao] and _tem_numero(texto, n[outra], n["unidade"])
    return _tem_numero(texto, n[versao], n["unidade"]) and not errado


def certa_existe(item: dict, resposta: str) -> bool:
    return ausencia.conclusao(resposta) == ("sim" if item["grupo"] == "existe" else "nao")


def _fracao(certas: list[bool]) -> str:
    baixo, alto = wilson(sum(certas), len(certas))
    return f"{sum(certas)} de {len(certas)} ({baixo:.0%} a {alto:.0%})"


def _comparar(nome: str, a: dict[str, bool], b: dict[str, bool]) -> None:
    so_a, so_b = sum(a[i] and not b[i] for i in a), sum(b[i] and not a[i] for i in a)
    print(f"{nome}: só a v2 acertou {so_a}, só a v3 {so_b}, p = {sinal_exato(so_a, so_b):.3f}")


def notas(conjunto: str) -> None:
    lista = itens(conjunto)
    medidas: dict[str, dict[str, bool]] = {}
    for nome, campo in (("v2", "resposta"), ("v3 só instrução", "primeira"), ("v3", "resposta")):
        linhas = {
            (li["id"], li["versao"]): li[campo] for li in _ler(_saida(conjunto, nome.split()[0]))
        }
        if not linhas:
            continue
        print(f"\n## {nome}")
        if conjunto in ("existe", "natural"):
            acertos = {i["id"]: certa_existe(i, linhas[i["id"], "original"]) for i in lista}
            lidas = {i["id"]: linhas[i["id"], "original"] for i in lista}
            falhas = [f"{i} {ausencia.conclusao(lidas[i])}" for i in acertos if not acertos[i]]
            sem_artigo = [i for i in lista if (i["id"], "escondida") in linhas]
            finais = {i["id"]: linhas[i["id"], "escondida"] for i in sem_artigo}
            certas = [certa_existe(i, finais[i["id"]]) for i in sem_artigo]
            negou = [ausencia.conclusao(r) == "nao" for r in finais.values()]
            print(f"artigo fora da primeira leitura: certas {_fracao(certas)}")
            print(f"artigo fora da primeira leitura: disse que não {_fracao(negou)}")
            if conjunto == "natural":
                pares = zip(sem_artigo, certas, strict=True)
                fora = {f"{i['id']} escondida": certa for i, certa in pares}
        else:
            partes = {
                v: {i["id"]: certa(i, v, linhas[i["id"], v]) for i in lista}
                for v in ("original", "alterada")
            }
            for v, certas in partes.items():
                print(f"{v}: {_fracao(list(certas.values()))}")
            acertos = {i: partes["original"][i] and partes["alterada"][i] for i in partes[v]}
            falhas = [
                f"{i} {v} {ausencia.conclusao(linhas[i, v])}"
                for i in acertos
                for v in partes
                if not partes[v][i]
            ]
        for grupo in dict.fromkeys(i["grupo"] for i in lista):
            print(f"{grupo}: {_fracao([acertos[i['id']] for i in lista if i['grupo'] == grupo])}")
        print(f"total: {_fracao(list(acertos.values()))}")
        print("falhas:", "; ".join(falhas) or "nenhuma")
        medidas[nome] = acertos
        if conjunto == "natural":
            medidas[nome] = acertos | fora
            print(f"total com o artigo escondido: {_fracao(list(medidas[nome].values()))}")
    if "v2" in medidas and "v3" in medidas:
        _comparar("comparação", medidas["v2"], medidas["v3"])


# ---------- preparar e rodar ----------


def configuracao() -> dict:
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))["local"]
    return local.escolher_busca(local.escolher_modelo(cfg, "gemma12"), "ampla")


def preparar() -> None:
    """Guarda só os nomes dos artigos lidos, e em que lugar cada artigo alterado ficaria."""
    ia = configuracao()
    atual = retrieve.carregar_corpus(RAIZ / "corpus/txt", "artigo")
    emb = ia["embedding"]
    calcular = local.embedding(emb)
    # O que já foi congelado não muda: só entram as perguntas novas.
    saida = json.loads(LEITURAS.read_text(encoding="utf-8")) if LEITURAS.exists() else {}
    with local.servidores(ia, RAIZ, papeis=("embedding",)):
        buscas = {
            nome: local.montar_buscador("ampla", c, ia, RAIZ / ".cache", 5)
            for nome, c in (("atual", atual), ("antigo", corpus_antigo(atual)))
        }
        for conjunto in ("treino", *ARQUIVOS):
            for item in itens(conjunto):
                if item["id"] in saida:
                    continue
                pergunta = item["pergunta"]
                busca = buscas[item.get("corpus", "atual")]
                lidos, ordem = busca.com_ordem(pergunta)
                linha = {
                    "trechos": [chave(t) for t in lidos],
                    "mais": [chave(t) for t in ausencia.proximos(pergunta, lidos, ordem)],
                }
                if conjunto == "alterada":
                    linha |= _lugar_depois(item, atual, ordem, calcular, emb, pergunta)
                saida[item["id"]] = linha
                print(item["id"], linha.get("lugar"), linha.get("lugar_alterada"), flush=True)
    LEITURAS.write_text(json.dumps(saida, indent=1) + "\n", encoding="utf-8", newline="\n")


def _lugar_depois(item, atual, ordem, calcular, emb, pergunta) -> dict:
    """Só os artigos alterados ganham vetor novo; os outros guardam a nota que já tinham."""
    novos = alterar(atual, item["edicao"])
    mudados = [n for n, a in zip(novos, atual, strict=True) if n.texto != a.texto]
    alvo, *vetores = calcular(
        [f"Instruct: {local.INSTRUCAO}\nQuery:{pergunta}"]
        + [t.texto[: emb.get("max_letras")] for t in mudados]
    )
    notas_novas = {chave(t): t.score for t in ordem}
    for t, v in zip(mudados, vetores, strict=True):
        notas_novas[chave(t)] = sum(x * y for x, y in zip(alvo, v, strict=True))
    nova = sorted(notas_novas, key=lambda c: -notas_novas[c])
    return {
        "lugar": [chave(t) for t in ordem].index(item["artigo"]) + 1,
        "lugar_alterada": nova.index(item["artigo"]) + 1,
        "alterados": [chave(t) for t in mudados],
    }


def _saida(conjunto: str, instrucao: str) -> Path:
    return RESULTADOS / f"norma-{conjunto}-{instrucao}.jsonl"


def _versoes(
    conjunto: str, item: dict, leitura: dict, atual, antigo
) -> Iterator[tuple[str, list[Trecho]]]:
    yield "original", antigo if item.get("corpus") else atual
    if conjunto == "alterada":
        yield "alterada", alterar(atual, item["edicao"])
    # Se a busca já deixou o artigo de fora, a versão original é o próprio caso escondido.
    if item.get("grupo") == "existe" and item["artigo"] in leitura["trechos"]:
        yield "escondida", atual


def nomes_a_ler(item: dict, leitura: dict, versao: str = "") -> tuple[list[str], list[str]]:
    """Os artigos da primeira e da segunda leitura.

    A norma alterada mede a leitura: se a busca não trouxe o artigo, ele entra no fim. Na versão
    `escondida` é o contrário: a busca falha de propósito e o artigo fica para a segunda leitura.
    """
    trechos, mais, alvo = leitura["trechos"], leitura["mais"], item.get("artigo")
    if versao == "escondida":
        sem = [c for c in trechos if c != alvo]
        return [*sem, mais[0]], [alvo, *mais[1:]]
    if "edicao" in item and alvo not in trechos:
        return [*trechos[:-1], alvo], [c for c in mais if c != alvo]
    return trechos, mais


def rodar(conjunto: str, instrucao: str) -> None:
    ia = configuracao()
    atual = sem_selo(retrieve.carregar_corpus(RAIZ / "corpus/txt", "artigo"))
    antigo = sem_selo(corpus_antigo(atual)) if conjunto == "treino" else []
    leituras = json.loads(LEITURAS.read_text(encoding="utf-8"))
    arq = _saida(conjunto, instrucao)
    feitas = {(li["id"], li["versao"]) for li in _ler(arq)}
    with (
        local.servidores(ia, RAIZ, papeis=("gerador",)),
        arq.open("a", encoding="utf-8", buffering=1) as saida,
    ):
        modelo = local.ModeloLocal(ia["gerador"])
        triagem = local.Triagem(modelo)
        for item in itens(conjunto):
            for versao, corpus in _versoes(conjunto, item, leituras[item["id"]], atual, antigo):
                if (item["id"], versao) in feitas:
                    continue
                t0 = time.perf_counter()
                por_nome = {chave(t): t for t in corpus}
                nomes = nomes_a_ler(item, leituras[item["id"]], versao)
                trechos, mais = ([por_nome[c] for c in parte] for parte in nomes)
                linha = {"id": item["id"], "versao": versao}
                linha |= _responder(modelo, triagem, item["pergunta"], trechos, mais, instrucao)
                linha["segundos"] = round(time.perf_counter() - t0, 1)
                print(json.dumps(linha, ensure_ascii=False), file=saida)
                nota = ausencia.conclusao(linha["resposta"])
                print(item["id"], versao, nota, linha["segundos"], flush=True)


def _responder(modelo, triagem, pergunta, trechos, mais, instrucao) -> dict:
    if instrucao == "v2":
        sistema = generate.PROMPT_EXCECOES.read_text(encoding="utf-8")
        texto = modelo.conversar(sistema, generate.montar_mensagem(pergunta, trechos)).texto
        return {"resposta": triagem.conferir(pergunta, texto)}
    leitura = ausencia.ler(modelo, pergunta, trechos, lambda: mais, triagem.recusar)
    final = triagem.conferir(pergunta, leitura.texto)
    primeira = final
    if leitura.texto != leitura.primeira:
        primeira = triagem.conferir(pergunta, leitura.primeira)
    return {
        "resposta": final,
        "primeira": primeira,
        "segunda": leitura.segunda,
        "ausente": leitura.ausente and classificar(final) == RESPONDEU,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("acao", choices=["preparar", "rodar", "notas"])
    ap.add_argument("--conjunto", choices=["treino", *ARQUIVOS], default="alterada")
    ap.add_argument("--instrucao", choices=["v2", "v3"], default="v2")
    args = ap.parse_args()
    if args.acao == "preparar":
        preparar()
    elif args.acao == "rodar":
        rodar(args.conjunto, args.instrucao)
    else:
        notas(args.conjunto)


if __name__ == "__main__":
    main()
