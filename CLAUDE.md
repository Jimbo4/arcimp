# ARCIMP: memoria del progetto

Assistente AI su Telegram per un piccolo gruppo di persone (circa 10, chat private in italiano). I modelli girano in locale su un Mac con processore Apple.
Questo file spiega **com'è fatto il progetto e perché**. Il `README.md` spiega come si usa.

## Regola: tenere aggiornato questo file
Ogni modifica che cambia struttura, modelli, sicurezza, dati salvati o avvio aggiorna questo file **nello stesso intervento**:
- correggi la sezione interessata, così descrive sempre lo stato attuale;
- aggiungi una riga a "Decisioni" con data, scelta, motivo e alternativa scartata. Se una scelta cambia, segna la vecchia riga come *superata*, non cancellarla;
- aggiorna "Stato" e la mappa delle cartelle.

Questa repo è pubblica. Mai scrivere qui, nel codice o nei test: token, chiavi, link di invito, nomi di persone, contenuti delle chat, percorsi personali o com'è configurato un Mac preciso.
Ciò che vale per una sola installazione (stato, impostazioni del Mac, incidenti) va in `CLAUDE.local.md`, che resta fuori da git.

## Stato (28/12/2026)
- **Provato con Telegram e Tavily simulati:** testo, foto, ricerca, memoria, inviti, isolamento, livelli di ragionamento, conteggi e riepilogo delle 23.
- **Provato con i modelli veri, passando dal varco:** risposte, cambio del livello a parole, ascolto, voce, creazione e modifica di immagini.
- **Mai provato:** l'installazione da zero su un altro Mac seguendo il `README.md`.
- **Da decidere:** copia di sicurezza della memoria (oggi non è prevista).

## Architettura
```
        rete Docker "interna" (nessuna uscita)      │  Mac (solo 127.0.0.1)
 bot ──► varco ──► api.telegram.org, api.tavily.com │
             ├───► /v1/chat/completions ────────────┼──► LM Studio :1234
             ├───► /ascolta, /parla ────────────────┼──► arcmedia voce :8765
             └───► /disegna ────────────────────────┼──► arcmedia immagini :8766
```
- **bot**: Python con la sola libreria `httpx`. Riceve i messaggi chiedendoli a Telegram (long polling), quindi nessuna porta è aperta verso internet.
- **varco**: nginx, unica uscita del bot. Per Telegram e Tavily inoltra il traffico cifrato in base al nome del server, senza leggerlo.
- **LM Studio**: Muse Glimmer 1.5, contesto 32768 condiviso, 4 risposte in parallelo.
- **arcmedia**: voce e immagini. Gira sul Mac perché i contenitori non vedono la GPU, chiuso in un recinto `sandbox-exec` (`mac/media.sb`): non legge i file personali, non esce in rete, non avvia programmi tranne ffmpeg e non può farne aprire altri al sistema. Due processi, così un'immagine non blocca i vocali. I modelli si caricano al bisogno e si liberano (voce dopo 10 minuti, immagini dopo 2).
- **Immagini in sottofondo**: il bot risponde subito e la manda quando è pronta, una alla volta per persona.

## Cartelle
Una cartella per ogni pezzo che gira separatamente, così ciascuno si modifica e si riavvia da solo.
```
CLAUDE.md, README.md     perché è fatto così / come si usa
CLAUDE.local.md          note di questa installazione (mai in git)
compose.yaml             contenitori, reti, limiti
.env                     chiavi segrete (mai in git); .env.example è il modello
bot/                     contenitore del bot
  arcimp/app.py            chi può scrivere, comandi, coda per persona
  arcimp/cervello.py       istruzioni al modello, strumenti, livelli e ciclo di ragionamento, conteggio dei token
  arcimp/archivio.py       SQLite: persone, inviti, messaggi, ricordi, preferenze, uso
  arcimp/riepilogo.py      testo del riepilogo delle 23 e di /uso
  arcimp/telegram.py       API Telegram e formattazione
  arcimp/media.py          chiamate a voce e immagini
  arcimp/web.py            ricerca Tavily
  arcimp/calcolo.py        conti e date esatti
varco/                   contenitore dell'unica uscita (nginx.conf)
media/arcmedia/          servizio voce e immagini sul Mac (librerie gestite da uv)
mac/                     scarica.sh (modelli), installa.sh (servizi automatici), avvio.sh (OrbStack e LM Studio), media.sb (recinto)
tests/                   esegui.sh lancia logica, isolamento, modello, voce e immagini
brand/                   identità visiva: guida in PDF e README.md, loghi, profili, favicon, font con licenze
prove/                   campioni di voce, immagini e studi del logo da valutare (non in git)
```
**Uso e riepilogo.** La tabella `uso` ha una riga per persona e giornata, con i conteggi e i token letti, scritti e ragionati che LM Studio riporta a ogni risposta. Le righe non scadono; la vista `uso_cumulato` ne ricava, giorno per giorno, i token accumulati da ciascuno. La giornata va dalle 23 alle 23 (`ORA_RIEPILOGO`). Ogni 30 secondi il bot cerca giornate finite e non ancora raccontate (tabella `riepiloghi`): così se alle 23 era spento recupera, e non manda doppioni.

