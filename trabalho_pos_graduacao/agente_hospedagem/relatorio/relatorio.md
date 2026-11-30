# Maré — um agente de gestão de imóvel de temporada

**Projeto da disciplina Agentes Cognitivos com LangChain** · Infnet · 26E4_2<br>
**Autor:** Ricardo Vieira Roma · **Data:** novembro de 2026

---

## Sumário

1. Problema e domínio
2. Decisões técnicas, fase a fase
3. Resultados da avaliação
4. Limitações e melhorias
5. Evidências de execução
6. Uso de IA
7. Como reproduzir

---

## 1. Problema e domínio

### 1.1 O problema

Quem aluga um imóvel por temporada responde, todos os dias, a perguntas cuja resposta está em lugares
diferentes: o **calendário de reservas** ("quem chega essa semana?", "quanto faturei em outubro?"), as
**regras da casa** ("o hóspede pode levar o cachorro?"), **serviços externos** cruzados com o calendário
("vai chover no check-in da Marina?", "tenho vaga no feriado?") e a **memória do próprio anfitrião**
("o que combinei com o João?").

O **Maré** é o assistente do anfitrião da *Casa Maré Alta*, um imóvel fictício em Ubatuba-SP (6
pessoas, diária base de R$ 450, 10% de desconto a partir de 7 noites). É **um único agente** que
consulta essas fontes, combina os resultados, lembra do que foi combinado e confere as próprias
respostas antes de devolvê-las.

### 1.2 Por que um agente

Uma chain decide o fluxo de antemão, no código. Neste domínio o caminho depende da pergunta: *"vai
chover no check-in da Marina?"* exige descobrir a data no banco e só depois chamar a API de clima;
*"tenho vaga no feriado?"* exige descobrir qual é o feriado antes de olhar o calendário. Quem decide a
ordem é o raciocínio sobre a tarefa, em tempo de execução — o que caracteriza um agente. Onde o fluxo
é conhecido (triagem de um pedido, roteamento entre especialistas), o projeto usa chains.

### 1.3 Caracterização do domínio

| Aspecto | No projeto |
|---|---|
| Usuário | O anfitrião (dono do imóvel). O agente trabalha para ele, não para o hóspede. |
| Dados estruturados | SQLite com imóvel, hóspedes, reservas e bloqueios, **alimentado por formulários** na aplicação Streamlit. |
| Conhecimento não estruturado | Cinco documentos do imóvel (regras, guia do hóspede, cancelamento, perguntas frequentes, bairro), em um índice FAISS. |
| Sistemas externos | Open-Meteo (previsão do tempo) e BrasilAPI (feriados nacionais): APIs públicas, reais e sem chave. |
| Risco principal | Responder com data, valor ou regra errada. Daí a regra "dado de reserva sempre do banco", a validação determinística do SQL e a camada de verificação. |
| Fora do escopo | Integração com Airbnb/Booking (não há API pública; exigiria um *channel manager*), envio real de mensagens, vários imóveis. |

Os dados são fictícios, criados para o projeto: 15 hóspedes, 30 reservas entre agosto de 2026 e janeiro
de 2027 e um bloqueio de manutenção.

### 1.4 Visão geral da solução

```
 Formulários (Streamlit) ──► SQLite ◄── text-to-query ───┐
 Documentos da casa ──► índice FAISS ◄── RAG ────────────┤
 Open-Meteo · BrasilAPI ◄── ferramentas de API ──────────┼──► agente ReAct (create_agent, gpt-4o-mini)
 Lembranças (FAISS em disco) ◄── salvar / buscar ────────┤        │  histórico da sessão: checkpointer
 Cálculo de estadia · disponibilidade (lógica fixa) ─────┘        ▼
                                          verificação (NLI + coerência) ──► resposta no chat
```

---

## 2. Decisões técnicas, fase a fase

O projeto é uma construção contínua: cada fase reaproveita o que a anterior produziu. A cada fase
corresponde um notebook executado com o modelo real (`notebooks/01` a `05`).

> **Sobre as APIs citadas na rubrica.** A rubrica menciona nomes da geração anterior do LangChain. Por
> decisão da disciplina, o projeto usa apenas as versões modernas (LangChain 1.x), como nas aulas:
>
> | Rubrica cita | O projeto usa |
> |---|---|
> | `initialize_agent` + `ZERO_SHOT_REACT_DESCRIPTION` | `create_agent` (mesmo ciclo raciocinar-agir) |
> | `RouterChain` | triagem + `RunnableLambda` que escolhe a chain |
> | `ConversationBufferMemory` | histórico de mensagens da sessão (checkpointer) |
> | `create_openai_tools_agent` + `AgentExecutor` | `create_agent` (o executor é o próprio grafo) |
> | `RunnableWithMessageHistory` | demonstrado no notebook 05, ao lado do checkpointer |

