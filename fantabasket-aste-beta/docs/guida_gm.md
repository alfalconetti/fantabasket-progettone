# Guida GM — bot aste

Qui si fanno le aste: free agent (FA) e restricted free agent (RFA). Roster, trade e tagli sono nel bot principale; calendario e punteggi in loucabot; panchine e quintetti in IPanchinari. Ognuno ha la sua guida (`/guida`).

**La prima volta** manda `/start` al bot in privato, altrimenti non può scriverti (e ti perdi le notifiche delle aste).

Il menu dei comandi (il tasto `/`) segue la fase. A mercato chiuso, per esempio, non vedi `/nuova_fa`. Se qualcosa non compare, probabilmente adesso non si può fare.

---

## Quanto posso spendere?

**`/me`** ti dà la tua situazione:

- **cap libero**, già al netto delle aste che stai vincendo in questo momento;
- **slot liberi** (massimo 15 giocatori);
- le **offerte** con cui sei in testa.

In offseason ti mostra anche come saresti messo col cap di regular season, e quanto pesa il tuo eventuale RFA.

Per vedere un'altra squadra: **`/team`** seguito dall'id, dal nome della squadra o del GM, anche solo l'inizio o con un errore di battitura: `/team team07`, `/team Rossi`, `/team buf`. È la stessa ricerca del roster nel bot principale. Senza niente ti mostra la tua. `/listteams` mostra cap e slot di tutti in una riga a testa.

Il bot fa sempre questi conti prima di accettare un'offerta. Se non hai cap o slot te lo dice subito e l'offerta non parte.

---

## Aprire un'asta

Due modi:

