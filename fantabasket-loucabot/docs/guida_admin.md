# Guida admin — loucabot

Da admin in loucabot gestisci il calendario della stagione e controlli i punteggi. Compaiono nel menu `/` solo in privato e nel gruppo admin. **I bot sono solo per la lega** (Luca, 31/10): in privato rispondono solo ai GM di teams.json, agli admin e al dev; agli altri dicono «bot riservato ai GM della lega» (se pensano sia un errore, il dev). Da un gruppo o canale che non è scritto in globals.json escono da soli appena ce li aggiungono, e lo dicono al dev: un gruppo nuovo della lega va prima messo in globals.json. Un GM nuovo è autorizzato appena è in teams.json.

I comandi admin funzionano **solo in privato e nel gruppo admin**: scritti nel gruppo della lega o in un altro gruppo o canale, il bot li ignora in silenzio, anche se a scriverli è un admin (Luca, 31/10). Lì passano solo i comandi pubblici, quelli del menu `/` dei gruppi e dei GM.

Gli admin sono quelli di `admin_ids` in `globals.json`, gli stessi degli altri bot.

---

## Canali

- **Gruppo di audit** (`audit_group_id`, v7.29.0, Luca 25/11): se è impostato (dal bot principale, vedi la sua guida admin), lì vanno l'anti-tanking, il dettaglio di tutti i punteggi del calcolo, i controlli dei tabellini (live dopo il calcolo, primo controllo, controllo finale coi bottoni ✅/❌) e i cambi della sincronizzazione delle 8:30; nel gruppo admin resta la **proposta della giornata in breve**, coi bottoni ✅ Convalida e 🔄 Ricalcola: gli 0 da controllare, le **partite close** (finite entro 10 punti, supplementari compresi: un ricalcolo può cambiarle), il numero degli avvisi, le differenze col ricalcolo e il link al gruppo di audit. Senza gruppo di audit tutto come prima, nel gruppo admin.
- **Gruppo admin** (`admin_group_id`): qui arrivano solo i cambi che contano per la lega, cioè una scadenza che si sposta o le squadre a media di una giornata che cambiano. loucabot deve essere nel gruppo.
- **Canale principale** (`main_channel_id`, lo stesso del bot principale): il messaggio dei punteggi live di ogni giornata e (v7.37.0) gli **scenari di fine regular season** (`/scenari`) alla convalida di ognuna delle ultime 5 giornate, una volta per giornata: una convalida rifatta non li rimanda, chi vuole quelli aggiornati usa `/scenari`. **loucabot deve essere amministratore del canale** (con il permesso di pubblicare e modificare i messaggi).
- **Gruppo della lega** (`gruppo_lega_id` in `globals.json`, da aggiungere a mano): la **top 20 della notte** alle 9. loucabot deve essere nel gruppo; senza la chiave non pubblica niente.
- **Canale log** (`log_channel_id_louca` in `globals.json`; senza, quello del bot principale): la parte tecnica. Ci vanno avvio ed errori, ogni import del calendario, ogni `/nba_sync`, `/tabellini`, `/espn_giocatori`, ogni abbinamento a mano e la sincronizzazione delle 8:30, anche quando non cambia niente (così si vede che gira).

---

## Il calendario

### Il sorteggio con drand (v7.28.0)

Dalla stagione 2027-28 gli abbinamenti li sorteggia il bot, verificabile da tutti come la lottery del draft.

1. **`/calendario_quando GG/MM HH:MM`** fissa il sorteggio (almeno 10 minuti avanti, ora di Roma), **solo in offseason-fa e offseason-ruoli** (v7.34.0). Senza calendario completo, cioè sorteggio e date, il bot principale non passa alla regular season. Sul canale principale l'annuncio: il round drand che esce a quell'ora, le due conference (da `divisions.json`, 12 squadre ciascuna, in ordine alfabetico), l'impronta del codice, il link al round e il comando per rifarlo; allegati `calendario_sorteggio.py`, `lottery.py` e `LEGGIMI.txt`. Si può rifissare finché il sorteggio non è fatto; dopo no. Senza argomenti dice a che punto è. La stagione è quella corrente se non ha ancora il calendario, se no la successiva.
2. **All'ora** il bot prende il numero del round (gli stessi controlli della lottery, firma compresa) e sorteggia le 38 giornate: andata nella conference (G1–G11), contro l'altra conference (G12–G23), ritorno a campi invertiti (G24–G34), ultime 4 tra tutti (G35–G38); 19 in casa e 19 fuori a testa, **mai più di 2 partite di fila in casa o fuori**. Sul canale casa e fuori di ogni squadra giornata per giornata e il CSV con tutte le partite; al gruppo admin il promemoria delle date.
3. **`/importa_date`** come didascalia del CSV (o in risposta al file): le date delle 38 giornate, una riga per giornata, `giornata,giorno1,giorno2,…` con da 1 a 4 giorni NBA consecutivi; la giornata come `G12` o `12`; in fondo, se vuoi, le squadre NBA a media (sigle separate da spazi); intestazione facoltativa, anche col `;`. Il bot unisce date e sorteggio e importa il calendario come con `/importa_calendario` (stessi controlli, stesso foglio). Esempio:

```
giornata,giorno1,giorno2,giorno3
G1,20/10/2027,21/10/2027,22/10/2027
G2,23/10,24/10,OKC NOP
```

Poi, come sempre, `/nba_sync` e `/calendario_check`.

### Il calendario da CSV

**A inizio stagione** (fino al 2026-27, o per correggere a mano):

1. Manda il CSV del calendario come file, con didascalia `/importa_calendario`. Va bene anche rispondere con `/importa_calendario` al messaggio che contiene il file. Un nuovo import sostituisce il calendario di regular season della stagione, senza doppioni. **Dalla v7.38.0 le giornate che hanno già dei risultati non si toccano**: se nel file nuovo hanno date o partite diverse l'import si rifiuta e dice quali; le altre giornate si possono cambiare. Vale anche per `/importa_date`.
2. `/nba_sync`: scarica da ESPN tutte le partite NBA della stagione (qualche minuto).
3. `/calendario_check`: scadenza di ogni giornata e squadre a media, con il confronto tra quelle scritte nel CSV e quelle calcolate dalle partite NBA.

