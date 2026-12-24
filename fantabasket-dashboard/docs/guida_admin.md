# Guida admin — dashboard

La dashboard è di Luca (il Dev): un browser con tutti i bot, solo in casa e nella tailnet, con la sua password. Gli admin
non la usano direttamente: per loro c'è la **mini app** (scheda 🛠 Gestione, guida admin della mini app), che fa le stesse
cose della parte «admin» della dashboard dal telefono.

Questa guida serve a Luca quando usa la dashboard **al posto di un admin** (Utenti → Impersona), e a chiunque voglia sapere
cosa può fare la dashboard per la gestione della lega.

---

## Cosa c'è per la gestione

- **Strumenti**: tutti i comandi admin dei bot (livello «admin» accanto al nome), con i loro bottoni e le conferme, come su
  Telegram. Per esempio `/admin_menu`, `/set_fase`, `/penalita_admin`, `/controllo_quintetto`, `/calcola`…
- **Giornata → Quintetti e panchine**: tutte le squadre con quintetto, panchina, controllo su Yahoo, «solo bot» e problemi;
  i filtri per vedere subito chi manca. I costruttori di panchina e quintetto (`/panchina_admin`, `/quintetto_admin`) sono
  grafici: roster con partite e stato, trascina per l'ordine.
- **Giornata → Calcolo**: notti, tabellini mancanti, calcolo e convalida.
- **Rapidi**: aggiorna punteggi, live in testo, stato della giornata, tabellini mancanti, correggi un tabellino, status
  valido.
- **Lega → Cap e roster**: cap, slot e ruoli di tutte le squadre.

## Impersonando un admin

Vedi gli strumenti che vede lui (gli admin non hanno i comandi dev) e le richieste partono col suo id: il bot gli applica i
suoi permessi, nel registro e sul canale log compare «Luca per NOME». Serve per controllare cosa vede un admin o per fare
un'operazione a nome suo quando te lo chiede. Si torna a te dalla striscia gialla; dopo 30 minuti da soli.

## Da ricordare

- Quello che cambia qualcosa va sul canale log del bot con «🧭 Dashboard».
- La dashboard non scavalca niente: un comando admin fatto da qui fa esattamente quello che farebbe su Telegram.
