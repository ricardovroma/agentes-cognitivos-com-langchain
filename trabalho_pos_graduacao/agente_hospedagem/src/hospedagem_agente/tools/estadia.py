"""Ferramentas hardcoded: lógica fixa, sem interpretação do modelo."""

from __future__ import annotations

import sqlite3
from datetime import timedelta

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .. import config, db
from ._util import FORMATO_DATA, ler_data, reais

MAX_DIAS_CONSULTA = 62


class EntradaEstadia(BaseModel):
    checkin: str = Field(description="Data de entrada, formato AAAA-MM-DD")
    checkout: str = Field(description="Data de saída, formato AAAA-MM-DD")
    diaria: float | None = Field(default=None, description="Valor da diária em reais; omita para usar a diária base")


@tool(args_schema=EntradaEstadia)
def calcular_estadia(checkin: str, checkout: str, diaria: float | None = None) -> str:
    """Calcula noites e valor total de uma estadia na Casa Maré Alta, aplicando a regra fixa de
    10% de desconto para 7 noites ou mais. Use sempre que precisar de um valor ou orçamento;
    nunca faça essa conta de cabeça."""
    inicio, fim = ler_data(checkin), ler_data(checkout)
    if not inicio or not fim:
        return f"Data inválida. {FORMATO_DATA}"
    if fim <= inicio:
        return "A data de check-out deve ser posterior à de check-in."
    imovel = config.IMOVEL
    valor_diaria = float(diaria) if diaria else imovel["diaria_base"]
    noites = (fim - inicio).days
    subtotal = noites * valor_diaria
    linhas = [f"Estadia de {checkin} a {checkout}: {noites} noites.",
              f"Diária: {reais(valor_diaria)}. Subtotal: {reais(subtotal)}."]
    total = subtotal
    if noites >= imovel["noites_para_desconto"]:
        abatimento = subtotal * imovel["desconto_semanal"]
        total = subtotal - abatimento
        linhas.append(f"Desconto semanal de 10% (7 noites ou mais): -{reais(abatimento)}.")
    linhas.append(f"Total: {reais(total)}.")
    return "\n".join(linhas)


class EntradaDisponibilidade(BaseModel):
    inicio: str = Field(description="Primeiro dia do período, formato AAAA-MM-DD")
    fim: str = Field(description="Dia de saída (não incluído), formato AAAA-MM-DD")


@tool(args_schema=EntradaDisponibilidade)
def verificar_disponibilidade(inicio: str, fim: str) -> str:
    """Informa, noite a noite, se o imóvel está livre ou ocupado em um período, e por quem
    (reserva confirmada ou bloqueio). Use para perguntas de vaga, calendário e conflito de datas."""
    d_inicio, d_fim = ler_data(inicio), ler_data(fim)
    if not d_inicio or not d_fim:
        return f"Data inválida. {FORMATO_DATA}"
    if d_fim <= d_inicio:
        return "A data final deve ser posterior à inicial."
    if (d_fim - d_inicio).days > MAX_DIAS_CONSULTA:
        return f"Consulte no máximo {MAX_DIAS_CONSULTA} dias por vez."
    try:
        ocupacao = db.conflitos(d_inicio, d_fim)
        if not ocupacao:
            return f"O período de {inicio} a {fim} está totalmente livre."
        noites = []
        dia = d_inicio
        while dia < d_fim:
            motivo = db.conflitos(dia, dia + timedelta(days=1))
            noites.append(f"{dia.isoformat()}: " + ("ocupado — " + "; ".join(motivo) if motivo else "livre"))
            dia += timedelta(days=1)
    except sqlite3.Error as erro:
        return f"Não consegui consultar o banco de reservas ({erro}). Verifique se o banco foi criado."
    livres = sum(1 for n in noites if n.endswith("livre"))
    return (f"Período de {inicio} a {fim}: {len(noites) - livres} noite(s) ocupada(s), {livres} livre(s).\n"
            + "\n".join(noites))
