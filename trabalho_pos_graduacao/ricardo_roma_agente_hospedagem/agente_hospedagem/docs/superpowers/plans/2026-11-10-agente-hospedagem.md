# Agente de Hospedagem — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar o projeto final da disciplina: um agente único de gestão de imóvel de temporada, com 5 notebooks, app Streamlit, avaliação no LangSmith e relatório PDF.

**Architecture:** Um pacote Python (`hospedagem_agente`) concentra banco, ferramentas, prompts, memória, verificação e a montagem do agente com `create_agent`. Notebooks, Streamlit e avaliação importam desse pacote e usam a mesma função `responder()`. Um modo dummy troca modelo, embeddings e APIs por versões locais.

**Tech Stack:** Python 3.12, uv, langchain 1.x, langchain-openai, langchain-community, langgraph + langgraph-checkpoint-sqlite, faiss-cpu, langsmith, streamlit, httpx, pydantic, python-dotenv, pytest, respx, jupyter/nbconvert.

**Spec:** `docs/superpowers/specs/2026-11-10-agente-hospedagem-design.md` (ler antes de qualquer tarefa).

Todos os caminhos abaixo são relativos a
`/home/roma/Projects/POS/Agentes Cognitivos com LangChain/trabalho_pos_graduacao/projeto_trabalho/`.

## Global Constraints

- Agente construído com `from langchain.agents import create_agent`. Proibido: `initialize_agent`, `RouterChain`, `ConversationBufferMemory`, `create_openai_tools_agent`, `AgentExecutor`, pacote `langchain-classic`.
- Modelo `gpt-4o-mini`, temperatura 0; embeddings `text-embedding-3-small`.
- Todo texto voltado ao usuário, docstrings de ferramentas, prompts, notebooks e relatório em português.
- Nenhuma chave em arquivo versionado. Chaves só em `.env` (ignorado pelo git). Origem: `../../projeto/.secrets.toml`.
- Não tocar em `../../projeto/` além de ler as chaves.
- O agente nunca escreve no banco de reservas; só os formulários escrevem.
- Toda evidência do relatório e toda saída salva em notebook vem de execução real.
- Modo dummy ativo quando `HOSPEDAGEM_DUMMY=1` ou quando `OPENAI_API_KEY` está ausente.
- Cada notebook abre com a lista dos itens de rubrica que cobre e a tabela "Rubrica x APIs modernas" da seção 11 do spec.
- Imóvel fictício fixo: **Casa Maré Alta**, Ubatuba-SP, latitude `-23.4336`, longitude `-45.0838`, capacidade 6, diária base `450.00`, check-in `15:00`, check-out `11:00`, desconto de 10% para 7 noites ou mais.
- "Hoje" vem sempre de `config.hoje()`; nunca chamar `date.today()` direto.
- Um commit ao fim de cada tarefa.

## Review Focus

1. **Banco vazio** (nenhuma reserva ou hóspede): ferramentas e telas respondem "nenhum registro", sem exceção. → teste na Tarefa 2 e 5.
2. **SQL gerado inválido ou que não é um único `SELECT`**: a ferramenta devolve mensagem de erro legível ao agente e nada é alterado. → teste na Tarefa 5.
3. **API externa fora do ar, lenta ou data fora do alcance da previsão**: a ferramenta devolve aviso claro; o agente segue sem inventar dados. → teste na Tarefa 6.
4. **Datas ruins nos formulários**: check-out igual ou anterior ao check-in, sobreposição com reserva confirmada ou bloqueio, pessoas acima da capacidade. → teste na Tarefa 2.
5. **Arquivos de estado ausentes na primeira execução**: índice de lembranças inexistente é criado vazio; índice de documentos ausente gera erro que cita `scripts/build_index.py`. → teste nas Tarefas 4 e 8.

---

### Task 1: Esqueleto do projeto e configuração

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `.env.example`, `.env`, `src/hospedagem_agente/__init__.py`, `src/hospedagem_agente/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces (`config.py`):
  - `RAIZ: Path` (pasta `projeto_trabalho`), `DADOS: Path` (`RAIZ/"data"`)
  - `CAMINHO_DB`, `CAMINHO_INDICE_DOCS` (`data/faiss_index`), `CAMINHO_INDICE_MEMORIA` (`data/memoria`), `CAMINHO_CHECKPOINT` (`data/checkpoints.sqlite`), `CAMINHO_FIXTURES` (`data/fixtures`) — cada um com override por variável `HOSPEDAGEM_<NOME>` para os testes
  - `MODELO_CHAT = "gpt-4o-mini"`, `MODELO_EMBEDDINGS = "text-embedding-3-small"`
  - `modo_dummy() -> bool`
  - `hoje() -> date` — lê `HOSPEDAGEM_HOJE` (formato `AAAA-MM-DD`) se existir; senão a data do sistema
  - `IMOVEL: dict` com os valores fixos de Global Constraints

- [ ] **Step 1:** `git init` na pasta `projeto_trabalho`; `.gitignore` com `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `data/*.sqlite`, `data/memoria/`, `.ipynb_checkpoints/`. `data/faiss_index/` e `data/fixtures/` **são** versionados.
- [ ] **Step 2:** `pyproject.toml` (pacote `hospedagem_agente` em `src/`, Python `>=3.12`) com as dependências do Tech Stack; grupo dev com `pytest`, `respx`, `jupyter`, `nbconvert`. Rodar `uv sync`.
- [ ] **Step 3:** Conferir as APIs que o plano assume e anotar o resultado no topo deste arquivo se algo divergir:

```bash
uv run python -c "
from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_community.vectorstores import FAISS
import langchain, langgraph; print(langchain.__version__)"
```
Expected: imprime uma versão `1.x` sem `ImportError`. Se `SummarizationMiddleware` não existir, a Tarefa 9 usa um middleware `before_model` próprio com `trim_messages`.

- [ ] **Step 4:** Escrever `tests/test_config.py`:

