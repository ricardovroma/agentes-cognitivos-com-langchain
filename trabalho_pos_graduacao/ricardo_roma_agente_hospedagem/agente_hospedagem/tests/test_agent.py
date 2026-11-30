from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from hospedagem_agente import agent


def test_todas_as_ferramentas_sao_nove():
    nomes = [t.name for t in agent.TODAS_AS_FERRAMENTAS]
    assert len(nomes) == len(set(nomes)) == 9


def test_extrair_trajetoria_casa_chamada_e_saida():
    mensagens = [
        HumanMessage("antiga"),
        AIMessage("", tool_calls=[{"name": "a", "args": {"x": 1}, "id": "1"}]),
        ToolMessage("saida antiga", tool_call_id="1"),
        AIMessage("resposta antiga"),
        HumanMessage("nova"),
        AIMessage("", tool_calls=[{"name": "b", "args": {"y": 2}, "id": "2"}, {"name": "c", "args": {}, "id": "3"}]),
        ToolMessage("saida c", tool_call_id="3"),
        ToolMessage("saida b", tool_call_id="2"),
        AIMessage("resposta nova"),
    ]
    trajetoria = agent.extrair_trajetoria(mensagens, desde=5)
    assert [(c.nome, c.argumentos, c.saida) for c in trajetoria] == [("b", {"y": 2}, "saida b"), ("c", {}, "saida c")]
    assert len(agent.extrair_trajetoria(mensagens)) == 3


def test_agente_chama_ferramenta_e_responde():
    texto, trajetoria = agent.conversar(agent.criar_agente(), "Quais são os próximos feriados?", "s1")
    assert [c.nome for c in trajetoria] == ["feriados_nacionais"]
    assert "Proclamação da República" in trajetoria[0].saida and "Proclamação da República" in texto


def test_agente_sem_ferramenta_para_saudacao():
    texto, trajetoria = agent.conversar(agent.criar_agente(), "Olá, bom dia!", "s1")
    assert trajetoria == [] and texto


def test_memoria_de_sessao_persiste_entre_turnos():
    ag = agent.criar_agente()
    agent.conversar(ag, "Olá, bom dia!", "s1")
    agent.conversar(ag, "Quais são os próximos feriados?", "s1")
    humanas = [m.content for m in agent.mensagens_da_sessao(ag, "s1") if m.type == "human"]
    assert humanas == ["Olá, bom dia!", "Quais são os próximos feriados?"]


def test_sessoes_diferentes_nao_se_misturam():
    ag = agent.criar_agente()
    agent.conversar(ag, "Olá, bom dia!", "s1")
    agent.conversar(ag, "Quais são os próximos feriados?", "s2")
    assert [m.content for m in agent.mensagens_da_sessao(ag, "s2") if m.type == "human"] == ["Quais são os próximos feriados?"]
    assert agent.mensagens_da_sessao(ag, "nunca_usada") == []


def test_trajetoria_so_do_turno_atual():
    ag = agent.criar_agente()
    agent.conversar(ag, "Quais são os próximos feriados?", "s1")
    _, trajetoria = agent.conversar(ag, "Olá, bom dia!", "s1")
    assert trajetoria == []


def test_checkpointer_em_disco_sobrevive_a_novo_agente():
    agent.conversar(agent.criar_agente(checkpointer=agent.obter_checkpointer_em_disco()), "Olá, bom dia!", "s1")
    outro = agent.criar_agente(checkpointer=agent.obter_checkpointer_em_disco())
    assert [m.content for m in agent.mensagens_da_sessao(outro, "s1") if m.type == "human"] == ["Olá, bom dia!"]


def test_texto_final_sem_linha_de_raciocinio():
    assert agent.limpar_resposta("Raciocínio: vou consultar.\nA Marina chega dia 14.") == "A Marina chega dia 14."
    assert agent.limpar_resposta("Sem raciocínio aqui.") == "Sem raciocínio aqui."


def test_agente_sem_checkpointer_nao_guarda_historico():
    ag = agent.criar_agente(checkpointer=False)
    saida = ag.invoke({"messages": [HumanMessage("Olá, bom dia!")]})
    assert saida["messages"][-1].type == "ai" and ag.checkpointer is None
