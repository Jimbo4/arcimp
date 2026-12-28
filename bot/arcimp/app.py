"""Riceve i messaggi, controlla chi scrive, esegue i comandi, risponde."""
import asyncio
import base64
import logging
import re
import time
from contextlib import asynccontextmanager

from .archivio import POSTI_INVITO, giornata
from .cervello import LIVELLI, URL, CervelloSpento
from .media import MediaSpento
from .riepilogo import scrivi_riepilogo
from .telegram import ErroreTelegram, da_leggere

log = logging.getLogger("arcimp")
MAX_IN_CODA = 5
MAX_FOTO = 10_000_000
MAX_VOCALE = 300       # secondi
MAX_ESTRANEI = 20      # /start al minuto da chi non è registrato, tutti insieme

AIUTO = """Ciao {nome}! Sono **ARCIMP**, un assistente AI 🤖

Scrivimi, mandami un vocale o una foto. Se serve, cerco sul web prima di rispondere. So anche creare immagini, modificare le tue foto e risponderti a voce.

/memoria – cosa ricordo di te
/dimentica – cancello ricordi e messaggi
/dimentica 3 – cancello solo il ricordo numero 3
/ragionamento – scegli quanto ragiono prima di rispondere
/aiuto – questo messaggio

La tua memoria è separata da quella degli altri. Posso sbagliare: controlla le cose importanti."""
AIUTO_ADMIN = """

Solo per te, che gestisci il bot:
/invita – crea il link per far entrare altre persone
/invita stop – disattiva il link
/utenti – chi può scrivermi
/rimuovi 2 – toglie la persona numero 2
/uso – chi mi ha usato oggi e quanto (te lo mando ogni sera alle 23)"""


