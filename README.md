# Fantabasket Progettone

Un progetto **hobbistico**: un gruppo di bot Telegram che gestisce **una lega fantasy NBA
giocata tra amici** (24 squadre). Lo usano solo i membri della lega (più qualche ospite per i
giochi) e gira su un piccolo server di casa.

## Perché esiste

Le formazioni si schierano su Yahoo Fantasy Basketball, ma la lega ha regole sue che Yahoo
non gestisce: contratti pluriennali, salary cap, aste per i free agent, trade con scelte al
draft, contratti da rookie, panchine e un calendario proprio con punteggi calcolati da noi.
Per anni tutto questo si è fatto a mano su un foglio condiviso. I bot automatizzano i conti e
le procedure e tengono il foglio aggiornato.

## Cosa fanno

- **Contratti e cap**: contratti pluriennali, tetto salariale e minimo, dead money dei tagli,
  eccezioni per infortunio, rinnovi.
- **Aste**: aste a tempo in un canale Telegram per i free agent, anche ristrette (RFA) con
  diritto di pareggio.
- **Trade**: proposta, controlli (cap, roster, regole sulle scelte), voto e approvazione; registro
  di tutti i movimenti, con le azioni degli admin annullabili o correggibili dal bot.
- **Draft e rookie**: scelte, lottery, diritti e contratti da rookie; cambio di stagione guidato.
- **Campionato**: calendario della lega allineato a quello NBA, fantapunti dai tabellini delle
  partite (anche in diretta), risultati convalidati da un admin, classifiche, Quasi NBA Cup e
  playoff col tabellone, gli spareggi spiegati e immagini per tutto.
- **Formazioni**: panchine mandate dai GM come messaggio, quintetti, avvisi su infortuni e
  giocatori ceduti.
- **What-if**: le stesse giornate rigiocate con sistemi di punteggio inventati dai GM, sempre
  segnate come **non ufficiali** e separate dai dati veri.
- **Giochi**: QF Games, giochi sui dati della lega e dell'NBA (Higher or lower, Indovina il
  /player), da soli o 1 contro 1 nel gruppo, con classifiche e statistiche; e le Fantaschedine,
  scommesse coi fantasoldi su partite e giocatori con le quote di loucabot.
- **Storia della lega**: genealogia dei GM di ogni franchigia e, man mano, gli archivi degli anni
  prima del bot (draft, classifiche, trofei).
- **Foglio della lega**: il Google Sheet condiviso resta aggiornato in automatico.
- **Mini app «Quasi Fanta»**: la lega dentro Telegram a schermate (squadra, giornata col live notte per notte, classifica,
  trade a più squadre, aste live FA e RFA, simulatore della partita, giochi, gestione per gli admin); le azioni le fanno
  sempre i bot. Per ora solo per alcuni tester.
- **Dashboard del Dev**: tutti i comandi dei bot come strumenti da un browser, pagine grafiche, dati e impersonazione,
  solo dalla rete di casa e dalla tailnet.

## Architettura

Tutto gira con Docker Compose. I bot non si chiamano tra loro: condividono un database
PostgreSQL, ognuno scrive solo le sue tabelle; quelli che non devono scrivere i dati della lega
(klra e QF Games) hanno un utente PostgreSQL che lì può solo leggere.

