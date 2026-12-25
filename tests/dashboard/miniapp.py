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
# v9.4.17: CSP sulla pagina e niente gestori inline nel JavaScript (la CSP li bloccherebbe)
csp = cl.get("/").headers.get("content-security-policy", "")
ok("script-src 'self' https://telegram.org" in csp and "frame-ancestors" in csp and "object-src 'none'" in csp, f"v9.4.17: la CSP sulla pagina ({csp[:70]}…)")
_qui = os.path.join(ROOT, "fantabasket-miniapp", "static")
inline = [(f, m) for f in os.listdir(_qui) if f.endswith(".js") for m in _r2.findall(r'<[a-z]+[^>]*\son[a-z]+="', open(os.path.join(_qui, f), encoding="utf-8").read())]
ok(not inline and "<script>" not in pagina, f"v9.4.17: nessun onclick=/onerror= nel markup né script inline {inline[:2]}")
# v9.4.17: il completamento dei free agent e il conto del simulatore, provati in node con le funzioni vere dei file
import shutil as _sh
if _sh.which("node"):
    _js = open(os.path.join(_qui, "mercato.js"), encoding="utf-8").read(), open(os.path.join(_qui, "simula.js"), encoding="utf-8").read()
    def _f(src, nome):
        i = src.index(nome); j = src.index("\n}\n", i) + 3 if src[i:].startswith("function") else src.index(";\n", i) + 2
        return src[i:j]
    prova = "\n".join([
        'const E = (t) => String(t ?? ""); const virgola = (x, d = 1) => Number(x).toFixed(d).replace(".", ",");',
        _f(_js[0], "const senzaAccenti"), _f(_js[0], "function cercaFA"), _f(_js[0], "function evidenziaFA"),
        _f(_js[1], "const numIt"), _f(_js[1], "const ottavi"), "const SIM = { v: {} };",
        _f(_js[1], "function cursoriRiga"), _f(_js[1], "function punteggioRiga"), _f(_js[1], "function contaSimula"),
        'const R = [{nome: "Dario Šarić", media: 18}, {nome: "Nikola Vučević", media: 20}, {nome: "Bogdan Bogdanović", media: 15}, {nome: "Bojan Bogdanović", media: 12}, {nome: "Luka Dončić", media: 50}];',
        'const out = {saric: cercaFA("saric", R).map(x => x.nome), vucev: cercaFA("vucev", R).map(x => x.nome), bogdan: cercaFA("bogdan", R).map(x => x.nome),',
        '  doncic: cercaFA("DONCIC", R).map(x => x.nome), nulla: cercaFA("zzz", R).length, ev: evidenziaFA("Dario Šarić", "saric")};',
        'const fp = (t) => ({t, k: "fp"}), pr = {t: "vs DEN", k: "prossima"}, vu = {t: "", k: "vuota"};',
        'const riga = (posto, tit, celle, media, gid, tag = "", f = 0) => ({posto, titolare: tit, celle, media, gid, tag, fp: f, nome: posto});',
        'SIM.d = {notti: ["a", "b"], bonus: "3,00", regole: {scarto: 5, panchina: 2}, squadre: [',
        ' {id: "A", lato: "casa", bonus: "3,00", righe: [riga("PG", true, [fp("30,00"), vu], "20", 1), riga("SG", true, [fp("41,00"), pr], "38,25", 2), riga("SF", true, [vu, vu], "10", 3, "", 10),',
        '   riga("PF", true, [fp("20,00"), vu], "1", 4), riga("C", true, [fp("10,00"), vu], "1", 5), riga("1", false, [fp("14,00"), vu], "1", 6), riga("2", false, [vu, vu], "1", 7, "doppio", 9)]},',
        ' {id: "B", lato: "trasferta", bonus: "", righe: [riga("PG", true, [fp("40,00"), vu], "1", 11), riga("SG", true, [fp("30,00"), vu], "1", 12), riga("SF", true, [fp("20,00"), vu], "1", 13),',
        '   riga("PF", true, [fp("20,00"), vu], "1", 14), riga("C", true, [fp("27,00"), vu], "1", 15), riga("1", false, [fp("11,00"), vu], "1", 16), riga("2", false, [fp("5,00"), vu], "1", 17)]}]};',
        'let r = contaSimula(); out.media = [r.c, r.t, r.supp, r.vince];',
        'SIM.v["A|1|1"] = 0; r = contaSimula(); out.zero = [r.c, r.t, r.supp, r.vince];',
        'SIM.v["A|1|1"] = 100; r = contaSimula(); out.cento = [r.c, r.t, r.supp, r.vince];',
        'console.log(JSON.stringify(out));'])
    _o = subprocess.run(["node", "-e", prova], capture_output=True, text=True)
    try:
        J = json.loads(_o.stdout)
    except ValueError:
        J = {}
        print(_o.stderr[-600:])
    ok(J.get("saric") == ["Dario Šarić"] and J.get("vucev") == ["Nikola Vučević"] and J.get("bogdan") == ["Bogdan Bogdanović", "Bojan Bogdanović"]
       and J.get("doncic") == ["Luka Dončić"] and J.get("nulla") == 0 and J.get("ev") == "Dario <mark>Šarić</mark>",
       f"v9.4.17: free agent senza accenti, dal cognome o da un pezzo, più forti prima {J.get('bogdan')} {J.get('ev')}")
    # A: 30 + media(41, 38.25)=39.625 + 10 (senza partite: com'è adesso) + 20 + 10 = 109.625 + 3; B: 137. Scarto 24.375 → vince B
    ok(J.get("media") == [112.625, 137, 0, "trasferta"], f"simulatore: alla media vince la trasferta, nessun supplementare {J.get('media')}")
    # SG a 0: media(41, 0)=20.5 → A 93.5; a 100: media(41, 100)=70.5 → A 143.5 vs 137: scarto 6.5, vince A
    ok(J.get("zero") == [93.5, 137, 0, "trasferta"] and J.get("cento") == [143.5, 137, 0, "casa"],
       f"simulatore: la partita da giocare fa media con quelle giocate {J.get('zero')} {J.get('cento')}")
