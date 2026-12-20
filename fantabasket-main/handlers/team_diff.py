"""
/team_diff [team_id] [DD-MM-YY] [DD-MM-YY]

Mostra la differenza del roster tra due date (o tra una data e oggi).
Solo il confronto tra i due snapshot — nessun tracciamento degli eventi intermedi.
Contratti (v3.8.1): IN col contratto alla data finale, OUT con quello alla data
iniziale, e i giocatori rimasti con un contratto diverso tra le due date.
Se un giocatore è entrato e uscito nel periodo non appare in nessuna lista.
Niente date prima del 26/07/2026 (Luca 07/12: il bot nasce il 25/07 con la migrazione dei roster, che non sono
movimenti veri; «dal 26 per evitare casini»): il comando si rifiuta e lo dice; senza date l'ultima settimana, mai
prima di quel giorno.

Esempi:
  /team_diff                       → tua squadra, ultima settimana
  /team_diff team07                → team07, ultima settimana
  /team_diff 01-10-26              → tua squadra, da 01/10/26 ad oggi
  /team_diff team07 01-10-26       → team07, da 01/10/26 ad oggi
  /team_diff 01-10-26 15-10-26     → tua squadra, tra le due date
  /team_diff team07 01-10-26 15-10-26
"""
import html
import logging
from shared.date_comandi import fine_giorno, inizio_giorno
from datetime import datetime, timezone, timedelta

from telegram import Update
from telegram.ext import ContextTypes, CommandHandler

import database as db
import settings
import teams as tm

logger = logging.getLogger(__name__)

NASCITA_BOT = datetime(2026, 7, 25, tzinfo=timezone.utc)     # il bot nasce con la migrazione dei roster (carriera.DAL)
DAL = datetime(2026, 7, 26, tzinfo=timezone.utc)             # /team_diff dal giorno dopo: la migrazione non è un movimento

# ── snapshot roster a una certa data ─────────────────────────────────────────

def _stagione_at(at: datetime) -> int:
    """Stagione della lega a una data (2026 = 2026-27): dagli inizi registrati (v7.35.4), se no da luglio."""
    return db.stagione_al(at)


def _snapshot_contratti(team_id: str, at: datetime) -> dict[int, dict]:
    """{giocatore_id: contratto a quella data} per il roster della squadra.
    Contratto: id, importo effettivo (con l'eventuale DPE già approvata a quella
    data), importo originale, anni residui calcolati sulla stagione di quella data."""
    stagione = _stagione_at(at)
    dpe = db.get_dpe_at(team_id, str(stagione), at.isoformat())
    out = {}
    for r in db.get_roster_team_at(team_id, at.isoformat()):
        if r.get("anni_originali") is not None:
            s_firma = int(r.get("stagione_firma") or stagione)
            anni = int(r["anni_originali"]) - (stagione - s_firma)   # anche i rookie, 0 = x0
        else:
            anni = None
        importo = r.get("importo")
        out[r["giocatore_id"]] = {
            "contratto_id": r.get("contratto_id"),
            "importo": dpe.get(r["giocatore_id"], importo),
            "importo_orig": importo,
            "anni": anni,
            "tipo": r.get("tipo_contratto"), "x0": bool(r.get("x0")), "rfa": bool(r.get("rfa")),   # v7.29.1: cap e slot
        }
    return out


def _fmt_contratto(c: dict | None) -> str:
    """'20x2', con DPE '15x2 (DPE, era 20)', '?' se non ricostruibile."""
    if not c or c.get("importo") is None:
        return "?"
    testo = f"{c['importo']}x{max(c['anni'], 0) if c.get('anni') is not None else '?'}"   # x0 = contratto finito
    if c.get("importo_orig") is not None and c["importo"] != c["importo_orig"]:
        testo += f" (DPE, era {c['importo_orig']})"
    return testo


def _snapshot_pick(team_id: str, at: datetime) -> set[int]:
    """IDs pick possedute da team_id a una certa data."""
    rows = db.get_pick_at(team_id, at.isoformat())
    return {r["id"] for r in rows}


def _snapshot_diritti(team_id: str, at: datetime) -> set[int]:
    """IDs diritti rookie posseduti a una certa data."""
    rows = db.get_diritti_at(team_id, at.isoformat())
    return {r["id"] for r in rows}


