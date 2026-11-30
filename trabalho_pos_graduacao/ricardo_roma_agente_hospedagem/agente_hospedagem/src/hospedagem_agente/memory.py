"""Memória do agente.

Curto prazo: as mensagens da sessão, mantidas pelo checkpointer do agente; aqui ficam a
janela deslizante (`aparar`) e a sumarização (`resumir`).
Longo prazo: lembranças semânticas (fatos) e episódicas (resumos de conversas) em um
índice vetorial FAISS persistido em disco, separado do índice de documentos.
"""

from __future__ import annotations

import shutil
import threading
import uuid
from typing import Literal

from langchain_community.vectorstores import FAISS
from langchain_core.messages import BaseMessage, SystemMessage, trim_messages
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from . import config, modelos

MAX_TOKENS_JANELA = 3000
MENSAGENS_PARA_RESUMIR = 12
MINIMO_PARA_EPISODIO = 4

PROMPT_RESUMO_CONVERSA = ChatPromptTemplate.from_messages([
    ("system",
     "Resuma a conversa entre o anfitrião de um imóvel de temporada e o assistente em até 3 frases, "
     "em português. Preserve nomes de hóspedes, datas, valores e decisões ou combinados. "
     "Em cada preferência ou pedido, escreva por extenso de quem é: do anfitrião ou de qual hóspede. "
     "Não inclua saudações nem detalhes de como as ferramentas foram usadas."),
    ("human", "{conversa}"),
])


# Prompt do resumo automático feito pelo agente (SummarizationMiddleware); {messages} é preenchido por ele.
PROMPT_RESUMO_AGENTE = (
    "Você está condensando o histórico de uma conversa entre o anfitrião da Casa Maré Alta e o assistente, "
    "porque ela ficou longa. O seu texto vai SUBSTITUIR as mensagens abaixo.\n\n"
    "Regras:\n"
    "- Use SOMENTE o que está escrito nas mensagens. Não complete, não deduza e não invente nomes, datas "
    "ou valores.\n"
    "- Se uma pergunta aparece sem a resposta (ou só com o pedido de uma ferramenta, sem o resultado), "
    "registre apenas 'o anfitrião perguntou X; a resposta não consta neste trecho'.\n"
    "- Preserve com exatidão: nomes de hóspedes, datas, valores, resultados de consultas, preferências e "
    "combinados do anfitrião, e o assunto em andamento.\n"
    "- Escreva em português, em até 8 linhas, sem saudações.\n\n"
    "<mensagens>\n{messages}\n</mensagens>"
)


# ---------------------------------------------------------------- curto prazo
def aparar(mensagens: list[BaseMessage]) -> list[BaseMessage]:
    """Janela deslizante: mantém a mensagem de sistema e as últimas que cabem no limite de tokens."""
    return trim_messages(mensagens, max_tokens=MAX_TOKENS_JANELA, strategy="last",
                         token_counter=count_tokens_approximately, start_on="human", include_system=True)


def _transcrever(mensagens: list[BaseMessage]) -> str:
    papeis = {"human": "Anfitrião", "ai": "Assistente", "tool": "Ferramenta", "system": "Sistema"}
    linhas = []
    for m in mensagens:
        texto = m.content if isinstance(m.content, str) else str(m.content)
        if texto.strip():
            linhas.append(f"{papeis.get(m.type, m.type)}: {texto[:800]}")
    return "\n".join(linhas)


def resumir(mensagens: list[BaseMessage]) -> str:
    """Sumarização: condensa mensagens antigas em poucas frases."""
    cadeia = PROMPT_RESUMO_CONVERSA | modelos.obter_chat() | StrOutputParser()
    return cadeia.invoke({"conversa": _transcrever(mensagens)}).strip()


# ---------------------------------------------------------------- longo prazo
class Lembranca(BaseModel):
    id: str
    texto: str
    tipo: Literal["semantica", "episodica"]
    criada_em: str


