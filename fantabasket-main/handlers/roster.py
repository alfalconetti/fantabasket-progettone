"""
Generazione roster PNG tramite Typst.

/roster_png [team_id] — genera il roster come immagine e lo manda in chat.
Se team_id è omesso, usa il team del GM che chiama il comando.

Loghi: config/loghi/{team_id}_logo.png
Template: roster.typ nella root del bot
"""
import asyncio
import logging
import os
import typst_compila
import math as _math


def _luminanza(hex_color: str) -> float:
    """Luminanza relativa WCAG."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
    def lin(v): return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _text_on(hex_color: str) -> str:
    """Colore testo leggibile su sfondo dato (WCAG, soglia 0.179).
    Stringa vuota → sfondo chiaro di default → testo scuro."""
    if not hex_color or not hex_color.startswith("#"):
        return "#1a1a1a"
    try:
        return "#f0f0f0" if _luminanza(hex_color) < 0.179 else "#1a1a1a"
    except Exception:
        return "#1a1a1a"


def _text_on_muted(hex_color: str) -> str:
    """Colore testo muted leggibile su sfondo dato — garantisce ratio >= 2.5."""
    if not hex_color or not hex_color.startswith("#"):
        return "#555555"
    try:
        lum = _luminanza(hex_color)
        if lum < 0.179:
            # Sfondo scuro — partiamo da grigio chiaro e schiarimo se necessario
            for candidate in ("#bbbbbb", "#cccccc", "#dddddd", "#eeeeee", "#f0f0f0"):
                if _contrasto(candidate, hex_color) >= 2.5:
                    return candidate
            return "#f0f0f0"
        else:
            # Sfondo chiaro — partiamo da grigio scuro e scuriamo se necessario
            for candidate in ("#555555", "#444444", "#333333", "#222222", "#1a1a1a"):
                if _contrasto(candidate, hex_color) >= 2.5:
                    return candidate
            return "#1a1a1a"
    except Exception:
        return "#555555"


DEFAULT_HEADER = "#1A237E"


def _hex_ok(x) -> bool:
    return isinstance(x, str) and len(x) == 7 and x.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in x[1:])


def _mescola(hex_color: str, verso: str, quota: float) -> str:
    """Come lighten/darken di Typst sui colori RGB: verso il bianco (lighten) o il nero (darken)."""
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    t = 255 if verso == "bianco" else 0
    return "#" + "".join(f"{round(v + (t - v) * quota):02x}" for v in c)


def colori_effettivi(team: dict) -> dict:
    """I colori che finiscono davvero nell'immagine (v6.1.0): quelli scelti con /palette, oppure quelli
    automatici che il template ricava dal colore dell'intestazione. Servono per scegliere il colore del
    testo sopra ogni sfondo (chiaro o scuro, sempre leggibile) e per l'anteprima di /palette."""
    p = team.get("colore_header") if _hex_ok(team.get("colore_header")) else DEFAULT_HEADER
    scelto = lambda k: team.get(k) if _hex_ok(team.get(k)) else ""
    dark = _mescola(p, "nero", 0.20)
    sez = scelto("colore_sezione") or _mescola(p, "bianco", 0.85)
    return {
        "header": p, "dark": dark,
        "riga1": scelto("colore_riga1") or _mescola(p, "bianco", 0.75),
        "riga2": scelto("colore_riga2") or "#ffffff",
        "sezione": sez,
        "footer": scelto("colore_sezione") or dark,
        "pick": scelto("colore_pick") or _mescola(p, "bianco", 0.90),
        "diritti": scelto("colore_diritti") or _mescola(p, "bianco", 0.95),
    }


def input_colori(team: dict) -> list[str]:
    """Gli --input dei colori per roster.typ e assets.typ: sfondi e, per ognuno, il testo leggibile."""
    c = colori_effettivi(team)
    scelto = lambda k: team.get(k) if _hex_ok(team.get(k)) else ""
    coppie = {
        "colore_header": c["header"],
        "colore_riga1": scelto("colore_riga1"), "colore_riga2": scelto("colore_riga2"),
        "colore_sezione": scelto("colore_sezione"), "colore_pick": scelto("colore_pick"),
        "colore_diritti": scelto("colore_diritti"),
        "text_on_header": _text_on(c["header"]), "text_on_header_muted": _text_on_muted(c["header"]),
        "text_on_dark": _text_on(c["dark"]), "text_on_dark_muted": _text_on_muted(c["dark"]),
        "text_on_riga1": _text_on(c["riga1"]), "text_on_riga2": _text_on(c["riga2"]),
        "text_on_sezione": _text_on(c["sezione"]), "text_on_sezione_muted": _text_on_muted(c["sezione"]),
        "text_on_footer": _text_on(c["footer"]), "text_on_footer_muted": _text_on_muted(c["footer"]),
        "text_on_pick": _text_on(c["pick"]), "text_on_pick_muted": _text_on_muted(c["pick"]),
        "text_on_dir": _text_on(c["diritti"]),
    }
    out = []
    for k, v in coppie.items():
        out += ["--input", f"{k}={v}"]
    return out


def _footer_color(colore_primario: str, colore_sezione: str) -> str:
    """Colore effettivo del footer: c_sezione se impostato, altrimenti c_dark (primary.darken(20%))."""
    if colore_sezione and colore_sezione.startswith("#"):
        return colore_sezione
    # Simula darken(20%): mescola con nero
    h = colore_primario.lstrip("#")
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    r2, g2, b2 = int(r * 0.8), int(g * 0.8), int(b * 0.8)
    return f"#{r2:02x}{g2:02x}{b2:02x}"


import tempfile

from telegram import Update
from telegram.ext import ContextTypes, CommandHandler

