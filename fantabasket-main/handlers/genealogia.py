"""
Genealogia dei GM (v8.11.0, Luca 10/12: «mettiamo anche una visualizzazione della genealogia_gm che poi sarà aggiornata
quando le squadre si riassegneranno»). Chi ha guidato ogni franchigia, dal primo GM a quello di oggi.

Due fonti tenute distinte (Luca, 10/12: «ben distinti tra i dati ben formattati poiché originati nel bot e le cose
importate parzialmente»):
- importata: `storico.gm_genealogia` (team_id, ordine, gm), la catena prima del bot, senza date; la scrive solo
  `/dev_genealogia_importa` (dev): una riga per squadra «SQUADRA: GM1 → GM2 → GM3» (anche «->»; la squadra con la
  ricerca di /roster); le squadre del testo si riscrivono da capo, le altre restano. I nomi solo nel database;
- del bot: `gm_passaggi` (team_id, da_gm, a_gm, quando, da_chi), che scrive `/riassegna` a ogni cambio di GM.
`/genealogia_gm` le mette in fila: la catena importata, poi i passaggi del bot con le date (se il primo passaggio parte
da un GM diverso dall'ultimo importato, lo aggiunge). Senza niente: il gm_nome di teams.json.
"""
import asyncio
import html
import json
import logging
import os
import re
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import CommandHandler, ContextTypes

import database as db
import settings
import teams as tm
import typst_compila
from shared.squadre import cerca_squadra

logger = logging.getLogger(__name__)
TEMPLATE = os.path.join(os.path.dirname(__file__), "..", "genealogia.typ")
ROMA = ZoneInfo("Europe/Rome")
FRECCIA = re.compile(r"\s*(?:→|->|➡️|➡)\s*")


def e(x) -> str:
    return html.escape(str(x), quote=False)


def catene() -> dict[str, list[dict]]:
    """{team_id: [{gm, dal, al, fonte}]} di tutte le squadre di teams.json; fonte «importato» o «bot»."""
    imp = db._q("SELECT team_id, ordine, gm FROM storico.gm_genealogia ORDER BY team_id, ordine", many=True) or []
    pas = db._q("SELECT team_id, da_gm, a_gm, quando FROM gm_passaggi ORDER BY quando, id", many=True) or []
    out: dict[str, list[dict]] = {}
    for r in imp:
        out.setdefault(r["team_id"], []).append({"gm": r["gm"], "dal": None, "al": None, "fonte": "importato"})
    for p in pas:
        cc = out.setdefault(p["team_id"], [])
        giorno = p["quando"].astimezone(ROMA).date() if p["quando"].tzinfo else p["quando"].date()
        if not cc or (p["da_gm"] and cc[-1]["gm"] != p["da_gm"]):
            cc.append({"gm": p["da_gm"] or "—", "dal": None, "al": None, "fonte": "bot"})
        cc[-1]["al"] = giorno
        cc.append({"gm": p["a_gm"], "dal": giorno, "al": None, "fonte": "bot"})
    for t in tm.get_all_teams():
        if not out.get(t["id"]):
            out[t["id"]] = [{"gm": t.get("gm_nome") or "—", "dal": None, "al": None, "fonte": "bot"}]
    return out


def leggi(testo: str) -> tuple[dict[str, list[str]], list[str]]:
    """Il testo di /dev_genealogia_importa → ({team_id: [gm…]}, errori)."""
    ok, errori = {}, []
    for riga in (testo or "").splitlines():
        riga = riga.strip()
        if not riga:
            continue
        if ":" not in riga:
            errori.append(f"«{riga}»: manca «SQUADRA:»")
            continue
        sq, _, gm = riga.partition(":")
        t = cerca_squadra(sq.strip(), tm.get_all_teams())
        nomi = [g.strip() for g in FRECCIA.split(gm) if g.strip()]
        if not t:
            errori.append(f"«{sq.strip()}»: squadra non trovata")
        elif not nomi:
            errori.append(f"«{sq.strip()}»: nessun GM")
        elif t["id"] in ok:
            errori.append(f"«{sq.strip()}»: {t['nome']} due volte")
        else:
            ok[t["id"]] = nomi
    return ok, errori


def importa(catene_: dict[str, list[str]]) -> None:
    for tid, nomi in catene_.items():
        db._q("DELETE FROM storico.gm_genealogia WHERE team_id = %s", (tid,))
        for i, g in enumerate(nomi, 1):
            db._q("INSERT INTO storico.gm_genealogia (team_id, ordine, gm) VALUES (%s, %s, %s)", (tid, i, g))


