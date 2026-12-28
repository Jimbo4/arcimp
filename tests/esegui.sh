#!/bin/bash
# Esegue tutti i test in parallelo. Non tocca la memoria vera né usa le tue chiavi.
cd "$(dirname "$0")/.." || exit 1
tmp=$(mktemp -d)
# Ricostruisce il bot senza riavviare quello in uso.
docker compose build -q bot && docker compose up -d --build varco >/dev/null 2>&1 || exit 1
prova() { docker compose run --rm --no-deps -T -e TELEGRAM_BOT_TOKEN= -e TAVILY_API_KEY= -e PYTHONPATH=/app \
  -v "$PWD/tests:/tests:ro" -w /tests bot timeout 200 python "$@"; }
prova -m unittest test_bot >"$tmp/1" 2>&1 & a=$!
prova prova_isolamento.py >"$tmp/2" 2>&1 & b=$!
prova prova_modello.py >"$tmp/3" 2>&1 & c=$!
prova prova_media.py >"$tmp/4" 2>&1 & d=$!
wait $a; ea=$?; wait $b; eb=$?; wait $c; ec=$?; wait $d; ed=$?
cat "$tmp/1"; echo "=== isolamento"; cat "$tmp/2"; echo "=== modello"; cat "$tmp/3"; echo "=== voce e immagini"; cat "$tmp/4"
echo "=== esiti: logica=$ea isolamento=$eb modello=$ec media=$ed"
rm -r "$tmp"