```
 FONTI                            I BOT                              TELEGRAM
                               ┌────────────────────┐
 Basketball-Reference ───────► │ bot-main           │ ──┐
   medie stagionali            │ contratti, cap,    │   │            chat private
                               │ trade, ruoli, draft│   │            canale principale
                               └────────────────────┘   │            gruppo della lega
                               ┌────────────────────┐   │            gruppo admin
                               │ bot-aste-beta      │ ──┤            canale aste
                               │ aste FA e RFA      │   ├──────────► canale panchine
                               └────────────────────┘   │            canali di log
 ESPN (dati pubblici) ───────► ┌────────────────────┐   │
   calendario NBA, tabellini,  │ loucabot           │ ──┤
   infortuni, roster           │ calendario, punti, │   │
                               │ risultati, playoff │   │
                               └────────────────────┘   │
                               ┌────────────────────┐   │
                               │ ipanchinari        │ ──┤
                               │ panchine, quintetti│   │
                               └────────────────────┘   │
                               ┌────────────────────┐   │
                               │ giochi (QF Games)  │ ──┤
                               │ legge la lega      │   │
                               └────────────────────┘   │
                               ┌────────────────────┐   │
                               │ klra (what-if)     │ ──┘
                               │ legge la lega      │
                               └────────────────────┘
                                         │
                                         ▼
     ┌───────────────────────────────────────────────┐
     │ PostgreSQL: database della lega               │   config/, secrets/ (solo sul server)
     │  · public: i dati nati nel bot (anche le aste)│   NocoDB (sola lettura, rete di casa)
     │  · storico: gli archivi importati, a parte    │
     │ + database separato per klra                  │
     │ + coda della dashboard e della mini app       │ ◄── dashboard (casa, tailnet)
     └───────────────────────────────────────────────┘ ◄── miniapp ◄── Telegram (Funnel)
                                                         ◄── quasifanta (manutenzione)

 Google Sheets ◄── gas-router ◄── bot-main  (roster, scelte, statistiche)
 (foglio lega)   (Apps Script) ◄── loucabot  (calendario, risultati)
```

