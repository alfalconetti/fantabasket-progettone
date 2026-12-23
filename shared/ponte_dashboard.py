"""
Il ponte tra un bot e la dashboard di Luca (v9.0.0): una coda in PostgreSQL, come getUpdates di Telegram.

La dashboard scrive le richieste in `dashboard_coda` (fantabasket-dashboard/coda.sql); ogni bot, dal post_init,
guarda la coda una volta al secondo, prende le richieste sue (FOR UPDATE SKIP LOCKED: mai due volte), le esegue come
un aggiornamento di Telegram e scrive le risposte nella stessa riga (shared/cattura_telegram.py). Nei bot niente in
ascolto, nessuna porta: può chiedere qualcosa solo chi può scrivere nella tabella (l'utente `dashboard`).

Luca, 23/12: «l'importante è che il db non mi riempia disco»: una richiesta non presa entro
dashboard_secondi_scadenza scade (mai eseguita dopo); il bot principale ogni ora toglie immagini e PDF delle risposte
più vecchi di dashboard_giorni_file, cancella le righe più vecchie di dashboard_giorni_righe e, se la tabella supera
dashboard_mb_massimi, toglie i file più vecchi anche prima (numeri in settings.json, shared/regole.py). La tabella è
fuori dal backup (scheduler._pg_dump).

Richiesta: tipo "comando"|"testo"|"bottone", testo, data (callback_data), messaggio (id, testo, tastiera del messaggio
col bottone), utente {"id", "nome"}: chi agisce, Luca o il GM che sta impersonando. Risposte: lista di uscite.

v9.1.0, tipo "azione" (Luca 23/12: le pagine grafiche della dashboard e della mini app): `testo` è il nome di una
funzione dell'elenco chiuso che il bot passa ad `avvia(azioni=)`, `messaggio` i suoi dati; la funzione riceve
(dati, utente) e restituisce dati JSON, che tornano come un'uscita {"tipo": "dati"}. Servono ai numeri delle pagine
(cap e slot di tutti, anteprima di una trade, stato dei quintetti e del calcolo): li calcola il bot con le sue
funzioni, non la dashboard. Un nome che non è nell'elenco è un errore.
Se manca la tabella (coda.sql non ancora eseguito) il ponte riprova ogni minuto e il bot funziona come sempre.
"""
import asyncio
import json
import logging
import os
import time

import psycopg2

from telegram import Update

from shared.cattura_telegram import Cattura

logger = logging.getLogger(__name__)

DURATA_MASSIMA = 180          # secondi: oltre, l'esecuzione si interrompe (PDF e immagini pesanti stanno sotto)
OGNI = 0.3                    # secondi tra un'occhiata alla coda e l'altra (v9.1.0: le pagine chiedono dati spesso)
VIVO_OGNI = 60                # secondi tra un «sono vivo» e l'altro in dashboard_bot
PULIZIA_OGNI = 3600           # secondi tra una pulizia e l'altra (solo il bot principale)
_attivi: dict = {}
_azioni: dict = {}            # nome del bot → {nome azione: funzione(dati, utente)}
_canali: dict = {}            # nome del bot → funzione che dà il suo canale log (v9.4.0)
_dev: dict = {}               # nome del bot → funzione che dà l'id del Dev (solo il principale: gli avvisi degli accessi)
_scrive: dict = {}            # nome del bot → {"comandi": set, "bottoni": tuple di prefissi} (v9.4.0)
NOMI_BOT = {"main": "🏀 Bot principale", "aste": "🔨 Aste", "louca": "📊 loucabot", "ipa": "🪑 IPanchinari",
            "giochi": "🎲 QF Games", "klra": "📈 klra"}
ORIGINI = {"miniapp": "📱 <b>Mini app</b>", "dashboard": "🧭 <b>Dashboard</b>"}
_update_id = [int(time.time())]


def _connetti():
    """La connessione del bot (stesse variabili d'ambiente del suo database), in autocommit."""
    url = os.environ.get("DATABASE_URL") or os.environ.get("PG_URL")
    if not url:
        raise RuntimeError("niente DATABASE_URL/PG_URL")
    pw = None
    try:
        with open(os.environ.get("PG_PASSWORD_FILE", ""), encoding="utf-8") as f:
            pw = f.read().strip() or None
    except OSError:
        pass
    c = psycopg2.connect(url, **({"password": pw} if pw else {}), application_name="ponte_dashboard")
    c.autocommit = True
    with c.cursor() as cur:            # klra ha le transazioni in sola lettura per default: la coda la deve scrivere
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ WRITE")
    return c


# ── i comandi del bot, per ruolo ─────────────────────────────────────────────────────────────────────────────────
def _lista(cmds) -> list:
    return [[c.command, c.description] if hasattr(c, "command") else list(c) for c in cmds]


