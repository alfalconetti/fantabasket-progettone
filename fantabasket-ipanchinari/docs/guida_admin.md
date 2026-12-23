# Guida admin — IPanchinari

Da admin carichi i quintetti, controlli conferme e panchine prima della scadenza e puoi mettere panchina e quintetto per conto di una squadra. **I bot sono solo per la lega** (Luca, 31/10): in privato rispondono solo ai GM di teams.json, agli admin e al dev; agli altri dicono «bot riservato ai GM della lega» (se pensano sia un errore, il dev). Da un gruppo o canale che non è scritto in globals.json escono da soli appena ce li aggiungono, e lo dicono al dev: un gruppo nuovo della lega va prima messo in globals.json. Un GM nuovo è autorizzato appena è in teams.json.

I comandi admin funzionano **solo in privato e nel gruppo admin**: scritti nel gruppo della lega o in un altro gruppo o canale, il bot li ignora in silenzio, anche se a scriverli è un admin (Luca, 31/10). Lì passano solo i comandi pubblici, quelli del menu `/` dei gruppi e dei GM.

---

## Canali

- **Canale Panchinari** (`canale_panchinari_id` in `globals.json`): il bot deve esserne amministratore e poter pubblicare. Ci escono le panchine come le scrivono i GM.

  **Cambiare canale** (per esempio dal canale di prova a quello vero): metti il nuovo id in `globals.json` (vale subito, senza riavvio), aggiungi il bot come amministratore del canale nuovo e lancia **`/ripubblica_panchine`**: tutte le panchine già mandate per la prossima giornata escono sul canale nuovo, ognuna con chi l'ha inserita e l'ora dell'ultima modifica (`/ripubblica_panchine N` per la giornata N). Il bot ne manda una ogni 3,5 secondi per il limite di Telegram (24 panchine ≈ un minuto e mezzo) e ti avvisa quando ha finito. Da lì le modifiche vanno sui messaggi nuovi; quelli del canale vecchio non li tocca più.
- **Gruppo di audit** (v7.29.0): se è impostato (dal bot principale, vedi la sua guida admin), riepilogo e avviso di chiusura vanno lì; la penalità per le panchine mancanti la propone il bot principale nel gruppo admin.
- **Gruppo admin** (`admin_group_id`): riepilogo 2 ore prima della scadenza e avviso di chiusura con le panchine mancanti. Il bot deve essere nel gruppo.
- **Canale log** (`log_channel_id_ipa`; senza, quello del bot principale): avvio, errori, ogni panchina (coi nomi veri), conferme e cambi di quintetto, import, promemoria, chiusure.

---

## I quintetti

**A inizio stagione** si caricano tutti:

```
/quintetti_import
Buffalo Brownies
PG Jalen Brunson
SG Devin Booker
SF Mikal Bridges
PF Grant Williams
C Mark Williams

Altra Squadra
...
```

