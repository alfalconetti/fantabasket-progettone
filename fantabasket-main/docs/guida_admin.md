# Guida admin — bot principale

Da admin puoi fare **tutto quello che fa un GM, al posto suo**: trade, tagli, rookie, DPE, decadimenti, ruoli. In più approvi le richieste dei GM e porti avanti la stagione cambiando fase.

Gli altri bot hanno la loro guida admin: **bot aste** (correzioni e aste per conto di una squadra), **loucabot** (import del calendario, ESPN, punteggi), **IPanchinari** (quintetti, panchine per conto di una squadra, riepiloghi prima della scadenza). Le fasi si cambiano solo qui.

**klra** (v7.0.0) è il bot dei sistemi di punteggio alternativi: i GM creano regole diverse e guardano come sarebbe andata. È **tutto non ufficiale** (lo dice ogni immagine e ogni messaggio) e non può scrivere niente nel database della lega: lo impedisce PostgreSQL. Non ha comandi admin; il dev ha un comando di controllo che confronta l'Ufficiale di klra coi risultati della lega. Dettagli in `fantabasket-klra/README.md`.

Si parte da **`/admin_menu`**, il pannello coi bottoni. Come il `/menu` dei GM mostra solo le voci che hanno senso nella fase corrente, più **📊 Situazione cap**: cap occupato e tetto di tutte le squadre in un colpo d'occhio.

**Se sei anche GM**, dal `/menu` e dai comandi dei GM (`/dichiarazione_ruoli`, `/cambio_ruolo`, i bottoni dei ruoli da dichiarare, le trade) agisci come GM della tua squadra, con le stesse regole di tutti: solo la tua squadra, stesse fasi e stesse scadenze (dopo la deadline dei ruoli, dal menu sei bloccato anche tu). Le operazioni "da admin" (altre squadre, dopo le scadenze, cambio forzato, Saedro diretta, eccetera) stanno solo nel pannello e nei comandi admin (per i ruoli: pannello → 🎽 Ruoli squadre, anche per la tua squadra, o `/dichiarazione_ruoli SQUADRA`).

Per trovare al volo l'id di una squadra: **`/list`** (nome, id e GM di tutte).

**I bot sono solo per la lega** (Luca, 31/10): in privato rispondono solo ai GM di teams.json, agli admin e al dev; agli altri dicono «bot riservato ai GM della lega» (se pensano sia un errore, il dev). Da un gruppo o canale che non è scritto in globals.json escono da soli appena ce li aggiungono, e lo dicono al dev: un gruppo nuovo della lega va prima messo in globals.json. Un GM nuovo è autorizzato appena è in teams.json. Al bot principale lo sconosciuto trova anche il bottone **🙋 Richiedi accesso**: la richiesta arriva al dev con i bottoni per assegnargli subito una squadra (gli altri bot lo rimandano al principale).

I comandi admin funzionano **solo in privato e nel gruppo admin**: scritti nel gruppo della lega o in un altro gruppo o canale, il bot li ignora in silenzio, anche se a scriverli è un admin (Luca, 31/10). Lì passano solo i comandi pubblici, quelli del menu `/` dei gruppi e dei GM.

---

## Le fasi della stagione

`/set_fase` (o pannello → Cambia fase) porta la lega alla fase successiva. L'ordine è sempre questo:

```
regular-season-fa → regular-season-deadline → playoff →
offseason-break → offseason-rinnovi → offseason-draft →
offseason-rfa → offseason-fa → offseason-ruoli → (ricomincia)
```

A ogni cambio di fase il bot:

- pubblica sul canale principale un annuncio con cosa si può fare nella nuova fase;
- aggiorna i menu del bot principale e del bot aste (quello delle aste entro 5 minuti);
- apre o chiude da solo il mercato FA del bot aste.

**Ai rinnovi solo con la stagione chiusa** (v7.35.4): dalla regular season, dai playoff o dal break si passa ai rinnovi (e alla stagione nuova) solo con la finale dei playoff convalidata, cioè con la campione nel tabellone di loucabot; dopo il passaggio il calcolo di loucabot guarda solo la stagione nuova.

**Entrando nel break** (v7.35.3) i 10-day ancora aperti si chiudono: sono della regular season.

**Rinnovi obbligatori, niente ritorni alla stagione prima** (v7.35.1): dalla regular season, dai playoff o dal break non si può saltare oltre i rinnovi (è lì che la stagione avanza), e da rinnovi, draft, RFA, FA o ruoli non si torna a playoff o break (la stagione avanzerebbe di nuovo). Il bot lo dice e non cambia niente. Tutti i controlli valgono anche se si tocca un «✅ Confermo» rimasto da prima.

**Alla regular season serve il calendario** (v7.34.0): dall'offseason (anche con "Salta a…") si passa a regular season solo se la stagione ha le 38 giornate con le date. Se mancano, il bot lo dice e dice a che punto è: sorteggio da fissare su loucabot (comando calendario_quando, si può solo in free agency e nella dichiarazione dei ruoli), sorteggio fissato ma non ancora fatto, o date da importare (comando importa_date di loucabot). Entrando in free agency e nella dichiarazione dei ruoli, se il calendario non è completo, il bot lo ricorda nel gruppo admin, con il punto a cui si è.

Entrando in **offseason-rinnovi** la stagione avanza di uno, per il bot principale e il bot aste. Solo arrivando dalla stagione prima (regular season, playoff o break): se torni ai rinnovi da draft, RFA, FA o ruoli con "Salta a…", la stagione resta quella.

**La fase si cambia solo da qui.** Il `/set_fase` del bot aste non fa più niente: rimanda a questo.

Per orientarsi:

