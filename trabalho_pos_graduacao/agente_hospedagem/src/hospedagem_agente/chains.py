"""Chains do projeto: triagem (MVP da fase 1), sequencial, paralela, roteadora e callback de log.

Padrão de composição adotado: LCEL (operador pipe). `chain_triagem_imperativa` mostra a
mesma chain escrita com o decorador @chain, para comparação.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Literal

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_core.output_parsers import PydanticOutputParser, StrOutputParser
from langchain_core.runnables import Runnable, RunnableLambda, RunnableParallel, RunnablePassthrough, chain
from pydantic import BaseModel, Field

from . import config, dummy, modelos, prompts

registro = logging.getLogger("hospedagem")

Intencao = Literal["consultar_reservas", "verificar_disponibilidade", "duvida_regras", "clima",
                   "redigir_mensagem", "registrar_lembranca", "outro"]


class PedidoEstruturado(BaseModel):
    """Pedido do anfitrião com intenção e entidades extraídas."""

    intencao: Intencao = Field(description="O que o anfitrião quer")
    nome_hospede: str | None = Field(default=None, description="Nome do hóspede citado, se houver")
    data_inicio: str | None = Field(default=None, description="Primeira data citada, AAAA-MM-DD")
    data_fim: str | None = Field(default=None, description="Última data citada, AAAA-MM-DD")
    numero_pessoas: int | None = Field(default=None, description="Quantidade de pessoas citada")
    urgencia: Literal["baixa", "media", "alta"] = Field(description="Urgência percebida no pedido")
    resumo: str = Field(description="Resumo do pedido em uma frase")


dummy.registrar_exemplo(PedidoEstruturado(
    intencao="consultar_reservas", nome_hospede="Marina Costa", data_inicio="2026-11-14", data_fim=None,
    numero_pessoas=None, urgencia="media", resumo="Quer confirmar a chegada da Marina no dia 14."))

parser_pedido = PydanticOutputParser(pydantic_object=PedidoEstruturado)


def _entrada_triagem(entrada: dict | str) -> dict:
    pedido = entrada["pedido"] if isinstance(entrada, dict) else entrada
    return {"pedido": pedido, "hoje": config.hoje().isoformat(),
            "instrucoes_formato": parser_pedido.get_format_instructions()}


# ---------------------------------------------------------------- fase 1: dois estilos de composição
def criar_chain_triagem_lcel(modelo: BaseChatModel | None = None) -> Runnable:
    """Composição declarativa (LCEL): prompt | modelo | parser."""
    return RunnableLambda(_entrada_triagem) | prompts.PROMPT_TRIAGEM | (modelo or modelos.obter_chat()) | parser_pedido


@chain
def chain_triagem_imperativa(entrada: dict) -> PedidoEstruturado:
    """Composição imperativa (@chain): os mesmos componentes chamados passo a passo em Python."""
    mensagens = prompts.PROMPT_TRIAGEM.invoke(_entrada_triagem(entrada))
    resposta = modelos.obter_chat().invoke(mensagens)
    return parser_pedido.invoke(resposta)


def triagem_com_tratamento(pedido: str, modelo: BaseChatModel | None = None) -> PedidoEstruturado:
    """Triagem com tratamento de erro: tenta de novo mostrando o erro ao modelo; depois, valor padrão."""
    modelo = modelo or modelos.obter_chat()
    mensagens = prompts.PROMPT_TRIAGEM.invoke(_entrada_triagem(pedido)).to_messages()
    resposta = modelo.invoke(mensagens)
    try:
        return parser_pedido.invoke(resposta)
    except OutputParserException as erro:
        registro.warning("Triagem fora do formato; nova tentativa. Erro: %s", str(erro)[:200])
        correcao = HumanMessage("Sua resposta anterior não seguiu o formato pedido. Erro do parser: "
                                f"{str(erro)[:500]}\nResponda novamente APENAS com o JSON válido.")
        try:
            return parser_pedido.invoke(modelo.invoke([*mensagens, resposta, correcao]))
        except OutputParserException:
            registro.error("Triagem falhou duas vezes; usando valor padrão.")
            return PedidoEstruturado(intencao="outro", urgencia="baixa", resumo=pedido)


# ---------------------------------------------------------------- fase 2: sequencial, paralela, roteador
def criar_chain_sequencial(modelo: BaseChatModel | None = None) -> Runnable:
    """Duas etapas em série: triagem estruturada -> resposta curta que usa a triagem."""
    modelo = modelo or modelos.obter_chat()
    return (
            RunnablePassthrough.assign(triagem=criar_chain_triagem_lcel(modelo) | (lambda t: t.model_dump_json()))
            | prompts.PROMPT_RESPOSTA_CURTA | modelo | StrOutputParser()
    )


def criar_chain_paralela(modelo: BaseChatModel | None = None) -> Runnable:
    """Três análises independentes do mesmo pedido, executadas em paralelo."""
    modelo = modelo or modelos.obter_chat()
    return RunnableParallel(
        triagem=criar_chain_triagem_lcel(modelo),
        resumo=prompts.PROMPT_RESUMO_PEDIDO | modelo | StrOutputParser(),
        idioma=prompts.PROMPT_IDIOMA | modelo | StrOutputParser(),
    )


def escolher_rota(intencao: str) -> str:
    if intencao in ("consultar_reservas", "verificar_disponibilidade"):
        return "dados"
    if intencao == "duvida_regras":
        return "regras"
    return "conversa"


def criar_chain_roteadora(modelo: BaseChatModel | None = None) -> Runnable:
    """Roteamento dinâmico: a triagem decide, em tempo de execução, qual chain especialista responde."""
    modelo = modelo or modelos.obter_chat()
    destinos = {
        "dados": prompts.PROMPT_ROTA_DADOS | modelo | StrOutputParser(),
        "regras": prompts.PROMPT_ROTA_REGRAS | modelo | StrOutputParser(),
        "conversa": prompts.PROMPT_ROTA_CONVERSA | modelo | StrOutputParser(),
    }

    def rotear(entrada: dict) -> Runnable:
        rota = escolher_rota(entrada["triagem"].intencao)
        registro.info("Roteador: intenção '%s' -> rota '%s'", entrada["triagem"].intencao, rota)
        return RunnableParallel(rota=lambda _: rota, resposta=destinos[rota])

    return RunnablePassthrough.assign(triagem=criar_chain_triagem_lcel(modelo)) | RunnableLambda(rotear)


# ---------------------------------------------------------------- callbacks de log
class LogCallback(BaseCallbackHandler):
    """Registra início e fim de chamadas de LLM e de ferramentas, com a duração de cada uma."""

    def __init__(self) -> None:
        self.eventos: list[dict[str, Any]] = []
        self._inicio: dict[Any, float] = {}

    def _registrar(self, tipo: str, nome: str, run_id: Any = None, **extra: Any) -> None:
        evento = {"tipo": tipo, "nome": nome, **extra}
        if tipo.endswith("_inicio"):
            self._inicio[run_id] = time.perf_counter()
        elif run_id in self._inicio:
            evento["duracao_s"] = round(time.perf_counter() - self._inicio.pop(run_id), 3)
        self.eventos.append(evento)
        registro.info("%s | %s | %s", tipo, nome, {k: v for k, v in evento.items() if k not in ("tipo", "nome")})

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):  # noqa: ANN001
        self._registrar("llm_inicio", (serialized or {}).get("name", "modelo"), run_id)

    def on_llm_start(self, serialized, prompts, *, run_id, **kwargs):  # noqa: ANN001
        self._registrar("llm_inicio", (serialized or {}).get("name", "modelo"), run_id)

    def on_llm_end(self, response, *, run_id, **kwargs):  # noqa: ANN001
        chamadas = []
        try:
            chamadas = [c["name"] for c in response.generations[0][0].message.tool_calls]
        except (AttributeError, IndexError):
            pass
        self._registrar("llm_fim", "modelo", run_id, ferramentas_pedidas=chamadas)

    def on_tool_start(self, serialized, input_str, *, run_id, **kwargs):  # noqa: ANN001
        self._registrar("ferramenta_inicio", (serialized or {}).get("name", "?"), run_id, entrada=str(input_str)[:200])

    def on_tool_end(self, output, *, run_id, **kwargs):  # noqa: ANN001
        self._registrar("ferramenta_fim", getattr(output, "name", None) or "?", run_id,
                        saida=str(getattr(output, "content", output))[:200])

    def on_tool_error(self, error, *, run_id, **kwargs):  # noqa: ANN001
        self._registrar("ferramenta_erro", "?", run_id, erro=str(error)[:200])
