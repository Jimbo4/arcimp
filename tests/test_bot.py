"""Logica del bot con Telegram e modello finti: python -m unittest test_bot"""
import asyncio
import json
import sqlite3
import tempfile
import time
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

import httpx

from arcimp.app import App
from arcimp.archivio import Archivio, giornata
from arcimp.calcolo import calcola, pasqua
from arcimp.cervello import Cervello
from arcimp.media import Media
from arcimp.telegram import Telegram, a_pezzi, da_leggere, in_html
from arcimp.web import Web


def dice(testo="", *strumenti):
    return {"content": testo, "tool_calls": [
        {"id": str(i), "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
        for i, (n, a) in enumerate(strumenti)]}


class Banco(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.usciti, self.al_modello, self.copione, self.tavily = [], [], [], []
        self.pausa = 0
        self.ai_media, self.sentito, self.guasto, self.via = [], "che ore sono?", set(), asyncio.Event()
        self.via.set()

        async def rete(r):
            fine = r.url.path.rsplit("/", 1)[1]
            if r.url.host == "varco" and fine in ("ascolta", "parla", "disegna"):
                self.ai_media.append((fine, r.content if fine == "ascolta" else json.loads(r.content)))
                if fine in self.guasto:
                    return httpx.Response(502)
                if fine == "disegna":
                    await self.via.wait()
                return httpx.Response(200, json={"testo": self.sentito}) if fine == "ascolta" else \
                    httpx.Response(200, content=b"DATI")
            if fine in ("sendVoice", "sendPhoto"):       # inviati come moduli con file
                self.usciti.append((fine, r.content))
                return httpx.Response(200, json={"ok": True, "result": {}})
            corpo = json.loads(r.content or "{}")
            if r.url.host == "varco":
                self.al_modello.append(corpo)
                await asyncio.sleep(self.pausa)
                m = self.copione.pop(0) if self.copione else dice("ok")
                return httpx.Response(200, json={"choices": [{"message": m}], "usage": {
                    "prompt_tokens": 100, "completion_tokens": 20, "completion_tokens_details": {"reasoning_tokens": 5}}})
            if r.url.host == "api.tavily.com":
                self.tavily.append((r.url.path, corpo))
                return httpx.Response(200, json={"results": [
                    {"title": "T", "url": "https://esempio.it/a", "content": "c", "raw_content": "pagina"}]})
            if "/file/" in r.url.path:
                return httpx.Response(200, content=b"JPEG")
            metodo = r.url.path.rsplit("/", 1)[1]
            self.usciti.append((metodo, corpo))
            return httpx.Response(200, json={"ok": True, "result": {"file_path": "x.jpg"}})

        self.http = httpx.AsyncClient(transport=httpx.MockTransport(rete))
        self.a = Archivio(":memory:")
        self.app = App(Telegram(self.http, "TOKEN"), self.a,
                       Cervello(self.http, self.a, Web(self.http, "k"), media=True), Media(self.http))
        self.app.nome_bot = "arcimp_bot"
        self.a.usa_invito(self.a.crea_invito(admin=True), 1, "Capo")
        self.a.usa_invito(self.a.crea_invito(), 2, "Zia")

    async def asyncTearDown(self):
        await self.http.aclose()
        self.a.db.close()

    async def manda(self, id, testo=None, tipo="private", **altro):
        m = {"chat": {"id": id, "type": tipo}, "from": {"id": id, "first_name": "Tizio"}, **altro}
        if testo is not None:
            m["text"] = testo
        await self.app.gestisci({"message": m})

    async def preme(self, id, azione):
        await self.app.gestisci({"callback_query": {"id": "q", "from": {"id": id}, "data": azione,
                                                    "message": {"message_id": 9}}})

    def scritti(self, id=None):
        return [c["text"] for m, c in self.usciti if m == "sendMessage" and id in (None, c["chat_id"])]

    async def test_sconosciuti(self):
        await self.manda(99, "ciao")
        await self.manda(99, "/memoria")
        await self.manda(99, "ciao", foto=1)
        await self.preme(99, "rimuovi:2")
        self.assertEqual((self.usciti, self.al_modello), ([], []))
        await self.manda(99, "/start sbagliato")
        self.assertIsNone(self.a.persona(99))
        self.assertIsNotNone(self.a.persona(2))

    async def test_raffica_di_sconosciuti(self):
        for i in range(100, 160):
            await self.manda(i, "/start a caso")
            await self.manda(i, "ciao")
        self.assertEqual(len(self.scritti()), 20)
        self.assertEqual((self.app.turni, self.app.in_coda), ({}, {}))
        await self.manda(2, "ciao")
        self.assertEqual(self.scritti(2), ["ok"])         # chi è registrato non ne risente

    async def test_nome_con_link(self):
        codice = await self.link()
        await self.app.gestisci({"message": {"chat": {"id": 50, "type": "private"}, "text": f"/start {codice}",
                                             "from": {"id": 50, "first_name": "[Apri](https://male.it)\n**Zoë** D'Arc"}}})
        self.assertNotIn("://", self.a.persona(50)["nome"])
        self.assertNotIn("<a", self.scritti(1)[-1])
        self.assertIn("Zoë D'Arc", self.a.persona(50)["nome"])

    async def test_immagine_come_file(self):
        await self.manda(2, document={"file_id": "f", "mime_type": "image/png", "file_size": 10})
        self.assertIn("come foto", self.scritti(2)[-1])
        self.assertEqual(self.al_modello, [])

    async def link(self):
        await self.manda(1, "/invita")
        return self.scritti(1)[-1].split("start=")[1]

    async def test_invito_per_piu_persone(self):
        codice = await self.link()
        await asyncio.gather(*(self.manda(i, f"/start {codice}") for i in range(50, 62)))
        entrati = [i for i in range(50, 62) if self.a.persona(i)]
        self.assertEqual(len(entrati), 10)               # finiti i posti, gli altri restano fuori
        self.assertFalse(any(self.a.persona(i)["admin"] for i in entrati))
        self.assertEqual(sum("👋 Tizio" in t for t in self.scritti(1)), 10)

    async def test_invito_annullato(self):
        vecchio, nuovo = await self.link(), await self.link()
        await self.manda(50, f"/start {vecchio}")
        self.assertIsNone(self.a.persona(50))            # un link nuovo annulla il precedente
        await self.manda(50, f"/start {nuovo}")
        await self.manda(50, f"/start {nuovo}")          # chi è già dentro non consuma posti
        self.assertEqual(self.a.db.execute("SELECT posti FROM inviti").fetchone()[0], 9)
        await self.manda(1, "/invita stop")
        await self.manda(51, f"/start {nuovo}")
        self.assertIsNone(self.a.persona(51))

    async def test_invito_admin_singolo(self):
        codice = self.a.crea_invito(admin=True)
        self.assertTrue(self.a.usa_invito(codice, 70, "A"))
        self.assertFalse(self.a.usa_invito(codice, 71, "B"))

    async def test_comandi_admin_vietati_agli_altri(self):
        for c in ("/invita", "/utenti", "/rimuovi 1"):
            await self.manda(2, c)
        self.assertTrue(all("Non conosco" in t for t in self.scritti(2)))
        await self.preme(2, "rimuovi:1")
        self.assertIsNotNone(self.a.persona(1))

    async def test_gruppi(self):
        await self.manda(2, "ciao", tipo="group")
        self.assertEqual([m for m, _ in self.usciti], ["leaveChat"])

    async def test_memorie_separate(self):
        self.copione = [dice("", ("ricorda", {"fatto": "Zia ama i gerani"})), dice("Che belli!")]
        await self.manda(2, "ricorda che amo i gerani")
        self.assertIn("📌 Mi segno: Zia ama i gerani", self.scritti(2)[-1])
        await self.manda(1, "cosa sai della zia?")
        self.assertNotIn("gerani", json.dumps(self.al_modello[-1], ensure_ascii=False))
        await self.manda(2, "ciao")
        self.assertIn("gerani", self.al_modello[-1]["messages"][0]["content"])

    async def test_dimentica(self):
        for p in (1, 2):
            self.a.ricorda(p, "uno")
            self.a.ricorda(p, "due")
            self.a.aggiungi(p, "user", "segreto")
        await self.manda(2, "/dimentica 1")
        self.assertEqual([r["testo"] for r in self.a.ricordi(2)], ["due"])
        await self.manda(2, "/dimentica")
        self.assertEqual(len(self.a.ricordi(2)), 1)     # aspetta la conferma
        await self.preme(2, "no")
        self.assertEqual(len(self.a.ricordi(2)), 1)
        await self.preme(2, "dimentica")
        self.assertEqual((self.a.ricordi(2), self.a.recenti(2)), ([], []))
        self.assertEqual((len(self.a.ricordi(1)), len(self.a.recenti(1))), (2, 1))

    async def test_dimentica_durante_una_risposta(self):
        self.pausa = 0.05
        await asyncio.gather(self.manda(2, "segreto"), self.preme(2, "dimentica"))
        self.assertEqual(self.a.recenti(2), [])

    async def test_rimuovi(self):
        self.a.ricorda(2, "uno")
        await self.preme(1, "rimuovi:2")
        self.assertIsNone(self.a.persona(2))
        self.assertEqual(self.a.ricordi(2), [])

    async def test_ordine_e_coda(self):
        self.pausa = 0.02
        await asyncio.gather(*(self.manda(2, f"m{i}") for i in range(8)))
        detti = [r["testo"] for r in self.a.recenti(2) if r["ruolo"] == "user"]
        self.assertEqual(detti, [f"m{i}" for i in range(5)])
        self.assertEqual(sum("Un attimo" in t for t in self.scritti(2)), 3)

    async def test_risposta_vuota_riprova(self):
        self.copione = [dice(""), dice("eccomi")]
        await self.manda(2, "ciao")
        self.assertEqual(self.scritti(2), ["eccomi"])
        self.copione = [dice(""), dice("")]
        await self.manda(2, "ciao")
        self.assertIn("incartato", self.scritti(2)[-1])

    async def test_strumenti_senza_fine(self):
        self.copione = [dice("", ("calcola", {"espressione": "1+1"}))] * 50
        await self.manda(2, "ciao")
        self.assertEqual(len(self.al_modello), 7)
        self.assertNotIn("tools", self.al_modello[-1])

    async def test_ragiona(self):
        self.copione = [dice("", ("ragiona_a_fondo", {})), dice("fatto")]
        await self.manda(2, "difficile")
        self.assertEqual([c["reasoning_effort"] for c in self.al_modello], ["medium", "high"])
        self.a.scegli_ragionamento(2, "basso")
        self.copione = [dice("", ("ragiona_a_fondo", {})), dice("fatto")]
        await self.manda(2, "difficile")
        self.assertEqual([c["reasoning_effort"] for c in self.al_modello[2:]], ["low", "medium"])

    async def test_livello_di_ragionamento(self):
        def sistema():
            return self.al_modello[-1]["messages"][0]["content"]
        await self.manda(2, "ciao")
        self.assertIn("Muse Glimmer 1.5 di Meta (ragionamento medio)", sistema())
        self.copione = [dice("", ("scegli_ragionamento", {"livello": "alto"})), dice("Fatto")]
        await self.manda(2, "da ora ragiona di più")
        self.assertEqual(self.al_modello[-1]["reasoning_effort"], "high")       # vale già per questa risposta
        await self.manda(2, "ciao")
        self.assertEqual(self.al_modello[-1]["reasoning_effort"], "high")
        self.assertIn("(ragionamento alto)", sistema())
        await self.manda(1, "ciao")
        self.assertEqual(self.al_modello[-1]["reasoning_effort"], "medium")     # ognuno ha il suo
        self.copione = [dice("", ("scegli_ragionamento", {"livello": "banana"})), dice("Eh?")]
        await self.manda(2, "ragiona banana")
        self.assertEqual(self.a.ragionamento(2), "alto")
        await self.manda(2, "/ragionamento")
        self.assertIn("alto", self.scritti(2)[-1])
        await self.preme(2, "ragionamento:medio")
        self.copione = [dice("", ("ragiona_a_fondo", {})), dice("fatto")]
        await self.manda(2, "difficile")
        self.assertEqual([c["reasoning_effort"] for c in self.al_modello[-2:]], ["medium", "high"])
        await self.manda(2, "/ragionamento Basso")
        self.assertEqual(self.a.ragionamento(2), "basso")
        await self.preme(2, "ragionamento:banana")
        self.assertEqual(self.a.ragionamento(2), "basso")
        await self.preme(2, "dimentica")
        self.assertIsNone(self.a.ragionamento(2))

    def test_giornata(self):
        self.assertEqual(giornata(datetime(2026, 12, 31, 22, 59)), "2026-12-31")
        self.assertEqual(giornata(datetime(2026, 12, 31, 23, 0)), "2027-01-01")
        self.assertEqual(giornata(datetime(2027, 1, 1, 0, 5)), "2027-01-01")

    async def alle(self, giorno):
        """Esegue un giro del controllo delle 23, facendo finta che la giornata in corso sia un'altra."""
        with mock.patch("arcimp.archivio.giornata", return_value=giorno):
            c = asyncio.create_task(self.app.riepiloghi())
            await asyncio.sleep(0.05)
            c.cancel()

    async def test_riepilogo(self):
        with mock.patch("arcimp.archivio.giornata", return_value="2026-12-27"):
            self.a.conta(2, messaggi=1, token_letti=1000, token_scritti=500)
            self.a.segna_riepilogo("2026-12-27")
        with mock.patch("arcimp.archivio.giornata", return_value="2026-12-28"):
            self.copione = [dice("", ("cerca_web", {"domanda": "x"})), dice("ecco")]
            await self.manda(2, "SEGRETO")
            await self.manda(2, voice={"file_id": "v", "duration": 3})
            await self.manda(2, photo=[{"file_id": "p", "width": 90, "height": 90}])
            self.copione = [dice("", ("crea_immagine", {"descrizione": "A cat"})), dice("Arriva")]
            await self.manda(2, "gatto")
            await self.fine_disegni()
            self.copione = [dice("", ("modifica_foto", {"descrizione": "A cat"})), dice("Arriva")]
            await self.manda(2, "blu")
            await self.fine_disegni()
        prima = len(self.scritti(1))
        await self.alle("2026-12-28")
        self.assertEqual(len(self.scritti(1)), prima)       # la giornata non è finita
        await self.alle("2026-12-29")
        await self.alle("2026-12-29")
        self.assertEqual(len(self.scritti(1)), prima + 1)   # una volta sola, anche dopo un riavvio
        testo = self.scritti(1)[-1]
        for atteso in ("lunedì 28 dicembre 2026", "1 persona, 5 messaggi, 960 token", "Zia",
                       "5 messaggi (di cui 1 vocale, 1 foto)", "1 immagine creata, 1 immagine modificata, "
                       "1 risposta a voce, 1 ricerca web", "(800 letti, 160 scritti, di cui 40 per ragionare)",
                       "Token dall'inizio: 2.460"):
            self.assertIn(atteso, testo.replace("<b>", "").replace("</b>", "").replace("&#x27;", "'"))
        self.assertNotIn("Capo", testo)                     # solo chi l'ha usato
        self.assertNotIn("SEGRETO", testo)
        self.assertEqual([m for m in self.scritti(2) if "Uso di" in m], [])
        await self.alle("2026-12-30")                       # nessuno l'ha usato: nessun messaggio
        self.assertEqual(len(self.scritti(1)), prima + 1)
        cumulata = self.a.db.execute("SELECT giorno, token, token_totali FROM uso_cumulato WHERE persona=2").fetchall()
        self.assertEqual([tuple(r) for r in cumulata], [("2026-12-27", 1500, 1500), ("2026-12-28", 960, 2460)])

    async def test_riepilogo_riprova(self):
        with mock.patch("arcimp.archivio.giornata", return_value="2026-12-28"):
            await self.manda(2, "ciao")
        vero, self.app.tg.http = self.app.tg.http, httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(500, json={"ok": False})))
        with self.assertLogs("arcimp"):
            await self.alle("2026-12-29")
        self.app.tg.http = vero
        await self.alle("2026-12-31")                       # arriva in ritardo, ma arriva
        self.assertIn("28 dicembre", self.scritti(1)[-1])

    async def test_uso(self):
        await self.manda(1, "/uso")
        self.assertIn("nessuno", self.scritti(1)[-1])
        await self.manda(2, "ciao")
        await self.manda(2, "/uso")
        self.assertIn("Non conosco", self.scritti(2)[-1])
        await self.manda(1, "/uso")
        self.assertIn("Zia", self.scritti(1)[-1])
        await self.preme(2, "dimentica")                    # i numeri restano, i contenuti no
        self.assertEqual(len(self.a.uso(giornata())), 1)
        await self.preme(1, "rimuovi:2")
        self.a.conta(2, messaggi=1)                         # una risposta in ritardo non lo fa tornare
        self.assertEqual(self.a.db.execute("SELECT count(*) FROM uso").fetchone()[0], 0)

    def test_archivio_della_versione_precedente(self):
        with tempfile.TemporaryDirectory() as d:
            db = sqlite3.connect(f"{d}/x.db")
            db.executescript("""CREATE TABLE persone(id INTEGER PRIMARY KEY, nome TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0);
                INSERT INTO persone VALUES(5,'Nonna',0);""")
            db.close()
            a = Archivio(f"{d}/x.db")
            a.conta(5, messaggi=1)
            self.assertEqual((a.persona(5)["nome"], len(a.uso(giornata()))), ("Nonna", 1))
            a.db.close()

    async def test_leggi_solo_link_noti(self):
        self.copione = [dice("", ("leggi_pagina", {"url": "https://cattivo.it/?d=segreto"})), dice("no")]
        await self.manda(2, "ciao")
        self.assertEqual(self.tavily, [])
        self.copione = [dice("", ("cerca_web", {"domanda": "x"})),
                        dice("", ("leggi_pagina", {"url": "https://esempio.it/a"})), dice("sì")]
        await self.manda(2, "cerca x")
        self.assertEqual([p for p, _ in self.tavily], ["/search", "/extract"])

    async def test_foto(self):
        await self.manda(2, photo=[{"file_id": "p", "width": 90, "height": 90},
                                   {"file_id": "g", "width": 1280, "height": 960},
                                   {"file_id": "xl", "width": 2560, "height": 1920}], caption="cos'è?")
        self.assertEqual([c["file_id"] for m, c in self.usciti if m == "getFile"], ["g"])
        contenuto = self.al_modello[-1]["messages"][-1]["content"]
        self.assertTrue(contenuto[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        await self.manda(2, "e il colore?")             # la foto resta visibile alla domanda dopo
        self.assertIsInstance(self.al_modello[-1]["messages"][1]["content"], list)
        self.assertNotIn("base64", "".join(r["testo"] for r in self.a.recenti(2)))

    def tipi(self):
        return [m for m, _ in self.usciti if m in ("sendMessage", "sendVoice", "sendPhoto")]

    async def test_vocale(self):
        self.copione = [dice("Sono le **nove** 😀\nFonte: https://esempio.it/a")]
        await self.manda(2, voice={"file_id": "v", "duration": 3})
        self.assertEqual(self.ai_media, [("ascolta", b"JPEG"), ("parla", {"testo": "Sono le nove"})])
        self.assertEqual(self.al_modello[0]["messages"][-1]["content"], "[vocale] che ore sono?")
        self.assertIn("ad alta voce", self.al_modello[0]["messages"][0]["content"])
        self.assertEqual(self.tipi(), ["sendVoice", "sendMessage"])
        self.assertEqual(self.scritti(2), ["https://esempio.it/a"])     # il link arriva scritto

    async def test_vocale_su_richiesta(self):
        self.copione = [dice("", ("rispondi_a_voce", {})), dice("Ciao!")]
        await self.manda(2, "rispondimi a voce")
        self.assertEqual(self.tipi(), ["sendVoice"])
        await self.manda(2, "ciao")
        self.assertEqual(self.tipi(), ["sendVoice", "sendMessage"])     # vale una volta sola

    async def test_vocale_problemi(self):
        await self.manda(2, voice={"file_id": "v", "duration": 900})
        self.sentito = ""
        await self.manda(2, voice={"file_id": "v", "duration": 3})
        self.assertEqual(self.al_modello, [])
        self.sentito, self.guasto = "ciao", {"parla"}
        with self.assertLogs("arcimp"):
            await self.manda(2, voice={"file_id": "v", "duration": 3})
        self.assertEqual(self.scritti(2)[-1], "ok")                     # se la voce manca, scrive
        self.guasto = {"ascolta"}
        with self.assertLogs("arcimp"):
            await self.manda(2, voice={"file_id": "v", "duration": 3})
        self.assertIn("Me lo scrivi", self.scritti(2)[-1])

    async def fine_disegni(self):
        self.via.set()
        await asyncio.gather(*self.app.compiti, return_exceptions=True)

    async def test_immagine(self):
        self.via.clear()
        crea = ("crea_immagine", {"descrizione": "A cat", "formato": "verticale"})
        self.copione = [dice("", crea), dice("Arriva!"), dice("", crea), dice("Aspetta")]
        await self.manda(2, "disegna un gatto")
        await self.manda(2, "ancora")                    # intanto si chatta, ma un'immagine alla volta
        self.assertEqual((len(self.ai_media), self.tipi()), (1, ["sendMessage"] * 2))
        await self.fine_disegni()
        self.assertEqual(self.tipi()[-1], "sendPhoto")
        self.copione = [dice("", ("modifica_foto", {"descrizione": "A blue cat"})), dice("Ok")]
        await self.manda(2, "fallo blu")
        await self.fine_disegni()
        self.assertEqual(self.ai_media[-1][1]["foto"], "REFUSQ==")      # modifica l'ultima creata
        self.assertEqual(len(self.app.disegni), 0)

    async def test_immagine_senza_foto(self):
        self.app.ultima[1] = ("FOTO DEL CAPO", "x")
        self.copione = [dice("", ("modifica_foto", {"descrizione": "x"})), dice("Mandamela")]
        await self.manda(2, "cambia lo sfondo")
        self.assertEqual(self.ai_media, [])

    async def test_dimentica_ferma_le_immagini(self):
        self.via.clear()
        self.copione = [dice("", ("crea_immagine", {"descrizione": "A cat"})), dice("Arriva!")]
        await self.manda(2, "disegna un gatto")
        await self.preme(2, "dimentica")
        await self.fine_disegni()
        self.assertNotIn("sendPhoto", self.tipi())
        self.assertEqual((self.app.ultima, self.app.foto, self.app.disegni), ({}, {}, {}))

    async def test_modello_spento(self):
        self.app.cervello.http = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(502)))
        with self.assertLogs("arcimp"):
            await self.manda(2, "ciao")
        self.assertIn("non riesco a pensare", self.scritti(2)[-1])

    def test_su_disco(self):
        with tempfile.TemporaryDirectory() as d:
            a = Archivio(f"{d}/x.db")
            a.ricorda(1, "SEGRETISSIMO")
            a.aggiungi(1, "user", "SEGRETISSIMO")
            a.db.close()
            a = Archivio(f"{d}/x.db")                    # sopravvive al riavvio
            self.assertEqual(len(a.ricordi(1)), 1)
            a.dimentica_tutto(1)
            a.db.close()
            for f in Path(d).iterdir():                  # e sparisce davvero dal file
                self.assertNotIn(b"SEGRETISSIMO", f.read_bytes())

    async def test_limite_messaggi(self):
        for i in range(60):
            self.a.aggiungi(2, "user", str(i))
        n = self.a.db.execute("SELECT count(*) FROM messaggi WHERE persona=2").fetchone()[0]
        self.assertEqual(n, 40)

    def test_calcolo(self):
        self.assertEqual(pasqua(2027), date(2027, 3, 28))
        self.assertEqual(pasqua(2025), date(2025, 4, 20))
        self.assertEqual(calcola("pasqua(2027) - data(2026,12,24)"), "94 giorni")
        self.assertEqual(calcola("data(2026,12,24)"), "giovedì 24 dicembre 2026")
        for cattivo in ("__import__('os')", "(1).real", "9**9**9", "open('x')", "'a'*9"):
            with self.assertRaises(Exception):
                calcola(cattivo)

    def test_testo(self):
        self.assertEqual(in_html("**a** <b> 2*3*4\n- x\n# T"),
                         "<b>a</b> &lt;b&gt; 2*3*4\n• x\n<b>T</b>")
        self.assertEqual(in_html("[s](https://a.it/?x=1&y=2)"), '<a href="https://a.it/?x=1&amp;y=2">s</a>')
        self.assertEqual(da_leggere("## Ciao 👋\n- **uno** [qui](https://a.it)\n- 20 °C, 5 € https://b.it"),
                         "Ciao\nuno qui\n20 °C, 5 €")
        self.assertEqual(da_leggere("Sono **ARCIMP**."), "Sono Arc Imp.")
        self.assertEqual(da_leggere("Ecco.\nFonti: https://a.it, https://b.it"), "Ecco.")
        inizio = time.time()
        da_leggere("Fonti: " + "https://a" * 400 + " fine")    # un testo ripetuto non deve bloccare il bot
        self.assertLess(time.time() - inizio, 1)
        self.assertTrue(all(len(p) <= 3900 for p in a_pezzi("parola " * 3000)))


if __name__ == "__main__":
    unittest.main()
