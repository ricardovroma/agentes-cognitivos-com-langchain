#!/usr/bin/env bash
# Gera o zip de entrega a partir do que está versionado (o .env e os arquivos de estado ficam de fora).
# Uso: bash scripts/empacotar.sh
set -euo pipefail
cd "$(dirname "$0")/.."
test -z "$(git status --porcelain)" || { echo "Há alterações não commitadas; faça o commit antes."; exit 1; }
DESTINO="../ricardo_roma_agente_hospedagem.zip"
git archive --format=zip --prefix=agente_hospedagem/ -o "$DESTINO" HEAD
echo "Gerado: $(cd .. && pwd)/$(basename "$DESTINO") — $(unzip -l "$DESTINO" | tail -1)"
unzip -l "$DESTINO" | grep -E "/\.env$|\.sqlite|data/memoria" && { echo "ERRO: arquivo que não deveria estar no zip"; exit 1; } || echo "Sem .env nem arquivos de estado no zip."
