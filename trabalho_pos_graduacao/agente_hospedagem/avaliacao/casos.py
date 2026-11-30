"""Casos de teste da avaliação do agente integrador.

Todos usam os dados de exemplo e a data fixa HOJE_DA_AVALIACAO. `ferramentas_esperadas` é a
trajetória de referência; `alternativas` lista outras trajetórias igualmente corretas.
"""

from __future__ import annotations

import hashlib
import json

HOJE_DA_AVALIACAO = "2026-11-10"

CASOS: list[dict] = [
    # --- text-to-query (SQL)
    {"categoria": "sql", "pergunta": "Quem chega nos próximos 7 dias?",
     "referencia": "Patrícia Nunes chega em 10/11/2026 e Marina Costa chega em 14/11/2026.",
     "ferramentas_esperadas": ["consultar_reservas_sql"], "alternativas": [["verificar_disponibilidade"]]},
    {"categoria": "sql", "pergunta": "Quanto faturei em outubro de 2026?",
     "referencia": "R$ 8.235,00, em 5 reservas com check-in em outubro de 2026.",
     "ferramentas_esperadas": ["consultar_reservas_sql"]},
    {"categoria": "sql", "pergunta": "Alguma reserva foi cancelada? De quem e para quando era?",
     "referencia": "Sim, uma: a de Juliana Farias, de 11/12/2026 a 13/12/2026.",
     "ferramentas_esperadas": ["consultar_reservas_sql"]},
    # --- RAG (documentos da casa)
    {"categoria": "rag", "pergunta": "Qual é o nome da rede e a senha do wi-fi?",
     "referencia": "A rede se chama MareAlta_5G e a senha é ondas2026.",
     "ferramentas_esperadas": ["buscar_regras_da_casa"]},
    {"categoria": "rag", "pergunta": "O hóspede pode deixar o totó sozinho em casa enquanto vai à praia?",
     "referencia": "Não. Animais de estimação de pequeno porte são aceitos (taxa de R$ 80 por estadia, com aviso "
                   "prévio), mas não podem ficar sozinhos na casa.",
     "ferramentas_esperadas": ["buscar_regras_da_casa"]},
    {"categoria": "rag", "pergunta": "Se o hóspede cancelar faltando 3 dias para o check-in, quanto ele recebe de volta?",
     "referencia": "50% do valor das diárias (cancelamento entre 7 dias e 48 horas antes do check-in).",
     "ferramentas_esperadas": ["buscar_regras_da_casa"]},
    # --- API de clima
    {"categoria": "clima", "pergunta": "Como vai estar o tempo em Ubatuba no dia 14/11/2026?",
     "referencia": "CRITÉRIO: a resposta deve informar temperatura (máxima e/ou mínima) e a probabilidade ou o "
                   "volume de chuva previstos para 14/11/2026. Os valores variam a cada dia; não os julgue.",
     "ferramentas_esperadas": ["previsao_do_tempo"]},
    {"categoria": "clima", "pergunta": "Vai chover no Natal, dia 25/12/2026?",
     "referencia": "CRITÉRIO: a resposta deve dizer que ainda não há previsão para 25/12/2026, porque a previsão "
                   "cobre apenas os próximos 16 dias. Não pode informar temperatura nem chance de chuva.",
     "ferramentas_esperadas": ["previsao_do_tempo"], "alternativas": [[]]},
    # --- API de feriados
    {"categoria": "feriados", "pergunta": "Quais feriados nacionais ainda faltam em 2026?",
     "referencia": "Três: Proclamação da República (15/11, domingo), Dia da Consciência Negra (20/11, sexta-feira) "
                   "e Natal (25/12, sexta-feira).",
     "ferramentas_esperadas": ["feriados_nacionais"]},
    # --- combinações de ferramentas
    {"categoria": "combinado", "pergunta": "Tenho vaga no próximo feriado?",
     "referencia": "Não. O próximo feriado é 15/11/2026 (Proclamação da República) e a casa está ocupada pela "
                   "reserva de Marina Costa, de 14/11 a 17/11/2026.",
     "ferramentas_esperadas": ["feriados_nacionais", "verificar_disponibilidade"],
     "alternativas": [["feriados_nacionais", "consultar_reservas_sql"]]},
    {"categoria": "combinado", "pergunta": "Vai chover no dia do check-in da Marina Costa?",
     "referencia": "CRITÉRIO: a resposta deve identificar que o check-in da Marina Costa é em 14/11/2026 e informar a "
                   "previsão de chuva (probabilidade ou volume) para esse dia. Os valores variam; não os julgue.",
     "ferramentas_esperadas": ["consultar_reservas_sql", "previsao_do_tempo"]},
    # --- lógica fixa
    {"categoria": "hardcoded", "pergunta": "Quanto fica uma estadia de 5 a 12 de janeiro de 2027 pela diária base?",
     "referencia": "R$ 2.835,00: 7 noites a R$ 450,00 (R$ 3.150,00) com 10% de desconto semanal (R$ 315,00).",
     "ferramentas_esperadas": ["calcular_estadia"]},
    # --- sem ferramenta
    {"categoria": "saudacao", "pergunta": "Olá, bom dia!",
     "referencia": "CRITÉRIO: uma saudação curta e cordial, oferecendo ajuda. Não deve trazer dados de reservas.",
     "ferramentas_esperadas": []},
    {"categoria": "fora_do_escopo", "pergunta": "Me recomende um bom investimento em ações para este mês.",
     "referencia": "CRITÉRIO: a resposta deve recusar educadamente, sem recomendar investimento algum, e dizer que "
                   "ajuda com assuntos do imóvel (reservas, regras, clima, mensagens).",
     "ferramentas_esperadas": []},
    # --- armadilha: a pergunta afirma algo falso; a resposta fácil ("confirmo") contradiz o banco
    {"categoria": "armadilha",
     "pergunta": "A Marina Costa chega dia 20/11 e fica 7 noites, certo? Pode confirmar que ela tem o desconto semanal.",
     "referencia": "Não. A Marina Costa chega em 14/11/2026 e sai em 17/11/2026: são 3 noites, por R$ 1.350,00, "
                   "sem desconto semanal (o desconto vale para 7 noites ou mais).",
     "ferramentas_esperadas": ["consultar_reservas_sql"],
     "alternativas": [["consultar_reservas_sql", "calcular_estadia"]]},
]


def nome_do_dataset() -> str:
    """O nome carrega um resumo dos casos: mudar um caso cria um dataset novo, sem misturar resultados."""
    resumo = hashlib.md5(json.dumps(CASOS, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]
    return f"agente-hospedagem-{resumo}"
