from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from hospedagem_agente import config, memory, tools
from hospedagem_agente.memory import MemoriaLongoPrazo
from hospedagem_agente.tools import lembrancas


def test_memoria_inexistente_comeca_vazia():
    m = MemoriaLongoPrazo()
    assert m.listar() == []
    assert not config.caminho("CAMINHO_INDICE_MEMORIA").exists()


def test_buscar_em_memoria_vazia():
    assert MemoriaLongoPrazo().buscar("qualquer coisa") == []


def test_salvar_persiste_entre_instancias():
    salva = MemoriaLongoPrazo().salvar("O João sempre pede check-in antecipado", "semantica")
    outra = MemoriaLongoPrazo()
    assert [l.texto for l in outra.listar()] == ["O João sempre pede check-in antecipado"]
    assert outra.listar()[0].id == salva.id and salva.tipo == "semantica" and salva.criada_em == "2026-11-10"


def test_buscar_por_similaridade():
    m = MemoriaLongoPrazo()
    m.salvar("O João sempre pede check-in antecipado", "semantica")
    m.salvar("Prefiro mensagens em tom informal", "semantica")
    m.salvar("Em outubro combinamos desconto para estadias longas", "episodica")
    assert m.buscar("check-in do João", k=1)[0].texto == "O João sempre pede check-in antecipado"


def test_salvar_texto_repetido_nao_duplica():
    m = MemoriaLongoPrazo()
    a = m.salvar("Prefiro tom informal", "semantica")
    b = m.salvar("Prefiro tom informal", "semantica")
    assert a.id == b.id and len(m.listar()) == 1


def test_apagar_remove():
    m = MemoriaLongoPrazo()
    a = m.salvar("fato um sobre a casa", "semantica")
    m.salvar("fato dois sobre hóspedes", "semantica")
    m.apagar(a.id)
    assert [l.texto for l in MemoriaLongoPrazo().listar()] == ["fato dois sobre hóspedes"]


def test_apagar_a_ultima_deixa_memoria_vazia():
    m = MemoriaLongoPrazo()
    m.apagar(m.salvar("único fato", "semantica").id)
    assert MemoriaLongoPrazo().listar() == [] and MemoriaLongoPrazo().buscar("fato") == []


def test_tipo_invalido_vira_semantica():
    assert MemoriaLongoPrazo().salvar("algo", "qualquer").tipo == "semantica"


def test_aparar_mantem_sistema_e_ultimas():
    mensagens = [SystemMessage("regras")]
    for i in range(200):
        mensagens += [HumanMessage(f"pergunta {i} " + "palavra " * 40), AIMessage(f"resposta {i} " + "palavra " * 40)]
    aparadas = memory.aparar(mensagens)
    assert len(aparadas) < len(mensagens)
    assert isinstance(aparadas[0], SystemMessage) and isinstance(aparadas[1], HumanMessage)
    assert aparadas[-1].content.startswith("resposta 199")


def test_aparar_conversa_curta_nao_muda():
    mensagens = [SystemMessage("regras"), HumanMessage("oi"), AIMessage("olá")]
    assert memory.aparar(mensagens) == mensagens


def test_registrar_episodio_curto_devolve_none():
    assert memory.registrar_episodio([HumanMessage("oi"), AIMessage("olá")]) is None
    assert memory.obter_memoria().listar() == []


def test_registrar_episodio_salva_resumo_episodico():
    conversa = [HumanMessage("a"), AIMessage("b"), HumanMessage("c"), AIMessage("d")]
    lembranca = memory.registrar_episodio(conversa)
    assert lembranca.tipo == "episodica" and lembranca.texto.startswith("Conversa de 10/11/2026:")


def test_ferramenta_buscar_vazia_mensagem():
    assert lembrancas.buscar_lembrancas.invoke({"consulta": "João"}) == "Nenhuma lembrança encontrada."


def test_ferramentas_salvar_e_buscar():
    saida = lembrancas.salvar_lembranca.invoke({"texto": "O João sempre pede check-in antecipado"})
    assert "Lembrança salva" in saida
    assert "check-in antecipado" in lembrancas.buscar_lembrancas.invoke({"consulta": "João"})


def test_catalogo_inclui_memoria():
    assert {t.name for t in tools.FERRAMENTAS_MEMORIA} == {"salvar_lembranca", "buscar_lembrancas"}
    assert tools.CATALOGO["salvar_lembranca"]["tipo"] == "memoria"
    assert len(tools.CATALOGO) == 9


def test_montar_contexto_combina_resumo_janela_e_lembrancas():
    memory.obter_memoria().salvar("O João sempre pede check-in antecipado", "semantica")
    historico = [SystemMessage("Você é o Maré.")]
    for i in range(20):
        historico += [HumanMessage(f"pergunta {i}"), AIMessage(f"resposta {i}")]
    contexto = memory.montar_contexto(historico, "check-in do João")
    assert contexto[0].type == "system" and contexto[0].content.startswith("Você é o Maré.")
    assert "Resumo da conversa até aqui" in contexto[0].content
    assert "O João sempre pede check-in antecipado" in contexto[0].content
    assert len(contexto) == 1 + memory.MENSAGENS_PARA_RESUMIR
    assert contexto[-1].content == "resposta 19" and contexto[1].content == "pergunta 14"


def test_montar_contexto_conversa_curta_sem_resumo():
    historico = [SystemMessage("Você é o Maré."), HumanMessage("oi"), AIMessage("olá")]
    contexto = memory.montar_contexto(historico, "oi")
    assert "Resumo da conversa" not in contexto[0].content and len(contexto) == 3


def test_salvar_em_paralelo_nao_perde_lembrancas():
    """O agente executa chamadas de ferramenta em paralelo: duas gravações simultâneas precisam persistir."""
    from concurrent.futures import ThreadPoolExecutor

    m = memory.obter_memoria()
    textos = [f"fato número {i} sobre a casa e os hóspedes" for i in range(12)]
    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(lambda t: m.salvar(t, "semantica"), textos))
    assert sorted(l.texto for l in MemoriaLongoPrazo().listar()) == sorted(textos)


def test_busca_avisa_que_cada_lembranca_vale_para_quem_ela_cita():
    lembrancas.salvar_lembranca.invoke({"texto": "O anfitrião prefere mensagens em tom informal"})
    saida = lembrancas.buscar_lembrancas.invoke({"consulta": "João Pereira"})
    assert saida.splitlines()[0] == lembrancas.CABECALHO and "cada uma vale só para quem ela cita" in saida
