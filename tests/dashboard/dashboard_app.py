import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.0.0: la dashboard di Luca (fantabasket-dashboard/app.py) e l'utente PostgreSQL `dashboard` (setup_db.sql).

Accesso con password; strumenti dai comandi che i bot scrivono in dashboard_bot, filtrati per chi agisce (Dev, GM,
ospite); impersonazione (id e nome «Luca per …» nella richiesta, cronologia sua, scadenza); la coda; la sezione Dati in
sola lettura; l'utente dashboard legge tutto e scrive solo la coda."""
import json, os, subprocess, sys, tempfile, time
import psycopg2

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "fantabasket-dashboard"))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)

PG = os.environ["PG_URL"]
d = tempfile.mkdtemp()
open(os.path.join(d, "pw"), "w").write("segreta\n")
os.environ.update(DATABASE_URL=PG, PG_PASSWORD_FILE="/nonesiste", DASHBOARD_PASSWORD_FILE=os.path.join(d, "pw"))
g = json.load(open(os.environ["GLOBALS_PATH"]))
g["ospiti"] = [{"id": 555, "nome": "Giulia", "bot": ["giochi"]}]
json.dump(g, open(os.environ["GLOBALS_PATH"], "w"))

c = psycopg2.connect(PG); c.autocommit = True
cur = c.cursor()
cur.execute("DROP TABLE IF EXISTS dashboard_coda, dashboard_bot")
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
cmd = lambda gm, admin=(), dev=(): json.dumps({"ruoli": {"gm": gm, "admin": list(admin), "dev": list(dev)}})
cur.execute("INSERT INTO dashboard_bot (bot, versione, comandi, avviato, visto) VALUES (%s, 'v1', %s, NOW(), NOW()), (%s, 'v2', %s, NOW(), NOW() - INTERVAL '1 hour')",
            ("main", cmd([["roster", "Roster squadra [team_id]"], ["taglia", "Taglia un giocatore"]], [["set_fase", "Cambia fase"]], [["dev_pg", "Query"]]),
             "giochi", cmd([["giochi", "I giochi"]], [], [["dev_giochi", "Impostazioni"]])))

import app as A
from fastapi.testclient import TestClient
cl = TestClient(A.app, base_url="https://testserver")      # v9.4.17: il cookie è Secure

ok(cl.get("/api/stato").status_code == 401, "senza accesso: 401")
r = cl.post("/api/accedi", json={"password": "sbagliata"})
ok(r.status_code == 401, "password sbagliata: 401")
r = cl.post("/api/accedi", json={"password": "segreta"})
ok(r.status_code == 200 and "fb_dashboard" in r.cookies, "password giusta: dentro (cookie di sessione)")
sc = r.headers.get("set-cookie", "").lower()
ok("secure" in sc and "httponly" in sc and "samesite=strict" in sc, f"v9.4.17: cookie Secure, HttpOnly, SameSite=Strict ({sc[:80]}…)")
pg = cl.get("/")
csp = pg.headers.get("content-security-policy", "")
ok("script-src 'self'" in csp and "frame-ancestors 'none'" in csp, f"v9.4.17: la pagina ha la CSP ({csp[:60]}…)")
ok("<script>" not in pg.text and cl.get("/static/tema.js").status_code == 200, "v9.4.17: niente script inline, il tema è in tema.js")
st = cl.get("/api/stato").json()
ok(st["agisce"]["id"] == 900 and st["agisce"]["ruolo"] == "dev", f"chi agisce è il Dev di globals.json {st['agisce']}")
viv = {b["bot"]: b["vivo"] for b in st["bot"]}
ok(viv == {"main": True, "giochi": False}, f"bot vivi o spenti da dashboard_bot.visto {viv}")

s = cl.get("/api/strumenti").json()
main = next(b for b in s["bot"] if b["bot"] == "main")
ok([(x["nome"], x["livello"]) for x in main["comandi"]] == [("roster", "gm"), ("taglia", "gm"), ("set_fase", "admin"), ("dev_pg", "dev")],
   f"il Dev vede tutti i comandi, ognuno col suo livello {main['comandi']}")
uu = {u["id"]: u for u in cl.get("/api/utenti").json()}
ok(uu[101]["ruolo"] == "gm" and uu[101]["squadra"] == "Alfa" and uu[555]["ruolo"] == "ospite" and uu[900]["ruolo"] == "dev",
   "utenti: GM con la squadra, ospiti, Dev")