def elenco_comandi(nome: str) -> dict:
    """Gli stessi elenchi dei menu di Telegram (comandi.py di ogni bot), uniti su tutte le fasi."""
    if nome == "main":
        import comandi
        from handlers.admin_panel import FASI_ORDINE
        ruoli: dict = {}
        for f in FASI_ORDINE:
            l = comandi.liste_comandi(f)
            for r in ("base", "gm", "admin", "dev"):
                for c in l.get(r, []):
                    ruoli.setdefault(r, {})[c.command] = c.description
        fasi = {k: sorted(v) for k, v in comandi._fasi_comando().items()}
        return {"ruoli": {r: list(d.items()) for r, d in ruoli.items()}, "fasi": fasi}
    if nome == "aste":
        import comandi
        ruoli = {}
        for f in ("regular-season-fa", "offseason-rfa", "offseason-fa", "playoff"):
            for m in (True, False):
                for o in (True, False):
                    l = comandi.liste_comandi(f, m, o)
                    for r in ("gm", "admin", "dev", "gruppi"):
                        for c in l.get(r, []):
                            ruoli.setdefault(r, {})[c.command] = c.description
        return {"ruoli": {r: list(d.items()) for r, d in ruoli.items()}}
    if nome == "klra":
        from klra import comandi as K
        return {"ruoli": {"gm": _lista(K.PUBBLICI), "dev": _lista(K.DEV)}}
    import comandi
    return {"ruoli": {r: _lista(v) for r, v in comandi.liste_comandi().items()}}


# ── l'esecuzione ─────────────────────────────────────────────────────────────────────────────────────────────────
def costruisci_update(bot, cattura: Cattura, richiesta: dict) -> Update:
    """L'aggiornamento che Telegram manderebbe per questo comando, testo o bottone, nella chat privata di chi agisce."""
    _update_id[0] += 1
    utente = cattura.utente
    chat = {"id": cattura.chat, "type": "private", "first_name": utente.get("first_name", "")}
    ora = int(time.time())
    tipo = richiesta.get("tipo", "comando")
    if tipo == "bottone":
        m = richiesta.get("messaggio") or {}
        messaggio = {"message_id": int(m.get("id") or 1), "date": ora, "chat": chat,
                     "from": {"id": bot.id, "is_bot": True, "first_name": bot.first_name or "bot"},
                     "text": m.get("testo") or "."}
        if m.get("tastiera"):
            messaggio["reply_markup"] = {"inline_keyboard": [
                [{"text": b.get("testo", ""), **({"callback_data": b["data"]} if b.get("data") else {}),
                  **({"url": b["url"]} if b.get("url") else {})} for b in riga] for riga in m["tastiera"]]}
        dati = {"update_id": _update_id[0], "callback_query": {
            "id": str(_update_id[0]), "from": utente, "chat_instance": str(cattura.chat),
            "data": richiesta.get("data", ""), "message": messaggio}}
    else:
        testo = (richiesta.get("testo") or "").strip()
        if tipo == "comando" and not testo.startswith("/"):
            testo = "/" + testo
        messaggio = {"message_id": int(time.time() * 1000) % 2_000_000_000, "date": ora, "chat": chat,
                     "from": utente, "text": testo}
        if testo.startswith("/"):
            messaggio["entities"] = [{"type": "bot_command", "offset": 0, "length": len(testo.split()[0])}]
        dati = {"update_id": _update_id[0], "message": messaggio}
    return Update.de_json(dati, bot)


async def esegui_azione(nome_bot: str, richiesta: dict) -> dict:
    """Un'azione dell'elenco del bot: dati in, dati out (niente Telegram)."""
    nome = (richiesta.get("testo") or "").strip()
    f = (_azioni.get(nome_bot) or {}).get(nome)
    if f is None:
        return {"uscite": [], "errore": f"azione sconosciuta: {nome}"}
    try:
        r = f(richiesta.get("messaggio") or {}, richiesta.get("utente") or {})
        if asyncio.iscoroutine(r):
            r = await r
        return {"uscite": [{"tipo": "dati", "dati": r}], "errore": None}
    except Exception as e:
        logger.exception("azione %s", nome)
        return {"uscite": [], "errore": f"{type(e).__name__}: {e}"}


