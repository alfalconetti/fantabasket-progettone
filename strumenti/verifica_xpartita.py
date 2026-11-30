#!/usr/bin/env python3
"""Verifica del modello di /xpartita (v7.47.1, Luca 01/12: «vediamo cosa è meglio» tra la normale e il bootstrap).
Solo lettura: legge tabellini, formazioni e risultati convalidati, non scrive niente. Nel container di loucabot, dalla
cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] [GIRI] < strumenti/verifica_xpartita.py

1. Forma dei fantapunti di una partita: quante sotto zero e quanto sotto, i quantili, e i residui di ogni giocatore
   ((partita − sua media) / sua deviazione) confrontati con una normale: asimmetria, code sopra e sotto.
2. Quanto sbaglia l'xFP su una partita: ogni partita dalla 6ª del giocatore prevista con le sole partite prima, con la
   media semplice e con quella pesata di /xpartita (ultime 5 ×3, 6ª-10ª ×2). Errore medio assoluto e quadratico.
3. Prova all'indietro sulle sfide: ogni giornata convalidata prevista com'era alla vigilia (formazioni della giornata,
   partite NBA in calendario, xFP con le sole partite prima, niente infortuni né FADD) e confrontata con chi ha vinto.
   Tre modelli: 50/50, normale (il motore di adesso), bootstrap pesato (una partita vera del giocatore estratta a caso
   coi pesi di /xpartita; con poche partite anche quelle della stagione scorsa, come la media). Brier e log loss (più
   bassi meglio; 50/50 = 0,250 e 0,693) e calibrazione dalla parte della favorita.
"""
import math
import random
import statistics
import sys

import config
import db
import risultati as R
import scenari as SC
import xpartita as XP
from shared import regole


def connetti():
    """Il pool di loucabot in sola lettura e senza migra(), come strumenti/verifica_scenari.py."""
    import os
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


S = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None
GIRI = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
SALTATE = XP.SALTATE


def tutte_le_partite(stagione: str) -> dict[str, list[tuple]]:
    """{atleta: [(inizio, fp)]} delle partite giocate della stagione, in ordine (0 minuti non contano)."""
    righe = db.q("""SELECT t.atleta, p.inizio, t.fp FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                    WHERE p.stagione = %s AND p.tipo = ANY(%s) AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0)
                    ORDER BY p.inizio""", (stagione, [2, 5]), many=True) or []
    out: dict[str, list[tuple]] = {}
    for r in righe:
        out.setdefault(r["atleta"], []).append((r["inizio"], float(r["fp"] or 0)))
    return out


def forma(partite: dict[str, list[tuple]]) -> None:
    tutte = sorted(fp for v in partite.values() for _, fp in v)
    n = len(tutte)
    q = lambda p: tutte[min(n - 1, int(p * n))]
    neg = [x for x in tutte if x < 0]
    print(f"1. FORMA DEI FANTAPUNTI DI UNA PARTITA ({n} partite di {len(partite)} giocatori)")
    print(f"   sotto zero: {len(neg)} ({len(neg) / n * 100:.2f}%) · la più bassa {tutte[0]:+.2f}"
          + (f" · media di quelle sotto zero {statistics.mean(neg):+.2f}" if neg else ""))
    print("   quantile      1%     5%    25%    50%    75%    95%    99%")
    print("   fantapunti " + " ".join(f"{q(p):6.1f}" for p in (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)))
    z = []
    for v in partite.values():
        if len(v) < 10:
            continue
        xs = [fp for _, fp in v]
        m, sd = statistics.mean(xs), statistics.pstdev(xs)
        if sd > 0:
            z += [(x - m) / sd for x in xs]
    if not z:
        return
    nz, mz, sz = len(z), statistics.mean(z), statistics.pstdev(z)
    asim = sum((x - mz) ** 3 for x in z) / nz / sz ** 3
    print(f"   residui per giocatore (chi ha almeno 10 partite): asimmetria {asim:+.2f} (normale 0; >0 = più serate "
          "enormi che crolli)")
    for k, atteso in ((2, 2.28), (3, 0.13)):
        sopra, sotto = sum(x > k for x in z) / nz * 100, sum(x < -k for x in z) / nz * 100
        print(f"   oltre {k} deviazioni: sopra {sopra:.2f}% · sotto {sotto:.2f}% (la normale {atteso}% per parte)")
    # quanto spesso la normale di ogni giocatore darebbe un valore sotto il minimo vero della lega
    print(f"   con la normale di ogni giocatore, quota di estrazioni sotto {tutte[0]:+.1f} (il minimo vero): "
          f"{_sotto_minimo(partite, tutte[0]):.2f}%")


