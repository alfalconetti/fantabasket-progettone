# Changelog — Fantabasket Main Bot

## v1.1 (2026-08-07)

### Bug fix
- **`get_roster_team_at`**: fix event sourcing — la query ora prende l'ultima transazione per ogni giocatore (qualsiasi tipo, inclusi tagli) e filtra su `team_id_a = team_id` tramite subquery SQL. Prima non filtrava per team e restituiva giocatori di tutti i team.
- **`/roster <data>`**: aggiunto guard per roster vuoto prima di invocare Typst — evita crash "invalid dimensions" / "Photo_invalid_dimensions".
- **`/roster <data>`**: aggiunto supporto formato data `DD-MM-YYYY` oltre a `DD-MM-YY`.
- **`/roster <data>`**: aggiunto safeguard su date future e date precedenti alla prima transazione nel DB.
- **`/edit_trade`**: rimosso `CommandHandler("edit_trade")` duplicato dalla lista handler globale (era già entry point di `conv_edit`).
- **`/bozze_trade`**: l'elenco bozze ora mostra `bozza_num` invece di `trade_id`.
- **`_testo_riepilogo`**: il titolo "Bozza trade #N" ora usa `bozza_num` invece di `trade_id`.
- **Validatore trade**: aggiunto check ownership giocatori — verifica che ogni giocatore ceduto appartenga effettivamente al roster del team cedente.
- **Keyboard trade non valida**: trade con errori di validazione mostrano solo "Modifica" ed "Elimina", non i bottoni per proporre/ufficializzare.
- **Età media roster**: calcolata su anni interi compiuti invece di anni decimali.

### Nuove feature
- **`/assets [team_id]`**: nuovo comando (pubblica anche nei gruppi) che genera un PNG con roster completo, pick divise per anno in griglia 3 colonne (★ proprie, ○ altrui), e diritti rookie con numero pick e anno draft. Usa `assets.typ`.
- **Backup automatico**: `scheduler.py` con pg_dump + zip config — giornaliero (00:00 e 12:00) al `log_channel_id_main`, settimanale (domenica 00:30) all'admin group, shutdown automatico.
- **Error handler**: errori non gestiti loggati su `log_channel_id_main` e in privato al dev.
- **`/backup`** (solo dev): invia backup manuale al canale log.
- **`/reboot`** (solo dev): riavvia il bot.
- **Notifica avvio**: messaggio su `log_channel_id_main` ad ogni avvio con versione e orario.
- **Scope comandi Telegram**: gruppi vedono solo `roster` e `assets`; privato aggiunge `menu`; admin e dev hanno tutti i comandi.
- **Ordinamento roster**: uniformato tra roster attuale e storico — importo DESC, cognome ASC.

### Aggiornamenti tecnici
- `python-telegram-bot` aggiornato da 21.6 a 22.8 con `[job-queue]`.
- `log_channel_id_main` in `globals.json` per canale log separato dal bot aste.

## v1.2 (2026-08-07)

### Refactor
- **`utils.py`** nuovo: centralizza `ROME`, `format_dt`, `format_dt_short`, `normalizza`, `cognome`. Tutti i file usano da qui invece di definire `ZoneInfo("Europe/Rome")` inline.
- **`log_buffer.py`** nuovo: buffer in memoria (maxlen=200) per `/dev_log`. Installato all'avvio in `bot.py`.
- **`handlers/dev.py`** nuovo: tutti i comandi dev unificati — `/dev`, `/dev_version`, `/dev_log`, `/dev_trade`, `/dev_pg`, `/dev_roster`, `/job_status`, `/broadcast`.
- **`database.py`**: aggiunte `ping()` e `get_ultime_trade_approvate()`.
- **`handlers/dev_player.py`**: `/dev_pg` e `/dev_roster` spostati in `handlers/dev.py`.

### Nuove feature
- **Healthchecks.io**: ping ogni 5 minuti se `HEALTHCHECK_URL` è configurato nel docker-compose.
- **`/broadcast`** (solo dev): invia messaggio in privato a tutti i GM con riepilogo successi/falliti sul canale log.
- **`/dev_log [N]`**: ultime N righe di log in memoria (default 30, max 100).
- **`/dev_trade [N]`**: ultime N trade approvate dal DB (default 10).
- **`/job_status`**: lista dei job attivi nella JobQueue con prossima esecuzione.

### Aggiornamenti tecnici
- `aiohttp` aggiunto ai requirements (necessario per healthcheck ping).
- Scope comandi Telegram aggiornato con tutti i nuovi comandi dev.

## v1.3 (2026-08-07)

### Nuove feature
- **`/palette`**: nuovo comando per personalizzare i colori del roster/assets PNG — `colore_header`, `colore_riga1`, `colore_riga2`, `colore_sezione`, `colore_pick`, `colore_diritti`. Anteprima live via Typst prima di salvare.
- **`/set_fase`**: passaggio a `offseason-rinnovi` incrementa automaticamente `stagione_corrente`; `mercato_aperto` si aggiorna automaticamente in base alla fase.
- **`richiede_fase` decorator**: blocca comandi fuori dalla fase corretta con messaggio configurabile.
- **`FASI_TRADE_APERTE`**: costante in `settings.py` condivisa da trade, tagli, DPE e attiva_diritti.

## v1.4 (2026-08-07)

### Nuove feature
- **`/attiva_diritti`** (`handlers/rookie.py`): attivazione diritti 2nd pick con selezione giocatore, scelta importo/anni, conferma. Annuncio sul canale principale al completamento.
- **`/taglia`** (`handlers/tagli.py`): taglio giocatori con preview impatto cap, conferma, scrittura DB. Tagli 1x1 gratuiti (max 3/stagione); se esauriti il taglio è bloccato. Annuncio sul canale principale.
- **`/dpe`** (`handlers/dpe.py`): Disabled Player Exception — flusso GM → approvazione admin (gruppo admin) → scrittura tabella `dpe` in PostgreSQL → annuncio canale. Pre-deadline libera slot; post-deadline nessuno slot liberato.
- **`handlers/helpers.py`** (nuovo): `log_job_error` e `log_warn` per loggare eccezioni dei job schedulati su `log_channel_id_main` e in privato al dev.
- **Migrazione DB automatica**: `migrate_db()` chiamata all'avvio — crea tabella `dpe` se non esiste.

### Bug fix
- **Bot aste beta — `/me`**: cap occupato ora calcolato correttamente in offseason (165M di riferimento invece di 150M fisso). Fix in `pg_client.get_cap_totale` — usa `cap_limite()` invece di `cap_massimo()`.
- **Bot aste beta — `settings_aste.json`**: aggiunto `cap_offseason: 165` e `cap_massimo_offseason: 165`.
- **`/attiva_diritti`**: aperto a tutte le `FASI_TRADE_APERTE` invece di solo `offseason-rinnovi`.
- **Tagli 1x1**: rimossa opzione "taglia con impatto" quando i tagli gratuiti sono esauriti — il taglio è semplicemente bloccato.
- **Scheduler job**: errori in `backup_giornaliero`, `backup_settimanale`, `_bref_scraper_job` ora loggati via `log_job_error` invece di sparire silenziosamente.
- **Annunci canale trade**: nome admin nel formato "Nome (@tag)" per accountability.

### Aggiornamenti tecnici
- `cap_occupato_team` in `database.py` aggiornato per includere DPE nel calcolo del cap.

## v1.4.10 (2026-08-08)

### Bug fix
- **`roster.typ` / `assets.typ`**: fix font Liberation Sans mancante nel container — aggiunto `fonts-liberation` al Dockerfile.
- **Testo adattivo WCAG**: colori testo su sfondo personalizzabile ora calcolati in Python (`roster.py`) con luminanza WCAG (soglia 0.179) e passati a Typst come parametri. Eliminato calcolo in Typst che causava errori di tipo.
- **Footer**: usa `c_dark` quando `colore_sezione` non è impostato; usa `c_sezione` se personalizzato. Testo footer calcolato sul colore effettivo del footer (non su `c_sezione` che potrebbe differire).
- **`/palette` — Riprova**: fix crash su messaggio foto — usa `reply_text` + disabilita bottoni vecchio messaggio.
- **`/palette` — Indietro**: disabilita bottoni messaggio precedente prima di mandare il menu.
- **`/palette` — timeout**: `conversation_timeout=300` ora gestisce correttamente la scadenza via fallback.
- **`/palette` — `/annulla`**: `CommandHandler("annulla")` aggiunto ai fallbacks del ConversationHandler.
- **Annunci canale admin**: accountability in tutti i messaggi canale generati da azioni admin — formato "Nome (@tag)".

## v1.4.11 (2026-08-08)

### Bug fix / miglioramenti
- **`/dpe`**: aggiunto ai `BotCommand` nello scope GM.
- **`/annulla` globale**: nuovo handler con `group=-1` che pulisce `user_data` e termina qualsiasi conversazione attiva. Aggiunto a `cmd_gm` con descrizione "Esci da qualsiasi conversazione bloccata".

## v1.4.12 (2026-08-08)

### Nuove feature
- **`/menu` dinamico per fase**: mostra solo i bottoni disponibili nella fase corrente — Trade/Tagli/Rookie solo in `FASI_TRADE_APERTE`, DPE solo in `regular-season-fa/deadline`, Roster/Assets sempre visibili.
- **Assets via menu**: aggiunto bottone 📋 Assets nel menu principale con selezione squadra via bottoni (analogo a Roster).
- **DPE via menu**: aggiunto bottone 🏥 DPE nel menu principale quando disponibile.
- **Riepilogo cap admin**: il bottone "Cap" nel pannello admin mostra ora riepilogo completo per tutte le squadre — contratti, tagli, penalità, DPE, totale vs limite, stato ✅/🔴.

## v1.4.13 (2026-08-08)

### Bug fix
- **Trade builder da menu**: i bottoni Build e Import nel menu trade ora usano callback_data dedicati (`menu_trade_build`, `menu_trade_import`) registrati come entry_point nei rispettivi ConversationHandler — evita il bypass di PTB che impediva l'avvio della conversazione.

## v1.4.14 (2026-08-08)

### Miglioramenti
- **`/bozze_trade`**: riscritta con bottoni InlineKeyboard — ogni bozza mostra i GM coinvolti (`GM1 ↔ GM2`), cliccando si apre il riepilogo con i bottoni azione (Modifica/Elimina/Proponi). Stessa visualizzazione per trade in attesa di voto.

## v1.4.15 (2026-08-08)

### Bug fix
- **Admin panel — situazione cap**: fix `settings.cap_limite()` → `settings.luxury_cap()` (la funzione corretta nel bot main).

### Miglioramenti
- **Menu admin**: aggiunto bottoni DPE, Attiva diritti, Cambia fase, Annulla trade — non solo Trade/Tagli/Cap.

## v1.4.16 (2026-08-08)

### Miglioramenti
- **DPE admin**: dal menu admin la DPE viene applicata direttamente (admin già autorizza), senza passare per il gruppo admin. Flusso: seleziona team → seleziona giocatore con preview importo → conferma → DB + annuncio canale con tag admin.

## v1.4.17 (2026-08-08)

### Bug fix
- **`admin_panel`**: fix `NameError cb_adm_dpe_team` — funzioni DPE admin mancanti inserite correttamente.
- **`check_cap_stagionale`**: fix logica errata — ora confronta cap occupato totale vs `n_teams × cap_regular` invece di calcolare margine su delta offseason/RS. Mostra anche i singoli team già oltre il limite RS.

### Miglioramenti
- **Annulla trade da menu admin**: ora mostra lista delle ultime 15 trade approvate con bottoni, riepilogo e conferma prima del rollback.

## v1.4.18 (2026-08-08)

### Bug fix
- **Set fase da menu admin**: fix — ora chiama `cmd_set_fase` direttamente invece di mostrare una keyboard i cui callback non venivano intercettati dopo `ConversationHandler.END`.

## v1.4.19 (2026-08-08)

### Miglioramenti
- **Riepilogo cap admin**: header mostra esplicitamente il limite per squadra con nota "(offseason)" quando applicabile.

## v1.5.0 (2026-08-08)

### Nuove feature
- **Autocap/Autoslot anticipato**: GM può richiedere cap/slot temporaneo (+48h) in caso di trade notturna non ancora ufficializzata. Il cap anticipato viene sommato al cap libero reale per permettere offerte. Notifica al gruppo admin con bottone Reset.
- **Reset con check**: al Reset l'admin riceve avviso se il team andrebbe in negativo senza il cap anticipato (trade non ancora ufficializzata). Il reset è bloccato in quel caso.
- **Pulizia automatica**: job alle 3:00 pulisce cap/slot anticipati scaduti e notifica admin. Se il team è in negativo dopo la pulizia, avviso urgente.
- **Display cap anticipato**: `/me` e dettaglio team mostrano cap/slot anticipato attivo con nota scadenza.

### Bug fix
- **`_cap_libero`**: ora usa `cap_limite()` (165M offseason, 150M RS) invece di `cap_massimo()` fisso — un GM in offseason aveva 15M in meno di cap disponibile per le offerte.

## v1.5.3 (2026-08-09)

### Bug fix
- **DPE — slot**: ora libera sempre uno slot indipendentemente dalla fase (pre/post deadline). Lo slot viene escluso da `get_roster_count` tramite la tabella `dpe`.
- **DPE — cap**: `get_cap_contratti` ora usa `importo_dpe` quando disponibile per quella stagione, sia nel bot aste che nel calcolo cap.
- **`get_slot_totale`**: accetta `stagione` per escludere giocatori con DPE attiva dal conteggio roster.

## v2.0.2 (2026-08-09)

### Nuove feature
- **GAS Client** (`gas_client.py`): modulo per inviare aggiornamenti roster al GAS Router dopo ogni transazione. Chiamate automatiche dopo trade, taglio, firma rookie, DPE.
- **`/sync_sheets`**: comando dev per sincronizzazione manuale completa di tutti i 24 team su Google Sheets.

## v2.0.12 (2026-08-11)

### Nuove feature
- **Decadimento contratti**: nuovo comando `/decadimento` per segnalare contratti decaduti (ritiro, firma in altra lega, ecc.). Flusso GM → approvazione admin → DB + annuncio canale. Contratto disattivato, impatti tagli futuri cancellati, slot roster liberato. Disponibile anche da menu admin (diretto senza approvazione).
- `registra_decadimento()` in `database.py`: inserisce transazione `tipo='decadimento'` con `team_id_a=NULL` per l'event sourcing, disattiva contratto, cancella impatti tagli futuri.

## v2.0.15 (2026-08-15)

### Nuove feature
- **Settings unificato**: `settings_main.json` e `settings_aste.json` sostituiti da un unico `settings.json` con nomi chiari e senza duplicazioni. Chiavi rinominate: `luxury_cap`→`cap_offseason`, `cap_massimo`→`cap_regular`, `max_roster`→`roster_max`, `min_roster`→`roster_min_regular`, ecc.
- **`/settings`**: comando admin per visualizzare e modificare le settings dal bot. Log automatico su canale log. Uso: `/settings` per visualizzare, `/settings chiave valore` per modificare.
- **BotCommand bot aste**: comandi registrati su Telegram con scope corretto (GM e admin).
- **Scadenza diritti 2nd round**: job giornaliero che avvisa 10 giorni prima della trade deadline + bottone conferma admin. Parametro `trade_deadline` in `globals.json`.

## v2.0.16 (2026-09-18)

### Nuove feature
- **`/settings [chiave] [valore]`**: comando admin per visualizzare e modificare le settings dal bot. Log automatico su canale log.
- **BotCommand bot aste con scope**: comandi registrati su Telegram con scope corretto — GM, admin, dev.
- **`/annulla_trade`** aggiunto ai comandi GM nel bot main.

### Bug fix
- **BotCommand bot aste**: corretti nomi comandi reali (rimosso `fa`, aggiunto `lista_fa`, `offri`, `nuova_fa`).
- **`guida_gm.md` bot aste**: rimosso `/aste` e `/listteams` dai comandi GM (sono admin-only).

## v2.0.17 (2026-09-18)

### Nuove feature
- **BotCommand bot aste**: scope corretti verificati dal codice reale — `offri` e `nuova_fa` aggiunto ai GM, `aste` spostato in admin.

### Fix
- **`guida_gm.md` bot aste**: aggiornata con comandi corretti.

## v2.0.18 (2026-09-18)

### Fix
- **BotCommand bot aste**: rimosso `fa` (non esiste), aggiunto `lista_fa` verificato dal codice.

## v2.0.19 (2026-09-18)

### Bug fix
- **`_notifica_proponente`**: funzione non definita in `trade.py` — aggiunta.
- **`trade_ref` None nel flusso voto GM**: aggiunta funzione `_trade_label()` che usa label `{AAA}-B{N}` (prime 3 lettere nome team + numero bozza) quando `trade_ref` è NULL.

## v2.0.20 (2026-09-18)

### Bug fix
- **Label trade pre-approvazione**: formato `{AAA}-B{N}` — prime 3 lettere del nome del team proponente + numero bozza.

## v2.0.21 (2026-09-18)

### Nuove feature
- **`/registra_firma`** (admin): registra firma avvenuta fuori dal bot. Parametri: `team_id importo anni nome giocatore`. Ricerca fuzzy, selezione con bottoni se più risultati, check contratto attivo, sync GAS automatico, log su canale.
- **`/nuovo_giocatore`** (dev): inserisce anagrafica giocatore nel DB. Formato: `nome_common | nome_bref [YYYY-MM-DD]`.

## v2.0.22 (2026-09-19)

### Bug fix
- **Lista FA bot aste — paginazione**: `lista_fa_page_callback` non ordinava per fantamedia — aggiunto `rows.sort()` dopo il fetch.
- **`get_fa_rows_pg()`**: aggiunto JOIN con `bref_stats` (LATERAL, ultima riga per timestamp) — la fantamedia arriva già dal DB invece di essere fetchata separatamente. Ordine `fantamedia DESC NULLS LAST` direttamente in SQL.

## v2.0.23 (2026-09-19)

### Bug fix
- **Trade builder dal menu**: bottone "🔨 Build" ora avvia correttamente il ConversationHandler (aggiunto come entry_point).
- **`/annulla` nella trade**: aggiunto ai fallback del ConversationHandler — prima solo `/annulla_trade` funzionava.
- **Bottoni riepilogo post-errore**: `cb_send_trade` registrato come handler globale fuori dalla conversazione.
- **Import dal menu**: `menu_trade_import` gestito prima del `split(":")` in `cb_menu` per evitare IndexError.

## v2.0.24 (2026-09-19)

### Nuove feature
- **Bottone "💾 Salva bozza"**: aggiunto al riepilogo trade — salva e termina la conversazione senza inviare.
- **Re-validazione su invio**: `cb_send_trade` rivalida la trade al momento dell'invio invece di fidarsi del valore `validazione_ok` nel DB (poteva essere obsoleto dopo modifiche).

### Bug fix
- **`cb_salva_bozza`**: definizione mancante aggiunta.
- **Fix menu import IndexError**: rimosso pattern `menu_trade_import` dal `CallbackQueryHandler` di `cb_menu`.

## v2.0.25 (2026-09-20)

### Nuove feature
- **Nota trade**: bottone "📝 Aggiungi nota" / "📝 Modifica nota" nel riepilogo. Apre stato `TRADE_NOTA` — GM scrive testo (max 300 caratteri), `/salta` rimuove nota. Nota salvata in colonna `nota_gm` della tabella `trade`.

⚠️ **Operazione manuale richiesta:**
```sql
ALTER TABLE trade ADD COLUMN IF NOT EXISTS nota_gm TEXT;
```

## v2.0.26 (2026-09-20)

### Nuove feature
- **Nota ai riceventi**: nota trade mostrata ai GM riceventi come "💬 Messaggio da {GM proponente}" nel messaggio di proposta.
- **Nota rifiuto**: quando GM rifiuta, chiede conferma con bottoni "❌ Rifiuto secco" / "📝 Rifiuto con nota". Nota mostrata al proponente sotto il messaggio di rifiuto.
- **`conv_rifiuto`**: nuovo ConversationHandler separato per il flusso rifiuto con nota (timeout 120s).

### Bug fix
- **Import dal menu** (`menu_trade_import`): aggiunto come entry_point di `conv_import` — prima non avviava il ConversationHandler.
- **Import**: dopo il parsing rimane in `TRADE_RIEPILOGO` con bottoni funzionanti (nota, proponi, salva bozza).

## v2.0.27 (2026-09-20)

### Bug fix
- **`menu_trade_import` IndexError**: gestito prima del `split(":")` in `cb_menu`.
- **None concatenation in `cb_nota_ricevi`**: `validazione_note` può essere `None` — fix con `or ""`.

## v2.0.28 (2026-09-20)

### Bug fix
- **`menu_trade_import` IndexError** (ripetuto): rimosso pattern `^menu_trade_import$` dal `CallbackQueryHandler` di `cb_menu` — ora gestito esclusivamente da `conv_import`.
- **`cb_nota_ricevi`**: `validazione_note` ora gestito con `or ""` per evitare `TypeError`.

## v2.0.29 (2026-09-21)

### Nuove feature e fix
- **GAS sync fire and forget**: `sync_teams()` ora lancia il sync in un thread daemon — non blocca il bot. Retry automatico dopo 30s se fallisce.
- **`/sync_sheets` sincrono**: usa `sync_teams_sync()` con timeout 60s e feedback reale.

## v2.0.30 (2026-09-28)

### Nuove feature
- **Sync periodico GAS**: job `sync_sheets_periodico` ogni 2 ore (first=600s) — recovery automatico in caso di sync persi. Fire and forget, nessun feedback all'utente.

## v2.0.31 (2026-10-01)

### Nuove feature
- **DPE: fasi estese**: disponibile in tutte e 6 le fasi (`offseason-rinnovi` → `regular-season-deadline`), non solo in regular season. `FASI_DPE` aggiornata.
- **`pre_deadline`**: logica aggiornata — `fase != "regular-season-deadline"` (libera slot in tutte le fasi tranne post-deadline).
- **DPE admin diretta**: aggiunta voce "🏥 DPE" nel pannello admin (`/admin_menu`). Flusso: team → giocatore (con preview importo) → conferma → DB + notifica GM + annuncio canale + GAS sync. Senza approvazione.

## v2.0.32 (2026-10-01)

### Nuove feature
- **Roster/Assets PNG — DPE barrato**: giocatori con DPE attiva mostrano nome in rosso scuro (`#C62828`) e importo come `~~originale~~ nuovo`. Leggenda con `■ DPE` se presente.
- **Roster sempre 15 righe**: padding con righe vuote (`flag=VUOTO`) per slot non occupati.

### Bug fix
- **`get_roster_team()`**: joina tabella `dpe` per la stagione corrente — restituisce `importo` DPE-adjusted, `importo_originale`, `ha_dpe`.
- **Annuncio canale DPE**: testo `effetto` in `cb_approva_dpe` ora usa `pre_deadline` invece di essere hardcoded.

## v2.0.33 (2026-10-01)

### Bug fix
- **Import trade — pick**: lookup per `proprietario_orig` invece di `proprietario_att` — trovava solo le pick ancora in mano al proprietario originale. Aggiunta `get_pick_by_orig_anno_round()` in `database.py`.
- **Roster 15 righe**: `has_rookie`, `has_rfa`, `has_dpe` escludono le righe `VUOTO` dal check leggenda.

## v2.0.34 (2026-10-01)

### Bug fix
- **Bot aste — slot DPE**: `check_slot_virtuale()` in `teams.py` passava `get_roster_count()` senza `stagione` — giocatori con DPE venivano contati nel roster e lo slot risultava 0.

## v2.0.35 (2026-10-01)

### Bug fix
- **Annuncio canale import trade**: `cb_ufficializza` in `admin_panel.py` usava `_testo_riepilogo()` (formato bozza con bullet) invece di `_formatta_annuncio_canale()` (formato standard con importi).

## v2.0.36 (2026-10-01)

### Nuove feature
- **Label bozze unificate**: nuova funzione `_label_bozza(trade)` — formato `BUF03-3` (prime 3 lettere prima parola nome team + numero team zero-padded + bozza_num) o `ADM-4` per bozze admin.
- **Rimossi ID interni**: eliminati tutti i punti dove `trade_id` PK PostgreSQL o `proposta_da` grezzo apparivano all'utente.
- **Invio gruppo admin**: mostra nome squadra invece di `team_id` grezzo.

## v2.0.37 (2026-10-01)

### Nuove feature
- **`/bozze_trade` con bottoni inline**: bottone `✏️ BUF03-3` apre l'editor direttamente; bottone `👀 TRADE-2026-022` apre riepilogo con voto per le trade pending. Nuovo handler `cb_trade_vedi`.
- **Notifica ruoli post-trade condizionale**: messaggio "comunica i ruoli entro 48h" inviato ai GM solo in `regular-season-fa` (pronto per `offseason-ruoli`).
- **Comandi bot aggiornati**: aggiunti `edit_trade` (GM), `registra_firma`, `annulla_admin` (admin), `sync_sheets` (dev).

### Bug fix
- **`trade_ref` NULL in transazioni e notifiche GM**: `_esegui_trade()` ora riceve `trade_ref` come parametro — `db.approva_trade()` viene chiamata prima di `_esegui_trade()`. Prima le transazioni venivano registrate con `trade_ref = NULL`.

## v2.0.38 (2026-10-01)

### Nuove feature
- **Fuzzy match team**: aggiunta `get_team_by_query()` in `teams.py` — match su team_id (esatto), nome squadra (esatto → prefix → fuzzy difflib 0.6), gm_nome. `/roster`, `/assets`, `/team_diff` accettano nome GM o nome squadra oltre a team_id.

## v2.0.39 (2026-10-01)

### Bug fix
- **Palette assets**: `_genera_assets_png()` usava `team.get('colore', '#1A237E')` (campo obsoleto) per il calcolo del colore testo footer — sostituito con `team.get('colore_header', '#1A237E')`. Il footer di `/assets` ignorava la palette e usava sempre il colore di default.

### Documentazione
- Aggiornate `guida_gm.md` e `guida_admin.md` con tutte le novità v2.0.31–v2.0.39.
- Aggiornato `MIGRATION.md` a v2.0.39.

## v2.0.40 (2026-10-01)

### Bug fix
- **Pick assets inline**: squadra originaria della pick ora mostrata sulla stessa riga (`○ 1st (Buffalo Brownies)`) invece di a capo.
- **Palette assets**: `assets.typ` leggeva `colore` (campo obsoleto) invece di `colore_header` per il colore principale — fix definitivo con allineamento completo campi Python ↔ Typst.
- **Stroke rimosso**: rimosso stroke su testi colorati (rookie/RFA/DPE) — in Typst lo stroke va sopra il fill, rendendo il testo illeggibile.

## v2.0.41 (2026-10-01)

### Nuove feature
- **Badge bianco selettivo**: per rookie/RFA/DPE con contrasto insufficiente contro lo sfondo riga, il nome viene wrappato in un `box(fill: white.transparentize(25%))`. Il badge viene calcolato giocatore per giocatore, confrontando il colore speciale del tipo con lo sfondo della riga esatta su cui finisce il giocatore (alternanza Python allineata a `calc.odd(i)` di Typst).
- **`_lum()`, `_contrasto()`, `_needs_badge()`**: funzioni WCAG in `roster.py` per calcolo contrasto runtime.

### Bug fix
- **Alternanza riga badge**: Python usava `idx % 2 == 0 → riga1` mentre Typst usa `calc.odd(i) → riga1` per i dispari — fix inversione.

## v2.0.41a (2026-10-01)

### Bug fix
- **`_text_on_muted()`**: ora scorre una scala di grigi garantendo ratio WCAG ≥ 2.5 contro lo sfondo invece di usare `#bbbbbb`/`#555555` fissi.

## v2.0.42 (2026-10-01)

### Bug fix
- **`tagli_usati` da DB**: roster e assets calcolano i tagli gratuiti usati in tempo reale da PostgreSQL (`get_tagli_gratuiti_usati()`) invece di leggerlo da `teams.json`. `cambi_usati` resta da `teams.json` finché non viene tracciato nel DB.
- **`tagli_usati`/`cambi_usati` passati ad assets**: mancavano nel cmd Typst di `_genera_assets_png`.
- **Default rimossi da `sys.inputs`**: `roster.typ` e `assets.typ` non hanno più valori hardcodati nei `default:` di `sys.inputs.at()` — se un campo non arriva da Python, Typst fallisce esplicitamente invece di usare valori fasulli.

## v2.1.0 (2026-10-03)

### Nuove feature
- **Foglio Scelte GAS**: ricostruzione completa ad ogni sync — pick proprie (1st in riga 1, 2nd in riga 2), pick altrui per anno, diritti 2nd pick, numeri draft corrente con suffisso ordinale (25th, 2nd...), flag `[STEPIEN]` sulle pick proprie la cui cessione violerebbe la Stepien Rule
- **`globals.gs`**: CONFIG, DIV_COLORS, TEAM_MAP centralizzati
- **`divisions.json`**: mapping team_id → division e ordine fisso, in `config/` (non nel repo)
- **`gas-router`**: endpoint `POST /gas/scelte`, secret `GAS_SCELTE_URL_FILE`
- **`database.py`**: `get_all_picks_by_orig()`, `get_stepien_anni()`
- **`sync_scelte()`** in `gas_client.py`: fire-and-forget, incluso in `sync_all()`

## v2.1.1 (2026-10-03)

### Fix
- `globals.gs` rimosso da `.gitignore` → pushato via clasp; nomi sensibili rimossi da GAS, spostati in `divisions.json`
- `docker-compose.yml`: aggiunto secret `gas_scelte_url`

## v2.1.2 (2026-10-03)

### Fix
- Pick proprie: mostrate solo se ancora in possesso del team (`proprietario_att == team_id`)
- Nomi GM in colonna B e label pick usano mapping `team_pick_nome` da `divisions.json`
- Suffisso ordinale corretto (1st, 2nd, 3rd, 25th...) per numeri draft e diritti
- Stile celle: nome squadra bold nero centrato, GM normale centrato, "Altre pick" bold centrato
- Minimo 4 righe per team (2 righe "Altre pick" sempre presenti)
- Reset esplicito alignment/fontColor dopo `clearFormat()`

## v2.1.3 (2026-10-03)

### Fix
- **Trade validator — slot**: giocatori con DPE pre-deadline esclusi dal conteggio roster
- **Trade validator — cap**: `cap_out`/`cap_in` usano `importo_dpe` se attiva, altrimenti importo contratto

## v2.1.4 (2026-10-03)

### Fix
- `cmd_annulla_trade_admin`: `NameError: trade_id not defined` — sostituito con `trade["id"]` già disponibile

## v2.1.5 (2026-10-03)

### Fix
- `scelte.gs`: reset esplicito `setHorizontalAlignment("left")` e `setFontColor` dopo `clearFormat()` per evitare che formattazione residua sovrascriva quella nuova

## v2.1.6 (2026-10-03)

### Fix
- Diritti 2nd pick: formato ordinale (25th 2026) invece di (#25 2026)
- Nomi GM colonna B usano `team_pick_nome` (Klra, Hanry, Delfino...) invece di `gm_nome` da teams.json

## v2.1.7 (2026-10-03)

### Nuove feature
- `sync_scelte()` aggiunto in tutte le funzioni `sync_after_*` (taglio, firma, dpe, rookie)
- Sync GAS roster + scelte dopo rollback trade

### Fix
- `cmd_annulla_trade_admin`: `NameError: trade_id` → usa `trade["id"]`

## v2.1.8 (2026-10-03)

### Fix
- `_esegui_trade`: aggiunto `sync_after_trade()` — mancava completamente, nessun sync avveniva dopo l'esecuzione di una trade

## v2.1.9 (2026-10-03)

### Fix
- Versione rinominata 2.1.10

## v2.1.10 (2026-10-03)

### Nuove feature
- **Foglio Roster GAS — SALARY CAP**: label aggiornata con penalità cap se presente (`SALARY CAP [-1]`)
- **Foglio Roster GAS — DPE**: riga rossa sotto i tagliati con formato `DIS. Nome 9x1   7x1`
- **`gas_client.py`**: `cap_penalizzato` e `dpe` aggiunti al payload roster
- **`database.py`**: aggiunta `get_dpe_attive_team(team_id, stagione)`
- **`trade.py`**: sync GAS (roster + scelte) alla fine di `_esegui_trade`

### Da fare (roadmap)
- Cambi ruolo: tracciamento nel DB (attualmente sempre 0/2 — v5.x)
- `offseason-ruoli`: fase tra `offseason-fa` e `regular-season-fa`, dichiarazione ruoli post-trade entro 48h

## v2.1.11 (2026-10-04)

### Nuove feature
- `/guida` (tutti i GM) — invia `guida_gm.md` in privato
- `/guida_admin` (solo admin) — invia `guida_admin.md` in privato
- Comandi suggeriti con scope corretto in `bot.py`

## v2.1.12 (2026-10-04)

### Bug fix
- `NameError: name 'tm' is not defined` in `_build_team_payload` — aggiunto `import teams as tm`
- `NameError: name 'team' is not defined` — aggiunto `team = tm.get_team_by_id(team_id)`

## v2.1.13 (2026-10-04)

### Bug fix
- `globals.gs` riscritto con struttura corretta (`CONFERENCE_ROW_BASES: [3, 30]`, `conference: 0/1`, `SPREADSHEET_ID` inline)
- Giocatori con DPE esclusi dalle 15 righe nel payload roster GAS

## v2.1.14 (2026-10-04)

### Nuove feature
- **Rookie scale colonne AX-BA** nel foglio Roster GAS: 4 colonne (ring buffer modulo 4), 24 pick con gap, `#` se fuori scala, riga 26 vuota, righe 27+ diritti 2nd attivati per quell'anno
- `get_rookie_scale_per_anno()` in `database.py`
- `_q_rookie_scale()` in `gas_client.py`

## v2.1.15 (2026-10-04)

### Bug fix
- Anni rookie scale: `range(stagione_int - 3, stagione_int + 1)` — usa stagione corrente inclusa

## v2.1.16 (2026-10-04)

### Bug fix
- `--root /` aggiunto al comando Typst per `roster.py` e `assets.py` — i loghi in `/config/loghi/` erano inaccessibili

## v2.1.17 (2026-10-04)

### Bug fix
- `decadimento.py`: `query.message.bot` → `context.bot` per notifica al gruppo admin
- `roster.gs`: SALARY CAP con penalità sempre negativo (`[-1]` non `[+1]`)

## v2.1.18 (2026-10-04)

### Nuove feature
- **Coda `gas_sync_queue`** su PostgreSQL: il bot aste accoda una riga dopo ogni firma FA/RFA
- `migrate_db()` crea la tabella automaticamente all'avvio del bot main
- `gas_queue_max_id()` e `gas_queue_svuota_fino()` in `database.py`
- Job `processa_coda_gas` ogni 60s in `scheduler.py`: se la coda non è vuota lancia `sync_all` e svuota fino all'id letto
- `accoda_sync_gas()` in `fantabasket-aste-beta/pg_client.py`
- Chiamata in `handlers/firma.py` del bot aste dopo firma finale

## v2.1.19 (2026-10-04)

### Bug fix
- `/attiva_diritti`: il contratto viene preso dalla rookie scale (colonna "I anno", `anno_idx = 0`) e si chiede solo conferma, invece di un importo libero; check cap spostato alla conferma; fallback a importo manuale solo se la pick non rientra in nessuna fascia

## v3.0.0 (2026-10-04)

### Nuove feature
- **`yahoo-router`**: nuovo microservizio FastAPI per le Yahoo Fantasy API — OAuth2 flusso `oob`, refresh automatico con lock, retry su 401, `game_key` risolto da `/game/nba`; endpoint `/health`, `/yahoo/game`, `/yahoo/teams`; CLI `cli.py auth|teams`; token in volume `yahoo_data`, credenziali in Docker secrets
- ⚠️ Le API rispondono 403 finché Yahoo non approva l'accesso (nuova policy da luglio 2026)

## v3.0.0a (2026-10-05)
- README del repository (in inglese): progetto hobbistico, architettura, uso dei dati Yahoo, contenuto del foglio Google

## v3.0.1 (2026-10-05)

### Bug fix
- **Trade parser** (`handlers/trade_parser.py`): le pick ora si cercano per proprietario originale. Il fix di v2.0.33 era finito sulla copia in radice, mai importata
- Controllo che la pick ceduta sia posseduta oggi dal cedente, con errore esplicito
- `by` facoltativo nelle righe pick
- GM riconosciuto anche da una singola parola di `gm_nome`/nome squadra, solo se univoca ("Birra" → "Alex Birra")
- Errori non più duplicati nelle trade a 2 squadre

## v3.0.2 (2026-10-05)

### Bug fix
- `admin_panel.py`: `db` non importato in 4 funzioni (import trade, `/registra_firma`) → `import database as db` a livello di modulo
- `admin_panel.py`: `calcola_impatto_taglio` non importata (taglio admin con impatto)
- `gas_client.py`: `_ordinal` definita dentro il ciclo dopo il primo uso → spostata a livello di modulo

## v3.0.3 (2026-10-05)

### Bug fix
- `cb_ufficializza`: rimossa una chiamata residua a `_esegui_trade` senza `trade_ref` (crashava; con i parametri giusti avrebbe eseguito la trade due volte)

## v3.0.4 (2026-10-05)

### Bug fix
- **Diritti nelle trade**: `_esegui_trade` non spostava gli item `diritti`; ora li assegna al destinatario (solo diritti attivi posseduti dal cedente)
- `_rollback_trade`: i diritti venivano riassegnati confrontando `rookie.id` con `giocatore_id` (riga sbagliata); corretto
- Parser: verifica che i diritti ceduti siano attivi e posseduti dal cedente
- Dati corretti a mano: TRADE-2026-019 (Dillon Mitchell → team10), TRADE-2026-029 (Drake Powell → team04, Baba Miller → team18)

## v3.0.5 (2026-10-06)

### Bug fix
- **DPE**: importo = contratto − ceil(25%) (5→3 come da regolamento), era ceil(75%) (5→4). Funzione unica `_importo_dpe()` usata anche dall'admin panel
- Dati: DPE di Mark Williams corretta da 7 a 6

## v3.0.6 (2026-10-06)

### Bug fix
- **Stepien Rule**: contava anche le 1st già cedute in trade precedenti. Ora un anno è coperto se la propria 1st è posseduta oggi o, se già scattata, usata dalla squadra; considera pick in entrata e in uscita della trade
- **Scadenza diritti 2nd**: il bottone di conferma non aveva handler (i diritti non scadevano mai) → nuovo `cb_scadi_diritti` in `handlers/rookie.py` (solo admin, non prima della data), annuncio in gruppo admin e canale main, sync scelte
- Scadenza calcolata su `stagione − 1` (era `− 2`) e alla data `deadline − 10 giorni` (era alla deadline)
- Avvisi: informativo nei 3 giorni prima, con bottone dal giorno della scadenza fino a conferma
- `scadi_diritti_anno()` restituisce i diritti scaduti; nuove `info_scadenza_diritti()` e `conta_diritti_attivi_anno()`

## v3.0.7 (2026-10-06)

### Bug fix
- **Cap**: in offseason tetto 165M per tutti, la penalità vale solo in regular season (150 − penalità). Validatore trade e bot aste (`settings.penalita_cap()`, usata in offerte, admin, scheduler, utils)
- Validatore trade: in stagione blocca le trade che portano sotto il salary floor (o fanno scendere ancora)
- Tagli: spalmatura 7x1 → 4-2-1 (era 4-3); unico importo che cambiava
- Bot aste: `/autoslot` andava sempre in errore per codice morto in fondo (che avrebbe anche raddoppiato slot e notifiche); riga "Cap libero in Regular Season" mostrata in tutte le fasi `offseason-*` (confronto con `== "offseason"` mai vero)
- Rimosse copie morte in radice: `trade_parser.py`, `admin_panel.py`, `dpe.py`
- README: Yahoo resta la piattaforma usata dai GM per i quintetti; nome servizio `bot-aste-beta`

## v3.0.8 (2026-10-06)

### Sicurezza
- ID delle leghe Yahoo tolti dal `docker-compose.yml`: lo yahoo-router li legge da `secrets/yahoo_router.env` (`env_file`, fuori da git). Cronologia git ripulita con `git filter-repo` + force push

## v3.0.9 (2026-10-06)

### Miglioramenti
- **Versione automatica**: `BOT_VERSION` letta dall'ultima voce `## vX.Y.Z` di questo CHANGELOG (era fissa a "v1" nel messaggio di avvio). Ogni patch deve aggiornare il CHANGELOG
- **Stepien unificata**: una sola logica in `validators/trade.py` (`anni_coperti_stepien`, `finestra_scoperta`, `anni_1st_bloccate_stepien`) usata da validazione trade, foglio Scelte e `/assets`. Il foglio prima ignorava le pick già usate al draft e partiva da `stagione + 1`: dal prossimo draft avrebbe dato risultati diversi dal validatore
- **`/assets`**: tag STEPIEN (rosso) sulle proprie 1st che non si possono cedere

### Pulizia
- Rimosso `fantabasket-main/roster.py` (copia morta di `handlers/roster.py`, ultimo doppione in radice)

## v3.1.0 (2026-10-07)

### Nuove feature
- **Posizioni eleggibili** (base per i ruoli): tabella `posizioni_eleggibili` come event log (nuova riga solo quando il set di posizioni di un giocatore cambia), vista `posizioni_attuali`; colonna `giocatori.yahoo_id` (indice unico)
- **`/import_posizioni`** (admin, privato): import da CSV `yahoo_id;nome;team;posizioni` esportato dalle pagine giocatori Yahoo. Abbinamento per yahoo_id → nome → nome senza suffisso → iniziale+cognome (solo se univoco). Anteprima con posizioni cambiate (Erminio rule), sotto contratto senza posizioni, ambigui, conflitti, righe scartate e file dei non abbinati; salvataggio solo dopo conferma, in un'unica transazione. Salva anche `yahoo_id` e `nome_yahoo`

### Dati
- Corretti i nomi di tre rookie in base a Yahoo: Cameron Boozer, Dailyn Swain, Jayden Quaintance

## v3.1.1 (2026-10-07)

### Bug fix
- `/import_posizioni`: i nomi accorciati della lista giocatori Yahoo ("K. Caldwell-Pope") non vengono più salvati in `giocatori.nome_yahoo`; si mantiene il nome già salvato o il nome comune
- Dati: `nome_yahoo` dei 6 giocatori importati in forma accorciata riportato al nome completo

## v3.2.0 (2026-10-07)

### Nuove feature
- **Fase `offseason-ruoli`** ("🎽 Offseason — Dichiarazione ruoli") tra `offseason-fa` e `regular-season-fa`: mercato aperto (trade, FA, DPE), `mercato_aperto` calcolato da `FASI_MERCATO_APERTO`
- **Dichiarazione ruoli** (`handlers/ruoli.py`): `/dichiarazione_ruoli` e bottone "🎽 Dichiara ruoli" nel `/menu` (solo in fase). Un bottone per giocatore con le posizioni eleggibili; giocatori con una sola posizione già impostati; scelte in bozza (tabella `ruoli_bozze`, persistente) e ufficiali solo con Conferma (eventi `cambi_ruolo`, tipo `iniziale`; `forzato_admin` se un admin cambia un ruolo già ufficiale). Conferma anche parziale, segnalata; vincoli 4G/4F/2C solo come avviso
- **Import ruoli da testo**: righe "Nome RUOLO", match solo sul proprio roster (esatto → parole del nome → fuzzy con conferma Sì/No), controllo eleggibilità, segnalazione di ambigui, errori e giocatori non indicati
- **Admin**: "🎽 Ruoli squadre" nel `/admin_menu` (stato di tutte le squadre, impostazione per qualsiasi squadra in qualsiasi fase); `/deadline_ruoli AAAA-MM-GG [HH:MM]`; dopo la deadline i GM non possono più confermare
- **Job**: promemoria privato ai GM incompleti il giorno prima della deadline (10:00); report giornaliero sul canale log alle 17:00 durante la fase; elenco dei giocatori senza ruolo al gruppo admin all'uscita dalla fase
- **Foglio Google**: colonna ruolo del roster riempita coi ruoli ufficiali della stagione
- **`/set_posizioni_eleggibili <nome> <PG,SG>`** (admin): correzione puntuale delle posizioni (event log, fonte `manuale`), con scelta tra candidati se il nome non è univoco
- `/import_posizioni` rinominato **`/import_posizioni_eleggibili`**
- Notifica post-trade in `offseason-ruoli`: invito a dichiarare i ruoli dei nuovi giocatori

## v3.2.1 (2026-10-07)

### Nuove feature
- **Annuncio di fase sul canale principale**: a ogni cambio fase il bot pubblica cosa si può fare (trade, FA e DPE calcolati dalle stesse costanti dei comandi, più indicazioni specifiche della fase in `FASI_INDICAZIONI` di `admin_panel.py`)

### Sicurezza / bug fix
- `HEALTHCHECK_URL` tolto dal `docker-compose.yml`: ora in `secrets/bot_main.env` (`env_file`, fuori da git); URL di ping rigenerato su healthchecks.io
- Sync periodico del foglio (2h) e coda di sync GAS avviati sempre: prima partivano solo se `HEALTHCHECK_URL` era impostato

## v3.2.2 (2026-10-07)

### Nuove feature
- **Ruoli nelle immagini**: colonna RUOLO a sinistra del giocatore in `/roster` e `/assets`; in `/roster` le posizioni eleggibili in corsivo accanto al nome. Per il roster a una data passata, ruoli e posizioni sono quelli in vigore a quella data (event log)
- **Ordinamento per ruolo**: quando tutti i giocatori hanno un ruolo ufficiale, roster ordinato per ruolo (PG, SG, SF, PF, C), poi contratto; altrimenti per contratto come prima

## v3.2.3 (2026-10-07)

### Miglioramenti
- **Menu principale dinamico per fase**: azioni dichiarate in `AZIONI_FASE` (`handlers/menu.py`) con le fasi prese dalle stesse costanti dei comandi; la fase corrente è indicata nel menu. Predisposte (commentate) le azioni future: rinnovi, dichiarazione RFA, cambio ruolo
- Il bottone DPE ora segue `FASI_DPE` (prima compariva solo in regular season, anche se `/dpe` funzionava anche in offseason)
- **Foglio Google**: roster ordinato per ruolo quando tutti i ruoli sono dichiarati, come `/roster`
- Documentazione ripulita da dettagli non necessari

## v3.2.4 (2026-10-07)

### Bug fix
- Bottone 🏀 Rookie del `/menu`: la scelta del giocatore non faceva nulla (la conversazione partiva solo da `/attiva_diritti`). Ora la scelta è anche un punto d'ingresso; aggiunto controllo che i diritti siano della squadra del GM, attivi e non firmati

### Miglioramenti
- **🏁 Decadimento nel `/menu`** nelle fasi di mercato aperto (il comando `/decadimento` resta disponibile in ogni fase)

## v3.2.5 (2026-10-07)

### Bug fix
- `query.bot` → `query.get_bot()` (python-telegram-bot ≥ 20): non partivano l'annuncio di fase sul canale principale, il messaggio di cambio fase sul canale log, il report di fine dichiarazione ruoli, e la notifica al GM + annuncio sul canale della DPE attivata da admin. Gli errori venivano ignorati in silenzio
- DPE da admin: i messaggi contenevano `\n` letterali al posto degli a capo

## v3.2.6 (2026-10-07)

### Miglioramenti
- Dopo la conferma dei ruoli il foglio Google aggiorna il roster di tutte le squadre (prima solo quella confermata), in un'unica chiamata; foglio Scelte escluso

## v3.3.0 (2026-10-07)

### Nuove feature — ruoli in regular season (fasi `FASI_RUOLI_RS`: regular-season-fa, regular-season-deadline, playoff)
- **Dichiarazioni post-trade / post-firma** (`handlers/ruoli_rs.py`, tabella `ruoli_pendenti`): per ogni giocatore ricevuto con una trade, con l'attivazione dei diritti o con `/registra_firma` si apre una dichiarazione con scadenza 48h. Il GM riceve in privato un bottone per ogni ruolo eleggibile (solo conferma se ce n'è uno); nel `/menu` compare "🎽 Ruoli da dichiarare (N)". Gli admin possono dichiarare al posto del GM da `/admin_menu` → "⏳ Ruoli in sospeso"
- Scelte che renderebbero impossibili i minimi 4G/4F/2C vengono rifiutate
- **Estrazione casuale** dopo 48h tra le eleggibili (preferendo quelle compatibili coi vincoli), job ogni 15 minuti; senza posizioni registrate → avviso agli admin
- **Regola dei 60 giorni**: giocatore riacquistato entro 60 giorni → vecchio ruolo assegnato subito
- Annunci sul canale principale per dichiarazioni, estrazioni e ruoli imposti; sync dei roster sul foglio
- **Trade in regular season**: il validatore verifica che esista un'assegnazione dei ruoli eleggibili che rispetti 4G/4F/2C (`validators/ruoli.py`); se la squadra è già fuori regola, la trade non deve peggiorare la situazione

### Bug fix
- `/registra_firma`: la transazione era registrata con tipo `'firma'`, non ammesso dalla tabella → il contratto veniva creato ma la transazione falliva ("Errore DB"). Ora tipo `'signed'`, con contratto e transazione in un'unica transazione DB

## v3.3.1 (2026-10-07)

### Nuove feature — cambi ruolo (regular season e playoff)
- **`/cambio_ruolo`** e "🔁 Cambio ruolo" nel `/menu` (`handlers/cambi_ruolo.py`): giocatore → nuovo ruolo tra le eleggibili → tipo di cambio, con l'esito dei controlli per ogni tipo
  - **ordinario**: max 2 a stagione; contatore "cambi ruolo usati" su `/roster` e sul foglio Google
  - **Erminio** (gratuito): verso una posizione aggiunta negli ultimi 14 giorni (data Yahoo se inserita con `/data_erminio`, altrimenti data di rilevazione dell'import); le posizioni nuove sono segnate con ✨
  - **Saedro** (10 giorni, una volta a stagione): il GM la richiede, gli admin approvano dal gruppo con l'elenco dei giocatori della squadra in quel ruolo; ritorno automatico al ruolo originale (job ogni 15 minuti)
- **Admin**: `/admin_menu` → "🔁 Cambi ruolo" → qualsiasi squadra: ordinario per conto del GM, Erminio, Saedro diretta e **forzato admin** (non conta nel contatore; vincoli solo come avviso)
- Vincoli 4G/4F/2C bloccanti per i cambi (passano quelli che non peggiorano); giocatori con Saedro in corso non modificabili
- Annunci sul canale principale, avviso al GM per i cambi fatti dagli admin, sync dei roster di tutte le squadre
- **`/data_erminio <nome> <AAAA-MM-GG>`** (admin): data in cui Yahoo ha aggiunto l'ultima posizione (colonna `posizioni_eleggibili.data_yahoo`)

## v3.3.2 (2026-10-07)

### Miglioramenti
- Cambio ruolo: se per il nuovo ruolo è disponibile l'Erminio vengono proposti solo Erminio e Saedro (l'ordinario non è ammesso); altrimenti Ordinario e Saedro. Gli admin hanno sempre anche il Forzato
- Passaggio di conferma prima del cambio ordinario ("Userai il cambio n/2")

## v3.3.3 (2026-10-07)

### Miglioramenti
- Cambio ruolo: etichette "Erminio (ruolo aggiunto)" e "Saedro (10 day)" in bottoni, riepiloghi e annunci

## v3.3.4 (2026-10-07)

### Documentazione
- `docs/guida_gm.md` e `docs/guida_admin.md` riscritte (menu per fase, ruoli, posizioni, cambi ruolo, Stepien, DPE, parser trade, fasi)
- Indicazioni dell'annuncio di fase aggiornate: dichiarazioni post-trade e cambi ruolo in regular season, deadline e playoff; dichiarazione ruoli con import da testo e possibilità di passare da un admin
- MIGRATION aggiornato allo stato v3.3.4

## v3.3.5 (2026-10-07)

### Miglioramenti
- Annuncio trade sul canale: in ogni sezione prima i giocatori, poi le pick, i diritti in fondo

## v3.4.0 (2026-10-07)

### Nuove feature
- **Modulo condiviso `shared/ruoli_core.py`** (cartella `shared/` montata in sola lettura in bot main e bot aste): unica implementazione delle regole dei ruoli (eleggibili, vincoli 4G/4F/2C, regola dei 60 giorni, estrazione, registrazione evento). Ogni funzione riceve la funzione di query del bot chiamante. Il main la usa in `validators/ruoli.py`, `ruoli_rs.py`, `cambi_ruolo.py`; `FASI_RUOLI_RS` definita lì
- **Bot aste — ruolo insieme agli anni** (FA in regular season): dopo gli anni il vincitore sceglie il ruolo tra le eleggibili (esclusi quelli che violerebbero i minimi, con spiegazione); con la regola dei 60 giorni il ruolo è già fissato; la conferma mostra contratto e ruolo. Senza risposta in 48h: 3 anni (penale) e ruolo estratto, con avviso al GM. Il ruolo compare nell'annuncio della firma sul canale principale ed entra nell'event log condiviso (foglio, /roster, cambi ruolo). Senza posizioni eleggibili: firma senza ruolo e avviso agli admin. RFA e offseason invariati
- Guide GM e admin: ruolo nelle firme di free agency

## v3.4.1 (2026-10-07)

### Nuove feature
- Al passaggio a `regular-season-fa`: report nel gruppo admin delle squadre che non rispettano i minimi dei ruoli (4 G, 4 F, 2 C), con i conteggi per categoria dei ruoli ufficiali e i giocatori ancora senza ruolo

## v3.4.2 (2026-10-07)

### Bug fix — robustezza trade
- **Esecuzione e annullamento atomici**: approvazione, spostamento di giocatori/pick/diritti, transazioni e stato della trade avvengono in un'unica transazione DB (`_scrivi_trade`). Prima ogni scrittura faceva il proprio commit: un errore a metà lasciava una trade parzialmente eseguita
- Ogni asset viene verificato al momento dell'esecuzione (contratto ancora attivo e nella squadra che cede, pick e diritti ancora suoi): se qualcosa non torna la trade non viene toccata e l'admin riceve il motivo (`TradeNonEseguibile`); la trade resta da approvare
- Protezione dal doppio clic: una trade già approvata non viene rieseguita
- Il messaggio nel gruppo admin non dice più "approvata" prima che l'esecuzione sia riuscita
- `_valida_rollback`: controlla solo i diritti attivi (prima guardava anche diritti già firmati o scaduti)

## v3.4.3 (2026-10-07)

### Bug fix
- `/edit_trade` senza argomenti: il messaggio d'uso conteneva `<numero_bozza>` in un testo HTML e Telegram lo rifiutava ("Can't parse entities"); ora `&lt;numero_bozza&gt;`. Stesso problema corretto in `/reset_rfa` del bot aste

## v3.4.4 (2026-10-07)

### Miglioramenti — trade builder
- Selezione giocatori: ogni giocatore mostra il contratto nel formato `importo x anni` (es. `Josh Hart 20x2`)
- Riepilogo della bozza/proposta (builder, proposta ai GM, invio agli admin, modifica): contratti accanto ai giocatori
- In offseason: avviso non bloccante se una squadra dopo la trade supera i 150M (meno eventuali penalità) della regular season; resta bloccante il limite di 165M
- Validatore: calcolo del cap post-trade in una funzione unica (`_cap_post_team`), usata anche dagli avvisi

## v3.4.5 (2026-10-07)

### Miglioramenti
- `/attiva_diritti` e 🏀 Rookie nel menu: ogni bottone mostra il contratto della rookie scale (es. `Dailyn Swain (#40 2026) — 1x2`); calcolo della scala in una funzione unica usata anche dalla conferma
- Bot aste: versione mostrata al riavvio letta dal suo CHANGELOG (era fissa a "beta-1")

## v3.4.6 (2026-10-09)

### Bug fix
- Trade builder admin (/admin_menu → Trade → Build): selezionando i diritti il bot si bloccava, perché la conversazione admin non aveva lo stato dei diritti. Aggiunti tutti gli stati del builder GM che mancavano: diritti, destinazioni nelle trade a 3-4 squadre, nota, salva bozza, elimina, modifica

## v3.5.0 (2026-10-09)

### Cambi ruolo: GM e admin separati
- Due modalità distinte dal callback: `cr:` (GM sulla propria squadra) e `ca:` (admin per conto di una squadra, da /admin_menu)
- Dal /menu e da `/cambio_ruolo` anche chi è admin agisce come GM: niente "Forzato admin", Saedro sempre come richiesta. Il forzato e la Saedro diretta solo dal pannello admin
- Fasi: i cambi ruolo (GM e admin) solo in regular season e playoff; prima un admin poteva entrarci in qualsiasi fase, e così compariva anche in `offseason-ruoli`

### Menu dei comandi di Telegram per fase
- Nuovo `comandi.py`: le voci GM legate a una fase (`build_trade`, `import_trade`, `taglia`, `attiva_diritti`, `decadimento`, `dpe`, `dichiarazione_ruoli`, `cambio_ruolo`) compaiono solo quando la fase le permette, con le stesse costanti dei comandi
- Registrazione all'avvio e a ogni cambio di fase

### Pannello admin: tutto quello che fa un GM, per conto di una squadra
- Menu dinamico per fase (DPE, Ruoli in sospeso e Cambi ruolo solo quando servono), con la fase nel titolo
- 🏀 **Attiva diritti**: squadra → diritto → conferma, contratto dalla rookie scale, in qualsiasi fase; avviso al GM, annuncio, ruolo da dichiarare in RS, sync
- 🏁 **Decadimento** diretto: squadra → giocatore → motivo → conferma; avviso al GM e annuncio
- 📊 **Situazione cap** (era "da implementare"): cap occupato / tetto attuale e giocatori a roster di tutte le squadre

### Bug fix
- **CHECK di `transazioni.tipo`**: il DB di produzione era nato da uno schema più vecchio di `schema.sql` e ammetteva solo `signed, traded, firma, taglio, cut, trade, rookie, dpe, decadimento`. L'attivazione dei diritti scrive `rookie_firma` e veniva rifiutata (fino a v3.4.5 il contratto restava creato e il rookie segnato firmato, senza transazione). `migrate_db()` ora ricrea il CHECK con l'unione dei due elenchi a ogni avvio; `schema.sql` allineato
- Decadimento: transazione (tipo `decadimento`, quello ammesso in produzione) + disattivazione contratto + impatti taglio in un'unica transazione DB; `/team_diff` mostra "Decaduto"
- Approva/Rifiuta decadimento: controllo admin (prima chiunque nel gruppo poteva premere); messaggio riscritto con `text_html`; il GM riceve l'esito (prima non sapeva nulla)
- `/attiva_diritti`: il controllo cap usava sempre 150M; ora il tetto della fase (165M in offseason, 150M − penalità in RS, `settings.cap_limite_team`). Contratto, rookie e transazione in un'unica transazione DB, con i diritti bloccati (`FOR UPDATE`) e ricontrollati

### Backup unico
- Un solo backup, sempre completo, dal bot main: `pg_dump --clean --if-exists --no-owner` (ripristinabile su DB vuoto o esistente), `aste.db` come copia verificata (`integrity_check`) con il WAL già consolidato (prima veniva copiato solo il file principale e le scritture ancora nel WAL andavano perse), **tutta** la cartella config (prima `settings.json` e `divisions.json` mancavano: cercava i vecchi `settings_main/aste.json`), `secrets.tar.gpg` se presente, `MANIFEST.txt`
- Secrets: `scripts/cifra_secrets.sh` li cifra sul server (gpg AES256, passphrase) in `secrets/cifrati/`, montata in sola lettura nel bot main: il bot allega solo il file cifrato
- Didascalia con data dei secrets inclusi (o avviso se mancano) e rimando a `docs/RECOVERY.md`; tolto il link al branch `master` inesistente
- Il bot aste non manda più backup suoi (doppioni); `/backup_ora` resta come copia d'emergenza del solo DB aste
- 📊 Situazione cap: 🔴 sopra il tetto, 🟠 in offseason sopra 150M − penalità, 🔵 in RS sotto il salary floor
- Nuova guida unica `docs/RECOVERY.md` (radice del repo); eliminate `DEV_RECOVERY.md`, `emergency_recovery_progettone.md` e la guida del bot aste (nomi dei secrets, percorso di `aste.db` e file di config erano sbagliati)

## v3.5.0a (2026-10-10)

### Bug fix
- `scripts/cifra_secrets.sh`: via SSH gpg falliva con "problem with the agent: A locale function failed" (pinentry di gpg-agent). Ora lo script chiede la passphrase da sé (due volte, con controllo) e la passa a gpg con `--pinentry-mode loopback --passphrase-fd`, senza agent; verifica di decifratura con la stessa passphrase
- `docs/RECOVERY.md`: decifratura con `--pinentry-mode loopback`

## v3.5.0b (2026-10-10)

### Miglioramenti
- Backup: link "📖 Guida di ripristino" nella didascalia (e nel MANIFEST) di ogni backup, costruito da `repo_url` in `config/globals.json` (fuori da git, così l'URL non sta nel codice). Senza `repo_url` resta il testo `docs/RECOVERY.md`

## v3.6.0 (2026-10-10)

### Trade
- Nuovo `/my_trades` (anche `/mie_trade` e menu → Trade → 📂 Le mie trade): tutte le trade della squadra, proposte o ricevute, con lo stato (📝 🗳 ⏳ ✅ ❌ 🚫). Dettaglio con voti, motivazione del rifiuto e azioni: modifica (bozza), voto, ritiro della propria proposta ancora in voto, "♻️ Riprendi come bozza" per le rifiutate (copia squadre e asset in una nuova bozza; l'originale resta)
- Passaggi di stato atomici (`db.cambia_stato_trade`): invio ai GM/admin solo da bozza, rifiuto di un GM solo se ancora in voto, Rifiuta admin solo se ancora in approvazione (prima poteva segnare "rifiutata" una trade già approvata ed eseguita), approvazione solo se in approvazione; `_scrivi_trade` rifiuta anche le trade rifiutate o annullate
- Voti: può votare solo il GM della squadra; premere ❌ senza confermare non cancella più il voto (prima la trade poteva arrivare agli admin come accettata); passaggio agli admin atomico, una sola volta anche con voti simultanei
- Approva/Rifiuta trade solo per gli admin; se l'esecuzione fallisce i bottoni restano (prima sparivano e la trade restava bloccata in approvazione)
- `/annulla_trade` annulla solo una bozza (prima poteva segnare annullata una trade già inviata o approvata rimasta in memoria)
- `/bozze_trade`: le proposte da votare mostravano "None" al posto dell'etichetta

### Richieste agli admin (DPE, Saedro, decadimento)
- Nuova tabella `richieste_admin`: una sola richiesta aperta per giocatore e tipo (il GM viene avvisato se ne ha già una; dopo 7 giorni senza risposta può rimandarla). Approva/Rifiuta la chiudono in modo atomico: la seconda decisione risponde "già gestita" e non fa niente. Le azioni dirette dal pannello admin chiudono l'eventuale richiesta aperta. Compatibile con i bottoni già inviati prima della v3.6.0
- Approva/Rifiuta DPE solo per gli admin
- Saedro approvabile solo in regular season e playoff

### DPE
- Pre o post deadline, importo e squadra valutati al momento dell'approvazione (prima: al momento della richiesta). Logica unica `applica_dpe()` per richieste dei GM e DPE diretta admin
- DPE post-deadline: cambio ruolo gratuito "🏥 Extra DPE" verso il ruolo dell'infortunato, uno per DPE (nuovo tipo `dpe_extra` in `cambi_ruolo`)

### Ruoli
- Giocatore con una sola posizione eleggibile che arriva in squadra in regular season (trade, attivazione diritti, `/registra_firma`): ruolo assegnato subito, con annuncio, senza dichiarazione da fare

### Roster
- Colonna **FM** (fantamedia Basketball-Reference) nell'immagine del roster, con la stagione nell'intestazione (es. "FM 25-26"). Stagione unica per tutta la lega: quella in corso da quando almeno metà dei giocatori sotto contratto ha una fantamedia di quell'anno; "—" per chi non ha dati. `/roster <data>`: medie a quella data (ultima rilevazione bref fino a quel giorno) e stagione scelta con i contratti e i dati di allora

### Database
- `migrate_db()`: i CHECK su `transazioni.tipo` e `cambi_ruolo.tipo` vengono ricreati con l'unione di valori del codice, valori già ammessi e valori presenti nei dati (non toglie mai niente); se fallisce scrive un errore nel log senza bloccare l'avvio

### Google Sheets
- Penalità cap nel foglio Roster col segno meno: `SALARY CAP [-5]` (richiede `clasp push`)

## v3.7.0 (2026-10-10)

### Basketball-Reference
- Job delle 10:00 (solo regular season e playoff) riscritto in `handlers/bref.py`, sempre con una sola richiesta alla pagina per_game, eseguita fuori dal loop del bot (`asyncio.to_thread`):
  - append in `bref_stats` per chi ha giocato (partite aumentate), come prima;
  - foglio **BrefRaw** sincronizzato con la tabella, come il vecchio script del Raspberry: stessa pulizia (niente header ripetuti, riga dei totali per gli scambiati con l'ultima squadra al posto di 2TM), tutte le colonne, `sheet.clear()` e riscrittura da A1. Nuovo endpoint `/gas/bref` sul gas-router, `handleBrefRaw` in `gas/bref.gs`
  - messaggio sul canale log con i giocatori aggiornati, l'esito del foglio e i **🔀 cambi squadra NBA** (squadra della riga nuova diversa dalla precedente)
  - errori dello scraper segnalati sul canale log
- **Giocatori nuovi**: quelli di bref non in anagrafica vengono proposti al dev con ✅ Crea tutti / ❌ Ignora, accanto a ciascuno gli eventuali giocatori già in anagrafica con un nome simile. Elenco in `bref_nuovi`: bottoni validi anche dopo un riavvio, gli ignorati non tornano
- La riga "League Average" della tabella non finisce più in `bref_stats`

### Date di nascita
- `/set_nascita Nome GG-MM-AAAA` (solo admin), anche più giocatori in un messaggio, uno per riga. Abbinamento severo (`nomi.py`): nome esatto senza accenti/punteggiatura → salvato; omonimi o nomi simili (soglia 0.88) → bottoni da confermare; altrimenti "non trovato"
- `/nascite_mancanti` e report il lunedì alle 9:30 al dev: giocatori sotto contratto senza data, in un blocco pronto da completare e rimandare

### Correzioni
- Documentazione: il backup settimanale nel gruppo admin parte il **sabato** alle 00:30 (notte tra venerdì e sabato), non la domenica: in python-telegram-bot ≥ 20 i giorni di `run_daily` vanno da 0 = domenica a 6 = sabato

## v3.8.0 (2026-10-10)

### Dashboard in LAN
- Nuovo servizio `nocodb` (NocoDB 2026.09.1) per guardare il database a tabelle, con filtri, ordinamenti e viste salvate. Porta 8090 (variabile `NOCODB_PORT`), nessuna porta aperta sul router: raggiungibile dalla rete di casa e via Tailscale
- `scripts/setup_dashboard.sh`: crea `secrets/nocodb.env` (admin NocoDB, segreto JWT) e l'utente PostgreSQL `lettore` in sola lettura (SELECT su tabelle e viste, anche future; transazioni read-only di default), e stampa i dati per collegare il database in NocoDB

### Trade a 3-4 squadre (revisione completa)
- **Destinatario `?`**: un asset aggiunto dall'editor (`/edit_trade`, `/bozze_trade`, `/my_trades` → Modifica o Riprendi come bozza) in una trade a 3+ restava senza destinatario, la trade risultava valida e all'esecuzione il giocatore finiva alla squadra "?". Ora "✅ Fatto" chiede sempre a chi va ogni asset senza destinatario; il validatore blocca `?`, destinatari fuori dalla trade, asset ceduti e ricevuti dalla stessa squadra, asset doppi, trade vuote e squadre che non cedono né ricevono niente, e controlla anche pick e diritti; `_scrivi_trade` rifiuta comunque un destinatario non valido (bozze vecchie già nel DB)
- **Import a 3+ squadre**: ogni asset ceduto deve comparire nel "riceve" di una sola altra squadra e ogni asset ricevuto deve essere ceduto da qualcuno (prima: asset senza "riceve" → destinatario `?` senza errori)
- **Notifiche a tutte le squadre**: rifiuto di un GM, rifiuto degli admin, "tutti hanno accettato" e annullamento admin arrivano a tutte le squadre coinvolte (prima solo al proponente: la terza squadra non sapeva com'era finita). Il proponente vede l'avanzamento dei voti a ogni accettazione. Per le trade create dagli admin, il rifiuto di un GM arriva al gruppo admin
- **`/annulla_trade_admin`**: dopo un rollback riuscito andava in errore (`testo` non definito) e non avvisava nessuna squadra
- **Builder**: dal secondo diritto in poi il tap non faceva niente (stato sbagliato dopo il primo); doppia `answer()` nei toggle giocatori/pick/diritti; doppio tap su una squadra la contava due volte (GM e admin); protezioni della pick perse ricaricando la lista
- **Bottoni vecchi**: "Elimina bozza" poteva cancellare una trade già in voto o dagli admin, e i bottoni dell'editor potevano togliere o aggiungere asset a una trade già inviata. Ora agiscono solo sulle bozze e solo per chi le ha create (o un admin). "Proponi"/"Manda ad admin" rivalida sempre la trade al momento dell'invio
- **Editor**: si possono aggiungere anche i diritti; giocatori mostrati con il contratto (`20x2`), destinatari con il nome della squadra; da `/edit_trade` ora funzionano anche nota e destinatari
- Voto: solo le squadre chiamate a votare (non chi apre il riepilogo da un altro messaggio); note dei GM con caratteri HTML non rompono più i messaggi

### Google Apps Script
- `gas/.claspignore`: `globals_sample.gs` non va più su Apps Script (insieme a `globals.gs` dichiarava due volte `CONFIG` e la web app non partiva: "SyntaxError: Identifier 'CONFIG' has already been declared")
- `gas/appsscript.json` allineato a quello di Apps Script, con la sezione `webapp` (esegui come proprietario, accesso a chiunque)

## v3.8.1 (2026-10-11)

### /team_diff con i contratti
- IN con il contratto alla data finale, OUT con quello alla data iniziale (`20x2`; con DPE `15x2 (DPE, era 20)`)
- Nuova sezione 🔁 **Contratto cambiato**: giocatori rimasti in squadra con un contratto diverso tra le due date (nuovo contratto, DPE approvata o scaduta), `vecchio → nuovo`. Il solo anno in meno tra una stagione e l'altra non conta come cambio
- Anni residui calcolati sulla stagione di ciascuna data (da luglio quella che inizia); DPE dalla tabella `dpe` approvate entro quella data (`db.get_dpe_at`)
- `db.get_roster_team_at` restituisce anche `contratto_id`
- Pick con il nome della squadra d'origine invece dell'ID

## v3.8.2 (2026-10-11)

### Dashboard NocoDB, allineata a come funziona davvero
- `scripts/setup_dashboard.sh` riscritto (rilanciabile, anche dopo un ripristino): dati interni di NocoDB nel database PostgreSQL `nocodb` (utente dedicato, max 10 connessioni, senza accesso al database della lega) invece di SQLite, che con la 2026.09.1 non riusciva a creare l'admin; `NC_ALLOW_LOCAL_EXTERNAL_DBS=true` per collegare il PostgreSQL interno; niente `NC_ADMIN_*`, l'account si crea registrandosi al primo accesso
- Utente `lettore`: timeout di 30 secondi su query e transazioni lasciate aperte (non può più bloccare le `ALTER TABLE` di `migrate_db()` all'avvio dei bot) e massimo 5 connessioni; database della lega non più accessibile "a chiunque" (`REVOKE CONNECT … FROM PUBLIC`)
- `docker-compose.yml`: `mem_limit: 1g` per NocoDB
- `RECOVERY.md`: dopo un ripristino del database va rilanciato lo script della dashboard

## v3.9.0 (2026-10-12)

Revisione del codice contro il regolamento.

### Tagli
- 1x1 oltre i 3 gratuiti: consentito con spalmatura 1x1 (prima vietato; il regolamento ammette tagli illimitati). Il limite dei 3 gratuiti è ricontrollato alla conferma (prima solo nell'anteprima: aprendone due se ne facevano 4)
- Regular season: bloccato il taglio che porta il roster sotto i 10 giocatori o che lascia scoperti i minimi dei ruoli (4 G, 4 F, 2 C)
- Contratto chiuso, transazione e rate in un'unica transazione DB; bottone di conferma inutilizzabile a mercato chiuso

### Decadimento
- Nuovo motivo **✂️ Cam Thomas exception** (giocatore tagliato in NBA, senza squadra da un mese di mercato NBA aperto; condizioni verificate dagli admin sulla richiesta del GM): contratto chiuso senza spalmatura, le spalmature esistenti restano. Se la stessa squadra lo rifirma entro un anno deve dargli almeno il contratto precedente: controllato in `/registra_firma` e nel bot aste (apertura asta e offerte)
- Motivo ritiro o altra lega: tolte anche le spalmature future di chi aveva tagliato il giocatore in passato (regolamento: "il suo stipendio non peserà più neanche se in passato è stato tagliato"); con "altro" (Cam Thomas) solo quelle della squadra
- `/ritiro_fa <nome>` (admin): stesso effetto per un free agent che si ritira

### Altro
- Attivazione diritti: controllo slot (prima si poteva arrivare a 16 giocatori)
- `/registra_firma`: anni minimi obbligatori (20M → x2, 35M → x3) e avviso se la squadra risulta oltre il tetto o oltre 15 giocatori
- Trade: la DPE segue il giocatore. All'esecuzione (e all'annullamento) la riga `dpe` passa alla squadra che lo riceve, che lo paga ridotto e senza occupare slot; prima il controllo della trade lo contava ridotto ma dopo la trade roster e cap della nuova squadra lo vedevano pieno. Anche il controllo slot della trade ora esclude i giocatori con DPE
- `tests/`: prove dei due bot su PostgreSQL locale e configurazione finta (`tests/run.sh`, istruzioni in `tests/README.md`). `tests/guardia.py` le blocca sul server (cartella `secrets/`), nei container, su database non locali o sul database `fantabasket`

## v3.9.1 (2026-10-12)

### Promemoria spalmature
- Report mensile (il 1° del mese alle 9:45, gruppo admin, solo se c'è qualcuno) dei free agent con spalmature ancora attive: quanto pesano e su quali squadre, ultima partita rilevata su Basketball-Reference, eventuale Cam Thomas exception con data. Serve a trovare chi si è ritirato o è andato in un'altra lega e chiuderlo con `/ritiro_fa` (`handlers/spalmature.py`)
- `/report_spalmature` (admin): lo stesso report su richiesta

## v3.9.2 (2026-10-12)

- `/list` (admin) anche nel bot principale: squadre con id e GM, come nel bot aste


## v3.9.3 (2026-10-12)

### Guide riscritte
- `docs/guida_gm.md` e `docs/guida_admin.md` (e le due del bot aste) riscritte in modo discorsivo, con esempi: trade a 3 squadre col formato "riceve", voto e notifiche a tutte le squadre, editor e destinatari, DPE che segue il giocatore, tagli (4° 1x1, minimi in RS), decadimento con la tabella dei motivi e Cam Thomas exception, `/ritiro_fa` e report spalmature, `/registra_firma` con esempio, `/list`
- `/sync_sheets` indicato come comando dev (lo è sempre stato)

### Menu e aiuti
- Tolto dal menu admin `/approva_trade`, che non esiste (le trade si approvano coi bottoni nel gruppo)
- `/dev`: aggiunti `/dev_player`, `/nuovo_giocatore`, `/sync_sheets`; `/nuovo_giocatore` anche nel menu dev
- Nuova prova `tests/docs/guide_e_menu.py`: ogni comando citato nelle guide, negli aiuti `/admin` e `/dev` e nei menu "/" deve esistere nel suo bot

## v3.9.4 (2026-10-12)

### Guide dev
- Nuove `docs/guida_dev.md` per i due bot: promemoria tecnico (mappa del progetto, config, fasi, tabelle, file, prefissi dei bottoni, regole e dove stanno, job, comandi, integrazioni, backup, come sviluppare e rilasciare, cose non ancora automatizzate). `/guida_dev` (solo dev) le manda su Telegram
- La prova `guide_e_menu` controlla anche le guide dev e il benvenuto del bot aste

### Penalità cap
- **`/set_cap_penalizzato <team_id> <valore>` (admin) ora sta nel bot principale.** Nel bot aste scriveva teams.json, che lì è montato in sola lettura: il comando andava in errore e la penalità si poteva cambiare solo a mano. Aggiorna il foglio della squadra; nel bot aste il comando rimanda qui
- Guide: esempi con gli id veri delle squadre (`team07`), non nomi inventati

## v3.9.5 (2026-10-12)

### Fogli Google
- Il foglio Roster si aggiorna **sempre per tutte le 24 squadre** (`gas_client.sync_teams` ignora l'elenco che riceve): dopo trade, tagli, firme, DPE, rookie, decadimenti, penalità e coda del bot aste. Prima ogni operazione aggiornava solo le squadre coinvolte

### Bot aste (v56)
- Offerta massima di nuovo 141 (vedi CHANGELOG del bot aste)

## v3.10.0 (2026-10-12)

Registro unico e controlli, provati prima su una copia del database di produzione (foto di tutte le 24 squadre prima e dopo, differenze tutte volute).

### Registro unico in `transazioni`
- Colonna `oggetto` (`giocatore` | `diritti` | `pick` | `squadra`) e `pick_id`; `giocatore_id` facoltativo; controllo `transazioni_oggetto_check`. Tipo nuovo `iniziale`
- Vista **`movimenti_giocatori`**: tutte le query che ricostruiscono un roster (roster a una data, `/team_diff`, regola dei 60 giorni, fantamedie, Cam Thomas, report spalmature, regola dei 30 giorni del bot aste) leggono la vista e non la tabella; a parità di orario vince l'ultima riga (`timestamp DESC, id DESC`). Prova `tests/docs/letture_transazioni.py`: vieta di leggere `transazioni` fuori dalle funzioni ammesse
- **Storico di pick e diritti** creato una volta sola all'avvio (`crea_storico_pick_diritti`): proprietari all'avvio del bot ricostruiti all'indietro dalle trade, riga `iniziale` + una riga per ogni trade e annullamento, verifica che tutto torni con lo stato di oggi (altrimenti non scrive niente). Da qui in poi trade, annullamenti, attivazione e scadenza dei diritti scrivono il loro movimento
- **`/team_diff` mostra finalmente pick e diritti** scambiati (prima `get_pick_at`/`get_diritti_at` usavano il proprietario di oggi: le pick passate di mano non comparivano mai), con il motivo (Trade, Trade annullata, Attivati, Scaduti)

### Bug trovati sui dati veri
- **Jokić "tagliato"**: i due tagli gratuiti pre-bot di team08 e team09 erano agganciati al giocatore con id 1. Per il bot aste team21 aveva uno slot fantasma e per roster a una data e `/team_diff` Jokić era fuori squadra dal 30/09. Ora sono eventi di squadra (`oggetto = 'squadra'`): contano ancora come tagli gratuiti, non spostano nessuno
- **`roster_attuale`** (usata dai ruoli: minimi, regola dei 60 giorni, posizioni "sotto contratto") prendeva l'ultimo movimento con una squadra di arrivo: chi era stato tagliato o era decaduto restava nella squadra di prima (5 casi). Ora = contratti attivi
- **TRADE-2026-021** risultava "annullata" ma era stata eseguita (vecchio `/annulla_trade_admin` che andava in errore a metà): rimessa "approvata" (regola: movimenti di esecuzione presenti, nessun annullamento)
- **Scadenza dei diritti 2nd**: `conta_diritti_attivi_anno` e `scadi_diritti_anno` confrontavano l'anno (TEXT) con un intero: il promemoria dei 3 giorni e il bottone "Conferma scadenza" sarebbero andati in errore a gennaio

- **Taglio dal pannello admin**: aveva un percorso suo, rimasto indietro: il tap sul giocatore tagliava subito (niente anteprima), senza i controlli di regular season (minimo 10, minimi dei ruoli), senza annuncio sul canale né avviso al GM, e scriveva contratto, movimento e spalmature in passi separati. Ora usa lo stesso codice dei GM (`tagli.esegui_taglio`): anteprima con conferma, stesse regole, tutto in un'unica transazione DB, annuncio "registrato da un admin" e avviso al GM

### Controllo di coerenza
- Ogni notte all'01:00 (`handlers/coerenza.py`): squadra del contratto attivo = ultimo movimento per ogni giocatore, un solo contratto attivo, proprietario di pick e diritti = ultimo movimento. Scrive al dev solo se trova qualcosa; `/dev_coerenza` (dev) lo lancia subito


## v3.11.0 (2026-10-12)

Rookie scale e cambio di stagione. Provato su una copia del database di produzione: migrazione (solo i 66 contratti rookie dal II al IV anno cambiano `stagione_firma`, cap, slot, pick e roster a ogni data identici) e simulazione di tutti i passaggi fino alla free agency 2027.

### Anni dei contratti e x0
- Gli anni residui si calcolano sempre, rookie compresi: `anni_originali − (stagione − stagione_firma)`. **0 = x0, contratto finito**
- Un x0 resta in squadra fino all'inizio della free agency e si può scambiare, ma **non pesa né sul cap né sugli slot**. Unica eccezione l'RFA dichiarato: pesa sul cap, non sugli slot. Vale ovunque: cap e slot dei due bot, trade, tagli (un x0 non si taglia), DPE, attivazione diritti, situazione cap, immagini di roster e assets, fogli Google (gli x0 non dichiarati non ci vanno, l'RFA ha il flag A)
- Migrazione una tantum (tabella `migrazioni`): i contratti rookie dal II al IV anno avevano `stagione_firma` = anno della prima firma; ora partono dalla stagione in corso, così gli anni calcolati tornano

### Cambio di stagione (`handlers/stagione.py`)
- Entrando in **offseason-rinnovi** (solo arrivando da regular season, playoff o break: tornare indietro ai rinnovi non fa più avanzare la stagione), il bot aggiorna la rookie scale con contratti nuovi (`attivo = FALSE` sul vecchio, movimenti `rookie_scala` / `rookie_fine_scala`):
  - II anno: importo della tabella (niente se è uguale, come per le pick basse);
  - IV anno: importo della tabella solo per i rinnovi di scala, con la Doncic l'importo resta;
  - fine IV anno: Doncic d'ufficio sulla fantamedia migliore del III e IV anno, se più alta; il contratto diventa un x0 normale
- **Doncic**: fantamedia migliore delle ultime due stagioni per difetto (24,99 → 24); 12 + 0,6 per punto da 20 a 24, 15 + 0,4 per punto da 25; importo per eccesso
- Il passaggio ai rinnovi e l'inizio della FA mostrano prima un'anteprima e chiedono conferma; il dettaglio va nel gruppo admin
- Entrando in **offseason-rfa**: pick del draft di 6 anni dopo per tutte le squadre (movimento `creata`)
- Entrando in **offseason-fa**: gli x0 non rinnovati e non RFA scadono (`expired`), elenco sul canale
- Entrando in **regular-season-fa**: squadre sotto il salary floor o sopra il tetto nel gruppo admin, con il `/set_cap_penalizzato` già scritto. Nessun automatismo
- Annunci di fase aggiornati (rinnovi, RFA, FA)

### Rinnovi rookie e RFA (GM e admin)
- **`/rinnovo_rookie`** (o 🔁 nel /menu, fase rinnovi): rookie a fine II anno, scala del III anno o Doncic se più alta, x2. Illimitati, non contano nei 2 rinnovi
- **`/dichiara_rfa`** (o 🔒 nel /menu, fase rinnovi): un RFA per squadra tra gli x0, sostituibile o revocabile. Tabella `rfa_dichiarati`; la dichiarazione vale finché il contratto x0 è attivo (l'asta RFA la chiude da sola)
- Pannello admin, fasi rinnovi e draft: 🔁 Rinnovi rookie e 🔒 RFA squadre per conto dei GM, con 📋 elenco dei dichiarati
- **Trade con RFA**: dopo la trade ogni squadra può avere al massimo un RFA (RFA contro RFA, o verso chi non ne ha), e l'RFA pesa sul cap di chi lo riceve. La dichiarazione segue il giocatore (anche nell'annullamento)

### Controlli
- Controllo notturno: x0 attivi fuori da rinnovi/draft/RFA e contratti rookie oltre il IV anno
- `/dev_stagione` (dev): anteprima del prossimo cambio di stagione; `/dev_stagione rifai` ripete i passaggi della fase in corso se al cambio di fase sono falliti (sono tutti rilanciabili)
- `/team_diff`: contratti finiti mostrati come x0, pick nuove con motivo "Nuova"
- Prove nuove: `tests/main/stagione.py`, `tests/main/stagione_ui.py`, `tests/aste/rfa_dichiarati.py`

### Bot aste (v58)
- Cap e slot con gli x0 e gli RFA dichiarati, aste RFA aperte da sole (vedi CHANGELOG del bot aste)

## v3.11.1 (2026-10-12)

### Messaggi lunghi come file
- Nuovo `shared/messaggi.py`, per tutti e due i bot: i report e gli elenchi per admin e dev che non stanno in un messaggio di Telegram arrivano come riassunto più un file `.md` col testo completo, creato in memoria (niente su disco). Quelli corti restano messaggi normali
- Qui: dettaglio del cambio di stagione e `/dev_stagione`, report di inizio regular season (cap e vincoli dei ruoli), ruoli mancanti a fine dichiarazione (con molte squadre incomplete superava i 4096 caratteri e Telegram lo rifiutava), spalmature, controllo di coerenza, `/dev_trade`, `/dev_roster`, `/job_status`. L'elenco delle date di nascita mancanti resta in messaggi, perché si copia e si rimanda al bot
- Gli x0 scaduti a inizio FA escono sul canale raggruppati per squadra

### Cambio di stagione
- Le pick dell'anno +6 si creano entrando nei rinnovi, cioè al cambio di stagione (prima all'inizio della fase RFA). Fino al draft dell'anno le annate scambiabili sono quindi 7
- I passaggi automatici di una fase sono indipendenti: se fallisce la rookie scale, le pick nuove vengono create lo stesso (e viceversa); `/dev_stagione rifai` ripete quello che manca
- Il dettaglio del cambio di stagione riporta anche quanti contratti sono x0 dopo il passaggio
- IV anno di scala: la regola è "mai sotto la tabella" (confermata da Luca). Un rinnovo III-IV sotto l'importo del IV anno sale a quello; una Doncic è già più alta e resta. Con la tabella di oggi il risultato è lo stesso della 3.11.0, ma regge anche se la tabella cambia

### Bot aste (v59)
- `/all_aste`, `/firme` e i comandi dev lunghi arrivano come file (vedi CHANGELOG del bot aste)

## v3.11.2 (2026-10-12)

- **Report del cambio di stagione completo**: elenca tutti i rookie che cambiano anno di scala, anche quelli che restano com'erano, con il motivo. Dal I al II anno: importo nuovo oppure "stesso importo in tabella" (pick basse). Dal III al IV anno: importo nuovo oppure "Doncic, la tabella dice N" o "stesso importo in tabella". Prima l'anteprima mostrava solo chi cambiava importo, e un passaggio senza cambi (come il III → IV del 2027) non compariva per niente. Nei rookie a fine II anno c'è anche il contratto che finisce
- Contratti rookie con una forma inattesa per il loro anno di scala (per esempio un II anno con anni ancora da giocare) finiscono in "⚠️ Da controllare" invece di essere saltati in silenzio. Sui dati veri: nessuno
- Il riepilogo nella conferma del cambio fase e la didascalia del file riportano anche gli invariati

## v3.11.3 (2026-10-12)

- Report del cambio di stagione: per ogni rookie a fine II anno c'è anche la **stima del rinnovo rookie** (scala del III anno, o Doncic se più alta, con la fantamedia usata). Il rinnovo resta una scelta del GM: la Doncic d'ufficio c'è solo a fine IV anno
- `/dev_stagione` avvisa che Doncic e rinnovi sono stime con le fantamedie di oggi; al cambio di stagione si usano quelle di fine stagione

## v3.11.4 (2026-10-12)

Passata sulla documentazione dopo la 3.11.
- Guide dev dei due bot: `shared/` (ruoli e messaggi lunghi), chiavi Doncic di settings, `trade_deadline` da aggiornare ogni stagione, significato di `stagione_firma` e `anno_firma`, regole dei contratti (mai cancellati, ogni cambio col suo movimento), piano del cambio di stagione (invariati, stima del rinnovo, anomalie), x0 non tagliabili, regola RFA nella validazione delle trade, cosa resta da fare (rinnovi normali e draft), diagnosi delle aste RFA, cap e slot da tenere uguali nei due bot
- Guide GM e admin: x0 e sigla A nel roster e sul foglio, rookie che cambia contratto in `/team_diff`, report di stagione con tutti i rookie e la stima del rinnovo
- README del bot aste riscritto (era fermo a quando contratti e cap stavano nel JSON); README principale con il cambio di stagione; `tests/README.md` con le prove nuove; MIGRATION aggiornato
- Tolte le vecchie guide di emergenza (`docs/DEV_RECOVERY.md`, `docs/emergency_recovery_progettone.md` del bot principale, `docs/emergency_recovery.md` del bot aste): erano state sostituite da `docs/RECOVERY.md` già nella v3.5.0 ma i file erano rimasti, con istruzioni ormai sbagliate
- Bot aste: aiuto `/admin` e menu "/" dicono che `/nuova_rfa` serve solo per le RFA a mano

## v3.11.5 (2026-10-12)

- **`/trade_deadline [AAAA-MM-GG]`** (admin): senza data mostra la trade deadline e quando scadono i diritti delle seconde (10 giorni prima); con la data la imposta, solo se cade nella stagione in corso. Prima si poteva cambiare solo a mano in `globals.json`
- Entrando nei rinnovi, se la trade deadline è ancora quella della stagione prima, promemoria nel gruppo admin con il comando

## v3.12.0 (2026-10-12)

### Cap e slot in un posto solo
- Nuovo **`shared/cap.py`**: cap occupato, contratti che pesano, spalmature, giocatori che occupano uno slot, peso e slot del singolo giocatore, frammenti SQL e anni residui. I due bot lo chiamano con la loro funzione di query, come per i ruoli: prima avevano ciascuno la sua copia delle stesse query, e una regola nuova andava ricordata in due posti
- Qui: `cap_occupato_team`, `peso_cap_giocatore`, `occupa_slot` chiamano il modulo condiviso; `get_roster_team` ha per ogni giocatore `pesa_cap` e `occupa_slot`, che `slot_occupati` e `cap_roster` sommano. Validazione delle trade con la stessa regola per chi entra e chi esce
- **DPE e slot come da regolamento**: libera lo slot solo una DPE approvata prima della deadline (`dpe.pre_deadline`). Prima bastava una DPE qualsiasi della stagione, in tutti e due i bot. Oggi non cambia niente (l'unica DPE della stagione è pre-deadline)
- Prova generale sulla copia del database: foto delle 24 squadre identiche prima e dopo; conti di cap e slot dei due bot uguali per tutte le squadre oggi, ai rinnovi 2027 con x0, rinnovi rookie e RFA, e con una DPE prima e una dopo la deadline. Prova nuova `tests/main/cap_condiviso.py`

### Deploy
- Da questa versione ogni zip contiene `deploy.sh` e `rilascio.json`: `Z=…zip; bash <(unzip -p $Z deploy.sh) $Z` controlla zip e versione (avvisa se è già installata o più vecchia), mostra un riepilogo e chiede conferma, fa il dump del database, scompatta, cancella i file tolti, riavvia i bot nell'ordine giusto controllando che partano senza errori, fa commit e push e sposta in archivio gli zip oltre gli ultimi 5. Se un bot non parte non fa il commit e dice come tornare indietro. Lo stesso script è in `scripts/deploy.sh`

### Bot aste (v61)
- Cap e slot da `shared/cap.py` (vedi CHANGELOG del bot aste)

## v3.12.1 (2026-10-12)

- La ricerca di una squadra da testo (id, nome della squadra o del GM, inizio del nome, errore di battitura) passa in `shared/squadre.py`: `/roster`, `/assets`, `/team_diff` qui e `/team` nel bot aste usano la stessa
- `deploy.sh`: l'output di build e avvio di Docker finisce in un file e si vede solo se qualcosa va storto

### Bot aste (v62)
- `/team` come `/roster` (vedi CHANGELOG del bot aste)

## v3.13.0 (2026-10-12)

Niente cambia per chi usa i bot, tranne un bottone rotto che ora funziona.

- `handlers/trade.py` (2.200 righe) diviso per fase della trade, spostando il codice senza cambiarlo: `trade_comune.py` (stati, riepilogo, tastiere, permessi sulla bozza, annuncio, notifiche), `trade_crea.py` (`/build_trade`, `/import_trade`), `trade_modifica.py` (`/edit_trade`), `trade_voto.py` (proposta, voti, approvazione admin), `trade_esegui.py` (`_scrivi_trade`, `/annulla_trade_admin`), `trade_liste.py` (`/my_trades`, `/bozze_trade`). `trade.py` registra gli handler e in testa ha l'indice
- Corretto: nel pannello admin, ✂️ Taglia → scelta della squadra non si apriva (importava una funzione che non esiste più). Trovato dalla prova nuova qui sotto
- Prova `tests/docs/nomi_importati.py`: ogni `from modulo import nome`, anche dentro le funzioni (pyflakes non li controlla), e ogni `db.funzione` puntano a un nome che esiste; le sostituzioni fatte dalle prove devono colpire il modulo dove la funzione è definita
- Specchietto `docs/regolamento_e_codice.md`: ogni regola del regolamento con il codice che la applica, la prova che la controlla e le differenze da decidere (luxury dei penalizzati, Stepien e RFA in trade scritti in due modi nel regolamento, offerta massima 141, floor nelle trade)
- Prova `regolamento_numeri`: i numeri del regolamento ricopiati a mano (roster, cap, tempi, Stepien anche nella logica, tabella dei minimi, tagli, DPE, rookie scale, Doncic, fantapunti, ruoli) contro quelli del bot
- Prova `taglio_admin`: anche la scelta della squadra

### Bot aste (v63)
- `admin.py` e `firma.py` divisi allo stesso modo (vedi CHANGELOG del bot aste)

## v3.13.1 (2026-10-12)

- **RFA in trade**, regola decisa il 12/10/2026. Prima delle aste RFA (fasi rinnovi e draft) un RFA dichiarato si può scambiare e perde la dichiarazione: per chi lo riceve è un x0 che non pesa sul cap, chi lo cede può dichiararne un altro (nei rinnovi da solo con `/dichiara_rfa`, nel draft tramite un admin). Il riepilogo della trade lo avvisa e dopo l'esecuzione i GM delle due squadre ricevono un messaggio. Con le aste aperte (dalla fase RFA) resta com'era: la dichiarazione segue il giocatore e dopo la trade ogni squadra ha al massimo un RFA. Annullando una trade la dichiarazione torna dov'era, se intanto la squadra non ne ha dichiarato un altro. Colonna nuova `rfa_dichiarati.nota`
- Specchietto `docs/regolamento_e_codice.md`: al posto delle cose da decidere, le correzioni da fare al regolamento con il testo proposto (luxury 165 per tutti, Stepien, RFA in trade, floor nelle trade)
- Prova `regolamento_numeri`: anche il salary floor nelle trade in stagione

## v3.13.2 (2026-10-12)

- L'RFA si dichiara e si cambia quante volte si vuole fino all'inizio delle aste RFA: `/dichiara_rfa` (e 🔒 nel menu) funziona anche nella fase draft, non più solo nei rinnovi. Dopo una trade che fa decadere la dichiarazione, il GM che ha ceduto l'RFA ne dichiara un altro da solo

## v3.13.3 (2026-10-12)

- RFA sui canali: ogni dichiarazione, cambio, ritiro e ogni trade di un RFA è una riga sul canale log (chi, cosa, al posto di chi, registrato da un admin). Sul canale principale non arriva più un messaggio per ogni dichiarazione: c'è un solo riepilogo della stagione con gli RFA di tutte le squadre, che il bot modifica a ogni cambio (anche dopo una trade o il suo annullamento). Se il messaggio viene cancellato, al cambio successivo ne manda uno nuovo. Tabella nuova `messaggi_fissi`

## v4.0.0 (2026-10-12)

- **loucabot**, il terzo bot del progettone (`fantabasket-loucabot/`, servizio `loucabot`): il campionato. La v1 è il calendario: import del CSV delle giornate, partite NBA da ESPN, scadenza della formazione e squadre a media per ogni giornata, avvisi agli admin se cambiano, `/calendario` per i GM. Prima del deploy va creato il token in `secrets/bot_token_loucabot.txt` (istruzioni in `fantabasket-loucabot/README.md`)
- `deploy.sh`: prima di toccare qualcosa controlla che ci siano tutti i file di `secrets/` richiesti dal `docker-compose.yml` della versione, e se ne manca uno si ferma dicendo quale
- `deploy.sh`: prima del commit toglie dallo staging tutto quello che sta in `secrets/`, `config/`, i `.db` e `globals.gs`, così non finiscono su GitHub anche se il `.gitignore` non li escludesse

## v4.0.1 (2026-10-12)

- loucabot v2: le partite della NBA Cup da decidere ("TBD" su ESPN) non contano più come una squadra a media

## v4.0.2 (2026-10-12)

- loucabot v3: canale log suo (`log_channel_id_louca` in `globals.json`) con import, sincronizzazioni ed errori; al gruppo admin solo i cambi del calendario

## v4.1.0 (2026-10-12)

- loucabot v4: tabellini ESPN e fantapunti del regolamento, foto degli infortunati, abbinamento dei giocatori con l'id ESPN, calcolo del punteggio di giocatore e squadra (FADD) e dell'esito con i supplementari, `/fantapunti`. Mancano i quintetti e le panchine (bot a parte)

## v4.1.1 (2026-10-12)

- Anagrafica: `giocatori.espn_id` e `nome_espn` (indice unico sull'id), scritti da loucabot v5; gli abbinamenti della v4.1.0 passano lì da soli

## v4.1.2 (2026-10-12)

- loucabot v6: menu dei comandi per scope (gruppi, privato, admin, dev) e guide GM, admin e dev come gli altri bot

## v4.2.0 (2026-10-13)

- loucabot v7: il calendario sul foglio Google Calendario. gas-router: endpoint `/gas/calendario` (timeout lungo). Script: `gas/calendario.gs` e azione `calendario` in `main.gs` (serve `clasp push` e una Nuova versione della web app)

## v4.2.1 (2026-10-13)

- loucabot v8 e `gas/calendario.gs`: il foglio Calendario si ricarica tutto (colonne A:E) a ogni aggiornamento (serve di nuovo `clasp push` e Nuova versione)

## v5.0.0 (2026-10-13)

- **IPanchinari v1**, il quarto bot (`fantabasket-ipanchinari/`, servizio `ipanchinari`): panchine dai messaggi dei GM con i soprannomi (abbinamento tollerante, bottoni per i dubbi, alias ricordati) pubblicate sul canale Panchinari con le sole righe del GM; quintetti (import, admin anche a giornata in corso, `/quintetto` per i GM), promemoria alle 8 con le partite e Confermo/Modifico, riepilogo agli admin e chiusura alla scadenza con i quintetti congelati. Un titolare in panchina è solo segnalato: per il quintetto fa fede Yahoo. Prima del deploy va creato `secrets/bot_token_ipanchinari.txt`; in `globals.json` `canale_panchinari_id`
- Nei log dei bot niente chiamate all'API di Telegram (contenevano il token): bot principale, bot aste v64, loucabot v9
- `MIGRATION.md` riordinato per argomento, senza le cose superate

## v5.0.1 (2026-10-13)

- IPanchinari v2: `/build_panchina`, la panchina coi bottoni (solo giocatori non nel quintetto)

## v5.0.2 (2026-10-13)

- IPanchinari v3: 😎 CAI mode nel builder (titolo e soprannomi dei panchinari)

## v5.0.3 (2026-10-13)

- IPanchinari v4: quintetto e panchina coi bottoni anche per gli admin sulle altre squadre (`/quintetto_admin SQUADRA` e `/panchina_admin SQUADRA` senza righe)

## v5.0.4 (2026-10-13)

- IPanchinari v5: nome di battesimo scritto male riconosciuto ("Herbet"); dubbi risolti con un tocco (candidati già bottoni nell'anteprima); intestazione sul canale senza emoji

## v5.0.5 (2026-10-13)

- Nuovo `shared/dev_comune.py`: `/dev_log`, `/dev_pg` e `/reboot` uguali per loucabot e IPanchinari, con il buffer dei log in memoria
- loucabot v10 (`/dev_giornata`) e IPanchinari v6 (`/dev_promemoria`): comandi dev e guide dev aggiornate
- Guide GM del bot principale e del bot aste: in apertura i quattro bot della lega e cosa fa ciascuno. Guide dev, README e MIGRATION: tolti i "due bot" dove ormai sono quattro
- Prova delle guide al contrario: ogni comando registrato da un bot deve comparire in una delle sue tre guide (tutti e quattro i bot)

## v5.0.6 (2026-10-13)

- IPanchinari v7: la panchina rimandata modifica il messaggio sul canale invece di mandarne uno nuovo

## v5.0.7 (2026-10-13)

- loucabot v11 e IPanchinari v8: error handler comune in `shared/dev_comune.py`, niente più "Message is not modified" sul canale log; negli errori chi e quale bottone o comando. Prova nuova `tests/ipa/ipa_errori.py`

## v5.0.8 (2026-10-13)

- loucabot e IPanchinari: gli errori di rete tornano sul canale log (solo lì, non al dev), come nel bot principale, per accorgersi se un bot non raggiunge Telegram

## v5.0.9 (2026-10-13)

- IPanchinari v9: panchina sempre di 5, `/soprannomi` (vedere e cancellare), soprannomi che seguono il giocatore nelle trade, avvisi ai GM e al canale log quando si cede o si taglia un giocatore schierato, "il quintetto non è obbligatorio, è un favore agli admin" ovunque

## v5.0.10 (2026-10-13)

- Bot aste v65: ⏰ Tempo scaduto nell'annuncio sul canale quando anni (penale FA, minimi RFA), pareggio o ruolo sono decisi d'ufficio
- Ruoli dopo trade, firma o diritti: l'estrazione per dichiarazione non arrivata dice "⏰ Tempo scaduto" sul canale e al GM

## v5.0.11 (2026-10-13)

- Bot aste v65 ricontrollato: ⏰ Tempo scaduto anche nel messaggio dell'asta sul canale aste (in attesa di pareggio e a contratto firmato); il messaggio dell'asta firmata dice chi ha firmato davvero e a quanto (col pareggio prima diceva il vincitore); RFA senza offerte rifirmato: "rifirma", non "pareggia"

## v5.0.12 (2026-10-13)

- IPanchinari v10: sul canale Panchinari chi ha inserito la panchina (GM o quale admin) e l'ora dell'ultima modifica

## v5.0.13 (2026-10-13)

- gas-router e yahoo-router: le richieste a `/health` dell'healthcheck di Docker non finiscono più nei log (filtro su `uvicorn.access`); prova `tests/docs/router_health.py`
- IPanchinari v11: nome intero del giocatore nei bottoni di `/soprannomi`

## v5.0.14 (2026-10-13)

- IPanchinari v12: `/quintetti [N]` per gli admin, tutti i quintetti (o le formazioni della giornata N) una riga per squadra

## v5.0.15 (2026-10-13)

- IPanchinari v13: le righe ripetute in una panchina non usano e non creano soprannomi

## v5.0.16 (2026-10-13)

- IPanchinari v14: una panchina con righe duplicate viene rifiutata ("Righe duplicate"), anche due soprannomi uguali nella CAI mode

## v5.0.17 (2026-10-13)

- IPanchinari v15: `/ripubblica_panchine` per mandare sul canale vero le panchine già inserite; modifiche solo sui messaggi del canale di oggi

## v5.0.18 (2026-10-13)

- IPanchinari v16: stato infortunati ESPN nei builder, nella scelta del quintetto, nell'anteprima e nel promemoria; `/soprannomi SQUADRA` anche per i GM (solo guardare); 🔁 solo in fondo alla panchina aggiornata
- loucabot v12: stato attuale degli infortunati ogni 4 ore (`nba_status`), senza toccare la foto del calcolo

## v5.0.19 (2026-10-13)

- loucabot v12 rivisto: snapshot degli infortunati (non più "foto") ogni 4 ore anche di notte e 30 minuti prima della prima partita; tenuti tutti per una settimana, poi solo quello che conta per il calcolo; tolta la tabella `nba_status` della 5.0.18. IPanchinari mostra l'ultimo snapshot

## v5.0.20 (2026-10-13)

- loucabot: snapshot solo dai ruoli dell'offseason ai playoff; `/set_valid_status GIOCATORE N` per decidere lo status che vale per il calcolo

## v5.1.0 (2026-10-13)

- **Calcolo definitivo delle giornate** (loucabot v13): alle 7:45 coi tabellini definitivi, dai quintetti congelati e dalle panchine di IPanchinari; tab «Calcolo GN» sul foglio di controllo (formule che rifanno i conti del bot); proposta al gruppo admin con ✅ Convalida e 🔄 Ricalcola; alla convalida `lega_risultati` e foglio Calendario; `/ricalcola N`; controllo dei tabellini alle 10:00
- Regole decise con Luca: uno 0 con 0 minuti non fa media, uno 0 con dei minuti sì; FADD anche se la squadra del titolare non gioca; dopo la FADD la panchina scala e resta di 4; sul Calendario i soli punti dei supplementari
- IPanchinari v17: ruoli dei panchinari congelati alla scadenza; `/panchina_admin SQUADRA GN` per correggere una giornata chiusa
- `gas/calcolo.gs` (azione `calcolo`), gas-router `/gas/calcolo`; `CALCOLO_SPREADSHEET_ID` in `gas/globals.gs`. Prove: `tests/louca/louca_risultati.py` (il foglio ricalcolato con LibreOffice dà gli stessi numeri del bot), `tests/gas/` con node
- Comprende tutta la 5.0.x

## v5.1.1 (2026-10-13)

- loucabot v14: `/dev_prova_calcolo` per provare calcolo e foglio prima del 20/10

## v5.1.2 (2026-10-13)

- `gas/calcolo.gs`: formule del tab «Calcolo GN» scritte con `setFormulas`, controllo degli #ERROR! e riscrittura col ";" per i fogli in italiano (loucabot v15 segnala le formule rimaste in errore)

## v5.1.3 (2026-10-13)

- loucabot v16: il tab «Calcolo GN» non blocca più righe e colonne

## v5.2.0 (2026-10-13)

- **10-day contract** (`/firma_10day NOME`, menu → ⏱ 10-day): il GM sceglie un free agent e il ruolo da coprire, la richiesta arriva nel gruppo admin con le regole e i giocatori della squadra in quel ruolo con lo status ESPN; ✅ Approva / ❌ Rifiuta. Gli admin lo firmano anche direttamente per qualsiasi squadra (`/firma_10day_admin NOME`) e dal pannello (⏱ 10-day) vedono quelli in corso e li possono chiudere prima
- Regole controllate dal bot: solo in regular season prima della chiusura della FA, una volta a stagione per squadra, al massimo due squadre per giocatore, free agent senza asta in corso, ruolo tra le posizioni eleggibili. Dura 10 giorni; se scade a giornata in corso, fino alla fine della giornata (il giorno dopo l'ultima notte alle 12). Alla scadenza torna free agent, con annuncio sul canale e avviso al GM
- Non pesa sul cap, non occupa uno slot (`shared/cap.py`, anche nel bot delle aste) e non conta per i minimi dei ruoli; non si taglia, non si scambia, niente DPE né decadimento
- Roster e asset Typst: in verde petrolio, "10d" al posto dell'importo e la data di fine nella legenda. Foglio Roster: in fondo, "(10-day)", importo 0. IPanchinari e calcolo lo vedono come gli altri giocatori della squadra
- Prova `dieci_giorni`; la prova delle guide accetta i comandi con le cifre
- loucabot v17: medie arrotondate all'ottavo (solo ,00 ,13 ,25 ,38 ,50 ,63 ,75 ,88)

## v5.2.1 (2026-10-14)

- 10-day: decade all'ufficialità (convalida) dell'ultima giornata in cui era in squadra, non più a un'ora fissa; il testo dice "fino al 26/10" o "fino alla convalida della giornata N"
- 10-day dai menu: /menu → ⏱ 10-day → ✍️ e il nome (GM), /admin_menu → ⏱ 10-day → ✍️ Firma un 10-day (admin, per qualsiasi squadra); ⏹ Chiudi ora per chiuderlo prima
- Roster e asset Typst: le 15 righe sono dei giocatori che occupano uno slot; sotto, dopo una riga più spessa, le DPE che liberano lo slot e il 10-day
- Foglio Roster: il 10-day non sta più nelle 15 righe ma sotto le DIS., riga "10-DAY ruolo nome scadenza" in verde petrolio. Le righe sotto gli impatti si puliscono a ogni sync, testo e colore (prima una DIS. finita oltre le righe degli impatti restava scritta, e il rosso restava sulle righe). Serve `clasp push` e Nuova versione

## v5.2.2 (2026-10-14)

- IPanchinari v18: l'admin conferma il quintetto di una squadra prima della scadenza; `/controlli [N]` per segnare le formazioni controllate su Yahoo dopo la scadenza (chi e quando), anche da sole quando l'admin le corregge

## v5.3.0 (2026-10-14)

- loucabot v18: **punteggi live** sul canale principale (dalla prima partita ogni 10 minuti fino alle 8, poi alle 10:05 il controllo della notte con le differenze sul canale log), provvisori, col calcolo vero sui tabellini live; `/live`

## v5.3.1 (2026-10-14)

- loucabot v19: il live dice chi è avanti finché si gioca, l'esito solo quando hanno finito tutti
- loucabot v19: la squadra NBA di chi non ha ancora giocato viene dai roster ESPN di adesso (aggiornati alle 8:30), non dall'ultimo tabellino: corregge media, FADD e ⏳ del live per chi ha cambiato squadra
- MIGRATION: fonte dati di riserva al posto di ESPN (candidati e requisiti)

## v5.3.2 (2026-10-14)

- loucabot v20: esito del live "al momento" solo con al massimo 4 dei 10 ancora da giocare; anteprima con gli avvisi per squadra; niente supplementari finti senza panchine

## v5.3.3 (2026-10-14)

- loucabot v21: avvisi lunghi dell'anteprima del live in un file .md sul canale log
- Tutti i bot (`shared/dev_comune.py`): un BadRequest di Telegram (messaggio troppo lungo, HTML sbagliato) non si segnala più come "errore di rete" ma come errore vero, al canale log e al dev (in python-telegram-bot BadRequest è una sottoclasse di NetworkError)

## v5.3.4 (2026-10-14)

- loucabot v22: il live non stima l'esito se una squadra ha il quintetto vuoto

## v5.3.5 (2026-10-14)

- loucabot v23: FADD e avvisi degli snapshot giusti a giornata in corso (niente FADD per chi deve ancora giocare, niente "manca lo snapshot" per oggi e i giorni futuri)

## v5.3.6 (2026-10-14)

- loucabot v24: `/dev_prova_live` per provare il live sulle notti di preseason (solo al dev, niente nel database)

## v5.3.7 (2026-10-14)

- loucabot v25: tabellini mancanti ritentati solo per la stagione in corso; il log dice quale partita non si scarica e perché
- MIGRATION: idee per il futuro (assistente `/chiedi`, bot delle statistiche con `/carriera`, dashboard in LAN)

## v5.4.0 (2026-10-16)

- Foglio Roster: **tutti gli impatti dei tagli** (prima al massimo 2: limite del vecchio foglio, non del regolamento), una riga dopo l'altra sotto TAGLIATI:, poi DIS. e 10-DAY; se l'area (`OFFSET_IMPATTI` + `RIGHE_EXTRA_SOTTO`) non basta, l'ultima riga dice quante ne mancano. Serve `clasp push` + Nuova versione
- loucabot v26: `/player`, risultati in `/giornata`, nomi degli abbinati a ESPN nel log e avviso per chi a roster non ha l'id ESPN
- IPanchinari v19: `/soprannomi tutti`

## v5.4.1 (2026-10-16)

- **Basketball-Reference ↔ anagrafica** (job delle 10:00): un nome nuovo di bref che, senza accenti e punteggiatura, è quello di uno e un solo giocatore in anagrafica mai visto su bref (es. un rookie scritto «Topic», su bref «Topić») si abbina da solo: `giocatori.nome_bref` diventa quello di bref e le sue statistiche (fantamedia del roster, aste, spalmature) si collegano. Prima veniva proposto come giocatore nuovo, e «Crea tutti» faceva un doppione
- Proposta dei nuovi al dev: chi ha un nome simile in anagrafica si decide uno per uno (🔗 è lui, abbina · 🆕 è un altro, crea); ✅ crea solo quelli senza simili
- Sul canale log, col riepilogo di bref: chi è stato abbinato e i giocatori **a roster mai visti su bref** (rookie non ancora entrati, o nome diverso da sistemare)

## v5.4.2 (2026-10-16)

- Roster (immagine): la colonna **FM diventa FP** (fantapunti). A inizio stagione, finché si mostrano quelli della stagione prima, chi non li ha (i rookie) mostra quelli della stagione in corso con l'asterisco, e in legenda «* = FP 26-27»
- Messaggi di Basketball-Reference sempre sotto il limite di Telegram (al massimo 40 nomi nuovi, 20 abbinati, 30 cambi di squadra, poi «… e altri N»)

## v5.5.0 (2026-10-16)

- loucabot v27: **`/classifica`** e **`/classifica_full`** (immagini)

## v5.5.1 (2026-10-16)

- loucabot v28: `/classifica_conference`; in `/classifica_full` record subiti sul massimo/minimo dell'avversario e quintetto migliore possibile. Serve la chiave `conference` in `config/divisions.json`

## v5.6.0 (2026-10-16)

- **Penalità** (bot principale): l'admin le dà dal pannello (⚠️ Penalità o `/penalita`) con la motivazione scritta, anteprima e conferma; pubblicate sul canale principale, mandate ai GM, riga sul log. Si sommano nella stagione (1ª, 2ª…) e si azzerano con la nuova, lo storico resta. Revoca dal pannello (canale corretto, GM e log avvisati). I GM le vedono con `/penalita` o dal /menu. Usa la tabella `penalita` di `schema.sql` (c'era, mai usata), con quattro colonne nuove
- Foglio **Scelte**: tolta la scritta «Altre pick»; sotto il GM una riga vuota e poi «Penalità: N» in rosso, solo se la squadra ne ha. Serve `clasp push` + Nuova versione

## v5.6.1 (2026-10-17)

- loucabot v29: titolare anche in panchina → in panchina conta 0 (posto tenuto, niente FADD)

## v5.6.2 (2026-10-18)

- loucabot v30: titolare anche in panchina esce dalla panchina (gli altri scalano); `/calendario` anche per un'altra squadra; `/calendario_full`

## v5.7.0 (2026-10-18)

- loucabot v31: alla scadenza le formazioni congelate (quintetti e panchine) sul tab «Calcolo GN» del foglio di controllo, aggiornate se un admin le corregge, fino al calcolo

## v5.8.0 (2026-10-18)

- **Numeri del regolamento in `config/settings.json`**, letti da `shared/regole.py` per tutti i bot; una chiave che manca vale il valore di oggi, quindi senza toccare il file non cambia niente. Nuove chiavi: `pesi_fantapunti`, `bonus_casa`, `bonus_casa_playoff`, `scarto_minimo`, `giocatori_panchina`, `giorni_riacquisto_ruolo`, `max_cambi_ruolo_ordinari`, `giorni_erminio`, `giorni_saedro`, `max_tagli_gratuiti`, `giorni_10day`, `riduzione_dpe_percento`
- Corretto: `roster_min_guardie`/`_ali`/`_centri` e `ore_comunicazione_ruolo` c'erano già in settings.json ma il codice usava 4/4/2 e 48 scritti a mano (cambiarli non faceva niente). Ora contano
- La fantamedia di basketball-reference (`bref_stats.fantamedia`) usa i pesi di settings.json: da colonna generata coi pesi nello schema diventa una colonna scritta da un trigger, aggiornato all'avvio (conversione automatica, valori già presenti invariati)
- loucabot v32 (`/dev_ricalcola_fp` dopo un cambio dei pesi), IPanchinari v20, bot aste v67
- Un valore storto in settings.json (testo, infinito, chiave sconosciuta tra i pesi) non fa mai cadere un bot: vale il default, con un avviso nel log una volta sola; con il file illeggibile si usa l'ultima lettura buona. Conversione di `bref_stats` in un'unica transazione, pesi come NUMERIC (provata sulla copia vera del database: 582 righe, fantamedia identiche anche ricalcolate)
- Prova nuova `regole_config`: ogni chiave cambiata nel file cambia davvero il comportamento
- **`/settings` rifatto** (anche nel pannello admin, «⚙️ Impostazioni»): argomenti coi bottoni, nome in italiano, valore, unità e limiti di ogni voce (le chiavi che mancano nel file si vedono al default), pesi dei fantapunti uno per uno, tabelle in sola lettura; si cambia toccando la voce e scrivendo il valore, oppure con `/settings chiave valore`, sempre con anteprima e conferma. Ogni modifica va sul canale principale e sul canale log (con l'admin). Prima cambiava al volo senza conferma, solo sul log, e non toccava liste e dizionari

## v5.9.0 (2026-10-18)

- **`/report_ruoli`** (admin; anche nel pannello, «🎽 Ruoli squadre» → «📄 Report ruoli (.md)»): un file Markdown coi ruoli di tutte le squadre in quel momento. Riepilogo della lega (ruoli per posizione, guardie/ali/centri sui minimi, senza ruolo, in sospeso, cambi usati, stato dei minimi) e una tabella per squadra con ruolo, eleggibili e note di ogni giocatore (10-day, Saedro, dichiarazione in sospeso, bozza, Erminio, ruolo fuori dalle eleggibili). Solo lettura
- Gli ultimi numeri del regolamento scritti a mano: avvisi dei minimi dei ruoli (dichiarazione e inizio regular season), cambi ruolo usati nel roster («1/2») e sul foglio Roster («CAMBI RUOLO USATI», «TAGLI GRATUITI USATI») ora seguono settings.json. Sul foglio serve la nuova versione dello script (senza, resta /2 e /3 come prima)

## v5.9.1 (2026-10-18)

- Changelog del bot principale di nuovo in ordine: le voci 5.7.0–5.9.0 erano finite sopra la 5.6.2, e il bot (avvio, `/dev_version`, didascalie dei backup) e il deploy leggevano «v5.6.2» come versione installata. Il codice installato era già quello giusto
- Prova nuova in `guide_e_menu`: le versioni di ogni changelog devono essere in ordine crescente

## v5.10.0 (2026-10-18)

- **`/report_dati`** (admin; anche nel pannello, «🩺 Controllo dati»): la salute dei dati in un file Markdown, coi controlli che prima erano sparsi e qualcuno nuovo. Senza id ESPN, ruoli (senza posizioni, senza ruolo in stagione, ruolo fuori dalle eleggibili, minimi impossibili), squadre (cap, floor, slot), contratti da guardare (importo non positivo, 10-day scaduti ancora attivi), anagrafica (data di nascita, mai visti su bref), coerenza del registro. Solo lettura
- IPanchinari v21: **`/report_formazioni [N]`**, quintetti e panchine di tutte le squadre per una giornata in un file Markdown, coi problemi in evidenza

## v5.10.1 (2026-10-18)

- `/report_dati`: tra i mai visti su basketball-reference, i **rookie al primo anno** (draft della stagione) e gli **esordienti NBA** (0 anni di esperienza su ESPN) stanno a parte, con ℹ️, e non contano tra le cose da guardare; per gli altri la nota dice se sono rookie di un draft passato (loucabot v33: anni di esperienza dai roster ESPN)

## v5.10.2 (2026-10-18)

- Le operazioni lente non bloccano più il bot: i report (`/report_dati`, `/report_ruoli`, e `/report_formazioni` su IPanchinari, v22) e le immagini Typst del roster e degli asset girano in un thread. Prima, mentre lavoravano, il bot si fermava per qualche secondo e le chiamate a Telegram in corso potevano scadere («Errore di rete: Timed out»)

## v5.11.0 (2026-10-18)

- loucabot v34 e IPanchinari v23: il panchinario ceduto o tagliato prima della scadenza esce dalla panchina e gli altri scalano, con la segnalazione al gruppo admin alla chiusura (penalità). Nuovo `shared/rosa.py`: la squadra di un giocatore in un certo momento, dal registro dei movimenti

## v5.12.0 (2026-10-19)

- **Dal menu normale un admin non ha superpoteri** (Luca, 19/10). Un admin che è anche GM, dai flussi dei GM, ha le stesse regole degli altri: solo la sua squadra, stesse fasi e scadenze. Corretti i punti dove non era così:
  - dichiarazione ruoli: dal `/menu` e da `/dichiarazione_ruoli` l'admin poteva modificare dopo la deadline (e altre squadre). Ora la modalità admin c'è solo dal pannello (🎽 Ruoli squadre, anche per la propria squadra) e con `/dichiarazione_ruoli SQUADRA`, con bottoni suoi (`rla:`)
  - ruoli da dichiarare dopo trade e firme: i bottoni mandati al GM valgono solo per la sua squadra; quelli del pannello ⏳ Ruoli in sospeso (`rpa:`) solo per gli admin
  - import di una trade: un GM admin non importa più dal suo flusso trade che non lo coinvolgono (si fa dal pannello admin)
  - bozze trade: la bozza di un GM la tocca solo quel GM
- Prova nuova `admin_poteri`

## v5.12.1 (2026-10-19)

- Ruoli da dichiarare dopo trade e firme: ogni dichiarazione ha una riga sul canale log con chi l'ha fatta e da dove (GM, o admin dal pannello ⏳ Ruoli in sospeso); sul canale principale «(da admin)» c'è sempre quando è un admin dal pannello, anche sulla propria squadra

## v5.12.2 (2026-10-19)

- `deploy.sh`: i servizi in `riavvia` si riavviano sempre (`--force-recreate`). Prima `docker compose up --build -d` lasciava acceso il container se la sua immagine non era cambiata: niente riavvio (e niente messaggio di avvio sul canale log) per loucabot e IPanchinari quando cambiavano solo altri bot, e soprattutto niente codice nuovo quando cambiava solo `shared/`, che è montato e non sta nell'immagine
- MIGRATION: accountability degli admin nella lista delle cose da fare

## v6.0.0 (2026-10-19)

**Registro delle azioni** (accountability, specifica approvata da Luca il 19/10). Ogni azione che cambia qualcosa, in tutti e quattro i bot, lascia una riga nel database condiviso (`registro_azioni`, `shared/azioni.py`): chi, in che veste (**gm**, **admin**, **dev**, **sistema**), cosa, su quali squadre e quale giocatore, com'era prima e com'è dopo.

- **Veste dal flusso**, mai da «è admin?»: dal menu normale un admin è gm (stessa regola della v5.12.0)
- **Canale log**: le azioni da admin e da dev vanno anche sul canale log del bot che le fa, in un formato unico (`🛠 admin Nome (@username) · azione · Squadra`, sotto `oggetto: prima → dopo · nota`; 🧰 per il dev). Quelle dei GM e dei job restano nel registro, per non fare rumore (tranne le righe di log che c'erano già: ruoli dichiarati, RFA, 10-day scaduti). Dove prima c'era una riga di log diversa per la stessa azione admin (firma registrata, impostazioni, penalità, 10-day, broadcast, modifiche dev ai giocatori) ora c'è quella nel formato unico, non due
- **`/registro`** (anche pannello admin → 📜 Registro, gli ultimi 7 giorni): un file Markdown; filtri in qualsiasi ordine (giorni, squadra, giocatore, veste, bot, `@username`, azione). Gli admin vedono tutto; un GM solo le righe della sua squadra, comprese le azioni degli admin su di essa (una trade conta per tutte le squadre coinvolte). Nel menu comandi dei GM
- **Nel bot principale**: trade (bozza importata, inviata al voto o agli admin col contenuto, voti dei GM, approvata ed eseguita, rifiutata, annullata, bozza eliminata), tagli, firme registrate, DPE (chiesta, approvata, rifiutata, per conto), decadimenti (chiesto, approvato, rifiutato, per conto), free agent ritirato, diritti rookie (attivati, per conto, scaduti), 10-day (chiesto, approvato, rifiutato, per conto, chiuso prima, scaduto), rinnovi rookie e RFA (anche per conto), cap penalizzato, penalità (assegnata, revocata), ruoli (dichiarazione di inizio stagione, una riga per giocatore; dichiarazione dopo trade e firme; assegnati in automatico ed estratti; cambi ruolo, Saedro chiesta, approvata, rifiutata e finita), posizioni eleggibili (import, correzione, data Erminio), deadline dei ruoli, cambio di fase, trade deadline, `/settings`, date di nascita, dati e palette della squadra, comandi dev (giocatore creato o modificato, abbinamenti bref, broadcast, sync dei fogli, backup, riavvio, passaggi di stagione rifatti)
- **Il registro non fa mai fallire un'azione**: si scrive dopo, e se il database o Telegram non rispondono l'errore va solo nel log del processo (senza database la riga sul canale log arriva lo stesso)
- La tabella si crea all'avvio (`migrate_db`, e al primo uso dagli altri bot); si tiene per sempre. Le azioni prima della v6.0.0 non ci sono
- Le colonne «chi» e «veste» in `transazioni` e `cambi_ruolo` previste nella lista delle cose da fare non servono più: il registro delle azioni ha chi, veste e giocatore per ogni movimento
- `/dev_player`: le modifiche ai campi anagrafici ora lasciano traccia anche loro (prima solo quelle ai contratti e ai rookie, e sul canale log del bot aste)
- Guide (GM, admin, dev) e MIGRATION aggiornate; prove: `registro_azioni`, controlli del registro nelle prove di trade e taglio admin

## v6.0.1 (2026-10-19)

- `/sync_sheets` diceva «❌ Sync fallito» anche quando il foglio si aggiornava: il bot aspettava il router al massimo 30 secondi, e il roster di 24 squadre su GAS ne prende di più. Ora il bot aspetta fino a 3 minuti e il router fino a 170 secondi anche per Roster, Scelte e BrefRaw (come già per Calendario e calcolo di loucabot). Lo stesso timeout faceva ripartire dopo 30 secondi i sync automatici che in realtà stavano andando: il foglio veniva riscritto due volte
- `/sync_sheets` gira in background: mentre aspetta GAS il bot risponde agli altri

## v6.1.0 (2026-10-19)

- **Menu a bottoni con una via d'uscita** (Luca, 19/10): ogni schermata ha ← verso quella di prima, 🏠 Menu o ✖️ Chiudi (`handlers/nav.py`, `nav:x` toglie il messaggio). /menu e /admin_menu con ✖️ Chiudi; 📝 Bozze e 📂 Le mie trade con ← Trade (prima da Le mie trade non si tornava indietro); builder delle trade (GM e admin) con ✖️ Annulla in ogni passo e ← Trade all'inizio; tagli, rookie, DPE, decadimento, cambi ruolo, rinnovi e RFA con 🏠 Menu (lato admin ← Squadre e ← Menu admin); /settings con ← Menu admin; esiti di taglio e DPE admin con ← Menu admin; /dev_player con Chiudi. Dal /menu le schermate si aprono al posto del menu invece che in un messaggio nuovo sotto. Il pannello admin riparte da qualsiasi bottone anche a metà di un'operazione (`allow_reentry`)
- **`/palette` rifatta**: il menu mostra i colori veri (quelli scelti o «automatico», ricavato dal colore dell'intestazione; prima mostrava dei default che non erano quelli usati), nomi chiari, hex anche senza # o in tre cifre, ♻️ Automatico per tornare al colore di partenza, ← Indietro mentre scrivi, anteprima delle assets per i colori di pick e diritti (prima sempre il roster, dove quei colori non si vedono), 👁 Anteprima con roster e assets, ✖️ Chiudi senza salvare. Un altro comando non chiude più la palette
- **Testo sempre leggibile su roster e assets**: intestazione, riga dei titoli e anni delle pick avevano il testo sempre bianco (illeggibile su un colore chiaro), i nomi normali sempre neri (illeggibili su righe scure), il testo dei diritti nero: ora chiaro o scuro a seconda dello sfondo, anche sui colori automatici (`roster.colori_effettivi`, `roster.input_colori`). La DPE in rosso su una riga scura prende il riquadro chiaro come i rookie
- **`/my_team`**: nome squadra e nome GM, ✖️ Chiudi e ← Indietro. Tolti «Colore» e «Colore 2», che finivano in teams.json ma non li leggeva nessuno (i colori sono in /palette). I bottoni hanno il prefisso `myt:` (prima `mt:`, lo stesso di /my_trades) e valgono sempre sulla squadra di chi preme
- **`/team_diff` nel menu comandi dei gruppi**, insieme a /roster e /assets
- **DPE su un 1x1** (Luca, 19/10): prima della deadline chiude il contratto come un decadimento (niente riga DPE, slot libero), detto nell'anteprima del GM, nella richiesta agli admin e nel pannello. 1x2 e 1x3 restano una DPE normale (0M quest'anno, poi tornano); dopo la deadline anche l'1x1 resta DPE (cambio ruolo in più)
- Prova `menu_palette`; guide GM, admin e dev aggiornate

## v6.1.1 (2026-10-19)

- Le DPE su un 1x1 già approvate prima della deadline (prima della v6.1.0, es. Ben Simmons) diventano decadimenti all'avvio, una volta sola: contratto chiuso, movimento «decadimento», riga DPE tolta, riga nel registro (sistema), fogli aggiornati. Così il giocatore non resta nel roster a 0M con la DPE. Le DPE su 1x2/1x3 e quelle dopo la deadline restano come sono

## v6.1.2 (2026-10-19)

- **Annullata la DPE su un 1x1 = decadimento** della v6.1.0 e la migrazione della v6.1.1 (nessuna delle due è mai stata installata): la DPE su un 1x1 resta una DPE normale, quest'anno 0M sul cap e niente slot, come prima. Un decadimento chiuderebbe il contratto, mentre a fine stagione l'x0 si può dichiarare RFA (gli x0 non si rinnovano); e la DPE conta nei minimi dei ruoli. Le DPE già fatte (es. Ben Simmons) restano come sono
- Il resto della v6.1.0 (menu con ← e ✖️ Chiudi, /palette, /my_team, /team_diff nei gruppi) resta

## v6.1.3 (2026-10-19)

- **Bref a stagione non ancora iniziata**: il job delle 10 diceva «❌ Bref scraper fallito: Import beautifulsoup4 failed». In realtà la pagina della nuova stagione su basketball-reference non ha ancora la tabella: pandas non la trovava con lxml e ripiegava su bs4, che non è installato, e l'errore vero spariva. Ora la lettura usa solo lxml e, se la tabella (o la pagina) non c'è ancora, sul canale log arriva «⏳ Bref 2027: tabella non ancora disponibile, riprovo domani», senza toccare il foglio BrefRaw. Gli altri errori restano ❌ col messaggio vero

## v6.1.4 (2026-10-20)

- **IPanchinari v26**: `/edit` per modificare la panchina già mandata (ordine, cambi, soprannomi) coi bottoni. Nessun cambio al bot principale

## v6.1.5 (2026-10-20)

- **Bot aste v69**: `/firma_per_conto` per scegliere gli anni di una firma al posto del GM vincitore. Nessun cambio al bot principale

## v6.1.6 (2026-10-20)

- **Approva su una trade già approvata**: con un doppio tocco, o due admin quasi insieme, il secondo Approva riscriveva il messaggio nel gruppo admin con tutta la bozza e «ℹ️ Non approvabile: stato ✅ approvata», cancellando il «✅ approvata ed eseguita» del primo e facendo pensare a un errore. Ora il messaggio dice «✅ Trade TRADE-… già approvata ed eseguita da X (data e ora). Non serve fare altro», senza bozza e senza bottoni. Lo stesso per Rifiuta, e per due Approva arrivati insieme (il secondo non dice più «Trade non eseguita, resta da approvare»). La trade veniva comunque eseguita una volta sola

## v6.1.7 (2026-10-20)

- **IPanchinari v27**: `/quintetto_admin SQUADRA GN` senza righe apre l'editor coi bottoni. Nessun cambio al bot principale
- IPanchinari v27: fino alle 6 del giorno dopo l'ultima notte della giornata, `/quintetto`, `/stato` e i report restano sulla giornata in corso
- IPanchinari v27: da admin, a giornata in corso, `/edit SQUADRA` e `/panchina_admin SQUADRA` correggono la panchina della giornata in corso
- loucabot v36: nel messaggio live una riga vuota tra una partita e l'altra

## v6.2.0 (2026-10-23)

- **Ruoli dopo una trade in un messaggio unico** (Luca, 23/10): sul canale principale un messaggio per trade con i ruoli di tutti i giocatori arrivati, che si aggiorna a ogni dichiarazione (del GM o di un admin), assegnazione automatica (una sola posizione eleggibile, regola dei 60 giorni) ed estrazione allo scadere delle 48 ore; prima un annuncio per giocatore. Le firme e l'attivazione dei diritti restano come prima. Tabella `ruoli_messaggi`, colonna `ruoli_pendenti.nota`, stato «assegnata» per i ruoli automatici
- **Orari dei job in configurazione** (Luca, 23/10): `"orari"` in config/settings.json ("HH:MM", ora di Roma), default ed elenco in `shared/regole.ORARI`. **Bref alle 12** invece che alle 10 (basketball-reference aggiorna la tabella in tarda mattinata). I job giornalieri leggono l'orario all'avvio: dopo un cambio serve un riavvio, non un rilascio
- loucabot v37: risultati definitivi sul canale alla convalida e live cancellato; nel live «devono giocare · devono rigiocare (in ballo)»; `/risultati`; righe vuote nei report; foglio di calcolo leggibile col tema scuro
- IPanchinari v28: media fantapunti nei builder; bot aste v70: orario del controllo del cap da configurazione
- Prove: `ruoli_trade` nuova, controlli nuovi in `louca_risultati` e `ipa_panchine`

## v6.2.1 (2026-10-23)

- **Live, «finora»** (Luca, 23/10): la riga di ogni squadra ora dice «devono giocare N · devono rigiocare N (finora X)», con X i fantapunti già fatti nella giornata da chi deve rigiocare (quelli in ballo), non più le medie
- **Date nei comandi in un formato solo** (Luca, 20/10): `/deadline_ruoli`, `/trade_deadline`, `/data_erminio`, `/set_nascita`, `/team_diff`, `/roster` (data), `/sposta_asta` (bot aste), `/dev_prova_calcolo` e `/dev_prova_live` (loucabot) accettano GG/MM/AAAA, GG/MM/AA, AAAA-MM-GG, con - / o . (`shared/date_comandi.py`); anno a 2 cifre sempre giorno/mese/anno; per le date di nascita un anno a 2 cifre «futuro» è del Novecento (05/03/99 = 1999). `/sposta_asta` anche «GG/MM/AA HH:MM» oltre al vecchio AAAA-MM-GGTHH:MM
- Prova `date_comandi`

## v6.2.2 (2026-10-23)

- loucabot v38: `/notte` (gli schierati di una squadra in una notte NBA); a una nuova convalida dopo un ricalcolo il messaggio dei definitivi si modifica e solo se cambia un esito esce un avviso in più

## v6.3.0 (2026-10-23)

- loucabot v39: `/partita`, la sfida come immagine (tabellone, quintetti e panchine notte per notte, quello che conta davvero, FADD, medie, supplementari)

## v6.3.1 (2026-10-23)

- loucabot v39: in `/partita` la media della stagione di ogni giocatore, supplementari sotto il punteggio, chi vince in grassetto
- loucabot: `/partita` su una giornata convalidata mostra il risultato ufficiale; per le giornate vecchie la squadra NBA è quella di allora

## v6.3.2 (2026-10-23)

- loucabot: `/partita` senza argomenti mostra la giornata appena finita fino alle 16 del primo giorno della nuova (`orari.partita_nuova`)

## v6.3.3 (2026-10-23)

- loucabot: in `/partita` i totali in fondo, sotto la colonna «Conta»

## v6.3.4 (2026-10-23)

- loucabot: in `/partita` le squadre NBA a media sotto il tabellone

## v6.3.5 (2026-10-23)

- loucabot v40: **titolare anche in panchina**, in panchina quella posizione vale 0 e gli altri non scalano (prima scalavano); `/partita` col ruolo dei panchinari. IPanchinari v29: testi degli avvisi allineati

## v6.3.6 (2026-10-23)

- **Documentazione al passo** con tutto quello di oggi: guide admin e dev di loucabot (live, convalida e definitivi, `/notte`, `/partita`, titolare anche in panchina, orari, foglio col tema scuro), guida admin e dev del bot principale (ruoli dopo le trade in un messaggio, orari in configurazione, bref alle 12, date nei comandi), guida dev di IPanchinari (giornata in corso fino alle 6, medie nei builder), README di loucabot e IPanchinari (`/partita`, `/notte`, `/risultati`, `/edit`), `tests/README.md` con tutte le prove, `docs/regolamento_e_codice.md` (formazioni, punteggio, FADD, titolare anche in panchina, bonus e supplementari, convalida)

## v6.3.7 (2026-10-23)

- loucabot v41: `/player` con posizioni eleggibili, ruolo e stato del contratto

## v6.4.0 (2026-10-23)

- loucabot v42: foto dei giocatori da ESPN (scaricate piano di notte, cartella `config/foto`), `/player` con la foto. Nel docker-compose una cartella nuova per loucabot (`./config/foto:/foto`, la crea il deploy)
- loucabot: la foto di `/player` più grande e su sfondo viola col nome

## v6.4.1 (2026-10-23)

- **Backup senza le foto dei giocatori**: `config/foto` (decine di MB, loucabot le riscarica da ESPN da solo) non entra più nel backup, che resta lontano dal limite di 50 MB di Telegram (`scheduler._SALTA`); `docs/RECOVERY.md` lo dice. Prova `backup_foto`

## v6.4.2 (2026-10-23)

- **Roster e asset più curati** (Luca, 23/10: stessi colori e stessi dati, `roster.typ` e `assets.typ`): niente più strisce bianche tra i blocchi; intestazione con stemma tondo e salary cap (contratti e tagli sotto), negli asset anche l'età media; ruolo in un'etichetta, barretta col colore del contratto davanti al nome (il riquadro chiaro quando il colore non si legge resta come prima); posti liberi in righe basse con «posto libero» e il conteggio «N/15» in intestazione; chi è fuori dai 15 sotto la riga spessa con l'etichetta «FUORI DAI 15»; nel roster età media, tagli e cambi ruolo in tre riquadri; pick in una scheda per anno (piene le proprie, col bordo e «da …» le altrui, STEPIEN rosso), diritti rookie uno per etichetta
- loucabot v43: `/partita` con la foto di ogni giocatore accanto al nome (dalla cartella delle foto; senza foto le iniziali); «Conta» diventa **«Punti effettivi»**, «a media» diventa **«prendono la media»** (anche in `/calendario`, nelle note di `/partita`, negli avvisi agli admin)
- IPanchinari v30: nei builder «nessuna partita (prende la media)»; nel report delle formazioni «prendono la media»
- Da fare (MIGRATION): foglio di calcolo aggiornato alle 10 dei giorni in mezzo alla giornata; notifiche dell'injury report su IPanchinari (da valutare)

## v6.4.3 (2026-10-23)

- **Ricerca delle squadre per una parola sola** (Luca, 23/10; `shared/squadre.py`, vale in tutti i bot: `/roster`, `/assets`, `/team_diff`, `/team`, `/partita`, `/notte`, `/calendario`, comandi admin di IPanchinari): «Paris» trova il GM Cristian Paris, «redskins» Montecelio Redskins, anche l'inizio di una parola («redsk»), una parola quasi uguale («redskin») e parole mescolate di squadra e GM («paris redskins»). Una parola identica vince su un inizio («Rossi» non è Rossini); se va bene per più squadre non ne sceglie una a caso. In `/partita` anche per dividere due squadre scritte attaccate
- IPanchinari v31: **avvisi dell'injury report** ai GM, in privato, per ogni cambio di stato ESPN di un giocatore della rosa; `/toggle_injures` per spegnerli e riaccenderli. loucabot v44: la prima sera di ogni giornata l'injury report ogni mezz'ora dalle 19 alla prima partita (`orari.injury_fitti`). Prova `ipa_injury`

## v6.4.4 (2026-10-23)

- **Roster e asset nitidi** (Luca, 23/10: «sempre un filo sgranate»): Typst si chiamava senza `--ppi`, cioè a 144 dpi, e il roster usciva largo 600 pixel (il telefono lo ingrandiva). Ora roster a 288 dpi (1200 pixel) e asset a 240 (1400 pixel; anche gli asset più lunghi restano sotto i 2560 pixel oltre cui Telegram rimpicciolisce). Vale anche per l'anteprima di `/palette` e per l'invio a tutte le squadre

## v6.4.5 (2026-10-23)

- loucabot v45: **foglio di controllo aggiornato a metà giornata** (Luca, 23/10): alle 10 (`orari.foglio_parziale`) dei giorni in mezzo il tab «Calcolo GN» si riscrive col calcolo fino alla notte appena finita, con le formule e PROVVISORIO nel titolo; dopo la prima notte anche le correzioni degli admin lo riscrivono col calcolo. L'ultimo giorno resta il calcolo delle 7:45

## v6.4.6 (2026-10-23)

- **Nomi di squadre e GM da admin** (Luca, 23/10): `/edit_team [SQUADRA]` o «✏️ Nomi squadre e GM» nel pannello admin aprono il pannello di `/my_team` per qualsiasi squadra (nome squadra, nome GM); registro e canale log con veste admin. Vale subito in tutti i bot (rileggono `teams.json` a ogni uso: la guida admin diceva «dal riavvio»). Prova in `menu_palette`
- loucabot v46: `/player` con una nota in corsivo sotto il contratto firmato nel 2026-27: il bot è nato nel 2026, quindi i contratti firmati prima risultano firmati quell'anno (fino al 2028)
- Roadmap (MIGRATION): riassegnare una franchigia a un GM nuovo dal bot

## v6.5.0 (2026-10-23)

- **`/carriera GIOCATORE`** (Luca, 23/10; nel bot principale per ora, poi nel bot delle statistiche): immagine Typst in toni blu con due timeline in parallelo dal 25/07/2026, quando è nato il bot. A sinistra il fantabasket (in rosa all'avvio o il draft coi soli diritti, firme all'asta e manuali, rookie, 10-day, trade, tagli, decadimenti, rinnovi, DPE; le trade annullate spariscono con il loro annullamento), a destra la NBA reale (la squadra al 25/07, poi i cambi dai roster ESPN e da Basketball-Reference, senza doppioni). Al centro le date, accanto una barra col colore della squadra di ogni periodo; in testa foto, posizioni, età, squadre e contratto di adesso, in fondo un riassunto. Loghi del fantabasket veri, NBA segnaposto finché non si caricano in `config/loghi/nba/<SIGLA>.png`. Anche nei gruppi. Prova `carriera`
- loucabot v47: i cambi di squadra NBA visti nei roster ESPN delle 8:30 si salvano (`nba_movimenti`, con il giorno), anche l'uscita da tutti i roster

## v6.5.1 (2026-10-23)

- `/carriera`: un rookie del draft 2026 già sotto contratto all'avvio del bot parte dal **Draft** (anno, giro, numero e contratto rookie), non da «All'avvio»; quelli dei draft precedenti restano «All'avvio» (il loro draft è prima del bot). Prova in `carriera`

## v6.5.2 (2026-10-23)

- `/carriera` **più stretta** (Luca, 23/10: stessa idea delle due timeline affiancate, ma da leggere sul telefono senza zoom): pagina di 400pt invece di 560, contratto sotto il nome invece che in una terza colonna, schede compatte (logo piccolo accanto al tipo, nome e dettaglio a tutta larghezza), colonna delle date più stretta; risoluzione 288 dpi (1600 pixel)

## v6.5.3 (2026-10-23)

- `/carriera`: nelle schede delle trade (giocatore e diritti) il **numero della trade** (es. TRADE-2026-014), per ritrovarla; più eventi nello stesso giorno (due trade di fila) restano una scheda ciascuno, in ordine, ma la **data solo sulla prima**. Prova in `carriera`

## v6.5.4 (2026-10-23)

- **Foglio Roster coi nomi di Basketball-Reference** (Luca, 23/10): righe dei giocatori, DIS., 10-DAY, tagli e rookie scale col nome di bref, quello delle righe di BrefRaw a cui si agganciano le formule del foglio (prima il nome dei bot: con accenti e suffissi scritti diversamente, es. «Jokić», «Jr.», le formule non trovavano niente); chi non ha il nome bref resta col nome dei bot (`gas_client.nomi_foglio`). Nel controllo dei dati (`/report_dati`) l'elenco, come informazione, di chi ha i due nomi diversi. Prove in `sync_fogli` e `report_dati`
- Commento del job bref allineato all'orario delle 12

## v6.5.5 (2026-10-23)

- loucabot v48: `/player` con la **scadenza giusta dei diritti** di una 2nd non firmata: 10 giorni prima della trade deadline della stagione dopo quella del draft (la data, se la deadline è fissata; se no la regola), come il bot principale. Prima leggeva una vecchia colonna della tabella dei rookie (es. «scadono il 20/06/2027», sbagliato; Luca, 23/10). Prova in `louca_risultati`

## v6.5.6 (2026-10-24)

- loucabot v49: in `/partita` le foto dei giocatori meno ingrandite (si vede tutta la testa) e alzate di un filo; tondo e nome allineati allo stesso modo con la foto e con le iniziali (prima, con le iniziali, il nome stava più in alto; Luca, 24/10)

## v6.5.7 (2026-10-24)

- loucabot v50: sull'avviso del controllo delle 10 il bottone **🔄 Ricalcola sparisce** quando lo si preme e sotto resta «Ricalcolo avviato da … alle …» (Luca, 24/10: restava lì appeso); nell'avviso «1 tabellino» al singolare e i fantapunti con la virgola (16,00 → 18,00 invece di 16.0 → 18.0). Prova in `louca_risultati`

## v6.5.8 (2026-10-24)

- Bot aste v72: `/lista_fa` passa d'anno quando almeno il 70% dei giocatori firmati ha giocato nella stagione in corso: da lì la stagione prima non si mostra più e chi non ha ancora giocato quest'anno sparisce (prima, ognuno coi dati più recenti); per gli altri l'asta si apre lo stesso con un avviso sotto l'importo, con la data dei dati di Basketball-Reference (Luca, 24/10). Prova `lista_fa_stagione`

## v6.5.9 (2026-10-24)

- La regola della 6.5.8 corretta (Luca, 24/10: contare sui free agent con uno storico non regge negli anni): lo switch di `/lista_fa` alla stagione in corso si basa sui **giocatori firmati** (70%), prima dello switch nessuno è nascosto e ognuno ha i dati più recenti

## v6.6.0 (2026-10-24)

- Bot aste v73: `/lista_fa` sempre al massimo con i dati dell'anno prima (dopo lo switch solo quelli di quest'anno); `/nuova_fa` per chiunque, con l'avviso dell'ultima stagione giocata in NBA (Luca, 24/10)
- `/carriera`: la foto nel tondo con le stesse proporzioni di `/partita` (meno ingrandita, un filo più in alto)

## v6.6.1 (2026-10-24)

- Bot aste v74: in `/lista_fa` le partite giocate su quelle della squadra NBA, es. «3/4 G» (Luca, 24/10)

## v6.6.2 (2026-10-24)

- Bot aste v75: in `/lista_fa` le posizioni eleggibili accanto al nome (Luca, 24/10)
- To-do: fonte dati di riserva gratuita (NBA.com, injury report ufficiale, Basketball-Reference) con quelle a pagamento come opzione C

## v6.6.3 (2026-10-24)

- Bot aste v76: in `/lista_fa` fantamedia e partite sempre dalla stessa riga di Basketball-Reference (niente più «(2025)» per chi ha già giocato quest'anno); «FM» diventa «FP» (Luca, 24/10)

## v6.6.4 (2026-10-24)

- **Report automatico delle posizioni eleggibili mancanti** (Luca, 24/10): ogni mattina alle 9:15 (`orari.report_posizioni`) al gruppo admin l'elenco dei giocatori senza posizioni, prima i firmati e poi i free agent che giocano in NBA (in un roster NBA oggi o con partite quest'anno o l'anno scorso; Luca, 24/10: «di tutti, non solo dei firmati»), come file se è lungo, solo se è cambiato dall'ultima volta (il lunedì comunque, finché manca qualcuno); `/posizioni_mancanti` (admin) quando si vuole. Prova in `report_dati`


## v6.6.5 (2026-10-24)

- Report delle posizioni mancanti: i free agent sono **gli stessi della lista FA** (Luca, 24/10: «anno scorso no, appunto gli stessi di lista FA»): quest'anno e l'anno prima, dopo lo switch (70% dei firmati che ha giocato) solo quest'anno; non conta più l'essere in un roster NBA. Il calcolo dello switch è ora in `shared/lista_fa.py`, lo stesso per bot aste e bot principale
- Bot aste v77: asta FA aperta per un giocatore senza posizioni eleggibili → messaggio al gruppo admin col comando per aggiungerle

## v6.6.6 (2026-10-24)

- Il report automatico delle 9:15 arriva **solo in privato al dev**, non più al gruppo admin (Luca, 24/10); `/posizioni_mancanti` resta per tutti gli admin

## v6.6.7 (2026-10-24)

- Loucabot v51: il calcolo delle 7:45 riscarica tutti i tabellini della giornata prima di calcolare (Luca, 24/10)

## v6.6.8 (2026-10-25)

- Loucabot v52: `/giornata` e `/risultati` senza numero mostrano la giornata appena finita fino alle 16 del primo giorno della nuova, come `/partita` (Luca, 25/10)
- MIGRATION: guest mode (già provata: risponde solo con foto già su Telegram) e aggiornamenti di python-telegram-bot per le funzioni nuove (rich messages) tra le cose da fare

## v6.7.0 (2026-10-25)

- Loucabot v53: **live come immagine** sul canale (tabellone Typst) e `/live_results` col testo completo (Luca, 25/10: per la giornata 3)

## v6.7.1 (2026-10-26)

- Loucabot v54: `/live` non ripubblica più una giornata già convalidata (Luca, 26/10)
- Loucabot v54: `/player` con data di nascita e partite saltate (di fila in una riga sola) (Luca, 25/10)
- IPanchinari v32: `/quintetti` con una riga vuota tra le squadre; 📈 per chi prende la media, anche nel live (Luca, 26/10)
- Loucabot v54: `/player` con la media della stagione prima (Basketball-Reference) (Luca, 26/10)
- Loucabot v54: il live non si cancella più per un timeout di Telegram (Luca, 26/10)

## v6.7.2 (2026-10-26)

- Loucabot v55: ricalcolando una giornata già convalidata, la proposta e la conferma dicono cosa cambia rispetto ai risultati convalidati (Luca, 26/10)

## v6.7.3 (2026-10-26)

- Loucabot v56: congelamento delle giornate (si ricontrollano le ultime 3 finite, regola votata dai GM), `/congela`, `/scongela`, `/congelamento`, `/correggi_tabellino` (Luca, 26/10)

## v6.7.4 (2026-10-27)

- Loucabot v57: live più robusto quando ESPN risponde vuoto (tentativi, 10 minuti, avviso a ogni giro saltato, una partita non blocca le altre) (Luca, 27/10)

## v6.7.5 (2026-10-30)

- Loucabot v58: controllo finale delle 20 con verifica su Yahoo (✅/❌), congelamento notte per notte, dettaglio delle statistiche nei cambi, `/congela_notte`, `/scongela_notte`, `/congelamento_notti`, `/controllo_notte` (Luca, 30/10)

## v6.7.6 (2026-10-30)

- Loucabot v59: bottoni a risposta unica nel gruppo admin, anche Ricalcola sulla proposta (Luca, 30/10)

## v6.7.7 (2026-10-30)

- Loucabot v60: primo controllo dell'ultima notte alle 11:05, anche a giornata convalidata (Luca, 30/10)

## v6.7.8 (2026-10-30)

- **Menu dei comandi per gli amministratori dei gruppi Telegram**, in tutti e quattro i bot: stesso menu dei gruppi (Luca, 30/10: da admin del gruppo della lega non vedeva più /partita, /classifica e gli altri)
- **Gruppo admin**: nel menu solo i comandi che lì funzionano (22 del bot principale funzionano solo in privato: prima venivano suggeriti e poi ignorati in silenzio); scritti lo stesso nel gruppo admin, il bot risponde che vanno usati in privato, col bottone per aprire la chat. Bot aste v78 col menu admin nel gruppo admin, IPanchinari v33, loucabot v61

## v6.8.0 (2026-10-30)

- **Alias delle squadre e dei GM** (Luca, 26/10): soprannomi del GM, abbreviazioni, vecchi nomi della squadra, in `teams.json` (`"alias": [...]`). Valgono in tutti i bot ovunque si scrive una squadra (`/roster`, `/partita`, `/calendario`, `/apri_asta`, `/edit_team`…: `shared/squadre.campi_ricerca`). Li gestisce un admin da `/edit_team` (o «✏️ Nomi squadre e GM») col bottone «🏷️ Alias»: separati da virgola, «-» li toglie, massimo 8 da 2–30 caratteri; un alias uguale al nome, al GM o all'alias di un'altra squadra viene rifiutato. Nel registro e sul canale log
- Loucabot v62: `/giornata` e `/risultati` di una giornata in corso coi punteggi (live o calcolati in attesa della convalida), in fondo ai risultati definitivi le statistiche della giornata, classifica col migliore in verde e il peggiore in rosso per colonna

## v6.9.0 (2026-10-30)

- **Top 20 della notte** (loucabot v63; Luca, 30/10): alle 9 nel gruppo della lega i 20 migliori fantapunti della notte tra gli schierati (quintetto e panchina), e sotto le prestazioni notevoli dei firmati non schierati. Va aggiunto `gruppo_lega_id` in `globals.json` (l'id del gruppo della lega, con loucabot dentro): senza, non pubblica
- **Storico del calcolo** (loucabot): ogni versione calcolata di una giornata resta salvata; `/storico_calcolo N` (admin) mostra cosa cambia da un ricalcolo all'altro e quale è stata convalidata
- `/dev_foto` (loucabot, dev): foto ESPN dei giocatori a roster, quante ci sono e chi manca
- **Foglio Roster risincronizzato dopo un abbinamento a Basketball-Reference** di un giocatore sotto contratto (il foglio usa il nome di bref per le statistiche: prima restava quello vecchio fino al sync successivo)
- `/roster`, `/assets`, `/carriera`: se Typst va in errore il PNG temporaneo (vuoto) si cancella invece di restare in /tmp
- Emoji a colori anche nelle immagini di `/partita`, della classifica e di `/player` (loucabot), come nel live: un'emoji nel nome di una squadra o di un GM non diventa un quadratino
- **Fonti dei dati** nelle guide dei GM di tutti i bot («Da dove vengono i dati»: ESPN, Basketball-Reference, Yahoo), nei README e in fondo a `/player`
- Documentazione: sezioni «Da fare» dei README di loucabot e IPanchinari aggiornate (elencavano cose fatte da tempo), guida admin di loucabot senza il controllo delle 10 (tolto nella v60) e con la regola dei playoff decisa oggi

## v6.9.1 (2026-10-30)

- Loucabot v64: foto ESPN di tutti i giocatori attivi in NBA, non solo di quelli a roster (Luca, 30/10), sempre piano piano di notte, prima quelli a roster

## v6.9.2 (2026-10-30)

- Loucabot v65: foto ESPN di tutti i giocatori del database (dopo quelli a roster e gli attivi in NBA), sempre di notte; chi non gioca si rinnova più di rado (Luca, 30/10)

## v6.9.3 (2026-10-30)

- Loucabot v66: al controllo delle 20 le notti precedenti della stessa giornata (già congelate), se ESPN le dà diverse, arrivano agli admin coi bottoni ✅ aggiorna come Yahoo / ❌ lascia com'è (Luca, 30/10)

## v6.9.4 (2026-10-30)

- Loucabot v66 (rivista): la stessa differenza di una notte precedente già segnalata agli admin non si ripete ogni sera; se ESPN la cambia ancora, la segnalazione vecchia è superata. Guida admin: cosa succede a una notte scongelata a mano

## v6.10.0 (2026-10-30)

- **Controllo del tanking, parte 1** (loucabot v67): alle 11 del mattino dopo la prima notte di ogni giornata, solo al gruppo admin, gli indizi di formazioni fatte per perdere (escluso nettamente migliore: +8 di media o +30%, con le posizioni eleggibili di Yahoo; titolare indisponibile con un sano in rosa; posto vuoto; panchina non mandata). `/tanking [N]` a richiesta (Luca, 30/10)

## v6.10.1 (2026-10-31)

- Loucabot v68: per la FADD conta l'injury report prima della partita della squadra del titolare, non prima della prima partita della notte (Luca, 31/10: casi Kawhi Leonard e VJ Edgecombe)

## v6.10.2 (2026-10-31)

- Loucabot v69: il controllo del tanking guarda l'injury report alla scadenza, senza gli status decisi dagli admin (un Out dell'ultimo minuto non è un indizio), e segnala quando l'escluso ha un altro ruolo (servirebbe un cambio ruolo)

## v6.10.3 (2026-10-31)

- Loucabot v70: controllo del tanking con l'injury report delle 21 italiane (tradizione della lega), solo titolari Out che poi non hanno giocato, e un secondo giro a fine giornata per chi giocava dopo la prima notte (Luca, 31/10)

## v6.10.4 (2026-10-31)

- Loucabot v71: nella proposta del calcolo agli admin, in fondo, i titolari rimasti a 0 senza FADD da controllare a mano (Luca, 31/10)
- README: schema dell'architettura rifatto (quattro bot, fonti esterne, Telegram, database e ponti verso i fogli e Yahoo)

## v6.10.5 (2026-10-31)

- Loucabot v72: nella classifica per conference la media punti di ogni conference in fondo alla colonna Media (Luca, 31/10)
- Roadmap: storico delle stagioni passate per statistiche di sempre (Luca, 31/10)

## v6.11.0 (2026-10-31)

- Loucabot v73: `/calcola [N]` per calcolare una giornata prima delle 7:45 (solo a partite NBA tutte finite) e `/ricontrolla [GG/MM]` per ricontrollare a mano una notte ancora aperta, fino alle 20 (Luca, 31/10)

## v6.11.1 (2026-10-31)

- **Nomi dei giocatori in qualsiasi ordine** in tutti i bot (Luca, 31/10: «Clowney Noah» non trovava Noah Clowney): `shared/parole_nome.py`, usato da `/player`, `/correggi_tabellino`, `/set_valid_status` (loucabot v74), dalle ricerche del bot principale (trade da testo, `/carriera`, posizioni, 10-day, registro, decadimento, pannello admin) e dal bot aste (lista FA e offerte, v80); anche le proposte per somiglianza confrontano le parole in ordine alfabetico. IPanchinari abbinava già parola per parola

## v6.12.0 (2026-10-31)

- **`/trova_trade NUMERO` o GIOCATORE** (Luca, 23/10; mockup approvato il 31/10): immagine di una trade ufficiale (approvata, o approvata e poi annullata), per numero (`014`, `TRADE-2026-014`) o per giocatore (anche col nome invertito; più trade → bottoni). Una colonna per squadra (4 squadre in 2×2) con riceve e cede, da chi arriva e a chi va ogni asset (giocatori con ruolo e contratto di allora, pick con anno, giro, di chi era e protezioni, diritti con giro, numero e anno del draft); **cap e roster al momento della trade**, prima e dopo; in fondo il **percorso** vero: proposta o scritta da un admin, accettazioni e rifiuti con l'ora, mandata agli admin senza aspettare tutti, approvata, annullata. Anche nei gruppi
- Dockerfile del bot principale: font delle emoji (`fonts-noto-color-emoji`), per le icone di `/trova_trade` (il primo avvio dopo il deploy ricostruisce l'immagine)

## v6.12.1 (2026-10-31)

- `/trova_trade`: colori in verde invece che in blu (Luca, 31/10)

## v6.12.3 (2026-10-31)

- `/trova_trade` (Luca, 31/10): nelle **trade a due** solo «riceve» per ogni squadra, senza «cede» né «da chi». Emoji come nel live: il font Noto Color Emoji nel container del bot principale (Dockerfile, dalla v6.12.0); la prova disegna l'immagine solo coi font del container (Liberation Sans e Noto Color Emoji)

## v6.12.4 (2026-10-31)

- Immagini Typst del bot principale (`/trova_trade`, `/roster`, `/carriera`, `/assets`): il Typst del container non vedeva **nessun** font installato (il binario statico li cerca tramite fontconfig, che nell'immagine slim non c'è), quindi usava il suo font di riserva in serif e le emoji uscivano a quadratini anche col font presente (Luca, 31/10). Il Dockerfile ora imposta `TYPST_FONT_PATHS=/usr/share/fonts`: Liberation Sans ed emoji come in loucabot

## v6.12.5 (2026-10-31)

- Comandi admin e dev **solo in privato e nel gruppo admin** (Luca, 31/10): prima un admin che scriveva un comando admin nel gruppo della lega o in un altro gruppo lo vedeva eseguito lì, davanti a tutti. Ora negli altri gruppi e nei canali passano solo i comandi pubblici (menu dei gruppi e dei GM, più /start, /help, /annulla); gli altri si ignorano in silenzio, con una riga nel log (`shared/solo_gruppo_admin.py`, prova `tests/docs/solo_gruppo_admin.py`)
- Yahoo: la MIGRATION e la guida dev dicono che la richiesta di accesso alla Fantasy API è stata respinta; «Togliere `yahoo-router`» tra le cose da fare (non urgente)

## v6.13.0 (2026-10-31)

- `/roster` (Luca, 31/10, mockup approvato): faccia del giocatore prima del nome (foto ESPN di loucabot, le iniziali se manca), logo della squadra NBA dopo il nome e prima delle eleggibili, colonna **ETÀ**, importo e anni in una bolla del colore della squadra a cavallo delle due colonne. Con una data, squadra NBA ed età (anche l'età media) a quel giorno, con la stessa storia di `/carriera`. Pagina un po' più larga; un nome che non ci sta si rimpicciolisce (e, se non basta, toglie le eleggibili), mai a capo. `/assets` resta com'è
- `/carriera`: i loghi veri delle squadre NBA al posto dei tondi con la sigla
- `shared/squadre_nba.py`: nomi, colori, sigle e loghi delle 30 squadre NBA, in comune tra bot principale e loucabot

## v6.14.0 (2026-10-31)

- **Solo per la lega** (Luca, 31/10): in privato il bot risponde solo ai GM, agli admin e al dev; agli altri «🔒 Questo bot è riservato ai GM della lega. Se pensi che sia un errore, scrivi al dev.» (anche ai bottoni e, nel bot principale, al guest mode). Dai gruppi e canali che non sono in globals.json esce da solo e lo scrive al dev (`shared/solo_lega.py`, prova `tests/docs/solo_lega.py`)

## v6.15.0 (2026-10-31)

- loucabot v78: Live (Luca, 31/10): si aggiorna **ogni 5 minuti fino alle 2** (ora italiana), poi ogni 10 fino al mattino, per non stressare ESPN quando non c'è nessuno sveglio. Il dev la cambia dal bot con **`/dev_live_frequenza MINUTI MINUTI_TARDI HH:MM`** (senza argomenti la mostra; da 2 a 30 minuti), senza riavvio, con una riga sul canale log (tabella `louca_impostazioni`)

## v6.16.0 (2026-11-01)

- `/roster` (Luca, 01/11, mockup approvato): colonna **% G**, le partite giocate da quando il giocatore è nella sua squadra NBA su quelle finite della squadra (ambra sotto l'80%, rosso sotto il 50%; con una data, a quella data); pagina un filo più larga, così i nomi lunghi restano a grandezza piena
- loucabot v79: «dati aggiornati alle…» in `/partita`; stato dei live aperti in `/dev_live_frequenza`
- MIGRATION: «Togliere `yahoo-router`» tra le cose da fare dopo, non più tra le idee lontane

## v6.17.0 (2026-11-02)

- loucabot v80:
  - Live (Luca, 02/11): a giornata in corso, dalle 18 italiane (mezzogiorno a New York, lo stesso cambio di `/notte`) la banda NBA mostra le partite della notte che arriva con i loro orari, con un aggiornamento dell'immagine apposta (senza riscaricare tabellini). Il titolo dice di quale notte si tratta: «NBA · NOTTE DEL GG/MM». Dopo l'ultima notte della giornata restano i suoi risultati
  - Controllo finale delle 20: una notte senza partite non scrive più niente sul log; fuori stagione (fasi senza snapshot) il controllo finale e il primo controllo delle 11:05 non girano (Luca, 01/11)

## v6.18.0 (2026-11-02)

- loucabot v81: `/partita` (Luca, 02/11, mockup approvato): sotto la panchina di ogni squadra, tra due righe viola, la **Tribuna** con gli altri giocatori a roster e il loro punteggio della giornata: media e singole partite tra parentesi se ne ha giocate più d'una, «vs XXX» se deve ancora giocare, DNP, «—» se la sua squadra NBA non gioca, NA se non ha una squadra NBA. Rosa alla scadenza: i ceduti dopo restano nella squadra vecchia fino a fine giornata. Va a capo tra un giocatore e l'altro

## v6.19.0 (2026-11-04)

- **`/pdf_roster [DATA]`** (Luca, 04/11, per tutti i GM, anche nei gruppi): i roster di tutte le squadre in un PDF, una pagina ciascuna come `/roster`; con una data, i roster di quel giorno
- **Diritti** (Luca, 04/11): la fantamedia accanto al nome («FP 12.3», «FP —» se non c'è, es. chi gioca in Europa) in `/assets`, nei bottoni e nei riepiloghi delle trade e nella firma dei diritti. Nel log del job di Basketball-Reference anche i giocatori coi soli diritti che sono in un roster NBA ma mai visti su bref (nome da abbinare o non ancora entrati); l'abbinamento già valeva per tutti
- **Tolto `yahoo-router`** (Luca, 31/10): servizio e secrets dal compose, cartella cancellata, README, guide e prova `router_health` aggiornati. Nuovo campo `ferma` nel `rilascio.json`: il deploy ferma e cancella il container dei servizi tolti dal compose. Sul server restano il volume `fantabasket-progettone_yahoo_data` e i file `secrets/yahoo_*`, da cancellare a mano

## v6.19.1 (2026-11-04)

- `/pdf_roster` (Luca, 04/11: «Request Entity Too Large»): il PDF in vettoriale, con le foto dei giocatori incorporate pagina per pagina, passava i 50 MB che Telegram accetta dai bot. Ora le pagine sono le immagini di `/roster` a 200 ppi messe una per pagina (qualche MB in tutto); se il file supera comunque 45 MB arriva diviso in più parti. Tolto `pypdf`

## v6.20.0 (2026-11-04)

- `/pdf_roster` di nuovo vettoriale (Luca, 04/11), con foto e loghi in miniatura (foto JPEG da 120 pixel, loghi NBA da 64, logo della squadra da 256: Pillow, cache in /tmp): in prova una pagina passa da circa 600 KB a meno di 50 KB e il testo resta selezionabile. Pagine unite con `pypdf`; oltre i 45 MB comunque divisi in più file. `pillow` e `pypdf` nelle dipendenze
- `/assets` (Luca, 04/11): la fantamedia dei giocatori (come in `/roster`, con l'asterisco a inizio stagione) e importo e anni nella stessa bolla di `/roster`; niente foto né squadre NBA
- loucabot v82: **`/live [N]` per tutti** manda l'immagine del live (la stessa del canale) a chi la chiede, stessa giornata di `/live_results`; l'aggiornamento a mano degli admin si chiama **`/update`**

## v6.21.0 (2026-11-04)

- **`/assets` a una data** (Luca, 04/11: «va assolutamente messo»): `/assets Alfa 01-12-26` mostra roster, contratti, pick e diritti di quel giorno, dal registro come `/roster` (senza il tag STEPIEN, che vale solo per oggi)
- `/assets`: colonna **ETÀ** (a quella data, se c'è)
- **`/pdf_assets [DATA]`**: gli asset di tutte le squadre in un PDF, una pagina ciascuna, come `/pdf_roster`

## v6.22.0 (2026-11-04)

- loucabot v83:
  - **`/top`** (Luca, 04/11): i migliori giocatori NBA per fantamedia della stagione (fantapunti ESPN, regular season e play-in), con partite, squadra NBA, squadra del fanta o «libero» e posizioni eleggibili; minimo il 40% delle partite della propria squadra (scritto in testa). `/top` i primi 20, `/top 50` i primi 50, `/top 50 80` dal 50° all'80°, `firmati` solo quelli sotto contratto; troppo lunga per un messaggio → file .md
  - **`/pdf_giornata [N]`**: la giornata in PDF, risultati in prima pagina e poi le 12 partite come `/partita`; **`/pdf_partite [SQUADRA] [STAGIONE]`**: tutte le partite di una squadra nella stagione finora (playoff compresi quando ci saranno). PDF vettoriali con foto e loghi in miniatura, oltre i 45 MB in più file. `pypdf` e `pillow` nelle dipendenze
  - `/partita`: un nome che comincia con una lettera accentata o con «—» (posto vuoto) non blocca più l'immagine (iniziali per grafema)
- Miniature dei PDF in `shared/miniature.py` (usate da `/pdf_roster`, `/pdf_assets` e dai PDF di loucabot); iniziale della squadra nel logo di riserva di `/roster` e `/assets` per grafema

## v6.23.0 (2026-11-04)

- loucabot v84: **`/giornata` come immagine** (Luca, 04/11): il tabellone della giornata, lo stesso del live; a giornata calcolata o convalidata coi risultati (etichetta CALCOLATA o CONVALIDATA, in grassetto chi ha vinto, supplementari), senza etichette dei titolari né legenda; non ancora iniziata, le partite in testo. **`/risultati`** resta il testo (non sono più sinonimi). La prima pagina di `/pdf_giornata` è questo tabellone

## v6.24.0 (2026-11-04)

- **Typst con la libreria Python** (Luca, 01/11 e 04/11): il bot principale non lancia più il programma `typst` per ogni immagine ma usa la libreria `typst` 0.15, la stessa di loucabot (`typst_compila.py`): una versione sola per i due bot, niente processo in più, errori come eccezioni. I comandi restano costruiti come prima (`--input`, `--ppi`), quindi template e immagini non cambiano. Tolti dal Dockerfile il programma e `TYPST_FONT_PATHS`; i font sono indicati alla libreria. Nelle prove, roster, asset (PNG e PDF, oggi e a una data), carriera e `/trova_trade` si disegnano davvero con la libreria

## v6.25.0 (2026-11-04)

- **`/riassegna <team_id> <user_id> <nome GM>`** (admin, Luca 23/10 e 04/11): la franchigia passa a un nuovo GM quando uno lascia. Chiede conferma coi bottoni, poi cambia `gm_ids` e `gm_nome` in teams.json (roster, contratti, pick, cap e storico restano alla squadra), scrive nel registro e sul canale log, avvisa il vecchio GM e il nuovo, sincronizza il foglio. Rifiuta un user_id che è già GM di un'altra squadra. Tutti e quattro i bot rileggono teams.json: il vecchio GM perde l'accesso subito, il nuovo lo ha subito
- **Tanking a consuntivo** (loucabot v85): vedi il suo CHANGELOG

## v6.26.0 (2026-11-04)

- **🙋 Richiedi accesso** (Luca, 04/11): chi non è GM e scrive al bot principale riceve «bot riservato ai GM» con un bottone per chiedere l'accesso. La richiesta arriva **al dev** in privato con nome, username e user_id, e coi bottoni **🔁 Assegna una squadra** (elenco delle squadre, poi il riepilogo da confermare come `/riassegna`, col nome Telegram come nome del GM) e **🙈 Ignora**. Una richiesta ogni 24 ore per persona; tabella nuova `richieste_accesso`. Gli altri bot rimandano al bot principale
- **👤 Riassegna squadra nel menu admin**: le richieste di accesso in attesa degli ultimi 30 giorni, ognuna col suo bottone; per chi non ha fatto richiesta resta `/riassegna`

## v7.0.0 (2026-11-05)

- **klra, il bot nuovo** (Luca, 04/11): la lega con altri sistemi di punteggio, creati dai GM (pesi delle statistiche, bonus come tripla doppia o 40 punti, bonus di squadra, bonus casa, scarto, supplementari o pareggio, FADD, chi non gioca, classifica a punti). Stesse formazioni e stessi tabellini; i risultati veri restano quelli di loucabot. **Separazione dal database della lega garantita da PostgreSQL**: database `klra` suo, utente `klra` con sola lettura su un elenco di tabelle. Dettagli in `fantabasket-klra/README.md` e nel suo CHANGELOG
- **Prima del deploy**: token di BotFather in `secrets/bot_token_klra.txt` e `openssl rand -hex 24 > secrets/pg_password_klra.txt` (senza, il deploy si ferma prima di toccare qualcosa e lo dice)
- `deploy.sh`: prima di avviare klra esegue `fantabasket-klra/setup_db.sql` (utente, database, permessi; rilanciabile)
- Backup: se c'è il database di klra, nello zip anche `db/klra.sql`; ripristino in `docs/RECOVERY.md`
- Comandi di klra: `/sistemi` (schede, editor a bottoni, copia di qualsiasi sistema; lo modifica solo chi l'ha creato), `/usa`, `/classifica`, `/giornata`, `/partita`, `/risultati`, `/confronta`, `/top`; sistema predefinito **Fantamedie** (chi gioca prende la sua media prima della giornata; chi non ha ancora giocato quest'anno quella dell'anno prima, se c'è, se no 0). **Tutto segnato NON UFFICIALE**: striscia rossa e filigrana su ogni immagine, didascalie e testi
- loucabot: `partita.typ` e `live.typ` accettano etichetta del sistema, bonus accanto ai punti, striscia e filigrana (campi facoltativi, per klra: loucabot non cambia)

## v7.1.0 (2026-11-06)

- **loucabot v86**: FADD giusta nei ricalcoli di giornate vecchie (il bug trovato con klra), `/status`, prossima partita in `/player`, tanking a consuntivo senza cambi ruolo (ognuno nel posto del suo ruolo)
- **`/team_diff`** (Luca, 05/11, caso Konchar): le trade annullate non contano più (né la trade né il suo annullamento) e vale l'ultimo movimento del periodo: Konchar esce «Decaduto», non «Trade»
- **Avviso Erminio** (Luca, 05/11): con `/data_erminio` il GM della squadra che ha il giocatore riceve le posizioni nuove, fino a quando può fare il cambio Erminio gratuito e come
- **`/trova_trade`**: la FP (fantamedia) di giocatori e diritti nella stagione della trade, in estate quella che stava per cominciare (Luca, 06/11)
- **IPanchinari v37**: il GM viene avvisato quando un admin gli cambia quintetto, formazione o panchina
- **Documentazione**: `README.md` riscritto (in italiano, aggiornato, progetto hobbistico); `MIGRATION.md` spostato nella root e aggiornato (klra, struttura, versioni); `scripts/deploy.sh` allineato a quello della root
- **klra v2**: come loucabot (`/calendario`, `/calendario_full`, `/classifica_full`, `/classifica_conference`, `/pdf_giornata`, `/pdf_partite` col sistema), `/klra_verifica` e `/confronta` sul ricalcolo di oggi, sistema predefinito **Fantapanchine** (solo i panchinari, classifica cumulativa), **classifica cumulativa** nell'editor, **conference alternative** (`/conference`, anche estratte a caso), `/player` col sistema; dettagli nel suo CHANGELOG

## v7.2.0 (2026-11-09)

- **loucabot v87**: `/player` mostra anche la media dei fantapunti (e i minuti) delle ultime 5 partite giocate; `/partita` col record W-L sotto i loghi (quello di adesso e, se dopo ne sono state convalidate altre, quello di prima della partita) (Luca, 09/11)
- **klra v3**: `/partita` col record W-L del sistema sotto i loghi

## v7.3.0 (2026-11-09)

- **`/pick [SQUADRA] [1|2] [ANNO]`** (Luca, 09/11): di chi è una pick (di default la tua, 1° giro, prossimo draft), protezioni, se è già stata usata, e la storia: avvio del bot e ogni trade col suo numero, le annullate segnate sulla loro riga. Anche nei gruppi
- **`/pick_lega`** (Luca, 09/11, mockup approvato, variante A): un'immagine con tutte le pick della lega, chi ce l'ha di ogni squadra per anno e giro (logo e sigla; in grigio se ce l'ha ancora lei), protette, usate e quante ne ha in mano ognuno. Anche nei gruppi. Sigle automatiche (tre lettere del nome, diverse tra loro) o il campo `sigla` di teams.json
- **`/player`, `/status`, `/calendario` anche qui, in privato** (Luca, 09/11): lo stesso codice di loucabot, spostato in `shared/`; nei gruppi restano di loucabot e qui non compaiono nel menu, così niente risposte doppie
- **loucabot v88**: il codice di quei tre comandi in `shared/` (per lui non cambia niente)
- Prove: `pick`, `lega_comandi` (gira dopo le prove di loucabot)

## v7.4.0 (2026-11-09)

- **loucabot v89: `/rendimento` e `/rendimento_carriera`** (Luca, 09/11, mockup approvati): la stagione partita per partita e la carriera stagione per stagione (Basketball-Reference dal 2002-03, anche i giocatori mai stati nella lega). Anche qui, in privato, come /player
- **`bref_scraper.py --migrate`** da solo (fuori dal bot) leggeva la password del database solo senza `DATABASE_URL`: ora sempre dal secret
- Prove: `louca_rendimento`; `louca_risultati` chiama `live.migra()` all'inizio (su un database di prova nuovo `lega_live` non c'era ancora)

## v7.4.1 (2026-11-09)

- **loucabot v90**: `/top_storica ANNO [N] o [DA A]`, i migliori per fantamedia di una stagione passata (Basketball-Reference, dal 2002-03; 2014 = 2014-15); `/rendimento_carriera` cerca prima il nome esatto nel bot, poi tra tutti i nomi di Basketball-Reference (prima «Deron Williams» dava i Williams della lega). Anche nel bot principale, in privato, la ricerca nuova

## v7.4.2 (2026-11-10)

- **loucabot v91**: nel tabellone live e finale la fascia «prendono la media in questa giornata», come in /partita (Luca, 10/11)

## v7.4.3 (2026-11-10)

- **loucabot v92: `/confronto A vs B` e `/confronto_carriera A vs B`** (Luca, 10/11): due giocatori a confronto nella stagione (stesso grafico di /rendimento, sovrapposti) e nella carriera (per stagione di carriera, anche storici). Anche qui, in privato
- **Dati storici dal 1979-80**: i testi di /top_storica e /rendimento_carriera (prima «dal 2002-03»); le righe di Basketball-Reference senza fantamedia non entrano

## v7.4.4 (2026-11-10)

- **loucabot v93**: un nome scritto male in /rendimento_carriera e /confronto_carriera vale per il giocatore nettamente più simile (prima «Micheal Jordan» chiedeva di scegliere tra Jordan Mickey e Michael Jordan)
- Prove: `ipa_panchine` falliva se girava tra le 7 e le 8 di Roma (il promemoria della giornata di prova non era ancora passato): ora sceglie un'ora di inizio col promemoria già passato

## v7.4.5 (2026-11-10)

- **Bot aste v83: python-telegram-bot 22.8**, come tutti gli altri bot (prima 21.6). Prima fase del passaggio alle funzioni nuove della Bot API (Luca, 10/11), in un rilascio da solo
- `disable_web_page_preview` (deprecato) sostituito da `link_preview_options` in tutti i bot (`shared/azioni.py`, loucabot v94, IPanchinari v38, bot aste)

## v7.4.6 (2026-11-10)

- **Squadra NBA sbagliata in `/roster` e `/carriera`** (Luca, 10/11: «ho tutti i giocatori con la squadra che li ha draftati»): le stagioni storiche di Basketball-Reference caricate in questi giorni hanno il timestamp del giorno del download, e `eventi_nba` le leggeva come cambi di squadra di oggi (l'ultima scaricata, la stagione da rookie, diventava la squadra di adesso). Ora per i cambi contano solo le stagioni dalla 2026-27, in ordine di stagione. Si sistemano da sole anche la % G del roster e la timeline NBA di `/carriera`
- Stesso errore, «l'ultima riga per timestamp» invece della stagione più recente, nel **bot aste v84** (fantamedia della lista FA e delle offerte) e nel **report delle spalmature** (ultima stagione su bref al posto della data, per le stagioni passate). I controlli dei nomi di bref (`senza_bref`, abbinamenti automatici, report dati) guardano solo le stagioni recenti: un omonimo di trent'anni fa non vale come «visto»
- **loucabot v95: `/rendimento_carriera`** con un tondo per ogni squadra del fantabasket della stagione (prima uno solo), coi nomi colorati sotto la barra
- Contiene anche la v7.4.5 (bot aste su python-telegram-bot 22.8), non installata

## v7.5.0 (2026-11-10)

- **`/giocatori [filtri]`** (Luca, 10/11), anche qui in privato come `/player` (nei gruppi risponde loucabot): la ricerca tra tutti i giocatori coi filtri che si combinano (ruoli eleggibili scritti da soli o `ruolo:`, `fa`/`firmati`/`diritti`, `nba:`, `squadra:`, `ruolo_squadra:`, `nome:` con le regex, `anno:`, `top:`, `min_g:`, `costo:`, `anni:`, `infortunati:`, `ordina:`). Per ognuno squadra NBA, fantamedia con partite e ultime 5, contratto o diritti o FA; se non entra in un messaggio, i primi 10 e il file `.md`. Codice in `shared/elenco_giocatori.py`
- Contiene la v7.4.6 e la v7.4.5

## v7.5.1 (2026-11-10)

- **`/giocatori` risponde con un'immagine** (Luca, 10/11), sul viola di Yahoo come `/partita`: 25 giocatori con la foto ESPN (se no le iniziali), posizioni, squadra NBA, fantamedia con partite e ultime 5, infortunio, e un'etichetta per la situazione (piena col colore della squadra per i firmati, con contratto e ruolo; bordata per i diritti; verde per i FA). Oltre i 25 un album (fino a 10 immagini); sotto sempre il file `.md` con tutti. Template `shared/elenco_giocatori.typ` (loucabot v97)

## v7.5.2 (2026-11-10)

- **`/giocatori`: più valori dello stesso filtro insieme** (Luca, 10/11): valgono in «o» — `fa firmati`, `stato:firmati,diritti`, `nba:LAL,BOS` (o `nba:LAL nba:BOS`), `nba:no,BOS`, `squadra:Alfa,Beta` — mentre filtri diversi restano in «e» (`fa firmati C`: i centri firmati o FA). Prima l'ultimo valore scritto sostituiva gli altri (loucabot v98)

## v7.5.3 (2026-11-11)

- **loucabot v99, `/partita`** (Luca, 11/11): accanto al nome lo **status** dell'ultimo report infortuni, abbreviato (OUT e SOSP in rosso; D, Q, DTD, PROB in arancio), finché la giornata è da giocare o in corso; nelle partite da giocare, sotto «vs XXX» / «@XXX», l'**orario** italiano. Vale anche per `/pdf_giornata`, `/pdf_partite` e klra, che usano lo stesso template

## v7.6.0 (2026-11-11)

- **Chi prende la media prende la fantamedia di Basketball-Reference** (Luca, 11/11; loucabot v100): squadra NBA senza partite nella giornata, partite rinviate o deciso da un admin. Vale l'ultima rilevazione di bref prima della prima partita della giornata; se bref non ha il giocatore, la media dei tabellini ESPN come prima. Anche nella colonna Media di `/partita` e del foglio di controllo. Le giornate iniziate prima dell'11/11 restano coi tabellini (i risultati convalidati non cambiano). In klra, con un sistema attivo, restano i tabellini coi pesi del sistema
- **Bref alla vigilia**: alle 20 (`orari.bref_vigilia`) della sera prima di una giornata con squadre a media il bot riscarica Basketball-Reference, con una riga nel canale log

## v7.6.1 (2026-11-11)

- **Media di bref, ricalcoli** (Luca, 11/11): il taglio della rilevazione è sempre la prima partita della giornata; se il calendario non l'ha ancora salvata, la prima partita NBA dei suoi giorni, se no le 12 di New York del primo giorno. Prima, in quel caso raro, valeva «adesso» e un ricalcolo giorni dopo avrebbe preso una rilevazione più recente (loucabot v101)

## v7.6.3 (2026-11-11)

- **`/rendimento` ridisegnato** (Luca, 11/11, variante A; loucabot v102, anche nel bot principale): sul viola di Yahoo come `/partita`, quattro riquadri in alto (fantamedia, ultime 5, migliore, peggiore), una barra per partita dall'asse 0 col colore della squadra del fantabasket (oro la migliore, bordo dorato play-in e playoff, tacca grigia chi non ha giocato), media delle ultime 5 e media della stagione tratteggiata, i mesi sull'asse al posto delle date sovrapposte, le squadre del fantabasket in una striscia. **Con meno di 5 partite giocate** `/rendimento` risponde che i dati sono troppo pochi. `/rendimento_carriera` resta com'era (template a parte, `shared/rendimento_carriera.typ`)

## v7.6.4 (2026-11-11)

- **`/rendimento_carriera`** (Luca, 11/11; loucabot v103), sempre blu: quattro riquadri in alto (fantamedia in carriera, stagioni e partite, stagione migliore, stagione in corso — se non gioca quest'anno lo dice, con l'ultima stagione), la fantamedia della carriera come linea tratteggiata, la stagione migliore in oro

## v7.7.0 (2026-11-13)

- **`/player` in immagine** (Luca, 13/11; loucabot v104, anche nel bot principale in privato): sul viola di Yahoo come `/partita`, con foto, status abbreviato, prossima partita, cinque riquadri (fantamedia in giallo, ultime 5, migliore, peggiore, stagione passata), il fantabasket (contratto, ruolo, posizioni, nota sui contratti di prima del 2026; FA e diritti), le 9 categorie a partita e le ultime partite. Didascalia: nome e giorno, per cercarla in chat. Template `shared/giocatore.typ`; se l'immagine non riesce, la scheda in testo. In klra (v5) sotto l'immagine arriva in testo la stagione col sistema
- Prove: `louca_risultati` non dipende più dal giorno vero per la giornata «in corso» (dal 13/11 falliva)

## v7.7.1 (2026-11-13)

- **`/player`** (Luca, 13/11; loucabot v105): sotto le 9 categorie le partite giocate per intero, col dettaglio di chi ha cambiato squadra («su 15 (BOS poi NYK)», «da quando è a NYK»), che nel riquadro della fantamedia non ci sta

## v7.7.2 (2026-11-13)

- **`/partita` di nuovo veloce** (Luca, 13/11; loucabot v106): la media da Basketball-Reference di chi non gioca (v7.6.0) faceva una sottoquery per giocatore su `bref_stats` confrontando i nomi in minuscolo, senza indice: 2,3 secondi su 2,5 del calcolo della giornata (anche nel live, `/giornata`, `/risultati`). Ora una sola lettura delle righe della stagione e poi l'abbinamento
- `deploy.sh`: lo script di commit fuori dal repo si lancia con `bash` anche senza il permesso di esecuzione (prima, senza, `deploy.sh` faceva commit e push da solo, subito)

## v7.8.0 (2026-11-14)

- **Watchlist** (Luca, 13–14/11): ogni GM segue dei giocatori, in privato, senza limite e senza che gli altri lo sappiano. `/watch`, `/unwatch`, `/watchlist` (grafica di `/giocatori`), `/watch_soglia`; «👁 Segui» sotto `/player` in privato. Se il giocatore non gioca in NBA da più di una stagione `/watch` lo dice. Avvisi subito: asta aperta, movimenti, injury report solo le cose serie (Out, Doubtful, sospeso, e l'uscita), grande prestazione (default media +15 o 50 fantapunti, ognuno la sua soglia). Alle 9:30 il report della notte in immagine. `handlers/watchlist.py`, `shared/watchlist.py`, `shared/watchlist.typ`
- **`/giocatori`** (loucabot v107, anche qui): `-` davanti nega un filtro, `|` (o «oppure») separa gruppi alternativi, filtro `watch` in privato

## v7.9.0 (2026-11-14)

- **Quasi NBA Cup** (Luca, 14/11; loucabot v108): la coppa d'inizio stagione. Qualificazione dal 30/10 al 27/11 (anche la giornata a cavallo) sul miglior punteggio di giornata, bonus casa compreso; passano le prime 4, a pari conta il secondo punteggio. Semifinali (Q1) e finale (Q2) nelle due giornate dopo, giocate come partite normali con le formazioni della giornata (in casa la meglio classificata, bonus casa, supplementari), convalidate insieme alla giornata. **`/quasi_cup`** (qui in privato, in loucabot ovunque): l'immagine con tabellone (finale al centro), qualificazione con i loghi, premio. Durante Q1 e Q2 un messaggio a parte sul canale principale che si aggiorna col live e resta alla convalida. `shared/quasi_cup.py`, `shared/quasi_cup.typ`
- **Cambio ruolo Cup** (premio): un cambio in più, uno a stagione, solo per la vincitrice, in `/cambio_ruolo` come «🏅 Cambio Cup»; non conta tra gli ordinari. L'altro premio, la vittoria di ogni spareggio per il seed, va messo nel bot quando si faranno i playoff (MIGRATION)

## v7.9.1 (2026-11-14)

- **Quasi NBA Cup** (Luca, 14/11; loucabot v109): date della qualificazione in `/settings` (nuova sezione «🏅 Quasi NBA Cup»: giorno e mese di inizio e fine, default 30/10 – 27/11, ogni anno nell'anno della stagione). In loucabot Q1 e Q2 nei comandi come le giornate: `/partita Q1`, `/giornata Q1`, `/risultati Q1`, `/live Q1`, `/pdf_giornata Q1` (Q2 la finale)

## v7.9.2 (2026-11-14)

- **`/giocatori rookie`** (Luca, 14/11; loucabot v110, anche qui in privato): i firmati col contratto rookie; `-rookie` gli altri (chi ha solo i diritti no: c'è `diritti`)
- **`/player`, il draft dei rookie**: per chi ha il contratto rookie o i diritti, sotto il contratto anno, giro e numero della pick, chi l'ha scelto e di chi era la pick se di un'altra squadra (quando la pick è nel bot), e per i firmati l'anno della scala («II anno su IV»); anche nella scheda in testo

## v7.9.3 (2026-11-14)

- **Live alla convalida** (Luca, 14/11; loucabot v111): il messaggio del live sul canale non si cancella più; diventa il tabellone della giornata convalidata (lo stesso di `/giornata`) con «✅ Giornata N · convalidata da … il …» nella didascalia. A ogni nuova convalida si rifà. Il messaggio dei risultati definitivi resta com'era

## v7.9.4 (2026-11-14)

- **Classifica e Quasi NBA Cup** (Luca, 14/11; loucabot v112): a pari vittorie e sconfitte la vincitrice della Cup passa davanti, prima degli scontri diretti; un 🏆 accanto al nome solo quando lo spareggio è servito (e la regola nella nota in fondo). Vale per `/classifica`, `/classifica_full`, `/classifica_conference` e quindi per il seed dei playoff

## v7.9.5 (2026-11-14)

- **Playoff, primo pezzo** (Luca, 14/11; loucabot v113): `/importa_playoff` (admin, CSV `giornata,giorno1,giorno2,giorno3` con le squadre a media facoltative in fondo) per le date di fino a 22 giornate P, coi controlli e il riepilogo (prima partita, squadre a media calcolate e confrontate col file); `/calendario_playoff`. Le giornate P entrano in calendario col passaggio ai playoff (prossimi passi)
- **Codici G/P** (`shared/codici_giornata.py`): P1 = la giornata dopo l'ultima di regular season (quest'anno G39), sinonimi; senza lettera G in regular season e P nei playoff. In tutti i comandi con la giornata, anche `/calendario` qui
- Il tabellone dei playoff approvato (`fantabasket-loucabot/playoff.typ`, con un esempio), non ancora collegato

## v7.9.6 (2026-11-15)

- **`/giocatori`, i FA con la regola della lista FA** (Luca, 15/11; loucabot v114): nella stagione in corso ci sono i FA che hanno giocato quest'anno o, fino allo switch del 70% dei firmati, la stagione prima; nessuno che non gioca da più di una stagione (`shared/lista_fa.py`)
- Calendario dei playoff: corretto il testo del riepilogo, i nostri playoff si giocano nella parte finale della regular season NBA, non durante i playoff NBA
- MIGRATION: classifica casa/trasferta, controllo delle funzioni per fase, scenari di fine regular season

## v7.9.7 (2026-11-15)

- **`/confronto` e `/confronto_carriera` nelle grafiche nuove** (Luca, 15/11; loucabot v115; anche qui in privato): `/confronto` come `/rendimento` sul viola, **solo linee** (pallini e linea sottile per le partite, ultime 5 spesse, media della stagione tratteggiata), riquadri coi due valori; `/confronto_carriera` come `/rendimento_carriera` sul blu, con la stagione migliore di ognuno in oro
- **I nostri playoff nei grafici**: in `/rendimento` e `/confronto` una fascia gialla sulle giornate dei nostri playoff (dalle date importate con `/importa_playoff`) e la media in quelle giornate nei riquadri; play-in e playoff NBA restano solo segnati, in grigio

## v7.10.0 (2026-11-15)

- **Playoff, passo 1** (Luca, 15/11; loucabot v116, IPanchinari v39): alla convalida dell'ultima giornata di regular season l'avviso agli admin; `/set_fase` verso i playoff solo con la regular season finita e il calendario dei playoff importato; poi loucabot congela la regular season (tranne l'ultima giornata), calcola i seed (6 per conference) e manda la bozza del tabellone agli admin; `/set_seed SQUADRA N`; conferma di un admin → canale («soggetto a cambiamenti fino alle 15»); alle 15 del giorno dopo l'ultima notte il blocco: ultima giornata congelata, seed definitivi, primo turno e P1 in calendario. **`/playoff`** (loucabot): il tabellone a piramide, prima dei playoff «se finisse oggi». I risultati delle giornate P non contano in classifica. In `/settings` la durata delle serie (5, 5, 5, 7). IPanchinari chiede la formazione delle giornate P solo a chi gioca

## v7.11.0 (2026-11-15)

- **Playoff, passo 2** (loucabot v117): a ogni giornata P convalidata le serie si aggiornano e la giornata dopo entra in calendario con le sole serie aperte; i turni partono quando tutte le serie del turno prima sono finite; finale in casa della meglio classificata in classifica generale; la campione sul canale. Il tabellone dei playoff con le serie e le gare, aggiornato sul canale a ogni convalida

## v7.11.1 (2026-11-15)

- Tabellone dei playoff (loucabot v118): nel riquadro della finale i nomi veri delle conference

## v7.12.0 (2026-11-15)

- Tabellone dei playoff (loucabot v119): più leggibile su Telegram, la finale con le due squadre, le gare e la campione

## v7.13.0 (2026-11-15)

- **`/registro` coi filtri come `/giocatori`**: chiavi (`squadra:`, `giocatore:`, `chi:`, `bot:`, `veste:`, `azione:`, `testo:`, `giorni:`, `dal:`, `al:`), più valori in «o» con la virgola, `-` per negare, `|` o `oppure` tra gruppi, `/registro aiuto`; i filtri capiti in cima al file; i GM sempre solo la loro squadra
- Loucabot v120: `/classifica_home_away`; nel registro anche `/importa_playoff`, la Quasi Cup nella convalida e i casi delle giornate P rifatte

## v7.14.0 (2026-11-15)

- Loucabot v121: **`/rendimento_team`** (il rendimento di una squadra, panchina compresa); `/classifica_home_away` in due messaggi

## v7.14.1 (2026-11-15)

- Loucabot v122: `/classifica_home_away` in ordine di percentuale di vittorie, con la colonna «% V»

## v7.15.1 (2026-11-15)

(Sostituisce la v7.15.0: il foglio dei playoff rifatto come il vecchio foglio; contiene tutto quello della v7.15.0.)

- Loucabot v123: nei fogli Google i tab «Calcolo P3» nei playoff e il foglio a parte «Playoff 26-27» come il vecchio foglio dei playoff, formattato (`gas/calcolo.gs`, `gas/calendario.gs`, gas-router: serve `clasp push` e Nuova versione); il calcolo della percentuale di partite giocate notte per notte, per il report di fine regular season (`/classifica_full` non cambia)

## v7.16.0 (2026-11-16)

- Loucabot v124 e bot principale (`/player`, `/rendimento`, `/confronto` in privato): il contratto in evidenza come nel roster in `/player`, `/rendimento` e `/confronto`, più date sull'asse di `/rendimento` e `/confronto`, il quarto e il minuto dei giocatori in campo in `/partita`. Contiene anche la v7.15.1 (playoff nei fogli Google: dopo l'installazione serve `clasp push` e Nuova versione)

## v7.17.0 (2026-11-17)

- Loucabot v125: le correzioni a mano dei tabellini restano anche quando il bot riscarica da ESPN; `/correggi_tabellino … annulla`

## v7.17.1 (2026-11-17)

- Loucabot v126: fix dell'avvio (ordine della migrazione di `tabellini_corretti`)

## v7.18.0 (2026-11-18)

- Loucabot v127 (anche nel bot principale, codice in `shared/`): `/player` con lo storico (stagione passata e carriera) e le statistiche in sigle inglesi, tutte le 9 categorie nelle ultime partite; `/rendimento_carriera` col contratto di ogni stagione sotto le squadre del fantabasket
- Nuova prova `migrazioni_vuoto`: le migrazioni di avvio di bot principale, loucabot e IPanchinari su un database vuoto e al riavvio
- Cartella temporanea `mockup_da_fare/` coi mockup delle odds della lottery (approvato) e del tabellone del draft (bozza), da cancellare quando saranno codice

## v7.18.1 (2026-11-18)

- 10-day: `/firma_10day` senza nome mandava le regole con «✍️ qui sotto» ma senza il bottone (c'era solo dal /menu), quindi scrivere il nome dopo non faceva niente; ora c'è il bottone ✍️ (segnalato da Riccardo). Anche `/firma_10day_admin` senza nome ha il bottone

## v7.18.2 (2026-11-19)

- Trade: l'annuncio sul canale ora arriva **prima** dei messaggi dei ruoli da dichiarare e di quelli RFA (prima lo mandavano trade_voto e admin_panel dopo l'esecuzione; ora `trade_esegui.annuncia_trade`, dentro `_esegui_trade`) (Luca, 19/11)
- Loucabot v128: `/rendimento_team` non dice più «25ª della lega» con 24 squadre

## v7.19.0 (2026-11-21)

- **Avvio senza crash se Telegram non risponde** (dopo il 17/11 e il 19/11): tutti i bot aspettano Telegram all'avvio invece di andare in crash in giro continuo, e il messaggio di avvio nel canale log dice quanto hanno aspettato (`shared.attesa_telegram`). Loucabot intanto scarica partite, tabellini e infortunati e alla ripartenza rifà i job a orario fisso saltati
- `scripts/controllo_bot.py`, sul server: controlla tutti i bot (getMe, getMyCommands, container) e avvisa nel canale log, una volta, e quando tornano (con cron ogni 10 minuti)
- **Causa di un decadimento correggibile** dal pannello admin (🏁 Decadimento → ✏️), con gli effetti (Cam Thomas, spalmature per ritiro/altra lega), riga nel registro e messaggio sul canale (Luca, 20/11)
- **Censimento delle azioni annullabili**: `docs/AZIONI_ANNULLABILI.md` (cosa si può annullare o correggere oggi, cosa manca, in che ordine farlo)
- `/roster` e `/assets` (e i PDF) dicono sempre a quando si riferiscono: «al GG/MM/AAAA · HH:MM», o «com'era al GG/MM/AAAA» in giallo a una data passata (mockup approvato il 21/11)
- **Ordine dei comandi** nel menu «/» (approvato il 21/11): per i GM menu e guida, la squadra, trade e mercato, ruoli e rinnovi, giocatori, lega, watchlist, palette e annulla in fondo; per gli admin prima pannello e guida admin e i comandi admin. Anche loucabot, IPanchinari e bot aste
- `deploy.sh`: se lo zip cambia file di Apps Script lo dice prima di procedere e alla fine scrive i passi (`clasp push`, Nuova versione)
- Loucabot v129, IPanchinari v40 (`/controlli` diviso solo se serve), bot aste v85, klra v7
- Prove: `louca_avvio`, `controllo_bot`, `ordine_comandi`; due prove che dipendevano dalla data di oggi rese fisse

## v7.19.1 (2026-11-21)

- **Rete di casa o Telegram, sempre chiaro** (Luca, 21/11): `scripts/controllo_bot.py` guarda prima se la rete del server funziona (ESPN, Google) e scrive la diagnosi: 🌐 rete del server giù (problema tuo, non di Telegram), 📡 Telegram non risponde a nessun bot (rete ok: problema di Telegram), 📡 Telegram non risponde a un bot (gli altri sì), 🐳 container in riavvio con Telegram ok (problema del bot). Se l'avviso non può partire (rete giù) resta segnato e al ritorno arriva un messaggio con inizio, fine e durata
- All'avvio i bot fanno la stessa distinzione: il messaggio di ripartenza dice se mancava la rete del server, se era Telegram, o prima l'una e poi l'altro

## v7.19.2 (2026-11-21)

- IPanchinari v41: squadre «solo bot» (`/solo_bot`), per i GM che non usano più Yahoo fa fede il quintetto nel bot e in `/controlli` risultano già a posto

## v7.20.0 (2026-11-21)

- Loucabot v130: `/rendimento_situazione` (media per quintetto, panchina, tribuna e free agent, e per squadra); `shared/periodo.py` per il periodo dei comandi di statistiche (data, due date, ultime N)
- Menu «/» degli admin del bot principale: prima i comandi dei GM e poi quelli admin, come negli altri bot (Luca, 21/11: non in cima)

## v7.20.1 (2026-11-21)

- `/player` (anche qui): nelle ultime partite, sotto la data la giornata del fantabasket («G5») e accanto all'avversario dov'era il giocatore in quella giornata: QUINTETTO, PANCA, TRIBUNA o FREE AG. (Luca, 21/11, mockup approvato)
- Loucabot v131: `/rendimento_situazione` manda sempre anche l'immagine, pure con una squadra sola
- klra v8: copia quasi speculare di loucabot (Luca, 21/11): `/rendimento`, `/rendimento_carriera`, `/confronto`, `/confronto_carriera`, `/rendimento_situazione`, `/rendimento_team`, `/classifica_home_away`, `/quasi_cup`, `/top_storica` e `/playoff` col sistema, tutto NON UFFICIALE; niente live. `setup_db.sql`: klra legge anche `lega_giornate_playoff`
- Codice comune: `shared/non_ufficiale.py`, il gancio con cui klra fa usare il suo sistema a rendimento, confronto, situazione, Cup e immagini (fuori da klra non cambia niente)

## v7.20.2 (2026-11-21)

- **Annullare un taglio** (Luca, 20-21/11; priorità del censimento delle azioni annullabili): pannello admin → ✂️ Taglia giocatore → ↩️ Annulla un taglio. Il contratto torna attivo, via le rate (o il taglio gratuito torna disponibile) e il movimento del taglio; canale, avviso al GM, foglio, registro. Non se dopo il giocatore ha avuto altri movimenti
- **Firme registrate**: pannello admin → ✍️ Firme registrate: ↩️ annullare una firma di `/registra_firma` (contratto e movimento via, dichiarazione di ruolo chiusa) o correggerne importo e anni con `/correggi_firma ID IMPORTO ANNI`
- Loucabot v132: `/rendimento` e `/confronto` col periodo (data, due date, ultime N giocate; mockup approvato); `/rendimento_situazione` solo immagine; i job a orario fisso finiti mentre Telegram non risponde (col bot acceso) si rifanno al ritorno, con un messaggio sul canale di log
- klra: il bottone «Quale?» di `/rendimento` tiene il periodo

## v7.20.3 (2026-11-21)

- Loucabot v133: periodo di `/rendimento`, `/confronto` e `/rendimento_situazione` anche **a cavallo di due stagioni** (dal prossimo anno, quando il bot avrà i dati della stagione prima): linea della stagione nuova in `/rendimento`, banda grigia «off-season» in `/confronto`; media della stagione principale nel primo riquadro; titoli che dicono il periodo vero (primi dati del bot, tutte le K partite); data scritta male segnalata

## v7.20.4 (2026-11-21)

- Loucabot v134: dopo `/correggi_tabellino` il bot dice cosa serve secondo lo stato della giornata (Luca, 21/11): non calcolata → niente, il live la usa già e il calcolo la prende da solo; calcolata → `/ricalcola N` e convalida; convalidata → `/ricalcola N` e riconvalida

## v7.20.5 (2026-11-21)

- **Esempi con le squadre vere** (Luca, 21/11): negli «Uso:» e negli aiuti dei bot (`/registro aiuto`, `/giocatori aiuto`, `/notte`, `/partita`, `/pdf_partite`, `/set_seed`, `/rendimento_team`, `/partita` di klra) squadre vere della lega a caso a ogni risposta (`shared/esempi.py`); nelle guide segnaposti (SQUADRA, SQUADRA1, SQUADRA2), così i nomi veri non stanno nel repo. Alfa, Beta, Gamma e Delta restano solo nelle prove (lo controlla la prova `esempi_squadre`)

## v7.21.0 (2026-11-21)

- **Loucabot fa tutte le viste** (Luca, 21/11: «loucabot ha tutta la parte di visualizzazione mentre il main resta il bot per agire»): `/roster`, `/assets`, `/pdf_roster`, `/pdf_assets`, `/pick`, `/pick_lega`, `/carriera`, `/team_diff`, `/trova_trade` e `/penalita` (da vedere) anche su loucabot, con lo stesso codice del bot principale (montato in sola lettura in loucabot, `fantabasket-loucabot/vista.py`). Nel bot principale restano, **solo in privato**: nei gruppi (gruppo admin compreso) risponde loucabot; il menu dei gruppi del bot principale è vuoto, quello di loucabot li ha
- `docker-compose.yml`: loucabot monta `./fantabasket-main` in `/main` (sola lettura) e legge `settings.json`

## v7.21.1 (2026-11-21)

- Menu dei gruppi del bot principale: quando è vuoto (dalla v7.21.0 le viste nei gruppi sono di loucabot) si cancella invece di mandare una lista vuota, così i suggerimenti vecchi spariscono di sicuro (sull'app Telegram può servire riaprire la chat o riavviare l'app)
- Solo note: `vista.py` è il modo di gestire il codice legacy del principale, senza refactor; le viste nuove (draft, rinnovi…) si scrivono in `shared/`

## v7.22.0 (2026-11-22)

- **`/pick` rifatto** (Luca, 22/11, mockup approvati): `/pick` e `/pick SQUADRA` (o GM) = immagine con le pick che la squadra ha **in mano**, coi colori della sua palette, per draft e giro (di chi era, protezioni, usata col numero e il giocatore) e la colonna delle sue pick cedute; `/pick SQUADRA ANNO` un draft, `/pick SQUADRA GIRO` un giro di tutti gli anni; `/pick ANNO` = immagine con tutte le pick di quel draft (chi ce l'ha, protezioni, in mano), `/pick ANNO GIRO` un giro; con squadra, giro e anno il dettaglio con la storia, come prima (lì la squadra è quella a cui spettava). Anche su loucabot (stesso codice)
- Menu `/` di loucabot e del principale: la descrizione nuova di `/pick`; MIGRATION: il calendario delle priorità (la regular season finisce a inizio febbraio)

## v7.22.1 (2026-11-22)

- `/pick GIRO ANNO` senza squadra = il dettaglio della pick della tua squadra, come se l'avessi scritta (Luca, 22/11: «analogo ad avere come squadra la propria»); chi non è GM vede il draft di tutta la lega, solo quel giro

## v7.22.2 (2026-11-22)

- `/pick` riguarda sempre una squadra, `/pick_lega` sempre la lega (Luca, 22/11): `/pick 2027` e `/pick 1` senza squadra sono **le tue** pick (prima `/pick 2027` era tutto il draft); **tutto un draft** ora è **`/pick_lega 2027`** (e `/pick_lega 2027 1` un giro); `/pick_lega` senza anno com'era
- **`/pick aiuto`** (anche `/pick_lega aiuto`): tutti i modi di usare `/pick` e `/pick_lega`, con una squadra vera negli esempi (Luca, 22/11)

## v7.22.3 (2026-11-22)

- Annuncio delle trade sul canale: i diritti senza la FP accanto («Diritti di Nome»), Luca 22/11; nel riepilogo della trade per i GM resta
- MIGRATION: da fare l'event sourcing delle pick (`/pick` e `/pick_lega` con una data)

## v7.22.4 (2026-11-22)

- Nei gruppi niente più suggerimenti dei comandi del bot principale (Luca, 22/11): cancellando il menu dei gruppi Telegram ricadeva sul menu Default, cioè su tutti i comandi; ora si cancella anche quello (in privato vale il menu dei GM, come prima). Il bug era della v7.21.1

## v7.23.0 (2026-11-22)

- Loucabot v138: nel report del **tanking a consuntivo**, per ogni squadra sotto l'80% chi è stato schierato al posto di chi, ruolo per ruolo, dalla scelta più cara (Luca, 22/11: «fammi capire chi è stato messo invece»)
- IPanchinari v43: **`/solo_bot` senza argomenti = pulsantiera** con le squadre e conferma; **ogni cambio annunciato** sul canale principale (dal bot principale) e al GM in privato (Luca, 22/11: «è giusto che il gruppo sappia cosa controllare»)
- `shared/annuncio_principale.py`: un messaggio sul canale principale dal bot principale anche da un altro bot; `docker-compose.yml`: IPanchinari ha anche il token del bot principale (`MAIN_BOT_TOKEN_FILE`)

## v7.24.0 (2026-11-22)

- **`/rendimento`: distribuzione dei fantapunti** (Luca, 22/11, mockup approvato): sotto il grafico un box plot (peggiore, 10°, 25°, mediana, 75°, 90° percentile, migliore) delle partite che fanno la media, con il testo e il **decile della lega** (tra i giocatori con almeno 10 partite giocate nello stesso tratto, con da quando ci sono i dati); `shared/rendimento.py`: `quantile`, `medie_lega`, `decile`, `distribuzione`; `/confronto` non la calcola (`dati_stagione(..., distr=False)`)
- **`/carriera`: «media qui»** accanto a ogni evento che porta il giocatore in una squadra, nel fantabasket (tutte le partite giocate mentre era nel roster, anche in panchina o in tribuna) e nella NBA (le partite con quella squadra); un rinnovo o una DPE non spezzano il periodo; nel riepilogo la media per squadra; nella nota da quando ci sono i tabellini (`partite_media`, `medie_fanta`, `medie_nba`, `medie_squadre`)
- **`/trova_trade`: medie prima → dopo** per ogni giocatore scambiato: «stagione» (la stagione della trade prima e dopo; in off-season la stagione prima e quella dopo) e «assoluto» (tutto il periodo nella squadra che lo cede contro tutto quello nella squadra che lo riceve), con ▲/▼; senza partite prima solo il dopo (`medie_trade`)
- In tutte e tre i DNP non fanno media (Luca, 22/11); loucabot v139 e klra v11 hanno lo stesso `/rendimento`

## v7.24.1 (2026-11-22)

- Medie corrette (Luca, 22/11, dalla trade 020): le medie di `/carriera` e `/trova_trade` usano solo i tabellini da quando c'è il bot (i pochi della stagione 2025-26 davano «1 p.»); in off-season la stagione prima viene da Basketball-Reference (come lo storico di `/player`); «nessuna partita lì» se è già andato via dalla squadra, «ancora nessuna partita» se ci è ancora; la riga «assoluto» c'è sempre; nel decile «dati dal» è il primo giorno coi tabellini nella stagione o nei giorni del confronto

## v7.24.2 (2026-11-22)

- **I dati del bot partono dalla stagione 2026-27** (Luca, 22/11: «prima ho solo le medie bref»): all'avvio loucabot sposta i tabellini delle partite prima del 25/07/2026 in `nba_tabellini_prima_del_bot` (`db.archivia_prima_del_bot`, a ogni avvio, niente si perde), così nessun comando li legge più («dati dal 01/01/2026», «2025-26, 1 p.»); contiene la v7.24.1

## v7.24.3 (2026-11-22)

- `/trova_trade` in off-season: la stagione prima dai tabellini ESPN del bot dalla 2026-27 in poi (Luca, 22/11); Basketball-Reference solo per la 2025-26, quando il bot non c'era (`PRIMA_STAGIONE_BOT`); contiene la v7.24.1-7.24.2

## v7.25.0 (2026-11-22)

- **«Quale?» a pagine** (Luca, 22/11, mockup approvato: «se supera il limite andrebbe messo pagine»): prima le ricerche tagliavano a 8 (o 5) senza dirlo, e dove non c'era tetto Telegram avrebbe rifiutato la tastiera; ora tutti, 8 per pagina, con «◀️ · 1/4 · ▶️» e in cima quanti sono (`shared/pagine.py`). In `/player`, `/rendimento`, `/rendimento_carriera`, `/rendimento_situazione`, `/carriera`, `/set_posizioni`, `/trova_trade`, la firma registrata del pannello admin e la ricerca del calcolo in loucabot
- **I bottoni sono di chi ha cercato** (Luca, 22/11): in un gruppo un altro che preme un «Quale?» riceve «È la ricerca di NOME: fai la tua»; così il periodo di `/rendimento` e `/rendimento_situazione` non si perde più se il bottone lo preme un altro
- **Nome tra apici = nome esatto** (Luca, 22/11: «Tim Hardaway in rendimento carriera non lo trovi mai»): `'Tim Hardaway'` (anche ’…’, «…», "…") cerca solo quel nome, suffissi compresi e nello stesso ordine; in tutte le ricerche dei giocatori
- **`/confronto` e `/confronto_carriera`**: un nome ambiguo non chiede più di riscriverlo: bottoni per il primo, poi sullo stesso messaggio per il secondo, poi l'immagine
- **`/trova_trade` col nome**: se più giocatori trovati hanno trade, prima il giocatore (`ttg:`), poi la trade; le trade tutte, a pagine (prima le prime 10)

## v7.25.1 (2026-11-22)

- **`/registro`: i nomi ambigui coi bottoni** (Luca, 22/11): un giocatore che corrisponde a più nomi (anche dentro `giocatore:a,b`, uno alla volta) o una parola che è sia una squadra sia un giocatore non fermano più il comando con un errore: si sceglie coi bottoni (a pagine, di chi ha cercato) e poi arriva il registro filtrato, col resto dei filtri (`Scegli`, `leggi(args, scelte)`, `rg:<i>`)
- `/watch` e `/unwatch`: anche loro a pagine e col nome tra apici (con `cerca` senza più il tetto di 8 avrebbero potuto superare il limite di Telegram)

## v7.26.0 (2026-11-23)

- **`/rendimento_carriera`: le 9 categorie in carriera** (Luca, 23/11, mockup approvato): sotto il grafico i nove riquadri di `/player` (pts, reb, ast, stl, blk, to, 3pm, FG%, FT%) con le medie a partita di tutta la carriera, pesate sulle partite; FG% e FT% come segnati / tentati della carriera; sotto partite, minuti, tiri e fonti (`nove_categorie`, i totali `tot` di ogni stagione: bref medie × partite, la stagione in corso dai tabellini). Anche in klra

## v7.27.0 (2026-11-23)

- **Protezioni delle pick** (Luca, 23/11, semplicissime): solo le 1st, le mette solo chi cede la propria pick la prima volta; grammatica «protetta 1-4» (anche «protetta 3», «protetta top 5»); nel builder il bottone **🛡 Protezioni** nel riepilogo (`tprot:`), nell'import `1st round pick 2028 by SQUADRA protetta 1-4`; scritta su `trade_items.protezione` e su `pick.protezioni` quando la trade viene eseguita (annullando la trade sparisce). Al draft conta la posizione dopo le penalità: se cade nella protezione la pick resta al proprietario di partenza e la protezione si estingue (`shared/protezioni.py`). Ovunque si vede come «protetta 1-4»
- **Il draft** (Luca, 23/11; `handlers/draft.py`, viste in `shared/draft_vista.py`): ordine con `/draft_ordine GIRO` (24 righe, «-1» per le penalità); avvio solo nella fase draft; a turno il GM che ha la pick in quel momento riceve un messaggio in privato e scrive `/scelgo NOME`, gli admin approvano (✅, ↩️, `/draft_nome`) e scrivono la provenienza (`/draft_da`, solo per l'annuncio); `/draft_scegli` per conto di una squadra, `/draft_correggi`, pausa e ripresa. La 1st si firma alla rookie scale della posizione, la 2nd diventa diritti; anagrafica col nome approvato. Sul canale l'annuncio di ogni scelta («Con la prima scelta al draft 2027 SQUADRA seleziona …, da …», «(via …)», dal secondo giro «la 25ª scelta»), il messaggio dell'ordine che si aggiorna e a fine giro l'immagine del tabellone (stile «tracker» chiaro; dalla v7.27.2 lo stile B color crema, in attesa del sondaggio). `/draft [ANNO]` (anche in loucabot). Sottomenu **🏀 Draft** nel pannello admin nella fase draft. Controllo di **cap e slot** con tutte le 1st in mano al passaggio alla fase draft e dopo ogni trade in quella fase (avviso agli admin, non blocca); `/draft_controllo`. Tabelle `draft`, `draft_scelte`
- **`/giocatori`: filtro sulla fantamedia** (Luca, 23/11): `media:30+` (almeno), `media:20-` (al massimo), `media:20+ and media:30-` (tra), anche `media:>=30` e `media:20-30`

## v7.27.1 (2026-11-23)

- **Lottery del draft** (Luca, 23/11; `shared/lottery.py`, `handlers/lottery.py`): matrice e algoritmo del `Lottery.py` di Henry (scomposizione di Birkhoff, una permutazione pescata con un numero uniforme), con il seme da **drand** (quicknet, round dichiarato prima, confermato da due relay; niente `random`). Nella **fase draft** (promemoria agli admin al passaggio) `/lottery_quando GG/MM HH:MM`: annuncio sul canale con round, seed, impronta del codice e comando per rifarla; all'ora l'estrazione e il reveal **una pick al minuto dalla 12ª alla 1ª**, già con le discese per le penalità (chi sale o scende lo dice); alla fine l'ordine dei due giri scritto nel draft (`/draft_ordine` solo per correggere). `/lottery_stato` per lo stato. Job ogni 20 secondi, riparte da dov'era dopo un riavvio
- **Sanzioni delle penalità** al passaggio a offseason-break: penalità della stagione contate (tabella `sanzioni`), riepilogo agli admin da confermare e poi sul canale; effetto deciso alla lottery da chi ha le proprie pick (1st e 2nd −1 ogni 3; solo 2nd: anche cap −1M ogni 4; nessuna: cap −1M ogni 3, da applicare con `/set_cap_penalizzato`, il bot lo ricorda)
- **Classifica finale e odds** (loucabot): al blocco del tabellone dei playoff la classifica finale in `lega_classifica_finale` e l'immagine delle odds sul canale (mockup approvato il 18/11)
- **`strumenti/lottery_verifica.py`** (Luca, 23/11): script autonomo, solo libreria standard, che usa lo stesso codice: `matrice` (controlli e scomposizione), `simula N` (frequenze contro la matrice), `estrai --round R --squadre …` (rifà un'estrazione vera)

## v7.27.2 (2026-11-23)

- **`/lottery` in loucabot** (Luca, 23/11: «un /lottery tipo playoff per vedere se finisse oggi»): l'immagine delle odds con la classifica di adesso e i seed di adesso («se finisse oggi · N giornate»), dopo il blocco del tabellone con la classifica finale. Il comando admin del bot principale ora è `/lottery_stato`
- **Tabellone del draft nello stile B** (Luca, 23/11: «come mockup vai su quello crema»): `shared/draft.typ`, in attesa del sondaggio
- **`/draft` = primo giro, `/draft 2` il secondo** (Luca, 23/11), anche con l'anno (`/draft 2027 2`)
- **`/draft` se finisse oggi** (Luca, 23/11; loucabot): prima che ci sia l'ordine, i due giri dalla classifica di adesso (o finale): nel primo le 12 della lottery in ordine di seed, segnate «🎰 lottery · seed N», poi 13ª–24ª; il secondo in ordine inverso della classifica (`draft_vista.provvisorio`)

## v7.27.3 (2026-11-23)

- **Lottery verificabile da tutti** (Luca, 23/11: «va allegato il codice con delle istruzioni, così come il link»): all'annuncio il bot allega sul canale `lottery.py`, `lottery_verifica.py` e `LEGGIMI.txt` (come controllare l'impronta, rifare l'estrazione, vedere il round dal browser, simulare); nei messaggi il link al round su drand. Lo script ora sta in `shared/lottery_verifica.py` (funziona anche da solo coi due file nella stessa cartella; `strumenti/lottery_verifica.py` lo lancia dal repo)
- **Firma BLS del round** verificata con `py_ecc` (nuova dipendenza del bot principale: si ricostruisce l'immagine), oltre ai relay concordi e allo SHA-256 della firma; nello script facoltativa

## v7.28.0 (2026-11-23)

- **Sorteggio del calendario con drand** (loucabot v147; Luca, 15/11 e 23/11): `shared/calendario_sorteggio.py` con uno schema a posti di 38 giornate (struttura di Henry: andata, interconference, ritorno, ultime 4; 19 in casa e 19 fuori; mai più di 2 di fila nello stesso campo, trovato con `strumenti/calendario_schema.py`) e i controlli del suo script; il caso sceglie solo chi va in quale posto, dal round drand annunciato. Verificabile come la lottery: codice e istruzioni allegati all'annuncio

## v7.28.1 (2026-11-24)

- **Trade, chi non cede niente** (Luca, 24/11: «altrimenti sembriamo pazzi»): nell'annuncio sul canale, nel riepilogo e nell'anteprima dell'import compare con «/»; nell'import `/` sotto «cede:» vuol dire niente. Sul canale anche la protezione delle pick («protetta 1-4»)
- `/draft` anche qui «se finisse oggi» (dalla classifica salvata da loucabot); senza anno il draft passato fino alla 10ª giornata convalidata della stagione dopo
- `/player`: il riquadro **Minuti** (mockup approvato); `/lottery` di loucabot solo dalla regular season al draft (loucabot v148)

## v7.28.2 (2026-11-24)

- IPanchinari v44: per le squadre «solo bot» niente titolari in panchina (builder e messaggio), detto al GM

## v7.28.3 (2026-11-25)

- **Penalità per le panchine mancanti** (Luca, 25/11): alla chiusura della giornata (IPanchinari v45) il gruppo admin riceve un bottone per squadra senza panchina, «⚠️ SQUADRA» dà la penalità «Mancata panchina giornata N», «✖️» no
- `/confronto` (loucabot v149): il riquadro Testa a testa

## v7.29.0 (2026-11-25)

- **Gruppo di audit** (Luca, 24-25/11: «escono dei papiri nei quali poi perdi ciò che conta»): `/gruppo_audit [LINK]` scritto nel gruppo nuovo lo imposta (id e link in globals.json, link nel pannello admin). Lì l'anti-tanking, i job periodici (controlli dei tabellini compreso il controllo finale, sincronizzazione, chiusura e riepilogo di IPanchinari, backup settimanale, diritti in scadenza, spalmature) e il dettaglio di tutti i punteggi; nel gruppo admin trade, convalida in breve e richieste dei GM. Senza gruppo di audit tutto come prima
- **Proposta della giornata** (loucabot v150): gli 0 da controllare senza chi avrebbe la FADD ma non ha un panchinaro del ruolo (già negli avvisi); in più le **partite close**, finite entro 10 punti supplementari compresi

## v7.29.1 (2026-11-25)

- `/team_diff` (anche su loucabot): in fondo il **computo complessivo** prima → dopo (Luca, 25/11): cap dei contratti, slot occupati, pick 1st e 2nd, diritti

## v7.29.2 (2026-11-25)

- `/team_diff`, computo complessivo: gli **slot** occupati al posto dei ruoli (Luca, 25/11: «non i ruoli ma gli slot»); il cap conta solo i contratti che pesano (x0 fuori, tranne gli RFA dichiarati)

## v7.29.3 (2026-11-26)

- **Cam Thomas exception, riottenuto via trade** (Luca, 26/11: «rifirmato include anche riottenuto via trade»): per un anno dal decadimento, da chi l'ha fatto decadere il giocatore pesa il massimo tra il contratto di allora e il suo, in cap, roster (anche alla data), controlli e cap post-trade; la trade lo segnala. Per le altre squadre vale il suo. In `shared/cap.py`, quindi anche nel bot aste

## v7.29.4 (2026-11-26)

- **Deploy: i JSON di config/ controllati prima di tutto** (Luca, 26/11, dopo una virgola saltata in globals.json): se uno non è valido il deploy si ferma, dice file, riga e colonna, e i bot vecchi restano su
- Gruppo di audit, istruzioni corrette (guida admin e `/gruppo_audit` in privato): i bot escono dai gruppi che non conoscono, quindi prima l'id in globals.json (lo dà il bot uscendo), poi si aggiungono i bot

## v7.30.0 (2026-11-26)

- **Cam Thomas exception riconosciuta dal bot** (Luca, 26/11): ogni mattina i giocatori a contratto senza squadra NBA da 30 giorni a mercato NBA aperto (dal 1° luglio alla trade deadline NBA; i giorni a mercato chiuso non contano), non prima di 10 giorni dopo l'inizio della regular season NBA, arrivano agli admin col bottone del decadimento Cam Thomas (decisione loro, caso per caso); nella conferma del decadimento con questo motivo da quando è senza squadra e da quando può decadere. `/deadline_nba` per la trade deadline NBA di ogni stagione (diversa da quella della lega; il lunedì la chiede se manca)

## v7.31.0 (2026-11-26)

- **`/prestazione GIOCATORE [DATA]`** (Luca, 26/11): la singola notte di un giocatore in immagine (shared/prestazione.py, loucabot v151), anche qui in privato

## v7.31.1 (2026-11-26)

- `/prestazione` (loucabot v152): il confronto con la media fino a quella notte e con quella della stagione (Luca, 26/11)

## v7.31.2 (2026-11-26)

- `/prestazione` (loucabot v153): due riquadri per le medie, la squadra del fantabasket in evidenza
- Watchlist: sotto l'avviso della grande prestazione il bottone «🏀 La prestazione» che apre /prestazione di quella notte

## v7.32.0 (2026-11-26)

- **Rinnovi normali** (Luca, 26/11; `handlers/rinnovi.py`): `/rinnovo` (o 📝 Rinnovi nel /menu) nella fase dei rinnovi, 📝 Rinnovi nel pannello admin (rinnovi e draft). Uno da ¼ e uno da ½ per squadra e stagione, in qualsiasi ordine; rinnovabili gli x1 appena diventati (anche arrivati in trade) e gli ex rookie x0 usciti dal IV anno (dall'importo dopo la Doncic d'ufficio). Nuovo contratto = vecchio + ¼ o + ½ per eccesso, mai sotto il minimo da tabella per la fantamedia della stagione appena finita; x2 o x3 (x3 da 35M). Anteprima dei due rinnovi con il cap dopo: avviso sopra 150M, niente bottone sopra 165M (e slot libero per un ex rookie x0). Vale da subito (movimento `renewed`), annuncio sul canale, registro, sync dei fogli, GM avvisato se lo fa un admin
- Annullamento entro 24 ore (↩️ da 📝 Rinnovi, GM o admin): torna il contratto di prima, via il movimento del rinnovo, il rinnovo torna libero
- Tabella `rinnovi_normali` (migrazione all'avvio)
- `minimo_contratto_per_media`: una fantamedia tra due fasce (14,995) resta nella fascia sotto invece di tornare a 1

## v7.32.1 (2026-11-26)

- Rinnovi (Luca, 26/11): toccando un rinnovo il bot fa prima la **simulazione** (contratto prima e dopo, fino a quale stagione, cap prima e dopo) e scrive solo con ✅ Conferma. I testi ricordano che i due rinnovi non sono obbligatori e si possono fare in momenti diversi

## v7.33.0 (2026-11-26)

- **`/prospetto_rinnovi [SQUADRA]`** (Luca, 26/11, mockup approvato; `shared/prospetto_rinnovi.py`, anche su loucabot v154): in un'immagine i rinnovabili della prossima offseason e quanto verrebbero col ¼ e col ½ (minimo da tabella, x2/x3), la Doncic d'ufficio prima per i rookie che escono dal IV anno, i rookie a fine II anno, il cap della stagione dopo e lo spazio sotto 150 e 165. Stima in regular season, playoff e break (avviso nelle prime 10 giornate), numeri veri nella fase dei rinnovi (gli stessi di /rinnovo, con i rinnovi usati), solo l'elenco tra draft e ruoli. 🔮 Prospetto rinnovi nel /menu dalla regular season ai rinnovi

## v7.34.0 (2026-11-26)

- **Niente regular season senza calendario** (Luca, 26/11): da una fase di offseason a una di regular season (anche col «Salta a») solo se la stagione ha le 38 giornate con le date in loucabot; se no il bot dice cosa manca (sorteggio da fissare, sorteggio da fare, date da importare). Il sorteggio si fissa solo in offseason-fa e offseason-ruoli (loucabot v155); entrando in free agency e nei ruoli, se il calendario non è completo, promemoria nel gruppo admin con il punto a cui si è
- `/rendimento` (shared, anche loucabot): il **percentile nel ruolo**, sotto il decile della lega: tra le guardie, le ali o i centri in cui è eleggibile, stessa soglia di partite

## v7.35.0 (2026-11-26)

- `/prestazione` (shared, anche loucabot v156; Luca, 26/11, mockup approvato): la **composizione dei fantapunti**, tra i tiri e «Come nascono i fantapunti». Una barra con le quote di punti (punti, tiri, triple e liberi, segnati e tentati), assist, rimbalzi, recuperi e stoppate, sotto la stessa barra per la media della stagione intera; per ogni voce fantapunti, media e differenza; le perse a parte; il conto della notte e della media

## v7.35.1 (2026-11-26)

- Cambio di fase: i controlli valgono anche alla conferma (un «✅ Confermo» rimasto da prima non scavalca il blocco dei playoff o del calendario); dalla regular season, dai playoff o dal break non si saltano i rinnovi (la stagione non avanzerebbe), e dall'offseason non si torna a playoff o break (avanzerebbe due volte)
- Prova `transizioni`: una stagione intera di passaggi di fase, con rinnovi, RFA, trade nei rinnovi, scadenze, promemoria e blocchi

## v7.35.2 (2026-11-26)

- Annullare una trade non si può più se un giocatore scambiato ha nel frattempo un contratto nuovo (rinnovo, rinnovo rookie, cambio di stagione): l'annullamento avrebbe riportato indietro il contratto nuovo, e il rinnovo resta consumato da chi l'ha fatto. Il messaggio dice di annullare prima il rinnovo (entro 24 ore) o di fare a mano
- Prova `transizioni` allargata: rinnovo consumato dopo la cessione, trade annullata dopo il rinnovo, rinnovato poi tagliato, ritorno ai rinnovi dopo i rinnovi fatti, secondo giro fino ai rinnovi 2028

## v7.35.3 (2026-11-26)

- **Sincronizzazione delle 8:30 di loucabot (v157) anche in estate**: dai rinnovi all'import del calendario nuovo la stagione non ha giornate e il job si fermava del tutto; ora scarica comunque i roster ESPN, così i movimenti NBA dell'estate (free agency, draft) finiscono in `nba_movimenti` col giorno giusto (Cam Thomas, /carriera, abbinamento dei rookie) invece che col giorno in cui riparte la sincronizzazione
- Decadimento di un RFA dichiarato: la dichiarazione si chiude (prima restava «in vigore» e la squadra la contava come usata)
- Entrando nel break i 10-day ancora aperti si chiudono (movimento di fine 10-day): prima restavano attivi, diventavano x0 nella stagione nuova e si potevano persino dichiarare RFA. Un 10-day non è mai candidato RFA
- Prova `transizioni_contratti`: tagli, DPE, decadimenti, RFA e 10-day a cavallo della stagione

## v7.35.4 (2026-11-26)

- **Ai rinnovi solo con la stagione chiusa** (Luca, 26/11): dalla regular season, dai playoff o dal break si passa ai rinnovi solo con la finale dei playoff convalidata (la campione nel tabellone di loucabot), anche con un «Confermo» rimasto da prima
- **Stagione di una data dal registro**: la tabella `inizi_stagione` segna quando il pannello entra nei rinnovi; roster, asset, `/team_diff` e `/trova_trade` a una data passata calcolano anni residui, x0 e cap sulla stagione di allora. Prima valeva la regola del 1° luglio: tra i rinnovi e il 1° luglio (o tra il 1° luglio e i rinnovi, se vengono dopo) gli anni dei contratti e il cap a una data risultavano sbagliati di una stagione
- `/roster` e `/assets` a una data: il cap con le DPE, il minimo Cam Thomas e le rate dei soli tagli fatti fino ad allora, sulla stagione di quella data (prima contava anche i tagli fatti dopo); nella didascalia la stagione di quella data. Stesso calcolo (`db.cap_at`) in `/trova_trade`
- Prova `event_sourcing`: dopo ogni tipo di operazione il registro ricostruisce lo stato, subito e a fine giro

## v7.35.5 (2026-11-26)

- **Prova generale dei playoff** (prova `louca_prova_playoff`, loucabot): 14 squadre dalla fine della regular season alla campione col calcolo vero e la convalida col bottone, una sorpresa al primo turno, un ricalcolo che ribalta la gara decisiva di una serie (la serie si riapre e la gara dopo torna in calendario), il via libera ai rinnovi a finale convalidata. Nessuna correzione al codice: tutto il giro funziona
- Prova `ipa_playoff`: alla chiusura di una giornata P IPanchinari congela i quintetti e segna le panchine mancanti solo delle squadre che giocano (niente penalità alle eliminate)

## v7.36.0 (2026-11-26)

- **Event sourcing delle pick** (Luca, 22/11): `/pick [SQUADRA] [ANNO] [GIRO] DATA` e `/pick_lega [ANNO] DATA` com'erano quel giorno, dal registro (`db.pick_al`: proprietario, trade annullate, protezioni messe e non ancora annullate, usate solo dal giorno del draft); nell'immagine «com'era al …» al posto di «aggiornato al». Anche su loucabot
- **`rookie.pick_id`**: il draft lega il rookie (1° e 2° giro) alla pick usata; i rookie di prima si legano alla migrazione per anno, giro e numero; `/pick` e la scheda del giocatore leggono il legame. Via la colonna `rookie.scadenza_diritti` (date vecchie e sbagliate, non la leggeva più nessuno)
- **Passaggio di stagione** scritto in `docs/PASSAGGIO_STAGIONE.md`, bot per bot. Entrando nel break il bot principale ricorda di archiviare il foglio di controllo del calcolo (`/archivia_calcolo` di loucabot v158, gas `calcolo_archivia`, gas-router `/gas/calcolo_archivia`)
- klra v15: **calendari alternativi** (stesso schema del sorteggio vero, altro seme)

## v7.37.0 (2026-11-26)

- loucabot v159: **`/scenari`**, gli scenari di fine regular season (mockup approvato da Luca il 26/11): per conference stato, seed possibili, playoff e bye in %, cosa serve, partite chiave; la corsa alla lottery con 1ª scelta e top 4 dalle odds del regolamento. Frasi certe, percentuali da 20.000 simulazioni con le medie. Sul canale principale alla convalida di ognuna delle ultime 5 giornate. `classifica.ordina` accetta i nomi già letti (le simulazioni non rileggono teams.json)
- **Bref alla vigilia** (Luca, 27/11): scatta la sera in cui la giornata con squadre a media inizia stanotte (giorno NBA di inizio = oggi), alle 20, non più la sera prima della data di Roma della prima partita: con le partite del pomeriggio ET scattava con ancora da giocare l'ultima notte della giornata prima

## v7.37.0a (2026-11-27)

Rifacimento dello zip della v7.37.0 (le lettere: correzioni allo stesso rilascio prima di passare alla versione dopo).

- **Bref alla vigilia**: se la prima partita della giornata è prima delle 21, un'ora prima della partita invece che alle 20 (Luca, 27/11). Lo mette in coda `job_pianifica_vigilia`, mezz'ora dopo il giro delle 12 e all'avvio
- **Scenari** (loucabot v159): nelle simulazioni le ultime 5 partite pesano il triplo e dalla 6ª alla 10ª il doppio; la forza di ogni squadra parte dalla media col suo errore e si muove di giornata in giornata (`DERIVA`, 1 punto), così quando manca tanto le probabilità sono meno estreme (Luca, 27/11)
- `deploy.sh` legge le versioni con la lettera (`7.37.0a`): «già installata» e «più vecchia» le confrontano giuste

## v7.37.0b (2026-11-27)

- **`strumenti/verifica_scenari.py`** (Luca, 27/11: «ha senso usare una normale?»): sola lettura, nel container di loucabot. Forma dei punteggi della lega contro la normale (asimmetria, code, quantili), prova all'indietro delle giornate già giocate con 4 modelli (50/50, normale semplice, normale pesata = il motore, residui veri della lega) con Brier e log loss, calibrazione del motore

## v7.37.0c (2026-11-27)

- `strumenti/verifica_scenari.py`: nel container non c'era il pool del DB (`'NoneType' object has no attribute 'getconn'`). Ora lo apre da sé, in sola lettura (`default_transaction_read_only`) e senza migrare lo schema

## v7.38.0 (2026-11-27)

- **Controllo delle funzioni per fase** (Luca, 14/11 e 15/11; fatto il 27/11): `docs/FUNZIONI_PER_FASE.md`, per ogni azione dei GM e degli admin in quali fasi si fa e dove è controllata, e cosa fa il bot da solo ai cambi di fase; in fondo le decisioni di Luca
- **↩️ Annulla azioni** nel pannello admin (Luca, 27/11; `docs/AZIONI_ANNULLABILI.md`): si annullano anche un **decadimento** (contratto, spalmature tolte alle altre squadre, RFA revocato; le spalmature tolte ora si salvano in `spalmature_tolte`), un **ritiro di un free agent** (`/ritiro_fa`), una **DPE**, un'**attivazione dei diritti 2nd**, un **cambio ruolo** (l'ultimo del giocatore) e un **rinnovo rookie**; ognuno con la scheda degli effetti, la conferma, il registro, il canale dove l'azione era annunciata, l'avviso al GM e i fogli. Anche dai pannelli di ognuna (🏁, 🏥, 🏀, 🔁)
- loucabot v160: **reimportare il calendario** (`/importa_calendario`, `/importa_date`) a stagione iniziata non tocca più le giornate che hanno già dei risultati: se nel file nuovo hanno date o partite diverse l'import si rifiuta

## v7.38.1 (2026-11-27)

- **Trade dopo la deadline** (Luca, 27/11): a trade chiuse nessuna trade si esegue (`_esegui_trade` rifiuta) e i voti dei GM si fermano; gli admin la possono solo **forzare**, con l'avviso e il bottone ⚠️ Forza (approvazione nel gruppo admin e «Ufficializza ora»); l'annuncio dice «forzata a trade chiuse». Al cambio di fase che chiude le trade, l'elenco di quelle rimaste a metà agli admin
- **🏁 Decadimento** nel `/menu` e nel menu `/` in ogni fase (come il comando)
- Bot aste v86: **`/annulla_firma_asta ID [ore]`**, la firma di un'asta FA si annulla e l'asta si riapre con l'offerta in testa di prima

## v7.39.0 (2026-11-28)

- loucabot v161: in `/partita` l'avversario NBA sotto i punti di ogni notte e chi ha confermato il quintetto di ogni squadra (admin, «solo bot», da confermare) nella giornata in corso e in quella prima (Luca, 28/11; mockup approvato)

## v7.40.0 (2026-11-28)

- klra v16: sistema predefinito **Fanta P36**, fantapunti riportati a 36 minuti (netti, senza minimo); l'opzione nell'editor per ogni sistema, col minimo di minuti facoltativo (Luca, 28/11)

## v7.41.0 (2026-11-28)

- klra v17: `/player`, `/giocatori`, `/prestazione` e `/notte` uguali a loucabot, coi fantapunti del sistema (Luca, 28/11: «klra è loucabot, cambia solo il punteggio»). Il codice comune di quelle viste prende i fantapunti da `shared/non_ufficiale`: per loucabot e il bot principale non cambia niente
- `/giocatori` (bot principale e loucabot, codice comune): filtro **`minuti:`** sui minuti a partita (`minuti:25+`, `minuti:15-`, `minuti:20-30`) e `ordina:minuti` (Luca, 28/11)

## v7.42.0 (2026-11-28)

- `/giocatori` (bot principale, loucabot e klra, codice comune): **`ordina:CAMPO+`** dal più basso e `ordina:CAMPO-` dal più alto (il default, come senza segno); `ordina:nome-` dalla Z alla A. Chi non ha il valore resta in fondo (Luca, 28/11)
- `/giocatori`: sotto il file la **ricerca riscritta** da copiare (🔁 `/giocatori …`), anche quando non trova nessuno (Luca, 28/11: per la riproducibilità)
- Nuovo **`/giocatori_build`** (bot principale in privato, loucabot v162, klra v18): la ricerca costruita coi bottoni, passo passo (posizione, situazione, squadra NBA e del fantabasket, media, minuti, partite, costo, anni, infortunati, nega, oppure, ordine, quanti, stagione), con la ricerca fin qui sempre in cima; 🔎 Cerca dà la stessa risposta di `/giocatori` (Luca, 28/11)
- klra v18: lettura di `ipa_controlli` e `ipa_solo_bot` (`setup_db.sql`), per chi ha confermato il quintetto in `/partita`

## v7.42.1 (2026-11-28)

- klra v19: `/player` di un rookie andava in errore (mancava a klra la lettura della tabella `pick`, che serve per il draft; dalla v17)

## v7.42.1a (2026-11-28)

- `/giocatori`: nell'intestazione `costo:` e `anni:` si leggono («costo ≤ 10M», «4 anni di contratto», «anni di contratto ≥ 2»; prima «costo filtrato», «anni filtrati»); in `/giocatori_build` gli anni dicono che sono quelli rimasti, questa stagione compresa

## v7.42.2 (2026-11-28)

- `/giocatori_build` (Luca, 28/11): niente più soglie fisse per i numeri; media, minuti, partite e costo partono da 10 e si cambiano con le frecce (−5, −1, +1, +5), poi «almeno» o «al massimo» (per il costo i due insieme fanno `costo:A-B`). Gli anni di contratto sono 1, 2 o 3 (il massimo) o «almeno 2»

## v7.42.2a (2026-11-28)

- `/giocatori_build`: tornano le soglie già pronte e **accanto** c'è «🎚 Altro valore» con le frecce (Luca, 28/11: il valore a frecce era da aggiungere, non da sostituire)

## v7.43.0 (2026-11-29)

- **Controllo di salute del database** (Luca, 29/11): `job_salute` all'01:00 sostituisce il solo controllo di coerenza e lo comprende. Sezioni Registro (movimenti senza la riga del registro delle azioni, firme del bot aste senza movimento), Ruoli, Roster e contratti, Pick, Partite, Aste, Richieste ferme (dopo 5 giorni), Tecnico (coda del foglio, job fermi, giocatori doppi, righe orfane). Ogni notte al dev i 🔴, il lunedì il riepilogo con i 🟡 e la **prova di ripristino del backup** in un database a parte. `/dev_salute [ripristino]`
- **Scadenze a una settimana**: una proposta di trade che i GM non votano in 7 giorni scade (nuovo stato «scaduta», si riprende come bozza); una trade ferma dagli admin da 7 giorni dà un promemoria coi bottoni nel gruppo admin, una volta; le richieste agli admin (Saedro, DPE, 10-day, decadimento) scadono dopo 7 giorni, il GM lo sa e i bottoni vecchi non fanno più niente
- loucabot v164: prima della convalida i **quintetti controllati** da un admin; se ne mancano, l'elenco nel gruppo admin e «⚠️ Convalida lo stesso (sconsigliato)». In `/partita` il **punteggio della partita vera** sotto l'avversario (prima la squadra del giocatore), con W o L a partita finita (mockup approvato)
- IPanchinari v47: **`/controllo_quintetto`**, il controllo delle formazioni a carosello (Confermo, Modifico, Salta), escluse le «solo bot»

## v7.43.0a (2026-11-29)

- Controllo di salute (Luca, 29/11): il roster conta gli slot come il resto del bot (il giocatore in DPE e i 10-day non occupano uno slot: niente più «16 giocatori»); i tagli 1x1 gratuiti senza rate non si segnalano; i controlli delle aste leggono una copia del file del bot aste (aprirlo in sola lettura non si poteva: «unable to open database file»)

## v7.43.1 (2026-11-29)

- Trade in voto: al **quinto giorno** un promemoria coi bottoni ✅ Accetto / ❌ Rifiuto ai GM che non hanno ancora votato, con la scadenza (Luca, 29/11); una volta sola per proposta

## v7.43.1a (2026-11-29)

- Prova di ripristino: il backup si ripristina come in docs/RECOVERY.md, senza fermarsi all'errore innocuo `transaction_timeout` (il pg_dump del container è più nuovo del server PostgreSQL) né ai ruoli che non ci sono; ogni altro errore resta 🔴 (Luca, 29/11: la prima prova lo dava per rotto)

## v7.44.0 (2026-11-29)

- loucabot v165: in `/set_valid_status` si può **imporre uno status che gli snapshot non hanno visto** (sano, Out, Doubtful, Questionable, Day-To-Day, Suspension), dopo un avviso; nel registro e nel canale log resta segnato «imposto» (Luca, 29/11)
- MIGRATION: tra le cose a lungo termine, l'aggiornamento di PostgreSQL dalla 16

## v7.44.1 (2026-11-30)

- Controllo di salute: un 10-day si segnala scaduto con la stessa regola del bot. Se alla scadenza c'è una giornata non ancora convalidata, dura fino alla convalida e non è un errore (Luca, 30/11: LJ Cryer segnalato 🔴 a G15 in attesa di convalida)

## v7.44.2 (2026-11-30)

- `/rendimento_carriera` (loucabot v166, klra uguale): nella stessa stagione lo stesso contratto non si riscrive sotto la squadra dopo una trade; la bolla compare di nuovo solo se il contratto cambia (Luca, 30/11)

## v7.44.3 (2026-11-30)

- **`strumenti/top_quintetto.py`** (Luca, 30/11), sola lettura, nel container di loucabot: per ogni GM quante volte gli avversari (A) e la sua squadra (B) hanno avuto il top quintetto invece di perderne un pezzo per infortunio (Out o Doubtful alle 21 e non ha giocato, FADD o no). Le giornate senza infortuni ma con un quintetto diverso non contano

## v7.44.4 (2026-11-30)

- **`strumenti/fortuna_calendario.py`** (Luca, 30/11), sola lettura, nel container di loucabot: le giornate convalidate rigiocate con migliaia di calendari estratti con lo schema del sorteggio e le conference vere, con i punteggi e le panchine vere di ogni squadra (bonus casa, scarto e supplementari come il calcolo). Per squadra: vittorie vere e medie, fortuna del calendario, % playoff e bye, posto medio

## v7.45.0 (2026-11-30)

- loucabot v167: **`/fortuna_calendario`** (Luca, 30/11): le giornate convalidate rigiocate con 2000 calendari estratti con lo schema del sorteggio, con i punteggi e le panchine vere; un'immagine per conference con vittorie vere e medie (fascia 10–90%), fortuna, **in quanti calendari avrebbe vinto meno o di più**, % playoff e bye, posto medio. I conti in `fortuna.py`, gli stessi di `strumenti/fortuna_calendario.py`; resta in memoria finché non cambiano le giornate convalidate

## v7.46.0 (2026-11-30)

- loucabot v168: **`/scenari`** con gli scontri diretti (Luca, 30/11): a pari vittorie contano anche gli scontri diretti già decisi, non solo la Quasi Cup (`scenari._Spareggi`: avulsa provata su ogni gruppo di squadre che può finire a pari e ogni esito degli scontri diretti rimasti; se si arriva alla media resta incerto). Le frasi dicono quale spareggio aperto serve («con X lo scontro diretto del G31», «con Y la media punti»). Prova: 4 leghe a caso, tutti i 4096 finali dell'ultima giornata dentro le certezze

## v7.47.0 (2026-12-01)

- loucabot v169: **`/xpartita`** (Luca, 01/12; mockup approvato): la proiezione della sfida della giornata in corso con gli xFP, il punteggio proiettato, la FADD prevista e la probabilità di vittoria (`xpartita.py`, `partita.dati(…, proiezione=True)`, `partita.typ` con la barra delle probabilità e la filigrana viola). `partita.dati` ora toglie i campi di lavoro delle righe prima del template; klra riavviato perché usa `partita.py`

## v7.47.0a (2026-12-01)

- loucabot v169a: `/xpartita` spiega gli xFP (note e didascalia); `partita.immagine` ridisegna con meno ppi oltre i 2560 px, il limite oltre cui Telegram ricomprime la foto (Luca, 01/12: «esce un po' sgranata»)

## v7.47.1 (2026-12-01)

- **`strumenti/verifica_xpartita.py`** (Luca, 01/12: normale o bootstrap per /xpartita?), sola lettura, nel container di loucabot: forma dei fantapunti di una partita (quante sotto zero e quanto, quantili, code dei residui per giocatore), errore dell'xFP su una partita (media semplice e pesata), prova all'indietro delle sfide previste alla vigilia con la normale di adesso e col bootstrap pesato delle partite vere (Brier, log loss, calibrazione)

## v7.47.2 (2026-12-01)

- **`/prestazione`** (Luca, 01/12: «i bottoni di quale? non scompaiono»): scelto il giocatore (o la partita vicina) dal «Quale?», i bottoni si tolgono («🏀 ⬇️») come in `/player`; le frecce sotto l'immagine restano. Vale per bot principale, loucabot e klra (`shared/prestazione.py`)

## v7.47.3 (2026-12-01)

- IPanchinari v48: in `/controllo_quintetto` il ruolo si può lasciare **vuoto (0 punti)** (Luca, 01/12: giocatore schierato fuori ruolo su Yahoo); il calcolo di loucabot lo conta già 0 con l'avviso «quintetto incompleto»

## v7.47.3a (2026-12-01)

- IPanchinari v48a: il ruolo vuoto (0 punti) anche in `/quintetto_admin`, a righe («PF vuoto», anche con GN) e coi bottoni (solo admin); se la formazione è già controllata da un admin, prima chiede conferma

## v7.47.3b (2026-12-01)

- IPanchinari v48b: `/quintetto_admin` coi bottoni cambia solo il ruolo toccato nella formazione della giornata in corso (prima la ricopiava tutta dal quintetto) e mostra la formazione quando è diversa dal quintetto

## v7.47.4 (2026-12-02)

- loucabot v170: **totali di squadra esatti** (Luca, 02/12): `calcolo.punteggio_squadra` ed `esito` non arrotondano più la somma all'ottavo, che con una media di Basketball-Reference (due decimali) dava un totale sbagliato; `shared/numeri.esatto`. Le giornate già calcolate restano come sono finché non si ricalcolano. klra ha le sue regole e non cambia

## v7.47.5 (2026-12-02)

- **`strumenti/verifica_totali.py`** (Luca, 02/12: le giornate coi totali arrotondati «vanno controllate»), sola lettura, nel container di loucabot: ricalcola col codice di adesso ogni giornata con risultati salvati e segnala le sfide diverse, «arrotondamento» (l'ottavo dei totali, fino a 0,07) o «altro» (dati cambiati dopo il calcolo), e 🔴 se cambia chi vince; alla fine le giornate da ricalcolare

## v7.47.6 (2026-12-02)

- **`strumenti/dettaglio_sfide.py`** (Luca, 02/12: le «altro» di G1-G3, «penso sia roba di FADD»), sola lettura: per le sfide col salvato diverso dal ricalcolo di oggi dice da quale versione del calcolo viene il salvato (o se è stato messo a mano/importato), i titolari di oggi con punti e nota, la FADD di oggi, chi vale proprio la differenza e cosa è cambiato dopo la convalida (tabellini corretti, status decisi, registro)

## v7.47.6a (2026-12-02)

- `strumenti/dettaglio_sfide.py`: le correzioni del registro solo della formazione di quella giornata e di quelle due squadre (prima «G1» prendeva anche G11 e G16), orari di Roma, e per un titolare a 0 «nessun tabellino» cerca tabellini della giornata con lo stesso nome e un altro id ESPN (Luca, 02/12: Anthony Black in G1)

## v7.47.6b (2026-12-02)

- `strumenti/dettaglio_sfide.py`: per un titolare senza tabellini dice anche cosa c'è negli snapshot infortuni di quei giorni (quanti giorni ne hanno, se lui c'è, con che stato e squadra), il primo tabellino dopo la giornata e la squadra ESPN di adesso (Luca, 02/12: in G1 il ricalcolo perde le FADD degli infortunati da inizio stagione, «testiamo bene perché non voglio sorprese con ricalcoli»)

## v7.47.7 (2026-12-02)

- loucabot v171: nei ricalcoli di giornate vecchie la squadra NBA di chi non ha tabellini e non ce l'ha negli snapshot (`db.squadra_alla_data`: roster a ritroso con `nba_movimenti`; `db.prima_squadra_dopo`), così la FADD convalidata resta (G1). Solo chi prima era «squadra sconosciuta» cambia

## v7.48.0 (2026-12-03)

- **`/top_quintetto [SQUADRA]`** in loucabot (v172) e nel bot principale (in privato), `shared/top_quintetto.py` + `.typ` (Luca, 03/12): i 5 migliori per fantamedia bref, uno per ruolo, tra chi ha giocato almeno il 20% delle partite delle sue squadre NBA (a ritroso coi movimenti, per chi ha cambiato squadra); esclusi sotto soglia

## v7.48.1 (2026-12-03)

- loucabot v173: la sentinella di Telegram riprova prima di dire giù e misura la durata vera (prima ogni intoppo risultava «5 min», il passo del controllo); le interruzioni brevi senza job da rifare non vanno più nel canale di log
- **`strumenti/modello_xfp.py`** (Luca, 03/12: un modello allenato per gli xFP?), esperimento in sola lettura: ridge su 11 variabili, prova a finestra che cresce contro media della stagione e media pesata, anche sui giocatori cambiati, e quanto conta ogni variabile

## v7.49.0 (2026-12-03)

- **Telegram giù col bot acceso anche nel principale, nel bot aste e in IPanchinari** (Luca, 03/12: «perché solo louca ha quel controllo? non dovevano averlo tutti?»): `shared/sentinella.py`, la sentinella di loucabot in una classe (riprova prima di dire giù, durata vera, interruzioni brevi solo nel log del container). I job giornalieri del principale (Cam Thomas, backup, promemoria e report dei ruoli, report watchlist e posizioni, salute, scadenza diritti) e il controllo del cap stagionale del bot aste, se finiscono con Telegram giù, si rifanno al ritorno e all'avvio (`job_eseguiti`). Bot aste v87, IPanchinari v49

## v7.49.1 (2026-12-03)

- **`strumenti/sinergie.py`** (Luca, 03/12: i compagni Out, «se si riesce a notare determinate sinergie ma deve essere precisa»), esperimento in sola lettura: quanto cambia X quando manca proprio Y (assenze dai tabellini, almeno 4 partite senza, ristretta verso 0 e solo se almeno 2 volte il suo errore); prova onesta con le sole partite prima, e l'elenco delle sinergie chiare. Secondo giro (solo assenze vere di giocatori della rotazione, soglia 3 volte l'errore): nessuna coppia regge
- **`strumenti/correzione_assenze.py`** (Luca, 03/12), esperimento in sola lettura: correzione generica alla media pesata quando manca uno della rotazione (per quanti mancano, per le loro medie, in proporzione al peso del giocatore), stimata sulle settimane prima

## v7.50.0 (2026-12-03)

- loucabot v174: **`/xpartita` coi compagni Out** (Luca, 03/12): +b a partita per ogni compagno della rotazione assente di recente, b dinamico stimato ogni giorno sui dati (`xpartita.compagni_out`, `b_assente`). Prima tre esperimenti in sola lettura: modello ridge (non vale la complessità), sinergie per coppia (nessuna regge con criteri seri), correzione generica (la A10 toglie la distorsione); `strumenti/correzione_assenze.py` stampa anche il b del giorno

## v7.50.1 (2026-12-03)

- **`strumenti/calibra_probabilita.py`** (Luca, 03/12: le probabilità di vittoria di `/xpartita` si possono migliorare? «vai con lo script in solitaria ma vedendo tutta la logica dell'engine»), esperimento in sola lettura col motore vero (`xpartita.xfp`, `squadra`, `probabilita`, `b_assente`) sui dati com'erano alla vigilia: titolari Out alla vigilia che poi hanno giocato (per partite dopo il giorno del report), varianti (deviazione per k, senza infortuni, B: l'Out salta solo il giorno del report, C: l'Out rientra con la quota dei dati, stimata senza la giornata prevista, e C con k; il metodo: quota di rientro dei titolari del fanta Out alla vigilia delle giornate prima, con Laplace, e k dalla dispersione degli errori standardizzati dei giocatori schierati (su tutta la NBA venivano quota 18-26% e k 5-8: infortuni lunghi e giocatori da pochi minuti), ricalcolati alla vigilia coi soli dati di prima, e la tabella giornata per giornata contro /xpartita di adesso), ricalibrazione a due parametri stimata senza la giornata prevista, calibrazione per fascia con intervallo al 95%. Il bot non cambia

## v7.51.0 (2026-12-03)

- loucabot v175: **`/xpartita` con gli Out che possono rientrare e probabilità meno sicure** (Luca, 03/12, dopo `strumenti/calibra_probabilita.py`): l'Out salta le partite fino al giorno del report e gioca quelle dopo con la quota di rientro, se no FADD; deviazione per k. Quota e k ricalcolati ogni giorno (`xpartita.stime`). Sulle sfide dalla 3ª alla 16ª, com'erano alla vigilia: Brier 0,1936 → 0,1855. Lo script confronta v7.50 e v7.51 giornata per giornata

## v7.52.0 (2026-12-06)

- **`/giocatori`: filtri sul draft del fantabasket e più informazioni** (Luca, 06/12; mockup approvato), qui, in loucabot v176 e in klra v21 (codice comune): `pick:1-15`, `pick:10-`, `pick:20+` (la scelta al draft) e `draft:2025`, `draft:2024+`, `draft:2023-` (l'anno), per i rookie, i diritti e chi è stato scelto e ha già il contratto normale (che non rientra in `rookie`). Nell'immagine i minuti a partita accanto alle partite, le ultime 5 sotto, il draft sotto il contratto e 👁 accanto a chi è nella tua watchlist (in privato); nel file .md le colonne Min e Draft. In `/giocatori_build` 🎯 Pick al draft e 🗓 Anno del draft

## v8.0.0 (2026-12-06)

### Nuovo servizio: QF Games (`fantabasket-giochi`, v1)
- Il bot dei giochi dei GM: menu dei giochi, scheda per gioco con modalità e record, classifiche per gioco e modalità.
- Primo gioco **Higher or lower**: attuale (fantamedia della stagione) e storica (picco e media in carriera, Basketball-Reference dal 1979-80, top N per epoca); serie, record, pari = giusto; una partita aperta per GM, anche nel gruppo coi bottoni solo suoi.
- Soglie dei giochi cambiabili dal dev (`/dev_giochi`, `/dev_giochi_imposta`).
- `docker-compose.yml`: servizio `giochi` e secret `bot_token_giochi`. Prova `giochi_hol`.

## v8.0.1 (2026-12-06)

- **/start nei gruppi** (Luca, 06/12): `/start` senza `@nomebot` nel gruppo della lega (e negli altri gruppi e canali, gruppo admin compreso) non lo prende più nessun bot, che prima rispondevano tutti insieme; `/start@nomebot` risponde solo quel bot, in privato tutto come prima (`shared/solo_gruppo_admin.py`, tutti i bot). Prova `solo_gruppo_admin` anche su QF Games.

## v8.1.0 (2026-12-06)

- **QF Games v2: 1 contro 1** (Luca, 06/12), solo nel gruppo, dalla scheda del gioco («⚔️ 1 contro 1» accanto alla modalità): sfida aperta (il primo GM che accetta, 10 minuti), una card sola in tempo reale con gli stessi giocatori, 60 secondi a round col conto alla rovescia, avanti quando hanno risposto tutti e due, uno solo giusto vince, tutti e due sbagliati pari; la serie conta per il record; vinte-perse-pari in `/classifica_giochi` (`fantabasket-giochi/sfide.py`, tabella `giochi_sfide`). Prova `giochi_sfide`.

## v8.1.1 (2026-12-06)

- **QF Games v3**: nel gruppo Telegram frena oltre circa 20 modifiche al minuto (RetryAfter): la partita di un GM restava ferma con la risposta salvata e la card no. Ora cooldown di 4 secondi per gruppo (da solo il tocco di troppo non conta, nelle sfide gli aggiornamenti aspettano il turno, il conto alla rovescia salta un giro), in privato nessun limite; e se Telegram frena lo stesso si aspetta e si riprova.

## v8.1.2 (2026-12-06)

- **QF Games v4**: nella partita da solo si vede chi sta giocando, nella card (accanto a serie e record) e nella didascalia: nel gruppo non ci si confonde più tra le partite di più GM.

## v8.1.3 (2026-12-06)

- **QF Games v5**: le sfide 1 contro 1 riprendono dopo un riavvio del bot (deploy, crash, server) invece di annullarsi, col round allungato del tempo da spento; il nome di chi gioca da solo più grande nella card.

## v8.2.0 (2026-12-06)

- **QF Games v6: nuovo gioco 🕵️ Indovina il /player** (`fantabasket-giochi/giochi/player.py`, `player.typ`): la scheda di /player coperta, 13 indizi a tempo (8 poi 15 secondi), si scrive il nome in chat, da 40 a 1 punto, 3 tentativi; nel gruppo una partita alla volta (serve la privacy del bot disattivata, o il bot amministratore). Prova `giochi_player`.

## v8.3.0 (2026-12-06)

- **QF Games v7**: Higher or lower storica senza la stagione in corso; `/classifica_giochi` con una riga vuota tra le classifiche e divisa in più messaggi se troppo lunga.
- **Tutto configurabile, in un file solo**: `config/giochi/giochi.json` (fuori dal repo; esempio `fantabasket-giochi/giochi.json.esempio`), a mano o con `/dev_giochi_imposta` che ci scrive. `docker-compose.yml`: `./config/giochi` montata in scrittura solo per `giochi`. `deploy.sh`: crea `config/giochi/` (col tuo utente), ci sposta un eventuale `config/giochi.json`, controlla anche quel JSON.
- **Indovina il /player**: quattro livelli (facile fantamedia 20+, medio 14+, difficile 10+, impossibile tutti; soglie nel file); una partita sono 3 giocatori, una card ciascuno, punti sommati; **1 contro 1** al meglio di 1/3/5 (vince la card chi indovina per primo, le card che nessuno indovina non contano).

## v8.3.1 (2026-12-07)

- **`/team_diff` solo dal 26/07/2026** (Luca, 07/12: «dal 26 per evitare casini»; il 25/07 il bot nasce con la migrazione dei roster, che non sono movimenti veri): con una data prima il comando si rifiuta e lo dice; senza date l'ultima settimana non parte mai prima di quel giorno. Esempi nel codice con date del 2026. Anche su loucabot (v177). Prova `team_diff`.

## v8.3.2 (2026-12-07)

- **QF Games v8**: Indovina il /player risponde a ogni tentativo (sbagliato coi tentativi rimasti, già provato, giusto coi punti; nella sfida di chi è la card).

## v8.3.3 (2026-12-07)

- **QF Games v9**: Indovina il /player, a fine partita e a fine sfida un messaggio conclusivo in fondo alla chat (punti o risultato, coi bottoni per rigiocare).
- Prova `cam_thomas`: conta solo gli avvisi Cam Thomas (il lunedì il job può chiedere anche la deadline NBA mancante, un altro messaggio: la prova falliva solo di lunedì).

## v8.3.4 (2026-12-07)

- **`/set_posizioni_eleggibili` con le posizioni separate da spazi** (Luca, 07/12): prendeva solo l'ultima parola, così «Ajay Mitchell PG, SG, SF» diventava solo SF (e «PG, SG,» finiva nel nome, trovato lo stesso). Ora le posizioni sono tutte le ultime parole fatte di posizioni: `PG,SG,SF`, `PG, SG, SF`, `PG SG SF`, `PG/SG/SF`. Anche le posizioni importate accettano spazi e barre. Prova `quale_pagine`.

## v8.3.5 (2026-12-07)

- **`/set_posizioni_eleggibili` controlla subito il ruolo** (Luca, 07/12): se il ruolo del giocatore non è tra le posizioni nuove lo dice nella risposta («⚠️ Il suo ruolo SG non è tra le posizioni nuove: controlla»), invece di aspettare il giro della salute del database (stesso controllo, Saedro e cambi forzati esclusi). Prova `salute`.
- **QF Games v10**: Indovina il /player accetta errori di battitura anche su una parola sola (prima lettera giusta, soglie per lunghezza in `player.fuzzy`).

## v8.3.6 (2026-12-07)

- **QF Games v11**: Indovina il /player conta gli errori di battitura (anche due lettere scambiate: «Dosomnu» → Dosunmu; da 5 lettere 1 errore, da 7 2, da 10 3); `/guida` coi valori in vigore delle impostazioni.

## v8.3.7 (2026-12-07)

- **QF Games v12**: Indovina il /player più tollerante coi nomi (suono, errori di battitura anche sul suono, somiglianza, inizio della parola; tutto nel file `config/giochi/giochi.json`); archivio delle mosse di tutti i giochi (tabella `giochi_mosse`).

## v8.3.8 (2026-12-07)

- **QF Games v13**: Higher or lower nel gruppo una partita alla volta, da solo o sfida (una partita ferma da 2 minuti non blocca); Indovina il /player, l'inizio della parola da 5 lettere.

## v8.3.9 (2026-12-07)

- **QF Games v14**: nel gruppo una partita alla volta di qualsiasi gioco, da solo o sfida (le partite morte si sbloccano coi loro tempi).

## v8.4.0 (2026-12-07)

- **QF Games v15**: Higher or lower senza «➡️ Avanti»: se indovini si passa subito alla domanda dopo, con la fascia verde della risposta di prima.

## v8.5.0 (2026-12-07)

- Contiene anche la v8.4.0 (si installa direttamente sopra la v8.3.9).
- **QF Games v16**: Indovina il /player a 8 step (indizi accorpati, punti e tempi nuovi) e livelli 22/17/12; Higher or lower con ⏸️ Pausa nel gruppo.

## v8.5.0a (2026-12-07)

Rifacimento dello zip della v8.5.0 (le lettere: correzioni allo stesso rilascio prima di passare alla versione dopo): le modifiche dalla v8.3.8, quindi contiene anche la v8.3.9 e la v8.4.0. Il codice è lo stesso della v8.5.0.

## v8.5.1 (2026-12-07)

- **L'ottavo solo nei punteggi** (Luca, 07/12): `/player`, `/giocatori`, `/rendimento`, la classifica (media delle squadre) e QF Games con le medie esatte, a due decimali; all'ottavo restano solo i punteggi della giornata, la media di chi gioca più volte, la media presa nel calcolo e `/xpartita`. loucabot v178, klra v22 (anche i totali esatti, come loucabot), QF Games v17.

## v8.6.0 (2026-12-07)

- **QF Games v18**: `/admin_partite`, lo storico delle partite per gli admin (PDF, o l'immagine di una partita dal suo ID); ID delle partite e delle sfide (H-, I-, SH-, SI-); archivio delle mosse più ricco; classifica delle sfide a punti (3-1-0); fix del riconoscimento dei nomi («Ammazzafi» non è Maxey). Contiene anche la v8.5.1 (si installa sopra la v8.5.0a).

## v8.6.1 (2026-12-07)

- **QF Games v19**: `/admin_partite` anche nel gruppo della lega, solo per gli admin.

## v8.7.0 (2026-12-08)

- **Le aste su PostgreSQL** (bot aste v88): il bot aste importa da solo il suo `aste.db` al primo avvio e da lì usa il database principale. Il bot principale legge le aste da Postgres (backup, `/salute`, il 10-day con un'asta in corso; dal file finché il bot aste non è passato); nel backup `db/aste.db` c'è ancora, ricreato da Postgres. `docs/RECOVERY.md` 3.4 per i backup vecchi. Simulazione in `tests/aste/migrazione_pg.py` e `tests/main/aste_pg_main.py`.

## v8.7.1 (2026-12-08)

- **Le aste su PostgreSQL, seconda prova** (bot aste v89). La v8.7.0 non è partita sul server: nel file c'erano un'offerta e quattro «segui» di aste cancellate a mano a luglio (SQLite non controllava i riferimenti, Postgres sì); l'import si è annullato da solo e non ha lasciato niente. Ora le righe di aste che non esistono più non si importano e vanno nel log una per una; i numeri scritti nel file come testo o decimali diventano interi (se non sono numeri, l'import si ferma prima). **Prova generale sui dati veri prima del deploy**: `docker compose exec -T bot-aste-beta python3 - < shared/aste_sqlite.py` importa in una transazione, ricrea il file da Postgres, confronta e annulla.

## v8.7.2 (2026-12-08)

- **La prova generale delle aste** (`shared/aste_sqlite.py`): sul server diceva «andata e ritorno diversi in aste_watch» per un errore suo, non dei dati: confrontava i «segui» del file nell'ordine in cui erano stati messi con quelli da Postgres in ordine di asta e GM. Ora confronta per chiave. L'import vero non confrontava così e non cambia. Per il resto è la v8.7.1.

## v8.8.0 (2026-12-08)

- **Ospiti** (Luca, 08/12): persone non GM che possono giocare a QF Games e usare le viste di loucabot. In globals.json (`ospiti`); dal dev con /dev_ospiti, /dev_ospite_aggiungi, /dev_ospite_togli o col bottone 👤 Ospite di una richiesta di accesso. Il bot principale, il bot aste, IPanchinari e klra restano solo per i GM.
- **QF Games v20**: /stats_giochi, ospiti, /admin_partite con aiuto, ricerca di /roster, `giocatore:` e Δ; fix della cache dei giocatori (ricaricata coi tabellini nuovi, non all'1 di notte). loucabot v179.

## v8.8.1 (2026-12-08)

- **QF Games v21**: `/admin_partite` senza il tetto delle 300 partite (più PDF oltre le 1000) e con le negazioni (`-SQUADRA`, `-gioco:`, `-giocatore:`, `-sfide`); 📋 Recap a fine partita, l'immagine della partita per chi ha giocato. Contiene anche la v8.8.0 (si installa sopra la v8.7.0).

## v8.8.2 (2026-12-08)

- Le v8.8.0 e v8.8.1 in un rilascio solo, sopra la v8.7.1 (la v8.8.1 chiedeva la v8.7.0, che non è partita): ospiti, `/stats_giochi`, `/admin_partite` con aiuto, ricerca di /roster, `giocatore:`, Δ, negazioni e senza tetto, 📋 Recap a fine partita, fix della cache dei giocatori.

## v8.8.3 (2026-12-08)

- La v8.8.2 sopra la v8.7.2 (invece della v8.7.1): stesso contenuto.

## v8.8.4 (2026-12-08)

- **Controllo di salute delle aste** (Luca, 08/12: «comandi di controllo database riferiti anche alle aste ora che è tutto sullo stesso»): in `/dev_salute` e nel job notturno, con le aste incrociate coi contratti in SQL. 🔴 asta FA in corso su chi ha già un contratto, due aste in corso sullo stesso giocatore, offerta in testa diversa dall'ultima o offerte che scendono, firma senza il contratto corrispondente (importo e anni) o diversa dalla firma del bot aste, squadre che non esistono, contatore degli id indietro; 🟡 chiusa da più di 24 ore senza gli anni, pareggio da più di 2 giorni, giocatore non riconosciuto, squadra in testa ad aste oltre il cap libero, «segui» di chi non è più nella lega.

## v8.8.5 (2026-12-08)

- **Controllo di salute delle aste, RFA** (Luca, 08/12: «questi sono gli RFA di quest'estate»): in un'RFA pareggiata firma la squadra proprietaria, non chi aveva l'offerta più alta, e le aste dell'estate non hanno la squadra della firma (`team_firma`): non è più un 🔴. Una firma con una terza squadra lo resta.

## v8.8.6 (2026-12-08)

- **QF Games v22**: in Higher or lower, se la rete salta la card si riaggiorna da sola o al tocco di un bottone qualsiasi, e un bottone vecchio non risponde più a una domanda non vista.

## v8.8.7 (2026-12-08)

- **QF Games v23**: il tempo giocato di `/stats_giochi` non conta più le partite lasciate aperte e chiuse ore dopo, né i momenti fermi su una domanda (al massimo 2 minuti tra una mossa e l'altra).

## v8.9.0a (2026-12-08)

La stessa v8.9.0, in un solo zip con tutto quello che c'è dalla v8.8.5 (v8.8.6, v8.8.7 e v8.9.0).

- **Admin della lega dal bot** (Luca, 08/12): `/dev_admin`, `/dev_admin_aggiungi CHI`, `/dev_admin_togli CHI` (CHI: id, squadra o GM come in /roster; squadra con due GM: si sceglie quale), solo il dev, con la conferma. Lo dice nel gruppo admin, nel canale principale e alla persona in privato. I permessi valgono subito in tutti i bot; il menu del bot principale si aggiorna subito, quello degli altri bot una volta al giorno o al riavvio. Il dev non si toglie.
- **QF Games v24**: i GM doppi della stessa squadra contano per persona (classifiche, sfide, /stats_giochi), con «Squadra (Nome)» quando giocano tutti e due; non si sfidano tra loro.
- Bot aste v90, loucabot v180, IPanchinari v50: il menu da admin una volta al giorno.

## v8.10.0 (2026-12-09)

- **QF Games v25 · Higher or lower, due modalità nuove** (Luca, 09/12): **prime** (la media migliore su 6 stagioni consecutive, tra chi ha almeno 10 stagioni) e **media di un anno** (si sceglie la stagione; classifica unica col migliore di ognuno e la stagione accanto, `/classifica_hol_anno` per quella di una stagione). In `/admin_partite` la durata di ogni partita in alto a destra.
- **Annuncio del rilascio sul canale log** (Luca, 08/12): al primo avvio dopo il deploy il bot principale manda la voce del CHANGELOG e, a parte, il messaggio per i GM da inoltrare.

📣 Per i GM:
> 🎮 **QF Games · Higher or lower, due modalità nuove**
> • **Storica · prime**: la media migliore su 6 stagioni di fila, tra chi ha giocato almeno 10 stagioni.
> • **Storica · media di un anno**: scegli tu la stagione (o 🎲 a caso) e si gioca sulla fantamedia di quell'anno. In classifica il tuo record migliore con la stagione accanto; la classifica di una stagione con /classifica_hol_anno 2015-16.
> Anche nel 1 contro 1. /hol per giocare.

## v8.10.1 (2026-12-10)

- **Fix: «❌ Annulla» di /dev_admin_aggiungi e /dev_admin_togli** (Luca, 10/12: «qui sotto annulla non funziona»): i bottoni usavano lo stesso prefisso del pannello admin (`adm:`), e il pannello si prendeva «Annulla». Ora sono `adml:`, e una prova controlla che nessun altro handler del bot prenda quei bottoni.

## v8.11.0b (2026-12-10)

- **`/genealogia_gm`** (Luca, 10/12): i GM di ogni franchigia, dal primo a quello di oggi, in un'immagine; `/genealogia_gm SQUADRA` con le date. Si aggiorna da sola a ogni `/riassegna`; il dev la carica con `/dev_genealogia_importa` (i nomi stanno solo nel database). **Dati del bot e dati importati, sempre distinti** (Luca, 10/12): quello che arriva da fuori (la genealogia di prima del bot, poi draft, calendari, playoff e trofei degli anni passati) sta in uno schema a parte, `storico`; i passaggi di GM registrati dal bot stanno con i dati del bot. `/genealogia_gm` li mette in fila e fa vedere cosa viene dall'archivio.
- **Playoff (loucabot v181)**: alla conferma del tabellone il dump degli spareggi, «Risoluzione tie-break», nel gruppo admin e sul canale (rich message di Telegram, più il file .md agli admin); `/set_seed` anche dopo il blocco, con la conferma di un admin e prima della P1.
- **QF Games v26**: utente PostgreSQL suo, che scrive solo le tabelle dei giochi e legge il resto. La password la crea il deploy.
- **RECOVERY**: la sezione «minimo vitale», cosa far ripartire per primo se il server cade.
- Comprende la v8.10.1 (il bottone Annulla di /dev_admin_aggiungi e /dev_admin_togli).

📣 Per i GM:
> 🌳 **Nuovo: /genealogia_gm** nel bot principale: chi ha guidato ogni franchigia, dal primo GM a quello di oggi. Con /genealogia_gm SQUADRA la storia di una squadra.
> 🏆 A fine regular season, con il tabellone dei playoff, arriva sul canale anche la **risoluzione degli spareggi**: per ogni pari record, scontri diretti, media punti e chi va avanti.

## v8.12.0 (2026-12-11)

- **Ripristino in un comando** (Luca, 11/12: «mi sembrano troppi step»): `bash scripts/ripristina.sh BACKUP.zip` su Linux e Mac, `scripts\ripristina.cmd BACKUP.zip` su Windows (script gemello in PowerShell, basta Docker Desktop). Apre il backup, decifra i secrets con la passphrase, ricrea e carica il database, rifà gli utenti di klra e QF Games, avvia i servizi e controlla che siano accesi. Prima di toccare qualunque cosa chiede a Telegram se i bot sono ancora accesi da un'altra parte (un altro bot con lo stesso token fa rispondere «409 Conflict») e in quel caso si ferma. `--minimo` fa ripartire solo l'indispensabile; `--emergenza` è per quando il dev non c'è e manca la passphrase: chiede i token dei bot nuovi e l'ID di chi fa il ripristino. docs/RECOVERY.md riscritta intorno allo script; i passi a mano restano per quando si ferma.

## v8.12.1 (2026-12-11)

- RECOVERY.md: l'indirizzo del repo per `git clone` scritto per intero (Luca, 11/12), con la nota sul repo privato.
- Ripristino, ultime prove: per il bot aste `/offri` (le aste aperte); `/aste` non esiste.

## v8.12.2 (2026-12-11)

- **loucabot v182**: `/notte` fuori giornata dice che non c'è una giornata in corso (niente panchina, i punti non contano); `strumenti/quote_giocatori.py`, il primo passo delle Fantaschedine: quale metodo dà le quote più giuste per l'over/under dei fantapunti di un giocatore (sola lettura).

## v8.13.0 (2026-12-11)

- **🎟 Fantaschedine** (QF Games v27, loucabot v183): scommesse coi fantasoldi sulle partite del fanta e sull'over/under dei giocatori, con quote fatte da loucabot sul motore di /xpartita, pagamenti automatici, classifiche e il banco; prove automatiche del 1° del mese sul canale log (quote e /xpartita). Numeri e affidabilità: `fantabasket-giochi/docs/fantaschedine.md`.

📣 Per i GM:
> 🎟 **Arrivano le Fantaschedine!** Sul bot dei giochi (/fantaschedine) si scommette coi **fantasoldi** sulle partite del fanta e sui fantapunti dei giocatori. Niente soldi veri: si gioca per la classifica.
> • 100 fantasoldi a inizio regular season e 100 ogni mese
> • partite: 1 o 2, con le probabilità di /xpartita; giocatori: over/under dei fantapunti di stanotte, i 3 titolari migliori di ogni quintetto
> • schedine fino a 8 eventi, puntata da 1 a 50; sulla tua partita solo i giocatori dell'avversario
> • quote ogni mattina nel gruppo; chiuso durante le partite NBA; si paga da solo (giocatori alle 20 del giorno dopo, partite alla convalida)
> Regole complete: /guida_schedine

## v8.13.1 (2026-12-11)

- **🎟 Fantaschedine** (QF Games v28, loucabot v184): bottoni con ✅ e la lettera dell'evento, 🔒 su quello che non si può aggiungere, il messaggio che si aggiorna a ogni tocco, schedina a lettere; dal gruppo il bottone apre la chat privata; margine sulla vincita invece che sulla probabilità (le favorite non scendono più a 1,01).

📣 Per i GM:
> 🎟 **Fantaschedine, più chiare**
> • tocchi una quota e il messaggio si aggiorna: ✅ con la lettera dell'evento (A, B, C…), ritocchi per toglierla
> • 🔒 su quello che non puoi aggiungere: toccalo e il bot ti dice perché
> • in fondo vedi sempre quanti eventi hai e la quota totale
> • dal menu nel gruppo, 🎟 Fantaschedine ti porta in privato col bot
> • quote nuove sulle favorite: il banco tiene una parte della vincita, quindi una favorita al 94% paga 1,06 e non più 1,01; alla pari non cambia niente (1,90 le partite, 1,82 i giocatori)

## v8.14.0 (2026-12-11)

- **🎟 Fantaschedine** (QF Games v29, loucabot v185): i giocatori di tutte le notti della giornata, non solo della prossima; tutto si paga alla convalida della giornata; puntata massima al 25% del saldo quando supera 50.

📣 Per i GM:
> 🎟 **Fantaschedine: tutta la giornata**
> • l'over/under dei giocatori c'è per **ogni notte della giornata**: scegli tu la notte, e tra una notte e l'altra ti giochi chi non ha ancora giocato
> • si paga tutto **a fine giornata**, alla convalida; finita la notte di un giocatore vedi già vinto o perso, provvisorio
> • puntata massima: 50, oppure il 25% del tuo saldo se è di più

## v8.15.0 (2026-12-11)

- **🎟 Fantaschedine** (QF Games v30, loucabot v186): il biglietto della schedina in Typst (in privato, da Le mie e nel gruppo per le vincenti), pagina dei giocatori con le notti in cima e i nomi numerati, linee sempre a ,5, `/puntata` che mostra la schedina.

📣 Per i GM:
> 🎟 **Fantaschedine col biglietto**
> • quando giochi una schedina arriva il biglietto, e da 🧾 Le mie lo rivedi aggiornato (🖼)
> • le schedine vincenti escono nel gruppo come biglietto
> • giocatori: le notti in cima, i nomi nel testo e sui bottoni «1 Over / 1 Under», niente più quote tagliate
> • linee sempre a ,5: niente più 28,0

## v8.16.0 (2026-12-11)

- **🎰 Totofantabasket** (QF Games v31): indovina le 12 partite della giornata, montepremi comune con jackpot, promemoria in privato (`/promemoria`).

📣 Per i GM:
> 🎰 **Arriva il Totofantabasket!** Sul bot dei giochi (/totofantabasket) fai la colonna delle 12 partite della giornata: 1 o 2, anche per la tua.
> • 5 fantasoldi a colonna (dal saldo delle Fantaschedine), fino a 10 colonne; si gioca fino alla prima palla a due
> • tutto va ai vincitori: 50% a chi fa 12, 30% a chi fa 11, 20% a chi fa 10; se nessuno prende una fascia, passa alla giornata dopo (jackpot)
> • si paga alla convalida; la mattina della giornata ti arriva un promemoria se non hai ancora giocato (/promemoria totofantabasket no per spegnerlo)
> Regole: /guida_toto

## v8.17.0 (2026-12-11)

- **Grafiche delle Fantaschedine e del Totofantabasket** (QF Games v32): classifiche col podio, quote nel gruppo come immagine, banco, colonne, apertura ed esito del Totofantabasket.

📣 Per i GM:
> 🖼 **Fantaschedine e Totofantabasket con le grafiche**
> • le quote delle partite nel gruppo sono un'immagine, che si aggiorna da sola
> • classifiche col podio e il banco con le barre (/classifica_schedine, /banco_schedine, o 🖼 nei menu)
> • Totofantabasket: la tua colonna come immagine, verde e rossa dopo la convalida; nel gruppo jackpot ed esito

## v8.18.0 (2026-12-11)

- **🎟 Fantaschedine** (QF Games v33): nel gruppo un riepilogo della giornata alla convalida al posto di un'immagine per ogni schedina vincente; chi vince lo sa in privato col biglietto.

📣 Per i GM:
> 🎉 **Fantaschedine: il riepilogo della giornata**
> • alla convalida nel gruppo arriva un'immagine sola con tutte le schedine vincenti, la vincita più grossa e la quota più alta presa
> • se vinci, il bot ti manda in privato il tuo biglietto «vinta»

## v8.19.0 (2026-12-11)

- **🎰 Totofantabasket** (QF Games v34): 50 fantasoldi fissi a giornata in più al premio del 12; guide delle Fantaschedine col margine detto in modo più chiaro.

📣 Per i GM:
> 🎰 **Totofantabasket: 50 fantasoldi in più al 12, ogni giornata**
> Oltre a quello che si gioca, il bot mette 50 fantasoldi nel premio del 12. Se nessuno lo prende, restano lì e il jackpot cresce.

## v8.19.1 (2026-12-11)

- **🎰 Totofantabasket** (QF Games v35): i 50 fantasoldi fissi del bot vanno nel montepremi e si dividono tra 12, 11 e 10.

📣 Per i GM:
> 🎰 **Totofantabasket**: i 50 fantasoldi che il bot aggiunge ogni giornata vanno nel montepremi e si dividono come il resto: 25 al 12, 15 all'11, 10 al 10.

## v8.19.2 (2026-12-11)

- **MIGRATION, «Da fare» rivisto** (Luca, 11/12: «Playoff è fatto in teoria, anche il draft, le azioni annullabili pure»): la sezione 11 controllata voce per voce sul codice e sui changelog. In 11 solo quello che manca davvero (report di fine regular season, Fantaschedine e Totofantabasket nei playoff, chi è fuori dai playoff, albo d'oro, quello che aspetta Luca, la prova vera dell'offseason, le idee aperte e il futuro lontano); le voci fatte, con le decisioni che spiegano come funzionano (playoff, draft, lottery, sanzioni, azioni annullabili, scenari, tanking, cambio di stagione…), in 11b.

## v8.20.0 (2026-12-11)

- **QF Games v36**: il report della salute dei giochi ogni sera alle 19:30 sul canale log, con l'immagine della settimana la domenica, e i contatori dei problemi tecnici.

## v8.21.0 (2026-12-12)

- **🎟 Fantaschedine** (QF Games v37, loucabot v187): si gioca solo prima che inizi la giornata, fino alla prima palla a due; nel gruppo le quote una volta a giornata e il riepilogo alla convalida.

📣 Per i GM:
> 🎟 **Fantaschedine: si gioca prima che inizi la giornata**
> • schedine aperte dalla convalida della giornata prima fino alla **prima palla a due**: il bot ti dice ovunque fino a quando
> • i giocatori di tutte le notti si scelgono prima; a giornata in corso è tutto chiuso
> • nel gruppo le quote una volta a giornata e il riepilogo alla convalida, niente altro

## v8.22.0 (2026-12-12)

- **QF Games v38**: comandi admin di Fantaschedine e Totofantabasket (vedere le giocate della giornata, giocare per un GM, annullare con rimborso).

📣 Per i GM:
> 🛂 **Fantaschedine e Totofantabasket**: se non riesci a giocare, un admin può giocare per te (col tuo saldo) o annullare una giocata prima che inizi la giornata. Ogni volta il bot ti avvisa in privato.

## v8.22.1 (2026-12-12)

- **QF Games v39**: le quote e il file dei giocatori delle Fantaschedine escono nel gruppo una volta sola a giornata, anche se la modifica dell'immagine non riesce.

## v8.22.1a (2026-12-12)

- **Deploy**: la versione installata si legge anche dall'ultimo commit di un deploy, non solo dal CHANGELOG, così uno zip con la lettera (come la v8.22.0a, che non ha una sezione sua) conta come installato e lo zip dopo non si ferma con «è installata la v8.22.0». Stesso contenuto della v8.22.1.

## v8.24.0 (2026-12-12)

- **Prove più severe, dal mutation testing** (Luca, 12/12): introdotti uno alla volta piccoli errori in `shared/cap.py` e in `calcolo.py` di loucabot, le prove ne lasciavano passare circa la metà. Due prove nuove: `cap_funzioni` (anni residui, tabella dei RFA, peso sul cap, Cam Thomas exception, peso nelle trade) e `louca_calcolo_regole` (esito con scarto esatto, supplementari e panchine corte, FADD, quando un titolare è sostituibile, punteggio di chi è a media o rinviato o deciso da un admin, la squadra di chi non ha tabellini, abbinamento dei nomi ESPN). Ora le prove si accorgono del 91% degli errori in cap e del 97% in calcolo; quelli che restano non cambiano davvero il risultato. Nessun bot cambia.

## v8.25.0 (2026-12-14)

- **Media solo per chi non è Out** (loucabot v188, Luca 14/12): nelle squadre NBA a media o con la partita rinviata prende 0 solo chi è Out o squalificato in tutti i giorni della giornata; Day-To-Day, Questionable e Doubtful prendono la media (prima bastava uno stato diverso da Probable). La FADD non cambia. Le giornate già convalidate restano come sono.
- **Proposta agli admin**: nuova sezione «📈 Out a media», gli schierati (titolari, panchinari, chi è uscito con la FADD) a 0 perché Out in una squadra a media, da controllare a fine giornata.
- **Mutation testing salvato** in `strumenti/mutanti/`, con come è stato eseguito e cosa ha trovato; non gira a ogni rilascio.

📣 Per i GM:
> 📈 **Squadre a media: perde la media solo chi è Out**
> • se la tua squadra NBA non gioca nella giornata (o ha la partita rinviata), i tuoi giocatori prendono la media anche se sono Day-To-Day, Questionable o Doubtful
> • prende 0 solo chi è Out o squalificato per tutta la giornata
> • la FADD non cambia

## v8.26.0 (2026-12-14)

- **QF Games v40, `/admin_giocate` in immagini** (Luca 14/12, mockup approvato): il riepilogo della giornata con un bottone per persona; la persona con le schedine come biglietti e le colonne affiancate; ❌ per annullare con conferma e 🛂 per giocare per lui direttamente dai bottoni; le giocate fatte da un admin sono segnate con 🛂. Solo per gli admin: per i GM non cambia niente.

## v8.27.0 (2026-12-15)

- **Fantaschedine, ricarica ogni mezzo mese** (QF Games v41, Luca 15/12): 200 fantasoldi a ogni GM e ospite il 1° e il 15 del mese alle 10:20, anche a chi non gioca (prima 100 al mese, al primo uso).

📣 Per i GM:
> 🎟 **Fantaschedine: più fantasoldi**
> • da oggi la ricarica è di **200** fantasoldi, il **1° e il 15** di ogni mese alle 10:20
> • arriva a tutti, anche a chi non ha ancora giocato

## v8.28.0 (2026-12-15)

- **QF Games v42, `/dev_fantasoldi`** (Luca 15/12): il Dev dà o toglie fantasoldi a una persona o a tutti, con un motivo; conta come una ricarica (non nel guadagno delle classifiche); la persona lo sa in privato, il canale log anche.

## v8.29.0 (2026-12-15)

- **Rete verso Telegram più robusta, in tutti i bot** (`shared/rete_telegram.py`, Luca 15/12: «se gestiamo al meglio gli httpx error e i timeout sarebbe top»): gli errori di connessione (`httpx.ConnectError`) si riprovano da soli fino a 3 volte, perché la richiesta non è partita e non ci sono doppioni; tempi più larghi (connessione 10 s, lettura e scrittura 20, foto 60). Timeout di lettura ed errori dopo l'invio non si riprovano, per non mandare due volte lo stesso messaggio. In QF Games le immagini (`grafiche.foto` e `modifica`) riprovano anche dopo un RetryAfter di Telegram e dopo errori di connessione ostinati, prima di ripiegare sul testo (bot aste v91, loucabot v189, IPanchinari v51, klra v23, QF Games v43).

## v8.30.0 (2026-12-15)

- **`/giocatori`, la media delle ultime N partite** (loucabot v190, anche nel bot principale in privato; Luca 15/12): `ultime:N` sceglie quante partite (prima sempre 5; le partite saltate non contano), `media_ultime:` filtra su quella media, `ordina:ultime` ordina per quella.

📣 Per i GM:
> 🔎 **/giocatori: la media delle ultime partite la scegli tu**
> • `ultime:10` mostra la media delle ultime 10 partite giocate (al posto delle ultime 5); le partite saltate non contano
> • `media_ultime:25+` tiene chi in quelle partite ha fatto almeno 25 di media
> • `ordina:ultime` mette in cima chi è più in forma
> Es. `/giocatori fa C ultime:10 media_ultime:25+ ordina:ultime`

## v8.31.0 (2026-12-16)

- **`/giocatori_build`, «🔥 Forma»** (loucabot v191, anche nel bot principale e in klra; Luca 16/12): le ultime N partite e la media in quelle si scelgono anche coi bottoni; in Ordina «Ultime N».

📣 Per i GM:
> 🔥 **/giocatori_build: c'è «Forma»**
> • scegli quante partite (5, 10, 15, 20 o quelle che vuoi) e la media che devono avere fatto in quelle
> • in «Ordina» c'è «Ultime N» per mettere in cima chi è più in forma

## v8.32.0 (2026-12-16)

- **/xpartita, gli Out col report giusto** (loucabot v192, Luca 16/12): un Out salta di sicuro solo la prossima partita se ESPN l'ha aggiornato dopo l'ultima partita della sua squadra (e quelle prima del rientro previsto); altrimenti è uno stato rimasto dalla sera prima e anche le partite di oggi le gioca con la probabilità di rientro. Anche nelle quote di Fantaschedine.

📣 Per i GM:
> 🔮 **/xpartita: gli Out più precisi**
> • un Out salta di sicuro la prossima partita solo se il suo report è stato aggiornato dopo l'ultima partita della sua squadra (o se ESPN prevede che rientri più avanti)
> • se il report è ancora quello della sera prima, la proiezione gli dà la probabilità di rientrare, in arancione

## v8.33.0 (2026-12-17)

- **`/top_quintetto`, percentuale di partite giuste per chi non gioca da tempo** (loucabot v193, anche nel bot principale; Luca 17/12): le partite della squadra NBA si contano fino all'ultima rilevazione di Basketball-Reference per tutti, non fino all'ultima partita del giocatore (Kawhi Leonard: «2 su 2» → 2 su 26, escluso).

📣 Per i GM:
> 🏀 **/top_quintetto corretto**
> • chi non gioca da settimane non risulta più al 100% delle partite: ora la percentuale è sulle partite della sua squadra fino a oggi (es. Kawhi Leonard 2 su 26, sotto il 20% e fuori dal quintetto)

## v8.34.0 (2026-12-17)

- **Bug di loucabot: `/partita` con due squadre che si affrontano più volte** (loucabot v194, Luca 17/12): cadeva con un errore invece di mostrare i bottoni «Quale partita?». Sistemato; nuova prova `nomi_non_definiti` sui nomi non definiti in tutto il codice dei bot.

## v8.35.0 (2026-12-19)

- **IPanchinari v52, avviso dei quintetti non verificati** (Luca 19/12): alle 22 della sera dell'ultima notte di giornata, nel gruppo admin le squadre col quintetto ancora da verificare su Yahoo (tranne le giornate da una notte sola non ancora iniziate). Solo per gli admin.

## v8.36.0 (2026-12-19)

- **Promemoria dei ruoli Yahoo** (Luca 19/12): ogni martedì di regular season alle 8, in privato al Dev, di controllare se Yahoo ha cambiato i ruoli, con `/import_posizioni_eleggibili` e `/set_posizioni_eleggibili` (orario `promemoria_ruoli_yahoo`).
- **IPanchinari v53**: l'avviso delle 22 sui quintetti non verificati consiglia `/controllo_quintetto` e `/controlli`.

## v8.37.0 (2026-12-20)

- **`/trova_trade`, cap e roster prima e dopo** (Luca 20/12: «come mai roster restano uguali»): «prima» e «dopo» si prendevano intorno all'ora di approvazione, ma i movimenti della trade si scrivono un attimo prima (TRADE-2026-023: 0,3 secondi), quindi anche «prima» li conteneva e cap e roster risultavano uguali. Ora si prendono intorno ai movimenti della trade.

## v8.38.0 (2026-12-20)

- **Comandi con una data: giorni italiani** (Luca 20/12): `/roster`, `/assets`, `/pdf_roster` e `/pdf_assets` con una data mostravano la squadra alle 23:59 UTC, cioè all'1 di notte del giorno dopo; `/team_diff` contava i giorni dall'1 di notte e si fermava all'inizio dell'ultimo giorno. Ora i giorni vanno da mezzanotte a mezzanotte di Roma (`shared/date_comandi.inizio_giorno` / `fine_giorno`) e in `/team_diff` l'ultimo giorno è compreso. Anche su loucabot, che usa lo stesso codice.

📣 Per i GM:
> 📅 **Comandi con una data più precisi**
> • `/roster`, `/assets` e i PDF con una data mostrano la squadra a fine giornata, ora italiana
> • `/team_diff` tra due date comprende tutto l'ultimo giorno

## v9.0.0 (2026-12-23)

- **Dashboard di Luca in stile usegalaxy** (nuovo servizio `dashboard`, `fantabasket-dashboard/`, Luca 23/12: «La vorrei stile usegalaxy a livello di interfaccia e di come io da Dev posso impersonare utenti, poi ci vuole veramente una corrispondenza 1 a 1 di tutte le funzioni»): solo LAN e Tailscale (porta 8095), con password (`secrets/dashboard_password.txt`, la crea il deploy e la stampa). A sinistra gli strumenti: tutti i comandi dei sei bot, presi dai loro menu, divisi per bot, con la ricerca; al centro lo strumento, con gli argomenti e le risposte del bot (testo, immagini, PDF, bottoni da premere, risposte libere); a destra la cronologia. Poi Utenti (con «Impersona»), Dati (tabelle e query in sola lettura) e Da Telegram (il registro azioni).
- **Una funzione = un comando, eseguito dal bot**: la dashboard non rifà niente. Scrive la richiesta in una coda in PostgreSQL (`dashboard_coda`, Luca 23/12: niente server HTTP nei bot); il bot la prende, la passa ai suoi handler come un messaggio di Telegram e rimanda le risposte destinate alla chat di chi agisce (`shared/ponte_dashboard.py`, `shared/cattura_telegram.py`). Gli altri messaggi (gruppi, canale log, altri GM) partono come sempre. Una richiesta non presa entro un minuto scade e non viene più eseguita.
- **Impersonare**: le richieste partono con l'id di quell'utente (i bot gli applicano i suoi permessi) e il nome «Luca per …» (col nome del GM), che compare nel registro azioni e sul canale log; vedi solo i suoi strumenti (165 per un GM) e la sua cronologia; dopo 30 minuti si torna Luca.
- **Disco** (Luca 23/12: «l'importante è che il db non mi riempia disco»): immagini e PDF delle risposte tolti dopo 7 giorni (resta il testo), righe cancellate dopo 90, file tolti prima se la coda supera 300 MB (`dashboard_*` in settings.json); la coda è fuori dal backup.
- **Prova di tutti i comandi** (`dashboard_tutti`): i 334 comandi dei sei bot eseguiti dalla dashboard sul database delle prove, senza Telegram né internet; ognuno deve rispondere senza errori (eccezioni dette nella prova: `/reboot`, `/espn_giocatori`, e i tre `/annulla` che rispondono solo dentro una conversazione).
- Utente PostgreSQL `dashboard` (`fantabasket-dashboard/setup_db.sql`): legge tutto, scrive solo la coda. Il deploy prepara coda e permessi a ogni rilascio. Bot: loucabot v195, aste v92, IPanchinari v54, QF Games v44, klra v24.

## v9.1.0 (2026-12-23)

- **Pagine grafiche della dashboard** (Luca 23/12: «nelle azioni per le quali conviene una GUI rispetto ai comandi», «builder grafici interattivi più comodi»; mockup approvati):
  - **Lega → Cap e roster**: le squadre con cap (stagione in corso e due dopo), liberi, slot, guardie/ali/centri, penalità e tagli, 10-day, contratti all'ultimo anno, media fanta e V–S della classifica; ordinabile; da ogni riga Roster, Assets, Penalità e «Trade con…».
  - **Giornata → Quintetti e panchine**: per ogni squadra quintetto confermato o no, panchina (quando, in ritardo), controllo su Yahoo a giornata chiusa, «solo bot», problemi; filtri; da ogni riga il costruttore di quintetto e panchina, «Segna controllata» (lo stesso bottone di `/controlli`) e l'anteprima del promemoria.
  - **Giornata → Calcolo**: una casella per notte (tabellini, congelata o aperta, con Ricontrolla, Congela, Scongela, Controllo finale), la giornata (Calcola, Ricalcola, Storico, ✅ Convalida: lo stesso bottone della proposta nel gruppo admin), i risultati e gli avvisi.
  - **Rapidi** nelle pagine della giornata: aggiorna punteggi, live in testo, stato, tabellini mancanti, correggi tabellino, status valido.
- **Costruttori grafici** (al posto della riga di comando per `/build_trade`, `/build_panchina`, `/quintetto`, `/quintetto_admin`, `/panchina_admin`; la riga resta a un clic):
  - **Trade**: le squadre affiancate (fino a quattro), si spuntano giocatori, pick e diritti e si sceglie a chi vanno; mentre si compone il bot calcola cap e slot prima e dopo, ruoli minimi, errori e avvisi (la validazione vera, `validators/trade.valida_items`). «Manda al bot» manda il testo a `/import_trade` (da GM) o all'import del pannello admin: stessa conferma di Telegram.
  - **Panchina e quintetto**: il roster con ruolo, partite della giornata, stato ESPN e media; «＋ Quintetto» nel ruolo del giocatore, «＋ Panchina» in fondo; la panchina si riordina trascinando o con ▲▼, il soprannome si scrive o si sceglie tra i salvati; avvisi per gli Out in alto e chi non gioca. La panchina parte come il messaggio delle righe (o `/panchina_admin`), il quintetto coi bottoni del bot (gli stessi di `/quintetto`) e la conferma per la giornata.
- **Azioni** (`shared/ponte_dashboard.py`): un tipo nuovo di richiesta nella coda, con un elenco chiuso per bot (`handlers/dashboard_azioni.py` nel principale, `dashboard_azioni.py` in IPanchinari e loucabot). Servono solo a leggere: i numeri delle pagine li calcolano i bot con le loro funzioni, non la dashboard. La coda si guarda ogni 0,3 secondi; le righe delle azioni si cancellano dopo la risposta.
- `validators/trade.py`: `valida_items` e `avvisi_items` sulla trade non salvata; `valida_trade` e `avvisi_trade` le chiamano (una sola implementazione). IPanchinari v55, loucabot v196.

## v9.2.0 (2026-12-23)

- **Mini app di Telegram, prima versione** (nuovo servizio `miniapp`, `fantabasket-miniapp/`; Luca 23/12: la mini app «che dovrebbe finire pubblica», «autenticandoti da soli»; esposta con Tailscale Funnel, niente dominio né costi): si apre dal bot. Tre schede: **Squadra** (la propria, o a scelta per admin e Dev: cap, slot, ruoli, i giocatori e le pick; da un giocatore Scheda, Rendimento, Carriera, Ultima prestazione, Segui e, sulla propria squadra, Taglia; in alto Roster, Assets, Pick, Penalità, Registro, Rinnovi, Variazioni), **Comandi** (tutti quelli che la persona vede nei bot, con la ricerca: l'1 a 1 dal primo giorno) e **Cronologia**. Le risposte del bot (testo, immagini, PDF, bottoni da premere, risposte libere) si aprono in un foglio dal basso.
- **Come entra uno**: ogni chiamata porta la firma di Telegram (`initData`), verificata con la chiave derivata dal token del bot principale (nel container c'è solo la chiave, non il token: `secrets/miniapp_chiave.txt`, la rifà il deploy); firma oltre 24 ore rifiutata; solo GM, admin, Dev e ospiti (gli ospiti solo coi loro bot). Da un browser senza Telegram la pagina dice di aprirla dal bot e non mostra niente. Le richieste partono col suo id (niente impersonazione), legge solo le sue, le azioni (letture) da un elenco chiuso per ruolo (`squadra.panchina` di un GM sempre sulla sua squadra); limite di richieste per persona e di tentativi falliti per indirizzo; i rifiuti nel log.
- **Rete** (Luca 23/12: «possibili rischi per la rete?»): la porta è aperta solo sul server (127.0.0.1:8096), Funnel la porta su internet; il container sta in una rete Docker sua con il solo Postgres, gira senza root, in sola lettura, senza privilegi né capacità, con 256 MB al massimo. Utente PostgreSQL `miniapp` (`fantabasket-miniapp/setup_db.sql`): non legge le tabelle della lega; della coda vede e scrive solo le righe della mini app (colonna `origine` e regola `solo_le_sue` in `coda.sql`), quindi niente cronologia della dashboard.
- `shared/persone_dashboard.py`: chi usa i bot e quali comandi vede, in comune tra dashboard e mini app (prima nella dashboard). Al deploy Postgres si riavvia una volta (entra nella rete della mini app).

## v9.3.0 (2026-12-23)

- **Mini app: le schermate dei mockup** (Luca 23/12: «finisci tutto il lavoro»): **Home** (la giornata con scadenza, panchina mandata o no e quintetto; la partita, la partita attesa, live, classifica, calendario, la notte, giocatori, giochi), **Squadra** (da un giocatore anche «Mettilo in una trade»), **Giornata** (quintetto: si tocca un ruolo e si sceglie tra i giocatori di quel ruolo; panchina con ▲▼✕, soprannome scritto o scelto tra i salvati, avvisi per Out in alto e chi non gioca; si manda come il messaggio delle righe, il quintetto coi bottoni di `/quintetto` e la conferma), **Mercato** (trade a due squadre: una scheda per squadra, si toccano gli asset, in basso cap e slot prima → dopo calcolati dal bot e i problemi; «Rivedi e manda» col testo della trade, poi `/import_trade` da GM o l'import del pannello admin; per tre o più squadre la dashboard o `/build_trade`), **Gestione** per admin e Dev (quintetti della giornata con confermati, panchine e controlli, da una squadra quintetto e panchina, «Segna controllata», anteprima del promemoria, la sua partita; il calcolo con le notti, Ricontrolla, Congela, Scongela, Calcola, Ricalcola, Storico, Live e ✅ Convalida con la seconda conferma; per il Dev anche lo stato dei bot e i comandi dev più usati), **Altro** (tutti i comandi per ruolo e la cronologia). Gli ospiti: Home coi giochi e tutti i loro comandi.
- **Dashboard installabile come app** (PWA: manifest, icone, service worker senza cache): aperta in HTTPS con `tailscale serve`, dal telefono o dal PC «Installa» / «Aggiungi a schermata Home».

## v9.3.1 (2026-12-23)

- **Mini app su un bot suo** (Luca 23/12): un bot «Quasi Fanta» creato da BotFather solo per aprire la mini app (nome, icona e link propri, il bottone «Apri» nel profilo; il bot principale resta com'è). Non ha un processo: i comandi li eseguono sempre i bot di adesso, tramite la coda. Il deploy deriva la chiave della mini app dal suo token (`secrets/bot_token_miniapp.txt`), se no da quello del bot principale come nella v9.2.0. Passi da BotFather in `fantabasket-miniapp/README.md`.

## v9.3.2 (2026-12-23)

- **Dashboard e mini app: conversazioni separate da quelle di Telegram** (Luca 23/12: «e se si scrive in entrambe?»): la coda ha una chat sua per ogni persona (`chat_coda`, 2^52 + id, fuori dagli id di Telegram). Una conversazione a più passi iniziata dalla dashboard o dalla mini app (una trade da importare, una panchina) non si prende i messaggi scritti intanto su Telegram, e viceversa. Restano in comune le cose della persona (squadra, ruolo, dati salvati). Quello che un comando della coda programma per dopo (un promemoria, un job) arriva nella chat vera.
- **Mini app più chiusa** (Luca 23/12: «abbiamo isolato quel container?»): non monta più la cartella `config/` (chi è della lega lo scrive il bot principale nel database ogni minuto, `dashboard_bot.persone`); la sua rete ha un'interfaccia col nome fisso (`br-fb-miniapp`) e un firewall (`scripts/miniapp_firewall.sh`, servizio systemd che lo rimette a ogni avvio) per cui dal container si va solo a postgres: niente internet, niente altri container, niente porte del server (dashboard, NocoDB, SSH). Il deploy lo installa (chiede `sudo` una volta) e lo prova da dentro la mini app.
- **Dashboard: Scarica, Apri e Copia sotto le uscite**: sotto immagini e PDF «⬇ Scarica» (col nome del file, o comando e data), «↗ Apri» in una scheda nuova, «📋 Copia immagine»; sotto i messaggi «📋 Copia testo»; in cima «⬇ Scarica tutti» quando i file sono più di uno. È un elenco (`AZIONI_USCITA` in `app.js`): per aggiungere un'azione basta una riga.

## v9.4.0 (2026-12-23)

- **Mini app che guida** (Luca 23/12: «l'app deve guidarti a cosa fare», «deve diventare un'interfaccia molto molto intuitiva»):
  - **Home secondo il momento**: prima della scadenza «Da fare adesso» (panchina con l'ora limite, quintetto e problemi, trade che aspettano il tuo voto, bozze, la tua partita); a giornata in corso **il tuo live** in grande, il live di tutte le partite e la notte NBA; per admin e Dev come sta la giornata della lega (panchine, quintetti, controlli) e il calcolo da convalidare.
  - **Le azioni solo quando si può**: panchina e quintetto chiusi a giornata in corso («riaprono gio 24/12 alle 06:00», con le regole di IPanchinari); i comandi chiusi nella fase grigi col motivo (le fasi di `comandi._fasi_comando`, come il menu di Telegram). La correzione a giornata in corso solo da admin, da Gestione.
  - **Squadra per ruoli** (guardie, ali, centri) con le **foto** dei giocatori e il **logo** della squadra (le immagini che i bot hanno già: `config/foto` e `config/loghi`, montate in sola lettura; un gettone firmato nell'indirizzo, solo per chi è entrato).
  - **Scheda del giocatore** da qualsiasi elenco: scheda, prestazione, rendimento, in carriera, per situazione, carriera, confronto e confronto in carriera (il secondo giocatore si cerca), le sue trade, segui, mettilo in una trade, taglia, attiva diritti, 10-day, scelgo al draft, ognuna solo se ha senso.
  - **Giocatori**: la ricerca con tutti i filtri di `/giocatori` (ruoli, situazione, medie, minuti, partite, ultime N, costo, anni, squadra NBA e della lega, stagione, infortunati, ordinamento), sotto i filtri scritti come nel comando.
  - **My Team**: nomi della squadra e del GM; la **palette** coi sei colori e l'anteprima che si aggiorna mentre li scegli, poi l'anteprima vera del bot e il salvataggio, con `/palette`.
  - **Gestione → Pannello**: le voci di `/admin_menu` della fase, chieste al bot; ognuna apre il suo flusso nella mini app.
  - **Dev**: riassegna una squadra (dalla lista, poi la conferma del bot), **broadcast** a tutti i GM con grassetto, corsivo, link e l'anteprima com'è su Telegram (due tocchi per mandare); lo stato dei bot.
- **Il log sul canale di ogni bot** (Luca 23/12: «voglio che lo facciano assolutamente», «solo quelle che cambiano qualcosa», «specificatamente in ogni bot»): ogni richiesta dalla dashboard o dalla mini app che cambia qualcosa (una riga nel registro a nome di chi agisce, o un comando o bottone di `shared/scrive_dashboard.py`) lascia una riga sul canale log del bot che l'ha eseguita, con 📱/🧭, chi, cosa e com'è finita. Una prova esegue tutti i comandi sul database di prova e fallisce se uno scrive senza riga.
- **Accessi alla mini app, per il Dev**: ogni apertura e ogni rifiuto (senza firma di Telegram, fuori dalla lega, oltre i limiti) in `miniapp_accessi`; nella dashboard la pagina **Accessi** (per giorno, indirizzi respinti, ultimi 100); al Dev in privato un avviso se in un'ora i rifiuti sono più di 30 e ogni mattina il riassunto di ieri. L'indirizzo è l'ultimo di X-Forwarded-For (il primo lo può scrivere chiunque).
- **Riavvii di Postgres** (`shared/pool_pg.py`, tutti i bot): le connessioni morte del pool si buttano invece di far fallire la prima query; niente più «connection already closed».
- `/broadcast` tiene gli a capo del messaggio (prima arrivava tutto su una riga).
- Il ponte della dashboard, se all'avvio non trova la coda, la riprova da capo (prima restava senza elenco dei comandi fino al riavvio).
- 📣 Per i GM: la mini app «Quasi Fanta» ti dice cosa fare adesso (panchina, quintetto, trade da votare), a giornata in corso ti mostra il tuo live; la squadra con le foto, la scheda di ogni giocatore con tutti i comandi, la ricerca dei giocatori coi filtri, My Team con nome e colori.

## v9.4.1 (2026-12-23)

- **📲 Manda nella mia chat di Telegram** (Luca 23/12: «quando si genera un'immagine bisogna poterla inoltrare su Telegram nella propria chat, tipo una /player»): sotto ogni immagine e ogni file, nella mini app e nella dashboard («📲 Su Telegram»), il bot che l'ha prodotta la manda nella tua chat con lui; da lì la inoltri dove vuoi. Nuovo tipo `inoltra` della coda: dalla mini app solo le proprie risposte, dalla dashboard sempre nella chat del Dev (anche impersonando).
- **Pick cliccabili**: dalla Squadra, la scheda della pick (storia, mettila in una trade, tutte le pick di quel giro, il tabellone del draft).
- **Stagione: Playoff, Draft, Pick, Quasi Cup** (dalla Home): l'immagine del bot direttamente nella pagina (tabellone dei playoff, del draft, le pick della lega, la Cup) con le scorciatoie (scenari, conference, 2° giro, lottery e controllo per gli admin); a draft in corso «Scegli il tuo giocatore» (cerchi il nome, poi /scelgo).
- 📣 Per i GM: nella mini app ogni immagine si manda con un tocco nella tua chat di Telegram, per inoltrarla; le pick si toccano; c'è la pagina dei playoff e del draft.

- **Deploy senza password a ogni giro** (Luca 23/12): se il firewall della mini app è già installato e la prova da dentro la mini app dice che funziona, niente sudo; lo chiede solo se le regole mancano o lo script è nuovo.
- **Deploy senza i NOTICE di PostgreSQL** («already exists, skipping»): le istruzioni SQL girano con `client_min_messages=warning`, restano avvisi ed errori.

## v9.4.2 (2026-12-23)

- **Mini app: «Chiudi» accanto a «Invia»** (Luca 23/12) sotto ogni risposta del bot (un'immagine, una scheda), oltre alla ✕ in alto.

## v9.4.3 (2026-12-23)

- **Il riavvio della mini app lo dice il suo bot** (Luca 23/12): a ogni deploy che riavvia la mini app, il bot «Quasi Fanta» scrive al Dev in privato «📱 Mini app vX avviata» (o che `/salute` non risponde). Il bot non ha un processo: il messaggio lo manda `deploy.sh`, col token da `secrets/bot_token_miniapp.txt` passato a curl da stdin. Serve aver premuto Avvia in chat con quel bot.

## v9.4.4 (2026-12-23)

- **Dashboard in HTTPS sulla rete di casa** (Luca 23/12: «voglio la Dashboard da LAN, da telefono non sono connesso alla Tailscale»): nuovo servizio `dashboard-lan` (Caddy, `fantabasket-dashboard/Caddyfile`) su **`https://<ip-del-server>:8094`**; il certificato lo crea il deploy con un'autorità nostra (`secrets/dashboard_lan/`, rifatto se cambiano gli indirizzi o 30 giorni prima che scada). Sul telefono si installa una volta `https://<ip>:8094/fantabasket-ca.crt`, poi niente avvisi e si installa come app. La porta 8095 in chiaro resta solo sul server (per `tailscale serve`, che non cambia): la password e il cookie non viaggiano più in chiaro in LAN.
- **Mini app: la firma di Telegram vale 2 ore** (era 24): un link con la firma finito in giro scade presto. Chi tiene la mini app aperta non viene buttato fuori: all'apertura c'è un gettone di sessione (in memoria, mai nell'indirizzo) che la pagina rinnova da sola ogni mezz'ora.
- **Mini app: in alto a destra la veste** da cui agisci (GM della tua squadra, Admin, Dev): cambia le schede e la squadra di partenza; i bot ti riconoscono sempre coi tuoi permessi. Lì anche il **colore** dell'app (viola, blu, verde, rosso, arancio, grafite o come Telegram), ricordato sul telefono.
- **Mini app: panchina e quintetto a giornata in corso si vedono e basta** (Luca 23/12: «mi fa cambiare la panchina ma poi non salva, che senso ha»): niente frecce, campi o «Aggiungi», solo com'è adesso e quando riapre; la correzione resta per gli admin.
- **My Team dalla matita ✏️** accanto al nome della squadra.
- **Foto e loghi in cache sul telefono per una settimana**: indirizzi sempre uguali (il permesso va in un cookie solo per le immagini), prima cambiavano a ogni apertura.
- La mini app non è più un unico `app.js`: un file per schermata (`core.js`, `home.js`, `squadra.js`, `stagione.js`, `giocatori.js`, `giornata.js`, `mercato.js`, `gestione.js`, `altro.js`, `avvio.js`).
- 📣 Per i GM: nella mini app in alto a destra scegli il colore; le foto si caricano subito dalla seconda volta.

## v9.4.5 (2026-12-23)

- **Mini app: Giochi in basso** (Luca 23/12: «giochi deve essere proprio una cosa a parte»): saldo, Higher or lower, Indovina, classifiche e regole; la **colonna del Totofantabasket** (1 o 2 per ogni partita, «a caso le mancanti», poi la gioca coi bottoni del bot) e la **schedina** (tocchi le quote di partite e giocatori, il bot dice subito se va, quota e vincita, puntata, poi la gioca coi bottoni del bot).
- **Mini app: «Altro» è un pannello da sinistra** (☰ in alto): Playoff, Draft, Pick, Cup, My Team, l'aspetto, tutti i comandi e la cronologia.
- **Trade fino a 4 squadre dal telefono** (come `/build_trade`): scegli le squadre, poi per ogni pezzo «→ a chi»; cap, slot e problemi di tutte sotto, dal vivo.
- **Draft: «Tocca a te»** in cima alla Home quando è il tuo turno (il nome si scrive com'è, lo approvano gli admin con /scelgo); per gli altri chi sta scegliendo. Nella pagina Draft lo stesso.
- **Il tuo live giocatore per giocatore**: punti, in campo / finito / da giocare / a media, con la foto.
- **Avvisa il GM** di una sola squadra da Gestione (IPanchinari v57, `/avvisa_squadra`).
- **`/broadcast` solo ad alcune squadre**: `squadre: A, B` nella prima riga; nella mini app (Dev) si scelgono toccandole.
- **NocoDB in HTTPS in LAN** su `https://<ip>:8091` (stesso certificato della dashboard), la 8090 in chiaro solo sul server.
- **RECOVERY: dashboard e mini app solo con Luca** (Luca 23/12): il ripristino non le accende e nessun comando di emergenza le richiede (i bot vanno senza); nuova sezione 7 per riaccenderle.
- **`/penalita` uguale per tutti** (Luca 23/12: «basta equivoci»): la propria squadra, o `/penalita SQUADRA`, da guardare; assegnare e revocare è **`/penalita_admin`** (o pannello admin → ⚠️ Penalità). Agli admin `/penalita` lo ricorda sotto.
- **Mini app, Squadra: si guardano tutte le squadre** anche da GM (roster, assets, pick, penalità, variazioni); il registro e i rinnovi solo della propria. Quintetto e panchina restano solo della propria.
- **Cap libero e slot liberi in grande** nella scheda squadra (rossi se sforati o pieni).
- **Cambiare veste ricarica la mini app** (Luca 23/12: «per non fare danni»): non resta aperta la correzione da admin né niente della veste di prima; la sessione passa al ricaricamento solo dentro la finestra (sessionStorage), mai nell'indirizzo.
- Comandi toccabili (classifiche, roster…) col bordo anche fuori dalle schede, così si vede che si toccano.
- Le richieste dalla mini app e dalla dashboard passano dagli stessi gestori di Telegram (la coda costruisce un Update vero): `tests/dashboard/dashboard_tutti.py` lancia ogni comando dei bot dalla coda e controlla che risponda come in chat.
- 📣 Per i GM: nella mini app i Giochi hanno la loro scheda (colonna del toto e schedina si fanno toccando), le trade si fanno anche a 3 o 4 squadre, al draft la Home ti dice quando tocca a te, in Squadra vedi anche le altre squadre; `/penalita` ora mostra solo le penalità (per gli admin c'è `/penalita_admin`).

## v9.4.6 (2026-12-23)

- **Dashboard su telefono** (Luca 23/12: «su mobile si bugga e ai lati esce trasparente»): la barra in alto andava a capo fuori dal suo sfondo e allargava la pagina. Sotto i 900 px ora nome e stato dei bot sopra, le voci in una striscia che scorre di lato, tutte le pagine (anche Lega e Accessi) in una colonna, le tabelle larghe scorrono dentro di sé; la pagina non si sposta più di lato.
- **MIGRATION: dashboard e mini app in una sezione sola** in 11b (come eseguono, canale log, sicurezza di tutte e due, veste, deploy, storia dalla v9.0.0, limiti, da fare), al posto di due voci lunghissime in «Futuro lontano».
- Contiene anche la v9.4.5 (lo zip parte dalla v9.4.4 di GitHub).

## v9.4.7 (2026-12-23)

- **`/status_player GIOCATORE`** (Luca 23/12: «gli ultimi status injuries, ultima settimana, che poi appare anche quando clicchi sul giocatore»): un rigo per ogni aggiornamento di ESPN negli ultimi 7 giorni (entra nella lista, cambia stato, cambia solo il dettaglio o il rientro, esce = disponibile), con lo stato di adesso, da quando e il rientro previsto. Tutti i giocatori NBA, anche i free agent. Qui in privato, su loucabot (v199) anche nei gruppi; snapshot incompleti di ESPN scartati. Codice in `shared/status_giocatore.py`.
- **Mini app, scheda del giocatore: sezione «Status»** con la stessa cronologia (azione `giocatore.status`), sempre: senza voci «Disponibile, nessuna voce negli ultimi 7 giorni»; più il bottone «🩹 Status 7 giorni».
- **Immagini zoomabili** (mini app e dashboard): tocchi un'immagine di una risposta e si apre a tutto schermo; due dita per ingrandire fino a 6×, doppio tocco per 2,5× (o di nuovo intera), un dito per spostarsi; col mouse rotella e doppio clic. Si chiude con ✕, Indietro di Telegram o Esc; mentre è aperta lo scorrimento in giù non chiude la mini app.
- **Correzione da admin chiudibile** (Luca 23/12): in Giornata, dopo «🛠 Correggi da admin» c'è «✖ Chiudi la correzione», che non manda niente e ricarica quintetto e panchina com'erano.
- 📣 Per i GM: `/status_player NOME` (anche su loucabot) mostra la settimana di infortuni di un giocatore, e nella mini app la trovi toccando il giocatore; le immagini nella mini app si ingrandiscono con due dita.

## v9.4.8 (2026-12-23)

- **Controllo veloce su Yahoo nella mini app** (Luca 23/12: «una cosa fast»): Gestione → Yahoo. Una squadra alla volta coi 5 titolari congelati e le foto; «✅ Uguale a Yahoo» la segna e passa subito alla prossima (il bottone del bot parte dietro, in fila, senza aspettare); «✏️ Correggi» tocchi il ruolo e scegli il giocatore o vuoto, poi «✅ Fatto»; pastiglie di tutte le squadre per saltare. Stessi bottoni di `/controllo_quintetto` (IPanchinari v58, azione `controllo.yahoo`): registro, canale log e avviso al GM come sempre; a fila finita si ricarica dal bot e avvisa se qualcosa non è stato segnato.

## v9.4.9 (2026-12-23)

- **Mini app: scheda «Lega» in basso** (Luca 23/12: «una sezione lega sotto con tutte queste cose»), al posto di «Giocatori»: la **classifica di tutta la lega** dove tocchi una squadra e si apre in Squadra (la tua evidenziata; agli ospiti solo da vedere), poi Playoff, Draft, Pick, Cup e «Altro» (top, top quintetto, fortuna del calendario, calendario, genealogia, top di sempre, tutti i comandi e la cronologia).
- **In alto 🔎 e ?**: la ricerca dei giocatori sempre a un tocco (anche dentro Mercato); il **?** apre l'aiuto della scheda dove sei (Home, Squadra, Giornata, Lega, Mercato, Giochi, Cerca, Gestione e Controllo Yahoo per gli admin), poi «Tutto l'aiuto».
- **Tre barre più leggere**: solo My Team e «Tu e l'aspetto»; il resto è in Lega.
- Guida GM: una sezione sulla mini app.
- 📣 Per i GM: nella mini app c'è la scheda 🏆 Lega con la classifica (tocca una squadra per aprirla), playoff, draft e Cup; la ricerca dei giocatori è la 🔎 in alto e il ? spiega ogni schermata.

## v9.4.10 (2026-12-23)

- **Dashboard: tema scuro** (Luca 23/12: «è troppo chiara»): 🌙/☀️ nella barra in alto, la scelta resta nel browser; senza scelta segue il telefono o il computer, senza lampo bianco all'apertura. I colori scuri li scrive `strumenti/tema_scuro_dashboard.py` dal foglio di stile (sfondi chiari → scuri della stessa tinta, testi scuri → chiari): da rilanciare se si cambiano i colori.
- **Mini app: l'indietro funziona** (Luca 23/12: «pochi indietro, e l'indietro del telefono non sempre fa quello che dovrebbe»): ogni passo tra schermate (scheda in basso, schede di Lega e Gestione, squadra aperta dalla classifica o dal menu) si ricorda; il tasto Indietro di Telegram, cioè anche quello del telefono, e la nuova **‹** in alto chiudono prima immagine, foglio e pannello, poi tornano alla schermata di prima. Il tasto di Telegram compare solo quando c'è dove tornare, così sulla Home l'indietro del telefono chiude la mini app come ci si aspetta.
- 📣 Per i GM: nella mini app la ‹ in alto e l'indietro del telefono tornano alla schermata di prima.

## v9.4.11 (2026-12-23)

- **Immagini: il doppio tocco non si incanta più** (Luca 23/12: «doppio tap sulle immagini la bugga»), in mini app e dashboard: sul telefono il browser mandava anche un doppio clic dopo il doppio tocco, che rifaceva lo zoom al contrario; il secondo tocco del doppio tocco che apre l'immagine non la ingrandisce più per sbaglio; i limiti dello spostamento si calcolano sulla misura vera dell'immagine; sull'immagine nella pagina il doppio tocco non ingrandisce più tutta la pagina.

## v9.4.12 (2026-12-23)

- **Il bot «Quasi Fanta» diventa la manutenzione del Dev** (Luca 23/12: «quel bot solo per me diventa un modo di fare piccola manutenzione, come anche monitorare accessi»): servizio nuovo `quasifanta` (Quasi Fanta v1, `fantabasket-quasifanta/`). `/reboot` riavvia la mini app e dice quando è ripartita; `/stato`, `/accessi [giorni]`, `/dentro`, `/blocca IP` · `/sblocca IP` · `/bloccati`. Agli altri risponde solo col bottone della mini app.
- **Gli avvisi degli accessi alla mini app e il riassunto delle 9 li manda lui**, non più il bot principale; in più avvisa se la mini app smette di battere per 3 minuti, e quando riparte.
- **Mini app**: ogni 10 secondi un battito nel database (con chi è dentro), le richieste del bot (al reboot si chiude da sola, Docker la riaccende) e gli indirizzi bloccati (rifiutati con «bloccato» negli accessi; anche nella pagina Accessi della dashboard). Bot e mini app non si parlano in rete, e il bot non ha il socket di Docker.
- Deploy: crea `secrets/pg_password_quasifanta.txt` e l'utente PostgreSQL `quasifanta` (non legge le tabelle della lega né i testi della coda). RECOVERY: `quasifanta` solo con Luca, come dashboard e mini app.
- **Mini app, tre barre** (Luca 23/12: «tutti i comandi li volevo a sinistra sotto quelle due cose»): sotto My Team e «Tu e l'aspetto» di nuovo tutti i comandi e la cronologia (in Lega → Altro restano le altre classifiche). In Gestione le schede scorrono di lato (con Yahoo erano cinque).
- **Mini app, Mercato: le mosse della tua squadra** (Luca 23/12: «attivazione diritti va messa in mercato»): sopra la trade 📜 Attiva diritti, ✂️ Taglia, 📝 10-day, 🏥 DPE (quelle chiuse nella fase lo dicono; le tue trade e le bozze restano sotto).
- 📣 Per i GM: nella mini app, in Mercato trovi anche attiva diritti, taglio, 10-day e DPE; nelle tre barre in alto a sinistra di nuovo tutti i comandi.

## v9.4.13 (2026-12-23)

- **Mini app, Home: il tuo live notte per notte come /partita** (Luca 23/12): sotto il punteggio due bottoni, la tua squadra e l'avversario; una riga per titolare, una colonna per ogni notte della giornata (punti, in campo in rosso col quarto, DNP, rinviata, l'orario se deve giocare) e i **punti effettivi** (FADD, media, chi esce ed entra); la panchina si apre da sotto (quanti contano per i supplementari); le note di /partita. Tocco su un punteggio: /prestazione di quella notte; sul giocatore: la sua scheda come in Squadra. Dati di loucabot v200 (azione `live.partita`).
- **Dashboard: lettore dei .md** (Luca 23/12: «un reader builtin per i .md»): sotto i file .md (e .txt) che mandano i bot c'è «📖 Leggi», che li apre impaginati nella pagina (titoli, elenchi, tabelle, codice, link), anche col tema scuro; ⬇ per scaricarli. Lo impagina **marked** e lo ripulisce **DOMPurify** (Luca 23/12: «non c'è una cosa già esistente?»). Le due librerie sono copiate in `fantabasket-dashboard/static/`, non scaricate da un server esterno (CDN): il lettore va anche senza internet. DOMPurify toglie dal file tutto quello che potrebbe far girare codice nella dashboard (script, immagini con codice nascosto), e lascia solo l'impaginazione.
- **Bot «Quasi Fanta» v2**: in `/stato` gli accessi dell'ultima ora con quante persone diverse (i rifiutati: da quanti indirizzi).
- 📣 Per i GM: nella Home della mini app il tuo live ha il dettaglio di ogni notte, come /partita; tocca un punteggio per vedere quella partita del giocatore.

## v9.4.14 (2026-12-23)

- **Richieste della mini app firmate da Telegram, ricontrollate dai bot** (Luca 23/12: «eh sì»): prima i bot si fidavano dell'id scritto nella richiesta, e chi avesse preso il container della mini app avrebbe potuto agire a nome di chiunque, anche di un admin. Ora ogni richiesta della mini app porta i dati di avvio di Telegram di chi la fa, e il bot che la esegue verifica la **firma Ed25519 di Telegram** (chiave pubblica di Telegram e id del bot della mini app, niente token: `shared/firma_telegram.py`); se la firma non è valida, è di un'altra persona, di un altro bot o più vecchia di 24 ore, la richiesta è rifiutata («riapri la mini app»). La dashboard di Luca (solo LAN e tailnet) resta com'è.
- Il deploy scrive l'id del bot della mini app nel database (`dashboard_config`, la parte del token prima dei due punti, non segreta). Tutti i bot hanno una libreria in più, **cryptography** (per la verifica Ed25519): il deploy ricostruisce le immagini.
- **Mini app, le partite come /partita ovunque** (Luca 23/12): dalla Home anche le altre partite si aprono allo stesso modo (due bottoni con le squadre, notti, punti effettivi, panchina, tutto toccabile); la squadra in casa sempre a sinistra, la tua partita si apre sulla tua squadra; il nome della squadra (anche nella tua partita, in alto e nella tabella) apre quella squadra in Squadra.
- 📣 Per i GM: dalla Home della mini app tocca una partita qualsiasi per vederla notte per notte; tocca il nome di una squadra per aprirla.


## v9.4.15 (2026-12-24)

- **Mini app, Giornata: le facce dei giocatori** (Luca 23/12) nel quintetto, nella panchina e nell'elenco da cui si sceglie (IPanchinari v59: `squadra.panchina` con l'id ESPN).
- **Lega: «Conference» tra le schede in alto** (Luca 23/12: «sempre cliccabile»): la generale divisa per conference (gli ex aequo come nella generale), con la posizione nella generale; ogni squadra si tocca e si apre (loucabot v201: `lega.classifica` con la conference di ogni squadra, da config/divisions.json).
- **Mercato: le aste in evidenza** (Luca 23/12: «apri asta deve diventare più evidente»): in cima un riquadro «💰 Aste dei free agent» con il nome e «Apri l'asta» (/nuova_fa del bot aste), poi aste aperte da offrire, free agent, quelle che segui, il tuo cap. Nella scheda di un free agent «💰 Apri l'asta».
- **Mini app solo per i tester** (Luca 24/12: «al momento non voglio che la usino tutti ma solo dei tester che dico io»): dal deploy la mini app è «solo tester»; li scegli col bot Quasi Fanta (v3): `/tester`, `/tester_aggiungi NOME, SQUADRA o ID`, `/tester_togli`, `/tester_tutti` per aprirla a tutta la lega, `/tester_solo` per richiuderla. Tu entri sempre; chi non è tester vede «la mini app per ora è in prova solo per alcuni tester», negli accessi «non tester» (non contano per gli avvisi).
- **Dashboard, Rapidi** (Luca 24/12: «non fanno nulla»): la risposta arrivava nel riquadro in fondo alla pagina, sotto la tabella delle 24 squadre, e non si vedeva; ora la pagina scende lì da sola e accanto a «Rapidi» si legge a che punto è («⏳ /update in corso…», «✅ risposta qui sotto ↓»). Su telefono il modulo del tabellino va a capo.
- `coda.sql`: gli esiti degli accessi hanno un solo vincolo (prima, rilanciando il file, il vincolo vecchio avrebbe rifiutato le righe con gli esiti nuovi e la coda non si sarebbe preparata).
- CHANGELOG v9.4.13: la riga del lettore dei .md spiegata meglio.
- 📣 Per i GM: la mini app per ora è in prova solo per alcuni tester; per chi la usa, in Mercato l'asta si apre scrivendo il nome, in Giornata ci sono le facce, in Lega la classifica per conference.

## v9.4.16 (2026-12-24)

- **Documentazione** (Luca 24/12: «un giro di documentazione totale»): guide della **mini app** per GM, admin e Dev (`fantabasket-miniapp/docs/`: ogni scheda, il live, la scheda del giocatore, il mercato con le aste, la gestione, il controllo veloce su Yahoo, la correzione da admin, la veste; per il Dev il bot Quasi Fanta, l'architettura, la sicurezza a strati, come aggiungere una schermata, i problemi tipici) e della **dashboard** (`fantabasket-dashboard/docs/`: per il Dev tutte le pagine, i Rapidi, il lettore dei .md, l'impersonazione, cosa va e cosa no con Telegram giù; per admin e GM cosa si vede impersonandoli). Il README e le guide dei bot (principale, aste, loucabot, IPanchinari, QF Games) rimandano alla mini app; nel README il bot Quasi Fanta, la dashboard in LAN e la tabella delle guide.

## v9.4.17 (2026-12-24)

- **Mini app: simulatore della partita** (Luca 27/10 e 24/12, mockup approvato: «collegato ai live con un bottone che apre una schermata diversa», cursori «che arrivano a 100»): «🎛️ Simula» nel tuo live e su ogni altra partita non finita; un cursore per ogni partita NBA ancora da finire, il risultato che si ricalcola come nel calcolo vero (media delle partite della giornata, titolari con la FADD com'è nel live, bonus casa, scarto e supplementari coi panchinari in ordine); con due partite mancanti il grafico «vince A / vince B» col punto da trascinare.
- **Mini app: aste live** (Luca 24/12: «in mercato molto importante una sezione delle aste live, bella in evidenza e che apre proprio una schermata diversa dedicata… pronta anche per le aste RFA»): in cima a Mercato le aste in corso; la schermata con Free agency, RFA e Le mie, offerta, chi guida, offerte, conto alla rovescia, «stai vincendo»/«superato», Rilancia e Segui (bot aste), e per le RFA il diritto di pareggio e, al proprietario, Pareggia e Lascialo andare. Nuova azione `aste.live` (solo lettura).
- **Mini app: completamento dei free agent** (Luca 24/12: «mentre cerco… in completamento con menù a tendina, con normalizzazione dei diacritici e potendo scrivere anche il cognome»): «saric» trova Šarić, «vucev» Vučević; nuova azione `fa.elenco`.
- **Mini app: gli argomenti dei comandi** (Luca 24/12: «i comandi con degli argomenti di squadra comunque da qualche parte devono prenderli»): top quintetto, top, top di sempre, calendario, la notte, la partita, partita attesa, pick, draft, genealogia, stats dei giochi aprono prima un foglio per scegliere squadra, giornata, anno, quanti (e un campo per scriverli a mano); le scorciatoie della tua squadra in Home partono subito.
- **Dalla review tecnica del 24/12**: `globals.json`, `teams.json` e `settings.json` scritti in modo atomico e, per leggi-cambia-scrivi, sotto lock (`shared/file_json.py`; prima un riavvio a metà poteva lasciarli troncati, e il lock di `set_campo_team` era nuovo a ogni chiamata); gli `except` che lasciavano andare gli errori in silenzio ora scrivono una riga nel log (`shared/errori.py`, `ingoiato()`; WARNING nei calcoli); `/dev_player` modifica solo le colonne dei suoi bottoni; Content-Security-Policy su mini app e dashboard (niente script o gestori inline: il tema della dashboard è in `static/tema.js`), cookie della dashboard Secure, al massimo 10 password sbagliate in 10 minuti, sessioni scadute tolte, chiave della mini app letta dal file solo se cambia.
- **Documentazione**: `docs/regole_codice_web.md` (come è organizzato il codice di dashboard e mini app, e le regole: Luca 24/12 «vedi tu come organizzare il codice e dai delle regole da rispettare»); `docs/RECOVERY.md` con tester e numero del bot nel backup, configurazione rotta, «firma non valida», password sbagliate, `/tempi`; guide della mini app (simulatore, aste live, argomenti) e della dashboard; MIGRATION con i punti della review ancora da fare.
- 📣 Per i GM: nella mini app c'è il simulatore della partita (🎛️ Simula nel live), le aste live in cima a Mercato e i free agent che si completano mentre scrivi.

## v9.4.18 (2026-12-24)

- **Gli errori lasciati andare, una riga al giorno** (Luca 24/12: «ma dove mi arrivano?»): quelli che contano (`ingoiato(dato=True)`, gli 11 nei calcoli) si contano in memoria e alle 09:55 (`orari.riepilogo_ingoiati`) ogni bot manda sul suo canale log una riga sola, e solo se ce ne sono stati: «🔇 loucabot · lasciati andare nelle ultime 24 ore: 3», con file:riga, funzione, quante volte ed eccezione (`shared/errori.installa`, in tutti e 6 i bot). Il conto riparte a ogni riavvio; se Telegram rifiuta l'invio resta per il giorno dopo.
- **Log di Docker con un tetto** (Luca 24/12: «quale è la retention di questi log? Loki penso sarebbe overkill»): prima il driver di default, file JSON senza limite che crescevano finché il container non veniva ricreato; ora per tutti i 13 servizi driver `local` (compresso), 5 file da 20 MB (`x-log` in `docker-compose.yml`): al massimo 100 MB a servizio. `docker compose logs` funziona come prima. I servizi la prendono quando vengono ricreati: questo rilascio ricrea tutti tranne Postgres.
- **Mini app, Giornata**: le partite del live («Tocca una partita…») non facevano niente; ora aprono il live intero della partita come in Home, e 🎛️ il simulatore (`collegaPartite` in `home.js`, usata da Home e Giornata).
- **Quasi Fanta**: `/tempi` andava in «permission denied» (colonne della coda non concesse all'utente del bot).
- `docs/RECOVERY.md`: dove leggere i log e quanto restano; la riga 🔇.
- 📣 Per i GM: nella mini app, in Giornata, le partite del live ora si aprono col tocco.

## v9.4.19 (2026-12-24)

- **Mini app, il foglio di una partita** (Luca 24/12: «quando clicchi su una partita in giornata o in home/live sopra deve uscire il tabellone con le squadre cliccabili»): in cima il tabellone come quello del tuo live (logo, nome, punteggio, record, bonus casa, supplementari, chi è avanti); il nome di una squadra la apre in Squadra.
- **Mini app, «Simula» che spariva** (Luca 24/12: «il tasto simula scompare a caso»): il bottone stava dentro il riquadro della partita, che si ridisegna quando cambi squadra o apri la panchina; ora sta fuori e resta.
- 📣 Per i GM: nella mini app, toccando una partita (in Home o in Giornata) in cima c'è il tabellone con le due squadre da aprire, e il tasto Simula non sparisce più.

## v9.4.20 (2026-12-24)

- **Funzioni più piccole, stesso risultato** (Luca 24/12: «semplifichi quello che pensi vada semplificato… almeno a 7 dobbiamo arrivare di possibilità di manutenzione»): le 39 funzioni con complessità oltre 40 sono state divise in pezzi piccoli e con un nome (prima la più grande, `loucabot/partita.py` `dati`, 134; ora nessuna sopra 40, media 5,7 da 6,0). I nomi che klra sostituisce (`installa()` in `klra/motore.py`) sono rimasti uguali. Provato che il risultato non cambia: suite intera; un registratore delle uscite di 84 funzioni (prima e dopo sulla stessa base, ~24.000 risultati confrontati: uguali, tranne quelli casuali per costruzione); confronti a caso vecchio contro nuovo (153.000 impostazioni dei giochi, 100.000 filtri e 30.000 ricerche dell'elenco giocatori, 22.530 bottoni, 40.000 messaggi del canale aste, 1.500 situazioni di classifica per gli scenari); 550 uscite dei bot sullo stesso database nello stesso momento; l'ordine dei 42 gruppi di comandi del principale.
- **Un solo `q()`** per loucabot, IPanchinari, giochi e principale: `shared/query.py` (`esegui`); le copie da 9 a 6 (aste, klra, mini app, dashboard, Quasi Fanta, `shared/lettura.py` sono diverse e restano).
- **Pulizia**: via le 23 f-string senza segnaposto e 39 import inutilizzati (solo quelli della libreria standard e di telegram, controllato che nessun altro modulo li usi).
- **Repo**: via `fortuna_10k.png`, entrato per sbaglio (nessuno script lo genera; lo toglie lo zip).
- **Mini app, Home**: l'ultima partita calcolata resta nel riquadro «⚔️ La tua partita» senza toccare niente (azione `partita.ultima` di loucabot), fino al live della giornata dopo. Nel foglio di una partita **🖼 Immagine /partita** come nel resto del bot.
- **Mini app, tornare alla propria squadra** (Luca 24/12): guardando la squadra di un altro, toccare Home, Squadra o Giornata (in basso o dalle scorciatoie) riporta alla tua (`vaiAllaMia` in `core.js`).
- **Mini app, quintetto e panchina** (Luca 24/12: «è pieno di bug la selezione di quintetto e panchina»): la panchina mandata si vede in sola lettura con **✏️ Modifica la panchina** (niente cambi per sbaglio; poi «Rimanda» o «Lascia com'era»); il testo di default è sempre il nome vero, non un soprannome; l'ordine si cambia **trascinando** la maniglia ⠿ (dita e mouse; Telegram non si chiude col gesto), la ✕ a parte; come nel bot, nel quintetto si possono scegliere anche i panchinari e in panchina i titolari (con l'etichetta e l'avviso «in panchina quel posto vale 0»), tranne le squadre «solo bot», dove fa fede il quintetto nel bot (`squadra.panchina` di IPanchinari dice `solo_bot`).
- 📣 Per i GM: nella mini app la panchina mandata non si cambia più per sbaglio (c'è «Modifica»), si riordina trascinando, e nel quintetto si possono scegliere anche i panchinari (e viceversa) come nel bot. In Home resta l'ultima partita giocata, e dalle squadre degli altri un tocco su Home, Squadra o Giornata ti riporta alla tua.

## v9.4.21 (2026-12-24)

- **Mini app, Home senza live** (Luca 24/12: «subito dopo la convalida io voglio già vedere la prossima partita e giornata… quella convalidata poi alle 18 sparisce»): con la stessa regola di `/partita` senza argomenti (`calendario.da_mostrare`), dalla convalida all'ora della giornata nuova (`partita_nuova` nelle regole, 16:00 di default, del suo primo giorno) in ordine la partita convalidata (tabellone e notti), la giornata convalidata coi risultati (apribile), la prossima partita (le due squadre col record, Partita attesa e Calendario) e la prossima giornata (apribile); da lì solo la prossima. Prima della convalida, a giornata calcolata, quella. Azione `home.giornate` di loucabot.
- **Mini app, Giornata: scorrere le giornate** (Luca 24/12): ◀ Giornata N ▶ in cima. La giornata di quintetto e panchina resta la schermata di sempre; le altre (vecchie e future) come in Home, con la lista delle partite già aperta e «torna alla N». Azione `giornata.vista`; `live.partita` accetta il numero della giornata (le partite delle giornate vecchie si aprono nel foglio, e «🖼 Immagine /partita» chiede quella giornata).
- 📣 Per i GM: nella mini app, appena convalidata una giornata, in Home vedi già la prossima partita e la prossima giornata (la convalidata resta sopra fino al pomeriggio del primo giorno della nuova); in Giornata le frecce ◀ ▶ in alto ti fanno scorrere tutte le giornate, anche quelle vecchie.

## v9.4.22 (2026-12-24)

- **Mini app, la squadra si sceglie in alto** (Luca 24/12: «la scelta della squadra dovrebbe restare in alto su tutto il bot… un bello switch»): una barra sotto l'intestazione (👁 e la squadra) in Home, Squadra, Giornata e nel Calendario; con un'altra squadra è colorata e c'è «↩ la mia». La squadra resta finché non torni alla tua (Luca: «la prima»): i tab in basso non riportano più alla tua (v9.4.20), solo i bottoni «da fare» della Home. Sparite le tendine per schermata. **Solo per guardare** (Luca: «non si deve in nessun modo poter impersonificare qualcun altro… anche per tutti i comandi della barra di sinistra»): cambia la squadra guardata, mai chi sei; comandi, pannello di sinistra, parametri e mercato partono da te, e il server rifiuta comunque a un GM quintetto, panchina e contesto di un'altra squadra (`propria`). Di un'altra squadra da GM: in Home partita e giornate senza «da fare», trade e draft; in Giornata partita, risultati e partite, senza quintetto, panchina e avvisi.
- **Mini app, Giornata**: toccando «Giornata N ▾» il menù di tutte le giornate con lo stato (quella di quintetto e panchina in grassetto). Nella giornata di quintetto e panchina in cima «⚠️ Da sistemare» (ruoli vuoti, titolari che non giocano o sono Out, panchina non mandata) e sotto la tua partita come `/partita` e «Le altre partite» (chiuse, da aprire). Le giornate future: gli stessi avvisi, il quintetto di adesso, la panchina «si manda quando si apre» e la partita con la formazione di adesso; toccando un ruolo prima l'avviso (il quintetto è uno solo: lo cambi già per la giornata di adesso), poi la scelta. Sulle partite da giocare niente «avanti».
- **Mini app, Lega › Calendario** (Luca 24/12): «La squadra» (quella dello switch) una riga per giornata con avversario, casa/trasferta e risultato, che apre la giornata in Giornata; «Tutta la lega» giornata per giornata, apribili (quella di adesso già aperta), con le partite che aprono il foglio. Azione `lega.calendario` di loucabot.
- 📣 Per i GM: nella mini app la squadra che guardi si sceglie in alto e resta finché non tocchi «↩ la mia» (solo per guardare: i comandi sono sempre i tuoi). In Giornata il menù di tutte le giornate, gli avvisi su cosa sistemare e le altre partite; in Lega il Calendario, della squadra o di tutta la lega.

## v9.4.23 (2026-12-24)

- **Mini app, admin su un'altra squadra: sola lettura** (Luca 24/12: «un admin che agisce da GM non deve poter fare queste cose per sbaglio, dai un po' di sicurezza»): da admin o Dev, in Giornata la squadra di un altro (scelta con lo switch) mostra quintetto e panchina com'è, con la banda «👁 sola lettura»; per cambiarli si tocca apposta «🛠 Correggi da admin» (comandi `/quintetto_admin` e `/panchina_admin`, a nome tuo: il bot avvisa il GM e lo segna sul canale log). La correzione si chiude cambiando squadra o rientrando in Giornata da un'altra scheda; resta aperta solo arrivando da Gestione, dove è voluta. Anche dall'avviso di una giornata futura, su un'altra squadra, il bottone è «🛠 Correggi da admin». Un admin senza squadra sua (Dev) passa sempre da lì.
- 📣 Per i GM: niente di nuovo per voi; per gli admin, le squadre degli altri nella mini app si guardano e basta, finché non scegliete «Correggi da admin».

## v9.4.24 (2026-12-24)

- **Mini app, la Home di Gestione** (Luca 24/12: «una home di gestione che ti suggerisce le prossime cose da fare in base al momento, che siano controllo quintetto, calcolo, date di nascita, controllo ruoli… va bene anche l'elenco ma accanto una home»): la prima scheda di Gestione, accanto al Pannello di sempre. In ordine: il calcolo da convalidare (rosso), panchine e quintetti prima della scadenza (chi manca, chi ha problemi; «🔔 Avvisa chi manca» manda `/avvisa_squadra` a ognuno, dopo una conferma), il controllo Yahoo della giornata chiusa (le squadre segnate controllate sul totale, le «solo bot» no: con tutte segnate è fatto), i dati da sistemare (i controlli di `/report_dati` con qualcosa dentro, ognuno con la sua tabella e il comando per sistemarlo); poi «da sapere» e «a posto». Azione `gestione.controlli` del principale (tenuta 2 minuti).
- 📣 Per i GM: niente di nuovo per voi; per gli admin, in Gestione la Home vi dice cosa c'è da fare adesso.

## v9.4.25 (2026-12-24)

- **Mini app, tema scuro** (Luca 24/12: «bello bianco su giallo chiaro»): le schede colorate (da fare, chiuse, urgenti, ruoli con problemi, notti Out) non hanno più sfondi chiari fissi ma una tinta del colore della scheda, così col tema scuro di Telegram il testo bianco si legge.
- **Mini app, Home di Gestione: chiudere i controlli** (Luca 24/12: «va fatto un modo di chiudere questi avvisi, altrimenti restano per sempre»): ✕ su un controllo dei dati (da sistemare o da sapere) lo nasconde finché le sue righe restano quelle: se cambiano (un caso in più o in meno) torna. «N controlli nascosti · mostrali» li rimette. Vale su quel telefono (memoria della mini app). Panchine, calcolo e controllo Yahoo spariscono da soli quando sono fatti.
- 📣 Per i GM: col tema scuro le schede colorate della mini app si leggono.

## v9.4.26 (2026-12-25)

- **Mini app, Gestione › Trade** (Luca 25/12: «manca un ufficializza trade importante, con un builder fatto bene per gli admin per ufficializzare trade altrui»): il builder del Mercato in modo admin. Si parte senza squadre, fino a 4 squadre qualsiasi, con gli stessi controlli dal vivo (cap, slot, ruoli, Stepien); «Rivedi e manda» la manda sempre come admin (pannello › Trade › Import), e la bozza torna con «✅ Ufficializza ora» (o «Manda per voto GM»; a trade chiuse il bot chiede se forzarla). Oppure si incolla il testo di una trade, come per `/import_trade`. Dal Mercato il builder resta quello del GM.
- **Mini app, Home di Gestione: le richieste agli admin** (Luca 25/12: «sulla home devono essere presenti le richieste pending fatte al gruppo admin»): in cima le trade in attesa degli admin, con «✅ Approva» e «❌ Rifiuta» dopo una conferma (lo stesso bottone del gruppo, che controlla lui se la trade è ancora da decidere); poi le richieste aperte (DPE, cambio ruolo, decadimento, 10-day) e gli accessi al bot, con da quanti giorni aspettano (in rosso da 5: a 7 scadono). Quelle si decidono dal messaggio nel gruppo admin, dove il bottone porta i dati della richiesta. Azione `gestione.richieste` del principale.
- **Mini app, Home del GM: le trade arrivate** (Luca 25/12: «così come anche in home dei GM richieste di trade arrivate»): la scheda «🔁 aspetta te» dice cosa prevede la trade e ha «✅ Accetto» e «❌ Rifiuto» (dopo una conferma: lo stesso bottone del bot, che controlla lui che sia la tua squadra e che si possa ancora votare; col rifiuto il bot chiede se secco o con una nota), più «Rivedi» (`/my_trades`). `contesto.lega` del principale dà anche nome e contenuto delle trade da votare.
- 📣 Per i GM: le trade che aspettano il vostro voto in Home, con cosa prevedono e i bottoni per accettare o rifiutare; per gli admin, in Gestione le trade da ufficializzare (anche di altri) e in Home le richieste che aspettano.

## v9.4.27 (2026-12-25)

- **Infortunati: il testo delle voci ESPN** (Luca 25/12: «questi report così fanno ridere… sembra il nome: Knee Sorber, Groin Strain Peterson»): ESPN dà il tipo («Knee»), il dettaglio («Strain», a volte «Not Specified») e il commento, che comincia col cognome; si incollavano con uno spazio. Ora si salvano separati, «Knee — Sorber underwent…» («Not Specified» via: `shared/infortunio.py`, usato da loucabot quando legge ESPN). In `/status`, `/status_player` e negli avvisi di IPanchinari il tipo è in grassetto e il commento in corsivo, tagliato alla fine di una frase o a una parola con «…» (prima a 160 caratteri, a metà parola: «Locked On Podcast Netwo»); nelle righe corte (scheda del giocatore, prestazione, watchlist) solo il tipo. Le voci salvate prima restano come sono, e il passaggio al formato nuovo non conta come un aggiornamento di ESPN nella cronologia di `/status_player`.
- 📣 Per i GM: gli status degli infortunati si leggono meglio: «Knee · Sorber underwent…» invece di «Knee Sorber underwent…».

## v9.4.28 (2026-12-25)

- **Infortunati: il commento intero, espandibile** (Luca 25/12: «e perché tagli il testo? Quella classica cosa che si dovrebbe fare con testo da compattare»): in `/status`, `/status_player` e negli avvisi di IPanchinari il commento di ESPN non si taglia più: va intero, col tipo in grassetto, in un blocco espandibile di Telegram (`<blockquote expandable>`: le prime righe e «mostra tutto»). Si accorcia, a una frase o a una parola, solo se il messaggio intero non starebbe nei 4096 caratteri di Telegram (`infortunio.entro`). Nelle righe corte resta solo il tipo.
- 📣 Per i GM: in /status il commento degli infortuni è intero, in un riquadro che si apre toccandolo.

## v9.4.29 (2026-12-25)

- **Mini app, loghi e foto su Telegram Desktop** (Luca 25/12: «da pc, Linux almeno, non mi carica loghi e foto giocatori ma i placeholder»): le immagini passano da `/img` col gettone nel cookie `fb_img` (v9.4.4, così il telefono le tiene in cache); Telegram Desktop non tiene quel cookie e `/img` rispondeva 401. Ora alla prima immagine che non arriva la pagina la riprova col gettone nell'indirizzo (`?t=`, come prima della v9.4.4, già accettato dal server) e da lì usa sempre quello; sul telefono non cambia niente.
- **Nomi con lettere cirilliche** (Luca 25/12, dal controllo «nome sul foglio diverso»: «Egor Dёmin» nei bot, «Egor Dëmin» sul foglio): la «ё» nei bot era quella cirillica, identica a vederla; togliendo gli accenti spariva, e il nome cercabile era «egor dmin» (cercando «Demin» non si trovava). Ora le lettere cirilliche uguali alle latine valgono come quelle latine in tutte le normalizzazioni (`shared/lettura.SOSIA`, `utils.normalizza` del principale e del bot aste, `shared/squadre.normalizza`). Il nome già salvato si corregge una volta nel database.
- **`/status_player`: il commento di adesso** (Luca 25/12, su Jayden Quaintance: «in base a cosa questo rientro previsto»): il rientro previsto è quello che dà ESPN (`returnDate` della voce), ora scritto «rientro previsto da ESPN»; e sotto «Adesso» c'è anche il commento di ESPN, che prima usciva solo negli aggiornamenti della settimana (senza aggiornamenti non si vedeva).
- **Canale aste: lo storico delle offerte espandibile** (Luca 25/12): nel messaggio di ogni asta lo storico è in un blocco espandibile (le prime righe e «mostra tutto»), col numero delle offerte; offerta attuale e scadenza restano in vista.
- 📣 Per i GM: nella mini app da Telegram Desktop si vedono i loghi e le foto dei giocatori; sul canale aste lo storico delle offerte si apre toccandolo; Egor Dëmin si trova anche scrivendo «Demin».

## v9.4.30 (2026-12-25)

- **Dashboard › Dati: il navigatore delle pagine** (Luca 25/12: «un navigatore migliore delle pagine, potendo inserire un numero, nelle tabelle che si allungano»): ⏮ prima, ◀, il numero della pagina da scrivere (Invio, o uscendo dal campo; tenuto tra 1 e l'ultima), ▶, ⏭ ultima.
- 📣 Per i GM: niente di nuovo per voi.

## v9.4.31 (2026-12-25)

- **Mini app, lo status nella scheda del giocatore** (Luca 25/12: «qui non l'hai sistemato»): la lista «Status» della scheda aveva il suo codice e mostrava ancora il testo incollato e tagliato a 160 caratteri. Ora `giocatore.status` dà tipo e commento separati e la scheda li mostra come nei bot: il tipo in grassetto e il commento intero; senza aggiornamenti nella settimana, il commento di adesso.
- **Le voci salvate prima della v9.4.27** («Achilles Surgery DiVincenzo (Achilles) is listed…»): col nome del giocatore il tipo si ritrova (è quello prima del cognome, se è corto: al massimo quattro parole), in `/status`, `/status_player`, negli avvisi di IPanchinari e nella mini app. Se il commento non comincia col cognome resta tutto commento, come prima.
- 📣 Per i GM: anche nella scheda del giocatore della mini app lo status ha il tipo di infortunio in grassetto e il commento intero.