async def esegui(app, richiesta: dict, nome_bot: str | None = None) -> dict:
    if richiesta.get("tipo") == "azione":
        return await esegui_azione(nome_bot or "", richiesta)
    u = richiesta.get("utente") or {}
    uid = int(u["id"])
    cattura = Cattura(uid, {"id": uid, "is_bot": False, "first_name": u.get("nome") or str(uid),
                            **({"username": u["username"]} if u.get("username") else {})})
    update = costruisci_update(app.bot, cattura, richiesta)
    prima = asyncio.all_tasks()
    gettone = cattura.attiva()
    try:
        await asyncio.wait_for(_fino_in_fondo(app, update, cattura, prima), DURATA_MASSIMA)
    except asyncio.TimeoutError:
        cattura.errore = f"interrotto dopo {DURATA_MASSIMA} secondi"
    except Exception as e:                       # process_update di solito gira gli errori agli error handler
        cattura.errore = f"{type(e).__name__}: {e}"
    finally:
        Cattura.disattiva(gettone)
    await _scarica_file_id(app.bot, cattura.uscite)
    return {"uscite": cattura.uscite, "errore": cattura.errore}


async def _fino_in_fondo(app, update, cattura, prima) -> None:
    """process_update, e poi gli handler «block=False» (PTB li lancia in task suoi e non li aspetta: /pdf_roster,
    /giocatori…): si aspettano i task nati da questa esecuzione (hanno la cattura nel loro contesto), anche quelli che
    nascono a loro volta, finché non ce n'è più."""
    from shared.cattura_telegram import _attiva
    await app.process_update(update)
    while True:
        figli = [t for t in asyncio.all_tasks() - prima
                 if t is not asyncio.current_task() and not t.done() and t.get_context().get(_attiva) is cattura]
        if not figli:
            return
        await asyncio.wait(figli)


async def _scarica_file_id(bot, uscite) -> None:
    """Le foto mandate con un file_id (già su Telegram, es. dalla cache): si scaricano per mostrarle."""
    import base64
    for u in uscite:
        fid = u.pop("file_id", None)
        if not fid:
            continue
        try:
            f = await bot.get_file(fid)
            u["dati"] = base64.b64encode(bytes(await f.download_as_bytearray())).decode()
            u["mime"] = "image/jpeg" if u["tipo"] == "foto" else "application/octet-stream"
            u.setdefault("nome", (f.file_path or "file").rsplit("/", 1)[-1])
        except Exception as e:
            u["nota"] = f"file non scaricato: {e}"


async def _errore_in_cattura(update, context) -> None:
    """Error handler in più: se l'errore è di un'esecuzione della dashboard, lo segna anche lì (gli altri error
    handler del bot girano lo stesso: l'avviso agli admin parte come sempre)."""
    from shared.cattura_telegram import _attiva
    c = _attiva.get()
    if c is not None and context.error is not None:
        c.errore = f"{type(context.error).__name__}: {context.error}"


# ── la coda ──────────────────────────────────────────────────────────────────────────────────────────────────
def _scadenza() -> int:
    from shared import regole
    return int(regole.valore("dashboard_secondi_scadenza"))


def scadi_e_prendi(c, nome: str) -> dict | None:
    """Le richieste di questo bot troppo vecchie: scadute. Poi la più vecchia in attesa, presa (o None)."""
    with c.cursor() as cur:
        cur.execute("""UPDATE dashboard_coda SET stato = 'scaduta', finita = NOW(),
                              errore = 'il bot non l''ha presa in tempo (spento o occupato)'
                        WHERE bot = %s AND stato = 'attesa' AND creata < NOW() - make_interval(secs => %s)""",
                    (nome, _scadenza()))
        cur.execute("""UPDATE dashboard_coda SET stato = 'in_corso', iniziata = NOW()
                        WHERE id = (SELECT id FROM dashboard_coda WHERE bot = %s AND stato = 'attesa'
                                     ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1)
                    RETURNING id, utente, tipo, testo, data, messaggio, origine, firma""", (nome,))
        r = cur.fetchone()
    if not r:
        return None
    return {"id": r[0], "utente": r[1], "tipo": r[2], "testo": r[3], "data": r[4], "messaggio": r[5], "origine": r[6], "firma": r[7]}


# ── v9.4.14: la firma di Telegram delle richieste della mini app (shared/firma_telegram.py) ──────────────────────────
_bot_mini = {"t": 0.0, "id": None}


def bot_miniapp(c) -> str | None:
    """L'id del bot della mini app (dashboard_config, lo scrive il deploy dal token), riletto ogni 5 minuti."""
    if time.monotonic() - _bot_mini["t"] > 300 or not _bot_mini["id"]:
        try:
            with c.cursor() as cur:
                cur.execute("SELECT valore FROM dashboard_config WHERE chiave = 'miniapp_bot_id'")
                r = cur.fetchone()
            _bot_mini.update(t=time.monotonic(), id=(r[0] if r else None))
        except psycopg2.Error as e:
            logger.info("Ponte dashboard: id del bot della mini app non letto (%s)", e)
    return _bot_mini["id"]


