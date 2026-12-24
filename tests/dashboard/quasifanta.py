import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.4.12: il bot «Quasi Fanta» di manutenzione (fantabasket-quasifanta/bot.py) e il battito della mini app.

Mini app: il battito scrive miniapp_stato (chi è dentro), prende un reboot chiesto (lo segna fatto, chiede di chiudersi),
rifiuta gli indirizzi bloccati (403, esito «bloccato»). Bot: solo il Dev (agli altri il bottone), /reboot scrive la
richiesta e segue la ripartenza, /stato, /accessi, /dentro, /blocca e /sblocca; il suo utente PostgreSQL non legge le
tabelle della lega né i testi della coda; il compose e il deploy."""
import asyncio, hashlib, hmac, importlib.util, json, os, subprocess, sys, tempfile, time, types
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit, urlunsplit
import psycopg2

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
PG = os.environ["PG_URL"]
os.environ.update(DATABASE_URL=PG, PG_PASSWORD_FILE="/nonesiste")
c = psycopg2.connect(PG); c.autocommit = True
cur = c.cursor()
cur.execute("DROP TABLE IF EXISTS dashboard_coda, dashboard_bot, miniapp_stato, miniapp_manutenzione, miniapp_bloccati")
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
cur.execute("INSERT INTO miniapp_accessi (ip, esito) VALUES ('x', 'tester'), ('x', 'bloccato')")
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())          # rilanciabile, anche con gli esiti nuovi già scritti
cur.execute("TRUNCATE miniapp_accessi")
cur.execute("INSERT INTO dashboard_bot (bot, versione, comandi, visto) VALUES ('main', 'v9.4.12', '{}', NOW())")
from shared import ponte_dashboard as P0
P0.vivo(c, "main")

# ── la mini app ──────────────────────────────────────────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.join(ROOT, "fantabasket-miniapp"))
spec = importlib.util.spec_from_file_location("miniapp_app", os.path.join(ROOT, "fantabasket-miniapp", "app.py"))
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
d = tempfile.mkdtemp(); TOKEN = "123456:PROVA"
open(os.path.join(d, "chiave"), "w").write(M.chiave_da_token(TOKEN).hex()); M.CHIAVE_FILE = os.path.join(d, "chiave")
ok(M.battito() is False, "battito senza richieste: niente da chiudere")
cur.execute("SELECT visto, dentro FROM miniapp_stato WHERE id = 1"); r = cur.fetchone()
ok(r and r[0] and r[1] == [], "il battito scrive l'ora in miniapp_stato")


def firma(user):
    campi = {"auth_date": str(int(time.time())), "user": json.dumps(user, separators=(",", ":"))}
    testo = "\n".join(f"{k}={campi[k]}" for k in sorted(campi))
    campi["hash"] = hmac.new(M.chiave_da_token(TOKEN), testo.encode(), hashlib.sha256).hexdigest()
    return urlencode(campi)


from fastapi.testclient import TestClient
cl = TestClient(M.app)
H = {"X-Init-Data": firma({"id": 101, "first_name": "Marco"}), "X-Forwarded-For": "203.0.113.7"}
ok(cl.post("/api/io", headers=H).status_code == 200, "un GM entra")
M.battito()
cur.execute("SELECT dentro FROM miniapp_stato WHERE id = 1")
ok([x["id"] for x in cur.fetchone()[0]] == [101], "chi è dentro arriva in miniapp_stato")
cur.execute("INSERT INTO miniapp_bloccati (ip, nota) VALUES ('203.0.113.7', 'prova')")
M.battito()
ok(cl.post("/api/io", headers=H).status_code == 403, "indirizzo bloccato: 403 anche con la firma giusta")
cur.execute("SELECT esito FROM miniapp_accessi WHERE ip = '203.0.113.7' ORDER BY id DESC LIMIT 1")
ok(cur.fetchone()[0] == "bloccato", "e negli accessi esito «bloccato»")
cur.execute("DELETE FROM miniapp_bloccati"); M.battito()
ok(cl.post("/api/io", headers=H).status_code == 200, "sbloccato: rientra")
cur.execute("INSERT INTO miniapp_manutenzione (tipo, da) VALUES ('reboot', 'prova') RETURNING id"); rid = cur.fetchone()[0]
ok(M.battito() is True, "reboot chiesto: il battito dice di chiudersi")
cur.execute("SELECT fatta FROM miniapp_manutenzione WHERE id = %s", (rid,))
ok(cur.fetchone()[0] is not None and M.battito() is False, "la richiesta è segnata fatta (una volta sola)")
ok("_ciclo_battito" in open(os.path.join(ROOT, "fantabasket-miniapp", "app.py")).read() and "signal.SIGTERM" in open(os.path.join(ROOT, "fantabasket-miniapp", "app.py")).read(),
   "la mini app si chiude da sola (Docker la riaccende)")

# ── il bot ───────────────────────────────────────────────────────────────────────────────────────────────────────
spec = importlib.util.spec_from_file_location("qf_bot", os.path.join(ROOT, "fantabasket-quasifanta", "bot.py"))
Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)
DEV = json.load(open(os.environ["GLOBALS_PATH"]))["dev_id"]
ok(Q.dev_id() == DEV and Q.versione().startswith("v"), "Dev da globals.json, versione dal CHANGELOG")
risp = []


class Msg:
    chat_id = 1; message_id = 2
    async def reply_text(s, t, **k): risp.append(t); return s


class JQ:
    def __init__(s): s.lavori = []
    def run_repeating(s, f, **k): s.lavori.append((f, k))


def upd(uid, tipo="private"):
    return types.SimpleNamespace(effective_user=types.SimpleNamespace(id=uid, full_name="Luca"), effective_message=Msg(),
                                 effective_chat=types.SimpleNamespace(type=tipo))


def esegui(f, uid=DEV, args=None, jq=None):
    asyncio.run(f(upd(uid), types.SimpleNamespace(args=args or [], job_queue=jq or JQ())))
    return risp[-1] if risp else ""


ok("bottone" in esegui(Q.cmd_stato, uid=101), "un GM: solo il bottone della mini app, niente stato")
t = esegui(Q.cmd_stato)
ok("Mini app viva" in t and "Dentro adesso: 1" in t and "progettone v9.4.12" in t, f"/stato ({t[:80]})")
ok("entrati (da 1 persona)" in t, "v2: accessi dell'ultima ora con quante persone diverse")
# v4: /tempi, attese e durate della coda per bot
cur.execute("""INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, stato, creata, iniziata, finita, origine)
               VALUES ('louca', 101, '{}', 'comando', '/live', 'fatta', NOW() - INTERVAL '10 seconds', NOW() - INTERVAL '8 seconds', NOW() - INTERVAL '3 seconds', 'miniapp'),
                      ('louca', 101, '{}', 'comando', '/live', 'fatta', NOW() - INTERVAL '20 seconds', NOW() - INTERVAL '19 seconds', NOW() - INTERVAL '18 seconds', 'miniapp')""")
t = esegui(Q.cmd_tempi)
ok("Tempi della coda" in t and "louca" in t and "2 richieste" in t and "peggiore 2,0 s" in t, f"v4: /tempi per bot, con l'attesa peggiore ({t[-120:]!r})")
ok("Nessuna richiesta" in esegui(Q.cmd_tempi, args=["1"]) or "louca" in esegui(Q.cmd_tempi, args=["1"]), "v4: /tempi ORE")
jq = JQ()
esegui(Q.cmd_reboot, jq=jq)
cur.execute("SELECT COUNT(*) FROM miniapp_manutenzione WHERE fatta IS NULL AND tipo = 'reboot'")
ok(cur.fetchone()[0] == 1 and jq.lavori and jq.lavori[0][0] == Q._segui_reboot, "/reboot: la richiesta nel database e il bot segue la ripartenza")
# la mini app la prende e riparte: il bot lo vede
M.battito(); cur.execute("UPDATE miniapp_stato SET avviata = NOW() + INTERVAL '1 second'")
modifiche = []


class BotFinto:
    async def edit_message_text(s, t, **k): modifiche.append(t)
    async def send_message(s, *a, **k): modifiche.append(a[1] if len(a) > 1 else k.get("text"))


lavoro = types.SimpleNamespace(data=jq.lavori[0][1]["data"], schedule_removal=lambda: modifiche.append("tolto"))
asyncio.run(Q._segui_reboot(types.SimpleNamespace(job=lavoro, bot=BotFinto())))
ok(any("ripartita" in str(x) for x in modifiche) and "tolto" in modifiche, f"ripartita: il bot lo dice e smette di guardare {modifiche}")
t = esegui(Q.cmd_dentro)
ok("Marco" in t, "/dentro")
ok("Uso:" in esegui(Q.cmd_blocca, args=["non-un-ip"]), "/blocca con un indirizzo sbagliato: l'uso")
t = esegui(Q.cmd_blocca, args=["198.51.100.4", "tentativi"])
cur.execute("SELECT nota FROM miniapp_bloccati WHERE ip = '198.51.100.4'")
ok(cur.fetchone()[0] == "tentativi" and "bloccato" in t, "/blocca IP nota")
ok("198.51.100.4" in esegui(Q.cmd_bloccati), "/bloccati")
esegui(Q.cmd_sblocca, args=["198.51.100.4"])
cur.execute("SELECT COUNT(*) FROM miniapp_bloccati"); ok(cur.fetchone()[0] == 0, "/sblocca")
cur.execute("INSERT INTO miniapp_accessi (ip, esito) SELECT '192.0.2.9', 'firma' FROM generate_series(1, 3)")
t = esegui(Q.cmd_accessi, args=["3"])
ok("Ultime 24 ore" in t and "Ultimi 3 giorni" in t and "192.0.2.9" in t and "senza firma" in t, "/accessi coi rifiutati")
# la mini app ferma: avviso una volta, poi quando riparte
cur.execute("UPDATE miniapp_stato SET visto = NOW() - INTERVAL '10 minutes'")
modifiche.clear()
asyncio.run(Q.job_battito(types.SimpleNamespace(bot=BotFinto()))); asyncio.run(Q.job_battito(types.SimpleNamespace(bot=BotFinto())))
ok(len(modifiche) == 1 and "non batte" in modifiche[0], "ferma da 10 minuti: un avviso solo")
M.battito(); asyncio.run(Q.job_battito(types.SimpleNamespace(bot=BotFinto())))
ok(len(modifiche) == 2 and "di nuovo viva" in modifiche[1], "e quando riparte")

# ── v9.4.15: solo i tester ──
cur.execute("DELETE FROM miniapp_tester; DELETE FROM miniapp_regole")
ok("aperta a tutta la lega" in esegui(Q.cmd_tester), "/tester: di default aperta a tutti")
esegui(Q.cmd_tester_solo); M._prova["t"] = -1e9
ok(cl.post("/api/io", headers=H).status_code == 403, "solo tester: un GM che non è tester non entra")
cur.execute("SELECT esito FROM miniapp_accessi ORDER BY id DESC LIMIT 1"); ok(cur.fetchone()[0] == "tester", "negli accessi «tester»")
HD = {"X-Init-Data": firma({"id": DEV, "first_name": "Luca"}), "X-Forwarded-For": "203.0.113.8"}
ok(cl.post("/api/io", headers=HD).status_code == 200, "il Dev entra sempre")
_pp = Q.persone(); _nome = next(x["nome"] for x in _pp if int(x["id"]) == 101)
t = esegui(Q.cmd_tester_aggiungi, args=[_nome])
ok("Più persone" in t and "101" in t, f"/tester_aggiungi con un nome di più persone: chiede l'id ({t[:80]})")
t = esegui(Q.cmd_tester_aggiungi, args=["101"])
ok("Tester" in t and "101" in t, f"/tester_aggiungi per id ({t[:80]})"); M._prova["t"] = -1e9
ok(cl.post("/api/io", headers=H).status_code == 200, "da tester entra")
ok("101" in esegui(Q.cmd_tester) and "solo per i tester" in risp[-1], "/tester: modo ed elenco")
esegui(Q.cmd_tester_togli, args=["101"]); M._prova["t"] = -1e9
ok(cl.post("/api/io", headers=H).status_code == 403, "/tester_togli: fuori di nuovo")
esegui(Q.cmd_tester_tutti); M._prova["t"] = -1e9
ok(cl.post("/api/io", headers=H).status_code == 200, "/tester_tutti: aperta a tutti")
ok("solo_tester" in open(os.path.join(ROOT, "deploy.sh")).read(), "il deploy la fa partire «solo tester» la prima volta")

# ── l'utente PostgreSQL del bot ──────────────────────────────────────────────────────────────────────────────────
for _ in range(2):
    p = subprocess.run(["psql", PG, "-v", "ON_ERROR_STOP=1", "-q", "-v", "pw=pwqf", "-f",
                        os.path.join(ROOT, "fantabasket-quasifanta", "setup_db.sql")], capture_output=True, text=True)
ok(p.returncode == 0, f"setup_db.sql gira e si rilancia {p.stderr[-300:]}")
u = urlsplit(PG)
qc = psycopg2.connect(urlunsplit((u.scheme, f"quasifanta:pwqf@{u.hostname}{':' + str(u.port) if u.port else ''}", u.path, "", "")))
qc.autocommit = True
k = qc.cursor()
for sql in ("SELECT 1 FROM contratti LIMIT 1", "SELECT testo FROM dashboard_coda LIMIT 1", "SELECT uscite FROM dashboard_coda LIMIT 1",
            "SELECT comandi FROM dashboard_bot LIMIT 1"):
    try:
        k.execute(sql); ok(False, f"quasifanta: {sql}")
    except psycopg2.Error as e:
        ok("permission denied" in str(e), f"l'utente quasifanta no: {sql}")
k.execute("SELECT COUNT(*) FROM dashboard_coda WHERE origine = 'miniapp'"); k.execute("SELECT esito FROM miniapp_accessi LIMIT 1")
k.execute("SELECT persone FROM dashboard_bot LIMIT 1"); k.execute("INSERT INTO miniapp_tester (uid) VALUES (1)"); k.execute("INSERT INTO miniapp_regole VALUES ('x', 'y')")
k.execute("INSERT INTO miniapp_manutenzione (tipo, da) VALUES ('reboot', 'x')"); k.execute("INSERT INTO miniapp_bloccati (ip) VALUES ('192.0.2.1')")
ok(True, "conta la coda, legge gli accessi, chiede il reboot, blocca")
qc.close()
cur.execute("DELETE FROM miniapp_bloccati; DELETE FROM miniapp_manutenzione; DELETE FROM miniapp_tester; DELETE FROM miniapp_regole")

# ── compose, deploy, il principale ───────────────────────────────────────────────────────────────────────────────
import re
comp = open(os.path.join(ROOT, "docker-compose.yml")).read()
blocco = re.search(r"\n  quasifanta:\n(.*?)\n  [a-z]|\n  quasifanta:\n(.*?)\n\n[a-z]", comp + "\n\nz", re.S)
b = blocco.group(1) or blocco.group(2)
ok("bot_token_miniapp" in b and "docker.sock" not in comp and "read_only: true" in b and "./config/globals.json:/config/globals.json:ro" in b,
   "compose: col token del bot, senza il socket di Docker, in sola lettura, di config/ solo globals.json")
dep = open(os.path.join(ROOT, "deploy.sh")).read()
ok("pg_password_quasifanta.txt" in dep and "fantabasket-quasifanta/setup_db.sql" in dep, "deploy: password e utente del bot")
ok("await controlla_accessi(" not in open(os.path.join(ROOT, "shared", "ponte_dashboard.py")).read(),
   "il bot principale non manda più gli avvisi degli accessi (li manda Quasi Fanta)")
# v9.4.18: /tempi andava in «permission denied for table dashboard_coda» (iniziata e finita non concesse): ogni colonna
# di dashboard_coda letta dal bot deve stare nel GRANT per colonne di setup_db.sql
import re as _re
_coda = open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read()
_colonne = set(_re.findall(r"^\s{4}([a-z_]+)\s", _coda.split("CREATE TABLE IF NOT EXISTS dashboard_coda (", 1)[1].split(");", 1)[0], _re.M))
_grant = _re.search(r"GRANT SELECT \(([^)]*)\) ON dashboard_coda TO quasifanta", open(os.path.join(ROOT, "fantabasket-quasifanta", "setup_db.sql")).read())
_concesse = {c.strip() for c in _grant.group(1).split(",")} if _grant else set()
_sorgente = open(os.path.join(ROOT, "fantabasket-quasifanta", "bot.py")).read()
_lette = set()
for _q in _re.findall(r'"""(.*?)"""', _sorgente, _re.S):
    if "dashboard_coda" in _q:
        _lette |= {w for w in _re.findall(r"[a-z_]+", _re.sub(r"'[^']*'", "", _q)) if w in _colonne}   # senza le costanti tra apici
ok(_lette and _lette <= _concesse, f"setup_db.sql concede tutte le colonne di dashboard_coda che il bot legge ({sorted(_lette - _concesse) or 'tutte'})")
cur.execute("DROP TABLE dashboard_coda, dashboard_bot")
