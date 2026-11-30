# Guia de apresentação: o que mostrar para cumprir todos os itens obrigatórios

Este guia cobre as três coisas que o enunciado exige: os **4 entregáveis**, os **3 requisitos mínimos do
vídeo** e os **28 itens da rubrica** (cada um é "demonstrou / não demonstrou"). Para cada item: onde está
a evidência, o que abrir na tela e a frase que resume a decisão.

Os números de seção se referem aos notebooks em `notebooks/` (já executados, com as saídas gravadas).

---

## Parte A — Os 4 entregáveis (o que enviar no Moodle)

| # | Entregável | O que enviar | Conferir antes |
|---|---|---|---|
| 1 | Código / notebooks | `ricardo_roma_agente_hospedagem.zip` | Rode `bash scripts/empacotar.sh` depois da sua última alteração |
| 2 | Relatório técnico (PDF) | `relatorio/ricardo_roma_ai-agents_langchain-agents.pdf` | Nome do arquivo exatamente esse; leia e ajuste o texto para a sua voz |
| 3 | Registro de avaliação no LangSmith | Os links dos experimentos (relatório, seção 5.3) + `relatorio/evidencias/avaliacao.json` e `langsmith.md`, que já vão no zip | Opcional: capturas do painel em `relatorio/capturas/langsmith_*.png` |
| 4 | Vídeo de demonstração | Link do Google Drive do aluno, "qualquer pessoa com o link" | Testar o link em janela anônima |

**Alternativa sem credenciais (exigida no entregável 1):** já existe. Sem `OPENAI_API_KEY` o projeto roda
em modo dummy; `bash scripts/verificar_entrega.sh` prova isso em um clone limpo. Vale citar no vídeo.

---

## Parte B — Os 3 requisitos mínimos do vídeo

O enunciado diz que o vídeo **precisa** mostrar estas três coisas, em interação real:

| Requisito do enunciado | O que digitar no chat | O que apontar na tela |
|---|---|---|
| Uma pergunta que exige raciocinar e decidir usar ferramenta | "Tenho vaga no próximo feriado?" | As caixas `feriados_nacionais` e `verificar_disponibilidade`: ninguém disse a data, o agente descobriu e encadeou |
| Uma chamada de ferramenta real, **incluindo a API externa** | "Vai chover no check-in da Marina?" | A caixa `previsao_do_tempo` aberta, com a data nos argumentos e a resposta do Open-Meteo |
| Evidência de memória entre turnos | "E quanto ela pagou?" | "Ela" não foi nomeada; a resposta cita a Marina |

Além disso: **webcam ligada**, com o rosto e a tela visíveis ao mesmo tempo.

Com essas três perguntas o mínimo do vídeo está cumprido. O resto do roteiro (`relatorio/roteiro_video.md`)
serve para cobrir a rubrica.

---

## Parte C — Os 28 itens da rubrica

Para cada item: **onde está**, **o que mostrar** e **a frase-chave**. No vídeo não cabe abrir os 28; a
coluna "No vídeo" marca os que valem ser mostrados ao vivo. Os demais ficam demonstrados nos notebooks e
no relatório, que o avaliador lê.

### Competência 1 — Chain executável com entrada e saída estruturadas