# ── computo complessivo (v7.29.1, Luca 25/11) ──────────────────────────────────

def _dpe_libera_slot_at(team_id: str, at: datetime) -> set[int]:
    """Giocatori con una DPE approvata prima della deadline a quella data: non occupano lo slot (shared/cap.py)."""
    rr = db._q("SELECT giocatore_id FROM dpe WHERE team_id = %s AND stagione = %s AND pre_deadline AND timestamp <= %s",
               (team_id, str(_stagione_at(at)), at.isoformat()), many=True) or []
    return {r["giocatore_id"] for r in rr}


def computo(team_id: str, at: datetime, contratti: dict[int, dict]) -> dict:
    """Il complessivo a una data (stesse regole di shared/cap.py): cap dei contratti che pesano (x0 fuori tranne gli
    RFA dichiarati, DPE compresa), slot occupati (niente 10-day, x0 e DPE che liberano lo slot), pick per giro, diritti."""
    libera = _dpe_libera_slot_at(team_id, at)
    pesa = [c for c in contratti.values() if not c["x0"] or c["rfa"]]
    slot = [g for g, c in contratti.items() if c["tipo"] != "10day" and not c["x0"] and g not in libera]
    pick = db.get_pick_at(team_id, at.isoformat())
    return {"cap": sum(float(c["importo"] or 0) for c in pesa), "slot": len(slot), "giocatori": len(contratti),
            "1st": sum(1 for p in pick if p["round"] == 1), "2nd": sum(1 for p in pick if p["round"] == 2),
            "diritti": len(db.get_diritti_at(team_id, at.isoformat()))}