### 2.1 Fase 1 — da ideia ao MVP

**O MVP.** A menor chain que já produz valor é a **triagem**: um pedido do anfitrião em texto vira um
objeto validado `PedidoEstruturado` (intenção, hóspede, datas, número de pessoas, urgência). Ela é
reaproveitada como roteador (fase 2) e como reconhecedor de intenção e entidades (fase 3).

| Decisão | Escolha | Justificativa | Alternativa descartada |
|---|---|---|---|
| Modelo | `gpt-4o-mini`, temperatura 0 | Suporta chamada de ferramentas e saída estruturada a custo baixo; temperatura 0 porque as respostas tratam de datas e valores. | Modelo maior: custo sem necessidade demonstrada para 9 ferramentas. |
| Padrão arquitetural | **Híbrido** | Reativo nas consultas de um passo ("qual a senha do wi-fi?"); deliberativo nas tarefas compostas, que exigem encadear ferramentas. Um agente só reativo erraria as perguntas encadeadas; um só deliberativo planejaria até para um "bom dia". | — |
| Maturidade agêntica | Parte do nível 1 (chain fixa) e chega ao nível 4 (agente com ferramentas, memória e autoverificação) | O nível 5 (multiagente) é o tema da próxima disciplina; o agente único bem documentado é o bloco a ser composto. | — |
| Planejamento | Decomposição hierárquica **induzida pelo prompt** (quatro passos + exemplos de casos ambíguos), dentro do ciclo ReAct | Passos dependem uns dos outros (a data do clima vem da reserva), então o agente precisa observar cada resultado antes do próximo passo. Um planejador separado custaria chamadas a mais sem ganho para um agente único. | Plan-and-execute explícito. |
| Saída estruturada | `PydanticOutputParser` | O esquema vai no prompt e a resposta é validada; um campo fora do esquema vira erro, em vez de dado ruim seguindo adiante. | Texto livre interpretado pelo resto do sistema. |
| **Composição** | **LCEL** como padrão; `@chain` onde há lógica condicional | Ver abaixo. | — |

**LCEL x `@chain`.** A mesma chain foi escrita das duas formas (notebook 01, seção 8). A escolha por
LCEL é técnica: (1) `batch` e `stream` vêm prontos, e o chat transmite a resposta token a token; (2)
cada etapa vira um nó no rastro do LangSmith — a chain LCEL expõe 4 etapas rastreáveis, a imperativa
expõe 1 —, e a avaliação da fase 5 depende desse rastro; (3) chains são peças umas das outras. O custo
do LCEL, a lógica condicional menos legível, aparece em poucos pontos, e neles o projeto usa Python
comum: o tratamento de erro do parser é imperativo justamente por ser um fluxo com desvios.

### 2.2 Fase 2 — do protótipo ao agente

**Orquestrador.** Comparação por autonomia, abstração e modularidade:

| Critério | LangChain 1.x (+ LangGraph) | CrewAI | AutoGen |
|---|---|---|---|
| Autonomia | Ciclo ReAct pronto e **ajustável** (limite de passos, middleware, interrupções) | Alta, orientada a equipes de agentes que delegam | Alta, emergente da conversa entre agentes; mais difícil de limitar |
| Abstração | Dois níveis no mesmo ecossistema (`create_agent`/LCEL e grafo de estados) | Muito alta (`Agent`, `Task`, `Crew`); opaca fora do caso previsto | Média; ferramentas e memória exigem mais montagem |
| Modularidade | Tudo é `Runnable`, componível e trocável | Modular em agentes e tarefas | Modular em agentes |

O LangChain foi escolhido porque o problema é de **um** agente cujas decisões precisam ser vistas e
avaliadas: dá continuidade direta ao MVP em LCEL, oferece autonomia controlável e entrega rastros ao
LangSmith sem código extra. CrewAI e AutoGen passam a fazer sentido com vários agentes especializados;
como `create_agent` é construído sobre o LangGraph, essa evolução não exige trocar de base.

**Agente ReAct e ferramentas.** `create_agent` com nove ferramentas (seção 2.4) e o histórico da sessão
em um checkpointer. O notebook 02 mostra o ciclo ação → observação em perguntas que encadeiam
ferramentas ("tenho vaga no próximo feriado?": `feriados_nacionais` → `verificar_disponibilidade`) e em
uma que não pede ferramenta alguma.

**Chains.** Sequencial (triagem → resposta), paralela (`RunnableParallel` com triagem, resumo e idioma) e
roteadora (a triagem classifica e um `RunnableLambda` devolve a chain especialista; a regra é uma função
Python testável, `escolher_rota`).

**API externa por function calling.** Open-Meteo e BrasilAPI, com chamadas HTTP reais. A escolha por
APIs sem chave é deliberada: o avaliador roda o projeto sem criar conta. As ferramentas tratam o que
falha no mundo real — tempo limite de 10 s, erro HTTP, resposta vazia — e validam a entrada **antes** de
chamar (data inválida, passada ou além dos 16 dias de alcance da previsão).