```python
def test_dummy_ligado_por_variavel(monkeypatch):
    monkeypatch.setenv("HOSPEDAGEM_DUMMY", "1"); assert config.modo_dummy() is True
def test_dummy_ligado_sem_chave(monkeypatch):
    monkeypatch.delenv("HOSPEDAGEM_DUMMY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False); assert config.modo_dummy() is True
def test_dummy_desligado_com_chave(monkeypatch):
    monkeypatch.delenv("HOSPEDAGEM_DUMMY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x"); assert config.modo_dummy() is False
def test_hoje_fixavel(monkeypatch):
    monkeypatch.setenv("HOSPEDAGEM_HOJE", "2026-11-10"); assert config.hoje() == date(2026, 11, 10)
```
- [ ] **Step 5:** Rodar `uv run pytest tests/test_config.py -v` → FAIL (módulo não existe).
- [ ] **Step 6:** Implementar `config.py`. `load_dotenv(RAIZ/".env")` no import, sem sobrescrever variáveis já definidas.
- [ ] **Step 7:** Rodar de novo → PASS.
- [ ] **Step 8:** `.env.example` com `OPENAI_API_KEY=`, `LANGSMITH_API_KEY=`, `LANGSMITH_TRACING=true`, `LANGSMITH_PROJECT=agente-hospedagem`, `HOSPEDAGEM_DUMMY=0`. Criar `.env` copiando as duas chaves de `../../projeto/.secrets.toml` (sem imprimi-las no terminal); `chmod 600 .env`.
- [ ] **Step 9:** Commit `chore: esqueleto do projeto e configuração`. Conferir com `git status --ignored` que `.env` está ignorado.

---

### Task 2: Banco SQLite e dados de exemplo

**Files:**
- Create: `src/hospedagem_agente/db.py`, `scripts/seed_db.py`
- Test: `tests/test_db.py`, `tests/conftest.py`

**Interfaces:**
- Consumes: `config.CAMINHO_DB`, `config.IMOVEL`, `config.hoje()`
- Produces (`db.py`):
  - `ESQUEMA_SQL: str` — tabelas `imovel`, `hospedes`, `reservas`, `bloqueios` conforme seção 6 do spec. Datas em texto ISO. `reservas.canal` ∈ `airbnb|booking|direto`; `reservas.status` ∈ `confirmada|cancelada|concluida` (com `CHECK`).
  - `conectar(somente_leitura: bool = False) -> sqlite3.Connection` — leitura usa URI `file:...?mode=ro`; `row_factory = sqlite3.Row`
  - `criar_esquema() -> None`
  - `listar_hospedes() -> list[dict]`, `criar_hospede(nome, telefone="", email="", pais="Brasil", observacoes="") -> int`
  - `listar_reservas(status: str | None = None) -> list[dict]`
  - `criar_reserva(hospede_id, checkin: date, checkout: date, pessoas: int, valor_total: float, canal: str, observacoes="") -> int`
  - `cancelar_reserva(reserva_id: int) -> None`
  - `listar_bloqueios() -> list[dict]`, `criar_bloqueio(inicio: date, fim: date, motivo: str) -> int`
  - `periodo_livre(checkin: date, checkout: date, ignorar_reserva_id: int | None = None) -> bool` — considera reservas `confirmada` e bloqueios; check-out de uma no mesmo dia do check-in de outra **não** é conflito
  - `class ErroDeValidacao(ValueError)`
  - `descrever_esquema() -> str` — DDL + 3 linhas de exemplo por tabela, para o prompt do text-to-query
- Produces (`seed_db.py`): `popular(caminho: Path | None = None) -> None`, idempotente (apaga e recria). 15 hóspedes, 30 reservas entre 2026-08-01 e 2027-01-31 com data de referência fixa `2026-11-10`, incluindo: 1 cancelada, 1 bloqueio de manutenção, 1 reserva cobrindo 2026-11-15 (feriado), 1 hóspede chamado **João Pereira** com 2 estadias, 1 reserva de **Marina Costa** com check-in em 2026-11-14.
- Produces (`conftest.py`): fixture `banco_tmp` (aponta `HOSPEDAGEM_CAMINHO_DB` para `tmp_path`, cria esquema vazio) e `banco_semeado`.

- [ ] **Step 1:** Escrever `tests/test_db.py` com estes casos (nomes exatos):
  - `test_banco_vazio_lista_vazia` — `listar_reservas() == []` e `periodo_livre(...) is True`
  - `test_criar_reserva_e_listar`
  - `test_checkout_antes_do_checkin_rejeitado` — levanta `ErroDeValidacao`
  - `test_checkout_igual_checkin_rejeitado`
  - `test_sobreposicao_com_reserva_rejeitada`
  - `test_sobreposicao_com_bloqueio_rejeitada`
  - `test_reserva_colada_e_aceita` — check-in no dia do check-out de outra
  - `test_pessoas_acima_da_capacidade_rejeitado` — 7 pessoas
  - `test_reserva_cancelada_libera_periodo`
  - `test_conexao_somente_leitura_nao_escreve` — `INSERT` levanta `sqlite3.OperationalError`
  - `test_seed_idempotente` — rodar `popular` duas vezes mantém 30 reservas e 15 hóspedes
- [ ] **Step 2:** `uv run pytest tests/test_db.py -v` → FAIL.
- [ ] **Step 3:** Implementar `db.py` e `seed_db.py`.
- [ ] **Step 4:** Rodar → PASS. Rodar `uv run python scripts/seed_db.py` e conferir que `data/hospedagem.sqlite` existe.
- [ ] **Step 5:** Commit `feat: banco SQLite, validações e dados de exemplo`.

---

### Task 3: Fábrica de modelos e modo dummy

**Files:**
- Create: `src/hospedagem_agente/modelos.py`, `src/hospedagem_agente/dummy.py`
- Test: `tests/test_dummy.py`

**Interfaces:**
- Produces (`modelos.py`):
  - `obter_chat(temperatura: float = 0, **kw) -> BaseChatModel` — `ChatOpenAI` real ou `ChatDummy`
  - `obter_embeddings() -> Embeddings` — `OpenAIEmbeddings` real ou `EmbeddingsDummy`
