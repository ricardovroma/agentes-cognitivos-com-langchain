"""Gera relatorio/evidencias/verificacao.md com execuções reais do verificador."""

import os

os.environ.setdefault("HOSPEDAGEM_HOJE", "2026-11-10")

from hospedagem_agente import config, verificacao
from hospedagem_agente.tools import calcular_estadia
from hospedagem_agente.tools.sql import consultar_reservas_sql

EVIDENCIAS = [
    consultar_reservas_sql.invoke({"pergunta": "Quando a Marina Costa chega, quando sai e quanto pagou?"}),
    calcular_estadia.invoke({"checkin": "2026-11-14", "checkout": "2026-11-17"}),
]
CASOS = {
    "Resposta correta": "A Marina Costa chega em 14/11/2026 e sai em 17/11/2026. São 3 noites, no total de R$ 1.350,00.",
    "Resposta forjada (data errada e conclusão que não segue)":
        "A Marina chega dia 20/11 e, como são 3 noites, ela ganha o desconto semanal de 10%.",
    "Resposta com afirmação fora da evidência":
        "A Marina Costa chega em 14/11/2026. Ela é médica e mora em Campinas.",
}


def main() -> None:
    linhas = ["# Evidência: verificação de respostas (NLI + coerência)\n",
              f"Modelo verificador: `{config.MODELO_CHAT}` · execução real\n", "## Evidência usada nos três casos\n"]
    linhas += [f"```\n{e}\n```" for e in EVIDENCIAS]
    for titulo, resposta in CASOS.items():
        p = verificacao.verificar(resposta, EVIDENCIAS)
        linhas += [f"\n## {titulo}\n", f"> {resposta}\n", f"**Aprovada:** {'sim' if p.aprovado else 'NÃO'} · "
                   f"**coerente:** {'sim' if p.coerente else 'NÃO'}\n", "| Afirmação | Rótulo | Evidência |", "|---|---|---|"]
        linhas += [f"| {a.texto} | {a.rotulo} | {(a.evidencia or '—').replace('|', '/')[:120]} |" for a in p.afirmacoes]
        linhas += [f"\n- Problema lógico: {x}" for x in p.problemas_logicos]
    destino = config.RAIZ / "relatorio" / "evidencias" / "verificacao.md"
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(destino.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
