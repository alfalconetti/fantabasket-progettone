"""
Comandi e bottoni di QF Games (v8.0.0). Il menu (/start, /giochi) elenca i giochi di giochi/__init__.py; ogni gioco
ha la sua scheda (regole, modalità, i tuoi record) e le classifiche. Solo i 24 GM (più il dev, per provare): la
guardia shared/solo_lega fa il resto (in privato solo GM, admin e dev; nei gruppi solo quelli della lega).
Higher or lower si gioca anche nel gruppo: una partita per GM, i bottoni solo di chi l'ha iniziata.

Bottoni: qf:home (menu), qf:g:GIOCO (scheda), qf:cls (classifiche); hol:n:MODO (partita nuova), hol:r:ID:su|giu
(risposta), hol:a:ID (avanti dopo una risposta giusta).
"""
import asyncio
import html
import io
import logging

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import CallbackQueryHandler, CommandHandler

import config
import impostazioni as IMP
from giochi import GIOCHI
from giochi import hol

logger = logging.getLogger(__name__)
e = lambda x: html.escape(str(x), quote=False)


def chi_gioca(uid) -> tuple[bool, str | None]:
    """(può giocare, squadra): i GM con la loro squadra; il dev anche senza squadra (per provare)."""
    t = config.squadra_del_gm(uid)
    if t:
        return True, t["id"]
    return config.is_dev(uid), None


# ── il menu, le schede, le classifiche ─────────────────────────────────────────

def menu() -> tuple[str, InlineKeyboardMarkup]:
    righe = [[B(f"{g.EMOJI} {g.NOME}", callback_data=f"qf:g:{gid}")] for gid, g in GIOCHI.items()]
    righe.append([B("🏆 Classifiche", callback_data="qf:cls")])
    t = ("🎮 <b>QF Games</b>\nI giochi della lega, per i GM. Scegline uno: ogni gioco ha le sue modalità, i tuoi "
         "record e la classifica.\n<i>Altri giochi arriveranno qui.</i>")
    return t, InlineKeyboardMarkup(righe)


def scheda(gid: str, uid: int) -> tuple[str, InlineKeyboardMarkup]:
    g = GIOCHI[gid]
    rec = [f"• {e(lbl)}: record <b>{g.record(uid, m)}</b>" for m, lbl in g.MODI.items()]
    t = f"{g.EMOJI} <b>{e(g.NOME)}</b>\n{e(g.DESCRIZIONE)}\n\n<b>I tuoi record</b>\n" + "\n".join(rec)
    righe = [[B(lbl, callback_data=f"{gid}:n:{m}")] for m, lbl in g.MODI.items()]
    righe.append([B("🏆 Classifica", callback_data="qf:cls"), B("⬅️ Giochi", callback_data="qf:home")])
    return t, InlineKeyboardMarkup(righe)


def testo_classifiche() -> str:
    out = ["🏆 <b>Classifiche di QF Games</b>"]
    for gid, g in GIOCHI.items():
        out.append(f"\n{g.EMOJI} <b>{e(g.NOME)}</b>")
        for m, lbl in g.MODI.items():
            righe = g.classifica(m)
            out.append(f"<i>{e(lbl)}</i>")
            if not righe:
                out.append("nessuno ancora")
            for i, r in enumerate(righe, 1):
                out.append(f"{i}. {e(config.nome(r['team_id']))} · <b>{r['record']}</b>")
    return "\n".join(out)


async def cmd_giochi(update, context):
    t, kb = menu()
    await update.effective_message.reply_text(t, parse_mode="HTML", reply_markup=kb)


async def cmd_classifica(update, context):
    await update.effective_message.reply_text(testo_classifiche(), parse_mode="HTML")


async def cb_menu(update, context):
    q = update.callback_query
    p = q.data.split(":")
    await q.answer()
    if p[1] == "home":
        t, kb = menu()
    elif p[1] == "g" and len(p) > 2 and p[2] in GIOCHI:
        t, kb = scheda(p[2], q.from_user.id)
    elif p[1] == "cls":
        t, kb = testo_classifiche(), InlineKeyboardMarkup([[B("⬅️ Giochi", callback_data="qf:home")]])
    else:
        return
    if q.message and q.message.photo:                     # dal bottone sotto una card: un messaggio nuovo
        await q.message.reply_text(t, parse_mode="HTML", reply_markup=kb)
    else:
        await q.edit_message_text(t, parse_mode="HTML", reply_markup=kb)


# ── higher or lower ────────────────────────────────────────────────────────────

def tastiera(p: dict, esito: dict | None = None) -> InlineKeyboardMarkup:
    if not esito:
        su, giu = hol.bottoni_risposta(p["modo"])
        return InlineKeyboardMarkup([[B(su, callback_data=f"hol:r:{p['id']}:su"), B(giu, callback_data=f"hol:r:{p['id']}:giu")]])
    if esito["giusto"]:
        return InlineKeyboardMarkup([[B("➡️ Avanti", callback_data=f"hol:a:{p['id']}")]])
    return InlineKeyboardMarkup([[B("🔁 Rigioca", callback_data=f"hol:n:{p['modo']}"), B("🎮 Giochi", callback_data="qf:home")]])


async def _png(d: dict) -> bytes:
    return await asyncio.to_thread(hol.immagine, d)


