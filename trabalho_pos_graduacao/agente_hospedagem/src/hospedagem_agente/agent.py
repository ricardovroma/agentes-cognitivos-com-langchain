"""Montagem do agente único (create_agent) e funções de conversa."""

from __future__ import annotations

import logging
import re
import sqlite3

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from pydantic import BaseModel

from . import config, memory, modelos, prompts, verificacao
from .verificacao import Parecer
from .tools import FERRAMENTAS_API, FERRAMENTAS_LOCAIS, FERRAMENTAS_MEMORIA

TODAS_AS_FERRAMENTAS: list[BaseTool] = [*FERRAMENTAS_LOCAIS, *FERRAMENTAS_API, *FERRAMENTAS_MEMORIA]
LIMITE_DE_PASSOS = 25


class ChamadaFerramenta(BaseModel):
    nome: str
    argumentos: dict
    saida: str


def criar_agente(ferramentas: list[BaseTool] | None = None, checkpointer=None, com_resumo: bool = True):
    """Agente ReAct: o modelo alterna entre raciocinar e chamar ferramentas até ter a resposta.

    A memória de curto prazo é o histórico da sessão guardado pelo checkpointer (por thread_id).
    Com `com_resumo`, mensagens antigas são sumarizadas quando a conversa passa do limite de tokens.
    `checkpointer=False` cria o agente sem memória própria (o histórico passa a vir de fora).
    """
    modelo = modelos.obter_chat()
    middleware = []
    if com_resumo:
        middleware.append(SummarizationMiddleware(
            model=modelo, trigger=("tokens", memory.MAX_TOKENS_JANELA),
            keep=("messages", memory.MENSAGENS_PARA_RESUMIR),
            summary_prompt=memory.PROMPT_RESUMO_AGENTE))
    return create_agent(
        model=modelo,
        tools=TODAS_AS_FERRAMENTAS if ferramentas is None else ferramentas,
        system_prompt=prompts.prompt_sistema(config.hoje()),
        checkpointer=None if checkpointer is False else (checkpointer if checkpointer is not None else InMemorySaver()),
        middleware=middleware,
    )


def obter_checkpointer_em_disco() -> SqliteSaver:
    """Checkpointer em SQLite: o histórico das sessões sobrevive a reinícios da aplicação."""
    caminho = config.caminho("CAMINHO_CHECKPOINT")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(caminho, check_same_thread=False))


def _config(sessao: str, callbacks: list | None = None) -> dict:
    cfg: dict = {"configurable": {"thread_id": sessao}, "recursion_limit": LIMITE_DE_PASSOS}
    if callbacks:
        cfg["callbacks"] = callbacks
    return cfg


def mensagens_da_sessao(agente, sessao: str) -> list[BaseMessage]:
    return list(agente.get_state(_config(sessao)).values.get("messages", []))


def extrair_trajetoria(mensagens: list[BaseMessage], desde: int = 0) -> list[ChamadaFerramenta]:
    """Chamadas de ferramenta, na ordem em que o modelo pediu, casadas com as saídas pelo id."""
    recorte = mensagens[desde:]
    saidas = {m.tool_call_id: str(m.content) for m in recorte if isinstance(m, ToolMessage)}
    return [ChamadaFerramenta(nome=c["name"], argumentos=c.get("args") or {}, saida=saidas.get(c["id"], ""))
            for m in recorte if isinstance(m, AIMessage) for c in m.tool_calls]


def limpar_resposta(texto: str) -> str:
    """Remove da resposta final eventuais linhas de 'Raciocínio:' (elas servem ao rastro, não ao usuário)."""
    linhas = [l for l in texto.splitlines() if not re.match(r"\s*\**Racioc[ií]nio\**\s*:", l, re.I)]
    return "\n".join(linhas).strip() or texto.strip()


def _texto(mensagem: BaseMessage) -> str:
    c = mensagem.content
    if isinstance(c, str):
        return c
    return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in c)


def conversar(agente, pergunta: str, sessao: str, callbacks: list | None = None) -> tuple[str, list[ChamadaFerramenta]]:
    """Um turno de conversa. Devolve o texto final e as ferramentas chamadas neste turno."""
    resultado = agente.invoke({"messages": [HumanMessage(pergunta)]}, _config(sessao, callbacks))
    mensagens = resultado["messages"]
    ultima_humana = max((i for i, m in enumerate(mensagens) if isinstance(m, HumanMessage)), default=-1)
    return limpar_resposta(_texto(mensagens[-1])), extrair_trajetoria(mensagens, desde=ultima_humana + 1)