- Produces (`dummy.py`):
  - `class EmbeddingsDummy(Embeddings)` — vetor de 256 posições por hashing de palavras (minúsculas, sem acento), normalizado; determinístico; textos com palavras em comum ficam mais próximos
  - `class ChatDummy(BaseChatModel)` — `bind_tools` devolve o próprio modelo guardando os nomes das ferramentas. Regras de `_generate`: se a última mensagem é `ToolMessage`, responde com texto que cita o conteúdo dela; senão procura palavra-chave da última mensagem humana em `ROTEIRO_FERRAMENTAS` e emite a `tool_call` correspondente (só se a ferramenta estiver ligada); senão responde `RESPOSTA_PADRAO`
  - `ROTEIRO_FERRAMENTAS: list[tuple[tuple[str, ...], str, dict]]` — (palavras-chave, nome da ferramenta, argumentos), cobrindo as 9 ferramentas da seção 7 do spec
  - `ChatDummy.with_structured_output(schema, **kw)` — devolve `Runnable` que retorna `EXEMPLOS_ESTRUTURADOS[schema.__name__]`; chave ausente levanta `KeyError` citando o nome do schema
  - `EXEMPLOS_ESTRUTURADOS: dict[str, BaseModel]` — preenchido pelas tarefas que criam schemas, via `registrar_exemplo(instancia: BaseModel) -> None`
  - `carregar_fixture(nome: str) -> dict` — lê `data/fixtures/<nome>.json`

- [ ] **Step 1:** Testes: `test_embeddings_deterministicos`, `test_embeddings_textos_parecidos_mais_proximos` ("pode levar cachorro" mais perto de "cachorro permitido" do que de "senha do wifi"), `test_chat_dummy_chama_ferramenta_por_palavra_chave`, `test_chat_dummy_responde_apos_tool_message`, `test_chat_dummy_sem_palavra_chave_resposta_padrao`, `test_structured_output_devolve_exemplo_registrado`, `test_obter_chat_respeita_modo_dummy`.
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Commit `feat: fábrica de modelos e modo dummy`.

---

### Task 4: Documentos fictícios, índice FAISS e recuperação

**Files:**
- Create: `data/docs/regras_da_casa.md`, `data/docs/guia_do_hospede.md`, `data/docs/politica_de_cancelamento.md`, `data/docs/perguntas_frequentes.md`, `data/docs/guia_do_bairro.md`, `scripts/build_index.py`, `src/hospedagem_agente/rag.py`, `data/faiss_index/` (gerado e versionado)
- Test: `tests/test_rag.py`

**Interfaces:**
- Consumes: `modelos.obter_embeddings()`, `modelos.obter_chat()`, `config.CAMINHO_INDICE_DOCS`
- Produces (`rag.py`):
  - `class IndiceAusente(FileNotFoundError)`
  - `carregar_indice() -> FAISS` — `FAISS.load_local(..., allow_dangerous_deserialization=True)`; se a pasta não existe, levanta `IndiceAusente` com a frase `rode scripts/build_index.py`
  - `buscar(pergunta: str, k: int = 4) -> list[Document]` — busca direta
  - `class Consultas(BaseModel): consultas: list[str]` (3 reformulações)
  - `gerar_consultas(pergunta: str) -> list[str]` — LLM com saída estruturada
  - `buscar_multiconsulta(pergunta: str, k: int = 4) -> list[Document]` — pergunta original + reformulações, união sem duplicatas, ordenada pelo melhor score
  - `formatar_fontes(docs: list[Document]) -> str` — cada trecho precedido de `[fonte: <arquivo> › <seção>]`
- `build_index.py`: divide por cabeçalho markdown e depois `RecursiveCharacterTextSplitter` (800 caracteres, sobreposição 100); metadados `fonte` e `secao`.

**Conteúdo obrigatório dos documentos** (o resto é livre, coerente com Global Constraints):
- Regras: "período de repouso" das 22h às 8h (não usar "barulho" nem "silêncio"); "animais de estimação de pequeno porte são bem-vindos mediante taxa de R$ 80" (não usar "pet", "cachorro", "gato"); "eventos e confraternizações não são permitidos" (não usar "festa"); proibido fumar dentro de casa.
- Guia: rede wi-fi `MareAlta_5G`, senha `ondas2026`; 1 vaga de garagem; coleta de lixo seg/qua/sex; fechadura com código enviado no dia.
- Cancelamento: reembolso integral até 7 dias antes do check-in; 50% entre 7 dias e 48 h; sem reembolso com menos de 48 h.
- Check-in antecipado a partir das 12h por R$ 60, sujeito a disponibilidade.

- [ ] **Step 1:** Escrever os cinco documentos.
- [ ] **Step 2:** Testes (modo dummy, índice construído em `tmp_path`): `test_indice_ausente_cita_script`, `test_buscar_wifi_retorna_guia` (pergunta "qual a senha do wifi" → algum doc com `fonte == "guia_do_hospede.md"`), `test_formatar_fontes_inclui_arquivo_e_secao`, `test_multiconsulta_sem_duplicatas`, `test_multiconsulta_inclui_pergunta_original`.
- [ ] **Step 3:** Rodar → FAIL. **Step 4:** Implementar `rag.py` e `build_index.py`; registrar exemplo dummy de `Consultas`. **Step 5:** Rodar → PASS.
- [ ] **Step 6:** Com chave real: `HOSPEDAGEM_DUMMY=0 uv run python scripts/build_index.py`. Depois rodar `buscar("posso levar meu pet?")`, `buscar("até que horas pode ter barulho?")`, `buscar("posso fazer uma festinha?")` e gravar em `relatorio/evidencias/falha_recuperacao.md` os documentos retornados por `buscar` e por `buscar_multiconsulta`. Se nenhuma das três falhar com `buscar` (trecho certo fora do top-4), endurecer o vocabulário dos documentos e reconstruir até existir **uma falha real**; ela é a evidência da fase 4.
- [ ] **Step 7:** Commit `feat: documentos do imóvel, índice FAISS e recuperação`.

---

### Task 5: Ferramentas locais (hardcoded, text-to-query, RAG, semântica)

**Files:**
- Create: `src/hospedagem_agente/tools/__init__.py`, `tools/estadia.py`, `tools/sql.py`, `tools/regras.py`, `tools/mensagem.py`
- Test: `tests/test_tools_locais.py`

