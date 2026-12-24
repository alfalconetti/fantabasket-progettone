"""
Lo stato di salute di QF Games (v8.20.0, Luca 11/12: «un report giornaliero delle partite fatte per capire lo stato di
salute dei giochi»).

- **Contatori dei problemi** (`giochi_salute_eventi`): ogni avviso del bot (logging WARNING o più: grafiche non venute,
  job in errore, messaggi non mandati…) diventa un evento con la chiave del messaggio (il testo prima dei «:», numeri
  tolti); in più `conta` dalle parti che non scrivono avvisi (tocchi rifiutati nel gruppo, attese di Telegram, rete,
  promemoria non consegnati). Tenuti 60 giorni.
- **Report giornaliero** (alle `orari.report_giochi`, 19:30, sul canale log dei giochi): le ultime 24 ore con nomi,
  confronto con la media dei 7 giorni prima (↑ ↓) e ⚠️ in cima se c'è da guardare.
- **Immagine settimanale** (la domenica, con il report del giorno): i 7 giorni in grafiche.typ (tipo «settimana»).
"""
import logging
import re
import threading
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import config
import db

logger = logging.getLogger(__name__)
ROMA = ZoneInfo("Europe/Rome")
_dentro = threading.local()


def migra() -> None:
    db.q("""CREATE TABLE IF NOT EXISTS giochi_salute_eventi (
            id      BIGSERIAL PRIMARY KEY,
            quando  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            chiave  TEXT NOT NULL,
            livello TEXT NOT NULL DEFAULT 'avviso')""")
    db.q("CREATE INDEX IF NOT EXISTS giochi_salute_quando ON giochi_salute_eventi (quando)")


def chiave(testo: str) -> str:
    """«Grafica quote_12.png: …» → «Grafica quote_N.png»: il pezzo prima dei due punti, senza numeri."""
    t = (testo or "").split(":")[0].strip()
    return re.sub(r"\d+", "N", t)[:80] or "?"


def conta(k: str, livello: str = "avviso") -> None:
    if getattr(_dentro, "si", False):
        return
    _dentro.si = True
    try:
        db.q("INSERT INTO giochi_salute_eventi (chiave, livello) VALUES (%s, %s)", (k[:80], livello))
    except Exception:
        pass
    finally:
        _dentro.si = False


class Contatore(logging.Handler):
    """Ogni avviso del bot (WARNING o più) diventa un evento (errore se ERROR)."""

    def __init__(self):
        super().__init__(level=logging.WARNING)

    def emit(self, record):
        if record.name.startswith(("httpx", "telegram", "apscheduler")) and record.levelno < logging.ERROR:
            return
        try:
            conta(chiave(record.getMessage()), "errore" if record.levelno >= logging.ERROR else "avviso")
        except Exception:
            pass


def installa_contatore() -> None:
    logging.getLogger().addHandler(Contatore())


def eventi(dal: datetime, al: datetime) -> list[dict]:
    return db.q("""SELECT chiave, livello, COUNT(*) AS n FROM giochi_salute_eventi WHERE quando > %s AND quando <= %s
                   GROUP BY chiave, livello ORDER BY COUNT(*) DESC""", (dal, al), many=True) or []


def pulisci() -> None:
    db.q("DELETE FROM giochi_salute_eventi WHERE quando < NOW() - INTERVAL '60 days'")


# ── i numeri di un periodo ──────────────────────────────────────────────────────

def _nome(uid, team_id) -> str:
    import persone
    return persone.nome(uid, team_id)


def _per_modo(dal: datetime, al: datetime, pp: list) -> dict:
    """Per gioco e modalità: partite iniziate nel periodo, finite e lasciate nel periodo."""
    chiuse = db.q("""SELECT gioco, modo, stato, COUNT(*) AS n FROM giochi_partite WHERE finita > %s AND finita <= %s
                     GROUP BY gioco, modo, stato""", (dal, al), many=True) or []
    per_modo = {}
    for p in pp:
        k = (p["gioco"], p["modo"])
        per_modo.setdefault(k, {"iniziate": 0, "finite": 0, "lasciate": 0})["iniziate"] += 1
    for c in chiuse:
        x = per_modo.setdefault((c["gioco"], c["modo"]), {"iniziate": 0, "finite": 0, "lasciate": 0})
        if c["stato"] == "finita":
            x["finite"] += int(c["n"])
        elif c["stato"] == "abbandonata":
            x["lasciate"] += int(c["n"])
    return per_modo