else:
    ok(True, "(node non c'è: niente prova del JavaScript)")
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
# v9.4.18 (Luca 24/12: «se schiaccio sulle partite dalla sezione Giornata non succede nulla»): le righe di righeLive si
# collegano con collegaPartite ovunque compaiano
_st = os.path.join(ROOT, "fantabasket-miniapp", "static")
_senza = [f for f in sorted(os.listdir(_st)) if f.endswith(".js") and f != "home.js"
          and "righeLive(" in open(os.path.join(_st, f)).read() and "collegaPartite(" not in open(os.path.join(_st, f)).read()]
ok(not _senza and "function collegaPartite(" in open(os.path.join(_st, "home.js")).read(),
   f"le partite del live si toccano anche fuori da Home (Giornata) {_senza or ''}")
# v9.4.19 (Luca 24/12): il foglio di una partita ha in cima il tabellone con le squadre toccabili, e il bottone Simula
# sta fuori dal riquadro che si ridisegna (prima spariva cambiando squadra o aprendo la panchina)
_home = open(os.path.join(_st, "home.js")).read()
_ap = _home[_home.index("async function apriPartita"):_home.index("function tabellonePartita")]
ok("tabellonePartita(" in _ap and 'id="lp-tab"' in _ap and 'id="lp-sim"' in _ap and "b.prepend" not in _ap
   and "apriSquadra" in _home[_home.index("function tabellonePartita"):],
   "foglio della partita: tabellone con le squadre che aprono la squadra, Simula fuori dal ridisegno")
# v9.4.20 (Luca 24/12): l'ultima partita calcolata nella Home, senza toccare niente
ok("function ultimaPartita" in _home and 'az("louca", "partita.ultima"' in _home and ("louca", "partita.ultima") in M.AZIONI,
   "Home: l'ultima partita calcolata (azione partita.ultima, ammessa nella mini app)")
ok("PER_SQUADRA" in open(os.path.join(_st, "core.js")).read() and "vaiAllaMia(x.dataset.vai)" in _home,
   "i bottoni «da fare» della Home (la tua panchina, il tuo quintetto) riportano alla propria squadra (v9.4.22: i tab no, c'è lo switch)")
# v9.4.20 (Luca 24/12): panchina mandata in sola lettura con «Modifica», nome vero di default, trascinamento al posto di
# ▲▼ con la ✕ a parte, e le scelte come nel bot (panchinari nel quintetto e viceversa, tranne le squadre «solo bot»)
_gio = open(os.path.join(_st, "giornata.js")).read()
_cp = _gio[_gio.index("function cardPanchina"):_gio.index("const titolare")]
ok('id="modifica-p"' in _cp and "Q.modP" in _cp and "data-su" not in _gio and "data-giu" not in _gio
   and 'class="mani"' in _cp and "data-togli" in _cp and "function trascinabile" in _gio,
   "Giornata: panchina mandata in sola lettura con Modifica, si riordina trascinando, la ✕ a parte")