import database as db
import settings
import teams as tm
from settings import solo_privato
from utils import cognome as _cognome

logger = logging.getLogger(__name__)

# Risoluzione (v6.4.4, Luca 23/10: «sempre un filo sgranate»): senza --ppi Typst usa 144, cioè un
# roster largo 600 pixel che il telefono ingrandisce. Roster 300pt × 288 = 1200 px, asset 420pt × 240
# = 1400 px; anche gli asset più lunghi (~700pt) restano sotto i 2560 px oltre cui Telegram rimpicciolisce.
PPI_ROSTER = 288
PPI_ASSETS = 240
TYPST_TEMPLATE  = os.path.join(os.path.dirname(__file__), "..", "roster.typ")
ASSETS_TEMPLATE = os.path.join(os.path.dirname(__file__), "..", "assets.typ")
LOGHI_DIR       = os.environ.get("LOGHI_DIR", "/config/loghi")


# ── helpers ───────────────────────────────────────────────────────────────────

def _logo_path(team_id: str) -> str:
    """Restituisce il path del logo se esiste (png o jpg), stringa vuota altrimenti."""
    for ext in ("png", "jpg", "jpeg", "webp"):
        path = os.path.join(LOGHI_DIR, f"{team_id}_logo.{ext}")
        if os.path.exists(path):
            return path
    return ""


def _flag(r: dict) -> str:
    """N=normale, A=RFA, R0-R3=rookie anno I-IV dello scale."""
    if r.get("tipo_contratto") == "rookie":
        scala = int(r.get("anni_scala") or 0)
        return f"R{min(scala, 3)}"
    return "N"


def _eta(data_nascita, al=None) -> int | None:
    """Età in anni compiuti, oggi o al giorno `al` (date o datetime: /roster a una data, v6.13.0)."""
    if not data_nascita:
        return None
    try:
        from datetime import date, datetime as _dt
        oggi = al.date() if isinstance(al, _dt) else (al or date.today())
        dn   = data_nascita if isinstance(data_nascita, date) else date.fromisoformat(str(data_nascita))
        return oggi.year - dn.year - ((oggi.month, oggi.day) < (dn.month, dn.day))
    except Exception:
        return None


# Colori fissi per tipo giocatore — devono corrispondere a quelli in roster.typ/assets.typ
_COLORI_TIPO = {
    "R0": "#1565C0",
    "R1": "#2E7D32",
    "R2": "#F57F17",
    "R3": "#6A1B9A",
    "A":  "#E65100",
    "D":  "#00838F",   # 10-day
    "N":  None,
}
_BADGE_SOGLIA = 2.5  # ratio WCAG minimo; sotto questo → badge bianco

def _lum(hex_color: str) -> float:
    """Luminanza relativa WCAG di un colore hex."""
    if not hex_color or not hex_color.startswith("#") or len(hex_color) < 7:
        return 0.0
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
    def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

def _contrasto(c1: str, c2: str) -> float:
    """Contrasto WCAG tra due colori hex."""
    l1, l2 = _lum(c1), _lum(c2)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)

def _needs_badge(flag: str, colore_riga: str) -> bool:
    """True se il testo colorato ha contrasto insufficiente con lo sfondo riga."""
    colore_testo = _COLORI_TIPO.get(flag)
    if not colore_testo or not colore_riga:
        return False
    return _contrasto(colore_testo, colore_riga) < _BADGE_SOGLIA

_ORDINE_RUOLI = {"PG": 0, "SG": 1, "SF": 2, "PF": 3, "C": 4}


def _ruoli_e_posizioni(team_id: str, stagione: str, as_of=None) -> tuple[dict, dict]:
    """(ruoli ufficiali {gid: 'PG'}, posizioni eleggibili {gid: 'PG,SG'}),
    eventualmente alla data as_of (event log cambi_ruolo / posizioni_eleggibili)."""
    filtro, params = ("AND timestamp <= %s", (as_of.isoformat(),)) if as_of else ("", ())
    try:
        ruoli = {r["giocatore_id"]: r["ruolo_a"] for r in db._q(
            f"""SELECT DISTINCT ON (giocatore_id) giocatore_id, ruolo_a FROM cambi_ruolo
                WHERE team_id = %s AND stagione = %s {filtro}
                ORDER BY giocatore_id, timestamp DESC, id DESC""",
            (team_id, stagione) + params, many=True) or []}
        posizioni = {r["giocatore_id"]: r["posizioni"] for r in db._q(
            f"""SELECT DISTINCT ON (giocatore_id) giocatore_id, posizioni FROM posizioni_eleggibili
                WHERE TRUE {filtro}
                ORDER BY giocatore_id, timestamp DESC, id DESC""",
            params, many=True) or []}
    except Exception as e:
        logger.warning("Ruoli/posizioni per il roster non disponibili: %s", e)
        return {}, {}
    return ruoli, posizioni


def _cambi_usati(team_id: str, stagione: str) -> str:
    """Cambi ruolo ordinari usati nella stagione, es. '1/2'."""
    try:
        n = db._qval("SELECT count(*) FROM cambi_ruolo WHERE team_id = %s AND stagione = %s "
                     "AND tipo = 'ordinario'", (team_id, stagione)) or 0
    except Exception:
        n = 0
    from shared import regole
    return f"{n}/{regole.max_cambi_ordinari()}"