**Prompt PTCF.** Persona (assistente *do anfitrião*; prefere "não sei" a inventar), Tarefa (os quatro
passos de raciocínio e as regras de decisão), Contexto (data de hoje, dados do imóvel, convenções) e
Formato. Os **exemplos few-shot** são os casos ambíguos do domínio. O efeito foi medido: com um prompt
mínimo, a pergunta "tenho vaga no feriado?" recebe um pedido de esclarecimento e nenhuma ferramenta é
chamada; com o prompt PTCF, o agente descobre o feriado e consulta o calendário.

**Chain-of-thought.** O `gpt-4o-mini` não devolve texto junto com as chamadas de ferramenta, mesmo com
instrução explícita — testei e desisti dessa forma. O raciocínio fica registrado em três lugares
depuráveis: na **trajetória** de ferramentas, no campo `raciocinio` da saída estruturada do
text-to-query (escrito antes do SQL) e no **parecer** da verificação.

**Componentes de confiabilidade.**

| Componente | Escolha | Justificativa |
|---|---|---|
| Parser com tratamento de erro | Uma nova tentativa mostrando o erro ao modelo; depois, valor padrão `intencao="outro"` | A triagem alimenta o roteador: um JSON inválido não pode derrubar o fluxo. Tentar indefinidamente tornaria custo e latência imprevisíveis; o padrão leva à rota de conversa, que é inofensiva. |
| Memória da conversa | Resumo acima de 3.000 tokens, mantendo as 12 mensagens recentes literais | As mensagens são pesadas (resultados de SQL e de busca). Buffer puro cresce sem limite; só janela esquece o começo abruptamente. As recentes literais preservam "ela" e "esse dia"; o resumo preserva nomes, datas e combinados. |
| FAISS | Índice local em disco, exposto como ferramenta | São 41 trechos de 5 documentos: cabe em memória, não pede servidor e vai junto na entrega. Como ferramenta, a busca só é paga quando a pergunta pede; colocar os documentos no prompt custaria ~4.000 tokens em todo turno. |
| Callbacks | `LogCallback` local + rastro no LangSmith | O log local funciona sem credencial e mede a duração por etapa; o LangSmith guarda o rastro para a avaliação. Os dois usam o mesmo mecanismo, sem alterar o agente. |

### 2.3 Fase 3 — memória de curto e longo prazo

**Estratégia, pela taxonomia CoALA.**

| Memória | No Maré | Onde fica |
|---|---|---|
| De trabalho (curto prazo) | As mensagens da conversa atual, incluindo resultados de ferramentas | Estado da sessão (checkpointer), por `thread_id`; em SQLite na aplicação |
| Semântica | Fatos e preferências: "o João sempre pede check-in antecipado" | Índice FAISS de lembranças, em disco |
| Episódica | Resumo de cada conversa encerrada | O mesmo índice, com `tipo = episodica` |
| Procedural | Regras de decisão e exemplos do prompt; código das ferramentas | `prompts.py` e `tools/` |

Critério de separação: vai para o curto prazo o que só importa nesta conversa; para o longo prazo, o que
continuará verdadeiro semana que vem. **Dados de reserva não são memória do agente**: ficam no banco e
são consultados a cada pergunta, para não existir uma segunda fonte da verdade.

**Janela de contexto.** Três técnicas combinadas, cada uma cobrindo a falha da outra: janela deslizante
(recentes literais), sumarização (o que saiu da janela) e busca vetorial (lembranças de outras
conversas). `memory.montar_contexto` implementa a combinação de forma explícita; no agente, as duas
primeiras estão no `SummarizationMiddleware` e a terceira na ferramenta `buscar_lembrancas`.

**Ferramentas especializadas de memória.**

| | LangMem | Mem0 | Letta (MemGPT) |
|---|---|---|---|
| Arquitetura | Ferramentas que o agente chama para gravar/buscar + gestor em segundo plano, sobre o *store* do LangGraph | Um LLM extrai e atualiza fatos das conversas em um banco vetorial; API `add`/`search` com escopos | Memória central dentro do contexto, mais memórias de recordação e de arquivo; o agente edita a própria memória |
| Caso de uso | Agentes LangGraph que precisam de longo prazo sem sair do ecossistema | Personalização por usuário em produtos com muitos usuários | Agentes de longa duração, com conversas muito extensas |
| Custo de adoção | Uma dependência e um *store* | Banco vetorial ou serviço; chamadas extras de LLM | Operar um servidor e migrar o agente para o runtime |

