# QF Games

Il bot dei **giochi** della lega: una raccolta di giochi sui dati della lega e dell'NBA, per i 24 GM.
Il primo è **Higher or lower** sui fantapunti; gli altri si aggiungono come moduli in `giochi/`.

Fa parte del progettone: stesso PostgreSQL e stessa `config/` degli altri bot (in sola lettura),
moduli condivisi in `../shared/`. Legge tabellini ESPN, anagrafica e Basketball-Reference; scrive
solo le sue tabelle (`giochi_*`).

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
4. Aggiungi il bot al gruppo della lega se volete giocare anche lì.

## Come funziona

- `/giochi` (o `/start`): il menu dei giochi; ogni gioco ha la sua scheda con le modalità e i tuoi record.
- `/hol [attuale|picco|media]`: Higher or lower subito.
- `/classifica_giochi`: i record di tutti, per gioco e modalità, e le sfide 1 contro 1 (vinte-perse-pari).
- ⚔️ **1 contro 1**, solo nel gruppo: dalla scheda del gioco, accanto alla modalità.

Guide: `docs/guida_gm.md` (per i GM), `docs/guida_dev.md` (codice, tabelle, impostazioni).
