import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.2.0: la mini app di Telegram (fantabasket-miniapp/app.py) e il suo utente PostgreSQL.

Firma di initData (giusta, sbagliata, scaduta, senza); accesso: senza Telegram 401, fuori dalla lega 403, GM dentro
coi suoi comandi; le richieste partono col suo id dalla mini app; non legge le richieste degli altri; azioni solo
dall'elenco e per ruolo (giornata.calcolo no a un GM; squadra.panchina sempre sulla sua squadra); limite di richieste;
l'utente `miniapp` non legge le tabelle della lega e, della coda, vede e scrive solo le righe della mini app."""
import hashlib, hmac, json, os, subprocess, sys, tempfile, threading, time
from urllib.parse import urlencode, urlsplit, urlunsplit
import psycopg2

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
PG = os.environ["PG_URL"]
TOKEN = "123456:PROVA-token"

sys.path.insert(0, os.path.join(ROOT, "fantabasket-miniapp"))
d = tempfile.mkdtemp()
import importlib.util
spec = importlib.util.spec_from_file_location("miniapp_app", os.path.join(ROOT, "fantabasket-miniapp", "app.py"))
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
open(os.path.join(d, "chiave"), "w").write(M.chiave_da_token(TOKEN).hex())
M.CHIAVE_FILE = os.path.join(d, "chiave")
os.environ.update(DATABASE_URL=PG, PG_PASSWORD_FILE="/nonesiste")
# la chiave è quella che calcola deploy.sh (stessa formula)
deploy = open(os.path.join(ROOT, "deploy.sh")).read()
ok('hmac.new(b"WebAppData", t.encode(), hashlib.sha256).hexdigest()' in deploy, "deploy.sh deriva la chiave dal token come la mini app")
ok('secrets/bot_token_miniapp.txt' in deploy and '[ -f "$TOKEN_MINI" ] || TOKEN_MINI="$R/secrets/bot_token_main.txt"' in deploy,
   "v9.3.1: col token del bot della mini app se c'è, se no quello del principale")


def firma(user: dict, auth_date=None, token=TOKEN, extra=None) -> str:
    campi = {"auth_date": str(int(auth_date or time.time())), "query_id": "AAH", "user": json.dumps(user, separators=(",", ":")), **(extra or {})}
    testo = "\n".join(f"{k}={campi[k]}" for k in sorted(campi))
    campi["hash"] = hmac.new(M.chiave_da_token(token), testo.encode(), hashlib.sha256).hexdigest()
    return urlencode(campi)


GM = {"id": 101, "first_name": "Marco"}
ch = M.chiave_da_token(TOKEN)
ok(M.verifica(firma(GM), ch)["id"] == 101, "firma giusta: l'utente")
for nome, x in (("sbagliata", firma(GM, token="999:altro")), ("scaduta", firma(GM, auth_date=time.time() - 3 * 3600)),
                ("vuota", ""), ("senza hash", "user=%7B%22id%22%3A1%7D&auth_date=1")):
    try:
        M.verifica(x, ch); ok(False, f"firma {nome} accettata")
    except ValueError:
        ok(True, f"firma {nome}: rifiutata")
manomessa = firma(GM).replace("101", "900")
try:
    M.verifica(manomessa, ch); ok(False, "initData manomesso accettato")
except ValueError:
    ok(True, "initData manomesso (un altro id): rifiutato")

c = psycopg2.connect(PG); c.autocommit = True
cur = c.cursor()
cur.execute("DROP TABLE IF EXISTS dashboard_coda, dashboard_bot")
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
cmd = json.dumps({"ruoli": {"gm": [["roster", "Roster"]], "admin": [["set_fase", "Fase"]], "dev": [["dev_pg", "Query"]]}})
cur.execute("INSERT INTO dashboard_bot (bot, versione, comandi, visto) VALUES ('main', 'v', %s, NOW()), ('giochi', 'v', %s, NOW())", (cmd, cmd))
# v9.3.2: chi è della lega lo scrive il bot principale nel database (ogni minuto); la mini app non legge config/
from shared import ponte_dashboard as P0
P0.vivo(c, "main")
cur.execute("SELECT persone FROM dashboard_bot WHERE bot = 'main'")
ok(any(p["id"] == 101 and p["ruolo"] == "gm" for p in cur.fetchone()[0]), "il bot principale scrive le persone in dashboard_bot")
sorgente = open(os.path.join(ROOT, "fantabasket-miniapp", "app.py")).read()
ok("GLOBALS_PATH" not in sorgente and "TEAMS_PATH" not in sorgente, "la mini app non legge più globals.json e teams.json")
import re as _re
blocco = _re.search(r"\n  miniapp:\n(.*?)\n  [a-z]", open(os.path.join(ROOT, "docker-compose.yml")).read() + "\n  z", _re.S).group(1)
montati = _re.findall(r"- (\./config[^\s]*)", blocco)
ok(sorted(montati) == ["./config/foto:/dati/foto:ro", "./config/loghi:/dati/loghi:ro"] and "rete_mini" in blocco,
   f"nel compose la mini app di config/ monta solo foto e loghi, in sola lettura, ed è sulla sua rete {montati}")

