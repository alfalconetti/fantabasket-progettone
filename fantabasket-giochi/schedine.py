"""
🎟 Fantaschedine (v8.13.0, Luca 11/12; mockup approvato): scommesse coi fantasoldi sulle partite del fanta e
sull'over/under dei fantapunti dei giocatori. Le quote e gli esiti li fa loucabot (fantabasket-loucabot/quote.py:
lega_quote, lega_quote_giocatori, lega_quote_stato); qui i saldi, le schedine e i pagamenti, nelle tabelle
giochi_fs_*. Numeri in shared/schedine_regole.py (chiavi «schedine.*» di giochi.json), regole decise nel MIGRATION
(«Da fare», Fantaschedine), quote e affidabilità in docs/fantaschedine.md. Niente soldi veri, niente premi.

- **Chi**: i GM (per persona: due GM della stessa squadra hanno due saldi) e gli ospiti di QF Games. In privato.
- **Fantasoldi**: 200 a inizio regular season e 200 a ogni GM e ospite il 1° e il 15 del mese alle 10:20 (v8.27.0,
  Luca 15/12: prima 100 al mese; `ricarica_tutti`, e al primo uso per chi non l'ha ancora avuta: una sola volta per
  mezzo mese, chiave unica); si gioca solo in regular season; ogni stagione riparte da zero. Saldo = somma dei
  movimenti (giochi_fs_movimenti: ricarica, puntata, vincita, rimborso, annullo, correzione).
- **Regole** (`controlla`): niente sulla propria partita, tranne i giocatori dell'avversario; mai una partita insieme
  ai suoi giocatori; al massimo 2 giocatori della stessa partita fanta e 1 della stessa partita NBA; fino a 8 eventi;
  puntata intera da 1 a 50 o al 25% del saldo (v8.14.0); chiuso mentre si gioca una partita NBA. Alla giocata le quote si rileggono: se sono
  cambiate si mostrano e si conferma di nuovo.
- **Annullare**: entro 5 minuti, a mercato aperto (`annulla`).
- **Pagamenti** (`paga`, job ogni 5 minuti): un evento è vinto, perso o rimborsato quando loucabot lo decide (giocatori
  e partite alla convalida della giornata, v8.14.0); la schedina è persa appena un evento è perso, si paga quando sono
  decisi tutti (gli eventi rimborsati valgono 1; tutti rimborsati = puntata restituita). Un esito che cambia dopo
  (esito_versione) rifà il conto: la differenza va nel saldo (anche sotto zero) con un messaggio a chi gioca.
- **Nel gruppo della lega** (globals.gruppo_lega_id): ogni mattina alle orari.quote_gruppo il messaggio delle quote
  delle partite (lo stesso, modificato, per tutta la giornata) e il .md dei giocatori delle notti che mancano; un messaggio per
  ogni schedina vincente con almeno 2 eventi, quando si paga.
- **Classifiche**: della stagione e storica sul guadagno (vinto − puntato, le ricariche non contano); il banco
  (puntato, pagato, guadagno per mercato).
Bottoni fs:…; comandi /fantaschedine, /puntata N, /classifica_schedine, /banco_schedine.
"""
import asyncio
import hashlib
import html
import io
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
from telegram.ext import CallbackQueryHandler, CommandHandler

import config
import db
from shared import schedine_regole as SR

logger = logging.getLogger(__name__)
e = lambda x: html.escape(str(x), quote=False)
ROMA = ZoneInfo("Europe/Rome")
FASI = ("regular-season-fa", "regular-season-deadline")
FINITE = ("STATUS_FINAL", "STATUS_POSTPONED", "STATUS_CANCELED")
PUNTATE = (1, 5, 10, 20, 50)
GIOCATORI_PAGINA = 6


