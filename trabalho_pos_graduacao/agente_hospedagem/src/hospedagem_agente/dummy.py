"""Modo dummy: modelo de chat, embeddings e respostas de API falsos e locais.

Serve para rodar notebooks, testes e a aplicação sem credenciais. O modelo não
raciocina: segue um roteiro de palavras-chave. Banco, ferramentas de lógica fixa,
SQL e FAISS continuam rodando de verdade.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from datetime import timedelta
from typing import Any, Callable

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field

from . import config

RESPOSTA_PADRAO = "Olá! Sou o assistente da Casa Maré Alta. (resposta de exemplo — modo dummy)"
MARCA = "(resposta de exemplo — modo dummy)"
MARCA_DADOS = "(dados de exemplo — modo dummy)"

EXEMPLOS_ESTRUTURADOS: dict[str, BaseModel] = {}


def registrar_exemplo(instancia: BaseModel) -> None:
    """Registra a instância que o modo dummy devolve para o schema dela."""
    EXEMPLOS_ESTRUTURADOS[type(instancia).__name__] = instancia


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower()


def carregar_fixture(nome: str) -> Any:
    caminho = config.caminho("CAMINHO_FIXTURES") / f"{nome}.json"
    if not caminho.exists():
        raise FileNotFoundError(f"Fixture '{nome}' não encontrada em {caminho}")
    return json.loads(caminho.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ embeddings
class EmbeddingsDummy(Embeddings):
    """Vetor de 256 posições por hashing de palavras; determinístico e local."""

    dimensoes = 256

    def _vetor(self, texto: str) -> list[float]:
        v = [0.0] * self.dimensoes
        for palavra in re.findall(r"[a-z0-9]{3,}", normalizar(texto)):
            pos = int(hashlib.md5(palavra.encode()).hexdigest(), 16) % self.dimensoes
            v[pos] += 1.0
        norma = math.sqrt(sum(x * x for x in v))
        if norma == 0:
            v[0] = 1.0
            return v
        return [x / norma for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vetor(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vetor(text)


# ------------------------------------------------------------------ roteiro
def _d(dias: int) -> str:
    return (config.hoje() + timedelta(days=dias)).isoformat()


# (palavras-chave já normalizadas, ferramenta, função mensagem -> argumentos). A ordem importa.
ROTEIRO_FERRAMENTAS: list[tuple[tuple[str, ...], str, Callable[[str], dict]]] = [
    (("lembre", "anote", "guarde"), "salvar_lembranca", lambda m: {"texto": m, "tipo": "semantica"}),
    (("o que voce sabe", "voce lembra", "lembranca"), "buscar_lembrancas", lambda m: {"consulta": m}),
    (("feriado",), "feriados_nacionais", lambda m: {"ano": config.hoje().year}),
    (("chover", "chuva", "clima", "previsao", "tempo"), "previsao_do_tempo", lambda m: {"data": _d(4)}),
    (("mensagem", "escreva", "redija"), "redigir_mensagem_hospede",
     lambda m: {"nome_hospede": "Marina Costa", "objetivo": m}),
    (("pet", "cachorro", "regra", "wifi", "wi-fi", "barulho", "festa", "fumar", "cancelamento", "senha"),
     "buscar_regras_da_casa", lambda m: {"pergunta": m}),
    (("quanto fica", "calcul", "orcamento", "diaria"), "calcular_estadia",
     lambda m: {"checkin": _d(4), "checkout": _d(7)}),
    (("vaga", "dispon", "livre"), "verificar_disponibilidade", lambda m: {"inicio": _d(4), "fim": _d(7)}),
    (("quem", "reserva", "hospede", "faturei", "chega"), "consultar_reservas_sql", lambda m: {"pergunta": m}),
]


def _texto(mensagem: BaseMessage) -> str:
    c = mensagem.content
    return c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)


def _json_de_exemplo(texto_do_prompt: str) -> str | None:
    """Se o prompt cita todos os campos de um exemplo registrado, devolve o JSON dele."""
    for exemplo in EXEMPLOS_ESTRUTURADOS.values():
        campos = list(type(exemplo).model_fields)
        if campos and all(f'"{c}"' in texto_do_prompt for c in campos):
            return exemplo.model_dump_json()
    return None


class ChatDummy(BaseChatModel):
    """Modelo de chat falso, guiado por palavras-chave."""

    ferramentas_ligadas: list[str] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "chat-dummy"

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001
        nomes = [getattr(t, "name", None) or (t.get("name") if isinstance(t, dict) else None)
                 or getattr(t, "__name__", "") for t in tools]
        return self.model_copy(update={"ferramentas_ligadas": [n for n in nomes if n]})

    def with_structured_output(self, schema, **kwargs):  # noqa: ANN001
        nome = getattr(schema, "__name__", str(schema))
        if nome not in EXEMPLOS_ESTRUTURADOS:
            raise KeyError(f"Modo dummy sem exemplo registrado para o schema {nome}")
        return RunnableLambda(lambda _entrada: EXEMPLOS_ESTRUTURADOS[nome])

    def _responder(self, messages: list[BaseMessage]) -> AIMessage:
        ultima = messages[-1]
        if isinstance(ultima, ToolMessage):
            saidas = []
            for m in reversed(messages):
                if not isinstance(m, ToolMessage):
                    break
                saidas.append(_texto(m)[:1500])
            return AIMessage("Com base na consulta: " + " | ".join(reversed(saidas)) + f" {MARCA}")
        humanas = [m for m in messages if isinstance(m, HumanMessage)]
        pergunta = _texto(humanas[-1]) if humanas else ""
        tudo = "\n".join(_texto(m) for m in messages)
        como_json = _json_de_exemplo(tudo)
        if como_json:
            return AIMessage(como_json)
        chave = normalizar(pergunta)
        for palavras, ferramenta, argumentos in ROTEIRO_FERRAMENTAS:
            if ferramenta in self.ferramentas_ligadas and any(p in chave for p in palavras):
                idc = "dummy_" + hashlib.md5(f"{ferramenta}{pergunta}{len(messages)}".encode()).hexdigest()[:10]
                return AIMessage("", tool_calls=[{"name": ferramenta, "args": argumentos(pergunta), "id": idc}])
        return AIMessage(RESPOSTA_PADRAO)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):  # noqa: ANN001
        return ChatResult(generations=[ChatGeneration(message=self._responder(list(messages)))])