**Interfaces:**
- Consumes: `db.*`, `rag.buscar_multiconsulta`, `rag.formatar_fontes`, `modelos.obter_chat`, `config.IMOVEL`, `config.hoje()`
- Produces (todas com `@tool`, `args_schema` Pydantic e docstring em português dizendo **quando** usar):
  - `calcular_estadia(checkin: str, checkout: str, diaria: float | None = None) -> str` — noites, subtotal, desconto de 10% se noites ≥ 7, total
  - `verificar_disponibilidade(inicio: str, fim: str) -> str` — dias ocupados (com motivo: reserva de quem, ou bloqueio) e dias livres
  - `consultar_reservas_sql(pergunta: str) -> str` — devolve `SQL executado:\n<sql>\n\nResultado:\n<linhas>`
  - `buscar_regras_da_casa(pergunta: str) -> str` — `formatar_fontes(buscar_multiconsulta(pergunta))`
  - `redigir_mensagem_hospede(nome_hospede: str, objetivo: str, tom: str = "cordial") -> str` — rascunho; sempre termina com a linha `(rascunho — não enviado)`
  - Em `tools/sql.py`: `validar_sql(sql: str) -> str` (devolve o SQL normalizado ou levanta `ErroSQL`), `gerar_sql(pergunta: str) -> str` (LLM com `db.descrever_esquema()` e a data de hoje no prompt), `class ErroSQL(ValueError)`, `LIMITE_LINHAS = 50`
  - Em `tools/__init__.py`: `FERRAMENTAS_LOCAIS: list[BaseTool]` e `CATALOGO: dict[str, dict]` com `tipo` (`hardcoded|semantica|api|text-to-query|rag|memoria`) e `descricao` — fonte da tabela do notebook 04 e do relatório

**Regras de `validar_sql`:** remove `;` final e cercas de código; rejeita se houver outro `;`; exige começar com `SELECT` ou `WITH`; rejeita as palavras `INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|PRAGMA|REPLACE` como tokens; acrescenta `LIMIT 50` se não houver `LIMIT`. A execução usa `db.conectar(somente_leitura=True)`.

- [ ] **Step 1:** Testes:
  - `test_calcular_estadia_sem_desconto` — 2026-11-14 a 2026-11-17 → 3 noites, total `1350.00`
  - `test_calcular_estadia_com_desconto_semanal` — 7 noites → `2835.00`
  - `test_calcular_estadia_datas_invertidas_mensagem` — devolve texto de erro, não levanta
  - `test_disponibilidade_banco_vazio_tudo_livre`
  - `test_disponibilidade_mostra_ocupacao` (banco semeado, 2026-11-14 ocupado por Marina Costa)
  - `test_validar_sql_aceita_select_e_poe_limit`
  - `test_validar_sql_rejeita_delete`, `..._rejeita_duas_instrucoes`, `..._rejeita_pragma`, `..._aceita_coluna_chamada_updated` (palavra proibida só como token inteiro)
  - `test_consultar_sql_invalido_devolve_erro_legivel` — `gerar_sql` monkeypatchado para `"DROP TABLE reservas"`; resultado contém `não é permitido` e a tabela continua existindo
  - `test_consultar_sql_erro_de_sintaxe_devolve_mensagem`
  - `test_consultar_sql_sem_linhas` — contém `Nenhum registro`
  - `test_mensagem_marca_rascunho`
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar; registrar exemplos dummy. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Commit `feat: ferramentas locais e text-to-query seguro`.

---

### Task 6: Ferramentas de API externa

**Files:**
- Create: `src/hospedagem_agente/tools/apis.py`, `data/fixtures/open_meteo.json`, `data/fixtures/brasilapi_feriados_2026.json`, `data/fixtures/brasilapi_feriados_2027.json`
- Modify: `src/hospedagem_agente/tools/__init__.py` (adicionar a `FERRAMENTAS_API` e ao `CATALOGO`)
- Test: `tests/test_tools_apis.py`

**Interfaces:**
- Produces:
  - `previsao_do_tempo(data: str) -> str` — `GET https://api.open-meteo.com/v1/forecast` com `latitude`, `longitude` do imóvel, `daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum`, `timezone=America/Sao_Paulo`, `start_date=end_date=data`
  - `feriados_nacionais(ano: int) -> str` — `GET https://brasilapi.com.br/api/feriados/v1/{ano}`; lista data, nome e dia da semana, marcando os que ainda vão acontecer em relação a `config.hoje()`
  - `TEMPO_LIMITE = 10.0` segundos; `ALCANCE_PREVISAO_DIAS = 16`
  - `FERRAMENTAS_API: list[BaseTool]`
- No modo dummy as duas leem `carregar_fixture(...)` em vez de chamar a rede e acrescentam `(dados de exemplo — modo dummy)`.

- [ ] **Step 1:** Gravar as fixtures com uma chamada real a cada API (salvar a resposta JSON sem alteração).
- [ ] **Step 2:** Testes com `respx`:
  - `test_previsao_formata_resposta` — contém máxima, mínima e probabilidade de chuva
  - `test_previsao_data_alem_do_alcance` — hoje + 30 dias → contém `só há previsão para os próximos 16 dias`, sem chamada HTTP
  - `test_previsao_data_passada` — aviso, sem chamada HTTP
  - `test_previsao_data_invalida` — `"amanhã"` → pede formato `AAAA-MM-DD`
  - `test_previsao_timeout_devolve_aviso` — `httpx.TimeoutException` → contém `indisponível`
  - `test_previsao_erro_500_devolve_aviso`
  - `test_feriados_lista_e_marca_proximos` — com hoje `2026-11-10`, `2026-11-15` aparece marcado como próximo
  - `test_feriados_api_fora_do_ar`
  - `test_modo_dummy_nao_usa_rede` — `respx` sem rotas; passa mesmo assim
- [ ] **Step 3:** Rodar → FAIL. **Step 4:** Implementar. **Step 5:** Rodar → PASS.
- [ ] **Step 6:** Rodar cada ferramenta uma vez contra a API real e conferir o texto.
- [ ] **Step 7:** Commit `feat: ferramentas de clima e feriados`.

---

### Task 7: Prompts, chains e notebook 01 (fase 1)

**Files:**
- Create: `src/hospedagem_agente/prompts.py`, `src/hospedagem_agente/chains.py`, `notebooks/01_chain_mvp.ipynb`
- Test: `tests/test_chains.py`

