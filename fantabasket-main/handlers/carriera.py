"""
/carriera GIOCATORE (v6.5.0, Luca 23/10; per ora nel bot principale, poi nel bot delle statistiche):
immagine Typst (`carriera.typ`, toni blu) con due timeline in parallelo dal 25/07/2026, quando è
nato il bot: a sinistra il fantabasket, a destra la NBA reale. Al centro le date in ordine; accanto
una barra col colore della squadra di ogni periodo (niente barra da free agent).

Fantabasket (`database.movimenti_carriera`, più le DPE): in rosa all'avvio (migrazione iniziale), o il
draft per i diritti rookie all'avvio e per i rookie del draft 2026 già sotto contratto (anno, giro, numero), firme (asta, firma manuale, rookie,
10-day), trade (una trade annullata sparisce con il suo annullamento: il giocatore non si è mai
mosso), tagli, decadimenti, fine 10-day, rinnovi, DPE, trade e scadenza dei diritti.

NBA: la squadra al 25/07 (la prima nota), poi i cambi di squadra visti nei roster ESPN delle 8:30
(`nba_movimenti` di loucabot, dal 23/10/2026) e, per quelli prima o sfuggiti, i cambi nelle righe
giornaliere di Basketball-Reference (`bref_stats`: la data è quella in cui bref l'ha visto, cioè
dopo la prima partita con la squadra nuova). Un cambio di bref già visto da ESPN nei 30 giorni
prima non si ripete.

Medie (v7.24.0, Luca 22/11): accanto all'evento che lo porta in una squadra, la media delle partite giocate
davvero (i DNP no) finché ci resta, dai tabellini del bot; nel fantabasket anche quelle in cui era in panchina o in
tribuna; nella NBA quelle con quella squadra. Nel riepilogo in fondo la media in ogni squadra.

Loghi: quelli delle squadre del fantabasket (config/loghi); NBA da shared/squadre_nba (scaricati da
loucabot da ESPN in config/foto/nba, v6.13.0; uno a mano in config/loghi/nba vale prima), se no un tondo
col colore della squadra e la sigla. Foto: quelle di loucabot
(config/foto/<id ESPN>.png). Callback car:<giocatore_id> per scegliere tra più giocatori.
"""
import asyncio
import html
import re
import json
import logging
import os
import typst_compila
import tempfile
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

import database as db
import settings
import teams as tm

logger = logging.getLogger(__name__)
ROMA = ZoneInfo("Europe/Rome")
DAL = date(2026, 7, 25)                 # nasce il bot: da qui partono le due timeline
TEMPLATE = os.path.join(os.path.dirname(__file__), "..", "carriera.typ")
PPI = 288                               # pagina di 400pt (v6.5.2, più stretta) → 1600 pixel di larghezza
LOGHI_DIR = os.environ.get("LOGHI_DIR", "/config/loghi")
FOTO_DIR = os.environ.get("FOTO_DIR") or os.path.join(os.environ.get("CONFIG_DIR", "/config"), "foto")
GRIGIO_FA = "#9AA3B5"

# squadre NBA: nome, colore e logo in shared/squadre_nba.py (v6.13.0: in comune con /roster e col live di loucabot)
from shared import squadre_nba as SN
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log
NBA, SIGLE_BREF = SN.NBA, SN.SIGLE


def e(x) -> str:
    return html.escape(str(x), quote=False)


def _c_e(tabella: str) -> bool:
    try:
        return bool(db._q("SELECT to_regclass(%s) AS t", (tabella,), one=True)["t"])
    except Exception:
        return False


# ── squadre ───────────────────────────────────────────────────────────────────

def _sigla_fanta(nome: str) -> str:
    parole = [p for p in nome.replace("-", " ").split() if p[:1].isalnum()]
    return "".join(p[0] for p in parole[:3]).upper() or nome[:3].upper()


def sq_fanta(team_id: str | None) -> dict | None:
    if not team_id:
        return None
    from handlers.roster import _logo_path, colori_effettivi
    t = tm.get_team_by_id(team_id) or {"id": team_id, "nome": team_id}
    return {"nome": t["nome"], "sigla": _sigla_fanta(t["nome"]), "colore": colori_effettivi(t)["header"],
            "logo": _logo_path(team_id)}


