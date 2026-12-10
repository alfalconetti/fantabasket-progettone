"""v8.12.0 (Luca, 11/12): scripts/ripristina.sh, il ripristino in un comando. Qui con un docker finto (registra i comandi
e manda i psql al PostgreSQL di prova, coi database rinominati rip_*) e un Telegram finto (409 per i token «VIVO»):
backup nuovo coi secrets cifrati, bot ancora acceso altrove, emergenza coi bot nuovi, Telegram irraggiungibile,
backup di prima della v8.7.0 (aste nel file), token mancanti senza secrets nel backup."""
import http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, zipfile
from urllib.parse import urlparse
import psycopg2

ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
RADICE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = os.environ.get("DATABASE_URL", "postgresql://fb:fb@localhost/fbt")
u = urlparse(URL)
BASE = f"{u.scheme}://{u.netloc}"
PASS = "una-passphrase-di-prova-lunga"

if not shutil.which("psql") or not shutil.which("pg_dump") or not shutil.which("gpg") or not shutil.which("curl"):
    ok(True, "psql, pg_dump, gpg o curl mancano: prova saltata")
    raise SystemExit(0)

su = psycopg2.connect(BASE + "/postgres"); su.autocommit = True
cs = su.cursor()


def ricrea(db):
    cs.execute(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")
    cs.execute(f"CREATE DATABASE {db}")


def esegui(db, sql):
    c = psycopg2.connect(f"{BASE}/{db}"); c.autocommit = True
    cur = c.cursor(); cur.execute(sql)
    r = cur.fetchall() if cur.description else None
    c.close()
    return r


# ── il docker finto ─────────────────────────────────────────────────────────────────────────────────────────────
FINTO = r'''#!/usr/bin/env python3
import os, re, shutil, subprocess, sys
T = os.environ["FINTO_DIR"]; BASE = os.environ["FINTO_PG"]
a = sys.argv[1:]
open(f"{T}/docker.log", "a").write(" ".join(a) + "\n")
MAPPA = {"fantabasket": "rip_fantabasket", "klra": "rip_klra", "postgres": "postgres"}
def nomi(sql):
    sql = re.sub(r"DATABASE (IF EXISTS )?fantabasket\b", lambda m: f"DATABASE {m.group(1) or ''}rip_fantabasket", sql)
    sql = re.sub(r"DATABASE (IF EXISTS )?klra\b", lambda m: f"DATABASE {m.group(1) or ''}rip_klra", sql)
    return sql.replace("OWNER fantabasket", "OWNER " + os.environ.get("FINTO_UTENTE", "fb"))
if a[0] == "run":
    sys.exit(1)                                   # gpg nel container: non deve servire (gpg c'è)
assert a[0] == "compose"
a = a[1:]
cmd = a[0]
if cmd == "version" or cmd in ("stop", "create", "run"):
    sys.exit(0)
if cmd == "up":
    servizi = [x for x in a[1:] if not x.startswith("-")]
    with open(f"{T}/su.txt", "a") as f:
        f.write("".join(s + "\n" for s in servizi))
    sys.exit(0)
if cmd == "ps":
    print(open(f"{T}/su.txt").read() if os.path.exists(f"{T}/su.txt") else "", end="")
    sys.exit(0)
if cmd == "cp":
    src, dst = a[1], a[2]
    serv, percorso = dst.split(":", 1)
    os.makedirs(f"{T}/vol/{serv}", exist_ok=True)
    shutil.copy(src, f"{T}/vol/{serv}/" + os.path.basename(percorso))
    sys.exit(0)
if cmd == "exec":
    a = a[1:]
    if a[0] == "-T": a = a[1:]
    serv, prog, args = a[0], a[1], a[2:]
    if prog == "pg_isready": sys.exit(0)
    if prog == "rm":
        for x in args:
            if x.startswith("/tmp/"):
                p = f"{T}/vol/{serv}/" + os.path.basename(x)
                os.path.exists(p) and os.remove(p)
        sys.exit(0)
    assert prog == "psql", prog
    out, db, i = [], "postgres", 0
    while i < len(args):
        x = args[i]
        if x == "-U": i += 2; continue
        if x == "-d": db = MAPPA.get(args[i + 1], args[i + 1]); i += 2; continue
        if x == "-f": out += ["-f", f"{T}/vol/{serv}/" + os.path.basename(args[i + 1])]; i += 2; continue
        out.append(x); i += 1
    dentro = sys.stdin.read() if not sys.stdin.isatty() else ""
    r = subprocess.run(["psql", f"{BASE}/{db}", "-v", "dbklra=rip_klra"] + out, input=nomi(dentro), text=True)
    sys.exit(r.returncode)
sys.exit(0)
'''


class TG(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        vivo = "VIVO" in self.path
        corpo = json.dumps({"ok": not vivo, "result": []} if not vivo else
                           {"ok": False, "error_code": 409, "description": "Conflict: terminated by other getUpdates request"})
        self.send_response(409 if vivo else 200)
        self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(corpo.encode())

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), TG)
threading.Thread(target=srv.serve_forever, daemon=True).start()
TG_API = f"http://127.0.0.1:{srv.server_address[1]}"