def firma_ok(c, richiesta: dict) -> str | None:
    """None se la richiesta può andare; se no il motivo. Solo le richieste della mini app: la firma di Telegram deve
    essere valida, recente e di chi la fa (la dashboard di Luca resta com'è: è solo in LAN e nella tailnet)."""
    if richiesta.get("origine") != "miniapp":
        return None
    from shared import firma_telegram as FT
    bid = bot_miniapp(c)
    if not bid:
        return "il bot non sa quale sia il bot della mini app (manca miniapp_bot_id: rifare il deploy)"
    try:
        u = FT.verifica(richiesta.get("firma") or "", bid)
    except ValueError as e:
        return str(e)
    except ImportError:
        return "manca la libreria cryptography in questo bot"
    if int(u["id"]) != int((richiesta.get("utente") or {}).get("id") or 0):
        return "la firma di Telegram è di un'altra persona"
    return None


def chiudi(c, rid: int, risultato: dict) -> None:
    with c.cursor() as cur:
        cur.execute("""UPDATE dashboard_coda SET stato = %s, finita = NOW(), uscite = %s, errore = %s WHERE id = %s""",
                    ("errore" if risultato.get("errore") else "fatta",
                     json.dumps(risultato.get("uscite") or [], ensure_ascii=False, default=str),
                     risultato.get("errore"), rid))


# ── il log sul canale (v9.4.0, Luca 23/12: «non loggano sul canale le azioni che faccio da dashboard o da miniapp?
#    voglio che lo facciano assolutamente», «solo quelle che cambiano qualcosa», «specificatamente in ogni bot») ─────
def ultimo_registro(c) -> int | None:
    """L'ultima riga del registro delle azioni prima di un'esecuzione (None se il registro non c'è: klra)."""
    try:
        with c.cursor() as cur:
            cur.execute("SELECT COALESCE(MAX(id), 0) FROM registro_azioni")
            return cur.fetchone()[0]
    except Exception:
        return None


def registro_dopo(c, prima: int | None) -> list[dict]:
    """Le righe del registro nate durante l'esecuzione (anche di altri, se intanto è successo qualcosa: si guardano
    solo per decidere se l'esecuzione ha cambiato qualcosa e per mostrarle, filtrate per chi agisce in scrivi_log)."""
    if prima is None:
        return []
    try:
        with c.cursor() as cur:
            cur.execute("""SELECT chi_id, veste, azione, squadre, oggetto, prima, dopo FROM registro_azioni
                            WHERE id > %s ORDER BY id LIMIT 20""", (prima,))
            k = [d[0] for d in cur.description]
            return [dict(zip(k, r)) for r in cur.fetchall()]
    except Exception:
        return []


def _corto(t, n=160) -> str:
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n - 1] + "…"


def cambia(nome: str, richiesta: dict, righe: list[dict]) -> bool:
    """La richiesta ha cambiato qualcosa? Una riga nel registro a nome di chi agisce, o un comando o bottone
    dell'elenco del bot (quelli che scrivono senza lasciare traccia nel registro)."""
    uid = int((richiesta.get("utente") or {}).get("id") or 0)
    if any(int(r.get("chi_id") or 0) == uid for r in righe):
        return True
    s = _scrive.get(nome) or {}
    if richiesta.get("tipo") == "bottone":
        return bool(s.get("bottoni")) and str(richiesta.get("data") or "").startswith(s["bottoni"])
    if richiesta.get("tipo") == "comando":
        cmd = (richiesta.get("testo") or "").strip().lstrip("/").split()[0].split("@")[0] if richiesta.get("testo") else ""
        return cmd in (s.get("comandi") or ())
    return False


def riga_log(nome: str, richiesta: dict, risultato: dict, righe: list[dict]) -> str:
    from html import escape as e
    u = richiesta.get("utente") or {}
    uid = int(u.get("id") or 0)
    tipo = richiesta.get("tipo")
    if tipo == "bottone":
        m = richiesta.get("messaggio") or {}
        etichetta = next((b.get("testo") for riga in (m.get("tastiera") or []) for b in riga if b.get("data") == richiesta.get("data")), None)
        cosa = (f"bottone «{e(_corto(etichetta, 60))}»" if etichetta else "bottone") + f" <code>{e(_corto(richiesta.get('data'), 60))}</code>"
    elif tipo == "comando":
        cosa = f"<code>{e(_corto(richiesta.get('testo'), 200))}</code>"
    else:
        t = str(richiesta.get("testo") or "")
        n = len([x for x in t.splitlines() if x.strip()])
        cosa = f"testo «{e(_corto(t, 120))}»" + (f" ({n} righe)" if n > 1 else "")
    esito = f"❌ {e(_corto(risultato.get('errore'), 200))}" if risultato.get("errore") else "✅ fatto"
    testa = f"{ORIGINI.get(richiesta.get('origine') or 'dashboard', '🧭 <b>Dashboard</b>')} · {e(str(u.get('nome') or uid))} (<code>{uid}</code>)"
    corpo = [testa, f"{NOMI_BOT.get(nome, nome)} · {cosa}", esito]
    for r in [r for r in righe if int(r.get("chi_id") or 0) == uid][:5]:
        x = f"• {e(_corto(r.get('azione'), 80))}"
        if r.get("squadre"):
            x += f" — {e(', '.join(r['squadre']))}"
        if r.get("oggetto"):
            x += f" · {e(_corto(r['oggetto'], 60))}"
        if r.get("prima") or r.get("dopo"):
            x += f": {e(_corto(r.get('prima') or '—', 60))} → {e(_corto(r.get('dopo') or '—', 80))}"
        corpo.append(x)
    return "\n".join(corpo)


