"""Il messaggio con l'uso del giorno per chi gestisce il bot: solo conteggi, mai contenuti."""
from datetime import date

from .calcolo import in_parole


def _numero(n):
    return f"{n:,}".replace(",", ".")


def _quanti(n, uno, tanti):
    return f"{_numero(n)} {uno if n == 1 else tanti}" if n else ""


def _elenco(*voci):
    return ", ".join(filter(None, voci))


def _persona(r):
    ricevuti = _elenco(_quanti(r["vocali"], "vocale", "vocali"), _quanti(r["foto"], "foto", "foto"))
    messaggi = _quanti(r["messaggi"], "messaggio", "messaggi") or "0 messaggi"
    fatto = _elenco(
        _quanti(r["immagini_create"], "immagine creata", "immagini create"),
        _quanti(r["immagini_modificate"], "immagine modificata", "immagini modificate"),
        _quanti(r["risposte_voce"], "risposta a voce", "risposte a voce"),
        _quanti(r["ricerche"], "ricerca web", "ricerche web"),
        _quanti(r["pagine"], "pagina web letta", "pagine web lette"))
    return "\n".join(filter(None, [
        f"**{r['nome']}**",
        f"- {messaggi}" + (f" (di cui {ricevuti})" if ricevuti else ""),
        f"- {fatto}" if fatto else "",
        f"- Token: **{_numero(r['token_letti'] + r['token_scritti'])}** ({_numero(r['token_letti'])} letti, "
        f"{_numero(r['token_scritti'])} scritti, di cui {_numero(r['token_ragionati'])} per ragionare)",
        f"- Token dall'inizio: {_numero(r['token_totali'])}"]))


def scrivi_riepilogo(giorno, righe):
    totale = _elenco(_quanti(len(righe), "persona", "persone"),
                     _quanti(sum(r["messaggi"] for r in righe), "messaggio", "messaggi"),
                     f"{_numero(sum(r['token_letti'] + r['token_scritti'] for r in righe))} token")
    return "\n\n".join([f"📊 **Uso di {in_parole(date.fromisoformat(giorno))}**\n{totale}",
                        *(_persona(r) for r in righe)])
