# Guida GM — IPanchinari

IPanchinari è il bot delle panchine e dei quintetti. Si usa in **chat privata**: scrivigli `/start` una volta, così può mandarti i promemoria.

Se un admin cambia il tuo quintetto, la formazione di una giornata o la tua panchina, **ti arriva un messaggio in privato** con chi l'ha fatto e cosa ha cambiato.

In breve: **la panchina è obbligatoria** (sempre 5 giocatori, mai meno). **Il quintetto nel bot no**: per il regolamento fa fede Yahoo, e tenerlo aggiornato qui è un favore che fai agli admin.

**Se hai scelto di usare solo i bot** (niente più Yahoo), chiedilo a un admin: la tua squadra diventa «solo bot» 🤖 e per te **fa fede il quintetto qui nel bot**, quindi tienilo sempre aggiornato. I messaggi del bot te lo ricordano. Per lo stesso motivo **i titolari del tuo quintetto non possono andare in panchina** (dalla v44): nel builder non compaiono (il bot ti dice quali sono), e se nel messaggio della panchina ne scrivi uno il bot non la pubblica finché non lo cambi o aggiorni il quintetto con /quintetto. Si può tornare indietro quando vuoi.

---

## La panchina

Mandala al bot **come l'hai sempre scritta**: un panchinaro per riga, in ordine, soprannomi compresi. **Sempre 5 giocatori, mai meno**: con meno righe il bot non la prende. Se vuoi un titolo, mettilo sopra e lascia una riga vuota:

```
No Buffalo Brownies

Ja the sniper Morant
Dominik Arcade Boy Barlow
Walter White Clayton jr
Nique il califfo Clifford
Kevon the champ Looney
```

Il bot ti risponde con l'anteprima: accanto a ogni riga il giocatore che ha capito.

- Se una riga non l'ha capita (❓), sotto l'anteprima trovi già i bottoni con i giocatori possibili per quella riga ("2: Jalen Williams", "2: Jalen Brunson"): un tocco e la riga è a posto. Se non c'è quello giusto, "📋 altri" ti mostra tutta la rosa. La volta dopo quel soprannome lo riconosce da solo.
- Se ha capito male, tocca ✏️ e il numero della riga per correggerla.
- Quando è tutto giusto tocca **✅ Pubblica**: sul canale Panchinari escono **le tue righe come le hai scritte** (e il titolo), senza i nomi veri. In fondo al messaggio c'è chi l'ha inserita (GM, o quale admin) e il giorno e l'ora dell'ultima modifica.

La panchina vale per **la prossima giornata**, quella la cui scadenza (la prima partita NBA) non è ancora passata. Fino alla scadenza puoi rimandarla quante volte vuoi: vale l'ultima, e sul canale il bot modifica il messaggio della tua panchina (in fondo "🔁 ultima modifica" con l'ora) invece di mandarne uno nuovo.

**Durante una giornata in corso il bot non accetta panchine**: dalla scadenza fino alle 6 di mattina del giorno in cui comincia la giornata successiva ti risponde che c'è una giornata in corso. Da lì in poi mandi quella della giornata nuova. Per correggere la panchina della giornata in corso scrivi a un admin.

Il bot non prende una panchina con **righe duplicate** (la stessa riga scritta due volte, anche con maiuscole diverse): ogni panchinaro va scritto in modo diverso. Non pubblica se i giocatori non sono 5, se uno non è della tua squadra, se c'è due volte o se la scadenza è passata (anche mentre stavi confermando). Se un panchinaro risulta titolare nel quintetto del bot, te lo segnala ma pubblica lo stesso: per il quintetto fa fede Yahoo, quindi puoi aggiornarlo con `/quintetto` (non sei obbligato: è un favore agli admin) oppure lasciare che se ne occupi un admin.

**Coi bottoni.** Se preferisci, `/build_panchina`: scegli i panchinari uno alla volta, in ordine. Ti propone solo i giocatori della tua squadra che non sono nel quintetto e non hai già scelto (i titolari, segnati ⭐, solo se non ne restano abbastanza); ↩️ toglie l'ultimo. Al quinto passa da solo all'anteprima con Pubblica. Sul canale escono i nomi dei giocatori, a meno che non usi la CAI mode.

Accanto a ogni giocatore, nei bottoni del builder, di /edit e del quintetto, c'è la sua **media fantapunti** della stagione (0 se non ha ancora giocato).

**Modificarla: /edit.** Riapre la panchina che hai già mandato per la prossima giornata, una riga per giocatore:

- tocca il **giocatore** per cambiargli il soprannome (scrivilo in chat; ♻️ torna al nome vero);
- ⬆️ ⬇️ lo spostano di un posto;
- 🔄 lo cambia: con un altro **già in panchina** i due si scambiano il posto, ognuno col suo soprannome; con uno **che non è in panchina** quello entra al suo posto, col suo nome (poi se vuoi gli dai un soprannome).

Il titolo resta quello di prima. ✅ Pubblica aggiorna il messaggio sul canale. Anche dall'anteprima di una panchina nuova c'è 🛠 per fare lo stesso. Come sempre, fino alla scadenza.

**😎 CAI mode.** Nell'anteprima del builder c'è il bottone 😎 CAI mode: il bot ti chiede il titolo e poi il soprannome di ogni panchinaro, uno alla volta. Scrivili come messaggio; ⏭️ Salta lascia quello che c'è, ✅ Fine torna subito all'anteprima. Sul canale escono titolo e soprannomi, e il bot se li ricorda anche per quando mandi la panchina come messaggio. Se a metà ci ripensi e mandi una panchina intera come messaggio, vale quella.

