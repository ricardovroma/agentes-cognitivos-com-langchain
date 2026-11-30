# Agente de Hospedagem — desenho do projeto final

**Disciplina:** Agentes Cognitivos com LangChain (Infnet, 26E4_2)
**Entrega:** sexta, 13/nov/2026, 23:59 (2 tentativas)
**Data deste documento:** 10/nov/2026

Legenda: **[R]** = decidido pelo Ricardo na conversa. **[C]** = escolha minha (Claude),
ainda não confirmada por ele; pode ser trocada sem refazer o desenho.

## 1. Intenção

Construir e entregar o projeto final da disciplina: um agente único que ajuda um
anfitrião a gerir um imóvel de temporada. O anfitrião cadastra reservas, hóspedes e
bloqueios em formulários e conversa com o agente, que consulta esses dados, a base de
regras da casa, a previsão do tempo e os feriados, lembra do que foi combinado e
confere as próprias respostas antes de devolvê-las.

O porquê: a nota depende de 28 itens binários de rubrica e da qualidade das
justificativas escritas. O mesmo agente será o ponto de partida da próxima disciplina,
então ferramentas, memória e decisões precisam ficar bem documentadas.

## 2. Objetivos, não-objetivos e anti-objetivos

**Objetivos**
- Cobrir os 28 itens da rubrica, cada um localizável em um notebook e no relatório.
- Entregar os 4 itens: código/notebooks, relatório PDF, avaliação no LangSmith, vídeo.
- Rodar do zero em uma máquina limpa, com e sem chaves de API.

**Não-objetivos**
- Integração com Airbnb, Booking ou Hostex. **[R]** O código em `projeto/` fica
  intacto e fora da entrega; aparece no relatório só como evolução futura.
- Enviar mensagens reais a hóspedes; o agente apenas redige rascunhos.
- Vários imóveis, login de usuários, publicação em servidor.

**Anti-objetivos** (falha mesmo se funcionar)
- Notebook que só roda com chave paga, sem alternativa dummy.
- Evidência inventada no relatório: toda saída, métrica e captura vem de execução real.
- Item de rubrica atendido no código mas impossível de achar pelo avaliador.
- Cinco exercícios soltos em vez de um agente que evolui de fase em fase.

## 3. Restrições

- Prazo de 4 dias; o vídeo e a revisão do relatório dependem do Ricardo.
- **[R]** Agente construído com o `create_agent` moderno (LangChain 1.x), como nas aulas.
- **[R]** Dados em SQLite, alimentados por formulários no Streamlit; chat na mesma aplicação.
- **[R]** APIs externas reais e sem chave: Open-Meteo (clima) e BrasilAPI (feriados).
- **[R]** Base de conhecimento com documentos fictícios de um imóvel de exemplo.
- **[R]** Tudo em `trabalho_pos_graduacao/projeto_trabalho/`, autocontido.
- Chaves da OpenAI e do LangSmith já testadas, guardadas em `projeto/.secrets.toml`.
  Devem ser copiadas para o `.env` do projeto novo, nunca para arquivos entregues.
- O uso de IA precisa ser citado no relatório.

## 4. O que o agente faz

Perguntas típicas do anfitrião no chat:
- "Quem chega essa semana?" / "Quanto faturei em outubro?" → consulta ao banco.
- "Tenho vaga no feriado de 15 de novembro?" → feriados + banco.
- "Vai chover no check-in da Marina?" → banco (data) + clima.
- "Pode fazer festa? Qual o horário de silêncio?" → base de regras (RAG).
- "Escreva a mensagem de boas-vindas para o João" → banco + regras + memória de tom.
- "Lembre que o João sempre pede check-in antecipado" → memória de longo prazo.

O agente só lê o banco de reservas. Quem escreve nele são os formulários. **[C]**

## 5. Estrutura da entrega **[R]**

