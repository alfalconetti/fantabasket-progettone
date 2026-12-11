#!/usr/bin/env python3
"""Fantaschedine, over/under dei fantapunti di un giocatore: quale metodo dà le quote più giuste (v8.13.0, Luca 11/12:
«basandosi sulla distribuzione o qualche metodo più raffinato, sempre con margine»). Solo lettura: legge i tabellini,
non scrive niente e non cambia il bot. Nel container di loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] [MIN_XFP] [MIN_PARTITE] < strumenti/quote_giocatori.py

Ogni partita giocata della stagione è rifatta com'era prima: per il giocatore le sole partite prima (e la stagione
scorsa come in /xpartita, xpartita.stima), la linea = il suo xFP arrotondato al mezzo punto, come la metterebbe il bot.
Si valutano i giocatori con almeno MIN_PARTITE partite prima (10) e xFP almeno MIN_XFP (20): quelli che il fanta
schiera davvero. Fantapunti uguali alla linea: la scommessa si rimborsa, la partita non conta. Tre metodi per la
probabilità dell'over:
  A. normale: media e deviazione pesate di /xpartita, deviazione per k (k dagli errori delle partite prima)
  B. partite vere: la quota delle sue partite (pesate come in /xpartita) sopra la linea, con Laplace
  C. forma comune: media e deviazione del giocatore, ma la forma della curva dagli errori standardizzati di tutti
     i giocatori nelle partite prima (asimmetrica se i fantapunti lo sono)
Tutto a finestra che cresce: k, la forma di C e tutto il resto usano solo le partite prima.
1. Forma dei fantapunti: quante volte si va sopra l'xFP, asimmetria degli errori.
2. I tre metodi: Brier e log loss (più bassi meglio), quanti lati giusti.
3. Calibrazione per fascia: delle volte che il metodo dà l'over al 40-45%, quante è uscito davvero.
4. Si batte il banco? Con le quote di ogni metodo e il margine (MARGINE) il guadagno di strategie semplici e degli
   altri due metodi usati per scegliere: se viene intorno a −10% il metodo regge; se una strategia guadagna, va
   sistemato (o il margine alzato).
5. La linea alla mediana: con la linea alla mediana del metodo invece che all'xFP, quante volte esce l'over (50% è
   giusto: le quote partono pari).
Limiti: i compagni Out (il +b di /xpartita) non ci sono; i giocatori sono tutti quelli NBA sopra MIN_XFP, non solo i
3 migliori di ogni quintetto del fanta.
"""
import bisect
import math
import sys

import config
import db
import scenari as SC
import xpartita as XP

MARGINE = 0.10
MIN_FORMA = 200              # errori standardizzati che servono a C prima di usare la sua forma (prima: normale)


def connetti():
    """Il pool di loucabot in sola lettura e senza migra(), come strumenti/calibra_probabilita.py."""
    import os
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def carica(s: str) -> list[tuple]:
    """[(inizio, atleta, fp)] delle partite giocate della stagione (0 minuti e 0 punti: non ha giocato), in ordine."""
    r = db.q("""SELECT p.inizio, t.atleta, t.fp FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                WHERE p.stagione = %s AND p.tipo = ANY(%s) AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0)
                ORDER BY p.inizio, t.atleta""", (s, [2, 5]), many=True) or []
    return [(x["inizio"], x["atleta"], float(x["fp"] or 0)) for x in r]


def pesi(n: int) -> list[float]:
    return [SC.peso(n - 1 - i) for i in range(n)]


