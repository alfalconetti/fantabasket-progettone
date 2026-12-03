import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""strumenti/sinergie.py (v7.49.1, esperimento in sola lettura): stagione finta dove quando manca la stella Y il
compagno X fa +10 e gli altri niente; la sinergia vera si trova, quelle finte no, e la previsione migliora."""
import contextlib, io, random, runpy
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
S = config.stagione()
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'sn%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'sn%%'")
rng = random.Random(3)
for g in range(60):
    d = date(2026, 10, 21) + timedelta(days=g)
    pid = f"sn{g}"
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'SNA', 'SNB', 'STATUS_FINAL')""", (pid, S, d, datetime(d.year, d.month, d.day, 23, tzinfo=timezone.utc)))
    manca_y = g % 4 == 1                                   # la stella manca una partita su quattro (non a referto)
    panca = g % 3 == 0                                     # il fondo panchina a referto con 0 minuti: non è un'assenza
    for sq in ("SNA", "SNB"):
        for i in range(7):
            a = f"sn{sq}{i}"
            if sq == "SNA" and i == 0 and manca_y:
                continue                                    # Y = snSNA0 non gioca
            if sq == "SNA" and i == 6 and panca:            # a referto, 0 minuti, e quel giorno X fa +8: non deve contare
                db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, titolare, giocato, minuti, fp)
                        VALUES (%s, %s, 'Fondo Panca', %s, FALSE, FALSE, 0, 0)""", (pid, a, sq))
                continue
            mu = 15 + 3 * i + (14 if (sq == "SNA" and i == 0) else 0) + (10 if (sq == "SNA" and i == 1 and manca_y) else 0)
            db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, titolare, giocato, minuti, fp)
                    VALUES (%s, %s, %s, %s, TRUE, TRUE, 30, %s)""",
                 (pid, a, {"snSNA0": "Stella Y", "snSNA1": "Spalla X"}.get(a, a), sq, round(rng.gauss(mu, 5) * 4) / 4))
prima = db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"]
out = io.StringIO(); argv = _sys.argv; _sys.argv = ["-", S]; esito = True
try:
    with contextlib.redirect_stdout(out):
        runpy.run_path(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))),
                                     "strumenti", "sinergie.py"), run_name="__main__")
except Exception as err:
    esito = err
_sys.argv = argv
db.init_db()
t = out.getvalue()
ok(esito is True and "1. PROVA ONESTA" in t and "2. LE SINERGIE CHIARE" in t, f"le due parti ({esito})\n" + t[-2500:])
righe2 = [l for l in t.split("2. LE SINERGIE CHIARE")[1].splitlines() if "quando manca" in l]
ok(righe2 and "Stella Y" in righe2[0] and "Spalla X" in righe2[0], f"la prima sinergia è quella vera: {righe2[:1]}")
ok(len(righe2) <= 2, f"niente sinergie finte dal rumore ({len(righe2)} trovate)")
r = lambda nome, blocco: next(l for l in blocco.splitlines() if l.strip().startswith(nome))
sub = t.split("solo le ")[1] if "solo le " in t else ""
ok(sub and float(r("media pesata + sinergie", sub).split()[4]) < float(r("media pesata (/xpartita adesso)", sub).split()[4]),
   "dove la sinergia c'era, la previsione migliora")
ok(db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"] == prima, "non ha scritto niente")
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'sn%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'sn%%'")
