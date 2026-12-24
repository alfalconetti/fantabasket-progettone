"""
Dashboard di Luca (v9.0.0), in stile usegalaxy: solo LAN e Tailscale, mai esposta su internet.

Luca, 23/12: «La vorrei stile usegalaxy a livello di interfaccia e di come io da Dev posso impersonare utenti, poi ci
vuole veramente una corrispondenza 1 a 1 di tutte le funzioni». Per questo la dashboard non rifà nessun comando: ogni
strumento è un comando di un bot, e lo esegue il bot stesso (coda in PostgreSQL, shared/ponte_dashboard.py), con le
sue regole. Qui ci sono solo: l'elenco degli strumenti (quelli che i bot scrivono in dashboard_bot), la coda e la
cronologia, l'impersonazione e la sezione Dati (sola lettura).

Accesso: password in secrets/dashboard_password.txt (la crea deploy.sh). Chi entra è il Dev (dev_id di globals.json).
Impersonando un utente, le richieste partono col suo id (vede e può fare solo quello che può lui) e il nome «Luca per
<nome>», che finisce nel registro azioni e sul canale log dei bot; dopo IMPERSONA_MINUTI si torna sé stessi.
"""
import asyncio
import collections
import hashlib
import hmac
import json
import os
import secrets
import time
from decimal import Decimal

import psycopg2
import psycopg2.extras
from psycopg2 import sql
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse

QUI = os.path.dirname(os.path.abspath(__file__))
GLOBALS_PATH = os.environ.get("GLOBALS_PATH", "/config/globals.json")
TEAMS_PATH = os.environ.get("TEAMS_PATH", "/config/teams.json")
PASSWORD_FILE = os.environ.get("DASHBOARD_PASSWORD_FILE", "/run/secrets/dashboard_password")
IMPERSONA_MINUTI = 30
SESSIONE_GIORNI = 30
RIGHE_PAGINA = 50
RIGHE_QUERY = 1000
SCHEMI = ("public", "storico")
from shared import persone_dashboard as PD
from shared.persone_dashboard import BOT

app = FastAPI(title="Fantabasket · dashboard", docs_url=None, redoc_url=None, openapi_url=None)
_sessioni: dict = {}                                            # gettone → {"scade", "impersona", "impersona_fino"}
_sbagliate: collections.deque = collections.deque()             # v9.4.17: quando sono arrivate le password sbagliate
TENTATIVI_MAX = 10


