"""Ferramentas de API web externa: clima (Open-Meteo) e feriados (BrasilAPI). Ambas sem chave."""

from __future__ import annotations

from datetime import date

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .. import config, dummy
from ._util import FORMATO_DATA, ler_data

URL_CLIMA = "https://api.open-meteo.com/v1/forecast"
URL_FERIADOS = "https://brasilapi.com.br/api/feriados/v1/{ano}"
TEMPO_LIMITE = 10.0
ALCANCE_PREVISAO_DIAS = 16
DIAS_DA_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


def _num(valor, casas: int = 1) -> str:
    return "?" if valor is None else f"{valor:.{casas}f}".replace(".", ",")


def _obter_json(url: str, parametros: dict | None = None):
    resposta = httpx.get(url, params=parametros, timeout=TEMPO_LIMITE)
    resposta.raise_for_status()
    return resposta.json()


class EntradaClima(BaseModel):
    data: str = Field(description="Dia da previsão, formato AAAA-MM-DD")


@tool(args_schema=EntradaClima)
def previsao_do_tempo(data: str) -> str:
    """Consulta a previsão do tempo (temperatura máxima e mínima, chance e volume de chuva) para um
    dia específico na localização da Casa Maré Alta, em Ubatuba. Só existe previsão para os próximos
    16 dias. Se a pergunta citar um hóspede ou uma reserva, descubra antes a data no banco."""
    dia = ler_data(data)
    if not dia:
        return f"Data inválida. {FORMATO_DATA}"
    distancia = (dia - config.hoje()).days
    if distancia < 0:
        return f"O dia {data} já passou; a previsão cobre apenas datas futuras."
    if distancia >= ALCANCE_PREVISAO_DIAS:
        return (f"Não há previsão para {data}: só há previsão para os próximos {ALCANCE_PREVISAO_DIAS} dias "
                f"(até {date.fromordinal(config.hoje().toordinal() + ALCANCE_PREVISAO_DIAS - 1).isoformat()}).")
    imovel = config.IMOVEL
    sufixo = ""
    if config.modo_dummy():
        dados = dummy.carregar_fixture("open_meteo")
        sufixo = f" {dummy.MARCA_DADOS}"
    else:
        try:
            dados = _obter_json(URL_CLIMA, {
                "latitude": imovel["latitude"], "longitude": imovel["longitude"],
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum",
                "timezone": "America/Sao_Paulo", "start_date": data, "end_date": data,
            })
        except (httpx.HTTPError, ValueError) as erro:
            return f"Serviço de previsão do tempo indisponível no momento ({type(erro).__name__}). Não há dado de clima."
    diario = dados.get("daily", {})
    datas = diario.get("time") or []
    if not datas:
        return f"O serviço de previsão respondeu sem dados para {data}."
    i = datas.index(data) if data in datas else 0
    return (f"Previsão para {data} em {imovel['cidade']} (fonte: Open-Meteo): "
            f"máxima de {_num(diario['temperature_2m_max'][i])} °C, mínima de {_num(diario['temperature_2m_min'][i])} °C, "
            f"probabilidade de chuva de {_num(diario['precipitation_probability_max'][i], 0)}%, "
            f"chuva prevista de {_num(diario['precipitation_sum'][i])} mm.{sufixo}")


class EntradaFeriados(BaseModel):
    ano: int = Field(description="Ano com quatro dígitos, ex.: 2026")


@tool(args_schema=EntradaFeriados)
def feriados_nacionais(ano: int) -> str:
    """Lista os feriados nacionais do Brasil em um ano, com data e dia da semana, marcando os que
    ainda vão acontecer. Use para perguntas sobre feriados, fins de semana prolongados e datas de
    alta procura. Para saber se há vaga em um feriado, combine com verificar_disponibilidade."""
    if not 1900 <= ano <= 2199:
        return "Informe um ano entre 1900 e 2199."
    sufixo = ""
    if config.modo_dummy():
        try:
            feriados = dummy.carregar_fixture(f"brasilapi_feriados_{ano}")
        except FileNotFoundError:
            return f"Sem dados de exemplo de feriados para {ano} no modo dummy."
        sufixo = f"\n{dummy.MARCA_DADOS}"
    else:
        try:
            feriados = _obter_json(URL_FERIADOS.format(ano=ano))
        except (httpx.HTTPError, ValueError) as erro:
            return f"Serviço de feriados indisponível no momento ({type(erro).__name__}). Não há dado de feriados."
    hoje = config.hoje()
    linhas = [f"Feriados nacionais de {ano} (fonte: BrasilAPI); hoje é {hoje.isoformat()}:"]
    for f in feriados:
        dia = ler_data(f.get("date", ""))
        if not dia:
            continue
        situacao = "próximo" if dia >= hoje else "já passou"
        linhas.append(f"- {dia.isoformat()} ({DIAS_DA_SEMANA[dia.weekday()]}): {f.get('name', '?')} — {situacao}")
    return "\n".join(linhas) + sufixo


FERRAMENTAS_API = [previsao_do_tempo, feriados_nacionais]