def segna_riassegna(team_id: str, prima: str | None, nuovo: str, quando: datetime | None = None, da_chi: str | None = None) -> None:
    """Da /riassegna: il passaggio nella tabella del bot (gm_passaggi), con la data. Lo storico importato non si tocca."""
    if prima and prima == nuovo:
        return
    db._q("INSERT INTO gm_passaggi (team_id, da_gm, a_gm, quando, da_chi) VALUES (%s, %s, %s, %s, %s)",
          (team_id, prima, nuovo, quando or datetime.now(ROMA), da_chi))


def _data(d) -> str:
    return d.strftime("%d/%m/%Y") if d else ""


def dati() -> dict:
    from handlers.carriera import sq_fanta
    cc = catene()
    squadre = []
    for t in sorted(tm.get_all_teams(), key=lambda t: t["nome"].lower()):
        s = sq_fanta(t["id"]) or {}
        squadre.append({"nome": t["nome"], "sigla": s.get("sigla", ""), "colore": s.get("colore", "#1D4ED8"),
                        "logo": s.get("logo", ""),
                        "gm": [{"gm": x["gm"], "dal": _data(x["dal"]), "al": _data(x["al"]), "fonte": x["fonte"]}
                               for x in cc[t["id"]]]})
    fond = sum(1 for s in squadre if len(s["gm"]) == 1)
    passaggi = sum(len(s["gm"]) - 1 for s in squadre)
    top = max(squadre, key=lambda s: len(s["gm"])) if squadre else None
    stat = f"{fond} franchigie col GM fondatore · {passaggi} passaggi di mano"
    if top and len(top["gm"]) > 2:
        stat += f" · la più movimentata: {top['nome']} ({len(top['gm'])} GM)"
    return {"squadre": squadre, "stat": stat}


def immagine() -> bytes:
    d = dati()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "genealogia.png")
        typst_compila.esegui(["typst", "compile", "--input", f"dati={json.dumps(d, ensure_ascii=False)}", "--ppi", "150",
                              "--root", "/", TEMPLATE, out])
        with open(out, "rb") as f:
            return f.read()


def testo_squadra(t: dict) -> str:
    cc = catene()[t["id"]]
    r = [f"🌳 <b>{e(t['nome'])}</b> · i suoi GM"]
    for i, x in enumerate(cc):
        quando = " · ".join(p for p in ((f"dal {_data(x['dal'])}" if x["dal"] else ""), (f"al {_data(x['al'])}" if x["al"] else "")) if p)
        oggi = i == len(cc) - 1
        r.append(f"{'🔵' if oggi else '⚪'} {'<b>' if oggi else ''}{e(x['gm'])}{'</b> · oggi' if oggi else ''}"
                 + (f" <i>({quando})</i>" if quando else ""))
    if any(x["fonte"] == "importato" for x in cc):
        r.append("<i>Senza date: dall'archivio importato, prima del bot. Con le date: registrato dal bot.</i>")
    return "\n".join(r)


async def cmd_genealogia(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if context.args:
        t = cerca_squadra(" ".join(context.args), tm.get_all_teams())
        if not t:
            await msg.reply_text(f"Nessuna squadra con «{e(' '.join(context.args))}».", parse_mode="HTML")
            return
        await msg.reply_text(testo_squadra(t), parse_mode="HTML")
        return
    png = await asyncio.to_thread(immagine)
    await msg.reply_photo(png, caption="🌳 Genealogia dei GM · /genealogia_gm SQUADRA per le date")


async def cmd_importa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    d = settings.dev_id()
    if not d or int(update.effective_user.id) != int(d):
        return
    testo = (msg.text or "").partition("\n")[2]
    if not testo.strip():
        await msg.reply_text("Uso: /dev_genealogia_importa e, dalla riga dopo, una riga per squadra:\n"
                             "SQUADRA: GM1 → GM2 → GM3\n(le squadre scritte si riscrivono da capo, le altre restano)")
        return
    ok, errori = leggi(testo)
    if errori:
        await msg.reply_text("❌ Non salvo niente:\n" + "\n".join(f"• {e(x)}" for x in errori), parse_mode="HTML")
        return
    importa(ok)
    await msg.reply_text(f"✅ Genealogia salvata per {len(ok)} squadre. /genealogia_gm per vederla.")


def get_handlers():
    return [CommandHandler("genealogia_gm", cmd_genealogia), CommandHandler("dev_genealogia_importa", cmd_importa)]