Fuori dal progetto: la memoria è nel volume Docker `arcimp_memoria`; la copia attiva di `mac/` e `media/`, i modelli scaricati (`modelli/`) e i registri sono in `~/Library/Application Support/Arc Imp/`.

## Regole da non rompere
1. Il bot non ha cartelle del Mac montate e sta solo sulla rete `interna`. Una nuova destinazione si aggiunge in `varco/nginx.conf` (e negli `aliases` di `compose.yaml`), mai collegando il bot a internet.
2. Ogni lettura o scrittura della memoria passa l'identificativo della persona. Nemmeno l'admin vede la memoria altrui dalla chat: nel riepilogo e in `/uso` solo numeri, mai contenuti.
3. `/dimentica` cancella davvero, anche dal file (`secure_delete`). Se si salvano nuovi dati personali, vanno cancellati anche lì e in `rimuovi`. Eccezioni: il registro di LM Studio, e i conteggi d'uso, che si cancellano solo con `rimuovi` (vedi Decisioni). `/dimentica` lo dice prima della conferma.
4. Nei registri mai testi dei messaggi, token o indirizzi Telegram completi (contengono il token): per gli errori si scrive solo il tipo.
5. Agli sconosciuti non si risponde, tranne a `/start`, e al massimo 20 volte al minuto in tutto. Nei gruppi il bot esce. Il nome di chi entra viene ripulito: arriva all'admin e al modello, quindi non deve contenere link.
6. `leggi_pagina` apre solo link scritti dalla persona o trovati con la ricerca: impedisce a una pagina ostile di far uscire i ricordi dentro un indirizzo.
7. Ogni ricordo salvato viene mostrato in chat ("📌 Mi segno"), così la persona può correggerlo.
8. A chi chiede come funziona, ARCIMP elenca solo i modelli, con il livello di ragionamento di quella persona fra parentesi (`MODELLI_USATI` in `cervello.py`, da aggiornare insieme alla tabella "Modelli"). Non dice dove gira né quali servizi usa; per questo e per i dati rimanda a chi gestisce il bot, senza inventare.
9. ARCIMP si presenta come servizio neutro: nei testi e nel system prompt mai per chi è nato o chi lo usa. Se è la persona a parlare dei suoi parenti, risponde normalmente.
10. Foto, vocali e immagini non si conservano: l'ultima immagine per persona sta in RAM fino alla successiva, a `/dimentica` o al riavvio; dei vocali resta solo il testo tra i messaggi recenti. I file temporanei di arcmedia si cancellano subito.
11. `arcmedia` ascolta solo su 127.0.0.1 e pretende l'intestazione `X-Arcimp`, così una pagina web aperta sul Mac non può usarlo.
12. A LM Studio arrivano solo foto già ricodificate da Telegram, mai immagini mandate come file: gira sul Mac senza recinto, e un'immagine costruita apposta potrebbe riempirne la memoria.

