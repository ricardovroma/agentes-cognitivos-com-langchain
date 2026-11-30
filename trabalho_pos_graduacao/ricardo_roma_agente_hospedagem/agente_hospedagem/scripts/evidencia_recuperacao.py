"""Gera relatorio/evidencias/falha_recuperacao.md: busca direta x múltiplas consultas (execução real)."""

from hospedagem_agente import config, rag

CASOS = {
    "posso deixar o totó sozinho enquanto vou à praia?": "Animais de estimação",
    "ganho alguma coisa ficando a semana inteira?": "10% de desconto",
    "posso levar meu pet?": "Animais de estimação",
    "até que horas pode ter barulho?": "período de repouso vai",
}


def posicao(docs, trecho):
    return next((i + 1 for i, d in enumerate(docs) if trecho in d.page_content), None)


def main() -> None:
    linhas = ["# Evidência: falha de recuperação e correção\n",
              f"Índice: `{config.caminho('CAMINHO_INDICE_DOCS').name}` · k = {rag.K_PADRAO} · "
              f"embeddings: {config.MODELO_EMBEDDINGS}\n"]
    for pergunta, trecho in CASOS.items():
        direta = rag.buscar(pergunta)
        consultas = rag.gerar_consultas(pergunta)
        multi = rag.buscar_multiconsulta(pergunta)
        linhas += [f"\n## {pergunta}\n", f"Trecho que responde contém: \"{trecho}\"\n",
                   f"**Busca direta** — posição do trecho certo: {posicao(direta, trecho) or 'fora do top-4'}\n"]
        linhas += [f"{i}. `{d.metadata['fonte']}` › {d.metadata['secao']} — {d.page_content[:110]}…"
                   for i, d in enumerate(direta, 1)]
        linhas += ["\n**Reformulações geradas:**\n"] + [f"- {c}" for c in consultas]
        linhas += [f"\n**Múltiplas consultas** — posição do trecho certo: {posicao(multi, trecho) or 'fora do top-4'}\n"]
        linhas += [f"{i}. `{d.metadata['fonte']}` › {d.metadata['secao']} — {d.page_content[:110]}…"
                   for i, d in enumerate(multi, 1)]
    destino = config.RAIZ / "relatorio" / "evidencias" / "falha_recuperacao.md"
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(destino.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