async def scrivi_log(app, nome: str, richiesta: dict, risultato: dict, righe: list[dict]) -> None:
    """Sul canale log del bot, se la richiesta ha cambiato qualcosa. Non solleva mai."""
    try:
        if not cambia(nome, richiesta, righe):
            return
        f = _canali.get(nome)
        canale = f() if callable(f) else f
        if not canale:
            return
        from telegram import LinkPreviewOptions
        await app.bot.send_message(chat_id=canale, text=riga_log(nome, richiesta, risultato, righe), parse_mode="HTML",
                                   link_preview_options=LinkPreviewOptions(is_disabled=True))
    except Exception as err:
        logger.warning("Ponte dashboard, riga sul canale log: %s", err)


# ── v9.4.1 (Luca 23/12: «quando si genera un'immagine bisogna poterla inoltrare su Telegram nella propria chat, tipo
#    una /player»): un'immagine o un file di una risposta già arrivata, mandato dal bot nella chat vera ──────────────
def _uscita(c, rid: int, indice: int) -> tuple[dict | None, dict | None]:
    with c.cursor() as cur:
        cur.execute("SELECT utente, origine, uscite FROM dashboard_coda WHERE id = %s", (rid,))
        r = cur.fetchone()
    if not r:
        return None, None
    utente, origine, uscite = r
    u = (uscite or [])[indice] if isinstance(uscite, list) and 0 <= indice < len(uscite or []) else None
    return {"utente": utente or {}, "origine": origine}, u


async def inoltra(app, c, richiesta: dict) -> dict:
    """Il file dell'uscita `indice` della richiesta `rid` (messaggio della richiesta), nella chat privata di chi chiede:
    dalla mini app solo le sue richieste; dalla dashboard (il Dev) tutte, e sempre nella chat del Dev."""
    import base64
    m = richiesta.get("messaggio") or {}
    chi = int((richiesta.get("utente") or {}).get("id") or 0)
    try:
        riga, u = await asyncio.to_thread(_uscita, c, int(m.get("rid") or 0), int(m.get("indice") or 0))
    except (TypeError, ValueError):
        riga, u = None, None
    if not riga or (richiesta.get("origine") == "miniapp"
                    and (riga["origine"] != "miniapp" or int(riga["utente"].get("id") or 0) != chi)):
        return {"uscite": [], "errore": "risposta non trovata"}
    if not u or u.get("tipo") not in ("foto", "documento"):
        return {"uscite": [], "errore": "lì non c'è un'immagine o un file"}
    if not u.get("dati"):
        return {"uscite": [], "errore": "il file è stato tolto dalla pulizia: rifai il comando"}
    contenuto = base64.b64decode(u["dati"])
    didascalia = (u.get("testo") or "")[:1024] or None
    modo = "HTML" if u.get("html") and didascalia else None
    try:
        if u["tipo"] == "foto":
            await app.bot.send_photo(chat_id=chi, photo=contenuto, caption=didascalia, parse_mode=modo)
        else:
            await app.bot.send_document(chat_id=chi, document=contenuto, filename=u.get("nome") or "file",
                                        caption=didascalia, parse_mode=modo)
    except Exception as e:
        testo = str(e)
        if "chat not found" in testo.lower() or "forbidden" in testo.lower() or "blocked" in testo.lower():
            return {"uscite": [], "errore": "il bot non può scriverti: aprilo su Telegram e premi Avvia, poi riprova"}
        return {"uscite": [], "errore": f"non mandata: {testo[:200]}"}
    return {"uscite": [{"tipo": "messaggio", "testo": "📲 Mandata nella tua chat col bot", "html": False}], "errore": None}


