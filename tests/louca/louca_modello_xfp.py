import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""strumenti/modello_xfp.py (v7.48.1, esperimento in sola lettura): una stagione finta dove conta la casa e un
giocatore cambia ruolo a metà; il modello deve accorgersene, e lo script non deve scrivere niente."""
import contextlib, io, random, runpy
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
S = config.stagione()
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'mx%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'mx%%'")
rng = random.Random(7)
SQ = ["MXA", "MXB", "MXC", "MXD"]
liv = {f"mx{s}{i}": 10 + 4 * i for s in SQ for i in range(6)}
for g in range(56):
    d = date(2026, 10, 21) + timedelta(days=g)
    giro = SQ[:] if g % 2 == 0 else [SQ[0], SQ[2], SQ[1], SQ[3]]
    for k in range(2):
        casa, tr = giro[2 * k], giro[2 * k + 1]
        pid = f"mx{g}_{k}"
        db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
                VALUES (%s, %s, 2, %s, %s, %s, %s, 'STATUS_FINAL')""",
             (pid, S, d, datetime(d.year, d.month, d.day, 23, tzinfo=timezone.utc), casa, tr))
        for sq in (casa, tr):
            for i in range(6):
                a = f"mx{sq}{i}"
                mu = liv[a] + (12 if a == "mxMXA0" and g >= 28 else 0) + (3 if sq == casa else -3)
                db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, titolare, giocato, minuti, fp)
                        VALUES (%s, %s, %s, %s, %s, TRUE, %s, %s)""", (pid, a, a, sq, i >= 3, 20 + i * 3, round(rng.gauss(mu, 6) * 4) / 4))
prima = db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"]
out = io.StringIO()
argv = _sys.argv
_sys.argv = ["-", S]
esito = True
try:
    with contextlib.redirect_stdout(out):
        runpy.run_path(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))),
                                     "strumenti", "modello_xfp.py"), run_name="__main__")
except Exception as err:
    esito = err
_sys.argv = argv
db.init_db()
t = out.getvalue()
ok(esito is True and "1. PROVA A FINESTRA" in t and "2. SOLO I GIOCATORI CAMBIATI" in t and "3. QUANTO CONTA" in t,
   f"le tre parti ({esito})\n" + t[-2500:])
casa = next((l for l in t.splitlines() if l.strip().startswith("casa ")), "")
ok(casa and float(casa.split()[-1]) > 0.5, f"il modello vede che in casa si fa di più ({casa.strip()})")
riga = lambda nome: next(l for l in t.splitlines() if l.strip().startswith(nome))
ok(float(riga("modello (ridge)").split()[2]) < float(riga("media pesata (/xpartita adesso)").split()[4]),
   "qui conta la casa: il modello sbaglia meno della media pesata")
ok(db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"] == prima, "non ha scritto niente")
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'mx%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'mx%%'")
