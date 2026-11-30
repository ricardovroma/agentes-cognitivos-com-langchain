"""Ferramentas de memória de longo prazo: o agente decide o que guardar e quando lembrar."""

from __future__ import annotations

from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .. import memory

VAZIO = "Nenhuma lembrança encontrada."
CABECALHO = ("Lembranças mais próximas da busca (nem todas são sobre o que foi buscado; "
             "cada uma vale só para quem ela cita):")


class EntradaSalvar(BaseModel):
    texto: str = Field(description="O fato a lembrar, em uma frase completa e autossuficiente, com nomes e datas")
    tipo: Literal["semantica", "episodica"] = Field(
        default="semantica",
        description="semantica = fato ou preferência duradoura; episodica = algo que aconteceu ou foi combinado em uma data")


@tool(args_schema=EntradaSalvar)
def salvar_lembranca(texto: str, tipo: str = "semantica") -> str:
    """Guarda na memória de longo prazo um fato que deve valer em conversas futuras: preferências do
    anfitrião, particularidades de um hóspede, combinados. Use quando o anfitrião pedir para lembrar
    ou anotar algo, ou quando revelar uma preferência duradoura. Um fato por chamada: se a mensagem
    trouxer dois fatos, chame a ferramenta duas vezes. Escreva sempre o sujeito por extenso
    ("O anfitrião prefere...", "O João Pereira sempre..."). Não use para dados que já estão no
    banco de reservas."""
    lembranca = memory.obter_memoria().salvar(texto, tipo)
    return f"Lembrança salva ({lembranca.tipo}): {lembranca.texto}"


class EntradaBuscar(BaseModel):
    consulta: str = Field(description="Assunto ou nome a procurar nas lembranças")


@tool(args_schema=EntradaBuscar)
def buscar_lembrancas(consulta: str) -> str:
    """Procura na memória de longo prazo fatos, preferências e combinados de conversas anteriores.
    Use antes de redigir mensagens e sempre que a pergunta envolver preferências do anfitrião,
    histórico de um hóspede ou algo combinado no passado."""
    achadas = memory.obter_memoria().buscar(consulta)
    if not achadas:
        return VAZIO
    return (CABECALHO + "\n" + "\n".join(f"- [{l.tipo}, {l.criada_em}] {l.texto}" for l in achadas))


FERRAMENTAS_MEMORIA = [salvar_lembranca, buscar_lembrancas]
