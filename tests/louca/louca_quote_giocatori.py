import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""strumenti/quote_giocatori.py (v8.13.0, Fantaschedine; sola lettura): stagione finta con fantapunti asimmetrici
(le serate storte più lontane di quelle buone): le cinque parti, la forma comune batte la normale, le quote del
metodo giusto non si battono con le strategie semplici (circa −margine), niente scritto."""
import contextlib, io, random, runpy
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
S = config.stagione()
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'qg%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'qg%%'")
rng = random.Random(11)
for g in range(80):
    d = date(2026, 10, 21) + timedelta(days=g)
    pid = f"qg{g}"
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'QGA', 'QGB', 'STATUS_FINAL')""", (pid, S, d, datetime(d.year, d.month, d.day, 23, tzinfo=timezone.utc)))
    for i in range(30):
        mu = 22 + i
        # asimmetrica: di solito un po' sopra la media, ogni tanto una serata storta molto sotto (media = mu)
        x = mu + 4 - rng.expovariate(1 / 4) * 2 + rng.gauss(0, 2) + 4
        x = max(0.0, x - 4)
        db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, titolare, giocato, minuti, fp)
                VALUES (%s, %s, %s, %s, TRUE, TRUE, 30, %s)""", (pid, f"qg{i}", f"qg{i}", "QGA" if i % 2 else "QGB", round(x * 4) / 4))
prima = db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"]
RADICE = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
out = io.StringIO(); argv = _sys.argv; _sys.argv = ["-", S]; esito = True
try:
    with contextlib.redirect_stdout(out):
        runpy.run_path(_os.path.join(RADICE, "strumenti", "quote_giocatori.py"), run_name="__main__")
except Exception as err:
    esito = err
_sys.argv = argv
db.init_db()
t = out.getvalue()
ok(esito is True and all(f"{n}. " in t for n in range(1, 6)), f"le cinque parti ({esito})\n" + t[-3000:])
riga = lambda nome: next(l for l in t.split("2. I TRE METODI")[1].splitlines() if nome in l)
ll = lambda nome: float(riga(nome).split("log loss")[1].split()[0])
ok(ll("C. forma comune") < ll("A. normale"), f"con fantapunti asimmetrici la forma comune batte la normale "
   f"({ll('C. forma comune')} < {ll('A. normale')})")
ok(ll("C. forma comune") < 0.6931, "e fa meglio del 50%")
sopra = float(t.split("sopra la linea (xFP al mezzo punto):")[1].split("%")[0])
ok(sopra > 50, f"asimmetria vista: sopra la media più della metà delle volte ({sopra}%)")
blocco = t.split("quote di C. forma comune:")[1].split("5. LINEA")[0]
g = lambda nome: float(next(l for l in blocco.splitlines() if nome in l).split("%")[0].split()[-1])
ok(all(g(n) < 0 for n in ("sempre over", "sempre under", "media delle ultime 5", "l'ultima partita")),
   "alle quote della forma comune nessuna strategia semplice guadagna")
ok(g("sempre over") > -0.2 * 100 and g("sempre under") > -0.2 * 100, "e perdono circa il margine, non di più")
ok(db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"] == prima, "non ha scritto niente")
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'qg%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'qg%%'")
