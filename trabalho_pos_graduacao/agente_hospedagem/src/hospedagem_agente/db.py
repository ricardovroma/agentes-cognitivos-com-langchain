"""Banco SQLite do imóvel: esquema, validações e consultas usadas pelos formulários.

O agente só lê este banco (conexão somente leitura). Quem escreve são os formulários.
Intervalos seguem a convenção de hotelaria: [checkin, checkout), ou seja, o dia do
check-out fica livre para o próximo check-in.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from . import config

CANAIS = ("airbnb", "booking", "direto")
STATUS = ("confirmada", "cancelada", "concluida")

ESQUEMA_SQL = """
CREATE TABLE IF NOT EXISTS imovel (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    nome TEXT NOT NULL,
    cidade TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    capacidade INTEGER NOT NULL,
    diaria_base REAL NOT NULL,
    checkin_hora TEXT NOT NULL,
    checkout_hora TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hospedes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    telefone TEXT DEFAULT '',
    email TEXT DEFAULT '',
    pais TEXT DEFAULT 'Brasil',
    observacoes TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS reservas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hospede_id INTEGER NOT NULL REFERENCES hospedes(id),
    checkin TEXT NOT NULL,            -- data ISO AAAA-MM-DD
    checkout TEXT NOT NULL,           -- data ISO AAAA-MM-DD (dia de saída)
    pessoas INTEGER NOT NULL,         -- total de pessoas na reserva, contando o titular
    valor_total REAL NOT NULL,        -- em reais
    canal TEXT NOT NULL CHECK (canal IN ('airbnb','booking','direto')),
    status TEXT NOT NULL DEFAULT 'confirmada'
        CHECK (status IN ('confirmada','cancelada','concluida')),
    observacoes TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS bloqueios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inicio TEXT NOT NULL,             -- primeiro dia bloqueado
    fim TEXT NOT NULL,                -- dia em que o imóvel volta a ficar livre
    motivo TEXT NOT NULL
);
"""


class ErroDeValidacao(ValueError):
    """Dado de formulário inválido; a mensagem é mostrada ao usuário."""


def conectar(somente_leitura: bool = False) -> sqlite3.Connection:
    caminho = config.caminho("CAMINHO_DB")
    if somente_leitura:
        con = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)
    else:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def criar_esquema() -> None:
    with conectar() as con:
        con.executescript(ESQUEMA_SQL)
        if con.execute("SELECT COUNT(*) FROM imovel").fetchone()[0] == 0:
            i = config.IMOVEL
            con.execute(
                "INSERT INTO imovel VALUES (1,?,?,?,?,?,?,?,?)",
                (i["nome"], i["cidade"], i["latitude"], i["longitude"], i["capacidade"],
                 i["diaria_base"], i["checkin_hora"], i["checkout_hora"]),
            )
    con.close()


def banco_existe() -> bool:
    return config.caminho("CAMINHO_DB").exists()


def _linhas(sql: str, parametros: tuple = ()) -> list[dict]:
    con = conectar()
    try:
        return [dict(l) for l in con.execute(sql, parametros).fetchall()]
    finally:
        con.close()


def _executar(sql: str, parametros: tuple = ()) -> int:
    con = conectar()
    try:
        with con:
            return con.execute(sql, parametros).lastrowid
    finally:
        con.close()


# ---------------------------------------------------------------- hóspedes
def listar_hospedes() -> list[dict]:
    return _linhas("SELECT * FROM hospedes ORDER BY nome")


def criar_hospede(nome: str, telefone: str = "", email: str = "", pais: str = "Brasil",
                  observacoes: str = "") -> int:
    if not nome or not nome.strip():
        raise ErroDeValidacao("Informe o nome do hóspede.")
    return _executar(
        "INSERT INTO hospedes (nome, telefone, email, pais, observacoes) VALUES (?,?,?,?,?)",
        (nome.strip(), telefone.strip(), email.strip(), pais.strip() or "Brasil", observacoes.strip()),
    )


# ---------------------------------------------------------------- reservas
def listar_reservas(status: str | None = None) -> list[dict]:
    sql = ("SELECT r.*, h.nome AS hospede_nome FROM reservas r "
           "JOIN hospedes h ON h.id = r.hospede_id")
    if status:
        return _linhas(sql + " WHERE r.status = ? ORDER BY r.checkin", (status,))
    return _linhas(sql + " ORDER BY r.checkin")


def _validar_intervalo(inicio: date, fim: date, rotulo_inicio: str, rotulo_fim: str) -> None:
    if fim <= inicio:
        raise ErroDeValidacao(f"A data de {rotulo_fim} deve ser posterior à de {rotulo_inicio}.")


def conflitos(inicio: date, fim: date, ignorar_reserva_id: int | None = None) -> list[str]:
    """Descreve o que ocupa o intervalo [inicio, fim): reservas confirmadas e bloqueios."""
    i, f = inicio.isoformat(), fim.isoformat()
    achados = []
    for r in _linhas(
        "SELECT r.id, r.checkin, r.checkout, h.nome FROM reservas r JOIN hospedes h ON h.id = r.hospede_id "
        "WHERE r.status = 'confirmada' AND r.checkin < ? AND ? < r.checkout ORDER BY r.checkin", (f, i)):
        if r["id"] != ignorar_reserva_id:
            achados.append(f"reserva de {r['nome']} ({r['checkin']} a {r['checkout']})")
    for b in _linhas("SELECT * FROM bloqueios WHERE inicio < ? AND ? < fim ORDER BY inicio", (f, i)):
        achados.append(f"bloqueio por {b['motivo']} ({b['inicio']} a {b['fim']})")
    return achados


def periodo_livre(checkin: date, checkout: date, ignorar_reserva_id: int | None = None) -> bool:
    return not conflitos(checkin, checkout, ignorar_reserva_id)


def criar_reserva(hospede_id: int, checkin: date, checkout: date, pessoas: int, valor_total: float,
                  canal: str, observacoes: str = "", status: str = "confirmada") -> int:
    _validar_intervalo(checkin, checkout, "check-in", "check-out")
    capacidade = config.IMOVEL["capacidade"]
    if pessoas < 1:
        raise ErroDeValidacao("Informe ao menos 1 pessoa.")
    if pessoas > capacidade:
        raise ErroDeValidacao(f"O imóvel tem capacidade para {capacidade} pessoas.")
    if canal not in CANAIS:
        raise ErroDeValidacao(f"Canal inválido. Use um de: {', '.join(CANAIS)}.")
    if status not in STATUS:
        raise ErroDeValidacao(f"Status inválido. Use um de: {', '.join(STATUS)}.")
    if valor_total < 0:
        raise ErroDeValidacao("O valor total não pode ser negativo.")
    if not _linhas("SELECT 1 FROM hospedes WHERE id = ?", (hospede_id,)):
        raise ErroDeValidacao("Hóspede não encontrado.")
    if status == "confirmada":
        ocupacao = conflitos(checkin, checkout)
        if ocupacao:
            raise ErroDeValidacao("Período ocupado: " + "; ".join(ocupacao) + ".")
    return _executar(
        "INSERT INTO reservas (hospede_id, checkin, checkout, pessoas, valor_total, canal, status, observacoes) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (hospede_id, checkin.isoformat(), checkout.isoformat(), pessoas, float(valor_total), canal,
         status, observacoes.strip()),
    )


def cancelar_reserva(reserva_id: int) -> None:
    _executar("UPDATE reservas SET status = 'cancelada' WHERE id = ?", (reserva_id,))


# ---------------------------------------------------------------- bloqueios
def listar_bloqueios() -> list[dict]:
    return _linhas("SELECT * FROM bloqueios ORDER BY inicio")


def criar_bloqueio(inicio: date, fim: date, motivo: str) -> int:
    _validar_intervalo(inicio, fim, "início", "fim")
    if not motivo or not motivo.strip():
        raise ErroDeValidacao("Informe o motivo do bloqueio.")
    ocupacao = conflitos(inicio, fim)
    if ocupacao:
        raise ErroDeValidacao("Período ocupado: " + "; ".join(ocupacao) + ".")
    return _executar("INSERT INTO bloqueios (inicio, fim, motivo) VALUES (?,?,?)",
                     (inicio.isoformat(), fim.isoformat(), motivo.strip()))


def remover_bloqueio(bloqueio_id: int) -> None:
    _executar("DELETE FROM bloqueios WHERE id = ?", (bloqueio_id,))


# ---------------------------------------------------------------- text-to-query
def descrever_esquema() -> str:
    """DDL e linhas de exemplo de cada tabela, para o prompt do text-to-query."""
    partes = [ESQUEMA_SQL.strip()]
    for tabela in ("imovel", "hospedes", "reservas", "bloqueios"):
        linhas = _linhas(f"SELECT * FROM {tabela} LIMIT 3")
        partes.append(f"-- Exemplos de {tabela}:")
        partes.extend(f"--   {l}" for l in linhas) if linhas else partes.append("--   (tabela vazia)")
    return "\n".join(partes)
