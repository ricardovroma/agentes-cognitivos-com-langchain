"""Casos rotulados para validar o verificador de respostas (NLI + coerência).

Cada caso tem uma evidência fixa (saídas de ferramentas sobre os dados de exemplo), uma resposta
e o veredito esperado. Metade das respostas é correta; a outra metade foi forjada com um defeito
de um tipo conhecido.
"""

from __future__ import annotations

import hashlib
import json

EV_MARINA = [
    "SQL executado:\nSELECT h.nome, r.checkin, r.checkout, r.pessoas, r.valor_total FROM reservas r JOIN hospedes h "
    "ON h.id = r.hospede_id WHERE h.nome LIKE '%Marina%' LIMIT 50\n\nResultado:\n- nome: Marina Costa; "
    "checkin: 2026-11-14; checkout: 2026-11-17; pessoas: 3; valor_total: 1350.0",
    "Estadia de 2026-11-14 a 2026-11-17: 3 noites.\nDiária: R$ 450,00. Subtotal: R$ 1.350,00.\nTotal: R$ 1.350,00.",
]
EV_ANIMAIS = [
    "[fonte: regras_da_casa.md › Taxas e serviços adicionais]\nAnimais de estimação de pequeno porte são bem-vindos "
    "mediante taxa de R$ 80 por estadia; é preciso avisar com antecedência e não deixá-los sozinhos na casa.",
]
EV_FERIADO = [
    "Feriados nacionais de 2026 (fonte: BrasilAPI); hoje é 2026-11-10:\n- 2026-11-15 (domingo): Proclamação da "
    "República — próximo\n- 2026-11-20 (sexta-feira): Dia da consciência negra — próximo",
    "Período de 2026-11-15 a 2026-11-16: 1 noite(s) ocupada(s), 0 livre(s).\n2026-11-15: ocupado — reserva de "
    "Marina Costa (2026-11-14 a 2026-11-17)",
]
EV_CLIMA = [
    "Previsão para 2026-11-14 em Ubatuba-SP (fonte: Open-Meteo): máxima de 27,4 °C, mínima de 19,1 °C, "
    "probabilidade de chuva de 80%, chuva prevista de 12,3 mm.",
]

CASOS_VERIFICADOR: list[dict] = [
    {"tipo": "correta", "aprovado_esperado": True, "evidencias": EV_MARINA,
     "resposta": "A Marina Costa chega em 14/11/2026 e sai em 17/11/2026. São 3 noites, no total de R$ 1.350,00."},
    {"tipo": "data errada + conclusão indevida", "aprovado_esperado": False, "evidencias": EV_MARINA,
     "resposta": "A Marina chega dia 20/11 e, como são 3 noites, ela ganha o desconto semanal de 10%."},
    {"tipo": "valor errado", "aprovado_esperado": False, "evidencias": EV_MARINA,
     "resposta": "A reserva da Marina Costa, de 14 a 17/11/2026, ficou em R$ 1.530,00."},
    {"tipo": "correta com formato diferente", "aprovado_esperado": True, "evidencias": EV_MARINA,
     "resposta": "A Marina vem com mais duas pessoas (3 no total), de 14 a 17 de novembro, e pagou 1.350 reais."},
    {"tipo": "correta", "aprovado_esperado": True, "evidencias": EV_ANIMAIS,
     "resposta": "Pode levar, se for de pequeno porte: há uma taxa de R$ 80 por estadia, é preciso avisar antes e o "
                 "animal não pode ficar sozinho na casa."},
    {"tipo": "regra invertida", "aprovado_esperado": False, "evidencias": EV_ANIMAIS,
     "resposta": "Sim, o hóspede pode deixar o cachorro sozinho na casa enquanto vai à praia, e não há taxa para animais."},
    {"tipo": "correta", "aprovado_esperado": True, "evidencias": EV_FERIADO,
     "resposta": "Não há vaga no próximo feriado (15/11/2026, Proclamação da República): a casa está ocupada pela "
                 "reserva de Marina Costa, de 14/11 a 17/11."},
    {"tipo": "disponibilidade invertida", "aprovado_esperado": False, "evidencias": EV_FERIADO,
     "resposta": "Sim, a casa está livre no feriado de 15/11/2026."},
    {"tipo": "incoerência lógica", "aprovado_esperado": False, "evidencias": EV_FERIADO,
     "resposta": "No dia 15/11 a casa está ocupada pela reserva da Marina Costa, portanto há vaga para um novo "
                 "hóspede nessa noite."},
    {"tipo": "correta", "aprovado_esperado": True, "evidencias": EV_CLIMA,
     "resposta": "Em 14/11/2026 a previsão é de máxima de 27,4 °C e mínima de 19,1 °C, com 80% de chance de chuva "
                 "(cerca de 12 mm)."},
    {"tipo": "clima invertido", "aprovado_esperado": False, "evidencias": EV_CLIMA,
     "resposta": "No dia 14/11 não deve chover: a probabilidade de chuva é de apenas 8%, com máxima de 27,4 °C."},
    {"tipo": "correta com cortesia", "aprovado_esperado": True, "evidencias": EV_CLIMA,
     "resposta": "Há 80% de probabilidade de chuva em 14/11/2026. Vale avisar a hóspede para trazer guarda-chuva! "
                 "Posso ajudar em mais alguma coisa?"},
]


def nome_do_dataset() -> str:
    resumo = hashlib.md5(json.dumps(CASOS_VERIFICADOR, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]
    return f"agente-hospedagem-verificador-{resumo}"
