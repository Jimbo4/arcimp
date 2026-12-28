#!/bin/bash
# Scarica i modelli per voce e immagini (circa 21 GB). Se ci sono già, non riscarica nulla.
# I nomi vengono letti da media/arcmedia/, quindi va rilanciato dopo aver cambiato modello.
set -e
cd "$(dirname "$0")/.."
export HF_HOME="$HOME/Library/Application Support/Arc Imp/modelli"
mkdir -p "$HF_HOME"
for modello in $(sed -nE 's/^(ASCOLTO|VOCE|MODELLO) = "(.+)"$/\2/p' media/arcmedia/voce.py media/arcmedia/immagini.py); do
  echo "== $modello"
  uv run -q --frozen --project media hf download "$modello" "$@"
done
