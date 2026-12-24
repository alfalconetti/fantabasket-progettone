# 🆘 Backup e ripristino — Fantabasket Progettone

Guida unica per tutto il sistema (bot principale, bot aste, database, fogli).
Sostituisce le vecchie `DEV_RECOVERY.md`, `emergency_recovery_progettone.md` e la
guida di emergenza del bot aste.

- **Sezione 1–2**: cosa c'è nel backup e i problemi comuni sul server (dev).
- **Sezione 3**: ripristino completo, sullo stesso server o su un altro computer: **un comando** (3.0), oppure i passi
  a mano (3.1–3.5) se lo script si ferma.
- **Sezione 4**: emergenza quando il dev non è raggiungibile (admin): lo stesso comando con `--emergenza`.
- **Sezione 6**: il minimo vitale, cioè cosa far ripartire per primo e cosa può aspettare (`--minimo`).

> **Dashboard del Dev, dashboard in LAN, mini app «Quasi Fanta» e il suo bot di manutenzione (`quasifanta`, v9.4.12) non si ripristinano senza Luca** (v9.4.5, Luca 23/12).
> Dipendono da cose che stanno solo con lui: Tailscale (Funnel per la mini app, `serve` per la dashboard), il bot della
> mini app su BotFather, il firewall della mini app sul server, il certificato installato sul suo telefono. I bot
> funzionano benissimo senza: lo script di ripristino non le accende, e nessun comando di questa guida le richiede. Si
> riaccendono dopo, solo con Luca (sezione 7).

---

## 1. Il backup

C'è **un solo tipo di backup**, sempre completo, generato dal bot principale:

| Quando | Dove |
|---|---|
| Ogni giorno alle 00:00 e alle 12:00 | canale log |
| Sabato alle 00:30 (notte tra venerdì e sabato) | gruppo admin |
| Allo spegnimento del bot (`docker compose down`, riavvii) | canale log |
| `/backup` (solo dev) | canale log |

File `backup_progettone_AAAAMMGG_HHMM.zip`:

```
db/fantabasket.sql     database principale (contratti, trade, roster, pick, ruoli, tutto)
db/klra.sql            se c'è klra: i sistemi di punteggio dei GM (database klra)
db/aste.db             le aste (aste, offerte, firme) come file SQLite: dalla v8.7.0 ricreato da Postgres (le
                       aste sono anche in db/fantabasket.sql), prima la copia del file del bot aste
config/                tutta la cartella config: globals.json, teams.json, settings.json,
                       divisions.json, tabelle/, loghi/, csv (non config/foto: le foto dei
                       giocatori, loucabot le riscarica da ESPN da solo nelle notti dopo)
secrets.tar.gpg        i secrets CIFRATI (se il dev li ha preparati, vedi sezione 5)
MANIFEST.txt           data, versione del bot, contenuto
```

La didascalia del backup dice se i secrets sono inclusi e di che data sono.

Il bot aste non fa più backup suoi: `/backup_ora` (bot aste) resta solo come copia
d'emergenza delle aste (dalla v8.7.0 il file ricreato da Postgres).

**Cosa non c'è nel backup, e non serve:**
- il codice → è su GitHub;
- la dashboard NocoDB (database `nocodb` e volume `nocodb_data`: account e viste) → non serve ai bot; dopo un ripristino si rilancia `./scripts/setup_dashboard.sh`, ci si registra di nuovo (`/#/signup`) e si ricollega il database
- le richieste e la cronologia della dashboard di Luca e della mini app (`dashboard_coda`: nel backup solo la struttura) → non servono ai bot; dashboard e mini app si riaccendono solo con Luca (sezione 7)
- i file `config/*.lock` (v9.4.17: i lock di `globals.json` e `teams.json`, vuoti) → si ricreano da soli; se ne trovi uno dopo un ripristino si può cancellare

