"""
Admin della lega (v8.9.0, Luca 08/12: «comandi per gestire gli admin nel bot main con log su gruppo admin e canale
principale, li usa solo dev»). Gli admin sono `admin_ids` di globals.json (tutti i bot li rileggono a ogni controllo:
i permessi valgono subito). Solo il dev:

    /dev_admin                     l'elenco
    /dev_admin_aggiungi CHI        CHI = id Telegram, squadra o GM (la ricerca di /roster)
    /dev_admin_togli CHI

Una squadra con più GM: un bottone per GM. Poi una card di conferma ✅/❌. I bottoni sono `adml:…` (v8.10.1: con
`adm:` il «❌ Annulla» lo prendeva il pannello admin, che usa `adm:NOME`). Confermato:
- globals.json: `admin_ids`, e `admin_tolti` (chi non è più admin: gli altri bot gli tolgono il menu da admin,
  shared/menu_admin);
- il menu del bot principale subito (chi esce torna al menu da GM); gli altri bot una volta al giorno, o al riavvio;
- un messaggio nel gruppo admin, nel canale principale (`main_channel_id`) e alla persona, in privato.
Il dev non si toglie; il gruppo admin (entrare, uscire) lo gestisce Luca.
"""
import html
import logging

from telegram import BotCommandScopeChat, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

import settings
import teams as tm
from handlers.ospiti import _scrivi
from shared.squadre import cerca_squadra
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)
e = lambda x: html.escape(str(x), quote=False)


class Errore(Exception):
    pass


def _is_dev(uid) -> bool:
    d = settings.dev_id()
    return bool(d) and int(uid) == int(d)


def admin() -> list[int]:
    return [int(x) for x in settings.admin_ids()]


def candidati(testo: str) -> list[int]:
    """Gli id per CHI: un numero è l'id; se no la squadra (o il GM) come in /roster → i suoi GM."""
    t = (testo or "").strip()
    if t.lstrip("-").isdigit():
        return [int(t)]
    sq = cerca_squadra(t, tm.get_all_teams()) if t else None
    if not sq:
        raise Errore(f"Nessuna squadra o GM con «{t}».")
    gm = [int(x) for x in sq.get("gm_ids", [])]
    if not gm:
        raise Errore(f"{sq['nome']} non ha GM.")
    return gm


async def nome(bot, uid: int) -> str:
    """«Nome (Squadra)» per i GM, il nome Telegram per gli altri (se il bot lo vede), se no l'id."""
    sq = tm.get_team_by_gm(int(uid))
    tg = None
    try:
        tg = (await bot.get_chat(int(uid))).full_name
    except Exception:
        ingoiato()
    if sq:
        chi = tg or sq.get("gm_nome") or str(uid)
        return f"{chi} ({sq['nome']})"
    return tg or str(uid)


def controlla(uid: int, verso: str) -> None:
    if verso == "+" and int(uid) in admin():
        raise Errore("È già admin.")
    if verso == "-":
        if _is_dev(uid):
            raise Errore("Il dev non si toglie.")
        if int(uid) not in admin():
            raise Errore("Non è admin.")


def cambia(uid: int, verso: str) -> list[int]:
    """Scrive admin_ids (e admin_tolti) in globals.json, il resto com'è. → i nuovi admin_ids."""
    controlla(uid, verso)
    g = settings.load_globals()
    ids = [int(x) for x in g.get("admin_ids", [])]
    tolti = [int(x) for x in g.get("admin_tolti", [])]
    if verso == "+":
        ids.append(int(uid))
        tolti = [x for x in tolti if x != int(uid)]
    else:
        ids = [x for x in ids if x != int(uid)]
        tolti = [x for x in tolti if x != int(uid)] + [int(uid)]
    g["admin_ids"] = ids
    if tolti:
        g["admin_tolti"] = tolti
    else:
        g.pop("admin_tolti", None)
    _scrivi(g)
    logger.info("Admin %s %s → %s", verso, uid, ids)
    return ids


async def _invia(bot, chat, testo: str) -> bool:
    if not chat:
        return False
    try:
        await bot.send_message(chat_id=chat, text=testo, parse_mode="HTML")
        return True
    except Exception as err:
        logger.warning("Admin, messaggio a %s: %s", chat, err)
        return False