**Il CSV** è quello degli admin: per ogni giornata una riga `Week N gg/mm - gg/mm (media XXX,YYY)` e sotto le partite `Casa,,V,,Trasferta`. Le squadre si riconoscono solo per nome esatto (senza maiuscole e accenti) o per id, come in `teams.json`. Se un nome non c'è, il bot propone il più simile ma non importa niente. Controlli: giornate da 1 in ordine e senza sovrapposizioni, ogni squadra una volta per giornata.

**Squadre a media.** Vale il calcolo dalle partite NBA, che è quello che vedono i GM. Se `/calendario_check` mostra differenze, correggi le note nel CSV e reimportalo, così anche il calendario pubblicato torna giusto.

**Il foglio Google Calendario** (stesso file del Roster) lo ricarica il bot, tutto, nelle colonne A:E: all'import, quando cambiano le squadre a media, con `/calendario_foglio` e dopo ogni giornata convalidata. Scrive il calendario come nel CSV, con le squadre a media calcolate nelle intestazioni e i punteggi in B e D (regolamentari nella riga delle squadre, supplementari subito sotto). La formattazione, le celle unite e le altre colonne non si toccano; i valori di A:E invece sì: quello che si scrive lì a mano sparisce al primo aggiornamento. Il Calendario è solo della regular season: **i playoff vanno nel foglio «Playoff 26-27»** (v7.15.0, uno per stagione, nello stesso file, creato dal bot se non c'è), come il vecchio foglio dei playoff: in cima il titolo, le due conference con le **teste di serie** e il **tabellone** (primo turno, semifinali, finali di conference, finals al centro, l'altra conference a specchio, con le vittorie accanto ai nomi); sotto, turno per turno, le giornate: «DATA» e i giorni in colonna A (sotto, se ci sono, le squadre a media), le partite in C–F con il punteggio della serie in G (dal lato di chi gioca in casa) e i supplementari nella riga sotto. Il bot scrive anche la **formattazione** (Luca, 15/11), sui colori del tabellone dei playoff: titolo, conference, teste di serie (le prime due evidenziate), tabellone con la vincente di ogni serie in giallo e chi è uscito in grigio, finals e campione al centro, blocchi delle giornate col vincitore di ogni partita in grassetto; a ogni aggiornamento toglie la formattazione vecchia e rimette la sua, quindi quella fatta a mano su questo foglio non resta. Si ricarica quando entra in calendario la P1 e a ogni giornata P convalidata. Nel foglio di controllo del calcolo i tab delle giornate P si chiamano **«Calcolo P3»** (non «Calcolo G41»).

**Ogni mattina alle 8:30** il bot riscarica le partite dei giorni vicini (da 3 giorni fa a 2 settimane avanti) e ricalcola. Se in una giornata non ancora finita cambiano la prima partita o le squadre a media, arriva un avviso al gruppo admin. Quando la stagione non ha ancora il calendario (dai rinnovi all'import delle date) scarica solo i roster ESPN (v7.35.3), così i movimenti NBA dell'estate hanno il giorno giusto.

---

### Il calendario dei playoff (v7.9.5)

**`/importa_playoff`** come didascalia del CSV (o in risposta al file): le date delle giornate dei playoff, fino a 22. Una riga per giornata: `giornata,giorno1,giorno2,giorno3` (anche col `;`, intestazione facoltativa), con 1, 2 o 3 giorni NBA consecutivi; la giornata si scrive P1…P22, o col numero G (P1 = la giornata dopo l'ultima di regular season: quest'anno G39), o solo col numero. Date come `18/04/2027`, `18/04/27`, `2027-04-18` o `18/04`. In fondo alla riga, se vuoi, le squadre NBA che prendono la media (sigle separate da spazi): il bot le confronta con quelle calcolate. Esempio:

```
giornata,giorno1,giorno2,giorno3
P1,18/04/2027,19/04/2027,20/04/2027
P2,21/04/2027,22/04/2027
```

Il bot controlla giorni consecutivi, numerazione da P1 senza buchi, niente sovrapposizioni, P1 dopo la fine della regular season; se c'è un errore non tocca il calendario importato prima. Risponde con il riepilogo: per ogni P la G, i giorni, la prima partita e le squadre a media dalle partite NBA (⚠️ se diverse da quelle del file). **`/calendario_playoff`** rifà il riepilogo con le partite NBA di adesso (se il calendario NBA cambia, per esempio per un rinvio; i nostri playoff si giocano nella parte finale della regular season NBA, non durante i playoff NBA). Le giornate P entrano davvero in calendario solo col passaggio ai playoff (da fare).

**Codici delle giornate**: G regular season, P playoff, Q Quasi NBA Cup. P e G sono sinonimi (P1 = G39 quest'anno); un numero senza lettera vale G in regular season e P nella fase playoff. Valgono in tutti i comandi con la giornata (`/partita`, `/giornata`, `/risultati`, `/live`, `/ricalcola`, `/calcola`, `/storico_calcolo`, `/congela`, …).

### Il passaggio ai playoff (v7.10.0)

1. Alla convalida dell'**ultima giornata di regular season** (la G col numero più alto) il bot scrive qui che la regular season è finita e che serve il cambio di fase.
2. **Cambio di fase → «🏆 Playoff»** nel bot principale: si può solo con l'ultima giornata convalidata e il calendario dei playoff importato (se manca qualcosa il bot lo dice e non cambia fase).
3. Entro un minuto loucabot **congela tutta la regular season tranne l'ultima giornata**, calcola i **seed** (6 per conference, nell'ordine della classifica: vittorie, vincitrice della Quasi Cup, scontri diretti, media, differenza) e manda qui la **bozza**: il tabellone, le posizioni con i record, le prime escluse, gli spareggi decisi (⚖️) e il bottone di conferma.
4. **`/set_seed SQUADRA N`**: la squadra al seed N della sua conference, scambiata con chi c'era (anche con una squadra fuori dalle prime 6, che esce). Le scelte a mano (✋) restano anche dopo i ricalcoli. Il bot rimanda la bozza.
5. **✅ Conferma** (basta un admin): il tabellone esce sul canale principale, «soggetto a cambiamenti fino alle 15» in caso di correzioni.
6. **Alle 15 del giorno dopo l'ultima notte di regular season** (`orari.blocco_playoff`): l'ultima giornata si congela, i seed si ricalcolano (le scelte a mano restano), il tabellone sul canale diventa definitivo (aggiornato se è cambiato qualcosa), e la **P1 entra in calendario** con le gare 1 del primo turno (4–5 e 3–6, in casa la meglio classificata). Se alle 15 la bozza non è ancora confermata, arriva un promemoria e il blocco si fa subito dopo la conferma.

Le serie hanno la durata delle impostazioni del bot principale, sezione «🏆 Playoff» (5, 5, 5, 7).

### Durante i playoff (v7.11.0)

- **Una giornata P alla volta.** Alla **convalida** di ogni giornata P il bot riconta le serie dai risultati convalidati e mette in calendario la **giornata dopo**, con le gare delle serie ancora aperte (in casa la meglio classificata in gara 1, 3, 5 e 7). Qui arriva l'elenco delle partite. Le squadre che hanno finito la serie aspettano: nella giornata non giocano e IPanchinari non chiede loro la formazione.
- **Turno nuovo** quando **tutte** le serie del turno sono finite, anche prima del previsto: semifinali di conference (1ª contro la vincente del 4–5, 2ª contro la vincente del 3–6), poi finali di conference, poi la finale (in casa la meglio classificata nella classifica generale della regular season). Qui: «🏁 Si apre il turno».
- **Convalidate in tempo**: la giornata dopo entra in calendario solo con la convalida. Se alle 12 del giorno in cui parte la giornata dopo quella di prima non è ancora convalidata, arriva un promemoria.
- **Convalida rifatta** (per esempio dopo il controllo delle 20): le serie si ricontano da capo. Se la giornata dopo non è ancora iniziata e le partite cambiano, il bot la rifà e lo dice («partite cambiate»). Se è già iniziata non la tocca: se è cambiato un vincitore arriva un ⚠️ con le partite che servirebbero, e si decide a mano.
- Il tabellone sul canale si aggiorna a ogni convalida (stesso messaggio). Alla fine della finale il bot scrive la **campione** sul canale e qui.
- Bonus casa 5, calcolo, live e convalida come in regular season. Nel live il titolo è «P3 · Giornata 41» e sopra ogni partita la serie («GARA 2 · OVEST 4–5»). Nei playoff niente report del tanking.
- **Dopo il blocco** (v8.11.0) `/set_seed` funziona ancora, con la conferma di un admin (✅ Conferma il cambio): solo tra squadre già ai playoff nella stessa conference e solo se la P1 non è iniziata. Rifà le serie del primo turno e la P1 in calendario, aggiorna il tabellone e scrive sul canale chi ha corretto. Dopo l'inizio della P1 va corretto a mano.
- **Spareggi** (v8.11.0): alla conferma del tabellone arriva nel gruppo admin e sul canale la «Risoluzione tie-break»: per ogni record con più squadre a pari, gli scontri diretti coppia per coppia, la classifica avulsa se sono tre o più, la media punti fatti e la differenza quando servono, chi va avanti e perché. Nel gruppo admin anche il file .md.

**`/playoff`** manda il tabellone in qualsiasi momento: prima dei playoff è «se finisse oggi». I risultati delle giornate P non contano in classifica.

## Il calcolo della giornata

**Alla scadenza**, appena IPanchinari congela quintetti e panchine, nel tab **«Calcolo GN»** del foglio di controllo esce l'elenco degli schierati, per trasparenza verso i GM: per ogni partita, per ogni squadra, i 5 del quintetto e la panchina in ordine, col ruolo e la squadra NBA (panchina non mandata, posti vuoti e doppioni sono segnati). Niente punteggi né formule. Se un admin corregge una formazione o una panchina, il tab si riscrive entro 5 minuti (riga sul canale log). Il calcolo della mattina riscrive lo stesso tab per intero.

**Nei giorni in mezzo alla giornata**, alle 10 (`orari.foglio_parziale`), il tab si riscrive col calcolo fino alla notte appena finita, con le formule come il definitivo e **PROVVISORIO** nel titolo (sfondo arancio chiaro): chi deve ancora giocare per ora conta 0 e la FADD si decide a giornata finita, come nel live. Se un admin corregge una formazione dopo la prima notte, il tab si riscrive subito col calcolo provvisorio. L'ultimo giorno vale il calcolo delle 7:45.

**Alle 7:45** del giorno dopo l'ultima notte della giornata il bot calcola da solo, coi tabellini definitivi: riscarica le partite e i tabellini **dell'ultima notte** (le notti prima sono già congelate, vedi sotto), anche quelli già presi nel live (così entra subito una correzione di ESPN arrivata dopo il live; se ce n'è qualcuna lo scrive nel canale log), prende i quintetti congelati alla scadenza e le panchine da IPanchinari e applica le regole qui sotto. Poi:
- scrive il tab **«Calcolo GN»** del foglio di controllo del calcolo: una riga per giocatore coi fantapunti di ogni notte, la media della stagione, lo status di ogni notte, il punteggio, chi è in campo (FADD), l'ordine dei supplementari, e in cima il riquadro dei risultati. Punteggi, totali, supplementari e vincitore sono **formule** che rifanno i conti del bot: se tutto quadra sul foglio, quadra anche nel bot. I dati scritti dal bot sono in blu, le formule in nero, le righe della FADD in arancione;
- manda al gruppo admin la proposta: risultati, FADD, avvisi (panchina mancante → senza supplementari, quintetto incompleto, giocatori senza id ESPN, panchinari ceduti prima della scadenza → tolti dalla panchina e gli altri scalano, titolari non più in squadra alla scadenza → da correggere da Yahoo), con **✅ Convalida** e **🔄 Ricalcola**. In fondo, **⚖️ Partite close** (v7.29.0: finite entro 10 punti, supplementari compresi: da controllare subito perché un ricalcolo può cambiarne l'esito) e **🩺 Titolari a 0 senza FADD**: i titolari che non hanno giocato e per cui la FADD non è scattata (dalla v7.29.0 non chi l'avrebbe avuta ma senza un panchinaro del suo ruolo: è già negli avvisi accanto al punteggio), da controllare a mano (per esempio un Out arrivato all'ultimo minuto); se avevano diritto si correggono con `/set_valid_status GIOCATORE N` e poi 🔄 Ricalcola. Dalla v8.25.0 c'è anche **📈 Out a media**: gli schierati (titolari, panchinari e chi è uscito con la FADD) di squadre NBA a media o con la partita rinviata che hanno preso 0 perché Out o squalificati, con lo stato e il posto; se uno non era Out, `/set_valid_status GIOCATORE N` e 🔄 Ricalcola. Solo nella proposta al gruppo admin, non nel live.

**Ricalcolo di una giornata già convalidata**: la proposta nuova dice in fondo cosa cambia rispetto ai risultati convalidati, partita per partita (punti, supplementari, ⚠️ vincitore), oppure «stessi risultati»; lo ripete il messaggio di conferma quando la convalidi. Sul canale, se cambia chi vince, esce anche un avviso.

Se a quell'ora la giornata non si può ancora calcolare (una partita non finita, un tabellino che manca, quintetti non congelati) lo dice sul canale log: quando è pronta, `/ricalcola N`.

**Controlli e correzioni.** Si correggono sempre dal bot, mai a mano sul foglio (il bot riscrive il tab a ogni ricalcolo):
- status di un giocatore: `/set_valid_status GIOCATORE N` (qui);
- quintetto della giornata: `/quintetto_admin SQUADRA GN` (IPanchinari);
- panchina della giornata: `/panchina_admin SQUADRA GN` (IPanchinari);
- fantapunti sbagliati: finché la notte è aperta il ricalcolo li riscarica da ESPN; se ESPN resta sbagliato, `/correggi_tabellino` (la correzione resta anche ai ricontrolli successivi).

Poi **🔄 Ricalcola** (o `/ricalcola N`): il bot riscarica i tabellini delle notti non ancora congelate, ricalcola, riscrive il tab e manda una proposta nuova; quella vecchia perde i bottoni.

**✅ Convalida**: solo allora i risultati si salvano e il foglio **Calendario** si aggiorna (punti col bonus casa nella riga della partita, i soli punti dei supplementari nella riga sotto). Sul canale principale esce il messaggio dei **risultati definitivi** e quello live resta, diventa il tabellone convalidato (lo stesso di `/giornata`) con ✅, chi ha convalidato e quando nella didascalia (v7.9.3; da lì il live di quella giornata non si aggiorna più; a una nuova convalida si rifà). Se dopo un ricalcolo (per esempio dopo il primo controllo delle 11:05 o il controllo finale delle 20) convalidi di nuovo, si **modifica** lo stesso messaggio dei definitivi; un messaggio in più, in risposta, solo se cambia chi vince una partita. Il bottone di una proposta superata non convalida niente.

**Prima della convalida, i quintetti controllati** (v7.43.0, Luca 29/11). La proposta dice in fondo quali squadre hanno ancora la formazione da controllare (su IPanchinari, con `/controlli` o a carosello; le squadre «solo bot» non contano). Se premi ✅ Convalida e ne manca qualcuna, la giornata **non si convalida**: sotto la proposta arriva l'elenco delle squadre da controllare. Controllale e premi di nuovo ✅ Convalida sulla proposta. Per l'emergenza c'è **⚠️ Convalida lo stesso (sconsigliato)**: convalida senza i controlli, e il registro e il canale log dicono quali mancavano.

**Quasi NBA Cup** (v7.9.0): nelle giornate delle semifinali (Q1) e della finale (Q2) la proposta ha in fondo anche le partite della Cup, calcolate con le stesse formazioni e gli stessi punteggi di squadra della giornata (in casa la meglio classificata, bonus casa, supplementari). Si convalidano **insieme alla giornata**: la stessa ✅ salva anche loro, e un ricalcolo le rifà. Il messaggio della Cup sul canale non si cancella: diventa definitivo. Le semifinali si calcolano solo quando **tutte le giornate della qualificazione sono convalidate** (anche quella a cavallo del 27/11): se la Q1 inizia prima, il messaggio della Cup parte dal primo giro dopo quella convalida.

**Fine stagione: `/archivia_calcolo`** (v7.36.0). I tab «Calcolo GN» e «Calcolo PN» hanno lo stesso nome ogni stagione: dopo la finale dei playoff (prima no, il bot lo dice) `/archivia_calcolo` mostra cosa succede e chiede conferma, poi copia tutti i tab in un file nuovo del Drive, «Calcolo 2026-27 · archivio», e li toglie dal foglio di controllo (prima copia tutto, poi toglie: se la copia non riesce il foglio resta com'era). Una volta per stagione. Finché la stagione vecchia non è archiviata, i tab della stagione nuova non si scrivono: la proposta del calcolo lo dice. Il bot principale lo ricorda entrando nel break. Il passaggio di stagione completo è in `docs/PASSAGGIO_STAGIONE.md`.

**Storico del calcolo**: **`/storico_calcolo N`** mostra tutte le versioni calcolate della giornata (la prima, ogni ricalcolo), quando, quale è stata convalidata e, per ognuna, cosa cambia rispetto alla precedente (punti, supplementari, vincitore). Lo storico c'è dalla v6.9.0: delle giornate di prima resta solo l'ultima versione.

### I controlli dei tabellini, notte per notte

ESPN a volte corregge un tabellino ore dopo la partita. La regola (Luca, 30/10, come Yahoo): **ogni notte NBA si ricontrolla fino alle 20 del giorno dopo, poi è congelata** e non si riscarica più da sola.

| Quando (Roma) | Cosa fa il bot | Cosa arriva |
|---|---|---|
| durante la notte, fino alle 8 | live: riscarica ogni 5 minuti, dalle 2 ogni 10 (`/dev_live_frequenza`) | il tabellone sul canale principale |
| 7:45, dopo l'ultima notte della giornata | riscarica l'ultima notte e calcola | la proposta al gruppo admin (✅ Convalida, 🔄 Ricalcola) |
| 11:05 | **primo controllo** della notte appena finita, anche a giornata già convalidata | cambi degli schierati col dettaglio sul canale log; se la giornata è calcolata, anche al gruppo admin con 🔄 Ricalcola |
| 20:00 del giorno dopo (solo in stagione; notte senza partite: niente) | **controllo finale** della notte: riscarica un'ultima volta, poi la notte è **congelata** | se ESPN ha cambiato degli schierati, al gruppo admin col dettaglio delle statistiche (es. «Norman Powell: 16,00 → 18,00 (rimbalzi difensivi 4 → 5)»): **✅ Uguale su Yahoo** tiene i valori nuovi, **❌ Non corrisponde** rimette quelli di prima; più 🔄 Ricalcola se la giornata è calcolata |
| 20:00, stesso giro | rilegge le **notti prima della stessa giornata**, già congelate, **senza salvare niente** | se ESPN ora le dà diverse per qualche schierato, al gruppo admin: **✅ Su Yahoo è così: aggiorna** salva i valori nuovi (poi 🔄 Ricalcola), **❌ Lascia com'è** non cambia niente. La stessa differenza non si ripete le sere dopo; se ESPN la cambia ancora arriva un avviso nuovo e i bottoni del vecchio non valgono più. Se le dà uguali, una riga sul log |

Dopo ogni ✅ o ❌ che cambia dei valori: 🔄 **Ricalcola** e poi **✅ Convalida** (se era già convalidata, la proposta dice cosa cambia). Un bottone premuto sparisce e il messaggio dice chi l'ha premuto.

**A mano** (vale più della regola):

| Comando | Cosa fa |
|---|---|
| `/calcola [N]` | calcola subito la giornata, senza aspettare le 7:45, **solo se tutte le sue partite NBA sono finite** (altrimenti dice quante mancano). Senza N l'ultima giornata iniziata e non ancora calcolata. Riscarica le notti aperte e manda la proposta come alle 7:45, col secondo giro del tanking |
| `/ricontrolla [GG/MM]` | ricontrolla subito una notte **ancora aperta** (fino al controllo finale delle 20), come il primo controllo delle 11:05: cambi degli schierati col dettaglio sul log e, a giornata calcolata, al gruppo admin con 🔄 Ricalcola. Senza data la notte appena passata; su una notte già chiusa rimanda a `/controllo_notte` |
| `/controllo_notte GG/MM` | rifà il controllo finale di una notte, **anche se è congelata**: riscarica, salva e chiede ✅/❌ come alle 20. Per i casi eccezionali (ESPN non rispondeva alle 20, una correzione arrivata dopo) |
| `/congela_notte GG/MM` · `/scongela_notte GG/MM` | chiude o riapre una notte. Una notte riaperta si riscarica alle 7:45 e con `/ricalcola`, ma non ha un nuovo controllo delle 20: resta aperta finché non la richiudi |
| `/congela N` · `/scongela N` | lo stesso per tutte le notti della giornata N |
| `/congelamento` · `/congelamento_notti` | lo stato delle giornate e delle notti |

**Ai playoff** (quando ci saranno) stessa regola notte per notte, ma il controllo finale è alle 20 oppure un'ora prima della prima partita della giornata successiva, se viene prima; dalla generazione del tabellone si congelano tutte le giornate di regular season.

**Correggere un punteggio**: **`/correggi_tabellino GIOCATORE GN VALORE`** (con la data `GG/MM` in fondo se in quella giornata ha giocato più partite: se manca, il bot propone i comandi già scritti) cambia i fantapunti di quella partita. Dopo (dalla v134 il bot lo dice da solo): se la giornata non è ancora calcolata non serve altro, il live la usa subito e il calcolo la prende; se è calcolata, `/ricalcola N` e la convalida; se è già convalidata, `/ricalcola N` e riconvalida. Dalla v7.17.0 (Luca, 17/11) la correzione è **permanente**: resta anche quando il bot riscarica i tabellini da ESPN (`/ricalcola`, calcolo delle 7:45, controllo delle 20), senza congelare niente, e le altre righe di quella notte continuano ad aggiornarsi da ESPN; il controllo delle 20 non la segnala come differenza; nella proposta di calcolo agli admin (anche dopo ogni ricalcolo) c'è l'elenco «✏️ Correzioni a mano» col valore di ESPN di quando si è corretto e, se è cambiato, quello che ESPN dà adesso («si può togliere» se ora coincide con la correzione); il controllo delle 20 elenca le correzioni di quella notte, nel messaggio agli admin o sul canale log. Per tornare a ESPN: **`/correggi_tabellino GIOCATORE GN annulla [GG/MM]`**. `/congela`, `/scongela` e ogni correzione vanno nel registro, nel canale log e **sul canale principale**.

**Dopo la convalida**, se scopri un errore: correggi e `/ricalcola N`; alla nuova convalida il Calendario si riscrive.

Il foglio di controllo è un file Google a parte (`CALCOLO_SPREADSHEET_ID` in `gas/globals.gs`; senza, il tab va nel file del Roster).

---

**Titolare anche in panchina** (quintetto corretto copiando Yahoo, per esempio): nel calcolo conta da titolare, e in panchina **quella posizione vale 0** (gli altri non scalano: ai supplementari, a quel giro, la squadra prende 0; non entra per la FADD). Un panchinaro **ceduto** prima della scadenza invece esce dalla panchina e gli altri scalano. Tutti e due arrivano negli avvisi.

**Il foglio di calcolo** ha tutte le celle con lo sfondo bianco esplicito: si legge anche col tema scuro dell'app di Google Fogli.

## I punteggi live

Alla palla a due della prima partita della giornata il bot pubblica sul canale principale un'**immagine** (il tabellone, `live.typ`, v53; Luca, 23/10) con una scheda per partita: loghi, punteggi, chi è avanti in grassetto, etichette 🏀 in campo · ⏳ devono giocare · 🔁 devono rigiocare coi punti già fatti · ✅ finito · 📈 prendono media (legenda in fondo, al plurale; Luca, 25/10), «HANNO GIOCATO IN MENO DI 6» quando l'esito non si dà, «SI VA AI SUPPL.» coi punti dei supplementari. Il testo di prima, con lo stesso contenuto, lo manda **`/live_results`** a chi lo chiede. Il testo: punteggio di casa e trasferta (bonus casa compreso) e, quando dei 10 in campo ne restano al massimo 4 da giocare, l'esito "al momento" (chi vince, coi supplementari se servono); con più di 4 ancora da giocare nessun esito. Accanto, quanti dei 10 titolari stanno giocando adesso (🏀) e, sotto ogni partita, una riga per squadra: «devono giocare N · devono rigiocare N (finora X)», cioè i titolari che non hanno ancora una partita finita, quelli che ne hanno finita una e ne hanno un'altra, e i fantapunti già fatti da questi ultimi. Tra una partita e l'altra c'è una riga vuota. È il calcolo vero (medie, media della stagione, FADD, supplementari) sui tabellini live di ESPN. Sotto c'è scritto che sono **risultati provvisori, da valutare e convalidare da un admin**, e l'ora dell'ultimo aggiornamento.

- Le emoji dell'immagine vengono dal font Noto Color Emoji, installato nel container di loucabot (Dockerfile). Se manca, nel tabellone escono quadratini e il bot lo scrive una volta nel canale log: si ricostruisce loucabot.
- L'anteprima agli admin (`/update` prima della giornata, `/dev_prova_live`) e la proposta delle 7:45 restano in testo.
- Si aggiorna (sostituendo la foto dello stesso messaggio; se il messaggio di prima era di testo o è stato cancellato, ne esce uno nuovo; se Telegram non risponde in tempo il messaggio resta e si riprova al giro dopo) **ogni 5 minuti** dalla prima partita di ogni notte della giornata, **dalle 2 ogni 10** (per non stressare ESPN; il dev la cambia con `/dev_live_frequenza`), **fino alle 8 di mattina**, poi **una volta alle 11:05**: il primo controllo della notte appena finita. Riscarica tutte le partite di quella notte (ESPN a volte riassegna le statistiche) e aggiorna il messaggio; se è cambiato il tabellino di un giocatore schierato, sul canale log arriva una riga con le statistiche cambiate, e se la giornata è già calcolata anche al gruppo admin col bottone 🔄 Ricalcola. Il controllo finale della notte è alle 20.
- Formazioni: quelle congelate da IPanchinari alla scadenza (nei primi minuti, finché IPanchinari non chiude la giornata, i quintetti di quel momento).
- Se ESPN risponde storto il bot riprova subito un paio di volte; se ancora non va salta il giro e riprova dopo 10 minuti, con una riga sul canale log **a ogni giro saltato**. Se manca solo il tabellino di una partita, il tabellone si aggiorna lo stesso con le altre (riga sul log) e quella si riprova al giro dopo.
- **`/update`** (fino alla v6.19 era `/live`, che ora manda l'immagine del live a chi la chiede): aggiorna subito, senza aspettare i 10 minuti (se nessuna giornata è in corso, ti manda l'anteprima della prossima). Anche `/dev_prova_calcolo` manda l'anteprima del messaggio live.
- Fa fede sempre il calcolo delle 7:45 convalidato: il live è solo una stima. **Alla convalida** il messaggio live diventa il tabellone convalidato (e non si aggiorna più) ed esce quello dei risultati definitivi; vedi sopra.
- Gli orari (fine delle notti alle 8, primo controllo alle 11:05, controllo finale alle 20) si cambiano in `config/settings.json` sotto `"orari"` (`fine_live_notte`, `primo_controllo`, `controllo_notte`), poi riavvio di loucabot.

---

## I punteggi

**Tabellini.** A partita finita il bot scarica da ESPN il tabellino e salva statistiche e fantapunti di ogni giocatore NBA. Lo fa alle 8:30; `/tabellini` lo fa subito, per le partite finite che ancora non ce l'hanno.

**Infortunati.** ESPN dà solo lo stato di adesso, quindi il bot ne salva uno snapshot (dai ruoli dell'offseason fino ai playoff; nelle altre fasi no) ogni 4 ore, anche di notte (0:30, 4:30, 8:30, 12:30, 16:30, 20:30), più uno 30-40 minuti prima di ogni partita NBA (il report subito prima delle partite) e, la prima sera di ogni giornata, uno ogni mezz'ora dalle 19 alla prima partita (`orari.injury_fitti`): IPanchinari avvisa i GM di ogni cambio di stato dei loro giocatori. Per il calcolo conta, di ogni giorno, **l'ultimo snapshot prima della partita della squadra del giocatore** (v68, Luca 31/10: così un Out dell'ultimo minuto, arrivato dopo la prima partita della notte, conta per la FADD); nei giorni in cui la sua squadra non gioca, quello subito prima della prima partita NBA. Il più recente è lo stato che IPanchinari mostra accanto ai giocatori. Si tengono tutti gli snapshot dell'ultima settimana; per i giorni più vecchi restano quelli che contano (quello del giorno e l'ultimo prima di ogni partita). Anche `/tabellini` ne salva uno. Servono per due regole:
- chi è in una squadra a media prende 0 invece della media se nello snapshot del giorno di ogni giorno della giornata risulta **Out o squalificato** (Suspension); Day-To-Day, Questionable e Doubtful prendono la media (v8.25.0: «indisponibili» nel regolamento vuol dire Out);
- la FADD (il panchinaro che entra al posto del titolare che non ha giocato): il titolare deve avere il tag in tutti i giorni in cui la sua squadra ha giocato, o in tutta la giornata se la sua squadra non ha giocato. La panchina scala e resta di 4: al quinto supplementare quella squadra aggiunge 0. Se manca lo snapshot di uno di quei giorni il bot non sostituisce e lo segnala: decide un admin.

**Giocatori e id ESPN.** Il calcolo collega i giocatori dell'anagrafica a ESPN con l'id ESPN, non col nome. L'abbinamento è automatico quando il nome è uguale (senza accenti, punteggiatura, Jr./III) e corrisponde a un solo giocatore.
- `/espn_giocatori` scarica i roster delle 30 squadre e abbina. Si rifà ogni tanto, per esempio dopo il mercato NBA.
- `/espn_mancanti` elenca i giocatori a roster nella lega senza id ESPN, con i nomi ESPN più simili.
- `/espn_abbina ID_GIOCATORE ID_ESPN` abbina a mano. L'id del giocatore è quello di `/espn_mancanti`; l'id ESPN è il numero nell'indirizzo della pagina del giocatore su espn.com (`…/player/_/id/4432174/cam-thomas`). Attenzione ai suggerimenti: sono solo nomi simili, non per forza giusti.

**`/set_valid_status GIOCATORE N`**: quando gli snapshot non tornano (un report arrivato tardi, un giocatore segnato Out che poi ha giocato, uno sparito dalla lista per sbaglio) decidi tu lo status che vale per il calcolo della giornata N. Il bot mostra tutti gli snapshot del giocatore in quella giornata, giorno per giorno, con ★ quello che conta, e un bottone per ogni stato catturato (Out, Questionable, sano…): quello che scegli vale per tutta la giornata, sia per la media a 0 sia per la FADD, al posto degli snapshot. "↩️ Torna agli snapshot" annulla. Dalla v7.44.0 c'è anche **⚠️ Un altro status (non negli snapshot)**: puoi imporre uno status che nessuno snapshot ha visto (sano, Out, Doubtful, Questionable, Day-To-Day, Suspension), dopo un avviso. Per il calcolo conta solo se è disponibile (sano) o no (tutti gli altri). Nel registro e nel canale log resta segnato come **imposto**. Ogni scelta finisce sul canale log. Gli snapshot dei giorni più vecchi di una settimana si riducono a uno per giorno: le correzioni conviene farle prima.

**`/fantapunti [N]`** mostra i fantapunti della giornata di tutti i giocatori a roster, divisi per squadra (📈 = ha preso la media). Serve per controllare il calcolo. Se è lungo arriva come file.

**Come si calcola** (regolamento, capitolo Partita):
- chi ha giocato una o più partite della giornata → media delle partite giocate (uno 0 con 0 minuti non conta, uno 0 con dei minuti sì), arrotondata all'ottavo: dopo la virgola solo ,00 ,13 ,25 ,38 ,50 ,63 ,75 ,88 (sul foglio `ROUND(media*8)/8`; lo stesso per la media della stagione);
- chi non ha giocato, se la sua squadra NBA non aveva partite (o solo partite rinviate) → la sua media della stagione, 0 se indisponibile. Dalla v7.6.0 (Luca, 11/11) è la **fantamedia di Basketball-Reference**, l'ultima rilevazione prima della prima partita della giornata: alle 20 della sera prima di una giornata con squadre a media il bot principale riscarica bref apposta (nel canale log «🌙 Bref alla vigilia»). Se bref non ha il giocatore (nome non abbinato) vale la media dei tabellini ESPN. Un ricalcolo, anche giorni dopo, usa la stessa rilevazione: quelle arrivate dopo l'inizio della giornata non contano. Le giornate iniziate prima dell'11/11 restano coi tabellini, come alla convalida;
- chi non ha giocato mentre la sua squadra sì → 0;
- squadra: somma dei 5 titolari, con la FADD; vince chi ha almeno 5 punti di scarto, bonus casa compreso (3, nei playoff 5); altrimenti supplementari con i panchinari in ordine; pari fino al decimo uomo → vince la trasferta. Sul Calendario: punti col bonus casa, e sotto i soli punti dei supplementari.

Restano agli admin le 72 ore di attesa per le partite rinviate e le penalità.

---

## Controllo del tanking

Report **solo al gruppo admin** con gli **indizi** di formazioni che sembrano fatte per perdere. Sono indizi, non verdetti: minutaggi, rientri e riposi sono scelte legittime, decidete voi.

**Che cosa il GM poteva sapere.** Per tradizione della lega conta l'injury report **fino alle 21 italiane** del primo giorno della giornata (`orari.tanking_injury`), o fino alla scadenza se la prima partita è prima delle 21. Quello che cambia dopo non è colpa del GM. È diverso apposta dalla FADD, che guarda l'ultimo report prima della partita del giocatore; per lo stesso motivo gli status decisi con `/set_valid_status` qui non contano.

| Quando | Cosa segnala |
|---|---|
| **alle 11 del mattino dopo la prima notte** (`orari.controllo_tanking`) | **titolare scarso**: in rosa c'è un escluso sano alle 21, con partite nella giornata, che può giocare quel posto (posizioni eleggibili di Yahoo) e ha una media **almeno +8 o +30%** più alta; **titolare Out alle 21 che non ha giocato**, se la sua squadra ha già finito le partite della giornata e in rosa c'era un sano che poteva giocare quel posto; **posto vuoto**; **panchina non mandata** |
| **a fine giornata**, dopo il calcolo delle 7:45 | solo i **titolari Out alle 21 che non hanno giocato nessuna partita**, la cui squadra giocava dopo la prima notte (alle 11 potevano ancora rientrare). Se non ce ne sono, solo una riga sul canale log |

- Conta solo **Out**: Questionable, Doubtful e Day-To-Day sono scommesse legittime. Un titolare Out che poi gioca non è un indizio.
- Un titolare la cui squadra non gioca nella giornata prende la sua media: non è un indizio.
- Se l'escluso adesso ha un altro ruolo, il report lo dice («ora è PG: servirebbe un cambio ruolo»): non si vuole costringere un GM a un cambio ruolo subito, quindi l'indizio pesa meno.
- Le medie sono quelle della stagione prima della giornata. Le squadre sono in ordine dal fondo della classifica; quelle nell'ultimo terzo hanno ⬇️, perché lì il tanking conviene. Se non c'è niente, «nessun indizio».

**A consuntivo, alla convalida** (v85): ti arriva nel gruppo un secondo report. Per ogni squadra i punti dei titolari schierati contro quelli della **formazione migliore possibile** con la rosa alla scadenza: un giocatore per ruolo, ognuno nel posto del suo ruolo di adesso (senza cambi ruolo), coi punti della giornata calcolati come nel calcolo (media se la sua squadra NBA non gioca, 0 se non ha giocato). Sono elencate solo le squadre sotto l'**80%** di efficienza, con quante volte è successo nella stagione, la posizione in classifica (⬇️ nell'ultimo terzo) e, dalla v138, **chi è stato schierato al posto di chi**: una riga per ogni ruolo dove la scelta non era la migliore, dalla più cara (`PG: schierato X 8,50 — c'era Y 32,73 (−24,23)`; «(FADD)» se il titolare è entrato dalla panchina, «posto vuoto» se nessuno), poi «negli altri ruoli la scelta migliore». Anche questo è un indizio: col senno di poi qualunque formazione perde punti.

**`/tanking [N]`** ti manda il report quando vuoi (senza N, l'ultima giornata iniziata): a giornata finita contiene tutto, titolari Out compresi.

La seconda parte (dopo la convalida, quanti punti avrebbe fatto la formazione migliore e lo storico per squadra) è da fare.

## Foto dei giocatori

Il bot scarica da ESPN le foto **piano piano, solo di notte negli Stati Uniti** (dalle 8 alle 12 italiane circa), una al minuto, per non farsi limitare: prima i giocatori a roster, poi tutti gli attivi in NBA, poi tutti gli altri del database con un id ESPN. La prima volta servono alcune notti; poi aggiorna chi cambia squadra e le foto più vecchie di 14 giorni (90 per chi non gioca). `/dev_foto` (dev) dice a che punto è. Stanno in `config/foto` sul server (non in git e **non nel backup**: se si perdono, il bot le riscarica da solo). `/player` mostra la foto quando c'è.

## Comandi

| Comando | Cosa fa |
|---|---|
| `/calendario_quando` | fissa il sorteggio del calendario con drand (GG/MM HH:MM, in FA e ruoli); senza argomenti lo stato |
| `/importa_date` | le date delle 38 giornate dopo il sorteggio (CSV, come sopra) |
| `/importa_calendario` | importa il CSV (didascalia del file, o in risposta al file) |
| `/importa_playoff` | importa le date dei playoff (CSV, come sopra); `/calendario_playoff` il riepilogo |
| `/set_seed SQUADRA N` | playoff: la squadra al seed N della sua conference; dopo il blocco con conferma, tra squadre già ai playoff e prima della P1 |
| `/calendario_check` | scadenze e squadre a media, confronto col CSV |
| `/nba_sync` | riscarica le partite NBA della stagione |
| `/calendario_foglio` | ricarica il foglio Google Calendario (A:E) |
| `/tabellini` | tabellini mancanti e snapshot degli infortunati |
| `/espn_giocatori` | roster NBA da ESPN e abbinamento automatico |
| `/espn_mancanti` | giocatori a roster senza id ESPN |
| `/espn_abbina ID_GIOCATORE ID_ESPN` | abbinamento a mano |
| `/calcola [N]` | calcola subito una giornata finita (tutte le partite NBA finite), senza aspettare le 7:45 |
| `/ricontrolla [GG/MM]` | ricontrolla una notte ancora aperta, come il primo controllo delle 11:05 |
| `/ricalcola N` | riscarica i tabellini della giornata N (se non è congelata), ricalcola, riscrive il tab «Calcolo GN» e ripropone la convalida |
| `/tanking [N]` | controllo del tanking della giornata: indizi nelle formazioni (solo a te) |
| `/storico_calcolo N` | tutte le versioni calcolate della giornata N, quale è convalidata e cosa cambia da una all'altra |
| `/archivia_calcolo` | fine stagione: archivia i tab del foglio di controllo in un file nuovo e li toglie (dopo la finale) |
| `/congelamento` · `/congela N` · `/scongela N` | stato delle giornate (ricontrollate o congelate), e cambiarlo a mano |
| `/congelamento_notti` · `/congela_notte GG/MM` · `/scongela_notte GG/MM` | lo stesso, notte per notte |
| `/controllo_notte GG/MM` | rifà il controllo finale di una notte (riscarica anche se congelata) |
| `/correggi_tabellino GIOCATORE GN VALORE [GG/MM]` | corregge i fantapunti di una partita, per sempre anche se ESPN riscarica (poi `/ricalcola N` se la giornata è già calcolata); `annulla` al posto del valore torna a ESPN |
| `/update` | aggiorna subito il messaggio live della giornata in corso (o l'anteprima, se non è iniziata); mai una giornata già convalidata |
| `/fantapunti [N]` | fantapunti della giornata, per squadra |
| `/set_valid_status GIOCATORE N` | lo status di un giocatore che vale per il calcolo della giornata N, scelto tra quelli degli snapshot |
| `/calendario [N]`, `/giornata [N]`, `/live_results [N]` | come i GM |
| `/guida_admin` | questa guida |

## Registro delle azioni

Le azioni che cambiano qualcosa (calendario importato, partite e tabellini riscaricati, abbinamenti ESPN, status validi, giornate calcolate, ricalcolate e convalidate) lasciano una riga nel registro unico di tutti i bot: chi, in che veste (gm, admin, dev, sistema), cosa, prima → dopo. Sul canale log restano le righe di sempre, col nome di chi. Il registro si consulta dal bot principale (comando registro, o pannello admin → 📜 Registro); i GM vedono le righe della loro squadra.