# ── database e configurazione ────────────────────────────────────────────────────────────────────────────────────
def _connetti():
    url = os.environ.get("DATABASE_URL", "postgresql://dashboard@postgres/fantabasket")
    pw = None
    try:
        with open(os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password_dashboard"), encoding="utf-8") as f:
            pw = f.read().strip() or None
    except OSError:
        pass
    return psycopg2.connect(url, **({"password": pw} if pw else {}), application_name="dashboard")


def q(query, params=None, one=False, sola_lettura=False, limite=None):
    c = _connetti()
    try:
        with c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if sola_lettura:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL statement_timeout = '15s'")
            cur.execute(query, params)
            if cur.description is None:
                return None
            if one:
                return cur.fetchone()
            return cur.fetchmany(limite) if limite else cur.fetchall()
    finally:
        c.close()


def _json(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def utenti() -> list[dict]:
    return PD.utenti(_json(GLOBALS_PATH, {}), _json(TEAMS_PATH, {}))


def dev_id() -> int:
    return int(_json(GLOBALS_PATH, {}).get("dev_id") or 0)


# ── accesso ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _password() -> str | None:
    try:
        with open(PASSWORD_FILE, encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def sessione(request: Request) -> dict:
    g = request.cookies.get("fb_dashboard")
    s = _sessioni.get(g or "")
    if not s or s["scade"] < time.time():
        raise HTTPException(401, "accesso")
    if s.get("impersona") and s.get("impersona_fino", 0) < time.time():
        s["impersona"] = None
    return s


@app.post("/api/accedi")
async def accedi(request: Request, response: Response):
    dati = await request.json()
    pw = _password()
    if not pw:
        raise HTTPException(503, "manca secrets/dashboard_password.txt")
    # v9.4.17: oltre al secondo d'attesa, al massimo TENTATIVI_MAX password sbagliate in 10 minuti (anche in
    # parallelo); dietro dashboard-lan e tailscale serve l'indirizzo è quasi sempre lo stesso, quindi il limite è
    # di fatto per tutti
    ora = time.monotonic()
    while _sbagliate and ora - _sbagliate[0] > 600:
        _sbagliate.popleft()
    if len(_sbagliate) >= TENTATIVI_MAX:
        raise HTTPException(429, "troppe password sbagliate: riprova tra qualche minuto")
    if not hmac.compare_digest(hashlib.sha256(str(dati.get("password", "")).encode()).digest(),
                               hashlib.sha256(pw.encode()).digest()):
        _sbagliate.append(ora)
        await asyncio.sleep(1)
        raise HTTPException(401, "password sbagliata")
    adesso = time.time()
    for k in [k for k, s in _sessioni.items() if s["scade"] < adesso]:      # v9.4.17: via le scadute
        del _sessioni[k]
    g = secrets.token_urlsafe(32)
    _sessioni[g] = {"scade": adesso + SESSIONE_GIORNI * 86400, "impersona": None}
    # v9.4.17: Secure (si apre solo in HTTPS: dashboard-lan e tailscale serve; localhost vale come sicuro)
    response.set_cookie("fb_dashboard", g, max_age=SESSIONE_GIORNI * 86400, httponly=True, samesite="strict",
                        secure=True)
    return {"ok": True}


@app.post("/api/esci")
async def esci(request: Request, response: Response):
    _sessioni.pop(request.cookies.get("fb_dashboard") or "", None)
    response.delete_cookie("fb_dashboard")
    return {"ok": True}


def chi_agisce(s: dict) -> dict:
    """La persona con cui partono le richieste: il Dev, o chi sta impersonando."""
    tutti = {p["id"]: p for p in utenti()}
    io = tutti.get(dev_id()) or {"id": dev_id(), "nome": "Luca", "ruolo": "dev"}
    if s.get("impersona") and s["impersona"] in tutti:
        p = dict(tutti[s["impersona"]])
        p["nome_richiesta"] = f"{io['nome']} per {p['nome']}"
        return p
    return {**io, "nome_richiesta": io["nome"]}


# ── stato, utenti, impersonazione ────────────────────────────────────────────────────────────────────────────────
@app.get("/api/stato")
def stato(request: Request):
    s = sessione(request)
    a = chi_agisce(s)
    bot = q("SELECT bot, versione, avviato, visto, visto > NOW() - INTERVAL '3 minutes' AS vivo FROM dashboard_bot ORDER BY bot")
    return {"io": {"id": dev_id(), "nome": "Luca"}, "agisce": a,
            "impersona_fino": s.get("impersona_fino") if s.get("impersona") else None,
            "bot": [{**b, "nome": BOT.get(b["bot"], b["bot"])} for b in bot]}


@app.get("/api/utenti")
def api_utenti(request: Request):
    sessione(request)
    ultimi = {r["chi_id"]: r["quando"] for r in q(
        "SELECT chi_id, MAX(quando) AS quando FROM registro_azioni WHERE chi_id IS NOT NULL GROUP BY chi_id")} \
        if _esiste("registro_azioni") else {}
    return [{**p, "ultima_azione": ultimi.get(p["id"])} for p in utenti()]


@app.post("/api/impersona")
async def impersona(request: Request):
    s = sessione(request)
    uid = (await request.json()).get("id")
    if uid in (None, "", 0) or int(uid) == dev_id():
        s["impersona"] = None
        return {"ok": True}
    if int(uid) not in {p["id"] for p in utenti()}:
        raise HTTPException(404, "utente sconosciuto")
    s["impersona"], s["impersona_fino"] = int(uid), time.time() + IMPERSONA_MINUTI * 60
    return {"ok": True}


# ── strumenti ────────────────────────────────────────────────────────────────────────────────────────────────────
def strumenti_per(persona: dict) -> list[dict]:
    return PD.strumenti_per(q("SELECT bot, comandi, visto > NOW() - INTERVAL '3 minutes' AS vivo FROM dashboard_bot ORDER BY bot"),
                            persona)


@app.get("/api/strumenti")
def api_strumenti(request: Request):
    s = sessione(request)
    return {"agisce": chi_agisce(s), "bot": strumenti_per(chi_agisce(s))}


# ── coda e cronologia ────────────────────────────────────────────────────────────────────────────────────────────
@app.post("/api/esegui")
async def api_esegui(request: Request):
    s = sessione(request)
    d = await request.json()
    if d.get("bot") not in BOT:
        raise HTTPException(400, "bot sconosciuto")
    tipo = d.get("tipo", "comando")
    if tipo not in ("comando", "testo", "bottone"):
        raise HTTPException(400, "tipo sconosciuto")
    a = chi_agisce(s)
    r = q("""INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, data, messaggio)
             VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
          (d["bot"], dev_id(), json.dumps({"id": a["id"], "nome": a["nome_richiesta"]}), tipo,
           (d.get("testo") or "")[:4000], (d.get("data") or None), json.dumps(d["messaggio"]) if d.get("messaggio") else None),
          one=True)
    return {"id": r["id"]}


@app.post("/api/inoltra")
async def api_inoltra(request: Request):
    """v9.4.1: un'immagine o un file di una risposta, nella chat del Dev col bot che l'ha prodotta (anche impersonando:
    va sempre a te)."""
    sessione(request)
    d = await request.json()
    try:
        rid, indice = int(d.get("rid")), int(d.get("indice"))
    except (TypeError, ValueError):
        raise HTTPException(400, "rid e indice")
    r = q("SELECT bot FROM dashboard_coda WHERE id = %s", (rid,), one=True)
    if not r:
        raise HTTPException(404, "richiesta non trovata")
    io = dev_id()
    n = q("""INSERT INTO dashboard_coda (bot, da_id, utente, tipo, messaggio) VALUES (%s, %s, %s, 'inoltra', %s) RETURNING id""",
          (r["bot"], io, json.dumps({"id": io, "nome": "Luca"}), json.dumps({"rid": rid, "indice": indice})), one=True)
    return {"id": n["id"]}


COLONNE_CODA = "id, creata, bot, utente, tipo, testo, data, stato, iniziata, finita, errore, file_tolti"
ATTESA_AZIONE = 20            # secondi: oltre, l'azione si dà per persa (bot spento o occupato)


@app.post("/api/azione")
async def api_azione(request: Request):
    """v9.1.0: un'azione di un bot (dati calcolati dalle sue funzioni, shared/ponte_dashboard.py) e la sua risposta,
    aspettata qui. La riga si cancella dopo: le azioni non sono cronologia (sono letture, non cambiano niente)."""
    s = sessione(request)
    d = await request.json()
    if d.get("bot") not in BOT or not d.get("nome"):
        raise HTTPException(400, "bot o azione mancanti")
    a = chi_agisce(s)
    rid = q("""INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, messaggio)
               VALUES (%s, %s, %s, 'azione', %s, %s) RETURNING id""",
            (d["bot"], dev_id(), json.dumps({"id": a["id"], "nome": a["nome_richiesta"]}), d["nome"],
             json.dumps(d.get("dati") or {})), one=True)["id"]
    fine = time.monotonic() + ATTESA_AZIONE
    try:
        while time.monotonic() < fine:
            r = q("SELECT stato, uscite, errore FROM dashboard_coda WHERE id = %s", (rid,), one=True)
            if r and r["stato"] in ("fatta", "errore", "scaduta"):
                if r["stato"] != "fatta":
                    return JSONResponse({"errore": r["errore"] or r["stato"]}, status_code=502)
                return {"dati": (r["uscite"] or [{}])[0].get("dati")}
            await asyncio.sleep(0.1)
        return JSONResponse({"errore": f"nessuna risposta da {BOT[d['bot']]} in {ATTESA_AZIONE} secondi"}, status_code=504)
    finally:
        q("DELETE FROM dashboard_coda WHERE id = %s AND stato <> 'in_corso'", (rid,))


@app.get("/api/richiesta/{rid}")
def api_richiesta(request: Request, rid: int):
    sessione(request)
    r = q(f"SELECT {COLONNE_CODA}, uscite, messaggio FROM dashboard_coda WHERE id = %s", (rid,), one=True)
    if not r:
        raise HTTPException(404, "richiesta non trovata")
    return r


@app.get("/api/cronologia")
def api_cronologia(request: Request, prima: int | None = None, tutto: bool = False):
    s = sessione(request)
    a = chi_agisce(s)
    filtri, params = ["tipo NOT IN ('azione', 'inoltra')"], []
    if s.get("impersona") and not tutto:
        filtri.append("(utente->>'id')::bigint = %s")
        params.append(a["id"])
    if prima:
        filtri.append("id < %s")
        params.append(prima)
    where = ("WHERE " + " AND ".join(filtri)) if filtri else ""
    return q(f"""SELECT {COLONNE_CODA},
                        (SELECT COUNT(*) FROM jsonb_array_elements(COALESCE(uscite, '[]'::jsonb)) u
                          WHERE u->>'tipo' IN ('foto', 'documento')) AS file
                   FROM dashboard_coda {where} ORDER BY id DESC LIMIT 50""", params)


@app.get("/api/registro")
def api_registro(request: Request, prima: int | None = None):
    """Le azioni fatte da Telegram (registro_azioni): per vederle accanto a quelle della dashboard."""
    sessione(request)
    if not _esiste("registro_azioni"):
        return []
    return q("""SELECT id, quando, bot, chi_id, chi_nome, veste, azione, squadre, oggetto, prima, dopo, nota
                  FROM registro_azioni WHERE (%s::bigint IS NULL OR id < %s) ORDER BY id DESC LIMIT 50""", (prima, prima))


@app.get("/api/accessi")
def api_accessi(request: Request, giorni: int = 14):
    """v9.4.0: gli accessi alla mini app (solo il Dev entra nella dashboard): per giorno, gli indirizzi respinti, le
    ultime righe."""
    sessione(request)
    if not _esiste("miniapp_accessi"):
        return {"giorni": [], "respinti": [], "ultimi": []}
    giorni = max(1, min(int(giorni), 90))
    return {
        "giorni": q("""SELECT (quando AT TIME ZONE 'Europe/Rome')::date AS giorno,
                              COUNT(*) FILTER (WHERE esito = 'ok') AS ok, COUNT(DISTINCT uid) FILTER (WHERE esito = 'ok') AS persone,
                              COUNT(*) FILTER (WHERE esito = 'firma') AS firma, COUNT(*) FILTER (WHERE esito = 'fuori') AS fuori,
                              COUNT(*) FILTER (WHERE esito = 'limite') AS limite, COUNT(DISTINCT ip) AS indirizzi
                         FROM miniapp_accessi WHERE quando > NOW() - make_interval(days => %s)
                        GROUP BY 1 ORDER BY 1 DESC""", (giorni,)),
        "respinti": q("""SELECT ip, COUNT(*) AS volte, MAX(quando) AS ultima, array_agg(DISTINCT esito) AS esiti,
                                (array_agg(agente ORDER BY id DESC))[1] AS agente
                           FROM miniapp_accessi WHERE esito <> 'ok' AND quando > NOW() - make_interval(days => %s)
                          GROUP BY ip ORDER BY volte DESC LIMIT 30""", (giorni,)),
        "ultimi": q("""SELECT id, quando, ip, esito, uid, nome, percorso FROM miniapp_accessi ORDER BY id DESC LIMIT 100"""),
    }


# ── Dati (sola lettura) ──────────────────────────────────────────────────────────────────────────────────────────
def _esiste(tabella: str, schema: str = "public") -> bool:
    return bool(q("SELECT 1 AS x FROM information_schema.tables WHERE table_schema = %s AND table_name = %s",
                  (schema, tabella), one=True))


@app.get("/api/dati/tabelle")
def dati_tabelle(request: Request):
    sessione(request)
    return q("""SELECT t.table_schema AS schema, t.table_name AS nome, t.table_type = 'VIEW' AS vista,
                       COALESCE(s.n_live_tup, 0) AS righe
                  FROM information_schema.tables t
                  LEFT JOIN pg_stat_user_tables s ON s.schemaname = t.table_schema AND s.relname = t.table_name
                 WHERE t.table_schema = ANY(%s) AND has_table_privilege(quote_ident(t.table_schema) || '.' || quote_ident(t.table_name), 'SELECT')
                 ORDER BY t.table_schema, t.table_name""", (list(SCHEMI),))


def _colonne(schema: str, tabella: str) -> list[dict]:
    return q("""SELECT column_name AS nome, data_type AS tipo FROM information_schema.columns
                 WHERE table_schema = %s AND table_name = %s ORDER BY ordinal_position""", (schema, tabella))


@app.get("/api/dati/tabella")
def dati_tabella(request: Request, schema: str, nome: str, pagina: int = 0, ordina: str | None = None,
                 discendente: bool = False, filtro: str | None = None):
    """Una pagina di una tabella o vista. filtro: testo cercato in tutte le colonne (come testo)."""
    sessione(request)
    if schema not in SCHEMI:
        raise HTTPException(400, "schema")
    colonne = _colonne(schema, nome)
    if not colonne:
        raise HTTPException(404, "tabella")
    nomi = [c["nome"] for c in colonne]
    tab = sql.Identifier(schema, nome)
    where, params = sql.SQL(""), []
    if filtro:
        where = sql.SQL(" WHERE ") + sql.SQL(" OR ").join(
            sql.SQL("{}::text ILIKE %s").format(sql.Identifier(n)) for n in nomi)
        params = [f"%{filtro}%"] * len(nomi)
    order = sql.SQL("")
    if ordina in nomi:
        order = sql.SQL(" ORDER BY {} {} NULLS LAST").format(sql.Identifier(ordina),
                                                             sql.SQL("DESC" if discendente else "ASC"))
    c = _connetti()
    try:
        with c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = '15s'")
            cur.execute(sql.SQL("SELECT COUNT(*) AS n FROM {}").format(tab) + where, params)
            totale = cur.fetchone()["n"]
            cur.execute(sql.SQL("SELECT * FROM {}").format(tab) + where + order + sql.SQL(" LIMIT %s OFFSET %s"),
                        params + [RIGHE_PAGINA, max(0, pagina) * RIGHE_PAGINA])
            righe = cur.fetchall()
    finally:
        c.close()
    return {"colonne": colonne, "righe": righe, "totale": totale, "pagina": pagina, "per_pagina": RIGHE_PAGINA}


@app.post("/api/dati/query")
async def dati_query(request: Request):
    """Una query libera, in una transazione di SOLA LETTURA con timeout: scrivere non si può (anche l'utente
    dashboard può scrivere solo la coda). Al massimo RIGHE_QUERY righe."""
    sessione(request)
    testo = ((await request.json()).get("sql") or "").strip().rstrip(";")
    if not testo:
        raise HTTPException(400, "query vuota")
    c = _connetti()
    try:
        with c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = '15s'")
            inizio = time.monotonic()
            try:
                cur.execute(testo)
            except psycopg2.Error as e:
                return JSONResponse({"errore": (e.pgerror or str(e)).strip()}, status_code=400)
            if cur.description is None:
                return {"colonne": [], "righe": [], "ms": 0}
            righe = cur.fetchmany(RIGHE_QUERY + 1)
            return {"colonne": [{"nome": d.name} for d in cur.description], "righe": righe[:RIGHE_QUERY],
                    "troncata": len(righe) > RIGHE_QUERY, "ms": round((time.monotonic() - inizio) * 1000)}
    finally:
        c.close()


# ── pagina ───────────────────────────────────────────────────────────────────────────────────────────────────────
# v9.4.17 (review del 24/12): Content-Security-Policy. Script e stili solo da qui (niente script inline: il tema è in
# tema.js), nessun'altra origine, mai dentro un iframe
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "connect-src 'self'; font-src 'self'; worker-src 'self'; manifest-src 'self'; object-src 'none'; "
       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
INTESTAZIONI = {"Cache-Control": "no-store", "Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer"}
STATICI = ("app.js", "pagine.js", "lente.js", "lettore.js", "tema.js", "marked.umd.js", "purify.min.js", "stile.css",
           "icona.svg", "icona-192.png", "icona-512.png")


@app.get("/")
def pagina():
    return FileResponse(os.path.join(QUI, "static", "index.html"), headers=INTESTAZIONI)


@app.get("/static/{nome}")
def statico(nome: str):
    if nome not in STATICI:
        raise HTTPException(404)
    return FileResponse(os.path.join(QUI, "static", nome), headers=INTESTAZIONI)


@app.get("/manifest.webmanifest")
def manifest():
    """v9.3.0: la dashboard installabile come app (PWA), aperta in HTTPS con `tailscale serve`."""
    return FileResponse(os.path.join(QUI, "static", "manifest.webmanifest"), media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(os.path.join(QUI, "static", "sw.js"), media_type="text/javascript",
                        headers={"Cache-Control": "no-store", "Service-Worker-Allowed": "/"})


@app.get("/salute")
def salute():
    return {"ok": True}


# risposte JSON con date, Decimal e bytes (anche nelle tabelle della sezione Dati)
from fastapi.encoders import ENCODERS_BY_TYPE  # noqa: E402
ENCODERS_BY_TYPE[Decimal] = float
ENCODERS_BY_TYPE[memoryview] = lambda o: f"<{len(bytes(o))} byte>"
ENCODERS_BY_TYPE[bytes] = lambda o: f"<{len(o)} byte>"