```
projeto_trabalho/
├── README.md               # como rodar, com e sem chaves
├── pyproject.toml, uv.lock # dependências fixadas (uv)
├── .env.example            # modelo das variáveis; .env fica fora da entrega
├── app.py                  # Streamlit: formulários + chat
├── src/hospedagem_agente/  # pacote compartilhado por notebooks e app
│   ├── config.py           # leitura do .env, modo dummy, nomes de modelo
│   ├── db.py               # esquema SQLite, dados de exemplo, consultas dos formulários
│   ├── prompts.py          # templates e prompt de sistema PTCF
│   ├── chains.py           # chain MVP, sequencial/paralela, roteador, intenção/entidades
│   ├── tools/              # uma ferramenta por arquivo ou grupo (ver seção 7)
│   ├── rag.py              # carga do índice FAISS existente e transformação de consulta
│   ├── memory.py           # curto prazo (janela + resumo) e longo prazo (vetorial)
│   ├── verificacao.py      # NLI + coerência lógica
│   ├── agent.py            # montagem do agente único e função responder()
│   └── dummy.py            # modelo, embeddings e respostas de API falsos
├── data/
│   ├── docs/               # documentos fictícios do imóvel (markdown)
│   ├── faiss_index/        # índice já construído, entregue pronto
│   └── fixtures/           # respostas gravadas das APIs para o modo dummy
├── scripts/
│   ├── build_index.py      # gera data/faiss_index (rodado uma vez, antes da fase 4)
│   └── seed_db.py          # cria o banco com dados de exemplo
├── notebooks/              # 01 a 05, um por fase, entregues com as saídas salvas
├── avaliacao/              # dataset de casos de teste e script da avaliação LangSmith
├── tests/                  # testes das partes determinísticas
└── relatorio/              # fonte do relatório, capturas e o PDF final
```

Os arquivos de estado gerados em uso (banco, memória, histórico) ficam em `data/`
e são recriáveis pelos scripts.

## 6. Dados

**Banco SQLite** **[C]** — quatro tabelas:
- `imovel`: nome, cidade, latitude, longitude, capacidade, diária base, horários de
  check-in/check-out. Um registro só.
- `hospedes`: nome, telefone, e-mail, país, observações.
- `reservas`: hóspede, check-in, check-out, nº de pessoas, valor total, canal
  (airbnb, booking, direto), status (confirmada, cancelada, concluída), observações.
- `bloqueios`: data inicial, data final, motivo (manutenção, uso próprio).

O calendário é derivado de reservas e bloqueios, não é tabela própria.
`seed_db.py` cria cerca de 15 hóspedes e 30 reservas cobrindo passado, presente e
futuro em relação a novembro de 2026, incluindo um cancelamento e um bloqueio.

**Documentos fictícios** — imóvel de exemplo em cidade litorânea brasileira **[C]**:
regras da casa, guia do hóspede (wi-fi, eletrodomésticos, lixo, estacionamento),
política de cancelamento e reembolso, perguntas frequentes, guia do bairro.
Alguns trechos usam vocabulário propositalmente diferente do que um hóspede usaria
(ex.: o texto diz "animais de estimação" e "período de repouso"; a pergunta dirá
"pet" e "barulho até que horas"), para produzir a falha real de recuperação da fase 4.

## 7. Ferramentas do agente

| Ferramenta | Tipo (fase 4) | O que faz |
|---|---|---|
| `calcular_estadia` | Hardcoded | Noites e valor total a partir de datas e diária; regra fixa de desconto semanal |
| `verificar_disponibilidade` | Hardcoded | Datas livres/ocupadas num intervalo, com SQL fixo |
| `consultar_reservas_sql` | Text-to-query | Pergunta em português → SQL → execução → resultado |
| `buscar_regras_da_casa` | RAG (FAISS existente) | Trechos relevantes dos documentos, com a fonte |
| `previsao_do_tempo` | API web externa (Open-Meteo) | Previsão para uma data na localização do imóvel |
| `feriados_nacionais` | API web externa (BrasilAPI) | Feriados de um ano; destaca os próximos |
| `redigir_mensagem_hospede` | Semântica | Rascunho de mensagem no tom preferido do anfitrião |
| `salvar_lembranca` / `buscar_lembrancas` | Memória de longo prazo | Grava e recupera fatos e episódios |

Cada ferramenta tem nome, descrição e esquema de argumentos (Pydantic) explícitos.

**Segurança do text-to-query** **[C]**: conexão SQLite aberta em modo somente leitura,
aceita apenas uma instrução `SELECT`, aplica `LIMIT`, e devolve o SQL executado junto
com o resultado para que apareça na trajetória e sirva de evidência na verificação.

**APIs externas**: chamadas com `httpx`, tempo limite e mensagem de erro legível para o
agente. Open-Meteo só prevê cerca de 16 dias à frente; fora disso a ferramenta diz que
não há previsão, em vez de inventar.

## 8. Memória **[R]**

- **Curto prazo:** histórico da sessão mantido pelo checkpointer do agente, com janela
  deslizante (`trim_messages`) e resumo das mensagens antigas quando a conversa cresce.
- **Longo prazo**, pela taxonomia CoALA:
  - *Semântica*: fatos sobre o anfitrião e os hóspedes.
  - *Episódica*: resumos de conversas passadas.
  - *Procedural*: regras de comportamento no prompt de sistema.
- Lembranças ficam num índice vetorial próprio, persistido em disco, separado do
  índice de documentos. O agente grava e busca por ferramentas.
- **[C]** O histórico da sessão é persistido em SQLite (checkpointer em disco), para
  sobreviver a reinícios do Streamlit.
