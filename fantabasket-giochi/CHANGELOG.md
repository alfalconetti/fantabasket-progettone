# QF Games — changelog

## v1 (2026-12-06, progettone v8.0.0)

- Primo rilascio

## v2 (2026-12-06, progettone v8.1.0)

- **1 contro 1** (Luca, 06/12), solo nel gruppo: dalla scheda del gioco «⚔️ 1 contro 1» accanto alla modalità (niente comando a parte: vale per ogni gioco). Sfida aperta, il primo GM che accetta gioca (10 minuti, poi scade; chi l'ha lanciata la può ritirare). Una card sola nel gruppo, stessi giocatori per tutti e due: 60 secondi a round col conto alla rovescia ogni 10 nella didascalia, si va avanti quando hanno risposto tutti e due (chi non risponde sbaglia), la risposta dell'altro non si vede prima. Uno solo giusto: vince lui; tutti e due sbagliati: pari. La serie conta per il record. Vinte-perse-pari in `/classifica_giochi`. Al riavvio del bot le sfide aperte si annullano.

## v3 (2026-12-06, progettone v8.1.1)

- **Telegram che frena nel gruppo** (errore RetryAfter, 06/12): nei gruppi Telegram accetta circa 20 modifiche al minuto; giocando veloce la card non si aggiornava, la risposta era già salvata e la partita restava ferma («hai già risposto»). Ora: **cooldown di 4 secondi per gruppo** (Luca, 06/12) tra un aggiornamento e l'altro della card; nella partita da solo il tocco di troppo non conta e non salva niente («⏳ riprova tra N»), nelle sfide gli aggiornamenti automatici aspettano il turno in ordine e il conto alla rovescia salta un giro se il gruppo è occupato; in privato nessun limite. Se Telegram frena lo stesso il bot avvisa, aspetta e riprova.

## v4 (2026-12-06, progettone v8.1.2)

- **Si vede chi sta giocando** (Luca, 06/12: nel gruppo le partite di più GM si confondevano): nella partita da solo la squadra in alto nella card (🎮 e il nome della squadra, accanto a serie e record) e nella didascalia sotto la foto (🎮 «Gioca» col nome della squadra e la serie; a partita finita «serie finita a N»).

## v5 (2026-12-06, progettone v8.1.3)

- **Le sfide sopravvivono a un riavvio** (Luca, 06/12; prima si annullavano): all'avvio il bot riprende ogni sfida da dove era. Il round in corso riparte col conto alla rovescia allungato del tempo in cui il bot era spento (dall'ultimo «battito», ogni 10 secondi; al massimo un round intero, almeno 10 secondi) e la card dice «▶️ Si riprende»; se avevano già risposto tutti e due il round si chiude subito; il round già chiuso passa al round dopo; la sfida da accettare tiene i minuti che le restavano. Colonna `giochi_sfide.battito`.
- **Il nome di chi gioca più grande** (Luca, 06/12): su una riga sua sopra serie e record, così un nome lungo non schiaccia il titolo.

## v6 (2026-12-06, progettone v8.2.0)

- **Nuovo gioco: 🕵️ Indovina il /player** (Luca, 06/12; mockup approvato). La scheda di /player di un giocatore di quest'anno coperta (nome e foto), gli indizi escono da soli e quelli nuovi sono bordati di verde: minuti, punti, rimbalzi, assist, il resto delle 9 categorie, stagione scorsa e carriera, fantamedia (ogni 8 secondi), ultime 5 con migliore e peggiore, età e posizioni, contratto, ultime partite, squadra NBA, squadra del fantabasket (ogni 15); poi tempo finito. Si scrive il nome in chat (basta il cognome, anche con un errore di battitura): 40, 32, 26, 21, 17, 14, 11, 8, 6, 4, 3, 2, 1 punti secondo l'indizio; 3 tentativi; «🏳️ Mi arrendo». Record (la partita migliore) e totale in `/classifica_giochi`. `/indovina`, o da `/giochi`. Nel gruppo una partita alla volta, e il bot deve vedere i messaggi (privacy disattivata o bot amministratore). Dopo un riavvio la partita riprende.

## v7 (2026-12-06, progettone v8.3.0)

