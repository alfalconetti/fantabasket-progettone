#!/usr/bin/env python3
"""Correzione generica per i compagni assenti (v7.49.2, Luca 03/12, dopo strumenti/sinergie.py: le coppie precise non
reggono, ma quando manca uno della rotazione gli altri fanno in media +1,9 sulla media pesata). Solo lettura,
esperimento: non cambia i bot. Nel container di loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] < strumenti/correzione_assenze.py

Assenti come in sinergie.py: della rotazione (prima di quella partita almeno MIN_MINUTI minuti e MIN_FP fantapunti di
media quando gioca), in squadra in quel periodo e non a referto (inattivi, quasi sempre infortuni).
Tre correzioni da aggiungere alla media pesata di /xpartita, ognuna con un solo numero b stimato sulle settimane
PRIMA (minimi quadrati sullo scarto «fantapunti − media pesata», a finestra che cresce, una settimana alla volta):
  A. b × quanti compagni della rotazione mancano
  B. b × somma delle medie dei compagni che mancano
  C. b × somma delle medie dei compagni che mancano × (media di X / somma delle medie della rotazione presente):
     la produzione che manca si ridistribuisce in proporzione a quanto pesa X
Confronto su tutte le partite e solo su quelle con almeno un assente, e il b finale di ognuna.
v7.49.2a (Luca, 03/12): la A anche solo con le assenze RECENTI (il compagno ha giocato in almeno una delle ultime 10,
o 5, partite della squadra): chi manca da settimane è già nella media pesata, che dà il triplo alle ultime 5.
v7.50.0: la A10 è in /xpartita, con b dinamico (xpartita.b_assente): la parte 4 lo stampa.
"""
import math
import statistics
import sys
from datetime import timedelta

import config
import db
import scenari as SC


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


MIN_MINUTI, MIN_FP, MIN_PRIMA = 20.0, 15.0, 5


def pesata(v: list[float]) -> float:
    w = [SC.peso(len(v) - 1 - i) for i in range(len(v))]
    return sum(x * p for x, p in zip(v, w)) / sum(w)


def carica(s: str):
    partite = db.q("""SELECT espn_id, data_et, inizio, casa, trasferta FROM nba_partite
                      WHERE stagione = %s AND tipo = ANY(%s) AND stato = 'STATUS_FINAL' ORDER BY inizio""",
                   (s, [2, 5]), many=True) or []
    tab = db.q("""SELECT t.partita, t.atleta, t.squadra, t.fp, t.minuti, t.giocato FROM nba_tabellini t
                  JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE p.stagione = %s AND p.tipo = ANY(%s) AND p.stato = 'STATUS_FINAL'""", (s, [2, 5]), many=True) or []
    per, referto = {}, {}
    for t in tab:
        referto.setdefault((t["partita"], t["squadra"]), set()).add(t["atleta"])
        if t["giocato"] and not (float(t["fp"] or 0) == 0 and not t["minuti"]):
            per.setdefault((t["partita"], t["squadra"]), {})[t["atleta"]] = (float(t["fp"] or 0), float(t["minuti"] or 0))
    serie = []
    for p in partite:
        for sq in (p["casa"], p["trasferta"]):
            g = per.get((p["espn_id"], sq))
            if g:
                serie.append((p["data_et"], sq, g, referto.get((p["espn_id"], sq), set())))
    return serie


def righe(serie) -> list[dict]:
    periodi: dict = {}
    for i, (_d, sq, g, _r) in enumerate(serie):
        for a in g:
            k = (a, sq)
            periodi[k] = (periodi[k][0], i) if k in periodi else (i, i)
    cum: dict = {}                                        # atleta → [somma fp, somma minuti, partite]
    storia: dict = {}                                     # atleta → [fp]
    media = lambda a: cum[a][0] / cum[a][2]
    rot = lambda a: a in cum and cum[a][2] >= 3 and cum[a][1] / cum[a][2] >= MIN_MINUTI and media(a) >= MIN_FP
    out = []
    giocate_sq: dict = {}                                 # squadra → [chi ha giocato, partita per partita]
    recente = lambda a, sq, k: any(a in gg for gg in giocate_sq.get(sq, [])[-k:])
    for i, (d, sq, g, a_referto) in enumerate(serie):
        in_squadra = [a for (a, s2), (p0, p1) in periodi.items() if s2 == sq and p0 <= i <= p1]
        assenti = [a for a in in_squadra if a not in a_referto and rot(a)]
        rec10 = [a for a in assenti if recente(a, sq, 10)]
        rec5 = [a for a in assenti if recente(a, sq, 5)]
        presenti_rot = [a for a in g if rot(a)]
        somma_ass = sum(media(a) for a in assenti)
        somma_pres = sum(media(a) for a in presenti_rot) or 1.0
        for x, (fp, _mi) in g.items():
            h = storia.get(x, [])
            if len(h) >= MIN_PRIMA:
                mu_x = statistics.mean(h)
                out.append({"data": d, "r": fp - pesata(h), "y": fp, "base": pesata(h),
                            "f": {"A": float(len(assenti)), "A10": float(len(rec10)), "A5": float(len(rec5)),
                                  "B": somma_ass, "C": somma_ass * mu_x / somma_pres}})
        giocate_sq.setdefault(sq, []).append(set(g))
        for x, (fp, mi) in g.items():
            storia.setdefault(x, []).append(fp)
            c = cum.setdefault(x, [0.0, 0.0, 0])
            c[0] += fp; c[1] += mi; c[2] += 1
    return out


