"""Aiutante di dashboard_tutti.py (non è una prova da sola): avvia un bot come sul server ma senza Telegram (rete finta,
run_polling fermato), poi esegue TUTTI i suoi comandi dalla dashboard (shared/ponte_dashboard.esegui) come Dev e stampa
in JSON, per ogni comando, le uscite e l'eventuale errore. Uso: dalla cartella del bot, python3 tutti_un_bot.py NOME."""
import asyncio, importlib, json, logging, os, sys, time
from unittest import mock

logging.disable(logging.CRITICAL)

# niente internet nelle prove: una connessione verso fuori fallisce subito (ESPN, Basketball-Reference, Google…),
# come quando un sito non risponde; il database locale sì
import socket
for v in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy", "ALL_PROXY", "all_proxy"):
    os.environ.pop(v, None)
_connect = socket.socket.connect


def _solo_locale(self, indirizzo):
    host = indirizzo[0] if isinstance(indirizzo, tuple) else indirizzo
    if isinstance(host, str) and not (host.startswith("127.") or host in ("localhost", "::1") or host.startswith("/")):
        raise OSError("rete finta: niente internet nelle prove")
    return _connect(self, indirizzo)


socket.socket.connect = _solo_locale
_getaddrinfo = socket.getaddrinfo


def _nomi_locali(host, *a, **k):
    if isinstance(host, str) and not (host.startswith("127.") or host in ("localhost", "::1")):
        raise socket.gaierror(socket.EAI_NONAME, "rete finta: niente internet nelle prove")
    return _getaddrinfo(host, *a, **k)


socket.getaddrinfo = _nomi_locali
NOME = sys.argv[1]
SALTA = {"reboot"} | set(filter(None, os.environ.get("SALTA_COMANDI", "").split(",")))   # reboot: os.kill

from telegram import User
from telegram.ext import Application
from telegram.request import HTTPXRequest

partite = []


async def finta_do_request(self, url, method, request_data=None, *a, **k):
    metodo = url.rsplit("/", 1)[-1]
    par = request_data.parameters if request_data else {}
    partite.append(metodo)
    if metodo == "getMe":
        r = {"id": 123, "is_bot": True, "first_name": "Prova", "username": "prova_bot"}
    elif metodo.startswith("send") or metodo.startswith("edit") or metodo in ("copyMessage", "forwardMessage"):
        r = {"message_id": 99, "date": int(time.time()), "chat": {"id": int(par.get("chat_id") or -1), "type": "supergroup"},
             "text": par.get("text") or ""}
        if metodo == "sendMediaGroup":
            r = [r]
    elif metodo == "getChat":
        r = {"id": int(par.get("chat_id") or -1), "type": "supergroup", "title": "gruppo"}
    elif metodo == "getChatMember":
        r = {"status": "member", "user": {"id": int(par.get("user_id") or 1), "is_bot": False, "first_name": "x"}}
    elif metodo in ("getMyCommands", "getChatAdministrators"):
        r = []
    elif metodo == "getFile":
        r = {"file_id": "x", "file_unique_id": "x", "file_path": "x.png"}
    else:
        r = True
    return 200, json.dumps({"ok": True, "result": r}).encode()


mock.patch.object(HTTPXRequest, "do_request", finta_do_request).start()
catturata = {}


def fermo(self, *a, **k):
    catturata["app"] = self
    raise SystemExit(0)


mock.patch.object(Application, "run_polling", fermo).start()
from shared import attesa_telegram
attesa_telegram.attendi = lambda *a, **k: None

if NOME == "klra":
    sys.path.insert(0, os.getcwd())
    mod = importlib.import_module("klra.bot")
else:
    mod = importlib.import_module("bot")
try:
    mod.main()
except SystemExit:
    pass
app = catturata["app"]

from shared import ponte_dashboard as P
import psycopg2

# v9.4.0: quali comandi scrivono nel database (una riga in _scritture per ogni riga toccata, da un trigger su ogni
# tabella), per controllare che chi scrive o lasci una riga nel registro o sia nell'elenco di shared/scrive_dashboard.py
# (così la riga sul canale log, per le richieste dalla dashboard e dalla mini app, non manca mai). Tolti alla fine.
_pg = psycopg2.connect(os.environ["PG_URL"]); _pg.autocommit = True
NON_CONTANO = ("_scritture", "dashboard_coda", "dashboard_bot")


