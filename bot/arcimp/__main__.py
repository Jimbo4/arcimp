import asyncio
import logging
import os
import sys

import httpx

from .app import App
from .archivio import Archivio
from .cervello import Cervello
from .media import Media
from .telegram import ErroreTelegram, Telegram
from .web import Web


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%d/%m %H:%M")
    # httpx scriverebbe nei log gli indirizzi completi, token compreso.
    logging.getLogger("httpx").setLevel(logging.CRITICAL)
    logging.getLogger("httpcore").setLevel(logging.CRITICAL)
    log = logging.getLogger("arcimp")

    token, tavily = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TAVILY_API_KEY")
    if not token:
        log.error("Manca TELEGRAM_BOT_TOKEN nel file .env")
        await asyncio.sleep(60)
        sys.exit(1)
    if not tavily:
        log.warning("Manca TAVILY_API_KEY: la ricerca web è spenta")

    async with httpx.AsyncClient(trust_env=False) as http:
        archivio = Archivio("/dati/arcimp.db")
        app = App(Telegram(http, token), archivio,
                  Cervello(http, archivio, Web(http, tavily) if tavily else None, media=True), Media(http))
        pausa = 5
        while True:
            try:
                await app.avvia()
                break
            except Exception as e:
                if isinstance(e, ErroreTelegram) and e.codice in (401, 404):
                    log.error("Telegram rifiuta il token: controlla TELEGRAM_BOT_TOKEN nel file .env")
                    pausa = 60
                else:
                    log.warning("Avvio non riuscito (%s), riprovo tra %ss", type(e).__name__, pausa)
                await asyncio.sleep(pausa)
                pausa = min(pausa * 2, 60)
        await asyncio.gather(app.ascolta(), app.riepiloghi())


asyncio.run(main())
