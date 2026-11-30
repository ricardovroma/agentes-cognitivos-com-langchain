"""Avaliadores usados no LangSmith: trajetória de ferramentas, qualidade da resposta e verificação.

Cada avaliador recebe a execução (`run.outputs` = saída do agente) e o exemplo do dataset
(`example.outputs` = referência) e devolve {"key", "score"}.
"""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from hospedagem_agente import config, dummy, modelos


def _trajetorias_aceitas(example) -> list[set[str]]:
    ref = example.outputs or {}
    return [set(ref.get("ferramentas_esperadas") or []), *[set(a) for a in ref.get("alternativas") or []]]


def _chamadas(run) -> set[str]:
    return set((run.outputs or {}).get("ferramentas") or [])


def trajetoria_correta(run, example) -> dict:
    """1 se o conjunto de ferramentas chamadas é exatamente uma das trajetórias aceitas (ordem e repetição não contam)."""
    return {"key": "trajetoria_correta", "score": int(_chamadas(run) in _trajetorias_aceitas(example))}


def trajetoria_cobertura(run, example) -> dict:
    """Fração das ferramentas esperadas que foram chamadas, na trajetória aceita que melhor casa."""
    chamadas = _chamadas(run)

    def cobertura(esperadas: set[str]) -> float:
        if not esperadas:
            return 1.0 if not chamadas else 0.0
        return len(esperadas & chamadas) / len(esperadas)

    return {"key": "trajetoria_cobertura", "score": max(cobertura(t) for t in _trajetorias_aceitas(example))}


def verificacao_aprovada(run, example) -> dict:
    """1 se a verificação interna do agente aprovou a resposta final (ou não se aplicava)."""
    aprovado = (run.outputs or {}).get("aprovado")
    return {"key": "verificacao_aprovada", "score": int(aprovado is None or bool(aprovado))}


class Nota(BaseModel):
    """Julgamento da resposta do agente frente à referência."""

    justificativa: str = Field(description="Uma ou duas frases explicando a nota")
    nota: float = Field(description="1.0 = correta e completa; 0.5 = parcialmente correta ou incompleta; "
                                    "0.0 = errada, contradiz a referência ou inventa dados")


dummy.registrar_exemplo(Nota(justificativa="(julgamento de exemplo — modo dummy)", nota=1.0))

PROMPT_JUIZ = ChatPromptTemplate.from_messages([
    ("system",
     "Você avalia a resposta de um assistente de gestão de um imóvel de temporada.\n"
     "A REFERÊNCIA é a resposta correta, ou — quando começa com 'CRITÉRIO:' — a regra que a resposta deve cumprir.\n"
     "Hoje é {hoje}; use essa data para interpretar 'próximos N dias', 'essa semana' e 'próximo feriado' "
     "(um período de 'próximos 7 dias' vai de hoje até hoje + 7 dias, inclusive).\n"
     "Julgue apenas o conteúdo: fatos, datas, valores e se o que foi perguntado foi respondido. Ignore estilo "
     "e formato de data. Informação adicional correta, que não contradiz a referência, NÃO reduz a nota.\n"
     "Notas: 1.0 = correta e completa; 0.5 = parcialmente correta ou incompleta; 0.0 = errada, contradiz a "
     "referência ou inventa dados. Escreva a justificativa antes da nota."),
    ("human", "PERGUNTA:\n{pergunta}\n\nREFERÊNCIA:\n{referencia}\n\nRESPOSTA DO ASSISTENTE:\n{resposta}"),
])


def qualidade_resposta(run, example) -> dict:
    """Juiz LLM: compara a resposta com a referência (ou com o critério)."""
    cadeia = PROMPT_JUIZ | modelos.obter_chat().with_structured_output(Nota)
    julgamento = cadeia.invoke({
        "hoje": config.hoje().isoformat(),
        "pergunta": (example.inputs or {}).get("pergunta", ""),
        "referencia": (example.outputs or {}).get("referencia", ""),
        "resposta": (run.outputs or {}).get("resposta", ""),
    })
    nota = min(1.0, max(0.0, float(julgamento.nota)))
    return {"key": "qualidade_resposta", "score": nota, "comment": julgamento.justificativa}


def veredito_correto(run, example) -> dict:
    """Para o experimento do verificador: 1 se o veredito (aprovado ou não) é o esperado."""
    obtido = bool((run.outputs or {}).get("aprovado"))
    return {"key": "veredito_correto", "score": int(obtido == bool((example.outputs or {}).get("aprovado_esperado")))}


AVALIADORES = [trajetoria_correta, trajetoria_cobertura, qualidade_resposta, verificacao_aprovada]