from fastapi.testclient import TestClient
cl = TestClient(M.app)
H = lambda u: {"X-Init-Data": firma(u)}
ok(cl.post("/api/io").status_code == 401, "senza Telegram (nessun initData): 401")
ok(cl.post("/api/io", headers={"X-Init-Data": firma(GM, token="9:x")}).status_code == 401, "firma di un altro bot: 401")
ok(cl.post("/api/io", headers=H({"id": 4242, "first_name": "Estraneo"})).status_code == 403, "firma giusta ma fuori dalla lega: 403")
io = cl.post("/api/io", headers=H(GM)).json()
ok(io["io"]["id"] == 101 and io["io"]["ruolo"] == "gm" and io["io"]["squadra_id"] == "team01", f"un GM entra, con la sua squadra {io['io']}")
main = next(b for b in io["bot"] if b["bot"] == "main")
ok([x["nome"] for x in main["comandi"]] == ["roster"], "vede solo i comandi da GM")
ok("louca:giornata.calcolo" not in io["azioni"] and "main:squadra.asset" in io["azioni"], "e le azioni da GM")

r = cl.post("/api/esegui", headers=H(GM), json={"bot": "main", "tipo": "comando", "testo": "/roster"}).json()
cur.execute("SELECT origine, da_id, utente, testo FROM dashboard_coda WHERE id = %s", (r["id"],))
row = cur.fetchone()
ok(row[0] == "miniapp" and row[1] == 101 and row[2]["id"] == 101 and row[2]["nome"] == "Marco" and row[3] == "/roster",
   f"la richiesta parte dalla mini app col suo id {row}")
ok(cl.post("/api/esegui", headers=H(GM), json={"bot": "main", "tipo": "azione", "testo": "lega.cap_roster"}).status_code == 400,
   "un'azione non passa da /api/esegui (solo comando, testo, bottone)")
ok(cl.post(f"/api/richiesta/{r['id']}", headers=H(GM)).status_code == 200, "rilegge la sua richiesta")
ok(cl.post(f"/api/richiesta/{r['id']}", headers=H({"id": 102, "first_name": "Altro"})).status_code == 404, "un altro GM no")
cur.execute("INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo) VALUES ('main', 900, '{\"id\": 101}', 'comando', '/dev') RETURNING id")
dash = cur.fetchone()[0]
ok(cl.post(f"/api/richiesta/{dash}", headers=H(GM)).status_code == 404, "né una richiesta della dashboard, anche col suo id")
ok(cl.post("/api/azione", headers=H(GM), json={"bot": "louca", "nome": "giornata.calcolo"}).status_code == 403, "un'azione da admin: 403 a un GM")
ok(cl.post("/api/azione", headers=H(GM), json={"bot": "main", "nome": "inventata"}).status_code == 403, "un'azione fuori dall'elenco: 403")
ospite = {"id": 555, "first_name": "Giulia"}
g = json.load(open(os.environ["GLOBALS_PATH"])); g["ospiti"] = [{"id": 555, "nome": "Giulia", "bot": ["giochi"]}]
json.dump(g, open(os.environ["GLOBALS_PATH"], "w"))
P0.vivo(c, "main"); M._persone["t"] = 0           # il giro successivo del bot e la mini app che rilegge
io = cl.post("/api/io", headers=H(ospite)).json()
ok([b["bot"] for b in io["bot"]] == ["giochi"], "un ospite vede solo i suoi bot")
ok(cl.post("/api/esegui", headers=H(ospite), json={"bot": "main", "testo": "/roster"}).status_code == 403, "e non può usare gli altri")

