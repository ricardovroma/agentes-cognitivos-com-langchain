# Evidência: registros no LangSmith

Dados lidos da API do LangSmith depois da rodada final (não são cópia do arquivo local).

- Dataset do agente: `agente-hospedagem-254873e7` — https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/datasets/b30727f9-a2a4-447e-ab49-5c28e3e33c0b
- Dataset do verificador: `agente-hospedagem-verificador-eacb7055`

## Experimentos

| Experimento | Execuções | Métricas (média registrada no LangSmith) | Latência mediana | Tokens | Link |
|---|---|---|---|---|---|
| `base-71a6510b` (base) | 45 | qualidade_resposta: 0.933; trajetoria_cobertura: 1.000; trajetoria_correta: 1.000; verificacao_aprovada: 1.000 | 2.8s | 266473 | https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/projects/p/b5aec4ab-50ac-4306-8c80-c61bad5201cc |
| `final-5e600756` (final) | 46 | qualidade_resposta: 0.978; trajetoria_cobertura: 1.000; trajetoria_correta: 1.000; verificacao_aprovada: 1.000 | 5.9s | 342276 | https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/projects/p/48172881-ac48-4c35-a413-d99cb58a4d01 |
| `verificador-db727cb9` (verificador) | 36 | veredito_correto: 1.000 | 2.3s | 36644 | https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/projects/p/e667843e-d8a5-447a-8233-9cc66df262be |

## Um rastro completo, como gravado no LangSmith

Experimento `final-5e600756` · pergunta: “Vai chover no dia do check-in da Marina Costa?”

- Rastro: https://smith.langchain.com/o/3c5d23d1-3da4-4618-bdf9-770d72ed689e/projects/p/48172881-ac48-4c35-a413-d99cb58a4d01/r/01a1c705-f130-7359-bec6-ae94471b6b88?trace_id=01a1c705-f130-7359-bec6-ae94471b6b88&start_time=2026-11-10T19:53:37.840643
- Duração total: 7.8s · tokens: 11247
- Saída registrada: `{"aprovado": true, "ferramentas": ["consultar_reservas_sql", "previsao_do_tempo"], "refeita": false, "resposta": "No dia do check-in da Marina Costa, 14/11/2026, a previsão indica uma máxima de 25,9 °C e uma mínima de 19,3 °C, com 39% de probabilidade de chuva e previsão de 7,1 mm de chuva."}`

Trajetória (execuções do tipo *tool* e *llm*, em ordem de início):

| # | Tipo | Nome | Duração | Entrada (resumo) |
|---|---|---|---|---|
| 1 | llm | ChatOpenAI | 0.85s |  |
| 2 | tool | consultar_reservas_sql | 1.37s | {"pergunta": "Qual a data do check-in da Marina Costa?"} |
| 3 | llm | ChatOpenAI | 1.36s |  |
| 4 | llm | ChatOpenAI | 1.13s |  |
| 5 | tool | previsao_do_tempo | 0.53s | {"data": "2026-11-14"} |
| 6 | llm | ChatOpenAI | 1.19s |  |
| 7 | llm | ChatOpenAI | 2.69s |  |

Notas dos avaliadores registradas nesse rastro:

- `qualidade_resposta`: 1.0 — A resposta identifica corretamente a data do check-in da Marina Costa e fornece a previsão de chuva, incluindo a probabilidade e o volume esperado, atendendo assim ao critério estabelecido.
- `trajetoria_cobertura`: 1.0
- `trajetoria_correta`: 1.0
- `verificacao_aprovada`: 1.0