def _modi(per_modo: dict) -> list[dict]:
    from giochi import GIOCHI
    import handlers
    modi = []
    for (gioco, modo), x in sorted(per_modo.items(), key=lambda kv: -kv[1]["iniziate"]):
        g = GIOCHI.get(gioco)
        nome = f"{g.EMOJI} {g.NOME} · {handlers._lbl(g, modo)}" if g else f"{gioco} · {modo}"
        modi.append({"nome": nome, **x})
    return modi


def _per_persona(pp: list, sf: list, dettagli: bool) -> tuple[float, dict]:
    """Tempo totale di gioco e, per persona, partite e tempo (le sfide contano come partite)."""
    import statistiche as ST
    tempo, per_persona, mm = 0.0, {}, {}
    if pp and dettagli:
        for m in db.q("SELECT * FROM giochi_mosse WHERE tipo = 'partita' AND ident = ANY(%s) ORDER BY id",
                      ([int(p["id"]) for p in pp],), many=True) or []:
            mm.setdefault(int(m["ident"]), []).append(m)
    for p in pp:
        d = ST._durata_partita(p, mm.get(int(p["id"]), [])) if dettagli else 0.0
        tempo += d
        x = per_persona.setdefault((p["uid"], p["team_id"]), {"partite": 0, "tempo": 0.0})
        x["partite"] += 1
        x["tempo"] += d
    for s in sf:
        for u, t in ((s["uid1"], s["team1"]), (s["uid2"], s["team2"])):
            if u:
                per_persona.setdefault((u, t), {"partite": 0, "tempo": 0.0})["partite"] += 1
    return tempo, per_persona


def _nuovi(attivi: set, dal: datetime, al: datetime) -> list:
    """Chi ha giocato per la prima volta nel periodo."""
    if not attivi:
        return []
    prime = db.q("""SELECT uid, MIN(creata) AS prima FROM (
                      SELECT uid, creata FROM giochi_partite UNION ALL SELECT uid1, creata FROM giochi_sfide
                      UNION ALL SELECT uid2, creata FROM giochi_sfide WHERE uid2 IS NOT NULL) x
                    WHERE uid = ANY(%s) GROUP BY uid""", (list(attivi),), many=True) or []
    return [r["uid"] for r in prime if r["prima"] and dal < r["prima"] <= al]


def _record(dal: datetime, al: datetime) -> list[dict]:
    from giochi import GIOCHI
    import handlers
    rec = db.q("""SELECT r.*, (SELECT MAX(x.record) FROM giochi_record x WHERE x.gioco = r.gioco AND x.modo = r.modo) AS top
                  FROM giochi_record r WHERE r.quando > %s AND r.quando <= %s AND r.record > 0 ORDER BY r.record DESC""",
                (dal, al), many=True) or []
    out = []
    for r in rec:
        g = GIOCHI.get(r["gioco"])
        out.append({"nome": _nome(r["uid"], r["team_id"]), "modo": f"{g.NOME} · {handlers._lbl(g, r['modo'])}" if g else r["modo"],
                    "record": int(r["record"]), "assoluto": int(r["record"]) >= int(r["top"] or 0)})
    return out


