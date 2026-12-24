# Guida Dev — dashboard

La dashboard è il posto di Luca (il Dev) per usare tutti i bot da un browser, in stile usegalaxy: ogni comando dei sei bot
è uno strumento, più pagine grafiche e i dati. La vedono solo il Dev e chi ha la password, **solo in casa (LAN) e nella
tailnet**, mai da internet. Le guide **admin** e **GM** di questa cartella dicono cosa si vede quando la usi al posto di
un admin o di un GM (impersonando).

> **Ripristino**: dashboard, dashboard in LAN e NocoDB non fanno parte del RECOVERY senza Luca (`docs/RECOVERY.md`,
> sezione 7). I bot vanno anche senza: la coda resta vuota.

---

## Entrare

- **In casa** (Wi-Fi): `https://<ip-del-server>:8094`. La prima volta installa il certificato della dashboard sul telefono
  da `https://<ip-del-server>:8094/fantabasket-ca.crt` (MIGRATION, «Aspettano Luca»): dopo, niente avvisi del browser.
- **Fuori casa**, dalla tailnet: `https://<nome-del-server>.<tailnet>.ts.net:8443` (`tailscale serve`).
- **Password**: in `secrets/dashboard_password.txt` (la crea il deploy). Dalla v9.4.17 dopo 10 password sbagliate in 10
  minuti risponde «troppe password sbagliate» per qualche minuto (o `docker compose restart dashboard`); il cookie è
  Secure, HttpOnly e SameSite=Strict, e la pagina ha la sua Content-Security-Policy (niente script inline: il tema è in
  `static/tema.js`). Regole per il codice: `docs/regole_codice_web.md`.
- **Installarla** come app: dal browser «Installa» o «Aggiungi a schermata Home».
- **NocoDB** (le tabelle in sola lettura, di solito spento): `https://<ip>:8091`.

In alto: le pagine, lo stato dei bot (🟢 vivi, 🔴 fermi), chi sei, **🌙/☀️** tema scuro o chiaro (resta nel browser; senza
scelta segue il telefono o il computer) ed **Esci**. Su telefono la barra va su due righe e le voci scorrono di lato.

## Le pagine

### Strumenti

A sinistra i bot e i loro comandi, con la ricerca e il livello (GM, admin, dev); al centro lo strumento scelto con i suoi
campi (o la riga di comando); a destra la **cronologia** (riaprire, rieseguire). Si esegue, e la risposta compare sotto:
testo, immagini, PDF, file, e i **bottoni** del bot, che si premono qui come su Telegram. Se il bot fa una domanda, si
risponde nel campo «Rispondi al bot».

Sotto ogni risposta: **📖 Leggi** (i file .md e .txt impaginati: titoli, tabelle, elenchi), **📲 Su Telegram** (il file
nella tua chat col bot), **⬇ Scarica**, **↗ Apri**, **📋 Copia immagine/testo**; con più file **⬇ Scarica tutti**. Le
immagini si aprono a tutto schermo e si ingrandiscono (rotella, doppio clic; su telefono due dita).