# un bot finto risponde alle azioni: squadra.panchina di un GM va sempre sulla sua squadra
sys.path.insert(0, ROOT)
from shared import ponte_dashboard as P
import asyncio
P._azioni["ipa"] = {"squadra.panchina": lambda dd, u: {"team_id": dd.get("team_id")}}
fermo = threading.Event()


def finto():
    cc = P._connetti()
    while not fermo.is_set():
        x = P.scadi_e_prendi(cc, "ipa")
        if x:
            P.chiudi(cc, x["id"], asyncio.run(P.esegui(None, x, "ipa")))
        time.sleep(0.05)


th = threading.Thread(target=finto, daemon=True); th.start()
rr = cl.post("/api/azione", headers=H(GM), json={"bot": "ipa", "nome": "squadra.panchina", "dati": {"team_id": "team02"}})
ok(rr.status_code == 200 and rr.json()["dati"] == {"team_id": "team01"}, f"squadra.panchina di un GM: la sua squadra, non quella chiesta {rr.text[:120]}")
fermo.set(); th.join(2)

M.RICHIESTE_MINUTO = 5
M._finestre.clear()
codici = [cl.post("/api/io", headers=H(GM)).status_code for _ in range(7)]
ok(codici[:5] == [200] * 5 and codici[5:] == [429, 429], f"limite di richieste per persona: 429 {codici}")
M.FALLITI_MINUTO = 3; M._finestre.clear()
codici = [cl.post("/api/io", headers={"X-Init-Data": "x"}).status_code for _ in range(5)]
ok(codici[-1] == 429, f"e di tentativi falliti per indirizzo {codici}")
ok(cl.get("/").status_code == 200 and "telegram-web-app.js" in cl.get("/").text, "la pagina (col JavaScript di Telegram)")
import re as _r2
pagina = cl.get("/").text
script = _r2.findall(r'src="/static/([a-z]+\.js)"', pagina)
ok(script[:2] == ["lente.js", "core.js"] and script[-1] == "avvio.js" and all(cl.get(f"/static/{f}").status_code == 200 for f in script)
   and set(script) == {f for f in M.STATICI if f.endswith(".js")},
   f"v9.4.4: i file della pagina, uno per schermata, lente e core per primi (v9.4.7), avvio per ultimo {script}")
ok(M.FIRMA_ORE == 2 and M.verifica(firma(GM, auth_date=time.time() - 3600), M.chiave_da_token(TOKEN))["id"] == GM["id"],
   "v9.4.4: la firma vale 2 ore (un'ora fa sì, tre ore fa no)")
io3 = cl.post("/api/io", headers=H(GM)).json()
ses = io3["sessione"]
ok(cl.post("/api/rinnova", headers={"X-Sessione": ses}).status_code == 200
   and cl.post("/api/io", headers={"X-Sessione": ses}).json()["io"]["id"] == GM["id"],
   "v9.4.4: col gettone di sessione si entra anche senza initData, e si rinnova")
falso_s = ses.split("."); M._finestre.clear()
ok(cl.post("/api/io", headers={"X-Sessione": f"{GM['id'] + 1}.{falso_s[1]}.{falso_s[2]}"}).status_code == 401
   and cl.post("/api/io", headers={"X-Sessione": io3["img"]}).status_code == 401,
   "un gettone di sessione cambiato, o quello delle immagini al suo posto: 401")
ok(cl.get("/static/app.js").status_code == 404 and cl.get("/static/../app.py").status_code == 404, "solo i file della pagina")

# v9.4.0: l'indirizzo vero (l'ultimo di X-Forwarded-For), gli accessi, le immagini col gettone
class _R:
    def __init__(self, h, host="127.0.0.1"):
        self.headers, self.client = h, type("C", (), {"host": host})()
ok(M.indirizzo(_R({"x-forwarded-for": "6.6.6.6, 93.40.1.2"})) == "93.40.1.2" and M.indirizzo(_R({})) == "127.0.0.1",
   "l'indirizzo: l'ultimo di X-Forwarded-For (il primo lo scrive chi chiama), senza la connessione")
cur.execute("SELECT esito, COUNT(*) FROM miniapp_accessi GROUP BY esito")
acc = dict(cur.fetchall())
ok(acc.get("ok", 0) >= 1 and acc.get("firma", 0) >= 1 and acc.get("fuori", 0) >= 1 and acc.get("limite", 0) >= 1,
   f"gli accessi segnati: entrati, senza firma, fuori dalla lega, oltre i limiti {acc}")
