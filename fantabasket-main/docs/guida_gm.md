# Guida GM — bot principale

Questo è il bot dove vive la tua squadra: roster, trade, tagli, rookie, ruoli.

Gli altri bot della lega: **bot aste** (aste FA e RFA), **loucabot** (calendario, scadenze, squadre a media, punteggi), **IPanchinari** (panchine e quintetti). Ognuno ha la sua guida (`/guida`).

Si usa tutto in **chat privata**. Se qualcosa non torna, o non sai come fare, scrivi a un admin: può fare qualsiasi operazione al posto tuo.

---

## Da dove si parte

Scrivi `/menu`. Ti compare un messaggio con dei bottoni e, in alto, la fase in cui siamo (per esempio *regular-season-fa* o *offseason-draft*).

I bottoni cambiano con la fase: se le trade sono chiuse il bottone Trade non c'è, se non siamo in regular season non c'è il cambio ruolo. Quindi se cerchi una cosa e non la trovi, probabilmente in questo momento non si può fare. Roster e Assets invece ci sono sempre.

Anche il menu dei comandi di Telegram (il tasto `/` vicino alla tastiera) segue la fase. Se dopo un cambio di fase non vedi un comando nuovo, chiudi e riapri la chat.

Due cose da sapere:

- Se lasci un'operazione a metà, dopo qualche minuto il bot la chiude da solo.
- Se il bot sembra bloccato ad aspettare una tua risposta, scrivi `/annulla` ed esci da qualsiasi cosa.

---

### Cercare un giocatore: «Quale?» e nome tra apici

Dalla v7.25.0 (Luca, 22/11) in tutti i comandi che cercano un giocatore (`/player`, `/rendimento`, `/rendimento_carriera`, `/confronto`, `/confronto_carriera`, `/carriera`, `/trova_trade`…):

- se il nome corrisponde a più giocatori, i bottoni «Quale?» mostrano **tutti** i giocatori trovati, 8 per pagina, prima quelli a roster ✅; con più di 8 sotto c'è «◀️ · 1/4 · ▶️» per girare pagina;
- i bottoni sono di chi ha cercato: in un gruppo, se li preme un altro, il bot gli dice «È la ricerca di NOME: fai la tua» (col nome Telegram di chi ha cercato) e non fa niente;
- **nome tra apici** per il nome esatto: `/rendimento_carriera 'Tim Hardaway'` è il padre, non Tim Hardaway Jr. (senza apici vince chi è nel fantabasket). Vanno bene anche gli apici curvi del telefono e le virgolette «» o "";
- in `/confronto` e `/confronto_carriera`, se uno o tutti e due i nomi non sono esatti, prima scegli il primo, poi sullo stesso messaggio il secondo, poi arriva l'immagine;
- in `/trova_trade` col nome, se più giocatori trovati hanno trade, prima scegli il giocatore, poi la trade.
- in `/registro`, se un nome nei filtri è di più giocatori (o è sia una squadra sia un giocatore), lo scegli coi bottoni e poi arriva il registro filtrato, col resto dei filtri.

## Guardare la squadra

**`/roster`** ti manda un'immagine del tuo roster. In alto il logo, il salary cap (con contratti e impatto dei tagli) e quanti posti sono occupati su 15. Per ogni giocatore vedi:

- il ruolo a sinistra, in un'etichetta;
- la faccia del giocatore prima del nome (le iniziali se ESPN non ha la foto);
- dopo il nome il logo della sua squadra NBA, poi le posizioni eleggibili (un nome lunghissimo si rimpicciolisce per starci in una riga);
- l'età, la fantamedia e **% G**, le partite giocate da quando è nella sua squadra NBA, su quelle finite della squadra (ambra sotto l'80%, rosso sotto il 50%; «—» se senza squadra o senza partite);
- importo e anni rimasti in una bolla del colore della squadra (per la DPE l'importo di prima barrato sopra quello ridotto);
- il tipo di contratto: i rookie hanno il colore del loro anno di scala (dal I al IV), RFA, DPE e 10-day il loro colore, con una barretta colorata davanti al nome. Se il colore non si leggerebbe sullo sfondo della riga, il nome ha un riquadro chiaro dietro.

Con una data (`/roster SQUADRA 01-12-26`) squadra NBA, età e % G sono quelle di quel giorno.

Sotto il nome della squadra c'è sempre a quando si riferisce l'immagine (v7.19.0): «al 21/11/2026 · 01:01» per quella di adesso, «com'era al 01/12/2026» in giallo per una data passata. Vale anche per `/assets` e per i PDF di tutte le squadre.

**`/pdf_assets`** fa lo stesso con gli asset (`/pdf_assets 01-12-26` a una data). **`/pdf_roster`** ti manda un PDF coi roster di tutte le squadre, una pagina ciascuna, uguali a `/roster`. Con una data (`/pdf_roster 01-12-26`) i roster di quel giorno. Ci mette qualche secondo; se il file fosse troppo grande per Telegram arriva diviso in più parti.

Nei diritti (in `/assets`, nelle trade e nella firma dei diritti) accanto al nome c'è la fantamedia, «FP —» se non ce l'ha (per esempio se gioca in Europa).

I posti liberi sono righe basse con scritto «posto libero». Chi sta fuori dai 15 (il 10-day, la DPE che libera lo slot) è in fondo, sotto una riga più spessa e l'etichetta «FUORI DAI 15». In fondo, tre riquadri: età media, tagli senza impatto usati e cambi ruolo usati.

Dalla fase dei rinnovi all'inizio della free agency i contratti finiti compaiono con durata **0** (per esempio 10x0) e non entrano nel cap. L'RFA dichiarato è segnato con la sigla **A** e invece nel cap c'è.

Il comando funziona anche in altri modi:

- `/roster team07` oppure `/roster Rossi` → il roster di un'altra squadra (basta una parte del nome della squadra o del GM)
- `/roster 15-01-26` → il tuo roster com'era il 15 gennaio 2026

**`/assets`** è il roster più tutto il resto (nella lista dei giocatori età e fantamedia e, come in `/roster`, importo e anni in una bolla; niente foto né squadre NBA; con una data, `/assets SQUADRA 01-12-26`, roster, pick e diritti di quel giorno, senza il tag STEPIEN): le pick anno per anno (una scheda per anno: piene quelle tue, col solo bordo e «da …» quelle prese da altri) e i diritti sui rookie. Se vedi il tag rosso **STEPIEN** su una tua prima scelta, vuol dire che non puoi cederla senza violare la Stepien Rule.

**`/carriera GIOCATORE`** manda un'immagine con la carriera del giocatore dal 25 luglio 2026, quando è nato il bot: a sinistra i movimenti nel fantabasket (in rosa all'avvio o il draft, firme, trade, tagli, DPE, 10-day), a destra le squadre NBA vere, con le date al centro e una barra col colore della squadra di ogni periodo. Le trade poi annullate non compaiono. I cambi di squadra NBA vengono dai roster ESPN e da Basketball-Reference: per quelli visti solo lì la data è quella della prima partita con la squadra nuova. Nei gruppi risponde loucabot (dalla v7.21.0).

