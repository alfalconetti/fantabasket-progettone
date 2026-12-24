# Changelog · bot «Quasi Fanta» (manutenzione della mini app)

## v1 (2026-12-23, progettone v9.4.12)

- Primo: il bot della mini app diventa il bot di manutenzione del Dev (Luca 23/12: «quel bot solo per me diventa un modo di fare piccola manutenzione, come anche monitorare accessi»). `/reboot` della mini app (attraverso il database: la mini app si chiude da sola, Docker la riaccende), `/stato`, `/accessi`, `/dentro`, `/blocca` e `/sblocca` degli indirizzi, `/bloccati`; gli avvisi degli accessi e il riassunto del mattino (prima dal bot principale); avviso se la mini app smette di battere e quando riparte. Agli altri risponde solo col bottone della mini app.

## v2 (2026-12-23, progettone v9.4.13)

- `/stato`: gli accessi dell'ultima ora col numero di utenti diversi («12 entrati (da 3 persone)»; i rifiutati da quanti indirizzi) (Luca 23/12).

## v3 (2026-12-24, progettone v9.4.15)

- **Tester della mini app** (Luca 24/12: «al momento non voglio che la usino tutti ma solo dei tester che dico io»): `/tester` (elenco e modo), `/tester_aggiungi NOME, SQUADRA o ID`, `/tester_togli`, `/tester_tutti` (aperta a tutta la lega), `/tester_solo` (solo i tester e il Dev). Chi non è tester vede «la mini app per ora è in prova solo per alcuni tester»; negli accessi «non tester».

## v4 (2026-12-24, progettone v9.4.17)

- `/tempi [ore]`: per ogni bot quanto aspettano le richieste della mini app e della dashboard prima che il bot le prenda (mediana, 95% e la peggiore) e quanto dura eseguirle. Serve a decidere se passare agli aggiornamenti in parallelo (review del 24/12).

## v5 (2026-12-24, progettone v9.4.18)

- `/tempi` rispondeva «permission denied for table dashboard_coda»: all'utente `quasifanta` mancavano le colonne `iniziata` e `finita` (`setup_db.sql`, che il deploy rilancia). Una prova controlla che ogni colonna della coda letta dal bot sia concessa. Log di Docker con un tetto (5 × 20 MB).
