"""Voce e immagini, generate dal servizio locale sul Mac (cartella media/)."""


class MediaSpento(Exception):
    pass


class Media:
    def __init__(self, http, indirizzo="http://varco:1234"):
        self.http, self.indirizzo = http, indirizzo

    async def _chiedi(self, cosa, attesa, **corpo):
        try:
            r = await self.http.post(f"{self.indirizzo}/{cosa}", timeout=attesa, **corpo)
        except Exception as e:
            raise MediaSpento(type(e).__name__) from e
        if r.status_code != 200:
            raise MediaSpento(f"{cosa}: errore {r.status_code}")
        return r

    async def ascolta(self, audio):
        return (await self._chiedi("ascolta", 180, content=audio)).json()["testo"]

    async def parla(self, testo):
        return (await self._chiedi("parla", 180, json={"testo": testo})).content

    async def disegna(self, descrizione, formato="quadrata", foto=None):
        return (await self._chiedi("disegna", 900, json={
            "descrizione": descrizione, "formato": formato, "foto": foto})).content