**Cosa c'è nel backup della parte mini app (v9.4.17)**, perché sta nel database della lega: chi sono i tester e se la mini
app è aperta a tutti (`miniapp_tester`, `miniapp_regole`), gli indirizzi bloccati (`miniapp_bloccati`), gli accessi
degli ultimi 90 giorni (`miniapp_accessi`) e il numero del bot della mini app che firma le richieste
(`dashboard_config.miniapp_bot_id`). Dopo un ripristino la mini app riparte con gli stessi tester.
- gli script Google Apps Script → stanno su Google e non cambiano: per riattaccarli bastano
  gli URL delle web app e il token, che sono tra i secrets.

---

## 2. Problemi comuni sul server (dev)

```bash
cd ~/bots/fantabasket-progettone
docker compose ps                         # stato dei container
docker compose logs --tail=50 bot-main    # ultimi errori (o bot-aste-beta, postgres, gas-router)
docker compose restart bot-main           # riavvio di un servizio
docker compose up -d --build postgres gas-router bot-main bot-aste-beta loucabot ipanchinari giochi klra   # i bot, con rebuild
```

- **I log** (v9.4.18): `docker compose logs --since 24h loucabot` (o un altro servizio); per gli errori lasciati
  andare `docker compose logs --since 24h bot-main loucabot bot-aste-beta ipanchinari giochi klra | grep "lasciato andare"`.
  Restano al massimo 5 file da 20 MB per servizio (driver `local`, compresso: di solito settimane), e si perdono quando un
  servizio viene ricreato (ogni deploy che lo riavvia). `/dev_log` nel bot tiene solo le ultime 200-300 righe, fino al
  riavvio. Gli errori lasciati andare nei calcoli arrivano anche come riga 🔇 sul canale log di ogni bot alle 09:55
  (solo se ce ne sono): file e riga dicono dove guardare.
- **Il mini-PC si è riavviato**: i container hanno `restart: unless-stopped` e ripartono da soli.
  Se non ripartono: `docker compose up -d`.
- **PostgreSQL non risponde**: `docker compose restart postgres` (i bot si riconnettono).
  Console: `docker compose exec postgres psql -U fantabasket -d fantabasket`.
- **Secrets modificati**: `docker compose up -d --force-recreate <servizio>` (i secrets sono
  montati per file: alcuni editor creano un file nuovo e il container vede ancora il vecchio).
  Poi rilancia `scripts/cifra_secrets.sh` (sezione 5).
- **Healthcheck**: il bot main pinga l'URL in `secrets/bot_main.env` ogni 5 minuti; se smette
  arriva la notifica.
- **Backup subito**: `/backup` dal bot main.
- **Un bot non risponde, gli altri sì** (17/11 IPanchinari, 19/11 loucabot): di solito è Telegram che non risponde a
  quel bot per un po'. Dalla v7.19.0 il bot non va più in crash in giro continuo: all'avvio aspetta che Telegram
  risponda (una riga di log per tentativo, attese fino a 2 minuti) e quando riparte lo dice nel canale di log.
  loucabot intanto scarica partite, tabellini e infortunati, e alla ripartenza rifà i job a orario fisso saltati
  (sincronizzazione, primo controllo, calcolo, tanking, top della notte, controllo finale), con un messaggio nel
  canale di log, dicendo se mancava la rete del server (🌐) o se era Telegram (📡). Per controllare tutti i bot:
  `python3 scripts/controllo_bot.py` (prima la rete del server, poi getMe, getMyCommands e stato dei container, una
  riga per bot); con cron ogni 10 minuti avvisa nel canale di log con la diagnosi (🌐 rete tua, 📡 Telegram,
  🐳 container), una volta, e quando torna; un blackout della rete si segna lo stesso e al ritorno arriva un
  messaggio con inizio, fine e durata (istruzioni in testa allo script).
- **Un file di configurazione rotto** (`globals.json` o `teams.json` illeggibile, i bot non partono): dalla v9.4.17 il
  bot principale li scrive in modo atomico (prima un file temporaneo, poi lo scambio), quindi un riavvio a metà non li
  tronca più. Se succede lo stesso (un editor, un disco pieno): si riprende il file dalla cartella `config/` dello zip
  dell'ultimo backup (sezione 1) o si corregge a mano il JSON.