def b_di(rr: list[dict], k: str) -> float:
    num = sum(r["r"] * r["f"][k] for r in rr)
    den = sum(r["f"][k] ** 2 for r in rr)
    return num / den if den else 0.0


def stampa(titolo: str, err: dict) -> None:
    n = len(next(iter(err.values())))
    print(f"\n{titolo} ({n} partite)")
    print("   previsione                              errore medio assoluto   errore quadratico medio   distorsione")
    for k, e in err.items():
        print(f"   {k:<40} {statistics.mean(abs(v) for v in e):>10.2f}   {math.sqrt(statistics.mean(v * v for v in e)):>22.2f}"
              f"   {statistics.mean(e):>+11.2f}")


NOMI = {"A": "A. b × quanti mancano", "A10": "A10. solo assenti recenti (ultime 10)",
        "A5": "A5. solo assenti recenti (ultime 5)", "B": "B. b × medie di chi manca", "C": "C. B in proporzione al peso di X"}


def main():
    s = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else config.stagione()
    rr = righe(carica(s))
    settimana = lambda d: d - timedelta(days=d.weekday())
    sett = sorted({settimana(r["data"]) for r in rr})
    tutte = {"media pesata (/xpartita adesso)": [], **{NOMI[k]: [] for k in NOMI}}
    con_ass = {k: [] for k in tutte}
    for w in sett:
        train = [r for r in rr if settimana(r["data"]) < w]
        test = [r for r in rr if settimana(r["data"]) == w]
        if len(train) < 500 or not test:
            continue
        b = {k: b_di(train, k) for k in NOMI}
        for r in test:
            e = {"media pesata (/xpartita adesso)": r["r"], **{NOMI[k]: r["r"] - b[k] * r["f"][k] for k in NOMI}}
            for k, v in e.items():
                tutte[k].append(v)
                if r["f"]["A"] > 0:
                    con_ass[k].append(v)
    print(f"Stagione {s}: {len(rr)} partite prevedibili (dalla {MIN_PRIMA + 1}ª di ogni giocatore). Assenti: della "
          f"rotazione (almeno {MIN_MINUTI:.0f} minuti e {MIN_FP:.0f} fantapunti di media) e non a referto.")
    if not tutte["media pesata (/xpartita adesso)"]:
        print("Troppo poche partite per la prova a finestra che cresce.")
        return
    stampa("1. TUTTE LE PARTITE (b stimato sulle settimane prima)", tutte)
    if con_ass["media pesata (/xpartita adesso)"]:
        stampa("2. SOLO LE PARTITE CON ALMENO UN COMPAGNO DELLA ROTAZIONE ASSENTE", con_ass)
    print("\n3. IL b DI ADESSO (tutta la stagione)")
    for k in NOMI:
        b = b_di(rr, k)
        spiega = {"A": f"{b:+.2f} fantapunti per ogni compagno della rotazione che manca",
                  "A10": f"{b:+.2f} per ogni compagno che manca e ha giocato in una delle ultime 10",
                  "A5": f"{b:+.2f} per ogni compagno che manca e ha giocato in una delle ultime 5",
                  "B": f"{b:+.3f} per ogni fantapunto di media di chi manca (uno da 30 → {b * 30:+.2f})",
                  "C": f"{b:+.2f} della produzione che manca, in proporzione al peso di X"}[k]
        print(f"   {NOMI[k]:<40} {spiega}")
    import xpartita as XP                               # v7.50.0: il b che usa /xpartita, con la stessa funzione
    bx, nx = XP.b_assente(s)
    print(f"\n4. IL b CHE USA /xpartita OGGI: {bx:+.2f} su {nx} partite con assenti (la A10 mescolata con "
          f"{XP.B_PARTENZA} che vale {XP.B_PESO:.0f} assenze, tra 0 e {XP.B_MAX})")
    print("\nSi mette solo se abbassa l'errore nelle partite con un assente senza peggiorare le altre.")


if __name__ == "__main__":
    connetti()
    main()
