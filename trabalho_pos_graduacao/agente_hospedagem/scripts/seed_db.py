"""Cria o banco com dados de exemplo. Idempotente: apaga e recria tudo.

Uso: uv run python scripts/seed_db.py
"""

from hospedagem_agente import config, db
from hospedagem_agente.exemplo import BLOQUEIOS, DATA_REFERENCIA, HOSPEDES, RESERVAS, popular  # noqa: F401

if __name__ == "__main__":
    popular()
    print(f"Banco criado em {config.caminho('CAMINHO_DB')}: "
          f"{len(db.listar_hospedes())} hóspedes, {len(db.listar_reservas())} reservas, "
          f"{len(db.listar_bloqueios())} bloqueio(s).")