**Interfaces:**
- Produces (`prompts.py`):
  - `PROMPT_RESUMO_PEDIDO: PromptTemplate` (variável `pedido`)
  - `PROMPT_TRIAGEM: ChatPromptTemplate` (variáveis `pedido`, `hoje`, `instrucoes_formato`)
  - `EXEMPLOS_FEW_SHOT: list[dict]` e `prompt_few_shot() -> FewShotChatMessagePromptTemplate`
  - `prompt_sistema(hoje: date) -> str` — PTCF com quatro blocos rotulados `# Persona`, `# Tarefa`, `# Contexto`, `# Formato`; inclui a instrução de raciocinar passo a passo antes de escolher ferramenta, os dados do imóvel, a data de hoje e 3 exemplos few-shot de casos ambíguos (ex.: "tem vaga no feriado?" → primeiro feriados, depois disponibilidade)
- Produces (`chains.py`):
  - `class PedidoEstruturado(BaseModel)`: `intencao: Literal["consultar_reservas","verificar_disponibilidade","duvida_regras","clima","redigir_mensagem","registrar_lembranca","outro"]`, `nome_hospede: str | None`, `data_inicio: str | None`, `data_fim: str | None`, `numero_pessoas: int | None`, `urgencia: Literal["baixa","media","alta"]`, `resumo: str`
  - `chain_triagem_lcel: Runnable[dict, PedidoEstruturado]` — `PROMPT_TRIAGEM | modelo | PydanticOutputParser`
  - `chain_triagem_imperativa` — mesma lógica com `@chain`
  - `triagem_com_tratamento(pedido: str) -> PedidoEstruturado` — captura `OutputParserException`, tenta mais uma vez enviando o erro ao modelo e, se falhar, devolve `PedidoEstruturado(intencao="outro", urgencia="baixa", resumo=pedido)`
  - `chain_sequencial` — triagem → redação de resposta curta
  - `chain_paralela` — `RunnableParallel(triagem=..., resumo=..., idioma=...)`
  - `chain_roteadora` — classifica a intenção e, com `RunnableLambda`, escolhe entre `chain_dados`, `chain_regras`, `chain_conversa`
  - `class LogCallback(BaseCallbackHandler)` — registra início/fim de LLM e de ferramenta, com duração, em `logging.getLogger("hospedagem")` e numa lista `eventos`

- [ ] **Step 1:** Testes (dummy): `test_triagem_lcel_devolve_pydantic`, `test_triagem_imperativa_mesmo_resultado`, `test_batch_tres_pedidos`, `test_tratamento_recupera_de_json_invalido` (modelo falso devolve `"não é json"` na 1ª vez), `test_tratamento_cai_no_padrao_apos_duas_falhas`, `test_roteadora_escolhe_caminho_de_regras`, `test_prompt_sistema_tem_quatro_blocos_ptcf`, `test_log_callback_registra_eventos`.
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar; registrar exemplo dummy de `PedidoEstruturado`. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Escrever `notebooks/01_chain_mvp.ipynb` com as seções, nesta ordem: (1) itens de rubrica cobertos; (2) problema e domínio; (3) anatomia do agente — tabela LLM / system message / memória / ferramentas / base de conhecimento; (4) classificação **híbrido** e maturidade agêntica hoje (chain fixa) e no fim (agente com ferramentas, memória e autoverificação); (5) esboço de planejamento hierárquico (exemplo decomposto: "prepare a chegada da Marina") e de memória curto x longo prazo; (6) `PromptTemplate` e `ChatPromptTemplate`; (7) saída JSON com parser; (8) `invoke`, `batch`, `stream`; (9) `@chain` x LCEL lado a lado; (10) justificativa escrita da escolha de LCEL (spec seção 10.1).
- [ ] **Step 6:** Executar com chave real e salvar com saídas: `HOSPEDAGEM_DUMMY=0 uv run jupyter nbconvert --to notebook --execute --inplace notebooks/01_chain_mvp.ipynb`. Expected: termina sem erro.
- [ ] **Step 7:** Commit `feat: fase 1 — prompts, chains e notebook 01`.

---

### Task 8: Memória de curto e longo prazo

**Files:**
- Create: `src/hospedagem_agente/memory.py`, `src/hospedagem_agente/tools/lembrancas.py`
- Modify: `src/hospedagem_agente/tools/__init__.py`
- Test: `tests/test_memory.py`

**Interfaces:**
- Consumes: `modelos.*`, `config.CAMINHO_INDICE_MEMORIA`, `config.hoje()`
- Produces (`memory.py`):
  - `MAX_TOKENS_JANELA = 3000`, `MENSAGENS_PARA_RESUMIR = 12`
  - `aparar(mensagens: list[BaseMessage]) -> list[BaseMessage]` — `trim_messages` com estratégia `last`, começando em mensagem humana, mantendo a de sistema
  - `resumir(mensagens: list[BaseMessage]) -> str`
  - `class Lembranca(BaseModel)`: `id: str`, `texto: str`, `tipo: Literal["semantica","episodica"]`, `criada_em: str`
  - `class MemoriaLongoPrazo`: `salvar(texto, tipo) -> Lembranca`, `buscar(consulta, k=3) -> list[Lembranca]`, `listar() -> list[Lembranca]`, `apagar(id) -> None`; FAISS persistido em disco a cada escrita; pasta inexistente → começa vazio, sem erro; `buscar` em memória vazia → `[]`
  - `obter_memoria() -> MemoriaLongoPrazo` (instância única por processo)
  - `registrar_episodio(mensagens: list[BaseMessage]) -> Lembranca | None` — resume a sessão e salva como `episodica`; menos de 4 mensagens → `None`
- Produces (`tools/lembrancas.py`): `salvar_lembranca(texto: str, tipo: str = "semantica") -> str`, `buscar_lembrancas(consulta: str) -> str` (devolve `Nenhuma lembrança encontrada.` quando vazio); `FERRAMENTAS_MEMORIA`.

- [ ] **Step 1:** Testes: `test_memoria_inexistente_comeca_vazia`, `test_buscar_em_memoria_vazia`, `test_salvar_persiste_entre_instancias` (nova instância no mesmo caminho encontra a lembrança), `test_buscar_por_similaridade`, `test_apagar_remove`, `test_aparar_mantem_sistema_e_ultimas`, `test_registrar_episodio_curto_devolve_none`, `test_ferramenta_buscar_vazia_mensagem`.
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Commit `feat: memória de curto e longo prazo`.

---

### Task 9: Agente ReAct e notebooks 02, 03 e 04 (fases 2 a 4)

