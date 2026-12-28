"""Servizio locale per voce e immagini. Avvio: python -m arcmedia voce | immagini

Due processi distinti, così un'immagine in corso non blocca i vocali. Ascoltano solo su
127.0.0.1 e ci arriva soltanto il varco. Non registrano né salvano i contenuti ricevuti."""
import json
import logging
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import mlx.core as mx

from . import RichiestaErrata

PORTE = {"voce": 8765, "immagini": 8766}
MAX_CORPO = 25_000_000
log = logging.getLogger("arcmedia")


def crea_gestore(percorsi, lavoro):
    class Gestore(BaseHTTPRequestHandler):
        def do_POST(self):
            funzione = percorsi.get(self.path)
            # L'intestazione impedisce a una pagina web aperta sul Mac di usare il servizio.
            if not funzione or self.headers.get("X-Arcimp") != "1":
                return self.rispondi(403, "text/plain", b"")
            lunghezza = int(self.headers.get("Content-Length") or 0)
            if not 0 < lunghezza <= MAX_CORPO:
                return self.rispondi(413, "text/plain", b"")
            corpo, inizio = self.rfile.read(lunghezza), time.time()
            try:
                tipo, dati = lavoro.submit(funzione, corpo).result()
                log.info("%s in %.1fs, picco %.0f GB", self.path, time.time() - inizio, mx.get_peak_memory() / 1e9)
                self.rispondi(200, tipo, dati)
            except RichiestaErrata:
                self.rispondi(400, "text/plain", b"")
            except Exception as e:
                log.error("%s non riuscito: %s", self.path, type(e).__name__)
                self.rispondi(500, "text/plain", b"")

        def rispondi(self, codice, tipo, dati):
            self.send_response(codice)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dati)))
            self.end_headers()
            self.wfile.write(dati)

        def log_message(self, *a):
            pass
    return Gestore


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%d/%m %H:%M:%S")
    for rumoroso in ("httpx", "transformers", "huggingface_hub", "mistral_common"):
        logging.getLogger(rumoroso).setLevel(logging.ERROR)
    ruolo = sys.argv[1]
    lavoro = ThreadPoolExecutor(1)   # MLX vuole che modello e calcoli stiano nello stesso thread
    if ruolo == "voce":
        from .voce import Voce
        servizio = Voce()
        percorsi = {
            "/ascolta": lambda c: ("application/json", json.dumps(servizio.ascolta(c)).encode()),
            "/parla": lambda c: ("audio/ogg", servizio.parla(json.loads(c)["testo"]))}
    else:
        from .immagini import Immagini
        servizio = Immagini()
        percorsi = {"/disegna": lambda c: ("image/jpeg", servizio.disegna(**json.loads(c)))}
    lavoro.submit(mx.set_cache_limit, 1_000_000_000).result()

    def riposa():
        while True:
            time.sleep(30)
            lavoro.submit(servizio.riposa).result()
    threading.Thread(target=riposa, daemon=True).start()
    log.info("%s pronto", ruolo)
    ThreadingHTTPServer(("127.0.0.1", PORTE[ruolo]), crea_gestore(percorsi, lavoro)).serve_forever()


if __name__ == "__main__":
    main()
