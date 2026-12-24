# Guida Dev — mini app «Quasi Fanta»

Le guide GM e admin valgono anche per te; qui c'è quello che vedi solo da Dev e come è fatta dentro. Il riassunto di
architettura e sicurezza è anche in MIGRATION (11b, «Dashboard e mini app»), il dettaglio tecnico in
`fantabasket-miniapp/README.md`.

> **Ripristino**: la mini app (e il bot Quasi Fanta) non fa parte del RECOVERY senza Luca: dipende da Tailscale Funnel,
> dal bot su BotFather e dal firewall del server (`docs/RECOVERY.md`, sezione 7). I bot vanno anche senza.

---

## Da Dev nella mini app

- **Veste Dev** (in alto a destra): la scheda in basso diventa **⚙️ Dev** e in Gestione compare la scheda **Dev**: lo stato
  dei bot (🟢/🔴, quanti comandi), le scorciatoie (versioni, salute, job, log, backup, coerenza), **👤 Riassegna una
  squadra** (id e nome del nuovo GM, il bot chiede conferma) e **📢 Broadcast** (a tutti o alle squadre toccate, con
  grassetto/corsivo/link e l'anteprima com'è su Telegram).
- Nei Quintetti in più **👁 Anteprima del promemoria** (a te).
- Entri sempre, anche quando la mini app è «solo tester».

## Il bot «Quasi Fanta»: la manutenzione

È il bot da cui si apre la mini app, e per te è la manutenzione (servizio `quasifanta`, `fantabasket-quasifanta/`). Agli
altri risponde solo col bottone. I comandi li vedi solo nella tua chat:

| Comando | Cosa fa |
|---|---|
| `/stato` | viva o ferma, avviata quando, ultimo battito, chi è dentro, richieste ed errori dell'ultima ora, accessi dell'ultima ora (quanti e da quante persone; i rifiutati da quanti indirizzi), bloccati |
| `/reboot` | riavvia la mini app (si chiude da sola, Docker la riaccende) e dice quando è ripartita |
| `/accessi [giorni]` | ultime 24 ore e ultimi N giorni (7): persone, aperture, rifiuti per tipo, chi è entrato, indirizzi rifiutati |
| `/dentro` | chi l'ha usata negli ultimi 10 minuti |
| `/blocca IP [nota]` · `/sblocca IP` · `/bloccati` | indirizzi che la mini app rifiuta (entro 10 secondi) |
| `/tester` · `/tester_aggiungi NOME o ID` · `/tester_togli` | chi può entrare finché è «solo tester» |
| `/tester_tutti` · `/tester_solo` | aperta a tutta la lega, o di nuovo solo ai tester |
| `/tempi [ore]` | per ogni bot quanto aspettano le richieste in coda (mediana, 95%, la peggiore) e quanto dura eseguirle (v4) |

Da soli arrivano: gli avvisi se in un'ora ci sono 30 accessi rifiutati (i «non tester» non contano), il riassunto di ieri
alle 9, «la mini app non batte» dopo 3 minuti senza battito e «di nuovo viva» quando riparte, e a ogni deploy «Mini app vX
avviata».

Da console, solo la mini app:

```
cd ~/bots/fantabasket-progettone && docker compose restart miniapp
```

e, se hai cambiato i file a mano: `docker compose up -d --build miniapp`.

## Come funziona

**Esecuzione.** La mini app non rifà nessun comando: scrive la richiesta in `dashboard_coda` (origine `miniapp`), il ponte
del bot (`shared/ponte_dashboard.py`, ogni 0,3 s) la prende e la passa ai suoi handler di sempre come un aggiornamento di
Telegram; le risposte per chi agisce le cattura `shared/cattura_telegram.py`. Tipi: `comando`, `testo`, `bottone`,
`azione` (letture che calcolano i dati delle schermate, elenco chiuso per bot e, nella mini app, un elenco ancora più
stretto con chi le può chiedere: `AZIONI` in `app.py`), `inoltra` (📲 nella chat vera). Le conversazioni della coda sono
in una chat a parte per persona (`2^52 + id`), così non si mescolano con quelle su Telegram.

**Le schermate** sono libere (la corrispondenza 1 a 1 coi comandi è la base, non un vincolo): i dati li danno le azioni
dei bot (`live.partita`, `lega.classifica`, `controllo.yahoo`, `giocatore.status`, `squadra.panchina`…), quello che cambia
qualcosa passa **sempre** dai comandi e dai bottoni dei bot, in sequenza come li farebbe una persona.

**Front-end**: script semplici, uno per schermata, caricati in ordine da `index.html` (`lente`, `core`, `home`, `squadra`,
`stagione`, `lega`, `giocatori`, `giornata`, `mercato`, `gestione`, `giochi`, `altro`, `avvio`) e nell'elenco `STATICI` di
`app.py`. `core.js`: chiamate (`api`, `az`, `invia`, `sequenza`), navigazione con la cronologia per l'indietro
(`passo`, `indietro`, `aggiornaIndietro`), veste e tema. Niente librerie esterne tranne lo script di Telegram.

