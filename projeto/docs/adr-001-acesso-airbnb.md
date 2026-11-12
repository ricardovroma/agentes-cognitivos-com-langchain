# ADR-001 — Como acessar os dados do Airbnb

**Status:** em decisão · **Data:** 2026-11-04

## Contexto
- Airbnb não oferece API pública; só parceiros de software homologados.
- 1 anúncio, sem channel manager hoje. Uso real.
- Necessidades: calendário, reservas, mensagens com hóspedes.
- Desejável: suporte a Booking.com (multicanal), com calendário sincronizado e caixa de entrada unificada.

## Opções
| Opção | Custo (1 imóvel) | Calendário | Reservas | Mensagens | Webhooks |
|---|---|---|---|---|---|
| Hostex (API v3) | ~US$ 4–5/mês | ✅ | ✅ | ✅ conversas (confirmar Airbnb/Booking) | ✅ |
| Beds24 (API v2) | ~€ 8–16/mês | ✅ | ✅ | ✅ (Booking documentado) | ✅ |
| Stays (BR) | sob cotação + API à parte | ✅ | ✅ | ❓ | ✅ |
| Hospitable (API v2) | ~US$ 29/mês (Host) — confirmar se API entra nesse plano | ✅ | ✅ | ✅ | ✅ |
| Smoobu (plano Professional) | ~€ 23–35/mês | ✅ | ✅ | ✅ | ✅ |
| iCal do Airbnb | grátis | leitura | só datas | ❌ | ❌ |
| Scraping / API interna (❌ viola ToS) | grátis | — | — | — | — |

## Decisão
Pendente. Recomendação: Hostex (mais barato, Airbnb + Booking.com + 40 canais,
caixa unificada e API aberta). Validar no teste grátis de 15 dias se mensagens de
Airbnb e Booking.com saem pela API. Plano B: Hospitable ou Beds24.

## Consequência para o código
O domínio é independente do canal: `Reservation.channel` ∈ {airbnb, booking, direct, ...}.
O agente nunca fala com Airbnb ou Booking diretamente, só com o `Provider`.