def _build_giocatori_str(roster: list, contratti: list, team_colori: dict = None,
                         ruoli: dict = None, posizioni: dict = None, fm: dict = None,
                         fm_altra: set = None, nba: dict = None) -> str:
    """
    Costruisce la stringa giocatori per Typst:
    "Nome|importo|anni_res|flag|importo_orig|badge|ruolo|eleggibili;..."
    - 5° campo importo_orig: presente se ha_dpe
    - 6° campo badge: 'badge' se il contrasto testo-sfondo è insufficiente
    - 7° campo ruolo ufficiale, 8° posizioni eleggibili ("SF/PF")
    - 9° campo fantamedia ("23.4", "—" se manca)
    - 10° campo "x" per chi sta fuori dai 15 (DPE che libera lo slot, 10-day): in fondo, dopo le
      15 righe e una riga più spessa
    - con `nba` (giocatore_id → dict, solo /roster, v6.13.0): 11°-15° sigla e colore della squadra NBA,
      logo, età, foto; 16° % di partite giocate da quando è nella squadra (v6.16.0) (vuoti se non ci sono)
    Ordinamento: importo_originale DESC, cognome ASC; quando TUTTI i giocatori
    hanno un ruolo ufficiale: ruolo (PG, SG, SF, PF, C), poi importo, poi cognome.
    Flag: N=normale, A=RFA, R0-R3=rookie anno I-IV scale
    """
    ruoli, posizioni, fm = ruoli or {}, posizioni or {}, fm or {}
    stagione_int = int(settings.stagione_corrente())
    righe = []
    per_importo = lambda x: (-(x.get("importo_originale") or x.get("importo") or 0), _cognome(x["nome_common"]))
    tutti_dichiarati = bool(roster) and all(ruoli.get(x["giocatore_id"]) for x in roster)
    chiave = (lambda x: (_ORDINE_RUOLI.get(ruoli.get(x["giocatore_id"]), 9),) + per_importo(x)) \
        if tutti_dichiarati else per_importo
    ordinati = sorted(roster, key=chiave)
    fuori = lambda x: x.get("tipo_contratto") == "10day" or (x.get("ha_dpe") and x.get("occupa_slot") is False)
    base = [x for x in ordinati if not fuori(x)]
    extra = sorted((x for x in ordinati if fuori(x)), key=lambda x: x.get("tipo_contratto") == "10day")
    posti = [(i, x, "") for i, x in enumerate(base)] + \
            [(max(15, len(base)) + k, x, "x") for k, x in enumerate(extra)]   # indice della riga su Typst
    for idx, r, fuori_15 in posti:
        importo      = r.get("importo", 0)
        importo_orig = r.get("importo_originale", importo)
        ha_dpe       = r.get("ha_dpe", False)
        tipo         = r.get("tipo_contratto", "normale")

        # anni calcolati per tutti, anche i rookie (v3.11.0): 0 = contratto finito (x0)
        anni_orig = r.get("anni_originali", 1)
        s_firma   = int(r.get("stagione_firma") or stagione_int)
        anni_res  = max(0, anni_orig - (stagione_int - s_firma))
        if tipo == "10day":
            flag = "D"                                   # 10-day: niente cap, niente anni
        elif anni_res == 0 and r.get("rfa"):
            flag = "A"                                   # RFA dichiarato
        elif tipo == "rookie":
            flag = f"R{min(max(int(r.get('anni_scala') or 0), 0), 3)}"
        else:
            flag = "N"

        nome = r["nome_common"].replace("|", " ").replace(";", " ")
        # Badge: calcolato sulla riga specifica dove finisce il giocatore
        # indice pari (0,2,4...) → colore_riga1, dispari → colore_riga2
        eff = colori_effettivi(team_colori or {})
        # Typst usa calc.odd(i): i dispari → _ton_r1/colore_riga1, i pari → colore_riga2
        sfondo_riga = eff["riga2"] if idx % 2 == 0 else eff["riga1"]
        badge = "badge" if (_needs_badge(flag, sfondo_riga)
                            or (ha_dpe and _contrasto("#C62828", sfondo_riga) < _BADGE_SOGLIA)) else ""
        ruolo = ruoli.get(r["giocatore_id"], "")
        eleg  = (posizioni.get(r["giocatore_id"]) or "").replace(",", "/")
        dpe   = importo_orig if ha_dpe else ""
        media = fm.get(r["giocatore_id"])
        fm_txt = f"{media:.1f}" if media is not None else "—"
        if media is not None and r["giocatore_id"] in (fm_altra or set()):
            fm_txt += "*"                     # dell'altra stagione (rookie a inizio stagione)
        if flag == "D":
            importo, anni_res = "10d", "–"
        riga = f"{nome}|{importo}|{anni_res}|{flag}|{dpe}|{badge}|{ruolo}|{eleg}|{fm_txt}|{fuori_15}"
        if nba is not None:
            x = nba.get(r["giocatore_id"]) or {}
            riga += "|" + "|".join(str(x.get(k) or "").replace("|", " ").replace(";", " ")
                                   for k in ("sigla", "colore", "logo", "eta", "foto", "pg"))
        righe.append(riga)
    return ";".join(righe)


from shared.miniature import miniatura   # noqa: E402  (v6.22.0: in shared, anche per loucabot)


def _fantamedie_roster(roster: list, stagione: str, as_of=None) -> tuple[dict, set, str, str]:
    """Fantapunti (colonna FP di /roster e /assets): stessa stagione per tutta la lega (quella in corso da quando
    almeno metà dei giocatori sotto contratto ce l'ha). Chi in quella stagione non ce l'ha (v5.4.2: i rookie a inizio
    stagione) mostra quella dell'altra stagione con l'asterisco; "—" chi non ce l'ha in nessuna. Roster a una data:
    tutto a quella data. → (fm, fm_altra, fm_label, fm_nota)."""
    fm_altra, fm_nota = set(), ""
    try:
        stagione_fm = db.stagione_fantamedia(as_of)
        ids = [r["giocatore_id"] for r in roster]
        fm = db.fantamedie(ids, stagione_fm, as_of)
        # solo a inizio stagione (si mostra ancora la stagione prima): chi non ce l'ha prende quella in corso
        corrente = str(int(stagione) + 1) if as_of is None else str(as_of.year + 1 if as_of.month >= 7 else as_of.year)
        altra = str(int(stagione_fm) + 1)
        extra = db.fantamedie([i for i in ids if i not in fm], altra, as_of) if altra == corrente else {}
        if extra:
            fm.update(extra)
            fm_altra = set(extra)
            fm_nota = f"* = FP {int(altra) - 1 - 2000:02d}-{int(altra) - 2000:02d}"
        fm_label = f"FP {int(stagione_fm) - 1 - 2000:02d}-{int(stagione_fm) - 2000:02d}"
    except Exception as e:
        logger.warning("Fantapunti per il roster: %s", e)
        fm, fm_label = {}, "FP"
    return fm, fm_altra, fm_label, fm_nota


