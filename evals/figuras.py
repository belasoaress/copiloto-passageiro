"""Desenha docs/img/resultados.svg com as notas gravadas em evals/results/.

  python evals/figuras.py     não usa IA, AWS nem internet

Os números saem dos CSV, nunca são digitados aqui. O teste em tests/test_figuras.py falha se a
imagem do README ficar diferente das notas.
"""

from __future__ import annotations

import csv
import sys
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from evals.metrics import wilson  # noqa: E402

RESULTADOS = RAIZ / "evals/results"
SAIDA = RAIZ / "docs/img/resultados.svg"
AZUL, CINZA, TINTA, SUAVE, LINHA = "#1668c1", "#93a7ba", "#12202f", "#566577", "#dbe4ed"
FONTE = "'Segoe UI', Inter, Helvetica, Arial, sans-serif"
X0, X1 = 360, 860  # onde ficam 0% e 100%

Barra = tuple[str, int, int, bool]


def _ler(nome: str) -> list[dict[str, str]]:
    with (RESULTADOS / nome).open(encoding="utf-8", newline="") as arq:
        return list(csv.DictReader(arq))


def viagem(versao: str) -> tuple[int, int]:
    """Só as perguntas `m`, cuja resposta mudou em 2026; as `c` são o controle."""
    linhas = _ler("20261225-viagem-notas-ia.csv")
    notas = [
        li["nota_pela_atual"] for li in linhas if li["versao"] == versao and li["id"][0] == "m"
    ]
    return notas.count("certa"), len(notas)


def norma_alterada(instrucao: str) -> tuple[int, int]:
    """Um par só conta quando a IA seguiu o texto na versão original e na alterada."""
    pares: dict[str, list[bool]] = {}
    for li in _ler("20261225-norma-alterada-notas.csv"):
        if li["conjunto"] == "alterada" and li["instrucao"] == instrucao:
            pares.setdefault(li["id"], []).append(li["certa"] == "1")
    return sum(all(notas) for notas in pares.values()), len(pares)


def ineditas(modelo: str) -> tuple[int, int]:
    """As 32 primeiras têm resposta na norma; as outras 8 medem recusa."""
    notas = [
        li[modelo]
        for li in _ler("20261224-ineditas-notas-ia.csv")
        if li["corretor"] == "maestro" and int(li["id"][1:]) <= 32
    ]
    return notas.count("certa"), len(notas)


def grupos() -> list[tuple[str, str, list[Barra]]]:
    return [
        (
            "A regra mudou em 2026. A IA acerta?",
            "14 perguntas cuja resposta mudou, notas pela regra atual",
            [
                ("Lendo a norma atual", *viagem("agora"), True),
                ("De memória, sem ler nada", *viagem("sem"), False),
            ],
        ),
        (
            "E se a norma for alterada de propósito?",
            "30 pares: a resposta tem de seguir o texto original e o alterado",
            [
                ("Instrução atual (v3)", *norma_alterada("v3"), True),
                ("Instrução anterior (v2)", *norma_alterada("v2"), False),
            ],
        ),
        (
            "O tamanho do modelo pesa?",
            "32 perguntas inéditas, com a mesma busca e a mesma instrução",
            [
                ("Gemma 4 12B", *ineditas("gemma12"), True),
                ("Qwen3 4B", *ineditas("4b-v2"), False),
            ],
        ),
    ]


def _texto(x: float, y: float, corpo: str, tamanho: int, cor: str, extra: str = "") -> str:
    atributos = f'x="{x:g}" y="{y:g}" font-size="{tamanho}" fill="{cor}"{extra}'
    return f"<text {atributos}>{escape(corpo)}</text>"


def desenhar() -> str:
    def x(parte: float) -> float:
        return round(X0 + (X1 - X0) * parte, 1)

    dados = grupos()
    altura = 40 + 160 * len(dados) + 44
    resumo = ". ".join(
        f"{titulo} " + "; ".join(f"{nome}: {c} de {n}" for nome, c, n, _ in barras)
        for titulo, _, barras in dados
    )
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{altura}" '
        f'viewBox="0 0 1000 {altura}" role="img" aria-labelledby="t d" font-family="{FONTE}">',
        '<title id="t">Resultados na IA local</title>',
        f'<desc id="d">{escape(resumo)}</desc>',
        f'<rect width="1000" height="{altura}" rx="20" fill="#ffffff" stroke="{LINHA}"/>',
    ]
    y = 48
    for titulo, detalhe, barras in dados:
        partes.append(_texto(40, y, titulo, 21, TINTA, ' font-weight="700"'))
        partes.append(_texto(40, y + 24, detalhe, 15, SUAVE))
        for i, (nome, certas, total, destaque) in enumerate(barras):
            topo = y + 42 + 40 * i
            meio, (baixo, alto) = topo + 13, wilson(certas, total)
            partes += [
                _texto(X0 - 16, topo + 19, nome, 16, TINTA, ' text-anchor="end"'),
                f'<rect x="{X0}" y="{topo}" width="{X1 - X0}" height="26" rx="6" fill="#eff6fc"/>',
                f'<rect x="{X0}" y="{topo}" width="{x(certas / total) - X0:g}" height="26" rx="6" '
                f'fill="{AZUL if destaque else CINZA}"/>',
                f'<path d="M{x(baixo):g} {meio}H{x(alto):g}M{x(baixo):g} {meio - 6}v12'
                f'M{x(alto):g} {meio - 6}v12" stroke="{TINTA}" stroke-width="2" fill="none"/>',
                _texto(X1 + 18, topo + 19, f"{certas} de {total}", 17, TINTA, ' font-weight="700"'),
            ]
        y += 160
    nota = "Traço preto: intervalo de 95% (Wilson). Uma execução, IA local, sem revisão humana."
    partes += [_texto(40, altura - 26, nota, 14, SUAVE), "</svg>"]
    return "\n".join(partes) + "\n"


def main() -> None:
    SAIDA.write_text(desenhar(), encoding="utf-8", newline="\n")
    print(SAIDA.relative_to(RAIZ).as_posix())


if __name__ == "__main__":
    main()
