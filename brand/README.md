# ARCIMP: brand identity

<img src="web/anteprima-github.png" alt="Logo ARCIMP color panna su vermiglio, con una sfera dentro la C e il katakana sotto" width="640">

Questa pagina riassume le regole. La guida completa, con disegni, esempi e storia del logo, è in [arcimp-brand-identity.pdf](arcimp-brand-identity.pdf).

## Quale file usare

| Ti serve per | File |
|---|---|
| Foto profilo di Telegram | [profilo/telegram-640.jpg](profilo/telegram-640.jpg) |
| Altri profili | `profilo/profilo-1-vermiglio-su-panna-quadrato.png` |
| Sfondo vermiglio | `loghi/logo/logo-panna.svg` |
| Sfondo chiaro o scuro | `loghi/logo/logo-vermiglio.svg` |
| Spazio molto basso | `loghi/nome/` |
| Solo la C con il nucleo | `loghi/icona/` |
| Stampa | la versione `.pdf` di ogni logo |
| Scheda del browser | `web/favicon.svg` e `web/favicon.ico` |
| Icona su telefono | `web/apple-touch-icon.png`, `web/icona-192.png`, `web/icona-512.png` |
| Anteprima su GitHub | `web/anteprima-github.png` (Settings → Social preview) |
| Anteprima dei link | `web/anteprima-social.png` |

## Cartelle

```
arcimp-brand-identity.pdf   guida completa
colori.css                  i tre colori come variabili CSS
loghi/                      ogni versione in SVG, PDF e PNG trasparente, nei tre colori
  logo/                       ARCIMP e katakana: la versione principale
  nome/                       solo ARCIMP
  icona/                      solo la C con il nucleo
profilo/                    sei combinazioni di colore, tonde e quadrate
web/                        favicon, icone per telefono, anteprime
font/                       Boldonse e Instrument Sans, con le licenze
```

I file si chiamano `versione-colore.formato`, per esempio `logo-panna.svg`. I profili si chiamano `colore-su-sfondo`.

## Il segno

Si chiama **Nucleo**: è la C di ARCIMP con una sfera al centro. Vive dentro il nome, e da sola diventa l'icona. Si può leggere in sette modi:

- **Nucleo:** l'energia sta al centro, e tutto il resto le gira intorno.
- **Reattore arc:** un anello acceso attorno alla sua fonte.
- **Tesoro:** le corna dell'imp proteggono quello che è prezioso.
- **Libertà:** il cerchio non è chiuso, dall'apertura si può sempre uscire.
- **Sicurezza:** l'accesso è uno solo, ed è ben definito.
- **Oni:** girata verso l'alto, la C diventa le corna del demone giapponese.
- **Occhio:** lo sguardo di un compagno, attento quando serve.

## Misure

Il modulo è un ventesimo dell'altezza della C: se la C è alta 200 pixel, un modulo vale 10 pixel. Bastano tre cerchi con **lo stesso centro** e un taglio.

| Passo | Misura in moduli |
|---|---|
| 1. Cerchio esterno | diametro 20 |
| 2. Cerchio interno, vuoto | diametro 12 |
| 3. Nucleo | diametro 6 |
| 4. Taglio orizzontale, dal centro verso destra | altezza 4, a metà altezza; apre solo l'anello |

Ne risultano un tratto di 4, un vuoto di 3 attorno al nucleo e un'apertura di 4, quanto il tratto.

**Nel cerchio del profilo** il diametro è 28 moduli e il centro è lo stesso della C. Il margine è di 4 moduli in ogni direzione.

## Il logo

- **ARCIMP** e **アークインプ** (lo stesso nome in katakana) formano un solo rettangolo, con gli stessi margini.
- La base è il carattere Boldonse. La C è geometrica, R e M hanno tagli dritti, il katakana è disegnato da zero.
- È un disegno: usa i file, non ricomporlo con un font.
- **L'icona non va mai affiancata al logo**, perché è già nel nome.
- Lascia liberi almeno 4 moduli su ogni lato, cioè l'apertura della C.

| Versione | Altezza minima |
|---|---|
| Logo | 40 px o 10 mm |
| Nome | 16 px o 4 mm |
| Icona | 16 px o 4 mm |

## Colori

| Nome | HEX | RGB | CMYK indicativo | Uso |
|---|---|---|---|---|
| Vermiglio | `#E32B1C` | 227, 43, 28 | 0, 81, 88, 11 | sfondo del logo, segno dell'icona |
| Panna | `#FFF1DC` | 255, 241, 220 | 0, 5, 14, 0 | logo su vermiglio, sfondo dell'icona, al posto del bianco |
| Inchiostro | `#15100F` | 21, 16, 15 | 0, 24, 29, 92 | testi e sfondi scuri, al posto del nero |

- **Il logo completo è, di norma, panna su vermiglio.**
- **L'icona e i profili sono, di norma, vermiglio su panna.**
- Se lo sfondo è panna o inchiostro, il logo è vermiglio.
- Inchiostro su vermiglio solo in formati grandi.
- Il vermiglio non va bene per i testi piccoli: il contrasto è circa 4:1.
- I valori CMYK sono una conversione calcolata. Prima di una stampa importante chiedi una prova colore.

## Testi

- Il nome si scrive sempre **ARCIMP**: tutto maiuscolo, tutto attaccato.
- **Instrument Sans** Bold per i titoli, Regular per i testi. **Boldonse** serve solo al logo.
- Nei testi impaginati, mai una parola sola sull'ultima riga: allarga il testo, oppure vai a capo prima.

I due caratteri hanno licenza SIL Open Font License: i testi completi sono in [font/](font/).

## Da non fare

- Togliere il nucleo, spostarlo o cambiarne la forma.
- Affiancare l'icona al logo.
- Ruotare l'icona o alterare le proporzioni.
- Usare colori fuori dai tre della palette.
- Aggiungere bagliori, ombre o sfumature.
- Staccare il katakana dal nome o usarlo da solo.
