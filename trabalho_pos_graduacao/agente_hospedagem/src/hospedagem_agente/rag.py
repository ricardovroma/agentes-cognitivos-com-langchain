"""Recuperação sobre o índice FAISS já construído dos documentos da casa.

Este módulo só carrega e consulta o índice; a indexação fica em scripts/build_index.py.
`buscar` é a busca direta. `buscar_multiconsulta` aplica transformação de consulta
(múltiplas reformulações) para vencer o descompasso de vocabulário entre a pergunta
do hóspede e o texto dos documentos.
"""

from __future__ import annotations

from functools import lru_cache

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from . import config, dummy, modelos

K_PADRAO = 4
SEM_TRECHOS = "Nenhum trecho encontrado nos documentos da casa."


class IndiceAusente(FileNotFoundError):
    """O índice FAISS não está no disco."""


class Consultas(BaseModel):
    """Reformulações de uma pergunta para busca em documentos."""

    consultas: list[str] = Field(description="Três reformulações da pergunta, com vocabulário diferente")


dummy.registrar_exemplo(Consultas(consultas=[
    "animais de estimação de pequeno porte taxa",
    "período de repouso horário convivência vizinhança",
    "eventos e confraternizações no imóvel",
]))

PROMPT_CONSULTAS = ChatPromptTemplate.from_messages([
    ("system",
     "Você reescreve perguntas de hóspedes para buscar em documentos formais de um imóvel de temporada "
     "(regras da casa, guia do hóspede, política de cancelamento, perguntas frequentes, guia do bairro). "
     "Os documentos usam linguagem formal e podem usar palavras diferentes das do hóspede. "
     "Gere exatamente 3 reformulações curtas da pergunta, cada uma trocando os termos coloquiais por "
     "sinônimos formais ou termos mais gerais que um regulamento usaria. Não responda à pergunta."),
    ("human", "{pergunta}"),
])


@lru_cache(maxsize=4)
def _carregar(caminho: str, dummy_ligado: bool) -> FAISS:
    return FAISS.load_local(caminho, modelos.obter_embeddings(), allow_dangerous_deserialization=True)


def carregar_indice() -> FAISS:
    """Carrega do disco o índice existente; não reindexa nada."""
    caminho = config.caminho("CAMINHO_INDICE_DOCS")
    if not (caminho / "index.faiss").exists():
        raise IndiceAusente(f"Índice não encontrado em {caminho}; rode scripts/build_index.py")
    return _carregar(str(caminho), config.modo_dummy())


def _buscar_com_score(pergunta: str, k: int) -> list[tuple[Document, float]]:
    """Trechos com a distância L2 (quanto menor, mais parecido)."""
    return carregar_indice().similarity_search_with_score(pergunta, k=k)


def buscar(pergunta: str, k: int = K_PADRAO) -> list[Document]:
    """Busca direta: a pergunta do usuário vai ao índice como está."""
    return [doc for doc, _ in _buscar_com_score(pergunta, k)]


def gerar_consultas(pergunta: str) -> list[str]:
    cadeia = PROMPT_CONSULTAS | modelos.obter_chat().with_structured_output(Consultas)
    return [c for c in cadeia.invoke({"pergunta": pergunta}).consultas if c.strip()][:3]


def buscar_multiconsulta(pergunta: str, k: int = K_PADRAO) -> list[Document]:
    """Busca com a pergunta original e suas reformulações; une sem duplicatas, melhor score primeiro."""
    melhores: dict[str, tuple[Document, float]] = {}
    for consulta in [pergunta, *gerar_consultas(pergunta)]:
        for doc, score in _buscar_com_score(consulta, k):
            atual = melhores.get(doc.page_content)
            if atual is None or score < atual[1]:
                melhores[doc.page_content] = (doc, score)
    ordenados = sorted(melhores.values(), key=lambda par: par[1])
    return [doc for doc, _ in ordenados[:k]]


def formatar_fontes(docs: list[Document]) -> str:
    if not docs:
        return SEM_TRECHOS
    return "\n\n".join(
        f"[fonte: {d.metadata.get('fonte', '?')} › {d.metadata.get('secao', '?')}]\n{d.page_content}" for d in docs
    )
