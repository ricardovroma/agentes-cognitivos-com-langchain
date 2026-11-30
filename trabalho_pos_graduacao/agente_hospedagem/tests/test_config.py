from datetime import date

from hospedagem_agente import config


def test_dummy_ligado_por_variavel(monkeypatch):
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "1")
    assert config.modo_dummy() is True


def test_dummy_ligado_sem_chave(monkeypatch):
    monkeypatch.delenv("HOSPEDAGEM_DUMMY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert config.modo_dummy() is True


def test_dummy_desligado_com_chave(monkeypatch):
    monkeypatch.delenv("HOSPEDAGEM_DUMMY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    assert config.modo_dummy() is False


def test_dummy_zero_com_chave_fica_desligado(monkeypatch):
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "0")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    assert config.modo_dummy() is False


def test_hoje_fixavel(monkeypatch):
    monkeypatch.setenv("HOSPEDAGEM_HOJE", "2026-11-10")
    assert config.hoje() == date(2026, 11, 10)


def test_caminho_do_banco_tem_override(monkeypatch, tmp_path):
    monkeypatch.setenv("HOSPEDAGEM_CAMINHO_DB", str(tmp_path / "x.sqlite"))
    assert config.caminho("CAMINHO_DB") == tmp_path / "x.sqlite"


def test_indice_vetorial_tem_pasta_propria_no_dummy(monkeypatch):
    monkeypatch.delenv("HOSPEDAGEM_CAMINHO_INDICE_DOCS", raising=False)
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "1")
    assert config.caminho("CAMINHO_INDICE_DOCS").name == "faiss_index_dummy"
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "0")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    assert config.caminho("CAMINHO_INDICE_DOCS").name == "faiss_index"
