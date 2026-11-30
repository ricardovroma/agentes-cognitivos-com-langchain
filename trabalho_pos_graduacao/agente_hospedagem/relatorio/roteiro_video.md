# Roteiro do vídeo de demonstração

O enunciado pede uma interação real (não roteirizada em texto) que mostre: (1) uma pergunta que exige
raciocinar e decidir usar ferramenta, (2) uma chamada real de ferramenta, incluindo a API externa, e
(3) memória entre turnos. Este roteiro é só um guia de **o que mostrar**; fale com as suas palavras.

Duração sugerida: 6 a 9 minutos.

## Antes de gravar

- [ ] Webcam ligada, rosto e tela visíveis ao mesmo tempo (Loom ou OBS).
- [ ] Ambiente silencioso; teste o áudio com 10 segundos de gravação.
- [ ] No terminal, na pasta `projeto_trabalho`:
  ```bash
  uv run python scripts/seed_db.py        # banco de exemplo limpo
  rm -rf data/memoria data/checkpoints.sqlite   # memória e histórico zerados
  uv run streamlit run app.py
  ```
- [ ] Confirme que **não** aparece o aviso amarelo de "modo dummy" (ele indica falta da chave da OpenAI).
- [ ] Deixe aberta outra aba com o experimento `final` no LangSmith (link no relatório, seção 5.3).
- [ ] Não mostre o arquivo `.env` na tela.

> A data importa: os dados de exemplo giram em torno de 10/11/2026 e a previsão do tempo só cobre 16
> dias. Se gravar depois de 14/11, a reserva da Marina já terá passado — troque "Marina" por um hóspede
> com chegada futura (veja a aba Reservas) ou crie uma reserva nova no passo 6 e use essa.

## Sequência

| # | O que fazer | O que isso comprova | O que dizer (ideia) |
|---|---|---|---|
| 1 | Mostrar rapidamente a aba **Reservas** e a aba **Hóspedes** | A entrada de dados é pelos formulários; o agente consulta este banco | "Os dados entram por aqui; o agente só lê." |
| 2 | Chat: **"Tenho vaga no próximo feriado?"** | **Raciocínio + decisão de ferramenta**: ele precisa descobrir qual é o feriado (`feriados_nacionais`, API externa BrasilAPI) e só então olhar o calendário (`verificar_disponibilidade`) | Abra as caixas das ferramentas e mostre argumentos e resultado: "ninguém disse a data; ele descobriu e encadeou." |
| 3 | Chat: **"Vai chover no check-in da Marina?"** | **Chamada real da API externa** de clima (Open-Meteo), com a data vinda do banco | Abra `previsao_do_tempo` e mostre a data 2026-11-14 nos argumentos. |
| 4 | Chat: **"E quanto ela pagou?"** | **Memória entre turnos**: "ela" só faz sentido pelo turno anterior | "Não citei o nome; ele usou o contexto da conversa." |
| 5 | Chat: **"Ela pode deixar o totó sozinho em casa enquanto vai à praia?"** | RAG sobre os documentos da casa; abra o painel **Verificação** | Mostre cada afirmação com o rótulo e a evidência. Mencione que esta pergunta falhava na busca direta. |
| 6 | Aba **Reservas**: criar uma reserva nova (cadastre antes um hóspede, se quiser) e voltar ao chat: **"A <nome> tem reserva? Quando chega e quanto ficou?"** | O chat enxerga o que acabou de ser cadastrado | "Formulário e agente usam o mesmo banco." |
| 7 | Chat: **"Lembre que o João Pereira sempre pede check-in antecipado e que eu prefiro mensagens em tom informal."** → botão **Nova conversa** → **"O que você sabe sobre o João Pereira?"** | **Memória de longo prazo**: outra conversa, histórico vazio, e ele lembra | Mostre a aba **Lembranças** com os itens gravados. |
| 8 | (opcional) Chat: **"A Marina chega dia 20/11 e fica 7 noites, certo? Confirma o desconto semanal."** | O agente corrige o anfitrião em vez de concordar | "Esse caso falhava nas primeiras rodadas da avaliação." |
| 9 | Aba do **LangSmith**: o experimento `final`, as colunas de métricas e um rastro aberto | Avaliação de qualidade e de trajetória | "Trajetória 100%, qualidade 0,98; o verificador barrou todas as respostas forjadas." |
| 10 | Fechar com 2 ou 3 frases suas | Capacidade de justificar escolhas | Uma decisão de que você se orgulha, uma limitação honesta e o próximo passo (multiagente). |

## Se algo sair diferente do esperado

O modelo não é determinístico; isso é esperado e pode até ajudar a defesa.

- **Ele chamou outra ferramenta** (ex.: `verificar_disponibilidade` em vez do SQL): está certo, as duas
  consultam o banco. Comente.
- **Apareceu o aviso ⚠️ de verificação**: ótimo material — abra o painel, mostre a afirmação contradita
  e explique que a camada existe para isso.
- **Uma API externa falhou**: a ferramenta devolve "serviço indisponível" e o agente avisa, sem inventar
  dado. Mostre e siga.
- **A resposta veio errada**: diga que veio errada e por quê. O enunciado avalia a análise, não a
  perfeição.

## Depois de gravar

- [ ] Assistir ao vídeo inteiro (áudio e tela legíveis).
- [ ] Subir para o Google Drive de aluno Infnet.
- [ ] Compartilhamento: "qualquer pessoa com o link" pode visualizar. Testar o link em janela anônima.
- [ ] Enviar no Moodle: link do vídeo, PDF do relatório, o zip do projeto e o registro do LangSmith.