def sigla_nba(s: str | None) -> str | None:
    return SN.sigla(s)


def sq_nba(sigla: str | None) -> dict | None:
    return SN.squadra(sigla)


def squadra_nba_dal(espn: str | None, nome_bref: str | None, quando: datetime) -> tuple[str | None, datetime | None]:
    """(sigla della squadra NBA a un istante, da quando è lì), dalla stessa storia della carriera: l'ultimo evento NBA
    fino a quell'istante; prima del 25/07 la squadra di allora. (None, None) se senza squadra o non nota. Per /roster:
    squadra e % di partite giocate da quando è nella squadra (v6.13.0, v6.16.0)."""
    ev = eventi_nba(espn, nome_bref)
    if not ev:
        return None, None
    fatti = [x for x in ev if x["quando"] <= quando]
    x = fatti[-1] if fatti else ev[0]
    return x["a"], x["quando"]


def squadra_nba_al(espn: str | None, nome_bref: str | None, quando: datetime) -> str | None:
    return squadra_nba_dal(espn, nome_bref, quando)[0]


FA = {"nome": "Free agent", "sigla": "FA", "colore": GRIGIO_FA, "logo": ""}


# ── fantabasket ───────────────────────────────────────────────────────────────

def _stag(y) -> str:
    y = int(y)
    return f"{y}-{str(y + 1)[-2:]}"


def _contratto(r: dict) -> str:
    if r.get("importo") is None:
        return ""
    return f"{r['importo']}M × {r['anni_originali']}" + (" · rookie" if r.get("tipo_contratto") == "rookie" or r.get("rookie_scale") else "")


def _ref(r: dict) -> str:
    """« · TRADE-2026-014»: il numero della trade, per ritrovarla (Luca, 23/10)."""
    return f" · {r['trade_ref']}" if r.get("trade_ref") else ""


def _nome_squadra(t) -> str:
    return (tm.get_team_by_id(t) or {}).get("nome", t) if t else "—"


def _evento_diritti(r: dict, tipo: str, draft: str):
    if tipo == "iniziale":
        return ("draft", "Draft", r["team_id_a"], (draft or "diritti rookie") + " · diritti all'avvio del bot")
    if tipo in ("traded", "trade"):
        return ("trade", "Trade diritti", r["team_id_a"], f"diritti rookie da {_nome_squadra(r['team_id_da'])}" + _ref(r))
    if tipo == "rookie_diritti_scaduti":
        return ("scadenza", "Diritti scaduti", None, f"diritti di {_nome_squadra(r['team_id_da'])} scaduti senza firma")
    return None


def _evento_contratto(r: dict, tipo: str, nota: str, rookie: dict, draft: str):
    """Un movimento di un contratto (avvio, firma, rookie, trade, taglio, scadenza, rinnovo, 10-day) come evento."""
    nome = _nome_squadra
    iniziale = tipo in ("signed", "firma", "iniziale") and "migrazione iniziale" in nota.lower() or tipo == "iniziale"
    if iniziale and r.get("tipo_contratto") == "rookie" and rookie and str(rookie.get("anno_draft")) == str(DAL.year):
        # rookie del draft di quest'anno già sotto contratto all'avvio: si parte dal draft (Luca, 23/10)
        return ("draft", "Draft", r["team_id_a"], f"{draft} · {_contratto(r)}")
    if iniziale:
        return ("avvio", "All'avvio", r["team_id_a"], "in rosa quando è nato il bot" + (f" · {_contratto(r)}" if _contratto(r) else "")
                + (f" (firmato nel {_stag(r['stagione_firma'])})" if r.get("stagione_firma") else ""))
    if tipo in ("signed", "firma"):
        asta = bool(re.search(r"\bast[ae]\b", nota.lower()))      # «Firma FA bot aste — …», «asta vinta»
        return ("firma", "Firma FA" if asta else "Firma", r["team_id_a"], ("asta vinta: " if asta else "") + (_contratto(r) or "contratto"))
    semplici = {
        "rookie_firma": lambda: ("rookie", "Firma rookie", r["team_id_a"], (draft + " · " if draft else "") + (_contratto(r) or "contratto rookie")),
        "traded": lambda: ("trade", "Trade", r["team_id_a"], f"da {nome(r['team_id_da'])}" + _ref(r)),
        "cut": lambda: ("taglio", "Taglio", None, f"tagliato da {nome(r['team_id_da'])}"),
        "decadimento": lambda: ("scadenza", "Decaduto", None, f"da {nome(r['team_id_da'])}"),
        "expired": lambda: ("scadenza", "Contratto finito", None, f"da {nome(r['team_id_da'])}"),
        "renewed": lambda: ("rinnovo", "Rinnovo", r["team_id_a"] or r["team_id_da"], _contratto(r) or "rinnovato"),
        "10day_firma": lambda: ("10-day", "10-day", r["team_id_a"], "contratto di 10 giorni"),
        "10day_scadenza": lambda: ("scadenza", "Fine 10-day", None, f"finito il 10-day con {nome(r['team_id_da'])}"),
    }
    sinonimi = {"trade": "traded", "taglio": "cut", "decaduto": "decadimento"}
    f = semplici.get(sinonimi.get(tipo, tipo))
    return f() if f else None