# ---------------------------------------------------------------- resposta verificada
registro = logging.getLogger("hospedagem")

AVISO_NAO_VERIFICADA = "⚠️ Não consegui confirmar todos os pontos desta resposta nos dados consultados."
AVISO_VERIFICADOR_INDISPONIVEL = "⚠️ A verificação automática desta resposta não pôde ser feita agora."
PEDIDO_DE_CORRECAO = ("Sua resposta anterior tem problemas: {parecer}\n"
                      "Corrija usando apenas os dados das ferramentas. Se precisar, consulte-as de novo.")


MAX_EVIDENCIAS = 8
# Saídas que não servem de evidência: rascunhos (texto do próprio modelo) e confirmações de gravação.
FERRAMENTAS_SEM_EVIDENCIA = {"redigir_mensagem_hospede", "salvar_lembranca"}


def reunir_evidencias(mensagens: list[BaseMessage]) -> list[str]:
    """Evidência para a verificação: as consultas mais recentes da sessão, não só as do turno.

    Um rascunho de mensagem precisa ser conferido contra o que foi consultado antes (a regra, a
    reserva, o clima); e a saída de uma ferramenta que só redige texto não é evidência de nada.
    """
    saidas = [str(m.content) for m in mensagens
              if isinstance(m, ToolMessage) and m.name not in FERRAMENTAS_SEM_EVIDENCIA and str(m.content).strip()]
    return saidas[-MAX_EVIDENCIAS:]


def _evidencias(agente, sessao: str, ferramentas: list[ChamadaFerramenta]) -> list[str]:
    try:
        return reunir_evidencias(mensagens_da_sessao(agente, sessao))
    except Exception:  # agente sem estado consultável: usa só o que foi chamado neste turno
        return [c.saida for c in ferramentas if c.nome not in FERRAMENTAS_SEM_EVIDENCIA]


class Resposta(BaseModel):
    texto: str
    ferramentas: list[ChamadaFerramenta]
    parecer: Parecer | None = None
    refeita: bool = False


_agente_padrao = None


def obter_agente_padrao():
    """Agente completo com histórico em disco; criado uma vez por processo."""
    global _agente_padrao
    if _agente_padrao is None:
        _agente_padrao = criar_agente(checkpointer=obter_checkpointer_em_disco())
    return _agente_padrao


def responder(pergunta: str, sessao: str, *, verificar_resposta: bool = True, agente=None,
              callbacks: list | None = None) -> Resposta:
    """Um turno completo: o agente responde e a resposta é verificada antes de ser devolvida.

    Se a verificação reprova (afirmação contradita pela evidência ou incoerência lógica), o agente
    refaz a resposta uma única vez recebendo o parecer. Se ainda assim reprovar, a resposta sai
    com um aviso visível. A verificação faz parte do agente: é esta a função que a aplicação,
    os notebooks e a avaliação chamam.
    """
    agente = agente if agente is not None else obter_agente_padrao()
    texto, ferramentas = conversar(agente, pergunta, sessao, callbacks)
    if not verificar_resposta or not ferramentas:
        return Resposta(texto=texto, ferramentas=ferramentas)
    try:
        parecer = verificacao.verificar(texto, _evidencias(agente, sessao, ferramentas))
        if parecer.aprovado:
            return Resposta(texto=texto, ferramentas=ferramentas, parecer=parecer)
        registro.warning("Resposta reprovada na verificação; refazendo. %s", parecer.resumo())
        texto, novas = conversar(agente, PEDIDO_DE_CORRECAO.format(parecer=parecer.resumo()), sessao, callbacks)
        ferramentas = [*ferramentas, *novas]
        parecer = verificacao.verificar(texto, _evidencias(agente, sessao, ferramentas))
    except Exception as erro:  # o verificador é uma rede de segurança; sua falha não pode derrubar o turno
        registro.error("Verificação indisponível: %s", erro)
        return Resposta(texto=f"{texto}\n\n{AVISO_VERIFICADOR_INDISPONIVEL}", ferramentas=ferramentas)
    if not parecer.aprovado:
        texto = f"{texto}\n\n{AVISO_NAO_VERIFICADA}"
    return Resposta(texto=texto, ferramentas=ferramentas, parecer=parecer, refeita=True)
