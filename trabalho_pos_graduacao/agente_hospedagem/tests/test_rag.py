import pytest

from hospedagem_agente import rag


@pytest.fixture
def indice():
    import build_index

    build_index.construir()
    return rag


def test_indice_ausente_cita_script():
    with pytest.raises(rag.IndiceAusente, match="scripts/build_index.py"):
        rag.carregar_indice()


def test_construir_gera_trechos_com_metadados(indice):
    docs = indice.buscar("senha", k=2)
    assert docs and all({"fonte", "secao"} <= set(d.metadata) for d in docs)


def test_buscar_wifi_retorna_guia(indice):
    docs = indice.buscar("qual a senha do wifi")
    assert any(d.metadata["fonte"] == "guia_do_hospede.md" for d in docs)
    assert any("ondas2026" in d.page_content for d in docs)


def test_buscar_respeita_k(indice):
    assert len(indice.buscar("praia", k=2)) == 2


def test_formatar_fontes_inclui_arquivo_e_secao():
    from langchain_core.documents import Document

    doc = Document(page_content="A senha é ondas2026.", metadata={"fonte": "guia_do_hospede.md", "secao": "Internet"})
    assert rag.formatar_fontes([doc]) == "[fonte: guia_do_hospede.md › Internet]\nA senha é ondas2026."


def test_formatar_fontes_vazio():
    assert rag.formatar_fontes([]) == "Nenhum trecho encontrado nos documentos da casa."


def test_multiconsulta_sem_duplicatas(indice, monkeypatch):
    monkeypatch.setattr(rag, "gerar_consultas", lambda p: ["senha do wifi", "qual a senha do wifi", "rede sem fio"])
    docs = indice.buscar_multiconsulta("qual a senha do wifi")
    conteudos = [d.page_content for d in docs]
    assert len(conteudos) == len(set(conteudos)) and len(docs) <= 4


def test_multiconsulta_inclui_pergunta_original(indice, monkeypatch):
    consultadas = []
    original = rag._buscar_com_score

    def espiar(pergunta, k):
        consultadas.append(pergunta)
        return original(pergunta, k)

    monkeypatch.setattr(rag, "_buscar_com_score", espiar)
    monkeypatch.setattr(rag, "gerar_consultas", lambda p: ["coleta de lixo"])
    indice.buscar_multiconsulta("qual a senha do wifi")
    assert consultadas == ["qual a senha do wifi", "coleta de lixo"]


def test_multiconsulta_traz_trecho_que_so_a_reformulacao_alcanca(indice, monkeypatch):
    monkeypatch.setattr(rag, "gerar_consultas", lambda p: ["animais de estimação de pequeno porte taxa"])
    docs = indice.buscar_multiconsulta("xyzzy")
    assert any("Animais de estimação" in d.page_content for d in docs)


def test_gerar_consultas_no_dummy_devolve_lista():
    consultas = rag.gerar_consultas("posso levar meu pet?")
    assert isinstance(consultas, list) and consultas