def _fantasoldi(out: dict, dal: datetime, al: datetime) -> None:
    """Ricariche del periodo e saldi negativi della stagione (cambia `out` sul posto)."""
    if not _c_e("giochi_fs_movimenti"):
        return
    r = db.q("""SELECT COUNT(*) AS n, COALESCE(SUM(importo), 0) AS t FROM giochi_fs_movimenti WHERE tipo = 'ricarica'
                AND quando > %s AND quando <= %s""", (dal, al), one=True)
    out["ricariche"] = (int(r["n"]), float(r["t"])) if r else (0, 0.0)
    neg = db.q("""SELECT uid, SUM(importo) AS s FROM giochi_fs_movimenti WHERE stagione = %s GROUP BY uid HAVING SUM(importo) < 0""",
               (config.stagione(),), many=True) or []
    out["saldi_negativi"] = [(_nome(r["uid"], (config.squadra_del_gm(r["uid"]) or {}).get("id")), float(r["s"])) for r in neg]


def _se_c_e(tabella: str, sql: str, dal: datetime, al: datetime) -> list:
    return (db.q(sql, (dal, al), many=True) or []) if _c_e(tabella) else []


def numeri(dal: datetime, al: datetime, dettagli: bool = True) -> dict:
    """Tutto quello che il report dice di un periodo (dal, al]. (v9.4.20: divisa in funzioni più piccole.)"""
    pp = db.q("SELECT * FROM giochi_partite WHERE creata > %s AND creata <= %s ORDER BY id", (dal, al), many=True) or []
    per_modo = _per_modo(dal, al, pp)
    sf = db.q("SELECT * FROM giochi_sfide WHERE creata > %s AND creata <= %s", (dal, al), many=True) or []
    sfide = {"lanciate": len(sf), "accettate": sum(1 for s in sf if s["uid2"]),
             "finite": sum(1 for s in sf if s["fase"] == "finita"),
             "scadute": sum(1 for s in sf if s["fase"] in ("scaduta", "ritirata"))}
    tempo, per_persona = _per_persona(pp, sf, dettagli)
    sched = _se_c_e("giochi_fs_schedine", "SELECT * FROM giochi_fs_schedine WHERE creata > %s AND creata <= %s AND stato <> 'annullata'", dal, al)
    decise = _se_c_e("giochi_fs_schedine", """SELECT * FROM giochi_fs_schedine WHERE decisa > %s AND decisa <= %s
                                               AND stato IN ('vinta', 'persa', 'rimborsata')""", dal, al)
    col = _se_c_e("giochi_toto_colonne", "SELECT * FROM giochi_toto_colonne WHERE creata > %s AND creata <= %s", dal, al)
    attivi = {u for (u, _t) in per_persona} | {s["uid"] for s in sched} | {c["uid"] for c in col}
    persone = sorted(({"nome": _nome(u, t), "partite": x["partite"], "tempo": x["tempo"]} for (u, t), x in per_persona.items()),
                     key=lambda x: (-x["partite"], -x["tempo"]))
    out = {
        "partite": len(pp), "finite": sum(x["finite"] for x in per_modo.values()),
        "lasciate": sum(x["lasciate"] for x in per_modo.values()), "modi": _modi(per_modo), "sfide": sfide,
        "persone": len(attivi), "nuovi": [_nome(u, (config.squadra_del_gm(u) or {}).get("id")) for u in _nuovi(attivi, dal, al)],
        "tempo": tempo, "per_persona": persone, "record": _record(dal, al),
        "schedine": len(sched), "schedine_persone": len({s["uid"] for s in sched}),
        "puntato": sum(float(s["puntata"]) for s in sched),
        "pagato": sum(float(s["vincita"]) for s in decise), "decise_puntato": sum(float(s["puntata"]) for s in decise),
        "colonne": len(col), "colonne_persone": len({c["uid"] for c in col}),
        "eventi": eventi(dal, al),
    }
    _fantasoldi(out, dal, al)
    return out


def _c_e(t: str) -> bool:
    return bool(db.q("SELECT to_regclass(%s) AS t", (t,), one=True)["t"])


# ── il testo ────────────────────────────────────────────────────────────────────

def _durata(sec: float) -> str:
    m = int(round(sec / 60))
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def _corta(sec: float) -> str:
    m = int(round(sec / 60))
    return f"{m // 60}h{m % 60:02d}" if m >= 60 else f"{m} min"


