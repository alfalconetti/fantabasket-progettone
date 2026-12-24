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

- **🏀 Quintetto e panchina**: si apre la sua Giornata; a giornata iniziata in **correzione da admin** (sotto);
- **🔔 Avvisa il GM**: il promemoria della giornata solo a quella squadra (`/avvisa_squadra`);
- **☑️ Segna controllata** / **⬜ Togli il controllo** (a giornata chiusa);
- **⚔️ La sua partita**.

### Correzione da admin

In Giornata, a giornata in corso, **🛠 Correggi da admin** sblocca quintetto e panchina di quella squadra per la giornata
in corso: si mandano a nome tuo (`/quintetto_admin`, `/panchina_admin`), il GM riceve l'avviso e va sul canale log. Se ci
ripensi, **✖ Chiudi la correzione**: non manda niente e rimette tutto com'era. Anche cambiando veste la correzione si
chiude.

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