- **Trade:** aperte in `regular-season-fa` e in tutta l'offseason tranne il break.
- **Free agency:** aperta in `regular-season-fa`, `offseason-fa` e `offseason-ruoli`.
- **Cap in offseason:** 165M per tutti.
- **Cap in regular season:** 150M meno le eventuali penalità della squadra, con salary floor a 115M. La penalità si imposta con `/set_cap_penalizzato team07 5` (0 per toglierla); vale per tutti e due i bot.
- **Un GM lascia:** il nuovo GM scrive /start al bot principale e preme 🙋 Richiedi accesso; al dev arriva la richiesta con **🔁 Assegna una squadra**: scegli la squadra e confermi (nome del GM preso da Telegram, si cambia da ✏️ Nomi squadre e GM). Le richieste in attesa sono anche in `/admin_menu` → 👤 Riassegna squadra. Senza richiesta: `/riassegna team07 123456789 Mario Rossi` (id della squadra da `/list`, lo user_id Telegram del nuovo GM, il suo nome). Chiede conferma; la squadra resta com'è (roster, contratti, pick, cap, storico), cambia solo chi la gestisce. Il vecchio GM perde l'accesso a tutti i bot, il nuovo lo ha subito; tutti e due ricevono un messaggio (il nuovo solo se ha già avviato il bot). Non si può dare a chi è già GM di un'altra squadra. Il nuovo GM entra da solo nella genealogia (`/genealogia_gm`), con la data.

---

## Il cambio di stagione

Alcuni passaggi di fase toccano i contratti. Per questi, anche con "Avanza", il bot prima ti mostra cosa succederà e aspetta **✅ Confermo**.

**Entrando in offseason-rinnovi** (stagione nuova). Tutti i contratti scalano di un anno; quelli finiti diventano **x0**: restano in squadra, ma non pesano su cap e slot. Il bot aggiorna la rookie scale:

- rookie al II anno: contratto nuovo con l'importo della tabella (per le pick basse l'importo è lo stesso e non cambia niente);
- rookie al IV anno: se il rinnovo era all'importo di scala sale a quello del IV anno; un rinnovo Doncic è già più alto e resta;
- fine del IV anno: Doncic d'ufficio sulla fantamedia migliore del III e IV anno, se è più alta del contratto. Il contratto diventa un x0 normale, rinnovabile come gli altri;
- rookie a fine II anno: x0, in attesa di rinnovo rookie, RFA o scadenza.

Il dettaglio arriva nel gruppo admin come file (vedi sotto, "Messaggi lunghi"). Elenca ogni rookie che cambia anno di scala, anche quelli che restano uguali, con il motivo ("stesso importo in tabella", "Doncic, la tabella dice 11"). Per i rookie a fine II anno c'è anche la stima del rinnovo rookie: scala del III anno o Doncic, con la fantamedia usata. Se un contratto rookie non torna col suo anno di scala finisce in "⚠️ Da controllare" e il bot non lo tocca.

**Prima del passaggio**, il dev può vedere lo stesso report con `/dev_stagione`, senza che venga scritto niente. Durante la stagione Doncic e rinnovi sono stime con le fantamedie di quel momento. Nello stesso passaggio il bot crea le pick del draft di 6 anni dopo per tutte le squadre (nel 2027 quelle del 2033): fino al draft dell'anno le annate scambiabili sono quindi 7.

Se la trade deadline è ancora quella della stagione prima, nello stesso passaggio ti arriva il promemoria con il comando da usare.

**Durante i rinnovi (e il draft)**, dal pannello:

