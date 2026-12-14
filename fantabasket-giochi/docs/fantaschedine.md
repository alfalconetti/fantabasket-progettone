# Fantaschedine: quote, affidabilità, quanto si vince e si perde

Dalla v8.13.0 (Luca, 11/12/2026; margine sulla vincita dalla v8.13.1; dalla v8.21.0 si gioca solo prima che inizi la giornata, niente scommesse a giornata in corso). Le regole del gioco sono nella [guida dei GM](guida_gm.md) e nel MIGRATION; qui
ci sono i numeri: da dove vengono le quote, quanto sono giuste, cosa aspettarsi giocando. Si aggiorna con le prove
automatiche del 1° del mese (loucabot, `controlli_mensili.py`, sul canale log).

## In breve

- Le quote vengono dagli stessi conti di `/xpartita`, con un margine **sulla vincita** (impostazione: il banco tiene il
  10% della vincita netta giusta sulle partite e il 18% sui giocatori; per chi gioca, alla pari, vuol dire perdere in
  media il **5%** sulle partite e il **9%** sui giocatori, di più sui giocatori perché lì il modello è meno sicuro). A metà strada fa 1,90 e 1,82; sui favoriti toglie
  poco, sulle sorprese di più.
- Sui giocatori il bot sbaglia in media **10,5 fantapunti a partita**: è il rumore di una sera NBA, non si toglie.
  Per questo un over/under è quasi una moneta, e le quote stanno quasi tutte tra **1,75 e 1,90**.
- Le quote sono **giuste**: quando il bot dà l'over al 47%, esce il 47%. Nessuna strategia semplice le batte.
- Chi gioca a caso perde in media circa il **5% sulle partite alla pari** (meno sulle favorite, fino al 9% sulle
  grandi sorprese) e il **9% sui giocatori**, di più nelle schedine lunghe. Ma nel breve conta la **fortuna**: in un mese quasi 4 giocatori su 10 chiudono in guadagno.

## 1. Da dove vengono le quote

**Probabilità → quota.** Quota giusta = 1 / probabilità (60% → 1,67). La vincita netta giusta è quella meno 1
(0,67 ogni fantasoldo puntato); il banco ne tiene una parte fissa, il **margine** (v8.13.1, Luca 11/12):

  quota = 1 + (1 / probabilità − 1) × (1 − margine)

Con il 60/40 e il 10% vengono **1,60 / 2,35**. Fino alla v8.13.0 il margine si toglieva dalla probabilità
(quota = 1 / (p × 1,05)): sui favoriti si mangiava quasi tutta la vincita (94% → 1,01 invece di 1,06) e sulle
sorprese quasi niente, proprio dove il modello sbaglia di più. Così fanno anche i bookmaker veri: poco margine sui
favoriti, tanto sugli sfavoriti. La quota più bassa è 1,02 (sopra il 98% si conta il 98%).

**Partite.** La probabilità di vittoria di `/xpartita`: 10.000 simulazioni delle partite NBA che mancano, xFP di ogni
giocatore, deviazione, compagni Out, chi è Out e la sua quota di rientro, FADD prevista, bonus casa, supplementari
(tarata il 03/12 con `strumenti/calibra_probabilita.py`).

**Giocatori**, over/under dei fantapunti in una notte a scelta della giornata (dalla v8.14.0 tutte le notti che mancano, pagate alla convalida) (scelto l'11/12 con `strumenti/quote_giocatori.py` e
`strumenti/quote_recenti.py` sui dati veri):
- **centro**: la media delle sue partite con **metà vita 12** (l'ultima vale 1, 12 partite fa 0,5, 24 partite fa
  0,25), la stagione scorsa che conta finché ne ha giocate poche, e i **compagni Out** di `/xpartita` (+b a
  partita per ogni compagno della rotazione che manca);
- **larghezza**: la sua deviazione, pesata allo stesso modo;
- **forma**: non la campana, ma come vanno davvero i fantapunti di **tutti** i giocatori (gli errori di ogni
  partita, in deviazioni): tante serate un po' sotto la media, poche molto sopra;
- **linea**: la **mediana** di quella curva, sempre a **,5** (dalla v8.15.0: il ,5 più vicino; prima anche gli interi,
  che facevano più rimborsi), di solito mezzo punto o un punto sotto l'xFP, così parte quasi 50 e 50; fantapunti
  uguali alla linea (possibile coi quarti di punto) = rimborso.

## 2. Quanto sono affidabili (dati veri, 11/12/2026)

1324 partite di 150 giocatori (almeno 10 partite e xFP almeno 20), ognuna rifatta com'era la sera prima.

| | Valore | Cosa vuol dire |
|---|---|---|
| Errore sul singolo giocatore | **10,5 fantapunti** (RMSE), 8,2 in media assoluta | uno da 45 fa spesso 35 o 55 senza un perché |
| Over con la linea all'xFP | 47,8% | le serate enormi alzano la media: meglio la mediana |
| Over con la linea alla mediana | 48,7% | quasi pari |
| Asimmetria degli errori | +0,35 | le serate buone vanno più lontano di quelle storte |
| Log loss del metodo scelto | 0,6925 (moneta: 0,6931) | sopra o sotto è quasi imprevedibile, ed è giusto così |
| Calibrazione | detto 47% → uscito 47% | le quote dicono il vero |
| Forma recente (β delle ultime 5) | +0,01 | la «mano calda» non c'è: è già tutta nell'xFP |