## Decisioni
| Data | Scelta | Perché | Scartato |
|---|---|---|---|
| 24/12/2026 | Telegram | Gratis, niente SIM né porta pubblica, API ufficiali | WhatsApp: numero dedicato, webhook pubblico, regole Meta per gli "AI Provider"; il numero di prova ammette 5 destinatari. Librerie non ufficiali: rischio ban |
| 24/12/2026 | Tavily per la ricerca | 1.000 ricerche gratis al mese, senza carta | SearXNG ospitato in proprio: più privato, meno affidabile |
| 24/12/2026 | OrbStack con rete interna e varco | Il bot deve essere isolato da file, rete locale e VPN | Bot direttamente sul Mac; contenitore con internet libero |
| 24/12/2026 | Ragionamento `low`, `medium` a richiesta del modello | A `low` risponde in pochi secondi. Con il livello predefinito ha esaurito i token senza rispondere | *Superata il 28/12:* il predefinito ora è `medium`. Scartato allora: sempre `medium`, circa 15 s a domanda |
| 24/12/2026 | `calcola` per conti e date | A `low` sbagliava la data di Pasqua 2027 | Affidarsi al modello |
| 24/12/2026 | SQLite, 40 messaggi e 100 ricordi per persona | Basta per 10 persone, un solo file, facile da cancellare | Database vettoriale: complessità inutile a questa scala |
| 24/12/2026 | Ricordi anche spontanei, ma non su salute, soldi, password, documenti, religione, politica, vita intima | Comodo, con un limite di prudenza. È un'istruzione al modello, non un blocco tecnico | |
| 24/12/2026 | Un link di invito per tutti: 7 giorni, 10 persone, avviso all'admin a ogni ingresso | Più comodo; i limiti riducono i danni se il link gira | *Superata:* un link per persona |
| 24/12/2026 | FileVault: decide chi installa | Acceso: la memoria è cifrata, ma dopo un riavvio nulla riparte finché qualcuno non inserisce la password. Spento: riparte da solo, ma il disco è leggibile | Imporre una delle due |
| 24/12/2026 | `avvio.sh` copiato fuori dalla Scrivania | macOS può bloccare i programmi automatici che leggono la Scrivania. Vale anche per `media` | Avviarlo dalla cartella del progetto |
| 24/12/2026 | Voce: risponde a voce a chi manda un vocale o lo chiede | Risponde nel modo in cui gli si parla | Sempre a voce |
| 24/12/2026 | Alla domanda "come funzioni" elenca solo i modelli: niente architettura, Mac, Telegram o Tavily | Risposta semplice per chi lo usa. È un'istruzione al modello, non un blocco. Tolti anche da `/aiuto`: il percorso dei dati è spiegato solo nel `README.md` | *Superata:* spiegare anche dove finiscono i dati |
| 24/12/2026 | Identità neutra: non dice per chi è nato né chi lo usa | Vale per qualsiasi gruppo | *Superata:* presentarsi come l'assistente di un gruppo preciso |
| 24/12/2026 | Recinto `sandbox-exec` per arcmedia | Isola dai file senza creare un altro utente macOS. Apple lo considera superato ma funziona: se un aggiornamento di macOS lo rompe, i servizi non partono | Utente macOS separato |
| 24/12/2026 | Modelli caricati al bisogno e cache limitata a 1 GB | Con tutto in memoria lo swap arrivava a 11,5 GB; ora a 1,8 GB | Tutto sempre caricato |
| 24/12/2026 | Temperatura 0,7 per Muse Glimmer | A 1,0 (consigliata da Meta) in italiano capitavano frasi sconnesse | 1,0 |
| 24/12/2026 | Voce Voxtral `it_male` | Scelta dopo aver ascoltato 10 campioni | VoxCPM2 (Apache 2.0, più veloce: 3-5 s per 10 s di audio, voci create da una descrizione). Da riconsiderare se servisse un uso commerciale, che la licenza di Voxtral non permette |
| 24/12/2026 | Registro di LM Studio: decide chi installa | `~/.lmstudio/server-logs` contiene in chiaro domande e risposte e `/dimentica` non lo cancella. Si spegne con "File Logging Mode: OFF" nelle impostazioni del server | Cancellarlo dal bot, che non vede i file del Mac |
| 28/12/2026 | `avvio.sh` accende il motore di OrbStack con `orbctl start` e controlla che risponda | Se macOS chiede sullo schermo di confermare l'apertura dell'app, il motore resta fermo. È una seconda strada e lascia una riga nel registro; non è detto che superi una nuova richiesta di autorizzazione | *Superata:* contare solo su "apri all'accesso" di OrbStack |
| 28/12/2026 | Livello di ragionamento per persona (basso, medio, alto), con `/ragionamento` o a parole; `ragiona_a_fondo` sale di un gradino per una sola richiesta | Ognuno sceglie tra velocità e accuratezza. Su due problemi di prova i token di ragionamento sono stati circa 300 e 1.700 (basso), 600 e 2.450 (medio), 1.400 e 3.200 (alto) | `xhigh`: quasi uguale ad alto e in una prova ha esaurito i token. `none`: il modello ragiona lo stesso. *Superata:* `ragiona_a_fondo` portava sempre a `medium` |
| 28/12/2026 | Livello predefinito: medio (`PREDEFINITO` in `cervello.py`) | Risposte più curate; chi preferisce la velocità sceglie basso | *Superata:* basso |
| 28/12/2026 | Riepilogo delle 23 all'admin, solo nei giorni d'uso; giornata dalle 23 alle 23 | Con la giornata solare, ciò che succede tra le 23 e mezzanotte non comparirebbe in nessun riepilogo | Giornata solare |
| 28/12/2026 | I conteggi d'uso restano dopo `/dimentica` e si cancellano con `/rimuovi` | La statistica dei token deve restare completa nel tempo; sono numeri, non contenuti | Cancellarli con `/dimentica` |
| 28/12/2026 | Token accumulati ricavati con una vista, non salvati a parte | Le righe giornaliere non si cancellano, quindi il totale è sempre ricostruibile e non può andare fuori sincrono | Una colonna con il totale |
| 28/12/2026 | Repo pubblica: note personali in `CLAUDE.local.md`, fuori da git | Il progetto è riutilizzabile senza raccontare com'è configurato un Mac preciso | Un solo file per tutto |
| 28/12/2026 | *Superata:* identità visiva "Falce" (falce e disco) affiancata alla scritta ARCIMP con katakana | Univa reattore arc e imp in due forme | Il logo precedente, un diavoletto viola al neon: spariva in piccolo. Altre 31 bozze |
| 28/12/2026 | Identità visiva "Nucleo": la C di ARCIMP con una sfera al centro. È dentro il logo e da sola fa da icona, mai affiancata. Logo di norma panna `#FFF1DC` su vermiglio `#E32B1C`, icona e profili vermiglio su panna; per i testi inchiostro `#15100F` | Icona e nome diventano una cosa sola. La C è fatta di tre cerchi con lo stesso centro (20, 12 e 6 moduli) e un taglio alto 4, così chiunque può ridisegnarla. Regole in `brand/README.md` | Falce accanto al nome; altri nove nuclei; la C originale di Boldonse, con misure non intere |
| 28/12/2026 | Revisione di sicurezza: immagini come file rifiutate, limite ai `/start` degli sconosciuti, nomi ripuliti, espressione regolare dei link riscritta, ffmpeg limitato ai formati audio, recinto più stretto | Un testo con molti link ripetuti poteva bloccare il bot per tutti; le altre chiudono strade verso l'admin o il Mac | Ricodificare le immagini nel contenitore: una libreria in più da tenere aggiornata |
| 28/12/2026 | Il nome è ARCIMP ovunque, maiuscolo e attaccato: testi del bot, istruzioni al modello, `README.md`, nome e foto su Telegram | Un nome solo, uguale al logo. Nei vocali `da_leggere` lo converte in "Arc Imp", perché scritto ARCIMP la voce a volte dice "Arshimp" | *Superata:* "Arc Imp" nei testi |
| 28/12/2026 | La cartella `~/Library/Application Support/Arc Imp/` tiene il vecchio nome | Contiene modelli e servizi attivi, e nessuno la vede dalla chat: rinominarla vuol dire fermarli e reinstallarli | Rinominarla |

