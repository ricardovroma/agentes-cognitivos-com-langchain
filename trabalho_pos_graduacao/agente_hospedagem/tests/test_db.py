import sqlite3
from datetime import date

import pytest

from hospedagem_agente.db import ErroDeValidacao


def _hospede(db):
    return db.criar_hospede("Ana Lima")


def test_banco_vazio_lista_vazia(banco_tmp):
    assert banco_tmp.listar_reservas() == []
    assert banco_tmp.listar_hospedes() == []
    assert banco_tmp.listar_bloqueios() == []
    assert banco_tmp.periodo_livre(date(2026, 12, 1), date(2026, 12, 5)) is True


def test_criar_reserva_e_listar(banco_tmp):
    h = _hospede(banco_tmp)
    rid = banco_tmp.criar_reserva(h, date(2026, 12, 1), date(2026, 12, 4), 2, 1350.0, "direto")
    reservas = banco_tmp.listar_reservas()
    assert len(reservas) == 1
    r = reservas[0]
    assert r["id"] == rid and r["hospede_nome"] == "Ana Lima"
    assert r["checkin"] == "2026-12-01" and r["checkout"] == "2026-12-04"
    assert r["status"] == "confirmada"


def test_checkout_antes_do_checkin_rejeitado(banco_tmp):
    h = _hospede(banco_tmp)
    with pytest.raises(ErroDeValidacao):
        banco_tmp.criar_reserva(h, date(2026, 12, 5), date(2026, 12, 1), 2, 100.0, "direto")


def test_checkout_igual_checkin_rejeitado(banco_tmp):
    h = _hospede(banco_tmp)
    with pytest.raises(ErroDeValidacao):
        banco_tmp.criar_reserva(h, date(2026, 12, 5), date(2026, 12, 5), 2, 100.0, "direto")


def test_sobreposicao_com_reserva_rejeitada(banco_tmp):
    h = _hospede(banco_tmp)
    banco_tmp.criar_reserva(h, date(2026, 12, 1), date(2026, 12, 5), 2, 100.0, "direto")
    with pytest.raises(ErroDeValidacao, match="ocupado"):
        banco_tmp.criar_reserva(h, date(2026, 12, 4), date(2026, 12, 7), 2, 100.0, "airbnb")


def test_sobreposicao_com_bloqueio_rejeitada(banco_tmp):
    h = _hospede(banco_tmp)
    banco_tmp.criar_bloqueio(date(2026, 12, 10), date(2026, 12, 12), "manutenção")
    with pytest.raises(ErroDeValidacao):
        banco_tmp.criar_reserva(h, date(2026, 12, 11), date(2026, 12, 14), 2, 100.0, "direto")


def test_reserva_colada_e_aceita(banco_tmp):
    h = _hospede(banco_tmp)
    banco_tmp.criar_reserva(h, date(2026, 12, 1), date(2026, 12, 5), 2, 100.0, "direto")
    banco_tmp.criar_reserva(h, date(2026, 12, 5), date(2026, 12, 8), 2, 100.0, "direto")
    assert len(banco_tmp.listar_reservas()) == 2


def test_pessoas_acima_da_capacidade_rejeitado(banco_tmp):
    h = _hospede(banco_tmp)
    with pytest.raises(ErroDeValidacao, match="capacidade"):
        banco_tmp.criar_reserva(h, date(2026, 12, 1), date(2026, 12, 5), 7, 100.0, "direto")


def test_canal_invalido_rejeitado(banco_tmp):
    h = _hospede(banco_tmp)
    with pytest.raises(ErroDeValidacao):
        banco_tmp.criar_reserva(h, date(2026, 12, 1), date(2026, 12, 5), 2, 100.0, "telegrama")


def test_hospede_sem_nome_rejeitado(banco_tmp):
    with pytest.raises(ErroDeValidacao):
        banco_tmp.criar_hospede("   ")


def test_reserva_cancelada_libera_periodo(banco_tmp):
    h = _hospede(banco_tmp)
    rid = banco_tmp.criar_reserva(h, date(2026, 12, 1), date(2026, 12, 5), 2, 100.0, "direto")
    assert banco_tmp.periodo_livre(date(2026, 12, 2), date(2026, 12, 4)) is False
    banco_tmp.cancelar_reserva(rid)
    assert banco_tmp.periodo_livre(date(2026, 12, 2), date(2026, 12, 4)) is True
    assert banco_tmp.listar_reservas(status="cancelada")[0]["id"] == rid


def test_conexao_somente_leitura_nao_escreve(banco_tmp):
    con = banco_tmp.conectar(somente_leitura=True)
    with pytest.raises(sqlite3.OperationalError):
        con.execute("INSERT INTO hospedes (nome) VALUES ('x')")
    con.close()


def test_seed_idempotente(banco_semeado):
    import seed_db

    seed_db.popular()
    assert len(banco_semeado.listar_reservas()) == 30
    assert len(banco_semeado.listar_hospedes()) == 15
    assert len(banco_semeado.listar_reservas(status="cancelada")) == 1
    assert len(banco_semeado.listar_bloqueios()) == 1


def test_seed_tem_marina_no_dia_14_e_joao_duas_vezes(banco_semeado):
    reservas = banco_semeado.listar_reservas()
    marina = [r for r in reservas if r["hospede_nome"] == "Marina Costa"]
    assert marina and marina[0]["checkin"] == "2026-11-14"
    assert len([r for r in reservas if r["hospede_nome"] == "João Pereira"]) == 2


def test_descrever_esquema_cita_tabelas(banco_semeado):
    texto = banco_semeado.descrever_esquema()
    for tabela in ("imovel", "hospedes", "reservas", "bloqueios"):
        assert tabela in texto
