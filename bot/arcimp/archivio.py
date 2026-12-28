"""Memoria su disco. Ogni lettura e scrittura è legata a una sola persona."""
import secrets
import sqlite3
import time
from datetime import datetime, timedelta

MAX_MESSAGGI = 40     # conservati per persona
MAX_RICORDI = 100
MAX_RICORDO = 300     # caratteri
DURATA_INVITO = 7 * 86400
POSTI_INVITO = 10      # persone che possono entrare con lo stesso link
ORA_RIEPILOGO = 23     # la giornata d'uso va dalle 23 alle 23, così il riepilogo non perde nulla

# Quanto ogni persona usa il bot. Solo numeri: nessun contenuto.
CONTEGGI = ("messaggi", "vocali", "foto", "risposte_voce", "immagini_create", "immagini_modificate",
            "ricerche", "pagine", "token_letti", "token_scritti", "token_ragionati")

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS persone(
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS messaggi(
  id INTEGER PRIMARY KEY AUTOINCREMENT, persona INTEGER NOT NULL, ruolo TEXT NOT NULL,
  testo TEXT NOT NULL, quando REAL NOT NULL);
CREATE INDEX IF NOT EXISTS messaggi_persona ON messaggi(persona, id);
CREATE TABLE IF NOT EXISTS ricordi(
  id INTEGER PRIMARY KEY AUTOINCREMENT, persona INTEGER NOT NULL, testo TEXT NOT NULL,
  quando REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ricordi_persona ON ricordi(persona, id);
CREATE TABLE IF NOT EXISTS inviti(
  codice TEXT PRIMARY KEY, admin INTEGER NOT NULL, scade REAL NOT NULL, posti INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS preferenze(persona INTEGER PRIMARY KEY, ragionamento TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS uso(
  giorno TEXT NOT NULL, persona INTEGER NOT NULL, {", ".join(f"{c} INTEGER NOT NULL DEFAULT 0" for c in CONTEGGI)},
  PRIMARY KEY(giorno, persona));
CREATE TABLE IF NOT EXISTS riepiloghi(giorno TEXT PRIMARY KEY);
CREATE VIEW IF NOT EXISTS uso_cumulato AS
  SELECT giorno, persona, token_letti + token_scritti AS token,
         SUM(token_letti + token_scritti) OVER (PARTITION BY persona ORDER BY giorno) AS token_totali
  FROM uso;
"""


def giornata(adesso=None):
    """La giornata d'uso in corso: dalle 23 in poi si conta già su quella dopo."""
    adesso = adesso or datetime.now()
    return (adesso.date() + timedelta(days=int(adesso.hour >= ORA_RIEPILOGO))).isoformat()


class Archivio:
    def __init__(self, percorso):
        self.db = sqlite3.connect(percorso, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        # Sovrascrive davvero i dati cancellati, senza lasciarne copie nei file di appoggio.
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("PRAGMA journal_mode=TRUNCATE")
        self.db.executescript(SCHEMA)

    # --- persone e inviti
    def persona(self, id):
        return self.db.execute("SELECT * FROM persone WHERE id=?", (id,)).fetchone()

    def persone(self):
        return self.db.execute("SELECT * FROM persone ORDER BY admin DESC, nome").fetchall()

    def crea_invito(self, admin=False):
        """Un nuovo link annulla il precedente. Quello da admin vale per una persona sola."""
        self.annulla_inviti(admin)
        codice = secrets.token_urlsafe(16)
        self.db.execute("INSERT INTO inviti VALUES(?,?,?,?)",
                        (codice, int(admin), time.time() + DURATA_INVITO, 1 if admin else POSTI_INVITO))
        return codice

    def annulla_inviti(self, admin=False):
        return self.db.execute("DELETE FROM inviti WHERE admin=?", (int(admin),)).rowcount > 0

    def usa_invito(self, codice, id, nome):
        """Registra la persona se il codice è valido e ha ancora posti."""
        self.db.execute("DELETE FROM inviti WHERE scade<? OR posti<1", (time.time(),))
        invito = self.db.execute("SELECT admin FROM inviti WHERE codice=?", (codice,)).fetchone()
        if not invito or self.persona(id):
            return False
        self.db.execute("INSERT INTO persone VALUES(?,?,?)", (id, nome, invito["admin"]))
        self.db.execute("UPDATE inviti SET posti=posti-1 WHERE codice=?", (codice,))
        return True

    def rimuovi(self, id):
        self.dimentica_tutto(id)
        self.db.execute("DELETE FROM uso WHERE persona=?", (id,))
        self.db.execute("DELETE FROM persone WHERE id=?", (id,))

    # --- conversazione
    def aggiungi(self, persona, ruolo, testo):
        id = self.db.execute("INSERT INTO messaggi(persona,ruolo,testo,quando) VALUES(?,?,?,?)",
                             (persona, ruolo, testo, time.time())).lastrowid
        self.db.execute(
            "DELETE FROM messaggi WHERE persona=? AND id NOT IN "
            "(SELECT id FROM messaggi WHERE persona=? ORDER BY id DESC LIMIT ?)",
            (persona, persona, MAX_MESSAGGI))
        return id

    def recenti(self, persona, quanti=24, caratteri=12000):
        righe = self.db.execute("SELECT * FROM messaggi WHERE persona=? ORDER BY id DESC LIMIT ?",
                                (persona, quanti)).fetchall()
        scelte = []
        for r in righe:
            caratteri -= len(r["testo"])
            if caratteri < 0 and scelte:
                break
            scelte.append(r)
        while scelte and scelte[-1]["ruolo"] != "user":
            scelte.pop()
        return scelte[::-1]

    # --- ricordi
    def ricordi(self, persona):
        return self.db.execute("SELECT * FROM ricordi WHERE persona=? ORDER BY id",
                               (persona,)).fetchall()

    def ricorda(self, persona, testo):
        """Restituisce il testo salvato, oppure None se era già noto o non c'è spazio."""
        testo = " ".join(str(testo).split())[:MAX_RICORDO]
        noti = [r["testo"].casefold() for r in self.ricordi(persona)]
        if not testo or testo.casefold() in noti or len(noti) >= MAX_RICORDI:
            return None
        self.db.execute("INSERT INTO ricordi(persona,testo,quando) VALUES(?,?,?)",
                        (persona, testo, time.time()))
        return testo

    def dimentica(self, persona, id):
        return self.db.execute("DELETE FROM ricordi WHERE persona=? AND id=?",
                               (persona, id)).rowcount > 0

    def dimentica_tutto(self, persona):
        """Cancella contenuti e preferenze. I conteggi d'uso restano finché la persona non viene rimossa."""
        self.db.execute("DELETE FROM preferenze WHERE persona=?", (persona,))
        self.db.execute("DELETE FROM messaggi WHERE persona=?", (persona,))
        self.db.execute("DELETE FROM ricordi WHERE persona=?", (persona,))

    # --- preferenze
    def ragionamento(self, persona):
        """Il livello scelto dalla persona, oppure None."""
        r = self.db.execute("SELECT ragionamento FROM preferenze WHERE persona=?", (persona,)).fetchone()
        return r and r["ragionamento"]

    def scegli_ragionamento(self, persona, livello):
        self.db.execute("INSERT OR REPLACE INTO preferenze(persona,ragionamento) VALUES(?,?)", (persona, livello))

    # --- uso
    def conta(self, persona, **quanti):
        """Aggiunge ai conteggi della giornata, per esempio conta(1, messaggi=1, foto=1)."""
        if not quanti.keys() <= set(CONTEGGI):
            raise ValueError("conteggio sconosciuto")
        self.db.execute(
            f"INSERT INTO uso(giorno,persona,{','.join(quanti)}) SELECT ?,?{',?' * len(quanti)} "
            "WHERE EXISTS(SELECT 1 FROM persone WHERE id=?) "   # chi è stato rimosso non torna nell'elenco
            f"ON CONFLICT(giorno,persona) DO UPDATE SET {','.join(f'{c}={c}+excluded.{c}' for c in quanti)}",
            (giornata(), persona, *map(int, quanti.values()), persona))

    def uso(self, giorno):
        """Una riga per persona, con i token accumulati dall'inizio fino a quel giorno."""
        return self.db.execute(
            "SELECT nome, uso.*, token_totali FROM uso JOIN persone ON persone.id=persona "
            "JOIN uso_cumulato USING(giorno, persona) WHERE giorno=? ORDER BY token DESC", (giorno,)).fetchall()

    def da_riepilogare(self):
        """Giornate finite, usate da qualcuno e non ancora raccontate a chi gestisce il bot."""
        return [r["giorno"] for r in self.db.execute(
            "SELECT DISTINCT giorno FROM uso WHERE giorno<? AND giorno NOT IN (SELECT giorno FROM riepiloghi) "
            "ORDER BY giorno", (giornata(),))]

    def segna_riepilogo(self, giorno):
        self.db.execute("INSERT OR IGNORE INTO riepiloghi VALUES(?)", (giorno,))
