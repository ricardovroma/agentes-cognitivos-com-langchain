"""Ferramenta text-to-query: pergunta em português -> SQL -> execução somente leitura."""

from __future__ import annotations

import re
import sqlite3

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .. import config, db, dummy, modelos

LIMITE_LINHAS = 50
_PROIBIDAS = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|REPLACE|VACUUM)\b", re.I)


class ErroSQL(ValueError):
    """SQL fora do permitido (somente uma instrução SELECT)."""


class ConsultaSQL(BaseModel):
    """Consulta SQL gerada a partir de uma pergunta."""

    raciocinio: str = Field(description="Passo a passo curto: tabelas, filtros e datas usados")
    sql: str = Field(description="Uma única instrução SELECT em SQLite")


dummy.registrar_exemplo(ConsultaSQL(
    raciocinio="Próximas reservas confirmadas, com o nome do hóspede.",
    sql=("SELECT h.nome, r.checkin, r.checkout, r.pessoas, r.valor_total, r.canal FROM reservas r "
         "JOIN hospedes h ON h.id = r.hospede_id WHERE r.status = 'confirmada' ORDER BY r.checkin LIMIT 5"),
))

EXEMPLOS_SQL = """
Pergunta: Quem chega nos próximos 7 dias? (hoje = 2026-11-10)
SQL: SELECT h.nome, r.checkin, r.checkout, r.pessoas, r.observacoes FROM reservas r JOIN hospedes h ON h.id = r.hospede_id WHERE r.status = 'confirmada' AND r.checkin >= '2026-11-10' AND r.checkin <= '2026-11-17' ORDER BY r.checkin

Pergunta: Quanto faturei em outubro de 2026?
SQL: SELECT SUM(r.valor_total) AS faturamento, COUNT(*) AS reservas FROM reservas r WHERE r.status IN ('confirmada', 'concluida') AND r.checkin >= '2026-10-01' AND r.checkin < '2026-11-01'

Pergunta: Quando a Marina chega e quanto ela pagou?
SQL: SELECT h.nome, r.checkin, r.checkout, r.pessoas, r.valor_total, r.canal, r.status, r.observacoes FROM reservas r JOIN hospedes h ON h.id = r.hospede_id WHERE h.nome LIKE '%Marina%' AND r.status <> 'cancelada' ORDER BY r.checkin

Pergunta: A Marina chega dia 20/11 e fica 7 noites, certo?
SQL: SELECT h.nome, r.checkin, r.checkout, r.pessoas, r.valor_total, r.status, r.observacoes FROM reservas r JOIN hospedes h ON h.id = r.hospede_id WHERE h.nome LIKE '%Marina%' AND r.status <> 'cancelada' ORDER BY r.checkin

Pergunta: Quem está hospedado hoje? (hoje = 2026-11-10)
SQL: SELECT h.nome, r.checkin, r.checkout, r.pessoas FROM reservas r JOIN hospedes h ON h.id = r.hospede_id WHERE r.status IN ('confirmada', 'concluida') AND r.checkin <= '2026-11-10' AND r.checkout > '2026-11-10'

Pergunta: Quais hóspedes já vieram mais de uma vez?
SQL: SELECT h.nome, COUNT(*) AS estadias FROM reservas r JOIN hospedes h ON h.id = r.hospede_id WHERE r.status <> 'cancelada' GROUP BY h.id, h.nome HAVING COUNT(*) > 1 ORDER BY estadias DESC
"""

