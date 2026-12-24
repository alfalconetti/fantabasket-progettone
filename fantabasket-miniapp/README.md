# Mini app di Telegram (Quasi Fanta)

L'unica parte del progettone esposta su internet. Si apre dal bot «Quasi Fanta» (v9.3.1; prima dal principale); le richieste vanno nella coda dei bot
(`shared/ponte_dashboard.py`) a nome di chi è entrato. Sicurezza e scelte: `app.py` (in testa) e il CHANGELOG del bot
principale, v9.2.0.


Guide: [GM](docs/guida_gm.md) · [admin](docs/guida_admin.md) · [Dev](docs/guida_dev.md) (architettura, sicurezza, bot Quasi Fanta, come aggiungere una schermata). Qui sotto il dettaglio tecnico per versione.

## Immagini e accessi (v9.4.0)

- Foto dei giocatori e loghi: `config/foto` e `config/loghi` montate in sola lettura (`/dati/foto`, `/dati/loghi`); `/img/{giocatore|squadra|nba}/{nome}?t=GETTONE`, col gettone firmato che dà `/api/io` (6 ore), solo nomi di file controllati.
- Accessi: ogni apertura e ogni rifiuto in `miniapp_accessi` (la mini app la scrive soltanto); pagina **Accessi** nella dashboard; avviso al Dev in privato oltre 30 rifiuti in un'ora, riassunto di ieri ogni mattina alle 9 (dal bot principale). L'indirizzo è l'ultimo valore di X-Forwarded-For.

## Richieste firmate (v9.4.14)

`_accoda` mette nella colonna `firma` della coda l'initData che la pagina manda con ogni chiamata (X-Init-Data). Il ponte
del bot (`shared/ponte_dashboard.firma_ok`) verifica la firma Ed25519 di Telegram con la chiave pubblica di Telegram e
l'id del bot della mini app (`dashboard_config.miniapp_bot_id`, lo scrive il deploy): deve essere di chi fa la richiesta,
per quel bot, al massimo di 24 ore fa; se no la richiesta è rifiutata e la pagina dice di riaprire la mini app.

## Manutenzione col bot «Quasi Fanta» (v9.4.12)

`app.py`, `_ciclo_battito`: ogni 10 secondi `battito()` scrive `miniapp_stato` (ora e chi è dentro negli ultimi 10 minuti),
rilegge `miniapp_bloccati` (che `persona()` rifiuta per primi, esito «bloccato») e prende le richieste in
`miniapp_manutenzione`: al `reboot` la segna fatta e si manda SIGTERM, Docker la riaccende. I comandi sono nel bot
(`fantabasket-quasifanta/README.md`). Per le prove: `MINIAPP_SENZA_BATTITO=1` spegne il ciclo.

## Indietro (v9.4.10)

`core.js`: `passo()` mette in `S.storia` la schermata di adesso (scheda, squadra, scheda di Lega e di Gestione) prima di cambiarla; `indietro()` (tasto di Telegram, cioè anche quello del telefono, e ‹ in alto) chiude prima lente, foglio e pannello, poi torna indietro. `aggiornaIndietro()` mostra il tasto di Telegram solo se c'è dove tornare: se no il telefono chiude la mini app.

## Lega, ricerca e aiuto (v9.4.9)

In basso **Lega** al posto di Giocatori (`lega.js`): classifica di tutta la lega dall'azione `lega.classifica` di loucabot (tocchi una squadra e si apre in Squadra; agli ospiti solo da vedere), Playoff, Draft, Pick e Cup (`stagione.js`, dentro Lega), Altro (le altre classifiche). In alto **🔎** (la ricerca dei giocatori, anche da Mercato) e **?** (l'aiuto della scheda dove sei, poi «Tutto l'aiuto»). Le tre barre: My Team, «Tu e l'aspetto» e sotto tutti i comandi e la cronologia (v9.4.12).

## Controllo veloce su Yahoo (v9.4.8)

Gestione → Yahoo (`gestione.js`, `schermataYahoo`): i dati dall'azione `controllo.yahoo` di IPanchinari; i tocchi mandano i bottoni `cq:ok` / `cq:s` / `cq:fine` di `/controllo_quintetto` con `inviaMuto` (in fila, senza aprire la conversazione: la schermata va avanti subito). Quando la fila si svuota ricarica dal bot e avvisa delle squadre non segnate.

