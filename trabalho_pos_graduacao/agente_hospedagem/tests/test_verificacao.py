import pytest

from hospedagem_agente import agent, verificacao
from hospedagem_agente.agent import ChamadaFerramenta
from hospedagem_agente.verificacao import Afirmacao, Parecer

OK = Parecer(afirmacoes=[Afirmacao(texto="Marina chega dia 14", rotulo="sustentada", evidencia="checkin: 2026-11-14")],
             coerente=True, problemas_logicos=[])
CONTRADITO = Parecer(afirmacoes=[Afirmacao(texto="Marina chega dia 20", rotulo="contradita", evidencia="checkin: 2026-11-14")],
                     coerente=True, problemas_logicos=[])
INCOERENTE = Parecer(afirmacoes=[Afirmacao(texto="São 3 noites", rotulo="sustentada", evidencia="3 noites")],
                     coerente=False, problemas_logicos=["3 noites não dão direito ao desconto semanal"])
NEUTRO = Parecer(afirmacoes=[Afirmacao(texto="Boa estadia!", rotulo="neutra", evidencia=None)], coerente=True, problemas_logicos=[])
CHAMADA = ChamadaFerramenta(nome="consultar_reservas_sql", argumentos={"pergunta": "x"}, saida="checkin: 2026-11-14")


def test_parecer_aprovado_sem_contradicao():
    assert OK.aprovado is True and NEUTRO.aprovado is True


def test_parecer_reprovado_com_contradicao():
    assert CONTRADITO.aprovado is False
    assert "Marina chega dia 20" in CONTRADITO.resumo() and "checkin: 2026-11-14" in CONTRADITO.resumo()


def test_parecer_reprovado_se_incoerente():
    assert INCOERENTE.aprovado is False
    assert "desconto semanal" in INCOERENTE.resumo()


def test_resumo_de_parecer_aprovado():
    assert OK.resumo() == "1 afirmação sustentada, 0 contradita(s), 0 neutra(s); coerente."


def test_verificar_sem_evidencia_nao_chama_modelo(monkeypatch):
    monkeypatch.setattr(hospedagem_agente.modelos, "obter_chat", lambda *a, **k: pytest.fail("não deveria chamar o modelo"))
    parecer = verificacao.verificar("qualquer resposta", [])
    assert parecer.aprovado and parecer.afirmacoes == []


def test_verificar_no_dummy_devolve_parecer():
    assert isinstance(verificacao.verificar("A Marina chega dia 14.", ["checkin: 2026-11-14"]), Parecer)


class Dubles:
    """Substitui conversar() e verificar() por roteiros, registrando as chamadas."""

    def __init__(self, monkeypatch, turnos, pareceres):
        self.turnos, self.pareceres = list(turnos), list(pareceres)
        self.perguntas, self.verificadas = [], []
        monkeypatch.setattr(agent, "conversar", self._conversar)
        monkeypatch.setattr(verificacao, "verificar", self._verificar)

    def _conversar(self, agente, pergunta, sessao, callbacks=None):
        self.perguntas.append(pergunta)
        return self.turnos.pop(0)

    def _verificar(self, resposta, evidencias):
        self.verificadas.append((resposta, list(evidencias)))
        return self.pareceres.pop(0)


def test_responder_sem_ferramenta_pula_verificacao(monkeypatch):
    d = Dubles(monkeypatch, [("Olá!", [])], [])
    r = agent.responder("oi", "s", agente=object())
    assert (r.texto, r.ferramentas, r.parecer, r.refeita) == ("Olá!", [], None, False) and d.verificadas == []


def test_responder_aprovada_nao_refaz(monkeypatch):
    d = Dubles(monkeypatch, [("Marina chega dia 14.", [CHAMADA])], [OK])
    r = agent.responder("quando a Marina chega?", "s", agente=object())
    assert r.texto == "Marina chega dia 14." and r.parecer == OK and r.refeita is False
    assert d.verificadas == [("Marina chega dia 14.", ["checkin: 2026-11-14"])] and len(d.perguntas) == 1


def test_responder_reprovada_refaz_uma_vez(monkeypatch):
    d = Dubles(monkeypatch, [("Marina chega dia 20.", [CHAMADA]), ("Marina chega dia 14.", [])], [CONTRADITO, OK])
    r = agent.responder("quando a Marina chega?", "s", agente=object())
    assert r.texto == "Marina chega dia 14." and r.refeita is True and r.parecer == OK
    assert len(d.perguntas) == 2 and "Marina chega dia 20" in d.perguntas[1]
    assert d.verificadas[1] == ("Marina chega dia 14.", ["checkin: 2026-11-14"])
    assert [c.nome for c in r.ferramentas] == ["consultar_reservas_sql"]


