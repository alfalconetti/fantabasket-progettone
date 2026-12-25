"""
Mini app di Telegram (v9.2.0): l'unica parte del progettone esposta su internet (Tailscale Funnel → 127.0.0.1:8096).

Luca, 23/12: la mini app «che dovrebbe finire pubblica», usata «autenticandoti da soli» da Telegram. Come la dashboard
non rifà nessun comando: le richieste vanno nella coda dei bot (shared/ponte_dashboard.py), a nome di chi è entrato, e i
bot applicano i loro permessi come su Telegram.

Sicurezza (Luca 23/12: «se uno si connette senza passare da telegram», «possibili rischi per la rete?»):
  * ogni chiamata porta `initData` di Telegram (intestazione X-Init-Data), firmato col token del bot principale: qui
    c'è solo la chiave derivata (HMAC-SHA256 di «WebAppData», secrets/miniapp_chiave.txt, la fa deploy.sh), che basta
    a verificare la firma ma non a comandare il bot; firma vecchia (oltre FIRMA_ORE) rifiutata;
  * entra solo chi è GM, admin, Dev o ospite (globals.json, teams.json); gli ospiti solo coi loro bot;
  * le richieste partono col suo id, mai con un altro (niente impersonazione qui); legge solo le sue richieste;
    v9.4.14: ogni richiesta porta i dati di avvio firmati da Telegram e il bot li ricontrolla (firma Ed25519 di
    Telegram, shared/firma_telegram.py): anche da qui dentro non si può agire a nome di un altro;
  * azioni (letture) da un elenco chiuso, con chi le può chiedere; niente Dati né query;
  * limite di richieste per persona e di tentativi falliti per indirizzo; i rifiuti nel log;
  * utente PostgreSQL `miniapp`: vede solo dashboard_bot e, della coda, solo le righe della mini app (setup_db.sql).
"""
import asyncio
import collections
import hashlib
import hmac
import json
import logging
import os
import signal
import time
from urllib.parse import parse_qsl

import psycopg2
import psycopg2.extras
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse

from shared import persone_dashboard as PD

logger = logging.getLogger("miniapp")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

QUI = os.path.dirname(os.path.abspath(__file__))
PERSONE_OGNI = 20                 # secondi: quanto tenere l'elenco delle persone letto dal database
_persone = {"t": 0.0, "elenco": None}
CHIAVE_FILE = os.environ.get("CHIAVE_FILE", "/run/secrets/miniapp_chiave")
FIRMA_ORE = 2                     # v9.4.4: era 24; Telegram firma di nuovo a ogni apertura (Luca 23/12)
RICHIESTE_MINUTO = 90          # per persona
FALLITI_MINUTO = 20            # per indirizzo
ATTESA_AZIONE = 20
STATICI = ("stile.css", "icona.svg") + tuple(f"{f}.js" for f in (   # v9.4.4: un file per schermata
    "lente", "core", "parametri", "home", "simula", "squadra", "stagione", "lega", "giocatori", "giornata", "mercato", "aste", "gestione",
    "giochi", "altro", "avvio"))
FOTO_DIR = os.environ.get("FOTO_DIR", "/dati/foto")          # v9.4.0: config/foto e config/loghi, in sola lettura
LOGHI_DIR = os.environ.get("LOGHI_DIR", "/dati/loghi")
DURATA_IMMAGINI = 6 * 3600     # secondi di validità del gettone delle immagini (rinnovato a ogni apertura)