- **📝 Rinnovi** → squadra: i due rinnovi normali (¼ e ½) per conto del GM, con la stessa anteprima che vede lui (importi, minimo da tabella, cap dopo il rinnovo; sopra 165M il bottone non c'è). Da qui si annulla anche un rinnovo entro 24 ore. I GM li fanno da soli con `/rinnovo` solo nella fase dei rinnovi, gli admin anche nel draft;
- **🔁 Rinnovi rookie** → squadra → giocatore: rinnovo rookie per conto del GM (scala III o Doncic, x2);
- **🔒 RFA squadre** → squadra: dichiara, cambia o toglie l'RFA. Da **📋 RFA dichiarati** vedi quelli di tutte le squadre. I GM lo dichiarano e lo cambiano da soli fino all'inizio delle aste RFA (rinnovi e draft). Ogni dichiarazione, cambio, ritiro o trade di un RFA arriva come riga sul **canale log**; sul **canale principale** c'è un solo messaggio con gli RFA dichiarati di tutte le squadre, che il bot modifica a ogni cambio. Un RFA scambiato prima delle aste perde la dichiarazione e chi l'ha ceduto può dichiararne un altro.

Il GM viene avvisato e l'annuncio sul canale riporta il tuo nome.

**Entrando in offseason-rfa.** Il bot aste apre da solo, entro 5 minuti, le aste degli RFA dichiarati. Se un RFA viene scambiato durante l'asta, i diritti passano alla nuova squadra.

**Entrando in offseason-fa.** Gli x0 non rinnovati e non dichiarati RFA scadono e tornano free agent; l'elenco esce sul canale. Gli RFA restano finché la loro asta non è conclusa.

**Entrando in regular-season-fa.** Se una squadra è sotto il salary floor ti arriva nel gruppo il comando già pronto con la penalità (2M per ogni milione sotto), per esempio `/set_cap_penalizzato team07 6`. Non scatta niente in automatico: decidi tu. Lo stesso messaggio segnala chi è sopra il tetto.

Se uno di questi passaggi fallisce, la fase resta cambiata e il messaggio di conferma te lo dice. Il dev lo ripete con `/dev_stagione rifai`: quello che era già stato fatto non si rifà.

**Messaggi lunghi.** Report ed elenchi per admin e dev (cambio di stagione, ruoli mancanti a fine dichiarazione, spalmature, controllo di coerenza, anteprime) arrivano come messaggio se sono corti. Se superano un messaggio di Telegram arriva un riassunto con allegato un file `.md` con il testo completo, creato al momento e non salvato da nessuna parte. Vale anche per gli elenchi admin e dev del bot aste.

---

## Approvare le richieste

Trade, DPE, Saedro, 10-day e decadimenti chiesti dai GM arrivano nel gruppo admin con i bottoni ✅ Approva / ❌ Rifiuta.

- Li può premere solo un admin, e funzionano anche dopo un riavvio del bot.
- **Vale la prima decisione.** Se un altro admin ha già risposto, il tuo bottone dice "già gestita" e non cambia niente: un Rifiuta arrivato dopo non annulla mai un'approvazione.
- Un GM non può mandare due richieste per lo stesso giocatore finché la prima è aperta.
- **Dopo 7 giorni senza decisione la richiesta scade** (v7.43.0): il GM lo sa e può rifarla, nel gruppo arriva l'elenco delle richieste scadute, e i bottoni del messaggio vecchio rispondono «già gestita».
- **Trade:** una proposta che i GM non hanno finito di votare in 7 giorni scade (lo sanno i GM della trade); al quinto giorno chi non ha votato riceve un promemoria coi bottoni (v7.43.1). Una trade che aspetta voi da 7 giorni non scade: nel gruppo arriva **un promemoria**, una volta sola, di nuovo con ✅ Approva / ❌ Rifiuta.

---

## Trade

Quando tutti i GM coinvolti hanno accettato, la trade arriva nel gruppo. Approvandola il bot:

1. la esegue;
2. le assegna un numero (`TRADE-2026-014`);
3. la annuncia sul canale;
4. avvisa tutte le squadre coinvolte.

Il controllo automatico guarda cap, roster, Stepien Rule e, in regular season, i ruoli minimi. Se un giocatore ha la DPE, la DPE passa con lui alla nuova squadra.

**Ufficializzare una trade già concordata:** pannello → **Trade → Import**, incolli il testo e la trade viene eseguita direttamente, senza voto.

**Tornare indietro:** `/annulla_trade_admin TRADE-2026-014` rimette giocatori, pick e diritti dov'erano, se i roster di oggi lo permettono, e avvisa tutte le squadre. Non si può se nel frattempo un giocatore scambiato ha un contratto nuovo (rinnovo, rinnovo rookie, cambio di stagione, dalla v7.35.2): se è un rinnovo, prima si annulla quello (entro 24 ore).

---

## Tagli, DPE, firme, rookie

**Taglio per conto di una squadra:** pannello → **Taglia giocatore**. Valgono le stesse regole dei GM:

- 3 tagli 1x1 gratuiti a stagione, dal quarto pesa 1M;
- in regular season niente tagli sotto i 10 giocatori o che scoprono un ruolo;
- un contratto finito (x0) non si taglia: non pesa e scade da solo all'inizio della FA.

**DPE diretta:** pannello → **DPE**. Il contratto scende del 25% (arrotondato per eccesso), il GM viene avvisato e parte l'annuncio. Conta il momento dell'approvazione:

- prima della deadline libera uno slot;
- dopo la deadline dà alla squadra un cambio ruolo gratuito "Extra DPE".

**Firma avvenuta fuori dal bot:** `/registra_firma <team_id> <importo> <anni> <nome>`. Esempio:

```
/registra_firma team07 22 2 Jalen Williams
```

Il bot rifiuta gli anni sbagliati (da 20M almeno 2 anni, da 35M obbligatori 3) e ti avvisa se la squadra finisce oltre il tetto o oltre 15 giocatori. In regular season apre anche la dichiarazione del ruolo al GM.

**Firma registrata sbagliata** (v7.20.2): pannello → **✍️ Firme registrate** (quelle degli ultimi 90 giorni) → la firma. **↩️ Annulla la firma** toglie contratto e movimento (il giocatore torna free agent, la firma sparisce dalla sua carriera), chiude la dichiarazione di ruolo aperta dalla firma, aggiorna il foglio e avvisa il GM. Per **correggere importo o anni**: `/correggi_firma ID IMPORTO ANNI` (l'ID è nella scheda della firma, il comando è già scritto lì), con gli stessi controlli di `/registra_firma` (anni minimi, Cam Thomas). Non si può più se dopo il giocatore ha avuto altri movimenti (tagliato, scambiato) o se è stato dichiarato RFA. Nel registro delle azioni restano la firma e la correzione.

**Taglio sbagliato** (v7.20.2): pannello → **✂️ Taglia giocatore** → **↩️ Annulla un taglio** (quelli degli ultimi 90 giorni) → il taglio → conferma. Il contratto torna attivo, le rate della spalmatura spariscono (o, se era gratuito, il taglio gratuito torna disponibile), il taglio sparisce dai movimenti; messaggio sul canale, avviso al GM, foglio aggiornato. Non si può se dopo il giocatore ha avuto altri movimenti (per esempio firmato da un'altra squadra). Il bot ti avvisa se la squadra finisce oltre il tetto o oltre 15 giocatori.

**Trade dopo la deadline** (v7.38.0, Luca 27/11): quando le trade sono chiuse (deadline, playoff, break) nessuna trade si esegue e i voti dei GM si fermano. Gli admin la possono solo **forzare**: «✅ Approva» nel gruppo o «Ufficializza ora» dal pannello mostrano l'avviso e il bottone **⚠️ Forza la trade**; l'annuncio dice «forzata a trade chiuse». Al cambio di fase che chiude le trade arriva agli admin l'elenco di quelle rimaste a metà.

**↩️ Annulla azioni** (v7.38.0): nel pannello una voce sola con tutto quello che si può annullare. Ogni annullamento mostra prima cosa succede, chiede conferma, lascia la riga nel registro (prima → dopo) e aggiorna i fogli; dove l'azione era stata annunciata esce anche un messaggio sul canale, e il GM riceve un avviso. Non si può annullare se dopo il giocatore ha avuto altri movimenti (trade, firma, taglio…): il bot dice perché.
- **🏁 Decadimento**: il contratto torna attivo, tornano le spalmature tolte (anche quelle delle altre squadre, per ritiro o altra lega), torna dichiarato l'RFA revocato dal decadimento (se la squadra non ne ha dichiarato un altro); la Cam Thomas exception non vale più. I decadimenti di prima della v7.38.0 che avevano tolto spalmature agli altri non si annullano (quelle righe non erano salvate). Anche da 🏁 Decadimento → ↩️.
- **👋 Ritiro di un free agent** (`/ritiro_fa`): tornano le spalmature tolte.
- **🏥 DPE**: torna l'importo pieno e, se era prima della deadline, il giocatore torna a occupare lo slot (il bot avvisa se ora la squadra sfora); una DPE dopo la deadline non si annulla se il suo cambio ruolo extra è già stato usato (prima si annulla quel cambio). Anche da 🏥 DPE → ↩️.
- **🏀 Attivazione dei diritti 2nd**: via il contratto, la squadra ha di nuovo i diritti. Anche da 🏀 Attiva diritti → ↩️.
- **🔁 Cambio ruolo**: il giocatore torna al ruolo di prima e il cambio torna disponibile; solo l'ultimo cambio del giocatore (per uno più vecchio si annullano prima quelli dopo), e una Saedro già finita no. Anche da 🔁 Cambi ruolo → ↩️.
- **🔁 Rinnovo rookie** (III-IV): torna il contratto rookie di prima, finito, di nuovo da rinnovare o da dichiarare RFA; solo nella stagione.
- **✂️ Taglio**, **✍️ Firma registrata** e **📝 Rinnovo** (¼ e ½, entro 24 ore) come prima.
Restano fuori: le trade (`/annulla_trade_admin`), le penalità (⚠️ Penalità → revoca), i 10-day (⏱ 10-day) e le firme da asta (nel bot aste, col comando annulla_firma_asta, che riapre l'asta). Un ruolo assegnato o estratto dal bot si corregge con un cambio **forzato** (🔁 Cambi ruolo).

**Rookie:** pannello → **🏀 Attiva diritti** → squadra → giocatore. Il contratto è quello della rookie scale, in qualsiasi fase.

I diritti delle seconde al secondo anno scadono 10 giorni prima della trade deadline, che si imposta ogni stagione con `/trade_deadline 05/02/2027` (senza data ti mostra quella attuale e quando scadono i diritti). La data deve cadere nella stagione in corso:

- nei 3 giorni prima ti arriva un avviso nel gruppo;
- il giorno della scadenza arriva il bottone **Conferma scadenza**, che libera i giocatori e lo annuncia.

**10-day contract** (solo nella fase regular-season-fa). La richiesta del GM arriva nel gruppo con le regole e i giocatori della squadra nel ruolo da coprire, con lo status dell'ultimo snapshot ESPN: si approva solo se nessuno di loro è disponibile (OUT o fuori dalle rotazioni). Il bot controlla da solo il resto: una volta a stagione per squadra, al massimo due squadre per giocatore, free agent, ruolo tra le sue posizioni eleggibili.

- Pannello → **⏱ 10-day**: quelli in corso con la scadenza, **✍️ Firma un 10-day** (scrivi il nome, poi giocatore, squadra e ruolo: firma subito, senza richiesta) e **⏹ Chiudi ora** accanto a ognuno per chiuderlo prima (chiede conferma; annuncio sul canale e avviso al GM, il giocatore torna free agent). Lo stesso da comando: `/firma_10day_admin NOME`.
- Scade da solo: dopo 10 giorni dalla firma, ma solo quando è convalidata l'ultima giornata in cui era in squadra (se i 10 giorni finiscono a giornata in corso, o prima della sua convalida, aspetta la convalida). Annuncio sul canale e avviso al GM.
- Non pesa sul cap, non occupa uno slot, non conta per i minimi dei ruoli; non si taglia, non si scambia, niente DPE. Non registrarlo mai con `/registra_firma`.

---

## Il draft

Dalla v7.27.0 (Luca, 23/11). Nel pannello, nella fase draft, il sottomenu **🏀 Draft** (avvia, pausa e ripresa, ricontatta il GM, ordine, controllo di cap e slot); il resto si scrive coi comandi:

- **Sanzioni** (v7.27.1): al passaggio a **offseason-break** il bot conta le penalità della stagione e manda il riepilogo con ✅ **Conferma e pubblica**. L'effetto si decide al momento della lottery, da chi ha le proprie pick: propria 1st e 2nd → tutte e due −1 ogni 3 penalità; solo la 1st → la 1st; solo la 2nd → la 2nd e cap −1M ogni 4; nessuna → cap −1M ogni 3 (il cap lo applicate voi con `/set_cap_penalizzato`, il bot lo ricorda a fine lottery).
- **Lottery** (v7.27.1): al passaggio alla **fase draft** il bot ricorda di fissarla con `/lottery_quando GG/MM HH:MM` (ora di Roma, almeno 10 minuti avanti; serve la classifica finale, che loucabot salva al blocco del tabellone dei playoff, quando pubblica anche le odds). Sul canale l'annuncio con il round drand, i seed, l'impronta del codice, il link al round e il comando per rifarla, e allegati il codice e le istruzioni (`LEGGIMI.txt`). Con `py_ecc` (nel bot c'è) verifica anche la firma BLS del round. All'ora il bot legge il round (se non c'è ancora aspetta), estrae e svela una pick al minuto dalla 12ª alla 1ª, già con le discese; alla fine scrive l'ordine dei due giri del draft. `/lottery_stato` dice a che punto è; le odds, anche «se finisse oggi», le mostra loucabot.
- `/draft_ordine 1` (e `/draft_ordine 2`) con sotto 24 righe: **solo per correggere** l'ordine scritto dalla lottery (la squadra o il GM di chi era la pick, con `-1` se è scesa per le penalità, es. `13 SQUADRA -1`). Si rifà finché il draft non parte.
- `/draft_avvia` (o ▶️ nel sottomenu): solo nella fase draft e con tutti e due i giri. Sul canale l'ordine; al GM che tocca un messaggio in privato.
- Il GM scrive `/scelgo NOME`; nel gruppo admin arriva con ✅ **Approva** e ↩️ **Chiedi un altro nome**. Se il nome va solo sistemato: `/draft_nome NOME GIUSTO`, poi ✅. Se nell'anagrafica c'è già un giocatore con quel nome il bot lo dice: approvando si usa quello.
- Dopo l'approvazione `/draft_da COLLEGE O CLUB` (solo per l'annuncio, non si salva): la scelta è fatta. La 1st si firma alla rookie scale della posizione (`rookie_scale` nelle impostazioni, colonna del I anno), anche sopra il cap; la 2nd diventa diritti. Poi l'annuncio, l'ordine aggiornato e il GM dopo; a fine giro l'immagine sul canale.
- `/draft_scegli NOME`: scegli tu per la squadra che tocca (poi `/draft_da`). `/draft_correggi NUMERO NOME`: corregge il nome di una scelta già fatta. `/draft_pausa`, `/draft_riprendi`.
- **Cap e slot**: al passaggio alla fase draft il bot manda al gruppo admin chi sforerebbe scegliendo con tutte le 1st che ha in mano (con l'ordine fatto la scala della posizione, se no la più bassa); lo stesso dopo ogni trade in quella fase. Non blocca niente. `/draft_controllo` (o 📊 nel sottomenu) quando vuoi.
- Le **protezioni** («protetta 1-4», solo 1st, solo chi cede la propria pick la prima volta) le scrivono i GM nella trade; scattano da sole al draft.

## Decadimenti e spalmature

Le richieste dei GM arrivano nel gruppo. Per farne uno direttamente: pannello → **🏁 Decadimento** → squadra → giocatore → motivo. Il motivo cambia cosa succede alle spalmature, cioè ai soldi che restano sul cap di chi l'aveva tagliato:

| Motivo | Contratto | Spalmature passate |
|---|---|---|
| Ritiro | chiuso | spariscono, per **tutte** le squadre |
| Altra lega | chiuso | spariscono, per **tutte** le squadre |
| ✂️ Cam Thomas exception | chiuso | restano |
| Altro | chiuso | restano |

**Causa sbagliata? Si corregge** (v7.19.0). Pannello → **🏁 Decadimento** → **✏️ Correggi la causa di un decadimento** → il decadimento (ultimi 6 mesi) → la causa giusta → conferma, che dice gli effetti. Tra Altro e Cam Thomas cambia solo la causa (con Cam Thomas vale il minimo per rifirmarlo); passando a Ritiro o Altra lega si tolgono anche le spalmature delle altre squadre. Da Ritiro o Altra lega si può passare solo all'altra delle due: le spalmature tolte agli altri non si rimettono da sole (serve il dev). Resta la riga nel registro e sul canale esce un messaggio di correzione.

**Cam Thomas exception.** Prima di approvare controllate che il giocatore sia stato tagliato in NBA e sia senza squadra da almeno un mese, con il mercato NBA aperto (per chi è rimasto senza squadra a cavallo di due stagioni, almeno 10 giorni dopo l'inizio della stagione). Per un anno dal decadimento la squadra che l'ha fatto decadere lo paga almeno al contratto di allora: in FA è il minimo dell'asta e di `/registra_firma`, e dalla v7.29.3 anche quando lo riottiene via trade (cap, roster e controlli della trade contano il massimo tra i due contratti; per le altre squadre vale il suo).

**I casi li trova il bot** (v7.30.0, Luca 26/11). Ogni mattina alle 9:10, dopo i roster ESPN, guarda i giocatori a contratto (10-day esclusi) senza squadra NBA e conta, con le **date NBA** (non quelle della lega), **30 giorni senza squadra a mercato NBA aperto**: il mercato è aperto dall'inizio della free agency NBA (1° luglio) alla **trade deadline NBA**, e i giorni tra la deadline e il 1° luglio non contano. Si può decadere non prima di **10 giorni dopo l'inizio della regular season NBA**. Quindi: tagliato a novembre, dopo 30 giorni; tagliato a ottobre in preseason, dopo 30 giorni (non prima di 10 giorni di regular season); tagliato d'estate, 10 giorni dopo l'inizio della regular season; tagliato a metà gennaio senza arrivare a 30 entro la deadline, o a marzo, si riprende a contare dal 1° luglio e decade 10 giorni dopo l'inizio della regular season dopo. Quando un giocatore può decadere arriva nel gruppo admin «✂️ Cam Thomas exception possibile», una volta sola per contratto, col bottone **🏁 Decadimento Cam Thomas** che apre la conferma. Ai GM non arriva niente. La decisione resta vostra, caso per caso: il bot non sa se è passato a un altro campionato (allora il motivo è «altra lega»). Nella conferma del decadimento con questo motivo, anche quando la chiede un GM, c'è la riga «senza squadra NBA dal …; può decadere dal …». La trade deadline NBA si imposta ogni stagione con `/deadline_nba GG/MM/AAAA` (senza argomenti dice qual è; il lunedì il bot la chiede se manca). Chi era già senza squadra prima del 23/10/2026 conta da quel giorno («almeno dal»), quando il bot ha cominciato a registrare i cambi di squadra NBA.

Se la stessa squadra lo rifirma entro un anno deve dargli almeno il contratto di prima. Questo lo controllano i bot da soli, sia `/registra_firma` sia il bot aste.

**E se si ritira uno che non ha più contratto?** Esempio: Rossi aveva tagliato Kevin Durant due anni fa e ha ancora 6M di spalmatura su questa stagione. Durant si ritira, ma è free agent, quindi nessuno ha un contratto da far decadere. In quel caso:

```
/ritiro_fa Kevin Durant
```

Le spalmature dalla stagione corrente in poi smettono di pesare su chiunque l'avesse tagliato.

**Come accorgersene.** Il 1° di ogni mese alle 9:45 arriva nel gruppo il **report spalmature**: tutti i free agent che pesano ancora sul cap di qualcuno, con l'ultima partita rilevata su Basketball-Reference. Se uno non gioca da mesi, controllate e usate `/ritiro_fa`. Lo stesso report si chiede quando si vuole con `/report_spalmature`.

---

## Ruoli

### Posizioni eleggibili

- **`/import_posizioni_eleggibili`** carica il CSV `yahoo_id;nome;team;posizioni` preso da Yahoo. Ti mostra un'anteprima (abbinati, posizioni cambiate, nomi ambigui, giocatori sotto contratto senza posizioni) e salva solo quando confermi.
- **`/set_posizioni_eleggibili Jokic C,PF`** corregge un singolo giocatore. Le posizioni si possono scrivere anche `C, PF`, `C PF` o `C/PF` (dalla v8.3.4; prima con gli spazi restava solo l'ultima). Se il ruolo del giocatore non è tra le posizioni nuove, la risposta lo dice subito (⚠️), dalla v8.3.5.
- **Bref alla vigilia** (v7.6.0): oltre al giro delle 12, alle 20 (`orari.bref_vigilia`; se la prima partita è prima delle 21, un'ora prima della prima partita) della sera in cui stanotte inizia una giornata con squadre NBA a media (cioè dopo che si è giocata l'ultima notte della giornata prima) il bot riscarica Basketball-Reference, perché chi prende la media prende la fantamedia di bref; nel canale log «🌙 Bref alla vigilia» con le giornate e le squadre, poi il solito riepilogo.
- **Posizioni mancanti:** ogni mattina alle 9:15 (`orari.report_posizioni`) il bot scrive in privato al dev (non al gruppo admin) l'elenco dei giocatori senza posizioni eleggibili, prima quelli sotto contratto e poi i free agent della lista FA del bot aste (gli stessi: con partite quest'anno o l'anno scorso, e dopo lo switch, quando il 70% dei firmati ha giocato, solo quest'anno); se è lungo arriva come file. Lo manda **solo se è cambiato** dall'ultima volta (una firma nuova, un import che le sistema); il lunedì lo ripete finché manca qualcuno. Quando vuoi: **`/posizioni_mancanti`**. Senza posizioni un giocatore non ha ruoli possibili. Se un GM apre un'asta FA per uno senza posizioni, il bot aste lo segnala subito al gruppo admin col comando già scritto.
- **`/data_erminio Jokic 03/11/2026`** dice al bot quando Yahoo ha aggiunto l'ultima posizione. La finestra Erminio di 14 giorni parte da lì; senza, parte dalla data dell'import. Se il giocatore è sotto contratto e la finestra è ancora aperta, **il GM riceve un messaggio** con le posizioni nuove, fino a quando può fare il cambio Erminio e come (`/cambio_ruolo`).

### Dichiarazione di inizio stagione

1. **Prima di entrare nella fase**, imposta la scadenza con `/deadline_ruoli 20/10/2026 23:59`. Così l'annuncio esce già con la data.
2. **Durante la fase:**
   - pannello → **🎽 Ruoli squadre** mostra chi ha finito (✅), chi è a metà (🟡) e chi non ha iniziato (❌), e ti fa dichiarare al posto di qualsiasi squadra;
   - ogni giorno alle 17 arriva un riepilogo sul canale log;
   - il giorno prima della deadline i GM in ritardo ricevono un promemoria.
3. **All'uscita dalla fase** arriva nel gruppo l'elenco di chi è rimasto senza ruolo. Da regolamento, il ruolo si estrae a caso tra quelli possibili.

### Controllo dei dati

**`/report_dati`** (o pannello → **🩺 Controllo dati**) manda un file Markdown con tutto quello che può rompere il calcolo o i controlli, da guardare prima di ogni giornata e dopo mercato e trade. Un riepilogo (✅ o quante cose da guardare) e una tabella per controllo:

- **senza id ESPN**: i loro punti non contano (si abbinano su loucabot);
- **ruoli**: senza posizioni eleggibili, senza ruolo in stagione, ruolo non più tra le eleggibili, squadre che non possono rispettare i minimi;
- **squadre**: sopra il cap, sotto il floor in stagione, troppi o troppo pochi giocatori;
- **contratti**: importo non positivo, 10-day scaduti e ancora attivi;
- **anagrafica**: senza data di nascita, mai visti su basketball-reference. A parte, con ℹ️ e senza contare tra le cose da guardare, i rookie al primo anno (draft della stagione) e gli esordienti NBA (0 anni di esperienza su ESPN): è normale finché non debuttano. Gli altri di solito sono fermi da tempo (infortunio lungo, senza squadra) o hanno il nome diverso da quello di bref;
- **registro**: il controllo di coerenza della notte (anche i contratti finiti ancora attivi fuori dalle fasi dei rinnovi).

Non corregge niente.

### Report dei ruoli

**`/report_ruoli`** (o pannello → **🎽 Ruoli squadre** → **📄 Report ruoli (.md)**) manda un file Markdown con la situazione dei ruoli di tutte le squadre in quel momento, in qualsiasi fase. In cima il riepilogo della lega: per ogni squadra quanti PG, SG, SF, PF e C, guardie, ali e centri rispetto ai minimi, giocatori senza ruolo, dichiarazioni in sospeso, cambi ordinari usati e lo stato dei minimi (✅ rispettati · 🟡 non ancora, ma i giocatori senza ruolo li possono coprire · ❌ mancano posti anche con la scelta migliore). Poi una tabella per squadra con ogni giocatore: ruolo, posizioni eleggibili e note (10-day, Saedro in corso, dichiarazione da fare entro, bozza non confermata, Erminio possibile, ruolo non più tra le eleggibili). Non cambia niente.

### Durante la stagione

**Ruoli dopo trade e firme.** Pannello → **⏳ Ruoli in sospeso** mostra le dichiarazioni ancora aperte, e puoi farle tu al posto del GM. Dopo 48 ore il bot estrae il ruolo da solo. Dopo una trade sul canale principale c'è **un solo messaggio** con i ruoli di tutti i giocatori arrivati, che si aggiorna da solo (dichiarati dal GM o da te, assegnati in automatico, estratti); per le firme resta un annuncio per giocatore.

**Cambi ruolo per conto di una squadra.** Pannello → **🔁 Cambi ruolo** → squadra, solo in regular season e playoff:

- **ordinario**: conta nel contatore della squadra;
- **Erminio**;
- **Saedro** diretta;
- **forzato**: non conta e i minimi di ruolo sono solo un avviso; esiste solo qui.

**Richieste Saedro.** Arrivano nel gruppo con l'elenco dei giocatori della squadra in quel ruolo: si approvano se nessuno è disponibile (OUT o fuori rotazione).

**Free agent firmato senza posizioni eleggibili.** Arriva un avviso. Imposta le posizioni con `/set_posizioni_eleggibili` e poi dai il ruolo con un cambio forzato.

**Titolare su Yahoo in un ruolo non comunicato.** Si sistema a mano con un cambio forzato.

---

## Basketball-Reference e date di nascita

Ogni giorno alle 12 (orario in `config/settings.json`, `"orari": {"bref": "12:00"}`), in regular season e playoff, il bot scarica le statistiche da Basketball-Reference, aggiorna il foglio **BrefRaw** e scrive sul canale log quanti giocatori ha aggiornato e chi ha cambiato squadra NBA.

I giocatori nuovi, che non sono ancora nell'anagrafica, arrivano al dev con ✅ Crea tutti / ❌ Ignora. Accanto a ognuno ci sono i nomi simili già presenti, per evitare doppioni. Quando un nome di bref si abbina a un giocatore sotto contratto (in automatico o col bottone 🔗), il foglio **Roster** si risincronizza subito: usa il nome di bref per agganciare le statistiche.

**Date di nascita:**

- una alla volta: `/set_nascita Victor Wembanyama 04-01-2004`;
- tante insieme: `/set_nascita` seguito da una riga per giocatore.

Se il nome non è esatto il bot propone i candidati coi bottoni, non indovina mai da solo.

**`/nascite_mancanti`** elenca chi è sotto contratto senza data, in un blocco da copiare, completare e rimandare. Lo stesso elenco arriva al dev ogni lunedì.

---

## Gruppo di audit

Dalla v7.29.0 (Luca, 25/11) i messaggi lunghi e periodici vanno in un **gruppo di audit**, così nel gruppo admin resta quello su cui c'è da fare qualcosa.

- **Come si imposta.** I bot escono da soli dai gruppi che non sono in `globals.json`, quindi prima va scritto l'id: aggiungi il bot principale al gruppo nuovo, lui esce e ti scrive in privato l'id del gruppo (`-100…`); mettilo in `globals.json` come `"audit_group_id"`, poi aggiungi al gruppo il bot principale, loucabot e IPanchinari, che ora restano. Il link d'invito: `/gruppo_audit@BOT_PRINCIPALE https://t.me/+…` scritto nel gruppo (oppure `"audit_group_link"` in `globals.json`). I bot rileggono `globals.json` quando cambia, senza riavvio. In privato `/gruppo_audit` dice com'è impostato. Il link compare nel pannello admin e nella proposta della giornata.
- **Nel gruppo di audit:** l'anti-tanking, il dettaglio di tutti i punteggi del calcolo, i controlli dei tabellini (anche il controllo finale delle 20 coi bottoni ✅/❌), i cambi della sincronizzazione delle 8:30, il riepilogo e la chiusura delle giornate di IPanchinari, il backup settimanale, i diritti in scadenza, il report mensile delle spalmature.
- **Nel gruppo admin:** trade, la proposta della giornata in breve (da convalidare, gli 0 da controllare, le partite close, il link al dettaglio), le richieste dei GM che aspettano una decisione (DPE, ruoli, nomi del draft, 10-day, sanzioni, playoff), le penalità per le panchine mancanti.
- Finché il gruppo di audit non è impostato, tutto resta nel gruppo admin.

## Penalità

Dal pannello admin **⚠️ Penalità** (o **`/penalita_admin`**; dalla v9.4.5 `/penalita` è uguale per tutti, la propria squadra da guardare, e agli admin ricorda sotto `/penalita_admin`): ➕ Nuova penalità → squadra → scrivi la **motivazione** → anteprima → ✅ Conferma. Il bot la pubblica sul canale principale («Penalità a SQUADRA — la Nª della stagione» con la motivazione), la manda ai GM della squadra, scrive una riga sul canale log e aggiorna il foglio Scelte, dove sotto il GM compare «Penalità: N».

Le penalità si sommano nella stagione e ripartono da zero con la stagione nuova (lo storico resta). Gli effetti del regolamento (posizioni in meno al draft, cap ridotto con `/set_cap_penalizzato`) si applicano a mano: il bot le registra soltanto.

**Panchine mancanti** (v7.28.3, Luca 25/11): quando IPanchinari chiude una giornata, per le squadre senza panchina arriva nel gruppo admin «📋 Panchine mancanti» con un bottone per squadra: **⚠️ SQUADRA** dà subito la penalità con motivazione «Mancata panchina giornata N» (canale, GM, log, foglio come le altre; si revoca dal pannello), **✖️ niente** la lascia perdere. Il messaggio si aggiorna con cosa è stato deciso.

Dal pannello, 📋 sulla squadra mostra l'elenco con 🗑 Revoca: dopo la conferma il messaggio sul canale diventa «revocata», i GM e il log vengono avvisati e il conteggio scende. `/penalita SQUADRA` mostra quelle di una squadra; `/penalita_admin SQUADRA` anche le revocate, barrate, con 🗑 Revoca.

---

## Fogli Google

Il bot aggiorna i fogli dopo ogni operazione:

- **Roster:** ruoli, cap con penalità, tagli e cambi ruolo usati, DPE. I contratti finiti (x0) non compaiono, perché non pesano; l'RFA dichiarato c'è, con la sigla A. I giocatori hanno il **nome di Basketball-Reference** (quello delle righe di BrefRaw, a cui si agganciano le formule; per chi non ce l'ha il nome dei bot): chi ha i due nomi diversi lo trovi nel controllo dei dati (`/report_dati`, «Nome sul foglio Roster diverso da quello dei bot»).
- **Scelte:** pick e diritti, con il tag `[STEPIEN]`; sotto il GM «Penalità: N» se la squadra ne ha in questa stagione.
- **BrefRaw:** le statistiche del mattino.

Se sembrano indietro, il dev può forzare un aggiornamento completo con `/sync_sheets`.

---

## Registro delle azioni

Tutto quello che cambia qualcosa, in tutti e quattro i bot, lascia una riga nel **registro delle azioni**: chi l'ha fatto, in che veste (**gm**, **admin**, **dev**, **sistema** per i job automatici), cosa, su quale squadra e giocatore, com'era prima e com'è dopo. Dal pannello admin **📜 Registro** (gli ultimi 7 giorni) o **`/registro`** coi filtri, in qualsiasi ordine: un numero di giorni (`/registro 30`), una squadra (nome, id o GM), un giocatore, una veste (`admin`), un bot (`principale`, `aste`, `loucabot`, `ipanchinari`), `@username` per chi l'ha fatto, altro testo per l'azione (`/registro taglio`). Dalla v7.13.0 anche come `/giocatori`: chiavi `squadra:`, `giocatore:`, `chi:`, `bot:`, `veste:`, `azione:`, `testo:` (cerca in oggetto, prima → dopo e nota), `giorni:`, `dal:GG/MM`, `al:GG/MM/AAAA`; più valori con la virgola valgono in «o» (`bot:aste,loucabot`), un `-` davanti nega (`-sistema`), `|` o `oppure` separa gruppi alternativi (`squadra:SQUADRA1 taglio | squadra:SQUADRA2 trade`); se una parola è sia una squadra sia un giocatore il bot chiede la chiave; `/registro aiuto` per l'elenco. Arriva un file Markdown coi filtri capiti in cima, al massimo 500 righe, dalla più recente.

La veste la decide il flusso, non chi sei: dal `/menu` normale sei **gm** anche se sei admin; dal pannello e dai comandi admin sei **admin**. Le azioni da admin e da dev vanno anche sul canale log del bot dove le fai, in un formato unico (`🛠 admin Nome · azione · squadra`, sotto `oggetto: prima → dopo`); quelle dei GM e dei job restano nel registro, per non fare rumore. Su loucabot e IPanchinari le azioni admin avevano già la loro riga sul log col nome: quella resta com'è. Un GM con `/registro` vede solo le righe della sua squadra, comprese le azioni degli admin su di essa.

Il registro si tiene per sempre. Le azioni fatte prima della v6.0.0 non ci sono (per quelle restano i movimenti in `/team_diff` e i canali log).

## Varie

**Orari dei job.** In `config/settings.json`, sotto `"orari"` (ora di Roma, "HH:MM"), si cambiano senza un rilascio: per esempio `"orari": {"bref": "11:00", "calcolo": "07:45"}`. L'elenco con i valori di partenza è in `shared/regole.py` (`ORARI`). I job giornalieri li leggono all'avvio: dopo un cambio riavvia il bot (`docker compose restart bot-main`, `loucabot`, …); il blocco delle panchine e il promemoria dei quintetti di IPanchinari valgono subito.

- **`/settings`** (anche dal pannello admin, «⚙️ Impostazioni»): le impostazioni di gioco divise per argomento (cap e roster, contratti, ruoli, tagli/DPE/10-day, partita, Quasi NBA Cup, fantapunti, aste, sistema, tabelle), col nome in italiano, il valore di adesso e l'unità; *(default)* vuol dire che nel file non c'è e vale il valore del regolamento. Tocchi una voce, scrivi il nuovo valore (con i limiti indicati; la virgola va bene), vedi l'anteprima vecchio → nuovo e confermi. Ogni modifica va sul canale principale e sul canale log (con chi l'ha fatta), e i bot la usano subito, senza riavvio. Scorciatoia: `/settings chiave valore` (es. `/settings salary_floor 115`, `/settings pesi_fantapunti.dreb 1,5`), sempre con conferma. Le tabelle (rookie scale, minimi dei contratti) si vedono ma si cambiano nel file. **Playoff** (v7.10.0): al meglio di quante partite le serie di ogni turno (5, 5, 5, 7). **`/set_fase` verso «🏆 Playoff»** si può solo con l'ultima giornata di regular season convalidata e il calendario dei playoff importato in loucabot; poi la bozza del tabellone arriva nel gruppo admin (guida admin di loucabot). **Quasi NBA Cup** (v7.9.1): inizio e fine della qualificazione, giorno e mese (default 30/10 – 27/11), nell'anno in cui inizia la stagione; una data impossibile vale come il default. Le qualificate sono sempre 4 (il tabellone è semifinali e finale).
- **Pesi dei fantapunti**: si cambiano uno per uno da «🧮 Fantapunti» (di solito dopo la riunione di giugno). Valgono subito per i tabellini nuovi; per ricalcolare quelli della stagione già scaricati il dev lancia il comando dev di loucabot che ricalcola i fantapunti (`dev_ricalcola_fp`). Le giornate convalidate restano come sono.
- **Nomi di squadre e GM**: `/edit_team [SQUADRA]` o «✏️ Nomi squadre e GM» nel pannello admin. Scegli la squadra (o la scrivi: basta una parola del nome o del GM), poi ✏️ Nome squadra o ✏️ Nome GM e scrivi il nuovo (massimo 40 caratteri). Vale subito in tutti i bot; finisce nel registro e sul canale log col tuo nome. I GM cambiano i propri con `/my_team`. Col bottone **🏷️ Alias** (solo admin) gli alias della squadra: soprannomi del GM, abbreviazioni, vecchi nomi, separati da virgola (es. «Gigi, Lakers, LAL»); «-» li toglie. Massimo 8, da 2 a 30 caratteri; un alias uguale al nome, al GM o all'alias di un'altra squadra viene rifiutato. Valgono in tutti i bot ovunque si scrive una squadra.
- **`teams.json`** (condiviso con gli altri bot) contiene nomi, GM e colori; i bot lo rileggono a ogni uso, quindi le modifiche valgono subito. I loghi stanno in `config/loghi/{team_id}_logo.png`.
- **`/annulla_admin`** esce da un'operazione admin rimasta bloccata.

**Backup:**

- completo (database, aste, config, secrets cifrati) alle 00 e alle 12 sul canale log;
- ogni sabato alle 00:30 anche nel gruppo admin.

Come si ripristina: `docs/RECOVERY.md` nella cartella principale del repo.

**Date nei comandi.** Ovunque ci sia una data va bene GG/MM/AAAA, GG/MM/AA o AAAA-MM-GG, con `-`, `/` o `.` (20/10/2026, 20-10-26, 2026-10-20). Con l'anno a 2 cifre è sempre giorno, mese, anno.

## Mini app e dashboard

Dalla mini app «Quasi Fanta» (veste Admin, scheda 🛠 Gestione) fai dal telefono quasi tutto quello che c'è qui: le voci del
pannello admin, i quintetti e le panchine di tutte le squadre (con «Avvisa il GM» e la correzione da admin a giornata
in corso), il **controllo veloce su Yahoo** e il calcolo con la convalida. Ogni azione la fa il bot, come da Telegram, e va
sul canale log. Guida: `fantabasket-miniapp/docs/guida_admin.md`. La dashboard è di Luca: `fantabasket-dashboard/docs/guida_admin.md`.