def all_avvio(c, nome: str, versione: str) -> None:
    """Le richieste rimaste a metà (il bot è caduto mentre le eseguiva): errore. Poi i comandi del bot."""
    with c.cursor() as cur:
        cur.execute("""UPDATE dashboard_coda SET stato = 'errore', finita = NOW(),
                              errore = 'il bot si è riavviato mentre la eseguiva: controlla se è andata'
                        WHERE bot = %s AND stato = 'in_corso'""", (nome,))
    try:
        comandi = elenco_comandi(nome)
    except Exception as e:                        # un elenco storto non deve fermare il ponte
        logger.warning("Ponte dashboard: elenco dei comandi non letto: %s", e)
        comandi = {"ruoli": {}, "errore": str(e)}
    comandi["azioni"] = sorted(_azioni.get(nome) or {})
    with c.cursor() as cur:
        cur.execute("""INSERT INTO dashboard_bot (bot, versione, comandi, avviato, visto) VALUES (%s, %s, %s, NOW(), NOW())
                       ON CONFLICT (bot) DO UPDATE SET versione = EXCLUDED.versione, comandi = EXCLUDED.comandi,
                                                       avviato = NOW(), visto = NOW()""",
                    (nome, versione, json.dumps(comandi, ensure_ascii=False)))


def persone() -> list | None:
    """Chi usa i bot (Dev, admin, GM con la squadra, ospiti), da globals.json e teams.json del bot principale.
    v9.3.2: la mini app lo legge da qui (dashboard_bot.persone) e non monta più la cartella config."""
    from shared import persone_dashboard as PD
    try:
        with open(os.environ.get("GLOBALS_PATH", "/config/globals.json"), encoding="utf-8") as f:
            g = json.load(f)
        with open(os.environ.get("TEAMS_PATH", "/config/teams.json"), encoding="utf-8") as f:
            t = json.load(f)
        return PD.utenti(g, t)
    except Exception as e:                        # senza elenco resta quello di prima (la mini app non apre a nessuno di nuovo)
        logger.warning("Ponte dashboard: elenco delle persone non letto: %s", e)
        return None


def vivo(c, nome: str) -> None:
    with c.cursor() as cur:
        cur.execute("UPDATE dashboard_bot SET visto = NOW() WHERE bot = %s", (nome,))
        if nome == "main":                        # v9.3.2: l'elenco delle persone, ogni minuto (chi entra nella mini app)
            p = persone()
            if p is not None:
                cur.execute("UPDATE dashboard_bot SET persone = %s WHERE bot = 'main'", (json.dumps(p, ensure_ascii=False),))


def pulisci(c) -> dict:
    """Immagini e PDF vecchi tolti (resta il testo), righe vecchie cancellate, tetto in MB. Restituisce i conteggi."""
    from shared import regole
    giorni_file = int(regole.valore("dashboard_giorni_file"))
    giorni_righe = int(regole.valore("dashboard_giorni_righe"))
    mb = float(regole.valore("dashboard_mb_massimi"))
    togli = """UPDATE dashboard_coda SET file_tolti = TRUE, uscite = (
                   SELECT COALESCE(jsonb_agg(CASE WHEN u ? 'dati' THEN (u - 'dati') || '{"rimosso": true}'::jsonb ELSE u END), '[]'::jsonb)
                     FROM jsonb_array_elements(uscite) u)
                WHERE NOT file_tolti AND uscite IS NOT NULL AND jsonb_typeof(uscite) = 'array'"""
    with c.cursor() as cur:
        cur.execute("DELETE FROM dashboard_coda WHERE creata < NOW() - make_interval(days => %s)", (giorni_righe,))
        cancellate = cur.rowcount
        # le azioni (letture delle pagine) la dashboard le cancella da sola; quelle rimaste a metà dopo un'ora
        cur.execute("DELETE FROM dashboard_coda WHERE tipo IN ('azione', 'inoltra') AND creata < NOW() - INTERVAL '1 hour'")
        cancellate += cur.rowcount
        cur.execute(togli + " AND creata < NOW() - make_interval(days => %s)", (giorni_file,))
        tolti = cur.rowcount
        # il tetto: finché la tabella pesa troppo, i file delle 50 righe più vecchie che ne hanno ancora
        for _ in range(100):
            # il peso dei dati vivi (pg_total_relation_size conterebbe anche lo spazio liberato, che Postgres riusa)
            cur.execute("SELECT COALESCE(SUM(pg_column_size(uscite)), 0) FROM dashboard_coda")
            if cur.fetchone()[0] <= mb * 1024 * 1024:
                break
            cur.execute(togli + """ AND id IN (SELECT id FROM dashboard_coda WHERE NOT file_tolti
                                                  AND uscite::text LIKE '%%"dati"%%' ORDER BY id LIMIT 50)""")
            if cur.rowcount == 0:
                break
            tolti += cur.rowcount
        try:                                      # v9.4.0: gli accessi alla mini app, stessi giorni delle righe
            cur.execute("DELETE FROM miniapp_accessi WHERE quando < NOW() - make_interval(days => %s)", (giorni_righe,))
            cancellate += cur.rowcount
        except psycopg2.Error:
            pass
    return {"righe_cancellate": cancellate, "file_tolti": tolti}