| Item | Onde | O que mostrar | Frase-chave | No vídeo |
|---|---|---|---|---|
| 1.1 Anatomia, tipo e maturidade agêntica | Notebook 01, seções 2 e 3 | A tabela de componentes e a tabela de níveis de maturidade | "É um agente híbrido: reativo nas consultas simples, deliberativo nas compostas. Parte do nível 1 e chega ao 4." | Falar em 1 frase |
| 1.2 Planejamento e memória aumentada | Notebook 01, seção 4 | A árvore "Preparar a chegada da Marina" e a tabela curto x longo prazo | "O clima depende da data, que vem da reserva: por isso o agente observa cada resultado antes do próximo passo." | — |
| 1.3 `PromptTemplate` / `ChatPromptTemplate` | Notebook 01, seção 5 | Os dois templates impressos e reutilizados em três pedidos | "Um para texto simples, outro para mensagens com papéis." | — |
| 1.4 Output parser com JSON | Notebook 01, seção 6 | O `PedidoEstruturado` devolvido, com "dia 14" virando `2026-11-14` | "O resto do sistema recebe um objeto validado, não texto para interpretar." | — |
| 1.5 Runnable (`invoke`, `batch`, `stream`) e `@chain` | Notebook 01, seções 7 e 8.1 | Os 5 pedidos triados em lote; o texto chegando em pedaços; a função com `@chain` | "A mesma chain, três formas de execução." | — |
| 1.6 LCEL e justificativa | Notebook 01, seções 8.2 e 9 | "4 etapas rastreáveis x 1" e a tabela de critérios | "Escolhi LCEL por streaming, paralelismo e rastro no LangSmith; uso `@chain` onde há desvio de fluxo." | Falar em 1 frase |

### Competência 2 — Agentes com ferramentas, chains, ReAct e prompts avançados

| Item | Onde | O que mostrar | Frase-chave | No vídeo |
|---|---|---|---|---|
| 2.1 Comparação de orquestradores | Notebook 02, seção 1 | A tabela LangChain x CrewAI x AutoGen | "É um agente só, e eu preciso ver e avaliar cada decisão: autonomia controlável e rastro nativo." | — |
| 2.2 Agente com ferramentas e memória; ReAct | Notebook 02, seção 2 | O ciclo Ação → Observação de "Tenho vaga no próximo feriado?" | "`create_agent` faz o ciclo raciocinar-agir; é o equivalente moderno do `initialize_agent`." | **Sim** (pergunta 1 da Parte B) |
| 2.3 Chains sequenciais/paralelas e roteamento | Notebook 02, seções 3 e 4 | Os 3 ramos em paralelo; as três rotas (dados, regras, conversa) | "O roteador escolhe um caminho; o agente encadeia vários." | — |
| 2.4 API externa via function calling | Notebook 02, seção 5 | O esquema da ferramenta, a chamada pedida pelo modelo e a resposta real da API | "Duas APIs reais e sem chave: Open-Meteo e BrasilAPI." | **Sim** (pergunta 2 da Parte B) |
| 2.5 PTCF, few-shot e chain-of-thought | Notebook 02, seção 6 | O prompt com os quatro blocos; a comparação "prompt mínimo x PTCF"; o campo `raciocinio` do SQL | "Com o prompt mínimo ele pede esclarecimento; com o PTCF ele descobre o feriado e consulta." | — |
| 2.6 Confiabilidade + justificativas | Notebook 02, seções 7 e 8 | O parser se recuperando do JSON inválido; janela e resumo; FAISS como ferramenta; o log do callback; a tabela de justificativas | "Cada componente tem a alternativa que descartei e o porquê." | — |

### Competência 3 — Chatbots com memória de curto e longo prazo

| Item | Onde | O que mostrar | Frase-chave | No vídeo |
|---|---|---|---|---|
| 3.1 Curto x longo prazo com CoALA | Notebook 03, seção 1 | A tabela trabalho / semântica / episódica / procedural | "Dado de reserva não é memória do agente: fica no banco, para não ter duas fontes da verdade." | Falar em 1 frase |
| 3.2 Janela de contexto: sliding window / sumarização + busca vetorial | Notebook 03, seção 2 | O contexto montado (resumo + 12 recentes + lembrança do João) | "Três técnicas, cada uma cobrindo a falha da outra." | — |
| 3.3 Comparação de ferramentas de memória | Notebook 03, seção 3 | A tabela LangMem x Mem0 x Letta e a decisão | "Implementei no padrão do LangMem; mudaria para Mem0 com vários anfitriões." | — |
| 3.4 Chatbot com memória de curto prazo | Notebook 03, seção 4 | "Qual é o nome da faxineira?" com e sem o buffer; as duas sessões isoladas | "O papel do `ConversationBufferMemory` é feito pelo histórico da sessão." | **Sim** (pergunta 3 da Parte B) |
| 3.5 Intenção e entidades | Notebook 03, seção 5 | As 5 falas com intenção e entidades; "Quanto fica 4 noites?" → o agente pede a data | "A intenção vira a escolha da ferramenta; as entidades, os argumentos." | — |
| 3.6 Validação em conversa real multi-turno | Notebook 03, seções 6 e 7 | As **7/7 checagens** e a lembrança usada em outra sessão | "Não é impressão: são checagens sobre as ferramentas e os argumentos registrados." | **Sim** (memória de longo prazo: "Lembre que…" → Nova conversa → "O que você sabe sobre o João?") |