def _n(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _delta(a: float, b: float, suff: str = "") -> str:
    d = b - a
    return f" ({'+' if d > 0 else '−'}{_n(abs(d))}{suff})" if d else ""


def testo_computo(da: dict, a: dict) -> list[str]:
    return ["🧮 <b>COMPLESSIVO</b> (prima → dopo)",
            f"  • Cap: {_n(da['cap'])}M → {_n(a['cap'])}M{_delta(da['cap'], a['cap'], 'M')} <i>(contratti, senza tagli e spalmature)</i>",
            f"  • Slot: {da['slot']}/{settings.slot_massimo()} → {a['slot']}/{settings.slot_massimo()}{_delta(da['slot'], a['slot'])}"
            + (f" <i>({da['giocatori']} → {a['giocatori']} a roster)</i>" if (da['giocatori'], a['giocatori']) != (da['slot'], a['slot']) else ""),
            f"  • Pick: 1st {da['1st']} → {a['1st']}{_delta(da['1st'], a['1st'])} · 2nd {da['2nd']} → {a['2nd']}{_delta(da['2nd'], a['2nd'])}",
            f"  • Diritti: {da['diritti']} → {a['diritti']}{_delta(da['diritti'], a['diritti'])}"]


# ── etichetta motivo movimento ────────────────────────────────────────────────

_ETICHETTE_ASSET = {"traded": "Trade", "rookie_firma": "Attivati", "rookie_diritti_scaduti": "Scaduti",
                    "draft": "Draft", "iniziale": "—", "creata": "Nuova"}


def _motivo_asset(oggetto: str, chiave: int, da: datetime, a: datetime, predefinito: str) -> str:
    """Perché una pick o dei diritti sono entrati/usciti nel periodo (dal registro, v3.10.0)."""
    m = db.movimento_asset_periodo(oggetto, chiave, da.isoformat(), a.isoformat())
    if not m:
        return predefinito
    if (m.get("note") or "").startswith("ANNULLAMENTO"):
        return "Trade annullata"
    return _ETICHETTE_ASSET.get(m["tipo"], m["tipo"])



def _motivo_giocatore(team_id: str, giocatore_id: int,
                       da: datetime, a: datetime, verso: str) -> str:
    """
    Cerca in transazioni il primo evento che giustifica l'entrata/uscita
    nel periodo da→a. verso = 'in' | 'out'
    """
    rows = db.get_transazioni_giocatore_periodo(giocatore_id, da.isoformat(), a.isoformat())
    # v7.1.0 (Luca, 05/11, caso Konchar): le trade annullate non contano (né la trade né il suo annullamento) e vale
    # l'ULTIMO movimento in entrata/uscita del periodo, non il primo
    annullate = {(r.get("note") or "").split(" ", 1)[1].strip() for r in rows
                 if (r.get("note") or "").startswith("ANNULLAMENTO ") and len((r.get("note") or "").split(" ", 1)) > 1}
    rows = [r for r in rows if not (r.get("note") or "").startswith("ANNULLAMENTO")
            and (r.get("note") or "").strip() not in annullate]
    for r in reversed(rows):
        if verso == "in" and r["team_id_a"] == team_id:
            return {
                "signed":      "FA",
                "traded":      "Trade",
                "rookie_firma":"Draft",
                "10day_firma": "10-Day",
            }.get(r["tipo"], r["tipo"].capitalize())
        if verso == "out" and r["team_id_da"] == team_id:
            return {
                "traded": "Trade",
                "cut":    "Tagliato",
                "expired":"Scaduto",
                "decaduto":"Ritirato",
                "decadimento":"Decaduto",
                "dpe_attivata":"DPE",
                "10day_scadenza":"Fine 10-Day",
            }.get(r["tipo"], r["tipo"].capitalize())
    return "—"


def _motivo_pick(pick_id: int, team_id: str, da: datetime, a: datetime, verso: str) -> str:
    row = db.get_primo_trade_pick_periodo(pick_id, da.isoformat(), a.isoformat())
    return "Trade" if row else "—"


# ── formattazione ─────────────────────────────────────────────────────────────

def _fmt_data(dt: datetime) -> str:
    return dt.strftime("%d/%m/%Y")


async def cmd_team_diff(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = list(context.args or [])

    # Parsing argomenti
    team   = None
    dates  = []

    for arg in args:
        from shared.date_comandi import leggi_data
        g = leggi_data(arg)                         # GG-MM-AA come prima, e tutti gli altri formati
        if g:
            dates.append(g)                         # v8.38.0: giorni di Roma (inizio_giorno / fine_giorno), non UTC
            continue
        t = tm.get_team_by_query(arg)
        if t:
            team = t
        else:
            await update.effective_message.reply_text(f"❌ Team '{arg}' non trovato.")
            return

    if team is None:
        team = tm.get_team_by_gm(user.id)
        if not team:
            await update.effective_message.reply_text(
                "⛔ Non sei registrato come GM. Usa /team_diff <team_id>."
            )
            return

    now = datetime.now(timezone.utc)
    if any(d < DAL.date() for d in dates):
        await update.effective_message.reply_text(
            f"📅 Il bot è nato il {NASCITA_BOT:%d/%m/%Y} con la migrazione dei roster: /team_diff funziona dal "
            f"{DAL:%d/%m/%Y} in poi (es. /team_diff {DAL:%d-%m-%y} 15-10-26)."
        )
        return
    if len(dates) == 0:
        data_a   = now
        data_da  = max(now - timedelta(days=7), DAL)
    elif len(dates) == 1:
        data_da  = inizio_giorno(dates[0])
        data_a   = now
    else:                                           # dal primo giorno compreso all'ultimo compreso
        data_da  = inizio_giorno(min(dates[0], dates[1]))
        data_a   = fine_giorno(max(dates[0], dates[1]))

    if data_da >= data_a:
        await update.effective_message.reply_text("❌ La data iniziale deve essere precedente alla finale.")
        return

    await update.effective_message.reply_text("⏳ Calcolo variazioni...")

    team_id = team["id"]

    # Snapshot inizio e fine (con i contratti a ciascuna data)
    c_da   = _snapshot_contratti(team_id, data_da)
    c_a    = _snapshot_contratti(team_id, data_a)
    g_da   = set(c_da)
    g_a    = set(c_a)
    p_da   = _snapshot_pick(team_id, data_da)
    p_a    = _snapshot_pick(team_id, data_a)
    d_da   = _snapshot_diritti(team_id, data_da)
    d_a    = _snapshot_diritti(team_id, data_a)

    # Differenze
    g_in   = g_a  - g_da
    g_out  = g_da - g_a
    p_in   = p_a  - p_da
    p_out  = p_da - p_a
    d_in   = d_a  - d_da
    d_out  = d_da - d_a
    # Rimasti in squadra ma con un contratto diverso (nuovo contratto, DPE…). Il solo
    # scalare di un anno tra una stagione e l'altra non conta come cambio.
    g_cambiati = [gid for gid in g_da & g_a
                  if c_da[gid]["contratto_id"] != c_a[gid]["contratto_id"]
                  or c_da[gid]["importo"] != c_a[gid]["importo"]]

    if not any([g_in, g_out, p_in, p_out, d_in, d_out, g_cambiati]):
        await update.effective_message.reply_text(
            f"📊 <b>{team['nome']}</b>\n"
            f"{_fmt_data(data_da)} → {_fmt_data(data_a)}\n\n"
            "Nessuna variazione nel periodo.",
            parse_mode="HTML",
        )
        return

    righe = [
        f"📊 <b>{team['nome']}</b>",
        f"<i>{_fmt_data(data_da)} → {_fmt_data(data_a)}</i>",
        "",
    ]

    if g_in or p_in or d_in:
        righe.append("🟢 <b>IN</b>")
        for gid in g_in:
            g = db.get_giocatore(gid)
            nome = g["nome_common"] if g else f"#{gid}"
            motivo = _motivo_giocatore(team_id, gid, data_da, data_a, "in")
            righe.append(f"  • {html.escape(nome)} {_fmt_contratto(c_a.get(gid))} <i>({motivo})</i>")
        for pid in p_in:
            p = db.get_pick(pid)
            if p:
                rnd  = "1st" if p["round"] == 1 else "2nd"
                orig = (tm.get_team_by_id(p["proprietario_orig"]) or {}).get("nome", p["proprietario_orig"])
                prot = f" — {__import__('shared.protezioni', fromlist=['x']).testo(p['protezioni'])}" if p.get("protezioni") else ""
                m = _motivo_asset("pick", pid, data_da, data_a, "Trade")
                righe.append(f"  • {rnd} pick {p['anno']} by {orig}{prot} <i>({m})</i>")
        for did in d_in:
            r = db.get_rookie(did)
            if r:
                g = db.get_giocatore(r["giocatore_id"])
                nome = g["nome_common"] if g else f"#{r['giocatore_id']}"
                m = _motivo_asset("diritti", r["giocatore_id"], data_da, data_a, "Draft")
                righe.append(f"  • Diritti di {nome} <i>({m})</i>")
        righe.append("")

    if g_out or p_out or d_out:
        righe.append("🔴 <b>OUT</b>")
        for gid in g_out:
            g = db.get_giocatore(gid)
            nome = g["nome_common"] if g else f"#{gid}"
            motivo = _motivo_giocatore(team_id, gid, data_da, data_a, "out")
            righe.append(f"  • {html.escape(nome)} {_fmt_contratto(c_da.get(gid))} <i>({motivo})</i>")
        for pid in p_out:
            p = db.get_pick(pid)
            if p:
                rnd  = "1st" if p["round"] == 1 else "2nd"
                orig = (tm.get_team_by_id(p["proprietario_orig"]) or {}).get("nome", p["proprietario_orig"])
                m = _motivo_asset("pick", pid, data_da, data_a, "Trade")
                righe.append(f"  • {rnd} pick {p['anno']} by {orig} <i>({m})</i>")
        for did in d_out:
            r = db.get_rookie(did)
            if r:
                g = db.get_giocatore(r["giocatore_id"])
                nome = g["nome_common"] if g else f"#{r['giocatore_id']}"
                m = _motivo_asset("diritti", r["giocatore_id"], data_da, data_a, "—")
                righe.append(f"  • Diritti di {nome} <i>({m})</i>")
        righe.append("")

    if g_cambiati:
        righe.append("🔁 <b>CONTRATTO CAMBIATO</b>")
        for gid in sorted(g_cambiati, key=lambda g: -(c_a[g]["importo"] or 0)):
            g = db.get_giocatore(gid)
            nome = g["nome_common"] if g else f"#{gid}"
            righe.append(f"  • {html.escape(nome)} {_fmt_contratto(c_da[gid])} → {_fmt_contratto(c_a[gid])}")
        righe.append("")

    # v7.29.1 (Luca, 25/11): il computo complessivo prima → dopo
    try:
        righe += testo_computo(computo(team_id, data_da, c_da), computo(team_id, data_a, c_a))
    except Exception as err:
        logger.warning("team_diff, computo: %s", err)

    await update.effective_message.reply_text(
        "\n".join(righe).rstrip(), parse_mode="HTML"
    )


def get_handlers() -> list:
    return [CommandHandler("team_diff", cmd_team_diff)]
