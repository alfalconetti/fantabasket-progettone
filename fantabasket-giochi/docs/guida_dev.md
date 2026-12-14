# QF Games — guida per il dev

## 0. Impostazioni (v8.3.0: tutto configurabile, in un file solo)

`impostazioni.py`: ogni numero dei giochi ha una chiave (`DEFAULT`: valore di partenza, tipo, descrizione). I valori
stanno in **`config/giochi/giochi.json`** sul server (`GIOCHI_CONFIG_PATH` per un altro percorso; non sta nel repo né
negli zip; esempio completo `giochi.json.esempio`); le chiavi che mancano hanno il valore di partenza.
- A mano: vale entro 5 secondi. Valori sbagliati: ignorati, un avviso nel log (una volta per versione del file).
- Dal bot: `/dev_giochi_imposta CHIAVE VALORE` **scrive nel file** (`imposta`: rilegge il file com'è, tiene le altre
  chiavi e quelle «_…», scrive un temporaneo e lo sostituisce, poi chown al proprietario della cartella: il bot gira
  da root); `default` toglie la chiave. Se il file non si legge non lo sovrascrive (errore al dev).
- Compose: `./config/giochi:/config/giochi` montata in scrittura solo per il servizio `giochi` (il resto di
  `/config` in sola lettura). `deploy.sh` crea la cartella col tuo utente e controlla il JSON.
- `migra_dal_database` all'avvio: i valori della tabella `giochi_impostazioni` (versioni di prima) passano nel file,
  se la chiave non c'è già; la tabella si svuota.
- `/dev_giochi` mostra tutto e da dove arriva (📄 giochi.json, 💻 codice).
Le prove forzano alcuni tempi con variabili dei moduli (`sfide.SECONDI`, `handlers.COOLDOWN`, `player.SECONDI_PROVA`,
`player.PAUSA_PROVA`): `None` = impostazione; il file delle prove è in una cartella temporanea (`tests/run.sh`).

## 1. Dove sta

`fantabasket-giochi/`, servizio `giochi` del compose. Token in `secrets/bot_token_giochi.txt`.
`config/` e `shared/` montati in sola lettura, foto dei giocatori da `config/foto`.

| File | Cosa fa |
|---|---|
| `bot.py` | avvio: database, filtri comuni (solo lega, gruppo admin), handler, comandi dev comuni, sentinella |
| `config.py` | globals, squadre, GM, dev, canale log (`log_channel_id_giochi`, se no quello del principale), versione |
| `db.py` | pool PostgreSQL e tabelle `giochi_*` (`migra`, all'avvio) |
| `impostazioni.py` | le soglie dei giochi, nel database, cambiabili dal dev |
| `handlers.py` | menu, schede, classifiche, comandi e bottoni |
| `comandi.py` | il menu «/» (GM e dev) |
| `giochi/__init__.py` | `GIOCHI`: l'elenco dei giochi (un modulo per gioco) |
| `giochi/hol.py`, `hol.typ` | Higher or lower: giocatori, partita, card (anche della sfida) |
| `giochi/player.py`, `player.typ` | Indovina il /player: giocatori, nomi, partita, indizi, card (copia di `shared/giocatore.typ`) |
| `sfide.py` | 1 contro 1: stato e regole della sfida, per ogni gioco |

## 2. Database

- `giochi_partite`: una riga per partita (`gioco`, `modo`, `uid`, `team_id`, chat e messaggio, `seme`, `passo`, `serie`,
  i due giocatori `a`/`b`, `visti`, `fase` domanda/avanti/fine; dalla v8.4.0 una risposta giusta passa subito alla domanda dopo (`_passa`), `avanti` resta solo per i vecchi bottoni ➡️ Avanti; v8.5.0 `stato` in_pausa: ⏸️ nel gruppo, `metti_in_pausa`/`togli_pausa`, non blocca il gruppo (`gruppo.occupato` guarda le aperte e chiude le pause più vecchie di `hol.pausa_max`), si riprende solo a gruppo libero, `stato` aperta/finita/abbandonata).
- `giochi_record`: record per (`uid`, `gioco`, `modo`).
- `giochi_sfide` (v8.1.0): una riga per sfida: chat, messaggio della sfida aperta (`lobby_id`) e card (`card_id`), i due GM, seme, round, `stato_gioco` (JSON del gioco), risposte del round `r1`/`r2`, giuste `g1`/`g2`, `punti1`/`punti2` (la serie di ognuno), `battito` (v8.1.3: ultimo giro del conto alla rovescia), `fase` attesa → domanda ⇄ rivelata → finita (o scaduta, ritirata, annullata), `esito` 1/2/pari, `scadenza` (della sfida aperta o del round).
- `giochi_impostazioni`: le soglie cambiate dal dev (chiave, valore JSON, chi, quando); le altre hanno il valore di partenza.

## 2b. Utente PostgreSQL (v8.11.0)

Il bot si collega come `giochi` (compose: `DATABASE_URL` e `secrets/pg_password_giochi.txt`). `setup_db.sql`, eseguito da deploy.sh a ogni rilascio che riavvia i giochi (e a mano dopo un ripristino, RECOVERY 3.3): `giochi` è proprietario delle tabelle `giochi_*` e della funzione `giochi_numero`, ha CREATE sullo schema (le tabelle nuove dei giochi), e su tutto il resto solo SELECT, anche sulle tabelle future (privilegi di default). Una tabella nuova dei giochi va chiamata `giochi_…`. Prova: `giochi_utente_pg`.

## 3. Aggiungere un gioco

Un modulo in `giochi/` con `GIOCO`, `NOME`, `EMOJI`, `DESCRIZIONE`, `MODI`, `classifica(modo)` e `record(uid, modo)`,
registrato in `giochi/__init__.py`; i suoi bottoni in `handlers.py` (prefisso suo) e le sue soglie in `impostazioni.DEFAULT`.
Menu, scheda e classifiche lo prendono da `GIOCHI`. Per il 1 contro 1 il gioco dà anche `segna_record`, `bottoni_risposta`, `sfida_inizio`, `sfida_giusto`, `sfida_avanti`, `sfida_risposta`, `sfida_carta` (vedi `hol.py`): `sfide.py` e i bottoni `sf:` sono gli stessi per tutti i giochi.

## 4. Higher or lower (`giochi/hol.py`)

- **Attuale**: fantamedia ESPN della stagione (`elenco_giocatori`), chi ha almeno `hol.attuale.soglia_partite` delle
  partite della sua squadra NBA.
- **Storica**: Basketball-Reference **senza la stagione in corso** (v8.3.0), una riga per giocatore e stagione (TOT se ha cambiato squadra). Una stagione vale
  se ha almeno `hol.storica.soglia_partite` delle partite (il massimo di quella stagione). Ammessi: almeno
  `hol.storica.min_stagioni` stagioni valide nella top N dell'anno, N da `hol.storica.fasce` (`[anno_fine, N]`,
  anno di Basketball-Reference = anno di fine stagione). **Picco**: la stagione valida migliore; **media**: pesata sulle partite.
