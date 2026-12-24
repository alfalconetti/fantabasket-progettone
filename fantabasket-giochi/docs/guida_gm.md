# QF Games — guida per i GM

Il bot dei giochi della lega. Ci giocano solo i 24 GM, in privato col bot e anche nel gruppo.

## Comandi

| Comando | Cosa fa |
|---|---|
| `/giochi` | il menu: scegli il gioco, poi la modalità |
| `/hol [modalità]` | Higher or lower subito (`attuale`, `picco`, `media`, `prime`, `anno 2015-16`; senza, la scheda) |
| `/classifica_hol_anno [stagione]` | Higher or lower, media di un anno: la classifica di una stagione (senza, la scegli coi bottoni) |
| `/indovina [livello]` | Indovina il /player (`facile`, `medio`, `difficile`, `impossibile`; senza, la scheda coi livelli) |
| `/classifica_giochi` | i record di tutti, per gioco e modalità, e le sfide 1 contro 1 |
| 📋 Recap (a fine partita) | l'immagine della partita mano per mano, per rivederla subito: la chiede chi ha giocato, una volta |
| `/stats_giochi [SQUADRA o GM]` | le tue statistiche (o di un altro): partite, record, medie, risposte giuste, giocatori indovinati, sfide e **tempo giocato** (senza le pause e senza i momenti in cui la partita resta ferma). Anche nel gruppo |
| `/guida` | questa guida in breve |
| `/fantaschedine` | 🎟 le Fantaschedine: partite, giocatori, la tua schedina, le tue giocate, classifica e banco (in privato) |
| `/puntata N` | la puntata della schedina (da 1 a 50, o fino al 25% del tuo saldo se è di più); `/puntata` da solo mostra la schedina |
| `/classifica_schedine [storica]` | la classifica delle Fantaschedine, della stagione o di sempre (immagine col podio) |
| `/banco_schedine` | quanto hanno puntato tutti e quanto ha pagato il banco (immagine con le barre) |
| `/guida_schedine` | le regole delle Fantaschedine |
| `/totofantabasket` (o `/toto`) | 🎰 il Totofantabasket: la colonna della giornata, le tue colonne, la classifica (in privato) |
| `/guida_toto` | le regole del Totofantabasket |
| `/promemoria [totofantabasket sì\|no]` | i tuoi promemoria in privato: senza niente li vedi, con sì o no li accendi o spegni |

## ↕️ Higher or lower

Due giocatori: il primo col suo valore, il secondo coperto. Il valore del secondo è **più alto o più basso**?
- Se indovini, il secondo diventa il primo, ne arriva uno nuovo coperto e la **serie** va avanti: la card passa subito alla domanda dopo, con in alto la fascia verde della risposta di prima (✅ GIUSTO · chi era, quanto e se più alto o più basso) e l'avviso «✅ Giusto! Serie N».
- Al primo errore la partita finisce. Il **record** è la serie più lunga, uno per modalità.
- A **pari valore** vanno bene tutte e due le risposte.
- Un giocatore non torna finché non ne sono passati una quarantina.

### Modalità