- Mem0 e Letta entram apenas na comparação escrita (fase 3), junto com LangMem.

## 9. Verificação de respostas **[C]**

Função `verificar()` aplicada à resposta final de cada turno, dentro de `responder()`:
1. Reúne a evidência do turno: saídas das ferramentas chamadas.
2. Um modelo, com saída estruturada, quebra a resposta em afirmações e classifica cada
   uma como **sustentada**, **contradita** ou **neutra** em relação à evidência (NLI),
   e avalia a coerência lógica (a conclusão segue das premissas? há contradição interna?).
3. Se houver afirmação contradita ou incoerência, o agente refaz a resposta uma vez,
   recebendo o parecer. Se ainda falhar, a resposta sai com um aviso visível.
4. O parecer acompanha a resposta: aparece num painel recolhível no Streamlit e vai
   como metadado para o LangSmith.

Turnos sem chamada de ferramenta (saudação, conversa) pulam o NLI.
Usar o próprio LLM como modelo de NLI segue o que a Aula 7 fez; um modelo NLI dedicado
(ex.: um cross-encoder multilíngue) fica registrado no relatório como melhoria possível.

## 10. Os cinco notebooks

Cada notebook abre com a lista dos itens de rubrica que cobre, importa do pacote
compartilhado e traz as justificativas escritas em células de texto.

1. **`01_chain_mvp`** — anatomia do agente (LLM, system message, memória, ferramentas,
   base de conhecimento); classificação híbrido (reativo nas consultas simples,
   deliberativo nas tarefas compostas) e nível de maturidade hoje e ao fim; esboço de
   planejamento hierárquico e de memória. `PromptTemplate` e `ChatPromptTemplate`;
   saída JSON com parser Pydantic (a chain MVP classifica e estrutura um pedido do
   anfitrião: intenção, datas, hóspede, urgência); `invoke`, `batch`, `stream`;
   a mesma chain com `@chain` e com LCEL; justificativa da escolha (LCEL **[C]**:
   streaming, batch e rastreamento vêm prontos; `@chain` fica para pontos com lógica
   condicional).
2. **`02_agente_react`** — comparação de orquestradores (LangChain/LangGraph, CrewAI,
   AutoGen) por autonomia, abstração e modularidade; agente ReAct com ferramentas e
   memória básica; chain sequencial e paralela; roteamento dinâmico; APIs externas por
   function calling; prompt PTCF com few-shot e chain-of-thought; parser com tratamento
   de erro e nova tentativa; memória configurada; FAISS como ferramenta; callbacks de log.
3. **`03_memoria_chatbot`** — curto x longo prazo com CoALA; janela + resumo + busca
   vetorial; comparação LangMem x Mem0 x Letta; chatbot com memória de sessão;
   reconhecimento de intenção e extração de entidades; conversa real de vários turnos
   com decomposição de pedido composto.
4. **`04_ferramentas_rag`** — tabela das ferramentas por tipo; integração das APIs por
   tipo de uso; text-to-query; agente de recuperação sobre o índice FAISS já existente
   (carregado do disco, sem reindexar); casos difíceis; diagnóstico de uma falha real
   olhando os documentos retornados; correção com transformação de consulta (múltiplas
   consultas **[C]**, comparada com a busca original) e justificativa.
5. **`05_agente_integrador`** — verificação em ação (resposta boa e resposta forjada);
   agente único com todas as ferramentas; histórico de conversa; avaliação no LangSmith.

## 11. Rubrica x APIs modernas

**[R]** O agente usa `create_agent`. A rubrica cita nomes de APIs antigas. Cada
notebook e o relatório trazem esta tabela, para o avaliador achar o item:

| Rubrica cita | O projeto usa | Observação |
|---|---|---|
| `initialize_agent` + `ZERO_SHOT_REACT_DESCRIPTION` | `create_agent` | Mesmo ciclo raciocinar-agir, como na Aula 3 |
| `RouterChain` | Classificador + `RunnableLambda` (ou `RunnableBranch`) | Como na Aula 3 |
| `ConversationBufferMemory` | Histórico de mensagens da sessão / checkpointer | Como nas Aulas 4 e 5 |
| `create_openai_tools_agent` + `AgentExecutor` | `create_agent` | O executor é o próprio grafo |
| `RunnableWithMessageHistory` | Demonstrado no notebook 5 **e** checkpointer | Ainda existe; a Aula 8 mostra os dois |

**[R]** Nenhuma API antiga entra no projeto, nem como demonstração: o professor
decidiu pessoalmente que a turma usa as versões modernas. O pacote `langchain-classic`
não é dependência. A tabela acima basta para ligar cada item da rubrica ao código.