# le azioni ammesse dalla mini app: (bot, nome) → chi può chiederle (ruoli) e se solo sulla propria squadra
AZIONI = {
    ("main", "lega.squadre"): {"ruoli": ("gm", "admin", "dev", "ospite")},
    ("main", "squadra.asset"): {"ruoli": ("gm", "admin", "dev")},
    ("main", "trade.anteprima"): {"ruoli": ("gm", "admin", "dev")},
    ("main", "lega.cap_roster"): {"ruoli": ("gm", "admin", "dev")},
    ("louca", "lega.classifica"): {"ruoli": ("gm", "admin", "dev", "ospite")},
    ("ipa", "squadra.panchina"): {"ruoli": ("gm", "admin", "dev"), "propria": True},
    ("ipa", "giornata.quintetti"): {"ruoli": ("admin", "dev")},
    ("ipa", "controllo.yahoo"): {"ruoli": ("admin", "dev")},              # v9.4.7: il controllo veloce su Yahoo
    ("louca", "giornata.calcolo"): {"ruoli": ("admin", "dev")},
    # v9.4.0: cosa si può fare adesso, il live, la ricerca dei giocatori
    ("main", "contesto.lega"): {"ruoli": ("gm", "admin", "dev"), "propria": True},
    ("ipa", "contesto.giornata"): {"ruoli": ("gm", "admin", "dev"), "propria": True},
    ("louca", "live.giornata"): {"ruoli": ("gm", "admin", "dev", "ospite")},
    ("louca", "live.partita"): {"ruoli": ("gm", "admin", "dev")},     # v9.4.13: la partita per notte (anche le altre: sono pubbliche come /partita)
    ("louca", "partita.ultima"): {"ruoli": ("gm", "admin", "dev")},   # v9.4.20: l'ultima partita calcolata nella Home
    ("louca", "home.giornate"): {"ruoli": ("gm", "admin", "dev")},    # v9.4.21: convalidata e prossima nella Home
    ("louca", "giornata.vista"): {"ruoli": ("gm", "admin", "dev")},   # v9.4.21: scorrere le giornate in Giornata
    ("louca", "lega.calendario"): {"ruoli": ("gm", "admin", "dev")},  # v9.4.22: il Calendario in Lega
    ("main", "giocatori.cerca"): {"ruoli": ("gm", "admin", "dev")},
    ("main", "squadra.info"): {"ruoli": ("gm", "admin", "dev"), "propria": True},
    ("main", "pannello.admin"): {"ruoli": ("admin", "dev")},
    ("main", "gestione.controlli"): {"ruoli": ("admin", "dev")},        # v9.4.24: i controlli dei dati nella Home di Gestione
    ("main", "gestione.richieste"): {"ruoli": ("admin", "dev")},        # v9.4.26: le richieste agli admin nella Home di Gestione
    ("main", "giocatore.status"): {"ruoli": ("gm", "admin", "dev")},      # v9.4.7: la sezione Status della scheda
    # v9.4.17: i free agent per il completamento in Mercato e le aste live (FA e RFA)
    ("main", "fa.elenco"): {"ruoli": ("gm", "admin", "dev")},
    ("main", "aste.live"): {"ruoli": ("gm", "admin", "dev")},
    # v9.4.5: QF Games (sempre a nome di chi è entrato: la giocata è sua)
    ("giochi", "giochi.riassunto"): {"ruoli": ("gm", "admin", "dev", "ospite")},
    ("giochi", "toto.stato"): {"ruoli": ("gm", "admin", "dev", "ospite")},
    ("giochi", "schedine.mercati"): {"ruoli": ("gm", "admin", "dev", "ospite")},
    ("giochi", "schedine.controlla"): {"ruoli": ("gm", "admin", "dev", "ospite")},
}

app = FastAPI(title="Quasi Fanta", docs_url=None, redoc_url=None, openapi_url=None)


@app.on_event("startup")
async def _avvio():                    # v9.4.12: il battito per il bot «Quasi Fanta»
    if os.environ.get("MINIAPP_SENZA_BATTITO") != "1":
        asyncio.get_running_loop().create_task(_ciclo_battito())
_finestre: dict = collections.defaultdict(collections.deque)


# ── firma di Telegram ────────────────────────────────────────────────────────────────────────────────────────────
_chiave_cache: dict = {}


def _chiave() -> bytes | None:
    """La chiave di verifica; v9.4.17: riletta dal file solo se cambia (prima a ogni richiesta, anche più volte)."""
    try:
        mt = os.stat(CHIAVE_FILE).st_mtime_ns
        if _chiave_cache.get("mt") != mt:
            with open(CHIAVE_FILE, encoding="utf-8") as f:
                _chiave_cache.update(mt=mt, k=bytes.fromhex(f.read().strip()))
        return _chiave_cache["k"]
    except (OSError, ValueError):
        _chiave_cache.clear()
        return None