**`/genealogia_gm`** (v8.11.0) manda un'immagine con i GM di ogni franchigia, dal primo a quello di oggi (in blu, con «OGGI»; «FONDATORE» se la squadra ha sempre avuto lo stesso GM). `/genealogia_gm SQUADRA` dà la catena di una squadra, con le date dei passaggi dove ci sono. Si aggiorna da sola quando una squadra passa a un nuovo GM.

Dalla v7.24.0 (Luca, 22/11) accanto a ogni scheda che porta il giocatore in una squadra c'è **«media qui»**: la sua fantamedia finché è rimasto lì, con le partite. Nel fantabasket contano tutte le partite giocate mentre era nel roster (anche in panchina o in tribuna), nella NBA quelle con quella squadra; i DNP non fanno media. «—» se il bot non ha partite di quel periodo (i tabellini partono dal 22/10/2026). In fondo, nel riepilogo, la media in ogni squadra.

**`/trova_trade NUMERO`** (o `/trova_trade GIOCATORE`) manda un'immagine con una trade ufficiale, approvata o poi annullata: `/trova_trade 014` (o `TRADE-2026-014`), oppure il nome di un giocatore per le trade che lo riguardano (se sono più d'una scegli coi bottoni). Per ogni squadra cosa riceve e cosa cede, da chi arriva e a chi va ogni giocatore, pick o diritto (nelle trade a due solo cosa riceve ciascuna: il resto si capisce da solo); cap e roster di ogni squadra **al momento della trade**, prima e dopo; accanto a ogni giocatore e diritto la **FP**, la fantamedia della stagione della trade (o, per una trade in estate, di quella che stava per cominciare); in fondo il percorso: chi l'ha proposta (o scritta, se un admin), chi ha accettato, se è stata mandata agli admin senza aspettare tutti, chi l'ha approvata e, se è il caso, annullata. Nei gruppi risponde loucabot (dalla v7.21.0).

Dalla v7.24.0 (Luca, 22/11) sotto ogni giocatore scambiato due righe di medie, prima → dopo, con le partite e ▲/▼: **stagione** (la stagione della trade prima e dopo; per una trade in off-season la stagione prima e quella dopo; la stagione prima viene dai tabellini ESPN del bot, tranne la 2025-26, quando il bot non c'era, che viene da Basketball-Reference come in `/player`) e **assoluto** (tutto il periodo nella squadra che lo cede contro tutto quello nella squadra che lo riceve, finora). Solo le partite giocate davvero, dai tabellini del bot; se prima non ce ne sono si vede solo il dopo; «nessuna partita lì» se è già andato via da quella squadra senza giocarci.

**`/pick`** (dalla v7.22.0, Luca 22/11) manda un'immagine con **le pick che la tua squadra ha in mano**, sue e prese da altre, coi colori della tua palette: una riga per draft, una colonna per giro, per ogni pick di chi era (o «propria»), la protezione o, se è già usata, numero e giocatore scelto; nell'ultima colonna le tue pick cedute, a chi e con che protezione. `/pick 2028` solo quel draft, `/pick 1` solo il 1° giro, di tutti gli anni. **`/pick SQUADRA`** (nome, GM o alias) lo stesso per un'altra squadra, anche con anno o giro. **Con giro e anno** (`/pick 1 2028` la tua, `/pick SQUADRA 1 2028` un'altra; in qualsiasi ordine, anno anche «28», giro anche «2°» o «r2») il **dettaglio di una pick con la storia**: qui la squadra è quella **a cui spettava** la pick. Risponde col proprietario di adesso, le protezioni, se è già stata usata (numero e giocatore scelto) e la storia: com'era all'avvio del bot e ogni trade che l'ha spostata, col suo numero (da aprire con `/trova_trade`); una trade annullata resta sulla sua riga con la data dell'annullamento. Nei gruppi risponde loucabot (dalla v7.21.0).

**`/pick_lega`** manda un'immagine con **tutte le pick della lega** (con un anno, **`/pick_lega 2028`**, tutto quel draft: una riga per squadra a cui spettavano, chi ce l'ha adesso con le protezioni e quante pick ha in mano ogni squadra; `/pick_lega 2028 1` solo il 1° giro; con una data, **`/pick_lega 15/01/2027`** o `/pick_lega 2028 15/01/2027`, com'erano quel giorno, dalla v7.36.0): una riga per squadra (a cui spetta la pick), per ogni anno del draft due caselle, 1° e 2° giro, con logo e sigla di chi ce l'ha adesso: in grigio se ce l'ha ancora lei, in grassetto su fondo chiaro se è passata a un'altra squadra. `*` vuol dire protetta, una casella grigia col numero è una pick già usata. In fondo a ogni riga quante pick di ogni giro ha in mano la squadra, sue e di altri. Nei gruppi risponde loucabot (dalla v7.21.0).