ok("nomi[r.giocatore_id] || r.testo" in _gio and "testo: g.nome }" in _gio, "Giornata: il testo di default è il nome vero")
_sr = _gio[_gio.index("function scegliRuolo"):_gio.index("function aggiungiPanchina")]
_ag = _gio[_gio.index("function aggiungiPanchina"):]
ok("Q.d.solo_bot && panca.has" in _sr and "Q.d.solo_bot && titolari.has" in _ag,
   "Giornata: i panchinari si scelgono nel quintetto e viceversa, tranne le squadre «solo bot»")
# v9.4.21 (Luca 24/12): in Home, senza live, la giornata convalidata e la prossima (home.giornate); in Giornata ◀ ▶ per
# scorrere tutte le giornate, quelle diverse da quintetto e panchina come in Home (giornata.vista)
_ho = open(os.path.join(_st, "home.js")).read()
ok("async function giornateHome" in _ho and "function htmlVista" in _ho and "function giornataApribile" in _ho
   and 'puo("louca", "home.giornate")' in _ho and "numero: +numero" in _ho, "Home: giornata convalidata e prossima, apribili")
ok("function navGiornate" in _gio and "function vaiGiornata" in _gio and "htmlVista(r.vista" in _gio and "Q.num = null" in _gio,
   "Giornata: ◀ ▶ per scorrere le giornate, le altre come in Home")
_app = open(os.path.join(ROOT, "fantabasket-miniapp", "app.py")).read()
ok('("louca", "home.giornate")' in _app and '("louca", "giornata.vista")' in _app, "AZIONI: home.giornate e giornata.vista")
# v9.4.22 (Luca 24/12): lo switch della squadra in alto su tutto, solo per guardare («non si deve in nessun modo poter
# impersonificare qualcun altro… anche per tutti i comandi della barra di sinistra»): cambia S.team e basta, mai S.io;
# pannello di sinistra, parametri dei comandi e mercato non partono dalla squadra guardata; la tendina per schermata è sparita
_co = open(os.path.join(_st, "core.js")).read()
_sw = _co[_co.index("function disegnaSwitch"):_co.index("function vaiAllaMia")]
ok("S.team = id" in _sw and "S.io." not in _sw.replace("S.io.squadra_id", "").replace("S.io.ruolo", "") and 'id="switch-sq"' in open(os.path.join(_st, "index.html")).read(),
   "switch: cambia solo la squadra guardata (S.team), mai chi sei")
ok(all("S.team" not in open(os.path.join(_st, f)).read() for f in ("altro.js", "parametri.js")) and "[S.io.squadra_id || S.team]" in open(os.path.join(_st, "mercato.js")).read(),
   "pannello di sinistra e parametri senza la squadra guardata; il mercato parte dalla tua")
ok("function sceltaSquadra() { return \"\"; }" in _co and "a.onclick = () => vai(a.dataset.t)" in _co, "niente tendina per schermata; i tab in basso non cambiano squadra")
_gio2 = open(os.path.join(_st, "giornata.js")).read()
ok("const puoFormazione" in _gio2 and "if (!puoFormazione()) return giornataAltra();" in _gio2 and "puoFormazione()) fq = await" in _gio2,
   "Giornata di un'altra squadra da GM: niente quintetto né panchina")
_lg = open(os.path.join(_st, "lega.js")).read()
ok('["calendario", "Calendario"]' in _lg and "async function schermataCalendario" in _lg and '"lega.calendario"' in _lg, "Lega: il Calendario")
# v9.4.23 (Luca 24/12: «un admin che agisce da GM non deve poter fare queste cose per sbaglio»): da admin la squadra di
# un altro è in sola lettura finché non si tocca «🛠 Correggi da admin»; la correzione si chiude entrando da un'altra scheda
# (resta solo da Gestione) e cambiando squadra; i selettori non si aprono in sola lettura
_gio3 = open(os.path.join(_st, "giornata.js")).read()
ok("const altra = admin() && !mioTeam() && !forza, chiusa = chiusaG || altra;" in _gio3 and "sola lettura" in _gio3
   and _gio3.count("if (Q.chiusa) return") >= 2, "admin su un'altra squadra: sola lettura finché non tocca Correggi da admin")