r = cl.post("/api/esegui", json={"bot": "main", "tipo": "comando", "testo": "/roster team01"}).json()
cur.execute("SELECT bot, da_id, utente, tipo, testo, stato FROM dashboard_coda WHERE id = %s", (r["id"],))
row = cur.fetchone()
ok(row == ("main", 900, {"id": 900, "nome": "Luca"}, "comando", "/roster team01", "attesa"), f"Esegui: una richiesta in coda {row}")
ok(cl.post("/api/esegui", json={"bot": "boh", "testo": "x"}).status_code == 400, "un bot sconosciuto: rifiutato")

# impersonando un GM
ok(cl.post("/api/impersona", json={"id": 102}).status_code == 200, "impersona un GM")
st = cl.get("/api/stato").json()
ok(st["agisce"]["id"] == 102 and st["agisce"]["nome_richiesta"] == "Luca per GB" and st["impersona_fino"] > time.time() + 29 * 60,
   f"chi agisce è il GM, «Luca per GB», per 30 minuti {st['agisce']}")
s = cl.get("/api/strumenti").json()
main = next(b for b in s["bot"] if b["bot"] == "main")
ok([x["nome"] for x in main["comandi"]] == ["roster", "taglia"], "il GM vede solo i comandi da GM")
r2 = cl.post("/api/esegui", json={"bot": "main", "tipo": "comando", "testo": "/taglia"}).json()
cur.execute("SELECT utente FROM dashboard_coda WHERE id = %s", (r2["id"],))
ok(cur.fetchone()[0] == {"id": 102, "nome": "Luca per GB"}, "la richiesta parte col suo id e «Luca per GB»")
cr = cl.get("/api/cronologia").json()
ok([x["id"] for x in cr] == [r2["id"]], "la cronologia mostra solo le sue richieste")
A._sessioni[next(iter(A._sessioni))]["impersona_fino"] = time.time() - 1
ok(cl.get("/api/stato").json()["agisce"]["id"] == 900, "dopo 30 minuti si torna Luca da soli")

cl.post("/api/impersona", json={"id": 555})
s = cl.get("/api/strumenti").json()
ok([b["bot"] for b in s["bot"]] == ["giochi"] and [x["nome"] for x in s["bot"][0]["comandi"]] == ["giochi"],
   "un ospite vede solo i bot suoi, e solo i comandi da GM")
cl.post("/api/impersona", json={"id": None})
ok(len(cl.get("/api/cronologia").json()) == 2, "tornato Luca, la cronologia è tutta")
q = cl.get(f"/api/richiesta/{r['id']}").json()
ok(q["testo"] == "/roster team01" and q["stato"] == "attesa", "una richiesta si rilegge (per seguirla e riaprirla)")

# Dati
tt = {t["nome"] for t in cl.get("/api/dati/tabelle").json()}
ok({"dashboard_coda", "contratti"} <= tt, "Dati: l'elenco delle tabelle")
t = cl.get("/api/dati/tabella", params={"schema": "public", "nome": "dashboard_coda", "ordina": "id", "discendente": True}).json()
ok(t["totale"] == 2 and t["righe"][0]["id"] == r2["id"], "Dati: una tabella, ordinata")
t = cl.get("/api/dati/tabella", params={"schema": "public", "nome": "dashboard_coda", "filtro": "roster"}).json()
ok(t["totale"] == 1, "Dati: il filtro cerca in tutte le colonne")
ok(cl.get("/api/dati/tabella", params={"schema": "pg_catalog", "nome": "pg_authid"}).status_code == 400, "Dati: solo gli schemi della lega")
ok(cl.get("/api/dati/tabella", params={"schema": "public", "nome": "x; DROP TABLE contratti"}).status_code == 404, "Dati: un nome strano non è una tabella")
qq = cl.post("/api/dati/query", json={"sql": "SELECT 1 AS uno, 'a' AS due"}).json()
ok(qq["righe"] == [{"uno": 1, "due": "a"}], "Dati: una query libera")
w = cl.post("/api/dati/query", json={"sql": "DELETE FROM dashboard_coda"})
cur.execute("SELECT COUNT(*) FROM dashboard_coda")
ok(w.status_code == 400 and "read-only" in w.json()["errore"] and cur.fetchone()[0] == 2, f"Dati: scrivere non si può (sola lettura) {w.json()}")
ok(cl.get("/").status_code == 200 and "app.js" in cl.get("/").text and "pagine.js" in cl.get("/").text and cl.get("/static/app.js").status_code == 200 and cl.get("/static/pagine.js").status_code == 200, "la pagina e i suoi file (anche pagine.js, v9.1.0)")
ok(cl.get("/static/../app.py").status_code == 404, "nessun altro file servito")
mf = cl.get("/manifest.webmanifest")
ok(mf.status_code == 200 and mf.json()["display"] == "standalone" and all(cl.get(i["src"]).status_code == 200 for i in mf.json()["icons"])
   and cl.get("/sw.js").status_code == 200, "installabile (v9.3.0): manifest, icone e service worker")
