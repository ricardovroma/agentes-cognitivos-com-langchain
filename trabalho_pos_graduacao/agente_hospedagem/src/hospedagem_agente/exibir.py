"""Formatação do ciclo ReAct (pergunta -> ação -> observação -> resposta) para notebooks e logs."""

from __future__ import annotations

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage


def formatar_ciclo(mensagens: list[BaseMessage], limite: int = 300) -> str:
    linhas, passo = [], 0
    numero_por_id: dict[str, int] = {}
    for m in mensagens:
        if isinstance(m, HumanMessage):
            linhas.append(f"Pergunta: {m.content}")
        elif isinstance(m, AIMessage) and m.tool_calls:
            if isinstance(m.content, str) and m.content.strip():
                linhas.append(f"  Raciocínio: {m.content.strip()}")
            for c in m.tool_calls:
                passo += 1
                numero_por_id[c["id"]] = passo
                linhas.append(f"  Ação {passo}: {c['name']}({c.get('args') or {}})")
        elif isinstance(m, ToolMessage):
            saida = " ".join(str(m.content).split())
            if len(saida) > limite:
                saida = saida[:limite] + "…"
            linhas.append(f"  Observação {numero_por_id.get(m.tool_call_id, '?')}: {saida}")
        elif isinstance(m, AIMessage):
            linhas.append(f"Resposta: {m.content}")
    return "\n".join(linhas)


def mostrar_turno(agente, pergunta: str, sessao: str, callbacks: list | None = None, limite: int = 300) -> str:
    """Executa um turno e imprime o ciclo ReAct dele. Devolve o texto final."""
    from . import agent

    antes = len(agent.mensagens_da_sessao(agente, sessao))
    texto, _ = agent.conversar(agente, pergunta, sessao, callbacks)
    print(formatar_ciclo(agent.mensagens_da_sessao(agente, sessao)[antes:], limite))
    return texto
