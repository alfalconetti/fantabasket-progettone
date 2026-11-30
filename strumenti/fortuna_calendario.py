#!/usr/bin/env python3
"""Fortuna del calendario da riga di comando (v7.44.4; dalla v7.45.0 i conti sono in fantabasket-loucabot/fortuna.py,
gli stessi di /fortuna_calendario). Solo lettura: non scrive niente. Si lancia nel container di loucabot, dalla
cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] [CALENDARI] < strumenti/fortuna_calendario.py

(CALENDARI di default 2000; per la stagione in corso basta `python - - 5000`.) Come funziona: vedi fortuna.py.
"""
import os
import sys

import config
import db
import fortuna as F


def connetti():
    """Il pool di loucabot in sola lettura, senza migra() (come strumenti/verifica_scenari.py)."""
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


def main():
    connetti()
    a = [x for x in sys.argv[1:] if x != "-"]
    s = a[0] if a and len(a[0]) == 4 else config.stagione()
    k = int(a[-1]) if a and len(a[-1]) != 4 and a[-1].isdigit() else F.CALENDARI
    print(f"Stagione {s}: rifaccio il calcolo delle giornate convalidate…", file=sys.stderr)
    try:
        d = F.calcola(s, k, avanzamento=lambda i, k: print(f"  {i}/{k} calendari", file=sys.stderr))
    except ValueError as err:
        print(f"Stagione {s}: {err}")
        return
    print(f"Stagione {s} · {d['n']} giornate (G{d['giornate'][0]}–G{d['giornate'][-1]}) · {k} calendari estratti con lo schema del sorteggio")
    if d["diversi"]:
        print(f"⚠️ rifacendo il calcolo, esiti diversi da quelli convalidati in: {', '.join(d['diversi'])} "
              "(correzioni arrivate dopo: qui contano i punteggi di adesso)")
    print(f"Partite ai supplementari: in media {d['supp']:.1f} su {d['totale']} a calendario\n")
    for c in d["conf"]:
        print(f"── {c['nome']} ──")
        print(f"{'squadra':<24} {'vere':>4} {'media':>5} {'10–90%':>7} {'fortuna':>7} {'meno%':>5} {'più%':>5} {'PO%':>5} {'bye%':>5} {'posto':>5} {'vero':>4}")
        for x in c["righe"]:
            print(f"{x['nome'][:24]:<24} {x['vere']:>4} {x['media']:>5.1f} {x['p10']:>3.0f}–{x['p90']:<3.0f} "
                  f"{x['fortuna']:>+7.1f} {x['meno']:>4}% {x['piu']:>4}% {x['po']:>4}% {x['bye']:>4}% {x['posto']:>5.1f} {x['vero']:>4}")
        print()
    print("vere = vittorie col calendario vero · media e 10–90% = sui calendari estratti · fortuna = vere − media "
          "(+ = il calendario vero l'ha aiutata) · meno% / più% = in quanti calendari avrebbe vinto meno / di più · "
          "PO% e bye% = quante volte nelle prime 6 e nelle prime 2 della conference · posto = posto medio in conference, "
          "vero = quello di adesso")


if __name__ == "__main__":
    main()
