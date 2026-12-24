# klra — CHANGELOG

## v1 (2026-11-05, progettone v7.0.0)

- **Nasce klra** (Luca, 04/11/2026): loucabot coi sistemi di punteggio alternativi. Database `klra` suo, utente `klra` con sola lettura su un elenco di tabelle della lega (`setup_db.sql`, rilanciato da deploy.sh), motore che usa il codice di calcolo di loucabot coi parametri del sistema (pesi, bonus del giocatore e di squadra, partita, classifica), cache per firma dei parametri, l'Ufficiale verificato contro i risultati convalidati della lega
- **Comandi** (mockup approvati da Luca il 04/11): `/sistemi` con schede ed editor a bottoni, `/usa`, `/classifica`, `/giornata`, `/partita`, `/risultati`, `/confronta` (immagine nuova: classifica col sistema accanto all'ufficiale, partite che cambiano esito), `/klra_verifica` (dev). Un sistema si copia da qualsiasi altro; lo modifica solo chi l'ha creato
- **`/top`** col sistema (Luca, 04/11), accanto la fantamedia della lega
- **Tutto segnato NON UFFICIALE** (Luca, 04/11): striscia rossa e filigrana su ogni immagine, didascalie e testi, avviso in /start e /sistemi
- **Fantamedie**, sistema predefinito (Luca, 04/11): chi gioca prende la sua media prima della giornata (chi non ha ancora giocato quest'anno quella dell'anno prima, se c'è, se no 0); voce «Chi gioca prende» nell'editor

## v2 (2026-11-06, progettone v7.1.0)

- **Come loucabot** (Luca, 04/11): `/calendario`, `/calendario_full`, `/classifica_full`, `/classifica_conference` (il codice di loucabot coi risultati del sistema), `/pdf_giornata` e `/pdf_partite` col sistema; tutto NON UFFICIALE
- **`/klra_verifica`** controlla il motore contro il ricalcolo di oggi di loucabot e mostra a parte cosa è cambiato dopo la convalida; **`/confronta`** e il 🔄 di `/risultati` partono dall'Ufficiale ricalcolato (le correzioni di ESPN non si mescolano con le regole)
- La FADD di chi era fuori da inizio stagione torna giusta anche nelle giornate vecchie (loucabot v86): cache rifatta (`VERSIONE_MOTORE` 2)
- **Fantapanchine**, sistema predefinito (Luca, 05/11): contano solo i panchinari, sommati; vince chi fa di più. Voce nuova nell'editor «Nel totale contano: titolari / panchina / tutti»
- **Classifica cumulativa** (Luca, 06/11): opzione dell'editor, i punti fatti in tutte le giornate senza bonus casa né supplementari; Fantapanchine la usa
- **Conference alternative** (`/conference`, Luca 06/11): le crea chiunque scegliendo le squadre della prima conference, ognuna prende a caso il posto di una squadra della sua conference nel calendario vero (accoppiamento salvato); attive per utente, valgono in tutti i comandi insieme al sistema; le modifica solo chi le ha create
- **`/player`** col sistema (Luca, 06/11): la scheda di loucabot con in fondo fantamedia e ultime 5 partite del sistema; **🔀 Squadre a caso** nella creazione delle conference

## v3 (2026-11-09, progettone v7.2.0)

- **`/partita`: record W-L sotto i loghi coi risultati del sistema** (Luca, 09/11), con la stessa regola di loucabot («prima di questa partita: W-L» se dopo ne sono state convalidate altre); i pareggi del sistema come terzo numero (es. 5-2-1)

## v4 (2026-11-11, progettone v7.6.0)

- Chi prende la media: coi pesi ufficiali la fantamedia di Basketball-Reference come loucabot v100; con un sistema attivo restano le medie dei tabellini coi pesi del sistema (`motore._medie_assenti`)

## v5 (2026-11-13, progettone v7.7.0)

- `/player` di loucabot è un'immagine: col sistema attivo la stagione col sistema arriva sotto in testo (`motore._extra_player` al posto di `player.extra`); i bottoni «Quale?» mandano sempre l'immagine

## v6 (2026-11-14, progettone v7.9.4)

- `motore._ordina` accetta la vincitrice della Quasi NBA Cup che la classifica di loucabot passa dalla v7.9.4: vale solo per l'Ufficiale, non per i sistemi

## v7 (2026-11-21, progettone v7.19.0)

- Se Telegram non risponde all'avvio klra aspetta invece di andare in crash

## v8 (2026-11-21, progettone v7.20.1)

- **Copia quasi speculare di loucabot** (Luca, 21/11): `/rendimento`, `/rendimento_carriera`, `/confronto`, `/confronto_carriera`, `/rendimento_situazione`, `/rendimento_team`, `/classifica_home_away`, `/quasi_cup`, `/top_storica`, `/playoff`, coi bottoni «Quale?»; tutto NON UFFICIALE (testi, didascalie, striscia e filigrana). Niente `/giocatori`, `/status` né live
- Fantapunti delle partite coi pesi e i bonus del sistema; medie storiche di Basketball-Reference (carriera, `/top_storica`) solo coi pesi, con una nota se il sistema ha bonus per partita o un tetto, che dalle medie non si calcolano
- **Quasi Cup col sistema**: qualificazione dalla classifica del sistema, semifinali e finale coi punteggi del sistema nella giornata del turno (un pari va alla squadra in casa); il live della Cup non si vede
- **`/playoff` col sistema**: il tabellone dai seed della classifica di regular season del sistema, senza serie (le serie vere non si rifanno: le eliminate non schierano più)
- `setup_db.sql`: in più `lega_giornate_playoff` (date dei turni per `/playoff`)

## v9 (2026-11-21, progettone v7.20.2)

- `/rendimento` e `/confronto` col periodo come loucabot v132 (anche dal bottone «Quale?»)

## v10 (2026-11-21, progettone v7.20.5)

- «Uso:» di `/partita` con una squadra vera a caso

## v11 (2026-11-22, progettone v7.24.0)

- `/rendimento`: la distribuzione dei fantapunti e il decile della lega, coi fantapunti del sistema (da `shared/rendimento.py`)

## v12 (2026-11-22, progettone v7.24.1)

- `/rendimento`: nel decile della lega «dati dal» è il primo giorno coi tabellini nel tratto confrontato

## v13 (2026-11-22, progettone v7.25.0)

- I «Quale?» a pagine e di chi ha cercato, il nome tra apici, la scelta dei due nomi nei confronti (`cf:`, col sistema attivo); i comandi di loucabot ricevono il `bot_data` vero

## v14 (2026-11-23, progettone v7.26.0)

- `/rendimento_carriera`: le 9 categorie a partita di tutta la carriera (non dipendono dal sistema)

## v15 (2026-11-26, progettone v7.36.0)

- **Calendari alternativi**: dalla scheda di una conference «📅 Calendario nuovo con queste» estrae un calendario di regular season con lo schema del sorteggio vero (38 giornate, mai più di 2 di fila) e un seme suo; si usa come le conference alternative, chi l'ha creato lo riestrae. Le giornate dei playoff restano quelle vere

## v16 (2026-11-28, progettone v7.40.0)

- **Fanta P36** (Luca, 28/11): sistema predefinito con i fantapunti di ogni partita riportati a 36 minuti, netti (× 36 / minuti), bonus e tetto dopo; le medie di Basketball-Reference allo stesso modo. Nell'editor l'opzione «Riportati a 36 minuti» per ogni sistema, con «Minuti minimi (P36)» spento di serie

## v17 (2026-11-28, progettone v7.41.0)

- **klra è loucabot, cambia solo il punteggio** (Luca, 28/11): `/player` è la stessa immagine di loucabot coi fantapunti del sistema dentro (prima: l'immagine coi fantapunti della lega e sotto un testo col sistema); nuovi `/giocatori`, `/prestazione` (con le frecce) e `/notte`, uguali a loucabot col sistema. Nel codice comune (`shared/giocatore.py`, `shared/elenco_giocatori.py`, `shared/prestazione.py`) i fantapunti passano da `shared/non_ufficiale` (fuori da klra: quelli della lega, niente cambia); nuovo gancio `pesi()` per la composizione di /prestazione; striscia e filigrana NON UFFICIALE anche in quelle tre immagini

## v18 (2026-11-28, progettone v7.42.0)

- **`/giocatori_build`** come loucabot: la ricerca coi bottoni, 🔎 Cerca col sistema attivo (NON UFFICIALE); in `/giocatori` l'ordine crescente (`ordina:media+`) e la ricerca da copiare
- `/partita`: chi ha confermato il quintetto, come loucabot (in `setup_db.sql` la lettura di `ipa_controlli` e `ipa_solo_bot`; prima in klra la riga non c'era)

## v19 (2026-11-28, progettone v7.42.1)

- `/player` di un giocatore col draft (rookie e diritti) andava in errore: in `setup_db.sql` mancava la lettura di `pick` (chi aveva la scelta). La prova controlla ora che klra legga le tabelle delle viste comuni

## v20 (2026-11-28, progettone v7.42.2)

- `/giocatori_build` come loucabot v163: i numeri con le frecce, gli anni 1, 2, 3

## v21 (2026-12-06, progettone v7.52.0)

- `/giocatori` e `/giocatori_build` come loucabot v176: `pick:` e `draft:`, minuti, draft e 👁 nell'immagine

## v22 (2026-12-07, progettone v8.5.1)

- Come loucabot v178: le medie delle viste e delle classifiche esatte; i totali di squadra e l'esito della partita sono la somma esatta (come loucabot v170), la media di Basketball-Reference com'è, non più all'ottavo.

## v23 (2026-12-15, progettone v8.29.0)

- **Rete verso Telegram** (`shared/rete_telegram.py`, Luca 15/12): il bot usa `rete_telegram.costruttore`, che riprova da solo fino a 3 volte gli errori di connessione (`httpx.ConnectError`, la richiesta non è mai partita: niente doppioni) e allarga i tempi (connessione 10 s, lettura e scrittura 20, foto 60). Timeout di lettura ed errori dopo l'invio non si riprovano, perché il messaggio potrebbe essere già arrivato.

## v24 (2026-12-23, progettone v9.0.0)

- **Comandi dalla dashboard di Luca** (`shared/ponte_dashboard.py`, `shared/cattura_telegram.py`, progettone v9.0.0): all'avvio il bot scrive i suoi comandi in `dashboard_bot` e guarda ogni secondo la coda `dashboard_coda`; una richiesta della dashboard arriva agli handler come un messaggio o un bottone di Telegram, con gli stessi controlli, e le risposte per la chat di chi agisce tornano alla dashboard invece che a Telegram (i messaggi a gruppi, canali e altri utenti partono come sempre). Senza la coda il bot funziona come prima.

## v25 (2026-12-23, progettone v9.4.0)

- **Sul canale log quello che cambia qualcosa dalla dashboard e dalla mini app** (progettone v9.4.0, Luca 23/12): una riga con 📱 mini app o 🧭 dashboard, chi, il comando o il bottone e com'è finita, più le righe del registro; le consultazioni no (`shared/ponte_dashboard.py`, elenco in `shared/scrive_dashboard.py`).

## v26 (2026-12-24, progettone v9.4.17)

- I comandi di loucabot dentro klra: anche gli album (le pagine di `/giocatori`) con «NON UFFICIALE» sulla prima didascalia; tolto un `__getattr__` doppio. Gli errori lasciati andare scrivono una riga nel log.

## v27 (2026-12-24, progettone v9.4.18)

- Gli errori lasciati andare in una riga al giorno sul canale log di klra (09:55, solo se ce ne sono); log di Docker con un tetto (5 × 20 MB).