def migra() -> None:
    import impostazioni
    impostazioni.alla_modifica(SR.ricarica_cache)     # /dev_giochi_imposta schedine.*: vale subito
    db.q("""CREATE TABLE IF NOT EXISTS giochi_fs_movimenti (
            id          BIGSERIAL PRIMARY KEY,
            stagione    TEXT NOT NULL,
            uid         BIGINT NOT NULL,
            tipo        TEXT NOT NULL,             -- ricarica / puntata / vincita / rimborso / annullo / correzione
            importo     NUMERIC(10,2) NOT NULL,
            schedina_id INT,
            chiave      TEXT UNIQUE,               -- ricarica:STAGIONE:AAAA-MM[-15]:UID (una per mezzo mese)
            quando      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            nota        TEXT)""")
    db.q("CREATE INDEX IF NOT EXISTS idx_giochi_fs_mov ON giochi_fs_movimenti (stagione, uid)")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_fs_schedine (
            id          SERIAL PRIMARY KEY,
            stagione    TEXT NOT NULL,
            uid         BIGINT NOT NULL,
            team_id     TEXT,
            puntata     NUMERIC(8,2) NOT NULL,
            quota       NUMERIC(10,2) NOT NULL,    -- quella giocata (prodotto delle quote)
            eventi      INT NOT NULL,
            stato       TEXT NOT NULL DEFAULT 'aperta',   -- aperta / vinta / persa / rimborsata / annullata
            creata      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            decisa      TIMESTAMPTZ,
            vincita     NUMERIC(10,2) NOT NULL DEFAULT 0, -- quanto è stato pagato finora
            annunciata  BOOLEAN NOT NULL DEFAULT FALSE)""")
    db.q("CREATE INDEX IF NOT EXISTS idx_giochi_fs_sch ON giochi_fs_schedine (stagione, uid)")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_fs_eventi (
            id          SERIAL PRIMARY KEY,
            schedina_id INT NOT NULL REFERENCES giochi_fs_schedine(id),
            tipo        TEXT NOT NULL,             -- partita / giocatore
            rif         INT NOT NULL,              -- lega_quote.id / lega_quote_giocatori.id
            scelta      TEXT NOT NULL,             -- casa / trasferta / over / under
            quota       NUMERIC(7,2) NOT NULL,
            linea       NUMERIC(6,1),
            descr       TEXT,
            esito       TEXT,                      -- vinto / perso / rimborso (l'ultimo visto)
            versione    INT NOT NULL DEFAULT 0)    -- esito_versione di loucabot quando l'ha visto""")
    db.q("CREATE INDEX IF NOT EXISTS idx_giochi_fs_ev ON giochi_fs_eventi (schedina_id)")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_fs_bozze (
            uid        BIGINT PRIMARY KEY,
            eventi     JSONB NOT NULL DEFAULT '[]',
            puntata    INT NOT NULL DEFAULT 10,
            aggiornata TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_fs_messaggi (
            chiave     TEXT PRIMARY KEY,           -- quote_partite / md:NOTTE
            chat_id    BIGINT,
            msg_id     BIGINT,
            valore     TEXT,
            aggiornato TIMESTAMPTZ NOT NULL DEFAULT NOW())""")


def _ora() -> datetime:
    return datetime.now(timezone.utc)


def _q(x) -> str:
    return f"{float(x):.2f}".replace(".", ",")


def _fs(x) -> str:
    v = float(x)
    return (f"{v:.0f}" if v == int(v) else f"{v:.2f}".replace(".", ","))


def attivo() -> bool:
    return str(config.globali().get("fase", "")) in FASI


def chi(uid) -> dict | None:
    """{uid, team_id, nome}: i GM e gli ospiti di QF Games (e il dev); se no None."""
    t = config.squadra_del_gm(uid)
    if t:
        return {"uid": int(uid), "team_id": t["id"], "ospite": bool(t.get("ospite"))}
    if config.is_dev(uid):
        return {"uid": int(uid), "team_id": None, "ospite": False}
    return None


# ── fantasoldi ──────────────────────────────────────────────────────────────────

def periodo_ricarica(ora: datetime | None = None) -> tuple[str, str]:
    """Il mezzo mese della ricarica (v8.27.0): dal 1° alle 10:20 al 15 alle 10:20 «AAAA-MM» (la chiave di prima, così
    chi ha già avuto quella del mese non la riprende), dal 15 alle 10:20 al 1° dopo alle 10:20 «AAAA-MM-15».
    → (pezzo della chiave, come si legge)."""
    from shared import regole
    r = (ora or _ora()).astimezone(ROMA)
    alle = regole.orario("ricarica_giochi")
    prima = (r.hour, r.minute) < (alle.hour, alle.minute)
    if r.day > 15 or (r.day == 15 and not prima):
        return f"{r:%Y-%m}-15", f"del 15/{r:%m}"
    if r.day == 1 and prima:                           # prima delle 10:20 del 1° vale ancora quella del 15 prima
        p = (r.replace(day=1) - timedelta(days=1))
        return f"{p:%Y-%m}-15", f"del 15/{p:%m}"
    return f"{r:%Y-%m}", f"dell'1/{r:%m}"


def ricarica(uid: int, ora: datetime | None = None) -> float:
    """La ricarica del mezzo mese, se non l'ha ancora avuta (in regular season). → quanto aggiunto (0 se già data)."""
    if not attivo():
        return 0.0
    s = config.stagione()
    k, leggi = periodo_ricarica(ora)
    v = float(SR.valore("schedine.ricarica"))
    r = db.q("""INSERT INTO giochi_fs_movimenti (stagione, uid, tipo, importo, chiave, nota)
                VALUES (%s, %s, 'ricarica', %s, %s, %s) ON CONFLICT (chiave) DO NOTHING RETURNING id""",
             (s, uid, v, f"ricarica:{s}:{k}:{uid}", f"ricarica {leggi}"), one=True)
    return v if r else 0.0


def ricarica_tutti(ora: datetime | None = None) -> int:
    """v8.27.0 (Luca 15/12: «la ricarica a ogni GM»): la ricarica del mezzo mese a tutti i GM e gli ospiti, anche a
    chi non apre i giochi. → a quanti è arrivata adesso."""
    if not attivo():
        return 0
    n = 0
    for t in config.squadre_e_ospiti():
        for u in t.get("gm_ids", []):
            n += 1 if ricarica(int(u), ora) else 0
    return n


async def job_ricarica(context) -> None:
    """Ogni giorno alle 10:20 e all'avvio: il 1° e il 15 dà la ricarica a tutti; gli altri giorni (e all'avvio)
    recupera chi non l'ha avuta (un GM nuovo, il bot fermo alle 10:20). Una sola per mezzo mese: chiave unica."""
    try:
        n = await asyncio.to_thread(ricarica_tutti)
        if n:
            logger.info("Fantaschedine: ricarica a %s persone", n)
    except Exception as err:
        logger.warning("Fantaschedine, ricarica: %s", err)


def saldo(uid: int, s: str | None = None) -> float:
    r = db.q("SELECT COALESCE(SUM(importo), 0) AS v FROM giochi_fs_movimenti WHERE stagione = %s AND uid = %s",
             (s or config.stagione(), uid), one=True)
    return round(float(r["v"]), 2)


def _movimento(uid, tipo, importo, schedina_id=None, nota=None, s=None) -> None:
    db.q("""INSERT INTO giochi_fs_movimenti (stagione, uid, tipo, importo, schedina_id, nota) VALUES (%s, %s, %s, %s, %s, %s)""",
         (s or config.stagione(), uid, tipo, round(float(importo), 2), schedina_id, nota))


# ── mercati ─────────────────────────────────────────────────────────────────────

def _c_e(t: str) -> bool:
    return bool(db.q("SELECT to_regclass(%s) AS t", (t,), one=True)["t"])


def aperto(ora: datetime | None = None) -> tuple[bool, str]:
    """Come quote.aperto di loucabot, riletto qui (il suo stato può avere 5 minuti): chiuso fuori dalla regular
    season e mentre si gioca una partita NBA."""
    ora = ora or _ora()
    if not attivo():
        return False, "le Fantaschedine si giocano in regular season"
    if not _c_e("lega_quote"):
        return False, "le quote non ci sono ancora"
    r = db.q("""SELECT COUNT(*) AS n FROM nba_partite WHERE inizio <= %s AND inizio > %s AND stato <> ALL(%s)""",
             (ora, ora - timedelta(hours=8), list(FINITE)), one=True)
    if r and r["n"]:
        return False, "si stanno giocando partite NBA: si riapre a fine notte"
    ch = chiusura()                                    # v8.21.0: si gioca fino alla prima palla a due della giornata
    if ch and ch <= ora:
        return False, "la giornata è iniziata: si riapre con la prossima, dopo la convalida"
    st = db.q("SELECT valore FROM lega_quote_stato WHERE chiave = 'aperto'", one=True)
    if st and st["valore"] == "0":
        m = db.q("SELECT valore FROM lega_quote_stato WHERE chiave = 'motivo'", one=True)
        return False, (m or {}).get("valore") or "quote ferme"
    return True, ""


def chiusura():
    """Quando chiude la giornata su cui si gioca (lega_quote_stato «chiude», v8.21.0), o None."""
    if not _c_e("lega_quote_stato"):
        return None
    r = db.q("SELECT valore FROM lega_quote_stato WHERE chiave = 'chiude'", one=True)
    try:
        return datetime.fromisoformat(r["valore"]) if r and r["valore"] else None
    except ValueError:
        return None


def testo_chiusura() -> str | None:
    """«⏳ Si gioca fino a sab 12/12 alle 01:00», se è aperto."""
    ch = chiusura()
    if not ch or ch <= _ora():
        return None
    t = ch.astimezone(ROMA)
    return f"⏳ Si gioca fino a <b>{GIORNI[t.weekday()]} {t:%d/%m} alle {t:%H:%M}</b> (prima palla a due della giornata)"


def partite() -> list[dict]:
    if not _c_e("lega_quote"):
        return []
    return db.q("SELECT * FROM lega_quote WHERE stagione = %s AND attivo ORDER BY id", (config.stagione(),), many=True) or []


def giocatori() -> list[dict]:
    if not _c_e("lega_quote_giocatori"):
        return []
    return db.q("""SELECT * FROM lega_quote_giocatori WHERE stagione = %s AND attivo ORDER BY notte, casa, team_id, xfp DESC""",
                (config.stagione(),), many=True) or []


def mercato(tipo: str, rif: int) -> dict | None:
    t = "lega_quote" if tipo == "partita" else "lega_quote_giocatori"
    return db.q(f"SELECT * FROM {t} WHERE id = %s", (rif,), one=True)


def quota_di(m: dict, tipo: str, scelta: str) -> float:
    k = {"casa": "q_casa", "trasferta": "q_trasferta", "over": "q_over", "under": "q_under"}[scelta]
    return float(m[k])


def _linea(m: dict) -> str:
    return str(float(m["linea"])).replace(".", ",")


def descr(m: dict, tipo: str, scelta: str) -> str:
    """Una riga per l'evento (salvata nella schedina: Le mie, avvisi, gruppo). v8.13.1: senza ripetere la squadra."""
    if tipo == "partita":
        c, t = config.nome(m["casa"]), config.nome(m["trasferta"])
        return f"vince {c} (in casa con {t})" if scelta == "casa" else f"vince {t} (in trasferta con {c})"
    return f"{m['nome']} ({config.nome(m['team_id'])}) {scelta} {_linea(m)}, notte del {m['notte']:%d/%m}"


def descr2(m: dict, tipo: str, scelta: str) -> tuple[str, str]:
    """(evento, scelta) per la schedina in due righe (v8.13.1, Luca 11/12)."""
    if tipo == "partita":
        c, t = config.nome(m["casa"]), config.nome(m["trasferta"])
        return f"{c} – {t}", f"vince {c if scelta == 'casa' else t}"
    n = m["notte"]
    return f"{m['nome']} ({config.nome(m['team_id'])})", f"{scelta} {_linea(m)} FP la notte del {GIORNI[n.weekday()]} {n:%d/%m}"


# ── regole ──────────────────────────────────────────────────────────────────────

def controlla(eventi: list[dict], io: dict, cache: dict | None = None) -> str | None:
    """Il motivo per cui la schedina non va, o None. eventi: [{tipo, rif, scelta}]; io: chi(); cache: {(tipo, rif):
    mercato} per non rileggere gli stessi mercati (i lucchetti dei bottoni, v8.13.1)."""
    if len(eventi) > int(SR.valore("schedine.max_eventi")):
        return f"al massimo {int(SR.valore('schedine.max_eventi'))} eventi in una schedina"
    mie = io.get("team_id")
    partite_in, per_partita, per_nba = set(), {}, {}
    mercati = []
    for ev in eventi:
        k = (ev["tipo"], ev["rif"])
        if cache is not None and k in cache:
            m = cache[k]
        else:
            m = mercato(*k)
            if cache is not None:
                cache[k] = m
        if not m or not m["attivo"]:
            return "un evento non è più in gioco: toglilo"
        mercati.append((ev, m))
        if ev["tipo"] == "partita":
            if mie and mie in (m["casa"], m["trasferta"]):
                return "sulla tua partita non si scommette (solo sui giocatori dell'avversario)"
            partite_in.add((m["casa"], m["trasferta"]))
    for ev, m in mercati:
        if ev["tipo"] != "giocatore":
            continue
        if mie and m["team_id"] == mie:
            return "sui tuoi giocatori non si scommette"
        sfida = (m["casa"], m["trasferta"])
        if sfida in partite_in:
            return "una partita e i suoi giocatori non vanno nella stessa schedina"
        per_partita[sfida] = per_partita.get(sfida, 0) + 1
        if per_partita[sfida] > int(SR.valore("schedine.max_giocatori_partita")):
            return f"al massimo {int(SR.valore('schedine.max_giocatori_partita'))} giocatori della stessa partita del fanta"
        per_nba[m["nba_partita"]] = per_nba.get(m["nba_partita"], 0) + 1
        if per_nba[m["nba_partita"]] > int(SR.valore("schedine.max_giocatori_nba")):
            return f"al massimo {int(SR.valore('schedine.max_giocatori_nba'))} giocatore della stessa partita NBA"
    return None


def bozza(uid: int) -> dict:
    r = db.q("SELECT * FROM giochi_fs_bozze WHERE uid = %s", (uid,), one=True)
    if not r:
        return {"eventi": [], "puntata": 10}
    ev = r["eventi"] if isinstance(r["eventi"], list) else json.loads(r["eventi"])
    return {"eventi": ev, "puntata": int(r["puntata"])}


def _salva_bozza(uid: int, b: dict) -> None:
    db.q("""INSERT INTO giochi_fs_bozze (uid, eventi, puntata, aggiornata) VALUES (%s, %s, %s, NOW())
            ON CONFLICT (uid) DO UPDATE SET eventi = EXCLUDED.eventi, puntata = EXCLUDED.puntata, aggiornata = NOW()""",
         (uid, json.dumps(b["eventi"]), int(b["puntata"])))


def aggiungi(uid: int, tipo: str, rif: int, scelta: str) -> str | None:
    """Aggiunge (o cambia la scelta di) un evento. → il motivo se non si può, o None."""
    io = chi(uid)
    if not io:
        return "le Fantaschedine sono per i GM della lega e gli ospiti"
    ok, motivo = aperto()
    if not ok:
        return motivo
    m = mercato(tipo, rif)
    if not m or not m["attivo"]:
        return "questo evento non è più in gioco"
    b = bozza(uid)
    ev = [x for x in b["eventi"] if not (x["tipo"] == tipo and x["rif"] == rif)]
    ev.append({"tipo": tipo, "rif": rif, "scelta": scelta, "quota": quota_di(m, tipo, scelta)})
    err = controlla(ev, io)
    if err:
        return err
    b["eventi"] = ev
    _salva_bozza(uid, b)
    return None


def tocca(uid: int, tipo: str, rif: int, scelta: str) -> tuple[str | None, str]:
    """Un tocco su una quota (v8.13.1): la scelta già in schedina esce, un'altra la mette o la cambia.
    → (motivo se non si può, «tolto»/«messo»)."""
    b = bozza(uid)
    for i, x in enumerate(b["eventi"]):
        if x["tipo"] == tipo and x["rif"] == rif and x["scelta"] == scelta:
            togli(uid, i)
            return None, "tolto"
    return aggiungi(uid, tipo, rif, scelta), "messo"


LETTERE = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GIORNI = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")


class _Bottoni:
    """Stato dei bottoni delle quote per un GM (v8.13.1, Luca 11/12): ✅ con la lettera se la scelta è in schedina,
    🔒 se le regole non la fanno entrare (il motivo arriva nell'avviso al tocco)."""

    def __init__(self, uid: int):
        self.io = chi(uid) or {}
        self.eventi = bozza(uid)["eventi"]
        self.cache: dict = {}
        self.dentro = {(x["tipo"], x["rif"]): (LETTERE[i], x["scelta"]) for i, x in enumerate(self.eventi)}

    def stato(self, tipo: str, m: dict, scelta: str) -> tuple[str, str]:
        """(«on» + lettera, «lock», o «»)."""
        k = (tipo, m["id"])
        self.cache.setdefault(k, m)
        d = self.dentro.get(k)
        if d and d[1] == scelta:
            return "on", d[0]
        if not self.io:
            return "", ""
        prova = [x for x in self.eventi if (x["tipo"], x["rif"]) != k] + [{"tipo": tipo, "rif": m["id"], "scelta": scelta}]
        return ("lock", "") if controlla(prova, self.io, self.cache) else ("", "")

    def etichetta(self, tipo: str, m: dict, scelta: str, testo: str) -> str:
        st, lettera = self.stato(tipo, m, scelta)
        return f"✅ {lettera} · {testo}" if st == "on" else (f"🔒 {testo}" if st == "lock" else testo)

    def riepilogo(self) -> str:
        n = len(self.eventi)
        if not n:
            return "🎟 Schedina"
        return f"🎟 Schedina · {n} {'evento' if n == 1 else 'eventi'} · {_q(quota_totale(self.eventi))}"


def togli(uid: int, i: int) -> None:
    b = bozza(uid)
    if 0 <= i < len(b["eventi"]):
        b["eventi"].pop(i)
        _salva_bozza(uid, b)


def svuota(uid: int) -> None:
    db.q("DELETE FROM giochi_fs_bozze WHERE uid = %s", (uid,))


def max_puntata(uid: int) -> int:
    """v8.14.0 (Luca 11/12): il più alto tra schedine.max_puntata (50) e il 25% del proprio saldo."""
    return max(int(SR.valore("schedine.max_puntata")), int(saldo(uid) * float(SR.valore("schedine.max_puntata_saldo"))))


def imposta_puntata(uid: int, v: int) -> str | None:
    mx = max_puntata(uid)
    if v < 1 or v > mx:
        return f"la puntata va da 1 a {mx}"
    b = bozza(uid)
    b["puntata"] = int(v)
    _salva_bozza(uid, b)
    return None


def quota_totale(eventi: list[dict]) -> float:
    q = 1.0
    for x in eventi:
        q *= float(x["quota"])
    return round(q, 2)


def gioca(uid: int, conferma: bool = False) -> dict:
    """→ {ok, motivo} o {ok: False, cambiate: [...]} (quote cambiate: si conferma di nuovo) o {ok: True, id}."""
    io = chi(uid)
    if not io:
        return {"ok": False, "motivo": "le Fantaschedine sono per i GM della lega e gli ospiti"}
    ok, motivo = aperto()
    if not ok:
        return {"ok": False, "motivo": motivo}
    b = bozza(uid)
    if not b["eventi"]:
        return {"ok": False, "motivo": "la schedina è vuota"}
    err = controlla(b["eventi"], io)
    if err:
        return {"ok": False, "motivo": err}
    cambiate = []
    for x in b["eventi"]:
        m = mercato(x["tipo"], x["rif"])
        nuova = quota_di(m, x["tipo"], x["scelta"])
        if abs(nuova - float(x["quota"])) > 1e-9:
            cambiate.append((descr(m, x["tipo"], x["scelta"]), float(x["quota"]), nuova))
            x["quota"] = nuova
    if cambiate:
        _salva_bozza(uid, b)
        return {"ok": False, "cambiate": cambiate}
    p = int(b["puntata"])
    ricarica(uid)
    mx = max_puntata(uid)
    if p < 1 or p > mx:
        return {"ok": False, "motivo": f"la puntata va da 1 a {mx}"}
    ricarica(uid)
    if saldo(uid) < p:
        return {"ok": False, "motivo": f"saldo insufficiente ({_fs(saldo(uid))} fantasoldi)"}
    s = config.stagione()
    qt = quota_totale(b["eventi"])
    sid = db.q("""INSERT INTO giochi_fs_schedine (stagione, uid, team_id, puntata, quota, eventi)
                  VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""", (s, uid, io["team_id"], p, qt, len(b["eventi"])), one=True)["id"]
    for x in b["eventi"]:
        m = mercato(x["tipo"], x["rif"])
        db.q("""INSERT INTO giochi_fs_eventi (schedina_id, tipo, rif, scelta, quota, linea, descr)
                VALUES (%s, %s, %s, %s, %s, %s, %s)""",
             (sid, x["tipo"], x["rif"], x["scelta"], x["quota"], m.get("linea"), descr(m, x["tipo"], x["scelta"])))
    _movimento(uid, "puntata", -p, sid, s=s)
    svuota(uid)
    return {"ok": True, "id": sid, "quota": qt, "puntata": p}


def annulla(uid: int, sid: int, ora: datetime | None = None) -> str | None:
    ora = ora or _ora()
    s = db.q("SELECT * FROM giochi_fs_schedine WHERE id = %s AND uid = %s", (sid, uid), one=True)
    if not s or s["stato"] != "aperta":
        return "questa schedina non si può più annullare"
    if ora - s["creata"] > timedelta(minutes=int(SR.valore("schedine.annulla_minuti"))):
        return f"si annulla solo nei primi {int(SR.valore('schedine.annulla_minuti'))} minuti"
    ok, motivo = aperto(ora)
    if not ok:
        return motivo
    db.q("UPDATE giochi_fs_schedine SET stato = 'annullata', decisa = NOW() WHERE id = %s", (sid,))
    _movimento(uid, "annullo", s["puntata"], sid, s=s["stagione"])
    return None


# ── pagamenti ───────────────────────────────────────────────────────────────────

def esito_evento(ev: dict, provvisorio: bool = False) -> tuple[str | None, int]:
    """(vinto/perso/rimborso o None, esito_versione del mercato)."""
    m = mercato(ev["tipo"], ev["rif"])
    if not m:
        return None, 0
    es = m["esito"] if not provvisorio or m.get("esito") else (m.get("esito_provv") if ev["tipo"] == "giocatore" else None)
    if es is None:
        return None, int(m["esito_versione"])
    if es == "rimborso":
        return "rimborso", int(m["esito_versione"])
    return ("vinto" if es == ev["scelta"] else "perso"), int(m["esito_versione"])


def conto(sid: int) -> dict:
    """{stato, vincita, eventi: [(ev, esito)]} di adesso (solo esiti definitivi)."""
    evs = db.q("SELECT * FROM giochi_fs_eventi WHERE schedina_id = %s ORDER BY id", (sid,), many=True) or []
    s = db.q("SELECT * FROM giochi_fs_schedine WHERE id = %s", (sid,), one=True)
    esiti = [(ev, *esito_evento(ev)) for ev in evs]
    if any(x == "perso" for _, x, _v in esiti):
        stato, vincita = "persa", 0.0
    elif any(x is None for _, x, _v in esiti):
        stato, vincita = "aperta", 0.0
    elif all(x == "rimborso" for _, x, _v in esiti):
        stato, vincita = "rimborsata", float(s["puntata"])
    else:
        q = 1.0
        for ev, x, _v in esiti:
            if x == "vinto":
                q *= float(ev["quota"])
        stato, vincita = "vinta", round(float(s["puntata"]) * q, 2)
    return {"stato": stato, "vincita": vincita, "eventi": esiti}


def paga() -> list[dict]:
    """Decide e paga le schedine aperte e rifà quelle con un esito cambiato. → [{id, uid, prima, dopo, diff,
    stato, annuncio}] per i messaggi."""
    if not _c_e("lega_quote") or not _c_e("lega_quote_giocatori"):
        return []
    righe = db.q("""SELECT DISTINCT s.id FROM giochi_fs_schedine s JOIN giochi_fs_eventi e ON e.schedina_id = s.id
                    LEFT JOIN lega_quote q ON e.tipo = 'partita' AND q.id = e.rif
                    LEFT JOIN lega_quote_giocatori g ON e.tipo = 'giocatore' AND g.id = e.rif
                    WHERE s.stato <> 'annullata'
                      AND (s.stato = 'aperta' OR COALESCE(q.esito_versione, g.esito_versione, 0) <> e.versione)""",
                 many=True) or []
    out = []
    for r in righe:
        s = db.q("SELECT * FROM giochi_fs_schedine WHERE id = %s", (r["id"],), one=True)
        c = conto(s["id"])
        for ev, x, v in c["eventi"]:
            db.q("UPDATE giochi_fs_eventi SET esito = %s, versione = %s WHERE id = %s", (x, v, ev["id"]))
        if c["stato"] == "aperta" and s["stato"] == "aperta":
            continue
        diff = round(c["vincita"] - float(s["vincita"]), 2)
        if diff:
            tipo = ("vincita" if c["stato"] == "vinta" else "rimborso") if s["stato"] == "aperta" else "correzione"
            _movimento(s["uid"], tipo, diff, s["id"], s=s["stagione"])
        if c["stato"] != s["stato"] or diff:
            db.q("UPDATE giochi_fs_schedine SET stato = %s, vincita = %s, decisa = NOW() WHERE id = %s",
                 (c["stato"], c["vincita"], s["id"]))
            annuncio = c["stato"] == "vinta" and s["eventi"] >= 2 and not s["annunciata"]
            if annuncio:
                db.q("UPDATE giochi_fs_schedine SET annunciata = TRUE WHERE id = %s", (s["id"],))
            out.append({"id": s["id"], "uid": s["uid"], "team_id": s["team_id"], "prima": s["stato"], "dopo": c["stato"],
                        "diff": diff, "vincita": c["vincita"], "annuncio": annuncio, "eventi": c["eventi"],
                        "puntata": float(s["puntata"]), "quota": float(s["quota"])})
    return out


# ── classifiche e banco ─────────────────────────────────────────────────────────

def classifica(s: str | None = None) -> list[dict]:
    """[{uid, guadagno, giocate, vinte}] della stagione (s) o di sempre (s = None), dal più alto."""
    filtro, par = ("AND s.stagione = %s", (s,)) if s else ("", ())
    righe = db.q(f"""SELECT m.uid, SUM(m.importo) AS guadagno FROM giochi_fs_movimenti m
                     JOIN giochi_fs_schedine s ON s.id = m.schedina_id
                     WHERE m.tipo <> 'ricarica' {filtro} GROUP BY m.uid""", par, many=True) or []
    conta = {r["uid"]: r for r in (db.q(f"""SELECT uid, COUNT(*) AS n, SUM((stato = 'vinta')::int) AS v FROM giochi_fs_schedine s
                                           WHERE stato <> 'annullata' {filtro} GROUP BY uid""", par, many=True) or [])}
    out = [{"uid": r["uid"], "guadagno": round(float(r["guadagno"]), 2), "giocate": int(conta.get(r["uid"], {}).get("n") or 0),
            "vinte": int(conta.get(r["uid"], {}).get("v") or 0)} for r in righe]
    return sorted(out, key=lambda x: -x["guadagno"])


def banco(s: str | None = None) -> dict:
    """{mercato: {schedine, puntato, pagato, banco}} delle schedine decise (stagione s, o di sempre)."""
    filtro, par = ("AND s.stagione = %s", (s,)) if s else ("", ())
    righe = db.q(f"""SELECT CASE WHEN s.eventi > 1 THEN 'multiple'
                                 WHEN EXISTS (SELECT 1 FROM giochi_fs_eventi e WHERE e.schedina_id = s.id AND e.tipo = 'partita')
                                 THEN 'singole partite' ELSE 'singoli giocatori' END AS m,
                            COUNT(*) AS n, SUM(s.puntata) AS p, SUM(s.vincita) AS v
                     FROM giochi_fs_schedine s WHERE s.stato IN ('vinta', 'persa', 'rimborsata') {filtro} GROUP BY 1""",
                 par, many=True) or []
    out = {}
    for r in righe:
        p, v = float(r["p"]), float(r["v"])
        out[r["m"]] = {"schedine": int(r["n"]), "puntato": p, "pagato": v, "banco": round(p - v, 2)}
    return out


def schedine_giornata(s: str, g: int) -> list[dict]:
    """Le schedine (non annullate) della stagione s il cui ultimo evento è della giornata g (v8.18.0)."""
    return db.q("""SELECT * FROM (
                     SELECT sc.*, (SELECT MAX(COALESCE(q.giornata, gq.giornata)) FROM giochi_fs_eventi e
                                   LEFT JOIN lega_quote q ON e.tipo = 'partita' AND q.id = e.rif
                                   LEFT JOIN lega_quote_giocatori gq ON e.tipo = 'giocatore' AND gq.id = e.rif
                                   WHERE e.schedina_id = sc.id) AS giornata
                     FROM giochi_fs_schedine sc WHERE sc.stagione = %s AND sc.stato <> 'annullata') x
                   WHERE giornata = %s ORDER BY id""", (s, g), many=True) or []


def giornate_da_riassumere(s: str) -> list[int]:
    """Le giornate con schedine decise, nessuna ancora aperta e il riepilogo non ancora mandato (v8.18.0)."""
    righe = db.q("""SELECT giornata, BOOL_AND(stato <> 'aperta') AS tutte FROM (
                      SELECT sc.stato, (SELECT MAX(COALESCE(q.giornata, gq.giornata)) FROM giochi_fs_eventi e
                                        LEFT JOIN lega_quote q ON e.tipo = 'partita' AND q.id = e.rif
                                        LEFT JOIN lega_quote_giocatori gq ON e.tipo = 'giocatore' AND gq.id = e.rif
                                        WHERE e.schedina_id = sc.id) AS giornata
                      FROM giochi_fs_schedine sc WHERE sc.stagione = %s AND sc.stato <> 'annullata') x
                    WHERE giornata IS NOT NULL GROUP BY giornata ORDER BY giornata""", (s,), many=True) or []
    fatte = {r["chiave"] for r in (db.q("SELECT chiave FROM giochi_fs_messaggi WHERE chiave LIKE %s", (f"fs_riepilogo:{s}:%",),
                                        many=True) or [])}
    return [r["giornata"] for r in righe if r["tutte"] and f"fs_riepilogo:{s}:{r['giornata']}" not in fatte]


def nome(uid, team_id) -> str:
    import persone
    return persone.nome(uid, team_id)


# ── testi ───────────────────────────────────────────────────────────────────────

def testo_quote_partite() -> str:
    pp = partite()
    if not pp:
        return ""
    g = pp[0]["giornata"]
    out = [f"🎟 <b>Fantaschedine · giornata {g}</b>", "<b>Partite</b> (1 casa · 2 trasferta)"]
    for p in pp:
        out.append(f"{e(config.nome(p['casa']))} – {e(config.nome(p['trasferta']))}  ·  <b>1</b> {_q(p['q_casa'])}  "
                   f"<b>2</b> {_q(p['q_trasferta'])}")
    agg = max(p["aggiornato"] for p in pp)
    out.append(f"\n<i>Quote delle {agg.astimezone(ROMA):%H:%M} del {agg.astimezone(ROMA):%d/%m}: cambiano dopo ogni notte, "
               "con gli infortuni e quando un GM cambia il quintetto. Chiuso durante le partite NBA. Si gioca in privato "
               "con QF Games → 🎟 Fantaschedine. Over/under dei giocatori nel file qui sotto.</i>")
    return "\n".join(out)


def md_giocatori() -> tuple[str, str] | None:
    gg = giocatori()
    if not gg:
        return None
    notte = gg[0]["notte"]
    out = [f"# Fantaschedine · over/under dei giocatori · giornata {gg[0]['giornata']}", "",
           "Fantapunti nella notte indicata: over = più della linea, under = meno. Non entra in campo, partita rinviata o "
           "fantapunti uguali alla linea: rimborso. Tutto si paga alla convalida della giornata.", ""]
    per, viste = {}, []
    for x in gg:
        per.setdefault((x["notte"], x["casa"], x["trasferta"]), []).append(x)
    for (n, c, t), xs in per.items():
        if n not in viste:
            viste.append(n)
            out.append(f"# Notte del {GIORNI[n.weekday()]} {n:%d/%m}")
            out.append("")
        out.append(f"## {config.nome(c)} – {config.nome(t)}")
        out.append("")
        out.append("| Giocatore | Squadra | Linea | Over | Under |")
        out.append("|---|---|---|---|---|")
        for x in xs:
            out.append(f"| {x['nome']} | {config.nome(x['team_id'])} | {str(float(x['linea'])).replace('.', ',')} | "
                       f"{_q(x['q_over'])} | {_q(x['q_under'])} |")
        out.append("")
    return notte.isoformat(), "\n".join(out)


# ── grafica (v8.15.0, Luca 11/12, mockup approvato: in Typst come le card) ────────────────────────────────────

TPL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schedina.typ")


def _num(x) -> str:
    return f"{float(x):.2f}".replace(".", ",")


def dati_grafica(sid: int) -> dict | None:
    """I dati di schedina.typ: testata, eventi a lettere (con l'esito, provvisorio o no, e cosa è successo), quota,
    puntata, vincita (possibile se aperta, vera se decisa)."""
    s = db.q("SELECT * FROM giochi_fs_schedine WHERE id = %s", (sid,), one=True)
    if not s:
        return None
    evs = db.q("SELECT * FROM giochi_fs_eventi WHERE schedina_id = %s ORDER BY id", (sid,), many=True) or []
    out, giornate = [], set()
    for i, ev in enumerate(evs):
        m = mercato(ev["tipo"], ev["rif"])
        evento, scelta = descr2(m, ev["tipo"], ev["scelta"]) if m else (ev["descr"], "")
        esito, prov, dett = ev["esito"], False, None
        if m:
            giornate.add(m["giornata"])
            if esito is None and s["stato"] == "aperta":
                x, _v = esito_evento(ev, provvisorio=True)
                if x:
                    esito, prov = x, True
            if ev["tipo"] == "giocatore" and m.get("fp") is not None and esito in ("vinto", "perso"):
                dett = f"ne ha fatti {_num(m['fp'])}"
            elif ev["tipo"] == "giocatore" and esito == "rimborso":
                dett = "non è entrato, o fantapunti uguali alla linea"
            elif ev["tipo"] == "partita" and esito in ("vinto", "perso"):
                r = db.q("""SELECT punti_casa, punti_trasferta FROM lega_risultati WHERE stagione = %s AND giornata = %s
                            AND casa = %s AND trasferta = %s""", (m["stagione"], m["giornata"], m["casa"], m["trasferta"]), one=True)
                if r and r["punti_casa"] is not None:
                    dett = f"{_num(r['punti_casa'])} a {_num(r['punti_trasferta'])}"
        out.append({"lettera": LETTERE[i], "evento": evento, "scelta": scelta, "quota": _q(ev["quota"]), "esito": esito,
                    "provvisorio": prov, "dettaglio": dett})
    deciso = s["stato"] in ("vinta", "persa", "rimborsata")
    possibile = round(float(s["puntata"]) * float(s["quota"]), 2)
    sotto = [nome(s["uid"], s["team_id"])]
    if giornate:
        sotto.append("giornata " + ", ".join(str(g) for g in sorted(giornate)))
    sotto.append(f"{s['creata'].astimezone(ROMA):%d/%m %H:%M}")
    return {"titolo": ("🎉 " if s["stato"] == "vinta" else "🎟 ") + f"Fantaschedina #{sid}", "sotto": " · ".join(sotto),
            "stato": s["stato"], "eventi": out, "quota": _q(s["quota"]), "puntata": _fs(s["puntata"]),
            "vincita": _fs(s["vincita"] if deciso else (0 if s["stato"] == "annullata" else possibile)),
            "etichetta_vincita": "ha preso" if deciso else "vincita possibile"}


def immagine(sid: int) -> bytes | None:
    d = dati_grafica(sid)
    if not d:
        return None
    import typst
    fonts = [x for x in ("/usr/share/fonts",) if os.path.isdir(x)]
    return typst.compile(TPL, root="/", font_paths=fonts, format="png", ppi=220,
                         sys_inputs={"dati": json.dumps(d, ensure_ascii=False, default=str)})


async def manda_immagine(bot, chat_id, sid: int, caption: str | None = None) -> bool:
    """Manda la grafica (compilata fuori dal loop); False se non riesce (chi chiama manda il testo)."""
    import asyncio
    try:
        png = await asyncio.to_thread(immagine, sid)
        if not png:
            return False
        f = io.BytesIO(png)
        f.name = f"fantaschedina_{sid}.png"
        await bot.send_photo(chat_id=chat_id, photo=f, caption=caption, parse_mode="HTML" if caption else None)
        return True
    except Exception as err:
        logger.warning("Fantaschedine, grafica #%s: %s", sid, err)
        return False


def testo_vincita(r: dict) -> str:
    evs = " · ".join(e(ev["descr"]) + (" ↩️" if x == "rimborso" else "") for ev, x, _v in r["eventi"])
    return (f"🎉 <b>Schedina vincente!</b>\n<b>{e(nome(r['uid'], r['team_id']))}</b> ha preso "
            f"{sum(1 for _, x, _v in r['eventi'] if x == 'vinto')} su {len(r['eventi'])}: {evs}\n"
            f"quota <b>{_q(r['quota'])}</b>, puntata {_fs(r['puntata'])} → <b>{_fs(r['vincita'])}</b> fantasoldi")


def menu_testo(uid: int) -> tuple[str, InlineKeyboardMarkup]:
    io = chi(uid)
    if not io:
        return "Le Fantaschedine sono per i GM della lega e gli ospiti.", InlineKeyboardMarkup([])
    nuovi = ricarica(uid)
    ok, motivo = aperto()
    pp = partite()
    b = bozza(uid)
    t = [f"🎟 <b>Fantaschedine</b>" + (f" · giornata {pp[0]['giornata']}" if pp else ""),
         f"Saldo: <b>{_fs(saldo(uid))}</b> fantasoldi" + (f" (+{_fs(nuovi)} di ricarica)" if nuovi else "")]
    if not attivo():
        t.append("<i>Si gioca in regular season.</i>")
    elif not ok:
        t.append(f"<i>Chiuso: {e(motivo)}.</i>")
    elif testo_chiusura():
        t.append(testo_chiusura())
    t.append("<i>Fantasoldi, niente soldi veri. Regole: /guida_schedine</i>")
    kb = [[B("📋 Partite", callback_data="fs:par"), B("🏀 Giocatori", callback_data="fs:gio:0")],
          [B(f"🎟 Schedina ({len(b['eventi'])})", callback_data="fs:sch"), B("🧾 Le mie", callback_data="fs:mie")],
          [B("🏆 Classifica", callback_data="fs:cla:s"), B("🏦 Banco", callback_data="fs:ban")]]
    return "\n".join(t), InlineKeyboardMarkup(kb)


def testo_partite(uid: int) -> tuple[str, InlineKeyboardMarkup]:
    pp = partite()
    if not pp:
        return "Nessuna partita in gioco adesso.", InlineKeyboardMarkup([[B("⬅️ Fantaschedine", callback_data="fs:home")]])
    bt = _Bottoni(uid)
    kb, t = [], ["📋 <b>Partite</b> · tocca una quota per metterla o toglierla", "<i>1 vince la squadra di casa, "
                                                                              "2 quella in trasferta</i>"]
    if testo_chiusura():
        t.append(testo_chiusura())
    for p in pp:
        c, tr = config.nome(p["casa"]), config.nome(p["trasferta"])
        kb.append([B(bt.etichetta("partita", p, "casa", f"1 {c[:14]} {_q(p['q_casa'])}"), callback_data=f"fs:add:p:{p['id']}:c"),
                   B(bt.etichetta("partita", p, "trasferta", f"2 {tr[:14]} {_q(p['q_trasferta'])}"),
                     callback_data=f"fs:add:p:{p['id']}:t")])
    kb.append([B(bt.riepilogo(), callback_data="fs:sch"), B("⬅️", callback_data="fs:home")])
    return "\n".join(t), InlineKeyboardMarkup(kb)


def testo_giocatori(uid: int, pagina: int) -> tuple[str, InlineKeyboardMarkup]:
    """Una pagina per notte e partita del fanta (v8.14.0: tutte le notti della giornata ancora da giocare); in cima
    un bottone per notte che salta alla sua prima pagina."""
    per = {}
    for x in giocatori():
        per.setdefault((x["notte"], x["casa"], x["trasferta"]), []).append(x)
    sfide = list(per)
    if not sfide:
        return "Nessun giocatore in gioco adesso.", InlineKeyboardMarkup([[B("⬅️ Fantaschedine", callback_data="fs:home")]])
    pagina = max(0, min(pagina, len(sfide) - 1))
    n, c, tr = sfide[pagina]
    xs = per[(n, c, tr)]
    t = [f"🏀 <b>Giocatori</b> · 📅 <b>notte di {GIORNI[n.weekday()]} {n:%d/%m}</b>",
         f"{e(config.nome(c))} – {e(config.nome(tr))} ({pagina + 1}/{len(sfide)})",
         "<i>Over/under dei fantapunti in quella notte · si paga alla convalida</i>"]
    if testo_chiusura():
        t.append(testo_chiusura())
    t.append("")
    bt = _Bottoni(uid)
    prime = {}
    for i, k in enumerate(sfide):
        prime.setdefault(k[0], i)
    kb = []
    # v8.15.0 (Luca 11/12: «più visibili i giorni»): sempre in cima, 📍 la notte di questa pagina
    notti = [B(("📍 " if k == n else "📅 ") + f"{GIORNI[k.weekday()]} {k:%d/%m}", callback_data=f"fs:gio:{i}")
             for k, i in prime.items()]
    kb += [notti[j:j + 3] for j in range(0, len(notti), 3)]
    # v8.15.0: i nomi nel testo, numerati; sui bottoni solo numero, over/under e quota (prima il nome tagliava la quota)
    for k, x in enumerate(xs, 1):
        t.append(f"<b>{k}.</b> {e(x['nome'])} ({e(config.nome(x['team_id']))}) · linea <b>{_linea(x)}</b>")
        kb.append([B(bt.etichetta("giocatore", x, "over", f"{k} Over {_q(x['q_over'])}"), callback_data=f"fs:add:g:{x['id']}:o:{pagina}"),
                   B(bt.etichetta("giocatore", x, "under", f"{k} Under {_q(x['q_under'])}"), callback_data=f"fs:add:g:{x['id']}:u:{pagina}")])
    nav = []
    if pagina > 0:
        nav.append(B("◀️", callback_data=f"fs:gio:{pagina - 1}"))
    if pagina < len(sfide) - 1:
        nav.append(B("▶️", callback_data=f"fs:gio:{pagina + 1}"))
    if nav:
        kb.append(nav)
    kb.append([B(bt.riepilogo(), callback_data="fs:sch"), B("⬅️", callback_data="fs:home")])
    return "\n".join(t), InlineKeyboardMarkup(kb)


def testo_schedina(uid: int, avviso: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    b = bozza(uid)
    n = len(b["eventi"])
    t = ["🎟 <b>La tua schedina</b>" + (f" · {n} {'evento' if n == 1 else 'eventi'}" if n else "")]
    if n and testo_chiusura():
        t.append(testo_chiusura())
    if avviso:
        t.append(f"<i>{e(avviso)}</i>")
    kb = []
    if not b["eventi"]:
        t.append("Vuota: aggiungi partite o giocatori.")
    for i, x in enumerate(b["eventi"]):
        m = mercato(x["tipo"], x["rif"])
        evento, scelta = descr2(m, x["tipo"], x["scelta"]) if m else ("—", "non più in gioco")
        t.append(f"{'' if i == 0 else chr(10)}<b>{LETTERE[i]}</b> · {e(evento)}\n      {e(scelta)} · <b>{_q(x['quota'])}</b>")
    togli_b = [B(f"🗑 Togli {LETTERE[i]}", callback_data=f"fs:del:{i}") for i in range(n)]
    kb += [togli_b[j:j + 3] for j in range(0, len(togli_b), 3)]
    if n:
        qt = quota_totale(b["eventi"])
        vinc = _fs(round(qt * b["puntata"], 2))
        t.append(f"\nQuota totale <b>{_q(qt)}</b> · puntata {b['puntata']} → vincita <b>{vinc}</b>")
        t.append(f"Saldo {_fs(saldo(uid))} · puntata da 1 a {max_puntata(uid)} (o /puntata N)")
        mx = max_puntata(uid)
        vv = list(PUNTATE) + ([mx] if mx > PUNTATE[-1] else [])        # v8.14.0: col saldo alto anche il massimo
        kb.append([B(("✅ " if b["puntata"] == v else "💰 ") + str(v), callback_data=f"fs:pun:{v}") for v in vv])
        kb.append([B(f"✅ Gioca {b['puntata']} → {vinc}", callback_data="fs:gioca"), B("🧹 Svuota", callback_data="fs:svu")])
    kb.append([B("📋 Partite", callback_data="fs:par"), B("🏀 Giocatori", callback_data="fs:gio:0"),
               B("⬅️", callback_data="fs:home")])
    return "\n".join(t), InlineKeyboardMarkup(kb)


STATI = {"aperta": "⏳", "vinta": "✅", "persa": "❌", "rimborsata": "↩️", "annullata": "🚫"}
ESITI = {"vinto": "✅", "perso": "❌", "rimborso": "↩️", None: "⏳"}


def testo_mie(uid: int) -> tuple[str, InlineKeyboardMarkup]:
    righe = db.q("SELECT * FROM giochi_fs_schedine WHERE uid = %s AND stagione = %s ORDER BY id DESC LIMIT 10",
                 (uid, config.stagione()), many=True) or []
    t = [f"🧾 <b>Le tue schedine</b> · saldo {_fs(saldo(uid))}"]
    if not righe:
        t.append("Nessuna ancora.")
    for s in righe:
        evs = db.q("SELECT * FROM giochi_fs_eventi WHERE schedina_id = %s ORDER BY id", (s["id"],), many=True) or []
        riga = f"\n{STATI[s['stato']]} <b>#{s['id']}</b> · {_fs(s['puntata'])} a {_q(s['quota'])}"
        if s["stato"] in ("vinta", "rimborsata"):
            riga += f" → <b>{_fs(s['vincita'])}</b>"
        t.append(riga)
        for ev in evs:
            prov = ""
            if s["stato"] == "aperta" and ev["esito"] is None:
                x, _v = esito_evento(ev, provvisorio=True)
                if x:
                    prov = f" ({ESITI[x]} provvisorio: si paga alla convalida della giornata)"
            t.append(f"  {ESITI[ev['esito']]} {e(ev['descr'])} · {_q(ev['quota'])}{prov}")
    kb = []
    recenti = [s for s in righe if s["stato"] == "aperta"
               and _ora() - s["creata"] <= timedelta(minutes=int(SR.valore("schedine.annulla_minuti")))]
    for s in recenti:
        kb.append([B(f"↩️ Annulla #{s['id']}", callback_data=f"fs:ann:{s['id']}")])
    img = [B(f"🖼 #{s['id']}", callback_data=f"fs:img:{s['id']}") for s in righe if s["stato"] != "annullata"][:8]
    kb += [img[j:j + 4] for j in range(0, len(img), 4)]
    kb.append([B("⬅️ Fantaschedine", callback_data="fs:home")])
    return "\n".join(t), InlineKeyboardMarkup(kb)


def testo_classifica(storica: bool = False) -> tuple[str, InlineKeyboardMarkup]:
    r = classifica(None if storica else config.stagione())
    t = ["🏆 <b>Fantaschedine · " + ("di sempre" if storica else f"stagione {config.stagione()}") + "</b>",
         "<i>Guadagno = vinto − puntato (le ricariche non contano)</i>"]
    if not r:
        t.append("Nessuno ancora.")
    for i, x in enumerate(r[:30], 1):
        tid = (db.q("SELECT team_id FROM giochi_fs_schedine WHERE uid = %s ORDER BY id DESC LIMIT 1", (x["uid"],), one=True)
               or {}).get("team_id")
        g = f"{x['guadagno']:+.2f}".replace(".", ",")
        t.append(f"{i}. {e(nome(x['uid'], tid))} · <b>{g}</b> · vinte {x['vinte']}/{x['giocate']}")
    kb = [[B("📅 Stagione" if storica else "🏛 Di sempre", callback_data="fs:cla:" + ("s" if storica else "t")),
           B("🖼 Immagine", callback_data="fs:gcl:" + ("t" if storica else "s"))], [B("⬅️ Fantaschedine", callback_data="fs:home")]]
    return "\n".join(t), InlineKeyboardMarkup(kb)


def testo_banco() -> tuple[str, InlineKeyboardMarkup]:
    t = ["🏦 <b>Il banco delle Fantaschedine</b>",
         "<i>Quanto è stato puntato e pagato sulle schedine decise. Il banco guadagna circa il margine (5% sulle partite "
         "alla pari, meno sulle favorite e di più sulle sorprese, 9% sui giocatori, di più sulle multiple): se perde, "
         "qualcuno ha capito qualcosa o il modello sbaglia.</i>"]
    for titolo, s in ((f"Stagione {config.stagione()}", config.stagione()), ("Di sempre", None)):
        b = banco(s)
        t.append(f"\n<b>{titolo}</b>")
        if not b:
            t.append("niente ancora")
            continue
        tp = tv = 0.0
        for nome_m in ("singole partite", "singoli giocatori", "multiple"):
            x = b.get(nome_m)
            if x:
                tp += x["puntato"]
                tv += x["pagato"]
                t.append(f"{nome_m}: {x['schedine']} · puntati {_fs(x['puntato'])} · pagati {_fs(x['pagato'])} · "
                         f"banco <b>{x['banco']:+.0f}</b> ({x['banco'] / x['puntato']:+.1%})")
        if tp:
            t.append(f"totale: banco <b>{tp - tv:+.0f}</b> ({(tp - tv) / tp:+.1%})")
    return "\n".join(t), InlineKeyboardMarkup([[B("🖼 Immagine", callback_data="fs:gban"), B("⬅️ Fantaschedine", callback_data="fs:home")]])


GUIDA = (
    "🎟 <b>Fantaschedine</b>\n"
    "Scommesse coi <b>fantasoldi</b> (niente soldi veri, niente premi) sulle partite del fanta e sui fantapunti dei "
    "giocatori.\n\n"
    "<b>Fantasoldi</b>: 200 a inizio regular season e 200 il 1° e il 15 di ogni mese alle 10:20, a tutti i GM e gli "
    "ospiti, anche a chi non gioca; a fine stagione si riparte da zero.\n"
    "<b>Partite</b>: 1 (casa) o 2 (trasferta), quote dalla probabilità di /xpartita.\n"
    "<b>Giocatori</b>: over/under dei fantapunti in una notte della giornata a scelta, i 3 "
    "titolari migliori di ogni quintetto che giocano quella notte. Non entra in "
    "campo, partita rinviata o fantapunti uguali alla linea: rimborso.\n"
    "<b>Come</b>: tocca una quota e va in schedina (✅ con la lettera dell'evento); ritoccala per toglierla. 🔒 = "
    "non si può: toccandola vedi perché.\n"
    "<b>Schedina</b>: fino a 8 eventi, puntata da 1 a 50 (o fino al 25% del saldo, se è di più); le quote si "
    "moltiplicano. Mai una partita insieme ai suoi "
    "giocatori, al massimo 2 giocatori della stessa partita del fanta e 1 della stessa partita NBA.\n"
    "<b>La tua squadra</b>: sulla tua partita non si scommette, tranne i giocatori dell'avversario.\n"
    "<b>Quando</b>: si gioca dalla convalida della giornata prima fino alla prima palla a due della giornata, poi "
    "tutto chiuso (niente live). Fino ad allora le quote cambiano con gli infortuni e quando un GM cambia il "
    "quintetto; tieni la quota del momento in cui giochi. Annulli entro 5 minuti, ma non dopo la chiusura.\n"
    "<b>Pagamenti</b>: tutto alla convalida della giornata; finita la notte di un giocatore vedi già vinto o perso, "
    "provvisorio. Se un risultato cambia dopo, il saldo si corregge.\n"
    "<b>Classifica</b>: sul guadagno della stagione (vinto − puntato) e di sempre. /banco_schedine: quanto guadagna "
    "il banco.")


# ── Telegram ────────────────────────────────────────────────────────────────────

def _privato(update) -> bool:
    return getattr(update.effective_chat, "type", "private") == "private"


async def cmd_fantaschedine(update, context):
    if not _privato(update):
        await update.effective_message.reply_text("🎟 Le Fantaschedine si giocano in privato con il bot.")
        return
    import admin_giochi as AG
    t, kb = menu_testo(AG.efficace(update.effective_user.id))
    await update.effective_message.reply_text(AG.con_banner(update.effective_user.id, t), parse_mode="HTML", reply_markup=kb)


async def cmd_puntata(update, context):
    if not _privato(update):
        return
    import admin_giochi as AG
    try:
        v = int((context.args or [""])[0])
    except ValueError:
        uid = AG.efficace(update.effective_user.id)                 # v8.15.0: senza numero, la schedina con la puntata di adesso
        t, kb = testo_schedina(uid, f"Per cambiare la puntata: /puntata N (da 1 a {max_puntata(uid)}) o i bottoni 💰")
        await update.effective_message.reply_text(t, parse_mode="HTML", reply_markup=kb)
        return
    err = imposta_puntata(AG.efficace(update.effective_user.id), v)
    t, kb = testo_schedina(AG.efficace(update.effective_user.id), err)
    await update.effective_message.reply_text(t, parse_mode="HTML", reply_markup=kb)


async def cmd_classifica_schedine(update, context):
    import grafiche                                    # v8.17.0: la classifica col podio, il testo se la grafica non viene
    storica = "storica" in [a.lower() for a in (context.args or [])]
    if await grafiche.foto(context.bot, update.effective_chat.id, "grafiche.typ", grafiche.classifica_schedine(storica),
                           "classifica_schedine.png"):
        return
    t, _kb = testo_classifica(storica)
    await update.effective_message.reply_text(t, parse_mode="HTML")


async def cmd_banco_schedine(update, context):
    import grafiche                                    # v8.17.0
    if await grafiche.foto(context.bot, update.effective_chat.id, "grafiche.typ", grafiche.banco(), "banco_schedine.png"):
        return
    t, _kb = testo_banco()
    await update.effective_message.reply_text(t, parse_mode="HTML")


async def cmd_guida_schedine(update, context):
    await update.effective_message.reply_text(GUIDA, parse_mode="HTML")


async def cb_schedine(update, context):
    q = update.callback_query
    import admin_giochi as AG                      # v8.22.0: un admin può giocare per un altro
    dest = q.from_user.id
    uid = AG.efficace(dest)
    chat = getattr(getattr(q, "message", None), "chat", None)
    if getattr(chat, "type", "private") in ("group", "supergroup"):
        # v8.13.1: nel gruppo il messaggio non si tocca (saldo e schedina sono di chi tocca): si apre il privato
        try:
            await q.answer(url=f"https://t.me/{context.bot.username}?start=fs")
        except Exception:                              # bot mai avviato in privato da chi tocca, o vecchio client
            await q.answer("🎟 Le Fantaschedine si giocano in privato: scrivimi /fantaschedine", show_alert=True)
        return
    p = q.data.split(":")
    avviso, giocata = None, None
    if p[1] == "home":
        t, kb = menu_testo(uid)
    elif p[1] == "par":
        t, kb = testo_partite(uid)
    elif p[1] == "gio":
        t, kb = testo_giocatori(uid, int(p[2]) if len(p) > 2 else 0)
    elif p[1] == "add":                            # v8.13.1: il messaggio si ridisegna, ✅ e 🔒 sui bottoni
        tipo = "partita" if p[2] == "p" else "giocatore"
        scelta = {"c": "casa", "t": "trasferta", "o": "over", "u": "under"}[p[4]]
        err, _fatto = tocca(uid, tipo, int(p[3]), scelta)
        if err:
            await q.answer("🔒 " + err, show_alert=True)
            return
        if tipo == "partita":
            t, kb = testo_partite(uid)
        else:
            t, kb = testo_giocatori(uid, int(p[5]) if len(p) > 5 else 0)
    elif p[1] == "sch":
        t, kb = testo_schedina(uid)
    elif p[1] == "del":
        togli(uid, int(p[2]))
        t, kb = testo_schedina(uid)
    elif p[1] == "svu":
        svuota(uid)
        t, kb = testo_schedina(uid)
    elif p[1] == "pun":
        t, kb = testo_schedina(uid, imposta_puntata(uid, int(p[2])))
    elif p[1] in ("gioca", "conf"):
        r = gioca(uid)
        if r.get("cambiate"):
            righe = "; ".join(f"{d}: {_q(a)} → {_q(b_)}" for d, a, b_ in r["cambiate"])
            t, kb = testo_schedina(uid, f"Quote cambiate: {righe}. Se ti va bene, ✅ Gioca di nuovo.")
        elif not r["ok"]:
            t, kb = testo_schedina(uid, "❌ " + r["motivo"])
        else:
            t = (f"✅ <b>Schedina #{r['id']} giocata</b>: {r['puntata']} a {_q(r['quota'])} → "
                 f"{_fs(round(r['puntata'] * r['quota'], 2))} se vinci.\nSaldo {_fs(saldo(uid))}. "
                 f"Puoi annullarla per {int(SR.valore('schedine.annulla_minuti'))} minuti.")
            kb = InlineKeyboardMarkup([[B(f"↩️ Annulla #{r['id']}", callback_data=f"fs:ann:{r['id']}")],
                                       [B("🧾 Le mie", callback_data="fs:mie"), B("⬅️ Fantaschedine", callback_data="fs:home")]])
            giocata = r["id"]
    elif p[1] == "ann":
        err = annulla(uid, int(p[2]))
        if err:
            await q.answer("❌ " + err, show_alert=True)
            return
        t, kb = testo_mie(uid)
        avviso = "↩️ annullata"
    elif p[1] == "mie":
        t, kb = testo_mie(uid)
    elif p[1] in ("gcl", "gban"):                  # v8.17.0: classifica e banco come immagine
        import grafiche
        await q.answer()
        d = grafiche.classifica_schedine(p[2] == "t") if p[1] == "gcl" else grafiche.banco()
        if not await grafiche.foto(context.bot, dest, "grafiche.typ", d, f"{p[1]}.png"):
            await context.bot.send_message(chat_id=dest, text="La grafica non è venuta: riprova tra poco.")
        return
    elif p[1] == "img":                            # v8.15.0: la grafica di una schedina, solo la propria
        sid = int(p[2])
        mia = db.q("SELECT 1 AS x FROM giochi_fs_schedine WHERE id = %s AND uid = %s", (sid, uid), one=True)
        await q.answer(None if mia else "Non è una tua schedina", show_alert=not mia)
        if mia and not await manda_immagine(context.bot, dest, sid):
            await context.bot.send_message(chat_id=dest, text="La grafica non è venuta: riprova tra poco.")
        return
    elif p[1] == "cla":
        t, kb = testo_classifica(p[2] == "t")
    elif p[1] == "ban":
        t, kb = testo_banco()
    else:
        await q.answer()
        return
    await q.answer(avviso)
    try:
        await q.edit_message_text(AG.con_banner(dest, t), parse_mode="HTML", reply_markup=kb)
    except Exception as err:                       # «message is not modified» e simili
        if "not modified" not in str(err):
            logger.warning("Fantaschedine, modifica: %s", err)
    if giocata:                                    # v8.15.0: il biglietto della schedina appena giocata
        await manda_immagine(context.bot, dest, giocata)
        if dest != uid:
            await AG.avvisa(context.bot, dest, f"la schedina #{giocata}", segna=("schedina", giocata))


async def job_paga(context) -> None:
    import asyncio
    try:
        fatti = await asyncio.to_thread(paga)
    except Exception as err:
        logger.warning("Fantaschedine, pagamenti: %s", err)
        return
    gruppo = config.globali().get("gruppo_lega_id")
    for r in fatti:
        try:
            if r["prima"] == "aperta":
                msg = {"vinta": f"✅ Schedina #{r['id']} vinta: +{_fs(r['vincita'])} fantasoldi",
                       "persa": f"❌ Schedina #{r['id']} persa",
                       "rimborsata": f"↩️ Schedina #{r['id']} rimborsata: +{_fs(r['vincita'])}"}.get(r["dopo"])
            else:
                msg = (f"🔁 Schedina #{r['id']}: un risultato è cambiato dopo (tabellino corretto o giornata ricalcolata). "
                       f"Ora è {r['dopo']}: {'+' if r['diff'] > 0 else ''}{_fs(r['diff'])} fantasoldi sul saldo.")
            if msg and r["dopo"] == "vinta" and r["prima"] == "aperta":
                # v8.18.0: chi vince lo sa in privato, col biglietto «vinta»
                if not await manda_immagine(context.bot, r["uid"], r["id"], msg):
                    await context.bot.send_message(chat_id=r["uid"], text=msg)
            elif msg:
                await context.bot.send_message(chat_id=r["uid"], text=msg)
        except Exception as err:
            logger.info("Fantaschedine, messaggio a %s: %s", r["uid"], err)
    # v8.18.0 (Luca 11/12): nel gruppo niente più un'immagine per schedina, ma un riepilogo per giornata quando
    # sono decise tutte le sue schedine
    if not gruppo:
        return
    s = config.stagione()
    for g in giornate_da_riassumere(s):
        try:
            import grafiche
            d = grafiche.riepilogo_schedine(s, g)
            dida = f"🎉 <b>Fantaschedine · giornata {g}</b>: le schedine vincenti"
            r = await grafiche.foto(context.bot, gruppo, "grafiche.typ", d, f"riepilogo_{g}.png", caption=dida)
            if not r:
                righe = [f"{x['nome']} · {x['eventi']} eventi a {x['quota']} → +{x['vincita']}" for x in d["vincenti"]]
                r = await context.bot.send_message(chat_id=gruppo, parse_mode="HTML",
                                                   text=dida + "\n" + ("\n".join(e(x) for x in righe) or "nessuna schedina multipla vinta"))
            db.q("INSERT INTO giochi_fs_messaggi (chiave, chat_id, msg_id, valore) VALUES (%s, %s, %s, %s) ON CONFLICT (chiave) DO NOTHING",
                 (f"fs_riepilogo:{s}:{g}", int(gruppo), r.message_id, str(g)))
        except Exception as err:
            logger.warning("Fantaschedine, riepilogo della giornata %s: %s", g, err)


async def pubblica_quote(bot) -> None:
    """Nel gruppo: il messaggio delle partite (modificato se è la stessa giornata) e il .md dei giocatori della notte
    (uno per notte)."""
    gruppo = config.globali().get("gruppo_lega_id")
    if not gruppo or not attivo() or not aperto()[0]:      # v8.21.0: solo finché la giornata non è iniziata
        return
    t = testo_quote_partite()
    if t:
        import grafiche                                # v8.17.0: le quote come immagine, aggiornata nello stesso messaggio
        g = str(partite()[0]["giornata"])
        m = db.q("SELECT * FROM giochi_fs_messaggi WHERE chiave = 'quote_partite'", one=True)
        d = grafiche.quote_partite()
        dida = (f"🎟 <b>Fantaschedine · giornata {g}</b>: le quote delle partite. Si gioca in privato con QF Games → "
                "🎟 Fantaschedine")
        fatto = False
        impronta = hashlib.md5(json.dumps(d["partite"], sort_keys=True).encode()).hexdigest()[:10] if d else ""
        vg, vtipo, vimp = ((m["valore"] if m else "") + "||").split("|")[:3]
        if m and vg == g and m["chat_id"] == int(gruppo):
            if vtipo == "foto":
                fatto = vimp == impronta or await grafiche.modifica(bot, gruppo, m["msg_id"], "grafiche.typ", d, f"quote_{g}.png", caption=dida)
                if fatto and vimp != impronta:
                    db.q("UPDATE giochi_fs_messaggi SET valore = %s, aggiornato = NOW() WHERE chiave = 'quote_partite'",
                         (f"{g}|foto|{impronta}",))
            else:
                try:
                    await bot.edit_message_text(chat_id=gruppo, message_id=m["msg_id"], text=t, parse_mode="HTML")
                    fatto = True
                except Exception as err:
                    fatto = "not modified" in str(err)
        gia = bool(m and vg == g and m["chat_id"] == int(gruppo))
        if not fatto and gia:
            # v8.22.1 (Luca 12/12: «non puoi fare uscire … sul gruppo ad ogni aggiornamento di quintetto»): il messaggio
            # della giornata c'è già e non si è riusciti a modificarlo: niente messaggio nuovo, si riprova al giro dopo
            logger.warning("Fantaschedine, quote nel gruppo: non riesco a modificare il messaggio %s", m["msg_id"])
        if not fatto and not gia:
            r = await grafiche.foto(bot, gruppo, "grafiche.typ", d, f"quote_{g}.png", caption=dida)
            if r:
                g = f"{g}|foto|{impronta}"
            else:
                r = await bot.send_message(chat_id=gruppo, text=t, parse_mode="HTML")
            db.q("""INSERT INTO giochi_fs_messaggi (chiave, chat_id, msg_id, valore, aggiornato) VALUES ('quote_partite', %s, %s, %s, NOW())
                    ON CONFLICT (chiave) DO UPDATE SET chat_id = EXCLUDED.chat_id, msg_id = EXCLUDED.msg_id, valore = EXCLUDED.valore,
                    aggiornato = NOW()""", (int(gruppo), r.message_id, g))
    md = md_giocatori()
    if md:
        notte, testo = md
        gg = giocatori()
        chiave = f"md:g{gg[0]['giornata']}" if gg else f"md:{notte}"     # v8.21.0: uno per giornata, tutte le notti
        # v8.22.1: la chiave si prenota prima di mandare, così il file esce una volta sola anche se qualcosa va storto dopo
        if db.q("""INSERT INTO giochi_fs_messaggi (chiave, chat_id, msg_id, valore) VALUES (%s, %s, 0, %s)
                   ON CONFLICT (chiave) DO NOTHING RETURNING chiave""", (chiave, int(gruppo), str(notte)), one=True):
            f = io.BytesIO(testo.encode())
            f.name = f"fantaschedine_giocatori_{notte}.md"
            r = await bot.send_document(chat_id=gruppo, document=f,
                                        caption="🏀 Fantaschedine: over/under dei giocatori, tutte le notti della giornata")
            db.q("UPDATE giochi_fs_messaggi SET msg_id = %s WHERE chiave = %s", (r.message_id, chiave))


async def job_quote_gruppo(context) -> None:
    try:
        await pubblica_quote(context.bot)
    except Exception as err:
        logger.warning("Fantaschedine, quote nel gruppo: %s", err)


def _ora_roma() -> datetime:
    """L'ora a Roma per la finestra 9–23 del job (a parte, così le prove non dipendono dall'ora in cui girano)."""
    return datetime.now(ROMA)


async def job_aggiorna_quote(context) -> None:
    """Ogni ora (v8.17.0, v8.21.0): finché si gioca, le quote nel gruppo; il primo messaggio della giornata (immagine e
    .md) anche se la giornata apre dopo le 10:20, ma solo tra le 9 e le 23; poi la stessa immagine sostituita se le
    quote cambiano. Dalla prima palla a due niente (`pubblica_quote` lo controlla)."""
    if not 9 <= _ora_roma().hour < 23:
        return
    try:
        await pubblica_quote(context.bot)
    except Exception as err:
        logger.warning("Fantaschedine, aggiornare le quote nel gruppo: %s", err)


def get_handlers() -> list:
    return [CommandHandler("fantaschedine", cmd_fantaschedine), CommandHandler("puntata", cmd_puntata),
            CommandHandler("classifica_schedine", cmd_classifica_schedine), CommandHandler("banco_schedine", cmd_banco_schedine),
            CommandHandler("guida_schedine", cmd_guida_schedine), CallbackQueryHandler(cb_schedine, pattern=r"^fs:")]


def installa(app) -> None:
    from shared import regole
    app.job_queue.run_repeating(job_paga, interval=timedelta(minutes=5), first=240)
    app.job_queue.run_daily(job_quote_gruppo, time=regole.orario("quote_gruppo").replace(tzinfo=ROMA))
    app.job_queue.run_daily(job_ricarica, time=regole.orario("ricarica_giochi").replace(tzinfo=ROMA))   # v8.27.0
    app.job_queue.run_once(job_ricarica, when=120)
    app.job_queue.run_repeating(job_aggiorna_quote, interval=timedelta(hours=1), first=900)
