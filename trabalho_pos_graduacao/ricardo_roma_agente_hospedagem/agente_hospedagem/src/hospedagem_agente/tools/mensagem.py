"""Ferramenta semântica: o resultado depende da interpretação do modelo."""

from __future__ import annotations

import sqlite3

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .. import config, db, modelos

RODAPE = "(rascunho — não enviado)"

PROMPT_MENSAGEM = ChatPromptTemplate.from_messages([
    ("system",
     "Você redige mensagens curtas de um anfitrião para hóspedes da {imovel} ({cidade}). "
     "Tom: {tom}. Escreva em português, em até 6 linhas.\n"
     "Use SOMENTE os fatos de 'Dados do hóspede' e de 'Informações a incluir'. Não cite regras da casa, "
     "previsão do tempo, taxas, serviços ou horários que não estejam ali — se um assunto não foi informado, "
     "não fale dele. Nunca inverta nem amenize uma informação recebida. "
     "Horários fixos que você pode citar: check-in a partir das {checkin_hora}, check-out até {checkout_hora}. "
     "Não prometa nada que dependa de confirmação."),
    ("human", "Hóspede: {nome}\nDados do hóspede: {dados}\nInformações a incluir: {informacoes}\n"
              "Objetivo da mensagem: {objetivo}"),
])


def _dados_do_hospede(nome: str) -> str:
    try:
        reservas = [r for r in db.listar_reservas() if nome.lower() in r["hospede_nome"].lower()]
    except sqlite3.Error:
        return "sem acesso ao banco de reservas"
    if not reservas:
        return "nenhuma reserva encontrada com esse nome"
    return "; ".join(f"reserva {r['status']} de {r['checkin']} a {r['checkout']}, {r['pessoas']} pessoa(s)"
                     + (f", obs.: {r['observacoes']}" if r["observacoes"] else "") for r in reservas)


class EntradaMensagem(BaseModel):
    nome_hospede: str = Field(description="Nome do hóspede destinatário")
    objetivo: str = Field(description="O que a mensagem deve comunicar (ex.: boas-vindas, lembrete de check-out)")
    informacoes: str = Field(
        default="",
        description="Fatos que a mensagem deve conter, copiados fielmente dos resultados das outras ferramentas "
                    "(regra consultada, previsão do tempo, valores). Deixe vazio se não houver.")
    tom: str = Field(default="cordial", description="Tom desejado (ex.: cordial, informal, formal)")


@tool(args_schema=EntradaMensagem)
def redigir_mensagem_hospede(nome_hospede: str, objetivo: str, informacoes: str = "", tom: str = "cordial") -> str:
    """Redige o rascunho de uma mensagem para um hóspede, usando os dados da reserva dele.
    Use quando o anfitrião pedir para escrever, redigir ou preparar uma mensagem. A ferramenta não
    conhece regras, clima nem valores: tudo o que a mensagem deve dizer sobre isso precisa vir em
    `informacoes`, copiado dos resultados que você já obteve. Nunca envia nada: devolve apenas o
    rascunho para o anfitrião revisar."""
    imovel = config.IMOVEL
    cadeia = PROMPT_MENSAGEM | modelos.obter_chat(temperatura=0.4) | StrOutputParser()
    texto = cadeia.invoke({
        "imovel": imovel["nome"], "cidade": imovel["cidade"], "tom": tom,
        "checkin_hora": imovel["checkin_hora"], "checkout_hora": imovel["checkout_hora"],
        "nome": nome_hospede, "dados": _dados_do_hospede(nome_hospede), "objetivo": objetivo,
        "informacoes": informacoes.strip() or "(nenhuma)",
    })
    return f"{texto.strip()}\n\n{RODAPE}"
