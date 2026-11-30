"""Funções puras usadas pela aplicação Streamlit (validação e formatação)."""

from __future__ import annotations

from datetime import date

from . import config


def data_br(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def rotulo_reserva(r: dict) -> str:
    return f"#{r['id']} — {r['hospede_nome']} ({data_br(r['checkin'])} a {data_br(r['checkout'])})"


def validar_formulario_reserva(hospede_id: int | None, checkin: date, checkout: date, pessoas: int) -> list[str]:
    """Erros que dá para apontar antes de consultar o banco; lista vazia se estiver tudo certo."""
    erros = []
    if hospede_id is None:
        erros.append("Cadastre e selecione um hóspede antes de criar a reserva.")
    if checkout <= checkin:
        erros.append("A data de check-out deve ser posterior à de check-in.")
    capacidade = config.IMOVEL["capacidade"]
    if not 1 <= pessoas <= capacidade:
        erros.append(f"O número de pessoas deve ficar entre 1 e {capacidade}.")
    return erros


def valor_sugerido(checkin: date, checkout: date) -> float:
    """Valor pela diária base, com o desconto semanal; 0 se as datas forem inválidas."""
    noites = (checkout - checkin).days
    if noites <= 0:
        return 0.0
    i = config.IMOVEL
    total = noites * i["diaria_base"]
    if noites >= i["noites_para_desconto"]:
        total *= 1 - i["desconto_semanal"]
    return round(total, 2)