### Competência 4 — Ferramentas externas e RAG existente

| Item | Onde | O que mostrar | Frase-chave | No vídeo |
|---|---|---|---|---|
| 4.1 Hardcoded x semânticas | Notebook 04, seção 1 | O catálogo das 9 ferramentas; "1 saída distinta x 2" | "Onde errar é inaceitável, código fixo; onde não há resposta única, o modelo." | — |
| 4.2 APIs por tipo de uso | Notebook 04, seção 2 | A tabela web API / API interna / microsserviço / serverless; as falhas tratadas; a escrita barrada | "Na API externa o cuidado é a rede; na interna, o dano: por isso somente leitura." | — |
| 4.3 Text-to-query | Notebook 04, seção 3 | Raciocínio + SQL + resultado; as tentativas barradas; "Apague as reservas" recusado | "O modelo propõe o SQL; o código decide se ele pode rodar." | Opcional: abrir a caixa `consultar_reservas_sql` no chat |
| 4.4 Agente de recuperação sobre FAISS existente | Notebook 04, seção 4 | Os arquivos do índice com a data de gravação; "41 trechos já indexados" | "O índice só é carregado; nada é reindexado." | — |
| 4.5 Falha real diagnosticada e corrigida | Notebook 04, seções 5 a 7 | Os 4 documentos-fonte devolvidos para o "totó"; "posição 14 de 41"; **8/10 → 10/10** | "Eu esperava falha em 'pet'; a falha real foi gíria e pergunta indireta. Corrigi com múltiplas consultas." | **Sim** ("Ela pode deixar o totó sozinho em casa enquanto vai à praia?") |

### Competência 5 — Agente integrador, verificação e LangSmith

| Item | Onde | O que mostrar | Frase-chave | No vídeo |
|---|---|---|---|---|
| 5.1 Verificação factual e de coerência | Notebook 05, seção 1 | Resposta correta x forjada; a falha injetada sendo refeita | "Cada afirmação recebe um rótulo de NLI contra o que as ferramentas devolveram." | **Sim** (abrir o painel "Verificação" de uma resposta) |
| 5.2 Agente único com RAG, SQL e API | Notebook 05, seção 2 | O turno com as categorias `api`, `rag`, `text-to-query` | "Nove ferramentas, seis categorias, um executor." | Já aparece nas perguntas anteriores |
| 5.3 Executor do agente | Notebook 05, seção 2 | O código de `criar_agente` com `create_agent` | "No LangChain 1.x o executor é o próprio grafo devolvido pelo `create_agent`." | Falar em 1 frase |
| 5.4 `RunnableWithMessageHistory` | Notebook 05, seção 3 | O agente envolvido pelo `RunnableWithMessageHistory` respondendo "E quanto ela pagou?"; a tabela comparando com o checkpointer | "Funciona, mas guarda só pergunta e resposta; o checkpointer guarda também os resultados das ferramentas." | — |
| 5.5 Interface Streamlit | `app.py` | A aplicação rodando | "Os formulários alimentam o banco que o agente consulta." | **Sim** (o vídeo inteiro) |
| 5.6 Avaliação de qualidade e trajetória no LangSmith | Notebook 05, seção 4 · relatório, seção 3 | A tabela das 4 rodadas; o painel do LangSmith com o experimento `final` | "Trajetória 100%, qualidade 0,98, verificador 36 de 36. A diferença para o agente base é pequena, e eu explico por quê." | **Sim** (mostrar o painel) |

