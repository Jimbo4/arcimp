"""Ricerca web con Tavily."""


class RicercaNonDisponibile(Exception):
    pass


class Web:
    def __init__(self, http, chiave):
        self.http, self.chiave = http, chiave

    async def _chiedi(self, cosa, corpo):
        r = await self.http.post(f"https://api.tavily.com/{cosa}", json=corpo, timeout=30,
                                 headers={"Authorization": f"Bearer {self.chiave}"})
        if r.status_code in (429, 432, 433):
            raise RicercaNonDisponibile("ricerche gratuite del mese esaurite o troppe richieste")
        if r.status_code != 200:
            raise RicercaNonDisponibile(f"errore {r.status_code} del servizio di ricerca")
        return r.json()

    async def cerca(self, domanda, periodo=None):
        corpo = {"query": str(domanda)[:380], "max_results": 5}
        if periodo in ("day", "week", "month", "year"):
            corpo["time_range"] = periodo
        dati = await self._chiedi("search", corpo)
        return [{"titolo": r.get("title", ""), "url": r["url"],
                 "testo": (r.get("content") or "")[:900]} for r in dati.get("results", [])]

    async def leggi(self, url):
        dati = await self._chiedi("extract", {"urls": [url]})
        pagine = dati.get("results") or []
        return (pagine[0].get("raw_content") or "")[:7000] if pagine else ""