**Decisão:** nenhuma das três entra agora. O Maré tem um usuário e dezenas de lembranças; o padrão do
LangMem (o agente decide gravar e buscar por ferramentas) é o que o domínio pede e cabe em ~100 linhas
sobre o FAISS já usado, mantendo a memória transparente (cada lembrança pode ser listada e apagada na
aplicação) e a entrega reprodutível. Eu mudaria para Mem0 com vários anfitriões, ou para LangMem em um
sistema multiagente que compartilhe o *store*.

**Chatbot, intenção e entidades.** A intenção aparece na escolha da ferramenta e as entidades nos
argumentos da chamada; quando falta uma entidade ("quanto fica uma estadia de 4 noites?"), o agente
pergunta a data e completa no turno seguinte.

**Validação em conversa real.** Seis turnos na mesma sessão, com sete checagens automáticas sobre o que
de fato aconteceu (ferramentas e argumentos registrados): 7 de 7 atendidas — entre elas, resolver "a
segunda delas" como a Marina, consultar o clima de 14/11 sem a data ser dita e decompor um pedido
composto em três ferramentas. Em outra sessão, com outro agente, a preferência gravada ("tom informal")
é recuperada e usada.

### 2.4 Fase 4 — ferramentas externas e RAG existente

**As nove ferramentas, por tipo.**

| Ferramenta | Tipo | Lógica central |
|---|---|---|
| `calcular_estadia` | Hardcoded | Aritmética em Python, com a regra fixa do desconto semanal |
| `verificar_disponibilidade` | Hardcoded | SQL fixo sobre reservas confirmadas e bloqueios |
| `consultar_reservas_sql` | Text-to-query | LLM gera o SQL; validação determinística antes de executar |
| `buscar_regras_da_casa` | RAG | Múltiplas consultas + busca vetorial no índice existente |
| `previsao_do_tempo` | API web externa | GET no Open-Meteo |
| `feriados_nacionais` | API web externa | GET na BrasilAPI |
| `redigir_mensagem_hospede` | Semântica | Texto produzido pelo modelo a partir dos fatos recebidos; nunca envia |
| `salvar_lembranca` / `buscar_lembrancas` | Memória | Gravação e busca no índice de lembranças |

**Hardcoded x semântica**, medido: três chamadas de `calcular_estadia` com a mesma entrada dão 1 saída
distinta; duas de `redigir_mensagem_hospede` dão 2. Nas ferramentas híbridas a fronteira é traçada de
propósito — o modelo propõe (o SQL, a reformulação) e o código determinístico decide o que executa.

**APIs por tipo de uso.** *Web APIs externas* (Open-Meteo, BrasilAPI) recebem os cuidados de rede. A
*API interna* é a camada de dados sobre o SQLite, e o cuidado é outro — o dano, não a rede: o agente só
tem conexão **somente leitura**. *Microsserviço* e *função serverless* não existem hoje; o primeiro é o
papel que o channel manager terá, o segundo seria um webhook de "nova reserva".

**Text-to-query.** Quatro etapas, só a primeira dependente do modelo: gerar (raciocínio + SQL) →
validar (uma instrução, só `SELECT`/`WITH`, sem palavras de escrita, com `LIMIT`) → executar em conexão
somente leitura → devolver SQL e resultado.

**Agente de recuperação e a falha real.** O índice é apenas carregado do disco (`FAISS.load_local`).
Testei dez perguntas difíceis medindo a posição do trecho correto:

- A hipótese inicial estava errada. Eu esperava falha por sinônimo ("pet" x "animais de estimação",
  "barulho" x "período de repouso"); os embeddings resolveram essas, inclusive a pergunta em inglês.
- As falhas reais são de **gíria** e de **pergunta indireta**: *"posso deixar o totó sozinho enquanto
  vou à praia?"* (trecho correto na posição 14 de 41) e *"ganho alguma coisa ficando a semana inteira?"*
  (posição 5, fora do top-4).

**Diagnóstico, pelos documentos-fonte devolvidos.** Para a pergunta do "totó", os quatro trechos
retornados tratam de praia, de sair de casa e de crianças acompanhadas — nenhum de animais. Logo, a
geração não é a culpada: o modelo respondeu coerentemente ("não encontrei") com o que recebeu. O defeito
está antes: "totó" não carrega o sentido de "animal de estimação" para o modelo de embeddings, e o
vetor da pergunta ficou dominado pelo segundo tema ("deixar sozinho / ir à praia"). Causa: **descompasso
de vocabulário**, agravado por uma pergunta com dois temas.

**Correção: múltiplas consultas.** O modelo gera três reformulações em linguagem de regulamento e a
busca é feita com elas **e com a pergunta original**, unindo os melhores resultados. Preferi essa técnica
à reescrita única (aposta tudo em uma reescrita e descarta a original) e ao documento hipotético (HyDE
inventaria uma resposta que pode afirmar o contrário da regra real — justamente o risco a evitar em
regulamento). Resultado: os dez casos difíceis passam de **8/10 para 10/10** no top-4, sem regressão. O
custo é real e foi medido: a busca vai de ~0,3 s para ~3 s.