- **Higher or lower storica senza la stagione in corso** (Luca, 06/12): picco, media e la top N contano solo le stagioni finite; gli anni del giocatore finiscono all'ultima stagione giocata.
- **Classifiche**: una riga vuota tra una classifica e l'altra; se il messaggio diventa troppo lungo per Telegram si divide in più messaggi, tagliato tra un gioco e l'altro.
- **Tutto configurabile, in un file solo** (Luca, 06/12: «voglio full configurabile», «Dev imposta non scrive sul JSON? Io quello intendevo»): ogni numero dei giochi (soglie, tempi, punti, tentativi, giocatori per partita, cooldown del gruppo, sfide) sta in `config/giochi/giochi.json` sul server; si cambia a mano o con `/dev_giochi_imposta`, che **scrive nel file** (tiene il resto, non sovrascrive un file rotto, il file resta del tuo utente); le chiavi che mancano hanno il valore di partenza. `/dev_giochi` mostra tutto e da dove arriva. I valori salvati col bot nelle versioni di prima passano nel file all'avvio. Esempio con tutte le chiavi: `giochi.json.esempio`. Nel compose la cartella `config/giochi` è montata in scrittura solo per questo bot (il resto di `config/` resta in sola lettura).
- **Indovina il /player a livelli** (Luca, 06/12: «è troppo difficile, vanno messe delle modalità»): **facile** (fantamedia almeno 20, circa 130 giocatori), **medio** (14+), **difficile** (10+, circa 300), **impossibile** (tutti, circa 440); sempre col 20% delle partite. Soglie nel file (`player.soglia_facile`, `_medio`, `_difficile`). Record, classifica e sfide per livello; il livello è nella card e nella didascalia. `/indovina [livello]`. Le partite di prima contano come impossibile.
- Corretto: «🏳️ Passo» o il terzo nome sbagliato proprio quando usciva un indizio non chiudevano la card (anche nella sfida); la fine di una partita da solo poteva togliere a un GM la lettura dei messaggi della sua sfida nella stessa chat. Nella sfida un indizio che usciva proprio mentre arrivava un nome sbagliato cancellava quel tentativo.
- **Indovina il /player a più giocatori** (Luca, 06/12): una partita sono 3 giocatori, ognuno una card (un messaggio) coi suoi indizi e tentativi; i punti si sommano (record = la partita migliore); una card non indovinata vale 0 e si passa alla prossima dopo qualche secondo con la soluzione; «🏳️ Passo» salta la card.
- **Indovina il /player 1 contro 1** (Luca, 06/12): nel gruppo, dalla scheda del gioco; chi la lancia sceglie al meglio di 1, 3 o 5. Stessa card per tutti e due, scrivete il nome in chat: la card la vince chi indovina per primo (3 tentativi a testa); se nessuno la indovina non conta e si gioca un giocatore in più; vince chi arriva prima a 2 card su 3 (o l'altro se uno si arrende). Vinte-perse in classifica. Riprende dopo un riavvio.

## v8 (2026-12-07, progettone v8.3.2)

- **Indovina il /player risponde a ogni tentativo** (Luca, 07/12: «altrimenti uno si perde la crocetta sopra»): al tuo messaggio «❌ Nome: no · 2 tentativi rimasti» (all'ultimo «tentativi finiti»), «↩️ Nome l'hai già provato (non conta)», «✅ Nome! +21 punti»; nella sfida «✅ Nome! La card è di …». I messaggi che non sono un giocatore restano senza risposta.

## v9 (2026-12-07, progettone v8.3.3)

- **Messaggio conclusivo** (Luca, 07/12: «il messaggio della partita resta su»): a fine partita di Indovina il /player un messaggio nuovo in fondo alla chat coi punti (somma delle card, record) e «🔁 Rigioca»; a fine sfida chi vince e il risultato (o chi si è arreso) e «⚔️ Rivincita». I bottoni passano dall'ultima card a quel messaggio. Una volta sola anche se la fine arriva da più parti insieme.

## v10 (2026-12-07, progettone v8.3.5)

- **Indovina il /player: errori di battitura anche su una parola sola** (Luca, 07/12: «va messo fuzzy»): con la prima lettera giusta, da 5 lettere basta un errore (somiglianza 0,8), da 8 lettere anche due (0,75); sotto le 5 lettere solo parole esatte. Soglie nel file (`player.fuzzy`). Prima l'errore passava solo scrivendo nome e cognome.

## v11 (2026-12-07, progettone v8.3.6)

- **Errori di battitura contati** (Luca, 07/12: «Dosomnu» e «Dosommu» non prendevano Dosunmu): invece della somiglianza di difflib, che penalizzava molto due lettere scambiate, si contano le correzioni (lettera sbagliata, mancante, in più, due vicine scambiate). Con la prima lettera giusta: da 5 a 6 lettere 1 errore, da 7 a 9 2, da 10 3; sotto le 5 solo esatte. `player.fuzzy` ora è [[da quante lettere, errori]] (un valore vecchio nel file si ignora).
- **`/guida` coi valori in vigore**: livelli, giocatori per partita, secondi, punti, tentativi, errori ammessi, «al meglio di» e i secondi del 1 contro 1 di Higher or lower vengono dalle impostazioni.

## v12 (2026-12-07, progettone v8.3.7)

- **Indovina il /player più tollerante** (Luca, 07/12: «perché non più fuzzy? deve pure capire»): un nome è riconosciuto se va bene una sola di queste regole: stesso **suono** (k/q/c, y/j/i, w/v, ph/f, z/x/s, doppie: «Yokic» = Jokic); **errori di battitura** contati anche sul suono (da 5 lettere 1, da 7 2, da 9 3; la prima lettera non è più obbligatoria); **somiglianza** di difflib almeno 0,75 da 5 lettere; **inizio della parola** da 4 lettere («Dosu» → Dosunmu). Sotto le 4 lettere solo parole esatte. Tra più giocatori i più vicini, poi quello del livello. Tutto nel file: `player.fuzzy`, `player.fuzzy_somiglianza`, `player.fuzzy_inizio`, `player.fuzzy_suono`.
- **Archivio delle mosse** (Luca, 07/12): tabella `giochi_mosse`, una riga per ogni risposta di Higher or lower (anche nelle sfide) e per ogni tentativo di Indovina il /player (il nome riconosciuto, il testo scritto, l'indizio), più l'esito di ogni card. Per le statistiche future; meno di 1 MB a stagione.

## v13 (2026-12-07, progettone v8.3.8)

- **Higher or lower: nel gruppo una partita alla volta**, da solo o sfida (Luca, 07/12: con più partite insieme ogni tocco aspettava il cooldown dell'altra). Chi prova a iniziarne un'altra se lo sente dire (in privato si gioca sempre). Una partita da solo ferma da più di 2 minuti (`hol.gruppo_inattiva`) non blocca più il gruppo e si chiude.
- Indovina il /player: l'inizio della parola vale da **5** lettere (era 4: rischioso, Luca 07/12).

## v14 (2026-12-07, progettone v8.3.9)

- **Nel gruppo una partita alla volta, di qualsiasi gioco** (Luca, 07/12: «non voglio neanche partite di giochi diversi nel gruppo»): con una partita o una sfida di Higher or lower in corso non si inizia Indovina il /player, e viceversa (`gruppo.py`). Le tue partite non ti bloccano (iniziarne una nuova, anche di un altro gioco, chiude la tua); quelle morte si sbloccano coi loro tempi (Higher or lower ferma 2 minuti, sfida non accettata 10 minuti, le altre finiscono da sole).

## v15 (2026-12-07, progettone v8.4.0)

- **Higher or lower senza «➡️ Avanti»** (Luca, 07/12): se indovini la card passa subito alla domanda dopo, con in alto la fascia verde della risposta di prima («✅ GIUSTO · chi era, quanto · più alta», o «✅ PARI») e l'avviso «✅ Giusto! Serie N». Un tocco in meno a domanda, quindi nel gruppo anche un cooldown in meno. Se sbagli non cambia niente: la card rossa con la risposta e Rigioca. I bottoni Avanti delle card vecchie dicono che la partita è già andata avanti. Il 1 contro 1 è come prima.

## v16 (2026-12-07, progettone v8.5.0)

- **Indovina il /player più corto** (Luca, 07/12: 13 indizi «troppo difficile, noioso»): **8 step**, ognuno scopre un gruppo di campi, tutti bordati di verde: minuti e punti; rimbalzi e assist; il resto delle 9 categorie; stagione scorsa, carriera e ultime 5 (media e partite); fantamedia, migliore e peggiore; età, posizioni e contratto; squadra NBA; squadra del fantabasket. Punti 30, 24, 18, 13, 9, 6, 3, 1; secondi 6, 6, 8, 12, 10, 10, 10, 10 (al massimo 72 secondi a card). Gli step si cambiano dal file (`player.sequenza`), come punti e secondi.
- **Livelli nuovi**: facile fantamedia 22+, medio 17+, difficile 12+, impossibile tutti.
- **Higher or lower: ⏸️ Pausa nel gruppo** (Luca, 07/12: «evitare che si blocchi tutto il gruppo per uno che non può temporaneamente»): i due bottoni spariscono e resta ▶️ Riprendi; in pausa la partita non blocca il gruppo e non si chiude dopo 2 minuti. Si riprende solo a gruppo libero, entro 24 ore (`hol.pausa_max`), poi si chiude. In privato non serve e non c'è.

## v17 (2026-12-07, progettone v8.5.1)

- **Fantamedia esatta** (Luca, 07/12): Higher or lower attuale, le soglie dei livelli e la card di Indovina il /player usano la fantamedia vera, non più all'ottavo: niente pari finti tra due giocatori con medie diverse.

## v18 (2026-12-07, progettone v8.6.0)

- **`/admin_partite`** (Luca, 07/12), solo admin e dev: lo storico delle partite con le mani giocate. Più partite in un PDF (gli ultimi 7 giorni, o `giorni:N`, `squadra:NOME`, `gioco:hol|indovina`, `sfide`); una partita sola, col suo ID, in un'immagine grande. Higher or lower: ogni domanda coi due giocatori e i valori, la risposta, le pause; Indovina: card per card i tentativi (scritto → riconosciuto), lo step e i punti; le sfide round per round.
- **ID delle partite**: H-12, I-5, le sfide SH-3 e SI-2, un numero per gioco (anche le partite di prima). Nella didascalia finale di Higher or lower, nel messaggio conclusivo di Indovina, nel verdetto delle sfide.
- **L'archivio delle mosse più ricco**: Higher or lower salva anche il primo giocatore e i due valori (cambiano ogni giorno) e le pause.
- **Classifica delle sfide a punti** (Luca, 07/12): 3 la vittoria, 1 il pari, 0 la sconfitta.
- **Fix** (Luca, 07/12: «Ammazzafi» preso per Maxey): gli errori di battitura ammessi si contano sulla parola più corta (di solito quella del nome), non su quella scritta: una parola lunga non arriva più con tre errori a un cognome di cinque lettere.

## v19 (2026-12-07, progettone v8.6.1)

- **`/admin_partite` anche nel gruppo della lega** (Luca, 07/12): eccezione alla regola dei comandi admin solo in privato e nel gruppo admin; risponde solo se lo scrive un admin, l'immagine o il PDF escono nel gruppo.

## v20 (2026-12-08, progettone v8.8.0)

- **`/stats_giochi [SQUADRA o GM]`** (Luca, 08/12), anche nei gruppi: le proprie statistiche o di un altro. Per modalità partite, record e medie; risposte giuste e giocatori indovinati (dall'archivio delle mosse); sfide con punti e posto in classifica; **tempo giocato**, senza le pause.
- **Ospiti** (Luca, 08/12): chi il dev aggiunge come ospite gioca come i GM, col suo nome, nella stessa classifica.
- **`/admin_partite`**: `aiuto`; la squadra si cerca come in /roster (nome, GM, alias, anche a metà; anche gli ospiti); `giocatore:NOME` per le partite in cui è uscito quel giocatore NBA; colonna **Δ** tra i due valori di Higher or lower.
- **Fix** (Luca, 08/12): l'elenco dei giocatori di Higher or lower attuale e dei livelli di Indovina si ricarica quando arrivano i tabellini nuovi. Prima si ricaricava a mezzanotte UTC (l'1 italiana): chi giocava tra l'1 e le 8:30 caricava i giocatori senza l'ultima notte, e restavano così tutto il giorno. Le storiche si caricano una volta per stagione; le schede di Indovina si aggiornano anche loro coi tabellini (prima restavano fino al riavvio).

## v21 (2026-12-08, progettone v8.8.1)

- **`/admin_partite` senza il tetto delle 300 partite** (Luca, 08/12: «MA COME TROPPE», erano 590 in una settimana): tutte nel PDF (600 partite: 4 secondi, 9 MB); oltre le 1000 più PDF di fila, «parte 1 di N». Con tante partite prima un «⏳ preparo il PDF».
- **Negazioni nei filtri di `/admin_partite`** (Luca, 08/12): un `-` (o `!`) davanti esclude: `-SQUADRA`, `-gioco:hol`, `-giocatore:NOME`, `-sfide`. L'esempio nell'aiuto prende una squadra da teams.json (nel codice niente nomi veri).
- **📋 Recap a fine partita** (Luca, 08/12): a fine Higher or lower, Indovina e sfide un bottone che manda l'immagine della partita, come `/admin_partite ID`, per rivederla subito. Solo chi ha giocato (o un admin), una volta per partita.

## v22 (2026-12-08, progettone v8.8.6)

- **Card ferma per la rete** (Luca, 08/12: «errore di rete httpx.ConnectError · bottone hol:r:584:giu», e il GM: «la partita è finita o è andata avanti?»): la risposta era salvata ma la card non si aggiornava, e i bottoni restavano quelli vecchi. Ora la modifica della card si riprova se la rete salta; se non torna, chi gioca riceve «⚠️ Problema di rete: la mossa è salvata, tocca di nuovo un bottone». Toccando un bottone della card rimasta indietro la card si rimette a posto (domanda di adesso, fine partita con Rigioca e Recap, pausa). I bottoni portano il numero della domanda: uno vecchio non risponde mai a una domanda che non si è vista.

## v23 (2026-12-08, progettone v8.8.7)

- **Fix del tempo giocato di `/stats_giochi`** (Luca, 08/12: «non è normale che finiscano quelle 10 ore»): una partita chiusa senza finire (lasciata aperta e chiusa ore dopo con una partita nuova, ferma nel gruppo, pausa scaduta) contava fino a quando si chiudeva; ora fino all'ultima mossa. E il tempo è la somma degli intervalli tra una mossa e l'altra, ognuno al massimo 2 minuti (`giochi.tempo_max_mossa` in /dev_giochi): chi resta fermo su una domanda senza mettere in pausa non accumula ore. Vale anche per le partite già giocate (il tempo si ricalcola).

## v24 (2026-12-08, progettone v8.9.0)

- **GM doppi per persona** (Luca, 08/12: «per i GM doppi contare per persona»): due GM della stessa squadra giocano ognuno per sé. Prima le classifiche di Higher or lower e Indovina avevano due righe con lo stesso nome, la classifica delle sfide e /stats_giochi sommavano i due. Ora tutto è per persona e, quando nella squadra giocano tutti e due, il nome è «Squadra (Nome)» (il nome Telegram), nelle card, nelle classifiche, nelle sfide e in /admin_partite. `/stats_giochi SQUADRA` dà i due GM uno per uno, `/stats_giochi Nome` solo lui. Due GM della stessa squadra non possono sfidarsi (prima la sfida contava come vinta e persa dalla stessa squadra).
- Il menu da admin si aggiorna una volta al giorno (chi diventa o non è più admin, dal bot principale).

## v25 (2026-12-09, progettone v8.10.0)

- **Higher or lower: due modalità nuove** (Luca, 09/12). **Storica · prime**: la media migliore su 6 stagioni consecutive, pesata sulle partite, tra chi ha almeno 10 stagioni in carriera. **Storica · media di un anno**: si sceglie la stagione coi bottoni (decennio, poi anno, o 🎲 a caso) e si gioca sulla fantamedia di quell'anno; il record è per stagione, la classifica una sola col migliore di ognuno e la sua stagione accanto; `/classifica_hol_anno [2015-16]` la classifica di una stagione. Anche nel 1 contro 1 (la stagione la sceglie chi sfida). Impostazioni `hol.prime.stagioni`, `hol.prime.min_carriera`, `hol.anno.top`, `hol.anno.min_giocatori`.
- **/admin_partite**: la durata di ogni partita in alto a destra (il tempo effettivo, come /stats_giochi).

## v26 (2026-12-10, progettone v8.11.0)

- **Utente PostgreSQL suo** (Luca, 10/12): il bot dei giochi si collega come `giochi`, che scrive solo le tabelle `giochi_*` (ne è il proprietario) e del resto della lega legge e basta (`setup_db.sql`, come klra). La password la crea il deploy se manca, lo script lo esegue il deploy prima di avviare il bot.

## v27 (2026-12-11, progettone v8.13.0)

- **🎟 Fantaschedine** (Luca, 11/12; mockup approvato): scommesse coi fantasoldi sulle partite del fanta (1/2) e sull'over/under dei fantapunti dei giocatori nella notte (i 3 titolari migliori di ogni quintetto), da `/fantaschedine` o dal menu. 100 fantasoldi a inizio regular season e ogni mese; schedine fino a 8 eventi, puntata da 1 a 50; niente sulla propria partita (sì sui giocatori dell'avversario), mai una partita coi suoi giocatori, al massimo 2 giocatori della stessa partita del fanta e 1 della stessa partita NBA; chiuso mentre si gioca; annullo entro 5 minuti; quote cambiate da confermare. Pagamenti automatici (giocatori a notte congelata, partite alla convalida, rimborsi, correzioni se un risultato cambia dopo), quote nel gruppo ogni mattina (messaggio aggiornato e .md dei giocatori), schedine vincenti annunciate, `/classifica_schedine` (stagione e di sempre), `/banco_schedine`, `/guida_schedine`, `/puntata`. Le quote le fa loucabot. Numeri in giochi.json (`schedine.*`), quote e affidabilità in docs/fantaschedine.md.

## v28 (2026-12-11, progettone v8.13.1)

- **Fantaschedine, bottoni più chiari** (Luca, 11/12: «questa GUI non è chiara»; mockup approvato): toccando una quota il messaggio si ridisegna (prima solo un avviso); la scelta in schedina diventa ✅ con la lettera dell'evento (A, B, C…), ritoccata esce, l'altra quota cambia scelta; 🔒 su quello che le regole bloccano (la tua squadra, partita e giocatori insieme, troppi della stessa partita, 8 eventi), con il motivo solo nell'avviso al tocco. In fondo «🎟 Schedina · N eventi · quota». La schedina usa le lettere, una riga per l'evento e una per la scelta, «🗑 Togli A», puntata 💰 con ✅ su quella scelta, «✅ Gioca N → vincita». Le partite si descrivono senza ripetere la squadra («vince X (in casa con Y)»).
- **Nel gruppo**: il bottone 🎟 Fantaschedine del menu non trasforma più il messaggio del gruppo nel menu personale di chi tocca (col suo saldo davanti a tutti): apre la chat privata col bot, già sulle Fantaschedine.
- Testi del banco e di /guida_schedine col margine nuovo (loucabot v184).

## v29 (2026-12-11, progettone v8.14.0)

- **Fantaschedine, una notte a scelta** (Luca, 11/12): i giocatori di tutte le notti della giornata che mancano, una pagina per notte e partita del fanta con i bottoni delle notti in cima; tra una notte e l'altra si gioca chi non ha ancora giocato. Il .md nel gruppo ha una sezione per notte.
- **Si paga a fine giornata**: anche i giocatori alla convalida, come le partite; finita la sua notte l'evento è già «vinto/perso, provvisorio».
- **Puntata massima dinamica** (Luca, 11/12): il più alto tra 50 e il 25% del proprio saldo (`schedine.max_puntata_saldo`), con un bottone per il massimo quando supera 50.

## v30 (2026-12-11, progettone v8.15.0)

- **Il biglietto della schedina** (Luca, 11/12: «delle grafiche per le schedine», in Typst; mockup approvato): appena giocata il bot manda l'immagine (lettere, eventi, quote, quota totale, puntata, vincita possibile, timbro «aperta»); da 🧾 Le mie il bottone 🖼 la rimanda aggiornata, con ✓/✗ per evento e «prov.» prima della convalida; nel gruppo le vincenti escono come biglietto «vinta» con i fantapunti fatti e i punteggi.
- **Pagina dei giocatori**: i bottoni delle notti sempre in cima e più visibili (📍 quella che stai guardando, 📅 le altre); i nomi nel testo, numerati con la linea, e sui bottoni solo «1 Over 1,83» / «1 Under 1,81» (prima il nome lungo tagliava la quota).
- `/puntata` senza numero mostra la schedina con la puntata di adesso.

## v31 (2026-12-11, progettone v8.16.0)

- **🎰 Totofantabasket** (Luca, 11/12; mockup approvato): il Totocalcio delle 12 partite della giornata, da `/totofantabasket` (o `/toto`) o dal menu. Colonna secca 1/2 anche sulla propria partita, fino a 10 colonne da 5 fantasoldi (saldo delle Fantaschedine), fino alla prima palla a due; montepremi comune 50/30/20 a chi fa 12/11/10, le fasce senza vincitori passano alla giornata dopo (jackpot); pagamento alla convalida, correzioni se la giornata cambia. Nel gruppo montepremi e jackpot la mattina del primo giorno e l'esito alla convalida; classifica della stagione; `/guida_toto`.
- **`/promemoria`**: i promemoria in privato, per ora quello del Totofantabasket (la mattina del primo giorno di giornata, a chi non ha ancora giocato); `/promemoria totofantabasket no` lo spegne. Varrà anche per il gioco giornaliero.

## v32 (2026-12-11, progettone v8.17.0)

- **Grafiche in Typst** (Luca, 11/12: «un po' di grafica in generale»; prototipi approvati): Totofantabasket con la colonna appena giocata e decisa (🖼 da Le mie colonne), l'apertura col jackpot e l'esito nel gruppo, la classifica col podio; Fantaschedine con la classifica col podio (`/classifica_schedine` e 🖼), il banco con le barre (`/banco_schedine` e 🖼) e le quote delle partite nel gruppo come immagine, sostituita nello stesso messaggio ogni ora se le quote cambiano. Se una grafica non viene, il bot manda il testo di prima.

## v33 (2026-12-11, progettone v8.18.0)

- **Riepilogo della giornata nel gruppo** (Luca, 11/12): alla convalida, invece di un'immagine per ogni schedina vincente, una sola con tutte le vincenti da almeno 2 eventi (dalla vincita più alta), la vincita più grossa, la quota più alta presa, quante schedine, quante vinte e quanto ha fatto il banco nella giornata. Chi vince riceve in privato il biglietto «vinta».

## v34 (2026-12-11, progettone v8.19.0)

- **Totofantabasket, 50 fissi al 12** (Luca, 11/12: «altrimenti se giocano pochi diventa triste»): ogni giornata con almeno una colonna il bot aggiunge 50 fantasoldi al premio del 12 (`toto.jackpot_fisso`); se nessuno fa 12 passano avanti col resto, quindi il jackpot cresce di almeno 50 a giornata. Nelle schermate, nelle grafiche e nel promemoria si vede il «premio del 12».
- Guide delle Fantaschedine: il margine detto come quanto perde in media chi gioca (5% sulle partite alla pari, 9% sui giocatori), non come parte della vincita.

## v35 (2026-12-11, progettone v8.19.1)

- **Totofantabasket, i 50 fissi nel montepremi** (Luca, 11/12: «intendevo nel montepremi totale, altrimenti si rischia di dividersi 20 crediti»): i 50 fantasoldi del bot vanno nel montepremi della giornata e si dividono come il resto (25 al 12, 15 all'11, 10 al 10), non più tutti al 12.

## v36 (2026-12-11, progettone v8.20.0)

- **Report della salute dei giochi** (Luca, 11/12; mockup approvato): ogni sera alle 19:30 sul canale log dei giochi le ultime 24 ore, coi nomi: partite per gioco e modalità (finite e lasciate a metà), sfide, persone e chi gioca per la prima volta, tempo giocato e per persona, record, Fantaschedine (schedine, puntato, banco, ricariche, saldi sotto zero), Totofantabasket (colonne, montepremi), salute tecnica; accanto ai numeri la media dei 7 giorni prima (↑ ↓) e ⚠️ in cima se ci sono errori, grafiche non venute o nessuna partita da 3 giorni. La domenica anche l'immagine della settimana.
- **Contatori dei problemi**: ogni avviso o errore del bot si conta da solo (`giochi_salute_eventi`, 60 giorni), più i tocchi rifiutati per il limite dei secondi nel gruppo, le attese di Telegram, le card non aggiornate per la rete e i promemoria non consegnati.

## v37 (2026-12-12, progettone v8.21.0)

- **Fantaschedine, niente live** (Luca, 12/12: «limitare le scommesse al giorno di apertura della giornata e semplificare»): si gioca dalla convalida della giornata prima fino alla prima palla a due della giornata, poi tutto chiuso (aggiunte, schedine e annulli) fino alla giornata dopo. I giocatori di tutte le notti si scelgono prima. Ovunque «⏳ Si gioca fino a …».
- **Meno messaggi nel gruppo**: le quote una volta a giornata (alle 10:20, o appena la giornata si apre tra le 9 e le 23), aggiornate nello stesso messaggio fino alla chiusura; il file dei giocatori uno per giornata, con tutte le notti; poi solo il riepilogo alla convalida. Il promemoria del Totofantabasket ricorda che alla stessa ora chiudono anche le Fantaschedine.

## v38 (2026-12-12, progettone v8.22.0)

- **Comandi admin di Fantaschedine e Totofantabasket** (Luca, 12/12), solo admin e dev in privato: `/admin_giocate [SQUADRA] [giornata:N]` (chi ha giocato cosa: riassunto e file con ogni schedina e colonna, o il dettaglio di una squadra), `/admin_gioca_per SQUADRA [NOME]` (per 30 minuti si gioca per quella persona, col suo saldo; banner in cima, ogni giocata sul canale log e alla persona; `stop` per smettere), `/admin_annulla schedina ID | colonna ID` (annulla e rimborsa anche dopo i 5 minuti, mai a giornata iniziata).

## v39 (2026-12-12, progettone v8.22.1)

- **Nel gruppo mai un messaggio di quote ripetuto** (Luca, 12/12): se l'immagine delle quote della giornata c'è già e non si riesce a modificarla, il bot non ne manda una nuova (riprova al giro dopo e lo scrive nel log); il file dei giocatori si «prenota» prima di mandarlo, così esce una volta sola a giornata anche se qualcosa va storto dopo.

## v40 (2026-12-14, progettone v8.26.0)

- **Le giocate per gli admin in immagini** (Luca, 14/12: «le vorrei vedere anche come immagini, migliora la UI»; mockup approvato): `/admin_giocate` manda un'immagine (`admin.typ`) con schedine, puntato, vincita massima (o pagato a giornata decisa), colonne e montepremi del toto, una riga per persona e gli eventi più giocati; sotto, un bottone per persona e ◀ ▶ 📄. Il bottone apre nello stesso messaggio l'immagine della persona: schedine come biglietti (esiti e vincite quando decise) e colonne affiancate sui 12 incroci (giuste in verde, sbagliate in rosso, con la colonna giusta). Da lì ❌ annulla una schedina o una colonna con conferma (rimborso, canale log e persona avvisati come `/admin_annulla`, solo prima della prima palla a due) e 🛂 gioca per lui. `/admin_giocate SQUADRA` va dritto alla persona. Se la grafica non viene, il testo e il file di prima.
- **Giocate fatte da un admin segnate** (`da_admin` su schedine e colonne): 🛂 accanto nelle immagini.
- Prove: la finestra 9–23 del job delle quote nel gruppo letta da `_ora_roma`, così la prova non fallisce più se gira dopo le 23 (e controlla che dopo le 23 il job non tocchi il gruppo).

## v41 (2026-12-15, progettone v8.27.0)

- **Ricarica a metà mese, da 200** (Luca, 15/12: «metti ricarica anche a metà mese, il 15 alle 10:20, con 200 e 200; la ricarica a ogni GM»): 200 fantasoldi a ogni GM e ospite il 1° e il 15 del mese alle 10:20 (`job_ricarica`/`ricarica_tutti`), anche a chi non apre i giochi; prima 100 al mese, al primo uso. Una sola per mezzo mese (`periodo_ricarica`); la chiave del 1° è quella di prima, quindi chi ha già avuto quella di dicembre non la riprende. Il job gira anche all'avvio e recupera chi non l'ha avuta. `schedine.ricarica` (default) = 200.

## v42 (2026-12-15, progettone v8.28.0)

- **`/dev_fantasoldi`** (Luca, 15/12: «il Dev può anche aggiungere soldi», anche a tutti): `/dev_fantasoldi SQUADRA [NOME] IMPORTO [motivo]` o `/dev_fantasoldi tutti IMPORTO [motivo]`, solo il Dev, in privato; negativo per togliere. Conta come una ricarica: nel saldo, non nel guadagno delle classifiche. Conferma col saldo nuovo, canale log, messaggio in privato alla persona (o a tutti).

## v43 (2026-12-15, progettone v8.29.0)

- **Rete verso Telegram** (`shared/rete_telegram.py`, Luca 15/12): il bot usa `rete_telegram.costruttore`, che riprova da solo fino a 3 volte gli errori di connessione (`httpx.ConnectError`, la richiesta non è mai partita: niente doppioni) e allarga i tempi (connessione 10 s, lettura e scrittura 20, foto 60). Timeout di lettura ed errori dopo l'invio non si riprovano, perché il messaggio potrebbe essere già arrivato.
- **Immagini che non si perdono** (dopo un `httpx.ConnectError` che ha fatto arrivare `/admin_giocate` come testo, 15/12): `grafiche.foto` e `grafiche.modifica` passano per `rete_telegram.con_riprova`: dopo un errore di connessione rimasto anche dopo i tentativi del trasporto riprovano (2 e 4 secondi), dopo un RetryAfter di Telegram aspettano quanto dice lui (fino a 60 secondi); solo se non va il testo di prima.

## v44 (2026-12-23, progettone v9.0.0)

- **Comandi dalla dashboard di Luca** (`shared/ponte_dashboard.py`, `shared/cattura_telegram.py`, progettone v9.0.0): all'avvio il bot scrive i suoi comandi in `dashboard_bot` e guarda ogni secondo la coda `dashboard_coda`; una richiesta della dashboard arriva agli handler come un messaggio o un bottone di Telegram, con gli stessi controlli, e le risposte per la chat di chi agisce tornano alla dashboard invece che a Telegram (i messaggi a gruppi, canali e altri utenti partono come sempre). Senza la coda il bot funziona come prima.

## v45 (2026-12-23, progettone v9.4.0)

- **Sul canale log quello che cambia qualcosa dalla dashboard e dalla mini app** (progettone v9.4.0, Luca 23/12): una riga con 📱 mini app o 🧭 dashboard, chi, il comando o il bottone e com'è finita, più le righe del registro; le consultazioni no (`shared/ponte_dashboard.py`, elenco in `shared/scrive_dashboard.py`).
- **Riavvii di Postgres** (progettone v9.4.0, `shared/pool_pg.py`): una connessione del pool morta (Postgres riavviato, per esempio a metà deploy) si butta invece di far fallire la query, e il rollback dopo un errore non aggiunge più «connection already closed».

## v46 (2026-12-23, progettone v9.4.5)

- **Azioni per la mini app** (`dashboard_azioni.py`, Luca 23/12: «giochi deve essere proprio una cosa a parte»): `giochi.riassunto` (saldo, schedine e toto), `toto.stato` (partite, bozza, colonne, costo, montepremi), `schedine.mercati` (quote di partite e giocatori, bozza, puntata massima), `schedine.controlla` (le regole della schedina, senza salvarla). Le giocate passano sempre dai bottoni (tt:…, fs:…).

## v47 (2026-12-24, progettone v9.4.17)

- Gli errori lasciati andare scrivono una riga nel log (`shared/errori.py`). Nella mini app `/stats_giochi` chiede di chi.

## v48 (2026-12-24, progettone v9.4.18)

- Gli errori lasciati andare in una riga al giorno sul canale log dei giochi (09:55, solo se ce ne sono; restano contati anche nel report della salute delle 19:30); log di Docker con un tetto (5 × 20 MB).

## v49 (2026-12-24, progettone v9.4.20)

- Funzioni più piccole, stesso risultato: `impostazioni._valida` (provato con 153.000 impostazioni a caso, uguali) e `salute.numeri`; `q()` da `shared/query.py`.
