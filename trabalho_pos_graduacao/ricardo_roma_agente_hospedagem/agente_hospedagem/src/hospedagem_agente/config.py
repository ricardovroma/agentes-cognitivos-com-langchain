"""Configuração central: caminhos, modelos, modo dummy e a data de "hoje".

As chaves ficam em `.env` (fora do git). Todo caminho aceita override por
variável de ambiente `HOSPEDAGEM_<NOME>`, o que os testes usam para isolar estado.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "data"

load_dotenv(RAIZ / ".env", override=False)

MODELO_CHAT = "gpt-4o-mini"
MODELO_EMBEDDINGS = "text-embedding-3-small"

_CAMINHOS_PADRAO = {
    "CAMINHO_DB": DADOS / "hospedagem.sqlite",
    "CAMINHO_INDICE_DOCS": DADOS / "faiss_index",
    "CAMINHO_INDICE_MEMORIA": DADOS / "memoria",
    "CAMINHO_CHECKPOINT": DADOS / "checkpoints.sqlite",
    "CAMINHO_FIXTURES": DADOS / "fixtures",
    "CAMINHO_DOCS": DADOS / "docs",
}

_INDICES_VETORIAIS = ("CAMINHO_INDICE_DOCS", "CAMINHO_INDICE_MEMORIA")

IMOVEL = {
    "nome": "Casa Maré Alta",
    "cidade": "Ubatuba-SP",
    "latitude": -23.4336,
    "longitude": -45.0838,
    "capacidade": 6,
    "diaria_base": 450.00,
    "checkin_hora": "15:00",
    "checkout_hora": "11:00",
    "desconto_semanal": 0.10,
    "noites_para_desconto": 7,
}


def caminho(nome: str) -> Path:
    """Devolve o caminho configurado, respeitando o override `HOSPEDAGEM_<nome>`."""
    valor = os.environ.get(f"HOSPEDAGEM_{nome}")
    if valor:
        return Path(valor)
    padrao = _CAMINHOS_PADRAO[nome]
    # Índices vetoriais dependem da dimensão dos embeddings: o modo dummy usa pastas próprias.
    if nome in _INDICES_VETORIAIS and modo_dummy():
        return padrao.with_name(padrao.name + "_dummy")
    return padrao


def modo_dummy() -> bool:
    """Liga quando `HOSPEDAGEM_DUMMY=1` ou quando não há chave da OpenAI."""
    if os.environ.get("HOSPEDAGEM_DUMMY", "").strip() == "1":
        return True
    return not os.environ.get("OPENAI_API_KEY", "").strip()


def hoje() -> date:
    """Data corrente; fixável por `HOSPEDAGEM_HOJE=AAAA-MM-DD` (testes e avaliação)."""
    valor = os.environ.get("HOSPEDAGEM_HOJE", "").strip()
    return date.fromisoformat(valor) if valor else date.today()
