"""Compara o juiz automático com uma pessoa. O juiz só vale com kappa de pelo menos 0,6.

1. Gera a planilha para a pessoa preencher, sem mostrar a nota do juiz:
     python evals/calibrar.py exportar evals/results/<rodada>.jsonl [...] --saida rotular.csv
2. A pessoa escreve correta, parcial ou errada na coluna rotulo_humano.
3. Compara:
     python evals/calibrar.py medir evals/results/<rodada>.jsonl [...] --planilha rotular.csv
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from evals import metrics  # noqa: E402
from evals.juiz import NOTAS  # noqa: E402

GOLD = RAIZ / "evals/gold/gold_v1.jsonl"
CAMPOS = ["rodada", "id", "pergunta", "resposta_esperada", "resposta", "rotulo_humano"]
KAPPA_MINIMO = 0.6
MINIMO_DE_RESPOSTAS = 40


def ler_julgadas(arquivos: list[Path]) -> dict[tuple[str, str], dict]:
    """{(rodada, id): linha}, só as respostas que o juiz avaliou."""
    return {
        (arq.stem, li["id"]): li
        for arq in arquivos
        for li in map(json.loads, arq.read_text(encoding="utf-8").splitlines())
        if "juiz" in li
    }


def planilha(julgadas: dict, gold: dict[str, dict], n: int, semente: int = 42) -> list[dict]:
    chaves = random.Random(semente).sample(sorted(julgadas), min(n, len(julgadas)))
    return [
        {
            "rodada": rodada,
            "id": id_,
            "pergunta": gold[id_]["pergunta"],
            "resposta_esperada": gold[id_]["resposta_esperada"],
            "resposta": julgadas[rodada, id_]["resposta"],
            "rotulo_humano": "",
        }
        for rodada, id_ in chaves
    ]


def ler_planilha(caminho: Path) -> list[dict]:
    """Aceita vírgula ou ponto e vírgula, que é como o Excel em português costuma salvar."""
    try:
        # utf-8-sig: o Excel grava a marca BOM no começo do arquivo.
        texto = caminho.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as erro:
        raise ValueError("a planilha não está em UTF-8: salve como 'CSV UTF-8'") from erro
    separador = ";" if ";" in texto.partition("\n")[0] else ","
    linhas = list(csv.DictReader(io.StringIO(texto, newline=""), delimiter=separador))
    if faltam := {"rodada", "id", "rotulo_humano"} - set(linhas[0] if linhas else ()):
        raise ValueError(f"faltam colunas na planilha: {', '.join(sorted(faltam))}")
    return linhas


def medir(rotulos: list[dict], julgadas: dict, minimo: int = MINIMO_DE_RESPOSTAS) -> dict:
    humano = [(li["rotulo_humano"] or "").strip().lower() for li in rotulos]
    if ruins := [li["id"] for li, r in zip(rotulos, humano, strict=True) if r not in NOTAS]:
        raise ValueError(f"rótulo vazio ou desconhecido em: {', '.join(ruins)}")
    # Nota inválida fica na conta como discordância: tirá-la deixaria o juiz melhor do que é.
    juiz = [julgadas[li["rodada"], li["id"]]["juiz"]["correcao"] for li in rotulos]
    pares = Counter(zip(humano, juiz, strict=True))
    kappa = metrics.kappa(humano, juiz)
    if len(rotulos) < minimo:
        motivo = f"amostra insuficiente: {len(rotulos)} de {minimo} respostas"
    elif math.isnan(kappa):
        motivo = "não medido: todas as notas são iguais"
    else:
        motivo = f"kappa mínimo: {KAPPA_MINIMO}"
    return {
        "respostas": len(rotulos),
        "kappa": None if math.isnan(kappa) else round(kappa, 3),
        "juiz_vale": len(rotulos) >= minimo and kappa >= KAPPA_MINIMO,
        "motivo": motivo,
        "matriz_humano_juiz": {f"{h}->{j}": q for (h, j), q in sorted(pares.items())},
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="acao", required=True)
    exportar = sub.add_parser("exportar")
    exportar.add_argument("--saida", type=Path, required=True)
    exportar.add_argument("--n", type=int, default=MINIMO_DE_RESPOSTAS)
    comparar = sub.add_parser("medir")
    comparar.add_argument("--planilha", type=Path, required=True)
    for p in (exportar, comparar):
        p.add_argument("rodadas", nargs="+", type=Path)
    args = ap.parse_args()

    julgadas = ler_julgadas(args.rodadas)
    if not julgadas:
        raise SystemExit("nenhuma resposta com nota do juiz: rode com --juiz-runs")
    if args.acao == "medir":
        try:
            resultado = medir(ler_planilha(args.planilha), julgadas)
        except ValueError as erro:
            raise SystemExit(f"não dá para medir: {erro}") from erro
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        return 0 if resultado["juiz_vale"] else 1
    if args.saida.exists():
        raise SystemExit(f"{args.saida} já existe e pode ter rótulos: escolha outro nome")
    gold = {i["id"]: i for i in map(json.loads, GOLD.read_text(encoding="utf-8").splitlines())}
    linhas = planilha(julgadas, gold, args.n)
    with args.saida.open("w", encoding="utf-8-sig", newline="") as arq:
        w = csv.DictWriter(arq, CAMPOS)
        w.writeheader()
        w.writerows(linhas)
    print(f"{len(linhas)} respostas em {args.saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