Per ogni squadra il nome esatto (o l'id) nella prima riga, poi i 5 titolari, con o senza il ruolo davanti; squadre separate da una riga vuota. Va bene anche un file .txt con didascalia `/quintetti_import`. Il nome della squadra deve essere esatto: in un import di tante squadre una ricerca tollerante potrebbe sbagliare squadra. Le squadre con un errore non si salvano, le altre sì, e il bot dice quali.

**Il GM viene avvisato** (v37, Luca 05/11): ogni volta che un admin che non è GM di quella squadra le cambia quintetto (righe, bottoni, import), formazione di una giornata chiusa o panchina, i GM della squadra ricevono in privato chi l'ha fatto e cosa è cambiato (prima → dopo).

**Una squadra alla volta**: `/quintetto_admin SQUADRA` e sotto i 5 titolari (qui il nome della squadra può essere approssimativo: il bot risponde col nome giusto). **Senza righe si apre il quintetto della squadra coi bottoni**, partendo da quello attuale: tocchi il ruolo e scegli il giocatore (solo quelli di quel ruolo). Anche a giornata in corso aggiorna la formazione della giornata, ma coi bottoni **solo il ruolo che cambi** (v7.47.3b: una correzione fatta prima, es. un ruolo vuoto, non si perde); con le 5 righe la formazione diventa quella scritta. Se la formazione della giornata in corso è diversa dal quintetto (corretta con `/controllo_quintetto` o con `G5`), l'editor la mostra sotto, con ◀ sui ruoli diversi: il quintetto in alto è quello per le prossime giornate. **Ruolo vuoto (0 punti)** (v7.47.3): coi bottoni c'è «🚫 Vuoto (0 punti)», nelle righe scrivi «PF vuoto» (o «PF -») al posto del giocatore; serve per esempio quando su Yahoo un giocatore era schierato in un ruolo che nel Fanta non è il suo, e quella casella fa 0. Funziona anche con `G5` (solo la formazione della giornata 5) e si può rifare finché la giornata non è convalidata, anche dopo `/controllo_quintetto`: vale l'ultima correzione. **Se la formazione è già controllata** (☑️ da un admin) il bot prima te lo dice, con chi e quando, e chiede **✏️ Modifica lo stesso** o **✖️ Annulla** (a righe con o senza `G5`, e coi bottoni quando il cambio tocca la formazione della giornata in corso).

Il ruolo di ogni titolare è quello di roster: un giocatore scritto in un ruolo diverso, due giocatori nello stesso ruolo o un ruolo mancante bloccano il salvataggio.

**Durante la stagione**: alle 8 dell'ultimo giorno prima della giornata i GM ricevono il promemoria e confermano o modificano. **2 ore prima della scadenza** nel gruppo admin arriva il riepilogo:

- ✅ confermato · ✏️ modificato · — niente: le squadre con "—" sono quelle di cui controllare il quintetto su Yahoo (con `/quintetto_admin`). Se lo controlli tu prima della scadenza, nell'editor di `/quintetto_admin SQUADRA` c'è **✅ Conferma per la giornata N (admin)**: la squadra passa a ✅ come se avesse confermato il GM;
- 🪑 panchina mandata · ❌ mancante;
- ⚠️ incompatibilità (titolare non più in squadra o in un altro ruolo, anche in panchina, ruolo vuoto).

`/stato` (o `/stato N`) lo mostra quando vuoi: il messaggio e, sotto, lo stesso in un file Markdown con la tabella (squadra, quintetto, panchina, formazione controllata, problemi), più comodo da leggere.

**Titolare anche in panchina, nell'editor di `/quintetto_admin`.** Il bot ti dice cosa fare: se la giornata della panchina non è ancora iniziata, avvisa il GM di togliere il giocatore dalla panchina e rimandarla entro la scadenza; se è già iniziata la panchina non si cambia più ed è un errore del GM (nel calcolo il giocatore conta da titolare e in panchina quella posizione vale 0, gli altri non scalano; l'eventuale penalità la decidete voi).

