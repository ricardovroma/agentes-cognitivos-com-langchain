from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from hospedagem_agente import db, ui

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def abrir(secao: str | None = None) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60).run()
    if secao:
        at.sidebar.radio[0].set_value(secao).run()
    assert not at.exception, at.exception
    return at


def botao(at: AppTest, rotulo: str):
    return next(b for b in at.button if b.label == rotulo)


def test_validar_formulario_datas_invertidas():
    erros = ui.validar_formulario_reserva(1, date(2026, 12, 5), date(2026, 12, 1), 2)
    assert erros == ["A data de check-out deve ser posterior à de check-in."]


def test_validar_formulario_sem_hospede_e_pessoas_demais():
    erros = ui.validar_formulario_reserva(None, date(2026, 12, 1), date(2026, 12, 5), 9)
    assert len(erros) == 2 and "hóspede" in erros[0] and "6" in erros[1]


def test_validar_formulario_ok():
    assert ui.validar_formulario_reserva(1, date(2026, 12, 1), date(2026, 12, 5), 2) == []


def test_valor_sugerido_aplica_desconto():
    assert ui.valor_sugerido(date(2026, 12, 1), date(2026, 12, 4)) == 1350.0
    assert ui.valor_sugerido(date(2026, 12, 1), date(2026, 12, 8)) == 2835.0
    assert ui.valor_sugerido(date(2026, 12, 5), date(2026, 12, 1)) == 0.0


def test_rotulo_reserva():
    r = {"id": 7, "hospede_nome": "Marina Costa", "checkin": "2026-11-14", "checkout": "2026-11-17"}
    assert ui.rotulo_reserva(r) == "#7 — Marina Costa (14/11/2026 a 17/11/2026)"


def test_app_abre_com_banco_vazio():
    at = abrir()
    assert db.banco_existe() and db.listar_reservas() == []
    assert any("modo dummy" in w.value.lower() for w in at.warning)
    for secao in ("Reservas", "Hóspedes", "Bloqueios", "Lembranças", "Chat"):
        at.sidebar.radio[0].set_value(secao).run()
        assert not at.exception, (secao, at.exception)


def test_carregar_dados_de_exemplo():
    at = abrir()
    botao(at, "Carregar dados de exemplo").click().run()
    assert not at.exception and len(db.listar_reservas()) == 30


def test_app_abre_sem_erro(banco_semeado):
    at = abrir("Reservas")
    assert len(at.dataframe) >= 1


def test_criar_hospede_pelo_formulario():
    at = abrir("Hóspedes")
    at.text_input(key="hospede_nome").set_value("Teste da Silva")
    botao(at, "Salvar hóspede").click().run()
    assert not at.exception and [h["nome"] for h in db.listar_hospedes()] == ["Teste da Silva"]


def test_hospede_sem_nome_mostra_erro():
    at = abrir("Hóspedes")
    botao(at, "Salvar hóspede").click().run()
    assert any("nome" in e.value.lower() for e in at.error) and db.listar_hospedes() == []


def test_criar_reserva_pelo_formulario(banco_semeado):
    at = abrir("Reservas")
    at.selectbox(key="reserva_hospede").set_value("Ana Beatriz Souza")
    at.date_input(key="reserva_checkin").set_value(date(2027, 3, 1))
    at.date_input(key="reserva_checkout").set_value(date(2027, 3, 4))
    at.number_input(key="reserva_pessoas").set_value(2)
    botao(at, "Salvar reserva").click().run()
    assert not at.exception and not at.error
    nova = [r for r in db.listar_reservas() if r["checkin"] == "2027-03-01"]
    assert len(nova) == 1 and nova[0]["valor_total"] == 1350.0 and nova[0]["hospede_nome"] == "Ana Beatriz Souza"


def test_reserva_com_conflito_mostra_erro(banco_semeado):
    at = abrir("Reservas")
    at.date_input(key="reserva_checkin").set_value(date(2026, 11, 15))
    at.date_input(key="reserva_checkout").set_value(date(2026, 11, 18))
    botao(at, "Salvar reserva").click().run()
    assert any("ocupado" in e.value.lower() for e in at.error)
    assert len(db.listar_reservas()) == 30


def test_reserva_datas_invertidas_mostra_erro(banco_semeado):
    at = abrir("Reservas")
    at.date_input(key="reserva_checkin").set_value(date(2027, 3, 5))
    at.date_input(key="reserva_checkout").set_value(date(2027, 3, 1))
    botao(at, "Salvar reserva").click().run()
    assert any("posterior" in e.value for e in at.error) and len(db.listar_reservas()) == 30


def test_criar_bloqueio_pelo_formulario(banco_semeado):
    at = abrir("Bloqueios")
    at.date_input(key="bloqueio_inicio").set_value(date(2027, 4, 1))
    at.date_input(key="bloqueio_fim").set_value(date(2027, 4, 3))
    at.text_input(key="bloqueio_motivo").set_value("pintura")
    botao(at, "Salvar bloqueio").click().run()
    assert not at.error and len(db.listar_bloqueios()) == 2


def test_chat_responde_e_mostra_ferramenta(banco_semeado):
    at = abrir("Chat")
    at.chat_input[0].set_value("Quais são os próximos feriados?").run()
    assert not at.exception
    mensagens = [m for m in at.chat_message]
    assert len(mensagens) == 2 and mensagens[0].name == "user" and mensagens[1].name == "assistant"
    assert any("feriados_nacionais" in s.label for s in at.status)
    assert any("Verificação" in e.label for e in at.expander)


def test_lembranca_aparece_e_pode_ser_apagada():
    from hospedagem_agente import memory

    memory.obter_memoria().salvar("Prefiro tom informal", "semantica")
    at = abrir("Lembranças")
    assert any("Prefiro tom informal" in m.value for m in at.markdown)
    botao(at, "Apagar").click().run()
    assert memory.obter_memoria().listar() == []