def _trigger(metti: bool):
    with _pg.cursor() as k:
        k.execute("""SELECT quote_ident(schemaname) || '.' || quote_ident(tablename) FROM pg_tables
                      WHERE schemaname NOT IN ('pg_catalog', 'information_schema') AND tablename <> ALL(%s)""", (list(NON_CONTANO),))
        tabelle = [r[0] for r in k.fetchall()]
        if metti:
            k.execute("CREATE TABLE IF NOT EXISTS public._scritture (n BIGSERIAL, tab TEXT)")
            k.execute("""CREATE OR REPLACE FUNCTION public._segna_scrittura() RETURNS trigger AS $$
                         BEGIN INSERT INTO public._scritture (tab) VALUES (TG_TABLE_NAME); RETURN NULL; END $$ LANGUAGE plpgsql""")
            k.execute("GRANT ALL ON public._scritture TO PUBLIC"); k.execute("GRANT ALL ON SEQUENCE public._scritture_n_seq TO PUBLIC")
        for t in tabelle:
            try:
                k.execute(f"DROP TRIGGER IF EXISTS _scrittura ON {t}")
                if metti:
                    k.execute(f"CREATE TRIGGER _scrittura AFTER INSERT OR UPDATE OR DELETE ON {t} FOR EACH ROW EXECUTE FUNCTION public._segna_scrittura()")
            except Exception:
                pass
        if not metti:
            k.execute("DROP TABLE IF EXISTS public._scritture"); k.execute("DROP FUNCTION IF EXISTS public._segna_scrittura()")


def _segno():
    with _pg.cursor() as k:
        k.execute("SELECT COALESCE(MAX(n), 0) FROM public._scritture")
        a = k.fetchone()[0]
        try:
            k.execute("SELECT COALESCE(MAX(id), 0) FROM registro_azioni")
            b = k.fetchone()[0]
        except Exception:
            b = None
    return a, b


def _dopo(segno, uid):
    a, b = segno
    with _pg.cursor() as k:
        k.execute("SELECT DISTINCT tab FROM public._scritture WHERE n > %s", (a,))
        tab = sorted(r[0] for r in k.fetchall())
        reg = False
        if b is not None:
            k.execute("SELECT COUNT(*) FROM registro_azioni WHERE id > %s AND chi_id = %s", (b, uid))
            reg = k.fetchone()[0] > 0
    return tab, reg


async def tutti():
    await app.initialize()
    if app.job_queue:                            # i job registrati, fermi (per /job_status: next_t c'è solo a coda avviata)
        app.job_queue.scheduler.start(paused=True)
    app.add_error_handler(P._errore_in_cattura)
    elenco = P.elenco_comandi(NOME)
    comandi = sorted({c for l in elenco["ruoli"].values() for c, _ in l} - SALTA)
    dev = int(json.load(open(os.environ["GLOBALS_PATH"])).get("dev_id"))
    out = {}
    _trigger(True)
    try:
        await _tutti(comandi, dev, out)
    finally:
        _trigger(False)
    print("RISULTATO " + json.dumps(out, ensure_ascii=False))


async def _tutti(comandi, dev, out):
    for c in comandi:
        inizio = time.monotonic()
        segno = _segno()
        try:
            r = await asyncio.wait_for(P.esegui(app, {"utente": {"id": dev, "nome": "Luca"}, "tipo": "comando", "testo": "/" + c}), 120)
        except Exception as e:
            r = {"uscite": [], "errore": f"{type(e).__name__}: {e}"}
        await asyncio.sleep(0.05)
        tab, reg = _dopo(segno, dev)
        out[c] = {"uscite": [u["tipo"] for u in r["uscite"]], "errore": r["errore"],
                  "testo": next((u.get("testo") or "" for u in r["uscite"] if u.get("testo")), "")[:160],
                  "secondi": round(time.monotonic() - inizio, 1), "scrive": tab, "registro": reg}


asyncio.run(tutti())
