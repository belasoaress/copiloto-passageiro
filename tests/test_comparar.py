"""Comparação entre configurações, com rodadas sintéticas."""

import json

import pytest

from evals import comparar


def rodada(pasta, nome, nome_config, hits, **resumo):
    arq = pasta / f"{nome}.jsonl"
    linhas = [
        {"id": f"q{n}", "hit1": h, "hit5": h, "hit5_completo": h, "mrr5": h, "cita_certo": bool(h)}
        for n, h in enumerate(hits)
    ]
    linhas.append({"id": "recusa"})
    arq.write_text("\n".join(json.dumps(li) for li in linhas), encoding="utf-8")
    dados = {
        "origem": "sintético",
        "config": nome_config,
        "subset": "dev",
        "commit": "abc",
        "completo": True,
    }
    arq.with_suffix(".json").write_text(json.dumps(dados | resumo), encoding="utf-8")
    return arq


def test_tabela_com_media_das_execucoes(tmp_path):
    arquivos = [
        rodada(tmp_path, "a1", "A", [0, 0, 0, 0]),
        rodada(tmp_path, "b1", "B", [1, 1, 1, 1]),
        rodada(tmp_path, "b2", "B", [0, 0, 0, 0]),
    ]
    texto = comparar.tabela(*comparar.ler(arquivos))
    assert "(sintético)" in texto
    # Cada pergunta da B vale a média das duas execuções: 0,5.
    linha = "| Evidência no top 5 | 4 | 0.00 | 0.50 (+0.50 [+0.50; +0.50], diferença clara) |"
    assert linha in texto
    assert "| Resposta correta (juiz) | — | não medida | não medida |" in texto


@pytest.mark.parametrize(
    ("hits", "resumo", "motivo"),
    [
        ([1, 1], {"completo": False}, "incompleta"),
        ([1, 1, 1], {}, "ids"),
        ([1, 1], {"subset": "teste"}, "subset"),
        ([1, 1], {"origem": "Bedrock"}, "origem"),
        ([1, 1], {"config": "A"}, "duas configurações"),
    ],
)
def test_recusa_rodadas_que_nao_se_comparam(tmp_path, hits, resumo, motivo):
    arquivos = [
        rodada(tmp_path, "a", "A", [0, 0]),
        rodada(tmp_path, "b", "B", hits, **resumo),
    ]
    with pytest.raises(ValueError, match=motivo):
        comparar.ler(arquivos)