ok("!Q.daGestione) Q.forza = false" in open(os.path.join(_st, "core.js")).read() and "Q.forza = true; Q.daGestione = true;" in open(os.path.join(_st, "gestione.js")).read(),
   "la correzione da admin si chiude uscendo da Giornata (da Gestione è voluta)")
# v9.4.24 (Luca 24/12): la Home di Gestione accanto al Pannello: calcolo, panchine e quintetti, controllo Yahoo (le squadre
# segnate controllate), dati da sistemare (gestione.controlli); «Avvisa chi manca» chiede conferma prima
_ge = open(os.path.join(_st, "gestione.js")).read()
ok('["home", "Home"], ["trade", "Trade"], ["pannello", "Pannello"]' in _ge and "async function gestioneHome" in _ge and 'az("main", "gestione.controlli")' in _ge
   and 'az("ipa", "controllo.yahoo", {})' in _ge and 'id="av-si"' in _ge and ("main", "gestione.controlli") in M.AZIONI,
   "Gestione: la Home delle cose da fare (con la conferma prima degli avvisi)")
# v9.4.25 (Luca 24/12: «bello bianco su giallo chiaro»; «va fatto un modo di chiudere questi avvisi»): le schede colorate
# sono tinte del colore della scheda (col tema scuro restano scure); un controllo si nasconde finché le sue righe non cambiano
_css = open(os.path.join(_st, "stile.css")).read()
ok("background:#FFFBEB" not in _css and "background:#FEF2F2" not in _css and "background:#F3F4F6" not in _css
   and ".cd.urg{border-color:#F59E0B;background:color-mix(in srgb,#F59E0B 12%,var(--card))}" in _css, "schede colorate leggibili col tema scuro")
_ge2 = open(os.path.join(_st, "gestione.js")).read()
ok("data-nascondi" in _ge2 and "const firmaCtl" in _ge2 and "leggiNascosti()[x.titolo] === firmaCtl(x)" in _ge2 and 'id="mostra-ctl"' in _ge2,
   "Gestione: un controllo si nasconde finché non cambia, e si rimostra")
# v9.4.26 (Luca 25/12): in Gestione «Trade», il builder da admin (squadre qualsiasi, mandato sempre come admin, o il testo
# incollato) e in Home le richieste agli admin (le trade da approvare con la conferma, le altre da decidere nel gruppo)
_ge3 = open(os.path.join(_st, "gestione.js")).read(); _me = open(os.path.join(_st, "mercato.js")).read()
ok('["trade", "Trade"]' in _ge3 and "function tradeAdmin" in _ge3 and "function sceltaTradeAdmin" in _me
   and "const gm = !T.admin &&" in _me and '"adm:trade_import"' in _me, "Gestione: il builder delle trade da admin")
ok('az("main", "gestione.richieste")' in _ge3 and 'id="tr-si"' in _ge3 and "trade_admin:${esito}:${t.id}" in _ge3
   and ("main", "gestione.richieste") in M.AZIONI, "Gestione Home: le richieste agli admin, le trade con la conferma")
_ho2 = open(os.path.join(_st, "home.js")).read()
ok('data-vt="si:${i}"' in _ho2 and 'id="vt-si"' in _ho2 and "trade_voto:${esito}:${t.id}:${S.io.squadra_id}" in _ho2,
   "v9.4.26 Home del GM: le trade arrivate con cosa prevedono e il voto (dopo la conferma)")
# v9.4.29: dove il cookie delle immagini non c'è (Telegram Desktop su Linux) le immagini si riprovano col gettone
_co2 = open(os.path.join(_st, "core.js")).read()
ok('t.src = t.src + "?t=" + encodeURIComponent(S.img)' in _co2 and "S.imgT = true" in _co2 and "conGettone(url)" in _co2,
   "immagini: senza cookie si riprova col gettone nell'indirizzo, poi sempre così")
_sq = open(os.path.join(_st, "squadra.js")).read()
ok("const voceInf" in _sq and "c.dettaglio.slice(0, 160)" not in _sq and "voceInf(o)" in _sq, "v9.4.31: nello status della scheda tipo in grassetto e commento intero")
mc.close()
cur.execute("DROP TABLE dashboard_coda, dashboard_bot")
cur.execute("DROP OWNED BY miniapp")
