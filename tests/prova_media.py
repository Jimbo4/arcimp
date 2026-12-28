"""Voce e immagini vere, passando dal varco come fa il bot. Senza argomenti prova tutto; "voce" salta le immagini."""
import asyncio
import base64
import sys
import time

import httpx

from arcimp.media import Media, MediaSpento


async def main():
    async with httpx.AsyncClient() as http:
        m, t = Media(http), time.time()

        def segna(cosa):
            nonlocal t
            print(f"{cosa} ({time.time() - t:.1f}s)", flush=True)
            t = time.time()
        frase = "Domani mattina ricordati di comprare il pane e due litri di latte."
        audio = await m.parla(frase)
        assert audio[:4] == b"OggS"
        segna(f"voce: {len(audio) // 1000} kB")
        sentito = (await m.ascolta(audio)).lower()
        segna(f"riascoltata: {sentito}")
        assert "pane" in sentito and "latte" in sentito
        assert await m.ascolta(silenzio()) == "" or segna("silenzio: ha sentito qualcosa")
        try:
            await m.ascolta(b"questo non e' un audio")
            raise SystemExit("file non valido accettato")
        except MediaSpento:
            segna("file non valido: rifiutato")
        if "voce" in sys.argv:
            return
        foto = await m.disegna("A red apple on a wooden table, soft daylight, photograph.", "orizzontale")
        assert foto[:2] == b"\xff\xd8"
        segna("immagine creata")
        await m.disegna("A green apple on a wooden table, soft daylight, photograph.", None, base64.b64encode(foto).decode())
        segna("immagine modificata")


def silenzio():
    import io
    import wave
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000), w.writeframes(b"\0\0" * 32000)
    return b.getvalue()


asyncio.run(main())