**Files:**
- Create: `src/hospedagem_agente/agent.py`, `notebooks/02_agente_react.ipynb`, `notebooks/03_memoria_chatbot.ipynb`, `notebooks/04_ferramentas_rag.ipynb`
- Test: `tests/test_agent.py`

**Interfaces:**
- Consumes: tudo das Tarefas 2 a 8
- Produces (`agent.py`):
  - `TODAS_AS_FERRAMENTAS: list[BaseTool]` — locais + API + memória (9 no total)
  - `criar_agente(ferramentas: list[BaseTool] | None = None, checkpointer=None, com_resumo: bool = True)` — `create_agent(model=obter_chat(), tools=..., system_prompt=prompt_sistema(hoje()), checkpointer=..., middleware=[...])`; `checkpointer=None` usa `InMemorySaver`
  - `obter_checkpointer_em_disco() -> SqliteSaver` em `config.CAMINHO_CHECKPOINT`
  - `class ChamadaFerramenta(BaseModel)`: `nome: str`, `argumentos: dict`, `saida: str`
  - `extrair_trajetoria(mensagens: list[BaseMessage], desde: int = 0) -> list[ChamadaFerramenta]` — casa `AIMessage.tool_calls` com as `ToolMessage` pelo id
  - `conversar(agente, pergunta: str, sessao: str, callbacks: list | None = None) -> tuple[str, list[ChamadaFerramenta]]` — invoca com `{"configurable": {"thread_id": sessao}}`; devolve o texto final e só as chamadas **deste** turno

- [ ] **Step 1:** Testes (dummy): `test_agente_chama_ferramenta_e_responde` (pergunta com palavra-chave de feriados → trajetória `["feriados_nacionais"]`), `test_agente_sem_ferramenta_para_saudacao` (trajetória vazia), `test_memoria_de_sessao_persiste_entre_turnos` (2º turno enxerga as mensagens do 1º no estado), `test_sessoes_diferentes_nao_se_misturam`, `test_trajetoria_so_do_turno_atual`.
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Escrever `notebooks/02_agente_react.ipynb`: itens de rubrica; comparação LangChain/LangGraph x CrewAI x AutoGen (tabela por autonomia, abstração, modularidade) e justificativa; agente ReAct com `calcular_estadia` + `feriados_nacionais` + `previsao_do_tempo` mostrando o ciclo raciocinar-agir pelas mensagens; chains sequencial e paralela; roteamento dinâmico; function calling contra as APIs reais; prompt PTCF impresso e comentado bloco a bloco, com few-shot e chain-of-thought; parser com tratamento de erro (provocar a falha); memória configurada (buffer x janela de tokens x resumo, e por que janela + resumo); FAISS como ferramenta; `LogCallback` em ação; justificativas escritas das quatro escolhas de confiabilidade.
- [ ] **Step 6:** Escrever `notebooks/03_memoria_chatbot.ipynb`: itens de rubrica; curto x longo prazo no domínio com tabela CoALA (semântica, episódica, procedural); janela deslizante + resumo + busca vetorial demonstrados em conversa longa; comparação LangMem x Mem0 x Letta por arquitetura e caso de uso, e decisão de implementação própria; chatbot com memória de sessão; `PedidoEstruturado` mostrando intenção e entidades de uma fala real; conversa de pelo menos 5 turnos com referência anafórica ("e na semana seguinte?") e um pedido composto decomposto ("vê se o feriado está livre, quanto ficaria para 4 noites e como vai estar o tempo"); lembrança salva numa sessão e recuperada em outra.
- [ ] **Step 7:** Escrever `notebooks/04_ferramentas_rag.ipynb`: itens de rubrica; tabela das ferramentas gerada de `CATALOGO`, com explicação de hardcoded x semântica; APIs por tipo de uso; text-to-query com o SQL gerado visível e as tentativas bloqueadas; agente de recuperação carregando o índice existente do disco (deixar explícito que não reindexa); casos difíceis; a falha real de `relatorio/evidencias/falha_recuperacao.md` reproduzida, com os documentos-fonte retornados impressos e o diagnóstico (descompasso de vocabulário); correção com `buscar_multiconsulta`, comparação antes/depois e justificativa de por que múltiplas consultas e não HyDE.
- [ ] **Step 8:** Executar os três com chave real e salvar com saídas (mesmo comando do Step 6 da Tarefa 7). Expected: sem erro; no 04 a falha aparece antes e some depois da correção.
- [ ] **Step 9:** Commit `feat: fases 2 a 4 — agente, memória, ferramentas e RAG`.

---

### Task 10: Verificação de respostas e `responder()`

**Files:**
- Create: `src/hospedagem_agente/verificacao.py`
- Modify: `src/hospedagem_agente/agent.py`
- Test: `tests/test_verificacao.py`

**Interfaces:**
- Produces (`verificacao.py`):
  - `class Afirmacao(BaseModel)`: `texto: str`, `rotulo: Literal["sustentada","contradita","neutra"]`, `evidencia: str | None`
  - `class Parecer(BaseModel)`: `afirmacoes: list[Afirmacao]`, `coerente: bool`, `problemas_logicos: list[str]`; propriedade `aprovado` = nenhuma `contradita` e `coerente`; método `resumo() -> str`
  - `verificar(resposta: str, evidencias: list[str]) -> Parecer` — uma chamada de LLM com saída estruturada; o prompt define os três rótulos de NLI e pede a checagem de coerência (conclusão segue das premissas, sem contradição interna)
- Produces (acréscimo em `agent.py`):
  - `class Resposta(BaseModel)`: `texto: str`, `ferramentas: list[ChamadaFerramenta]`, `parecer: Parecer | None`, `refeita: bool`
  - `AVISO_NAO_VERIFICADA = "⚠️ Não consegui confirmar todos os pontos desta resposta nos dados consultados."`
  - `responder(pergunta: str, sessao: str, *, verificar_resposta: bool = True, agente=None, callbacks=None) -> Resposta`
- Fluxo de `responder`: `conversar` → sem ferramentas chamadas: `parecer=None` → senão `verificar(texto, [saídas das ferramentas])` → reprovado: novo turno na mesma sessão com a mensagem `Sua resposta anterior tem problemas: <parecer.resumo()>. Corrija usando apenas os dados das ferramentas.`, verifica de novo, `refeita=True` → ainda reprovado: acrescenta `AVISO_NAO_VERIFICADA` ao texto. No máximo **uma** nova tentativa.

