# Projeto — Agente de gestão do anúncio Airbnb

Agente (LangChain/LangGraph + OpenAI) para consultar calendário, acompanhar reservas
e conversar com hóspedes de 1 anúncio no Airbnb.

## Arquitetura (proposta)

```
Airbnb ──► Channel manager (API oficial do parceiro) ──► Provider (adaptador) ──► Tools ──► Agente (OpenAI)
                                                                   ▲
                                                     MockProvider / ICalProvider (dev)
```

- O Airbnb **não tem API pública**; o acesso é via channel manager homologado.
- O agente fala apenas com a interface `Provider`, para trocar de fornecedor sem mexer no agente.
- Envio de mensagens a hóspedes começa com **aprovação humana**.

Decisões registradas em [`docs/`](docs/).

## Estrutura

```
projeto/
├── settings.toml          # config não secreta (Dynaconf)
├── .secrets.toml.example  # modelo dos segredos (.secrets.toml fica fora do git)
├── src/hospedagem/config.py  # objeto `settings` (Dynaconf)
├── src/hospedagem/providers/
│   ├── models.py          # domínio: Property, Reservation, CalendarDay, Conversation, Message
│   ├── base.py            # contrato BookingProvider + ProviderError
│   └── hostex/
│       ├── client.py      # HTTP da Hostex Open API v3 (header Hostex-Access-Token)
│       └── provider.py    # HostexProvider: converte o formato Hostex para o domínio
└── tests/
    ├── unit/              # HTTP simulado com respx (offline)
    ├── integration/       # API real do Hostex, somente leitura
    └── fixtures/hostex/   # respostas de exemplo da API
```

## Como rodar

```bash
cd projeto
uv sync
uv run pytest                  # testes unitários (offline)
cp .secrets.toml.example .secrets.toml   # preencha hostex.access_token
uv run pytest -m integration -s  # smoke test na API real (só leitura)
```

## Configuração (Dynaconf)

Precedência: `settings.toml` → `.secrets.toml` → variáveis de ambiente `HOSPEDAGEM_*`.

```bash
export HOSPEDAGEM_HOSTEX__ACCESS_TOKEN="..."   # alternativa ao .secrets.toml
export HOSPEDAGEM_ENV=production               # troca o ambiente ativo
```