Con 1324 partite ogni percentuale ha un margine d'errore di circa **±1,4 punti**: le differenze tra i metodi (pochi
decimi) sono dentro questo rumore. Il metodo è il più giusto **oggi**; le prove del 1° del mese lo ricontrollano.

**Partite.** `/xpartita` è stata ricalibrata nella v7.51.0 dopo che la fascia 80–90% vinceva circa il 70%. Le prove
mensili misureranno la calibrazione sulle quote vere giocate (fascia per fascia, quante ne vince davvero la favorita).

## 3. Quanto si vince e quanto si perde

**Quanto bisogna indovinare per andare in pari** (= 1 / quota):

| Scommessa | Quota | Per andare in pari | Se giochi «alla cieca» | Prima della v8.13.1 |
|---|---|---|---|---|
| Giocatore 50/50 | 1,82 | **55%** | −9% | 1,82, −9% |
| Partita 50/50 | 1,90 | 53% | −5% | 1,90, −5% |
| Favorita al 60% | 1,60 | 63% | −4% | 1,59, −5% |
| Favorita al 70% | 1,39 | 72% | −3% | 1,36, −5% |
| Favorita all'80% | 1,23 | 81% | −2% | 1,19, −5% |
| Favorita al 94% | 1,06 | 94% | −0,4% | 1,01, −5% |
| Sfavorita al 30% | 3,10 | 32% | −7% | 3,17, −5% |
| Sfavorita al 6% | 15,10 | 7% | −9% | 15,87, −5% |

Le favorite rendono poco ma costano poco: sono il modo per alzare un po' la quota di una schedina senza rischiare
molto. Le sorprese pagano tanto ma costano di più: il banco si copre dove il modello sbaglia più facilmente.

**Schedine.** Le quote si moltiplicano, e si moltiplica anche il margine (eventi alla pari):

| Schedina | Ritorno medio | Si perde in media | Probabilità di vincerla (50/50) |
|---|---|---|---|
| 2 partite | 0,91 | 9% | |
| 2 giocatori | 0,83 | 17% | 25% |
| 4 giocatori | 0,68 | 32% | 6% (1 su 16), quota ~11 |
| 2 partite + 2 giocatori | 0,75 | 25% | |
| 4 partite + 4 giocatori | 0,56 | 44% | |
| 8 giocatori | 0,47 | 53% | 0,4% (1 su 256), quota ~120 |

Le schedine lunghe sono il biglietto della lotteria: si perde di più in media, ma ogni tanto esce la vincita grossa.

**In una stagione** (simulazioni: 20.000 giocatori finti, scommesse sui giocatori a 1,82):

| Chi gioca | Come | Guadagno medio | Chiude in guadagno | 1 su 10 sotto / sopra |
|---|---|---|---|---|
| a caso (50%) | 10 singole da 10 al mese, 1 mese | −9 | **37%** | −45 / +27 |
| a caso (50%) | 10 singole da 10 al mese, 6 mesi | −54 | 26% | −145 / +37 |
| un po' bravo (52%) | come sopra, 6 mesi | −33 | 37% | −127 / +55 |
| bravo (55%) | come sopra, 6 mesi | **+1** | 56% | −90 / +92 |
| molto bravo (58%) | come sopra, 6 mesi | +33 | 73% | −54 / +128 |
| a caso | 1 schedina da 4 giocatori da 20 a settimana, 6 mesi | −163 | 20% | −520 / +138 |
| bravo (55%) | come sopra | +3 | 40% | −301 / +358 |

**Cosa vuol dire:**
- nel breve vince la fortuna: in un mese più di un terzo di chi gioca a caso è in guadagno;
- in una stagione emerge chi è bravo, ma piano: serve indovinare il **55%** degli over/under solo per andare in pari,
  il 58% per guadagnare bene; i nostri test dicono che le strategie semplici arrivano al 48–52%;
- in classifica (guadagno della stagione) davanti ci saranno un po' i bravi e un po' i fortunati, soprattutto chi
  azzecca una schedina lunga;
- i saldi non scappano: le ricariche (200 il 1° e il 15 del mese, dalla v8.27.0) arrivano a tutti, il margine ne toglie un po' a ogni giro;
- giocatori e partite alla pari hanno le stesse quote di prima della v8.13.1: le simulazioni valgono uguale.

## 4. Cosa si controlla ogni mese (in automatico)

Il 1° del mese il bot rifà da solo i conti dei due script e manda il risultato sul canale log:
- i metodi dei giocatori (A normale, B partite vere, C forma comune) e i pesi (metà vita 3/5/8/12, uguali, minuti
  recenti, forma recente): si cambia solo se un'alternativa batte le quote di adesso **su abbastanza partite**;
- la calibrazione delle quote **vere giocate**, partite e giocatori, fascia per fascia;
- quanto hanno guadagnato i giocatori della lega e il banco, per mercato (se un mercato perde soldi per il banco, si
  guarda se il modello sbaglia o se qualcuno ha capito qualcosa);
- i **rientri dagli infortuni**: le prime partite dopo un'assenza vanno più spesso sotto la linea? Se sì, una
  correzione apposta (oggi non c'è: chi rientra a minuti contingentati ha l'xFP di prima dell'infortunio).

## Fonti

- `strumenti/quote_giocatori.py`, `strumenti/quote_recenti.py` (v8.12.2 e v8.13.0), output dell'11/12/2026.
- `strumenti/calibra_probabilita.py` (v7.50.1) e `xpartita.py` (v7.51.0) per le partite.
- Le simulazioni della sezione 3: ogni giocatore finto vince ogni scommessa con la probabilità indicata, quote 1,82;
  schedine da 4 giocatori indipendenti.
