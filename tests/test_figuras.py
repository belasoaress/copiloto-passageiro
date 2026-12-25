"""A figura e o texto do README precisam bater com as notas gravadas."""

import re
from pathlib import Path

from evals import figuras

RAIZ = Path(__file__).resolve().parents[1]


def test_imagem_do_readme_e_a_que_as_notas_geram():
    assert figuras.SAIDA.read_text(encoding="utf-8") == figuras.desenhar()


def test_numeros_do_readme_vem_das_notas():
    leia = (RAIZ / "README.md").read_text(encoding="utf-8")
    for _, _, barras in figuras.grupos():
        for nome, certas, total, _ in barras:
            assert f"{certas} de {total}" in leia, nome


def test_links_e_imagens_dos_documentos_existem():
    for arquivo in (RAIZ / "README.md", *(RAIZ / "docs").glob("*.md")):
        texto = arquivo.read_text(encoding="utf-8")
        for alvo in re.findall(r"\]\((?!https?:|#)([^)#\s]+)|src=\"(?!https?:)([^\"]+)\"", texto):
            caminho = next(filter(None, alvo))
            assert (arquivo.parent / caminho).exists(), f"{arquivo.name}: {caminho}"