M.RICHIESTE_MINUTO = 90; M._finestre.clear()
io2 = cl.post("/api/io", headers=H(GM)).json()
d_img = tempfile.mkdtemp(); os.makedirs(os.path.join(d_img, "nba"))
open(os.path.join(d_img, "4066261.png"), "wb").write(b"\x89PNG foto")
open(os.path.join(d_img, "team01_logo.png"), "wb").write(b"\x89PNG logo")
open(os.path.join(d_img, "nba", "LAL.png"), "wb").write(b"\x89PNG lal")
M.FOTO_DIR = M.LOGHI_DIR = d_img
t = io2["img"]
ok(cl.get(f"/img/giocatore/4066261?t={t}").content == b"\x89PNG foto" and cl.get(f"/img/squadra/team01?t={t}").content == b"\x89PNG logo"
   and cl.get(f"/img/nba/LAL?t={t}").content == b"\x89PNG lal", "le immagini col gettone di /api/io: foto, logo, logo NBA")
ok(cl.get("/img/giocatore/4066261").status_code == 401 and cl.get("/img/giocatore/4066261?t=1.9999999999.abc").status_code == 401,
   "senza gettone o con uno inventato: 401")
ok(cl.get(f"/img/squadra/..%2Fapp?t={t}").status_code in (404, 422) and cl.get(f"/img/giocatore/x.png?t={t}").status_code == 404
   and cl.get(f"/img/altro/1?t={t}").status_code == 404, "solo nomi di file controllati, solo dalle due cartelle")
cl2 = TestClient(M.app, base_url="https://testserver")
cl2.post("/api/io", headers=H(GM))
r_c = cl2.get("/img/giocatore/4066261")
ok(r_c.content == b"\x89PNG foto" and "max-age=604800" in r_c.headers.get("cache-control", ""),
   "v9.4.4: col cookie di /api/io l'indirizzo della foto è fisso (niente gettone), e il telefono la tiene una settimana")
uid_, fino_, _f = t.split(".")
falso = f"999.{fino_}.{_f}"
ok(cl.get(f"/img/giocatore/4066261?t={falso}").status_code == 401, "il gettone di un altro (id cambiato): 401")

# l'utente PostgreSQL della mini app (setup_db.sql, due volte) e la regola sulle righe
for _ in range(2):
    p = subprocess.run(["psql", PG, "-v", "ON_ERROR_STOP=1", "-q", "-v", "pw=pwmini", "-f",
                        os.path.join(ROOT, "fantabasket-miniapp", "setup_db.sql")], capture_output=True, text=True)
ok(p.returncode == 0, f"setup_db.sql gira e si rilancia {p.stderr[-300:]}")
u = urlsplit(PG)
mc = psycopg2.connect(urlunsplit((u.scheme, f"miniapp:pwmini@{u.hostname}{':' + str(u.port) if u.port else ''}", u.path, "", "")))
mc.autocommit = True
k = mc.cursor()
for tab in ("contratti", "giocatori", "registro_azioni"):
    try:
        k.execute(f"SELECT 1 FROM {tab} LIMIT 1"); ok(False, f"miniapp legge {tab}")
    except psycopg2.Error as e:
        ok("permission denied" in str(e), f"l'utente miniapp non legge {tab}")
k.execute("SELECT origine FROM dashboard_coda")
ok({x[0] for x in k.fetchall()} == {"miniapp"}, "della coda vede solo le righe della mini app (non la cronologia della dashboard)")
try:
    k.execute("INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, origine) VALUES ('main', 1, '{}', 'comando', '/x', 'dashboard')")
    ok(False, "miniapp scrive una richiesta «della dashboard»")
except psycopg2.Error as e:
    ok("row-level security" in str(e), "e non può scrivere richieste a nome della dashboard")
k.execute("UPDATE dashboard_coda SET testo = 'x' WHERE id = %s", (dash,))
ok(k.rowcount == 0, "né cambiare le sue righe")
k.execute("SELECT bot FROM dashboard_bot")
ok(len(k.fetchall()) == 2, "legge l'elenco dei comandi")
mc.close()
cur.execute("DROP TABLE dashboard_coda, dashboard_bot")
cur.execute("DROP OWNED BY miniapp")
