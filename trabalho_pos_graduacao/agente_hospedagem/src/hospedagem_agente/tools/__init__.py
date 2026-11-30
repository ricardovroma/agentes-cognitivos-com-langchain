"""Ferramentas do agente, agrupadas por tipo. `CATALOGO` documenta cada uma."""

from __future__ import annotations

from langchain_core.tools import BaseTool

from .apis import FERRAMENTAS_API, feriados_nacionais, previsao_do_tempo
from .estadia import calcular_estadia, verificar_disponibilidade
from .lembrancas import FERRAMENTAS_MEMORIA, buscar_lembrancas, salvar_lembranca
from .mensagem import redigir_mensagem_hospede
from .regras import buscar_regras_da_casa
from .sql import consultar_reservas_sql

FERRAMENTAS_LOCAIS: list[BaseTool] = [
    calcular_estadia, verificar_disponibilidade, consultar_reservas_sql,
    buscar_regras_da_casa, redigir_mensagem_hospede,
]

# tipo: hardcoded | semantica | api | text-to-query | rag | memoria
CATALOGO: dict[str, dict] = {
    "calcular_estadia": {
        "tipo": "hardcoded",
        "descricao": "Noites e valor total, com a regra fixa de 10% de desconto para 7 noites ou mais.",
        "logica": "Aritmética em Python; mesmo resultado para a mesma entrada."},
    "verificar_disponibilidade": {
        "tipo": "hardcoded",
        "descricao": "Noites livres e ocupadas em um período, com o motivo da ocupação.",
        "logica": "SQL fixo sobre reservas confirmadas e bloqueios."},
    "consultar_reservas_sql": {
        "tipo": "text-to-query",
        "descricao": "Pergunta em português traduzida em SELECT e executada em conexão somente leitura.",
        "logica": "LLM gera o SQL; validação determinística (um SELECT, sem escrita, com LIMIT) antes de executar."},
    "buscar_regras_da_casa": {
        "tipo": "rag",
        "descricao": "Trechos dos documentos da casa, com a fonte, a partir do índice FAISS existente.",
        "logica": "Múltiplas consultas (reformulações pelo LLM) + busca vetorial; une sem duplicatas."},
    "redigir_mensagem_hospede": {
        "tipo": "semantica",
        "descricao": "Rascunho de mensagem para um hóspede, no tom pedido; nunca envia.",
        "logica": "Texto produzido pelo LLM a partir dos dados da reserva; varia a cada chamada."},
    "previsao_do_tempo": {
        "tipo": "api",
        "descricao": "Previsão do tempo para um dia na localização do imóvel (Open-Meteo, web API pública, sem chave).",
        "logica": "GET HTTP com tempo limite de 10 s; recusa datas passadas ou além de 16 dias."},
    "feriados_nacionais": {
        "tipo": "api",
        "descricao": "Feriados nacionais de um ano, com dia da semana (BrasilAPI, web API pública, sem chave).",
        "logica": "GET HTTP com tempo limite de 10 s; marca os feriados que ainda vão acontecer."},
    "salvar_lembranca": {
        "tipo": "memoria",
        "descricao": "Guarda um fato (semântico) ou um combinado (episódico) na memória de longo prazo.",
        "logica": "Gravação em índice vetorial FAISS persistido em disco; texto repetido não duplica."},
    "buscar_lembrancas": {
        "tipo": "memoria",
        "descricao": "Recupera lembranças de conversas anteriores por similaridade.",
        "logica": "Busca vetorial (k=3) no índice de lembranças."},
}
