from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from hospedagem_agente.exibir import formatar_ciclo


def test_formatar_ciclo_mostra_acao_observacao_e_resposta():
    texto = formatar_ciclo([
        HumanMessage("Tem feriado?"),
        AIMessage("", tool_calls=[{"name": "feriados_nacionais", "args": {"ano": 2026}, "id": "1"}]),
        ToolMessage("15/11 República", tool_call_id="1", name="feriados_nacionais"),
        AIMessage("Sim, dia 15/11."),
    ])
    linhas = texto.splitlines()
    assert linhas[0] == "Pergunta: Tem feriado?"
    assert linhas[1] == "  Ação 1: feriados_nacionais({'ano': 2026})"
    assert linhas[2] == "  Observação 1: 15/11 República"
    assert linhas[3] == "Resposta: Sim, dia 15/11."


def test_formatar_ciclo_corta_observacao_longa():
    texto = formatar_ciclo([HumanMessage("x"),
                            AIMessage("", tool_calls=[{"name": "t", "args": {}, "id": "1"}]),
                            ToolMessage("a" * 1000, tool_call_id="1")], limite=50)
    assert "a" * 50 + "…" in texto and "a" * 51 not in texto
