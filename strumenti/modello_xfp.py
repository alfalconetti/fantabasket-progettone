#!/usr/bin/env python3
"""Esperimento: un modello allenato per gli xFP batte la media pesata di /xpartita? (v7.48.1, Luca 03/12: «perché non
fare qualche modello più raffinato addestrato per predire gli xFP basandosi sui precedenti»). Solo lettura, non
cambia niente nei bot. Nel container di loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] < strumenti/modello_xfp.py

Il modello è una regressione lineare con penalità (ridge), senza librerie: per ogni partita giocata prevede i
fantapunti con quello che si sapeva PRIMA di quella partita:
  media pesata di /xpartita · media delle ultime 3 · media della stagione · minuti delle ultime 5 rispetto alla
  stagione · quante partite (log) · quota di partenze in quintetto nelle ultime 5 · casa · seconda sera di fila ·
  giorni di riposo · avversario (quanti fantapunti concede rispetto alla media della lega) · compagni Out quel giorno
  (somma delle loro medie, dagli snapshot infortuni)
Prova onesta, a finestra che cresce: si allena sulle partite delle settimane prima e si prevede la settimana dopo,
una settimana alla volta. Si confrontano, sulle stesse partite (dalla 6ª di ogni giocatore): media della stagione,
media pesata (/xpartita adesso) e modello. Poi i pesi del modello (su variabili standardizzate: quanto conta
ognuna) e il confronto sui giocatori il cui ruolo è cambiato (media delle ultime 10 lontana da quella della stagione).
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


NOMI = ["media pesata", "ultime 3", "stagione", "minuti ultime 5 − stagione", "log partite", "partenze ultime 5",
        "casa", "seconda sera di fila", "giorni di riposo", "avversario concede", "compagni Out"]
LAMBDA = 5.0
MIN_PRIMA = 5                                         # si prevede dalla 6ª partita di ogni giocatore


def pesata(v: list[float]) -> float:
    w = [SC.peso(len(v) - 1 - i) for i in range(len(v))]
    return sum(x * p for x, p in zip(v, w)) / sum(w)


def carica(s: str):
    partite = db.q("""SELECT espn_id, data_et, inizio, casa, trasferta FROM nba_partite
                      WHERE stagione = %s AND tipo = ANY(%s) AND stato = 'STATUS_FINAL' ORDER BY inizio""",
                   (s, [2, 5]), many=True) or []
    tab = db.q("""SELECT t.partita, t.atleta, t.squadra, t.titolare, t.minuti, t.fp, p.data_et, p.inizio, p.casa, p.trasferta
                  FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE p.stagione = %s AND p.tipo = ANY(%s) AND p.stato = 'STATUS_FINAL'
                    AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0) ORDER BY p.inizio""", (s, [2, 5]), many=True) or []
    giorni = sorted({p["data_et"] for p in partite})
    out = db.q("""SELECT DISTINCT giorno, atleta FROM nba_infortuni WHERE giorno = ANY(%s) AND stato = 'Out'""",
               (giorni,), many=True) or []
    return partite, tab, out


def righe(partite, tab, out):
    """Una riga per partita giocata: (data, atleta, variabili, fantapunti, serie della media semplice e pesata)."""
    out_giorno: dict = {}
    for r in out:
        out_giorno.setdefault(r["giorno"], set()).add(r["atleta"])
    giocate_squadra: dict[str, list] = {}                 # le date in cui ogni squadra ha giocato
    for p in partite:
        for sq in (p["casa"], p["trasferta"]):
            giocate_squadra.setdefault(sq, []).append(p["data_et"])
    storia: dict[str, list] = {}                          # atleta → [(fp, minuti, titolare)] prima della partita
    squadra_di: dict[str, str] = {}
    concessi: dict[str, list[float]] = {}                 # squadra → fantapunti dei giocatori avversari, per partita
    per_partita: dict[str, list] = {}
    for t in tab:
        per_partita.setdefault(t["partita"], []).append(t)
    media_lega: list[float] = []
    out_righe = []
    for p in partite:
        gioc = per_partita.get(p["espn_id"], [])
        if not gioc:
            continue
        lega = statistics.mean(media_lega) if media_lega else None
        for t in gioc:
            a, sq = t["atleta"], t["squadra"]
            h = storia.get(a, [])
            if len(h) >= MIN_PRIMA and lega:
                fp = [x[0] for x in h]
                avv = p["trasferta"] if sq == p["casa"] else p["casa"]
                conc = concessi.get(avv, [])
                prima_sq = [d for d in giocate_squadra.get(sq, []) if d < p["data_et"]]
                riposo = (p["data_et"] - prima_sq[-1]).days if prima_sq else 4
                compagni_out = sum(statistics.mean(x[0] for x in storia[c]) for c in out_giorno.get(p["data_et"], ())
                                   if c != a and squadra_di.get(c) == sq and storia.get(c))
                mins = [x[1] or 0 for x in h]
                x = [pesata(fp), statistics.mean(fp[-3:]), statistics.mean(fp),
                     statistics.mean(mins[-5:]) - statistics.mean(mins), math.log(len(h)),
                     sum(1 for y in h[-5:] if y[2]) / min(5, len(h)), 1.0 if sq == p["casa"] else 0.0,
                     1.0 if riposo == 1 else 0.0, float(min(riposo, 4)),
                     (statistics.mean(conc[-15:]) - lega) if len(conc) >= 3 else 0.0, compagni_out]
                out_righe.append({"data": p["data_et"], "atleta": a, "x": x, "y": float(t["fp"] or 0),
                                  "m10": statistics.mean(fp[-10:]), "stag": statistics.mean(fp)})
        for t in gioc:                                    # dopo la partita: aggiorna storia, squadra, concessi
            storia.setdefault(t["atleta"], []).append((float(t["fp"] or 0), float(t["minuti"] or 0), bool(t["titolare"])))
            squadra_di[t["atleta"]] = t["squadra"]
        for sq in (p["casa"], p["trasferta"]):
            avversari = [float(t["fp"] or 0) for t in gioc if t["squadra"] != sq]
            if avversari:
                concessi.setdefault(sq, []).append(statistics.mean(avversari))
                media_lega.append(statistics.mean(avversari))
    return out_righe


def ridge(X: list[list[float]], y: list[float], lam: float = LAMBDA):
    """Ridge su variabili standardizzate, risolta con Gauss: (pesi, media e scala di ogni variabile, intercetta)."""
    k = len(X[0])
    mu = [statistics.mean(r[j] for r in X) for j in range(k)]
    sc = [statistics.pstdev([r[j] for r in X]) or 1.0 for j in range(k)]
    Z = [[(r[j] - mu[j]) / sc[j] for j in range(k)] for r in X]
    ym = statistics.mean(y)
    A = [[sum(z[i] * z[j] for z in Z) + (lam if i == j else 0.0) for j in range(k)] for i in range(k)]
    b = [sum(z[i] * (yy - ym) for z, yy in zip(Z, y)) for i in range(k)]
    for c in range(k):                                    # eliminazione di Gauss con pivot
        piv = max(range(c, k), key=lambda r: abs(A[r][c]))
        A[c], A[piv], b[c], b[piv] = A[piv], A[c], b[piv], b[c]
        for r in range(c + 1, k):
            f = A[r][c] / A[c][c]
            for j in range(c, k):
                A[r][j] -= f * A[c][j]
            b[r] -= f * b[c]
    w = [0.0] * k
    for c in reversed(range(k)):
        w[c] = (b[c] - sum(A[c][j] * w[j] for j in range(c + 1, k))) / A[c][c]
    return w, mu, sc, ym


def prevedi(m, x: list[float]) -> float:
    w, mu, sc, ym = m
    return ym + sum(wj * (xj - mj) / sj for wj, xj, mj, sj in zip(w, x, mu, sc))


def riepilogo(nome: str, err: dict[str, list[float]]) -> None:
    n = len(next(iter(err.values())))
    print(f"\n{nome} ({n} partite)")
    print("   previsione                      errore medio assoluto   errore quadratico medio   distorsione")
    for k, e in err.items():
        if e:
            print(f"   {k:<32} {statistics.mean(abs(v) for v in e):>10.2f}   {math.sqrt(statistics.mean(v * v for v in e)):>22.2f}"
                  f"   {statistics.mean(e):>+11.2f}")


def main():
    s = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else config.stagione()
    partite, tab, out = carica(s)
    rr = righe(partite, tab, out)
    print(f"Stagione {s}: {len(tab)} partite giocate, {len(rr)} prevedibili (dalla {MIN_PRIMA + 1}ª di ogni giocatore)")
    if len(rr) < 500:
        print("Troppo poche partite per allenare un modello.")
        return
    settimana = lambda d: d - timedelta(days=d.weekday())
    sett = sorted({settimana(r["data"]) for r in rr})
    err = {"media della stagione": [], "media pesata (/xpartita adesso)": [], "modello (ridge)": []}
    cambiati = {k: [] for k in err}
    for i, w in enumerate(sett):
        train = [r for r in rr if settimana(r["data"]) < w]
        test = [r for r in rr if settimana(r["data"]) == w]
        if len(train) < 500 or not test:
            continue
        m = ridge([r["x"] for r in train], [r["y"] for r in train])
        for r in test:
            e = {"media della stagione": r["y"] - r["stag"], "media pesata (/xpartita adesso)": r["y"] - r["x"][0],
                 "modello (ridge)": r["y"] - prevedi(m, r["x"])}
            for k, v in e.items():
                err[k].append(v)
                if abs(r["m10"] - r["stag"]) > 5:
                    cambiati[k].append(v)
    if not err["modello (ridge)"]:
        print("Troppo poche settimane per la prova a finestra che cresce.")
        return
    riepilogo("1. PROVA A FINESTRA CHE CRESCE: si allena sulle settimane prima, si prevede la settimana dopo", err)
    riepilogo("2. SOLO I GIOCATORI CAMBIATI (media delle ultime 10 lontana più di 5 da quella della stagione)", cambiati)
    m = ridge([r["x"] for r in rr], [r["y"] for r in rr])
    print("\n3. QUANTO CONTA OGNI VARIABILE (modello su tutta la stagione, variabili standardizzate: fantapunti in più")
    print("   per una deviazione standard in più della variabile, a parità delle altre)")
    for nome, wj in sorted(zip(NOMI, m[0]), key=lambda z: -abs(z[1])):
        print(f"   {nome:<30} {wj:>+7.2f}")
    print("\nSe il modello non abbassa chiaramente l'errore della media pesata (qualche decimo almeno, anche sui "
          "cambiati), non vale la complessità.")


if __name__ == "__main__":
    connetti()
    main()