| Servizio        | Ruolo                                                                      |
|-----------------|----------------------------------------------------------------------------|
| `bot-main`      | Bot principale: contratti, cap, trade, tagli, draft, ruoli, stagione, admin, backup |
| `bot-aste-beta` | Aste dei free agent (FA e RFA)                                             |
| `loucabot`      | Il campionato: calendario, tabellini e fantapunti, risultati, classifiche, Cup, playoff |
| `ipanchinari`   | Panchine dai messaggi dei GM e quintetti                                   |
| `giochi`        | QF Games: i giochi della lega; scrive solo le sue tabelle, il resto lo legge |
| `klra`          | What-if coi sistemi di punteggio alternativi; database suo, sola lettura su quello della lega |
| `gas-router`    | Ponte interno verso Google Apps Script                                     |
| `postgres`      | Database                                                                   |
| `miniapp`       | Mini app di Telegram per la lega (l'unica cosa su internet, con Tailscale Funnel); le richieste vanno ai bot dalla coda nel database, firmate da Telegram |
| `quasifanta`    | Il bot da cui si apre la mini app; per il Dev la manutenzione: riavvio, stato, accessi, indirizzi bloccati, tester |
| `dashboard`     | Dashboard del Dev: i comandi dei bot come strumenti (li eseguono i bot), solo dalla rete di casa e dalla tailnet |
| `dashboard-lan` | HTTPS in casa per dashboard e NocoDB (Caddy, certificato proprio)          |
| `nocodb`        | Consultazione delle tabelle in sola lettura, solo dalla rete di casa       |

Una giornata tipo: i quintetti si bloccano alla prima partita NBA, loucabot segue le partite
dai tabellini ESPN, la mattina dopo l'ultima notte calcola i risultati e un admin li convalida
prima che finiscano sul foglio e sul canale.

## Dati

- **ESPN** (pagine pubbliche delle partite): calendario NBA, risultati, tabellini, infortuni,
  squadre dei giocatori.
- **Basketball-Reference**: medie stagionali, da cui si calcola la fantamedia di ogni
  giocatore con la formula della lega.
- **Yahoo**: solo le posizioni in cui ogni giocatore può essere schierato, importate a mano.
  Nessuna statistica, punteggio o classifica di Yahoo viene salvata o mostrata.

**Dati del bot e dati importati restano sempre distinti**: quello che nasce nel bot (dalla
stagione 2026-27) sta nelle tabelle normali ed è completo; quello che arriva da fuori (gli
archivi degli anni prima, anche parziali) sta in uno schema a parte, `storico`, e non entra mai
nei calcoli della stagione.

Credenziali, ID e configurazione della lega stanno solo sul server (Docker secrets e file
esclusi dal repo).

## Documentazione

- [MIGRATION.md](MIGRATION.md): stato del progetto, regole di lavoro, decisioni e cose da fare.
- [docs/RECOVERY.md](docs/RECOVERY.md): backup, ripristino e minimo vitale. Il ripristino è un comando: `bash scripts/ripristina.sh BACKUP.zip` (Windows: `scripts\ripristina.cmd BACKUP.zip`).
- [docs/regolamento_e_codice.md](docs/regolamento_e_codice.md): dove il regolamento sta nel codice.
- [docs/FUNZIONI_PER_FASE.md](docs/FUNZIONI_PER_FASE.md): cosa si può fare in ogni fase della stagione.
- [docs/regole_codice_web.md](docs/regole_codice_web.md): come è organizzato il codice di dashboard e mini app, e le regole da rispettare.
- [docs/PASSAGGIO_STAGIONE.md](docs/PASSAGGIO_STAGIONE.md): il cambio di stagione.
- [docs/AZIONI_ANNULLABILI.md](docs/AZIONI_ANNULLABILI.md): quali azioni si annullano o si correggono dal bot.
- [tests/README.md](tests/README.md): le prove, che girano solo in locale.

| Bot | Guida GM | Guida admin | Guida dev | Novità |
|---|---|---|---|---|
| Principale | [GM](fantabasket-main/docs/guida_gm.md) | [admin](fantabasket-main/docs/guida_admin.md) | [dev](fantabasket-main/docs/guida_dev.md) | [CHANGELOG](fantabasket-main/CHANGELOG.md) |
| [Aste](fantabasket-aste-beta/README.md) | [GM](fantabasket-aste-beta/docs/guida_gm.md) | [admin](fantabasket-aste-beta/docs/guida_admin.md) | [dev](fantabasket-aste-beta/docs/guida_dev.md) | [CHANGELOG](fantabasket-aste-beta/CHANGELOG.md) |
| [loucabot](fantabasket-loucabot/README.md) | [GM](fantabasket-loucabot/docs/guida_gm.md) | [admin](fantabasket-loucabot/docs/guida_admin.md) | [dev](fantabasket-loucabot/docs/guida_dev.md) | [CHANGELOG](fantabasket-loucabot/CHANGELOG.md) |
| [IPanchinari](fantabasket-ipanchinari/README.md) | [GM](fantabasket-ipanchinari/docs/guida_gm.md) | [admin](fantabasket-ipanchinari/docs/guida_admin.md) | [dev](fantabasket-ipanchinari/docs/guida_dev.md) | [CHANGELOG](fantabasket-ipanchinari/CHANGELOG.md) |
| [QF Games](fantabasket-giochi/README.md) | [GM](fantabasket-giochi/docs/guida_gm.md) | — | [dev](fantabasket-giochi/docs/guida_dev.md) | [CHANGELOG](fantabasket-giochi/CHANGELOG.md) |
| [klra](fantabasket-klra/README.md) | — | — | nel README | [CHANGELOG](fantabasket-klra/CHANGELOG.md) |
| [Mini app](fantabasket-miniapp/README.md) | [GM](fantabasket-miniapp/docs/guida_gm.md) | [admin](fantabasket-miniapp/docs/guida_admin.md) | [dev](fantabasket-miniapp/docs/guida_dev.md) | nel [CHANGELOG del principale](fantabasket-main/CHANGELOG.md) |
| Dashboard | [GM](fantabasket-dashboard/docs/guida_gm.md) | [admin](fantabasket-dashboard/docs/guida_admin.md) | [dev](fantabasket-dashboard/docs/guida_dev.md) | nel [CHANGELOG del principale](fantabasket-main/CHANGELOG.md) |
| [Quasi Fanta](fantabasket-quasifanta/README.md) | — | — | nel README e nella guida dev della mini app | [CHANGELOG](fantabasket-quasifanta/CHANGELOG.md) |

La versione del progetto è l'ultima voce del [CHANGELOG del bot principale](fantabasket-main/CHANGELOG.md);
ogni rilascio la annuncia sul canale di log, insieme al messaggio per i GM.

## Tecnologie

Python 3.12 · python-telegram-bot · PostgreSQL 16 · Typst · FastAPI · Google Apps Script ·
Docker Compose

## Note

Non affiliato a Yahoo, alla NBA, a ESPN o a
Basketball-Reference, né approvato da loro. I marchi appartengono ai rispettivi proprietari.
