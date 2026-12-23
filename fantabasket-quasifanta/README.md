# Bot «Quasi Fanta» · manutenzione della mini app (v9.4.12)

Il bot da cui si apre la mini app (bottone del menu, BotFather) è anche il bot di manutenzione del Dev. Agli altri non
risponde se non col bottone della mini app.

| Comando | Cosa fa |
|---|---|
| `/stato` | viva o ferma, avviata quando, ultimo battito, chi è dentro, richieste ed errori dell'ultima ora, accessi dell'ultima ora, bloccati |
| `/reboot` | riavvia la mini app e dice quando è ripartita (o che non riparte, col comando per i log) |
| `/accessi [giorni]` | ultime 24 ore e ultimi N giorni (7): persone, aperture, rifiuti per tipo, chi è entrato, indirizzi rifiutati |
| `/dentro` | chi ha usato la mini app negli ultimi 10 minuti |
| `/blocca IP [nota]` · `/sblocca IP` · `/bloccati` | indirizzi che la mini app rifiuta (entro 10 secondi; negli accessi «bloccato») |
| `/tester` · `/tester_aggiungi NOME o ID` · `/tester_togli` | v3: chi può usare la mini app finché è «solo tester» (il Dev sempre) |
| `/tester_tutti` · `/tester_solo` | aperta a tutta la lega, o di nuovo solo ai tester (dal primo deploy della v9.4.15 è «solo tester») |

Da soli: gli avvisi degli accessi strani (30 rifiuti in un'ora) e il riassunto di ieri alle 9 (prima li mandava il bot
principale); «la mini app non batte» dopo 3 minuti senza battito, e «di nuovo viva» quando riparte.

**Come funziona.** Bot e mini app non si parlano in rete: la mini app ogni 10 secondi scrive `miniapp_stato` (battito, chi
è dentro), legge `miniapp_bloccati` e le richieste in `miniapp_manutenzione`; al `reboot` lo segna fatto e si chiude da
sola, Docker la riaccende (`restart: unless-stopped`). Il bot non comanda Docker: servirebbe il socket, cioè root sul
server. Utente PostgreSQL `quasifanta` (`setup_db.sql`, lo esegue il deploy): legge accessi e stato della mini app, della
coda solo le colonne per contare (non i testi né le risposte), scrive richieste e bloccati. Niente tabelle della lega.

**Prima volta.** Il token è già in `secrets/bot_token_miniapp.txt` (lo usa la mini app per la firma); la password
dell'utente la crea il deploy. Premere Avvia in chat col bot: i comandi compaiono solo nella chat del Dev.

**Riavvio solo di lui:** `cd ~/bots/fantabasket-progettone && docker compose restart quasifanta`
