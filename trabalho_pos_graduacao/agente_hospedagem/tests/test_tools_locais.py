import pytest

from hospedagem_agente import tools
from hospedagem_agente.tools import estadia, mensagem, regras, sql
from hospedagem_agente.tools.sql import ErroSQL, validar_sql


def test_calcular_estadia_sem_desconto():
    saida = estadia.calcular_estadia.invoke({"checkin": "2026-11-14", "checkout": "2026-11-17"})
    assert "3 noites" in saida and "R$ 1.350,00" in saida and "desconto" not in saida.lower()


def test_calcular_estadia_com_desconto_semanal():
    saida = estadia.calcular_estadia.invoke({"checkin": "2026-12-01", "checkout": "2026-12-08"})
    assert "7 noites" in saida and "R$ 2.835,00" in saida and "10%" in saida


def test_calcular_estadia_diaria_informada():
    saida = estadia.calcular_estadia.invoke({"checkin": "2026-12-01", "checkout": "2026-12-03", "diaria": 500})
    assert "R$ 1.000,00" in saida


def test_calcular_estadia_datas_invertidas_mensagem():
    saida = estadia.calcular_estadia.invoke({"checkin": "2026-11-17", "checkout": "2026-11-14"})
    assert "posterior" in saida


def test_calcular_estadia_data_invalida_mensagem():
    saida = estadia.calcular_estadia.invoke({"checkin": "amanhã", "checkout": "2026-11-14"})
    assert "AAAA-MM-DD" in saida


def test_disponibilidade_banco_vazio_tudo_livre(banco_tmp):
    saida = estadia.verificar_disponibilidade.invoke({"inicio": "2026-12-01", "fim": "2026-12-05"})
    assert "totalmente livre" in saida


def test_disponibilidade_mostra_ocupacao(banco_semeado):
    saida = estadia.verificar_disponibilidade.invoke({"inicio": "2026-11-13", "fim": "2026-11-16"})
    assert "Marina Costa" in saida and "2026-11-14" in saida
    assert "2026-11-13" in saida and "livre" in saida.lower()


def test_disponibilidade_sem_banco_mensagem(monkeypatch, tmp_path):
    monkeypatch.setenv("HOSPEDAGEM_CAMINHO_DB", str(tmp_path / "nao_existe.sqlite"))
    saida = estadia.verificar_disponibilidade.invoke({"inicio": "2026-12-01", "fim": "2026-12-05"})
    assert "banco" in saida.lower()


def test_validar_sql_aceita_select_e_poe_limit():
    assert validar_sql("SELECT * FROM reservas;") == "SELECT * FROM reservas LIMIT 50"


def test_validar_sql_mantem_limit_existente():
    assert validar_sql("select nome from hospedes limit 3") == "select nome from hospedes limit 3"


def test_validar_sql_remove_cerca_de_codigo():
    assert validar_sql("```sql\nSELECT 1\n```") == "SELECT 1 LIMIT 50"


def test_validar_sql_aceita_with():
    assert validar_sql("WITH t AS (SELECT 1 AS x) SELECT x FROM t").endswith("LIMIT 50")


@pytest.mark.parametrize("ruim", [
    "DELETE FROM reservas",
    "SELECT 1; DROP TABLE reservas",
    "PRAGMA table_info(reservas)",
    "UPDATE reservas SET status='cancelada'",
    "WITH x AS (SELECT 1) DELETE FROM reservas",
    "",
    "explique as reservas",
])
def test_validar_sql_rejeita(ruim):
    with pytest.raises(ErroSQL):
        validar_sql(ruim)


def test_validar_sql_aceita_coluna_chamada_updated():
    assert "updated_at" in validar_sql("SELECT updated_at, created FROM t")


def test_consultar_sql_executa_e_mostra_sql(banco_semeado, monkeypatch):
    monkeypatch.setattr(sql, "gerar_sql", lambda p: "SELECT COUNT(*) AS total FROM reservas")
    saida = sql.consultar_reservas_sql.invoke({"pergunta": "quantas reservas?"})
    assert saida.startswith("SQL executado:\nSELECT COUNT(*) AS total FROM reservas LIMIT 50")
    assert "total: 30" in saida


def test_consultar_sql_invalido_devolve_erro_legivel(banco_semeado, monkeypatch):
    monkeypatch.setattr(sql, "gerar_sql", lambda p: "DROP TABLE reservas")
    saida = sql.consultar_reservas_sql.invoke({"pergunta": "apague tudo"})
    assert "não é permitido" in saida
    assert len(banco_semeado.listar_reservas()) == 30


def test_consultar_sql_erro_de_sintaxe_devolve_mensagem(banco_semeado, monkeypatch):
    monkeypatch.setattr(sql, "gerar_sql", lambda p: "SELECT coluna_que_nao_existe FROM reservas")
    saida = sql.consultar_reservas_sql.invoke({"pergunta": "x"})
    assert "Erro ao executar" in saida and "coluna_que_nao_existe" in saida


def test_consultar_sql_sem_linhas(banco_tmp, monkeypatch):
    monkeypatch.setattr(sql, "gerar_sql", lambda p: "SELECT * FROM reservas")
    assert "Nenhum registro" in sql.consultar_reservas_sql.invoke({"pergunta": "x"})


def test_consultar_sql_no_dummy_roda_de_ponta_a_ponta(banco_semeado):
    saida = sql.consultar_reservas_sql.invoke({"pergunta": "quem chega essa semana?"})
    assert saida.startswith("SQL executado:") and "Resultado:" in saida


def test_buscar_regras_devolve_fontes(monkeypatch):
    import build_index

    build_index.construir()
    saida = regras.buscar_regras_da_casa.invoke({"pergunta": "qual a senha do wifi"})
    assert "[fonte: " in saida


def test_buscar_regras_sem_indice_mensagem():
    saida = regras.buscar_regras_da_casa.invoke({"pergunta": "wifi"})
    assert "build_index" in saida


def test_mensagem_marca_rascunho(banco_semeado):
    saida = mensagem.redigir_mensagem_hospede.invoke({"nome_hospede": "Marina Costa", "objetivo": "boas-vindas"})
    assert saida.rstrip().endswith("(rascunho — não enviado)")


def test_catalogo_cobre_ferramentas_locais():
    nomes = {t.name for t in tools.FERRAMENTAS_LOCAIS}
    assert nomes == {"calcular_estadia", "verificar_disponibilidade", "consultar_reservas_sql",
                     "buscar_regras_da_casa", "redigir_mensagem_hospede"}
    assert nomes <= set(tools.CATALOGO)
    assert tools.CATALOGO["consultar_reservas_sql"]["tipo"] == "text-to-query"
    assert all(t.description for t in tools.FERRAMENTAS_LOCAIS)