def chiave_da_token(token: str) -> bytes:
    """La chiave di verifica di Telegram per le mini app (la stessa che calcola deploy.sh)."""
    return hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()


def verifica(init_data: str, chiave: bytes, adesso: float | None = None) -> dict:
    """L'utente di un initData valido (firma giusta e non più vecchia di FIRMA_ORE), se no ValueError."""
    if not init_data or not chiave:
        raise ValueError("senza initData")
    campi = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    firma = campi.pop("hash", None)
    if not firma:
        raise ValueError("senza firma")
    testo = "\n".join(f"{k}={campi[k]}" for k in sorted(campi))
    giusta = hmac.new(chiave, testo.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(giusta, firma):
        raise ValueError("firma sbagliata")
    quando = int(campi.get("auth_date") or 0)
    if (adesso or time.time()) - quando > FIRMA_ORE * 3600:
        raise ValueError("firma scaduta")
    try:
        utente = json.loads(campi.get("user") or "{}")
    except ValueError:
        raise ValueError("utente illeggibile")
    if not utente.get("id"):
        raise ValueError("senza utente")
    return utente


def _troppe(chiave: str, limite: int) -> bool:
    ora = time.monotonic()
    f = _finestre[chiave]
    while f and ora - f[0] > 60:
        f.popleft()
    if len(f) >= limite:
        return True
    f.append(ora)
    return False


def elenco_persone() -> dict:
    """v9.3.2: chi è della lega, dal database (dashboard_bot.persone, lo scrive il bot principale ogni minuto): la mini
    app non monta più la cartella config. Se il database non risponde resta l'ultimo elenco letto; senza elenco, nessuno."""
    ora = time.monotonic()
    if _persone["elenco"] is None or ora - _persone["t"] > PERSONE_OGNI:
        try:
            r = q("SELECT persone FROM dashboard_bot WHERE bot = 'main'", one=True)
            _persone["elenco"] = {int(p["id"]): p for p in ((r or {}).get("persone") or [])}
            _persone["t"] = ora
        except Exception as e:
            logger.warning("Elenco delle persone non letto: %s", e)
    return _persone["elenco"] or {}


def indirizzo(request: Request) -> str:
    """v9.4.0: l'indirizzo di chi chiama. X-Forwarded-For lo scrive anche chi fa la richiesta: vale solo l'ultimo
    valore, quello aggiunto dal proxy davanti a noi (Tailscale Funnel); senza, la connessione."""
    xff = [x.strip() for x in request.headers.get("x-forwarded-for", "").split(",") if x.strip()]
    return xff[-1] if xff else (request.client.host if request.client else "?")


_segnati: dict = {}


def segna_accesso(ip: str, esito: str, request: Request, uid=None, nome=None) -> None:
    """v9.4.0: una riga in miniapp_accessi (la pagina Accessi della dashboard, il riassunto e gli avvisi al Dev). Gli
    stessi rifiuti dallo stesso indirizzo al massimo una volta ogni 10 secondi. Non solleva mai."""
    chiave, ora_ = (ip, esito, uid), time.monotonic()
    if esito != "ok" and ora_ - _segnati.get(chiave, 0) < 10:
        return
    _segnati[chiave] = ora_
    if len(_segnati) > 5000:
        _segnati.clear()
    try:
        q("""INSERT INTO miniapp_accessi (ip, esito, uid, nome, percorso, agente) VALUES (%s, %s, %s, %s, %s, %s)""",
          (ip[:64], esito, uid, (nome or "")[:80] or None, request.url.path[:80], request.headers.get("user-agent", "")[:200] or None))
    except Exception as e:
        logger.warning("Accesso non segnato: %s", e)


# v9.4.4: la firma di Telegram vale 2 ore (FIRMA_ORE), ma la mini app può restare aperta di più (il live di una
# notte): all'apertura /api/io dà anche un gettone di sessione (2 ore, tenuto solo in memoria dalla pagina, mai
# nell'indirizzo), che la pagina rinnova da sola ogni mezz'ora con /api/rinnova. Così un initData finito in giro vale
# al massimo 2 ore, e chi ha la mini app aperta non viene buttato fuori.
DURATA_SESSIONE = 2 * 3600


def gettone_sessione(uid: int) -> str:
    fino = int(time.time()) + DURATA_SESSIONE
    base = f"{uid}.{fino}"
    return base + "." + hmac.new(_chiave() or b"-", ("sessione." + base).encode(), hashlib.sha256).hexdigest()[:40]


def da_sessione(t: str) -> int | None:
    try:
        uid, fino, firma = t.split(".")
        buona = hmac.new(_chiave() or b"-", f"sessione.{uid}.{fino}".encode(), hashlib.sha256).hexdigest()[:40]
        if _chiave() is not None and hmac.compare_digest(firma, buona) and int(fino) > time.time():
            return int(uid)
    except (ValueError, AttributeError):
        pass
    return None


# ── v9.4.12: manutenzione col bot «Quasi Fanta» (fantabasket-quasifanta), solo attraverso il database ─────────────
# Ogni BATTITO secondi: l'ora in miniapp_stato (il bot sa se la mini app è viva) con chi l'ha usata negli ultimi
# DENTRO_MIN minuti; le richieste del bot (reboot: segna «fatta», poi si chiude da sola e Docker la riaccende); la lista
# degli indirizzi bloccati, che persona() rifiuta prima di tutto (esito «bloccato» negli accessi).
BATTITO = 10
DENTRO_MIN = 10
_dentro: dict = {}                 # id → {nome, ultimo}
_bloccati: set = set()


def battito() -> bool:
    """Un giro: battito, chi è dentro, bloccati, richieste. True se c'è da chiudersi (reboot). Non solleva."""
    try:
        ora_ = time.time()
        for k in [k for k, v in _dentro.items() if ora_ - v["ultimo"] > DENTRO_MIN * 60]:
            _dentro.pop(k, None)
        dentro = [{"id": k, "nome": v["nome"], "fa": int(ora_ - v["ultimo"])} for k, v in sorted(_dentro.items(), key=lambda x: -x[1]["ultimo"])]
        q("""INSERT INTO miniapp_stato (id, visto, dentro) VALUES (1, NOW(), %s)
             ON CONFLICT (id) DO UPDATE SET visto = NOW(), dentro = EXCLUDED.dentro""", (json.dumps(dentro, ensure_ascii=False),))
        _bloccati.clear(); _bloccati.update(r["ip"] for r in q("SELECT ip FROM miniapp_bloccati") or [])
        r = q("""UPDATE miniapp_manutenzione SET fatta = NOW() WHERE id = (SELECT id FROM miniapp_manutenzione
                  WHERE fatta IS NULL AND tipo = 'reboot' ORDER BY id LIMIT 1) RETURNING id""", one=True)
        return bool(r)
    except Exception as e:
        logger.warning("Battito: %s", e)
        return False


async def _ciclo_battito():
    try:
        await asyncio.to_thread(lambda: q("""INSERT INTO miniapp_stato (id, avviata, visto) VALUES (1, NOW(), NOW())
                                             ON CONFLICT (id) DO UPDATE SET avviata = NOW(), visto = NOW()"""))
    except Exception as e:
        logger.warning("Avvio non segnato: %s", e)
    while True:
        if await asyncio.to_thread(battito):
            logger.info("Reboot chiesto dal bot Quasi Fanta: mi chiudo, Docker mi riaccende")
            os.kill(os.getpid(), signal.SIGTERM)
            return
        await asyncio.sleep(BATTITO)


# v9.4.15 (Luca 24/12): la mini app solo per alcuni tester, finché vuole lui (miniapp_regole.solo_tester = '1'); il Dev
# entra sempre. Riletto ogni REGOLE_OGNI secondi; se il database non risponde resta l'ultimo stato letto.
REGOLE_OGNI = 10
_prova = {"t": -1e9, "solo": False, "tester": set()}


def regole_prova() -> dict:
    if time.monotonic() - _prova["t"] > REGOLE_OGNI:
        try:
            r = q("SELECT valore FROM miniapp_regole WHERE chiave = 'solo_tester'", one=True)
            _prova["solo"] = bool(r and r["valore"] == "1")
            _prova["tester"] = {int(x["uid"]) for x in (q("SELECT uid FROM miniapp_tester") or [])} if _prova["solo"] else set()
            _prova["t"] = time.monotonic()
        except Exception as e:
            logger.warning("Regole dei tester non lette: %s", e)
    return _prova


def persona(request: Request) -> dict:
    """Chi chiama: firma di Telegram verificata (o il gettone di sessione) e persona della lega, se no 401/403 (e una
    riga negli accessi)."""
    ip = indirizzo(request)
    if ip in _bloccati:                # v9.4.12: /blocca del bot «Quasi Fanta»
        segna_accesso(ip, "bloccato", request)
        raise HTTPException(403, "accesso bloccato")
    try:
        uid_s = da_sessione(request.headers.get("x-sessione", "")) if request.headers.get("x-sessione") else None
        u = {"id": uid_s} if uid_s else verifica(request.headers.get("x-init-data", ""), _chiave())
    except ValueError as e:
        if _troppe(f"ko:{ip}", FALLITI_MINUTO):
            segna_accesso(ip, "limite", request)
            raise HTTPException(429, "troppi tentativi")
        logger.warning("Accesso rifiutato da %s: %s", ip, e)
        segna_accesso(ip, "firma", request)
        raise HTTPException(401, "apri la mini app dal bot su Telegram")
    p = elenco_persone().get(int(u["id"]))
    if not p:
        logger.warning("Accesso rifiutato a %s (%s): non è della lega", u.get("id"), u.get("first_name"))
        segna_accesso(ip, "fuori", request, int(u["id"]), u.get("first_name"))
        raise HTTPException(403, "la mini app è solo per la lega")
    rp = regole_prova()
    if rp["solo"] and p.get("ruolo") != "dev" and int(p["id"]) not in rp["tester"]:
        segna_accesso(ip, "tester", request, p["id"], p.get("nome"))
        raise HTTPException(403, "la mini app per ora è in prova solo per alcuni tester: arriva presto per tutti")
    if _troppe(f"p:{p['id']}", RICHIESTE_MINUTO):
        segna_accesso(ip, "limite", request, p["id"], p.get("nome"))
        raise HTTPException(429, "troppe richieste, aspetta un minuto")
    request.state.ip = ip
    nome = " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x) or p["nome"]
    _dentro[p["id"]] = {"nome": (_dentro.get(p["id"], {}).get("nome") if not u.get("first_name") else nome) or p.get("nome"), "ultimo": time.time()}
    return {**p, "nome_telegram": nome, "username": u.get("username"), "firma": request.headers.get("x-init-data", "")}


# ── database ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _connetti():
    url = os.environ.get("DATABASE_URL", "postgresql://miniapp@postgres/fantabasket")
    pw = None
    try:
        with open(os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password_miniapp"), encoding="utf-8") as f:
            pw = f.read().strip() or None
    except OSError:
        pass
    return psycopg2.connect(url, **({"password": pw} if pw else {}), application_name="miniapp")


def q(query, params=None, one=False):
    c = _connetti()
    try:
        with c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            if cur.description is None:
                return None
            return cur.fetchone() if one else cur.fetchall()
    finally:
        c.close()


def _bot_ammesso(p: dict, bot: str) -> bool:
    if bot not in PD.BOT:
        return False
    return p["ruolo"] != "ospite" or bot in (p.get("bot") or [])


def _accoda(p: dict, bot: str, tipo: str, testo=None, data=None, messaggio=None) -> int:
    # v9.4.14: con la firma di Telegram di chi la fa (initData della pagina): il bot la ricontrolla, così chi prendesse
    # questo container non potrebbe scrivere richieste a nome di altri (shared/firma_telegram.py)
    return q("""INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, data, messaggio, origine, firma)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'miniapp', %s) RETURNING id""",
             (bot, p["id"], json.dumps({"id": p["id"], "nome": p["nome_telegram"],
                                        **({"username": p["username"]} if p.get("username") else {})}),
              tipo, (testo or "")[:4000] or None, data, json.dumps(messaggio) if messaggio else None,
              (p.get("firma") or "")[:4000] or None), one=True)["id"]


# ── API ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def cookie_immagini(response: Response, uid: int) -> str:
    """v9.4.4: il gettone delle immagini anche in un cookie (solo per /img, non leggibile dalla pagina): così gli
    indirizzi delle foto restano sempre gli stessi e il telefono le tiene in cache."""
    t = gettone_immagini(uid)
    response.set_cookie("fb_img", t, max_age=DURATA_IMMAGINI, path="/img", httponly=True, secure=True, samesite="strict")
    return t


@app.post("/api/io")
def api_io(request: Request, response: Response):
    p = persona(request)
    cookie_immagini(response, p["id"])
    if not request.headers.get("x-sessione"):
        segna_accesso(request.state.ip, "ok", request, p["id"], p.get("nome_telegram"))
    righe = q("SELECT bot, comandi, visto > NOW() - INTERVAL '3 minutes' AS vivo FROM dashboard_bot ORDER BY bot")
    return {"io": {k: p.get(k) for k in ("id", "nome", "nome_telegram", "ruolo", "squadra", "squadra_id", "bot")},
            "img": gettone_immagini(p["id"]), "sessione": gettone_sessione(p["id"]),
            "bot": PD.strumenti_per(righe, p),
            "azioni": [f"{b}:{n}" for (b, n), r in AZIONI.items() if p["ruolo"] in r["ruoli"] and _bot_ammesso(p, b)]}


@app.post("/api/esegui")
async def api_esegui(request: Request):
    p = persona(request)
    d = await request.json()
    if not _bot_ammesso(p, d.get("bot")):
        raise HTTPException(403, "bot non disponibile")
    if d.get("tipo", "comando") not in ("comando", "testo", "bottone"):
        raise HTTPException(400, "tipo")
    return {"id": _accoda(p, d["bot"], d.get("tipo", "comando"), d.get("testo"), d.get("data") or None, d.get("messaggio"))}


@app.post("/api/rinnova")
def api_rinnova(request: Request, response: Response):
    """v9.4.4: un gettone di sessione nuovo (e quello delle immagini), finché la pagina è aperta."""
    p = persona(request)
    return {"sessione": gettone_sessione(p["id"]), "img": cookie_immagini(response, p["id"])}


@app.post("/api/inoltra")
async def api_inoltra(request: Request):
    """v9.4.1: un'immagine o un file di una sua risposta, nella sua chat col bot (lo fa il bot che l'ha prodotta)."""
    p = persona(request)
    d = await request.json()
    try:
        rid, indice = int(d.get("rid")), int(d.get("indice"))
    except (TypeError, ValueError):
        raise HTTPException(400, "rid e indice")
    r = q("""SELECT bot FROM dashboard_coda WHERE id = %s AND origine = 'miniapp' AND (utente->>'id')::bigint = %s""",
          (rid, p["id"]), one=True)
    if not r:
        raise HTTPException(404, "richiesta non trovata")
    return {"id": _accoda(p, r["bot"], "inoltra", messaggio={"rid": rid, "indice": indice})}


@app.post("/api/richiesta/{rid}")
def api_richiesta(request: Request, rid: int):
    p = persona(request)
    r = q("""SELECT id, creata, bot, tipo, testo, data, stato, errore, uscite, file_tolti FROM dashboard_coda
             WHERE id = %s AND origine = 'miniapp' AND (utente->>'id')::bigint = %s""", (rid, p["id"]), one=True)
    if not r:
        raise HTTPException(404, "richiesta non trovata")
    return r


@app.post("/api/cronologia")
def api_cronologia(request: Request):
    p = persona(request)
    return q("""SELECT id, creata, bot, tipo, testo, data, stato, errore FROM dashboard_coda
                WHERE origine = 'miniapp' AND tipo NOT IN ('azione', 'inoltra') AND (utente->>'id')::bigint = %s
                ORDER BY id DESC LIMIT 30""", (p["id"],))


@app.post("/api/azione")
async def api_azione(request: Request):
    p = persona(request)
    d = await request.json()
    bot, nome, dati = d.get("bot"), d.get("nome"), dict(d.get("dati") or {})
    regola = AZIONI.get((bot, nome))
    if not regola or p["ruolo"] not in regola["ruoli"] or not _bot_ammesso(p, bot):
        raise HTTPException(403, "azione non disponibile")
    if regola.get("propria") and p["ruolo"] == "gm":
        dati["team_id"] = p.get("squadra_id")           # un GM: sempre e solo la sua squadra
    rid = _accoda(p, bot, "azione", nome, messaggio=dati)
    fine = time.monotonic() + ATTESA_AZIONE
    try:
        while time.monotonic() < fine:
            r = q("SELECT stato, uscite, errore FROM dashboard_coda WHERE id = %s", (rid,), one=True)
            if r and r["stato"] in ("fatta", "errore", "scaduta"):
                if r["stato"] != "fatta":
                    return JSONResponse({"errore": r["errore"] or r["stato"]}, status_code=502)
                return {"dati": (r["uscite"] or [{}])[0].get("dati")}
            await asyncio.sleep(0.1)
        return JSONResponse({"errore": "il bot non ha risposto in tempo"}, status_code=504)
    finally:
        q("DELETE FROM dashboard_coda WHERE id = %s AND stato <> 'in_corso'", (rid,))


# ── immagini (v9.4.0: foto dei giocatori, loghi delle squadre e NBA) ─────────────────────────────────────────────────
# Un <img> non manda l'intestazione con la firma di Telegram: /api/io dà un gettone (id, scadenza e HMAC con la
# chiave della mini app) che va nell'indirizzo dell'immagine. Solo nomi di file controllati, solo dalle due cartelle.
import re as _re

_NOMI_IMG = {"giocatore": _re.compile(r"^[0-9]{1,12}$"), "squadra": _re.compile(r"^[A-Za-z0-9_-]{1,40}$"),
             "nba": _re.compile(r"^[A-Z]{2,4}$")}


def gettone_immagini(uid: int) -> str:
    fino = int(time.time()) + DURATA_IMMAGINI
    base = f"{uid}.{fino}"
    return base + "." + hmac.new(_chiave() or b"-", base.encode(), hashlib.sha256).hexdigest()[:32]


def gettone_valido(t: str) -> bool:
    try:
        uid, fino, firma = t.split(".")
        buona = hmac.new(_chiave() or b"-", f"{uid}.{fino}".encode(), hashlib.sha256).hexdigest()[:32]
        return hmac.compare_digest(firma, buona) and int(fino) > time.time() and _chiave() is not None
    except (ValueError, AttributeError):
        return False


def file_immagine(tipo: str, nome: str) -> str | None:
    if tipo not in _NOMI_IMG or not _NOMI_IMG[tipo].match(nome or ""):
        return None
    if tipo == "giocatore":
        candidati = [os.path.join(FOTO_DIR, f"{nome}.png")]
    elif tipo == "squadra":
        candidati = [os.path.join(LOGHI_DIR, f"{nome}_logo.{x}") for x in ("png", "jpg", "jpeg")]
    else:
        candidati = [os.path.join(d, f"{nome}.{x}") for d in (os.path.join(LOGHI_DIR, "nba"), os.path.join(FOTO_DIR, "nba"))
                     for x in ("png", "jpg", "webp")]
    return next((c for c in candidati if os.path.isfile(c)), None)


@app.get("/img/{tipo}/{nome}")
def immagine(request: Request, tipo: str, nome: str, t: str = ""):
    if not gettone_valido(t or request.cookies.get("fb_img", "")):
        raise HTTPException(401)
    f = file_immagine(tipo, nome)
    if not f:
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "private, max-age=604800", "X-Content-Type-Options": "nosniff"})


# ── pagina ───────────────────────────────────────────────────────────────────────────────────────────────────────
# v9.4.17 (review del 24/12): Content-Security-Policy, la seconda difesa dopo E() se un testo riuscisse a portare HTML:
# script solo da qui e da telegram.org, niente gestori inline, niente risorse di altri siti; dentro un iframe solo da
# Telegram Web
CSP = ("default-src 'self'; script-src 'self' https://telegram.org; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'self' https://web.telegram.org https://*.telegram.org")
INTESTAZIONI = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": CSP}


@app.get("/")
def pagina():
    return FileResponse(os.path.join(QUI, "static", "index.html"), headers=INTESTAZIONI)


@app.get("/static/{nome}")
def statico(nome: str):
    if nome not in STATICI:
        raise HTTPException(404)
    return FileResponse(os.path.join(QUI, "static", nome), headers=INTESTAZIONI)


@app.get("/salute")
def salute():
    return {"ok": True}