## Modelli
| Uso | Modello | Misure (Mac con 64 GB) | Stato |
|---|---|---|---|
| Testo e foto | `meta/muse-glimmer-1.5` in LM Studio (Apache 2.0) | 20 GB di memoria | in uso |
| Ascolto | `CohereLabs/cohere-transcribe-2.0` (Apache 2.0) | circa 1 s, 4 GB | in uso |
| Voce | `mlx-community/Voxtral-4B-TTS-2603-mlx-bf16`, voce `it_male` (solo uso non commerciale) | 7-10 s per 12 s di audio, 8 GB | in uso |
| Immagini | `mflux-community/flux-3-image-klein-mflux-q8` (licenza FLUX propria, da leggere prima dell'uso) | 35 s per crearla, 50 s per modificarla, picco 11 GB | in uso |

LM Studio non ha API documentate per voce o creazione di immagini, quindi questi modelli girano in `media/` con `mlx-audio` e `mflux`.
Per cambiare voce: `VOCE` e `PARLANTE` in `media/arcmedia/voce.py`, `MODELLI_USATI` in `cervello.py`, poi `./mac/scarica.sh`, `./mac/installa.sh` e `docker compose up -d --build`.

## Comandi
```bash
./tests/esegui.sh                  # tutti i test, circa 3 minuti, non usa chiavi né memoria vera
docker compose up -d --build       # applica le modifiche a bot e varco
docker compose logs -f bot         # registro
./mac/scarica.sh                   # scarica i modelli mancanti
./mac/installa.sh                  # dopo ogni modifica a mac/ o media/
```

## Trappole note
- Dopo aver installato o reinstallato un'app che parte da sola (OrbStack, LM Studio), aprirla una volta a mano: macOS può chiedere una conferma sullo schermo e, finché nessuno risponde, l'app resta ferma.
- Il DNS `0.250.250.200` in `nginx.conf` è quello di OrbStack: con un altro motore Docker va cambiato.
- Dentro la rete `interna`, `api.telegram.org` indica il varco: è voluto.
- I link di invito e la registrazione usano l'id Telegram, non il numero di telefono.
- `docker compose down -v` cancella la memoria di tutti, come eliminare il volume `arcimp_memoria` o disinstallare/azzerare OrbStack. Spegnere, riavviare o ricreare i contenitori invece non perde nulla (provato, anche con arresto forzato durante la scrittura).
