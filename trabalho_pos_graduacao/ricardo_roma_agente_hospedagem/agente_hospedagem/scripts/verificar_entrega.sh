#!/usr/bin/env bash
# Verifica a entrega em ambiente limpo e SEM chaves: clona o repositório, instala, roda os testes
# e executa os cinco notebooks em modo dummy (as saídas vão para uma pasta à parte).
# Uso: bash scripts/verificar_entrega.sh
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "==> Clonando para $TMP (sem .env, sem arquivos de estado)"
git clone -q "$RAIZ" "$TMP/projeto"
cd "$TMP/projeto"
test ! -e .env || { echo "ERRO: .env foi parar no clone"; exit 1; }

unset OPENAI_API_KEY LANGSMITH_API_KEY VIRTUAL_ENV || true
export HOSPEDAGEM_DUMMY=1 LANGSMITH_TRACING=false

echo "==> Instalando dependências"
uv sync -q

echo "==> Testes"
uv run pytest -q

echo "==> Banco de exemplo"
uv run python scripts/seed_db.py

echo "==> Notebooks em modo dummy"
for nb in notebooks/0*.ipynb; do
  uv run jupyter nbconvert --to notebook --execute --output-dir saida_dummy "$nb" 2>&1 | grep -E "Writing|Error" || true
  test -s "saida_dummy/$(basename "$nb")" || { echo "ERRO: $nb não executou"; exit 1; }
done

echo "==> Avaliação (deve apenas avisar que precisa das chaves)"
uv run python -m avaliacao.rodar

echo "==> OK: entrega reproduzível sem credenciais"