**Costruttori**: alcuni strumenti hanno una pagina grafica al posto del modulo: `/build_trade` (trade anche a più squadre, con
cap prima e dopo, la valida il bot), panchina e quintetto (`/build_panchina`, `/quintetto`, `/panchina_admin`,
`/quintetto_admin`: roster con partite, stato e media, trascina per l'ordine, soprannomi salvati).

### Lega

**Cap e roster**: tutte le squadre con cap, slot, ruoli (anche la stagione dopo), calcolati dal bot principale con le
funzioni di `/roster`.

### Giornata

- **Quintetti e panchine**: G, scadenza o «chiusa», i numeri in grande (quintetti confermati, panchine, controllate su
  Yahoo, «solo bot»), i filtri (non confermato, senza panchina, da controllare, con problemi) e una riga per squadra.
- **Calcolo della giornata**: notti, tabellini, convalida.
- **Rapidi** (in tutte e due): 🔄 Aggiorna punteggi (`/update`), 📺 Live in testo, 📋 Stato (IPanchinari), 📥 Tabellini
  mancanti; e il modulo per **✏️ Correggi tabellino** (giocatore, fantapunti, notte) e **🩺 Status valido**. La risposta
  compare nel riquadro in fondo: la pagina ci scende da sola e accanto a «Rapidi» si legge a che punto è.

### Dati

Le tabelle del database (in sola lettura, con le righe e la struttura) e le **query** in sola lettura (15 secondi al
massimo, fino a 1000 righe), con la loro cronologia.

### Utenti e impersonazione

Chi usa i bot, con squadra, ruolo e ultima azione. **Impersonare** (come in Galaxy): vedi gli strumenti, la cronologia e le
risposte come quella persona, e le richieste partono col suo id: i bot gli applicano i suoi permessi. Nel registro e sul
canale log compare «Luca per …». C'è la striscia gialla per tornare a te; dopo 30 minuti si esce da soli. Attenzione: se lui
è a metà di un comando a più passi su Telegram, la conversazione è la stessa.

### Da Telegram

Le ultime azioni fatte nei bot (il registro azioni): quando, bot, chi, veste, azione, squadre, cosa.

### Accessi

Gli accessi alla mini app degli ultimi 14 giorni: aperture e persone per giorno, rifiuti per tipo (senza firma, fuori
lega, oltre i limiti, bloccati, non tester), gli indirizzi respinti, gli ultimi 100. Per agire (bloccare un indirizzo,
scegliere i tester) c'è il bot **Quasi Fanta** (guida Dev della mini app).

## Come funziona

- La dashboard (FastAPI, `fantabasket-dashboard/app.py` + `static/`) **non rifà nessun comando**: scrive la richiesta in
  `dashboard_coda` (PostgreSQL), il ponte di ogni bot la prende e la passa ai suoi handler come un aggiornamento di
  Telegram (`shared/ponte_dashboard.py`); le risposte per chi agisce le cattura `shared/cattura_telegram.py`. Le pagine
  grafiche chiedono i numeri ai bot con le **azioni** (letture, elenco chiuso per bot).
- **Sul canale log** di ogni bot va quello che cambia qualcosa, con «🧭 Dashboard».
- **Utente PostgreSQL** `dashboard`: legge le tabelle, scrive solo la coda.
- **HTTPS in LAN**: Caddy (`dashboard-lan`, `Caddyfile`) con la CA creata dal deploy in `secrets/dashboard_lan/`; la
  dashboard è legata a 127.0.0.1:8095 per `tailscale serve`.
- **Disco**: file delle risposte via dopo 7 giorni, righe dopo 90, tetto 300 MB, coda fuori dal backup.
- **Front-end**: `app.js` (strumenti, conversazione, azioni sotto le risposte: `window.AZIONI_USCITA`, estendibile),
  `pagine.js` (pagine grafiche e costruttori), `lente.js` (immagini), `lettore.js` con **marked** e **DOMPurify** copiati in
  `static/` (niente CDN: va anche senza internet; DOMPurify toglie dai file tutto quello che potrebbe far girare codice).
  Il tema scuro è in fondo a `stile.css`, scritto da `strumenti/tema_scuro_dashboard.py` (da rilanciare se cambi i colori).

## Se Telegram è giù

La dashboard **funziona**: il login è suo, le richieste passano dal database e i bot le eseguono anche senza Telegram; le
risposte per te le cattura il ponte e le vedi nella pagina (testi, immagini, PDF, bottoni); Dati e query vanno. **Non**
partono i messaggi verso altri (canale log, gruppi, avvisi ai GM: lo vedi negli errori), le immagini che un comando
riprende da Telegram (già caricate prima), e i comandi che chiedono qualcosa a Telegram mentre lavorano. Le azioni che
cambiano qualcosa conviene farle a Telegram tornato: la modifica resterebbe fatta senza che canale e GM lo sappiano.

## Prove

`tests/dashboard/dashboard_app.py` (pagine, login, cronologia, stato dei bot), `dashboard_cattura.py` (cattura e canale
log), `dashboard_azioni.py` (le azioni di ogni bot), `dashboard_tutti.py` (ogni comando di ogni bot eseguito dalla coda
risponde come in chat: un comando nuovo è già uno strumento). Mai sul server.