def eventi_fanta(gid: int) -> list[dict]:
    """[{quando, tipo, etichetta, titolo, dettaglio, sq (dopo l'evento: dict o None = free agent)}].
    (v9.4.20: divisa in funzioni più piccole, stesso risultato.)"""
    mov = db.movimenti_carriera(gid, datetime.combine(DAL, datetime.min.time(), tzinfo=ROMA))
    # trade annullate: l'annullamento e la trade originale (stesso trade_id) spariscono insieme
    annullate = {r["trade_id"] for r in mov if r["trade_id"] and (r.get("note") or "").upper().startswith("ANNULLAMENTO")}
    rookie = db._q("SELECT * FROM rookie WHERE giocatore_id = %s ORDER BY id DESC LIMIT 1", (gid,), one=True) or {}
    draft = (f"Draft {rookie['anno_draft']}, {rookie['round']}° giro #{rookie['pick_numero']}" if rookie.get("anno_draft") else "")
    out = []
    for r in mov:
        if r["trade_id"] in annullate and r["tipo"] in ("traded", "trade"):
            continue
        tipo, nota = r["tipo"], (r.get("note") or "")
        ev = _evento_diritti(r, tipo, draft) if r["oggetto"] == "diritti" else _evento_contratto(r, tipo, nota, rookie, draft)
        if ev:
            out.append({"quando": r["timestamp"], "tipo": ev[0], "etichetta": ev[1], "team": ev[2], "dettaglio": ev[3]})
    for d in db._q("SELECT * FROM dpe WHERE giocatore_id = %s AND timestamp >= %s ORDER BY timestamp", (gid, DAL), many=True) or []:
        out.append({"quando": d["timestamp"], "tipo": "dpe", "etichetta": "DPE", "team": d["team_id"],
                    "dettaglio": f"pesa {d['importo_dpe']}M invece di {d['importo_originale']}M nel {d['stagione']}"})
    out.sort(key=lambda x: x["quando"])
    for x in out:
        x["sq"] = sq_fanta(x["team"]) if x["team"] else None
        x["titolo"] = x["sq"]["nome"] if x["sq"] else "Free agent"
        x["logo_sq"] = x["sq"] or FA
    return out


# ── NBA ───────────────────────────────────────────────────────────────────────