**`/player NOME`**, **`/prestazione NOME [DATA]`** (la singola notte di un giocatore in immagine, dalla v7.31.0: guida di loucabot), **`/status [SQUADRA]`**, **`/status_player GIOCATORE`** (gli injury status degli ultimi 7 giorni, un rigo per ogni aggiornamento, dalla v9.4.7), **`/top_quintetto [SQUADRA]`** (i 5 migliori per fantamedia, uno per ruolo, dalla v7.48.0), **`/calendario [N] [SQUADRA]`**, **`/rendimento NOME`**, **`/rendimento_carriera NOME`** (la stagione partita per partita e la carriera stagione per stagione, anche dei giocatori storici), **`/confronto A vs B`** e **`/confronto_carriera A vs B`** (due giocatori a confronto), **`/giocatori [filtri]`** (cerca tra i giocatori per ruolo, FA o firmati, squadra, top per media…: `/giocatori aiuto`) e **`/giocatori_build`** (la stessa ricerca costruita coi bottoni, dalla v7.42.0) sono gli stessi di loucabot (stesso codice, stesse risposte: la guida è quella di loucabot), qui **solo in privato**: nei gruppi risponde loucabot, così nessuno riceve due risposte. `/calendario` senza squadra vale per la tua; la giornata intera e la classifica sono su loucabot.

**`/team_diff`** ti dice cosa è cambiato nell'ultima settimana: chi è arrivato, chi è uscito e chi ha cambiato contratto (per esempio per una DPE, un rinnovo o un rookie che passa al II anno, 12x2 → 13x1). Esempio di risposta:

```
🟢 IN
  • Jalen Williams 12x2 (Trade)
🔴 OUT
  • Kevin Durant 30x1 (Tagliato)
🔁 CONTRATTO CAMBIATO
  • Joel Embiid 40x2 → 30x2 (DPE, era 40)
```

Funziona anche per un'altra squadra (`/team_diff team07`) o tra due date a scelta (`/team_diff team07 01-10-26 15-10-26`: dall'inizio del primo giorno alla fine dell'ultimo, ora italiana). Le date vanno dal **26/07/2026**: il bot è nato il 25/07 con la migrazione dei roster, che non sono movimenti veri; prima il comando te lo dice.

Con una data, `/roster`, `/assets`, `/pdf_roster` e `/pdf_assets` mostrano la squadra com'era **a fine giornata, ora italiana** (v8.38.0: prima si fermavano all'una di notte del giorno dopo).

In fondo, dalla v7.29.1, il **computo complessivo** prima → dopo: il cap (i contratti che pesano alle due date, DPE compresa, senza tagli e spalmature), gli slot occupati sul massimo (niente 10-day, x0 e DPE che liberano lo slot; tra parentesi quanti sono a roster se il numero è diverso), le pick 1st e 2nd e i diritti, ognuno con la differenza.

Dalla v7.21.0 (Luca, 21/11) **`/roster`, `/assets`, `/pdf_roster`, `/pdf_assets`, `/team_diff`, `/carriera`, `/trova_trade`, `/pick`, `/pick_lega` e `/penalita`** ci sono anche su **loucabot**, con lo stesso codice e le stesse immagini: qui funzionano **solo in privato**, nei gruppi della lega risponde loucabot, così nessuno riceve due risposte. Il bot principale resta quello per agire sulla squadra (trade, tagli, ruoli, palette…), loucabot quello per guardare.

**`/my_team`** serve a cambiare nome squadra e nome GM. **`/palette`** personalizza i colori delle immagini di roster e assets: tocchi un colore (intestazione, righe pari e dispari, leggenda e cap, pick, diritti), scrivi il colore in esadecimale (`#1A237E`, anche senza #) o scegli ♻️ Automatico (ricavato dal colore dell'intestazione), vedi l'anteprima e alla fine 💾 Salva. Qualsiasi colore scegli, il testo sopra diventa chiaro o scuro da solo, così resta sempre leggibile.

In tutti i menu a bottoni c'è un modo per uscire: ← per tornare alla schermata di prima, 🏠 Menu, oppure ✖️ Chiudi.

---

## La watchlist: i giocatori che segui

Segui i giocatori che ti interessano (free agent, obiettivi di mercato, giocatori di altre squadre) e il bot ti avvisa **in privato** di quello che li riguarda. È **solo tua**: nessuno sa chi segui, e non c'è un limite.

- **`/watch NOME`** per seguire un giocatore (se il nome è ambiguo, i bottoni); in privato c'è anche il bottone **«👁 Segui»** sotto l'immagine di `/player`. Se il giocatore non gioca in NBA da più di una stagione, te lo dice.
- **`/unwatch NOME`** per smettere (o il bottone «👁 Non seguire più» sotto `/player`).
- **`/watchlist`** i giocatori che segui, con la grafica di `/giocatori` (puoi aggiungere i suoi filtri: `/watchlist fa`); in `/giocatori` c'è il filtro `watch`, solo in privato.
- **`/watch_soglia`** la soglia della grande prestazione: di default almeno **15 sopra la fantamedia** o **50 fantapunti**; `/watch_soglia +20`, `/watch_soglia 45`, tutte e due, o `/watch_soglia default`.

**Gli avvisi arrivano subito**, una volta sola e solo per quello che succede dopo che hai iniziato a seguirlo: 🔨 un'**asta aperta** sul giocatore (non se l'hai aperta tu); 🔁 i **movimenti** (firmato, scambiato, tagliato, 10-day, fine contratto); 🩹 l'**injury report** solo per le cose serie (Out, Doubtful, sospeso) e ✅ quando ne esce; 🔥 una **grande prestazione** (sopra la tua soglia), col risultato e lo scarto dalla media. Sotto l'avviso della **grande prestazione** c'è il bottone «🏀 La prestazione», che apre `/prestazione` di quella notte (v7.31.2).

