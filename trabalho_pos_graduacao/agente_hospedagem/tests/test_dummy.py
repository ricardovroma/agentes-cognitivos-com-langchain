import math

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from pydantic import BaseModel

from hospedagem_agente import dummy, modelos
from hospedagem_agente.dummy import ChatDummy, EmbeddingsDummy


def _cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b) or 1)


@tool
def feriados_nacionais(ano: int) -> str:
    """Lista feriados."""
    return "15/11 Proclamação da República"


def test_embeddings_deterministicos():
    e = EmbeddingsDummy()
    assert e.embed_query("senha do wifi") == EmbeddingsDummy().embed_query("senha do wifi")
    assert len(e.embed_query("x")) == 256
    assert len(e.embed_documents(["a b", "c d"])) == 2


def test_embeddings_textos_parecidos_mais_proximos():
    e = EmbeddingsDummy()
    base = e.embed_query("pode levar cachorro")
    assert _cos(base, e.embed_query("cachorro permitido")) > _cos(base, e.embed_query("senha do wifi"))


def test_embeddings_ignora_acento_e_caixa():
    e = EmbeddingsDummy()
    assert e.embed_query("Período de REPOUSO") == e.embed_query("periodo de repouso")


def test_chat_dummy_chama_ferramenta_por_palavra_chave():
    modelo = ChatDummy().bind_tools([feriados_nacionais])
    resposta = modelo.invoke([HumanMessage("Quais os próximos feriados?")])
    assert [c["name"] for c in resposta.tool_calls] == ["feriados_nacionais"]
    assert resposta.tool_calls[0]["args"] == {"ano": 2026}


def test_chat_dummy_nao_chama_ferramenta_desligada():
    resposta = ChatDummy().invoke([HumanMessage("Quais os próximos feriados?")])
    assert resposta.tool_calls == []
    assert resposta.content == dummy.RESPOSTA_PADRAO


def test_chat_dummy_responde_apos_tool_message():
    modelo = ChatDummy().bind_tools([feriados_nacionais])
    resposta = modelo.invoke([
        HumanMessage("Quais os próximos feriados?"),
        AIMessage("", tool_calls=[{"name": "feriados_nacionais", "args": {"ano": 2026}, "id": "c1"}]),
        ToolMessage("15/11 Proclamação da República", tool_call_id="c1"),
    ])
    assert resposta.tool_calls == []
    assert "Proclamação da República" in resposta.content


def test_chat_dummy_sem_palavra_chave_resposta_padrao():
    modelo = ChatDummy().bind_tools([feriados_nacionais])
    assert modelo.invoke([HumanMessage("Olá, bom dia!")]).content == dummy.RESPOSTA_PADRAO


class Exemplo(BaseModel):
    campo_alfa: str
    campo_beta: int


def test_structured_output_devolve_exemplo_registrado():
    dummy.registrar_exemplo(Exemplo(campo_alfa="a", campo_beta=2))
    saida = ChatDummy().with_structured_output(Exemplo).invoke("qualquer coisa")
    assert saida == Exemplo(campo_alfa="a", campo_beta=2)


def test_structured_output_sem_exemplo_cita_schema():
    class NaoRegistrado(BaseModel):
        x: int

    with pytest.raises(KeyError, match="NaoRegistrado"):
        ChatDummy().with_structured_output(NaoRegistrado)


def test_chat_dummy_emite_json_quando_prompt_pede_campos_de_um_exemplo():
    dummy.registrar_exemplo(Exemplo(campo_alfa="a", campo_beta=2))
    prompt = 'Responda em JSON com as chaves "campo_alfa" e "campo_beta".'
    resposta = ChatDummy().invoke([HumanMessage(prompt)])
    assert Exemplo.model_validate_json(resposta.content) == Exemplo(campo_alfa="a", campo_beta=2)


def test_obter_chat_respeita_modo_dummy(monkeypatch):
    assert isinstance(modelos.obter_chat(), ChatDummy)
    assert isinstance(modelos.obter_embeddings(), EmbeddingsDummy)
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "0")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    assert type(modelos.obter_chat()).__name__ == "ChatOpenAI"
    assert type(modelos.obter_embeddings()).__name__ == "OpenAIEmbeddings"


def test_carregar_fixture_inexistente_erro_claro():
    with pytest.raises(FileNotFoundError, match="nao_existe"):
        dummy.carregar_fixture("nao_existe")
