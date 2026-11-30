"""Verificação das respostas do agente: consistência factual (NLI) e coerência lógica.

Cada afirmação da resposta é comparada com a evidência disponível (as saídas das
ferramentas chamadas no turno) e classificada como em inferência de linguagem natural:
sustentada (entailment), contradita (contradiction) ou neutra (neutral).
"""

from __future__ import annotations

from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from . import dummy, modelos

LIMITE_EVIDENCIA = 6000


class Afirmacao(BaseModel):
    texto: str = Field(description="Uma afirmação factual da resposta, reescrita de forma autossuficiente")
    rotulo: Literal["sustentada", "contradita", "neutra"] = Field(
        description="sustentada = a evidência confirma; contradita = a evidência diz o contrário; "
                    "neutra = a evidência não confirma nem nega")
    evidencia: str | None = Field(default=None, description="Trecho literal da evidência que justifica o rótulo")


class Parecer(BaseModel):
    """Resultado da verificação de uma resposta."""

    afirmacoes: list[Afirmacao] = Field(description="Uma entrada por afirmação factual da resposta")
    coerente: bool = Field(description="False se a resposta se contradiz ou conclui algo que não segue das premissas")
    problemas_logicos: list[str] = Field(default_factory=list, description="Cada problema de coerência, em uma frase")

    @property
    def aprovado(self) -> bool:
        return self.coerente and not any(a.rotulo == "contradita" for a in self.afirmacoes)

    def contar(self, rotulo: str) -> int:
        return sum(1 for a in self.afirmacoes if a.rotulo == rotulo)

    def resumo(self) -> str:
        s, c, n = self.contar("sustentada"), self.contar("contradita"), self.contar("neutra")
        cabecalho = (f"{s} {'afirmação sustentada' if s == 1 else 'afirmações sustentadas'}, "
                     f"{c} contradita(s), {n} neutra(s); {'coerente' if self.coerente else 'INCOERENTE'}.")
        linhas = [cabecalho]
        for a in self.afirmacoes:
            if a.rotulo == "contradita":
                linhas.append(f"- Contradita: “{a.texto}” — a evidência diz: “{a.evidencia or '?'}”")
        linhas += [f"- Problema lógico: {p}" for p in self.problemas_logicos]
        return "\n".join(linhas)


dummy.registrar_exemplo(Parecer(
    afirmacoes=[Afirmacao(texto="(afirmação de exemplo — modo dummy)", rotulo="sustentada", evidencia=None)],
    coerente=True, problemas_logicos=[]))

PROMPT_VERIFICACAO = ChatPromptTemplate.from_messages([
    ("system",
     "Você é um verificador de fatos rigoroso. Recebe a RESPOSTA que um assistente deu ao anfitrião de um "
     "imóvel de temporada e a EVIDÊNCIA: as saídas das ferramentas consultadas (banco, documentos, APIs).\n\n"
     "Parte 1 — consistência factual (inferência de linguagem natural).\n"
     "Liste cada afirmação factual da resposta (datas, nomes, valores, quantidades, regras, condições do "
     "tempo, disponibilidade) e classifique-a em relação à evidência:\n"
     "- sustentada: a evidência afirma a mesma coisa (mesmo com outras palavras ou outro formato de data/valor);\n"
     "- contradita: a evidência afirma algo incompatível (outra data, outro valor, outra regra, o oposto);\n"
     "- neutra: a evidência não trata disso.\n"
     "Formatos equivalentes NÃO são contradição: 2026-11-14 = 14/11/2026 = 14 de novembro; 1350.0 = R$ 1.350,00.\n"
     "Frases de cortesia, perguntas e ofertas de ajuda não são afirmações factuais: ignore-as.\n"
     "Em 'evidencia', copie o trecho literal que justifica o rótulo (para 'neutra', deixe nulo).\n\n"
     "Parte 2 — coerência lógica.\n"
     "Marque coerente=false se a resposta se contradiz internamente, ou se tira uma conclusão que não segue "
     "das próprias premissas ou das regras conhecidas (ex.: aplicar o desconto de 7 noites a uma estadia de "
     "3 noites; dizer que há vaga depois de listar o período como ocupado). Descreva cada problema em uma frase. "
     "Uma resposta curta e correta é coerente."),
    ("human", "EVIDÊNCIA:\n{evidencia}\n\nRESPOSTA A VERIFICAR:\n{resposta}"),
])


def verificar(resposta: str, evidencias: list[str]) -> Parecer:
    """Confere a resposta contra as evidências. Sem evidência não há o que comparar: parecer vazio."""
    evidencias = [e for e in evidencias if e and e.strip()]
    if not evidencias:
        return Parecer(afirmacoes=[], coerente=True, problemas_logicos=[])
    texto = "\n\n".join(f"[evidência {i}]\n{e}" for i, e in enumerate(evidencias, 1))[:LIMITE_EVIDENCIA]
    cadeia = PROMPT_VERIFICACAO | modelos.obter_chat().with_structured_output(Parecer)
    return cadeia.invoke({"evidencia": texto, "resposta": resposta})
