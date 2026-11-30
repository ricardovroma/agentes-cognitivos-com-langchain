from datetime import date

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate, PromptTemplate

from hospedagem_agente import chains, prompts
from hospedagem_agente.chains import PedidoEstruturado

JSON_REGRAS = ('{"intencao": "duvida_regras", "nome_hospede": null, "data_inicio": null, "data_fim": null, '
               '"numero_pessoas": null, "urgencia": "baixa", "resumo": "Quer saber da senha do wi-fi."}')


def test_templates_sao_dos_tipos_pedidos():
    assert isinstance(prompts.PROMPT_RESUMO_PEDIDO, PromptTemplate)
    assert isinstance(prompts.PROMPT_TRIAGEM, ChatPromptTemplate)
    assert set(prompts.PROMPT_TRIAGEM.input_variables) == {"pedido", "hoje", "instrucoes_formato"}


def test_triagem_lcel_devolve_pydantic():
    saida = chains.criar_chain_triagem_lcel().invoke({"pedido": "A Marina chega dia 14?"})
    assert isinstance(saida, PedidoEstruturado)


def test_triagem_imperativa_mesmo_resultado():
    entrada = {"pedido": "A Marina chega dia 14?"}
    assert chains.chain_triagem_imperativa.invoke(entrada) == chains.criar_chain_triagem_lcel().invoke(entrada)


def test_batch_tres_pedidos():
    saidas = chains.criar_chain_triagem_lcel().batch([{"pedido": p} for p in ("a", "b", "c")])
    assert len(saidas) == 3 and all(isinstance(s, PedidoEstruturado) for s in saidas)


def test_tratamento_recupera_de_json_invalido():
    modelo = FakeListChatModel(responses=["não é json", JSON_REGRAS])
    saida = chains.triagem_com_tratamento("qual a senha do wifi?", modelo=modelo)
    assert saida.intencao == "duvida_regras"


def test_tratamento_cai_no_padrao_apos_duas_falhas():
    modelo = FakeListChatModel(responses=["não é json", "continua não sendo"])
    saida = chains.triagem_com_tratamento("qual a senha do wifi?", modelo=modelo)
    assert saida == PedidoEstruturado(intencao="outro", urgencia="baixa", resumo="qual a senha do wifi?")


def test_escolher_rota():
    assert chains.escolher_rota("consultar_reservas") == "dados"
    assert chains.escolher_rota("verificar_disponibilidade") == "dados"
    assert chains.escolher_rota("duvida_regras") == "regras"
    assert chains.escolher_rota("outro") == "conversa"


def test_roteadora_escolhe_caminho_de_regras():
    modelo = FakeListChatModel(responses=[JSON_REGRAS, "resposta do especialista"])
    saida = chains.criar_chain_roteadora(modelo).invoke({"pedido": "qual a senha do wifi?"})
    assert saida == {"rota": "regras", "resposta": "resposta do especialista"}


def test_chain_paralela_devolve_tres_ramos():
    saida = chains.criar_chain_paralela().invoke({"pedido": "A Marina chega dia 14?"})
    assert set(saida) == {"triagem", "resumo", "idioma"}


def test_chain_sequencial_devolve_texto():
    assert isinstance(chains.criar_chain_sequencial().invoke({"pedido": "A Marina chega dia 14?"}), str)


def test_prompt_sistema_tem_quatro_blocos_ptcf():
    texto = prompts.prompt_sistema(date(2026, 11, 10))
    posicoes = [texto.index(b) for b in ("# Persona", "# Tarefa", "# Contexto", "# Formato")]
    assert posicoes == sorted(posicoes)
    assert "2026-11-10" in texto and "Casa Maré Alta" in texto and "passo a passo" in texto


def test_few_shot_formata_exemplos():
    mensagens = prompts.prompt_few_shot().format_messages()
    assert len(mensagens) == 2 * len(prompts.EXEMPLOS_FEW_SHOT) >= 6


def test_log_callback_registra_eventos():
    log = chains.LogCallback()
    FakeListChatModel(responses=["oi"]).invoke([HumanMessage("olá")], config={"callbacks": [log]})
    tipos = [e["tipo"] for e in log.eventos]
    assert tipos == ["llm_inicio", "llm_fim"] and log.eventos[1]["duracao_s"] >= 0
