"""
Ospiti (v8.8.0, Luca 08/12): persone che non sono GM ma possono giocare a QF Games e usare le viste di loucabot.
Stanno in globals.json, `"ospiti": [{"id": 123, "nome": "Marco", "bot": ["giochi", "loucabot"]}]` (shared/solo_lega:
la guardia li lascia passare solo in quei bot). Si scrivono a mano o da qui, solo il dev:

    /dev_ospiti                              l'elenco
    /dev_ospite_aggiungi ID Nome [giochi] [loucabot]   (senza bot: tutti e due)
    /dev_ospite_togli ID

e dalla richiesta di accesso (handlers/accesso.py): il bottone «👤 Ospite» accanto ad «Assegna una squadra».
I GM non possono essere ospiti (lo sono già). Le partite di un ospite tolto restano (nei giochi «Ospite»).
"""
import html
import json
import logging
import os

from telegram import Update
from telegram.ext import CommandHandler, ContextTypes

import settings
import teams as tm
from shared import solo_lega

logger = logging.getLogger(__name__)
e = lambda x: html.escape(str(x), quote=False)


def _is_dev(uid) -> bool:
    d = settings.dev_id()
    return bool(d) and int(uid) == int(d)


def _scrivi(g: dict) -> None:
    """globals.json in modo atomico, rileggendo il resto (non sovrascrive cambi fatti nel frattempo)."""
    p = settings.GLOBALS_PATH
    tmp = p + ".tmp"
    testo = json.dumps(g, ensure_ascii=False, indent=2)
    try:
        st = os.stat(p)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(testo)
        os.chmod(tmp, st.st_mode & 0o7777)
        try:
            os.chown(tmp, st.st_uid, st.st_gid)
        except (PermissionError, AttributeError):
            pass
        os.replace(tmp, p)
    except OSError:
        if os.path.exists(tmp):
            os.remove(tmp)
        with open(p, "w", encoding="utf-8") as f:
            f.write(testo)


class Errore(Exception):
    pass


def aggiungi(uid: int, nome: str, bot: list[str] | None = None) -> dict:
    nome = (nome or "").strip()
    if not nome:
        raise Errore("Manca il nome.")
    if tm.get_team_by_gm(uid):
        raise Errore(f"{uid} è già GM di {tm.get_team_by_gm(uid)['nome']}: non serve.")
    bot = [b for b in (bot or solo_lega.BOT_OSPITI)]
    fuori = [b for b in bot if b not in solo_lega.BOT_OSPITI]
    if fuori:
        raise Errore(f"Bot non validi: {', '.join(fuori)} (si può: {', '.join(solo_lega.BOT_OSPITI)}).")
    g = settings.load_globals()
    oo = [o for o in g.get("ospiti") or [] if int(o.get("id", 0)) != int(uid)]
    o = {"id": int(uid), "nome": nome, "bot": bot}
    g["ospiti"] = oo + [o]
    _scrivi(g)
    logger.info("Ospite aggiunto: %s", o)
    return o


def togli(uid: int) -> dict | None:
    g = settings.load_globals()
    oo = g.get("ospiti") or []
    via = next((o for o in oo if int(o.get("id", 0)) == int(uid)), None)
    if via:
        g["ospiti"] = [o for o in oo if o is not via]
        _scrivi(g)
        logger.info("Ospite tolto: %s", via)
    return via


def elenco() -> str:
    oo = solo_lega.ospiti()
    if not oo:
        return ("👤 <b>Ospiti</b>\nNessuno.\n\n<i>/dev_ospite_aggiungi ID Nome [giochi] [loucabot] · "
                "o dal bottone 👤 Ospite di una richiesta di accesso</i>")
    r = ["👤 <b>Ospiti</b> (giocano a QF Games e/o usano le viste di loucabot)"]
    r += [f"• {e(o['nome'])} · <code>{o['id']}</code> · {', '.join(o['bot'])}" for o in oo]
    r.append("\n<i>/dev_ospite_aggiungi ID Nome [giochi] [loucabot] · /dev_ospite_togli ID</i>")
    return "\n".join(r)


async def cmd_ospiti(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    await update.effective_message.reply_text(elenco(), parse_mode="HTML")


async def cmd_aggiungi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    a = context.args or []
    if len(a) < 2 or not a[0].lstrip("-").isdigit():
        await update.effective_message.reply_text("Uso: /dev_ospite_aggiungi ID Nome [giochi] [loucabot]\n"
                                                  "Senza bot: tutti e due.")
        return
    bot = [x.lower() for x in a[1:] if x.lower() in solo_lega.BOT_OSPITI]
    nome = " ".join(x for x in a[1:] if x.lower() not in solo_lega.BOT_OSPITI)
    try:
        o = aggiungi(int(a[0]), nome, bot or None)
    except Errore as err:
        await update.effective_message.reply_text(f"❌ {err}")
        return
    await update.effective_message.reply_text(
        f"✅ Ospite <b>{e(o['nome'])}</b> (<code>{o['id']}</code>): {', '.join(o['bot'])}.", parse_mode="HTML")


async def cmd_togli(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    a = context.args or []
    if len(a) != 1 or not a[0].lstrip("-").isdigit():
        await update.effective_message.reply_text("Uso: /dev_ospite_togli ID")
        return
    via = togli(int(a[0]))
    await update.effective_message.reply_text(
        f"🗑️ Ospite {e(via['nome'])} tolto." if via else "Non era un ospite.", parse_mode="HTML")


def get_handlers():
    return [CommandHandler("dev_ospiti", cmd_ospiti), CommandHandler("dev_ospite_aggiungi", cmd_aggiungi),
            CommandHandler("dev_ospite_togli", cmd_togli)]