## Immagini zoomabili (v9.4.7)

`static/lente.js` (lo stesso file è in `fantabasket-dashboard/static/`): ogni immagine dentro una risposta (`.msg img`) si apre a tutto schermo; due dita o doppio tocco per ingrandire, un dito per spostarsi, rotella e doppio clic col mouse. Mentre è aperta `disableVerticalSwipes` di Telegram, così trascinare in giù non chiude la mini app; il tasto Indietro chiude prima la lente (core.js), poi il foglio.

## Veste e squadre (v9.4.5)

La veste (GM / Admin / Dev, in alto a destra) cambia solo cosa si vede: i bot riconoscono sempre i permessi veri. Cambiarla **ricarica la pagina** da zero (la correzione da admin e i form a metà non restano aperti); il gettone di sessione passa al ricaricamento in `sessionStorage` (solo quella finestra, mai nell'indirizzo) ed è tolto subito dopo l'uso. In Squadra tutti guardano tutte le squadre; registro e rinnovi solo della propria; quintetto e panchina solo della propria (da GM).

## Avviso di riavvio (v9.4.3)

A ogni deploy che riavvia la mini app, `deploy.sh` fa scrivere al bot «Quasi Fanta» un messaggio al Dev in privato (avviata, o `/salute` che non risponde). Il Dev deve aver premuto Avvia in chat con quel bot. Un riavvio fuori dal deploy (il server che riparte) non lo avvisa: il token non entra in nessun container.

## Isolamento (v9.3.2)

- Niente `config/` montata: chi è della lega (Dev, admin, GM, ospiti) lo scrive il bot principale in `dashboard_bot.persone` ogni minuto; la mini app lo rilegge ogni 20 secondi. Un GM aggiunto entra entro un minuto.
- Rete sua `rete_mini` (interfaccia `br-fb-miniapp`), con dentro solo postgres. Il firewall `scripts/miniapp_firewall.sh` (installato dal deploy come `/usr/local/sbin/fantabasket-miniapp-firewall`, servizio `fantabasket-miniapp-firewall`) scarta ogni connessione nuova che parte dal container verso fuori dalla sua rete o verso il server: restano postgres e le risposte a chi si collega (Funnel → 127.0.0.1:8096).
- Controllo: `sudo /usr/local/sbin/fantabasket-miniapp-firewall stato`; il deploy fa anche la prova da dentro (postgres sì, internet e server no).

## Accenderla (una volta, a mano sul server)

1. Dopo il deploy il servizio ascolta solo sul server, su `127.0.0.1:8096` (`docker compose ps miniapp`).
2. Nelle ACL della tailnet (admin console → Access controls) permetti Funnel al solo server (attributo `funnel`).
3. Sul server: `sudo tailscale funnel --bg --https=443 http://127.0.0.1:8096` → l'indirizzo è
   `https://<nome-server>.<tailnet>.ts.net`. Per spegnerla: `sudo tailscale funnel --https=443 off`.
4. Il bot della mini app (v9.3.1, Luca 23/12: un bot a parte, non il principale), da BotFather:
   - `/newbot` → nome «Quasi Fanta», username a scelta (es. `…_bot`); il token in `secrets/bot_token_miniapp.txt`
     (una riga), poi rilancia il deploy (o solo quello zip): la chiave della mini app si deriva da questo token;
   - `/mybots` → il bot → Bot Settings → **Configure Mini App** → l'indirizzo del punto 3 (diventa la «Main Mini App»:
     il bottone «Apri» nel profilo e il link `t.me/<username>?startapp`), e **Menu Button** con lo stesso indirizzo;
   - Edit Description: «Apri Quasi Fanta col bottone qui sotto» (il bot non ha un processo: a /start non risponde, si
     usa il bottone). Per i GM basta il link `t.me/<username>`.
   Senza `bot_token_miniapp.txt` la firma resta quella del bot principale (v9.2.0) e la mini app si apre da lì.

Se `tailscale serve` per la dashboard usa già la 443, la mini app va su un'altra porta di Funnel (8443 o 10000), e la
dashboard resta su `serve` (solo tailnet).
