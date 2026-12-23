"""Compara configurações medidas, com a mesma pergunta nos dois lados.

Uso: python evals/comparar.py evals/results/<rodada>.jsonl [mais rodadas...]

Cada .jsonl precisa do .json de resumo ao lado. A primeira configuração da linha de comando é a
referência. Execuções repetidas viram uma média por pergunta: com temperatura 0 elas não são
amostras novas, então o intervalo sorteia perguntas, não execuções.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from evals import metrics  # noqa: E402

METRICAS = {
    "hit1": "Evidência em 1º",
    "hit5": "Evidência no top 5",
    "hit5_completo": "Todas as normas no top 5",
    "mrr5": "MRR@5",
    "cita_certo": "Citação certa",
    "correta": "Resposta correta (juiz)",
}


def valores(linha: dict) -> dict[str, float]:
    medidos = {m: float(linha[m]) for m in METRICAS if m in linha}
    if "juiz" in linha:
        medidos["correta"] = float(linha["juiz"]["correcao"] == "correta")
    return medidos


def media_por_pergunta(rodadas: list[list[dict]]) -> dict[str, dict[str, float]]:
    """{métrica: {id: média das execuções}}, só com as perguntas que têm resposta na norma."""
    soltos: dict[str, dict[str, list[float]]] = {}
    for linhas in rodadas:
        for linha in linhas:
            if "hit5" not in linha:
                continue
            for metrica, valor in valores(linha).items():
                soltos.setdefault(metrica, {}).setdefault(linha["id"], []).append(valor)
    return {m: {i: sum(v) / len(v) for i, v in por_id.items()} for m, por_id in soltos.items()}


def ler(arquivos: list[Path]) -> tuple[dict[str, list[list[dict]]], dict]:
    rodadas: dict[str, list[list[dict]]] = {}
    comum: dict | None = None
    for arq in arquivos:
        resumo = json.loads(arq.with_suffix(".json").read_text(encoding="utf-8"))
        linhas = [json.loads(li) for li in arq.read_text(encoding="utf-8").splitlines()]
        if not resumo["completo"]:
            raise ValueError(f"{arq.name}: rodada incompleta não entra na comparação")
        atual = {c: resumo[c] for c in ("origem", "subset", "commit")}
        atual["ids"] = sorted(li["id"] for li in linhas)
        comum = comum or atual
        for campo, valor in atual.items():
            if valor != comum[campo]:
                raise ValueError(f"{arq.name}: {campo} diferente da primeira rodada")
        rodadas.setdefault(resumo["config"], []).append(linhas)
    if len(rodadas) < 2:
        raise ValueError("informe rodadas de pelo menos duas configurações")
    return rodadas, comum


def tabela(rodadas: dict[str, list[list[dict]]], comum: dict) -> str:
    medias = {nome: media_por_pergunta(r) for nome, r in rodadas.items()}
    referencia, *outras = medias
    execucoes = ", ".join(f"{nome}: {len(r)}" for nome, r in rodadas.items())
    saida = [
        f"# Comparação ({comum['origem']})",
        "",
        f"Subset {comum['subset']}, commit {comum['commit']}. Execuções: {execucoes}.",
        "",
        f"Diferença em relação a {referencia}, com intervalo de 95% (bootstrap pareado).",
        "",
        "| Métrica | Perguntas | " + " | ".join(medias) + " |",
        "|---|---|" + "---|" * len(medias),
    ]
    for metrica, rotulo in METRICAS.items():
        if any(metrica not in m for m in medias.values()):
            saida.append(f"| {rotulo} | — |" + " não medida |" * len(medias))
            continue
        base = medias[referencia][metrica]
        ids = sorted(base)
        if any(sorted(m[metrica]) != ids for m in medias.values()):
            raise ValueError(f"{metrica}: as configurações não mediram as mesmas perguntas")
        celulas = [f"{sum(base.values()) / len(ids):.2f}"]
        for nome in outras:
            lado = medias[nome][metrica]
            d, lo, hi = metrics.bootstrap_pareado([base[i] for i in ids], [lado[i] for i in ids])
            leitura = "sem diferença clara" if lo <= 0 <= hi else "diferença clara"
            media = sum(lado.values()) / len(ids)
            celulas.append(f"{media:.2f} ({d:+.2f} [{lo:+.2f}; {hi:+.2f}], {leitura})")
        saida.append(f"| {rotulo} | {len(ids)} | " + " | ".join(celulas) + " |")
    return "\n".join(saida) + "\n"


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    try:
        print(tabela(*ler([Path(a) for a in argv])))
    except ValueError as erro:
        print(f"Não dá para comparar: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