import re as _re
_comp = open(os.path.join(ROOT, "docker-compose.yml")).read()
_dash = _re.search(r"\n  dashboard:\n(.*?)\n  [a-z]", _comp, _re.S).group(1)
_lan = _re.search(r"\n  dashboard-lan:\n(.*?)\n  [a-z#]", _comp, _re.S).group(1)
ok('"127.0.0.1:${DASHBOARD_PORT:-8095}:8000"' in _dash and "8094}:8443" in _lan and "Caddyfile" in _lan
   and os.path.exists(os.path.join(ROOT, "fantabasket-dashboard", "Caddyfile")),
   "v9.4.4: la dashboard in chiaro solo sul server; in LAN in HTTPS (dashboard-lan, Caddy, porta 8094)")
dep = open(os.path.join(ROOT, "deploy.sh")).read()
ok("certificati_lan()" in dep and "-days 397" in dep and "checkend 2592000" in dep, "il certificato lo crea il deploy, 397 giorni, rifatto 30 giorni prima")
js = cl.get("/static/app.js").text
ok('id="vai-pag"' in js and 'id="prima"' in js and 'id="ultima"' in js and "Math.min(Math.max(1, Math.round(+n) || 1), pagine) - 1" in js,
   "v9.4.30: Dati, il navigatore delle pagine (prima, ultima, numero da scrivere, tenuto tra 1 e l'ultima)")
ok(all(f'id: "{a}"' in js for a in ("scarica", "apri", "copia-img", "copia-testo", "scarica-tutti")) and "barraUscita(m, i)" in js,
   "v9.3.2: sotto immagini e PDF i bottoni Scarica, Apri, Copia (elenco AZIONI_USCITA, estendibile)")

# l'utente PostgreSQL dashboard (setup_db.sql): legge tutto, scrive solo la coda
psql = subprocess.run(["psql", PG, "-v", "ON_ERROR_STOP=1", "-q", "-v", "pw=pwprova", "-f",
                       os.path.join(ROOT, "fantabasket-dashboard", "setup_db.sql")], capture_output=True, text=True)
ok(psql.returncode == 0, f"setup_db.sql gira (e si rilancia) {psql.stderr[-300:]}")
psql = subprocess.run(["psql", PG, "-v", "ON_ERROR_STOP=1", "-q", "-v", "pw=pwprova", "-f",
                       os.path.join(ROOT, "fantabasket-dashboard", "setup_db.sql")], capture_output=True, text=True)
ok(psql.returncode == 0, "rilanciato: nessun errore")
from urllib.parse import urlsplit, urlunsplit
u = urlsplit(PG)
dc = psycopg2.connect(urlunsplit((u.scheme, f"dashboard:pwprova@{u.hostname}{':' + str(u.port) if u.port else ''}", u.path, "", "")))
dc.autocommit = True
k = dc.cursor()
k.execute("SELECT COUNT(*) FROM contratti")
k.execute("INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo) VALUES ('main', 900, '{}', 'comando', '/x')")
ok(True, "l'utente dashboard legge le tabelle della lega e scrive nella coda")
try:
    k.execute("UPDATE contratti SET importo = importo WHERE FALSE")
    ok(False, "l'utente dashboard non deve poter scrivere i contratti")
except psycopg2.Error as e:
    ok("permission denied" in str(e), "ma non può scrivere le altre tabelle (permission denied)")
dc.close()
cur.execute("DROP TABLE dashboard_coda, dashboard_bot")
cur.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM dashboard")
cur.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT ON TABLES FROM dashboard")
