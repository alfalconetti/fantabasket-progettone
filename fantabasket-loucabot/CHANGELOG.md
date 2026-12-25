# Changelog — loucabot

## v1 (2026-10-12)

Primo rilascio: il calendario.

- Import del calendario della stagione da CSV (`/importa_calendario`, admin): giornate con le date, partite con casa e trasferta, squadre riconosciute per nome, squadre a media scritte nel file
- Partite NBA da ESPN (fonte pubblica, senza chiave): tutta la stagione con `/nba_sync`, poi ogni mattina i giorni vicini per accorgersi di rinvii e spostamenti
- Per ogni giornata: scadenza della formazione (la prima partita NBA), squadre NBA senza partite (a media), confronto con le note del file; avviso al gruppo admin se cambia qualcosa nelle giornate dei prossimi giorni
- `/calendario` (la tua giornata, l'avversario, casa o trasferta, la scadenza, le prossime), `/giornata [N]`, `/calendario_check` (admin)

## v2 (2026-10-12)

- Le partite della NBA Cup con le squadre ancora da decidere (su ESPN "TBD") non contano più come una 31ª squadra: TBD non finiva più tra le squadre a media di ogni giornata. Le partite restano e contano per la scadenza della formazione. Contano solo le 30 squadre NBA; una sigla sconosciuta diventa TBD

## v3 (2026-10-12)

- Canale log suo: `log_channel_id_louca` in `globals.json` (senza, quello del bot principale). Ci vanno avvio, errori, ogni import del calendario (chi, quante giornate e partite, differenze con le partite NBA), ogni `/nba_sync` (chi, giorni, partite, giorni non scaricati, cambi) e la sincronizzazione delle 8:30 (anche quando non cambia niente, così si vede che gira). Al gruppo admin restano solo i cambi di scadenze e squadre a media

## v4 (2026-10-12)

Il calcolo dei fantapunti.
- Tabellini da ESPN a partita finita (sync delle 8:30 e `/tabellini`), con statistiche e fantapunti del regolamento per giocatore (`nba_tabellini`). Formula verificata sul vecchio foglio (17/01/2026: 141 righe su 141 uguali; l'unica differenza era un errore del foglio, che aveva dato i punti di Jaylen Brown a Mamukelashvili)
- Foto degli infortunati alle 8:30, 17:30 e 23:30 (`nba_infortuni`)
- Abbinamento dei giocatori con l'id ESPN (`lega_espn`): automatico sui nomi, `/espn_giocatori`, `/espn_mancanti`, `/espn_abbina`
- `calcolo.py`: punteggio del giocatore nella giornata (partite, media, zero), della squadra con la FADD, esito con bonus casa e supplementari
- `/fantapunti [N]`: i fantapunti della giornata dei giocatori a roster, per squadra

## v5 (2026-10-12)

- Id e nome ESPN nell'anagrafica (`giocatori.espn_id`, `nome_espn`, deciso con Luca) invece della tabella `lega_espn`: all'avvio gli abbinamenti già fatti vengono copiati e la tabella eliminata. È l'unica cosa che loucabot scrive fuori dalle sue tabelle

## v6 (2026-10-12)

- Menu `/` per scope come negli altri bot (`comandi.py`): nei gruppi calendario e giornata, in privato anche la guida, agli admin (in privato e nel gruppo admin) i comandi admin, al dev quelli dev
- Documentazione a più livelli: `docs/guida_gm.md`, `guida_admin.md`, `guida_dev.md`, inviate come file da `/guida`, `/guida_admin`, `/guida_dev`; `/start` con i comandi in breve
- Comandi dev: `/dev`, `/dev_version`, `/job_status`

## v7 (2026-10-13)

- Il calendario sul foglio Google Calendario (stesso file del Roster), tramite gas-router (`/gas/calendario`) e la nuova azione `calendario` dello script (`gas/calendario.gs`): all'import il CSV si conserva tale e quale (`lega_calendario_csv`) come mappa delle righe del foglio; il bot scrive le intestazioni con le squadre a media calcolate e i punteggi in B e D (regolamentari, supplementari subito sotto) da `lega_risultati` (nuova, si riempirà con la convalida delle giornate). Lo script trova ogni giornata da "Week N" nella colonna A e scrive solo le celle che cambiano: formattazione, celle unite, nomi e valori scritti a mano senza risultato non si toccano (provato con node su un foglio simulato)
- Quando: all'import, quando cambiano le squadre a media (sync delle 8:30), `/calendario_foglio`

## v8 (2026-10-13)

- Foglio Calendario: a ogni aggiornamento si ricarica tutta la pagina, colonne A:E (richiesta di Luca), invece di scrivere solo le celle che cambiano: lo script svuota i valori di A:E (formattazione, celle unite e altre colonne restano) e scrive il calendario con le squadre a media calcolate e i punteggi. Da sincronizzare anche dopo ogni giornata convalidata

## v9 (2026-10-13)

- Nei log niente chiamate all'API di Telegram (anche `httpcore` a WARNING, oltre a `httpx`)

## v10 (2026-10-13)

- Comandi dev: `/dev_giornata [N]` (stato di una giornata: date, scadenza, squadre a media, partite NBA e tabellini scaricati, foto infortuni, risultati), `/dev_log` (ultime righe di log del bot), `/dev_pg` (versione e risposta di PostgreSQL), `/reboot` (riavvio del container). Menu dev e `/dev` aggiornati
- Guide: sezione "Comandi dev" nella guida dev, `/start` e `/guida` nella guida GM; tolti i riferimenti superati a "quintetti e panchine in un bot a parte"

## v11 (2026-10-13)

- Error handler comune con IPanchinari (`shared/dev_comune.py`): "Message is not modified" non arriva più sul canale log, gli errori di rete sì (non al dev), gli errori veri dicono chi e quale bottone o comando

## v12 (2026-10-13)

- **Snapshot** degli infortunati ESPN (prima "foto"): ogni 4 ore anche di notte (0:30, 4:30, 8:30, 12:30, 16:30, 20:30) e 30 minuti prima della prima partita NBA del giorno, per prendere i report che escono subito prima delle partite. Non si sostituiscono più: si tengono tutti quelli dell'ultima settimana; per i giorni più vecchi resta solo quello che conta per il calcolo (l'ultimo prima della prima partita del giorno). Il più recente è lo stato che IPanchinari mostra accanto ai giocatori
- `/dev_giornata` conta gli snapshot di ogni giorno
- Snapshot solo dai ruoli dell'offseason ai playoff (`offseason-ruoli`, `regular-season-fa`, `regular-season-deadline`, `playoff`); nelle altre fasi i job non scaricano niente
- **`/set_valid_status GIOCATORE N`** (admin): lo status di un giocatore che vale per il calcolo della giornata N, scelto coi bottoni tra quelli catturati dagli snapshot (con ★ quello che conterebbe); vince sugli snapshot per la media a 0 e per la FADD, "↩️ Torna agli snapshot" annulla, tutto sul canale log
- Calcolo (deciso con Luca il 13/10): uno 0 con 0 minuti non fa media, uno 0 con dei minuti sì (anche nella media della stagione); FADD anche per il titolare indisponibile tutta la giornata la cui squadra non gioca; sul foglio Calendario e in `lega_risultati.supp_*` i soli punti dei supplementari

## v13 (2026-10-13)

- **Calcolo definitivo delle giornate** (`risultati.py`, `handlers_risultati.py`): alle 7:45 del giorno dopo l'ultima notte, coi tabellini definitivi, dai quintetti congelati e dalle panchine di IPanchinari. Proposta al gruppo admin (risultati, FADD, avvisi: panchina mancante → senza supplementari, quintetto incompleto, giocatori senza id ESPN) con ✅ Convalida e 🔄 Ricalcola
- **Tab «Calcolo GN»** sul foglio di controllo del calcolo (via gas-router `/gas/calcolo`, `gas/calcolo.gs`): una riga per giocatore coi fantapunti di ogni notte, media, status, punteggio, in campo, ordine dei supplementari; totali, supplementari e vincitore come formule che rifanno i conti del bot (provato: il foglio ricalcolato dà gli stessi numeri). Riquadro dei risultati in cima
- **Convalida**: risultati in `lega_risultati` e foglio Calendario aggiornato (sotto la partita i soli punti dei supplementari). **`/ricalcola N`** e 🔄: riscarica i tabellini della giornata, ricalcola, riscrive il tab, proposta nuova (quella vecchia perde i bottoni)
- **Controllo delle 10:00**: riscarica i tabellini delle giornate calcolate da poco o da convalidare; se ESPN ne ha cambiato uno di un giocatore schierato, avviso al gruppo admin con le differenze e 🔄 Ricalcola

## v14 (2026-10-13)

- `/dev_prova_calcolo GG/MM/AAAA GG/MM/AAAA` (dev): prova del calcolo prima dell'inizio della stagione, con gli accoppiamenti della prossima giornata, i quintetti di adesso e le panchine già mandate, sulle partite NBA vere di giorni già giocati; scrive il tab «Calcolo G0» e manda la proposta solo al dev, senza salvare niente

## v15 (2026-10-13)

- Tab «Calcolo GN»: le formule si scrivono con `setFormulas` e non più con `setValues` (che le leggeva nella lingua del foglio: in italiano il separatore è ";" e davano tutte #ERROR!). Dopo la scrittura il gas controlla le celle: se una formula dà #ERROR! le riscrive col ";" e ricontrolla; se restano errori, la proposta al gruppo admin lo dice

## v16 (2026-10-13)

- Tab «Calcolo GN»: niente più righe e colonne bloccate in alto e a sinistra (il foglio era inusabile); si sbloccano anche i tab già scritti, alla prossima scrittura

## v17 (2026-10-13)

- Medie arrotondate all'ottavo: la media delle notti della giornata e la media della stagione valgono solo ,00 ,13 ,25 ,38 ,50 ,63 ,75 ,88 dopo la virgola (prima a due decimali: uscivano 0,01 o 0,26). Lo stesso per totali e supplementari. Sul foglio di calcolo il punteggio è `ROUND(AVERAGE(notti)*8;0)/8`, provato con LibreOffice contro il bot. Nei messaggi la metà si scrive per eccesso (0,125 → 0,13)

## v18 (2026-10-14)

- **Punteggi live** sul canale principale: alla palla a due della prima partita della giornata un messaggio con tutte le partite (punteggi col bonus casa, chi è avanti, supplementari, giocatori in campo e da giocare), il calcolo vero sui tabellini live di ESPN; sotto "provvisori, li valuta e convalida un admin" e l'ora dell'ultimo aggiornamento. Si modifica ogni 10 minuti dalla prima partita di ogni notte fino alle 8 di mattina, poi una volta alle 10:05 dopo il controllo dei tabellini. ESPN in errore: giro saltato, nuovo tentativo dopo 20 minuti, riga sul canale log
- Alle 10:05, a giornata in corso, il controllo della notte appena finita: riscarica tutte le sue partite e, se ESPN ha cambiato il tabellino di un giocatore schierato, una riga sul canale log con le differenze
- `/live` (admin) aggiorna subito; `/dev_prova_calcolo` manda anche l'anteprima del messaggio live
- I tabellini delle partite in corso si salvano senza segnare la partita come scaricata: il tabellino definitivo si riscarica sempre a partita finita
- Serve che loucabot sia amministratore del canale principale

## v19 (2026-10-14)

- Live: finché qualcuno (titolari o panchina) deve ancora giocare, il messaggio dice chi è avanti e di quanto, non più l'esito e i supplementari ipotetici (prima della prima partita usciva "ai supplementari (5)" con tutti a zero); quando hanno finito tutti, chi vince, supplementari compresi. L'anteprima di `/live` mostra anche i primi avvisi del calcolo (quintetti incompleti, panchine mancanti)
- **Squadra NBA di adesso dai roster ESPN**, aggiornati ogni mattina alle 8:30: per chi non ha ancora giocato nella giornata la squadra non è più quella del suo ultimo tabellino (per chi ha cambiato squadra d'estate o con una trade era quella vecchia). Conta per la media (squadra che non gioca), per la FADD e per il ⏳ del live

## v20 (2026-10-14)

- Anteprima di `/live`: tutti gli avvisi del calcolo, una riga per squadra ("quintetto vuoto", "manca SF", "senza panchina", giocatori senza id ESPN)
- Live: l'esito si scrive solo quando dei 10 in campo ne restano al massimo 4 da giocare (o in campo), sempre come "al momento vince …" (supplementari compresi); prima nessun esito, solo 🏀 e ⏳
- Live: se nessuna delle due squadre ha la panchina, "vince (nessuna delle due ha la panchina: niente supplementari)" invece di "ai supplementari (5)"

## v21 (2026-10-14)

- Anteprima del live (`/live` fuori giornata, `/dev_prova_calcolo`): se con gli avvisi del calcolo il messaggio supera il limite di Telegram, l'anteprima esce senza avvisi e gli avvisi vanno in un file `avvisi-GN.md` sul canale log (prima: "Message is too long")

## v22 (2026-10-14)

- Live: con il quintetto di una squadra vuoto (nessun giocatore) niente esito, ma "⚠️ quintetto vuoto: SQUADRA" (prima, con tutti a zero, il regolamento dava vinta la trasferta: scarto sotto 5, niente panchine)

## v23 (2026-10-14)

- FADD durante la giornata (live, anteprime): un titolare a zero la cui squadra NBA deve ancora giocare non si valuta finché non ha giocato (prima si guardava tutta la giornata come se non giocasse); e l'avviso "manca lo snapshot degli infortunati" vale solo per i giorni passati: per oggi e i prossimi giorni lo snapshot arriverà (prima usciva per ogni giocatore nell'anteprima prima della giornata). Il calcolo delle 7:45, a giornata finita, è come prima

## v24 (2026-10-14)

- **`/dev_prova_live [GG/MM/AAAA …]`** (dev): il live vero su notti vere, anche di preseason (che il calcolo ignora), con gli accoppiamenti della prossima giornata e i quintetti e le panchine di adesso: stessi orari (ogni 10 minuti dalla prima partita alle 8, poi alle 10:05), stesso calcolo e stesso messaggio, ma **solo al dev** e **niente nel database** (partite e tabellini restano in memoria). `/dev_prova_live stop` la ferma; finisce da sola dopo le 10:05 dell'ultimo giorno; un riavvio la ferma

## v25 (2026-10-14)

- I tabellini che mancano si ritentano solo per le partite della **stagione in corso** (ogni mattina alle 8:30, alle 7:45, `/tabellini`, `/ricalcola`): una partita vecchia senza tabellino su ESPN (es. Bulls–Hornets del 3/1/2026) non torna più ogni giorno. `/dev_prova_calcolo` scarica quelli dei giorni indicati
- Se un tabellino non si scarica, il log dice quale partita e perché ("NYK–SAS del 01/03/2026 (id: tabellino vuoto)")

## v26 (2026-10-16)

- **`/player NOME`** (tutti): squadra NBA di adesso e status degli infortunati, squadra del fantabasket con ruolo e contratto (o svincolato), partite e media dei fantapunti della stagione (la stessa del calcolo), medie per partita e percentuali al tiro, ultime 5 partite
- `/giornata` (e `/calendario` per la propria partita): i risultati delle giornate convalidate, vincente in grassetto e supplementari; "in attesa della convalida" se calcolata ma non convalidata
- Sincronizzazione delle 8:30: il log dice **chi** è stato abbinato a ESPN (nome dell'anagrafica = nome ESPN); se un giocatore a roster non ha l'id ESPN (i suoi punti non contano), avviso ogni mattina al gruppo admin con /espn_mancanti

## v27 (2026-10-16)

- **`/classifica`** (immagine verticale): vittorie, sconfitte, punti fatti e subiti col bonus casa, media punti, striscia; solo giornate convalidate. Ordine: vittorie, poi scontri diretti tra le squadre a pari (classifica avulsa ricorsiva, solo V/S), poi media punti, poi differenza
- **`/classifica_full`** (immagine orizzontale, come file): in più media delle ultime 10, migliori di giornata, massimo e minimo, età media, record positivi e negativi subiti, coefficiente di variazione, fantapunti medi e % di partite giocate di roster e quintetto, età del quintetto, vantaggio e svantaggio medio senza supplementari, supplementari (vinti-persi)
- Immagini con Typst (pacchetto `typst` e font Liberation nell'immagine Docker di loucabot)

## v28 (2026-10-16)

- **`/classifica_conference`**: la generale filtrata per conference (ex aequo risolti sulla generale), con la posizione nella conference e quella generale. Le conference vengono da `config/divisions.json`, chiave nuova `"conference": {"Nome": ["A", "B", "C"], ...}` (le division di `team_div`)
- `/classifica_full`: record positivi/negativi subiti = volte in cui l'avversario ha fatto contro di te il **suo** massimo/minimo della stagione; le statistiche del quintetto sono sul **quintetto migliore possibile** per fantapunti (uno per ruolo dal roster di adesso), non su quello schierato

## v29 (2026-10-17)

- Un titolare messo anche in panchina (es. quintetto corretto dall'admin copiando Yahoo, con un giocatore che il GM aveva in panchina): in panchina conta **0**, tiene il suo posto (i supplementari non scalano) e non entra con la FADD. Avviso nel calcolo («titolare e anche in panchina»); sul foglio di controllo la sua riga di panchina è senza notti, quindi la formula dà 0 come il bot. Vale anche per il live

## v30 (2026-10-18)

- Titolare anche in panchina: **esce dalla panchina e gli altri scalano** (Luca, 18/10; nella v29 restava al suo posto con 0). Sul foglio di controllo la riga resta, senza notti né ordine dei supplementari
- `/calendario [N] [SQUADRA]`: anche per un'altra squadra (id, nome o inizio del nome, nome del GM, come /roster), numero e squadra in qualsiasi ordine
- **`/calendario_full [SQUADRA]`**: tutto il calendario di una squadra in un messaggio, coi risultati delle giornate convalidate (V/S, i suoi punti prima, supplementari) e il record

## v31 (2026-10-18)

- **Formazioni sul foglio di controllo alla scadenza**: quando IPanchinari congela la giornata, il tab «Calcolo GN» mostra subito gli schierati (per partita e squadra: quintetto, panchina in ordine, ruolo, squadra NBA; panchina non mandata, posti vuoti e titolari anche in panchina segnati), senza punteggi né formule. Si riscrive entro 5 minuti se un admin corregge formazioni o panchine (riga sul canale log); il calcolo della mattina lo sostituisce con quello completo. Tabella nuova `lega_foglio_formazioni` (creata all'avvio)

## v32 (2026-10-18)

- **Numeri del regolamento in `config/settings.json`** (`shared/regole.py`, chiave mancante = valore di oggi): pesi dei fantapunti (`pesi_fantapunti`), bonus casa (`bonus_casa`, `bonus_casa_playoff`), scarto minimo (`scarto_minimo`), giocatori in panchina e quindi supplementari (`giocatori_panchina`). Sul foglio di controllo le righe dei supplementari seguono `giocatori_panchina`
- **`/dev_ricalcola_fp [STAGIONE]`** (dev): dopo un cambio dei pesi (di solito alla riunione di giugno), ricalcola i fantapunti della stagione dalle statistiche già salvate (tabellini ESPN e medie di basketball-reference), senza riscaricare niente. I risultati già convalidati restano come sono (Luca, 18/10)

## v33 (2026-10-18)

- Dai roster ESPN delle 8:30 si salvano anche gli anni di esperienza NBA di ogni giocatore (`nba_atleti.esperienza`, 0 = esordiente; colonna nuova, creata all'avvio). Li usa il controllo dei dati del bot principale per riconoscere gli esordienti mai visti su basketball-reference

## v34 (2026-10-18)

- **Panchinario ceduto prima della scadenza** (trade, taglio, 10-day finito: dal registro dei movimenti del bot principale, `shared/rosa.py`): esce dalla panchina e gli altri scalano (Luca, 18/10), con l'avviso nella proposta di convalida («penalità: decidono gli admin»). Prima contava come se fosse ancora suo. Un **titolare** non più in squadra alla scadenza resta nel calcolo (fa fede Yahoo) ma c'è l'avviso per correggerlo con /quintetto_admin. Chi è ceduto dopo la scadenza conta per la vecchia squadra fino a fine giornata, come prima. Vale anche per il live; sul foglio di controllo e nel tab delle formazioni le righe hanno la nota

## v35 (2026-10-19)

- **Registro delle azioni** (main v6.0.0, `registro.py`): calendario importato, foglio Calendario riscritto, partite NBA risincronizzate, tabellini riscaricati, giocatori ESPN scaricati, abbinamenti ESPN, status validi messi e tolti, giornate calcolate e ricalcolate (dal job: sistema; da /ricalcola o 🔄: admin), giornate convalidate, fantapunti ricalcolati (dev) lasciano una riga nel registro condiviso con gli altri bot, con chi, veste e prima → dopo; si consulta dal bot principale. Sul canale log restano le righe di sempre, che avevano già il nome di chi (niente doppioni)
- Prova: controlli del registro in `louca_risultati`

## v36 (2026-10-20)

- Messaggio live: una riga vuota tra una partita e l'altra (Luca, 20/10)

## v37 (2026-10-23)

- **Dopo la convalida** (Luca, 23/10): sul canale principale il messaggio dei risultati definitivi (a una nuova convalida, dopo un ricalcolo, si modifica lo stesso) e il messaggio live si cancella; il live di quella giornata non si aggiorna più (`lega_live.chiuso`, `definitivo_id`)
- **Live, chi manca**: al posto di «⏳ da giocare 5–5», sotto ogni partita una riga per squadra «devono giocare N · devono rigiocare N (in ballo X)»: titolari che non hanno ancora una partita finita, titolari che ne hanno finita una e ne hanno un'altra, e le loro medie fantapunti per le partite che restano (`live.ancora_in_ballo`)
- `/risultati` come `/giornata`; una riga vuota tra una partita e l'altra in `/giornata` e nel report del calcolo al gruppo admin
- **Foglio di calcolo leggibile col tema scuro**: tutte le celle con lo sfondo bianco esplicito (prima le celle «normali» erano senza sfondo e nell'app col tema scuro diventavano scure, col testo blu e nero illeggibile)
- Orari dei job (calcolo, sync NBA, controllo dei tabellini, fine del live) da `orari` in settings.json

## v38 (2026-10-23)

- Live: «devono rigiocare N (finora X)», i punti già fatti da chi deve rigiocare al posto delle medie; date dei comandi dev da `shared/date_comandi`
- **`/notte [SQUADRA o GM] [DATA]`** (Luca, 21/10): gli schierati di una squadra (la propria di default) in una notte NBA (di default quella in corso o appena passata): partita, orario, fantapunti, in campo, DNP, infortuni; la formazione congelata della giornata, o il quintetto di adesso se non è ancora iniziata (`notte.py`)
- **Nuova convalida dopo un ricalcolo** (Luca, 23/10): si modifica il messaggio dei definitivi sul canale («aggiornati dopo il ricontrollo»); un messaggio in più, in risposta, solo se cambia chi vince una partita (`lega_live.esiti`)

## v39 (2026-10-23)

- **`/partita`** (Luca, 21 e 23/10): una sfida come immagine Typst verticale in tinte viola (`partita.py`, `partita.typ`): tabellone coi loghi, punteggi, supplementari e stato (da giocare, in corso, calcolata, convalidata); per ogni squadra quintetto e panchina, una colonna per notte con la data (fantapunti, DNP, «vs/@» se deve giocare, vuota se non gioca) e la colonna «Conta» (media delle partite della giornata, MEDIA, ↓/↑ FADD, S1… supplementari); in fondo FADD, medie, supplementari e avvisi del calcolo. Argomenti: niente (la propria squadra e la giornata in corso, la stessa fino alla convalida), SQUADRA [GN], SQUADRA - SQUADRA (più sfide: bottoni)
- `/partita` (Luca, 23/10): colonna **Media** (media fantapunti della stagione all'inizio della giornata, quella che vale se la squadra NBA non gioca); supplementari più grandi, centrati sotto il punteggio regolamentare; chi vince (giornata calcolata o convalidata) in grassetto, l'altra squadra no
- `/partita` su una giornata convalidata: in testa il risultato salvato (quello ufficiale); se il ricalcolo di oggi darebbe altro, la prima nota lo dice. **Squadra NBA nelle giornate vecchie**: per una giornata finita da più di una settimana il calcolo (e quindi un ricalcolo o `/partita` mesi dopo) non usa più i roster ESPN di adesso per chi non ha giocato, ma l'ultimo tabellino prima della fine della giornata (dopo una trade NBA avrebbe preso la squadra nuova)
- `/partita` senza argomenti: dopo la convalida passa alla giornata nuova solo dalle 16 (`orari.partita_nuova`) del suo primo giorno, fino ad allora mostra quella appena finita (Luca, 23/10)
- `/partita`: i totali di ogni squadra in fondo alla tabella, sotto la colonna «Conta» (titolari, bonus casa, totale, supplementari), invece che in alto a destra (Luca, 23/10)
- `/partita`: le squadre NBA a media nella giornata in una fascia subito sotto il tabellone, invece che tra le note (Luca, 23/10)

## v40 (2026-10-23)

- **Titolare anche in panchina** (Luca, 23/10: «ricordavo male»): in panchina quella posizione vale 0 e gli altri **non** scalano (prima usciva dalla panchina e gli altri scalavano); niente FADD con lui e, nei supplementari, a quel giro la squadra prende 0. Lo stesso sul foglio di calcolo (la riga tiene il suo numero d'ordine, vale 0) e negli avvisi. I panchinari ceduti prima della scadenza restano come prima (fuori, gli altri scalano)
- `/partita`: il ruolo dei panchinari tra parentesi (quello della giornata), e il titolare anche in panchina con «0 ANCHE TITOLARE»

## v41 (2026-10-23)

- **`/player`** (Luca, 23/10): le posizioni eleggibili sempre; se firmato squadra, ruolo della stagione (o la dichiarazione aperta con la scadenza) e lo stato del contratto su una riga sua: importo × anni rimasti e fino a quale stagione (firmato quando, per quanti anni), rookie, 10-day, DPE di quest'anno, x0 (contratto finito: dichiarato RFA o dichiarabile); se svincolato, free agent o diritti rookie di quale squadra

## v42 (2026-10-23)

- **Foto dei giocatori da ESPN** (Luca, 23/10, `foto.py`): scaricate piano, solo nella notte americana (2–6 a New York), una al minuto, per i giocatori a roster (prima le mancanti, poi chi ha cambiato squadra, poi le più vecchie di 14 giorni); versione piccola dal combiner di ESPN; un 429 ferma tutto per 20 ore. In `config/foto` sul server: nel docker-compose una cartella in scrittura `./config/foto:/foto` (`FOTO_DIR`)
- **`/player` con la foto** quando c'è (didascalia; se il testo è lungo, foto e testo sotto); senza foto come prima, `/player` non scarica mai niente
- `/player`: la foto (520×380 dal combiner di ESPN, nitida sul telefono) composta con Typst su uno sfondo viola 640×420 col nome, la squadra NBA e quella del fantabasket (`foto_player.typ`): una PNG trasparente su Telegram può uscire su fondo nero e una foto piccola si vede sgranata

## v43 (2026-10-23)

- `/partita`: la foto ESPN di ogni giocatore in un tondo accanto al nome (ritagliata sulla faccia; senza foto le iniziali)
- Parole più chiare (Luca, 23/10): la colonna «Conta» di `/partita` è **«Punti effettivi»**; «a media» è **«prendono la media»** (`/partita`, `/calendario`, avvisi del calendario agli admin)

## v44 (2026-10-23)

- Injury report ogni mezz'ora nella prima sera di ogni giornata, dalle 19 (`orari.injury_fitti`) alla prima partita (`handlers_calcolo.job_injury_fitti`): IPanchinari avvisa i GM dei cambi. Una sola richiesta a ESPN ogni volta
- Ricerca delle squadre per una parola sola anche in `/partita`, `/notte`, `/calendario` (`shared/squadre.per_parole`)

## v45 (2026-10-23)

- **Foglio di controllo provvisorio** (`formazioni_foglio.job_parziale`, alle `orari.foglio_parziale`, 10:00): nelle giornate chiuse e non ancora calcolate, dopo almeno una notte, il tab «Calcolo GN» col calcolo fino alla notte appena finita (lo stesso del live: chi deve ancora giocare conta 0, la FADD a giornata finita), formule comprese, titolo PROVVISORIO su sfondo arancio chiaro. Prima scarica partite e tabellini delle notti passate. Il job delle formazioni, se un admin corregge dopo la prima notte, riscrive col calcolo provvisorio invece che con le sole formazioni

## v46 (2026-10-23)

- `/player`: sotto un contratto firmato nella prima stagione del bot (2026-27) la nota in corsivo che i contratti firmati prima risultano firmati quell'anno (`NOTA_FIRMA`, fino al 2028: `NOTA_FIRMA_FINO_AL`)

## v47 (2026-10-23)

- **Cambi di squadra NBA salvati** (`nba_movimenti`, per `/carriera` del bot principale): `db.salva_atleti` confronta i roster ESPN delle 8:30 con quelli del giorno prima e segna ogni cambio col giorno (da una squadra all'altra, di nuovo in un roster, fuori da tutti i roster)

## v48 (2026-10-23)

- `/player`: scadenza dei diritti rookie di una 2nd dalla regola (`player.scadenza_diritti`: 10 giorni prima della trade deadline della stagione dopo il draft, `trade_deadline` in globals), non più da `rookie.scadenza_diritti`

## v49 (2026-10-24)

- `/partita`: foto nel tondo meno ingrandita e un filo più in alto (altezza 24pt invece di 30); tondo e nome in una griglia centrata in verticale, uguale con la foto e con le iniziali

## v50 (2026-10-24)

- Controllo delle 10: premuto 🔄 Ricalcola sull'avviso, il bottone si toglie e il messaggio dice chi ha avviato il ricalcolo e quando (la proposta del calcolo no: quella la segna già superata il ricalcolo); «1 tabellino» e fantapunti formattati come altrove


## v51 (2026-10-24)

- **Calcolo delle 7:45**: prima di calcolare riscarica tutti i tabellini della giornata, anche quelli già presi dal live nella notte, come fanno già `/ricalcola` e il controllo delle 10. Una correzione di ESPN arrivata tra la fine della notte e le 7:45 entra subito nella proposta; se ce ne sono, una riga nel canale log (Luca, 24/10)

## v52 (2026-10-25)

- `/giornata` e `/risultati` senza numero seguono la regola di `/partita` (Luca, 25/10): la giornata finita resta fino alla convalida e poi fino alle 16 (`orari.partita_nuova`) del primo giorno della successiva, così la mattina si vedono i risultati appena convalidati invece delle partite della giornata nuova. La regola è in un posto solo (`calendario.da_mostrare`). `/calendario` resta com'era (la tua giornata in corso o la prossima)

## v53 (2026-10-25)

- **Live come immagine** (Luca, 23/10, mockup approvato; per la giornata 3): sul canale principale il tabellone Typst (`live.typ`) al posto del messaggio di testo, una scheda per partita in due colonne con loghi e punteggi, grassetto a chi è avanti, etichette con emoji e numero di titolari (🏀 in campo · ⏳ devono giocare · 🔁 devono rigiocare coi punti già fatti · ✅ finito · 📉 prendono media), «HANNO GIOCATO IN MENO DI 6» quando l'esito non si dà, «SI VA AI SUPPL.» coi punti dei supplementari, **legenda evidente** in fondo, sempre al plurale (Luca, 25/10). La foto si sostituisce ogni 10 minuti nello stesso messaggio (didascalia con giornata e ora); un live di testo di prima si cancella e lo rimpiazza una foto nuova
- Emoji dal font **Noto Color Emoji**, ora installato nel container (`fonts-noto-color-emoji` nel Dockerfile): se manca, una riga nel canale log
- **`/live_results [N]`**: il testo completo del live, anche in più messaggi; ora nel testo anche «📉 prendono media N–M»
- Anteprima agli admin, `/dev_prova_live` e proposta delle 7:45 restano in testo

## v54 (2026-10-26)

- **`/live` ripubblicava anche la giornata appena convalidata** (Luca, 26/10: aggiornata la G2, già convalidata, insieme alla G3 in corso). Le giornate col live chiuso dalla convalida ora restano fuori da `live.giornate_attive`, che usano sia `/live` sia il job. Prova in `louca_risultati`
- **`/player`** (Luca, 25/10): data di nascita con l'età; partite **saltate** nelle ultime partite (la squadra NBA ha giocato e lui non era nel tabellino), quelle di fila in una riga sola («dal 02/11 al 11/11: 10 partite saltate»), «non è entrato» resta a parte; nella stagione «N partite su M della squadra», «su M da quando è a NYK (dal 12/12)» per chi è arrivato a stagione in corso, «su M (BOS poi NYK)» per chi è stato scambiato. Per chi cambia squadra o firma a stagione in corso contano solo le partite da quando c'era (tabellini e movimenti dei roster ESPN)
- Chi prende la media: 📈 al posto di 📉, nel tabellone, nella legenda e nei testi (Luca, 26/10)
- `/player`: la **media della stagione prima** da Basketball-Reference, con le partite giocate (Luca, 26/10)
- **Live, timeout di Telegram** (Luca, 26/10, notte della G3): alle 2:15 la sostituzione della foto è andata in timeout e il bot ha cancellato il live e ne ha mandato uno nuovo, andato anch'esso in timeout (pubblicato ma senza saperne l'id: rimasto orfano); alle 2:35 un terzo. Ora un messaggio nuovo si fa solo se Telegram dice che quello di prima non si può modificare (testo di prima della v53, cancellato); con timeout o altri errori il messaggio resta e si salta il giro. Tempi più larghi per mandare la foto (60 s)

## v55 (2026-10-26)

- **Ricalcolo di una giornata già convalidata: si vede cosa cambia** (Luca, 26/10: un ricalcolo aveva cambiato una partita ai supplementari e nessun messaggio l'aveva detto). La proposta nuova ha in fondo «🔁 Rispetto ai risultati convalidati cambiano N partite» con punti, supplementari e ⚠️ vincitore di prima e di adesso, oppure «✅ Stessi risultati della convalida»; lo stesso nel messaggio di conferma della convalida. L'avviso sul canale quando cambia chi vince ora funziona anche per le giornate convalidate prima che il bot salvasse gli esiti

## v56 (2026-10-26)

- **Congelamento delle giornate** (regola votata dai GM il 26/10, proposta di Luca): il controllo delle 10 ricontrolla solo le **ultime 3 giornate finite** (con la 4 in corso la 1, la 2 e la 3; finita la 4, la 2, la 3 e la 4), convalidate o no; le più vecchie sono congelate e `/ricalcola` non le riscarica (ricalcola coi tabellini che hanno). Prima: le giornate da convalidare o calcolate negli ultimi 2 giorni, e ogni ricalcolo rimetteva la giornata nel controllo. Le correzioni fatte finora restano
- **`/congela N`**, **`/scongela N`** (la scelta a mano vale più della regola) e **`/congelamento`** (lo stato di tutte), admin
- **`/correggi_tabellino GIOCATORE GN VALORE [GG/MM]`** (admin): i fantapunti di una partita senza riscaricare; con più partite nella giornata chiede la data coi comandi già scritti; poi `/ricalcola N` e la convalida
- `/congela`, `/scongela` e le correzioni nel registro, nel canale log e sul canale principale

## v57 (2026-10-27)

- **Live più robusto con ESPN** (Luca, notte del 27/10: il live si fermava senza dire niente). ESPN ogni tanto risponde vuoto («Expecting value»): ora ogni richiesta si riprova fino a 3 volte (`nba._json`). Se il tabellone della notte non arriva lo stesso, giro saltato e nuovo tentativo dopo **10 minuti** (era 20), con una riga sul canale log **a ogni giro saltato** (prima una all'ora: i salti dopo il primo non si vedevano). Se manca il tabellino di una sola partita il tabellone si aggiorna con le altre e quella si riprova al giro dopo

## v58 (2026-10-30)

- **Controllo finale delle 20 e congelamento per notte** (Luca, 30/10: come Yahoo, per coerenza; sostituisce la regola delle ultime 3 giornate della v56). Ogni notte NBA si ricontrolla solo fino alle **20 del giorno dopo** (`orari.controllo_notte`): alle 10:05 il live la riscarica (primo controllo), alle 20 il controllo finale la riscarica un'ultima volta e chiede agli admin di **verificare su Yahoo** i cambi degli schierati (**✅ Uguale su Yahoo** · **❌ Non corrisponde**: tornano i valori di prima · 🔄 Ricalcola), poi la notte è **congelata** (niente più riscarichi, nemmeno alle 7:45 o con `/ricalcola`; il filtro è in `nba.scarica_tabellini`). Alle 20, solo per informazione e senza salvare niente, le notti prima della stessa giornata sul canale log. Tolto il controllo delle 10 sulle giornate
- **Dettaglio delle statistiche** in ogni cambio di punteggio segnalato (controllo finale, 10:05, 7:45): es. «16,00 → 18,00 (rimbalzi difensivi 4 → 5, assist 3 → 4)» (Luca, 30/10)
- Nuovi comandi admin: `/congela_notte GG/MM`, `/scongela_notte GG/MM`, `/congelamento_notti`, `/controllo_notte GG/MM` (rifà il controllo finale). `/congela N` e `/scongela N` valgono per tutte le notti della giornata
- Alle 10:05, se la giornata è già calcolata e la notte ha cambi di schierati, avviso anche al gruppo admin col bottone Ricalcola (prima la riga solo sul log)

## v59 (2026-10-30)

- **Bottoni a risposta unica** (Luca, 30/10): premuto 🔄 Ricalcola anche sulla proposta i bottoni spariscono subito, con sotto chi l'ha avviato (prima restavano lì finché non arrivava la proposta nuova, e si poteva premere due volte); se il ricalcolo non riesce il messaggio dice di usare `/ricalcola N`. Nel controllo finale delle 20 ✅/❌ spariscono alla prima scelta e resta solo Ricalcola, che a sua volta sparisce quando lo premi

## v60 (2026-10-30)

- **Primo controllo dell'ultima notte alle 11:05**, anche a giornata già convalidata (Luca, 30/10: col live chiuso alla convalida il controllo del mattino saltava). Col live aperto lo fa il live (aggiorna anche il tabellone); col live chiuso un minuto dopo `job_primo_controllo`: cambi degli schierati col dettaglio delle statistiche sul canale log e, a giornata calcolata, al gruppo admin con 🔄 Ricalcola. Era alle 10:05 (`orari.primo_controllo`, prima `controllo_tabellini` + 5 minuti). Il controllo finale resta alle 20

## v61 (2026-10-30)

- Menu dei comandi anche per gli **amministratori dei gruppi Telegram** (stesso menu dei gruppi): diventato admin del gruppo della lega Luca non vedeva più /partita e /classifica (Luca, 30/10)

## v62 (2026-10-30)

- **`/giornata` e `/risultati` di una giornata iniziata e non convalidata** (Luca, 25/10): non più solo l'elenco delle partite ma il testo dei punteggi come `/live_results`, con scritto in testa cosa sono: «🔴 punteggi live (provvisori)» durante la giornata, «⏳ risultati calcolati, in attesa della convalida di un admin» dopo il calcolo delle 7:45. Convalidata resta coi risultati definitivi; non ancora iniziata, l'elenco delle partite. Se il calcolo non riesce, l'elenco come prima
- **In fondo ai risultati definitivi, «📊 In questa giornata»** (Luca, 25/10): 🔝 miglior e 🔻 peggior punteggio di squadra; ⭐ il giocatore coi punti che hanno contato più alti (con più partite conta la media: quel valore); 💥 la miglior singola partita, se è di un altro e la media con l'altra partita l'ha annacquata; 👀 il migliore tra tutti i giocatori a roster, anche non schierati (stessa regola), se è un altro. Chi prende la media non conta; sempre con la squadra accanto (`live.statistiche_giornata`)
- **Classifica a colori** (Luca, 28/10): in `/classifica`, `/classifica_conference` e `/classifica_full` il migliore di ogni colonna in verde e il peggiore in rosso, tranne vittorie e sconfitte (punti subiti, età, record positivi subiti, coefficiente di variazione, scarto nelle sconfitte: il più basso è il migliore). A pari merito tutti colorati; una colonna tutta uguale resta senza colori. Nota in fondo all'immagine
- Gli alias delle squadre (v6.8.0 del bot principale) valgono anche in `/partita`

## v63 (2026-10-30)

- **Top 20 della notte** (Luca, 30/10; `top.py`): alle 9 (`orari.top_notte`) nel gruppo della lega (`globals.gruppo_lega_id`) i 20 migliori fantapunti della notte appena passata tra gli **schierati** della giornata (quintetto e panchina, anche i panchinari non entrati nel calcolo), con partita, squadra e «(panchina)». Sotto, «👀 Prestazioni notevoli di giocatori firmati non schierati»: chi sarebbe nei 20 tra tutti i giocatori sotto contratto. Scarica prima i tabellini mancanti della notte; fantapunti non ancora ricontrollati, lo dice in fondo. Senza `gruppo_lega_id` non pubblica (riga nel log)
- **Storico del calcolo**: tabella `lega_calcoli_storico`, una riga per ogni versione salvata (la prima, ogni ricalcolo) con la convalida su quella convalidata; **`/storico_calcolo N`** (admin) le elenca con cosa cambia rispetto alla precedente (punti, supplementari, vincitore). Al primo avvio ci copia le versioni di adesso
- **`/dev_foto`** (dev): foto ESPN dei giocatori a roster, quante in cartella e in coda per il job notturno, chi manca (da prendere, ESPN non ce l'ha, senza id ESPN)
- Emoji a colori (Noto Color Emoji) anche in `/partita`, classifica e foto di `/player`
- `/player`: in fondo la fonte dei dati NBA (ESPN). Guida dei GM con le fonti; guida admin senza il controllo delle 10 (non c'è più dalla v60), con `gruppo_lega_id` e la regola dei playoff

## v64 (2026-10-30)

- **Foto di tutti i giocatori attivi in NBA** (Luca, 30/10), non solo di quelli a roster: sempre una alla volta nella notte americana, prima quelle che mancano ai giocatori a roster, poi gli altri che sono in un roster ESPN (circa 530 in tutto: 2-3 notti la prima volta, poi solo i rinnovi ogni 14 giorni e i cambi di squadra). `/dev_foto` conta anche gli attivi

## v65 (2026-10-30)

- **Foto di tutti i giocatori del database** con un id ESPN (Luca, 30/10), dopo quelli a roster e gli attivi in NBA: sempre una alla volta nella notte americana. Chi non gioca (né a roster né in un roster NBA) si rinnova ogni 90 giorni invece che 14, e una foto che ESPN non ha si riprova dopo 30 giorni invece che 3. `/dev_foto` conta anche tutti quelli del database

## v66 (2026-10-30)

- **Notti prima della giornata, già congelate, coi bottoni Yahoo** (Luca, 30/10: ESPN aveva corretto 7 schierati della notte del 28/10 e su Yahoo erano già aggiornati). Al controllo delle 20, se ESPN dà diversa una notte precedente della stessa giornata, il messaggio va al gruppo admin (non più solo sul canale log) col dettaglio e due bottoni: **✅ Su Yahoo è così: aggiorna** salva i valori nuovi (poi Ricalcola), **❌ Lascia com'è** non cambia niente. Prima di premere non si salva niente; registro e canale log. La stessa differenza già segnalata (in attesa o lasciata com'è) non si ripete le sere dopo: solo una riga sul log; se ESPN la cambia ancora, la segnalazione vecchia è superata e ne arriva una nuova
- Guida admin: i controlli dei tabellini riscritti in una tabella (quando, cosa fa il bot, cosa arriva) e una per i comandi a mano, al posto del paragrafo cresciuto versione dopo versione; foto di tutti i giocatori

## v67 (2026-10-30)

- **Controllo del tanking, parte 1** (Luca, 25/10 e 30/10; `tanking.py`): alle 11 del mattino dopo la prima notte di ogni giornata (`orari.controllo_tanking`) **solo al gruppo admin** gli indizi di formazioni fatte per perdere: titolare con un escluso nettamente migliore (sano, con partite, che può giocare quel posto per le posizioni eleggibili di Yahoo, almeno +8 di media o +30%), titolare indisponibile con un sano in rosa, posto vuoto, panchina non mandata. Squadre dal fondo della classifica, ⬇️ nell'ultimo terzo; «nessun indizio» se niente. **`/tanking [N]`** (admin) lo manda quando vuoi. La parte 2 (a consuntivo dopo la convalida) è da fare

## v68 (2026-10-31)

- **FADD: conta l'injury report prima della partita della sua squadra** (Luca, 31/10: Kawhi Leonard e VJ Edgecombe in G3 erano Out dopo la prima partita della notte ma prima della loro, e il bot li dava sani: la FADD non scattava finché un admin non li metteva Out a mano). Per ogni giorno in cui la squadra del titolare gioca vale l'ultimo snapshot prima della sua partita (gli injury report fitti, uno prima di ogni partita, servono a questo); nei giorni senza la sua partita, quello prima della prima partita NBA come prima. Vale anche se la sua squadra gioca solo il secondo o il terzo giorno. Stessa regola per lo status nel tab «Calcolo GN» e per la ★ di `/set_valid_status`; la pulizia dei vecchi snapshot tiene anche l'ultimo prima di ogni partita

## v69 (2026-10-31)

- Controllo del tanking: se l'escluso adesso ha un altro ruolo lo dice («ora è PG: servirebbe un cambio ruolo»), perché non si vuole costringere a un cambio ruolo subito (Luca, 31/10)
- Controllo del tanking: lo stato degli infortuni è quello **alla scadenza** (quello che il GM sapeva quando ha schierato), senza gli status decisi dagli admin per la FADD: un Out dell'ultimo minuto, poi messo Out a mano, risultava «titolare indisponibile» come indizio (Luca, 31/10)

## v70 (2026-10-31)

- **Controllo del tanking ripensato** (Luca, 31/10). Lo stato degli infortuni è quello che il GM poteva sapere: l'ultimo injury report **prima delle 21 italiane** del primo giorno (tradizione della lega; `orari.tanking_injury`), o prima della scadenza se la prima partita è prima. Il titolare indisponibile è un indizio solo se è **Out** (Questionable, Doubtful, Day-To-Day sono scommesse legittime) **e non ha giocato** nessuna partita della giornata: alle 11 dopo la prima notte solo se la sua squadra ha già finito; gli altri nel **secondo giro a fine giornata**, dopo il calcolo delle 7:45, solo se ce ne sono (se no una riga sul log)

## v71 (2026-10-31)

- **Proposta del calcolo: in fondo i titolari a 0 senza FADD** (Luca, 31/10: il caso di Kawhi Leonard). I titolari che non hanno giocato e per cui la FADD non è scattata, con squadra e motivo, «da controllare se hanno diritto alla FADD»; si correggono con `/set_valid_status GIOCATORE N` e poi Ricalcola. Solo nella proposta al gruppo admin, non nel live

## v72 (2026-10-31)

- `/classifica_conference`: in fondo a ogni conference, sotto la colonna Media, la **media punti della conference** (Luca, 31/10)

## v73 (2026-10-31)

- **`/calcola [N]`** (admin; Luca, 31/10): calcola subito una giornata senza aspettare le 7:45, **solo se tutte le sue partite NBA sono finite** (se no dice quante mancano). Senza N l'ultima giornata iniziata e non ancora calcolata. Come alle 7:45: riscarica le notti aperte, proposta al gruppo admin, secondo giro del tanking (anche con `/ricalcola` alla prima volta)
- **`/ricontrolla [GG/MM]`** (admin; Luca, 31/10): ricontrolla subito i tabellini di una notte ancora aperta (fino al controllo finale delle 20), come il primo controllo delle 11:05; senza data la notte appena passata. Su una notte già chiusa rimanda a `/controllo_notte`. Nel registro

## v74 (2026-10-31)

- `/player`, `/correggi_tabellino` e `/set_valid_status`: il nome del giocatore anche con le parole in un altro ordine («Clowney Noah»), anche nelle proposte per somiglianza (`shared/parole_nome.py`; Luca, 31/10)

## v75 (2026-10-31)

- Comandi admin e dev **solo in privato e nel gruppo admin** (Luca, 31/10): prima un admin che scriveva un comando admin nel gruppo della lega o in un altro gruppo lo vedeva eseguito lì, davanti a tutti. Ora negli altri gruppi e nei canali passano solo i comandi pubblici (menu dei gruppi e dei GM, più /start, /help, /annulla); gli altri si ignorano in silenzio, con una riga nel log (`shared/solo_gruppo_admin.py`, prova `tests/docs/solo_gruppo_admin.py`)
- Commento di `titolari_a_zero` aggiornato: è una rete di sicurezza per i casi che la FADD non copre da sola (Kawhi la prende da solo dalla v68)

## v76 (2026-10-31)

- Live (Luca, 31/10, mockup approvato): in alto la banda **NBA STANOTTE** con tutte le partite NBA vere della notte, loghi, punteggi, quarto e cronometro; quelle in corso col bordo rosso, quelle da iniziare con l'ora italiana. Punteggio, quarto e cronometro dallo scoreboard di ESPN che il live già scarica (colonne nuove in `nba_partite`)
- Loghi delle 30 squadre NBA da ESPN in `config/foto/nba/` (`nba.scarica_loghi`, all'avvio e ogni giorno, solo quelli che mancano), usati anche da `/carriera` e `/roster` del bot principale

## v77 (2026-10-31)

- **Solo per la lega** (Luca, 31/10): in privato il bot risponde solo ai GM, agli admin e al dev; agli altri «🔒 Questo bot è riservato ai GM della lega. Se pensi che sia un errore, scrivi al dev.» (anche ai bottoni e, nel bot principale, al guest mode). Dai gruppi e canali che non sono in globals.json esce da solo e lo scrive al dev (`shared/solo_lega.py`, prova `tests/docs/solo_lega.py`)

## v78 (2026-10-31)

- Live (Luca, 31/10): si aggiorna **ogni 5 minuti fino alle 2** (ora italiana), poi ogni 10 fino al mattino, per non stressare ESPN quando non c'è nessuno sveglio. Il dev la cambia dal bot con **`/dev_live_frequenza MINUTI MINUTI_TARDI HH:MM`** (senza argomenti la mostra; da 2 a 30 minuti), senza riavvio, con una riga sul canale log (tabella `louca_impostazioni`)

## v79 (2026-11-01)

- `/partita` (Luca, 01/11): sotto lo stato della partita «dati aggiornati alle HH:MM», cioè quando sono stati scaricati gli ultimi tabellini della giornata (ultimo giro del live o ultimo tabellino definitivo); in fondo resta l'ora dell'immagine
- `/dev_live_frequenza` senza argomenti mostra anche, per ogni live aperto, l'ultimo aggiornamento, quanti minuti sono passati e il prossimo giro (o quando riprova dopo un errore di ESPN)

## v80 (2026-11-02)

- Live (Luca, 02/11): a giornata in corso, dalle 18 italiane (mezzogiorno a New York, lo stesso cambio di `/notte`) la banda NBA mostra le partite della notte che arriva con i loro orari, con un aggiornamento dell'immagine apposta (senza riscaricare tabellini). Il titolo dice di quale notte si tratta: «NBA · NOTTE DEL GG/MM». Dopo l'ultima notte della giornata restano i suoi risultati
- Controllo finale delle 20: una notte senza partite non scrive più niente sul log; fuori stagione (fasi senza snapshot) il controllo finale e il primo controllo delle 11:05 non girano (Luca, 01/11)

## v81 (2026-11-02)

- `/partita` (Luca, 02/11, mockup approvato): sotto la panchina di ogni squadra, tra due righe viola, la **Tribuna** con gli altri giocatori a roster e il loro punteggio della giornata: media e singole partite tra parentesi se ne ha giocate più d'una, «vs XXX» se deve ancora giocare, DNP, «—» se la sua squadra NBA non gioca, NA se non ha una squadra NBA. Rosa alla scadenza: i ceduti dopo restano nella squadra vecchia fino a fine giornata. Va a capo tra un giocatore e l'altro

## v82 (2026-11-04)

- **`/live [N]` per tutti** (Luca, 04/11): l'immagine del live della giornata (la stessa del canale, coi dati dell'ultimo aggiornamento) a chi la chiede, con le regole di `/live_results` per la giornata; anche nei gruppi. L'aggiornamento a mano degli admin, che prima era `/live`, ora è **`/update`**

## v83 (2026-11-04)

- **`/top`** (Luca, 04/11): i migliori giocatori NBA per fantamedia della stagione (fantapunti ESPN, regular season e play-in), con partite, squadra NBA, squadra del fanta o «libero» e posizioni eleggibili; minimo il 40% delle partite della propria squadra (scritto in testa). `/top` i primi 20, `/top 50` i primi 50, `/top 50 80` dal 50° all'80°, `firmati` solo quelli sotto contratto; troppo lunga per un messaggio → file .md
- **`/pdf_giornata [N]`**: la giornata in PDF, risultati in prima pagina e poi le 12 partite come `/partita`; **`/pdf_partite [SQUADRA] [STAGIONE]`**: tutte le partite di una squadra nella stagione finora (playoff compresi quando ci saranno). PDF vettoriali con foto e loghi in miniatura, oltre i 45 MB in più file. `pypdf` e `pillow` nelle dipendenze
- `/partita`: un nome che comincia con una lettera accentata o con «—» (posto vuoto) non blocca più l'immagine (iniziali per grafema)

## v84 (2026-11-04)

- **`/giornata` come immagine** (Luca, 04/11): il tabellone della giornata, lo stesso del live; a giornata calcolata o convalidata coi risultati (etichetta CALCOLATA o CONVALIDATA, in grassetto chi ha vinto, supplementari), senza etichette dei titolari né legenda; non ancora iniziata, le partite in testo. **`/risultati`** resta il testo (non sono più sinonimi). La prima pagina di `/pdf_giornata` è questo tabellone

## v85 (2026-11-04)

- **Controllo del tanking, parte 2: a consuntivo** (Luca, 25/10 e 04/11): alla convalida di una giornata, al gruppo admin, per ogni squadra i punti dei titolari schierati contro quelli della **formazione migliore possibile** con la rosa alla scadenza (un giocatore per ruolo tra le posizioni eleggibili, punti con le regole del calcolo). Sono elencate le squadre con efficienza **sotto l'80%**, con quante volte è successo nella stagione, la posizione in classifica (⬇️ nell'ultimo terzo) e la formazione migliore; se nessuna, una riga. Storico nella tabella nuova `lega_tanking` (riconvalidare non duplica)

## v86 (2026-11-06)

- **FADD nei ricalcoli di giornate vecchie** (Luca, 04/11, trovato con klra): chi non ha nessun tabellino (fuori da inizio stagione, es. Coby White e Lively in G1) per una giornata finita da più di una settimana restava «squadra NBA sconosciuta» e il ricalcolo perdeva la FADD avuta alla convalida (G1 Tibur–Pelicancer ricalcolata −3,25 e −7). Ora la squadra si prende dagli snapshot infortuni di quei giorni. Non cambia nessun risultato convalidato; `/partita` e `/ricalcola` delle giornate vecchie tornano giusti
- **`/status [SQUADRA]`** (Luca, 06/11): gli injury status dei giocatori di una squadra, di default la tua, dall'ultimo snapshot: stato, da quando, squadra NBA, dettaglio
- **`/player`**: la prossima partita NBA (avversario, casa o fuori, giorno e ora, giornata del fantabasket) (Luca, 05/11)
- Per klra: `classifica.typ` accetta striscia e filigrana NON UFFICIALE, `/calendario` e `/calendario_full` sanno mostrare un pareggio (campi e valori che la lega non usa: loucabot non cambia)
- **Tanking a consuntivo senza cambi ruolo** (Luca, 07/11): la formazione migliore mette ognuno solo nel posto del suo ruolo di adesso, non in tutte le posizioni eleggibili (un cambio ruolo non si fa a metà giornata)

## v87 (2026-11-09, progettone v7.2.0)

- **`/player`: media delle ultime 5 giocate** (Luca, 09/11): sotto le medie della stagione, i fantapunti medi e i minuti delle ultime 5 partite in cui è entrato (le saltate e i «non è entrato» non contano, come nella media della stagione). Compare solo da 6 partite giocate in su: prima sarebbe uguale alla media della stagione
- **`/partita`: record W-L sotto i loghi** (Luca, 09/11): quello di adesso, contando le giornate convalidate della stagione; se non è semplicemente quello di prima della giornata più il risultato della partita (perché dopo ne sono state convalidate altre), sotto c'è anche «prima di questa partita: W-L». `partita.typ` accetta i campi `record` e `record_prima` (facoltativi)

## v88 (2026-11-09, progettone v7.3.0)

- **`/player`, `/status` e `/calendario` di una squadra in comune col bot principale** (Luca, 09/11): il codice sta in `shared/` (`giocatore.py`, `status_squadra.py`, `calendario_squadra.py`, `numeri.py`, `lettura.py`, `foto_player.typ`). In loucabot non cambia niente: stessi comandi, stesse risposte, e nei gruppi questi comandi restano suoi (il bot principale risponde solo in privato)

## v89 (2026-11-09, progettone v7.4.0)

- **`/rendimento NOME`** (Luca, 09/11, mockup approvato): la stagione partita per partita in un grafico, tutte le partite (play-in e playoff accorpati in fondo, col rombo), punti col colore della squadra del fantabasket di quel giorno (grigio se libero), × se non ha giocato, media delle ultime 5 e media dall'inizio della stagione, fasce delle squadre con la loro media
- **`/rendimento_carriera NOME`**: la fantamedia stagione per stagione da Basketball-Reference (regular season; chi ha cambiato squadra: il totale e le squadre in ordine), la stagione in corso dai tabellini come /player, il tondo della squadra del fantabasket; anche i giocatori storici, cercati tra i nomi di Basketball-Reference (dati dal 2002-03, caricati da Luca il 09/11)
- Codice in `shared/rendimento.py` e `shared/rendimento.typ`: gli stessi comandi anche nel bot principale, in privato

## v90 (2026-11-09, progettone v7.4.1)

- **`/top_storica ANNO [N] o [DA A]`** (Luca, 09/11): i migliori per fantamedia di una stagione passata, dalle medie di Basketball-Reference (regular season, dal 2002-03); anno come nella lega (2014 = 2014-15, anche «2014-15»); minimo il 40% delle partite di chi ne ha giocate di più quell'anno; chi ha cambiato squadra col totale e le squadre in ordine
- **`/rendimento_carriera`: come cerca il nome** (Luca, 09/11: «Deron Williams» dava i Williams della lega): prima i giocatori del bot col nome esatto, se no tutti i nomi di Basketball-Reference (un nome che è nel bot si ricollega al giocatore), solo alla fine i nomi simili del bot

## v91 (2026-11-10, progettone v7.4.2)

- **Tabellone live e finale: la fascia «PRENDONO LA MEDIA IN QUESTA GIORNATA»** (Luca, 10/11, mockup approvato): le squadre NBA senza partite nella giornata, la stessa fascia di /partita, sotto la banda NBA; anche in /live, /giornata, prima pagina di /pdf_giornata e in klra. `live.media_nba(g)`, campo `media_nba` (facoltativo) in live.typ

## v92 (2026-11-10, progettone v7.4.3)

- **`/confronto A vs B`** (Luca, 10/11; idea del 25/10): due giocatori nello stesso grafico della stagione, sulle date (A blu, B arancione), media delle ultime 5 e dall'inizio per ognuno; tabella a confronto (fantamedia come /player, partite, ultime 5, playoff, minuti, migliore), il migliore in grassetto
- **`/confronto_carriera A vs B`**: due carriere stagione per stagione, allineate per stagione di carriera (1ª, 2ª…), anche storiche; tabella con fantamedia in carriera, stagioni, partite, stagione migliore
- Codice in `shared/confronto.py` e `shared/confronto.typ`: anche nel bot principale, in privato
- **Dati storici dal 1979-80** (Luca, 10/11): caricate le stagioni di Basketball-Reference fino al 1979-80, la prima con tutte le statistiche della fantamedia (le triple); testi di /top_storica e /rendimento_carriera aggiornati. Le righe senza fantamedia (stagioni prima, se mai caricate) non entrano

## v93 (2026-11-10, progettone v7.4.4)

- **Nomi scritti male in `/rendimento_carriera`, `/confronto_carriera`** (Luca, 10/11: «Micheal Jordan» chiedeva di scegliere tra Jordan Mickey e Michael Jordan): i nomi simili di Basketball-Reference in ordine di somiglianza, e se il primo è nettamente il più vicino (`SOMIGLIANZA` 0,88, `STACCO` 0,06) vale solo lui

## v94 (2026-11-10, progettone v7.4.5)

- `disable_web_page_preview` (deprecato in python-telegram-bot) sostituito da `link_preview_options` (nessun cambio visibile)

## v95 (2026-11-10, progettone v7.4.6)

- **`/rendimento_carriera`** (Luca, 10/11): un tondo per ogni squadra del fantabasket in cui è stato nella stagione (prima solo una), uno sopra l'altro, e i nomi colorati sotto la barra

## v96 (2026-11-10, progettone v7.5.0)

- **`/giocatori [filtri]`** (Luca, 10/11): cerca tra i giocatori per posizioni eleggibili, FA/firmati/diritti, squadra NBA o del fantabasket, nome (regex), stagione, top per media, costo, anni, infortunati; un messaggio, o i primi 10 e un file `.md`. `/giocatori aiuto` per i filtri. Codice comune col bot principale in `shared/elenco_giocatori.py`

## v97 (2026-11-10, progettone v7.5.1)

- **`/giocatori` risponde con un'immagine** sul viola di Yahoo come `/partita`, con le foto (un album oltre i 25), e sotto sempre il file `.md` con tutti

## v98 (2026-11-10, progettone v7.5.2)

- **`/giocatori`**: più valori dello stesso filtro in «o» (`fa firmati`, `nba:LAL,BOS`, `squadra:Alfa,Beta`, `nba:no,BOS`), filtri diversi in «e»

## v99 (2026-11-11, progettone v7.5.3)

- **`/partita`**: status abbreviato dell'ultimo report infortuni accanto al nome (OUT e SOSP rossi; D, Q, DTD, PROB arancio) finché la giornata si gioca; orario italiano sotto le partite da giocare

## v100 (2026-11-11, progettone v7.6.0)

- **Chi prende la media prende la fantamedia di Basketball-Reference**, l'ultima rilevazione prima della prima partita della giornata (il bot principale la riscarica alle 20 della sera prima); se bref non ha il giocatore, i tabellini ESPN. Anche nella colonna Media di `/partita` e del foglio. Le giornate iniziate prima dell'11/11 non cambiano

## v101 (2026-11-11, progettone v7.6.1)

- Media di bref: taglio sempre fisso (prima partita della giornata, o la prima partita NBA dei suoi giorni, o le 12 di New York del primo giorno), mai «adesso»: un ricalcolo usa sempre la stessa rilevazione

## v102 (2026-11-11, progettone v7.6.3)

- **`/rendimento` ridisegnato** (variante A): viola Yahoo, quattro riquadri, barre per partita col colore della squadra del fantabasket, ultime 5 e media della stagione, mesi sull'asse; sotto le 5 partite giocate niente grafico ma «troppo pochi dati». `/rendimento_carriera` resta com'era

## v103 (2026-11-11, progettone v7.6.4)

- **`/rendimento_carriera`**: quattro riquadri (fantamedia, stagioni, migliore, in corso o «non gioca nel …»), linea tratteggiata della fantamedia in carriera, picco in oro; resta blu

## v104 (2026-11-13, progettone v7.7.0)

- **`/player` in immagine**: viola Yahoo, foto, status, prossima partita, riquadri (fantamedia in giallo, ultime 5, migliore, peggiore, stagione passata), fantabasket, 9 categorie, ultime partite; didascalia nome e giorno. `player.extra` per il testo sotto (klra)

## v105 (2026-11-13, progettone v7.7.1)

- `/player`: sotto le 9 categorie le partite giocate col dettaglio delle squadre NBA («BOS poi NYK»)

## v106 (2026-11-13, progettone v7.7.2)

- `db.medie_bref`: una sola query sulla stagione invece di una per giocatore (il calcolo della giornata passava da 0,2 a 2,5 secondi)

## v107 (2026-11-14, progettone v7.8.0)

- **`/giocatori`**: negazioni (`-C`, `-nba:LAL`, `-firmati`), gruppi alternativi con `|` o «oppure» (`C fa | PF diritti`), filtro `watch` (la watchlist del bot principale, solo in privato)
- `/player`: gancio `bottoni_di` per i bottoni sotto l'immagine (il bot principale ci mette «👁 Segui»)

## v108 (2026-11-14, progettone v7.9.0)

- **Quasi NBA Cup**: `cup.py` (esiti di Q1 e Q2 dai punteggi di squadra della giornata, nella proposta agli admin, salvati con la convalida in `lega_cup`), messaggio della Cup sul canale aggiornato nello stesso giro del live e definitivo alla convalida (dopo la finale anche il messaggio della vincitrice), `/quasi_cup`. Dati e immagine in `shared/quasi_cup.py`

## v109 (2026-11-14, progettone v7.9.1)

- **Quasi NBA Cup, Q1 e Q2 come le giornate**: `/partita Q1` (la tua semifinale, o `/partita Alfa Q1`; Q2 la finale), con la fascia della Cup, il piazzamento in qualificazione sotto i loghi, avversario e bonus casa della Cup; `/giornata Q1` (tabellone delle semifinali), `/risultati Q1`, `/live Q1` (l'immagine della Cup), `/pdf_giornata Q1`. Prima della fine della qualificazione le semifinali sono «se finisse oggi»
- Date della qualificazione da `settings.json` (`/settings` nel bot principale)

## v110 (2026-11-14, progettone v7.9.2)

- `/giocatori`: filtro `rookie` (i firmati col contratto rookie), `-rookie`
- `/player`: il draft dei rookie (firmati e diritti) sotto il contratto, nell'immagine e nel testo

## v111 (2026-11-14, progettone v7.9.3)

- Alla convalida il live non si cancella: diventa il tabellone convalidato, con la convalida nella didascalia (`live.pubblica_definitivo`)

## v112 (2026-11-14, progettone v7.9.4)

- Classifica: la vincitrice della Quasi NBA Cup vince ogni spareggio a pari record, col 🏆 accanto al nome solo quando serve

## v113 (2026-11-14, progettone v7.9.5)

- `/importa_playoff` e `/calendario_playoff`: le date delle giornate dei playoff (`calendario_playoff.py`, tabella `lega_giornate_playoff`)
- Codici G/P nei comandi con la giornata (P1 = la giornata dopo l'ultima di regular season)
- `playoff.typ`: il tabellone approvato, ancora da collegare

## v114 (2026-11-15, progettone v7.9.6)

- `/giocatori`: i FA con la regola della lista FA (ultime due stagioni, fino allo switch)
- `/calendario_playoff`: testo corretto (i nostri playoff sono nella parte finale della regular season NBA)

## v115 (2026-11-15, progettone v7.9.7)

- `/confronto` (viola, solo linee) e `/confronto_carriera` (blu) nelle grafiche nuove di `/rendimento` e `/rendimento_carriera`
- `/rendimento` e `/confronto`: fascia gialla e media dei nostri playoff; play-in e playoff NBA in grigio

## v116 (2026-11-15, progettone v7.10.0)

- **Playoff, passo 1** (`playoff.py`): avviso di fine regular season, passaggio dopo il cambio di fase (congelamento, seed, bozza agli admin), `/set_seed`, conferma, blocco alle 15 (P1 in calendario con le gare 1), `/playoff`; classifica senza le giornate P

## v117 (2026-11-15, progettone v7.11.0)

- **Playoff, passo 2**: alla convalida di ogni giornata P le serie si ricontano e la giornata dopo entra in calendario con le gare delle serie aperte; turno nuovo quando tutte le serie sono finite (semifinali di conference, finali di conference, finale in casa della meglio classificata in classifica generale); campione sul canale; convalide rifatte gestite; promemoria se la convalida tarda
- `/playoff` e il tabellone sul canale con le serie, le vittorie e ogni gara; aggiornato a ogni convalida
- Live delle giornate P: «P3 · Giornata 41» e la serie sopra ogni partita
- Niente report del tanking nelle giornate P; `/set_seed` chiuso dopo il blocco

## v118 (2026-11-15, progettone v7.11.1)

- Tabellone dei playoff: nel riquadro della finale i nomi veri delle conference (da `divisions.json`) al posto di «Ovest» ed «Est» scritti nel template

## v119 (2026-11-15, progettone v7.12.0)

- Tabellone dei playoff più leggibile su Telegram (mockup approvato): immagine più stretta e scritte più grandi, primo turno a due colonne con la 1ª e la 2ª già nella loro semifinale, gare con giornata e punteggi
- Riquadro della finale con le due squadre (e il piazzamento nella conference), le gare e poi la campione

## v120 (2026-11-15, progettone v7.13.0)

- `/classifica_home_away`: la classifica in casa e in trasferta, con la struttura di `/classifica_conference` (mockup approvato)
- Registro: `/importa_playoff`, la Quasi Cup nella nota della convalida, nei playoff le partite cambiate da una convalida rifatta e la giornata già iniziata non toccata

## v121 (2026-11-15, progettone v7.14.0)

- **`/rendimento_team [SQUADRA]`** (mockup approvato): il rendimento di una squadra giornata per giornata, coi punti dell'avversario, casa e trasferta, medie, migliore e peggiore, i nostri playoff e la panchina (linea e riga con media, posizione nella lega, migliore, supplementari)
- `/classifica_home_away` in due messaggi: in casa, poi in trasferta

## v122 (2026-11-15, progettone v7.14.1)

- `/classifica_home_away` in ordine di percentuale di vittorie, con la colonna «% V»

## v123 (2026-11-15, progettone v7.15.1)

- **Playoff nei fogli Google**: i tab del foglio di controllo del calcolo si chiamano «Calcolo P3» nelle giornate P; i playoff vanno nel foglio a parte «Playoff 26-27», come il vecchio foglio dei playoff (teste di serie, tabellone, giornate per turno con la serie), con la formattazione sui colori del tabellone, il Calendario resta della regular season. Serve `clasp push` e Nuova versione (gas)
- Per il report di fine regular season (ancora da fare): la percentuale di partite giocate notte per notte (roster: mentre il giocatore era in squadra; quintetto: i titolari schierati davvero), fuori chi non ha mai giocato. `/classifica_full` non cambia

## v124 (2026-11-16, progettone v7.16.0)

- Grafiche (mockup approvati): in `/player` il contratto in evidenza come nel roster (bolla con importo e anni); in `/rendimento` e `/confronto` l'etichetta della squadra del fantabasket col contratto sotto il nome e più date sull'asse (una partita ogni cinque; il 10 e il 20 di ogni mese); in `/partita`, per chi sta giocando, il quarto e il minuto della partita NBA sotto i punti

## v125 (2026-11-17, progettone v7.17.0)

- `/correggi_tabellino`: la correzione è permanente, resta anche quando il bot riscarica i tabellini da ESPN (ricalcolo, 7:45, controllo delle 20) senza congelare la notte; elenco delle correzioni a mano nella proposta di calcolo e nel controllo delle 20, col valore che ESPN dà adesso; `annulla` per tornare a ESPN

## v126 (2026-11-17, progettone v7.17.1)

- Fix: all'avvio la migrazione aggiungeva la colonna `espn_ultimo` a `tabellini_corretti` prima di creare la tabella, e su un database senza la tabella il bot non partiva; ora la crea prima (test: la migrazione su un database senza la tabella)

## v127 (2026-11-18, progettone v7.18.0)

- `/player` (mockup approvato il 18/11): sotto i quattro riquadri della stagione un rigo «STORICO» con la stagione passata e la **fantamedia in carriera** (pesata sulle partite, come `/rendimento_carriera`), più chiari; le 9 categorie in sigle inglesi (pts, reb, ast, stl, blk, to, 3pm, FG%, FT%) e così la riga sotto; nelle ultime partite tutte le 9 categorie (quelle a 0 no), FG e FT con fatti/tentati e percentuale
- `/rendimento_carriera` (mockup approvato il 18/11): sotto ogni squadra del fantabasket della stagione il **contratto di quella stagione** in una bolla del colore della squadra (importo × anni rimasti quell'anno; dopo una trade lo stesso contratto sotto tutte e due le squadre)
- Prove: le migrazioni di avvio su un database vuoto (`migrazioni_vuoto`)

## v128 (2026-11-19, progettone v7.18.2)

- `/rendimento_team`: la posizione per media («Nª della lega») poteva uscire 25ª su 24 (segnalato da Luca): la classifica arrotonda la media agli ottavi e la si confrontava con la media esatta della squadra; ora con quella della classifica
- Prove: `louca_media_bref` non dipende più dalla data di oggi (una rilevazione a `NOW()` cadeva prima della giornata finta del 20/11)

## v129 (2026-11-21, progettone v7.19.0)

- Se Telegram non risponde all'avvio (come il 19/11) il bot aspetta invece di andare in crash, e intanto scarica partite NBA, tabellini e infortunati (al massimo ogni 5 minuti; `avvio.scarica_senza_telegram`)
- I job a orario fisso (sincronizzazione, primo controllo, calcolo, tanking, top della notte, controllo finale) segnano quando hanno girato (`job_eseguiti`); se il bot era giù alla loro ora, alla ripartenza si rifanno e il canale di log lo dice
- Ordine dei comandi per i GM: guida, la giornata, classifiche, giocatori, PDF in fondo
- Prove: `louca_avvio`; `louca_risultati` non dipende più dalla data di oggi (roster ESPN «recenti»)

## v130 (2026-11-21, progettone v7.20.0)

- **`/rendimento_situazione NOME [periodo]`** (Luca, 21/11, mockup approvato): la fantamedia divisa per quintetto, panchina, tribuna e free agent (come la query fatta a mano per Hezonja), in testo, e se è stato in più squadre una tabella squadra × situazione con totali e la casella migliore in oro. Periodo: niente (stagione), una data, due date, o le ultime N partite giocate (N > 5). Solo partite giocate di regular season

## v131 (2026-11-21, progettone v7.20.1)

- `/rendimento_situazione`: l'immagine arriva sempre, anche se nel periodo è stato in una squadra sola (Luca, 21/11)
- `/player`: nelle ultime partite la giornata («G5») sotto la data e dov'era il giocatore in quella giornata accanto all'avversario, in una pastiglia colorata: QUINTETTO, PANCA, TRIBUNA, FREE AG. (Luca, 21/11, mockup approvato)
- Per klra (nessun cambiamento qui): fantapunti di rendimento, confronto e situazione e medie storiche passano da `shared/non_ufficiale.py`; le immagini di rendimento, carriera, confronto, situazione, squadre, Cup, casa/trasferta e playoff leggono striscia e filigrana NON UFFICIALE se ci sono

## v132 (2026-11-21, progettone v7.20.2)

- **`/rendimento NOME [periodo]`** e **`/confronto A vs B [periodo]`** (Luca, 21/11, mockup approvato): come `/rendimento_situazione`, una data, due date o le ultime N partite giocate (N > 5). Primo riquadro «Nel periodo» con accanto la media della stagione intera, il periodo nel titolo, la riga tratteggiata è la media del periodo
- `/rendimento_situazione`: solo l'immagine, niente testo (Luca, 21/11)
- **Telegram che cade col bot acceso** (Luca, 21/11): i download da ESPN vanno avanti; un job a orario fisso (calcolo, controlli, sincronizzazione…) che finisce mentre Telegram non risponde non si segna come fatto; ogni 5 minuti il bot controlla e, quando Telegram torna, lo rifà e scrive sul canale di log dalle–alle e se era la rete del server o Telegram (`avvio.job_sentinella`)

## v133 (2026-11-21, progettone v7.20.3)

- Periodo **a cavallo di due stagioni** in `/rendimento`, `/confronto` e `/rendimento_situazione` (Luca, 21/11, mockup approvato): in `/rendimento` una linea viola dove inizia la stagione nuova, in `/confronto` l'estate tagliata da una banda grigia «off-season»; le ultime N si completano con la stagione prima (mai preseason); fasce dei nostri playoff e inizio di play-in e playoff NBA per ogni stagione
- Primo riquadro col periodo: accanto la fantamedia della **stagione principale** (più partite nel periodo, a parità la più recente)
- **Titoli veri**: «dal … (primi dati del bot)» se la data è prima dei dati, «a oggi» se la fine è nel futuro, «tutte le K partite giocate nei dati del bot» se sono meno di N; una data scritta male ha la sua risposta invece di finire nel nome

## v134 (2026-11-21, progettone v7.20.4)

- `/correggi_tabellino`: il suggerimento dopo la correzione segue lo stato della giornata (Luca, 21/11: «non deve dirmi di fare ricalcola se la giornata non è finita»): non ancora calcolata → non serve altro (il live e il calcolo la prendono da soli); calcolata e non convalidata → `/ricalcola N` e convalida; già convalidata → `/ricalcola N` e riconvalida (`congelamento.cosa_fare`)

## v135 (2026-11-21, progettone v7.20.5)

- Esempi negli «Uso:» di `/notte`, `/partita`, `/pdf_partite`, `/set_seed`, `/rendimento_team` con squadre vere a caso; nelle guide segnaposti (Luca, 21/11)

## v136 (2026-11-21, progettone v7.21.0)

- **Le viste del bot principale** (Luca, 21/11): `/roster`, `/assets`, `/pdf_roster`, `/pdf_assets`, `/pick`, `/pick_lega`, `/carriera`, `/team_diff`, `/trova_trade`, `/penalita` (solo da vedere: assegnare e revocare resta nel principale). Stesso codice (`vista.py`, il codice del principale montato nel container), nel menu dei gruppi e dei GM dopo `/player` e `/giocatori`, i PDF in fondo. Nei gruppi rispondono qui, il principale li tiene in privato

## v137 (2026-11-22, progettone v7.22.0)

- `/pick` nuovo del principale (pick in mano a una squadra coi colori della sua palette, `/pick ANNO` tutto un draft, il dettaglio con squadra, giro e anno): qui la descrizione nel menu e la guida

## v138 (2026-11-22, progettone v7.23.0)

- Tanking a consuntivo: per ogni squadra sotto l'80% le righe dei ruoli dove lo schierato non era il migliore («PG: schierato X 8,50 — c'era Y 32,73 (−24,23)»), dalla scelta più cara, FADD e posto vuoto segnati; senza i titolari (dati vecchi) la formazione migliore come prima (`tanking.scelte`, i titolari in `consuntivo()["messi"]`)

## v139 (2026-11-22, progettone v7.24.0)

- `/rendimento`: sotto il grafico la **distribuzione dei fantapunti** (box plot) e il **decile della lega** (codice in `shared/rendimento.py`)
- `/carriera` e `/trova_trade` (dal bot principale, vista.py): le medie per squadra e prima → dopo la trade

## v140 (2026-11-22, progettone v7.24.1)

- `/carriera` e `/trova_trade`: medie solo coi tabellini da quando c'è il bot; in off-season la stagione prima da Basketball-Reference; `/rendimento`: nel decile «dati dal» del tratto confrontato

## v141 (2026-11-22, progettone v7.24.2)

- All'avvio i tabellini di prima del bot (prima del 25/07/2026) vanno in `nba_tabellini_prima_del_bot`: i dati partono dalla stagione 2026-27

## v142 (2026-11-22, progettone v7.25.0)

- I «Quale?» a pagine e di chi ha cercato, il nome tra apici, la scelta dei due nomi in `/confronto` e `/confronto_carriera`, il giocatore in `/trova_trade` (vedi il CHANGELOG del bot principale)

## v143 (2026-11-23, progettone v7.26.0)

- `/rendimento_carriera`: le 9 categorie a partita di tutta la carriera sotto il grafico

## v144 (2026-11-23, progettone v7.27.0)

- `/draft [ANNO]`: il tabellone del draft, un'immagine per giro (shared/draft_vista)
- `/giocatori`: filtro sulla fantamedia `media:30+`, `media:20-`, `media:20+ and media:30-`

## v145 (2026-11-23, progettone v7.27.1)

- Al blocco del tabellone dei playoff: classifica finale salvata (`lega_classifica_finale`, per lottery e draft del bot principale) e le odds della lottery sul canale

## v146 (2026-11-23, progettone v7.27.2)

- `/lottery`: le odds della lottery, come `/playoff` (se finisse oggi, poi con la classifica finale)
- `/draft` prima dell'ordine: se finisse oggi, le 12 soggette alla lottery

## v147 (2026-11-23, progettone v7.28.0)

- **Sorteggio del calendario con drand** (Luca, 15/11 e 23/11), come la lottery: `/calendario_quando GG/MM HH:MM` lo annuncia sul canale (round, conference, impronta, link, codice e `LEGGIMI.txt` allegati); all'ora il bot sorteggia le 38 giornate con la struttura di Henry e **mai più di 2 partite di fila in casa o fuori** (prima arrivava a 13-16), le pubblica col CSV; `/importa_date` unisce le date al sorteggio e importa il calendario
- `py_ecc` per la firma BLS del round (si ricostruisce l'immagine)

## v148 (2026-11-24, progettone v7.28.1)

- `/lottery` solo quando ha senso (Luca, 24/11): stima in regular season, classifica finale dai playoff al draft (ai rinnovi quella della stagione prima: prima cercava quella nuova), dopo il draft «non c'è una lottery da stimare»
- La classifica di adesso salvata ogni 10 minuti (`lega_classifica_oggi`) per `/draft` del bot principale; `/draft` senza anno: il draft passato fino alla 10ª giornata convalidata
- `/player`: il riquadro **Minuti** (media a partita, ultime 5 con ▲/▼)

## v149 (2026-11-25, progettone v7.28.3)

- `/confronto`: il riquadro **Testa a testa** (Luca, 24/11): tra le sere in cui hanno giocato tutti e due, quante ne ha vinte ognuno

## v150 (2026-11-25, progettone v7.29.0)

- Col gruppo di audit: lì anti-tanking, dettaglio del calcolo, controlli dei tabellini, sincronizzazione delle 8:30; nel gruppo admin la proposta breve (da convalidare, 0 da controllare, partite close, link)
- 0 da controllare: non chi avrebbe la FADD ma non ha un panchinaro del ruolo; partite close entro 10 punti, supplementari compresi

## v151 (2026-11-26, progettone v7.31.0)

- **`/prestazione GIOCATORE [DATA]`** (Luca, 26/11, mockup approvato): la singola notte di un giocatore in immagine, con tabellino, media, posto nella stagione e nella notte, fantabasket, badge e come nascono i fantapunti; ◀ ▶ per le altre notti; se non ha giocato 0 col motivo e la partita prima e dopo; se la squadra non giocava si sceglie; offseason e prima dei tabellini lo dice

## v152 (2026-11-26, progettone v7.31.1)

- `/prestazione`: il confronto sia con la media fino a quella notte sia con quella di tutta la stagione (riquadro, tabellino, tiri)

## v153 (2026-11-26, progettone v7.31.2)

- `/prestazione` (Luca, 26/11): due riquadri, la media fino a quella notte e quella della stagione; la squadra del fantabasket in evidenza, in una fascia sua

## v154 (2026-11-26, progettone v7.33.0)

- **`/prospetto_rinnovi [SQUADRA]`** (Luca, 26/11): i rinnovi della prossima offseason in un'immagine, stima dalla regular season al break, numeri veri ai rinnovi (codice in shared/prospetto_rinnovi.py, lo stesso del bot principale)

## v155 (2026-11-26, progettone v7.34.0)

- `/calendario_quando`: il sorteggio si fissa solo in offseason-fa e offseason-ruoli (senza argomenti lo stato, sempre); senza calendario il bot principale non passa alla regular season
- `/rendimento`: il percentile nel ruolo (guardie, ali, centri: i gruppi in cui è eleggibile) sotto il decile della lega

## v156 (2026-11-26, progettone v7.35.0)

- `/prestazione`: la composizione dei fantapunti (punti, assist, rimbalzi, recuperi, stoppate; perse a parte), la notte contro la media della stagione intera

## v157 (2026-11-26, progettone v7.35.3)

- Sincronizzazione delle 8:30: con la stagione senza calendario (dai rinnovi all'import delle date) scarica comunque i roster ESPN, così i movimenti NBA dell'estate hanno il giorno giusto

## v158 (2026-11-26, progettone v7.36.0)

- **`/archivia_calcolo`** (admin): a fine stagione, dopo la finale, i tab «Calcolo GN/PN» del foglio di controllo copiati in un file nuovo («Calcolo 2026-27 · archivio») e tolti; una volta per stagione. Finché la stagione vecchia non è archiviata, i tab della nuova non si scrivono (lo dice la proposta del calcolo)
- `/pick` e `/pick_lega` con la data (dal bot principale)

## v159 (2026-11-26, progettone v7.37.0)

- **`/scenari`** (Luca, 26/11): gli scenari di fine regular season in tre immagini, una per conference (stato, seed possibili, playoff e bye in %, cosa serve, partite chiave) e la corsa alla lottery (posti 1–6, 1ª scelta e top 4 con le odds del regolamento). Le frasi sono certe, le percentuali vengono da 20.000 simulazioni con le medie, in cui le ultime 5 partite pesano il triplo e dalla 6ª alla 10ª il doppio, e la forza di ogni squadra che si muove di giornata in giornata (più variabilità quando manca tanto). Sul canale principale dopo ogni convalida delle ultime 5 giornate

## v160 (2026-11-27, progettone v7.38.0)

- `/importa_calendario` e `/importa_date` a stagione iniziata: le giornate con dei risultati devono restare identiche (date e partite), altrimenti l'import si rifiuta e dice quali; prima si cancellavano e riscrivevano anche quelle (controllo delle funzioni per fase)

## v161 (2026-11-28, progettone v7.39.0)

- `/partita` (Luca, 28/11; mockup approvato): sotto i punti di ogni notte **contro chi** gioca («vs MIA», «@DEN»), in corso sotto il minuto e anche a partita finita; accanto al nome di ogni squadra chi ha **confermato il quintetto** (admin con nome e ora, «solo bot» in automatico, o non ancora confermato), solo nella giornata in corso da quando è iniziata e in quella prima

## v162 (2026-11-28, progettone v7.42.0)

- `/giocatori`: `ordina:CAMPO+` crescente, `ordina:CAMPO-` decrescente (il default); sotto il file la ricerca riscritta da copiare (Luca, 28/11)
- Nuovo **`/giocatori_build`**: la ricerca di `/giocatori` costruita coi bottoni, un passo alla volta (`shared/giocatori_build.py`, lo stesso nel bot principale e in klra)

## v163 (2026-11-28, progettone v7.42.2)

- `/giocatori_build`: i numeri partono da 10 e si cambiano con le frecce; gli anni di contratto 1, 2, 3 (Luca, 28/11). Nell'intestazione di `/giocatori` costo e anni per esteso

## v164 (2026-11-29, progettone v7.43.0)

- Convalida: prima i quintetti controllati da un admin (IPanchinari). La proposta dice quali mancano; con ✅ Convalida e controlli mancanti la giornata non si convalida, nel gruppo arriva l'elenco e il bottone «⚠️ Convalida lo stesso (sconsigliato)» (Luca, 29/11)
- `/partita`: sotto l'avversario il punteggio della partita NBA vera, prima i punti della squadra del giocatore, con W o L a partita finita (Luca, 29/11; mockup approvato)

## v165 (2026-11-29, progettone v7.44.0)

- `/set_valid_status`: «⚠️ Un altro status (non negli snapshot)» per imporre uno status anche se nessuno snapshot l'ha visto, con l'avviso che per il calcolo conta solo disponibile o no; «imposto» nel registro e nel canale log (Luca, 29/11)

## v166 (2026-11-30, progettone v7.44.2)

- `/rendimento_carriera`: in una stagione, dopo una trade, la bolla del contratto non si ripete se il contratto è lo stesso (Luca, 30/11)

## v167 (2026-11-30, progettone v7.45.0)

- **`/fortuna_calendario`**: quanto il calendario vero ha aiutato o penalizzato ogni squadra, con 2000 calendari estratti con lo schema del sorteggio e i punteggi veri (fortuna, vinto meno / più, playoff, bye, posto) (Luca, 30/11)

## v168 (2026-11-30, progettone v7.46.0)

- **`/scenari`**: le certezze contano gli scontri diretti già decisi (quando l'avulsa mette una davanti all'altra qualunque squadra finisca a pari e comunque vadano le partite rimaste); quando basta vincere uno spareggio ancora aperto la frase dice quale: lo scontro diretto del G…, la media punti (Luca, 30/11)

## v169 (2026-12-01, progettone v7.47.0)

- **`/xpartita [SQUADRA]`** (Luca, 01/12; mockup approvato): `/partita` della giornata in corso (o della prossima) con i fantapunti attesi (xFP: media pesata, ultime 10 ×2 e ultime 5 ×3, a inizio stagione anche la stagione scorsa; al quarto) per chi deve ancora giocare, i punti effettivi attesi e il punteggio proiettato (all'ottavo), la FADD prevista per chi è Out, la probabilità di vittoria da 10.000 simulazioni (bonus casa, scarto, supplementari) e la filigrana «PROIEZIONE»

## v169a (2026-12-01, progettone v7.47.0a)

- `/xpartita` (Luca, 01/12): cosa sono gli xFP in cima alle note e nella didascalia; l'immagine non supera più i 2560 px per lato (oltre, Telegram la ricomprimeva sgranata: vale anche per `/partita` lunghe)

## v170 (2026-12-02, progettone v7.47.4)

- **Calcolo** (Luca, 02/12: «quando una squadra prende media i punteggi non in ottavi si arrotondano»): i totali di squadra (regolamentari, supplementari, finali) sono la **somma esatta**, non più arrotondata all'ottavo. All'ottavo resta solo la media delle partite giocate da un giocatore; la media della stagione di Basketball-Reference (due decimali) entra com'è. Anche lo scarto di 5 si confronta sui totali esatti (`numeri.esatto`, senza il rumore della virgola mobile). Lo stesso nei totali di `/xpartita`

## v171 (2026-12-02, progettone v7.47.7)

- **Ricalcoli di giornate vecchie** (Luca, 02/12: «non voglio sorprese con ricalcoli»): un titolare infortunato da inizio stagione, senza tabellini, perdeva la FADD avuta alla convalida perché gli snapshot infortuni vecchi non hanno la squadra NBA scritta («squadra sconosciuta»: in G1 Bologna 20,50, Pelicancer 7,00, Tibur 3,25). Ora, solo per chi resta senza squadra, quella che aveva quel giorno: roster ESPN di adesso a ritroso coi movimenti NBA dopo la giornata, poi il primo tabellino dopo. Chi una squadra la trovava già non cambia

## v172 (2026-12-03, progettone v7.48.0)

- **`/top_quintetto [SQUADRA]`** (Luca, 03/12; mockup approvato senza la colonna del quintetto di adesso): i 5 migliori per fantamedia Basketball-Reference, uno per ruolo del Fanta, tra chi ha giocato almeno il 20% delle partite delle sue squadre NBA nei periodi in cui c'era; somma delle medie ed esclusi. Codice in `shared/top_quintetto.py`, anche nel bot principale

## v173 (2026-12-03, progettone v7.48.1)

- **«Telegram non rispondeva … (5 min)»** (Luca, 03/12: «non è strano siano sempre di 5 minuti?»): i 5 minuti erano il passo della sentinella, non la durata. Ora prima di dire giù riprova 3 volte ogni 20 secondi (un timeout di un attimo non conta più), da giù riprova ogni 20 secondi e la durata è quella vera; un'interruzione sotto i 2 minuti senza job da rifare resta solo nel log del container

## v174 (2026-12-03, progettone v7.50.0)

- **`/xpartita` coi compagni Out** (Luca, 03/12; provato con `strumenti/correzione_assenze.py`: nelle partite con un compagno della rotazione assente la media pesata sottostimava di ~2 punti, con la correzione la distorsione va a 0): +b a partita per ogni compagno della rotazione Out che ha giocato in una delle ultime 10 della sua squadra; b dinamico, stimato ogni giorno sulla stagione (~1,75 a inizio dicembre), mescolato con la partenza quando i dati sono pochi, tra 0 e 4. Nota con b e chi manca

## v175 (2026-12-03, progettone v7.51.0)

- **`/xpartita`: gli Out possono rientrare e le probabilità sono meno sicure** (Luca, 03/12; provato con `strumenti/calibra_probabilita.py` rifacendo ogni sfida dalla 3ª alla 16ª com'era alla vigilia: dei titolari Out alla vigilia il 55% poi ha giocato, e un «90%» perdeva una volta su sette). Chi è Out salta le partite fino al giorno del report (OUT nella casella); quelle dopo le gioca con la quota di rientro (xFP più chiari, percentuale in arancione); se non gioca, FADD col primo panchinaro del ruolo (↑ con la percentuale che resta). La variabilità di ogni partita è allargata di k. Quota e k ricalcolati ogni giorno sui dati della stagione, niente numeri fissi («non voglio numeri fissi magici ma numeri ricalcolati con metodo»): quota = (rientrati + 1) / (Out + 2) dei titolari Out alla vigilia delle giornate convalidate; k = dispersione degli errori standardizzati degli xFP dei giocatori schierati. Nella prova: Brier 0,1936 → 0,1855, favorite vinte 120 → 121 su 168, nessuna fascia di probabilità fuori dall'intervallo. Note «Out» e «FADD possibile», variabilità nella nota della probabilità, legenda (mockup approvato)

## v176 (2026-12-06, progettone v7.52.0)

- **`/giocatori`**: filtri `pick:` (la scelta al draft del fantabasket: `pick:1-15`, `pick:10-`, `pick:20+`) e `draft:` (l'anno: `draft:2025`, `draft:2024+`, `draft:2023-`), per rookie, diritti e chi ha già il contratto normale (Luca, 06/12); nell'immagine minuti a partita, ultime 5 sotto, draft sotto il contratto, 👁 per i giocatori della tua watchlist in privato (mockup approvato); nel .md Min e Draft; `/giocatori_build` con 🎯 Pick e 🗓 Anno del draft

## v177 (2026-12-07, progettone v8.3.1)

- `/team_diff` (dal bot principale, `vista.py`): niente intervalli prima del 26/07/2026 (il 25 c'è la migrazione dei roster), lo dice e non calcola niente.

## v178 (2026-12-07, progettone v8.5.1)

- **L'ottavo solo nei punteggi** (Luca, 07/12: «l'ottavo lo volevo solo nei punteggi, nelle medie di chi gioca più volte e di riflesso nel punteggio finale»): le medie delle viste sono esatte, a due decimali. `/player` (fantamedia, ultime 5, stagione scorsa, carriera), `/giocatori` (media e ultime 5), `/rendimento` e `/confronto`, la media delle squadre in classifica (anche delle ultime partite) e negli scenari, il miglior quintetto. Restano all'ottavo il punteggio della giornata, la media di chi gioca più volte, la media presa nel calcolo e gli xFP di `/xpartita`. Con la media esatta in classifica, a parità di media all'ottavo ora vince la media vera.

## v179 (2026-12-08, progettone v8.8.0)

- **Ospiti** (Luca, 08/12): anche chi il dev aggiunge come ospite (globals.json `ospiti`, con loucabot nella sua lista) può usare le viste di loucabot. Senza squadra: i comandi che di partenza mostrano la propria squadra gli chiedono quale.

## v180 (2026-12-08, progettone v8.9.0)

- Il menu da admin si aggiorna una volta al giorno (alle 5:17) e all'avvio: chi il dev fa admin dal bot principale trova i comandi da admin, chi non lo è più torna al menu dei GM (`shared/menu_admin`). I permessi valgono subito.

## v181 (2026-12-10, progettone v8.11.0)

- **Dump degli spareggi** (Luca, 10/12: «io volevo una cosa del genere»): alla conferma del tabellone dei playoff, nel gruppo admin e sul canale principale, la «Risoluzione tie-break 26/27»: per ogni record con più squadre a pari gli scontri diretti, la classifica avulsa con tre o più squadre, media punti fatti e differenza quando servono, la vincitrice della Quasi Cup, chi va avanti e perché, le posizioni. Come rich message di Telegram (titoli veri; se Telegram non lo accetta, testo normale), e nel gruppo admin anche il file .md.
- **`/set_seed` anche dopo il blocco** (Luca, 10/12): con la conferma di un admin, tra squadre già ai playoff della stessa conference e prima che inizi la P1. Rifà serie e P1, aggiorna il tabellone e lo dice sul canale.

## v182 (2026-12-11, progettone v8.12.2)

- **`/notte` fuori giornata** (Luca, 11/12): se in quella notte non c'è una giornata in corso, una riga lo dice («i punti non contano e la panchina non c'è») e manca la nota sui fantapunti provvisori. Prima c'era solo «fuori giornata» nel titolo.
- **`strumenti/quote_giocatori.py`** (Fantaschedine, Luca 11/12; sola lettura): per l'over/under dei fantapunti di un giocatore confronta tre modi di fare la probabilità sulle partite vere della stagione, ognuna rifatta com'era prima: A. normale (media e deviazione di /xpartita, per k), B. le partite vere del giocatore, C. media e deviazione del giocatore con la forma comune degli errori di tutti. Brier, log loss, calibrazione, se strategie semplici battono le quote col margine, e quante volte esce l'over con la linea alla mediana. `docker compose exec -T loucabot python - [STAGIONE] [MIN_XFP] [MIN_PARTITE] < strumenti/quote_giocatori.py`

## v183 (2026-12-11, progettone v8.13.0)

- **Banco delle quote delle Fantaschedine** (`quote.py`): ogni 5 minuti, mai mentre si gioca, le quote delle partite della giornata dalla probabilità di /xpartita (5% di margine) e l'over/under dei 3 titolari migliori di ogni quintetto per la prossima notte (metodo C, linea alla mediana, metà vita 12, compagni Out; 10% di margine); si ricalcola una partita solo quando cambiano i quintetti, gli infortuni o i tabellini; esiti dei giocatori a notte congelata e delle partite alla convalida, con la versione se cambiano dopo. `/xpartita` dà anche le probabilità esatte.
- **Prove del 1° del mese** (`controlli_mensili.py`, Luca 11/12: «si testeranno da sole e manderanno i log»): sul canale log, alle 9:40, /xpartita (probabilità della vigilia contro i risultati), metodi e pesi dei giocatori (anche la prova dei pesi degli xFP), le quote vere, i rientri dagli infortuni, il banco. `verifiche_quote.py` è il codice dei due script in strumenti/.

## v184 (2026-12-11, progettone v8.13.1)

- **Fantaschedine, margine sulla vincita** (Luca, 11/12: «è normale quota 1.01 con 94%?»): il banco tiene una parte fissa della vincita netta giusta, quota = 1 + (1/p − 1) × (1 − margine), 10% sulle partite e 18% sui giocatori. Alla pari le quote restano 1,90 e 1,82; una favorita al 94% passa da 1,01 a 1,06, una sorpresa al 6% da 15,87 a 15,10: poco margine sui favoriti, di più dove il modello sbaglia più facilmente. Le quote si rifanno da sole al primo giro dopo l'aggiornamento. Stessa formula nelle prove del mese e negli script di `strumenti/`.

## v185 (2026-12-11, progettone v8.14.0)

- **Fantaschedine, tutte le notti della giornata** (Luca, 11/12: «una notte a scelta della giornata ed essere pagato a fine giornata»): le quote dei giocatori per ogni notte che manca (i 3 titolari migliori di ogni quintetto che giocano quella notte), chiuse appena inizia la loro partita NBA; l'esito di un giocatore è deciso alla convalida della sua partita del fanta (e con la notte congelata), prima resta provvisorio.

## v186 (2026-12-11, progettone v8.15.0)

- **Fantaschedine, linee sempre a ,5** (Luca, 11/12): il ,5 più vicino alla mediana (28,0 diventa 28,5); prima anche le linee intere, che davano più rimborsi. Le quote si rifanno da sole al giro dopo.

## v187 (2026-12-12, progettone v8.21.0)

- **Fantaschedine, niente live** (Luca, 12/12): le quote si fanno solo sulla giornata non ancora iniziata, fino alla sua prima palla a due (in `lega_quote_stato` anche «chiude»); dopo restano ferme fino alla convalida, quando si passa alla giornata dopo. Niente più ricalcoli tra una notte e l'altra.

## v188 (2026-12-14, progettone v8.25.0)

- **Media solo per chi non è Out** (Luca, 14/12: «indisponibili» nel regolamento vuol dire Out): a media o con la partita rinviata prende 0 solo chi è Out o Suspension in tutti i giorni della giornata (`calcolo.fuori`), anche quando lo decide un admin con `/set_valid_status`; Day-To-Day, Questionable e Doubtful prendono la media. La FADD resta con qualunque stato diverso da Probable (`calcolo.indisponibile`).
- **Proposta agli admin, «📈 Out a media»** (`risultati.fuori_a_media`): titolari, panchinari e chi è uscito con la FADD a 0 perché Out in una squadra a media o rinviata, con lo stato e il posto; non più doppi nei «Titolari a 0 senza FADD».

## v189 (2026-12-15, progettone v8.29.0)

- **Rete verso Telegram** (`shared/rete_telegram.py`, Luca 15/12): il bot usa `rete_telegram.costruttore`, che riprova da solo fino a 3 volte gli errori di connessione (`httpx.ConnectError`, la richiesta non è mai partita: niente doppioni) e allarga i tempi (connessione 10 s, lettura e scrittura 20, foto 60). Timeout di lettura ed errori dopo l'invio non si riprovano, perché il messaggio potrebbe essere già arrivato.

## v190 (2026-12-15, progettone v8.30.0)

- **`/giocatori`, le ultime N partite** (Luca, 15/12: «media ultime x dove decido x partite»): `ultime:N` mette sotto la media la media delle ultime N partite giocate (le assenze non pesano, come le ultime 5 di prima), con N al massimo le partite di chi ne ha giocate di più finora; `media_ultime:25+` filtra su quella media (chi non ne ha abbastanza: la sua media), `ordina:ultime` ordina per quella (`ordina:ultime5` vale ancora). Senza `ultime:` le ultime 5 come prima. Codice in `shared/elenco_giocatori.py`: vale anche per `/giocatori` del bot principale in privato.

## v191 (2026-12-16, progettone v8.31.0)

- **`/giocatori_build`, «🔥 Forma»** (Luca, 16/12: «e qui?»): quante partite per la media delle ultime (`ultime:N`: 5, 10, 15, 20 o con le frecce), poi, se si vuole, la media in quelle partite (`media_ultime:`); in «↕️ Ordina» «Ultime N» con l'N scelto. Anche nel bot principale e in klra (stesso codice).

## v192 (2026-12-16, progettone v8.32.0)

- **/xpartita, quando un Out salta di sicuro** (Luca, 16/12: «il report e lo status restano dal giorno prima, quindi non è che viene dato out»): lo snapshot del mattino è ancora lo stato della sera prima, ma veniva letto come il report del giorno e dava le partite di oggi per saltate. Ora si salva la data della voce di ESPN (`aggiornato`) e il rientro previsto (`rientro`): un Out salta di sicuro solo la prossima partita, e solo se ESPN l'ha aggiornato dopo l'inizio dell'ultima partita della sua squadra (è il report per quella), più le partite prima del rientro previsto; le altre con la quota di rientro (la stessa). Snapshot senza la data: come prima. Vale anche per le quote di Fantaschedine, che usano /xpartita.

## v193 (2026-12-17, progettone v8.33.0)

- **`/top_quintetto`, partite della squadra fino all'ultima rilevazione** (Luca, 17/12: «2 su 2? non ha senso rispetto agli altri»): lo scraper di Basketball-Reference salva una riga nuova solo quando cambiano partite o squadra, e le partite della squadra NBA si contavano fino alla data dell'ultima riga del giocatore. Per chi non gioca da tempo era vecchia: Kawhi Leonard, 2 partite a ottobre, risultava «2 su 2 (100%)» invece di 2 su 26 (8%, sotto la soglia). Ora si conta fino all'ultima rilevazione della stagione, uguale per tutti. Anche nel bot principale.

## v194 (2026-12-17, progettone v8.34.0)

- **Bug: `/partita SQUADRA SQUADRA` con due squadre che si affrontano più volte** (Luca, 17/12: «/partita Henry Brownie» → `NameError("name 'x' is not defined")`): i bottoni «Quale partita?» usavano una variabile sbagliata. Sistemato, con una prova; e una prova nuova (`nomi_non_definiti`) che con pyflakes cerca in tutto il codice dei bot i nomi usati senza essere definiti.

## v195 (2026-12-23, progettone v9.0.0)

- **Comandi dalla dashboard di Luca** (`shared/ponte_dashboard.py`, `shared/cattura_telegram.py`, progettone v9.0.0): all'avvio il bot scrive i suoi comandi in `dashboard_bot` e guarda ogni secondo la coda `dashboard_coda`; una richiesta della dashboard arriva agli handler come un messaggio o un bottone di Telegram, con gli stessi controlli, e le risposte per la chat di chi agisce tornano alla dashboard invece che a Telegram (i messaggi a gruppi, canali e altri utenti partono come sempre). Senza la coda il bot funziona come prima.

## v196 (2026-12-23, progettone v9.1.0)

- **Azioni della dashboard** (progettone v9.1.0, `dashboard_azioni.py`): dati per le pagine grafiche della dashboard, calcolati con le funzioni del bot; `giornata.calcolo` (notti, tabellini mancanti, congelamento, proposta e convalida) e `lega.classifica`. Non scrivono niente.

## v197 (2026-12-23, progettone v9.4.0)

- **Sul canale log quello che cambia qualcosa dalla dashboard e dalla mini app** (progettone v9.4.0, Luca 23/12): una riga con 📱 mini app o 🧭 dashboard, chi, il comando o il bottone e com'è finita, più le righe del registro; le consultazioni no (`shared/ponte_dashboard.py`, elenco in `shared/scrive_dashboard.py`).
- **Riavvii di Postgres** (progettone v9.4.0, `shared/pool_pg.py`): una connessione del pool morta (Postgres riavviato, per esempio a metà deploy) si butta invece di far fallire la query, e il rollback dopo un errore non aggiunge più «connection already closed».
- **Azione `live.giornata`** per la mini app: il live della giornata in corso coi dati dell'immagine di /live (punti, in campo, da giocare, la banda NBA), tenuto 30 secondi.

## v198 (2026-12-23, progettone v9.4.5)

- **`live.giornata` con i titolari della squadra** (per «il tuo live» della mini app): giocatore per giocatore punti, in campo / finito / da giocare / a media.

## v199 (2026-12-23, progettone v9.4.7)

- **`/status_player GIOCATORE`** (Luca 23/12): gli injury status di un giocatore NBA (tutti, anche free agent) negli ultimi 7 giorni, un rigo per ogni aggiornamento (entra nella lista, cambia stato, cambia il dettaglio o il rientro, esce), con lo stato di adesso e da quando. Codice in `shared/status_giocatore.py`, anche nel bot principale in privato e nella scheda del giocatore della mini app.
- 📣 Per i GM: `/status_player NOME` mostra la settimana di infortuni di un giocatore.

## v200 (2026-12-23, progettone v9.4.13)

- **Azione `live.partita`** per «il tuo live» della mini app (Luca 23/12: «il dettaglio nelle notti che compongono la giornata, analogo a partita»): i dati di /partita della partita di una squadra nella giornata in corso (una casella per notte, punti effettivi, panchina, note), senza i file di foto e loghi; tenuta 30 secondi per partita. In `partita.dati` ogni riga ha anche l'id del giocatore e quello ESPN, e c'è `notti_data` (per /prestazione GIOCATORE DATA).

## v201 (2026-12-24, progettone v9.4.15)

- `lega.classifica`: anche la conference di ogni squadra (config/divisions.json; vuoto se non configurate), per la scheda Conference della mini app.

## v202 (2026-12-24, progettone v9.4.17)

- `live.partita` porta le regole della partita (scarto, panchinari) e per ogni riga il punteggio di adesso (`fp`, `come`): li usa il simulatore della mini app. Gli errori lasciati andare scrivono una riga nel log (`shared/errori.py`).

## v203 (2026-12-24, progettone v9.4.18)

- Gli errori lasciati andare nei calcoli (scenari, fortuna, live, playoff…) in una riga al giorno sul canale log (09:55, solo se ce ne sono); log di Docker con un tetto (5 × 20 MB).

## v204 (2026-12-24, progettone v9.4.20)

- Funzioni più piccole, stesso risultato: `partita.dati` (134), `rendimento_team.dati`, `scenari.certezze`, `xpartita.squadra`/`applica`, `risultati.calcola`/`griglia`, `controllo_notte`, `foglio.dati_playoff`, `classifica.giocate_notte_per_notte`, `calcolo.punteggio_giocatori` e le schede in `shared/` divise in pezzi con un nome (i nomi che klra sostituisce sono rimasti). `q()` da `shared/query.py`.
- Azione della mini app `partita.ultima`: l'ultima partita calcolata della squadra, per la Home.

## v205 (2026-12-24, progettone v9.4.21)

- Azioni della mini app `home.giornate` (convalidata e prossima, con la regola di `/partita` senza argomenti) e `giornata.vista` (una giornata qualsiasi: partita, risultati o accoppiamenti); `live.partita` col numero della giornata.

## v206 (2026-12-24, progettone v9.4.22)

- Azione della mini app `lega.calendario` (tutte le giornate con risultati o accoppiamenti, in tre query); `giornata.vista` con l'elenco delle giornate e il loro stato, e per le giornate da giocare anche la partita come `/partita`.

## v207 (2026-12-25, progettone v9.4.27)

- Infortunati ESPN: il dettaglio si salva come «tipo — commento» (prima «Knee Sorber…», che sembrava il nome); `/status` e `/status_player` col tipo in grassetto e il commento tagliato a una frase o a una parola.

## v208 (2026-12-25, progettone v9.4.28)

- `/status` e `/status_player`: il commento di ESPN intero in un blocco espandibile (accorciato solo se il messaggio non starebbe in Telegram).

## v209 (2026-12-25, progettone v9.4.31)

- `/status` e `/status_player`: anche nelle voci salvate prima della v9.4.27 il tipo si separa dal commento (è quello prima del cognome).