async def inizia(bot, chat_id: int, uid: int, modo: str) -> str | None:
    """Una partita nuova nella chat: la card della prima domanda. → un errore da mostrare, o None."""
    puo, team_id = chi_gioca(uid)
    if not puo:
        return "🔒 I giochi sono per i GM della lega."
    try:
        p = await asyncio.to_thread(hol.nuova, uid, team_id, modo, chat_id)
        d = await asyncio.to_thread(hol.carta, p)
    except hol.Errore as err:
        return f"⚠️ {err}"
    m = await bot.send_photo(chat_id, io.BytesIO(await _png(d)), reply_markup=tastiera(p))
    hol.segna_messaggio(p["id"], chat_id, m.message_id)
    return None


async def cmd_hol(update, context):
    """/hol [attuale|picco|media]: senza modalità la scheda del gioco."""
    msg, uid = update.effective_message, update.effective_user.id
    modo = (context.args[0].lower() if context.args else "")
    if modo not in hol.MODI:
        t, kb = scheda("hol", uid)
        await msg.reply_text(t, parse_mode="HTML", reply_markup=kb)
        return
    err = await inizia(context.bot, msg.chat_id, uid, modo)
    if err:
        await msg.reply_text(err)


async def cb_hol(update, context):
    q = update.callback_query
    p = q.data.split(":")
    uid = q.from_user.id
    try:
        if p[1] == "n":
            await q.answer()
            err = await inizia(context.bot, q.message.chat_id, uid, p[2])
            if err:
                await q.message.reply_text(err)
            return
        pid = int(p[2])
        if p[1] == "r":
            esito = await asyncio.to_thread(hol.rispondi, pid, uid, p[3])
            partita = esito["p"]
            d = await asyncio.to_thread(hol.carta, partita, esito)
        elif p[1] == "a":
            partita, esito = await asyncio.to_thread(hol.avanti, pid, uid), None
            d = await asyncio.to_thread(hol.carta, partita)
        else:
            await q.answer()
            return
    except hol.Errore as err:
        await q.answer(str(err), show_alert=True)
        return
    await q.answer()
    await q.edit_message_media(InputMediaPhoto(io.BytesIO(await _png(d))), reply_markup=tastiera(partita, esito))


# ── dev: le impostazioni ───────────────────────────────────────────────────────

def testo_impostazioni() -> str:
    righe = ["⚙️ <b>Impostazioni dei giochi</b> (cambiale con /dev_giochi_imposta CHIAVE VALORE, «default» per tornare indietro)"]
    for k, v, cambiata, desc in IMP.tutte():
        righe.append(f"\n<code>{e(k)}</code> = <b>{e(v)}</b>{' ✏️' if cambiata else ''}\n<i>{e(desc)}</i>")
    try:
        conta = " · ".join(f"{e(lbl)}: {len(hol.giocatori(m))}" for m, lbl in hol.MODI.items())
        righe.append(f"\n<b>Giocatori in gioco oggi</b>\n{conta}")
    except Exception as err:
        righe.append(f"\n⚠️ Giocatori non calcolati: {e(err)}")
    return "\n".join(righe)


async def cmd_dev_giochi(update, context):
    if not config.is_dev(update.effective_user.id):
        return
    t = await asyncio.to_thread(testo_impostazioni)
    await update.effective_message.reply_text(t, parse_mode="HTML")


async def cmd_dev_giochi_imposta(update, context):
    if not config.is_dev(update.effective_user.id):
        return
    msg = update.effective_message
    parti = (msg.text or "").split(maxsplit=2)
    if len(parti) < 3:
        await msg.reply_text("Uso: /dev_giochi_imposta CHIAVE VALORE (es. hol.attuale.soglia_partite 0.25). "
                             "Le chiavi: /dev_giochi")
        return
    try:
        v = IMP.imposta(parti[1], parti[2], update.effective_user.id)
    except IMP.Errore as err:
        await msg.reply_text(f"⚠️ {err}")
        return
    await msg.reply_text(f"✅ {parti[1]} = {v}. I giocatori in gioco si ricalcolano; le partite aperte con giocatori "
                         "non più in gioco finiscono alla prossima risposta.")


async def cmd_guida(update, context):
    t = ("🎮 <b>QF Games</b> · guida\n"
         "/giochi — i giochi: scegline uno, poi la modalità\n"
         "/hol [attuale|picco|media] — Higher or lower subito\n"
         "/classifica_giochi — i record di tutti\n\n"
         "↕️ <b>Higher or lower</b>: il primo giocatore ha il suo valore, il secondo è coperto. Più alto o più basso? "
         "Se indovini il secondo diventa il primo e la serie va avanti, al primo errore finisce; a pari valore vanno "
         "bene tutte e due. <b>Attuale</b>: la fantamedia di quest'anno, tra chi ha giocato almeno una parte delle "
         "partite della sua squadra. <b>Storica</b>: picco in carriera (la stagione migliore) o media in carriera, "
         "tra i giocatori di ieri e di oggi che sono stati più volte tra i migliori della loro stagione.\n"
         "Si gioca in privato e anche nel gruppo: una partita alla volta, i bottoni sono di chi l'ha iniziata.")
    await update.effective_message.reply_text(t, parse_mode="HTML")


def get_handlers() -> list:
    return [CommandHandler(["start", "giochi"], cmd_giochi), CommandHandler("classifica_giochi", cmd_classifica),
            CommandHandler("hol", cmd_hol), CommandHandler("guida", cmd_guida),
            CommandHandler("dev_giochi", cmd_dev_giochi), CommandHandler("dev_giochi_imposta", cmd_dev_giochi_imposta),
            CallbackQueryHandler(cb_menu, pattern=r"^qf:"), CallbackQueryHandler(cb_hol, pattern=r"^hol:")]
