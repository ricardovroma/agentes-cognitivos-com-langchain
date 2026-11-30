"""Ferramenta de RAG sobre o índice FAISS existente dos documentos da casa."""

from __future__ import annotations

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .. import rag


class EntradaRegras(BaseModel):
    pergunta: str = Field(description="Dúvida sobre a casa, em português, como o hóspede perguntaria")


@tool(args_schema=EntradaRegras)
def buscar_regras_da_casa(pergunta: str) -> str:
    """Busca nos documentos da Casa Maré Alta (regras da casa, guia do hóspede, política de
    cancelamento, perguntas frequentes, guia do bairro). Use para qualquer dúvida sobre o que é
    permitido, taxas, wi-fi, equipamentos, cancelamento, reembolso ou arredores. Devolve os
    trechos com a fonte; responda apenas com base neles."""
    try:
        return rag.formatar_fontes(rag.buscar_multiconsulta(pergunta))
    except rag.IndiceAusente as erro:
        return f"Base de documentos indisponível: {erro}"