- **Attuale**: la fantamedia di questa stagione, tra chi ha giocato almeno il 20% delle partite della sua squadra NBA.
- **Storica · picco**: la stagione migliore in carriera (fantamedia di quella stagione, con almeno il 20% delle partite).
- **Storica · media**: la fantamedia di tutta la carriera, pesata sulle partite.
- **Storica · prime**: la media migliore su 6 stagioni di fila, pesata sulle partite, tra chi ha almeno 10 stagioni in carriera. Sulla card gli anni del prime.
- **Storica · media di un anno**: scegli una stagione (prima il decennio, poi l'anno, o 🎲 a caso) e si gioca sulla fantamedia di quella stagione, tra i migliori di quell'anno. Il record è per stagione: in classifica c'è il tuo migliore con la sua stagione accanto; la classifica di una stagione con `/classifica_hol_anno 2015-16`. Nel 1 contro 1 la stagione la sceglie chi lancia la sfida.

Nella storica ci sono i giocatori di ieri e di oggi (dati Basketball-Reference dal 1979-80 all'ultima stagione finita: **la stagione in corso non conta**) che sono stati
**almeno 2 volte tra i migliori della loro stagione** per fantamedia: top 30 fino al 2004-05, top 50 fino al
2014-15, top 100 fino al 2019-20, top 150 dal 2020-21. Le soglie le può cambiare il dev.

### Regole

- Una partita aperta per GM: se ne inizi un'altra, quella di prima si chiude (il record resta).
- **Nel gruppo una partita alla volta per tutti, di qualsiasi gioco**, da solo o sfida: se c'è già quella di un altro, aspetta o gioca in privato. Una partita ferma da 2 minuti non blocca più; una sfida che nessuno accetta scade dopo 10 minuti.
- **⏸️ Pausa** (Higher or lower nel gruppo): se devi staccare, metti in pausa. I bottoni spariscono e resta ▶️ Riprendi; la partita non blocca il gruppo e la serie resta. Riprendi solo quando nel gruppo non gioca nessuno, entro 24 ore (poi la partita si chiude). Iniziare un'altra partita chiude quella in pausa.
- Nel gruppo i bottoni li può toccare solo chi ha iniziato la partita: la sua squadra è in alto nella card e sotto la foto («🎮 Gioca» e il nome della squadra). Nel gruppo si può toccare un bottone ogni **4 secondi** (per tutto il gruppo, è un limite di Telegram): se tocchi prima il bot te lo dice e il tocco non conta, riprova subito dopo. In privato col bot niente attese.

## ⚔️ 1 contro 1

Solo nel gruppo della lega. Da `/giochi` → il gioco → **⚔️ 1 contro 1** accanto alla modalità.
- È una **sfida aperta**: il primo GM che tocca **Accetto** gioca contro di te. Se nessuno accetta in 10 minuti scade; puoi ritirarla prima.
- Una card sola nel gruppo, gli stessi giocatori per tutti e due. Ogni round ha **60 secondi** (il tempo che resta è sotto la card).
- Si va avanti solo quando avete risposto **tutti e due**. Quello che ha scelto l'altro non si vede finché il round non è chiuso; chi non risponde in tempo sbaglia.
- Tutti e due giusti: round dopo. Uno solo giusto: **vince lui**. Tutti e due sbagliati: ci si ferma, **pari**.
- Le risposte giuste sono la tua serie: contano anche per il tuo record della modalità.
- In `/classifica_giochi` le sfide di ogni GM **a punti**: 3 la vittoria, 1 il pari, 0 la sconfitta (con vinte, perse e pari).
- Ogni partita e ogni sfida ha un **ID**, scritto a fine partita: H-12 (Higher or lower), I-5 (Indovina il /player), SH-3 e SI-2 le sfide. Se c'è da controllare una partita, gli admin la ritrovano con quello.
- Nel gruppo la card si aggiorna al massimo ogni 4 secondi: le risposte contano sempre, al massimo la card arriva un attimo dopo.
- Una sfida alla volta. Se il bot si riavvia la sfida non si perde: riprende da dove era, e il round in corso ti ridà il tempo che mancava.

## 🕵️ Indovina il /player

Si sceglie il **livello**, cioè fra quali giocatori di quest'anno si pesca (sempre chi ha giocato almeno il 20% delle partite):

| Livello | Fantamedia |
|---|---|
| 🟢 Facile | almeno 22 |
| 🟡 Medio | almeno 17 |
| 🟠 Difficile | almeno 12 |
| 🔴 Impossibile | tutti |

Ogni livello ha i suoi record, la sua classifica e le sue sfide. Una partita sono **3 giocatori**, uno dopo l'altro, ognuno con la sua card: la scheda di `/player` di un giocatore di
quest'anno, coperta (nome e foto nascosti, gli altri campi col lucchetto). Gli indizi escono **da soli**, uno alla
volta a gruppi (8 step), e quelli appena usciti sono **bordati di verde**. I punti dei 3 giocatori **si sommano**.

| # | Indizi | Esce dopo | Punti |
|---|---|---|---|
| 1 | Minuti e punti | subito | 30 |
| 2 | Rimbalzi e assist | 6 s | 24 |
| 3 | Stl, blk, to, 3pm, FG%, FT% | 6 s | 18 |
| 4 | Stagione scorsa e carriera, ultime 5 (media e partite) | 8 s | 13 |
| 5 | Fantamedia, migliore e peggiore | 12 s | 9 |
| 6 | Età, posizioni e contratto | 10 s | 6 |
| 7 | Squadra NBA | 10 s | 3 |
| 8 | Squadra del fantabasket | 10 s | 1 |
| — | Tempo finito | 10 s | 0 |

- **Scrivi il nome in chat**, non serve rispondere alla card: basta il cognome (o nome e cognome). Il bot è tollerante: vanno bene gli errori di battitura (da 5 lettere uno, da 7 due, da 9 tre), il suono (Yokic = Jokic) e l'inizio del nome da 5 lettere (Dosun = Dosunmu). I messaggi che non sono un giocatore non contano; se il nome è di più giocatori il bot te lo dice e il tentativo non conta.
- A fine partita (e a fine sfida) il bot scrive un messaggio in fondo alla chat col risultato e il bottone per rigiocare.
- A ogni nome che scrivi il bot ti risponde: ❌ no (con i tentativi che restano), ↩️ già provato (non conta), ✅ giusto coi punti.
- **3 tentativi** per giocatore: al terzo nome sbagliato quel giocatore vale 0. Con 🏳️ **Passo** lo salti (0 punti).
- Per ogni giocatore prendi i punti dell'indizio su cui indovini; dopo qualche secondo con la soluzione arriva la card
  del giocatore dopo. **Record** = la tua partita migliore (la somma); in classifica anche il **totale** di tutte.
- Nel gruppo **una partita alla volta** (gli altri possono scrivere, conta solo chi gioca). In privato quando vuoi.

### ⚔️ Indovina il /player, 1 contro 1

Nel gruppo, dalla scheda del gioco: «⚔️ 1 contro 1» accanto al livello. Chi la lancia sceglie **al meglio di 1, 3 o 5**; il primo GM che
accetta gioca. Stessa card per tutti e due: scrivete il nome in chat, **la card la vince chi lo indovina per primo**
(3 tentativi a testa). Se nessuno la indovina (tentativi o tempo finiti) non conta e si gioca un giocatore in più.
Vince chi arriva prima a 2 card su 3 (o 1 su 1, 3 su 5); 🏳️ chi si arrende perde. Sfide vinte e perse in classifica.

I numeri di questi giochi (tempi, punti, tentativi, giocatori per partita) li può cambiare l'admin del bot.

## 🎟 Fantaschedine

Scommesse coi **fantasoldi** sulle partite del fanta e sui fantapunti dei giocatori. Niente soldi veri, niente premi: si gioca per la classifica.

- **Fantasoldi**: 200 a inizio regular season e 200 il 1° e il 15 di ogni mese alle 10:20, a tutti i GM e gli ospiti, anche a chi non gioca. A fine stagione si riparte da zero.
- **Partite**: 1 (vince la squadra di casa) o 2 (vince quella in trasferta). Le quote vengono dalla probabilità di `/xpartita`; alla pari 1,90 (chi gioca perde in media il 5%), una favorita al 94% 1,06.
- **Giocatori**: over/under dei fantapunti in **una notte a scelta della giornata**: per ogni notte della giornata, i 3 titolari migliori di ogni quintetto che giocano quella notte (fino a 72 a notte); le scegli tutte prima che inizi la giornata; alla pari 1,82: chi gioca perde in media il 9%, un po' di più che sulle partite perché sui giocatori il modello è meno sicuro. Se il giocatore non entra in campo, la partita NBA è rinviata o fa esattamente la linea: rimborso.
- **Schedina**: fino a 8 eventi, puntata da 1 a 50 (con un saldo più alto fino al 25% del saldo: con 400, fino a 100); le quote si moltiplicano (2 eventi a 1,82 = 3,31). In una schedina mai una partita insieme ai suoi giocatori, al massimo 2 giocatori della stessa partita del fanta e 1 della stessa partita NBA.
- **Giocatori, la schermata**: in cima i bottoni delle notti (📍 quella che stai guardando, 📅 le altre); nel testo i giocatori numerati con la linea, sui bottoni numero, Over/Under e quota.
- **La grafica** (v8.15.0): quando giochi una schedina il bot ti manda anche il biglietto (immagine), con le lettere, le quote e la vincita possibile; da 🧾 Le mie il bottone 🖼 la rimanda aggiornata (✓/✗ per evento, «prov.» se la notte è finita ma la giornata non è convalidata). Nel gruppo le schedine vincenti escono come biglietto «vinta».
- **Come si gioca**: `/fantaschedine` in privato col bot (dal menu del gruppo, 🎟 Fantaschedine ti apre la chat privata) → 📋 Partite o 🏀 Giocatori, tocca una quota. Va in schedina e il bottone diventa ✅ con la lettera dell'evento (A, B, C…, le stesse della schedina); ritoccala per toglierla, tocca l'altra quota per cambiare scelta. 🔒 = le regole non la fanno entrare (la tua squadra, partita e giocatori insieme, troppi della stessa partita, già 8 eventi): toccandola il bot ti dice perché. In fondo il bottone 🎟 Schedina ti dice quanti eventi hai e la quota totale; nella schedina scegli la puntata (💰) e ✅ Gioca.
- **La tua squadra**: sulla tua partita non si scommette e nemmeno sui tuoi giocatori; sui giocatori dell'avversario sì.
- **Quando si gioca** (v8.21.0): dalla convalida della giornata prima fino alla **prima palla a due** della giornata; poi tutto chiuso fino alla giornata dopo, niente scommesse a giornata in corso. Il bot scrive ovunque fino a quando si gioca («⏳ Si gioca fino a sab 12/12 alle 01:00»). Fino ad allora le quote cambiano quando cambia un infortunio e quando un GM cambia il quintetto: tieni quella del momento in cui giochi (se nel frattempo è cambiata, il bot te la mostra e confermi). Puoi giocare più schedine sulla stessa giornata. Una schedina appena giocata si annulla entro 5 minuti, ma non dopo la chiusura.
- **Pagamenti**: tutto alla **convalida della giornata**, giocatori e partite; finita la notte di un giocatore vedi già vinto o perso, provvisorio. La schedina si paga quando sono decisi tutti gli eventi (un rimborso vale 1); è persa appena un evento è perso. Se un risultato cambia dopo (tabellino corretto, giornata ricalcolata), il saldo si corregge e il bot ti scrive.
- **Nel gruppo**: **una volta a giornata**, quando si apre (la mattina alle 10:20, o appena dopo la convalida, tra le 9 e le 23), le quote delle partite come **immagine**, che fino alla chiusura si aggiorna da sola nello stesso messaggio, e un file con l'over/under dei giocatori di tutte le notti; alla convalida **un riepilogo della giornata** (v8.18.0): le schedine vincenti da almeno 2 eventi, la vincita più grossa, la quota più alta presa e quanto ha fatto il banco. Chi vince lo sa in privato, col biglietto «vinta».
- **Classifica**: sul guadagno (vinto meno puntato; le ricariche non contano), della stagione e di sempre. `/banco_schedine` dice quanto guadagna il banco: in media il margine, cioè chi gioca a caso perde circa il 5% sulle partite alla pari (meno sulle favorite, di più sulle sorprese) e il 9% sui giocatori, di più nelle schedine lunghe. Numeri e quanto si vince o si perde: [fantaschedine.md](fantaschedine.md).

## 🎰 Totofantabasket

Il Totocalcio delle 12 partite di una giornata del fanta, coi fantasoldi delle Fantaschedine.

- **La colonna**: per ogni partita **1** (vince la squadra di casa) o **2** (vince quella in trasferta), anche per la tua. Tocca 1 o 2 (✅), ritocca per togliere; quando sono tutte e 12, 🎰 Gioca la colonna. Niente probabilità e niente scorciatoie: la colonna la fai tu.
- **Quante**: fino a **10 colonne** a giornata, **5 fantasoldi** l'una. Si gioca fino alla **prima palla a due** della giornata; dopo si passa alla giornata dopo.
- **Premi**: tutto quello che si gioca va ai vincitori, niente banco: **50% a chi fa 12, 30% a chi fa 11, 20% a chi fa 10**, diviso tra le colonne della fascia. In più ogni giornata il bot aggiunge **50 fantasoldi al montepremi** (v8.19.1), divisi come il resto (25 al 12, 15 all'11, 10 al 10), così i premi ci sono anche se giocano in pochi. Se nessuno prende una fascia, passa alla stessa fascia della giornata dopo: il **jackpot** del 12 cresce finché qualcuno lo prende.
- **Quando si paga**: alla convalida della giornata. Se la giornata viene ricalcolata e cambia un risultato, i premi si rifanno e il saldo si corregge.
- **Nel gruppo**: la mattina del primo giorno della giornata il montepremi e il jackpot; alla convalida la colonna giusta, chi ha fatto 12, 11 e 10 e quanto prende.
- **Promemoria**: la stessa mattina, in privato, se non hai ancora giocato una colonna. `/promemoria totofantabasket no` per spegnerlo (arriva solo se hai già scritto al bot in privato almeno una volta).
- **Classifica** della stagione: sul guadagno (vinto meno giocato), poi i risultati indovinati.
- **Le grafiche** (v8.17.0): la colonna appena giocata arriva come immagine (le 12 partite con la tua scelta), e da 🧾 Le mie colonne la rivedi dopo la convalida, verde le giuste e rosso le sbagliate; nel gruppo l'apertura col jackpot e l'esito sono immagini; la classifica ha il bottone 🖼 col podio.

## 🛂 Per gli admin

Solo in privato col bot, per admin e dev:
- `/admin_giocate [SQUADRA] [giornata:N]`: schedine e colonne della giornata (di default quella su cui si gioca), in un'immagine: totali, una riga per persona, gli eventi più giocati. Sotto, un bottone per persona apre (nello stesso messaggio) le sue schedine come biglietti e le sue colonne, con esiti e vincite quando la giornata è decisa; da lì ❌ annulla una schedina o una colonna (chiede conferma, solo prima della prima palla a due) e 🛂 gioca per lui. ◀ ▶ per le giornate vicine, 📄 per il file con tutto. Con la squadra si va dritti alla sua immagine. 🛂 accanto a una giocata vuol dire che l'ha fatta un admin per lui.
- `/admin_gioca_per SQUADRA [NOME]` (o il nome di un ospite): per 30 minuti Fantaschedine e Totofantabasket giocano per quella persona, col suo saldo; in cima a ogni schermata «🛂 Stai giocando per …». Ogni giocata va sul canale log e la persona riceve un messaggio. `/admin_gioca_per stop` per smettere.
- `/admin_annulla schedina ID` o `/admin_annulla colonna ID`: annulla e rimborsa, anche dopo i 5 minuti, ma non dopo l'inizio della giornata. Sul canale log e alla persona.

## 👤 Ospiti

Oltre ai GM possono giocare degli **ospiti**, che il dev aggiunge: compaiono col loro nome, nella stessa classifica dei GM. Gli ospiti possono usare anche loucabot (le viste), non gli altri bot.
- **Card ferma** (v8.8.6): se la rete salta e la card non si aggiorna, la risposta è comunque salvata: tocca un bottone qualsiasi della card e torna com'è adesso (la domanda di adesso, oppure la fine della partita). Un bottone vecchio non risponde mai a una domanda che non hai visto.
- **Squadre con due GM** (v8.9.0): ognuno gioca per sé, con le sue partite, i suoi record e la sua riga in classifica, come «Squadra (Nome)». Due GM della stessa squadra non si sfidano. `/stats_giochi SQUADRA` mostra i due GM uno per uno; col nome di uno, solo lui.

## Dalla mini app

Nella mini app «Quasi Fanta» (per ora solo per alcuni tester) c'è la scheda **Giochi**: il saldo, Higher or lower,
Indovina, le classifiche, la colonna del **Totofantabasket** (1 o 2 per ogni partita, «a caso le mancanti») e la
**schedina** (tocchi le quote, il bot dice subito quota e vincita, poi la puntata). Le gioca sempre questo bot.