TOKEN = {"bot_token_main.txt": "111111:" + "A" * 35, "bot_token_loucabot.txt": "222222:" + "B" * 35,
         "bot_token_ipanchinari.txt": "333333:" + "C" * 35, "bot_token_aste_beta.txt": "444444:" + "D" * 35,
         "bot_token_giochi.txt": "555555:" + "E" * 35, "bot_token_klra.txt": "666666:" + "F" * 35,
         "pg_password.txt": "pw", "gas_token": "g", "gas_roster_url": "https://x", "gas_scelte_url": "https://y",
         "gas_router_token": "r", "bot_main.env": "HEALTHCHECK_URL="}


def sorgente(aste_nel_db=True, contratti=3, aste_aperte=1):
    ricrea("rip_src")
    esegui("rip_src", "CREATE TABLE contratti (id serial PRIMARY KEY, attivo boolean);"
                      f"INSERT INTO contratti (attivo) SELECT true FROM generate_series(1,{contratti});"
                      "CREATE TABLE segno (x text); INSERT INTO segno VALUES ('dal backup');"
                      "CREATE TABLE giochi_partite (id serial PRIMARY KEY)")
    if aste_nel_db:
        esegui("rip_src", "CREATE TABLE aste (id serial PRIMARY KEY, stato text);"
                          + "".join("INSERT INTO aste (stato) VALUES ('APERTA');" for _ in range(aste_aperte))
                          + "INSERT INTO aste (stato) VALUES ('CONCLUSA')")
    ricrea("rip_ksrc")
    esegui("rip_ksrc", "CREATE TABLE klra_sistemi (id serial PRIMARY KEY, nome text); INSERT INTO klra_sistemi (nome) VALUES ('Mio')")


def zip_backup(T, cifrati=True, aste_nel_db=True, aste_aperte=1, token=None):
    sorgente(aste_nel_db, aste_aperte=aste_aperte)
    z = f"{T}/backup_progettone_20261211_0000.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("db/fantabasket.sql", subprocess.run(["pg_dump", "--clean", "--if-exists", "--no-owner", f"{BASE}/rip_src"],
                                                         capture_output=True, text=True, check=True).stdout)
        zf.writestr("db/klra.sql", subprocess.run(["pg_dump", "--clean", "--if-exists", "--no-owner", f"{BASE}/rip_ksrc"],
                                                  capture_output=True, text=True, check=True).stdout)
        zf.writestr("db/aste.db", b"SQLite format 3\x00 finto")
        for f in os.listdir(f"{RADICE}/tests/config"):
            p = f"{RADICE}/tests/config/{f}"
            if os.path.isfile(p):
                zf.write(p, f"config/{f}")
        zf.writestr("MANIFEST.txt", "Backup Fantabasket Progettone — 11/12/2026 00:00\nBot main v8.11.0b\n")
        if cifrati:
            s = tempfile.mkdtemp()
            for k, v in (token or TOKEN).items():
                open(f"{s}/{k}", "w").write(v)
            tar = subprocess.run(["tar", "-czf", "-", "-C", s, "."], capture_output=True, check=True).stdout
            g = subprocess.run(["gpg", "--batch", "--yes", "--pinentry-mode", "loopback", "--passphrase", PASS,
                                "--symmetric", "--cipher-algo", "AES256", "-o", "-"], input=tar, capture_output=True, check=True)
            zf.writestr("secrets.tar.gpg", g.stdout)
            shutil.rmtree(s)
    return z


