"""Constrói o índice FAISS dos documentos da casa. Rodado uma vez; o índice é entregue pronto.

Uso: uv run python scripts/build_index.py
"""

from __future__ import annotations

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from hospedagem_agente import config, modelos, rag

TAMANHO_TRECHO = 800
SOBREPOSICAO = 100


def carregar_trechos() -> list[Document]:
    por_cabecalho = MarkdownHeaderTextSplitter([("#", "titulo"), ("##", "secao")], strip_headers=True)
    por_tamanho = RecursiveCharacterTextSplitter(chunk_size=TAMANHO_TRECHO, chunk_overlap=SOBREPOSICAO)
    trechos: list[Document] = []
    for arquivo in sorted(config.caminho("CAMINHO_DOCS").glob("*.md")):
        for parte in por_cabecalho.split_text(arquivo.read_text(encoding="utf-8")):
            secao = parte.metadata.get("secao") or parte.metadata.get("titulo", "")
            for pedaco in por_tamanho.split_text(parte.page_content):
                trechos.append(Document(page_content=pedaco, metadata={"fonte": arquivo.name, "secao": secao}))
    return trechos


def construir() -> int:
    trechos = carregar_trechos()
    indice = FAISS.from_documents(trechos, modelos.obter_embeddings())
    destino = config.caminho("CAMINHO_INDICE_DOCS")
    destino.mkdir(parents=True, exist_ok=True)
    indice.save_local(str(destino))
    rag._carregar.cache_clear()
    return len(trechos)


if __name__ == "__main__":
    total = construir()
    modo = "dummy" if config.modo_dummy() else "real"
    print(f"{total} trechos indexados em {config.caminho('CAMINHO_INDICE_DOCS')} (embeddings: {modo})")