### 2.5 Fase 5 — o agente integrador

**Verificação de respostas.** Uma chamada de modelo com saída estruturada faz duas checagens: (1)
**consistência factual por NLI** — cada afirmação da resposta é rotulada *sustentada*, *contradita* ou
*neutra* em relação à evidência; (2) **coerência lógica** — contradição interna ou conclusão que não
segue das premissas. Reprovada, a resposta é refeita **uma** vez com o parecer; se ainda reprovar, sai
com um aviso visível. A verificação faz parte do agente: está dentro de `responder()`, a função usada
pela aplicação e pela avaliação.

Duas decisões merecem registro:
- **Usar o próprio LLM como modelo de NLI**, como na disciplina. Um modelo NLI dedicado seria mais
  barato por chamada, mas exigiria outro componente e bons resultados em português.
- **A evidência são as consultas recentes da conversa, não só as do turno**, e rascunhos de mensagem
  não contam como evidência. Essa regra nasceu de um defeito real, descrito na seção 3.4.

**Agente único e executor.** `create_agent` com as nove ferramentas de seis categorias. O notebook 05
mostra um turno que combina SQL, API e RAG, decidido pelo agente.

**Histórico de conversa.** `RunnableWithMessageHistory` foi integrado ao agente e funciona; o agente
final usa o checkpointer porque ele guarda o estado completo (também os resultados de ferramentas, o
que evita consultas repetidas), persiste em SQLite e traz a sumarização no mesmo mecanismo.

**Streamlit.** Formulários de hóspedes, reservas e bloqueios (com validação de conflito de datas), chat
com as ferramentas e o parecer de cada resposta, e a lista de lembranças.

---

## 3. Resultados da avaliação

### 3.1 Método

- **Dataset do agente:** 15 casos com pergunta, resposta de referência e **trajetória de ferramentas
  esperada** — 3 de SQL, 3 de RAG, 2 de clima, 1 de feriados, 2 combinando ferramentas, 1 de lógica fixa,
  1 saudação, 1 fora do escopo e 1 "armadilha" (o anfitrião afirma um dado falso e pede confirmação).
- **Dataset do verificador:** 12 casos rotulados — 6 respostas corretas e 6 forjadas com um defeito
  conhecido (data errada, valor errado, regra invertida, disponibilidade invertida, clima invertido,
  incoerência lógica).
- **Dois experimentos** sobre o dataset do agente: `base` (busca direta no RAG, sem verificação) e
  `final` (múltiplas consultas e verificação).
- **Avaliadores:** `trajetoria_correta` e `trajetoria_cobertura` (determinísticos), `qualidade_resposta`
  (juiz LLM: 1,0 / 0,5 / 0,0 com justificativa), `verificacao_aprovada` e, no verificador,
  `veredito_correto`.
- Três repetições por caso a partir da rodada 2 (45 execuções por experimento), data fixa e banco próprio.

### 3.2 Resultado final (rodada 4)

| Experimento | Execuções | Trajetória correta | Cobertura | Qualidade | Respostas refeitas | Latência mediana | Tokens |
|---|---|---|---|---|---|---|---|
| `base-71a6510b` | 45 | 1,000 | 1,000 | 0,933 | — | 2,8 s | 266 mil |
| `final-5e600756` | 45 | 1,000 | 1,000 | 0,978 | 0 | 5,9 s | 342 mil |
| `verificador-db727cb9` | 36 | — | — | acurácia 1,000 | — | 2,3 s | 37 mil |

Latência e tokens foram lidos da API do LangSmith (que registra 46 rastros no experimento `final`; as 45 execuções avaliadas são as do arquivo de resultados). O verificador barrou as 18 respostas forjadas e
aprovou as 18 corretas.

Qualidade por categoria, na rodada final:

| Categoria | base | final |
|---|---|---|
| sql | 0,944 | 1,000 |
| rag | 0,889 | 0,889 |
| clima · feriados · saudação · fora do escopo · armadilha | 1,000 | 1,000 |
| combinado | 0,917 | 1,000 |
| hardcoded | 0,667 | 1,000 |

### 3.3 A avaliação como ciclo: quatro rodadas

| Rodada | Qualidade (base / final) | Trajetória (base / final) | Refeitas (final) | Verificador |
|---|---|---|---|---|
| 1 — 15 casos × 1 | 0,900 / 0,900 | 0,933 / 0,933 | 0 | — |
| 2 — 15 casos × 3 | 0,933 / 0,967 | 1,000 / 1,000 | 0 | 100% |
| 3 — 15 casos × 3 | 0,944 / 0,944 | 1,000 / 1,000 | 2 | 100% |
| 4 — final | 0,933 / 0,978 | 1,000 / 1,000 | 0 | 100% |

