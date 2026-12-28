#!/bin/bash
# Eseguito a ogni accesso: accende OrbStack e il server di LM Studio, poi carica Muse Glimmer.
# I contenitori ripartono da soli insieme al motore di OrbStack (restart: unless-stopped).
# "Apri all'accesso" di OrbStack può non bastare: se l'app aspetta una conferma sullo schermo, il motore resta fermo.
MODELLO="meta/muse-glimmer-1.5"
CONTESTO=32768
LMS="$HOME/.lmstudio/bin/lms"
ORB="/Applications/OrbStack.app/Contents/MacOS/bin/orbctl"

echo "$(date '+%d/%m/%Y %H:%M:%S') avvio"

for tentativo in $(seq 1 10); do
  "$ORB" status >/dev/null 2>&1 && break
  "$ORB" start >/dev/null 2>&1
  sleep 5
done
"$ORB" status >/dev/null 2>&1 && echo "$(date '+%H:%M:%S') OrbStack acceso (tentativo $tentativo)" \
  || echo "$(date '+%H:%M:%S') OrbStack NON acceso: aprilo a mano"

for tentativo in $(seq 1 20); do
  "$LMS" server start --port 1234 --bind 127.0.0.1 >/dev/null 2>&1
  if "$LMS" ps 2>/dev/null | grep "$MODELLO" | grep -qw "$CONTESTO"; then
    echo "$(date '+%H:%M:%S') pronto (tentativo $tentativo)"
    exit 0
  fi
  "$LMS" unload "$MODELLO" >/dev/null 2>&1
  "$LMS" load "$MODELLO" -c "$CONTESTO" --parallel 4 -y >/dev/null 2>&1 || sleep 15
done
echo "$(date '+%H:%M:%S') NON riuscito: apri LM Studio e controlla il modello"
exit 1
