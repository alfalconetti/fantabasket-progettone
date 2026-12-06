# QF Games — guida per i GM

Il bot dei giochi della lega. Ci giocano solo i 24 GM, in privato col bot e anche nel gruppo.

## Comandi

| Comando | Cosa fa |
|---|---|
| `/giochi` | il menu: scegli il gioco, poi la modalità |
| `/hol [modalità]` | Higher or lower subito (`attuale`, `picco`, `media`; senza, `attuale`) |
| `/classifica_giochi` | i record di tutti, per gioco e modalità, e le sfide 1 contro 1 |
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
- Nel gruppo i bottoni li può toccare solo chi ha iniziato la partita. Nel gruppo si può toccare un bottone ogni **4 secondi** (per tutto il gruppo, è un limite di Telegram): se tocchi prima il bot te lo dice e il tocco non conta, riprova subito dopo. In privato col bot niente attese.

## ⚔️ 1 contro 1

Solo nel gruppo della lega. Da `/giochi` → il gioco → **⚔️ 1 contro 1** accanto alla modalità.
- È una **sfida aperta**: il primo GM che tocca **Accetto** gioca contro di te. Se nessuno accetta in 10 minuti scade; puoi ritirarla prima.
- Una card sola nel gruppo, gli stessi giocatori per tutti e due. Ogni round ha **60 secondi** (il tempo che resta è sotto la card).
- Si va avanti solo quando avete risposto **tutti e due**. Quello che ha scelto l'altro non si vede finché il round non è chiuso; chi non risponde in tempo sbaglia.
- Tutti e due giusti: round dopo. Uno solo giusto: **vince lui**. Tutti e due sbagliati: ci si ferma, **pari**.
- Le risposte giuste sono la tua serie: contano anche per il tuo record della modalità.
- In `/classifica_giochi` le sfide vinte, perse e pari di ogni GM.
- Nel gruppo la card si aggiorna al massimo ogni 4 secondi: le risposte contano sempre, al massimo la card arriva un attimo dopo.
- Una sfida alla volta; se il bot si riavvia, le sfide in corso si annullano.
