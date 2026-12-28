"""Il minimo indispensabile delle API di Telegram."""
import asyncio
import html
import re
import unicodedata

LIMITE = 3900


class ErroreTelegram(Exception):
    def __init__(self, codice, descrizione):
        super().__init__(f"{codice} {descrizione}")
        self.codice = codice


def in_html(testo):
    """Converte il Markdown semplice del modello nell'HTML accettato da Telegram."""
    pezzi = re.split(r"(```.*?```|`[^`\n]+`)", testo, flags=re.S)
    for i, p in enumerate(pezzi):
        if i % 2:
            corpo = re.sub(r"^\w+\n", "", p[3:-3]) if p.startswith("```") else p[1:-1]
            pezzi[i] = f"<code>{html.escape(corpo.strip())}</code>"
            continue
        p = html.escape(p)
        p = re.sub(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', p)
        p = re.sub(r"^#{1,6}\s+(.+)$", r"<b>\1</b>", p, flags=re.M)
        p = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", p)
        p = re.sub(r"(?<![\w*])\*([^*\s][^*\n]*)\*(?![\w*])", r"<i>\1</i>", p)
        pezzi[i] = re.sub(r"^(\s*)[-*]\s+", r"\1• ", p, flags=re.M)
    return "".join(pezzi)


def da_leggere(testo):
    """Toglie ciò che ad alta voce non ha senso: link, simboli, emoji."""
    testo = re.sub(r"\[([^\]\n]+)\]\(https?://[^\s)]+\)", r"\1", testo)
    testo = re.sub(r"(?im)^\s*(fonte|fonti|link)\s*:\s*https?://\S+([ \t]+(,[ \t]*)?https?://\S+)*[ \t]*$", "", testo)
    testo = re.sub(r"https?://\S+", "", testo)
    testo = re.sub(r"\bARCIMP\b", "Arc Imp", testo)  # scritto ARCIMP, la voce a volte dice "Arshimp"
    testo = re.sub(r"^\s*(#{1,6}|[-*•])\s+", "", testo, flags=re.M)
    testo = re.sub(r"[*_`~]", "", testo)
    testo = "".join(c for c in testo if c == "°" or unicodedata.category(c) not in ("So", "Sk", "Cs", "Cf", "Co"))
    return re.sub(r"[ \t]{2,}", " ", re.sub(r"\s*\n\s*", "\n", testo)).strip()


def a_pezzi(testo):
    while len(testo) > LIMITE:
        taglio = max(testo.rfind("\n", 0, LIMITE), testo.rfind(" ", 0, LIMITE))
        taglio = taglio if taglio > 0 else LIMITE
        yield testo[:taglio]
        testo = testo[taglio:].lstrip()
    if testo:
        yield testo


class Telegram:
    def __init__(self, http, token, base="https://api.telegram.org"):
        self.http = http
        self.api, self.file = f"{base}/bot{token}", f"{base}/file/bot{token}"

    async def chiama(self, metodo, _attesa=20, _file=None, **dati):
        corpo = {"data": dati, "files": _file} if _file else {"json": dati}
        for tentativo in range(3):
            r = await self.http.post(f"{self.api}/{metodo}", timeout=_attesa, **corpo)
            esito = r.json()
            if esito.get("ok"):
                return esito["result"]
            if r.status_code == 429 and tentativo < 2:
                await asyncio.sleep(min(esito.get("parameters", {}).get("retry_after", 3), 60))
                continue
            raise ErroreTelegram(r.status_code, esito.get("description", ""))

    async def scrivi(self, chat, testo, **altro):
        for pezzo in a_pezzi(testo):
            dati = {"chat_id": chat, "link_preview_options": {"is_disabled": True}, **altro}
            try:
                await self.chiama("sendMessage", text=in_html(pezzo), parse_mode="HTML", **dati)
            except ErroreTelegram as e:
                if e.codice != 400:
                    raise
                await self.chiama("sendMessage", text=pezzo, **dati)

    async def manda_voce(self, chat, audio):
        await self.chiama("sendVoice", _attesa=60, chat_id=chat,
                          _file={"voice": ("arcimp.ogg", audio, "audio/ogg")})

    async def manda_foto(self, chat, immagine, didascalia=""):
        await self.chiama("sendPhoto", _attesa=60, chat_id=chat, caption=didascalia,
                          _file={"photo": ("arcimp.jpg", immagine, "image/jpeg")})

    async def scarica(self, file_id):
        f = await self.chiama("getFile", file_id=file_id)
        r = await self.http.get(f"{self.file}/{f['file_path']}", timeout=60)
        if r.status_code != 200:
            raise ErroreTelegram(r.status_code, "download non riuscito")
        return r.content
