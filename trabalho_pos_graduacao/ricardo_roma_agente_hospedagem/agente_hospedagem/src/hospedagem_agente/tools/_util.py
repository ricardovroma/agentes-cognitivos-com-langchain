"""Utilidades compartilhadas pelas ferramentas."""

from __future__ import annotations

from datetime import date

FORMATO_DATA = "Use datas no formato AAAA-MM-DD (ex.: 2026-11-14)."


def ler_data(texto: str) -> date | None:
    try:
        return date.fromisoformat(str(texto).strip())
    except ValueError:
        return None


def reais(valor: float) -> str:
    inteiro, centavos = f"{valor:,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{centavos}"