def _m(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _freccia(v: float, media: float) -> str:
    if media <= 0:
        return "" if v <= 0 else " ↑"
    r = v / media
    return " ↑" if r >= 1.25 else (" ↓" if r <= 0.75 else " =")


def report(fine: datetime | None = None) -> str:
    import html
    e = lambda x: html.escape(str(x), quote=False)
    fine = fine or datetime.now(timezone.utc)
    dal = fine - timedelta(hours=24)
    n = numeri(dal, fine)
    prima = [numeri(fine - timedelta(days=k + 1, hours=24), fine - timedelta(days=k + 1), dettagli=False) for k in range(7)]
    med = lambda k: sum(x[k] for x in prima) / 7
    t = []
    allarmi = []
    errori = [x for x in n["eventi"] if x["livello"] == "errore"]
    if errori:
        allarmi.append(f"{sum(int(x['n']) for x in errori)} errori")
    graf = sum(int(x["n"]) for x in n["eventi"] if "rafica" in x["chiave"])
    if graf >= 3:
        allarmi.append(f"{graf} grafiche non venute")
    tre = db.q("SELECT COUNT(*) AS n FROM giochi_partite WHERE creata > %s", (fine - timedelta(days=3),), one=True)["n"]
    if not tre:
        allarmi.append("nessuna partita da 3 giorni")
    if allarmi:
        t.append("⚠️ <b>Da guardare</b>: " + e(", ".join(allarmi)))
    t.append(f"🩺 <b>QF Games · le ultime 24 ore</b> (fino alle {fine.astimezone(ROMA):%H:%M} del {fine.astimezone(ROMA):%d/%m})")
    t.append("<i>Tra parentesi la media dei 7 giorni prima; ↑ ↓ = sopra o sotto di un quarto.</i>")
    t.append(f"\n🎮 <b>Partite</b>: {n['partite']} ({_m(med('partite'))}){_freccia(n['partite'], med('partite'))} · finite "
             f"{n['finite']}, lasciate a metà {n['lasciate']}")
    for m in n["modi"][:10]:
        t.append(f"  {e(m['nome'])}: {m['iniziate']} (finite {m['finite']}, lasciate {m['lasciate']})")
    s = n["sfide"]
    if s["lanciate"]:
        t.append(f"⚔️ <b>Sfide</b>: {s['lanciate']} lanciate, {s['accettate']} accettate, {s['finite']} finite, {s['scadute']} "
                 "scadute o ritirate")
    t.append(f"👥 <b>Persone</b>: {n['persone']} ({_m(med('persone'))}){_freccia(n['persone'], med('persone'))}"
             + (f" · per la prima volta: {e(', '.join(n['nuovi']))}" if n["nuovi"] else ""))
    t.append(f"⏱️ <b>Tempo giocato</b>: {_durata(n['tempo'])}")
    if n["per_persona"]:
        t.append("  " + e(" · ".join(f"{x['nome']} {x['partite']}" + (f" ({_durata(x['tempo'])})" if x["tempo"] >= 60 else "")
                                    for x in n["per_persona"][:12])))
    if n["record"]:
        t.append("🏅 <b>Record</b>: " + e(" · ".join(f"{r['nome']} {r['record']} in {r['modo']}" + (" (il migliore di tutti)" if r["assoluto"] else "")
                                                for r in n["record"][:8])))
    t.append(f"\n🎟 <b>Fantaschedine</b>: {n['schedine']} schedine ({_m(med('schedine'))}){_freccia(n['schedine'], med('schedine'))}"
             f" di {n['schedine_persone']} persone, puntati {n['puntato']:.0f}")
    if n["decise_puntato"]:
        b = n["decise_puntato"] - n["pagato"]
        t.append(f"  decise: puntati {n['decise_puntato']:.0f}, pagati {n['pagato']:.0f}, banco {b:+.0f}")
    if n.get("ricariche") and n["ricariche"][0]:
        t.append(f"  ricariche: {n['ricariche'][0]} ({n['ricariche'][1]:.0f} fantasoldi)")
    if n.get("saldi_negativi"):
        t.append("  saldi sotto zero: " + e(", ".join(f"{a} {b:.0f}" for a, b in n["saldi_negativi"])))
    t.append(f"🎰 <b>Totofantabasket</b>: {n['colonne']} colonne di {n['colonne_persone']} persone")
    try:
        import toto as T
        g = T.aperta()
        if g:
            t.append(f"  giornata {g['numero']} aperta: montepremi {T.raccolta(g['stagione'], g['numero']) + T.fisso():.0f}, "
                     f"premio del 12 {T.premio_12(g['stagione'], g['numero']):.0f}")
    except Exception as err:
        logger.info("Report, Totofantabasket: %s", err)
    t.append("\n🩺 <b>Salute tecnica</b>" + (": niente da segnalare" if not n["eventi"] else ""))
    for x in n["eventi"][:12]:
        t.append(f"  {'❌' if x['livello'] == 'errore' else '·'} {e(x['chiave'])}: {x['n']}")
    return "\n".join(t)


def settimana(fine: datetime | None = None) -> dict:
    """I dati dell'immagine settimanale (grafiche.typ, tipo «settimana»)."""
    fine = fine or datetime.now(timezone.utc)
    giorni = []
    for k in range(6, -1, -1):
        a = fine - timedelta(days=k)
        x = numeri(a - timedelta(hours=24), a)
        giorni.append({"giorno": f"{('lun', 'mar', 'mer', 'gio', 'ven', 'sab', 'dom')[a.astimezone(ROMA).weekday()]} "
                                 f"{a.astimezone(ROMA):%d/%m}", "partite": x["partite"], "persone": x["persone"],
                       "schedine": x["schedine"], "colonne": x["colonne"], "tempo": round(x["tempo"] / 60),
                       "problemi": sum(int(y["n"]) for y in x["eventi"])})
    tot = numeri(fine - timedelta(days=7), fine)
    mx = max([g["partite"] for g in giorni] + [1])
    for g in giorni:
        g["lp"] = g["partite"] / mx
    return {"tipo": "settimana", "titolo": "🩺 QF Games · la settimana",
            "sotto": f"dal {(fine - timedelta(days=7)).astimezone(ROMA):%d/%m} al {fine.astimezone(ROMA):%d/%m}",
            "giorni": giorni,
            "totali": [{"etichetta": "partite", "valore": str(tot["partite"])}, {"etichetta": "persone", "valore": str(tot["persone"])},
                       {"etichetta": "tempo", "valore": _corta(tot["tempo"])}, {"etichetta": "schedine", "valore": str(tot["schedine"])},
                       {"etichetta": "colonne", "valore": str(tot["colonne"])}],
            "chi": [{"nome": x["nome"], "partite": str(x["partite"]), "tempo": _durata(x["tempo"])} for x in tot["per_persona"][:10]],
            "modi": [{"nome": m["nome"], "n": str(m["iniziate"])} for m in tot["modi"][:6]],
            "problemi": [{"chiave": x["chiave"], "n": str(x["n"]), "errore": x["livello"] == "errore"} for x in tot["eventi"][:6]]}


async def job_report(context) -> None:
    import asyncio
    import grafiche
    import handlers
    canale = config.canale_log()
    if not canale:
        return
    try:
        t = await asyncio.to_thread(report)
        for pezzo in handlers.pezzi(t):
            await context.bot.send_message(chat_id=canale, text=pezzo, parse_mode="HTML")
        if datetime.now(ROMA).weekday() == 6:              # la domenica, l'immagine della settimana
            d = await asyncio.to_thread(settimana)
            await grafiche.foto(context.bot, canale, "grafiche.typ", d, "settimana_giochi.png",
                                caption="🩺 <b>QF Games · la settimana</b>")
        await asyncio.to_thread(pulisci)
    except Exception as err:
        logger.warning("Report dei giochi: %s", err)


def installa(app) -> None:
    from shared import regole
    app.job_queue.run_daily(job_report, time=regole.orario("report_giochi").replace(tzinfo=ROMA))
