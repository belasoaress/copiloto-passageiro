"""Converte as normas baixadas em texto e corta em um arquivo por artigo.

Saída (fora do git):
  corpus/txt/inteiro/<doc>.md            config A, uma norma por arquivo
  corpus/txt/artigos/<doc>__<artigo>.md  configs B e C, um artigo por arquivo
Cada arquivo leva um .metadata.json no formato do Bedrock Knowledge Bases.

Uso: python corpus/split_artigos.py
"""

from __future__ import annotations

import csv
import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from copiloto.texto import decodificar, html_para_linhas

AQUI = Path(__file__).resolve().parent
TXT = AQUI / "txt"

# Artigo citado entre aspas (texto novo dentro de uma norma que altera outra) não abre arquivo.
ARTIGO = re.compile(r"^(Art\.|Artigo) ?(\d+(?:\.\d{3})?) ?[ºo°]?(-[A-Z])?(?![\w])")
CABECALHO = re.compile(
    r"^(T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O)\s+([IVXLC]+(?:-[A-Z])?)\b\W*(.*)$", re.I
)
ANEXO = re.compile(r"^ANEXO\b\s*([IVX]*)", re.I)
TRATADO = re.compile(r"^CONVENÇÃO PARA ")
FIM = re.compile(r"^(Publicad[oa] no D|Este texto não substitui|Bras[íi]lia, \d|_{5,})", re.I)
NIVEL = {"T": 0, "C": 1, "S": 2}


@dataclass
class Parte:
    id: str
    rotulo: str
    capitulo: str
    linhas: list[str] = field(default_factory=list)

    @property
    def texto(self) -> str:
        return "\n".join(self.linhas)


def sem_assinatura(linhas: list[str]) -> list[str]:
    """A norma inteira, com ementa e títulos, sem quem assinou e sem o rodapé da página."""
    saida: list[str] = []
    dentro = True
    for linha in linhas:
        if "Diretor-Presidente" in linha and len(linha) < 200:
            if dentro and linha.startswith("Diretor") and saida and saida[-1].isupper():
                saida.pop()
            dentro = False
        elif FIM.match(linha) and any(ARTIGO.match(li) for li in saida):
            dentro = False
        elif any(r.match(linha) for r in (CABECALHO, ARTIGO, ANEXO, TRATADO)):
            dentro = True
        if dentro:
            saida.append(linha)
    return saida


def cortar(linhas: list[str]) -> list[Parte]:
    partes: list[Parte] = []
    niveis = ["", "", ""]
    atual: Parte | None = None
    espera_titulo: int | None = None
    em_anexo = False
    tratado = sum(li.startswith("Artigo ") for li in linhas) > 10

    for linha in linhas:
        # Assinatura: tira o cargo e o nome da pessoa que assinou, que vem na linha de cima.
        if "Diretor-Presidente" in linha and len(linha) < 200:
            if atual and linha.startswith("Diretor") and atual.linhas[-1].isupper():
                atual.linhas.pop()
            atual = None
            continue
        if FIM.match(linha) and atual:
            atual = None
            continue
        if m := CABECALHO.match(linha):
            n = NIVEL[m[1][0].upper()]
            nome = f"{m[1].capitalize()} {m[2].upper()}"
            niveis[n] = f"{nome} {m[3]}".strip()
            niveis[n + 1 :] = [""] * (2 - n)
            espera_titulo = None if m[3] else n
            atual = None
            continue
        # As tabelas dos anexos citam "Art. 3º" no começo da linha: ali não é artigo novo.
        if not em_anexo and (m := ARTIGO.match(linha)):
            espera_titulo = None
            numero = m[2].replace(".", "") + (m[3] or "")
            # Decreto que promulga o tratado também tem "Art. 1º": separa pelo prefixo.
            prefixo = "decreto-art" if tratado and m[1] == "Art." else "art"
            cap = " · ".join(x for x in niveis if x)
            atual = Parte(f"{prefixo}{numero}", f"Art. {numero}", cap, [linha])
            partes.append(atual)
            continue
        if (m := ANEXO.match(linha)) and partes and len(linha) < 80:
            espera_titulo = None
            em_anexo = not tratado
            nome = m[1].upper()
            atual = Parte(f"anexo{nome}", f"Anexo {nome}".strip(), "", [linha])
            partes.append(atual)
            continue
        if espera_titulo is not None:
            niveis[espera_titulo] += f" {linha}"
            espera_titulo = None
            continue
        if atual:
            atual.linhas.append(linha)
    return partes


def gravar(caminho: Path, texto: str, meta: dict) -> None:
    caminho.write_text(texto + "\n", encoding="utf-8")
    caminho.with_name(caminho.name + ".metadata.json").write_text(
        json.dumps({"metadataAttributes": meta}, ensure_ascii=False), encoding="utf-8"
    )


def processar(fonte: dict, acessado_em: str) -> list[Parte]:
    doc = fonte["doc_id"]
    linhas = html_para_linhas(decodificar((AQUI / "raw" / f"{doc}.html").read_bytes()))
    partes = cortar(linhas)
    ids = [p.id for p in partes]
    if repetidos := {i for i in ids if ids.count(i) > 1}:
        raise ValueError(f"{doc}: artigo repetido {sorted(repetidos)}")
    data = "/".join(reversed(acessado_em.split("-")))
    base = {"doc_id": doc, "tipo": fonte["tipo"], "ano": fonte["ano"]}
    selo = f"texto compilado consultado em {data}"
    corpo = "\n".join(sem_assinatura(linhas))
    gravar(TXT / "inteiro" / f"{doc}.md", f"{fonte['titulo']} · {selo}\n\n{corpo}", base)
    for p in partes:
        topo = " · ".join(x for x in [fonte["titulo"], p.capitulo, p.rotulo, selo] if x)
        gravar(
            TXT / "artigos" / f"{doc}__{p.id}.md",
            f"{topo}\n\n{p.texto}",
            base | {"artigo": p.id},
        )
    return partes


def main() -> None:
    fontes = yaml.safe_load((AQUI / "fontes.yaml").read_text(encoding="utf-8"))["fontes"]
    with (AQUI / "manifest.csv").open(encoding="utf-8", newline="") as arq:
        datas = {li["doc_id"]: li["acessado_em"] for li in csv.DictReader(arq)}
    for sub in ("inteiro", "artigos"):
        shutil.rmtree(TXT / sub, ignore_errors=True)
        (TXT / sub).mkdir(parents=True)
    for fonte in fontes:
        partes = processar(fonte, datas[fonte["doc_id"]])
        maior = max(partes, key=lambda p: len(p.texto))
        print(
            f"{fonte['doc_id']}: {len(partes)} partes, maior {maior.id} ({len(maior.texto)} car.)"
        )


if __name__ == "__main__":
    main()