- **La mini app dice «firma di Telegram non valida»** (v9.4.14): i bot ricontrollano la firma di Telegram con il numero
  del bot della mini app in `dashboard_config.miniapp_bot_id`, scritto dal deploy dal token. Rilanciare il deploy della
  versione installata lo riscrive; poi riavviare i bot (lo leggono all'avvio).
- **La dashboard dice «troppe password sbagliate»** (v9.4.17): dopo 10 password sbagliate in 10 minuti risponde 429 per
  10 minuti. Aspetta, oppure `docker compose restart dashboard`.
- **La mini app è lenta a rispondere**: `/tempi` al bot «Quasi Fanta» dice, per ogni bot, quanto aspettano le richieste
  in coda e quanto dura eseguirle (v9.4.17).
- **Deploy che cambia Apps Script**: dalla v7.19.0 `deploy.sh` lo dice prima di procedere e alla fine scrive i due
  passi (`clasp push` e Nuova versione).

---

## 3. Ripristino completo

Vale sia per rimettere in piedi il server sia per partire da un altro computer.

**Serve:** Docker (su Windows e Mac: Docker Desktop), il codice (`git clone https://github.com/alfalconetti/fantabasket-progettone.git`, oppure da
[GitHub](https://github.com/alfalconetti/fantabasket-progettone) «Code → Download ZIP»; se il repo è privato serve un
account GitHub collaboratore),
l'ultimo zip di backup (canale log o gruppo admin) e — per i secrets — la passphrase (sezione 5).

### 3.0 Con lo script (v8.12.0)

Dalla cartella del repo, con lo zip del backup:

**Linux e Mac**
```bash
bash scripts/ripristina.sh ~/Downloads/backup_progettone_AAAAMMGG_HHMM.zip
```

**Windows** (prompt dei comandi o PowerShell, nella cartella del repo; basta Docker Desktop)
```
scripts\ripristina.cmd %USERPROFILE%\Downloads\backup_progettone_AAAAMMGG_HHMM.zip
```

Opzioni (le stesse sui due sistemi): `--minimo` fa ripartire solo l'indispensabile (sezione 6), `--emergenza` è per
quando non c'è la passphrase e si usano bot nuovi (sezione 4).

Cosa fa, in 7 passi (ognuno stampa la sezione qui sotto da seguire a mano se si ferma lì):
1. **Controlli**: cartella del repo, zip, Docker acceso.
2. **Backup**: apre lo zip in `.ripristino/` (la config la rimette solo dopo il passo 4).
3. **Secrets**: se in `secrets/` mancano i token decifra quelli del backup (chiede la passphrase; su Windows gpg gira
   in un container, niente Gpg4win). Le password che si possono inventare (database, gas-router, klra, QF Games) le
   crea se mancano.
4. **Nessun altro bot acceso**: per ogni token chiede gli aggiornamenti a Telegram per 25 secondi. Un bot ancora acceso
   altrove fa lo stesso ogni pochi secondi e Telegram ne permette uno solo: se risponde «409 Conflict» lo script si
   ferma e dice quale bot spegnere, **prima di toccare config, database e container**. Non consuma messaggi. Se Telegram
   non risponde, chiede conferma.
5. **Config e database**: mette da parte la config di prima (`config.prima_…`), ricrea il database, carica il dump
   (gli errori innocui li nasconde, gli altri li mostra e chiede se andare avanti), rifà gli utenti di klra e di QF
   Games, carica il database di klra; con un backup di prima della v8.7.0 mette il file delle aste nel volume.
6. **Avvio**: i bot (mai NocoDB, dashboard del Dev, dashboard in LAN, mini app e `quasifanta`: quelle con Luca, sezione 7); con `--minimo` solo il minimo vitale.
7. **Verifica**: aspetta che i container siano accesi, poi elenca le prove da fare su Telegram.

Lo script si può rilanciare: ogni volta riparte dal backup.

**Se si ferma**: il messaggio dice perché e quale sezione seguire. I passi a mano sono qui sotto (3.1–3.5).

### 3.1–3.5 A mano

Sono gli stessi passi dello script, per quando si ferma o per capire cosa fa.

### 3.1 Codice e backup

```bash
git clone https://github.com/alfalconetti/fantabasket-progettone.git fantabasket-progettone
cd fantabasket-progettone
unzip ~/Downloads/backup_progettone_AAAAMMGG_HHMM.zip -d restore/
cp -r restore/config ./config
```

### 3.2 Secrets

**Con la passphrase** (backup con `secrets.tar.gpg`; su Windows serve Gpg4win):
```bash
mkdir -p secrets
gpg --pinentry-mode loopback -d restore/secrets.tar.gpg | tar -xz -C secrets/   # chiede la passphrase
```

**Senza passphrase**: vanno ricreati a mano nella cartella `secrets/` (un valore per file,
senza a capo in più). Nomi esatti, come in `docker-compose.yml`:

| File | Cosa contiene | Dove si recupera |
|---|---|---|
| `bot_token_main.txt` | token del bot principale | @BotFather → il bot → API Token |
| `bot_token_aste_beta.txt` | token del bot aste | @BotFather |
| `bot_token_loucabot.txt` | token di loucabot (dalla v4.0.0) | @BotFather |
| `bot_token_ipanchinari.txt` | token di IPanchinari (dalla v5.0.0) | @BotFather |
| `pg_password.txt` | password del database | si può inventare: su un database nuovo vale quella che scrivi qui |
| `gas_roster_url`, `gas_scelte_url` | URL delle web app dei fogli | Apps Script → Esegui il deployment → Gestisci deployment |
| `gas_token` | token che le web app controllano | Apps Script → Impostazioni progetto → Proprietà script → `AUTH_TOKEN` |
| `gas_router_token` | token interno tra bot main e gas-router | si può inventare (una stringa qualsiasi) |
| `bot_main.env` | `HEALTHCHECK_URL=...` | healthchecks.io; può restare vuoto |
| `pg_password_miniapp.txt`, `miniapp_chiave.txt` | mini app (utente PostgreSQL; chiave derivata dal token del bot principale) | li ricrea il deploy (la chiave a ogni deploy dal token) |
| `pg_password_quasifanta.txt` | bot «Quasi Fanta» (utente PostgreSQL, v9.4.12) | la ricrea il deploy |
| `pg_password_dashboard.txt`, `dashboard_password.txt` | dashboard di Luca (utente PostgreSQL e password per entrare) | li ricrea il deploy se mancano (la password nuova la stampa) |
| `nocodb.env`, `pg_lettore_password.txt` | dashboard NocoDB | si rigenerano con `./scripts/setup_dashboard.sh` (crea anche gli utenti PostgreSQL `nocodb` e `lettore`); non servono ai bot |

Se i token dei bot non sono recuperabili, vedi **Bot di emergenza** nella sezione 4.

### 3.3 Database principale

Sul server già avviato ferma prima i bot: `docker compose stop bot-main bot-aste-beta`
(lo spegnimento manda anche un backup dello stato attuale: tienilo, non si sa mai).

```bash
mkdir -p secrets/cifrati
docker compose up -d postgres
# database vuoto, poi il dump (vale anche per i backup vecchi, con nomi tipo fantabasket_AAAAMMGG_HHMM.sql)
docker compose exec -T postgres psql -U fantabasket -d postgres \
  -c "DROP DATABASE IF EXISTS fantabasket WITH (FORCE)" -c "CREATE DATABASE fantabasket OWNER fantabasket"
cat restore/db/fantabasket*.sql | docker compose exec -T postgres psql -q -U fantabasket -d fantabasket
```
Un eventuale `unrecognized configuration parameter "transaction_timeout"` all'inizio è
innocuo (dump fatto con un client PostgreSQL più recente del server).
Su un server nuovo anche gli errori `role "lettore" does not exist` sono innocui (permessi
della dashboard): dopo il ripristino si rilancia `./scripts/setup_dashboard.sh`. Va rilanciato
anche sullo stesso server, perché ricreare il database azzera i permessi di connessione.

Su Windows (PowerShell) l'ultima riga diventa:
`Get-Content (Get-Item restore/db/fantabasket*.sql).FullName | docker compose exec -T postgres psql -q -U fantabasket -d fantabasket`

**klra** (se nel backup c'è `db/klra.sql`): prima utente, database e permessi di sola lettura (ricreare il
database della lega li azzera), poi i suoi dati:
```bash
{ printf "\\set pw '%s'\n" "$(cat secrets/pg_password_klra.txt)"; cat fantabasket-klra/setup_db.sql; } \
  | docker compose exec -T postgres psql -U fantabasket -d fantabasket -v ON_ERROR_STOP=1 -q
cat restore/db/klra.sql | docker compose exec -T postgres psql -q -U klra -d klra
```
Con `-U klra` le tabelle restano di klra (il dump è senza proprietari): se si caricassero come `fantabasket`, klra
non potrebbe più scriverle. Poi `docker compose up -d klra`.

**QF Games** (v8.11.0): il bot dei giochi usa un utente suo, proprietario delle tabelle `giochi_*`. Il dump le ricarica
come `fantabasket`: prima di avviarlo si rilancia lo script dei permessi (la password, se manca, la crea deploy.sh;
a mano: `openssl rand -hex 24 > secrets/pg_password_giochi.txt`):
```bash
{ printf "\\set pw '%s'\n" "$(cat secrets/pg_password_giochi.txt)"; cat fantabasket-giochi/setup_db.sql; } \
  | docker compose exec -T postgres psql -U fantabasket -d fantabasket -v ON_ERROR_STOP=1 -q
```

### 3.4 Database del bot aste

**Backup dalla v8.7.0** (nel MANIFEST la versione, o in `db/fantabasket.sql` c'è `CREATE TABLE public.aste`): le aste
sono già nel dump del punto 3.3, **non serve altro**. Al primo avvio il bot aste vede le tabelle piene e non importa
niente.

**Backup di prima della v8.7.0**, su un database **nuovo** (server nuovo, volume vuoto): copia il file nel volume come
qui sotto; al primo avvio il bot aste lo importa da solo in Postgres (nei log: «Aste importate da /data/aste.db»).
Sul **server di sempre**, dove le tabelle delle aste ci sono già con le aste di adesso, invece:
```bash
docker compose stop bot-aste-beta
docker compose run --rm --no-deps -v "$PWD/restore/db:/restore:ro" bot-aste-beta python reimporta_aste.py /restore/aste.db --sostituisci
docker compose start bot-aste-beta
```
(una transazione: se qualcosa non torna non cambia niente.)

Il file nel volume, per i backup vecchi su un server nuovo (o per tornare a una versione di prima della v8.7.0), va copiato **a bot aste fermo**, togliendo prima i file `-wal`/`-shm` del database
vecchio (se restassero, SQLite li applicherebbe al file nuovo rovinandolo):
```bash
docker compose create --build bot-aste-beta
docker compose run --rm --no-deps --entrypoint sh bot-aste-beta -c "rm -f /data/aste.db-wal /data/aste.db-shm"
docker compose cp restore/db/aste.db bot-aste-beta:/data/aste.db
```

### 3.5 Avvio e verifica

```bash
docker compose up -d --build postgres gas-router bot-main bot-aste-beta loucabot ipanchinari giochi klra
docker compose logs -f bot-main bot-aste-beta     # Ctrl+C per uscire
```
- bot principale: `/menu` risponde e `/roster` mostra le squadre;
- bot aste: `/aste` mostra le aste in corso (le aste chiuse o in pareggio vengono
  riprese da sole pochi secondi dopo l'avvio);
- canale log: arriva il messaggio di avvio con la versione;
- loucabot: `/classifica` e `/quasi_cup` rispondono (risultati, Quasi Cup e calendario dei playoff sono nel database
  principale, quindi nel dump: non serve altro).

---

## 4. Emergenza senza il dev (admin)

**Prima scrivi al dev.** Se non risponde entro qualche ora:

- **con la passphrase** (sezione 5): il ripristino normale (sezione 3.0). Usa i bot veri: i GM non si accorgono di
  niente;
- **senza passphrase**: bot nuovi. Su Telegram `@BotFather` → `/newbot` per il bot principale, loucabot e
  IPanchinari (il bot aste solo se ci sono aste aperte), poi
  ```bash
  bash scripts/ripristina.sh backup_progettone_AAAAMMGG_HHMM.zip --emergenza      # Windows: scripts\ripristina.cmd … --emergenza
  ```
  Chiede i token nuovi e il tuo ID Telegram (diventa `dev_id`, così puoi usare `/backup`), fa ripartire il minimo
  vitale e alla fine elenca cosa fare a mano (i punti 2, 4 e 6 qui sotto). Senza i token di Apps Script i fogli Google
  non si aggiornano: i bot funzionano lo stesso.

### Bot di emergenza a mano (token non disponibili)
1. Su Telegram apri `@BotFather` → `/newbot` → salva il token. Ripeti per gli altri bot.
2. Bot principale: amministratore del canale principale, del gruppo admin e del canale log.
   Bot aste: amministratore del canale aste e del gruppo admin.
3. Metti i token in `secrets/bot_token_main.txt`, `secrets/bot_token_aste_beta.txt`, `secrets/bot_token_loucabot.txt` e `secrets/bot_token_ipanchinari.txt`. IPanchinari deve essere amministratore del canale Panchinari.
4. Se hai ricreato canali o gruppi, aggiorna gli ID in `config/globals.json`.
5. In `config/globals.json` metti il tuo ID Telegram come `dev_id`: così puoi usare `/backup`.
6. Avvisa i GM del cambio di bot.

⚠️ **Mai due istanze con lo stesso token insieme**: si bloccano a vicenda. Con token
diversi non ci sono conflitti tecnici, ma i database sono separati.

### Quando il dev torna
1. Dal bot di emergenza: `/backup` (con il tuo `dev_id`) e gira lo zip al dev.
   In alternativa, dal computer di emergenza:
   ```bash
   docker compose exec -T postgres pg_dump --clean --if-exists --no-owner -U fantabasket fantabasket > db_aggiornato.sql
   docker compose cp bot-aste-beta:/data/aste.db aste_aggiornato.db   # solo prima della v8.7.0: dopo, le aste sono nel dump
   ```
2. Il dev lo ripristina sul server con lo script (sezione 3.0, coi secrets del server). Nella config del backup di
   emergenza il `dev_id` è quello dell'admin: va rimesso quello del dev in `config/globals.json`.
3. Spegni l'emergenza (`docker compose down`) **solo dopo** che il dev conferma che il
   server è tornato operativo.

---

## 5. Secrets nel backup (dev)

I secrets entrano nel backup **solo cifrati**, e la cifratura avviene sul server, fuori
dai bot: il bot main vede solo il file già cifrato (`secrets/cifrati/`, montato in sola
lettura) e lo allega allo zip.

```bash
cd ~/bots/fantabasket-progettone && ./scripts/cifra_secrets.sh
```
- chiede la passphrase due volte, poi la richiede per verificare che il file si decifri;
- **va rilanciato ogni volta che cambi un file in `secrets/`** (la didascalia del backup
  mostra la data dei secrets inclusi: se è vecchia, rilancia);
- la passphrase sta nel password manager, mai sul server né su Telegram;
- se vuoi che un admin di fiducia possa ripristinare tutto anche senza di te, dagli la
  passphrase: con quella il ripristino usa i bot veri e i GM non si accorgono di niente.

Senza `secrets/cifrati/secrets.tar.gpg` il backup funziona lo stesso, con l'avviso
"secrets non inclusi" nella didascalia.

---

## 6. Minimo vitale (v8.11.0, `--minimo` dalla v8.12.0)

Quando il server è giù e serve far ripartire **solo l'indispensabile**, in fretta, anche su un portatile: la lega
deve poter schierare le formazioni, calcolare e convalidare le giornate e non perdere le aste in corso. Tutto il
resto può aspettare il ripristino completo (sezione 3).

**Cosa serve davvero** (in ordine):

| Servizio | Perché | Quando è indispensabile |
|---|---|---|
| `postgres` | tutti i dati: senza, niente | sempre |
| `bot-main` | accessi, roster, trade, backup (`/backup`) | sempre |
| `loucabot` | calcolo, convalida, classifica, playoff | in stagione (regular season e playoff) |
| `ipanchinari` | formazioni e panchine | nei giorni di partita |
| `bot-aste-beta` | le aste (riprende da sola quelle scadute mentre era spento) | solo se ci sono aste aperte (FA, RFA) |

**Può aspettare:** `giochi` (QF Games), `klra` (sistemi alternativi, solo consultazione), `gas-router` (i fogli si
riallineano al primo sync dopo), `nocodb`.

**Come:** `bash scripts/ripristina.sh backup_progettone_AAAAMMGG_HHMM.zip --minimo` (Windows:
`scripts\ripristina.cmd … --minimo`): avvia postgres, gas-router, bot principale, loucabot e IPanchinari, più il bot
aste se nel database ci sono aste aperte. A mano:
1. Sezioni 3.1–3.3: codice, backup, secrets e dump del database (per i secrets basta la passphrase).
2. Avvia solo quelli che servono:
   ```bash
   docker compose up -d --build postgres bot-main loucabot ipanchinari
   docker compose up -d --build bot-aste-beta          # solo con aste aperte
   ```
   Se compose si lamenta di un file di `secrets/` di un servizio che non avvii, crea un file vuoto con quel nome:
   quel servizio resta spento comunque.
3. Controlli, nell'ordine:
   - canale log: il messaggio di avvio di ogni bot;
   - bot principale: `/menu`, poi `/dev_salute` (salute del database, anche delle aste);
   - loucabot: `/classifica` e le giornate da convalidare nel gruppo admin (le notti saltate mentre era spento si
     calcolano alla prima convalida);
   - IPanchinari: la formazione della prossima giornata si apre e si salva;
   - bot aste: `/aste` (quelle scadute vengono chiuse o firmate pochi secondi dopo l'avvio).
4. Appena puoi, il ripristino completo (sezione 3) e poi gli altri bot: `docker compose up -d --build postgres gas-router bot-main bot-aste-beta loucabot ipanchinari giochi klra` (dashboard e mini app solo con Luca, sezione 7).

⚠️ Come sempre: **mai due istanze con gli stessi token** (sezione 4). Se il server vecchio potrebbe ripartire da solo,
spegnilo prima (`docker compose down`) o togli la rete.

---

## 7. Dashboard del Dev, mini app e bot «Quasi Fanta»: solo con Luca

Non fanno parte del ripristino (vedi in cima). Quando Luca c'è, dopo che i bot sono ripartiti:

1. Il deploy di una versione (anche la stessa): ricrea i secrets che mancano (utenti PostgreSQL di dashboard e mini app,
   password della dashboard, chiave della mini app dal token di `secrets/bot_token_miniapp.txt`), il certificato della
   dashboard in LAN (`secrets/dashboard_lan/`, con un'autorità nuova se manca: va reinstallata sul telefono), la coda
   (`fantabasket-dashboard/coda.sql`), il firewall della mini app (sudo), e accende `dashboard`, `dashboard-lan`, `miniapp`
   e `quasifanta` (v9.4.12, il bot di manutenzione della mini app: utente PostgreSQL suo, password in
   `secrets/pg_password_quasifanta.txt` creata dal deploy, token in `secrets/bot_token_miniapp.txt`).
2. Tailscale sul server nuovo: `sudo tailscale serve --bg --https=8443 http://localhost:8095` (dashboard) e
   `sudo tailscale funnel --bg --https=443 http://127.0.0.1:8096` (mini app). Se il nome del server cambia, cambia anche
   l'indirizzo: va aggiornato su BotFather (bot «Quasi Fanta» → Configure Mini App e Menu Button).
3. Prova: la dashboard da `https://<ip>:8094` in LAN e dalla tailnet, la mini app da Telegram, `/stato` al bot «Quasi Fanta».
4. Se la mini app non deve essere ancora di tutti: `/tester` al bot «Quasi Fanta» (i tester tornano col backup; il deploy
   mette «solo tester» solo se la regola non c'è).
5. Se il numero del bot della mini app è cambiato (bot nuovo su BotFather), il deploy riscrive
   `dashboard_config.miniapp_bot_id` dal token: poi `docker compose restart bot-main bot-aste-beta loucabot ipanchinari giochi klra`.

Senza questi passi i bot vanno lo stesso: la coda della dashboard resta vuota e non dà fastidio a nessuno.