**Alle 9:30 il report della notte**: un'immagine coi giocatori seguiti che hanno giocato, dal migliore, coi fantapunti, la media e lo scarto (▲▼), in oro chi ha superato la soglia; sotto chi non ha giocato e perché. Se nessuno dei tuoi ha giocato, il report non arriva.

## Le trade

### Costruirla coi bottoni

Menu → **Trade → Build** (oppure `/build_trade`).

1. Scegli le squadre coinvolte: la tua più una, due o tre altre.
2. Per ogni squadra tocchi cosa cede: giocatori, pick, diritti.
3. Se le squadre sono più di due, il bot ti chiede anche **a chi va** ogni pezzo.

Alla fine vedi il riepilogo con il controllo automatico. Il bot verifica:

- il cap di ogni squadra;
- che nessuno superi i 15 giocatori;
- la Stepien Rule;
- in regular season, i ruoli minimi (4 guardie, 4 ali, 2 centri).

Se c'è un problema te lo dice e non ti fa inviare.

Se è tutto a posto hai tre scelte:

- **proporla agli altri GM**;
- **mandarla direttamente agli admin**;
- **tenerla in bozza** per dopo.

### Scriverla come testo

Menu → **Trade → Import** (oppure `/import_trade`) e incolli la trade nel formato della lega. Per una trade a due basta scrivere cosa cede ognuno:

```
Rossi cede:
LeBron James 25x2
1st round pick 2027 by Bianchi

Bianchi cede:
Jalen Williams 12x2
2nd round pick 2028 Rossi
Diritti di Mario Rookie
```

Se una squadra **non cede niente**, sotto il suo nome si scrive `/` (dalla v7.28.1). È così anche nell'annuncio sul canale, dove compaiono sempre tutte le squadre:

```
Rossi cede:
Mo Bamba 1x1

Bianchi cede:
/
```

Per una trade a **tre o più squadre** serve anche cosa **riceve** ognuno, altrimenti il bot non sa dove mandare i pezzi:

```
Rossi cede:
LeBron James 25x2

Bianchi cede:
Jalen Williams 12x2

Verdi cede:
1st round pick 2027 by Verdi

Rossi riceve:
Jalen Williams 12x2

Bianchi riceve:
1st round pick 2027 by Verdi

Verdi riceve:
LeBron James 25x2
```

Qualche regola:

- **I GM.** Puoi indicarli col cognome o col nome della squadra, purché non ci siano ambiguità.
- **Il "by" delle pick.** Indica la squadra di **origine** della pick, anche se nel frattempo è passata di mano. Scriverlo è facoltativo: "2nd round pick 2028 Rossi" va bene uguale.
- **Cosa puoi cedere.** Il bot controlla che pick e diritti che cedi siano davvero tuoi oggi. Se trova errori non salva niente e ti dice cosa correggere.

### Il voto

Quando proponi una trade, tutte le squadre coinvolte la ricevono e votano ✅ o ❌; chi rifiuta può aggiungere una motivazione.

- Tu vedi l'avanzamento dei voti man mano che arrivano.
- Se tutti accettano, la trade passa agli admin per l'approvazione finale.
- Ogni esito arriva a **tutte** le squadre coinvolte, non solo a chi l'ha proposta: rifiuto di un GM, rifiuto degli admin, approvazione o annullamento.

### Tenere traccia

**`/my_trades`** (o Trade → 📂 Le mie trade) elenca tutte le trade che ti riguardano, con lo stato:

- 📝 bozza
- 🗳 in voto (con chi ha già risposto)
- ⏳ dagli admin
- ✅ approvata
- ❌ rifiutata da un GM (con la motivazione)
- 🚫 rifiutata dagli admin
- ⌛ scaduta: dalla v7.43.0 una proposta che non tutti hanno votato in **7 giorni** scade, e ti arriva un messaggio. Al **quinto giorno** chi non ha ancora votato riceve un promemoria coi bottoni ✅ Accetto / ❌ Rifiuto (v7.43.1)

Dal dettaglio puoi votare, ritirare una tua proposta ancora in voto, oppure **riprendere come bozza** una trade rifiutata o scaduta, sistemarla e rimandarla.

Anche le richieste agli admin (Saedro, DPE, 10-day, decadimento) scadono se in 7 giorni nessuno le decide: ti arriva un messaggio e, se serve ancora, la rifai.

**`/bozze_trade`** mostra solo le bozze. **`/edit_trade 3`** apre la bozza numero 3.

Nell'editor puoi aggiungere o togliere giocatori, pick e diritti, cambiare la nota e i destinatari. In una trade a tre, quando premi **✅ Fatto** il bot ti chiede a chi va ogni pezzo nuovo che non ha ancora un destinatario.

Le bozze si modificano solo finché sono bozze: una trade già in voto o dagli admin non si tocca più. Se va cambiata, la ritiri e la riprendi come bozza.

### La DPE segue il giocatore

Se cedi un giocatore con la DPE attiva, la DPE va con lui. Chi lo riceve lo paga ridotto e non gli occupa uno slot, esattamente come succedeva a te.

---

## Tagliare un giocatore

Menu → **Tagli** → scegli il giocatore. Prima di confermare vedi quanto peserà il taglio sul tuo cap, anno per anno.

**Contratti 1x1.** Ogni stagione hai **3 tagli gratuiti**. Dal quarto in poi puoi tagliare lo stesso, ma quel giocatore ti pesa 1M sul cap per la stagione.