def _nba_ed_eta(roster: list, as_of=None, mini: bool = False) -> dict:
    """Per /roster (v6.13.0, Luca 31/10): squadra NBA (sigla, colore, logo), età e foto di ogni giocatore, oggi o
    alla data di /roster: la squadra NBA a quell'istante con la stessa storia di /carriera (roster ESPN e
    Basketball-Reference), l'età a quel giorno, la foto ESPN di loucabot (config/foto/<id ESPN>.png)."""
    from datetime import datetime as _dt, timezone as _tz
    from handlers import carriera as CAR
    from shared import squadre_nba as SN
    quando = as_of or _dt.now(_tz.utc)
    ids = [r["giocatore_id"] for r in roster]
    if not ids:
        return {}
    try:
        info = {x["id"]: x for x in db._q("SELECT id, espn_id, nome_bref, data_nascita FROM giocatori WHERE id = ANY(%s)",
                                         (ids,), many=True) or []}
    except Exception as e:
        logger.warning("Squadre NBA per il roster: %s", e)
        return {}
    out = {}
    for gid in ids:
        x = info.get(gid) or {}
        sigla, dal = None, None
        try:
            sigla, dal = CAR.squadra_nba_dal(x.get("espn_id"), x.get("nome_bref"), quando)
        except Exception as e:
            logger.warning("Squadra NBA di %s: %s", gid, e)
        pg = ""
        try:
            pg = percentuale_giocate(x.get("espn_id"), SN.sigla(sigla), dal, quando)
        except Exception as e:
            logger.warning("%% di partite giocate di %s: %s", gid, e)
        sq = SN.squadra(sigla) or {}
        foto = os.path.join(CAR.FOTO_DIR, f"{x['espn_id']}.png") if x.get("espn_id") else ""
        eta = _eta(x.get("data_nascita"), as_of)
        foto = foto if foto and os.path.exists(foto) else ""
        logo = sq.get("logo", "")
        if mini:                                   # PDF dei roster: foto e loghi piccoli
            foto, logo = (miniatura(foto, 120, jpeg=True) if foto else ""), (miniatura(logo, 64) if logo else "")
        out[gid] = {"sigla": sq.get("sigla", ""), "colore": sq.get("colore", ""), "logo": logo,
                    "eta": "" if eta is None else eta, "foto": foto,
                    "pg": "" if pg is None else pg}
    return out


def percentuale_giocate(espn: str | None, sigla: str | None, dal, al) -> int | None:
    """% G di /roster (Luca, 01/11): partite in cui è entrato in campo, su quelle finite della sua squadra NBA di
    adesso (o di quella data) **da quando è in quella squadra**, nella stagione NBA in corso. None se non si può dire
    (senza squadra, senza id ESPN, squadra senza partite finite)."""
    if not espn or not sigla:
        return None
    from datetime import datetime as _dt, timedelta as _td
    from zoneinfo import ZoneInfo
    et = ZoneInfo("America/New_York")
    fine = (al.astimezone(et) if isinstance(al, _dt) else al)
    fine = fine.date() if isinstance(fine, _dt) else fine
    inizio = dal.astimezone(et).date() if isinstance(dal, _dt) else (dal or fine - _td(days=400))
    stagione = str(fine.year if fine.month >= 7 else fine.year - 1)     # stagione della lega (2026 = 2026-27)
    r = db._q("""SELECT COUNT(*) AS partite,
                        COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM nba_tabellini t WHERE t.partita = p.espn_id
                                                       AND t.atleta = %s AND t.giocato)) AS giocate
                 FROM nba_partite p
                 WHERE p.stagione = %s AND p.tipo IN (2, 3, 5) AND p.stato = 'STATUS_FINAL'
                   AND (p.casa = %s OR p.trasferta = %s) AND p.data_et >= %s AND p.data_et <= %s""",
              (espn, stagione, sigla, sigla, inizio, fine), one=True) or {}
    if not r.get("partite"):
        return None
    return round(100 * int(r["giocate"]) / int(r["partite"]))


def _fine_10day(team_id: str) -> str:
    """Scadenza del 10-day in corso della squadra, per la legenda ("" se non c'è)."""
    try:
        from handlers.dieci_giorni import attivo_squadra, breve_scadenza
        a = attivo_squadra(team_id)
        if a and a["scadenza_10day"]:
            return breve_scadenza(a["scadenza_10day"])
    except Exception as e:
        logger.warning("Scadenza 10-day per il roster: %s", e)
    return ""


