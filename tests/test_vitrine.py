"""Raio-X da busca, vitrine e vigia das normas. Roda sem IA e sem internet."""

import json
import urllib.error
import urllib.request

import pytest

from copiloto import local, raio_x
from copiloto.retrieve import Trecho
from corpus import fetch, vigia
from scripts import app_local, paginas, vitrine
from tests.test_local import ModeloFixo, tela  # noqa: F401


def artigo(doc, art, rotulo):
    return Trecho(
        f"Norma {doc} · Capítulo I · {rotulo} · texto compilado consultado em 23/12/2026\n\nTexto.",
        doc,
        art,
    )


A2, A10, A2A, B1, ANEXO = (
    artigo("a", "art2", "Art. 2"),
    artigo("a", "art10", "Art. 10"),
    artigo("a", "art2-A", "Art. 2-A"),
    artigo("b", "art1", "Art. 1"),
    artigo("a", "anexoI", "Anexo I"),
)


def test_lugares_seguem_a_ordem_das_normas_e_dos_artigos():
    a, b = raio_x.lugares([B1, ANEXO, A10, A2A, A2], ["a", "b", "vazia"])
    assert a["norma"] == "Norma a" and b["artigos"] == [["Art. 1", "b:art1"]]
    assert [nome for nome, _ in a["artigos"]] == ["Art. 2", "Art. 2-A", "Art. 10", "Anexo I"]


def test_resposta_traz_a_posicao_de_todos_e_so_os_lidos_como_fonte():
    class Fixa:
        def buscar(self, pergunta):
            return [A10, A2, B1]

    normas = {"a": {"url": "https://exemplo"}, "b": {"url": "https://exemplo"}}
    saida = app_local.responder("posso?", local.BuscadorAmplo(Fixa(), 2), ModeloFixo(), normas)
    assert saida["posicoes"] == {"a:art10": 1, "a:art2": 2, "b:art1": 3}
    assert [f["chave"] for f in saida["fontes"]] == ["a:art10", "a:art2"]


def test_pagina_nao_le_marca_que_veio_nos_dados_nem_deixa_fechar_o_script(tmp_path, monkeypatch):
    for parte in paginas.PARTES:
        (tmp_path / parte).write_text("x", encoding="utf-8")
    (tmp_path / "p.html").write_text("{{dados}}|{{base.css}}", encoding="utf-8")
    monkeypatch.setattr(paginas, "TELA", tmp_path)
    texto = paginas.pagina("p.html", dados=paginas.em_json("</script>{{base.js}}"))
    assert texto == '"\\u003c/script>{{base.js}}"|x'
    with pytest.raises(KeyError):
        paginas.pagina("p.html")


def test_sem_vitrine_a_tela_esconde_o_convite(tela):  # noqa: F811
    with urllib.request.urlopen(tela, timeout=5) as r:
        assert 'href="/viagem" hidden' in r.read().decode()
    with pytest.raises(urllib.error.HTTPError) as erro:
        urllib.request.urlopen(f"{tela}/viagem", timeout=5)
    assert erro.value.code == 404


def test_desafio_esconde_a_origem_e_embaralha_sempre_igual():
    texto = (
        "Sim (Resolução 400, art. 3, inciso VI). Pode [1, 3] Resolução ANAC nº 400/2016, "
        "art. 27-B, § 1º, I; [2] Art. 7; [2] Resolução 813, art. 1. "
        "Fim. Resolução 400, art. 30.\n\nO art. 5 fica."
    )
    assert vitrine.sem_citacoes(texto) == "Sim. Pode. Fim.\n\nO art. 5 fica."
    ordens = [vitrine.ordem_cega(f"m{n:02}") for n in range(1, 15)]
    assert all(sorted(o) == sorted(vitrine.VERSOES) for o in ordens)
    for versao in vitrine.VERSOES:
        lugares = [o.index(versao) for o in ordens]
        assert {lugares.count(n) for n in range(3)} == {4, 5}


def test_posicoes_publicadas_trazem_so_numeros_e_nomes():
    medido = json.loads(vitrine.RAIO_X.read_text(encoding="utf-8"))
    assert len(medido["casos"]) == 18
    for caso in medido["casos"].values():
        for lista in caso.values():
            achadas = [p for p in lista if p]
            assert len(lista) == len(medido["artigos"])
            assert sorted(achadas) == list(range(1, len(achadas) + 1))


def html(*artigos, menu="Menu"):
    corpo = "".join(f"<p>{a}</p>" for a in artigos)
    return f"<html><body><p>{menu}</p>{corpo}</body></html>".encode()


A1, A2_, A3 = "Art. 1º Vale sempre.", "Art. 2º O prazo é de 2 dias.", "Art. 3º Fim."


def test_vigia_ignora_o_menu_e_aponta_o_artigo_que_mudou():
    salva = html(A1, A2_, A3)
    assert vigia.mudancas(salva, html(A1, A2_, A3, menu="Outro menu")) == []
    (m,) = vigia.mudancas(salva, html(A1, A2_.replace("2 dias", "5 dias"), A3))
    assert (m["artigo"], m["tipo"]) == ("art2", "mudou")
    assert ["entrou", " 5"] in m["linhas"][0]
    (novo,) = vigia.mudancas(html(A1, A2_), salva)
    assert (novo["artigo"], novo["tipo"]) == ("art3", "novo")


def test_vigia_diz_que_nao_conferiu_em_vez_de_acusar_mudanca(tmp_path):
    fontes = [{"doc_id": d, "titulo": d, "url": d} for d in ("fora", "manutencao", "boa")]
    for f in fontes:
        (tmp_path / f"{f['doc_id']}.html").write_bytes(html(A1, A2_, A3))

    def baixar(url):
        if url == "fora":
            raise fetch.FalhaNoDownload("sem resposta")
        return html(A1, A2_, A3) if url == "boa" else html("Site em manutenção")

    fora, manutencao, boa = vigia.conferir(fontes, baixar, tmp_path)
    assert "falha" in fora and "falha" in manutencao
    assert boa["mudancas"] == []


def test_vigia_acha_as_perguntas_afetadas(tmp_path):
    itens = [
        {"id": "q1", "artigo_esperado": ["a:art1"]},
        {"id": "m1", "agora": {"artigo": "a:art2"}},
        {"id": "q2", "artigo_esperado": None},
    ]
    texto = "\n".join(json.dumps(i) for i in itens)
    (tmp_path / "gold_x.jsonl").write_text(texto, encoding="utf-8")
    assert vigia.perguntas_afetadas({"a:art1", "a:art2"}, tmp_path) == ["q1", "m1"]
