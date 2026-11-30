"""Lê do LangSmith o que ficou registrado dos experimentos e grava relatorio/evidencias/langsmith.md.

Uso (precisa de LANGSMITH_API_KEY): uv run python scripts/evidencia_langsmith.py
"""

import json

from hospedagem_agente import config  # carrega o .env
from langsmith import Client

EVID = config.RAIZ / "relatorio" / "evidencias"
PERGUNTA_DO_RASTRO = "Vai chover no dia do check-in da Marina Costa?"


def main() -> None:
    client = Client()
    dados = json.loads((EVID / "avaliacao.json").read_text(encoding="utf-8"))
    blocos = {**dados["experimentos"], "verificador": dados["verificador"]}
    linhas = ["# Evidência: registros no LangSmith\n",
              "Dados lidos da API do LangSmith depois da rodada final (não são cópia do arquivo local).\n",
              f"- Dataset do agente: `{dados['dataset']}` — {dados.get('url_dataset')}",
              f"- Dataset do verificador: `{dados['verificador']['dataset']}`\n",
              "## Experimentos\n",
              "| Experimento | Execuções | Métricas (média registrada no LangSmith) | Latência mediana | Tokens | Link |",
              "|---|---|---|---|---|---|"]
    for nome, bloco in blocos.items():
        p = client.read_project(project_name=bloco["nome"], include_stats=True)
        metricas = "; ".join(f"{k}: {v.get('avg'):.3f}" for k, v in sorted((p.feedback_stats or {}).items())
                             if isinstance(v, dict) and v.get("avg") is not None)
        latencia = f"{p.latency_p50.total_seconds():.1f}s" if p.latency_p50 else "—"
        linhas.append(f"| `{bloco['nome']}` ({nome}) | {p.run_count} | {metricas} | {latencia} | {p.total_tokens} | {p.url} |")

    final = dados["experimentos"]["final"]["nome"]
    raiz = next(r for r in client.list_runs(project_name=final, is_root=True)
                if (r.inputs or {}).get("inputs", r.inputs or {}).get("pergunta") == PERGUNTA_DO_RASTRO)
    filhos = sorted(client.list_runs(project_name=final, trace_id=raiz.trace_id), key=lambda r: r.start_time)
    linhas += ["\n## Um rastro completo, como gravado no LangSmith\n",
               f"Experimento `{final}` · pergunta: “{PERGUNTA_DO_RASTRO}”\n",
               f"- Rastro: {raiz.url}",
               f"- Duração total: {(raiz.end_time - raiz.start_time).total_seconds():.1f}s · tokens: {raiz.total_tokens}",
               f"- Saída registrada: `{json.dumps(raiz.outputs, ensure_ascii=False)[:420]}`\n",
               "Trajetória (execuções do tipo *tool* e *llm*, em ordem de início):\n",
               "| # | Tipo | Nome | Duração | Entrada (resumo) |", "|---|---|---|---|---|"]
    n = 0
    for r in filhos:
        if r.run_type not in ("tool", "llm"):
            continue
        n += 1
        duracao = f"{(r.end_time - r.start_time).total_seconds():.2f}s" if r.end_time else "—"
        entrada = json.dumps(r.inputs, ensure_ascii=False)[:110].replace("|", "/") if r.run_type == "tool" else ""
        linhas.append(f"| {n} | {r.run_type} | {r.name} | {duracao} | {entrada} |")
    feedbacks = list(client.list_feedback(run_ids=[raiz.id]))
    linhas += ["\nNotas dos avaliadores registradas nesse rastro:\n"]
    linhas += [f"- `{f.key}`: {f.score}" + (f" — {f.comment}" if f.comment else "") for f in sorted(feedbacks, key=lambda f: f.key)]
    destino = EVID / "langsmith.md"
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(destino.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
