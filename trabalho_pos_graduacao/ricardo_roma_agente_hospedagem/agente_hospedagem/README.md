# Maré — agente de gestão de imóvel de temporada

Projeto final da disciplina **Agentes Cognitivos com LangChain** (Infnet, 26E4_2).
**Autor:** Ricardo Vieira Roma

O **Maré** é o assistente do anfitrião da *Casa Maré Alta* (imóvel fictício em Ubatuba-SP). Um único
agente (`create_agent`, LangChain 1.x) que consulta as reservas (text-to-query sobre SQLite), os
documentos da casa (RAG sobre FAISS), a previsão do tempo (Open-Meteo) e os feriados (BrasilAPI),
mantém memória de curto e de longo prazo e verifica as próprias respostas antes de devolvê-las.
Os dados entram por formulários em uma aplicação Streamlit, que também traz o chat.

## Como rodar

Pré-requisitos: Python 3.12+ e [uv](https://docs.astral.sh/uv/).

```bash
uv sync                               # instala as dependências (versões fixadas em uv.lock)
uv run pytest                         # testes (rodam sem chaves, em modo dummy)
uv run python scripts/seed_db.py      # cria o banco com os dados de exemplo
uv run streamlit run app.py           # abre a aplicação (formulários + chat)
```

### Sem chaves de API (modo dummy)

Sem `OPENAI_API_KEY` no ambiente — ou com `HOSPEDAGEM_DUMMY=1` — o projeto roda em **modo dummy**:

- o modelo de chat é substituído por um modelo local que segue um roteiro de palavras-chave;
- os embeddings são locais e determinísticos (índice próprio em `data/faiss_index_dummy/`);
- as duas APIs externas devolvem respostas gravadas das APIs reais (`data/fixtures/`);
- banco, validações, ferramentas de lógica fixa, execução de SQL e busca no FAISS rodam de verdade.

O modo dummy garante que **todo o código executa** sem credenciais; as respostas do modelo, nele, são
de exemplo. Os notebooks foram entregues com as saídas da execução real já gravadas.

```bash
HOSPEDAGEM_DUMMY=1 uv run streamlit run app.py
HOSPEDAGEM_DUMMY=1 uv run jupyter nbconvert --to notebook --execute --output-dir saida_dummy notebooks/*.ipynb
```

### Com chaves de API

```bash
cp .env.example .env     # preencha OPENAI_API_KEY e, para rastros e avaliação, LANGSMITH_API_KEY
uv run streamlit run app.py
uv run python -m avaliacao.rodar      # roda os experimentos no LangSmith (grava relatorio/evidencias/avaliacao.json)
```

As duas APIs externas (Open-Meteo e BrasilAPI) são públicas e não pedem chave.

## Estrutura

```
app.py                      aplicação Streamlit: formulários + chat
src/hospedagem_agente/
  config.py                 caminhos, modelos, modo dummy, data de "hoje"
  db.py · exemplo.py        banco SQLite, validações e dados de exemplo
  prompts.py                templates e prompt de sistema (PTCF, few-shot, passo a passo)
  chains.py                 chain MVP (triagem), sequencial, paralela, roteador, callback de log
  tools/                    as 9 ferramentas do agente e o catálogo que as documenta
  rag.py                    carga do índice FAISS existente e transformação de consulta
  memory.py                 janela, resumo e memória de longo prazo (vetorial, em disco)
  verificacao.py            verificação das respostas (NLI + coerência lógica)
  agent.py                  o agente único e a função responder()
  dummy.py · modelos.py     modo dummy e fábrica de modelos
  ui.py · exibir.py         funções de apoio da aplicação e dos notebooks
data/
  docs/                     documentos fictícios do imóvel
  faiss_index/              índice já construído (embeddings reais)
  faiss_index_dummy/        índice para o modo dummy
  fixtures/                 respostas gravadas das APIs externas
notebooks/                  01 a 05, um por fase (em _fontes/ estão os textos de origem)
avaliacao/                  casos de teste, avaliadores e o script dos experimentos no LangSmith
scripts/                    seed_db, build_index, gerar_notebooks, checar_sql, evidências, verificar_entrega
relatorio/                  relatório técnico (PDF), evidências e capturas de tela
tests/                      testes automatizados
```

## Os notebooks

| Notebook | Fase do enunciado |
|---|---|
| `01_chain_mvp.ipynb` | Da ideia ao MVP: chain executável com entrada e saída estruturadas |
| `02_agente_react.ipynb` | Ferramentas, raciocínio ReAct e prompts avançados |
| `03_memoria_chatbot.ipynb` | Memória de curto e longo prazo: o agente vira chatbot |
| `04_ferramentas_rag.ipynb` | Ferramentas externas e RAG existente |
| `05_agente_integrador.ipynb` | Agente integrador, verificação de respostas e avaliação com LangSmith |

Os notebooks usam banco, memória e data próprios (`HOSPEDAGEM_HOJE=2026-11-10`), de modo que a
narrativa ("essa semana", "o próximo feriado") é a mesma em qualquer dia e executá-los não altera os
dados da aplicação. Para regerar um notebook a partir da fonte: `uv run python scripts/gerar_notebooks.py 03`.

## Onde está cada item da rubrica

| # | Item da rubrica | Onde |
|---|---|---|
| 1.1 | Anatomia, arquitetura cognitiva, tipo e maturidade agêntica | notebook 01, seções 2 e 3 |
| 1.2 | Arquitetura de planejamento e memória aumentada | notebook 01, seção 4 |
| 1.3 | Templates com `PromptTemplate` / `ChatPromptTemplate` | notebook 01, seção 5 · `prompts.py` |
| 1.4 | Output parser com saída em JSON | notebook 01, seção 6 · `chains.py` |
| 1.5 | Interface Runnable (`invoke`, `batch`, `stream`) e `@chain` | notebook 01, seções 7 e 8 |
| 1.6 | LCEL e justificativa da escolha | notebook 01, seções 8 e 9 |
| 2.1 | Comparação de orquestradores e escolha do LangChain | notebook 02, seção 1 |
| 2.2 | Agente com ferramentas e memória; padrão ReAct | notebook 02, seção 2 · `agent.py` |
| 2.3 | Chains sequenciais/paralelas e roteamento dinâmico | notebook 02, seções 3 e 4 · `chains.py` |
| 2.4 | API externa via function calling | notebook 02, seção 5 · `tools/apis.py` |
| 2.5 | Prompt PTCF, few-shot e chain-of-thought | notebook 02, seção 6 · `prompts.py` |
| 2.6 | Componentes de confiabilidade e justificativas | notebook 02, seções 7 e 8 |
| 3.1 | Curto x longo prazo com a taxonomia CoALA | notebook 03, seção 1 |
| 3.2 | Janela de contexto: sliding window / sumarização + busca vetorial | notebook 03, seção 2 · `memory.py` |
| 3.3 | Comparação de ferramentas de memória | notebook 03, seção 3 |
| 3.4 | Chatbot com memória de curto prazo | notebook 03, seção 4 |
| 3.5 | Intenção e extração de entidades | notebook 03, seção 5 |
| 3.6 | Validação em conversa real de múltiplos turnos | notebook 03, seções 6 e 7 |
| 4.1 | Ferramentas hardcoded x semânticas | notebook 04, seção 1 · `tools/__init__.py` |
| 4.2 | APIs internas e externas por tipo de uso | notebook 04, seção 2 |
| 4.3 | Text-to-query | notebook 04, seção 3 · `tools/sql.py` |
| 4.4 | Agente de recuperação sobre índice FAISS existente | notebook 04, seção 4 · `rag.py` |
| 4.5 | Falha real de recuperação diagnosticada e corrigida | notebook 04, seções 5 a 7 · `relatorio/evidencias/falha_recuperacao.md` |
| 5.1 | Verificação de consistência factual e coerência lógica | notebook 05, seção 1 · `verificacao.py` |
| 5.2 | Agente único com RAG, SQL e API sob um executor | notebook 05, seção 2 · `agent.py` |
| 5.3 | Executor do agente | notebook 05, seção 2 |
| 5.4 | Histórico com `RunnableWithMessageHistory` | notebook 05, seção 3 |
| 5.5 | Interface Streamlit | `app.py` · notebook 05, seção 5 · `tests/test_app.py` |
| 5.6 | Avaliação de qualidade e trajetória no LangSmith | notebook 05, seção 4 · `avaliacao/` · `relatorio/evidencias/avaliacao.json` |

### Rubrica x APIs modernas

A rubrica cita nomes de APIs antigas do LangChain. Por decisão da disciplina, o projeto usa apenas as
versões modernas (LangChain 1.x), como nas aulas:

| Rubrica cita | O projeto usa |
|---|---|
| `initialize_agent` + `ZERO_SHOT_REACT_DESCRIPTION` | `create_agent` (mesmo ciclo raciocinar-agir) |
| `RouterChain` | triagem + `RunnableLambda` que escolhe a chain |
| `ConversationBufferMemory` | histórico de mensagens da sessão (checkpointer) |
| `create_openai_tools_agent` + `AgentExecutor` | `create_agent` (o executor é o próprio grafo) |
| `RunnableWithMessageHistory` | demonstrado no notebook 05, ao lado do checkpointer |

## Uso de IA

Este trabalho foi desenvolvido com o apoio do **Claude Code** (Anthropic, modelo Claude), usado na
escrita do código, dos testes, dos notebooks e do rascunho do relatório, a partir de decisões de
projeto tomadas e revisadas pelo autor. O agente em si usa o modelo `gpt-4o-mini` e os embeddings
`text-embedding-3-small` (OpenAI). Detalhes na seção "Uso de IA" do relatório técnico.
