# ARCIMP

<img src="brand/web/anteprima-github.png" alt="Logo ARCIMP" width="640">

Un assistente AI privato su Telegram, in italiano, per un piccolo gruppo di persone. I modelli girano in locale su un Mac con processore Apple.

- Chatta, capisce foto e vocali, risponde a voce, crea e modifica immagini.
- Cerca sul web quando serve e cita le fonti.
- Ricorda i fatti utili di ogni persona, con memorie separate.
- Entra solo chi ha un link di invito.
- Ogni persona sceglie quanto deve ragionare prima di rispondere.
- Ogni sera alle 23 chi lo gestisce riceve il riepilogo di chi l'ha usato e di quanti token ha consumato.

```
Telegram ⇄ varco ⇄ bot ⇄ varco ⇄ Mac: LM Studio (testo e foto), arcmedia (voce e immagini)
                    └── varco ⇄ Tavily (ricerca web)
```

- **bot**: in un contenitore, senza accesso ai file, alla rete locale o ai comandi del Mac.
- **varco**: l'unica uscita del bot. Lascia passare Telegram, Tavily e le sole funzioni dei modelli.
- **arcmedia**: voce e immagini. Gira sul Mac in un recinto che non vede i file personali né internet.
- **memoria**: nel volume Docker `arcimp_memoria`. Per persona: ultimi 40 messaggi, fino a 100 ricordi e i conteggi d'uso. Le foto non vengono salvate su disco. Le immagini vanno mandate come foto, non come file.

## Cosa serve

- Un Mac con processore Apple. Con tutti i modelli al lavoro insieme servono circa 43 GB di memoria: è stato provato con 64 GB.
- Circa 45 GB liberi sul disco per i modelli.
- [OrbStack](https://orbstack.dev) e [LM Studio](https://lmstudio.ai), aperti almeno una volta.
- `uv` e `ffmpeg`, con [Homebrew](https://brew.sh): `brew install uv ffmpeg`

## Prima accensione

1. Su Telegram apri **@BotFather**, invia `/newbot` e scegli nome e username (deve finire in `bot`). Ti dà un token.
2. Crea un account gratuito su <https://app.tavily.com> e copia la chiave API. È facoltativa: senza, la ricerca web è spenta.
3. Copia `.env.example` in `.env` e incolla le chiavi. Non condividerle con nessuno e non metterle in git.
4. In LM Studio scarica `meta/muse-glimmer-1.5`.
5. Scarica i modelli per voce e immagini (circa 21 GB): `./mac/scarica.sh`
6. Installa i servizi che girano sul Mac: `./mac/installa.sh`
7. Accendi il bot: `docker compose up -d --build`
8. Leggi il link da amministratore con `docker compose logs bot`, aprilo sul telefono e premi Avvia.
9. In chat usa `/invita` e inoltra il link a chi vuoi far entrare: vale per tutti.

## Comandi in chat

| Comando | Chi | Cosa fa |
|---|---|---|
| `/memoria` | tutti | elenca i propri ricordi |
| `/dimentica` | tutti | cancella ricordi, messaggi e preferenze, dopo conferma |
| `/dimentica 3` | tutti | cancella solo il ricordo 3 |
| `/ragionamento` | tutti | sceglie il livello: basso, medio o alto |
| `/invita` | admin | link di invito: 7 giorni, fino a 10 persone; annulla il precedente |
| `/invita stop` | admin | disattiva il link |
| `/utenti`, `/rimuovi 2` | admin | gestisce chi può scrivere |
| `/uso` | admin | chi l'ha usato nella giornata in corso, e quanto |

Il livello di ragionamento predefinito è medio. Si può cambiare anche a parole, per esempio "da ora ragiona di più". Resta valido per quella persona finché non lo cambia. Più è alto, più la risposta è accurata e lenta.

## Riepilogo delle 23

Se almeno una persona ha usato il bot, alle 23 chi lo gestisce riceve per ciascuna: messaggi, vocali, foto, immagini create e modificate, risposte a voce, ricerche web, token del giorno e token dall'inizio. Mai cosa ha scritto.

- La giornata va dalle 23 alle 23: ciò che succede dopo il riepilogo conta per il giorno dopo.
- Se alle 23 il bot è spento, il riepilogo arriva quando riparte.
- I comandi come `/aiuto` non contano come messaggi.
- I token sono quelli del modello di testo e foto, compresi quelli riletti a ogni passaggio (istruzioni, conversazione, risultati delle ricerche). I modelli di voce e immagini non ne riportano.

Per vedere lo storico giorno per giorno (giorno, nome, token del giorno, token accumulati):

```bash
docker compose exec bot python -c "import sqlite3; [print(*r, sep=';') for r in sqlite3.connect('file:/dati/arcimp.db?mode=ro', uri=True).execute('SELECT giorno, nome, token, token_totali FROM uso_cumulato JOIN persone ON id=persona ORDER BY giorno, nome')]"
```

## Gestione

- Spegnere: `docker compose down` (la memoria resta; con `-v` si cancella). Riaccendere: `docker compose up -d`
- Vedere cosa succede: `docker compose logs -f bot` (non contiene i messaggi)
- Test: `./tests/esegui.sh`
- All'accesso del Mac partono da soli OrbStack, LM Studio con il modello e arcmedia. Se qualcosa non va, i registri sono in `~/Library/Application Support/Arc Imp/`
- Togliere i servizi automatici: `./mac/installa.sh togli`
- Scelte tecniche e motivi: [CLAUDE.md](CLAUDE.md)

## Da sapere sulla privacy

- I messaggi passano dai server di Telegram e non sono cifrati end-to-end, come per ogni bot.
- Tavily riceve solo il testo delle ricerche e i link da leggere.
- La memoria non è cifrata dal bot: senza FileVault, chi ha accesso al Mac può leggerla.
- LM Studio può tenere un registro in chiaro delle conversazioni (`~/.lmstudio/server-logs`), che `/dimentica` non cancella. Si spegne dalle impostazioni del suo server.
- `/dimentica` non azzera i conteggi d'uso, e lo dice prima della conferma. Si cancellano quando la persona viene rimossa.

## Licenze dei modelli

Ogni modello ha la sua licenza, da controllare prima di un uso diverso da quello personale. La voce (Voxtral) non permette usi commerciali; quello delle immagini (FLUX) ha una licenza propria.
