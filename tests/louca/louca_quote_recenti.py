import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""strumenti/quote_recenti.py (Fantaschedine, sola lettura): stagione finta dove a metà stagione metà dei giocatori
cambia minuti (e fantapunti): la variante dei minuti segue prima il cambio e ha il centro più giusto; le quattro parti,
niente scritto."""
import contextlib, io, random, runpy
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
S = config.stagione()
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'qr%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'qr%%'")
rng = random.Random(3)
for g in range(70):
    d = date(2026, 10, 21) + timedelta(days=g)
    pid = f"qr{g}"
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'QRA', 'QRB', 'STATUS_FINAL')""", (pid, S, d, datetime(d.year, d.month, d.day, 23, tzinfo=timezone.utc)))
    for i in range(30):
        fpm = 0.9 + i * 0.03
        mi = 30.0
        if i % 2 and g >= 35:
            mi = 38.0 if i % 4 == 1 else 22.0           # cambio di ruolo a metà stagione
        mi += rng.gauss(0, 2)
        x = fpm * mi + rng.gauss(0, 5)
        db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, titolare, giocato, minuti, fp)
                VALUES (%s, %s, %s, %s, TRUE, TRUE, %s, %s)""", (pid, f"qr{i}", f"qr{i}", "QRA", round(mi), round(max(x, 0) * 4) / 4))
prima = db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"]
RADICE = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
out = io.StringIO(); argv = _sys.argv; _sys.argv = ["-", S]; esito = True
try:
    with contextlib.redirect_stdout(out):
        runpy.run_path(_os.path.join(RADICE, "strumenti", "quote_recenti.py"), run_name="__main__")
except Exception as err:
    esito = err
_sys.argv = argv
db.init_db()
t = out.getvalue()
ok(esito is True and all(f"{n}. " in t for n in range(1, 5)), f"le quattro parti ({esito})\n" + t[-3500:])
c = lambda nome: float(next(l for l in t.split("1. IL CENTRO")[1].splitlines() if l.strip().startswith(nome)).split("RMSE")[1].split()[0])
ok(c("minuti") < c("attuale") < c("uguali"), f"col cambio di minuti: minuti < attuale < uguali ({c('minuti')}, {c('attuale')}, {c('uguali')})")
ok(c("metà vita 3") < c("metà vita 12"), "metà vita corta segue prima il cambio")
ok(db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"] == prima, "non ha scritto niente")
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'qr%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'qr%%'")