- [ ] **Step 1:** Testes (com `verificar` e `conversar` substituídos por dublês): `test_parecer_aprovado_sem_contradicao`, `test_parecer_reprovado_com_contradicao`, `test_parecer_reprovado_se_incoerente`, `test_responder_sem_ferramenta_pula_verificacao`, `test_responder_aprovada_nao_refaz`, `test_responder_reprovada_refaz_uma_vez`, `test_responder_reprovada_duas_vezes_poe_aviso`, `test_responder_verificacao_desligada`.
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar; registrar exemplo dummy de `Parecer`. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Com chave real, rodar `verificar` em dois casos e guardar a saída em `relatorio/evidencias/verificacao.md`: uma resposta correta, e a forjada `"A Marina chega dia 20/11 e, como são 3 noites, ela ganha o desconto semanal de 10%."` contra a evidência do banco (check-in 14/11). Expected: 2ª reprovada, com uma `contradita` e `coerente=False`.
- [ ] **Step 6:** Commit `feat: verificação NLI e função responder`.

---

### Task 11: Aplicação Streamlit

**Files:**
- Create: `app.py`, `src/hospedagem_agente/ui.py`
- Test: `tests/test_app.py`

**Interfaces:**
- Consumes: `db.*`, `agent.responder`, `agent.criar_agente`, `agent.obter_checkpointer_em_disco`, `memory.obter_memoria`, `memory.registrar_episodio`
- Produces: `app.py` com cinco abas (`st.tabs`): **Chat**, **Reservas**, **Hóspedes**, **Bloqueios**, **Lembranças**. `ui.py` guarda as funções puras: `rotulo_reserva(r: dict) -> str`, `validar_formulario_reserva(...) -> list[str]` (lista de erros em português, vazia se ok).
- Chat: `st.chat_message`/`st.chat_input`; agente e checkpointer em `st.cache_resource`; id da sessão em `st.session_state`; cada resposta mostra um `st.status` por ferramenta chamada (nome, argumentos, saída) e um `st.expander("Verificação")` com o parecer; botão **Nova conversa** chama `registrar_episodio` e troca o id da sessão; aviso no topo quando em modo dummy.
- Reservas: tabela; formulário de nova reserva (hóspede em `selectbox`, datas, pessoas, valor sugerido por `calcular_estadia`, canal); erros de `ErroDeValidacao` em `st.error`; botão de cancelar por linha.
- Hóspedes e Bloqueios: tabela e formulário de inclusão, com os mesmos erros de validação. Lembranças: lista de `obter_memoria().listar()` com tipo, data e botão de apagar por item.
- Se o banco não existir na abertura, roda `criar_esquema()` e mostra botão **Carregar dados de exemplo**.

- [ ] **Step 1:** Testes com `streamlit.testing.v1.AppTest` em modo dummy e banco temporário: `test_app_abre_sem_erro`, `test_app_abre_com_banco_vazio`, `test_criar_reserva_pelo_formulario`, `test_reserva_com_conflito_mostra_erro`, `test_chat_responde_e_mostra_ferramenta`; e de `ui.py`: `test_validar_formulario_datas_invertidas`.
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** Com chave real, `uv run streamlit run app.py` e percorrer no navegador: criar hóspede, criar reserva, perguntar "quem chega essa semana?", "vai chover no check-in da Marina?", "lembre que o João sempre pede check-in antecipado", Nova conversa, "o que você sabe sobre o João?". Salvar capturas em `relatorio/capturas/`.
- [ ] **Step 6:** Commit `feat: aplicação Streamlit com formulários e chat`.

---

### Task 12: Avaliação no LangSmith e notebook 05 (fase 5)

**Files:**
- Create: `avaliacao/casos.py`, `avaliacao/avaliadores.py`, `avaliacao/rodar.py`, `notebooks/05_agente_integrador.ipynb`
- Test: `tests/test_avaliadores.py`

**Interfaces:**
- Produces (`casos.py`): `CASOS: list[dict]`, cada um com `pergunta`, `referencia`, `ferramentas_esperadas: list[str]`, `categoria`. **15 casos**: 3 SQL, 3 RAG (incluindo o da falha de vocabulário), 2 clima, 1 feriados, 2 combinados (feriado + disponibilidade; reserva + clima), 1 hardcoded (cálculo de estadia), 1 saudação (`[]`), 1 fora do escopo (`[]`), 1 armadilha de verificação (pergunta cuja resposta fácil contradiz o banco). `HOJE_DA_AVALIACAO = "2026-11-10"`.
- Produces (`avaliadores.py`), assinatura `(run, example) -> dict` com `key` e `score`:
  - `trajetoria_correta` — 1 se o conjunto de ferramentas chamadas == esperado
  - `trajetoria_cobertura` — fração das esperadas que foram chamadas
  - `qualidade_resposta` — juiz LLM com saída estruturada (`nota` 0 a 1, `justificativa`) contra a referência; nos casos de categoria `clima` avalia só se a resposta traz temperatura e chance de chuva
  - `verificacao_aprovada` — 1 se o parecer é `None` ou aprovado
- Produces (`rodar.py`): `criar_dataset(client) -> str` (nome `agente-hospedagem-v1`, reutiliza se existir), `alvo_base(inputs) -> dict` (agente com `buscar_regras_da_casa` usando `rag.buscar` e `verificar_resposta=False`), `alvo_final(inputs) -> dict` (`responder` completo); cada alvo devolve `{"resposta", "ferramentas", "aprovado"}` e usa uma sessão nova por caso; `main()` roda os dois experimentos com prefixos `base` e `final`, fixa `HOSPEDAGEM_HOJE` e grava `relatorio/evidencias/avaliacao.json` com as médias por métrica, por categoria e os links dos experimentos. Em modo dummy, `main()` imprime aviso e sai com código 0.