async def applica(bot, uid: int, verso: str) -> str:
    """Salva, aggiorna il menu del bot principale e manda i messaggi. → il resoconto per il dev."""
    cambia(uid, verso)
    if verso == "-":
        try:
            await bot.delete_my_commands(scope=BotCommandScopeChat(chat_id=int(uid)))
        except Exception as err:
            logger.warning("Menu di %s: %s", uid, err)
    try:
        from comandi import registra_comandi
        await registra_comandi(bot)
    except Exception as err:
        logger.warning("Menu dopo il cambio admin: %s", err)
    n = await nome(bot, uid)
    g = settings.load_globals()
    if verso == "+":
        gruppo = f"👮 <b>{e(n)}</b> è admin della lega · deciso dal dev"
        canale = f"👮 <b>{e(n)}</b> è un nuovo admin della lega"
        privato = ("👮 Ora sei <b>admin della lega</b>. Nel menu dei comandi trovi quelli da admin (in questo bot "
                   "subito, negli altri entro un giorno).")
    else:
        gruppo = f"👋 <b>{e(n)}</b> non è più admin della lega · deciso dal dev"
        canale = f"👋 <b>{e(n)}</b> non è più admin della lega"
        privato = "👋 Non sei più <b>admin della lega</b>. Grazie del lavoro!"
    fatto = [("gruppo admin", await _invia(bot, g.get("admin_group_id"), gruppo)),
             ("canale principale", await _invia(bot, g.get("main_channel_id"), canale)),
             ("in privato", await _invia(bot, int(uid), privato))]
    esito = " · ".join(f"{'✅' if ok else '⚠️'} {dove}" for dove, ok in fatto)
    return (f"{'✅' if verso == '+' else '🗑️'} <b>{e(n)}</b> {'è admin' if verso == '+' else 'non è più admin'}.\n"
            f"{esito}\n<i>Il menu degli altri bot si aggiorna entro un giorno (o al riavvio).</i>")


async def elenco(bot) -> str:
    ids = admin()
    r = ["👮 <b>Admin della lega</b>"]
    for uid in ids:
        r.append(f"• {e(await nome(bot, uid))} · <code>{uid}</code>" + (" · dev" if _is_dev(uid) else ""))
    if not ids:
        r.append("Nessuno.")
    r.append("\n<i>/dev_admin_aggiungi CHI · /dev_admin_togli CHI (CHI: id, squadra o GM)</i>")
    return "\n".join(r)


def _kb_conferma(uid: int, verso: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("✅ Conferma", callback_data=f"adml:si:{verso}:{uid}"),
                                  InlineKeyboardButton("❌ Annulla", callback_data="adml:no")]])


async def _domanda(bot, uid: int, verso: str) -> str:
    n = await nome(bot, uid)
    return (f"👮 Rendere <b>{e(n)}</b> (<code>{uid}</code>) admin della lega?" if verso == "+" else
            f"👋 Togliere <b>{e(n)}</b> (<code>{uid}</code>) dagli admin della lega?") + \
        "\n<i>Lo dico nel gruppo admin, nel canale principale e a lui in privato.</i>"


async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    await update.effective_message.reply_text(await elenco(context.bot), parse_mode="HTML")


async def _cmd(update: Update, context: ContextTypes.DEFAULT_TYPE, verso: str):
    if not _is_dev(update.effective_user.id):
        return
    msg = update.effective_message
    comando = "/dev_admin_aggiungi" if verso == "+" else "/dev_admin_togli"
    if not context.args:
        await msg.reply_text(f"Uso: {comando} CHI\nCHI: id Telegram, squadra o GM (come in /roster).")
        return
    try:
        ids = candidati(" ".join(context.args))
        if len(ids) == 1:
            controlla(ids[0], verso)
            await msg.reply_text(await _domanda(context.bot, ids[0], verso), parse_mode="HTML",
                                 reply_markup=_kb_conferma(ids[0], verso))
            return
    except Errore as err:
        await msg.reply_text(f"❌ {e(err)}", parse_mode="HTML")
        return
    righe = [[InlineKeyboardButton(await nome(context.bot, u), callback_data=f"adml:sc:{verso}:{u}")] for u in ids]
    righe.append([InlineKeyboardButton("❌ Annulla", callback_data="adml:no")])
    await msg.reply_text("La squadra ha più GM: quale?", reply_markup=InlineKeyboardMarkup(righe))


async def cmd_aggiungi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _cmd(update, context, "+")


async def cmd_togli(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _cmd(update, context, "-")


async def cb_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not _is_dev(q.from_user.id):
        await q.answer("Solo il dev.", show_alert=True)
        return
    await q.answer()
    p = q.data.split(":")
    if p[1] == "no":
        await q.edit_message_text("Annullato.")
        return
    verso, uid = p[2], int(p[3])
    try:
        controlla(uid, verso)
        if p[1] == "sc":
            await q.edit_message_text(await _domanda(context.bot, uid, verso), parse_mode="HTML",
                                      reply_markup=_kb_conferma(uid, verso))
            return
        await q.edit_message_text("⏳ Salvo…")
        testo = await applica(context.bot, uid, verso)
    except Errore as err:
        await q.edit_message_text(f"❌ {e(err)}", parse_mode="HTML")
        return
    await q.edit_message_text(testo, parse_mode="HTML")


def get_handlers():
    return [CommandHandler("dev_admin", cmd_admin), CommandHandler("dev_admin_aggiungi", cmd_aggiungi),
            CommandHandler("dev_admin_togli", cmd_togli), CallbackQueryHandler(cb_admin, pattern=r"^adml:")]