# ── v9.4.0: gli accessi alla mini app, per il Dev (Luca 23/12: «avvisi accessi, le cose tecniche solo per dev») ───
SOGLIA_RIFIUTI_ORA = 30              # rifiuti in un'ora oltre i quali il Dev riceve subito un avviso
ORA_RIASSUNTO = 9                    # il riassunto del giorno prima, ogni mattina (ora di Roma)
_accessi = {"avvisato": None, "riassunto": None}


def accessi_ora(c) -> dict:
    with c.cursor() as cur:
        cur.execute("""SELECT esito, COUNT(*), COUNT(DISTINCT ip) FROM miniapp_accessi
                        WHERE quando > NOW() - INTERVAL '1 hour' GROUP BY esito""")
        r = {e: (n, ip) for e, n, ip in cur.fetchall()}
        cur.execute("""SELECT ip, COUNT(*) FROM miniapp_accessi WHERE quando > NOW() - INTERVAL '1 hour' AND esito <> 'ok'
                        GROUP BY ip ORDER BY 2 DESC LIMIT 5""")
        return {"esiti": r, "peggiori": cur.fetchall()}


def accessi_ieri(c) -> dict:
    with c.cursor() as cur:
        cur.execute("""SELECT esito, COUNT(*), COUNT(DISTINCT ip), COUNT(DISTINCT uid) FROM miniapp_accessi
                        WHERE (quando AT TIME ZONE 'Europe/Rome')::date = (NOW() AT TIME ZONE 'Europe/Rome')::date - 1
                        GROUP BY esito""")
        r = {e: (n, ip, u) for e, n, ip, u in cur.fetchall()}
        cur.execute("""SELECT nome, COUNT(*) FROM miniapp_accessi
                        WHERE esito = 'ok' AND (quando AT TIME ZONE 'Europe/Rome')::date = (NOW() AT TIME ZONE 'Europe/Rome')::date - 1
                        GROUP BY nome ORDER BY 2 DESC LIMIT 30""")
        return {"esiti": r, "chi": cur.fetchall()}


ESITI = {"firma": "senza firma di Telegram", "fuori": "fuori dalla lega", "limite": "oltre i limiti", "bloccato": "bloccati (/blocca)", "tester": "non tester (mini app in prova)"}


async def controlla_accessi(app, c, dev) -> None:
    """Ogni 10 minuti dal bot «Quasi Fanta» (v9.4.12; prima ogni ora dal principale): troppi rifiuti nell'ultima ora →
    avviso al Dev (una volta per ora); alle 9 il riassunto di ieri. Non solleva."""
    from datetime import datetime
    from html import escape as e
    from zoneinfo import ZoneInfo
    try:
        dev_id = dev() if callable(dev) else dev
        if not dev_id:
            return
        a = await asyncio.to_thread(accessi_ora, c)
        rifiuti = sum(n for k, (n, _ip) in a["esiti"].items() if k not in ("ok", "tester"))   # i GM non tester non sono un attacco
        adesso = datetime.now(ZoneInfo("Europe/Rome"))
        if rifiuti >= SOGLIA_RIFIUTI_ORA and _accessi["avvisato"] != adesso.strftime("%Y%m%d%H"):
            _accessi["avvisato"] = adesso.strftime("%Y%m%d%H")
            righe = [f"🚨 <b>Mini app: {rifiuti} accessi rifiutati nell'ultima ora</b>"]
            righe += [f"• {ESITI.get(k, k)}: {n} da {ip} indirizzi" for k, (n, ip) in a["esiti"].items() if k != "ok"]
            righe += ["Indirizzi: " + ", ".join(f"<code>{e(str(ip))}</code> ({n})" for ip, n in a["peggiori"])]
            righe += ["/blocca IP per rifiutare un indirizzo · /accessi per i dettagli · per spegnerla: <code>sudo tailscale funnel --https=443 off</code>"]
            await app.bot.send_message(chat_id=dev_id, text="\n".join(righe), parse_mode="HTML")
        if adesso.hour >= ORA_RIASSUNTO and _accessi["riassunto"] != adesso.date():
            _accessi["riassunto"] = adesso.date()
            r = await asyncio.to_thread(accessi_ieri, c)
            if not r["esiti"]:
                return
            ok_ = r["esiti"].get("ok", (0, 0, 0))
            righe = [f"📱 <b>Mini app, ieri</b>: {ok_[2]} persone, {ok_[0]} aperture"]
            if r["chi"]:
                righe.append(", ".join(f"{e(str(n or '?'))} ({k})" for n, k in r["chi"]))
            for k in ("firma", "fuori", "limite", "bloccato", "tester"):
                if k in r["esiti"]:
                    n, ip, _u = r["esiti"][k]
                    righe.append(f"⚠️ {ESITI[k]}: {n} da {ip} indirizzi")
            await app.bot.send_message(chat_id=dev_id, text="\n".join(righe), parse_mode="HTML")
    except Exception as err:
        logger.info("Ponte dashboard, accessi: %s", err)


