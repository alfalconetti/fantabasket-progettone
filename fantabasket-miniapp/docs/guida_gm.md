# Guida GM — mini app «Quasi Fanta»

La mini app è la lega dentro Telegram, a schermate invece che a comandi. Fa le stesse cose dei bot (le fanno proprio i bot,
con le loro regole e le loro conferme), ma si tocca invece di scrivere, e alcune cose si vedono meglio: il live notte per
notte, la classifica che si apre, la trade a più squadre costruita a pezzi.

Non sostituisce i bot: tutto quello che c'è qui si può ancora fare in chat, e viceversa. Se qualcosa non torna, scrivi a
un admin come sempre.

> **Per ora è in prova**: la usano solo alcuni tester scelti da Luca. Se apri la mini app e vedi «la mini app per ora è
> in prova solo per alcuni tester», è questo: arriva presto per tutti.

---

## Aprirla

Apri la chat col bot **Quasi Fanta** e tocca il bottone accanto al campo del messaggio. Non serve scrivergli niente (agli
altri messaggi risponde solo col bottone). Entri con il tuo account Telegram: niente password.

Se la mini app dice «apri la mini app dal bot su Telegram», l'hai aperta da un link e non dal bottone. Se dopo un po'
un'azione risponde «firma di Telegram scaduta: riapri la mini app», chiudila e riaprila dal bottone: Telegram la firma di
nuovo a ogni apertura (vale 24 ore). Serve Telegram aggiornato almeno dall'autunno 2024.

## Com'è fatta

In alto, da sinistra:

- **‹** torna alla schermata di prima (anche il tasto Indietro del telefono fa lo stesso: chiude prima l'immagine o il
  foglio aperto, poi torna indietro; dalla Home chiude la mini app);
- **☰** il pannello da sinistra: **My Team** (nomi della squadra e palette dei colori), **Tu e l'aspetto** (il colore
  della mini app) e sotto **tutti i comandi** dei bot e la **cronologia** delle tue richieste;
- **🔎** cerca un giocatore;
- **?** l'aiuto della schermata dove sei;
- il tuo nome e la squadra: toccandoli scegli il colore.

In basso le schede: **Home**, **Squadra**, **Giornata**, **Lega**, **Mercato**, **Giochi**.

Ogni azione la fa il bot: tocchi, la richiesta va al bot, e la risposta (testo, immagini, bottoni) compare in un foglio dal
basso. Se il bot fa una domanda (per esempio «quanti anni?»), rispondi nel campo sotto la risposta e premi **Invia**;
**Chiudi** chiude il foglio. Sotto ogni immagine **📲 Manda nella mia chat di Telegram** te la manda in chat col bot.

## Home

La Home ti dice cosa fare **adesso**: prima della scadenza quintetto e panchina da mandare (con quanto manca), al draft
«Tocca a te» quando è il tuo turno, nelle altre fasi le scadenze in arrivo.

Durante la giornata c'è **il tuo live**, come `/partita`:

- sotto il punteggio due bottoni con le due squadre (quella in casa sempre a sinistra); si apre sulla tua;
- una riga per titolare e una colonna per ogni notte della giornata: i punti di quella notte, in **rosso** chi è in campo
  adesso (col quarto), «DNP» se non ha giocato, l'orario se deve ancora giocare;
- a destra i **punti effettivi**, quelli che contano davvero (con «media», «esce», «entra» per FADD e chi prende la media);
- **Panchina** si apre da sotto (quanti contano per i supplementari);
- tocchi un punteggio: `/prestazione` di quella notte; tocchi il giocatore: la sua scheda; tocchi il nome della squadra:
  la squadra.

Sotto, **tutte le altre partite** della giornata (anche in **Giornata**, sopra quintetto e panchina): toccane una e si apre
in un foglio, con in cima il **tabellone** (punteggio, record, bonus casa; il nome di una squadra apre la squadra), poi
**🎛️ Simula questa partita** se non è finita, poi la partita come il tuo live, sulla squadra di casa. Sotto il tabellone
**🖼 Immagine /partita** manda l'immagine della partita in chat col bot, come il comando.

Le trade che aspettano il tuo voto stanno in cima alla Home con cosa prevedono: **✅ Accetto** o **❌ Rifiuto** (ti
chiede conferma; col rifiuto il bot ti chiede se secco o con una nota), oppure **Rivedi** per vederla nel bot.