## 12. Agente integrador e avaliação

- `agent.py` monta um único `create_agent` com todas as ferramentas, o prompt PTCF, o
  checkpointer e os callbacks. `responder(pergunta, sessao)` chama o agente, aplica a
  verificação e devolve resposta, trajetória de ferramentas e parecer. Streamlit,
  notebook 5 e avaliação usam essa mesma função.
- **Avaliação no LangSmith** **[C]**: dataset com cerca de 15 casos, cada um com
  pergunta, resposta de referência e ferramentas esperadas, cobrindo SQL, RAG, clima,
  feriados, combinações de duas ferramentas, conversa sem ferramenta, pergunta fora do
  escopo e casos que testam a verificação. Avaliadores:
  - trajetória: as ferramentas chamadas batem com as esperadas?
  - qualidade: um modelo juiz compara a resposta com a referência;
  - verificação: o parecer saiu sem contradição?
- Para a análise comparativa pedida no relatório, rodar dois experimentos sobre o
  mesmo dataset: agente sem e com as melhorias (transformação de consulta e
  verificação). As conclusões do relatório saem dessas métricas.
- Os casos do dataset usam datas fixas dos dados de exemplo; os de clima avaliam só a
  trajetória e o formato, porque a previsão muda a cada dia.

## 13. Streamlit **[R]**

- **Chat:** conversa com o agente; mostra as ferramentas chamadas a cada turno e o
  parecer da verificação; botão de nova conversa.
- **Reservas:** tabela, formulário para criar/editar/cancelar, com checagem de
  conflito de datas.
- **Hóspedes:** tabela e formulário.
- **Bloqueios:** tabela e formulário.
- **Lembranças** **[C]**: lista do que o agente guardou, com opção de apagar; ajuda a
  mostrar a memória de longo prazo no vídeo.

## 14. Modo dummy

O enunciado exige alternativa funcional sem credenciais. **[C]**
- Variável `HOSPEDAGEM_DUMMY=1` (ou ausência de `OPENAI_API_KEY`) ativa o modo.
- Nele: modelo de chat falso com respostas e chamadas de ferramenta roteirizadas,
  embeddings determinísticos locais, e respostas gravadas das duas APIs.
- Banco, ferramentas hardcoded, SQL e carga do FAISS rodam de verdade.
- Os notebooks são entregues com as saídas da execução real já salvas; o modo dummy
  garante que todas as células rodam sem erro, não que as respostas sejam inteligentes.
- A avaliação no LangSmith é pulada no modo dummy, com aviso.

## 15. Tecnologia **[C]**

Python 3.12 com `uv`; `langchain` 1.x, `langchain-openai`, `langchain-community`,
`langgraph` e seu checkpointer SQLite, `faiss-cpu`, `langsmith`, `streamlit`, `httpx`,
`pydantic`, `python-dotenv`, `pytest`. Modelo `gpt-4o-mini` e embeddings
`text-embedding-3-small`, com versões fixadas no `uv.lock`.

## 16. Relatório, capturas e vídeo **[R]**

- **Relatório:** escrito por mim em português, revisado pelo Ricardo. Seções: problema
  e domínio; decisões técnicas fase a fase; resultados da avaliação e análise
  comparativa; limitações e melhorias; evidências de execução; declaração de uso de IA
  (Claude Code, Anthropic). Arquivo final: `ricardo_roma_ai-agents_langchain-agents.pdf`.
- **Capturas:** Streamlit por automação; painel do LangSmith pelo Ricardo ou pelo
  navegador dele, com autorização.
- **Vídeo:** gravado pelo Ricardo com webcam. Recebe um roteiro de perguntas cobrindo
  decisão de ferramenta, chamada real das duas APIs e memória entre turnos.

## 17. Ordem de trabalho sugerida

1. Base: projeto, banco com dados de exemplo, documentos, índice FAISS, configuração.
2. Fases 1 e 2: chains, ferramentas, agente ReAct, notebooks 01 e 02.
3. Fases 3 e 4: memória, text-to-query, RAG com diagnóstico, notebooks 03 e 04.
4. Fase 5: verificação, agente integrador, Streamlit, avaliação LangSmith, notebook 05.
5. Modo dummy validado em ambiente limpo; relatório; roteiro do vídeo.
6. Ricardo: revisão do relatório, capturas do LangSmith, gravação e envio.

## 18. Deixado para quem constrói

- Texto exato dos prompts, dos documentos fictícios e dos dados de exemplo.
- Limites numéricos (tamanho da janela, quando resumir, quantos trechos recuperar).
- Forma de encaixar a verificação (função em volta do agente ou middleware).
- Ferramenta para gerar o PDF do relatório.
- Quais testes automatizados escrever além das partes determinísticas.