def _sotto_minimo(partite: dict, minimo: float) -> float:
    Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    tot = cnt = 0.0
    for v in partite.values():
        if len(v) < 10:
            continue
        xs = [fp for _, fp in v]
        m, sd = statistics.mean(xs), statistics.pstdev(xs)
        if sd > 0:
            cnt += Phi((minimo - m) / sd) * len(xs)
            tot += len(xs)
    return cnt / tot * 100 if tot else 0.0


def errore_xfp(partite: dict[str, list[tuple]], scorsa: dict[str, list[tuple]]) -> None:
    err = {"media semplice": [], "media pesata (/xpartita)": []}
    for a, v in partite.items():
        xs = [fp for _, fp in v]
        prima = [fp for _, fp in scorsa.get(a, [])]
        for i in range(5, len(xs)):
            err["media semplice"].append(xs[i] - statistics.mean(xs[:i]))
            err["media pesata (/xpartita)"].append(xs[i] - XP.stima(xs[:i], prima)["mu"])
    n = len(err["media semplice"])
    print(f"\n2. QUANTO SBAGLIA L'xFP SU UNA PARTITA ({n} partite, dalla 6ª di ogni giocatore, con le sole partite prima)")
    print("   previsione                    errore medio assoluto   errore quadratico medio   distorsione")
    for nome, e in err.items():
        if e:
            print(f"   {nome:<30} {statistics.mean(abs(x) for x in e):>10.2f}   {math.sqrt(statistics.mean(x * x for x in e)):>22.2f}"
                  f"   {statistics.mean(e):>+11.2f}")


class Giocatore:
    """Un giocatore alla vigilia: le partite prima (con pesi) e quante ne gioca la sua squadra nella giornata."""

    def __init__(self, adesso: list[float], prima: list[float], quante: int, fisso: float):
        self.quante, self.fisso = quante, fisso
        st = XP.stima(adesso, prima)
        self.mu, self.sd = st["mu"], st["sd"]
        n = len(adesso)
        w = [SC.peso(n - 1 - i) for i in range(n)]
        k = XP.PRIOR * max(0.0, 1 - n / XP.PRIOR_FINO) if prima else 0.0
        self.valori = adesso + prima
        self.pesi = w + ([k / len(prima)] * len(prima) if prima and k else [0.0] * len(prima))
        if not any(self.pesi):
            self.valori, self.pesi = [self.mu], [1.0]
        tot, acc = sum(self.pesi), 0.0
        self.cum = []
        for p in self.pesi:
            acc += p
            self.cum.append(acc / tot)

    def normale(self, rng) -> float:
        if not self.quante:
            return self.fisso
        return sum(rng.gauss(self.mu, self.sd) for _ in range(self.quante)) / self.quante

    def bootstrap(self, rng) -> float:
        if not self.quante:
            return self.fisso
        import bisect
        return sum(self.valori[min(bisect.bisect_left(self.cum, rng.random()), len(self.valori) - 1)]
                   for _ in range(self.quante)) / self.quante


def p_casa(casa: tuple, trasf: tuple, bonus: float, scarto: float, quanti: int, modo: str, rng, k: int) -> float:
    vinte = 0
    for _ in range(k):
        c = sum(getattr(g, modo)(rng) for g in casa[0]) + bonus
        t = sum(getattr(g, modo)(rng) for g in trasf[0])
        j = 0
        while abs(c - t) < scarto and j < quanti:
            c += getattr(casa[1][j], modo)(rng) if j < len(casa[1]) else 0.0
            t += getattr(trasf[1][j], modo)(rng) if j < len(trasf[1]) else 0.0
            j += 1
        vinte += abs(c - t) >= scarto and c > t
    return vinte / k