**Gli altri contratti** si spalmano secondo la tabella del regolamento. Esempio: tagli un 20x3 e per un paio di stagioni ti resta una parte del suo stipendio sul cap. L'anteprima ti dice quanto, prima di decidere.

**In regular season** il bot blocca il taglio se:

- ti lascerebbe sotto i **10 giocatori**;
- ti lascerebbe scoperto un ruolo, cioè meno di 4 guardie, 4 ali o 2 centri.

Esempio: hai esattamente 2 centri e provi a tagliarne uno → il bot ti ferma.

---

## DPE — giocatore fuori per la stagione

`/dpe` (o menu → DPE), poi scegli il giocatore. La richiesta va agli admin.

Se viene approvata, per la stagione in corso il suo contratto scende del 25%, arrotondando la riduzione per eccesso:

- 10M → 7M
- 9M → 6M
- 5M → 3M

Conta il momento in cui l'admin approva:

- **prima della trade deadline**: il giocatore smette di occuparti uno slot;
- **dopo la deadline**: lo slot no, ma ricevi un **cambio ruolo gratuito** verso il ruolo dell'infortunato. Lo trovi in `/cambio_ruolo` come 🏥 Extra DPE.

Puoi avere una sola richiesta aperta per giocatore.

---

## Rookie: attivare i diritti

Menu → **Rookie** (o `/attiva_diritti`), poi scegli il giocatore. Il contratto è già scritto dalla rookie scale in base alla pick: devi solo confermare. Serve uno slot libero.

Attenzione: i diritti delle seconde scelte al secondo anno **scadono 10 giorni prima della trade deadline**. Dopo quella data il giocatore torna free agent.

---

## Il draft

Dalla v7.27.0 (Luca, 23/11) il draft si fa col bot, nella fase draft, a turno: prima tutto il primo giro (24 scelte), poi il secondo con la stessa procedura.

