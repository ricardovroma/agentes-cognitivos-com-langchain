import httpx
import pytest
import respx

from hospedagem_agente import dummy, tools
from hospedagem_agente.tools import apis

URL_CLIMA = "https://api.open-meteo.com/v1/forecast"
URL_FERIADOS = "https://brasilapi.com.br/api/feriados/v1/2026"

CLIMA_OK = {"daily": {"time": ["2026-11-14"], "temperature_2m_max": [27.4], "temperature_2m_min": [19.1],
                      "precipitation_probability_max": [80], "precipitation_sum": [12.3]}}
FERIADOS_OK = [
    {"date": "2026-01-01", "name": "Confraternização mundial", "type": "national"},
    {"date": "2026-11-15", "name": "Proclamação da República", "type": "national"},
    {"date": "2026-12-25", "name": "Natal", "type": "national"},
]


@pytest.fixture
def modo_real(monkeypatch):
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "0")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")


@respx.mock
def test_previsao_formata_resposta(modo_real):
    rota = respx.get(URL_CLIMA).mock(return_value=httpx.Response(200, json=CLIMA_OK))
    saida = apis.previsao_do_tempo.invoke({"data": "2026-11-14"})
    assert "27,4" in saida and "19,1" in saida and "80%" in saida and "12,3 mm" in saida
    assert "Ubatuba" in saida
    parametros = dict(rota.calls[0].request.url.params)
    assert parametros["start_date"] == parametros["end_date"] == "2026-11-14"
    assert parametros["latitude"] == "-23.4336" and parametros["timezone"] == "America/Sao_Paulo"


@respx.mock
def test_previsao_data_alem_do_alcance(modo_real):
    saida = apis.previsao_do_tempo.invoke({"data": "2026-12-10"})
    assert "só há previsão para os próximos 16 dias" in saida
    assert not respx.calls


@respx.mock
def test_previsao_ultimo_dia_do_alcance_consulta(modo_real):
    respx.get(URL_CLIMA).mock(return_value=httpx.Response(200, json=CLIMA_OK))
    apis.previsao_do_tempo.invoke({"data": "2026-11-25"})
    assert len(respx.calls) == 1


@respx.mock
def test_previsao_data_passada(modo_real):
    saida = apis.previsao_do_tempo.invoke({"data": "2026-11-01"})
    assert "já passou" in saida and not respx.calls


@respx.mock
def test_previsao_data_invalida(modo_real):
    saida = apis.previsao_do_tempo.invoke({"data": "amanhã"})
    assert "AAAA-MM-DD" in saida and not respx.calls


@respx.mock
def test_previsao_timeout_devolve_aviso(modo_real):
    respx.get(URL_CLIMA).mock(side_effect=httpx.ReadTimeout("lento"))
    assert "indisponível" in apis.previsao_do_tempo.invoke({"data": "2026-11-14"})


@respx.mock
def test_previsao_erro_500_devolve_aviso(modo_real):
    respx.get(URL_CLIMA).mock(return_value=httpx.Response(500))
    assert "indisponível" in apis.previsao_do_tempo.invoke({"data": "2026-11-14"})


@respx.mock
def test_previsao_resposta_sem_dados_devolve_aviso(modo_real):
    respx.get(URL_CLIMA).mock(return_value=httpx.Response(200, json={"daily": {"time": []}}))
    assert "sem dados" in apis.previsao_do_tempo.invoke({"data": "2026-11-14"})


@respx.mock
def test_feriados_lista_e_marca_proximos(modo_real):
    respx.get(URL_FERIADOS).mock(return_value=httpx.Response(200, json=FERIADOS_OK))
    linhas = apis.feriados_nacionais.invoke({"ano": 2026}).splitlines()
    republica = next(l for l in linhas if "Proclamação da República" in l)
    ano_novo = next(l for l in linhas if "Confraternização" in l)
    assert "2026-11-15" in republica and "domingo" in republica and "próximo" in republica
    assert "próximo" not in ano_novo and "já passou" in ano_novo


@respx.mock
def test_feriados_api_fora_do_ar(modo_real):
    respx.get(URL_FERIADOS).mock(side_effect=httpx.ConnectError("sem rede"))
    assert "indisponível" in apis.feriados_nacionais.invoke({"ano": 2026})


@respx.mock
def test_feriados_ano_fora_da_faixa(modo_real):
    saida = apis.feriados_nacionais.invoke({"ano": 1500})
    assert "1900" in saida and not respx.calls


@respx.mock
def test_modo_dummy_nao_usa_rede():
    clima = apis.previsao_do_tempo.invoke({"data": "2026-11-14"})
    feriados = apis.feriados_nacionais.invoke({"ano": 2026})
    assert not respx.calls
    assert dummy.MARCA_DADOS in clima and dummy.MARCA_DADOS in feriados
    assert "Proclamação da República" in feriados


def test_catalogo_inclui_apis():
    assert {t.name for t in tools.FERRAMENTAS_API} == {"previsao_do_tempo", "feriados_nacionais"}
    assert tools.CATALOGO["previsao_do_tempo"]["tipo"] == "api"