class App:
    def __init__(self, telegram, archivio, cervello, media=None):
        self.tg, self.archivio, self.cervello, self.media = telegram, archivio, cervello, media
        self.nome_bot = ""
        self.turni, self.in_coda, self.compiti = {}, {}, set()
        self.estranei = []  # quando hanno scritto /start gli ultimi non registrati
        # Solo in RAM, per persona:
        self.foto = {}      # {id messaggio: ultima foto ricevuta}, da mostrare al modello
        self.ultima = {}    # (immagine, descrizione) da modificare: ricevuta o creata
        self.disegni = {}   # immagine in preparazione

    # --- ciclo principale
    async def avvia(self):
        io = await self.tg.chiama("getMe")
        self.nome_bot = io["username"]
        await self.tg.chiama("setMyCommands", commands=[
            {"command": "memoria", "description": "Cosa ricordo di te"},
            {"command": "dimentica", "description": "Cancella la tua memoria"},
            {"command": "ragionamento", "description": "Scegli quanto ragiono"},
            {"command": "aiuto", "description": "Cosa so fare"}])
        if not any(p["admin"] for p in self.archivio.persone()):
            log.warning("Apri questo link per diventare amministratore (vale una volta): %s",
                        self._link(self.archivio.crea_invito(admin=True)))
        log.info("ARCIMP è attivo come @%s", self.nome_bot)

    async def ascolta(self):
        prossimo, pausa = 0, 1
        while True:
            try:
                novita = await self.tg.chiama("getUpdates", _attesa=65, offset=prossimo, timeout=50,
                                              allowed_updates=["message", "callback_query"])
                pausa = 1
            except Exception as e:
                # Solo il tipo di errore: il testo può contenere il token.
                log.warning("Telegram non risponde (%s), riprovo tra %ss",
                            getattr(e, "codice", type(e).__name__), pausa)
                await asyncio.sleep(pausa)
                pausa = min(pausa * 2, 60)
                continue
            for n in novita:
                prossimo = n["update_id"] + 1
                c = asyncio.create_task(self.gestisci(n))
                self.compiti.add(c)
                c.add_done_callback(self.compiti.discard)

    async def riepiloghi(self):
        """Alle 23 racconta la giornata a chi gestisce il bot. Se a quell'ora era spento, lo fa appena riparte."""
        while True:
            pausa = 30
            try:
                for giorno in self.archivio.da_riepilogare():
                    await self._manda_riepilogo(giorno)
            except Exception as e:
                log.error("Riepilogo non inviato (%s), riprovo tra 10 minuti", type(e).__name__)
                pausa = 600
            await asyncio.sleep(pausa)

    async def _manda_riepilogo(self, giorno):
        testo, errore, inviato = scrivi_riepilogo(giorno, self.archivio.uso(giorno)), None, False
        for p in self.archivio.persone():
            if p["admin"]:
                try:
                    await self.tg.scrivi(p["id"], testo)
                    inviato = True
                except Exception as e:
                    errore = e
        if inviato:
            self.archivio.segna_riepilogo(giorno)
        elif errore:
            raise errore

    def _link(self, codice):
        return f"https://t.me/{self.nome_bot}?start={codice}"

    @asynccontextmanager
    async def _turno(self, id):
        """Un messaggio alla volta per persona, nell'ordine in cui arrivano."""
        self.in_coda[id] = self.in_coda.get(id, 0) + 1
        try:
            async with self.turni.setdefault(id, asyncio.Lock()):
                yield
        finally:
            self.in_coda[id] -= 1
            if not self.in_coda[id]:   # nessuno aspetta: non tenere traccia di chi è passato
                del self.in_coda[id], self.turni[id]

    async def gestisci(self, novita):
        chat = None
        try:
            if q := novita.get("callback_query"):
                chat = q["from"]["id"]
                async with self._turno(chat):
                    return await self._pulsante(q)
            m = novita.get("message")
            if not m:
                return
            if m["chat"]["type"] != "private":
                return await self.tg.chiama("leaveChat", chat_id=m["chat"]["id"])
            id = m["from"]["id"]
            if self.archivio.persona(id):
                chat = id
                if self.in_coda.get(id, 0) >= MAX_IN_CODA:
                    return await self.tg.scrivi(id, "Un attimo, sto ancora rispondendo ai messaggi di prima 🙂")
            elif not self._puo_bussare(m):
                return   # agli sconosciuti non si risponde
            async with self._turno(id):
                await self._messaggio(m)
        except CervelloSpento as e:
            log.error("Modello non disponibile: %s", e)
            await self._avvisa(chat, "In questo momento non riesco a pensare 😴 Riprova tra qualche minuto.")
        except Exception as e:
            log.error("Errore nel gestire un messaggio: %s", type(e).__name__)
            await self._avvisa(chat, "Ops, qualcosa è andato storto. Riprova tra poco.")

    def _puo_bussare(self, m):
        """Chi non è registrato può solo usare /start, e pochi alla volta: così una raffica non intasa il bot."""
        if not (m.get("text") or "").startswith("/start"):
            return False
        self.estranei = [t for t in self.estranei if time.monotonic() - t < 60]
        if len(self.estranei) >= MAX_ESTRANEI:
            return False
        self.estranei.append(time.monotonic())
        return True

    async def _avvisa(self, chat, testo):
        if chat:
            try:
                await self.tg.scrivi(chat, testo)
            except Exception as e:
                log.error("Avviso non inviato: %s", type(e).__name__)

    # --- messaggi
    async def _messaggio(self, m):
        id, testo = m["from"]["id"], (m.get("text") or m.get("caption") or "").strip()
        comando, _, resto = testo.partition(" ")
        comando, resto = comando.split("@")[0].lower(), resto.strip()
        persona = self.archivio.persona(id)

        if not persona:
            if comando != "/start":
                return   # agli sconosciuti non si risponde
            # Solo lettere, cifre e pochi segni: il nome arriva all'admin e al modello, non deve contenere link.
            nome = " ".join(re.sub(r"[^\w\s'’-]|_", " ", m["from"].get("first_name") or "").split())[:40] or "amico"
            if not resto or not self.archivio.usa_invito(resto, id, nome):
                return await self.tg.scrivi(id, "Ciao! Sono un bot privato: per usarmi serve un link di invito valido.")
            persona = self.archivio.persona(id)
            log.info("Nuova persona registrata")
            await self._aiuto(persona)
            for p in self.archivio.persone():
                if p["admin"] and p["id"] != id:
                    await self._avvisa(p["id"], f"👋 {nome} ora può scrivermi, grazie al tuo link di invito. "
                                                "Se non sai chi è: /utenti e poi /rimuovi")
            return
        if m.get("text") and testo.startswith("/"):
            return await self._comando(persona, comando, resto)

        vocale = m.get("voice") or m.get("audio") or m.get("video_note")
        async with self._sta_facendo(id, "typing"):
            if vocale:
                if not self.media:
                    return await self.tg.scrivi(id, "In questo momento non posso ascoltare i vocali. Intanto scrivimi!")
                if vocale.get("duration", 0) > MAX_VOCALE:
                    return await self.tg.scrivi(id, "Questo è troppo lungo per me: arrivo a 5 minuti 🙂")
                try:
                    sentito = await self.media.ascolta(await self.tg.scarica(vocale["file_id"]))
                except MediaSpento as e:
                    log.error("Ascolto non disponibile: %s", e)
                    return await self.tg.scrivi(id, "Non riesco ad ascoltare il vocale. Me lo scrivi?")
                if not sentito:
                    return await self.tg.scrivi(id, "Non ho sentito parole in questo vocale. Riprovi?")
                testo = f"[vocale] {sentito} {testo}".strip()
            foto = await self._foto(m)
            if foto is None and not testo:
                return await self.tg.scrivi(id, "Non apro i file: se è una foto, mandamela come foto 🙂" if m.get("document")
                                            else "Capisco testo, vocali e foto 🙂")
            if foto:
                testo = f"[foto] {testo}".strip()
            riga = self.archivio.aggiungi(id, "user", testo[:8000])
            self.archivio.conta(id, messaggi=1, vocali=bool(vocale), foto=bool(foto))
            if foto:
                self.foto[id] = {riga: foto}
                self.ultima[id] = (foto.split(",", 1)[1], "l'ultima foto ricevuta")
            r = await self.cervello.rispondi(
                id, persona["nome"], self.foto.get(id), a_voce=bool(vocale),
                ultima=self.ultima[id][1] if id in self.ultima else None,
                disegna=lambda *a: self._avvia_disegno(id, *a))
        self.archivio.aggiungi(id, "assistant", r.testo)
        await self._consegna(id, r)

    async def _consegna(self, id, r):
        note = "\n".join(f"📌 Mi segno: {n}" for n in r.nuovi)
        if r.a_voce and self.media and (da_dire := da_leggere(r.testo)):
            try:
                async with self._sta_facendo(id, "record_voice"):
                    await self.tg.manda_voce(id, await self.media.parla(da_dire))
                self.archivio.conta(id, risposte_voce=1)
                # Ciò che non si può dire a voce arriva per iscritto
                note = "\n".join(filter(None, [*dict.fromkeys(URL.findall(r.testo)), note]))
                if note:
                    await self.tg.scrivi(id, note)
                return
            except (MediaSpento, ErroreTelegram) as e:   # per esempio, vocali vietati dalla persona
                log.error("Vocale non riuscito: %s", type(e).__name__)
        await self.tg.scrivi(id, "\n\n".join(filter(None, [r.testo, note])))

    # --- immagini
    def _avvia_disegno(self, id, descrizione, formato, modifica):
        """Parte in sottofondo, così intanto si può continuare a chattare."""
        if not self.media:
            return "Creazione di immagini non disponibile ora."
        if id in self.disegni:
            return "C'è già un'immagine in preparazione: chiedi di aspettare che arrivi."
        if modifica and id not in self.ultima:
            return "Non c'è nessuna immagine da modificare: chiedi di mandarla."
        foto = self.ultima[id][0] if modifica else None
        c = asyncio.create_task(self._disegna(id, str(descrizione), formato, foto))
        self.disegni[id] = c
        self.compiti.add(c)
        c.add_done_callback(self.compiti.discard)
        return "Immagine in preparazione: arriverà da sola tra uno o due minuti."

    async def _disegna(self, id, descrizione, formato, foto):
        try:
            async with self._sta_facendo(id, "upload_photo"):
                immagine = await self.media.disegna(descrizione, formato or "quadrata", foto)
            await self.tg.manda_foto(id, immagine, "Creata con l'AI 🎨")
            self.archivio.conta(id, **{"immagini_modificate" if foto else "immagini_create": 1})
            self.ultima[id] = (base64.b64encode(immagine).decode(), descrizione[:500])
        except Exception as e:
            log.error("Immagine non riuscita: %s", type(e).__name__)
            await self._avvisa(id, "Non sono riuscito a fare l'immagine 😕 Riprova tra poco.")
        finally:
            if self.disegni.get(id) is asyncio.current_task():
                del self.disegni[id]

    def _dimentica_immagini(self, id):
        self.foto.pop(id, None)
        self.ultima.pop(id, None)
        if c := self.disegni.pop(id, None):
            c.cancel()

    async def _foto(self, m):
        """Solo foto vere, che Telegram ha già ricodificato. Un'immagine mandata come file arriverebbe intatta
        a LM Studio, che gira sul Mac senza recinto: potrebbe essere costruita per riempirne la memoria."""
        if not m.get("photo"):
            return None
        adatte = [p for p in m["photo"] if max(p["width"], p["height"]) <= 1280] or m["photo"][:1]
        file = adatte[-1]
        if file.get("file_size", 0) > MAX_FOTO:
            return None
        dati = await self.tg.scarica(file["file_id"])
        return f"data:image/jpeg;base64,{base64.b64encode(dati).decode()}"

    @asynccontextmanager
    async def _sta_facendo(self, chat, azione):
        async def ripeti():
            while True:
                try:
                    await self.tg.chiama("sendChatAction", chat_id=chat, action=azione)
                except Exception:
                    pass
                await asyncio.sleep(4.5)
        c = asyncio.create_task(ripeti())
        try:
            yield
        finally:
            c.cancel()

    # --- comandi
    async def _aiuto(self, persona):
        testo = AIUTO.format(nome=persona["nome"]) + (AIUTO_ADMIN if persona["admin"] else "")
        await self.tg.scrivi(persona["id"], testo)

    async def _comando(self, persona, comando, resto):
        id, scrivi = persona["id"], self.tg.scrivi
        if comando in ("/start", "/aiuto", "/help"):
            return await self._aiuto(persona)
        if comando == "/memoria":
            ricordi = self.archivio.ricordi(id)
            if not ricordi:
                return await scrivi(id, "Non ho ancora ricordi su di te, solo gli ultimi messaggi.")
            return await scrivi(id, "Ecco cosa ricordo di te:\n\n" + "\n".join(
                f"{i}. {r['testo']}" for i, r in enumerate(ricordi, 1)))
        if comando == "/dimentica" and resto:
            ricordi = self.archivio.ricordi(id)
            if resto.isdecimal() and 1 <= int(resto) <= len(ricordi):
                self.archivio.dimentica(id, ricordi[int(resto) - 1]["id"])
                return await scrivi(id, "Fatto, dimenticato 🧹")
            return await scrivi(id, "Non trovo quel numero. Guarda l'elenco con /memoria.")
        if comando == "/dimentica":
            return await scrivi(id, "Cancello quello che so di te: ricordi, ultimi messaggi e preferenze. Restano solo i conteggi d'uso "
                                    "(quanti messaggi e token, non cosa scrivi), che vede chi gestisce il bot. Non si può annullare. Procedo?",
                                reply_markup=self._conferma("dimentica", "Sì, cancella tutto"))
        if comando == "/ragionamento" and resto.lower() in LIVELLI:
            self.archivio.scegli_ragionamento(id, resto.lower())
            return await scrivi(id, f"Fatto: da ora il mio ragionamento per te è {resto.lower()}.")
        if comando == "/ragionamento":
            attuale = self.cervello.ragionamento(id)
            return await scrivi(id, f"Ora il mio ragionamento per te è **{attuale}**. Più è alto, più sono accurato "
                                    "ma lento. Quale preferisci? Lo tengo a mente finché non lo cambi.",
                                reply_markup={"inline_keyboard": [[
                                    {"text": ("✓ " if v == attuale else "") + v.capitalize(),
                                     "callback_data": f"ragionamento:{v}"} for v in LIVELLI]]})
        if persona["admin"] and comando == "/uso":
            righe = self.archivio.uso(giornata())
            return await scrivi(id, scrivi_riepilogo(giornata(), righe) if righe else "Oggi non mi ha ancora usato nessuno.")
        if persona["admin"] and comando == "/invita" and resto.lower() == "stop":
            attivo = self.archivio.annulla_inviti()
            return await scrivi(id, "Link disattivato." if attivo else "Non c'era nessun link attivo.")
        if persona["admin"] and comando == "/invita":
            link = self._link(self.archivio.crea_invito())
            return await scrivi(id, f"Inoltra questo link a chi vuoi far entrare. Vale 7 giorni, per {POSTI_INVITO} persone "
                                    "al massimo, e sostituisce quello precedente. Ti avviso a ogni ingresso.\n\n" + link)
        if persona["admin"] and comando == "/utenti":
            return await scrivi(id, "Possono scrivermi:\n\n" + "\n".join(
                f"{i}. {p['nome']}{' (admin)' if p['admin'] else ''}"
                for i, p in enumerate(self.archivio.persone(), 1)))
        if persona["admin"] and comando == "/rimuovi":
            persone = self.archivio.persone()
            if not (resto.isdecimal() and 1 <= int(resto) <= len(persone)):
                return await scrivi(id, "Scrivi il numero che vedi in /utenti, per esempio /rimuovi 2")
            p = persone[int(resto) - 1]
            if p["admin"]:
                return await scrivi(id, "Non posso togliere chi gestisce il bot.")
            return await scrivi(id, f"Tolgo {p['nome']} e cancello la sua memoria. Non si può annullare. Procedo?",
                                reply_markup=self._conferma(f"rimuovi:{p['id']}", f"Sì, togli {p['nome']}"))
        await scrivi(id, "Non conosco questo comando. Prova /aiuto")

    @staticmethod
    def _conferma(azione, testo):
        return {"inline_keyboard": [[{"text": testo, "callback_data": azione},
                                     {"text": "No", "callback_data": "no"}]]}

    async def _pulsante(self, q):
        id, azione = q["from"]["id"], q.get("data", "")
        persona = self.archivio.persona(id)
        if not persona:
            return
        testo = "Ok, non ho toccato niente."
        if azione == "dimentica":
            self.archivio.dimentica_tutto(id)
            self._dimentica_immagini(id)
            testo = "Fatto: ho cancellato ricordi, messaggi e preferenze 🧹"
        elif azione.startswith("ragionamento:") and (livello := azione.split(":")[1]) in LIVELLI:
            self.archivio.scegli_ragionamento(id, livello)
            testo = f"Fatto: da ora il mio ragionamento per te è {livello}."
        elif azione.startswith("rimuovi:") and persona["admin"]:
            altro = int(azione.split(":")[1])
            async with self._turno(altro):   # aspetta che finisca un'eventuale risposta in corso
                self.archivio.rimuovi(altro)
                self._dimentica_immagini(altro)
            testo = "Fatto: persona rimossa e memoria cancellata."
        await self.tg.chiama("answerCallbackQuery", callback_query_id=q["id"])
        if q.get("message"):
            await self.tg.chiama("editMessageText", chat_id=id,
                                 message_id=q["message"]["message_id"], text=testo)
