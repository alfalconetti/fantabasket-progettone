#!/usr/bin/env python3
"""Verifica dei totali salvati (v7.47.5, Luca 02/12: «vanno controllate»). Fino alla v7.47.3b il calcolo arrotondava
all'ottavo anche i totali di squadra: con una media di Basketball-Reference (due decimali) il totale si spostava
fino a 1/16 di punto. Questo script ricalcola col codice di adesso ogni giornata che ha risultati salvati e li
confronta con quelli in lega_risultati. Solo lettura: non scrive niente. Nel container di loucabot, dalla cartella
del repo:

    docker compose exec -T loucabot python - [STAGIONE] [DAL_GN] < strumenti/verifica_totali.py

Per ogni sfida con una differenza: punti salvati e ricalcolati (regolamentari col bonus casa, supplementari) e se
cambia chi vince. «arrotondamento» = differenza fino a 0,07 (l'ottavo del totale, salvato a due decimali); «altro»
= di più: è cambiato qualcosa nei dati dopo il calcolo (un tabellino corretto, una formazione), da guardare a parte.
Per correggere una giornata: ricalcolo e convalida come sempre, da loucabot.
"""
import sys

import config
import db
import risultati as R
from decimal import Decimal, ROUND_HALF_UP

from numeri import _dec, testo as tp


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


ARROTONDAMENTO = 0.07


def _f(x) -> float | None:
    """A due decimali con la metà per eccesso, come li salva il database (96,625 → 96,63; round darebbe 96,62)."""
    return None if x is None else float(_dec(x).quantize(Decimal("0.01"), ROUND_HALF_UP))


def confronta(s: str, dal: int = 1) -> list[dict]:
    salvati = db.q("""SELECT * FROM lega_risultati WHERE stagione = %s AND giornata >= %s ORDER BY giornata, casa""",
                   (s, dal), many=True) or []
    per_g: dict[int, list] = {}
    for r in salvati:
        per_g.setdefault(r["giornata"], []).append(r)
    out = []
    for n, righe in sorted(per_g.items()):
        try:
            c = R.calcola(s, n)
        except Exception as err:
            out.append({"giornata": n, "errore": str(err)})
            continue
        nuovi = {r["casa"]: r for r in c["risultati"]}
        for v in righe:
            x = nuovi.get(v["casa"])
            if not x:
                out.append({"giornata": n, "casa": v["casa"], "trasferta": v["trasferta"], "errore": "sfida non ricalcolata"})
                continue
            es = x["esito"]
            nuovo = {"pc": _f(es["regolamentari"][0]), "pt": _f(es["regolamentari"][1]),
                     "sc": _f(es["punti_supplementari"][0]) if es.get("punti_supplementari") else None,
                     "st": _f(es["punti_supplementari"][1]) if es.get("punti_supplementari") else None, "vince": es["vince"]}
            vecchio = {"pc": _f(v["punti_casa"]), "pt": _f(v["punti_trasferta"]), "sc": _f(v["supp_casa"]),
                       "st": _f(v["supp_trasferta"]), "vince": v["vince"]}
            if nuovo == vecchio:
                continue
            delta = max(abs((nuovo[k] or 0) - (vecchio[k] or 0)) for k in ("pc", "pt", "sc", "st"))
            out.append({"giornata": n, "casa": v["casa"], "trasferta": v["trasferta"], "vecchio": vecchio, "nuovo": nuovo,
                        "convalidata": v["convalidato"] is not None, "cambia": nuovo["vince"] != vecchio["vince"],
                        "tipo": "arrotondamento" if delta <= ARROTONDAMENTO and (vecchio["sc"] is None) == (nuovo["sc"] is None)
                        else "altro", "delta": delta})
    return out


def _punti(d: dict) -> str:
    return f"{tp(d['pc'] or 0)} – {tp(d['pt'] or 0)}" + (f" (supp {tp(d['sc'] or 0)} – {tp(d['st'] or 0)})" if d["sc"] is not None else "")


def main():
    s = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else config.stagione()
    dal = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    diff = confronta(s, dal)
    n_g = db.q("SELECT COUNT(DISTINCT giornata) AS n, COUNT(*) AS s FROM lega_risultati WHERE stagione = %s AND giornata >= %s",
               (s, dal), one=True)
    print(f"Stagione {s}, dalla giornata {dal}: {n_g['s']} sfide salvate in {n_g['n']} giornate, ricalcolate col codice di adesso.\n")
    if not diff:
        print("✅ Nessuna differenza: i totali salvati sono quelli giusti.")
        return
    for d in diff:
        if "errore" in d:
            print(f"⚠️ G{d['giornata']} {d.get('casa', '')}: {d['errore']}")
            continue
        segno = "🔴 CAMBIA CHI VINCE" if d["cambia"] else ("🟡" if d["tipo"] == "altro" else "·")
        print(f"{segno} G{d['giornata']} {config.nome(d['casa'])} – {config.nome(d['trasferta'])}"
              f"{'' if d['convalidata'] else ' (non convalidata)'} [{d['tipo']}]\n"
              f"    salvato     {_punti(d['vecchio'])} · vince {d['vecchio']['vince']}\n"
              f"    ricalcolato {_punti(d['nuovo'])} · vince {d['nuovo']['vince']}")
    vere = [d for d in diff if "errore" not in d]
    print(f"\n{len(vere)} sfide diverse: {sum(d['tipo'] == 'arrotondamento' for d in vere)} solo arrotondamento, "
          f"{sum(d['tipo'] == 'altro' for d in vere)} altro, {sum(d['cambia'] for d in vere)} con un vincitore diverso; "
          f"giornate da ricalcolare: {', '.join('G' + str(g) for g in sorted({d['giornata'] for d in vere})) or 'nessuna'}.")
    print("Le «altro» non vengono dall'ottavo: è cambiato qualcosa nei dati dopo il calcolo, guardale prima di ricalcolare.")


if __name__ == "__main__":
    connetti()
    main()