def eventi_nba(espn: str | None, nome_bref: str | None) -> list[dict]:
    """La squadra al 25/07 e i cambi dopo (roster ESPN, poi Basketball-Reference)."""
    espn_mov = []
    if espn and _c_e("nba_movimenti"):
        espn_mov = db._q("SELECT giorno, da, a FROM nba_movimenti WHERE atleta = %s AND giorno >= %s ORDER BY giorno, id",
                         (espn, DAL), many=True) or []
    bref, bref_primo = [], None
    if nome_bref and _c_e("bref_stats"):
        # solo le stagioni bref dalla 2026-27 («2027»): le stagioni storiche scaricate dopo (v7.4.0, dal 1980) hanno
        # il timestamp del giorno in cui sono state scaricate e diventerebbero cambi di squadra finti (v7.4.6)
        righe = db._q("""SELECT timestamp::date AS giorno, team FROM bref_stats
                         WHERE nome_bref = %s AND timestamp >= %s AND stagione >= %s
                         ORDER BY stagione, timestamp, id""", (nome_bref, DAL, str(DAL.year + 1)), many=True) or []
        prima = None
        for r in righe:
            t = sigla_nba(r["team"])
            if t and "TM" not in t and t != prima:
                bref_primo = bref_primo or t
                if prima:
                    bref.append({"giorno": r["giorno"], "da": prima, "a": t})
                prima = t
    adesso = None
    if espn and _c_e("nba_atleti"):
        adesso = (db._q("SELECT squadra FROM nba_atleti WHERE atleta = %s", (espn,), one=True) or {}).get("squadra")
    # prima squadra nota: quella da cui parte il primo cambio, se no la prima riga di bref, se no quella di adesso
    primi = sorted([(m["giorno"], sigla_nba(m["da"])) for m in espn_mov if m["da"]] + [(m["giorno"], m["da"]) for m in bref])
    iniziale = primi[0][1] if primi else (bref_primo or sigla_nba(adesso))
    out = []
    if iniziale:
        out.append({"quando": datetime.combine(DAL, datetime.min.time(), tzinfo=ROMA), "tipo": "avvio", "etichetta": "Al 25/07",
                    "a": iniziale, "dettaglio": "la sua squadra quando è nato il bot"})
    for m in espn_mov:
        da, a = sigla_nba(m["da"]), sigla_nba(m["a"])
        if a and da:
            et, det = "Cambio squadra", f"da {sq_nba(da)['nome']}"
        elif a:
            et, det = "Firma", "di nuovo in un roster NBA"
        else:
            et, det = "Svincolato", f"fuori dal roster di {sq_nba(da)['nome']}"
        out.append({"quando": datetime.combine(m["giorno"], datetime.min.time(), tzinfo=ROMA) + timedelta(hours=9),
                    "tipo": "trade" if a and da else ("firma" if a else "taglio"), "etichetta": et, "a": a, "dettaglio": det})
    visti = [(m["giorno"], sigla_nba(m["a"])) for m in espn_mov]
    for m in bref:
        if any(a == m["a"] and timedelta(0) <= m["giorno"] - g <= timedelta(days=30) for g, a in visti):
            continue
        out.append({"quando": datetime.combine(m["giorno"], datetime.min.time(), tzinfo=ROMA) + timedelta(hours=12),
                    "tipo": "trade", "etichetta": "Cambio squadra", "a": m["a"],
                    "dettaglio": f"da {sq_nba(m['da'])['nome']} (Basketball-Reference: prima partita con la squadra nuova)"})
    out.sort(key=lambda x: x["quando"])
    for x in out:
        x["sq"] = sq_nba(x["a"])
        x["titolo"] = x["sq"]["nome"] if x["sq"] else "Senza squadra"
        x["logo_sq"] = x["sq"] or FA
    return out


# ── v7.24.0 (Luca, 22/11, mockup approvato): la media in ogni squadra, accanto all'evento che ce lo porta ──

TIPI_MEDIA = (2, 3, 5)                  # regular season, playoff, play-in (la preseason no)


