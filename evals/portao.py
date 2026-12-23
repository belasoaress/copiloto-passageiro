"""Compara o resumo do teste rápido com a base. Sai com erro se piorou.

Uso: python evals/portao.py evals/results/<resumo>.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from evals.metrics import portao_smoke  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        # Com dois resumos, o mais antigo viria primeiro e aprovaria no lugar da rodada nova.
        print(f"Informe um resumo só, o da rodada atual. Recebi {len(argv)}.")
        return 1
    base = RAIZ / "evals/baseline.json"
    if not base.exists():
        print("Sem evals/baseline.json: ele nasce da primeira medição no Bedrock.")
        return 1
    resumo = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    falhas = portao_smoke(resumo, json.loads(base.read_text(encoding="utf-8")))
    print("\n".join(falhas) or "Teste rápido aprovado.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