- **Prime** (v8.10.0, Luca 09/12): tra gli ammessi della storica, chi ha almeno `hol.prime.min_carriera` (10) stagioni;
  il valore è la media migliore su `hol.prime.stagioni` (6) stagioni consecutive della sua carriera, pesata sulle partite.
- **Media di un anno** (v8.10.0): la modalità salvata è `anno:2016` (2015-16), una per stagione: record per stagione in
  `giochi_record` (modo `anno:2016`), `hol.classifica("anno")` il migliore di ognuno con `stagione`, `hol.classifica("anno:2016")`
  quella di una stagione (`/classifica_hol_anno [2015-16]`, `hol.leggi_stagione`). I giocatori: i primi `hol.anno.top` (80)
  della stagione per fantamedia con almeno `hol.storica.soglia_partite` delle partite; si scelgono le stagioni con almeno
  `hol.anno.min_giocatori` (40) giocatori (`hol.stagioni_anno`). `hol.valido(modo)`, `hol.base(modo)`, `hol.femminile(modo)`,
  `hol.etichetta(modo)`. La stagione si sceglie coi bottoni: `hol:y:DOVE` (decenni), `hol:y:DOVE:DECENNIO` (stagioni),
  DOVE `n` partita (`hol:n:anno:2016`), `s` sfida (`qf:s:hol:anno:2016`), `c` classifica (`hol:k:2016`); `anno:caso` = 🎲.
  `/hol anno [2015-16]`. Basketball-Reference letta una volta per stagione (`hol._bref`).
