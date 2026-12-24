# Regole del codice web (dashboard e mini app)

Dalla v9.4.17 (Luca 24/12: «sulla parte web ci capisco 0 quindi vedi tu come organizzare il codice e dai delle regole da
rispettare»). Valgono per `fantabasket-dashboard/` e `fantabasket-miniapp/`, e per le azioni dei bot che li servono
(`dashboard_azioni.py`). Le prove ne controllano una parte (in fondo).

## 1. Come è fatto

```
fantabasket-miniapp/
  app.py            FastAPI: accesso (firma di Telegram, sessione), limiti, AZIONI ammesse, coda, immagini
  static/
    index.html      solo struttura: nessuno script inline, i file in ordine
    stile.css       un solo foglio, variabili del tema di Telegram
    lente.js        lo zoom delle immagini (uguale nella dashboard)
    core.js         stato S, chiamate (api, az, invia), fogli, navigazione (vai, indietro), chip
    parametri.js    gli argomenti dei comandi che li accettano
    <schermata>.js  uno per schermata: home, simula, squadra, stagione, lega, giocatori, giornata, mercato, aste,
                    gestione, giochi, altro
    avvio.js        per ultimo: accesso e prima schermata
fantabasket-dashboard/
  app.py            FastAPI: password, sessioni, CSP, pagine dati, coda
  static/           tema.js (prima di disegnare), app.js, pagine.js, lettore.js (+ marked e DOMPurify copiati qui)
```

Sono script classici, non moduli: condividono le variabili globali e si caricano nell'ordine di `index.html`. Un file
nuovo va in tre posti: `static/`, `index.html` e `STATICI` in `app.py` (la prova controlla che coincidano).

## 2. Le regole

1. **Le schermate non scrivono mai nel database.** Quello che cambia qualcosa (trade, offerte, quintetti, tagli…) passa
   dalla coda come comando, testo o bottone del bot (`lancia`, `invia`, `sequenza`): stessi controlli, stesse conferme,
   stesso registro. Le regole della lega stanno in un posto solo, nei bot.
2. **Le letture veloci sono azioni.** Una funzione in `dashboard_azioni.py` del bot (solo lettura), registrata in
   `AZIONI` del bot e, per la mini app, in `AZIONI` di `app.py` con i ruoli che la vedono e `propria` se un GM deve
   vedere solo la sua squadra. Senza la riga in `app.py` la mini app non la chiede.
3. **Ogni testo che viene dai dati passa da `E()`** (c'è in tutte e due: mini app e dashboard) prima di finire
   in `innerHTML`. L'HTML dei bot (messaggi di Telegram) passa dal convertitore che tiene solo i tag di Telegram; il
   markdown del lettore passa da DOMPurify.
4. **Niente gestori inline e niente script inline.** Mai `onclick="…"`, `onerror="…"` o `<script>…</script>` nel markup:
   la Content-Security-Policy li blocca. Gli eventi si collegano dopo aver disegnato (`el.onclick = …`,
   `querySelectorAll(…).forEach(…)`); per le immagini che non arrivano c'è l'ascoltatore unico in `core.js`
   (`data-via`).
5. **Niente risorse da altri siti.** Script, stili, font e immagini solo da `/static` e `/img` (l'unica eccezione è
   `telegram-web-app.js` nella mini app). Una libreria si copia nel repo con la versione nel nome del commento.
6. **Le immagini passano da `/img`** con il gettone, e i nomi dei file si controllano con le regex di `app.py`.
7. **Un comando che accetta argomenti non parte «nudo» da un bottone** se l'argomento cambia la risposta: va in
   `PARAMETRI` (`parametri.js`) con le sue voci (squadra, giornata, anno…), oppure il bottone porta già l'argomento.
   Le scorciatoie che parlano della tua squadra usano `chipDiretto` (Luca 24/12: «i comandi con degli argomenti di
   squadra comunque da qualche parte devono prenderli»).
8. **Le schermate nuove** che non sono una scheda in basso (aste, simulatore) si aprono con `vai("nome")`, sono in
   `vai()` di `core.js` con la scheda sotto cui stanno, e tornano indietro col tasto di Telegram come le altre.
9. **Righe fino a 140 caratteri** nel codice nuovo, come nei bot; nomi e commenti in italiano; il perché nei commenti
   con la versione e, quando c'è, la richiesta di Luca («v9.4.17 (Luca 24/12: «…»)»). Niente nomi veri di squadre o GM
   nel codice.
10. **Colori:** nella mini app le variabili del tema di Telegram (`--acc`, `--card`, `--testo`…), mai un colore fisso per
    il testo normale; nella dashboard il tema scuro lo genera `strumenti/tema_scuro_dashboard.py` (non si tocca a mano
    sopra il segno FINE).
11. **Stato nel browser:** nella mini app niente `localStorage` per dati della lega (solo preferenze: il colore e la veste);
    tutto il resto si chiede ai bot.
12. **Prima un mockup** con nomi veri per ogni cambiamento grafico, poi il codice.

## 3. Cosa controllano le prove

- `tests/dashboard/miniapp.py`: i file di `index.html` sono quelli di `STATICI`, lente e core per primi, avvio per
  ultimo; la CSP c'è; nessun `on…="` nel markup e nessuno script inline; il completamento dei free agent e il conto del
  simulatore, con le funzioni vere dei file eseguite in node.
- `tests/dashboard/dashboard_app.py`: CSP, cookie Secure/HttpOnly/SameSite, niente script inline (il tema è in `tema.js`).
- `tests/dashboard/dashboard_azioni.py`: le azioni dei bot (dati, permessi, errori).