**Sicurezza**, a strati:

1. **Firma di Telegram**: ogni chiamata porta `initData` (X-Init-Data), verificata con la chiave derivata dal token del bot
   (HMAC, `secrets/miniapp_chiave.txt`, nel container c'è solo quella); vale 2 ore, poi un gettone di sessione di 2 ore
   rinnovato ogni mezz'ora.
2. **Richieste firmate** (v9.4.14): l'`initData` va anche nella richiesta (colonna `firma`) e il **bot** la ricontrolla con
   la firma **Ed25519** di Telegram (chiave pubblica di Telegram, id del bot in `dashboard_config`, `shared/firma_telegram.py`):
   deve essere di chi agisce, per quel bot, al massimo di 24 ore. Così, anche se qualcuno prendesse il container della
   mini app, non potrebbe agire a nome di altri.
3. **Chi entra**: solo le persone della lega (`dashboard_bot.persone`, le scrive il bot principale ogni minuto); finché è
   «solo tester» solo i tester e il Dev (`miniapp_tester`, `miniapp_regole`); gli indirizzi bloccati no.
4. **Container**: utente PostgreSQL suo che non legge la lega (solo l'elenco comandi e persone, la sua parte della coda,
   accessi, stato, tester e bloccati), rete Docker sua col firewall (dal container solo Postgres), niente `config/`
   (solo foto e loghi in sola lettura), senza root, file system in sola lettura.
5. **Limiti e accessi**: richieste per persona e tentativi per indirizzo; ogni accesso in `miniapp_accessi` (90 giorni).
6. **Content-Security-Policy** (v9.4.17): la pagina accetta script solo da sé stessa e da telegram.org, niente gestori o
   script inline, nessun'altra origine; dentro un iframe solo da Telegram Web. È la seconda difesa se un testo riuscisse a
   portare HTML nella pagina (la prima è `E()`).

**Il battito** (ogni 10 s, `app.py`, `_ciclo_battito`): l'ora e chi è dentro in `miniapp_stato`, gli indirizzi bloccati,
le richieste di `miniapp_manutenzione` (al reboot la segna fatta e si chiude da sola).

**Esposizione**: Tailscale Funnel su `127.0.0.1:8096` (l'unica cosa del progetto su internet). Per spegnerla subito:
`sudo tailscale funnel --https=443 off`.

## Se Telegram è giù

La mini app no: si apre solo dentro Telegram, l'accesso è la firma di Telegram e lo script della pagina viene da
telegram.org. La **dashboard** sì (vedi la sua guida): le richieste passano dal database, non da Telegram.

## Aggiungere una schermata o un'azione

Prima leggi **`docs/regole_codice_web.md`**: come sono organizzati i file e le regole (niente scritture dirette, `E()`
su tutto, niente gestori o script inline per la CSP, i comandi con argomenti in `parametri.js`).

1. I dati: un'azione di sola lettura nel `dashboard_azioni.py` del bot (dati in, dati out, niente Telegram), nell'elenco
   `AZIONI` del bot.
2. Nella mini app: la riga in `AZIONI` (`app.py`) con chi la può chiedere (`ruoli`, e `propria` se un GM la vede solo
   per la sua squadra).
3. La schermata in uno dei file `static/` (o uno nuovo, in `index.html` e in `STATICI`).
4. Le scritture: i comandi o i bottoni del bot con `sequenza(...)`, mai una scrittura diretta.
5. Le prove: `tests/dashboard/dashboard_azioni.py` (l'azione nel suo bot), `tests/dashboard/miniapp.py` (elenco e
   permessi); per i flussi, un giro con Playwright sulla demo (non nelle prove).

## Prove

`tests/dashboard/miniapp.py` (firma, accessi, azioni e permessi, utente PostgreSQL, file serviti), `quasifanta.py` (bot di
manutenzione, battito, tester, bloccati), `firma_miniapp.py` (firma Ed25519), `dashboard_tutti.py` (ogni comando dalla
coda risponde come in chat). Come tutte: mai sul server.

**Le azioni della v9.4.17**: `fa.elenco` (i free agent per il completamento in Mercato) e `aste.live` (le aste aperte e
le RFA in attesa di pareggio, con lo stato per chi chiede) nel bot principale; `live.partita` ora porta anche le regole
della partita (`regole.scarto`, `regole.panchina`) e per ogni riga `fp` e `come`: servono al simulatore, che fa il conto
nel browser (`static/simula.js`).

## Problemi tipici

- **«Rifiutata: senza firma Ed25519 di Telegram»** su tutte le azioni di una persona: Telegram troppo vecchio, va aggiornato.
- **«Rifiutata: … miniapp_bot_id»**: il deploy non ha scritto l'id del bot; rifare il deploy.
- **Non si apre per nessuno**: `/stato` (batte?), `docker compose ps miniapp`, `docker compose logs --tail 50 miniapp`,
  Funnel acceso (`tailscale funnel status`).
- **Un GM non entra**: è tester? (`/tester`); è nella lega? (deve essere in teams.json o tra gli ospiti).