def _num(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def partite_media(espn: str | None) -> list[dict]:
    """Le partite del giocatore nei tabellini del bot che fanno media (giocate davvero: i DNP no), dalla più vecchia.
    Solo da quando c'è il bot (DAL): i pochi tabellini di prima (una serata della stagione 2025-26) non fanno una
    media (Luca, 22/11: «1 p.» nella stagione prima non ha senso)."""
    if not espn or not _c_e("nba_tabellini"):
        return []
    from shared.lettura import conta
    righe = db._q("""SELECT t.fp, t.giocato, t.minuti, t.squadra, p.inizio, p.stagione FROM nba_tabellini t
                     JOIN nba_partite p ON p.espn_id = t.partita
                     WHERE t.atleta = %s AND p.tipo = ANY(%s) AND p.data_et >= %s ORDER BY p.inizio""",
                  (espn, list(TIPI_MEDIA), DAL), many=True) or []
    return [r for r in righe if conta(r)]


def dati_dal() -> str:
    """Il giorno della prima partita (non preseason) coi tabellini del bot, da quando c'è il bot: «dd/mm/aaaa» o ""."""
    if not _c_e("nba_tabellini"):
        return ""
    r = db._q("""SELECT MIN(p.data_et) AS d FROM nba_partite p WHERE p.tipo = ANY(%s) AND p.data_et >= %s
                 AND EXISTS (SELECT 1 FROM nba_tabellini t WHERE t.partita = p.espn_id)""", (list(TIPI_MEDIA), DAL), one=True)
    return f"{r['d']:%d/%m/%Y}" if r and r.get("d") else ""


def _media(v: list[float]) -> dict:
    return {"v": _num(sum(v) / len(v)) if v else "—", "n": len(v)}


def _periodi(ev: list[dict], chiave: str) -> list[dict]:
    """I periodi in una squadra: un evento che cambia squadra ne apre uno (un rinnovo o una DPE no), fino al cambio
    dopo. [{i (l'evento che lo apre), team, dal, al (None = ancora lì)}]; da free agent nessun periodo."""
    out, prima = [], None
    for i, x in enumerate(ev):
        t = x.get(chiave)
        if t == prima:
            continue
        if out and out[-1]["al"] is None:
            out[-1]["al"] = x["quando"]
        if t:
            out.append({"i": i, "team": t, "dal": x["quando"], "al": None})
        prima = t
    return out


def medie_fanta(ev: list[dict], partite: list[dict]) -> None:
    """La media in ogni squadra del fantabasket: tutte le partite giocate mentre era nel suo roster (anche in panchina
    o in tribuna nel fanta), sull'evento che apre il periodo."""
    for p in _periodi(ev, "team"):
        v = [float(r["fp"] or 0) for r in partite if r["inizio"] >= p["dal"] and (p["al"] is None or r["inizio"] < p["al"])]
        ev[p["i"]]["media"] = _media(v)


def medie_nba(ev: list[dict], partite: list[dict]) -> None:
    """La media in ogni squadra NBA: le partite giocate con quella squadra (la squadra del tabellino) nel periodo. Un
    cambio visto da Basketball-Reference arriva dopo la prima partita con la squadra nuova: una partita con la squadra
    nuova appena prima del cambio va al periodo che si apre lì (entro 30 giorni)."""
    per = _periodi(ev, "a")
    v = {i: [] for i in range(len(per))}
    for r in partite:
        sq = sigla_nba(r.get("squadra"))
        dentro = [i for i, p in enumerate(per) if r["inizio"] >= p["dal"] and (p["al"] is None or r["inizio"] < p["al"])]
        if dentro and (not sq or per[dentro[0]]["team"] == sq):
            v[dentro[0]].append(float(r["fp"] or 0))
            continue
        dopo = [i for i, p in enumerate(per) if p["team"] == sq and timedelta(0) < p["dal"] - r["inizio"] <= timedelta(days=30)]
        if dopo:
            v[dopo[0]].append(float(r["fp"] or 0))
    for i, p in enumerate(per):
        ev[p["i"]]["media"] = _media(v[i])


def medie_squadre(ev: list[dict], chiave: str) -> str:
    """Il riepilogo: la media in ogni squadra (tutti i periodi in quella squadra insieme), in ordine di arrivo."""
    tot = {}
    for p in _periodi(ev, chiave):
        m = ev[p["i"]].get("media") or {}
        nome = ev[p["i"]]["titolo"]
        t = tot.setdefault(nome, [0.0, 0])
        if m.get("n"):
            t[0] += float(m["v"].replace(",", ".")) * m["n"]
            t[1] += m["n"]
    return ", ".join(f"{n} ({_num(s / k)} in {k} p.)" if k else f"{n} (—)" for n, (s, k) in tot.items())


# ── dati per l'immagine ───────────────────────────────────────────────────────

def _carta(x: dict) -> dict:
    return {"tipo": x["tipo"], "etichetta": x["etichetta"], "titolo": x["titolo"], "dettaglio": x["dettaglio"], "sq": x["logo_sq"],
            "media": x.get("media")}


def righe_timeline(fanta: list[dict], nba: list[dict]) -> list[dict]:
    """Una riga per giorno (più righe se nello stesso giorno ci sono più eventi da una parte), con la
    squadra di ogni parte dopo gli eventi della riga (per la barra) e, dal lato senza eventi, la
    squadra del momento scritta piano."""
    giorni = sorted({x["quando"].astimezone(ROMA).date() for x in fanta + nba})
    out, sf, sn = [], None, None
    # più eventi nello stesso giorno (due trade di fila): una riga ciascuno, la data solo sulla prima (Luca, 23/10)
    for g in giorni:
        f = [x for x in fanta if x["quando"].astimezone(ROMA).date() == g]
        n = [x for x in nba if x["quando"].astimezone(ROMA).date() == g]
        for i in range(max(len(f), len(n))):
            if i < len(f):
                sf = f[i]["sq"]
            if i < len(n):
                sn = n[i]["sq"]
            out.append({"giorno": f"{g:%d/%m}", "anno": f"{g:%Y}", "mostra_data": i == 0,
                        "fanta": _carta(f[i]) if i < len(f) else None, "nba": _carta(n[i]) if i < len(n) else None,
                        "fanta_sq": sf, "nba_sq": sn,
                        "fanta_resta": "" if i < len(f) else (sf["nome"] if sf else "Free agent"),
                        "nba_resta": "" if i < len(n) else (sn["nome"] if sn else "")})
    return out


def _breve_fanta(ev: list[dict]) -> str:
    if not ev:
        return "nessun movimento dal 25/07/2026"
    squadre = {x["team"] for x in ev if x["team"]}
    conta = lambda *t: sum(1 for x in ev if x["tipo"] in t)
    pezzi = [f"{len(squadre)} {'squadra' if len(squadre) == 1 else 'squadre'}"]
    for n, t in ((conta("trade"), "trade"), (conta("taglio"), "taglio" if conta("taglio") == 1 else "tagli"),
                 (conta("firma", "rookie", "10-day"), "firma" if conta("firma", "rookie", "10-day") == 1 else "firme"),
                 (conta("dpe"), "DPE")):
        if n:
            pezzi.append(f"{n} {t}")
    return " · ".join(pezzi)


def _breve_nba(ev: list[dict]) -> str:
    if not ev:
        return "squadra NBA non nota"
    squadre = {x["a"] for x in ev if x.get("a")}
    cambi = sum(1 for x in ev if x["tipo"] != "avvio")
    return f"{len(squadre)} {'squadra' if len(squadre) == 1 else 'squadre'}" + (f" · {cambi} {'cambio' if cambi == 1 else 'cambi'}" if cambi else " · nessun cambio")


def dati(gid: int, ora: datetime | None = None) -> dict:
    ora = ora or datetime.now(timezone.utc)
    g = db.get_giocatore(gid)
    if not g:
        raise ValueError("giocatore non trovato")
    stagione = settings.stagione_corrente()
    fanta = eventi_fanta(gid)
    nba = eventi_nba(g.get("espn_id"), g.get("nome_bref"))
    partite = partite_media(g.get("espn_id"))             # v7.24.0: la media in ogni squadra
    medie_fanta(fanta, partite)
    medie_nba(nba, partite)
    primo = dati_dal()
    pos = db._q("SELECT posizioni FROM posizioni_attuali WHERE giocatore_id = %s", (gid,), one=True) if _c_e("posizioni_attuali") else None
    eleg = [r for r in ("PG", "SG", "SF", "PF", "C") if r in set(((pos or {}).get("posizioni") or "").split(","))]
    eta = None
    if g.get("data_nascita"):
        dn, oggi = g["data_nascita"], ora.astimezone(ROMA).date()
        eta = oggi.year - dn.year - ((oggi.month, oggi.day) < (dn.month, dn.day))
    c = db._q("SELECT * FROM contratti WHERE giocatore_id = %s AND attivo LIMIT 1", (gid,), one=True)
    if c:
        anni = int(c["anni_originali"]) - (int(stagione) - int(c["stagione_firma"]))
        fine = int(c["stagione_firma"]) + int(c["anni_originali"]) - 1
        contratto = "10-day" if c["tipo"] == "10day" else f"{c['importo']}M × {max(anni, 0)}"
        fino = ("contratto di 10 giorni" if c["tipo"] == "10day" else
                f"fino al {_stag(fine)} · firmato nel {_stag(c['stagione_firma'])}" + (" · rookie" if c["tipo"] == "rookie" else ""))
        fanta_ora = (tm.get_team_by_id(c["team_id"]) or {}).get("nome", c["team_id"])
    else:
        contratto, fino, fanta_ora = "—", "free agent", "Free agent"
    nba_ora = nba[-1]["titolo"] if nba else "squadra NBA non nota"
    foto = os.path.join(FOTO_DIR, f"{g['espn_id']}.png") if g.get("espn_id") else ""
    return {
        "nome": g["nome_common"], "posizioni": ", ".join(eleg) or "posizioni non registrate", "eta": eta,
        "foto": foto if foto and os.path.exists(foto) else "",
        "iniziali": "".join(p[0] for p in g["nome_common"].split()[:2]).upper(),
        "ora": {"fanta": fanta_ora, "nba": nba_ora, "contratto": contratto, "fino": fino},
        "dal": f"{DAL:%d/%m/%Y}", "righe": righe_timeline(fanta, nba),
        "breve": {"fanta": _breve_fanta(fanta), "nba": _breve_nba(nba),
                  "fanta_medie": medie_squadre(fanta, "team"), "nba_medie": medie_squadre(nba, "a")},
        "dati_dal": primo,
        "aggiornato": f"{ora.astimezone(ROMA):%d/%m alle %H:%M}",
    }



def _togli(path: str) -> None:
    """Cancella il PNG temporaneo (vuoto) di una compilazione Typst non riuscita."""
    try:
        os.unlink(path)
    except OSError:
        pass

async def genera_png(gid: int) -> str:
    d = dati(gid)
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.close()
    cmd = ["typst", "compile", "--root", "/", "--ppi", str(PPI), "--input", "dati=" + json.dumps(d, ensure_ascii=False, default=str),
           os.path.abspath(TEMPLATE), tmp.name]
    try:                                 # libreria Typst dalla v6.24.0
        await asyncio.to_thread(typst_compila.esegui, cmd)
    except Exception as err:
        logger.error("Typst carriera: %s", err)
        _togli(tmp.name)                 # niente PNG vuoti lasciati in /tmp
        raise
    return tmp.name


# ── comando ───────────────────────────────────────────────────────────────────

async def _manda(msg, gid: int):
    try:
        path = await genera_png(gid)
    except Exception as err:
        logger.exception("Carriera %s", gid)
        await msg.reply_text(f"❌ Non riesco a disegnare la carriera: {e(str(err)[:200])}", parse_mode="HTML")
        return
    try:
        nome = (db.get_giocatore(gid) or {}).get("nome_common", "")
        with open(path, "rb") as f:
            await msg.reply_photo(photo=f, caption=f"📜 Carriera di {nome} dal 25/07/2026")
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


async def cmd_carriera(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    testo = " ".join(context.args or []).strip()
    if not testo:
        await msg.reply_text("Uso: /carriera GIOCATORE — i movimenti nel fantabasket e nella NBA dal 25/07/2026. Es: /carriera Brunson")
        return
    from handlers.posizioni import _cerca_giocatori
    trovati, esatto = _cerca_giocatori(testo)
    if not trovati:
        await msg.reply_text("Nessun giocatore con questo nome.")
        return
    if esatto and len(trovati) == 1:
        await _manda(msg, trovati[0]["id"])
        return
    from shared import pagine as PG                    # v7.25.0: a pagine (prima tagliava a 8 senza dirlo)
    await PG.manda(msg, context, [(x["nome_common"], f"car:{x['id']}") for x in trovati],
                   "Quale giocatore?" if esatto else "Non trovo il nome esatto: intendevi?")


async def cb_carriera(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    try:
        gid = int(q.data.split(":")[1])
    except (IndexError, ValueError):
        return
    try:
        await q.edit_message_reply_markup(reply_markup=None)
    except Exception:
        ingoiato()
    await _manda(q.message, gid)


def get_handlers() -> list:
    return [CommandHandler("carriera", cmd_carriera), CallbackQueryHandler(cb_carriera, pattern=r"^car:\d+$")]