class MemoriaLongoPrazo:
    """Lembranças em um índice FAISS em disco. A pasta só passa a existir na primeira gravação."""

    def __init__(self) -> None:
        # O agente executa chamadas de ferramenta em paralelo; o FAISS não é seguro para escrita simultânea.
        self._trava = threading.RLock()
        self.caminho = config.caminho("CAMINHO_INDICE_MEMORIA")
        self._indice: FAISS | None = None
        if (self.caminho / "index.faiss").exists():
            self._indice = FAISS.load_local(str(self.caminho), modelos.obter_embeddings(),
                                            allow_dangerous_deserialization=True)

    def _persistir(self) -> None:
        if self._indice is None or not self._indice.docstore._dict:
            self._indice = None
            shutil.rmtree(self.caminho, ignore_errors=True)
            return
        self.caminho.mkdir(parents=True, exist_ok=True)
        self._indice.save_local(str(self.caminho))

    def listar(self) -> list[Lembranca]:
        if self._indice is None:
            return []
        itens = [Lembranca(**d.metadata) for d in self._indice.docstore._dict.values()]
        return sorted(itens, key=lambda l: (l.criada_em, l.texto))

    def salvar(self, texto: str, tipo: str = "semantica") -> Lembranca:
        with self._trava:
            return self._salvar(texto.strip(), tipo)

    def _salvar(self, texto: str, tipo: str) -> Lembranca:
        existente = next((l for l in self.listar() if l.texto == texto), None)
        if existente:
            return existente
        lembranca = Lembranca(id=uuid.uuid4().hex, texto=texto,
                              tipo=tipo if tipo in ("semantica", "episodica") else "semantica",
                              criada_em=config.hoje().isoformat())
        if self._indice is None:
            self._indice = FAISS.from_texts([texto], modelos.obter_embeddings(),
                                            metadatas=[lembranca.model_dump()], ids=[lembranca.id])
        else:
            self._indice.add_texts([texto], metadatas=[lembranca.model_dump()], ids=[lembranca.id])
        self._persistir()
        return lembranca

    def buscar(self, consulta: str, k: int = 3) -> list[Lembranca]:
        with self._trava:
            if self._indice is None:
                return []
            return [Lembranca(**d.metadata) for d in self._indice.similarity_search(consulta, k=k)]

    def apagar(self, id: str) -> None:  # noqa: A002
        with self._trava:
            if self._indice is not None and id in self._indice.docstore._dict:
                self._indice.delete([id])
                self._persistir()


_instancias: dict[tuple[str, bool], MemoriaLongoPrazo] = {}
_trava_instancias = threading.Lock()


def obter_memoria() -> MemoriaLongoPrazo:
    """Instância única por pasta de memória (e por modo real/dummy)."""
    chave = (str(config.caminho("CAMINHO_INDICE_MEMORIA")), config.modo_dummy())
    with _trava_instancias:
        if chave not in _instancias:
            _instancias[chave] = MemoriaLongoPrazo()
        return _instancias[chave]


def registrar_episodio(mensagens: list[BaseMessage]) -> Lembranca | None:
    """Memória episódica: resume a sessão que terminou e guarda o resumo."""
    conversa = [m for m in mensagens if m.type in ("human", "ai") and str(m.content).strip()]
    if len(conversa) < MINIMO_PARA_EPISODIO:
        return None
    hoje = config.hoje()
    return obter_memoria().salvar(f"Conversa de {hoje.strftime('%d/%m/%Y')}: {resumir(conversa)}", "episodica")


# ---------------------------------------------------------------- gestão da janela de contexto
def montar_contexto(mensagens: list[BaseMessage], pergunta: str, k: int = 3) -> list[BaseMessage]:
    """Monta o contexto de um turno combinando as três técnicas:

    1. sumarização — as mensagens antigas viram um resumo;
    2. janela deslizante — as mensagens recentes ficam literais, dentro do limite de tokens;
    3. busca vetorial — lembranças de longo prazo relevantes para a pergunta atual são trazidas de volta.
    """
    sistema = "\n\n".join(str(m.content) for m in mensagens if m.type == "system")
    conversa = [m for m in mensagens if m.type != "system"]
    antigas, recentes = conversa[:-MENSAGENS_PARA_RESUMIR], conversa[-MENSAGENS_PARA_RESUMIR:]
    partes = [sistema] if sistema else []
    if antigas:
        partes.append("Resumo da conversa até aqui: " + resumir(antigas))
    lembrancas = obter_memoria().buscar(pergunta, k)
    if lembrancas:
        partes.append("Lembranças relevantes de conversas anteriores:\n" + "\n".join(f"- {l.texto}" for l in lembrancas))
    return aparar([SystemMessage("\n\n".join(partes)), *recentes])
