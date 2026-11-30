"""Roda a avaliação do agente no LangSmith: dois experimentos sobre o mesmo dataset.

- base : agente sem as melhorias — busca direta nos documentos e sem verificação de respostas.
- final: agente integrador completo — múltiplas consultas no RAG e verificação (NLI + coerência).

Uso: uv run python -m avaliacao.rodar
Grava relatorio/evidencias/avaliacao.json com as métricas e os links dos experimentos.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src")]

from avaliacao import casos, casos_verificador  # noqa: E402

# Estado isolado e data fixa: a avaliação não toca nos dados da aplicação e é repetível.
os.environ["HOSPEDAGEM_HOJE"] = casos.HOJE_DA_AVALIACAO
os.environ["HOSPEDAGEM_CAMINHO_DB"] = str(RAIZ / "data" / "avaliacao.sqlite")
os.environ["HOSPEDAGEM_CAMINHO_INDICE_MEMORIA"] = str(RAIZ / "data" / "memoria_avaliacao")

from langchain_core.tools import tool  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

from avaliacao.avaliadores import AVALIADORES, veredito_correto  # noqa: E402
from hospedagem_agente import agent, config, exemplo, rag, verificacao  # noqa: E402
from hospedagem_agente.tools import buscar_regras_da_casa as ferramenta_final  # noqa: E402

DESTINO = RAIZ / "relatorio" / "evidencias" / "avaliacao.json"
METRICAS = ["trajetoria_correta", "trajetoria_cobertura", "qualidade_resposta", "verificacao_aprovada"]


@tool("buscar_regras_da_casa", description=ferramenta_final.description)
def buscar_regras_direta(pergunta: str) -> str:
    return rag.formatar_fontes(rag.buscar(pergunta))


_agentes: dict[str, object] = {}


def _agente(variante: str):
    if variante not in _agentes:
        ferramentas = None
        if variante == "base":
            ferramentas = [buscar_regras_direta if t.name == "buscar_regras_da_casa" else t
                           for t in agent.TODAS_AS_FERRAMENTAS]
        _agentes[variante] = agent.criar_agente(ferramentas=ferramentas, checkpointer=InMemorySaver())
    return _agentes[variante]


def _executar(variante: str, inputs: dict) -> dict:
    r = agent.responder(inputs["pergunta"], f"aval-{variante}-{uuid.uuid4().hex[:8]}",
                        agente=_agente(variante), verificar_resposta=(variante == "final"))
    return {"resposta": r.texto, "ferramentas": [c.nome for c in r.ferramentas],
            "aprovado": None if r.parecer is None else r.parecer.aprovado, "refeita": r.refeita}


def alvo_base(inputs: dict) -> dict:
    return _executar("base", inputs)


def alvo_final(inputs: dict) -> dict:
    return _executar("final", inputs)


REPETICOES = 3


def alvo_verificador(inputs: dict) -> dict:
    parecer = verificacao.verificar(inputs["resposta"], inputs["evidencias"])
    return {"aprovado": parecer.aprovado, "coerente": parecer.coerente, "resumo": parecer.resumo(),
            "rotulos": [a.rotulo for a in parecer.afirmacoes]}


def criar_dataset_verificador(client) -> str:
    nome = casos_verificador.nome_do_dataset()
    if client.has_dataset(dataset_name=nome):
        return nome
    ds = client.create_dataset(dataset_name=nome, description="Verificador de respostas do agente Maré: respostas "
                               "corretas e forjadas, com o veredito esperado")
    client.create_examples(
        dataset_id=ds.id,
        inputs=[{"resposta": c["resposta"], "evidencias": c["evidencias"]} for c in casos_verificador.CASOS_VERIFICADOR],
        outputs=[{"aprovado_esperado": c["aprovado_esperado"], "tipo": c["tipo"]} for c in casos_verificador.CASOS_VERIFICADOR],
    )
    return nome


def _resumir_verificador(resultados) -> dict:
    linhas = []
    for r in resultados:
        saida = r["run"].outputs or {}
        linhas.append({"tipo": r["example"].outputs["tipo"], "resposta": r["example"].inputs["resposta"],
                       "aprovado_esperado": r["example"].outputs["aprovado_esperado"], "aprovado": saida.get("aprovado"),
                       "resumo": saida.get("resumo"),
                       "acertou": next((e.score for e in r["evaluation_results"]["results"]), None)})
    linhas.sort(key=lambda l: (l["resposta"], str(l["aprovado"])))
    forjadas = [l for l in linhas if not l["aprovado_esperado"]]
    corretas = [l for l in linhas if l["aprovado_esperado"]]
    return {"execucoes": len(linhas), "acuracia": round(sum(l["acertou"] or 0 for l in linhas) / len(linhas), 3),
            "forjadas_barradas": f"{sum(1 for l in forjadas if l['aprovado'] is False)}/{len(forjadas)}",
            "corretas_aprovadas": f"{sum(1 for l in corretas if l['aprovado'] is True)}/{len(corretas)}",
            "casos": linhas}


def criar_dataset(client) -> str:
    nome = casos.nome_do_dataset()
    if client.has_dataset(dataset_name=nome):
        return nome
    ds = client.create_dataset(dataset_name=nome,
                               description="Agente Maré (Casa Maré Alta): qualidade da resposta e trajetória de ferramentas")
    client.create_examples(
        dataset_id=ds.id,
        inputs=[{"pergunta": c["pergunta"]} for c in casos.CASOS],
        outputs=[{"referencia": c["referencia"], "ferramentas_esperadas": c["ferramentas_esperadas"],
                  "alternativas": c.get("alternativas", []), "categoria": c["categoria"]} for c in casos.CASOS],
    )
    return nome


def _resumir(resultados) -> dict:
    linhas = []
    for r in resultados:
        notas = {e.key: e.score for e in r["evaluation_results"]["results"]}
        comentarios = {e.key: e.comment for e in r["evaluation_results"]["results"] if e.comment}
        saida = r["run"].outputs or {}
        linhas.append({"pergunta": r["example"].inputs["pergunta"], "categoria": r["example"].outputs["categoria"],
                       "ferramentas_esperadas": r["example"].outputs["ferramentas_esperadas"],
                       "ferramentas_chamadas": saida.get("ferramentas"), "resposta": saida.get("resposta"),
                       "refeita": saida.get("refeita"), "erro": r["run"].error,
                       "notas": notas, "justificativa_do_juiz": comentarios.get("qualidade_resposta")})
    ordem = {c["pergunta"]: i for i, c in enumerate(casos.CASOS)}
    linhas.sort(key=lambda l: ordem.get(l["pergunta"], 99))

    def medias(itens: list[dict]) -> dict:
        return {m: round(sum(i["notas"].get(m) or 0 for i in itens) / len(itens), 3) for m in METRICAS}

    por_categoria = defaultdict(list)
    for l in linhas:
        por_categoria[l["categoria"]].append(l)
    return {"execucoes": len(linhas), "medias": medias(linhas),
            "por_categoria": {k: medias(v) for k, v in por_categoria.items()},
            "casos": linhas, "refeitas": sum(1 for l in linhas if l["refeita"])}


def main() -> int:
    if config.modo_dummy():
        print("Modo dummy: a avaliação no LangSmith precisa das chaves reais (OPENAI_API_KEY e LANGSMITH_API_KEY). Pulando.")
        return 0
    from langsmith import Client, evaluate

    exemplo.popular()
    client = Client()
    dataset = criar_dataset(client)
    saida = {"dataset": dataset, "hoje": casos.HOJE_DA_AVALIACAO, "modelo": config.MODELO_CHAT, "experimentos": {}}
    for variante, alvo, descricao in [
        ("base", alvo_base, "Agente sem as melhorias: busca direta no RAG, sem verificação de respostas"),
        ("final", alvo_final, "Agente integrador: múltiplas consultas no RAG e verificação NLI + coerência"),
    ]:
        resultados = evaluate(alvo, data=dataset, evaluators=AVALIADORES, experiment_prefix=variante,
                              description=descricao, max_concurrency=3, num_repetitions=REPETICOES, client=client)
        resumo = _resumir(resultados)
        resumo["nome"] = resultados.experiment_name
        saida["experimentos"][variante] = resumo
        print(f"\n[{variante}] {resultados.experiment_name}: {resumo['medias']}")
    resultados = evaluate(alvo_verificador, data=criar_dataset_verificador(client), evaluators=[veredito_correto],
                          experiment_prefix="verificador", max_concurrency=3, num_repetitions=REPETICOES, client=client,
                          description="Verificador (NLI + coerência) contra respostas corretas e forjadas")
    saida["verificador"] = {"dataset": casos_verificador.nome_do_dataset(), "nome": resultados.experiment_name,
                            **_resumir_verificador(resultados)}
    print(f"\n[verificador] {resultados.experiment_name}: acurácia {saida['verificador']['acuracia']}, "
          f"forjadas barradas {saida['verificador']['forjadas_barradas']}, "
          f"corretas aprovadas {saida['verificador']['corretas_aprovadas']}")
    saida["repeticoes"] = REPETICOES
    for bloco in [*saida["experimentos"].values(), saida["verificador"]]:
        try:
            bloco["url"] = client.read_project(project_name=bloco["nome"]).url
        except Exception:  # o link é um extra
            bloco["url"] = None
    try:
        saida["url_dataset"] = client.read_dataset(dataset_name=dataset).url
    except Exception:  # o link é um extra
        saida["url_dataset"] = None
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nResultados gravados em {DESTINO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