async def _genera_roster_png(team: dict, stagione: str, as_of=None, formato: str = "png", ppi: int = PPI_ROSTER) -> str:
    """
    Genera il PNG del roster tramite Typst (o il PDF, `formato="pdf"`, con foto e loghi in miniatura, per /pdf_roster).
    as_of: datetime opzionale — se presente, mostra il roster a quella data.
    """
    team_id = team["id"]

    # Roster: attuale o storico
    if as_of:
        roster    = db.get_roster_team_at(team_id, as_of.isoformat())
        contratti = db.get_contratti_team_at(team_id, as_of.isoformat())
    else:
        roster    = db.get_roster_team(team_id)
        contratti = db.get_contratti_team(team_id)

    ruoli, posizioni = _ruoli_e_posizioni(team_id, stagione, as_of)
    fm, fm_altra, fm_label, fm_nota = _fantamedie_roster(roster, stagione, as_of)
    nba = _nba_ed_eta(roster, as_of, mini=formato == "pdf")
    giocatori_str = _build_giocatori_str(roster, contratti, team_colori=team,
                                         ruoli=ruoli, posizioni=posizioni, fm=fm, fm_altra=fm_altra, nba=nba)

    # Salary cap
    cap_contratti = db.cap_roster(roster)          # x0 esclusi, RFA dichiarati inclusi (v3.11)
    impatti       = db.get_impatto_taglio_team(team_id, stagione)
    if as_of:                                      # v7.35.4: a una data, dal registro (stagione, DPE e tagli di allora)
        impatti       = db.get_impatto_taglio_team_at(team_id, str(db.stagione_al(as_of)), as_of.isoformat())
        cap_contratti = db.cap_at(team_id, as_of.isoformat()) - sum(i.get("importo", 0) for i in impatti)
    cap_impatto   = sum(i.get("importo", 0) for i in impatti)
    cap_totale    = cap_contratti + cap_impatto
    salary        = str(cap_totale)
    salary_detail = f"{cap_contratti}+{cap_impatto}" if cap_impatto > 0 else str(cap_contratti)

    # Età media: oggi, o a quella data (v6.13.0)
    eta_list = [_eta(r.get("data_nascita"), as_of) for r in roster]
    eta_list = [e for e in eta_list if e is not None]
    eta_str  = f"{sum(eta_list)/len(eta_list):.1f}" if eta_list else "—"

    # Colori: input_colori(team) più sotto

    # Logo
    logo = _logo_path(team_id)
    if formato == "pdf":
        logo = miniatura(logo, 256)

    # Tagli e cambi ruolo — placeholder, da collegare a DB quando implementato
    stagione_str = settings.stagione_corrente()
    from shared import regole
    _tagli_used  = db.get_tagli_gratuiti_usati(team["id"], stagione_str)
    tagli_usati  = f"{_tagli_used}/{regole.max_tagli_gratuiti()}"
    cambi_usati  = _cambi_usati(team["id"], stagione)

    # Genera in file temporaneo
    tmp = tempfile.NamedTemporaryFile(suffix=f".{formato}", delete=False)
    tmp.close()

    cmd = [
        "typst", "compile",
        "--input", f"team_nome={team['nome']}",
        "--input", f"team_gm={team.get('gm_nome', '')}",
        *input_colori(team),
        "--input", f"salary_cap={salary}",
        "--input", f"salary_detail={salary_detail}",
        "--input", f"eta_media={eta_str}",
        "--input", f"tagli_usati={tagli_usati}",
        "--input", f"cambi_usati={cambi_usati}",
        "--input", f"logo_path={logo}",
        "--input", f"giocatori={giocatori_str}",
        "--input", f"fm_label={fm_label}",
        "--input", f"fm_nota={fm_nota}",
        "--input", f"fine_10day={'' if as_of else _fine_10day(team_id)}",
        "--input", f"quando={_quando(as_of)}", "--input", f"quando_passato={'1' if as_of else ''}",
        "--root", "/", "--ppi", str(ppi),
        os.path.abspath(TYPST_TEMPLATE),
        tmp.name,
    ]

    # Typst in un thread: mentre compila il bot continua a rispondere (prima lo bloccava); libreria dalla v6.24.0
    try:
        await asyncio.to_thread(typst_compila.esegui, cmd)
    except Exception as err:
        logger.error("Typst roster: %s", err)
        _togli(tmp.name)                 # niente PNG vuoti lasciati in /tmp
        raise

    return tmp.name



def _quando(as_of=None) -> str:
    """A quando si riferisce l'immagine (v7.19.0, Luca 18/11: «va sempre scritto di quando è»): oggi data e ora di
    adesso, a una data passata (event sourcing) il giorno chiesto, non quello in cui è stata generata."""
    if as_of:
        return f"com'era al {as_of.strftime('%d/%m/%Y')}"
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return "al " + datetime.now(ZoneInfo("Europe/Rome")).strftime("%d/%m/%Y · %H:%M")


def _togli(path: str) -> None:
    """Cancella il PNG temporaneo (vuoto) di una compilazione Typst non riuscita."""
    try:
        os.unlink(path)
    except OSError:
        pass

# ── handler ───────────────────────────────────────────────────────────────────