def valuta(s: str, min_xfp: float, min_partite: int) -> list[dict]:
    """Le partite valutate, ognuna con linea, esito e la probabilità dell'over per ogni metodo."""
    ora = carica(s)
    scorsa: dict[str, list[float]] = {}
    for _i, a, fp in carica(str(int(s) - 1)):
        scorsa.setdefault(a, []).append(fp)
    storia: dict[str, list[float]] = {}
    z_tutti: list[float] = []          # errori standardizzati delle partite prima (k di A, forma di C)
    z2 = 0.0
    righe = []
    i = 0
    while i < len(ora):                # una notte alla volta: le partite della stessa sera non si vedono tra loro
        giorno = ora[i][0].date()
        j = i
        while j < len(ora) and ora[j][0].date() == giorno:
            j += 1
        nuovi_z = []
        k = math.sqrt(z2 / len(z_tutti)) if len(z_tutti) >= 30 else 1.0
        forma = z_tutti if len(z_tutti) >= MIN_FORMA else None          # tenuta in ordine (bisect)
        for _ini, a, fp in ora[i:j]:
            xs = storia.get(a, [])
            st = XP.stima(xs, scorsa.get(a, []))
            mu, sd = st["mu"], st["sd"]
            if sd > 0 and len(xs) >= 5:
                nuovi_z.append((fp - mu) / sd)
            if len(xs) >= min_partite and mu >= min_xfp and sd > 0:
                linea = round(mu * 2) / 2
                if fp != linea:
                    w = pesi(len(xs))
                    sopra = sum(p for x, p in zip(xs, w) if x > linea) / sum(w)
                    pa = 1 - phi((linea - mu) / (sd * k))
                    pb = (sopra * len(xs) + 1) / (len(xs) + 2)
                    if forma:
                        soglia = (linea - mu) / sd
                        pc = (len(forma) - bisect.bisect_right(forma, soglia) + 1) / (len(forma) + 2)
                    else:
                        pc = pa
                    # le mediane dei metodi (per la parte 5)
                    med_a = mu
                    ordinati = sorted(zip(xs, w))
                    cum, med_b = 0.0, ordinati[-1][0]
                    for x, p in ordinati:
                        cum += p
                        if cum >= sum(w) / 2:
                            med_b = x
                            break
                    med_c = mu + sd * forma[len(forma) // 2] if forma else mu
                    righe.append({"a": a, "giorno": giorno, "fp": fp, "linea": linea, "over": fp > linea,
                                  "p": {"A": pa, "B": pb, "C": pc}, "ultime5": xs[-5:], "ultima": xs[-1],
                                  "med": {"A": med_a, "B": med_b, "C": med_c}})
            storia.setdefault(a, []).append(fp)
        for z in nuovi_z:
            bisect.insort(z_tutti, z)
            z2 += z * z
        i = j
    return righe


def brier(r, m):
    return sum((x["p"][m] - x["over"]) ** 2 for x in r) / len(r)


def logloss(r, m):
    e = 1e-4
    return -sum(math.log(min(max(x["p"][m] if x["over"] else 1 - x["p"][m], e), 1 - e)) for x in r) / len(r)


def quote(p: float) -> tuple[float, float]:
    """(over, under) col margine: le probabilità implicite sommano 1 + MARGINE."""
    p = min(max(p, 0.02), 0.98)
    return 1 / (p * (1 + MARGINE)), 1 / ((1 - p) * (1 + MARGINE))


def guadagno(r, m, scegli) -> tuple[float, int]:
    """(guadagno per fantasoldo puntato, scommesse) giocando 1 sul lato scelto (None = non gioca) alle quote di m."""
    punt, vinto = 0, 0.0
    for x in r:
        lato = scegli(x)
        if lato is None:
            continue
        qo, qu = quote(x["p"][m])
        punt += 1
        if lato == "over" and x["over"]:
            vinto += qo
        elif lato == "under" and not x["over"]:
            vinto += qu
    return ((vinto - punt) / punt if punt else 0.0), punt


def testo(r: list[dict], s: str) -> str:
    if not r:
        return "Nessuna partita da valutare (servono giocatori con abbastanza partite e xFP sopra la soglia)."
    out = []
    n = len(r)
    over = sum(x["over"] for x in r)
    giocatori = len({x["a"] for x in r})
    scarti = [x["fp"] - x["linea"] for x in r]
    media = sum(scarti) / n
    dev = math.sqrt(sum((v - media) ** 2 for v in scarti) / n) or 1
    asim = sum(((v - media) / dev) ** 3 for v in scarti) / n
    out.append(f"Stagione {s}: {n} partite valutate di {giocatori} giocatori, margine {MARGINE:.0%}.")
    out.append("")
    out.append("1. FORMA DEI FANTAPUNTI")
    out.append(f"  sopra la linea (xFP al mezzo punto): {over / n:.1%}  (50% = linea pari)")
    out.append(f"  scarto medio dalla linea: {media:+.2f}   asimmetria: {asim:+.2f}  (0 = simmetrica; sotto 0 = "
               "le serate storte sono più lontane di quelle buone)")
    out.append("")
    out.append("2. I TRE METODI  (Brier e log loss: più bassi meglio)")
    nomi = {"A": "A. normale", "B": "B. partite vere", "C": "C. forma comune"}
    for m in "ABC":
        lati = sum((x["p"][m] > 0.5) == x["over"] for x in r if x["p"][m] != 0.5) / max(1, sum(1 for x in r if x["p"][m] != 0.5))
        out.append(f"  {nomi[m]:<18} Brier {brier(r, m):.4f}   log loss {logloss(r, m):.4f}   lati giusti {lati:.1%}")
    out.append(f"  {'sempre 50%':<18} Brier {0.25:.4f}   log loss {math.log(2):.4f}")
    migliore = min("ABC", key=lambda m: logloss(r, m))
    out.append("")
    out.append("3. CALIBRAZIONE  (probabilità data all'over → quante volte è uscito)")
    fasce = [(0, .35), (.35, .4), (.4, .45), (.45, .5), (.5, .55), (.55, .6), (.6, .65), (.65, 1.01)]
    for m in "ABC":
        pezzi = []
        for a, b in fasce:
            g = [x for x in r if a <= x["p"][m] < b]
            if len(g) >= 10:
                pezzi.append(f"{a:.0%}-{min(b, 1):.0%}: {sum(x['over'] for x in g) / len(g):.0%} ({len(g)})")
        out.append(f"  {nomi[m]}: " + " · ".join(pezzi))
    out.append("")
    out.append(f"4. SI BATTE IL BANCO?  (guadagno per fantasoldo puntato, alle quote del metodo col {MARGINE:.0%})")
    strat = {
        "sempre over": lambda x: "over",
        "sempre under": lambda x: "under",
        "media delle ultime 5 contro la linea": lambda x: "over" if sum(x["ultime5"]) / len(x["ultime5"]) > x["linea"] else "under",
        "l'ultima partita contro la linea": lambda x: "over" if x["ultima"] > x["linea"] else "under",
    }
    for m in "ABC":
        out.append(f"  quote di {nomi[m]}:")
        for nome, f in strat.items():
            g, quante = guadagno(r, m, f)
            out.append(f"    {nome:<38} {g:+.1%}  ({quante})")
        for altro in "ABC":
            if altro == m:
                continue
            def col_metodo(x, altro=altro, m=m):
                qo, qu = quote(x["p"][m])
                po = x["p"][altro]
                if po * qo > 1:
                    return "over"
                if (1 - po) * qu > 1:
                    return "under"
                return None
            g, quante = guadagno(r, m, col_metodo)
            out.append(f"    {'chi usa ' + nomi[altro]:<38} {g:+.1%}  ({quante})")
    out.append("")
    out.append("5. LINEA ALLA MEDIANA DEL METODO  (quante volte esce l'over; 50% è giusto)")
    for m in "ABC":
        g = [x for x in r if x["fp"] != round(x["med"][m] * 2) / 2]
        if g:
            out.append(f"  {nomi[m]}: {sum(x['fp'] > round(x['med'][m] * 2) / 2 for x in g) / len(g):.1%}  ({len(g)})")
    out.append("")
    out.append(f"Il più giusto (log loss): {nomi[migliore]}.")
    return "\n".join(out)


if __name__ == "__main__":
    connetti()
    S = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else config.stagione()
    MIN_XFP = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
    MIN_PARTITE = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    print(testo(valuta(S, MIN_XFP, MIN_PARTITE), S))