**Infortunati.** Nei bottoni del builder, nella scelta del quintetto, nell'anteprima e nel promemoria accanto a ogni giocatore c'è il suo stato sulla lista infortunati di ESPN (🔴 Out, 🟠 Doubtful, 🟡 Questionable o Day-To-Day, 🟢 Probable; niente se è sano), con l'ora dell'ultimo aggiornamento (ogni 4 ore, mezz'ora prima della prima partita del giorno e, la prima sera di ogni giornata, ogni mezz'ora dalle 19 alla prima partita). È solo un aiuto: per il calcolo valgono le regole del regolamento.

**Avvisi dell'injury report.** Quando ESPN cambia lo stato di un giocatore della tua squadra (per esempio 🟢 Probable → 🔴 Out, oppure esce dalla lista ed è di nuovo disponibile) il bot te lo scrive in privato, col dettaglio di ESPN e, se è nel tuo quintetto, il ruolo. Vale per tutti i giocatori della rosa, schierati o no, a qualsiasi ora. **`/toggle_injures`** li spegne; riscrivilo per riaccenderli. Perché arrivino devi aver avviato il bot in privato almeno una volta.

`/panchina` ti mostra la panchina che hai mandato, coi nomi veri.

**I soprannomi.** Ogni riga che confermi diventa un soprannome che il bot riconosce da solo la volta dopo. `/soprannomi` te li mostra, giocatore per giocatore; con 🗑 cancelli quelli sbagliati o che non usi più. `/soprannomi SQUADRA` ti fa vedere quelli di un'altra squadra, solo da guardare. I soprannomi **seguono il giocatore**: se lo cedi valgono per la sua squadra nuova (accanto c'è scritto chi li ha inventati), se lo prendi tu valgono quelli che gli aveva dato il vecchio GM.

**Se cedi o tagli un giocatore** che avevi in panchina o nel quintetto del bot, il bot ti avvisa (e lo segna sul canale log):
- era nella panchina della prossima giornata → **rimandala** con 5 giocatori della tua squadra prima della scadenza;
- era nel quintetto → se vuoi aggiornalo con `/quintetto` (non è obbligatorio, fa fede Yahoo: è un favore agli admin);
- era nella giornata in corso → ne tiene conto un admin.

---

## Il quintetto

**Aggiornare il quintetto nel bot non è obbligatorio**: per il regolamento fa fede Yahoo. Se lo tieni aggiornato qui fai un favore agli admin, che altrimenti lo controllano su Yahoo.

Il quintetto **non va rimandato ogni giornata**: resta quello finché non lo cambi. È un giocatore per ruolo (PG, SG, SF, PF, C), ognuno nel suo ruolo di roster.

**Il promemoria.** Alle 8 di mattina dell'ultimo giorno prima della giornata (se si gioca di notte, la mattina prima) il bot ti manda il tuo quintetto con le partite di ogni titolare nella giornata, e due bottoni:

- **✅ Confermo**: va bene così (il messaggio si chiude e resta il riepilogo);
- **✏️ Modifico**: si apre il quintetto e cambi chi vuoi (✖️ Chiudi quando hai finito).

Anche dopo aver confermato puoi cambiarlo in qualsiasi momento con `/quintetto`. I bottoni valgono fino alla scadenza della giornata. Se non fai niente non succede niente di male: gli admin controllano il tuo quintetto su Yahoo.

**`/quintetto`** te lo mostra quando vuoi: tocca il ruolo da cambiare e scegli il giocatore (ti propone solo quelli di quel ruolo).

Se qualcosa non torna (un titolare che non è più in squadra, che hai messo anche in panchina, un ruolo vuoto) il bot te lo segnala. Non sei obbligato a sistemarlo nel bot: per il quintetto fa fede Yahoo, e se non lo fai tu ci pensa un admin.

---

`/start` ti ricorda come si usa, `/guida` ti manda questa guida.

Se qualcosa non va, scrivi a un admin: può mettere panchina e quintetto al posto tuo.

## Da dove vengono i dati

- **ESPN** (le pagine pubbliche delle partite NBA): calendario e risultati NBA, i **tabellini** da cui il bot calcola i fantapunti (anche quelli live), la lista degli **infortunati**, la squadra NBA di ogni giocatore e le foto. I tabellini si ricontrollano alle 11:05 e alle 20 del giorno dopo: fino ad allora possono cambiare.
- **Basketball-Reference**: le statistiche della stagione di ogni giocatore (medie a partita), aggiornate ogni giorno alle 12. Da lì la **fantamedia** del roster, della lista dei free agent e del foglio Roster.
- **Yahoo**: la lega dove si schierano i quintetti (per il regolamento fa fede Yahoo) e le **posizioni eleggibili** dei giocatori, che decidono i ruoli.
- Tutto il resto (contratti, trade, aste, panchine, risultati, classifica) è della lega e sta nel database dei bot.

## Playoff

Nelle giornate dei playoff (P) mandano quintetto e panchina solo le squadre che giocano quella giornata: le prime due di ogni conference al primo turno e le eliminate non ricevono promemoria e non compaiono nello stato (v39).

## Dalla mini app

Nella mini app «Quasi Fanta» (per ora solo per alcuni tester), scheda **Giornata**: il quintetto con le facce (tocca un ruolo
e scegli chi gioca, poi «Salva e conferma») e la panchina (aggiungi i panchinari in ordine, scrivi il soprannome, poi
«Manda»). Le manda questo bot, con gli stessi controlli e avvisi; a giornata iniziata sono solo da vedere.
