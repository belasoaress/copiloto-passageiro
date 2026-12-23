from copiloto.texto import html_para_linhas
from corpus.split_artigos import cortar, sem_assinatura

NORMA = """
<div id="content-core">
<p>CAPÍTULO II</p><p>DA EXECUÇÃO</p><p>Seção III</p><p>Da Assistência Material</p>
<p>Art. 27. O transportador deverá assegurar:
   <a>(Redação dada)</a></p>
<p>I - (Revogado pela Resolução nº 813, de 23.09.2026)</p>
<p>Art. 27-A. Em situações excepcionais, conforme o art. 27.</p>
<p>Art. 28. Passa a vigorar assim:</p><p>“Art. 5º Texto novo citado.</p>
<p>FULANO DE TAL</p><p>Diretor-Presidente</p>
<p>ANEXO I</p><p>TABELA</p><p>Art. 9º</p><p>17.500</p>
<p>Publicado no Diário Oficial da União</p><p>rodapé</p>
</div>"""


def partes():
    return {p.id: p for p in cortar(html_para_linhas(NORMA))}


def test_artigo_com_letra_vira_arquivo_proprio():
    assert list(partes()) == ["art27", "art27-A", "art28", "anexoI"]


def test_revogado_fica_no_texto():
    assert "I - (Revogado pela Resolução nº 813, de 23.09.2026)" in partes()["art27"].linhas


def test_capitulo_e_secao_no_rotulo():
    assert partes()["art27"].capitulo == (
        "Capítulo II DA EXECUÇÃO · Seção III Da Assistência Material"
    )


def test_artigo_citado_entre_aspas_fica_na_norma_que_altera():
    assert partes()["art28"].linhas[-1] == "“Art. 5º Texto novo citado."


def test_anexo_nao_abre_artigo_e_rodape_sai():
    assert partes()["anexoI"].linhas == ["ANEXO I", "TABELA", "Art. 9º", "17.500"]


def test_norma_inteira_guarda_titulos_e_tira_assinatura_e_rodape():
    linhas = sem_assinatura(["Ementa da norma.", *html_para_linhas(NORMA)])
    assert linhas[:3] == ["Ementa da norma.", "CAPÍTULO II", "DA EXECUÇÃO"]
    assert linhas[-3:] == ["TABELA", "Art. 9º", "17.500"]
    assert not {"FULANO DE TAL", "Diretor-Presidente", "rodapé"} & set(linhas)


def test_preambulo_do_tratado_volta_depois_da_assinatura_do_decreto():
    decreto = ["Art. 1º A Convenção será executada.", "Brasília, 27 de setembro", "FULANO"]
    tratado = ["CONVENÇÃO PARA A UNIFICAÇÃO", "Preâmbulo.", "Artigo 1 – Âmbito"]
    assert sem_assinatura(decreto + tratado) == [decreto[0], *tratado]


def test_tratado_separa_artigos_do_decreto():
    linhas = ["Art. 1º A Convenção será executada."]
    linhas += [f"Artigo {n} – Título" for n in range(1, 13)]
    ids = [p.id for p in cortar(linhas)]
    assert ids[:2] == ["decreto-art1", "art1"]
    assert len(ids) == 13
