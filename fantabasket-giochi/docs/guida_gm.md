# QF Games — guida per i GM

Il bot dei giochi della lega. Ci giocano solo i 24 GM, in privato col bot e anche nel gruppo.

## Comandi

| Comando | Cosa fa |
|---|---|
| `/giochi` | il menu: scegli il gioco, poi la modalità |
| `/hol [modalità]` | Higher or lower subito (`attuale`, `picco`, `media`; senza, `attuale`) |
| `/classifica_giochi` | i record di tutti, per gioco e modalità |
| `/guida` | questa guida in breve |

## ↕️ Higher or lower

Due giocatori: il primo col suo valore, il secondo coperto. Il valore del secondo è **più alto o più basso**?
- Se indovini, il secondo diventa il primo, ne arriva uno nuovo coperto e la **serie** va avanti (➡️ Avanti).
- Al primo errore la partita finisce. Il **record** è la serie più lunga, uno per modalità.
- A **pari valore** vanno bene tutte e due le risposte.
- Un giocatore non torna finché non ne sono passati una quarantina.

### Modalità

- **Attuale**: la fantamedia di questa stagione, tra chi ha giocato almeno il 20% delle partite della sua squadra NBA.
- **Storica · picco**: la stagione migliore in carriera (fantamedia di quella stagione, con almeno il 20% delle partite).
- **Storica · media**: la fantamedia di tutta la carriera, pesata sulle partite.

Nella storica ci sono i giocatori di ieri e di oggi (dati Basketball-Reference dal 1979-80) che sono stati
**almeno 2 volte tra i migliori della loro stagione** per fantamedia: top 30 fino al 2004-05, top 50 fino al
2014-15, top 100 fino al 2019-20, top 150 dal 2020-21. Le soglie le può cambiare il dev.

### Regole

- Una partita aperta per GM: se ne inizi un'altra, quella di prima si chiude (il record resta).
- Nel gruppo i bottoni li può toccare solo chi ha iniziato la partita.