- [ ] **Step 1:** Testes com objetos `run`/`example` simples: `test_trajetoria_correta_igual`, `test_trajetoria_correta_ordem_nao_importa`, `test_trajetoria_ferramenta_a_mais_reprova`, `test_cobertura_parcial` (1 de 2 → 0.5), `test_cobertura_sem_esperadas_e_sem_chamadas` (→ 1), `test_verificacao_aprovada_sem_parecer`, `test_casos_sao_quinze_e_ferramentas_existem` (todo nome em `ferramentas_esperadas` existe em `TODAS_AS_FERRAMENTAS`).
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** Implementar. **Step 4:** Rodar → PASS.
- [ ] **Step 5:** `HOSPEDAGEM_DUMMY=0 uv run python -m avaliacao.rodar`. Expected: dois experimentos visíveis no LangSmith e `avaliacao.json` gravado. Ler os casos reprovados um a um; corrigir o que for defeito do agente (prompt, descrição de ferramenta) e rodar de novo; o que for limitação real fica registrado para o relatório. Não ajustar referências só para subir a nota.
- [ ] **Step 6:** Escrever `notebooks/05_agente_integrador.ipynb`: itens de rubrica; verificação em ação (resposta boa x forjada, e um turno em que `responder` refaz); agente único com as 9 ferramentas num turno que combina SQL + API + RAG; histórico de conversa — demonstrar `RunnableWithMessageHistory` em volta de uma chain e o checkpointer do agente, explicando por que o agente usa o segundo; avaliação: dataset, avaliadores, os dois experimentos, tabela de métricas lida de `avaliacao.json`, análise caso a caso das falhas e conclusões; nota sobre o Streamlit com captura.
- [ ] **Step 7:** Executar e salvar com saídas. O notebook lê os resultados de `avaliacao.json`; não dispara experimentos novos a cada execução.
- [ ] **Step 8:** Commit `feat: fase 5 — avaliação LangSmith e notebook 05`.

---

### Task 13: Reprodutibilidade, modo dummy de ponta a ponta e README

**Files:**
- Create: `README.md`, `scripts/verificar_entrega.sh`
- Modify: o que os passos abaixo revelarem

- [ ] **Step 1:** `scripts/verificar_entrega.sh`: clona o repositório para uma pasta temporária (sem `.env`), `uv sync`, `uv run pytest`, `uv run python scripts/seed_db.py`, e executa os 5 notebooks com `HOSPEDAGEM_DUMMY=1` gravando em pasta de saída separada (`--output-dir`), para não sobrescrever as saídas reais.
- [ ] **Step 2:** Rodar o script. Expected: testes passam e os 5 notebooks terminam sem erro. Corrigir cada falha na origem (exemplo dummy faltando, caminho absoluto, dependência não declarada).
- [ ] **Step 3:** `README.md`: o que é; pré-requisitos; rodar sem chaves (dummy) e com chaves; ordem dos notebooks; como abrir o Streamlit; como reconstruir índice e banco; como rodar a avaliação; mapa "item da rubrica → notebook e seção" com os 28 itens; declaração de uso de IA.
- [ ] **Step 4:** `grep -rn "sk-proj\|lsv2_" --exclude-dir=.venv --exclude=.env .` → nenhuma ocorrência. Conferir também as saídas salvas dos notebooks.
- [ ] **Step 5:** `grep -rn "initialize_agent\|RouterChain\|ConversationBufferMemory\|AgentExecutor\|create_openai_tools_agent\|langchain_classic" src app.py avaliacao` → nenhuma ocorrência em código (nos notebooks aparecem só na tabela de equivalência).
- [ ] **Step 6:** Commit `chore: verificação de entrega e README`.

---

### Task 14: Relatório técnico, roteiro do vídeo e pacote de entrega

**Files:**
- Create: `relatorio/relatorio.md`, `relatorio/ricardo_roma_ai-agents_langchain-agents.pdf`, `relatorio/roteiro_video.md`

- [ ] **Step 1:** Escrever `relatorio/relatorio.md` com as seções: (1) Problema e domínio; (2) Decisões técnicas, fase a fase — uma subseção por fase com decisão, alternativa considerada e justificativa, mais a tabela "Rubrica x APIs modernas"; (3) Resultados — verificação de respostas (`evidencias/verificacao.md`), métricas dos dois experimentos (`evidencias/avaliacao.json`), análise comparativa base x final por categoria, falha de recuperação e correção (`evidencias/falha_recuperacao.md`); (4) Limitações e melhorias (NLI feito pelo próprio LLM, previsão limitada a 16 dias, dados fictícios, um imóvel, evolução para channel manager real, modelo NLI dedicado); (5) Evidências de execução — capturas do Streamlit, do LangSmith e trechos de log; (6) Uso de IA — Claude Code (Anthropic) na construção do código e do texto, com revisão do autor; (7) Como reproduzir. Todo número citado deve existir nos arquivos de evidência.
- [ ] **Step 2:** Capturas do LangSmith (dataset, os dois experimentos, um trace com a trajetória de ferramentas): pedir ao Ricardo ou usar o navegador dele com autorização. Salvar em `relatorio/capturas/`.
- [ ] **Step 3:** Gerar o PDF a partir do markdown e abrir para conferir: imagens aparecem, tabelas não estouram a margem, nome do arquivo exato.
- [ ] **Step 4:** `relatorio/roteiro_video.md` — sequência de falas para o chat, cada uma com o que ela comprova: (a) "Tenho vaga no feriado de 15 de novembro?" → raciocínio e decisão entre duas ferramentas; (b) "Vai chover no check-in da Marina?" → banco + chamada real ao Open-Meteo; (c) "E quais são os próximos feriados?" → BrasilAPI; (d) "E quanto ela pagou?" → memória entre turnos (o "ela" depende do turno b); (e) "Ela pode levar o cachorro?" → RAG com a correção de vocabulário; (f) mostrar o painel de verificação; (g) criar uma reserva no formulário e perguntar por ela. Incluir lembretes: webcam ligada, tela e rosto visíveis, enviar ao Drive do Infnet com link público.
- [ ] **Step 5:** Montar o zip de entrega a partir de `git archive` (garante que `.env` e arquivos de estado ficam de fora) e conferir a lista de arquivos.
- [ ] **Step 6:** Commit `docs: relatório, roteiro do vídeo e pacote de entrega`.
- [ ] **Step 7:** Entregar ao Ricardo a lista do que só ele pode fazer: revisar o relatório, gravar o vídeo, subir no Drive, enviar no Moodle e trocar as duas chaves de API depois da entrega.