async def cmd_roster(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /roster [team_id] [DD-MM-YY]

    Genera il roster come PNG.
    - team_id: default = squadra del GM che chiama
    - data:    default = oggi (roster attuale)
               se specificata, mostra il roster a quella data (event sourcing)
    """
    user = update.effective_user
    args = context.args or []

    # Parsing argomenti: team_id e/o data in qualsiasi ordine
    team    = None
    as_of   = None  # datetime o None

    for arg in args:
        # Prova a parsare come data DD-MM-YYYY o DD-MM-YY
        from datetime import datetime, timezone
        from shared.date_comandi import leggi_data, fine_giorno
        g = leggi_data(arg) if arg[:1].isdigit() else None
        if g:
            as_of = fine_giorno(g)          # v8.38.0: fine del giorno a Roma (prima: 23:59 UTC = 00:59 del giorno dopo)
            continue
        # Altrimenti è un team_id o nome squadra/GM
        team = tm.get_team_by_query(arg)
        if not team:
            await update.effective_message.reply_text(f"❌ Team '{arg}' non trovato.")
            return

    # Default team = squadra del GM
    if team is None:
        team = tm.get_team_by_gm(user.id)
        if not team:
            await update.effective_message.reply_text(
                "⛔ Non sei registrato come GM. Usa /roster <team_id>."
            )
            return

    if as_of:
        from datetime import datetime, timezone
        now = datetime.now(tz=timezone.utc)
        if as_of > now:
            await update.effective_message.reply_text("❌ La data non può essere nel futuro.")
            return
        prima = db.get_prima_transazione()
        if prima and as_of < prima:
            await update.effective_message.reply_text(
                f"❌ Nessun dato disponibile prima del {prima.strftime('%d/%m/%Y')}."
            )
            return

    stagione = settings.stagione_corrente()
    data_label = as_of.strftime("%d/%m/%Y") if as_of else "attuale"
    await update.effective_message.reply_text(
        f"⏳ Generazione roster <b>{team['nome']}</b> — {data_label}...",
        parse_mode="HTML",
    )

    # Controlla roster non vuoto prima di invocare Typst
    if as_of:
        roster_check = db.get_roster_team_at(team["id"], as_of.isoformat())
    else:
        roster_check = db.get_roster_team(team["id"])
    if not roster_check:
        await update.effective_message.reply_text(
            f"⚠️ Nessun giocatore nel roster di <b>{team['nome']}</b>"
            + (f" al {data_label}" if as_of else "") + ".",
            parse_mode="HTML",
        )
        return

    png_path = None
    try:
        png_path = await _genera_roster_png(team, stagione, as_of=as_of)
        caption = f"🏀 {team['nome']} — Stagione {db.stagione_al(as_of) if as_of else stagione}"
        if as_of:
            caption += f"\n📅 al {data_label}"
        with open(png_path, "rb") as f:
            await update.effective_message.reply_photo(photo=f, caption=caption)
    except Exception as e:
        logger.error("Errore roster %s: %s", team["id"], e)
        await update.effective_message.reply_text(f"❌ Errore: {e}")
    finally:
        if png_path and os.path.exists(png_path):
            os.unlink(png_path)


def _build_picks_str(picks: list, team_id: str, stepien: bool = True) -> str:
    """Costruisce la stringa pick per Typst: 'anno|round|by|S;...'
    (S = propria 1st bloccata dalla Stepien Rule).
    Include tutti gli anni da stagione+1 a max_pick_anno anche se vuoti.
    """
    stagione_int = int(settings.stagione_corrente())
    max_anno     = db.get_max_pick_anno() or stagione_int + 1

    # Indice picks per anno
    picks_per_anno: dict[int, list] = {a: [] for a in range(stagione_int + 1, max_anno + 1)}
    for p in picks:
        anno = int(p["anno"])
        if anno in picks_per_anno:
            picks_per_anno[anno].append(p)

    from validators.trade import anni_1st_bloccate_stepien
    bloccate_stepien = anni_1st_bloccate_stepien(team_id) if stepien else set()     # a una data passata: niente tag

    righe = []
    for anno in sorted(picks_per_anno):
        anno_picks = picks_per_anno[anno]
        if not anno_picks:
            righe.append(f"{anno}||")  # anno vuoto — Typst mostra cella senza pick
        else:
            for p in anno_picks:
                rnd = "1st" if p["round"] == 1 else "2nd"
                if p.get("proprietario_orig") == team_id:
                    by = "Propria"
                else:
                    t = tm.get_team_by_id(p.get("proprietario_orig", ""))
                    by = t["nome"] if t else p.get("proprietario_orig", "")
                stepien = "S" if (p["round"] == 1 and by == "Propria"
                                  and anno in bloccate_stepien) else ""
                righe.append(f"{anno}|{rnd}|{by}|{stepien}")
    return ";".join(righe)


def _build_diritti_str(diritti: list) -> str:
    """Costruisce la stringa diritti per Typst: 'Nome (#NN AAAA), ...'"""
    parts = []
    fp = db.fp_testo([d.get("giocatore_id") for d in diritti])       # v6.19.0: la fantamedia, o «—»
    for d in diritti:
        pick = d.get("pick_numero", "?")
        anno = d.get("anno_draft", "?")
        parts.append(f"{d['nome_common']} (#{pick} {anno} · {fp.get(d.get('giocatore_id'), 'FP —')})")
    return ", ".join(parts)


def _diritti_con_nome(diritti: list) -> list:
    """Le righe di rookie di get_diritti_at non hanno il nome: lo aggiunge (per /assets a una data)."""
    ids = [d["giocatore_id"] for d in diritti if d.get("giocatore_id")]
    nomi = {x["id"]: x["nome_common"] for x in (db._q("SELECT id, nome_common FROM giocatori WHERE id = ANY(%s)",
                                                       (ids,), many=True) or [])} if ids else {}
    return [{**d, "nome_common": d.get("nome_common") or nomi.get(d.get("giocatore_id"), "?")} for d in diritti]


async def _genera_assets_png(team: dict, stagione: str, as_of=None, formato: str = "png") -> str:
    """Genera il PNG assets (roster + pick + diritti) tramite Typst; a una data (`as_of`, v6.21.0: roster, contratti,
    pick e diritti di quel momento, dal registro) e in PDF (`formato="pdf"`, logo in miniatura) per /pdf_assets."""
    team_id = team["id"]

    if as_of:
        roster    = db.get_roster_team_at(team_id, as_of.isoformat())
        contratti = db.get_contratti_team_at(team_id, as_of.isoformat())
        picks     = sorted(db.get_pick_at(team_id, as_of.isoformat()), key=lambda p: (int(p["anno"]), p["round"]))
        diritti   = _diritti_con_nome(db.get_diritti_at(team_id, as_of.isoformat()))
    else:
        roster   = db.get_roster_team(team_id)
        contratti = db.get_contratti_team(team_id)
        picks    = db.get_pick_team(team_id)
        diritti  = db.get_diritti_2nd_team(team_id)

    ruoli, posizioni = _ruoli_e_posizioni(team_id, stagione, as_of)
    fm, fm_altra, fm_label, fm_nota = _fantamedie_roster(roster, stagione, as_of)      # v6.20.0: FP anche in /assets
    # v6.21.0: l'età (a quella data) nei campi in più della stringa, senza squadre NBA né foto
    eta = {r["giocatore_id"]: {"eta": _eta(r.get("data_nascita"), as_of)} for r in roster}
    giocatori_str = _build_giocatori_str(roster, contratti, team_colori=team,
                                         ruoli=ruoli, posizioni=posizioni, fm=fm, fm_altra=fm_altra, nba=eta)
    picks_str     = _build_picks_str(picks, team_id, stepien=as_of is None)
    diritti_str   = _build_diritti_str(diritti)

    cap_contratti = db.cap_roster(roster)          # x0 esclusi, RFA dichiarati inclusi (v3.11)
    impatti       = db.get_impatto_taglio_team(team_id, stagione)
    if as_of:                                      # v7.35.4: a una data, dal registro (stagione, DPE e tagli di allora)
        impatti       = db.get_impatto_taglio_team_at(team_id, str(db.stagione_al(as_of)), as_of.isoformat())
        cap_contratti = db.cap_at(team_id, as_of.isoformat()) - sum(i.get("importo", 0) for i in impatti)
    cap_impatto   = sum(i.get("importo", 0) for i in impatti)
    cap_totale    = cap_contratti + cap_impatto
    salary_detail = f"{cap_contratti}+{cap_impatto}" if cap_impatto > 0 else str(cap_contratti)

    eta_list = [_eta(r.get("data_nascita"), as_of) for r in roster]
    eta_list = [e for e in eta_list if e is not None]
    eta_str  = f"{sum(eta_list)/len(eta_list):.1f}" if eta_list else "—"

    from shared import regole
    _tagli_used = db.get_tagli_gratuiti_usati(team_id, stagione)
    tagli_usati = f"{_tagli_used}/{regole.max_tagli_gratuiti()}"
    cambi_usati = _cambi_usati(team["id"], stagione)

    logo = _logo_path(team_id)
    if formato == "pdf":
        logo = miniatura(logo, 256)

    tmp = tempfile.NamedTemporaryFile(suffix=f".{formato}", delete=False)
    tmp.close()

    cmd = [
        "typst", "compile",
        "--input", f"team_nome={team['nome']}",
        "--input", f"team_gm={team.get('gm_nome', '')}",
        *input_colori(team),
        "--input", f"salary_cap={cap_totale}",
        "--input", f"salary_detail={salary_detail}",
        "--input", f"eta_media={eta_str}",
        "--input", f"tagli_usati={tagli_usati}",
        "--input", f"cambi_usati={cambi_usati}",
        "--input", f"logo_path={logo}",
        "--input", f"giocatori={giocatori_str}",
        "--input", f"fine_10day={'' if as_of else _fine_10day(team_id)}",
        "--input", f"quando={_quando(as_of)}", "--input", f"quando_passato={'1' if as_of else ''}",
        "--input", f"picks={picks_str}",
        "--input", f"diritti={diritti_str}",
        "--input", f"fm_label={fm_label}",
        "--input", f"fm_nota={fm_nota}",
        "--root", "/", "--ppi", str(PPI_ASSETS),
        os.path.abspath(ASSETS_TEMPLATE),
        tmp.name,
    ]

    # Typst in un thread: mentre compila il bot continua a rispondere (prima lo bloccava); libreria dalla v6.24.0
    try:
        await asyncio.to_thread(typst_compila.esegui, cmd)
    except Exception as err:
        logger.error("Typst assets: %s", err)
        _togli(tmp.name)                 # niente PNG vuoti lasciati in /tmp
        raise

    return tmp.name


async def cmd_assets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /assets [team_id] [DD-MM-YY]
    Genera il PNG con roster, pick e diritti; con la data, la situazione di quel giorno (v6.21.0).
    """
    user = update.effective_user
    args = context.args or []

    team, as_of = None, None
    for arg in args:
        from datetime import datetime, timezone
        from shared.date_comandi import leggi_data, fine_giorno
        g = leggi_data(arg) if arg[:1].isdigit() else None
        if g:
            as_of = fine_giorno(g)          # v8.38.0: fine del giorno a Roma (prima: 23:59 UTC = 00:59 del giorno dopo)
            continue
        team = tm.get_team_by_query(arg)
        if not team:
            await update.effective_message.reply_text(f"❌ Team '{arg}' non trovato.")
            return

    if team is None:
        team = tm.get_team_by_gm(user.id)
        if not team:
            await update.effective_message.reply_text(
                "⛔ Non sei registrato come GM. Usa /assets <team_id>."
            )
            return
    errore = _data_non_valida(as_of)
    if errore:
        await update.effective_message.reply_text(errore)
        return

    stagione = settings.stagione_corrente()
    await update.effective_message.reply_text(
        f"⏳ Generazione asset <b>{team['nome']}</b>...",
        parse_mode="HTML",
    )

    png_path = None
    try:
        png_path = await _genera_assets_png(team, stagione, as_of=as_of)
        with open(png_path, "rb") as f:
            await update.effective_message.reply_photo(
                photo=f,
                caption=f"🏀 <b>{team['nome']}</b> — Asset completi {stagione}" + (f"\n📅 al {as_of:%d/%m/%Y}" if as_of else ""),
                parse_mode="HTML",
            )
    except Exception as e:
        logger.error("Errore generazione assets: %s", e)
        await update.effective_message.reply_text(f"❌ Errore: {e}")
    finally:
        if png_path and os.path.exists(png_path):
            os.unlink(png_path)


def _data_non_valida(as_of) -> str | None:
    """Messaggio d'errore per una data di /assets, /pdf_roster, /pdf_assets: nel futuro o prima del registro."""
    if not as_of:
        return None
    from datetime import datetime, timezone
    if as_of > datetime.now(tz=timezone.utc):
        return "❌ La data non può essere nel futuro."
    prima = db.get_prima_transazione()
    if prima and as_of < prima:
        return f"❌ Nessun dato disponibile prima del {prima.strftime('%d/%m/%Y')}."
    return None


# ── /pdf_roster (v6.19.0, Luca 04/11: per tutti i GM) ─────────────────────────
_PDF_IN_CORSO = {"si": False}


LIMITE_PDF = 45 * 1024 * 1024           # Telegram: documenti dei bot fino a 50 MB


def _unisci(pdfs: list[str]) -> str:
    from pypdf import PdfWriter
    w = PdfWriter()
    for p in pdfs:
        w.append(p)
    w.compress_identical_objects(remove_identicals=True)     # loghi NBA uguali in più pagine: una copia sola
    out = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    out.close()
    with open(out.name, "wb") as f:
        w.write(f)
    return out.name


async def genera_pdf_roster(as_of=None, tipo: str = "roster") -> tuple[list[str], int]:
    """I roster di tutte le squadre in un PDF vettoriale, una pagina ciascuna (ordine di teams.json), oggi o a una data:
    il template di /roster in PDF con foto e loghi in miniatura (v6.20.0; con le foto intere passava i 50 MB di
    Telegram), pagine unite con pypdf. Se è comunque troppo grande si divide in più file. → ([PDF], squadre)."""
    stagione = settings.stagione_corrente()
    pagine = []
    try:
        for team in tm.get_all_teams():
            rs = db.get_roster_team_at(team["id"], as_of.isoformat()) if as_of else db.get_roster_team(team["id"])
            if rs:
                gen = _genera_assets_png if tipo == "assets" else _genera_roster_png      # /pdf_assets (v6.21.0)
                pagine.append(await gen(team, stagione, as_of=as_of, formato="pdf"))
        parti = 1
        while True:
            passo = -(-len(pagine) // parti) if pagine else 1
            gruppi = [pagine[i:i + passo] for i in range(0, len(pagine), passo)] or [[]]
            pdfs = [await asyncio.to_thread(_unisci, gr) for gr in gruppi]
            if all(os.path.getsize(p) <= LIMITE_PDF for p in pdfs) or passo == 1:
                return pdfs, len(pagine)
            for p in pdfs:
                _togli(p)
            parti += 1
    finally:
        for p in pagine:
            _togli(p)


async def _cmd_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE, tipo: str):
    """/pdf_roster e /pdf_assets [DATA]: tutte le squadre in un PDF, una pagina per squadra (anche a una data passata)."""
    from datetime import datetime, timezone
    from shared.date_comandi import leggi_data, fine_giorno
    msg = update.effective_message
    cosa = "roster" if tipo == "roster" else "asset"
    as_of = None
    if context.args:
        g = leggi_data(context.args[0])
        if not g:
            await msg.reply_text(f"Uso: /pdf_{tipo} [GG-MM-AA] (senza data la situazione di oggi)")
            return
        as_of = fine_giorno(g)          # v8.38.0: fine del giorno a Roma (prima: 23:59 UTC = 00:59 del giorno dopo)
        errore = _data_non_valida(as_of)
        if errore:
            await msg.reply_text(errore)
            return
    if _PDF_IN_CORSO["si"]:
        await msg.reply_text("⏳ Sto già preparando un PDF: riprova tra un minuto.")
        return
    _PDF_IN_CORSO["si"] = True
    data_label = as_of.strftime("%d/%m/%Y") if as_of else datetime.now().strftime("%d/%m/%Y")
    await msg.reply_text(f"⏳ Preparo il PDF degli {cosa}{' al ' + data_label if as_of else ''}: ci vuole qualche secondo…"
                         if cosa == "asset" else
                         f"⏳ Preparo il PDF dei roster{' al ' + data_label if as_of else ''}: ci vuole qualche secondo…")
    paths = []
    try:
        paths, n = await genera_pdf_roster(as_of, tipo)
        for i, path in enumerate(paths, 1):
            parte = f" ({i}/{len(paths)})" if len(paths) > 1 else ""
            with open(path, "rb") as f:
                await msg.reply_document(document=f, filename=f"{tipo}_{data_label.replace('/', '-')}{parte.replace(' ', '_').replace('/', 'di')}.pdf",
                                         caption=f"📄 {'Roster' if tipo == 'roster' else 'Asset'} di {n} squadre"
                                                 + (f" al {data_label}" if as_of else f" · {data_label}") + parte)
    except Exception as e:
        logger.exception("PDF %s", tipo)
        await msg.reply_text(f"❌ PDF non riuscito: {e}")
    finally:
        _PDF_IN_CORSO["si"] = False
        for path in paths:
            _togli(path)


async def cmd_pdf_roster(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _cmd_pdf(update, context, "roster")


async def cmd_pdf_assets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _cmd_pdf(update, context, "assets")


def get_handlers() -> list:
    return [
        CommandHandler("roster", cmd_roster),
        CommandHandler("assets", cmd_assets),
        CommandHandler("pdf_roster", cmd_pdf_roster, block=False),     # 24 immagini: il bot intanto risponde
        CommandHandler("pdf_assets", cmd_pdf_assets, block=False),
    ]
