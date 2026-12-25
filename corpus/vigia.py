"""Vigia: baixa as normas de novo e diz qual artigo mudou e quais perguntas ele afeta.

Uso: python corpus/vigia.py

Compara artigo por artigo, e por isso mudança no menu ou no rodapé do site não vira alarme falso.
Não altera o corpus. O resumo vai para `.cache/vigia.json`, e a tela avisa quando algo mudou.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto.texto import decodificar, html_para_linhas  # noqa: E402
from corpus import fetch  # noqa: E402
from corpus.split_artigos import cortar  # noqa: E402
from corpus.versoes import comparar  # noqa: E402

RESUMO = RAIZ / ".cache/vigia.json"


def _artigos(pagina: bytes) -> dict[str, tuple[str, str]]:
    return {
        p.id: (p.rotulo, " \n".join(p.linhas))
        for p in cortar(html_para_linhas(decodificar(pagina)))
    }


def mudancas(salva: bytes, no_site: bytes) -> list[dict]:
    """Artigos que mudaram, nasceram ou sumiram entre as duas páginas."""
    antes, agora = _artigos(salva), _artigos(no_site)
    # Página de manutenção ou site refeito: melhor dizer que não conferiu do que "tudo revogado".
    if len(agora) < len(antes) / 2:
        raise fetch.FalhaNoDownload(f"a página trouxe {len(agora)} artigos; eram {len(antes)}")
    saida = []
    for artigo in antes | agora:
        rotulo = (agora.get(artigo) or antes[artigo])[0]
        velho, novo = antes.get(artigo, ("", ""))[1], agora.get(artigo, ("", ""))[1]
        if velho.split() == novo.split():
            continue
        tipo = "novo" if not velho else "sumiu" if not novo else "mudou"
        linhas = comparar(velho, novo) if tipo == "mudou" else []
        saida.append({"artigo": artigo, "rotulo": rotulo, "tipo": tipo, "linhas": linhas})
    return saida


def perguntas_afetadas(chaves: set[str], pasta: Path) -> list[str]:
    """Perguntas de teste cujo gabarito usa um desses artigos."""
    achadas = []
    for arq in sorted(pasta.glob("gold_*.jsonl")):
        for linha in arq.read_text(encoding="utf-8").splitlines():
            item = json.loads(linha)
            usados = {*(item.get("artigo_esperado") or []), (item.get("agora") or {}).get("artigo")}
            if usados & chaves:
                achadas.append(item["id"])
    return achadas


def conferir(fontes: list[dict], baixar: Callable[[str], bytes], raw: Path) -> list[dict]:
    def uma(fonte: dict) -> dict:
        base = {"doc_id": fonte["doc_id"], "titulo": fonte["titulo"]}
        salva = (raw / f"{fonte['doc_id']}.html").read_bytes()
        try:
            return base | {"mudancas": mudancas(salva, baixar(fonte["url"]))}
        except (OSError, fetch.FalhaNoDownload) as erro:
            return base | {"falha": str(erro)}

    with ThreadPoolExecutor(len(fontes)) as grupo:
        return list(grupo.map(uma, fontes))


def main() -> int:
    normas = conferir(fetch.ler_fontes(), fetch.baixar, fetch.RAW)
    chaves = set()
    for n in normas:
        if "falha" in n:
            print(f"{n['titulo']}: NÃO CONFERIDA ({n['falha']})")
            continue
        print(f"{n['titulo']}: {len(n['mudancas']) or 'nenhum'} artigo(s) com mudança")
        for m in n["mudancas"]:
            chaves.add(f"{n['doc_id']}:{m['artigo']}")
            print(f"  {m['rotulo']}: {m['tipo']}")
            for linha in m["linhas"]:
                marcas = {"igual": "{}", "saiu": "[-{}-]", "entrou": "[+{}+]"}
                print("   ", "".join(marcas[tipo].format(texto) for tipo, texto in linha))
    if afetadas := perguntas_afetadas(chaves, RAIZ / "evals/gold"):
        print("Perguntas de teste para reler:", ", ".join(afetadas))
    resumo = {
        "em": dt.date.today().isoformat(),
        "conferidas": sum("falha" not in n for n in normas),
        "sem_resposta": [n["titulo"] for n in normas if "falha" in n],
        "mudaram": sorted(chaves),
    }
    RESUMO.parent.mkdir(exist_ok=True)
    RESUMO.write_text(json.dumps(resumo, ensure_ascii=False), encoding="utf-8")
    return 1 if chaves or resumo["sem_resposta"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
