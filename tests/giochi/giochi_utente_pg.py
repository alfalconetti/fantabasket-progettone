import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.11.0 (Luca, 10/12): QF Games con un utente PostgreSQL suo (fantabasket-giochi/setup_db.sql, come klra): scrive
solo le tabelle giochi_*, il resto della lega lo legge e basta. Qui: lo script si rilancia, col nuovo utente le
migrazioni e le partite funzionano, le tabelle della lega no (e neanche quelle create dopo, che però legge)."""
import shutil, subprocess
from urllib.parse import urlparse
import psycopg2
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
RADICE = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
URL = _os.environ["DATABASE_URL"]
u = urlparse(URL)
PW = "prova_giochi_123"


def setup() -> int:
    testo = f"\\set pw '{PW}'\n" + open(_os.path.join(RADICE, "fantabasket-giochi", "setup_db.sql"), encoding="utf-8").read()
    r = subprocess.run(["psql", URL, "-v", "ON_ERROR_STOP=1", "-q"], input=testo, text=True, capture_output=True)
    if r.returncode:
        print(r.stderr[-800:])
    return r.returncode


if not shutil.which("psql"):
    ok(True, "psql non c'è: prova saltata")
    raise SystemExit(0)
su = psycopg2.connect(URL); su.autocommit = True
cs = su.cursor()
import db as GDB                                   # come fb: le tabelle giochi_* ci sono
GDB.init_db()
ok(setup() == 0 and setup() == 0, "lo script si esegue e si rilancia")
cs.execute("SELECT DISTINCT tableowner FROM pg_tables WHERE tablename LIKE 'giochi\\_%'")
ok([r[0] for r in cs.fetchall()] == ["giochi"], "le tabelle giochi_* sono dell'utente giochi")
g = psycopg2.connect(host=u.hostname, port=u.port or 5432, dbname=u.path.lstrip("/"), user="giochi", password=PW)
g.autocommit = True
c = g.cursor()


def prova(sql, params=None) -> str:
    try:
        c.execute(sql, params)
        return "ok"
    except psycopg2.Error as err:
        return (err.pgerror or str(err)).strip().splitlines()[0]


_os.environ["DATABASE_URL"] = f"postgresql://giochi:{PW}@{u.hostname}:{u.port or 5432}/{u.path.lstrip('/')}"
try:
    GDB.init_db(); _m = "ok"                        # come all'avvio del bot: pool nuovo e migrazioni
    GDB.q("SELECT 1")
except Exception as err:
    _m = str(err)
ok(_m == "ok", f"col nuovo utente le migrazioni dei giochi vanno ({_m[:120]})")
ok(prova("INSERT INTO giochi_partite (gioco, modo, uid, team_id, stato, seme) VALUES ('hol', 'attuale', 424242, 'team01', 'finita', 'x') RETURNING numero") == "ok"
   and c.fetchone()[0] >= 1, "scrive le sue partite (col numero del trigger)")
ok(prova("DELETE FROM giochi_partite WHERE uid = 424242") == "ok", "e le cancella")
for sql in ("SELECT count(*) FROM giocatori", "SELECT count(*) FROM bref_stats", "SELECT count(*) FROM contratti"):
    ok(prova(sql) == "ok", f"legge la lega: {sql}")
for sql in ("INSERT INTO giocatori (nome_bref) VALUES ('Mai Scritto')", "UPDATE contratti SET importo = importo",
            "DELETE FROM nba_partite", "TRUNCATE lega_risultati", "DROP TABLE giocatori", "ALTER TABLE contratti ADD COLUMN x INT"):
    e = prova(sql)
    ok(e != "ok" and ("permission denied" in e or "must be owner" in e), f"non scrive la lega: {sql.split()[0]} ({e[:60]})")
cs.execute("CREATE TABLE IF NOT EXISTS prova_nuova_lega (x INT)")
ok(prova("SELECT count(*) FROM prova_nuova_lega") == "ok" and prova("INSERT INTO prova_nuova_lega VALUES (1)") != "ok",
   "una tabella nuova della lega: la legge, non la scrive")
cs.execute("DROP TABLE prova_nuova_lega")
g.close()
cs.execute("REASSIGN OWNED BY giochi TO CURRENT_USER")
cs.execute("DROP OWNED BY giochi")
cs.execute("DROP ROLE giochi")
src = open(_os.path.join(RADICE, "deploy.sh"), encoding="utf-8").read()
ok("fantabasket-giochi/setup_db.sql" in src and "pg_password_giochi" in src, "deploy.sh: la password e lo script prima di avviare il bot")
dc = open(_os.path.join(RADICE, "docker-compose.yml"), encoding="utf-8").read()
i = dc.index("\n  giochi:")
ok("postgresql://giochi@postgres/fantabasket" in dc[i:i + 1500] and "pg_password_giochi" in dc[i:i + 1500], "il compose: il bot dei giochi con l'utente giochi")