- Giocatori in memoria per giorno; si svuota quando il dev cambia un'impostazione.
- Partita: seme casuale, scelta con `Random(f"{seme}:{passo}")` (stessa sequenza a parità di seme: servirà per l'1 contro 1),
  ultimi 40 giocatori esclusi. La risposta è un `UPDATE … RETURNING` sulla fase: due tocchi non contano due volte.

## 4b. 1 contro 1 (`sfide.py`, v8.1.0)

- Lancio dalla scheda nel gruppo (`qf:s:GIOCO:MODO`), messaggio con `sf:ok:ID` (accetta, il primo GM diverso da chi l'ha lanciata) e `sf:no:ID` (ritira). Poi la card con `sf:r:ID:ROUND:su|giu`.
- Ogni passaggio è un UPDATE condizionato su fase e round (risposta una volta, round chiuso una volta sola anche se il tempo scade insieme all'ultima risposta).
- Tempo: task asyncio del processo (`handlers._orologio`, `_scadenza_lobby`): 60 s a round (`sfide.SECONDI`), didascalia ogni 10 (`OGNI`), 10 minuti per accettare (`LOBBY`), 4 s con la risposta in vista (`PAUSA`). All'avvio `handlers.al_avvio` **riprende** le sfide aperte (v8.1.3, `sfide.riprendi`): il conto alla rovescia segna `battito` a ogni giro, e al riavvio la scadenza del round si allunga di `NOW() - battito` (al massimo un round intero da adesso, almeno `OGNI` secondi); round con tutte e due le risposte → si chiude; `rivelata` → round dopo; `attesa` → scade alla sua scadenza; spento tra «Accetto» e la card → la card adesso.
- Stessa sequenza di una partita da solo con lo stesso seme (`Random(f"{seme}:{passo}")`).

- **Flood control** (v8.1.1): nei gruppi Telegram accetta circa 20 modifiche al minuto. **Cooldown per gruppo** `COOLDOWN` = 4 s: ogni aggiornamento prenota il turno con `_prenota` (senza await in mezzo). Tocco della partita da solo col gruppo occupato: rifiutato prima di salvare (`_libera` restituisce il turno se il tocco finisce in errore); aggiornamenti automatici (sfide, sfida aperta e scaduta, card nuova): `_nel_turno` aspetta, in ordine; conto alla rovescia: salta. In privato nessun limite. Poi `_modifica` (RetryAfter: avvisa, aspetta, riprova fino a 3 volte; NetworkError/TimedOut, v8.8.6: riprova dopo 1-2 s, all'ultimo avvisa «⚠️ Problema di rete: la mossa è salvata, tocca di nuovo un bottone» e solleva; BadRequest «not modified» non è un errore); anche `inizia` riprova l'invio.
- **Card rimasta indietro** (v8.8.6): i bottoni della risposta portano il numero della domanda, `hol:r:ID:PASSO:su|giu` (i vecchi `hol:r:ID:su` valgono ancora). `hol.rispondi(..., passo)` solleva `hol.Indietro` se la domanda è un'altra, e gli UPDATE hanno `AND passo = %s`: un bottone vecchio non risponde mai a una domanda che non si è vista. Su un errore di un bottone `r`/`a` di chi gioca, `_rinfresca` rimette la card com'è adesso: fase `avanti` rimasta a metà → `_passa`; domanda → card coi bottoni giusti; finita → didascalia e bottoni della fine (Rigioca, Recap); in pausa → Riprendi. Il bottone di un altro dà solo l'avviso.

## 4c. Indovina il /player (`giochi/player.py`, v8.2.0)

- Giocatori: quelli di Higher or lower attuale, con l'id dell'anagrafica e la fantamedia (`giocatori(modo)`), filtrati per livello (`MODI` facile / medio / difficile / impossibile, soglie `player.soglia_*`; le partite di prima «attuale» sono passate a impossibile in `db.migra`); la scheda è `shared/giocatore.dati_scheda` (in memoria per la partita).
- Partita in `giochi_partite` (gioco `player`): `stato_gioco` = {giocatori, punti, esiti} (v8.3.0: `player.giocatori` card, una per giocatore, un messaggio ciascuna); `a` = id del giocatore della card in corso, `passo` = step (1-8), `errori` e `visti` (nomi provati) della card, `serie` = punti fatti, `scadenza`/`battito` del prossimo passaggio; `fase` domanda (card in corso), pausa (soluzione in vista, poi `prossima_card`), fine.
- 1 contro 1 in `giochi_sfide` (gioco `player`, bottoni `sp:`): `stato_gioco` = {meglio_di, gid, passo, errori e tentati per «1»/«2», visti, esiti}; `round` = card; `punti1/2` = card vinte; fase attesa → domanda ⇄ rivelata → finita. Vince la card chi indovina per primo; tutti e due senza tentativi o tempo finito → «nessuno», non conta; vince chi arriva a meglio_di//2+1.
- Gli step: `player.sequenza` (v8.5.0, [nome, [campi]]; i campi in `impostazioni.CAMPI`, tutti una volta sola: `u5` è il riquadro Ultime 5, `mp` Migliore e Peggiore), `sequenza()`/`n_step()`/`nome_step()`; secondi e punti uno per step da `player.indizi_secondi`, `player.punti` (se la lunghezza non torna: quelli di partenza o l'ultimo valore, con un avviso nel log). `avanza(pid, passo)` una volta sola per indizio; `prova(pid, uid, testo)` un messaggio di chi gioca (`riconosci`: 1-4 parole del nome, apici; se nessuna esatta `distanza`: suono, errori contati anche sul suono, somiglianza, inizio della parola, ognuna nelle impostazioni `player.fuzzy*`; tra più giocatori i più vicini, poi quello del livello).
- `handlers`: `_APERTE` (chat, uid) → partita, per scartare gli altri messaggi senza database; `_ritmo_player` il tempo; `_aggiorna_player` prende il turno nel gruppo, rilegge e ridisegna; `msg_player` (MessageHandler sul testo); `riprendi_player` all'avvio.
- Nel gruppo: una partita alla volta di questo gioco, da solo o sfida (`occupato`); il bot deve ricevere i messaggi (privacy disattivata in BotFather, o amministratore).
- La card `player.typ` è una copia di `shared/giocatore.typ` con `su(k)` (scoperto), `evid(k, …)` (bordo verde dei campi dello step appena uscito, `dati.nuovi`) e la striscia di QF Games: se cambia la scheda di /player, cambia anche questa.

## 4d. Archivio delle mosse (`mosse.py`, v8.3.7)

Tabella `giochi_mosse`: una riga per mossa (quando, gioco, modo, tipo partita/sfida, ident, uid, team, card, indizio,
bersaglio, risposta, testo scritto, giusto, esito). Higher or lower: ogni risposta (in sfida alla chiusura del round,
risposta vuota = tempo). Indovina il /player: ogni tentativo che conta (non gli ambigui né i nomi già provati) e una
riga per l'esito di ogni card (uid vuoto nelle sfide). `mosse.segna` non ferma mai la partita: errori nel log.

## 4e. Nel gruppo una partita alla volta (`gruppo.py`, v8.3.9)

`gruppo.occupato(chat, uid)`: una partita aperta di un altro (`giochi_partite`, qualsiasi gioco) o una sfida attiva
(`giochi_sfide`, attesa/domanda/rivelata) occupa il gruppo; Higher or lower da solo fermo da più di
`hol.gruppo_inattiva` secondi si chiude lì. La usano `hol.nuova`, `player.nuova`, `sfide.apri`, `player.sfida_apri`.

## 4f. Fantaschedine (`schedine.py`, v8.13.0; bottoni v8.13.1; tutte le notti v8.14.0; grafica v8.15.0)

Le quote e gli esiti li fa **loucabot** (`fantabasket-loucabot/quote.py`: `lega_quote`, `lega_quote_giocatori`, `lega_quote_storico`, `lega_quote_stato`, job ogni 5 minuti); qui saldi, schedine e pagamenti, nelle tabelle `giochi_fs_*` (`schedine.migra`, chiamato da bot.py). Numeri: `shared/schedine_regole.py`, chiavi `schedine.*` di giochi.json (in `impostazioni.DEFAULT`, quindi `/dev_giochi_imposta schedine.margine_giocatori 0.12`; loucabot le legge dallo stesso file, in sola lettura, al più ogni 30 secondi).
- `giochi_fs_movimenti`: il saldo è la somma (ricarica, puntata, vincita, rimborso, annullo, correzione), per stagione e per persona (uid). `ricarica`: una per mezzo mese (v8.27.0: `periodo_ricarica`, dal 1° alle 10:20 chiave `ricarica:STAGIONE:AAAA-MM:UID` come prima, dal 15 alle 10:20 `ricarica:STAGIONE:AAAA-MM-15:UID`), `schedine.ricarica` = 200; `job_ricarica` ogni giorno alle 10:20 (`ricarica_giochi` in `shared/regole.py`) e all'avvio dà con `ricarica_tutti` la ricarica a ogni GM e ospite che non l'ha ancora; resta anche al primo uso; solo in `FASI` (regular season).
- `giochi_fs_bozze` (la schedina in preparazione, JSON), `giochi_fs_schedine` (puntata, quota giocata, stato aperta/vinta/persa/rimborsata/annullata, `vincita` pagata finora, `annunciata`), `giochi_fs_eventi` (tipo partita/giocatore, `rif` = id del mercato di loucabot, scelta, quota, `esito`, `versione` = l'`esito_versione` del mercato visto).
- `controlla`: propria partita (`team_id` in casa/trasferta), propri giocatori, partita + suoi giocatori, `schedine.max_giocatori_partita`, `schedine.max_giocatori_nba`, `schedine.max_eventi`. `gioca` rilegge le quote: se una è cambiata la salva nella bozza e chiede di confermare. `aperto`: fase, `lega_quote_stato.aperto` e una partita NBA iniziata da meno di 8 ore e non finita (riletto qui, lo stato di loucabot può avere 5 minuti).
- `paga` (job ogni 5 minuti, `job_paga`): le schedine aperte e quelle con un evento il cui mercato ha cambiato `esito_versione`; `conto` = persa se un evento è perso, aperta se uno manca, rimborsata se tutti rimborsati, se no puntata × quote dei vinti. La differenza con `vincita` va in un movimento (vincita/rimborso, o correzione se la schedina era già decisa): il saldo può andare sotto zero. Messaggio in privato; nel gruppo (`gruppo_lega_id`) `testo_vincita` una volta, solo con almeno 2 eventi.
- `pubblica_quote` (alle `orari.quote_gruppo`, 10:20): il messaggio delle partite (`giochi_fs_messaggi` `quote_partite`: modificato se la giornata è la stessa) e il .md dei giocatori della notte (`md:NOTTE`, uno per notte).
- **Bottoni delle quote** (v8.13.1, Luca 11/12, mockup approvato): `_Bottoni(uid)` legge una volta bozza e `chi`, e per ogni quota `stato`: in schedina con quella scelta → «✅ LETTERA · …» (`LETTERE`, l'indice nella bozza); se no prova la bozza senza quel mercato più la scelta con `controlla(…, cache)` (i mercati letti una volta sola) → «🔒 …» se non va. Il tocco (`fs:add`) chiama `tocca`: la scelta già dentro esce, se no `aggiungi`; errore → solo l'avviso a comparsa («🔒 motivo», niente nel testo, Luca 11/12), se no il messaggio si ridisegna (`testo_partite` o `testo_giocatori` della stessa pagina, che viaggia nel callback). In fondo `riepilogo` («🎟 Schedina · N eventi · quota»). `testo_schedina`: eventi a lettere in due righe (`descr2`: evento, scelta), «🗑 Togli A», puntata «💰 N» / «✅ N», «✅ Gioca N → vincita». `descr` (salvata in `giochi_fs_eventi`, per Le mie e il gruppo) senza ripetere la squadra: «vince X (in casa con Y)».
- **Notti e puntata** (v8.14.0): `giocatori()` di tutte le notti attive; `testo_giocatori` una pagina per (notte, partita del fanta), con una riga di bottoni per notte (salta alla prima pagina di quella notte) quando sono più di una; `descr`/`descr2` con la notte. Gli esiti dei giocatori arrivano da loucabot alla convalida, quindi `paga` paga tutto a fine giornata (provvisori in Le mie). `max_puntata(uid)` = il più alto tra `schedine.max_puntata` e `schedine.max_puntata_saldo` × saldo (bottone col massimo se supera 50); `md_giocatori` una sezione per notte, mandato ogni mattina con le notti che mancano (`md:PRIMA_NOTTE`).
- **Grafica** (v8.15.0, Luca 11/12, mockup approvato): `schedina.typ` (Typst, come `storico.typ`, PNG a 220 ppi) coi dati di `dati_grafica(sid)` (eventi a lettere con `descr2`, esito definitivo o provvisorio con «prov.», dettaglio: fantapunti fatti o punteggio da `lega_risultati`; vincita possibile o vera). `manda_immagine` compila in un thread e manda la foto (False se non riesce: chi chiama manda il testo). Dopo ✅ Gioca in privato; `fs:img:ID` da Le mie (solo le proprie); `job_paga` nel gruppo con la didascalia (se no `testo_vincita`). Pagina dei giocatori: riga delle notti sempre in cima (📍/📅, tre per riga), nomi numerati nel testo, bottoni «N Over q» / «N Under q». `/puntata` senza numero: `testo_schedina`.
- **Nel gruppo** (v8.13.1): il bottone 🎟 del menu c'è anche lì, ma `cb_schedine` non modifica mai un messaggio di gruppo (saldo e schedina sono di chi tocca): risponde con `answer(url=t.me/BOT?start=fs)`, che apre il privato; `/start fs` (`handlers.cmd_giochi`) apre il menu delle Fantaschedine. Se Telegram rifiuta l'url, l'avviso «scrivimi /fantaschedine».
- Bottoni `fs:home`, `fs:par`, `fs:gio:PAGINA`, `fs:add:p:ID:c|t`, `fs:add:g:ID:o|u:PAGINA`, `fs:sch`, `fs:del:I`, `fs:svu`, `fs:pun:N`, `fs:gioca`, `fs:ann:ID`, `fs:mie`, `fs:cla:s|t`, `fs:ban`. I handler di `schedine.py` si registrano prima di quelli di handlers.py (il MessageHandler del /player).

## 4g. Totofantabasket (`toto.py`, v8.16.0)

Luca 11/12, mockup approvato. Tabelle: `giochi_toto_colonne` (scelte = 12 caratteri «1»/«2» nell'ordine di `lega_partite.id`, costo, `giuste` e `vincita` dopo la convalida), `giochi_toto_bozze` (la colonna in preparazione, «.» = da scegliere; vale solo per la sua giornata), `giochi_toto_giornate` (colonna giusta, raccolta, `premi` = {12/11/10: colonne, totale, a_testa, riporto}), `giochi_promemoria` (uid, chiave, attivo; senza riga = acceso; generica per i prossimi giochi), `giochi_toto_inviati` (promemoria già mandati). Numeri in `shared/schedine_regole.py`: `toto.jackpot_fisso` 50 (v8.19.0, v8.19.1: aggiunto ogni giornata con almeno una colonna al montepremi e diviso tra le fasce come la raccolta, `fisso`, `premio_12`; una fascia vuota passa avanti col resto), `toto.costo` 5, `toto.max_colonne` 10, `toto.parte_12/11/10` 0,50/0,30/0,20.
- `aperta`: la prima giornata di regular season con la prima partita NBA (`chiusura`: `MIN(nba_partite.inizio)` tra `dal` e `al`) ancora da iniziare. `scegli` (tocco: mette, cambia, ritocco toglie), `gioca` (completa, al massimo `toto.max_colonne`, ricarica e saldo delle Fantaschedine, movimento «toto» senza `schedina_id`, quindi fuori dalla classifica delle schedine).
- `paga` (job ogni 5 minuti): rifà tutta la stagione in ordine di giornata. `giusta` solo con tutte le partite convalidate; per ogni fascia totale = raccolta × parte + riporto della fascia; nessuno → riporto alla prossima decisa. Le differenze con `vincita` vanno nel saldo («toto_vincita», poi «toto_correzione»). Le giornate decise per la prima volta → `testo_esito` nel gruppo (`giochi_fs_messaggi` `toto_esito:S:G`, una volta).
- `mattina` (alle `orari.quote_gruppo`, se la giornata aperta chiude entro 20 ore): `testo_apertura` nel gruppo (`toto_apertura:S:G`) e `testo_promemoria_giornata` a `destinatari` (GM e ospiti senza colonne, promemoria acceso, non ancora avvisati).
- Bottoni `tt:home`, `tt:s:I:1|2`, `tt:svu`, `tt:gioca`, `tt:mie`, `tt:cla`; nel gruppo aprono il privato (`/start tt`). Comandi `/totofantabasket` (`/toto`), `/guida_toto`, `/promemoria [CHIAVE sì|no]`. Menu di QF Games: 🎰 accanto a 🎟.

## 4h. Grafiche (`grafiche.py`, `grafiche.typ`, `toto.typ`, v8.17.0)

Luca 11/12 («un po' di grafica in generale»; prototipi approvati). `grafiche.compila(tpl, dati)` (Typst, PNG a 200 ppi), `foto` (compila in un thread e manda; None se non riesce: chi chiama manda il testo di prima), `modifica` (`editMessageMedia`: sostituisce la foto di un messaggio già mandato). `grafiche.typ`: `classifica` (podio dei primi 3 e righe; `classifica_schedine`, `classifica_toto`), `quote` (le partite con 1 e 2, la favorita in rosso; `quote_partite`), `banco` (barre puntato/pagato per mercato; `banco`). `toto.typ`: `colonna` (`toto.dati_colonna`: le 12 scelte, verdi/rosse e la giusta dopo la convalida), `apertura` (`dati_apertura`: jackpot e fasce), `esito` (`dati_esito`: colonna giusta, fasce, vincitori).
- Dove: `/classifica_schedine` e `/banco_schedine` mandano l'immagine; nei menu il bottone 🖼 (`fs:gcl:s|t`, `fs:gban`, `tt:gcl`, `tt:img:ID` da Le mie colonne, solo le proprie); dopo 🎰 Gioca la colonna; nel gruppo apertura ed esito del Totofantabasket.
- **Riepilogo della giornata** (v8.18.0, Luca 11/12): `job_paga` non manda più una foto per schedina nel gruppo; chi vince riceve in privato il biglietto (`manda_immagine`, se no il testo). `giornate_da_riassumere` = giornate (l'ultima giornata degli eventi di una schedina, `schedine_giornata`) con schedine decise e nessuna aperta, senza `fs_riepilogo:S:G` in `giochi_fs_messaggi`; `grafiche.riepilogo_schedine` (tipo `riepilogo`: vincenti da 2 eventi per vincita, la più grossa, la quota più alta, schedine, vinte, banco della giornata), una volta.
- **Niente live** (v8.21.0, Luca 12/12): `aperto` chiude anche quando `chiusura()` (lega_quote_stato «chiude», scritto da loucabot: la prima palla a due della giornata) è passata, e il motivo viene da lega_quote_stato «motivo»; `testo_chiusura` («⏳ Si gioca fino a …») nel menu, nelle partite, nei giocatori e nella schedina, e nella didascalia dell'immagine delle quote. `pubblica_quote` lavora solo ad aperto; `job_aggiorna_quote` (ogni ora, tra le 9 e le 23) la chiama: il primo messaggio della giornata anche se apre dopo le 10:20, poi la stessa immagine sostituita. Il .md dei giocatori è uno per giornata (`md:gN`), con tutte le notti; dalla v8.22.1 la chiave si prenota (INSERT … ON CONFLICT DO NOTHING) prima di mandarlo, e se il messaggio delle quote della giornata c'è già ma la modifica non riesce non se ne manda uno nuovo. Il promemoria del Totofantabasket dice che alla stessa ora chiudono anche le Fantaschedine.
- Quote nel gruppo: `pubblica_quote` manda la foto (`giochi_fs_messaggi.valore` = «GIORNATA|foto|IMPRONTA», l'impronta delle quote); se è la stessa giornata la sostituisce; `job_aggiorna_quote` ogni ora la sostituisce solo se l'impronta è cambiata, mai un messaggio nuovo. I messaggi di testo di prima (valore senza «|foto») si modificano ancora come testo.

## 4i. Salute dei giochi (`salute.py`, v8.20.0)

Luca 11/12 («un report giornaliero delle partite fatte per capire lo stato di salute dei giochi»; mockup approvato). `giochi_salute_eventi` (quando, chiave, livello avviso/errore; tenuti 60 giorni): `Contatore` è un handler di logging sul logger radice (WARNING e più, tranne gli avvisi di httpx/telegram/apscheduler), la chiave è il testo prima dei «:» coi numeri tolti (`chiave`); `conta` dalle parti senza avviso: tocco rifiutato nel gruppo (`handlers._prenota`), Telegram che fa aspettare (RetryAfter), card non aggiornata dopo 3 tentativi di rete, promemoria non consegnato (`toto.mattina`). Niente ricorsione (thread-local).
- `numeri(dal, al)`: partite per gioco e modalità (iniziate, finite, lasciate), sfide (lanciate, accettate, finite, scadute o ritirate), persone (partite, sfide, schedine, colonne) e chi è nuovo (prima partita o sfida nel periodo), tempo giocato e per persona (`statistiche._durata_partita`), record del periodo (con «il migliore di tutti»), schedine (giocate, persone, puntato; decise: pagato e banco), ricariche, saldi sotto zero, colonne, eventi.
- `report` (alle `orari.report_giochi`, 19:30, sul canale log dei giochi, `job_report`): le 24 ore prima, con la media dei 7 periodi prima (↑ ↓ = un quarto sopra o sotto, = in mezzo) e ⚠️ se ci sono errori, almeno 3 grafiche non venute o nessuna partita da 3 giorni. La domenica anche `settimana` (grafiche.typ, tipo `settimana`: totali, giorno per giorno, chi ha giocato di più, giochi, problemi).

## 5. Comandi dev

- **Per persona** (v8.9.0, Luca 08/12: «per i GM doppi contare per persona»): partite, record, classifiche, sfide (`sfide.bilancio` per uid) e /stats_giochi sono di chi gioca, non della squadra. `persone.py`: `nome(uid, team_id)` → «Squadra», o «Squadra (Nome)» quando nella squadra giocano almeno due GM (`giocano`: partite o sfide), col nome Telegram (`giochi_nomi`, salvato da un TypeHandler in bot.py, gruppo -100, solo per i GM di squadre con più GM; stesso nome → nome e cognome; mai visto → «GM 2»). Due GM della stessa squadra non si sfidano (`sfide.accetta`). /stats_giochi SQUADRA con più GM: un messaggio per GM; col nome Telegram di uno (`persone.cerca`): solo lui.
- `/stats_giochi` (v8.8.0, per tutti, anche nei gruppi): `statistiche.py`, solo lettura. Per modalità partite, record, medie; dall'archivio risposte giuste (Higher or lower), giocatori indovinati e step medio (Indovina); sfide con punti e posto; tempo giocato (v8.8.7) = somma degli intervalli tra le mosse dell'archivio, ognuno al massimo `giochi.tempo_max_mossa` (120 s), senza le pause (mosse pausa/ripresa); senza archivio (prima del 07/12) inizio → fine, e una partita chiusa senza finire fino all'ultima mossa (`aggiornata`, non `finita`, che è quando si chiude); `statistiche.dati(uid, team_id)` per persona (v8.9.0); le sfide da `giochi_sfide.iniziata` (v8.8.0; prima dalla prima mossa o da quando sono aperte).
- Ospiti (v8.8.0): `shared/solo_lega` li lascia passare (`installa(app, bot="giochi")`); qui sono una squadra finta `ospite:ID` col loro nome (`config.ospiti_come_squadre`, `squadra_del_gm`, `nome`): stesse tabelle e classifiche dei GM. Tolto da globals.json, le sue partite restano come «Ospite».
- Cache dei giocatori (v8.8.0): Higher or lower attuale, i livelli e le schede di Indovina si ricaricano quando arrivano tabellini nuovi (`hol.versione_tabellini`: `MAX(nba_partite.tabellino)`, guardato al più ogni 5 minuti); le storiche una volta per stagione.
- **Comandi admin di Fantaschedine e Totofantabasket** (v8.22.0, Luca 12/12; `admin_giochi.py`, solo admin e dev, solo in privato): `/admin_giocate [SQUADRA] [giornata:N]` (la giornata su cui si gioca o l'ultima con giocate; senza squadra il riassunto per persona e il .md con ogni schedina, eventi ed esiti, e ogni colonna; con la squadra il dettaglio in chat); `/admin_gioca_per SQUADRA [NOME]` o il nome di un ospite (`giochi_gioca_per`: admin → persona, 30 minuti, poi scade da solo; `stop`): `efficace(uid)` sostituisce l'uid in `cmd_fantaschedine`, `cmd_puntata`, `cb_schedine`, `cmd_toto`, `cb_toto`, mentre le immagini e i messaggi della schermata vanno all'admin (`dest`); `con_banner` mette in cima «🛂 Stai giocando per …»; ogni schedina o colonna giocata così → `avvisa` (canale log e la persona). `/admin_annulla schedina ID | colonna ID`: rimborso (movimento «annullo» o «toto»), senza il limite dei 5 minuti ma mai dopo l'inizio della giornata; canale log e persona avvisati. **v8.26.0, immagini** (`admin.typ`, Luca 14/12, mockup approvato): `dati_riepilogo` (tipo «riepilogo»: kpi, `persone`, `piu` = gli eventi in almeno 2 schedine, i primi 5) e `dati_persona` (tipo «persona»: `biglietti` da `schedine.dati_grafica`, `colonne` affiancate sulle `partite` con la `giusta` se decisa); bottoni `ag:` in `cb_admin` (r riepilogo, p persona, f file, x conferma nella didascalia, y annulla con `dopo_annullo`, g `per_persona`), sempre `grafiche.modifica` sullo stesso messaggio (con `reply_markup`); ❌ e 🛂 solo se `annullabile` (la giornata è `toto.aperta()`). `da_admin` su `giochi_fs_schedine` e `giochi_toto_colonne`: lo scrive `avvisa(..., segna=)`. Se la grafica non viene, il testo e il .md di prima.
- `/admin_partite` (v8.6.0, admin e dev; v8.8.0: `aiuto`, la squadra con la ricerca di /roster anche per gli ospiti, `giocatore:NOME` per le partite con quel giocatore NBA, colonna Δ tra i due valori; v8.8.1: un `-` davanti esclude, `aiuto()` con l'esempio da teams.json, 📋 Recap a fine partita = `cb_recap` (`rec:p:ID`, `rec:s:ID`, solo chi ha giocato o un admin, una volta per partita); v8.6.1 anche nel gruppo della lega, eccezione alla guardia dei comandi admin: `comandi.ANCHE_NEI_GRUPPI`, risponde solo agli admin): lo storico delle partite. Senza argomenti gli ultimi 7 giorni in PDF; filtri `giorni:N`, `squadra:NOME`, `gioco:hol|indovina`, `sfide`; con un ID (`H-12`, `I-5`, `SH-3`, `SI-2`) una partita sola in immagine grande. In alto a destra di ogni partita la durata (v8.10.0, `storico.durata`): il tempo effettivo di /stats_giochi (`statistiche._durata_partita`, `_durata_sfida`). `storico.py` (solo lettura; dalla v8.8.1 niente tetto a 300: un PDF ogni 1000 partite, `PER_PDF`) e `storico.typ`; le mani da `giochi_mosse`.
- ID (`codici.py`): colonna `numero` in `giochi_partite` e `giochi_sfide`, uno per gioco, dato da un trigger (`giochi_numero`, `db.migra`; le partite di prima numerate in ordine all'aggiornamento). Nella didascalia finale di Higher or lower, nel messaggio conclusivo di Indovina, nel verdetto delle sfide.
- `giochi_mosse.dettaglio` (v8.6.0): per Higher or lower il primo giocatore e i due valori (`a`, `na`, `va`, `nb`, `vb`); le pause (`esito` pausa, ripresa, pausa scaduta).
- `/dev_giochi`: le impostazioni (cambiate o di partenza) e quanti giocatori ci sono in ogni modalità.
- `/dev_giochi_imposta chiave valore`: cambia una soglia (JSON; `default` torna al valore di partenza). Esempi:
  `/dev_giochi_imposta hol.attuale.soglia_partite 0.25`,
  `/dev_giochi_imposta hol.storica.fasce [[2005,30],[2015,50],[2020,100],[9999,150]]`.
- `/dev_fantasoldi SQUADRA [NOME] IMPORTO [motivo]` o `/dev_fantasoldi tutti IMPORTO [motivo]` (v8.28.0; `admin_giochi.cmd_fantasoldi`, solo il Dev, in privato): dà fantasoldi, o li toglie se l'importo è negativo (anche con la virgola, al massimo 100.000), come un movimento `ricarica` con nota «dal Dev: motivo», quindi nel saldo ma non nel guadagno delle classifiche; conferma col saldo nuovo, una riga sul canale log, un messaggio in privato a ogni persona (chi non ha mai avviato il bot non lo riceve, il saldo c'è comunque). Esempio: `/dev_fantasoldi Ohio Raptors 100 premio di Natale`.
- Comuni: `/dev_log`, `/dev_pg`, `/reboot`.

## 6. Prove

`bash tests/run.sh giochi_hol giochi_sfide giochi_player giochi_utente_pg giochi_schedine` (girano dopo loucabot e il principale: usa le loro tabelle; `giochi_schedine` crea le tabelle delle quote col migra di loucabot).

## 7. Da fare

- Altri giochi.