def test_responder_refeita_soma_evidencias_novas(monkeypatch):
    nova = ChamadaFerramenta(nome="calcular_estadia", argumentos={}, saida="Total: R$ 1.350,00")
    d = Dubles(monkeypatch, [("errada", [CHAMADA]), ("certa", [nova])], [CONTRADITO, OK])
    r = agent.responder("x", "s", agente=object())
    assert d.verificadas[1][1] == ["checkin: 2026-11-14", "Total: R$ 1.350,00"]
    assert [c.nome for c in r.ferramentas] == ["consultar_reservas_sql", "calcular_estadia"]


def test_responder_reprovada_duas_vezes_poe_aviso(monkeypatch):
    d = Dubles(monkeypatch, [("errada 1", [CHAMADA]), ("errada 2", [])], [CONTRADITO, CONTRADITO])
    r = agent.responder("x", "s", agente=object())
    assert r.texto == "errada 2\n\n" + agent.AVISO_NAO_VERIFICADA and r.refeita is True and r.parecer == CONTRADITO
    assert len(d.perguntas) == 2


def test_responder_verificacao_desligada(monkeypatch):
    d = Dubles(monkeypatch, [("Marina chega dia 20.", [CHAMADA])], [])
    r = agent.responder("x", "s", agente=object(), verificar_resposta=False)
    assert r.parecer is None and r.refeita is False and d.verificadas == []


def test_responder_falha_do_verificador_nao_derruba_a_resposta(monkeypatch):
    Dubles(monkeypatch, [("Marina chega dia 14.", [CHAMADA])], [])
    monkeypatch.setattr(verificacao, "verificar", lambda *a: (_ for _ in ()).throw(RuntimeError("fora do ar")))
    r = agent.responder("x", "s", agente=object())
    assert r.texto.startswith("Marina chega dia 14.") and agent.AVISO_VERIFICADOR_INDISPONIVEL in r.texto and r.parecer is None


def test_responder_de_ponta_a_ponta_no_dummy():
    r = agent.responder("Quais são os próximos feriados?", "s", agente=agent.criar_agente())
    assert [c.nome for c in r.ferramentas] == ["feriados_nacionais"] and isinstance(r.parecer, Parecer)


def test_resumo_no_plural():
    dois = Parecer(afirmacoes=[OK.afirmacoes[0], OK.afirmacoes[0]], coerente=True, problemas_logicos=[])
    assert dois.resumo() == "2 afirmações sustentadas, 0 contradita(s), 0 neutra(s); coerente."


def test_reunir_evidencias_exclui_rascunhos_e_inclui_turnos_anteriores():
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    mensagens = [
        HumanMessage("pode levar cachorro?"),
        ToolMessage("Animais de pequeno porte são bem-vindos", tool_call_id="1", name="buscar_regras_da_casa"),
        AIMessage("Pode."),
        HumanMessage("escreva a mensagem"),
        ToolMessage("Olá! Não aceitamos animais. (rascunho — não enviado)", tool_call_id="2", name="redigir_mensagem_hospede"),
        ToolMessage("Lembrança salva (semantica): x", tool_call_id="3", name="salvar_lembranca"),
        AIMessage("Aqui está."),
    ]
    assert agent.reunir_evidencias(mensagens) == ["Animais de pequeno porte são bem-vindos"]


def test_reunir_evidencias_limita_as_mais_recentes():
    from langchain_core.messages import ToolMessage

    mensagens = [ToolMessage(f"saida {i}", tool_call_id=str(i), name="consultar_reservas_sql") for i in range(20)]
    evidencias = agent.reunir_evidencias(mensagens)
    assert len(evidencias) == agent.MAX_EVIDENCIAS and evidencias[-1] == "saida 19"


def test_responder_verifica_rascunho_contra_consultas_anteriores(monkeypatch):
    """Um rascunho que contradiz uma regra consultada em turno anterior precisa ser reprovado."""
    from langchain_core.messages import ToolMessage

    rascunho = ChamadaFerramenta(nome="redigir_mensagem_hospede", argumentos={}, saida="Não aceitamos animais.")
    d = Dubles(monkeypatch, [("Não aceitamos animais.", [rascunho]), ("Aceitamos animais pequenos.", [rascunho])], [CONTRADITO, OK])
    sessao = [ToolMessage("Animais de pequeno porte são bem-vindos", tool_call_id="1", name="buscar_regras_da_casa"),
              ToolMessage("Não aceitamos animais.", tool_call_id="2", name="redigir_mensagem_hospede")]
    monkeypatch.setattr(agent, "mensagens_da_sessao", lambda agente, s: sessao)
    r = agent.responder("escreva a mensagem", "s", agente=object())
    assert d.verificadas[0] == ("Não aceitamos animais.", ["Animais de pequeno porte são bem-vindos"])
    assert r.refeita is True


def test_ferramenta_de_mensagem_recebe_os_fatos():
    from hospedagem_agente.tools import mensagem

    assert "informacoes" in mensagem.redigir_mensagem_hospede.args
    assert "informacoes" in mensagem.PROMPT_MENSAGEM.input_variables