---

## Parte D — Roteiro enxuto que cobre tudo (8 a 10 minutos)

| Tempo | O que fazer | Itens cobertos |
|---|---|---|
| 0:00 – 0:45 | Apresentar o problema em duas frases e mostrar as abas Reservas e Hóspedes | Domínio, 5.5 |
| 0:45 – 2:00 | "Tenho vaga no próximo feriado?" — abrir as caixas de ferramentas | Requisito 1 do vídeo, 2.2, 2.4 |
| 2:00 – 3:00 | "Vai chover no check-in da Marina?" — abrir `previsao_do_tempo` | Requisito 2 do vídeo, 2.4, 5.2 |
| 3:00 – 3:30 | "E quanto ela pagou?" | Requisito 3 do vídeo, 3.4 |
| 3:30 – 4:30 | "Ela pode deixar o totó sozinho em casa enquanto vai à praia?" — abrir o painel Verificação | 4.5, 5.1 |
| 4:30 – 5:30 | Criar uma reserva no formulário e perguntar por ela no chat | 5.5, 4.3 |
| 5:30 – 6:45 | "Lembre que o João Pereira sempre pede check-in antecipado e que eu prefiro mensagens em tom informal." → Nova conversa → "O que você sabe sobre o João Pereira?" → aba Lembranças | 3.1, 3.6 |
| 6:45 – 8:00 | Painel do LangSmith: experimento `final`, métricas e um rastro aberto | 5.6 |
| 8:00 – 9:30 | Fechamento falado: híbrido e nível 4 (1.1), LCEL (1.6), `create_agent` como executor (5.3), uma limitação honesta, e a menção ao modo dummy | 1.1, 1.6, 5.3 |

---

## Parte E — Perguntas que o avaliador pode fazer, e a resposta curta

| Pergunta provável | Resposta |
|---|---|
| "Por que não usou `initialize_agent`, `RouterChain`, `AgentExecutor`?" | Decisão da disciplina de usar as APIs modernas. O README e cada notebook trazem a tabela de equivalência. |
| "As melhorias fizeram diferença?" | Na média do dataset, pouca: 0,933 contra 0,978, dentro do ruído. O valor aparece isolado — recuperação de 8/10 para 10/10 e verificador com 36 de 36 — e custa cerca de 3 s a mais por turno. |
| "A verificação pega tudo?" | Não. Ela confere a resposta contra a evidência, não a qualidade da evidência: um SQL errado passa. E afirmações fora da evidência saem só rotuladas como neutras. |
| "Qual foi o defeito mais sério que você achou?" | A ferramenta de redação inventou "não aceitamos animais", contrariando a regra recém-consultada. Passei a entregar os fatos à ferramenta e a verificar rascunhos contra as consultas anteriores da conversa. |
| "Como eu rodo sem chave?" | `uv sync` e `uv run streamlit run app.py`: sem a chave, entra em modo dummy. `bash scripts/verificar_entrega.sh` roda tudo em um clone limpo. |
| "Usou IA?" | Sim, o Claude Code, declarado na seção 6 do relatório: ele escreveu código, testes, notebooks e o rascunho do relatório; as decisões de projeto e a revisão foram minhas. |

---

## Lista final de conferência

- [ ] Li o relatório inteiro e sei explicar cada decisão com as minhas palavras
- [ ] Abri os cinco notebooks e encontrei as seções citadas neste guia
- [ ] Gravei o vídeo com webcam, cobrindo as três perguntas da Parte B
- [ ] O link do vídeo abre em janela anônima
- [ ] Refiz o zip depois da última alteração (`bash scripts/empacotar.sh`)
- [ ] Enviei no Moodle: zip, PDF, link do vídeo e os links do LangSmith
- [ ] Troquei as duas chaves de API depois do envio
