"""Gera os notebooks a partir das fontes em notebooks/_fontes/*.txt.

Formato da fonte: células separadas por linhas `#%% md` (texto) ou `#%% code` (código).
Uso: uv run python scripts/gerar_notebooks.py [nome ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

import nbformat

RAIZ = Path(__file__).resolve().parents[1]
FONTES = RAIZ / "notebooks" / "_fontes"

TABELA_RUBRICA = """> **Rubrica x APIs modernas.** A rubrica cita nomes de APIs antigas do LangChain. Por decisão da
> disciplina, este projeto usa apenas as versões modernas (LangChain 1.x), como nas aulas.
>
> | Rubrica cita | O projeto usa | Onde |
> |---|---|---|
> | `initialize_agent` + `ZERO_SHOT_REACT_DESCRIPTION` | `create_agent` (mesmo ciclo raciocinar-agir) | notebooks 02 e 05 |
> | `RouterChain` | triagem + `RunnableLambda` que escolhe a chain | notebook 02 |
> | `ConversationBufferMemory` | histórico de mensagens da sessão (checkpointer) | notebooks 02 e 03 |
> | `create_openai_tools_agent` + `AgentExecutor` | `create_agent` (o executor é o próprio grafo) | notebook 05 |
> | `RunnableWithMessageHistory` | demonstrado, ao lado do checkpointer | notebook 05 |"""

PREPARO = '''# Preparação comum a todos os notebooks
import logging, os, sys, warnings
from pathlib import Path

RAIZ = Path.cwd().resolve()
RAIZ = RAIZ.parent if RAIZ.name == "notebooks" else RAIZ
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts"), str(RAIZ)]
warnings.filterwarnings("ignore")

# Os notebooks usam banco, memória e data próprios: executá-los não mexe nos dados da aplicação
# Streamlit, e a narrativa ("essa semana", "o próximo feriado") é a mesma em qualquer dia.
os.environ.setdefault("HOSPEDAGEM_HOJE", "2026-11-10")
os.environ.setdefault("HOSPEDAGEM_CAMINHO_DB", str(RAIZ / "data" / "notebooks.sqlite"))
os.environ.setdefault("HOSPEDAGEM_CAMINHO_CHECKPOINT", str(RAIZ / "data" / "notebooks_checkpoints.sqlite"))

from hospedagem_agente import config
os.environ.setdefault("HOSPEDAGEM_CAMINHO_INDICE_MEMORIA",
                      str(RAIZ / "data" / ("memoria_notebooks_dummy" if config.modo_dummy() else "memoria_notebooks")))
print("Modo:", "DUMMY (sem chaves; respostas de exemplo)" if config.modo_dummy() else f"real ({config.MODELO_CHAT})")
print("Hoje:", config.hoje())'''


def gerar(fonte: Path) -> Path:
    nb = nbformat.v4.new_notebook()
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    tipo, linhas = None, []

    def fechar() -> None:
        if tipo is None:
            return
        texto = "\n".join(linhas).strip("\n").replace("{{TABELA_RUBRICA}}", TABELA_RUBRICA).replace("{{PREPARO}}", PREPARO)
        if texto:
            nb.cells.append(nbformat.v4.new_markdown_cell(texto) if tipo == "md" else nbformat.v4.new_code_cell(texto))

    for linha in fonte.read_text(encoding="utf-8").splitlines():
        if linha.strip() in ("#%% md", "#%% code"):
            fechar()
            tipo, linhas = linha.split()[1], []
        else:
            linhas.append(linha)
    fechar()
    destino = RAIZ / "notebooks" / f"{fonte.stem}.ipynb"
    nbformat.write(nb, destino)
    return destino


if __name__ == "__main__":
    nomes = sys.argv[1:]
    for fonte in sorted(FONTES.glob("*.txt")):
        if not nomes or fonte.stem in nomes or fonte.stem[:2] in nomes:
            print("gerado:", gerar(fonte).name)