async def _ciclo(app, nome: str, versione: str) -> None:
    c = None
    ultimo_vivo = ultima_pulizia = 0.0
    while True:
        try:
            if c is None or c.closed:
                c = await asyncio.to_thread(_connetti)
                await asyncio.to_thread(all_avvio, c, nome, versione)
                logger.info("Ponte dashboard attivo (coda in PostgreSQL)")
            ora = time.monotonic()
            if ora - ultimo_vivo >= VIVO_OGNI:
                await asyncio.to_thread(vivo, c, nome)
                ultimo_vivo = ora
            if nome == "main" and ora - ultima_pulizia >= PULIZIA_OGNI:
                ultima_pulizia = ora
                r = await asyncio.to_thread(pulisci, c)
                if any(r.values()):
                    logger.info("Ponte dashboard, pulizia: %s", r)
                # v9.4.12: gli avvisi degli accessi li manda il bot «Quasi Fanta» (fantabasket-quasifanta), non più il principale
            richiesta = await asyncio.to_thread(scadi_e_prendi, c, nome)
            if richiesta:
                motivo = await asyncio.to_thread(firma_ok, c, richiesta)
                if motivo:                              # v9.4.14: mini app senza la firma giusta di chi agisce: no
                    logger.warning("Ponte dashboard: richiesta %s rifiutata (%s)", richiesta["id"], motivo)
                    await asyncio.to_thread(chiudi, c, richiesta["id"], {"errore": f"Rifiutata: {motivo}"})
                    continue
            if richiesta and richiesta.get("tipo") == "inoltra":
                risultato = await inoltra(app, c, richiesta)
                await asyncio.to_thread(chiudi, c, richiesta["id"], risultato)
                continue
            if richiesta:
                azione = richiesta.get("tipo") == "azione"
                prima = None if azione else await asyncio.to_thread(ultimo_registro, c)
                risultato = await esegui(app, richiesta, nome)
                await asyncio.to_thread(chiudi, c, richiesta["id"], risultato)
                if not azione:
                    righe = await asyncio.to_thread(registro_dopo, c, prima)
                    await scrivi_log(app, nome, richiesta, risultato, righe)
                continue                                    # magari ce n'è un'altra: subito
            await asyncio.sleep(OGNI)
        except asyncio.CancelledError:
            break
        except psycopg2.errors.UndefinedTable:
            logger.info("Ponte dashboard: la coda non c'è ancora (fantabasket-dashboard/coda.sql), riprovo tra un minuto")
            try:                                        # v9.4.0: al giro dopo si rifà anche l'avvio (elenco dei comandi)
                if c is not None:
                    c.close()
            except Exception:
                pass
            c = None
            await asyncio.sleep(60)
        except Exception as e:
            logger.warning("Ponte dashboard: %s (riprovo tra 10 secondi)", e)
            try:
                if c is not None:
                    c.close()
            except Exception:
                pass
            c = None
            await asyncio.sleep(10)


async def avvia(app, nome: str, versione: str = "", azioni: dict | None = None, canale_log=None,
                scrive: dict | None = None, dev=None) -> bool:
    """Da chiamare nel post_init del bot: il ciclo della coda gira da solo (un errore non ferma mai il bot).
    `azioni`: l'elenco chiuso delle azioni che il bot accetta (nome → funzione(dati, utente)).
    `canale_log`: funzione che dà il canale log del bot; `scrive`: i comandi e i prefissi dei bottoni che cambiano
    qualcosa (v9.4.0: quelle richieste lasciano una riga sul canale, con da dove arrivano)."""
    _azioni[nome] = dict(azioni or {})
    _canali[nome] = canale_log
    _dev[nome] = dev
    if scrive is None:
        from shared.scrive_dashboard import SCRIVE
        scrive = SCRIVE.get(nome) or {}
    _scrive[nome] = {"comandi": set(scrive.get("comandi") or ()), "bottoni": tuple(scrive.get("bottoni") or ())}
    if nome in _attivi:
        return True
    app.add_error_handler(_errore_in_cattura)
    _attivi[nome] = asyncio.get_running_loop().create_task(_ciclo(app, nome, versione), name="ponte_dashboard")
    return True
