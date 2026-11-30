import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))


@pytest.fixture(autouse=True)
def ambiente_isolado(monkeypatch, tmp_path):
    """Todo teste roda em modo dummy, com data fixa e estado em pasta temporária."""
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "1")
    monkeypatch.setenv("HOSPEDAGEM_HOJE", "2026-11-10")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    monkeypatch.setenv("HOSPEDAGEM_CAMINHO_DB", str(tmp_path / "hospedagem.sqlite"))
    monkeypatch.setenv("HOSPEDAGEM_CAMINHO_INDICE_DOCS", str(tmp_path / "faiss_index"))
    monkeypatch.setenv("HOSPEDAGEM_CAMINHO_INDICE_MEMORIA", str(tmp_path / "memoria"))
    monkeypatch.setenv("HOSPEDAGEM_CAMINHO_CHECKPOINT", str(tmp_path / "checkpoints.sqlite"))
    yield


@pytest.fixture
def banco_tmp():
    from hospedagem_agente import db

    db.criar_esquema()
    return db


@pytest.fixture
def banco_semeado():
    import seed_db
    from hospedagem_agente import db

    seed_db.popular()
    return db
