"""
/status_player GIOCATORE (v9.4.7, Luca 23/12: «gli ultimi status injuries, ultima settimana, che poi appare anche quando
clicchi sul giocatore»): la cronologia dell'injury status di un giocatore NBA (tutti, anche i free agent) negli ultimi
7 giorni, dagli snapshot di ESPN già nel database (`nba_infortuni`, niente richieste a ESPN). Stesso posto di /status:
nel principale in privato, in loucabot anche nei gruppi; nella mini app la sezione «Status» della scheda del giocatore
(azione `giocatore.status` del principale).

Un rigo per **ogni aggiornamento** (Luca 23/12, «voglio tutti gli aggiornamenti»): entra nella lista, cambia stato,
cambia solo il dettaglio di ESPN o il rientro previsto, esce dalla lista (= disponibile). In cima lo stato di adesso e da
quando (come /status: giorni consecutivi con lo stesso stato negli snapshot tenuti). Gli snapshot incompleti (meno della
metà dei giocatori del precedente, risposta di ESPN a metà, come per gli avvisi di IPanchinari) non contano, se no
tutti risulterebbero «usciti dalla lista» per sbaglio.
"""
from datetime import datetime, timedelta, timezone
import html
from zoneinfo import ZoneInfo

from shared import infortunio as INF
from shared import lettura as L

ROMA = ZoneInfo("Europe/Rome")
GIORNI = 7
PATTERN = r"^stp:\d+$"               # il «Quale?» (i bot registrano CommandHandler e CallbackQueryHandler)
SOGLIA_INCOMPLETO = 0.5
COLORE = {"Out": "rosso", "Doubtful": "rosso", "Questionable": "giallo", "Day-To-Day": "giallo", "Probable": "verde"}


def e(x) -> str:
    return html.escape(str(x), quote=False)


def _snapshot_buoni() -> list:
    """Tutti gli snapshot tenuti, in ordine, senza quelli incompleti."""
    righe = L.q("SELECT preso, COUNT(*) AS n FROM nba_infortuni GROUP BY preso ORDER BY preso", many=True) or []
    buoni, prima = [], None
    for r in righe:
        if prima and r["n"] < prima * SOGLIA_INCOMPLETO:
            continue
        buoni.append(r["preso"])
        prima = r["n"]
    return buoni


def dati(gid: int, adesso: datetime | None = None) -> dict | None:
    """{nome, squadra_nba, squadra, ora: {stato, dal, dettaglio, rientro} | None, cambi: [...] dal più recente,
    ultimo, giorni} o None se il giocatore non c'è. Ogni cambio: {quando, tipo (entra/stato/nota/esce), da, a,
    dettaglio, rientro}."""
    g = L.q("SELECT id, nome_common, espn_id FROM giocatori WHERE id = %s", (gid,), one=True)
    if not g:
        return None
    adesso = adesso or datetime.now(timezone.utc)
    sq = L.q("SELECT team_id FROM contratti WHERE giocatore_id = %s AND attivo LIMIT 1", (gid,), one=True)
    out = {"id": gid, "nome": g["nome_common"], "squadra": L.nome(sq["team_id"]) if sq else None, "squadra_nba": None,
           "ora": None, "cambi": [], "ultimo": None, "giorni": GIORNI, "espn": bool(g.get("espn_id"))}
    if not g.get("espn_id") or not L.q("SELECT to_regclass('nba_infortuni') AS t", one=True)["t"]:
        return out
    snap = _snapshot_buoni()
    if not snap:
        return out
    out["ultimo"] = snap[-1]
    righe = {r["preso"]: r for r in L.q("""SELECT preso, giorno, stato, dettaglio, squadra, rientro FROM nba_infortuni
                                           WHERE atleta = %s ORDER BY preso""", (g["espn_id"],), many=True) or []}
    if righe:
        out["squadra_nba"] = righe[max(righe)].get("squadra")
    # lo stato di adesso e da quando
    if snap[-1] in righe:
        ora = righe[snap[-1]]
        dal = ora["giorno"]
        for p in reversed(snap):
            r = righe.get(p)
            if not r or r["stato"] != ora["stato"]:
                break
            dal = r["giorno"]
        out["ora"] = {"stato": ora["stato"], "dal": dal, "dettaglio": (ora.get("dettaglio") or "").strip(),
                      "rientro": ora.get("rientro")}
    # gli aggiornamenti della settimana: si confronta ogni snapshot col precedente (anche quello appena prima)
    da = adesso - timedelta(days=GIORNI)
    # v9.4.27: il dettaglio confrontato «normale» (il nuovo formato «tipo — commento» non è un aggiornamento di ESPN)
    voce = lambda r: None if r is None else (r["stato"], INF.normale(r.get("dettaglio")), r.get("rientro"))
    prec = None
    for p in snap:
        r = righe.get(p)
        v = voce(r)
        if p >= da and v != prec and not (prec is None and v is None):
            if prec is None:
                tipo = "entra"
            elif v is None:
                tipo = "esce"
            elif v[0] != prec[0]:
                tipo = "stato"
            else:
                tipo = "nota"
            out["cambi"].append({"quando": p, "tipo": tipo, "da": prec[0] if prec else None, "a": v[0] if v else None,
                                 "dettaglio": (r.get("dettaglio") or "").strip() if v else "", "rientro": v[2] if v else None})
        prec = v
    out["cambi"].reverse()
    return out