PROMPT_SQL = ChatPromptTemplate.from_messages([
    ("system",
     "Você traduz perguntas de um anfitrião em UMA consulta SQLite somente leitura.\n"
     "Hoje é {hoje}. Datas estão em texto ISO (AAAA-MM-DD); compare-as como texto e escreva as datas "
     "já calculadas na consulta (não use date('now')).\n"
     "Regras:\n"
     "- Apenas SELECT (ou WITH ... SELECT). Nunca altere dados.\n"
     "- Use só as tabelas e colunas do esquema abaixo.\n"
     "- Existe um único imóvel: nunca filtre por imovel.\n"
     "- NUNCA filtre por id (r.id, h.id, hospede_id = N) a menos que a pergunta cite um número de id. "
     "Os ids das linhas de exemplo são só ilustração.\n"
     "- Para achar um hóspede, junte com hospedes e use h.nome LIKE '%nome%'.\n"
     "- Se a pergunta cita um hóspede pelo nome, traga TODAS as reservas não canceladas dele, filtrando só "
     "pelo nome. Não filtre também por datas, noites ou valores citados na pergunta: eles podem estar errados, "
     "e quem pergunta precisa ver o registro real para comparar.\n"
     "- Sempre devolva colunas que identifiquem o resultado (nome do hóspede, checkin, checkout), "
     "além do que foi perguntado.\n"
     "- Uma reserva ocupa as noites de checkin (inclusive) até checkout (exclusive).\n"
     "- 'reservas.pessoas' é o TOTAL de pessoas da reserva, já contando o titular.\n"
     "- Chegadas, saídas e ocupação futuras: só reservas com status 'confirmada'.\n"
     "- 'Faturamento' considera status 'confirmada' ou 'concluida', nunca 'cancelada', pela data de checkin.\n"
     "- 'Essa semana', 'esta semana' e 'próximos dias' significam SEMPRE de hoje até hoje + 7 dias (não é a "
     "semana do calendário); 'próximos N dias' = de hoje até hoje + N dias. Os dois extremos entram: "
     "use >= hoje, nunca > hoje. Se a pergunta trouxer um intervalo de datas, use-o com >= e <=.\n"
     "- No campo raciocinio, diga quais tabelas, filtros e datas usou, antes de escrever o SQL.\n\n"
     "Exemplos:\n{exemplos}\n"
     "Esquema e linhas de exemplo:\n{esquema}"),
    ("human", "{pergunta}"),
])


def validar_sql(sql: str) -> str:
    """Normaliza e valida: uma única instrução SELECT/WITH, sem palavras de escrita, com LIMIT."""
    limpo = re.sub(r"^```(?:sql)?|```$", "", (sql or "").strip(), flags=re.I | re.M).strip()
    limpo = limpo.rstrip(";").strip()
    if not limpo:
        raise ErroSQL("consulta vazia")
    if ";" in limpo:
        raise ErroSQL("mais de uma instrução")
    if not re.match(r"^(SELECT|WITH)\b", limpo, re.I):
        raise ErroSQL("a consulta precisa começar com SELECT")
    proibida = _PROIBIDAS.search(limpo)
    if proibida:
        raise ErroSQL(f"comando {proibida.group(1).upper()} não é de leitura")
    if not re.search(r"\bLIMIT\s+\d+", limpo, re.I):
        limpo += f" LIMIT {LIMITE_LINHAS}"
    return limpo


def gerar_consulta(pergunta: str) -> ConsultaSQL:
    """Chain-of-thought estruturado: o modelo escreve o raciocínio e depois o SQL."""
    cadeia = PROMPT_SQL | modelos.obter_chat().with_structured_output(ConsultaSQL)
    return cadeia.invoke({"pergunta": pergunta, "hoje": config.hoje().isoformat(),
                          "exemplos": EXEMPLOS_SQL, "esquema": db.descrever_esquema()})


def gerar_sql(pergunta: str) -> str:
    return gerar_consulta(pergunta).sql


class EntradaSQL(BaseModel):
    pergunta: str = Field(description="Pergunta completa em português sobre reservas, hóspedes, bloqueios ou faturamento")


@tool(args_schema=EntradaSQL)
def consultar_reservas_sql(pergunta: str) -> str:
    """Responde perguntas sobre os dados do imóvel (reservas, hóspedes, bloqueios, valores,
    faturamento, quem chega ou sai e quando) traduzindo a pergunta em SQL e consultando o banco.
    Passe a pergunta completa em português, com nomes e datas já resolvidos."""
    try:
        sql = validar_sql(gerar_sql(pergunta))
    except ErroSQL as erro:
        return f"Consulta recusada: {erro}. Isso não é permitido: a ferramenta só consulta dados (SELECT)."
    except sqlite3.Error as erro:
        return f"Não consegui ler o esquema do banco ({erro}). Verifique se o banco foi criado."
    try:
        con = db.conectar(somente_leitura=True)
        try:
            linhas = [dict(l) for l in con.execute(sql).fetchall()]
        finally:
            con.close()
    except sqlite3.Error as erro:
        return f"SQL executado:\n{sql}\n\nErro ao executar a consulta: {erro}"
    if not linhas:
        return f"SQL executado:\n{sql}\n\nResultado:\nNenhum registro encontrado."
    corpo = "\n".join("- " + "; ".join(f"{c}: {v}" for c, v in l.items()) for l in linhas)
    return f"SQL executado:\n{sql}\n\nResultado:\n{corpo}"