**Dalla lista.** `/lista_fa` mostra i free agent. Tocchi un nome e il bot ti chiede quanto offri. Il pallino 🟡 vuol dire che per quel giocatore c'è già un'asta aperta. Nella lista ci sono solo i free agent che hanno giocato in NBA quest'anno o l'anno prima, con le posizioni eleggibili tra parentesi accanto al nome, la fantamedia più recente (quella dell'anno prima ha l'anno tra parentesi) e le partite giocate su quelle della sua squadra NBA nella stessa stagione: «3/4 G» vuol dire 3 partite giocate sulle 4 che la sua squadra ha già finito (per l'anno prima, su 82). Quando almeno il 70% dei giocatori firmati nella lega ha giocato nella stagione in corso, la lista passa d'anno: restano solo quelli che hanno giocato quest'anno. In cima c'è scritto quanti free agent non compaiono. Per chiunque, anche chi non è nella lista, l'asta si apre con `/nuova_fa NOME`: sotto «Quanto offri?» trovi l'avviso con l'ultima stagione in cui ha giocato in NBA (o che non ci ha mai giocato) e la data dei dati di Basketball-Reference.

**Scrivendo il nome.** `/nuova_fa Jalen Williams`. Basta anche il cognome, e qualche errore di battitura viene perdonato (`/nuova_fa Currry` trova Curry). Se ci sono omonimi il bot ti fa scegliere.

L'offerta con cui apri è la prima offerta dell'asta, e da lì parte il timer di **18 ore**.

---

## Rilanciare

**`/offri`** elenca le aste aperte, ognuna con offerta attuale e tempo che manca (per esempio `3h` o `47min`). Tocchi quella che ti interessa e scrivi la cifra.

I bottoni non scadono: puoi usarli anche ore dopo. Se intanto l'asta è finita, il bot te lo dice.

**`/offerta asta 42 15`** fa la stessa cosa in un colpo solo: offre 15 sull'asta 42. È comodo con i **messaggi programmati** di Telegram. Scrivi il comando, tieni premuto invio, scegli "Programma messaggio" e il bot eseguirà l'offerta all'ora che hai deciso. Se in quel momento l'offerta non è valida, ti risponde col motivo.

Regole del rilancio:

- devi superare l'offerta attuale di almeno 1;
- non puoi rilanciare su te stesso;
- **ogni offerta fa ripartire il timer da 18 ore**;
- chi offre il **massimo consentito** (oggi 141M: 150 meno 1M per ognuno degli altri 9 giocatori del minimo di 10) chiude l'asta all'istante e se lo prende.

---

## Seguire le aste

Quando fai un'offerta inizi a seguire l'asta in automatico. Puoi seguirne altre:

- dal bottone 🔔 nel canale;
- con **`/watch`**, che ti mostra la lista (✅ = già seguita);
- con `/watch 42`.

Per ogni asta che segui ricevi un messaggio:

- a ogni rilancio;
- 15 minuti prima della fine;
- alla firma.

**`/watched`** elenca le aste che segui, con un link per offrire direttamente su quelle ancora aperte.

Per smettere di ricevere notifiche di un'asta: **`/silenzia 42`** (il comando lo trovi già pronto in ogni notifica).

---

## Ho vinto: la firma

Quando l'asta finisce e sei in testa, ti arriva un messaggio con i bottoni per scegliere gli **anni**. In regular season, dopo gli anni scegli anche il **ruolo** tra quelli eleggibili del giocatore.

Gli anni dipendono dalla cifra:

| Cifra | Anni |
|---|---|
| sotto 20M | 1, 2 o 3, scegli tu |
| da 20M a 34M | 2 o 3 |
| da 35M | 3, obbligatori |

Hai **48 ore**. Se non rispondi, il contratto viene firmato per **3 anni** come penale (e in regular season il ruolo viene estratto a caso). Nell'annuncio sul canale c'è scritto **⏰ Tempo scaduto**, così tutti sanno che anni e ruolo non li hai scelti tu. Lo stesso vale per le RFA: anni minimi assegnati d'ufficio, o pareggio non deciso dal proprietario entro il termine.

Finché non firmi, quel giocatore **conta già** sul tuo cap e sui tuoi slot, anche ad asta chiusa. Quindi non puoi usare quei soldi per un'altra asta nel frattempo.

---

## Le regole che il bot controlla da solo

**Regola dei 30 giorni.** Se un giocatore è stato tagliato e tu l'hai avuto in squadra negli ultimi 30 giorni, non puoi aprirgli l'asta né rilanciare. Esempio: lo tagli il 1° marzo, finisce in FA e tu vorresti riprenderlo a meno. Fino al 31 marzo non puoi.

**Cam Thomas exception.** Se hai fatto decadere un giocatore con la Cam Thomas exception, per un anno puoi riprenderlo solo ad almeno il contratto che aveva prima. Esempio: era 15 → la tua prima offerta (o il tuo rilancio) deve essere almeno 15.

**DPE.** Un giocatore con la DPE pesa sul tuo cap con lo stipendio ridotto, e il bot conta quello.

**Il tuo RFA.** Occupa cap ma **non** uno slot, finché la sua asta non è finita. E non puoi fare offerte sul tuo stesso RFA.

**I contratti finiti (x0).** Dalla fase dei rinnovi all'inizio della free agency i giocatori col contratto finito restano nella tua squadra, ma non pesano né sul cap né sugli slot. L'unico che pesa è quello che hai dichiarato RFA (sul cap).

---

## Le aste RFA (offseason)

Nella fase dei rinnovi ogni squadra può dichiarare RFA **un** suo giocatore col contratto finito: si fa nel bot principale, dal menu (🔒 Dichiara RFA). Quando inizia la fase RFA, questo bot apre da solo l'asta di ogni giocatore dichiarato (entro qualche minuto) e il proprietario la segue in automatico. Gli altri fanno offerte; alla fine il proprietario decide se **pareggiare** e tenerselo, o lasciarlo andare.

Se un RFA viene scambiato mentre la sua asta è aperta, i diritti passano a chi lo riceve: sarà lui a decidere sul pareggio.

### Se vinci l'asta di un RFA altrui

Scegli gli anni come in FA, ma hai solo **12 ore**. Se non rispondi ti vengono dati gli anni minimi per la cifra:

- 1 anno sotto i 20M;
- 2 anni da 20M;
- 3 anni da 35M.

Da 35M in su gli anni sono 3 per forza, quindi non ti viene chiesto niente.

Poi aspetti: il proprietario ha **24 ore dalla fine dell'asta** per decidere se pareggiare.

### Se il RFA è tuo

Alla fine dell'asta ti arriva l'offerta vincente con la scadenza esatta per decidere. Quando il vincitore ha scelto gli anni ricevi tutti i dettagli e i bottoni per pareggiare o lasciarlo andare.

**Quanto devi offrire per pareggiare** dipende da quanto guadagnava prima:

- **vecchio contratto fino a 20M:** pareggi la cifra offerta, qualunque sia;
- **vecchio contratto da 21M a 34M:** devi offrire almeno **1/3** del vecchio contratto, anche se l'offerta vincente è più bassa;
- **vecchio contratto da 35M:** devi offrire almeno **la metà** del vecchio contratto.

Esempio: il tuo RFA prendeva 30M e l'asta si chiude a 6M. Un terzo di 30 è 10, quindi per tenerlo devi dargli **almeno 10M**. Visto che stai sopra l'offerta "per obbligo", gli anni li scegli tu.

Se invece l'asta si chiude a 14M (sopra la soglia di 10), pareggi a 14M e devi dargli **almeno gli stessi anni** del vincitore.

**Nessuno ha offerto?** Puoi firmarlo tu con le stesse soglie, oppure lasciarlo andare in free agency.

### Decidere in anticipo (facoltativo)

Se non vuoi aspettare che il vincitore scelga gli anni, puoi impostare la tua decisione subito dopo la fine dell'asta:

- **⚡ Pre-pareggio ≤N anni.** Pareggi in automatico se il vincitore sceglie al massimo N anni.
- **❌ Rifiuto assoluto.** Lo lasci andare comunque.
- **❌ Rifiuto se >N anni.** Lo lasci andare solo se il vincitore sceglie più di N anni.

Si possono combinare. Esempio: "pareggio se ≤2 anni" più "rifiuto se >2 anni" copre tutti i casi, e non devi più fare niente. Il bot blocca le combinazioni contraddittorie (pareggio e rifiuto assoluto insieme, oppure pareggio ≤2 con rifiuto >1, che si sovrappongono sui 2 anni).

Puoi cambiare idea finché il vincitore non ha scelto gli anni.

---

## Emergenze

**`/autocap 10`** e **`/autoslot 1`** servono quando ti manca cap o uno slot per una cosa già successa che il bot non vede ancora. Esempio: una trade approvata di notte con gli admin che dormono. Il cap o lo slot ti vengono dati subito, valgono **48 ore** (il tempo che la trade venga registrata), e gli admin ricevono la segnalazione per controllare.

Usali solo se serve davvero: le dichiarazioni false si pagano con una penalità.

Se il bot sembra bloccato ad aspettare una tua risposta: **`/annulla`**.

---

## In breve

| Voglio… | Comando |
|---|---|
| sapere quanto posso spendere | `/me` |
| vedere un'altra squadra | `/team team07`, `/team Rossi` |
| vedere i free agent | `/lista_fa` |
| aprire un'asta | `/nuova_fa Nome` |
| rilanciare | `/offri` oppure `/offerta asta 42 15` |
| seguire o smettere di seguire | `/watch`, `/watched`, `/silenzia 42` |
| ricevere questa guida | `/guida` |

**Nomi dei giocatori.** Dove scrivi il nome di un giocatore puoi metterlo in qualsiasi ordine («Clowney Noah» o «Noah Clowney»), senza accenti e con qualche errore di battitura: il bot propone il più simile.

## Da dove vengono i dati

- **ESPN** (le pagine pubbliche delle partite NBA): calendario e risultati NBA, i **tabellini** da cui il bot calcola i fantapunti (anche quelli live), la lista degli **infortunati**, la squadra NBA di ogni giocatore e le foto. I tabellini si ricontrollano alle 11:05 e alle 20 del giorno dopo: fino ad allora possono cambiare.
- **Basketball-Reference**: le statistiche della stagione di ogni giocatore (medie a partita), aggiornate ogni giorno alle 12. Da lì la **fantamedia** del roster, della lista dei free agent e del foglio Roster.
- **Yahoo**: la lega dove si schierano i quintetti (per il regolamento fa fede Yahoo) e le **posizioni eleggibili** dei giocatori, che decidono i ruoli.
- Tutto il resto (contratti, trade, aste, panchine, risultati, classifica) è della lega e sta nel database dei bot.

## Dalla mini app

Nella mini app «Quasi Fanta» (per ora solo per alcuni tester), scheda **Mercato**, in cima c'è **💰 Aste dei free agent**:
scrivi il nome e **Apri l'asta** (è `/nuova_fa`); sotto le aste aperte da offrire (`/offri`), i free agent (`/lista_fa`),
quelle che segui (`/watched`) e il tuo cap (`/me`). Nella scheda di un free agent c'è anche **💰 Apri l'asta**. Le fa
sempre questo bot, con le sue regole; le risposte e i bottoni compaiono nella mini app.