def _ora(t) -> str:
    return t.astimezone(ROMA).strftime("%d/%m %H:%M")


def testo(gid: int) -> str:
    d = dati(gid)
    if not d:
        return "Giocatore non trovato."
    testa = f"🩹 <b>Status di {e(d['nome'])}</b>" + (f" ({e(d['squadra_nba'])})" if d["squadra_nba"] else "") \
        + (f" · {e(d['squadra'])}" if d["squadra"] else "")
    if not d["espn"]:
        return testa + "\n⚪ Non abbinato a ESPN: status sconosciuto."
    if not d["ultimo"]:
        return testa + "\nNessuno snapshot degli infortunati nel database, per ora."
    def costruisci(n):
        righe = [testa, f"<i>ultimi {GIORNI} giorni · snapshot ESPN del {_ora(d['ultimo'])}</i>", ""]
        o = d["ora"]
        if o:
            # v9.4.29 (Luca 25/12, «in base a cosa questo rientro previsto»): il rientro è quello di ESPN; e adesso
            # anche il commento di ESPN, che prima usciva solo negli aggiornamenti della settimana
            righe.append(f"Adesso: <b>{e(o['stato'])}</b> dal {o['dal']:%d/%m}"
                         + (f" · rientro previsto da ESPN {o['rientro']:%d/%m}" if o.get("rientro") else "")
                         + ("\n" + INF.html_voce(o["dettaglio"], n, d["nome"]) if o.get("dettaglio") else ""))
        else:
            righe.append("Adesso: ✅ <b>disponibile</b> (non è nella lista degli infortunati)")
        if not d["cambi"]:
            righe.append(f"\nNessun aggiornamento negli ultimi {GIORNI} giorni.")
        else:
            righe.append("")
            for c in d["cambi"][:40]:
                q = f"<b>{_ora(c['quando'])}</b> "
                if c["tipo"] == "entra":
                    q += f"entra nella lista: <b>{e(c['a'])}</b>"
                elif c["tipo"] == "esce":
                    q += f"esce dalla lista: ✅ <b>disponibile</b> (era {e(c['da'])})"
                elif c["tipo"] == "stato":
                    q += f"{e(c['da'])} → <b>{e(c['a'])}</b>"
                else:
                    q += f"<b>{e(c['a'])}</b>, aggiornato"
                if c.get("rientro"):
                    q += f" · rientro {c['rientro']:%d/%m}"
                if c.get("dettaglio"):
                    q += "\n" + INF.html_voce(c["dettaglio"], n, d["nome"])
                righe.append("• " + q)
            if len(d["cambi"]) > 40:
                righe.append(f"… e altri {len(d['cambi']) - 40} più vecchi")
        return "\n".join(righe)

    # v9.4.28: i commenti di ESPN interi nel blocco espandibile; accorciati solo se il messaggio non starebbe in Telegram
    return INF.entro(costruisci)


def azione(p: dict) -> dict:
    """Per la mini app e la dashboard (azione `giocatore.status`): i dati in JSON."""
    d = dati(int(p["giocatore_id"]))
    if not d:
        raise ValueError("giocatore non trovato")
    f = lambda t: t.astimezone(ROMA).strftime("%d/%m %H:%M") if t else None
    g = lambda x: x.strftime("%d/%m") if x else None
    # v9.4.31 (Luca 25/12, la scheda della mini app: «qui non l'hai sistemato»): tipo e commento di ESPN già separati
    voce = lambda x: dict(zip(("infortunio", "commento"), INF.parti(x.get("dettaglio"), d["nome"])))
    return {"nome": d["nome"], "squadra_nba": d["squadra_nba"], "espn": d["espn"], "giorni": d["giorni"],
            "ultimo": f(d["ultimo"]),
            "ora": {**d["ora"], **voce(d["ora"]), "dal": g(d["ora"]["dal"]), "rientro": g(d["ora"].get("rientro")),
                    "colore": COLORE.get(d["ora"]["stato"], "giallo")} if d["ora"] else None,
            "cambi": [{**c, **voce(c), "quando": f(c["quando"]), "rientro": g(c.get("rientro")),
                       "colore": "verde" if c["tipo"] == "esce" else COLORE.get(c["a"], "giallo")} for c in d["cambi"]]}


async def cmd_status_player(update, context):
    from shared import giocatore as G
    msg = update.effective_message
    t = " ".join(context.args or []).strip()
    if not t:
        await msg.reply_text("Uso: /status_player GIOCATORE (es. /status_player Morant): gli injury status degli ultimi 7 giorni.")
        return
    trovati = G.cerca(t)
    if not trovati:
        await msg.reply_text(f"Nessun giocatore si chiama «{t}».")
        return
    if len(trovati) > 1 and L.norm(trovati[0]["nome_common"]) != L.norm(G.PN_senza(t)):
        from shared import pagine as PG
        await PG.manda(msg, context, [(x["nome_common"] + (" ✅" if x["a_roster"] else ""), f"stp:{x['id']}") for x in trovati])
        return
    await msg.reply_text(testo(trovati[0]["id"]), parse_mode="HTML")


async def cb_status_player(update, context):
    q = update.callback_query
    await q.answer()
    await q.edit_message_text(testo(int(q.data.split(":")[1])), parse_mode="HTML")