**`/report_formazioni`** (o `/report_formazioni N`) manda un file Markdown con quintetti e panchine di tutte le squadre per la prossima giornata (o la N; quella in corso se non ce n'è una aperta), da usare prima della scadenza per sollecitare i GM. Prima della scadenza mostra i quintetti di adesso, a giornata chiusa le formazioni congelate. In cima: panchine mancanti, quintetti non confermati e una riga per squadra con l'avversaria e quanti titolari e panchinari hanno problemi. Poi, squadra per squadra, ogni giocatore con squadra NBA, partite della giornata, stato degli infortunati (ultimo snapshot ESPN) e le note che contano per il calcolo: posto vuoto, panchina non mandata, Out/Doubtful/Questionable, squadra NBA senza partite (media), senza id ESPN (0 punti), non più in squadra, ruolo cambiato, titolare anche in panchina, panchinario non abbinato, panchina di lunghezza sbagliata. Non cambia niente.

**`/quintetti`** mostra tutti i quintetti attuali, una riga per squadra (`PG … · SG … · SF … · PF … · C …`; ⚠️ accanto a un giocatore non più in squadra, — per un ruolo vuoto). **`/quintetti N`** mostra invece le formazioni congelate della giornata N, quelle che usa il calcolo.

**Alla scadenza** i quintetti si congelano: sono quelli della giornata per il calcolo. Nel gruppo admin arriva l'elenco delle squadre senza panchina (penalità) e, se ci sono, le **panchine con giocatori non più in squadra** alla scadenza (ceduti o tagliati prima, secondo il registro del bot principale: penalità, decidete voi; nel calcolo escono dalla panchina e gli altri scalano) e i **titolari non più in squadra** (nel calcolo contano finché non correggete il quintetto da Yahoo). Chi viene ceduto dopo la scadenza conta per la vecchia squadra fino a fine giornata.

**Dopo la scadenza: tenere il segno dei controlli.** **`/controlli`** (o `/controlli N`) mostra le formazioni congelate della giornata in corso (o della N), una per squadra, con ☑️ controllata (chi e quando) o ⬜ da controllare, e accanto lo stato del GM (✅ ✏️ —). Sotto c'è un bottone per squadra: lo tocchi quando hai controllato quella formazione su Yahoo (un altro tocco toglie il segno), 🔄 aggiorna. Se correggi una formazione (`/quintetto_admin SQUADRA`, anche coi bottoni, o `/quintetto_admin SQUADRA G5`) si segna controllata da sola. Lo stesso segno c'è nell'editor di `/quintetto_admin SQUADRA` (☑️ Segna controllata) e in `/stato N` a giornata chiusa. Se le formazioni non ci stanno tutte in un messaggio (limite di Telegram), il messaggio coi bottoni ha solo la lista da spuntare e le formazioni arrivano nei messaggi subito sotto (v7.19.0: prima si toglievano e si rimandava a `/quintetti`); se un aggiornamento le fa diventare troppo lunghe, arrivano in un messaggio nuovo. 🔄 le rimanda aggiornate.

**Avviso delle 22 (v8.35.0).** Alle **22 della sera dell'ultima notte** della giornata (le partite sono nella notte dopo), se ci sono squadre il cui quintetto nessun admin ha ancora verificato, il bot lo scrive nel gruppo admin con l'elenco, e consiglia `/controllo_quintetto N` (una squadra alla volta, il più comodo) o `/controlli N` (l'elenco completo). Una volta per giornata; le squadre «solo bot» contano come verificate. Niente avviso se sono tutte a posto, o se la giornata è da una notte sola e alle 22 non è ancora iniziata. Se il bot è fermo alle 22, l'avviso parte appena riparte, fino alle 12 del giorno dopo.

**`/controllo_quintetto`** (v7.43.0, Luca 29/11): lo stesso controllo **una squadra alla volta**. Ti mostra la formazione congelata di una squadra (e se il GM ha confermato, e quando ha mandato la panchina): la confronti con Yahoo e premi **✅ Confermo** (controllata, arriva la prossima da fare), **✏️ Modifico** (cambi il giocatore di un ruolo, solo per quella giornata: il GM riceve un messaggio; poi **✅ Fatto, avanti** la segna controllata. Con **🚫 Vuoto (0 punti)** il ruolo resta vuoto e vale 0: per esempio quando su Yahoo un giocatore era schierato in un ruolo che nel Fanta non è il suo, quella casella fa 0), **⏭ Salta** (la rimandi in fondo al giro) o **✖️ Chiudi**. Le squadre «solo bot» non ci sono. Senza numero lavora sull'ultima giornata chiusa e non ancora convalidata; `/controllo_quintetto 13` per un'altra (non una già convalidata). Quando sono tutte fatte te lo dice: **loucabot non convalida una giornata finché i quintetti non sono controllati** (c'è un «Convalida lo stesso», sconsigliato, per l'emergenza).

**Controllo veloce dalla mini app** (v9.4.7, Luca 23/12: «una cosa fast»): Gestione → **Yahoo**. Una squadra alla volta, grande, coi 5 titolari congelati e le foto; **✅ Uguale a Yahoo** la segna e passa subito alla prossima da fare (il bottone del bot parte dietro, in fila: non si aspetta). **✏️ Correggi**: tocchi il ruolo, scegli il giocatore o «Vuoto (0 punti)», poi **✅ Fatto, controllata**. In alto le pastiglie di tutte le squadre (☑️ fatte) per saltare dove vuoi. È lo stesso controllo di `/controllo_quintetto` (stessi bottoni, registro, canale log, avviso al GM); finita la fila la schermata si ricarica dal bot e ti avvisa se qualcosa non è stato segnato.

**Squadre «solo bot» (v41).** Alcuni GM non usano più Yahoo: per loro fa fede il quintetto nel bot. **`/solo_bot SQUADRA`** accende «solo bot» per quella squadra, lo stesso comando lo spegne; `/solo_bot` da solo (dalla v43) dà una **pulsantiera** con le squadre (🤖 accanto a quelle che lo sono): tocchi una squadra, il bot chiede conferma e la accende o la spegne. **Ogni cambio si annuncia** sul canale principale (lo scrive il bot principale) e al GM in privato, così tutti sanno dove guardare le sue formazioni. Una squadra «solo bot» in `/controlli` risulta già a posto (🤖, senza bottone e già contata tra le fatte), in `/stato` ha 🤖, nel report è elencata, e i messaggi al GM (promemoria, `/quintetto`, avvisi su panchina e cessioni) gli dicono che per lui fa fede il bot. Dalla v44 i suoi titolari non vanno in panchina: il builder non li propone (e li elenca), e una panchina con un titolare non si pubblica (per le altre squadre resta un avviso, perché fa fede Yahoo). Vale dalla giornata in cui la accendi; spegnendola, la giornata in corso e quelle passate restano com'erano. Resta la riga nel registro e un messaggio nel canale log.

**Non serve fare tutto prima della scadenza.** I quintetti si correggono anche a giornata in corso:
- `/quintetto_admin SQUADRA` con i 5 titolari cambia il quintetto e, se c'è una giornata in corso, anche la sua formazione (quella del calcolo);
- `/quintetto_admin SQUADRA G5` con i 5 titolari corregge solo la formazione della giornata 5 (già chiusa), senza toccare il quintetto attuale.

Per il quintetto fa fede Yahoo: i GM non sono obbligati a tenerlo aggiornato nel bot (il bot lo ripete ovunque: è un favore agli admin). Se un GM mette in panchina un giocatore che nel bot è titolare, la panchina si pubblica lo stesso; il GM riceve un avviso e a te arriva una riga ⚠️ sul canale log.

---

## Le panchine

I GM le mandano al bot in privato come le hanno sempre scritte (vedi la guida GM); il bot le pubblica sul canale con le loro righe. Per conto di una squadra:

```
/panchina_admin Buffalo Brownies
Ja the sniper Morant
Dominik Arcade Boy Barlow
...
```

Stessa anteprima e stessi bottoni del GM; sul canale, in fondo al messaggio, c'è scritto "✍️ admin" col tuo nome e l'ora (per le panchine dei GM "✍️ GM"), e nel log risulta fatta da te. **Senza righe** (`/panchina_admin SQUADRA`) si apre il builder coi bottoni di quella squadra, con la 😎 CAI mode.

**`/edit SQUADRA`** (in privato): la panchina già mandata da quella squadra per la prossima giornata, coi bottoni del GM (soprannome, ⬆️ ⬇️, 🔄). Sul canale risulta modificata da te.

La panchina è sempre di 5 giocatori: con meno righe il bot non la prende, il builder pubblica solo al quinto.

Durante una giornata in corso il bot non accetta panchine dai GM: dalla scadenza fino alle 6 di mattina del giorno dopo l'ultimo giorno NBA della giornata, cioè di quello in cui comincia la successiva. Prima una panchina arrivata a giornata iniziata valeva in silenzio per la giornata dopo. Tu invece in quella finestra con `/panchina_admin SQUADRA` (anche senza GN) e con `/edit SQUADRA` correggi la panchina **della giornata in corso** (✏️ correzione); dopo il calcolo, `/ricalcola N` su loucabot.

**Correggere la panchina di una giornata già chiusa** (per il calcolo): `/panchina_admin SQUADRA G5` e sotto le righe (o senza righe, col builder). Si pubblica anche a scadenza passata (sul canale si aggiorna il messaggio), i ruoli dei panchinari si congelano di nuovo, e il bot ricorda di lanciare `/ricalcola 5` su loucabot.

Alla scadenza, insieme ai quintetti, si congela anche il **ruolo di ogni panchinaro** (quello di quel momento): la FADD della giornata usa quello, anche se poi il ruolo cambia.

---

## Trade e tagli

Ogni 5 minuti il bot confronta quintetti e panchine con le rose. Un giocatore che non è più in squadra (trade o taglio nel bot principale) ed era schierato fa partire un avviso ai GM della squadra e una riga 🔁 sul canale log, una volta sola:
- **panchina della prossima giornata**: il GM la deve rimandare (finché non lo fa, nell'anteprima e in `/panchina` il giocatore risulta fuori squadra);
- **quintetto del bot**: aggiornarlo non è obbligatorio, il riepilogo lo segna tra le incompatibilità;
- **formazione o panchina della giornata in corso**: decidete voi (`/quintetto_admin SQUADRA G N` per la formazione).

## Soprannomi

`/soprannomi SQUADRA` mostra i soprannomi che il bot riconosce per i giocatori di una squadra e permette di cancellarli (i GM con lo stesso comando li possono solo guardare). Seguono il giocatore: dopo una trade valgono per la squadra nuova.

---

## Comandi

| Comando | Cosa fa |
|---|---|
| `/stato [N]` | conferme dei quintetti e panchine della giornata |
| `/report_formazioni [N]` | file .md con quintetti e panchine di tutte le squadre e i problemi (vedi sopra) |
| `/quintetti [N]` | tutti i quintetti attuali, una riga per squadra; con N le formazioni della giornata N |
| `/quintetto_admin SQUADRA [GN]` | quintetto di una squadra: senza righe coi bottoni, o 5 righe sotto (anche a giornata in corso); con GN corregge la formazione della giornata N |
| `/quintetti_import` | quintetti di tutte le squadre |
| `/panchina_admin SQUADRA [GN]` | panchina per conto di una squadra: senza righe col builder, o le righe sotto; con GN corregge quella della giornata N, già chiusa |
| `/soprannomi SQUADRA` | soprannomi di una squadra, da vedere o cancellare |
| `/ripubblica_panchine [N]` | tutte le panchine della prossima giornata (o della N) di nuovo sul canale, per esempio dopo un cambio di canale |
| `/avvisa_squadra SQUADRA` | il promemoria della prossima giornata (quintetto, problemi, Confermo/Modifico) ai GM di quella squadra, come quello automatico; anche dalla mini app, Gestione → la squadra → «Avvisa il GM» |
| `/guida_admin` | questa guida |

## Registro delle azioni

Le azioni che cambiano qualcosa (panchine e quintetti mandati, confermati, cambiati o corretti, anche per conto di una squadra, formazioni controllate, import, panchine ripubblicate, soprannomi cancellati, chiusura della giornata) lasciano una riga nel registro unico di tutti i bot: chi, in che veste (gm, admin, dev, sistema), cosa, prima → dopo. Sul canale log restano le righe di sempre, col nome di chi. Il registro si consulta dal bot principale (comando registro, o pannello admin → 📜 Registro); i GM vedono le righe della loro squadra.