**La lottery** (v7.27.1): a fine regular season sul canale le odds (le 12 fuori dai playoff, dall'ultima, con la probabilità di ogni pick). Nella fase draft gli admin fissano l'estrazione: prima sul canale il round di **drand** (un numero casuale pubblico che nessuno conosce prima), i seed e l'impronta del codice; all'ora le pick escono una al minuto dalla 12ª alla 1ª, già con le discese per le penalità. Chiunque può rifarla: all'annuncio il bot allega sul canale `lottery.py`, `lottery_verifica.py` e `LEGGIMI.txt` con le istruzioni (v7.27.3): con Python, `python3 lottery_verifica.py estrai --round N --squadre "…"`; `simula` mostra che su tante estrazioni le frequenze sono quelle della matrice. Il numero del round si controlla anche dal browser, col link nel messaggio. Dalla 13ª alla 24ª le squadre dei playoff in ordine inverso della classifica; il secondo giro è l'inverso della classifica di tutte.

- Quando tocca a te il bot ti scrive in privato: rispondi con `/scelgo NOME COGNOME` (il nome del giocatore che scegli). Gli admin lo **approvano** (o lo correggono: il nome serve per l'anagrafica, va scritto giusto) e aggiungono da dove viene; poi esce l'annuncio sul canale («Con la prima scelta al draft 2027 SQUADRA seleziona …, da …»). Non c'è un tempo per scegliere e non si passa.
- Sceglie chi ha la pick **in quel momento**: le pick si scambiano fino alla scelta.
- Le **1st** si firmano subito, alla rookie scale della posizione; le **2nd** diventano diritti (`/attiva_diritti`).
- Sul canale c'è l'ordine delle scelte, che si aggiorna a ogni pick («5 | SQUADRA (via SQUADRA1) - …», «(-1)» per una pick scesa per le penalità); a fine giro l'immagine del tabellone. `/draft` lo mostra quando vuoi: il primo giro, `/draft 2` il secondo (`/draft ANNO [2]` quelli vecchi). Senza anno, fino alla 10ª giornata convalidata della stagione dopo resta il draft appena fatto; poi (e con `/draft ANNO` del prossimo) il draft **se finisse oggi**, con le 12 soggette alla lottery, anche qui come su loucabot (v7.28.1).
- **Protezioni**: solo sulle 1st, e le mette solo chi cede la propria pick la prima volta («protetta 1-4»: nel builder delle trade il bottone 🛡 Protezioni nel riepilogo, nel testo `1st round pick 2028 by SQUADRA protetta 1-4`). Al draft conta la posizione dopo le penalità: se cade nella protezione la pick resta a chi la cedeva (anche se è passata di mano più volte) e la protezione finisce lì.

## Cambio di stagione: contratti finiti, rookie e RFA

Quando inizia la fase dei rinnovi parte la stagione nuova e tutti i contratti scalano di un anno: un 10x3 diventa 10x2, un 10x1 diventa **10x0**.

**Un x0 è un contratto finito.** Il giocatore resta nella tua squadra fino all'inizio della free agency, ma **non pesa né sul cap né sugli slot**. Lo vedi nel roster con la durata a 0. Nel frattempo puoi:

- dichiararlo RFA (vedi sotto);
- scambiarlo: per esempio lo cedi a una squadra che vuole dichiararlo RFA lei;
- lasciarlo andare: all'inizio della free agency scade da solo e torna free agent.

**La rookie scale la aggiorna il bot.** Al II e al IV anno l'importo passa a quello della tabella (per esempio la pick 1 va da 12 a 13), a meno che il giocatore non abbia già una Doncic più alta. Alla fine del IV anno il bot applica la Doncic, se spetta, e il contratto diventa un x0 normale: da lì si rinnova come tutti gli altri.

### Rinnovare un rookie a fine II anno

`/rinnovo_rookie` (o 🔁 Rinnovi rookie nel menu). Il bot ti propone già il contratto per il III e il IV anno, x2:

- l'importo della rookie scale del III anno;
- oppure la **Doncic**, se è più alta.

La Doncic si calcola sulla fantamedia migliore delle ultime due stagioni, presa per difetto (24,99 conta 24):

- da 20 a 24: 12 + 0,6 per ogni punto sopra 20;
- da 25 in su: 15 + 0,4 per ogni punto sopra 25;
- il risultato si arrotonda per eccesso.

Esempio: fantamedia 24,95 → conta 24 → 12 + 2,4 = 14,4 → **15**. Se la scala del III anno è 14, il rinnovo è 15x2.

I rinnovi dei rookie non hanno limite e non contano nei 2 rinnovi normali. Servono cap e uno slot liberi.

### Rinnovare un giocatore (¼ e ½)

`/rinnovo` (o 📝 Rinnovi nel menu), nella fase dei rinnovi. Ogni stagione hai **due rinnovi**: uno **da ¼** e uno **da ½**. Li usi in qualsiasi ordine, ognuno su un giocatore a tua scelta; quelli che non usi si perdono, non passano all'anno dopo e non si cedono.

**Chi si può rinnovare:**

- un giocatore con il contratto **appena diventato x1** con il cambio di stagione (anche se ti è arrivato con una trade);
- un **ex rookie uscito dal IV anno** (x0): si parte dal contratto che gli ha dato il bot, già con la Doncic se spettava. Conta come uno dei due rinnovi.

**Il nuovo contratto:**

- da ¼: vecchio stipendio + ¼, arrotondato per eccesso; da ½: vecchio stipendio + ½, per eccesso;
- **mai sotto il minimo della tabella** per la fantamedia della stagione appena finita;
- durata **x2 o x3**, a tua scelta; da 35M solo x3.

Esempio: 11x1 con fantamedia 27, minimo 15. Da ¼: 11 + ¼ = 13,75 → 14, sotto il minimo, quindi **15**. Da ½: 11 + ½ = 16,5 → **17**.

Il bot ti mostra l'anteprima di tutti e due, con il cap dopo il rinnovo. Tocchi il rinnovo e la durata e il bot ti fa la **simulazione** (contratto prima e dopo, fino a quale stagione, cap prima e dopo): niente è ancora fatto finché non tocchi ✅ Conferma. Da lì il contratto nuovo **vale da subito**, al posto di quello di questa stagione, e sul canale principale esce l'annuncio.

Non sei obbligato a usarli tutti e due, né a farli insieme: puoi farne uno solo, oppure uno oggi e l'altro un altro giorno, finché dura la fase dei rinnovi.

- **Cap**: sopra 150M il bot ti avvisa (va rientrato entro l'inizio della regular season); sopra 165M non si può.
- Un ex rookie x0 rinnovato torna a occupare uno slot: serve uno slot libero.
- **Ripensamenti**: entro 24 ore da 📝 Rinnovi tocchi ↩️ Annulla: torna il contratto di prima e quel rinnovo è di nuovo libero (anche per un altro giocatore).

**Prima dell'offseason**: `/prospetto_rinnovi` (o 🔮 Prospetto rinnovi nel menu, dalla regular season ai rinnovi) ti fa vedere in un'immagine chi potrai rinnovare e quanto verrebbe col ¼ e col ½, con la Doncic d'ufficio per i rookie che escono dal IV anno; `/prospetto_rinnovi SQUADRA` per un'altra squadra. In regular season è una stima con le fantamedie di oggi (nelle prime 10 giornate ancora poco affidabili); nelle fasi tra draft e ruoli escono solo i rinnovabili, senza importi. Anche su loucabot.

Chi non rinnovi resta com'è: un x1 gioca l'ultimo anno, un x0 lo puoi dichiarare RFA o scade all'inizio della free agency.

### Dichiarare l'RFA

`/dichiara_rfa` (o 🔒 Dichiara RFA nel menu), dalla fase dei rinnovi fino all'inizio delle aste RFA (quindi anche nel draft). Puoi scegliere **un solo** giocatore tra i tuoi contratti finiti (x0); fino a quel momento lo cambi o lo togli quante volte vuoi. Sul canale principale un messaggio unico, aggiornato dal bot, mostra gli RFA dichiarati di tutte le squadre.

- L'RFA **pesa sul cap** con il suo vecchio contratto, ma **non occupa uno slot**.
- Nella fase RFA il bot delle aste apre da solo la sua asta. Alla fine puoi pareggiare l'offerta vincente.
- **Scambiarlo prima delle aste RFA** (rinnovi e draft): perde la dichiarazione. Chi lo riceve ha un x0 qualsiasi, che non pesa sul cap; tu puoi dichiarare un altro RFA con `/dichiara_rfa`. Il riepilogo della trade te lo ricorda.
- **Scambiarlo con le aste aperte** (dalla fase RFA): la dichiarazione segue il giocatore e chi lo riceve decide sul pareggio. Si può solo se dopo la trade ogni squadra ha al massimo un RFA: RFA contro RFA, oppure verso una squadra che non ne ha dichiarati (anche insieme ad altri giocatori o pick).

---

## 10-day contract

In regular season, prima della chiusura della free agency, puoi prendere **un free agent per 10 giorni**, senza asta. **Una volta a stagione.**

- Non pesa sul cap e non occupa uno slot.
- Si chiede solo se nel ruolo da coprire **non hai nessun giocatore disponibile** (OUT o fuori dalle rotazioni). Decidono gli admin.
- Dura 10 giorni dall'ora della firma, ma decade solo **all'ufficialità (convalida) dell'ultima giornata in cui era in squadra**: chi inizia una giornata con te la finisce con te, e resta tuo finché quella giornata non è convalidata.
- Ogni free agent può essere firmato con un 10-day al massimo da **due squadre** a stagione.
- Alla scadenza torna free agent: per riprenderlo serve un'asta normale.
- Non si taglia, non si scambia e non va in DPE.

Come si chiede: menu → ⏱ 10-day → ✍️ e scrivi il nome (oppure `/firma_10day NOME`; `/firma_10day` da solo manda le regole con lo stesso bottone ✍️: il nome va scritto **dopo aver toccato ✍️**, non basta scriverlo sotto il messaggio), poi scegli il giocatore e il ruolo che deve coprire. Il bot ti mostra i tuoi giocatori in quel ruolo con lo status ESPN, poi manda la richiesta agli admin. Quando approvano lo trovi nel roster (in fondo, sotto una riga più spessa, in verde petrolio, con la scadenza nella legenda), nel foglio Roster (sotto, riga 10-DAY) e su IPanchinari, dove lo puoi schierare come gli altri.

---

## Decadimento: il contratto si chiude senza contare come taglio

`/decadimento` (o menu → Decadimento), poi scegli il giocatore e il motivo. Decidono gli admin.

**Si è ritirato, o è andato a giocare in un altro campionato.** Il contratto si chiude. In più smettono di pesare anche le vecchie spalmature: se l'avevi tagliato in passato, i soldi che ti restavano sul cap per lui spariscono. Questo vale per tutte le squadre che l'avevano tagliato.

**Cam Thomas exception.** Il giocatore è stato tagliato in NBA ed è senza squadra da almeno un mese, con il mercato NBA aperto. Il contratto decade gratis, ma le spalmature che avevi già restano. Gli admin verificano le condizioni quando arriva la tua richiesta. Per i giocatori rimasti senza squadra tra una stagione e l'altra, il contratto può decadere solo 10 giorni dopo l'inizio della stagione. **Se lo riprendi entro un anno dal decadimento**, che sia rifirmandolo in FA o **riottenendolo via trade**, ti costa almeno il contratto di allora: il massimo tra il vecchio e quello che ha. Per esempio, se l'avevi fatto decadere a 10M e un'altra squadra lo firma a 4M, da quella squadra vale 4M; se torna da te con una trade, da te vale 10M, e il bot lo conta così nel cap, nel roster e nei controlli della trade, che lo segnala (v7.29.3). Se poi va da un'altra squadra, torna a 4M.

Se poi lo rifirmi entro un anno devi dargli **almeno il contratto che aveva prima**. Esempio: era un 15x2, lo fai decadere a novembre e a febbraio firma con un'altra squadra NBA. Se lo vuoi riprendere all'asta, non puoi offrire meno di 15.

---

## Ruoli

Ogni giocatore in rosa ha un ruolo: PG, SG, SF, PF o C, sempre scelto tra le sue **posizioni eleggibili** su Yahoo. Il roster deve avere sempre almeno **4 guardie** (PG/SG), **4 ali** (SF/PF) e **2 centri**.

### A inizio stagione: la dichiarazione

Nella fase *offseason-ruoli* scrivi `/dichiarazione_ruoli` (o 🎽 nel menu). Ogni stagione si riparte da zero. Ci sono due modi per farla.

**Coi bottoni.** Tocchi un giocatore e scegli il ruolo. Chi ha una sola posizione è già a posto (🔒).

**Col testo.** Premi 📥 Importa da testo e mandi un messaggio con una riga per giocatore:

```
LeBron SF
Curry PG
Jokic C
```

Basta nome o cognome. Se un nome è dubbio il bot ti chiede conferma, e ti dice chi hai dimenticato.

Le scelte restano in bozza finché non premi **✅ Conferma**. Puoi anche confermarne una parte e finire dopo, purché entro la deadline. Il giorno prima, se non hai finito, ti arriva un promemoria.

### Giocatori nuovi durante la stagione

**Dall'asta.** Il bot aste ti chiede prima gli anni e poi il ruolo.

**Da trade, firma registrata da un admin o attivazione diritti.** Ti arriva un messaggio privato con i bottoni dei ruoli possibili; lo ritrovi anche nel menu, in 🎽 Ruoli da dichiarare.

- Hai **48 ore**. Dopo, il ruolo viene estratto a caso tra quelli possibili (🎲).
- Dopo una **trade** sul canale c'è un messaggio solo con i ruoli di tutti i giocatori della trade, che si aggiorna man mano: chi è ancora da dichiarare (⏳ e fino a quando), chi è stato dichiarato, chi ha avuto il ruolo in automatico (una sola posizione, regola dei 60 giorni) e chi è stato estratto. Per le firme resta un annuncio per giocatore.
- Se il giocatore ha una sola posizione eleggibile, il ruolo è automatico e non c'è niente da fare.
- Se riprendi un giocatore che avevi negli ultimi **60 giorni**, torna col suo vecchio ruolo.
- Il ruolo non viaggia con il giocatore: chi lo riceve in trade dichiara il suo.

### Cambiare ruolo (regular season e playoff)

`/cambio_ruolo` (o 🔁 nel menu), poi giocatore e nuovo ruolo. Il bot ti mostra solo i tipi di cambio che puoi usare in quel momento:

- **Ordinario.** Al massimo 2 a stagione; il contatore è su `/roster`.
- **Erminio.** Gratuito, quando Yahoo ha aggiunto quella posizione al giocatore negli ultimi 14 giorni (lo vedi segnato con ✨). Quando c'è, l'ordinario non viene proposto, così non lo sprechi.
- **Saedro (10 giorni).** Cambio temporaneo, una volta a stagione, quando in un ruolo non hai nessuno disponibile. Lo approvano gli admin; dopo 10 giorni il giocatore torna da solo nel ruolo di prima.
- **🏥 Extra DPE.** Gratuito, uno per ogni DPE approvata dopo la deadline, verso il ruolo dell'infortunato.
- **🏅 Cambio Cup.** Il premio della Quasi NBA Cup (`/quasi_cup`): uno, per il resto della stagione, solo per la squadra che l'ha vinta, verso qualsiasi ruolo eleggibile. Non conta tra gli ordinari.

Esempio: Yahoo ieri ha aggiunto "C" a un tuo PF. Apri `/cambio_ruolo`, scegli il giocatore e vedi l'opzione ✨ Erminio verso C, gratis.

I cambi che ti lascerebbero sotto i minimi (4 G, 4 F, 2 C) vengono bloccati. Ogni cambio viene annunciato sul canale.

---

## Penalità

Gli admin possono dare una penalità alla squadra (panchina in ritardo, formazioni sbagliate e così via): arriva sul canale principale e ti arriva un messaggio con la motivazione. Si sommano nella stagione e ripartono da zero con quella nuova. `/penalita` (o /menu → ⚠️ Penalità) mostra quelle della tua squadra, `/penalita SQUADRA` quelle di un'altra (qui in privato; anche su loucabot, nei gruppi).

## Il registro della tua squadra

**`/registro`** ti manda un file con tutto quello che è stato fatto sulla tua squadra, in tutti i bot (questo, aste, loucabot, IPanchinari): chi, quando, cosa, com'era prima e com'è dopo. Ci sono le tue operazioni e quelle degli admin sulla tua squadra (una trade compare per tutte le squadre coinvolte). Puoi restringere: `/registro 7` (ultimi 7 giorni), `/registro taglio`, `/registro LeBron`, `/registro aste`; dalla v7.13.0 anche coi filtri come `/giocatori` (`dal:01/11`, `-sistema`, `bot:aste,loucabot`, `taglio | trade`): `/registro aiuto` per l'elenco. Le azioni prima di questa funzione non ci sono.

## In breve

| Voglio… | Comando |
|---|---|
| vedere la mia squadra | `/roster`, `/assets` |
| vedere cosa è cambiato | `/team_diff` |
| di chi è una pick, tutte le pick | `/pick`, `/pick_lega` |
| un giocatore, gli infortunati, il calendario, il rendimento (anche qui, in privato) | `/player`, `/status`, `/status_player`, `/top_quintetto`, `/calendario`, `/rendimento`, `/rendimento_carriera`, `/confronto`, `/confronto_carriera`, `/giocatori`, `/giocatori_build` |
| fare una trade | `/build_trade` o `/import_trade` |
| vedere le mie trade | `/my_trades` |
| tagliare | menu → Tagli (`/taglia`) |
| chiedere una DPE | `/dpe` |
| attivare un rookie | `/attiva_diritti` |
| rinnovare un giocatore all'ultimo anno (¼ e ½) | `/rinnovo` |
| vedere i rinnovi della prossima offseason | `/prospetto_rinnovi` |
| rinnovare un rookie a fine II anno | `/rinnovo_rookie` |
| dichiarare l'RFA | `/dichiara_rfa` |
| chiudere un contratto (ritiro, altra lega, Cam Thomas) | `/decadimento` |
| prendere un free agent per 10 giorni | `/firma_10day` |
| dichiarare o cambiare ruoli | `/dichiarazione_ruoli`, `/cambio_ruolo` |
| la Quasi NBA Cup: qualificazione e tabellone | `/quasi_cup` |
| il tabellone dei playoff (prima: se finisse oggi) | in loucabot |
| seguire dei giocatori, avvisi e report della notte | `/watch`, `/unwatch`, `/watchlist`, `/watch_soglia` |
| vedere chi ha fatto cosa sulla mia squadra | `/registro` |
| uscire da un'operazione bloccata | `/annulla` |
| ricevere questa guida | `/guida` |

**Nomi dei giocatori.** Dove scrivi il nome di un giocatore puoi metterlo in qualsiasi ordine («Clowney Noah» o «Noah Clowney»), senza accenti e con qualche errore di battitura: il bot propone il più simile.

## Da dove vengono i dati

- **ESPN** (le pagine pubbliche delle partite NBA): calendario e risultati NBA, i **tabellini** da cui il bot calcola i fantapunti (anche quelli live), la lista degli **infortunati**, la squadra NBA di ogni giocatore e le foto. I tabellini si ricontrollano alle 11:05 e alle 20 del giorno dopo: fino ad allora possono cambiare.
- **Basketball-Reference**: le statistiche della stagione di ogni giocatore (medie a partita), aggiornate ogni giorno alle 12. Da lì la **fantamedia** del roster, della lista dei free agent e del foglio Roster.
- **Yahoo**: la lega dove si schierano i quintetti (per il regolamento fa fede Yahoo) e le **posizioni eleggibili** dei giocatori, che decidono i ruoli.
- Tutto il resto (contratti, trade, aste, panchine, risultati, classifica) è della lega e sta nel database dei bot.

## La mini app «Quasi Fanta»

> Per ora è in prova solo per alcuni tester. La guida completa: `fantabasket-miniapp/docs/guida_gm.md`.

Dalla v9.2.0 c'è anche la mini app, dal bottone del menu del suo bot: le stesse cose dei bot (le fa il bot, con le sue regole e conferme), toccando invece di scrivere. In basso **Home** (cosa fare adesso, il tuo live), **Squadra** (roster, cap e slot liberi, le altre squadre, la scheda di ogni giocatore con lo status degli ultimi 7 giorni), **Giornata** (quintetto e panchina), **Lega** (classifica: tocchi una squadra e si apre; playoff, draft, pick, Cup, altre classifiche, tutti i comandi), **Mercato** (la trade fino a 4 squadre) e **Giochi**. In alto **🔎** cerca i giocatori, **?** spiega la scheda dove sei; dalle tre barre My Team e l'aspetto (colore). Le immagini si ingrandiscono con due dita; 📲 le manda nella tua chat col bot.
