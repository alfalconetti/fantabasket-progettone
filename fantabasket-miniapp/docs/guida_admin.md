# Guida admin — mini app «Quasi Fanta»

Tutto quello che c'è nella guida GM vale anche per te. Qui le cose in più da admin. Come sempre, ogni azione la fa il bot
coi suoi controlli: dalla mini app non si scavalca niente, si tocca invece di scrivere.

---

## La veste

In alto a destra (toccando il tuo nome, «Tu e l'aspetto») scegli **da quale veste agire**: **GM** della tua squadra o
**Admin**. Cambia solo quello che vedi (le schede, le scorciatoie); i bot ti riconoscono sempre coi tuoi permessi veri.
Cambiare veste **ricarica la mini app** da zero: niente correzioni a metà della veste di prima.

Da Admin, in basso compare la scheda **🛠 Gestione**.

## Gestione

Le schede in alto (scorrono di lato): **Pannello**, **Quintetti**, **Yahoo**, **Calcolo**.

### Pannello

Le voci di `/admin_menu` per la fase di adesso (le dà il bot): ognuna apre il suo flusso nel foglio, coi bottoni e le
conferme del bot. Sotto le scorciatoie della giornata (quintetti, calcolo, stato, aggiorna punteggi, tabellini).

### Quintetti e panchine

Tutte le squadre della giornata: ✅ quintetto confermato, ✏️ modificato, 🪑 panchina mandata, ☑️ controllata su Yahoo,
🤖 «solo bot», e i problemi (fuori ruolo, Out…). Tocca una squadra:

- **🏀 Quintetto e panchina**: si apre la sua Giornata già in **correzione da admin** (sotto);
- **🔔 Avvisa il GM**: il promemoria della giornata solo a quella squadra (`/avvisa_squadra`);
- **☑️ Segna controllata** / **⬜ Togli il controllo** (a giornata chiusa);
- **⚔️ La sua partita**.

### Home di Gestione

La prima scheda di Gestione dice cosa c'è da fare adesso, dal più urgente: il **calcolo da convalidare**, **panchine e
quintetti** prima della scadenza (chi manca, chi ha problemi; **🔔 Avvisa chi manca** manda il promemoria a ognuno, dopo
una conferma), il **controllo Yahoo** della giornata chiusa (quante squadre sono segnate controllate: con tutte è fatto;
le «solo bot» non contano), i **dati da sistemare** (i controlli di `/report_dati`: tocca un controllo per la tabella e
il comando). Sotto, «da sapere» e quello che è **a posto**. La **✕** accanto a un controllo lo nasconde (su quel telefono) finché le
sue righe restano quelle: se cambiano torna; **mostrali** li rimette tutti. Le voci della fase e il resto sono nel **Pannello**.

### Trade da admin

In Gestione › **Trade** costruisci una trade tra squadre qualsiasi (fino a 4), con gli stessi controlli del Mercato; **Rivedi
e manda** la manda al bot come admin e la bozza torna con **✅ Ufficializza ora** (o **Manda per voto GM**). Puoi anche
incollare il testo di una trade (come `/import_trade`). In Home le **trade da approvare** hanno **Approva** e **Rifiuta**
(con la conferma); le altre richieste (DPE, cambio ruolo, decadimento, 10-day, accessi) si vedono con da quanti giorni
aspettano e si decidono dal messaggio nel gruppo admin.

### Correzione da admin

La squadra di un altro (scelta con lo switch 👁 in alto) in Giornata è **in sola lettura**, anche a giornata aperta:
niente cambi per sbaglio. **🛠 Correggi da admin** sblocca quintetto e panchina di quella squadra (per la giornata aperta,
o per quella in corso se è già iniziata): si mandano a nome tuo (`/quintetto_admin`, `/panchina_admin`), il GM riceve
l'avviso e va sul canale log. Se ci ripensi, **✖ Chiudi la correzione**: non manda niente e rimette tutto com'era. La
correzione si chiude anche cambiando squadra o veste, e rientrando in Giornata da un'altra scheda (da Gestione si apre
già sbloccata, perché lì la scegli tu). La tua squadra, se ne hai una, si modifica come da GM.

### Yahoo — il controllo veloce

Il controllo delle formazioni rispetto a Yahoo, una squadra alla volta, grande, coi 5 titolari congelati e le foto:

- **✅ Uguale a Yahoo**: la segna controllata e passa **subito** alla prossima da fare (il bottone del bot parte dietro, in
  fila: non aspetti);
- **✏️ Correggi**: tocchi il ruolo, scegli il giocatore o «🚫 Vuoto (0 punti)» (chi su Yahoo era fuori ruolo), poi
  **✅ Fatto, controllata**;
- **⏭ Salta**: la lasci per dopo;
- in alto le pastiglie di tutte le squadre (☑️ quelle fatte): tocchi e salti lì.

È lo stesso controllo di `/controllo_quintetto` (stessi bottoni): registro, canale log e avviso al GM come sempre. Finita la
fila la schermata si ricarica dal bot e ti avvisa se qualcosa non è stato segnato. A tutte controllate: 🎉 e il passaggio
al Calcolo.

### Calcolo e convalida

Le notti della giornata (da giocare, in corso, aperta, 🧊 congelata, tabellini mancanti) con **Ricontrolla**, **Congela**,
**Scongela**; la giornata con **Calcola**, **Ricalcola**, **Storico**, **Live**; i risultati e gli avvisi; **✅ Convalida**
(due tocchi: chiede «Sicuro?»). ◀ ▶ per le giornate prima e dopo.

## Penalità

`/penalita` (anche dal chip «Penalità» in Squadra) è uguale per tutti: le penalità di una squadra, da vedere. Per
assegnarle o revocarle c'è **`/penalita_admin`** (o pannello admin → ⚠️ Penalità).

## Cose da sapere

- Quello che cambia qualcosa finisce sul **canale log** del bot, segnato come fatto dalla mini app.
- I GM vedono quintetto e panchina **solo da vedere** a giornata iniziata: se qualcuno ti chiede di correggere, è la
  correzione da admin qui sopra.
- La mini app per ora è **solo per i tester** scelti da Luca (se un GM ti dice che non entra, è questo).
