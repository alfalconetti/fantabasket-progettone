# QF Games

Il bot dei **giochi** della lega: una raccolta di giochi sui dati della lega e dell'NBA, per i 24 GM e gli ospiti aggiunti dal dev.
I giochi: **Higher or lower** sui fantapunti e **Indovina il /player**; gli altri si aggiungono come moduli in `giochi/`.
In più le **🎟 Fantaschedine** (v8.13.0, `schedine.py`): scommesse coi fantasoldi su partite e giocatori, con le quote fatte da loucabot; il biglietto della schedina in Typst (`schedina.typ`, v8.15.0). E il **🎰 Totofantabasket** (v8.16.0, `toto.py`): la colonna delle 12 partite della giornata, montepremi comune con jackpot, promemoria (`/promemoria`). Report della salute dei giochi sul canale log ogni sera alle 19:30, con l'immagine della settimana la domenica (v8.20.0, `salute.py`). Grafiche in Typst (v8.17.0, `grafiche.py`): classifiche col podio, quote nel gruppo, banco, colonne, apertura ed esito del Totofantabasket.

Fa parte del progettone: stesso PostgreSQL e stessa `config/` degli altri bot (in sola lettura),
moduli condivisi in `../shared/`. Legge tabellini ESPN, anagrafica e Basketball-Reference; scrive
solo le sue tabelle (`giochi_*`), con un utente PostgreSQL suo che sul resto della lega può solo leggere
([`setup_db.sql`](setup_db.sql), dalla v8.11.0).

Progetto hobbistico, sviluppato con [Claude](https://claude.ai) (Anthropic).

## Messa in funzione (una volta)

1. Su Telegram, da @BotFather crea il bot (comando newbot) e copia il token.
2. Sul server, dalla cartella del progettone, **prima del deploy**:
   ```bash
   read -rs T && printf '%s' "$T" > secrets/bot_token_giochi.txt; unset T
   chmod 600 secrets/bot_token_giochi.txt && bash scripts/cifra_secrets.sh
   ```
   `deploy.sh` controlla che ci siano i file di `secrets/` richiesti dal compose e si ferma se ne manca uno.
3. In `config/globals.json` (facoltativo): `"log_channel_id_giochi"`, canale log suo; senza, quello del bot principale.
   Facoltativo anche `config/giochi/giochi.json`: tutti i numeri dei giochi (tempi, punti, tentativi, soglie…); parti da `giochi.json.esempio`. Si cambia anche dal bot (`/dev_giochi_imposta`), che scrive in quel file. La cartella la crea `deploy.sh`.
4. Aggiungi il bot al gruppo della lega se volete giocare anche lì. Per **Indovina il /player** nel gruppo il bot deve leggere i messaggi: da @BotFather `/setprivacy` → **Disable**, poi toglilo e rimettilo nel gruppo (oppure fallo amministratore del gruppo).

## Come funziona

- `/giochi` (o `/start`): il menu dei giochi; ogni gioco ha la sua scheda con le modalità e i tuoi record.
- `/hol [attuale|picco|media|prime|anno 2015-16]`: Higher or lower subito; `/classifica_hol_anno [stagione]` la classifica di una stagione.
- `/indovina`: Indovina il /player subito.
- `/classifica_giochi`: i record di tutti, per gioco e modalità, e le sfide 1 contro 1 (vinte-perse-pari).
- `/stats_giochi [chi]`: le statistiche di una persona (partite, record, tempo giocato).
- ⚔️ **1 contro 1**, solo nel gruppo: dalla scheda del gioco, accanto alla modalità.
- `/admin_partite` (admin): lo storico delle partite, in PDF o una partita sola in immagine.

Guide: [per i GM](docs/guida_gm.md), [per il dev](docs/guida_dev.md) (codice, tabelle, impostazioni) · [CHANGELOG](CHANGELOG.md) · Fantaschedine: [quote, affidabilità, quanto si vince e si perde](docs/fantaschedine.md).