Senza live la Home segue `/partita` senza argomenti. A giornata calcolata c'è la tua partita (tabellone e notti) e sotto
la giornata (tocca per aprirla). Appena convalidata, sotto compaiono già la **prossima partita** (contro chi, coi record)
e la **prossima giornata**; la convalidata resta sopra fino al pomeriggio del primo giorno della nuova (di solito le 16),
poi resta solo la prossima.

La squadra che guardi si sceglie in alto (👁): vale per Home, Squadra, Giornata e Calendario e resta finché non tocchi
**↩ la mia** (con un'altra squadra la barra è colorata). È solo per guardare: i comandi partono sempre da te, e delle altre
squadre non vedi quintetto, panchina e cose da fare.

### 🎛️ Simula

Nel tuo live (e con 🎛️ accanto a ogni altra partita non finita) **Simula** apre una schermata sua: in alto il punteggio
simulato e l'esito («vince di 8,75», «dopo 1 supplementare»), sotto un cursore da 0 a 100 per ogni partita NBA che un
giocatore deve ancora giocare (parte dalla sua media; chi è in campo da quanto ha adesso). Muovi i cursori e il
risultato si ricalcola come nel calcolo vero: la media delle partite della giornata, i 5 titolari, il bonus casa, e se lo
scarto è sotto i 5 punti i panchinari in ordine. Una squadra alla volta, coi due bottoni in alto.

Quando in tutta la partita mancano **due** partite, c'è anche **Grafico**: verde dove vince la squadra da cui sei partito,
rosso dove perde; tocca o trascina il punto. Chi ha già giocato non si tocca; panchina e FADD restano come sono adesso nel
live; rettifiche e decisioni degli admin non si vedono.

## Squadra

Il roster per ruolo con le foto, e in grande **cap libero**, **slot liberi** e i ruoli (rossi se sfori il cap o hai il
roster pieno). Dal menu in alto guardi **anche le altre squadre** (il registro e i rinnovi solo della tua). Sotto: roster e
assets in immagine, pick, penalità, variazioni.

**✏️** accanto al nome della tua squadra: My Team, nomi e palette dei colori.

### La scheda di un giocatore

Si apre toccando un giocatore ovunque (Squadra, Giornata, il tuo live, la ricerca). In cima la sezione **Status**: gli
injury status degli ultimi 7 giorni, un rigo per ogni aggiornamento di ESPN (entra nella lista, cambia stato, cambia il
dettaglio o il rientro previsto, esce = disponibile), come `/status_player`. Sotto le statistiche (scheda, prestazione,
rendimento, carriera, confronti) e le azioni: in una trade, sue trade, segui, e per i tuoi taglia o attiva i diritti; per i
free agent **💰 Apri l'asta**, 10-day e, al draft, «Scelgo».

## Giornata

Toccando **Giornata N ▾** scegli la giornata da un elenco (quella di adesso in grassetto). Nella giornata di adesso in
cima **⚠️ Da sistemare** dice cosa manca o non va (ruoli vuoti, titolari che non giocano o sono Out, panchina non
mandata); sotto ci sono la tua partita e **Le altre partite**. In una giornata futura vedi la formazione di adesso con
gli stessi avvisi: il quintetto è uno solo, quindi se lo tocchi un avviso ti dice che lo cambi già per la giornata di
adesso.

In **Lega › Calendario**: **La squadra** (quella scelta in alto) con tutte le sue giornate, oppure **Tutta la lega**
giornata per giornata.

In cima **◀ Giornata N ▶** scorre tutte le giornate: quelle vecchie e future si vedono come in Home (la tua partita e
tutte le partite, che si toccano); **torna alla N** riporta a quintetto e panchina.

**Quintetto** (con le facce): tocca un ruolo e scegli chi gioca, poi **Salva e conferma**. **Panchina**: aggiungi i
panchinari, il nome è quello vero (se vuoi scegli un soprannome dalla tendina); per cambiare l'ordine trascina la maniglia
⠿ a sinistra, la ✕ a destra lo toglie; poi **Manda**. Il bot controlla tutto come in chat (avvisi per chi è Out, non gioca
o è anche titolare).

Come nel bot, nel quintetto puoi scegliere anche chi hai in panchina e viceversa (poi sistemi: chi resta in tutti e due
conta da titolare, e in panchina quel posto vale 0). Non per le squadre «solo bot»: lì fa fede il quintetto nel bot, quindi
un titolare non può stare in panchina e non compare nelle scelte.

Mandata la panchina, la vedi com'è con **✏️ Modifica la panchina** sotto: niente cambi per sbaglio. Toccandolo si torna a
modificarla (**Rimanda la panchina**, oppure **Lascia com'era**).

A giornata iniziata quintetto e panchina sono **solo da vedere**: per cambiarli serve un admin. Sopra ci sono il live e le
partite della giornata.

## Lega

- **Classifica**: tutta la lega, la tua evidenziata; tocca una squadra e si apre in Squadra;
- **Conference**: la classifica divisa per conference, con la posizione nella generale;
- **Playoff**, **Draft**, **Pick**, **Cup**: l'immagine del bot direttamente nella pagina, con le scorciatoie (scenari,
  secondo giro, le tue pick…); al draft la tua scelta si scrive qui;
- **Altro**: top giocatori, top quintetto, fortuna del calendario, calendario, genealogia dei GM, top di sempre.

**I comandi con argomenti** (top quintetto di una squadra, top 1–50 o solo i firmati, top di sempre di un anno, il
calendario di un'altra squadra, la notte, pick e draft di un anno…) prima ti fanno scegliere: si apre un foglio con la
squadra (la tua già scelta), la giornata, l'anno, quanti; sotto il comando che parte, e un campo per scriverli a mano.
Le scorciatoie della Home che parlano della tua squadra partono subito.

## Mercato

- In cima **🔨 Aste live**: le aste in corso con chi guida, l'offerta e quanto manca. Toccala e si apre la schermata
  delle aste, in tre schede: **Free agency**, **RFA**, **Le mie** (seguite o dove hai offerto). Per ogni asta l'offerta
  (importo × anni), chi guida e quante offerte, il conto alla rovescia (in rosso nell'ultima ora), «stai vincendo» o
  «superato»; **💰 Rilancia** apre l'offerta del bot aste (con le sue conferme di cap e slot), **👀 Segui** la segue.
  Nelle RFA c'è chi ha il diritto di pareggio e quanto era il vecchio contratto; quando l'asta finisce e tocca a te,
  la carta mostra **✋ Pareggia** e **Lascialo andare**, col tempo che resta. Si aggiorna da sola;
- **💰 Apri un'asta**: scrivi nome o cognome, anche senza accenti («saric», «vucev», «nurkic») e scegli dalla tendina
  (ruolo, squadra NBA, media); il bottone apre l'asta per quel giocatore (`/nuova_fa` del bot aste); sotto i free
  agent, quelle che segui, il tuo cap;
- **📜 Attiva diritti**, **✂️ Taglia**, **📝 10-day**, **🏥 DPE** (quelle chiuse nella fase lo dicono sotto);
- **Nuova trade, fino a 4 squadre**: scegli le squadre, poi per ogni pezzo «→ a chi»; cap, slot e problemi di tutte si
  aggiornano mentre la costruisci; alla fine la manda il bot, con le sue conferme;
- le tue trade, le bozze, trova una trade; **🔍** per cercare un giocatore.

## Giochi

Il saldo di QF Games, Higher or lower, Indovina, le classifiche; il **Totofantabasket** (1 o 2 per ogni partita, «a caso le
mancanti») e la **schedina** (tocchi le quote di partite e giocatori, il bot dice subito se va, la quota e la vincita, poi
la puntata). Si gioca prima che inizi la giornata.

## Cerca

La **🔎** in alto (e in Mercato): tutti i giocatori con i filtri di `/giocatori` — nome, ruolo, free agent, firmati,
diritti, rookie, seguiti, media, minuti, partite, ultime N, squadra NBA e del fantabasket. Tocchi un giocatore per la
scheda.

## Immagini

Tocca un'immagine per aprirla a tutto schermo: **due dita** o **doppio tocco** per ingrandire (doppio tocco di nuovo per
tornare intera), un dito per spostarti; ✕ o Indietro per chiudere.

## Cose da sapere

- **Le azioni sono del bot**: se una cosa non si può fare (fase sbagliata, cap, regole), il bot lo dice come in chat.
- **Sul canale log** del bot compare quello che cambia qualcosa, segnato come fatto dalla mini app.
- **Privacy**: la mini app vede solo quello che vedresti nei bot; l'accesso (con l'indirizzo IP) resta 90 giorni per
  sicurezza, poi si cancella.
- Le foto restano nella memoria del telefono una settimana, così la mini app è più veloce.
- Il colore scelto resta su quel telefono.