def ambiente():
    T = tempfile.mkdtemp(prefix="ripristino_")
    repo = f"{T}/repo"
    os.makedirs(f"{repo}/scripts"); os.makedirs(f"{repo}/fantabasket-main")
    for d in ("fantabasket-klra", "fantabasket-giochi"):
        os.makedirs(f"{repo}/{d}"); shutil.copy(f"{RADICE}/{d}/setup_db.sql", f"{repo}/{d}/")
    shutil.copy(f"{RADICE}/scripts/ripristina.sh", f"{repo}/scripts/")
    shutil.copy(f"{RADICE}/docker-compose.yml", repo)
    os.makedirs(f"{repo}/config"); open(f"{repo}/config/vecchio.txt", "w").write("prima")
    os.makedirs(f"{T}/bin"); open(f"{T}/bin/docker", "w").write(FINTO); os.chmod(f"{T}/bin/docker", 0o755)
    return T, repo


def lancia(T, repo, z, *opz, stdin="", passphrase=True, tg=None, si=False):
    env = dict(os.environ, DOCKER=f"{T}/bin/docker", FINTO_DIR=T, FINTO_PG=BASE, FINTO_UTENTE=u.username or "fb", TG_API=tg or TG_API,
               RIPRISTINO_ATTESA="1")
    if passphrase:
        env["RIPRISTINO_PASSPHRASE"] = PASS
    if si:
        env["RIPRISTINO_SI"] = "1"
    r = subprocess.run(["bash", "scripts/ripristina.sh", z, *opz], cwd=repo, env=env, input=stdin, text=True,
                       capture_output=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def log(T):
    return open(f"{T}/docker.log").read() if os.path.exists(f"{T}/docker.log") else ""


def su(T):
    return open(f"{T}/su.txt").read().split() if os.path.exists(f"{T}/su.txt") else []


def pulisci():
    for db in ("rip_fantabasket", "rip_klra", "rip_src", "rip_ksrc"):
        cs.execute(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")


try:
    # 1. backup nuovo, secrets cifrati, nessun bot acceso altrove: tutto
    pulisci()
    T, repo = ambiente()
    z = zip_backup(T)
    rc, out = lancia(T, repo, z)
    ok(rc == 0, "1: il ripristino completo finisce bene" + ("" if rc == 0 else "\n" + out[-1500:]))
    ok(open(f"{repo}/secrets/bot_token_main.txt").read() == TOKEN["bot_token_main.txt"], "1: secrets decifrati dal backup")
    ok(os.path.exists(f"{repo}/config/globals.json") and any(d.startswith("config.prima_") for d in os.listdir(repo)),
       "1: config dal backup, quella di prima messa da parte")
    ok(esegui("rip_fantabasket", "SELECT x FROM segno") == [("dal backup",)], "1: database caricato dal dump")
    ok(esegui("rip_klra", "SELECT nome FROM klra_sistemi") == [("Mio",)], "1: database di klra caricato")
    ok(esegui("rip_fantabasket", "SELECT tableowner FROM pg_tables WHERE tablename='giochi_partite'") == [("giochi",)],
       "1: tabelle di QF Games di nuovo del suo utente")
    s = su(T)
    ok(all(x in s for x in ("postgres", "gas-router", "bot-main", "loucabot", "ipanchinari", "bot-aste-beta", "giochi", "klra")),
       f"1: avviati tutti i servizi ({' '.join(s)})")
    ok("nocodb" not in s, "1: la dashboard no")
    ok(os.path.exists(f"{repo}/secrets/pg_password_giochi.txt") and os.path.getsize(f"{repo}/secrets/pg_password_giochi.txt") >= 40,
       "1: password dei giochi creata (mancava nei secrets)")
    ok("Tutti accesi" in out and "Nessun'altra copia" in out, "1: controlli dei token e dell'avvio a posto")
    ok(not os.path.exists(f"{T}/vol/postgres/fantabasket.sql"), "1: il dump copiato nel container viene tolto")
    shutil.rmtree(T)

    # 2. un bot ancora acceso altrove: si ferma prima di toccare config e database
    pulisci()
    T, repo = ambiente()
    tok = dict(TOKEN, **{"bot_token_loucabot.txt": "222222:VIVO" + "B" * 31})
    z = zip_backup(T, token=tok)
    rc, out = lancia(T, repo, z)
    ok(rc != 0 and "loucabot" in out and "ACCESI" in out, "2: loucabot acceso altrove → si ferma e dice quale")
    ok("stop" not in log(T).split() and not su(T), "2: nessun container fermato o avviato")
    ok(os.path.exists(f"{repo}/config/vecchio.txt"), "2: la config di prima è ancora lì")
    cs.execute("SELECT 1 FROM pg_database WHERE datname='rip_fantabasket'")
    ok(cs.fetchone() is None, "2: database non toccato")
    shutil.rmtree(T)

    # 3. emergenza: niente secrets, bot nuovi, ID del nuovo dev; minimo vitale (aste aperte → anche il bot aste)
    pulisci()
    T, repo = ambiente()
    z = zip_backup(T, cifrati=False)
    righe = ["non-un-token", "777777:" + "G" * 35, "888888:" + "H" * 35, "999999:" + "I" * 35, "", "424242"]
    rc, out = lancia(T, repo, z, "--emergenza", stdin="\n".join(righe) + "\n", passphrase=False)
    ok(rc == 0, "3: emergenza finita" + ("" if rc == 0 else "\n" + out[-1500:]))
    ok("Non sembra un token" in out, "3: un token scritto male viene richiesto")
    ok(open(f"{repo}/secrets/bot_token_main.txt").read() == "777777:" + "G" * 35, "3: token del bot principale nuovo")
    ok(open(f"{repo}/secrets/bot_token_aste_beta.txt").read() == "", "3: bot aste lasciato senza token (invio vuoto)")
    ok(re.search(r'"dev_id"\s*:\s*424242', open(f"{repo}/config/globals.json").read()) is not None, "3: dev_id cambiato")
    ok(open(f"{repo}/secrets/gas_token").read() == "" and "fogli Google non si aggiornano" in out, "3: senza Apps Script, avvisa")
    s = su(T)
    ok(all(x in s for x in ("postgres", "gas-router", "bot-main", "loucabot", "ipanchinari"))
       and not any(x in s for x in ("giochi", "klra", "bot-aste-beta")), f"3: solo il minimo vitale ({' '.join(s)})")
    ok("amministratore del canale principale" in out and "server vecchio" in out, "3: cosa fare a mano e l'avviso sul server vecchio")
    shutil.rmtree(T)

    # 4. Telegram non risponde: chiede (qui sì) e va avanti
    pulisci()
    T, repo = ambiente()
    z = zip_backup(T)
    rc, out = lancia(T, repo, z, "--minimo", tg="http://127.0.0.1:9", si=True)
    ok(rc == 0 and "Telegram non risponde" in out and "sicuramente spento" in out, "4: senza Telegram chiede conferma")
    s = su(T)
    ok("bot-aste-beta" in s and "giochi" not in s, "4: --minimo con un'asta aperta avvia anche il bot aste, non i giochi")
    shutil.rmtree(T)

    # 4b. senza conferma si ferma
    pulisci()
    T, repo = ambiente()
    z = zip_backup(T)
    rc, out = lancia(T, repo, z, tg="http://127.0.0.1:9", stdin="n\n")
    ok(rc != 0 and not su(T), "4b: senza conferma non tocca niente")
    shutil.rmtree(T)

    # 5. backup di prima della v8.7.0: aste nel file, copiato nel volume del bot aste
    pulisci()
    T, repo = ambiente()
    z = zip_backup(T, aste_nel_db=False)
    rc, out = lancia(T, repo, z, "--minimo")
    ok(rc == 0 and os.path.exists(f"{T}/vol/bot-aste-beta/aste.db"), "5: aste.db copiato nel volume del bot aste")
    ok("bot-aste-beta" in su(T), "5: bot aste avviato (importa il file)")
    shutil.rmtree(T)

    # 6. token mancanti e backup senza secrets cifrati: indica --emergenza
    pulisci()
    T, repo = ambiente()
    z = zip_backup(T, cifrati=False)
    rc, out = lancia(T, repo, z, passphrase=False)
    ok(rc != 0 and "--emergenza" in out and not su(T), "6: senza token né secrets cifrati → --emergenza")
    shutil.rmtree(T)

    # 7. passphrase sbagliata
    pulisci()
    T, repo = ambiente()
    z = zip_backup(T)
    env_pass = PASS
    PASS = "sbagliata-sbagliata-sbagliata"
    rc, out = lancia(T, repo, z)
    PASS = env_pass
    ok(rc != 0 and "passphrase" in out and not su(T), "7: passphrase sbagliata → si ferma")
    shutil.rmtree(T)
finally:
    pulisci()
    for r in ("klra", "giochi"):
        cs.execute(f"SELECT 1 FROM pg_roles WHERE rolname='{r}'")
        if cs.fetchone():
            try:
                cs.execute(f"DROP ROLE {r}")
            except Exception:
                pass
    srv.shutdown()

# ── il gemello per Windows (qui non si può eseguire: si controlla che resti allineato) ──────────────────────────
sh = open(f"{RADICE}/scripts/ripristina.sh", encoding="utf-8").read()
grezzo = open(f"{RADICE}/scripts/ripristina.ps1", "rb").read()
ps = grezzo.decode("utf-8-sig")
ok(grezzo.startswith(b"\xef\xbb\xbf"), "ps1 in UTF-8 col BOM (se no Windows PowerShell 5.1 legge male accenti ed emoji)")
ok(re.findall(r'^passo (\d) "([^"]+)" "([^"]+)"', sh, re.M) == re.findall(r'^Passo (\d) "([^"]+)" "([^"]+)"', ps, re.M),
   "sh e ps1: stessi passi, stessi titoli, stesse sezioni")
norm = lambda m: re.split(r"[$`]", m.replace("secrets\\", "secrets/").replace("scripts\\ripristina.cmd", "bash scripts/ripristina.sh"))[0].strip()
SOLO_SH = {"Secrets non decifrati (passphrase sbagliata?)", "Serve curl (sudo apt install curl)",
           "Per aprire lo zip serve unzip (sudo apt install unzip)",
           "Docker non risponde: avvia Docker (Docker Desktop su Windows e Mac) e riprova"}
SOLO_PS = {"Docker non risponde: avvia Docker Desktop e riprova", "Database non ricreato", "Zip non leggibile:"}
a = {norm(m) for m in re.findall(r'\berrore "([^"]*)"', sh)} - SOLO_SH
b = {norm(m) for m in re.findall(r'\bErrore "([^"]*)"', ps)} - SOLO_PS
ok(a == b, "sh e ps1: stessi motivi per fermarsi" + ("" if a == b else f" (solo sh: {a - b}; solo ps1: {b - a})"))
for chiave in ("--minimo", "--emergenza", "409", "RIPRISTINO_PASSPHRASE", "RIPRISTINO_SI", "client_min_messages",
               "transaction_timeout", "CREATE TABLE public.aste ", "APERTA','CHIUSA','PAREGGIO", "bot_token_giochi.txt",
               "pg_password_giochi.txt", "dev_id", "--status running --services"):
    ok(chiave in sh and chiave in ps, f"sh e ps1: tutti e due hanno «{chiave}»")
cmd = open(f"{RADICE}/scripts/ripristina.cmd", "rb").read()
ok(b"\r\n" in cmd and b"-ExecutionPolicy Bypass" in cmd and b"ripristina.ps1" in cmd, "ripristina.cmd lancia il ps1 (righe Windows)")