def prova_indietro(s: str, partite: dict, scorsa: dict) -> None:
    scarto, quanti = float(regole.scarto_minimo()), regole.giocatori_panchina()
    conv = db.q("""SELECT giornata, casa, trasferta, vince FROM lega_risultati
                   WHERE stagione = %s AND convalidato IS NOT NULL""", (s,), many=True) or []
    vere = {(r["giornata"], r["casa"]): r["vince"] for r in conv}
    giornate = sorted({r["giornata"] for r in conv})
    rng = random.Random(1)
    prob = {"50/50": [], "normale (adesso)": [], "bootstrap pesato": []}
    esiti = []
    for n in giornate[2:]:                                   # dalla 3ª: prima gli xFP stanno quasi solo sulla scorsa
        g = db.giornata(s, n)
        if not g or g.get("tipo") != "regular":
            continue
        vigilia = g.get("prima_partita")
        if not vigilia:
            continue
        c = R.calcola(s, n)
        quante: dict[str, int] = {}
        for p in db.partite_nba(g["dal"], g["al"]):
            if p["stato"] in SALTATE:
                continue
            for sq in (p["casa"], p["trasferta"]):
                quante[sq] = quante.get(sq, 0) + 1

        def gioc(x: dict) -> Giocatore:
            a = x.get("atleta")
            if not a:
                return Giocatore([], [], 0, 0.0)
            pu = c["punti"].get(a) or {}
            q = quante.get(pu.get("squadra"), 0)
            adesso = [fp for t, fp in partite.get(a, []) if t < vigilia]
            return Giocatore(adesso, [fp for _, fp in scorsa.get(a, [])], q, float(pu.get("fp", 0.0)) if not q else 0.0)

        def squadra(t: str) -> tuple:
            sq = c["squadre"][t]
            tit_a = {x.get("atleta") for x in sq["quintetto"] if x.get("atleta")}
            pan = [Giocatore([], [], 0, 0.0) if x.get("atleta") in tit_a else gioc(x)
                   for x in sq["panchina"] if not x.get("ceduto")]
            return [gioc(x) for x in sq["quintetto"]], pan

        for r in c["risultati"]:
            v = vere.get((n, r["casa"]))
            if not v:
                continue
            casa, trasf = squadra(r["casa"]), squadra(r["trasferta"])
            esiti.append(1 if v == "casa" else 0)
            prob["50/50"].append(0.5)
            prob["normale (adesso)"].append(p_casa(casa, trasf, float(c["bonus"]), scarto, quanti, "normale", rng, GIRI))
            prob["bootstrap pesato"].append(p_casa(casa, trasf, float(c["bonus"]), scarto, quanti, "bootstrap", rng, GIRI))
        print(f"   … giornata {n}: {len(esiti)} sfide finora", file=sys.stderr)
    print(f"\n3. PROVA ALL'INDIETRO ({len(esiti)} sfide, ognuna prevista alla vigilia con {GIRI} giri)")
    if not esiti:
        print("   Nessuna giornata convalidata utile.")
        return
    print("   modello                 Brier   log loss")
    for nome, p in prob.items():
        brier = statistics.mean((a - b) ** 2 for a, b in zip(p, esiti))
        ll = -statistics.mean(math.log(min(max(a if b else 1 - a, 1e-3), 1)) for a, b in zip(p, esiti))
        print(f"   {nome:<22} {brier:.4f}   {ll:.4f}")
    for nome in ("normale (adesso)", "bootstrap pesato"):
        print(f"\n   calibrazione, {nome} (dalla parte della favorita)")
        print("   fascia     prevista   sfide   vinte dalla favorita")
        fasce: dict[int, list] = {}
        for p, e in zip(prob[nome], esiti):
            fav, vinta = (p, e) if p >= 0.5 else (1 - p, 1 - e)
            fasce.setdefault(min(int(fav * 10), 9), []).append((fav, vinta))
        for b in sorted(fasce):
            v = fasce[b]
            print(f"   {b * 10:>2}-{b * 10 + 10:<3}%    {statistics.mean(x for x, _ in v) * 100:5.1f}%   {len(v):>5}   "
                  f"{statistics.mean(y for _, y in v) * 100:5.1f}%")
    print("\nVince il modello con Brier e log loss più bassi; nella calibrazione «vinte dalla favorita» dovrebbe seguire "
          "«prevista» (con poche sfide per fascia scarti di qualche punto sono normali).")


def main():
    s = S or config.stagione()
    partite = tutte_le_partite(s)
    scorsa = tutte_le_partite(str(int(s) - 1))
    print(f"Stagione {s} · stagione scorsa: {sum(len(v) for v in scorsa.values())} partite\n")
    forma(partite)
    errore_xfp(partite, scorsa)
    prova_indietro(s, partite, scorsa)


if __name__ == "__main__":
    connetti()
    main()
