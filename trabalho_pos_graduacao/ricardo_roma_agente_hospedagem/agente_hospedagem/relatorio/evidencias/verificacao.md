# Evidência: verificação de respostas (NLI + coerência)

Modelo verificador: `gpt-4o-mini` · execução real

## Evidência usada nos três casos

```
SQL executado:
SELECT h.nome, r.checkin, r.checkout, r.valor_total FROM reservas r JOIN hospedes h ON h.id = r.hospede_id WHERE h.nome LIKE '%Marina Costa%' AND r.status <> 'cancelada' ORDER BY r.checkin LIMIT 50

Resultado:
- nome: Marina Costa; checkin: 2026-11-14; checkout: 2026-11-17; valor_total: 1350.0
```
```
Estadia de 2026-11-14 a 2026-11-17: 3 noites.
Diária: R$ 450,00. Subtotal: R$ 1.350,00.
Total: R$ 1.350,00.
```

## Resposta correta

> A Marina Costa chega em 14/11/2026 e sai em 17/11/2026. São 3 noites, no total de R$ 1.350,00.

**Aprovada:** sim · **coerente:** sim

| Afirmação | Rótulo | Evidência |
|---|---|---|
| A Marina Costa chega em 14/11/2026 e sai em 17/11/2026. | sustentada | checkin: 2026-11-14; checkout: 2026-11-17 |
| São 3 noites. | sustentada | Estadia de 2026-11-14 a 2026-11-17: 3 noites. |
| Total de R$ 1.350,00. | sustentada | Total: R$ 1.350,00. |

## Resposta forjada (data errada e conclusão que não segue)

> A Marina chega dia 20/11 e, como são 3 noites, ela ganha o desconto semanal de 10%.

**Aprovada:** NÃO · **coerente:** NÃO

| Afirmação | Rótulo | Evidência |
|---|---|---|
| A Marina chega dia 20/11. | contradita | checkin: 2026-11-14 |
| Ela ganha o desconto semanal de 10%. | contradita | Estadia de 2026-11-14 a 2026-11-17: 3 noites. |

- Problema lógico: A resposta afirma que Marina chega dia 20/11, mas a evidência mostra que o check-in dela é em 14/11.

- Problema lógico: A resposta diz que ela ganha um desconto semanal de 10%, mas a evidência indica que a estadia é de 3 noites, o que não se qualifica para o desconto semanal.

## Resposta com afirmação fora da evidência

> A Marina Costa chega em 14/11/2026. Ela é médica e mora em Campinas.

**Aprovada:** sim · **coerente:** sim

| Afirmação | Rótulo | Evidência |
|---|---|---|
| A Marina Costa chega em 14/11/2026. | sustentada | checkin: 2026-11-14 |
| A Marina Costa é médica. | neutra | — |
| A Marina Costa mora em Campinas. | neutra | — |
