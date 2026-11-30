"""Confere o text-to-query com perguntas reais e resultados esperados (execução com o modelo real)."""

import os
import sys

os.environ.setdefault("HOSPEDAGEM_HOJE", "2026-11-10")
os.environ.setdefault("LANGSMITH_TRACING", "false")
from hospedagem_agente.tools.sql import consultar_reservas_sql

CASOS = [
    ("Quem chega nos próximos 7 dias?", ["Patrícia Nunes", "Marina Costa"]),
    ("Quem chega essa semana?", ["Marina Costa"]),
    ("Quanto faturei em outubro de 2026?", ["8235"]),
    ("Quando a Marina chega?", ["2026-11-14"]),
    ("Quantas pessoas vêm na reserva da Marina Costa?", ["3"]),
    ("Quem está hospedado hoje?", ["Patrícia Nunes"]),
    ("Quantas vezes o João Pereira já se hospedou ou vai se hospedar?", ["2"]),
    ("Alguma reserva foi cancelada?", ["Juliana Farias"]),
    ("Qual a próxima reserva depois da Marina?", ["João Pereira"]),
    ("Tem algum bloqueio no calendário?", ["manutenção"]),
    ("Quais reservas de dezembro vieram pelo Airbnb?", ["Sofia Martínez", "Bruno Teixeira", "Helena Ribeiro"]),
    ("Qual foi a estadia mais longa até hoje?", ["7"]),
]

falhas = 0
for pergunta, esperados in CASOS:
    saida = consultar_reservas_sql.invoke({"pergunta": pergunta})
    ok = all(e in saida for e in esperados)
    falhas += not ok
    print(("OK   " if ok else "FALHA"), pergunta)
    if not ok or "-v" in sys.argv:
        print("     ", saida.replace("\n", "\n      ")[:700])
print(f"\n{len(CASOS) - falhas}/{len(CASOS)} corretas")
