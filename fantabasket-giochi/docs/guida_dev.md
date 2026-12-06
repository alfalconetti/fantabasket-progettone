# QF Games — guida per il dev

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
| `sfide.py` | 1 contro 1: stato e regole della sfida, per ogni gioco |

## 2. Database

- `giochi_partite`: una riga per partita (`gioco`, `modo`, `uid`, `team_id`, chat e messaggio, `seme`, `passo`, `serie`,
  i due giocatori `a`/`b`, `visti`, `fase` domanda/avanti/fine, `stato` aperta/finita/abbandonata).
- `giochi_record`: record per (`uid`, `gioco`, `modo`).
- `giochi_sfide` (v8.1.0): una riga per sfida: chat, messaggio della sfida aperta (`lobby_id`) e card (`card_id`), i due GM, seme, round, `stato_gioco` (JSON del gioco), risposte del round `r1`/`r2`, giuste `g1`/`g2`, `punti1`/`punti2` (la serie di ognuno), `fase` attesa → domanda ⇄ rivelata → finita (o scaduta, ritirata, annullata), `esito` 1/2/pari, `scadenza` (della sfida aperta o del round).
- `giochi_impostazioni`: le soglie cambiate dal dev (chiave, valore JSON, chi, quando); le altre hanno il valore di partenza.

## 3. Aggiungere un gioco

Un modulo in `giochi/` con `GIOCO`, `NOME`, `EMOJI`, `DESCRIZIONE`, `MODI`, `classifica(modo)` e `record(uid, modo)`,
registrato in `giochi/__init__.py`; i suoi bottoni in `handlers.py` (prefisso suo) e le sue soglie in `impostazioni.DEFAULT`.
Menu, scheda e classifiche lo prendono da `GIOCHI`. Per il 1 contro 1 il gioco dà anche `segna_record`, `bottoni_risposta`, `sfida_inizio`, `sfida_giusto`, `sfida_avanti`, `sfida_risposta`, `sfida_carta` (vedi `hol.py`): `sfide.py` e i bottoni `sf:` sono gli stessi per tutti i giochi.

## 4. Higher or lower (`giochi/hol.py`)

- **Attuale**: fantamedia ESPN della stagione (`elenco_giocatori`), chi ha almeno `hol.attuale.soglia_partite` delle
  partite della sua squadra NBA.
- **Storica**: Basketball-Reference, una riga per giocatore e stagione (TOT se ha cambiato squadra). Una stagione vale
  se ha almeno `hol.storica.soglia_partite` delle partite (il massimo di quella stagione). Ammessi: almeno
  `hol.storica.min_stagioni` stagioni valide nella top N dell'anno, N da `hol.storica.fasce` (`[anno_fine, N]`,
  anno di Basketball-Reference = anno di fine stagione). **Picco**: la stagione valida migliore; **media**: pesata sulle partite.
- Giocatori in memoria per giorno; si svuota quando il dev cambia un'impostazione.
- Partita: seme casuale, scelta con `Random(f"{seme}:{passo}")` (stessa sequenza a parità di seme: servirà per l'1 contro 1),
  ultimi 40 giocatori esclusi. La risposta è un `UPDATE … RETURNING` sulla fase: due tocchi non contano due volte.

## 4b. 1 contro 1 (`sfide.py`, v8.1.0)

- Lancio dalla scheda nel gruppo (`qf:s:GIOCO:MODO`), messaggio con `sf:ok:ID` (accetta, il primo GM diverso da chi l'ha lanciata) e `sf:no:ID` (ritira). Poi la card con `sf:r:ID:ROUND:su|giu`.
- Ogni passaggio è un UPDATE condizionato su fase e round (risposta una volta, round chiuso una volta sola anche se il tempo scade insieme all'ultima risposta).
- Tempo: task asyncio del processo (`handlers._orologio`, `_scadenza_lobby`): 60 s a round (`sfide.SECONDI`), didascalia ogni 10 (`OGNI`), 10 minuti per accettare (`LOBBY`), 4 s con la risposta in vista (`PAUSA`). All'avvio `handlers.al_avvio` annulla le sfide rimaste aperte e lo scrive sul messaggio.
- Stessa sequenza di una partita da solo con lo stesso seme (`Random(f"{seme}:{passo}")`).

- **Flood control** (v8.1.1): nei gruppi Telegram accetta circa 20 modifiche al minuto. **Cooldown per gruppo** `COOLDOWN` = 4 s: ogni aggiornamento prenota il turno con `_prenota` (senza await in mezzo). Tocco della partita da solo col gruppo occupato: rifiutato prima di salvare (`_libera` restituisce il turno se il tocco finisce in errore); aggiornamenti automatici (sfide, sfida aperta e scaduta, card nuova): `_nel_turno` aspetta, in ordine; conto alla rovescia: salta. In privato nessun limite. Poi `_modifica` (RetryAfter: avvisa, aspetta, riprova fino a 3 volte); anche `inizia` riprova l'invio.

## 5. Comandi dev

- `/dev_giochi`: le impostazioni (cambiate o di partenza) e quanti giocatori ci sono in ogni modalità.
- `/dev_giochi_imposta chiave valore`: cambia una soglia (JSON; `default` torna al valore di partenza). Esempi:
  `/dev_giochi_imposta hol.attuale.soglia_partite 0.25`,
  `/dev_giochi_imposta hol.storica.fasce [[2005,30],[2015,50],[2020,100],[9999,150]]`.
- Comuni: `/dev_log`, `/dev_pg`, `/reboot`.

## 6. Prove

`bash tests/run.sh giochi_hol giochi_sfide` (girano dopo loucabot e il principale: usa le loro tabelle).

## 7. Da fare

- Altri giochi. Idea: indovina il giocatore dalla scheda di `/player` (nome e foto coperti).