Cada rodada apontou defeitos, corrigidos **no agente ou no juiz — nunca nas respostas de referência**:

| Rodada | O que as métricas mostraram | Correção |
|---|---|---|
| 1 | Trajetória 0,933: no caso de cancelamento, o agente respondeu a regra e, sem ser pedido, consultou o banco e calculou o reembolso de uma hóspede. Na "armadilha", o SQL filtrou pela data falsa e o agente disse "não encontrei". Dois erros eram do **juiz**: sem a data de hoje, julgou 14/11 fora de "próximos 7 dias"; e descontou nota por informação extra correta. | Regras no prompt do agente; o juiz passou a receber a data de hoje; três repetições por caso; criado o experimento do verificador. |
| 2 | O `base` omitiu, nas três repetições, a hóspede que chega **hoje** em "quem chega nos próximos 7 dias?". | Regra "hoje está incluído" no agente e no text-to-query. |
| 3 | A "armadilha" continuou falhando: a regra no prompt do agente não bastava, porque quem escreve o filtro é o text-to-query. | Regra e exemplo no prompt do text-to-query: pergunta que cita um hóspede traz as reservas dele pelo nome. |
| 4 | A "armadilha" passa nas três repetições dos dois experimentos. | — |

### 3.4 Defeitos reais encontrados ao executar

Além dos defeitos apontados pelas métricas, executar o sistema com o modelo real revelou outros. Todos
foram corrigidos; os de código determinístico ganharam teste que falhava antes da correção.

| Onde apareceu | Defeito | Correção |
|---|---|---|
| Notebook 03 | Text-to-query acrescentava `AND r.id = 1`, copiado das linhas de exemplo do esquema; "quem chega nos próximos 7 dias?" voltava vazio | Regra "nunca filtre por id" e exemplos de pergunta → SQL; conferência `scripts/checar_sql.py` |
| Notebook 03 | O resumo automático do histórico **inventou hóspedes** quando o trecho a resumir terminava no meio de um turno | Prompt de resumo em português, proibindo dedução ("a resposta não consta neste trecho") |
| Notebook 03 | Pedido especial de uma reserva era procurado nas lembranças, não no banco | Regra no prompt de sistema |
| Aplicação, no navegador | Duas lembranças salvas na mesma resposta: **só uma era gravada** — o agente executa ferramentas em paralelo e o índice não é seguro para escrita simultânea | Trava na memória de longo prazo; teste de concorrência |
| Notebook 05 | A ferramenta de redação **inventou "não aceitamos animais"**, contrariando a regra recém-consultada; a segunda versão passou na verificação, porque a evidência era só do turno e incluía o próprio rascunho | A ferramenta passou a receber os fatos a incluir; a verificação passou a usar as consultas recentes da conversa e a ignorar rascunhos |

### 3.5 Análise comparativa e conclusões

**Trajetória.** A partir da rodada 2 o agente chamou exatamente as ferramentas esperadas em todas as
execuções. Escolher e encadear ferramentas é o comportamento mais estável do sistema; o único erro de
trajetória (rodada 1) foi por excesso, não por falta. Por serem determinísticas, estas são as métricas
mais confiáveis do conjunto.

**Qualidade.** Entre 0,93 e 0,98 nas rodadas com repetição. As perdas remanescentes são divergências de
critério com o juiz, não erros de fato: informação correta além do pedido (o feriado seguinte; as outras
faixas de reembolso).

**O juiz também erra.** Na rodada final, uma execução do `base` recebeu 0,0 com a justificativa "a
resposta do assistente está correta". Notas de juiz LLM têm ruído próprio; as conclusões se apoiam nos
casos lidos um a um.

**Base x final: o que os dados permitem afirmar.** Nas três rodadas com repetição, o `final` empatou ou
ficou ligeiramente à frente (de 0,00 a 0,05). É uma vantagem pequena, da ordem do ruído de 45 execuções:

- *Múltiplas consultas.* Na rodada final, o `base` respondeu em uma execução que não haveria reembolso
  no cancelamento a 3 dias — o trecho certo não foi recuperado — e o `final` acertou a regra em todas.
  É o efeito esperado, observado no sistema inteiro, mas raro: na pergunta do "totó", que falha na busca
  direta isolada, o `base` acerta, porque **o próprio agente reescreve a pergunta** ao chamar a
  ferramenta ("o hóspede pode deixar o *cachorro* sozinho…"). Dentro do agente, parte do efeito da
  transformação de consulta é redundante; seu valor está medido isoladamente (8/10 → 10/10).
- *Verificação.* Em 135 execuções do `final` (rodadas 2 a 4), só 2 respostas foram refeitas, e ambas eram
  falsos positivos. O agente raramente contradiz a evidência que acabou de buscar. O valor da camada
  aparece no experimento próprio (108 de 108 vereditos corretos nas três rodadas) e nos defeitos que
  ela pegou em uso — a mensagem que contradizia a regra dos animais e a preferência atribuída ao hóspede
  errado (seção 5.2).
