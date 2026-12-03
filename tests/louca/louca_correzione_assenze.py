import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""strumenti/correzione_assenze.py (v7.49.2, esperimento in sola lettura): stagione finta dove quando manca uno della
rotazione gli altri si dividono i suoi punti; la correzione lo vede, b positivo, e l'errore scende."""
import contextlib, io, random, runpy
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
S = config.stagione()
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'ca%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'ca%%'")
rng = random.Random(5)
for g in range(70):
    d = date(2026, 10, 21) + timedelta(days=g)
    pid = f"ca{g}"
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'CAA', 'CAB', 'STATUS_FINAL')""", (pid, S, d, datetime(d.year, d.month, d.day, 23, tzinfo=timezone.utc)))
    for sq in ("CAA", "CAB"):
        manca = (g * 7 + (sq == "CAB")) % 5 if g >= 6 and g % 3 == 0 else None    # ogni tanto manca uno della rotazione
        for i in range(6):
            if i == manca:
                continue
            mu = 18 + 2 * i + (5 if manca is not None else 0)                     # gli altri si prendono i suoi punti
            db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, titolare, giocato, minuti, fp)
                    VALUES (%s, %s, %s, %s, TRUE, TRUE, 28, %s)""", (pid, f"ca{sq}{i}", f"ca{sq}{i}", sq, round(rng.gauss(mu, 5) * 4) / 4))
prima = db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"]
out = io.StringIO(); argv = _sys.argv; _sys.argv = ["-", S]; esito = True
try:
    with contextlib.redirect_stdout(out):
        runpy.run_path(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))),
                                     "strumenti", "correzione_assenze.py"), run_name="__main__")
except Exception as err:
    esito = err
_sys.argv = argv
db.init_db()
t = out.getvalue()
ok(esito is True and "1. TUTTE LE PARTITE" in t and "2. SOLO LE PARTITE" in t and "3. IL b DI ADESSO" in t, f"le tre parti ({esito})\n" + t[-2600:])
blocco = t.split("2. SOLO LE PARTITE")[1].split("3. IL b")[0]
r = lambda nome: float(next(l for l in blocco.splitlines() if l.strip().startswith(nome)).split()[-3])
ok(r("A. b") < r("media pesata"), "con un assente, la correzione abbassa l'errore")
ok("+" in next(l for l in t.split("3. IL b")[1].splitlines() if "A. b" in l), "b positivo: chi resta fa di più")
ok(db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"] == prima, "non ha scritto niente")
ok("4. IL b CHE USA /xpartita OGGI: +" in t, "la parte 4: il b di /xpartita con la stessa funzione")
import xpartita as XP
XP._B_CACHE.clear()
b_x, n_x = XP.b_assente(S)
b_a10 = float(next(l for l in t.split("3. IL b")[1].splitlines() if "A10." in l).split()[6])
ok(0 < b_x <= XP.B_MAX and n_x > 0 and min(b_a10, XP.B_PARTENZA) - 0.01 <= b_x <= max(b_a10, XP.B_PARTENZA) + 0.01,
   f"b dinamico tra la stima dei dati ({b_a10}) e la partenza ({XP.B_PARTENZA}): {b_x:.2f} su {n_x}")
ok(XP.b_assente(S, partenza=XP.B_PARTENZA) == (b_x, n_x), "in memoria per il giorno")
XP._B_CACHE.clear()
ok(XP.b_assente(S, partenza=50.0)[0] == XP.B_MAX, "mai oltre B_MAX")
XP._B_CACHE.clear()
# compagni Out: CAA2 Out nell'ultimo snapshot e ha giocato nelle ultime 10; CAA5 Out ma non è della rotazione (minuti bassi?
# qui tutti 28 minuti: lo rendo non recente cancellando le sue ultime partite); Questionable non conta
db.q("DELETE FROM nba_infortuni WHERE atleta LIKE 'caCA%%'")
db.salva_infortuni(date(2026, 12, 31), [{"atleta": "caCAA2", "nome": "Ca Due", "squadra": "CAA", "stato": "Out"},
                                        {"atleta": "caCAA3", "nome": "Ca Tre", "squadra": "CAA", "stato": "Questionable"},
                                        {"atleta": "caCAB1", "nome": "Ca B Uno", "squadra": "CAB", "stato": "Out"}])
db.q("DELETE FROM nba_tabellini WHERE atleta = 'caCAB1' AND partita = ANY(%s)", ([f"ca{g}" for g in range(55, 70)],))
co = XP.compagni_out(["CAA", "CAB"], S, datetime(2027, 1, 1, tzinfo=timezone.utc))
ok(co == {"CAA": ["Ca Due"]}, f"compagni Out: solo Out (non Questionable), della rotazione e recenti (CAB1 manca da 15) {co}")
db.q("DELETE FROM nba_infortuni WHERE atleta LIKE 'caCA%%'")
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'ca%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'ca%%'")
