"""Fábrica de modelos: devolve os reais (OpenAI) ou os do modo dummy."""

from __future__ import annotations

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from . import config


def obter_chat(temperatura: float = 0, **kw) -> BaseChatModel:
    if config.modo_dummy():
        from .dummy import ChatDummy

        return ChatDummy()
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=config.MODELO_CHAT, temperature=temperatura, **kw)


def obter_embeddings() -> Embeddings:
    if config.modo_dummy():
        from .dummy import EmbeddingsDummy

        return EmbeddingsDummy()
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=config.MODELO_EMBEDDINGS)
