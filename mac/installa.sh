#!/bin/bash
# Installa ciò che gira direttamente sul Mac. Da rilanciare dopo ogni modifica a mac/ o media/.
#   it.arcimp.avvio     a ogni accesso: OrbStack, LM Studio e Muse Glimmer
#   it.arcimp.voce      sempre attivo: ascolto e voce
#   it.arcimp.immagini  sempre attivo: immagini (il modello si carica solo quando serve)
# Tutto viene copiato fuori dalla cartella del progetto: se sta su Scrivania o Documenti, macOS può
# impedire ai programmi automatici di leggerla.
# Per togliere tutto: ./mac/installa.sh togli   (modelli e memoria restano)
set -e
cd "$(dirname "$0")/.."
CASA="$HOME/Library/Application Support/Arc Imp"
AGENTI="$HOME/Library/LaunchAgents"
UTENTE_ID="gui/$(id -u)"

spegni() { launchctl bootout "$UTENTE_ID/$1" 2>/dev/null || true
           for _ in $(seq 40); do launchctl print "$UTENTE_ID/$1" >/dev/null 2>&1 || return 0; sleep 0.5; done; }
if [ "$1" = togli ]; then
  for n in avvio voce immagini; do spegni it.arcimp.$n; rm -f "$AGENTI/it.arcimp.$n.plist"; done
  echo "Servizi tolti."; exit 0
fi

manca() { echo "Manca $1. $2"; exit 1; }
[ "$(uname -sm)" = "Darwin arm64" ] || manca "un Mac con processore Apple" "Voce e immagini usano la sua GPU."
command -v uv >/dev/null || manca uv "Installalo con: brew install uv"
command -v orb >/dev/null || manca OrbStack "Scaricalo da https://orbstack.dev e aprilo una volta."
[ -x /opt/homebrew/bin/ffmpeg ] || manca ffmpeg "Installalo con: brew install ffmpeg"
[ -x "$HOME/.lmstudio/bin/lms" ] || manca "LM Studio" "Scaricalo da https://lmstudio.ai e aprilo una volta."

# agente NOME SEMPRE_ATTIVO comando...
agente() {
  local nome="it.arcimp.$1" sempre="$2" plist="$AGENTI/it.arcimp.$1.plist" a; shift 2
  spegni "$nome"
  # Se un comando finisce (avvio), ciò che ha acceso deve restare vivo: senza, macOS potrebbe chiudere OrbStack.
  local lascia=true; [ "$sempre" = true ] && lascia=false
  { echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">'
    echo "<plist version=\"1.0\"><dict><key>Label</key><string>$nome</string><key>ProgramArguments</key><array>"
    for a in "$@"; do echo "<string>$a</string>"; done
    echo "</array><key>RunAtLoad</key><true/><key>KeepAlive</key><$sempre/><key>ThrottleInterval</key><integer>30</integer><key>AbandonProcessGroup</key><$lascia/>"
    echo "<key>WorkingDirectory</key><string>$CASA/media</string>"
    echo "<key>EnvironmentVariables</key><dict>"
    echo "<key>HF_HOME</key><string>$CASA/modelli</string><key>HF_HUB_OFFLINE</key><string>1</string>"
    echo "<key>TMPDIR</key><string>$CASA/temp</string><key>PYTHONDONTWRITEBYTECODE</key><string>1</string><key>TQDM_DISABLE</key><string>1</string></dict>"
    echo "<key>StandardOutPath</key><string>$CASA/${nome##*.}.log</string>"
    echo "<key>StandardErrorPath</key><string>$CASA/${nome##*.}.log</string></dict></plist>"
  } > "$plist"
  plutil -lint -s "$plist"
  launchctl bootstrap "$UTENTE_ID" "$plist"
}

mkdir -p "$CASA/media" "$CASA/temp" "$AGENTI"
install -m 755 mac/avvio.sh "$CASA/avvio.sh"
install -m 644 mac/media.sb "$CASA/media.sb"
rsync -a --delete --exclude .venv --exclude __pycache__ media/ "$CASA/media/"
(cd "$CASA/media" && uv sync -q --frozen --compile-bytecode)

orb config set app.start_at_login true
agente avvio false /bin/bash "$CASA/avvio.sh"
RECINTO=(/usr/bin/sandbox-exec -D "CASA=$CASA" -D "UTENTE=$HOME" -D "TEMP=$CASA/temp" -f "$CASA/media.sb")
for n in voce immagini; do agente $n true "${RECINTO[@]}" "$CASA/media/.venv/bin/python" -m arcmedia $n; done
echo "Fatto. Registri in: $CASA"