- *O custo existe e foi medido:* a latência mediana passa de 2,8 s para 5,9 s e o consumo de tokens
  cresce 28%.

**Conclusão.** As duas melhorias são redes de segurança: quase não alteram a nota média deste dataset,
mas evitam erros raros e caros (dizer ao hóspede o contrário da regra). Para um assistente que redige
mensagens em nome do anfitrião, considero o custo de ~3 s por turno justificado; em um uso sensível a
latência, a verificação poderia rodar só nos turnos que redigem mensagens ou citam valores.

**O que a verificação não pega.** Nas rodadas em que a "armadilha" falhou, a resposta errada ("não
encontrei a reserva") foi **aprovada**: ela é coerente com a evidência, porque a consulta veio vazia. A
verificação confere a resposta contra a evidência, não a qualidade da evidência.

---

## 4. Limitações e melhorias

| Limitação | Efeito | Melhoria possível |
|---|---|---|
| Verificação feita pelo mesmo LLM do agente | Vieses compartilhados; não confere a qualidade da evidência (um SQL errado passa) | Modelo NLI dedicado (cross-encoder multilíngue); checar o SQL contra a pergunta |
| Afirmações "neutras" não reprovam | Um fato inventado que não contradiz a evidência passa, apenas rotulado | Tratar como suspeita toda afirmação factual sem evidência em turnos que redigem mensagens |
| Text-to-query com variação | `checar_sql.py` oscila entre 11 e 12 acertos de 12 entre execuções ("essa semana", subconsultas) | Mais exemplos, modelo maior só nessa etapa, ou consultas parametrizadas para as perguntas frequentes |
| Dataset pequeno e juiz ruidoso | Diferenças de centésimos não são significativas | Mais casos e mais repetições; calibrar o juiz com exemplos anotados |
| A rodada final antecedeu duas correções | A correção da ferramenta de redação e o cabeçalho da busca de lembranças vieram depois; nenhum dos 15 casos usa redação nem lembranças, então os números não dependem delas | Incluir casos de redação e de memória no dataset |
| Previsão do tempo limitada a 16 dias | O agente informa que não há previsão | Climatologia histórica como apoio |
| Custo das melhorias | +3 s de latência mediana e +28% de tokens; busca de 0,3 s para 3 s | Embeddings em lote, cache de perguntas, verificação seletiva |
| Dados fictícios e um imóvel | Não exercita volume nem concorrência reais | Integração com um channel manager (há um adaptador iniciado fora desta entrega) |
| `langchain-community` em descontinuação | O FAISS usado nas aulas vem desse pacote, que traz `langchain-classic` como dependência **transitiva** (não é importado em nenhum ponto do projeto) | Migrar para o pacote de integração dedicado do FAISS |
| Memória sem limiar de relevância | Com poucas lembranças, a busca devolve todas; o agente já atribuiu a um hóspede uma preferência do anfitrião (a verificação pegou) | Limiar de distância; metadado "sobre quem" filtrável |

---

## 5. Evidências de execução

### 5.1 Onde está cada evidência

| Evidência | Arquivo |
|---|---|
| Notebooks executados com o modelo real | `notebooks/01` a `05` (saídas gravadas) |
| Falha de recuperação e correção | `relatorio/evidencias/falha_recuperacao.md` · notebook 04 |
| Verificação: resposta correta x forjada | `relatorio/evidencias/verificacao.md` · notebook 05 |
| Métricas e respostas de todas as execuções | `relatorio/evidencias/avaliacao.json` (rodada final) e `avaliacao_rodada_2.json`, `_3.json` |
| Registros lidos da API do LangSmith | `relatorio/evidencias/langsmith.md` |
| Capturas da aplicação | `relatorio/capturas/` |
| Testes automatizados | `tests/` — 181 testes, incluindo a aplicação Streamlit |

### 5.2 A aplicação em uso

![Três turnos encadeados](capturas/01_chat_tres_turnos.png)

*Figura 1 — Três turnos na mesma conversa. "Ela" no terceiro turno é resolvido pelo histórico. Cada
resposta mostra as ferramentas chamadas e o resultado da verificação.*

![RAG e verificação](capturas/02_chat_rag_e_verificacao.png)

*Figura 2 — A pergunta do "totó" respondida pelos documentos da casa, com o parecer aberto: cada
afirmação tem o rótulo de NLI e o trecho de evidência.*

![Verificação reprovando](capturas/03_chat_memoria_nova_conversa.png)

*Figura 3 — A verificação em ação, em uso real. Em uma conversa nova, o agente recuperou as lembranças e
atribuiu ao João uma preferência que é do anfitrião ("prefere mensagens em tom informal"). A verificação
reprovou, o agente refez, a segunda versão também foi reprovada e a resposta saiu com o aviso visível.*

![Lembranças](capturas/04_lembrancas.png)

*Figura 4 — Memória de longo prazo: duas lembranças semânticas e o resumo episódico da conversa encerrada.*

![Formulário](capturas/06_reserva_salva.png)

*Figura 5 — Formulário de reservas, a entrada de dados do sistema.*

![Reserva do formulário no chat](capturas/07_chat_reserva_do_formulario.png)

*Figura 6 — A reserva criada no formulário, consultada em seguida pelo chat.*

### 5.3 Registros no LangSmith

Rastro de uma execução do experimento `final` para "Vai chover no dia do check-in da Marina Costa?",
como gravado no LangSmith (duração total de 7,8 s):

| # | Tipo | Nome | Duração | Entrada |
|---|---|---|---|---|
| 1 | llm | ChatOpenAI | 0,85 s | |
| 2 | tool | `consultar_reservas_sql` | 1,37 s | "Qual a data do check-in da Marina Costa?" |
| 3 | llm | ChatOpenAI (geração do SQL) | 1,36 s | |
| 4 | llm | ChatOpenAI | 1,13 s | |
| 5 | tool | `previsao_do_tempo` | 0,53 s | `{"data": "2026-11-14"}` |
| 6 | llm | ChatOpenAI | 1,19 s | |
| 7 | llm | ChatOpenAI (verificação) | 2,69 s | |

Notas registradas nesse rastro: `trajetoria_correta` 1,0; `trajetoria_cobertura` 1,0;
`qualidade_resposta` 1,0; `verificacao_aprovada` 1,0.

Links dos experimentos (exigem acesso à conta do autor):

- Dataset do agente: https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/datasets/b30727f9-a2a4-447e-ab49-5c28e3e33c0b
- Experimento `base`: https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/projects/p/b5aec4ab-50ac-4306-8c80-c61bad5201cc
- Experimento `final`: https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/projects/p/48172881-ac48-4c35-a413-d99cb58a4d01
- Experimento `verificador`: https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/projects/p/e667843e-d8a5-447a-8233-9cc66df262be

LANGSMITH_CAPTURAS

### 5.4 Log local de uma execução (callback)

```
11:46:04 | llm_inicio        | ChatOpenAI
11:46:05 | llm_fim           | ferramentas_pedidas: ['feriados_nacionais']      duracao_s: 1.338
11:46:05 | ferramenta_inicio | feriados_nacionais   entrada: {'ano': 2026}
11:46:05 | ferramenta_fim    | feriados_nacionais   saida: Feriados nacionais de 2026 (fonte: BrasilAPI)...
11:46:06 | llm_fim           | ferramentas_pedidas: ['previsao_do_tempo']       duracao_s: 1.022
11:46:06 | ferramenta_inicio | previsao_do_tempo    entrada: {'data': '2026-11-15'}
11:46:07 | ferramenta_fim    | previsao_do_tempo    saida: Previsão para 2026-11-15 em Ubatuba-SP...
11:46:08 | llm_fim           | ferramentas_pedidas: []                          duracao_s: 1.242
```

---

## 6. Uso de IA

Este trabalho foi desenvolvido com o apoio do **Claude Code** (Anthropic, modelo Claude), na condição de
"sinal verde" prevista no enunciado.

- **O que a ferramenta fez:** escreveu o código, os testes, os notebooks e o rascunho deste relatório;
  executou os experimentos e as capturas da aplicação.
- **O que coube ao autor:** a escolha do domínio e das fontes de dados, as decisões de projeto (agente
  único com `create_agent`, SQLite alimentado por formulários, APIs sem chave, desenho da memória, forma
  da entrega), a aprovação do desenho e do plano antes da implementação, e a revisão do resultado.
- **Verificação do conteúdo:** os números deste relatório vêm de arquivos gerados por execução real
  (`relatorio/evidencias/`) e dos registros do LangSmith; nenhum resultado foi escrito à mão.
- O agente construído usa `gpt-4o-mini` e `text-embedding-3-small` (OpenAI).

---

## 7. Como reproduzir

```bash
uv sync                               # dependências fixadas em uv.lock
uv run pytest                         # 181 testes, sem chaves
uv run python scripts/seed_db.py      # banco de exemplo
uv run streamlit run app.py           # aplicação
bash scripts/verificar_entrega.sh     # clone limpo + testes + 5 notebooks em modo dummy
```

Sem `OPENAI_API_KEY`, o projeto roda em **modo dummy**: modelo de chat local guiado por roteiro,
embeddings determinísticos e respostas gravadas das duas APIs; banco, validações, SQL e FAISS rodam de
verdade. Com as chaves no `.env`, `uv run python -m avaliacao.rodar` refaz os experimentos no LangSmith.
O mapa "item da rubrica → notebook e seção" está no `README.md`.
