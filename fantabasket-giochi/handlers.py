"""
Comandi e bottoni di QF Games (v8.0.0). Il menu (/start, /giochi) elenca i giochi di giochi/__init__.py; ogni gioco
ha la sua scheda (regole, modalità, i tuoi record) e le classifiche. Solo i 24 GM (più il dev, per provare): la
guardia shared/solo_lega fa il resto (in privato solo GM, admin e dev; nei gruppi solo quelli della lega).
Higher or lower si gioca anche nel gruppo: una partita per GM, i bottoni solo di chi l'ha iniziata.

Bottoni: qf:home (menu), qf:g:GIOCO (scheda), qf:cls (classifiche); hol:n:MODO (partita nuova), hol:r:ID:su|giu
(risposta), hol:a:ID (avanti dopo una risposta giusta).

1 contro 1 (v8.1.0, sfide.py): nel gruppo la scheda di ogni gioco ha «⚔️ 1 contro 1» accanto a ogni modalità
(qf:s:GIOCO:MODO, sfida aperta); sf:ok:ID accetta, sf:no:ID la ritira, sf:r:ID:ROUND:su|giu risponde. Il tempo
(60 secondi a round, la didascalia ogni 10, 10 minuti per accettare) sono task asyncio di questo processo: al
riavvio le sfide aperte si annullano (al_avvio).
"""
import asyncio
import html
import io
import logging
import math
import time

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup, InputMediaPhoto
from telegram.error import RetryAfter
from telegram.ext import CallbackQueryHandler, CommandHandler

import config
import impostazioni as IMP
import sfide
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


def _gruppo(msg) -> bool:
    chat = getattr(msg, "chat", None)
    return getattr(chat, "type", "private") in ("group", "supergroup")


def scheda(gid: str, uid: int, gruppo: bool = False) -> tuple[str, InlineKeyboardMarkup]:
    """Nel gruppo, accanto a ogni modalità, «⚔️ 1 contro 1» (la sfida si lancia solo nel gruppo)."""
    g = GIOCHI[gid]
    rec = [f"• {e(lbl)}: record <b>{g.record(uid, m)}</b>" for m, lbl in g.MODI.items()]
    t = f"{g.EMOJI} <b>{e(g.NOME)}</b>\n{e(g.DESCRIZIONE)}\n\n<b>I tuoi record</b>\n" + "\n".join(rec)
    t += ("\n\n⚔️ <b>1 contro 1</b>: sfida aperta, il primo GM che accetta gioca contro di te, in tempo reale."
          if gruppo else "\n\n<i>⚔️ Il 1 contro 1 si lancia dal gruppo della lega.</i>")
    righe = [[B(lbl, callback_data=f"{gid}:n:{m}")] + ([B("⚔️ 1 contro 1", callback_data=f"qf:s:{gid}:{m}")] if gruppo else [])
             for m, lbl in g.MODI.items()]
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
        b = sfide.bilancio(gid)
        out.append("<i>⚔️ 1 contro 1 · vinte-perse-pari</i>")
        if not b:
            out.append("nessuna sfida ancora")
        for i, r in enumerate(b[:12], 1):
            out.append(f"{i}. {e(sfide.nome(r['uid'], r['team_id']))} · <b>{r['v']}-{r['p']}-{r['n']}</b>")
    return "\n".join(out)


async def cmd_giochi(update, context):
    t, kb = menu()
    await update.effective_message.reply_text(t, parse_mode="HTML", reply_markup=kb)


async def cmd_classifica(update, context):
    await update.effective_message.reply_text(testo_classifiche(), parse_mode="HTML")


async def cb_menu(update, context):
    q = update.callback_query
    p = q.data.split(":")
    if p[1] == "s" and len(p) > 3:
        await lancia_sfida(q, context.bot, p[2], p[3])
        return
    await q.answer()
    if p[1] == "home":
        t, kb = menu()
    elif p[1] == "g" and len(p) > 2 and p[2] in GIOCHI:
        t, kb = scheda(p[2], q.from_user.id, _gruppo(q.message))
    elif p[1] == "cls":
        t, kb = testo_classifiche(), InlineKeyboardMarkup([[B("⬅️ Giochi", callback_data="qf:home")]])
    else:
        return
    if q.message and q.message.photo:                     # dal bottone sotto una card: un messaggio nuovo
        await q.message.reply_text(t, parse_mode="HTML", reply_markup=kb)
    else:
        await q.edit_message_text(t, parse_mode="HTML", reply_markup=kb)


# ── il ritmo nei gruppi (v8.1.1, Luca 06/12: «l'importante è non fare bloccare») ──────────────────────────────
# Telegram accetta circa 20 modifiche al minuto per gruppo, poi blocca (RetryAfter): nel gruppo un aggiornamento della
# card (o un messaggio nuovo dei giochi) ogni COOLDOWN secondi, per gruppo e non per GM. Ogni aggiornamento prenota il
# suo turno (_prenota, senza await in mezzo: due tocchi insieme non passano tutti e due):
# - tocco nella partita da solo: se il gruppo è occupato il tocco non conta («⏳ aspetta N secondi»), niente salvato;
# - aggiornamenti automatici (sfide: risposta dell'altro, round chiuso, round dopo; sfida aperta, scaduta): aspettano
#   il loro turno, in ordine, e non si perdono;
# - conto alla rovescia della sfida: se il gruppo è occupato quell'aggiornamento si salta (il prossimo dice il tempo giusto).
# In privato niente limite. Se Telegram frena lo stesso, _modifica aspetta e riprova.
COOLDOWN = 4.0
_PROSSIMO: dict[int, float] = {}


def _in_gruppo(chat_id) -> bool:
    try:
        return int(chat_id) < 0
    except (TypeError, ValueError):
        return False


def _prenota(chat_id, aspetta: bool = True) -> float | None:
    """→ i secondi da aspettare prima di aggiornare (0 = subito), o None se il gruppo è occupato e non si aspetta."""
    if not _in_gruppo(chat_id):
        return 0.0
    ora, libero = time.monotonic(), _PROSSIMO.get(int(chat_id), 0.0)
    if ora < libero and not aspetta:
        return None
    turno = max(ora, libero)
    _PROSSIMO[int(chat_id)] = turno + COOLDOWN
    return turno - ora


def _attesa(chat_id) -> int:
    return max(1, math.ceil(_PROSSIMO.get(int(chat_id), 0.0) - time.monotonic()))


def _libera(chat_id, prima: float) -> None:
    """Il tocco prenotato non ha cambiato niente (errore): il turno torna libero."""
    if _in_gruppo(chat_id):
        _PROSSIMO[int(chat_id)] = prima


async def _nel_turno(chat_id) -> None:
    d = _prenota(chat_id)
    if d:
        await asyncio.sleep(d)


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
    png = await _png(d)
    await _nel_turno(chat_id)
    for prova in range(3):
        try:
            m = await bot.send_photo(chat_id, io.BytesIO(png), reply_markup=tastiera(p))
            break
        except RetryAfter as err:                       # nel gruppo Telegram frena: si aspetta e si riprova
            if prova == 2:
                raise
            await asyncio.sleep(_secondi(err) + 0.5)
    hol.segna_messaggio(p["id"], chat_id, m.message_id)
    return None


async def cmd_hol(update, context):
    """/hol [attuale|picco|media]: senza modalità la scheda del gioco."""
    msg, uid = update.effective_message, update.effective_user.id
    modo = (context.args[0].lower() if context.args else "")
    if modo not in hol.MODI:
        t, kb = scheda("hol", uid, _gruppo(msg))
        await msg.reply_text(t, parse_mode="HTML", reply_markup=kb)
        return
    err = await inizia(context.bot, msg.chat_id, uid, modo)
    if err:
        await msg.reply_text(err)


async def cb_hol(update, context):
    q = update.callback_query
    p = q.data.split(":")
    uid = q.from_user.id
    chat = q.message.chat_id
    prima = _PROSSIMO.get(int(chat), 0.0) if _in_gruppo(chat) else 0.0
    if p[1] in ("n", "r", "a") and _prenota(chat, aspetta=False) is None:
        await q.answer(f"⏳ Nel gruppo un tocco ogni {COOLDOWN:g} secondi (limite di Telegram): riprova tra {_attesa(chat)}. "
                       "In privato col bot si gioca senza attese.", show_alert=False)
        return
    try:
        if p[1] == "n":
            await q.answer()
            _libera(chat, prima)                         # inizia prenota da sé il suo turno
            err = await inizia(context.bot, chat, uid, p[2])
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
        _libera(chat, prima)
        await q.answer(str(err), show_alert=True)
        return
    png = await _png(d)
    await _modifica(lambda: q.edit_message_media(InputMediaPhoto(io.BytesIO(png)), reply_markup=tastiera(partita, esito)), q)


def _secondi(err) -> float:
    r = getattr(err, "retry_after", 3)
    return float(r.total_seconds() if hasattr(r, "total_seconds") else r)


async def _modifica(fare, q=None) -> None:
    """Modifica la card; se Telegram frena (RetryAfter: nei gruppi circa 20 modifiche al minuto, v8.1.1) aspetta e
    riprova, e a chi ha toccato lo dice. La risposta è già salvata: senza riprovare la partita restava ferma."""
    for prova in range(3):
        try:
            await fare()
            if q is not None:
                await q.answer()
            return
        except RetryAfter as err:
            sec = _secondi(err)
            if q is not None:
                await q.answer(f"⏳ Troppe mosse nel gruppo: Telegram ci fa aspettare {round(sec)} secondi, poi la card "
                               "si aggiorna da sola. Per giocare veloce, gioca in privato col bot.", show_alert=True)
                q = None
            if prova == 2:
                raise
            await asyncio.sleep(sec + 0.5)


# ── 1 contro 1 ─────────────────────────────────────────────────────────────────

_TASK: set = set()


def _lancia(coro) -> None:
    t = asyncio.get_running_loop().create_task(coro)
    _TASK.add(t)
    t.add_done_callback(_TASK.discard)


def _testo_lobby(s: dict) -> str:
    g = GIOCHI[s["gioco"]]
    return (f"⚔️ <b>{e(sfide.nome(s['uid1'], s['team1']))}</b> lancia una sfida 1 contro 1\n"
            f"{g.EMOJI} {e(g.NOME)} · {e(g.MODI[s['modo']])}\n\n"
            f"Il primo GM che accetta gioca contro di lui, qui nel gruppo: stessi giocatori, {sfide.SECONDI} secondi "
            f"a round, si va avanti quando avete risposto tutti e due. Scade tra {sfide.LOBBY // 60} minuti.")


def _kb_round(s: dict) -> InlineKeyboardMarkup:
    su, giu = GIOCHI[s["gioco"]].bottoni_risposta(s["modo"])
    return InlineKeyboardMarkup([[B(su, callback_data=f"sf:r:{s['id']}:{s['round']}:su"),
                                  B(giu, callback_data=f"sf:r:{s['id']}:{s['round']}:giu")]])


def _kb_fine(s: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[B("⚔️ Rivincita", callback_data=f"qf:s:{s['gioco']}:{s['modo']}"),
                                  B("🎮 Giochi", callback_data="qf:home")]])


def _rimasti(s: dict) -> int:
    import datetime
    return max(0, round((s["scadenza"] - datetime.datetime.now(datetime.timezone.utc)).total_seconds()))


def _didascalia(s: dict) -> str:
    n1, n2 = sfide.nomi(s)
    return f"⚔️ {n1} contro {n2} · round {s['round']} · ⏱ {_rimasti(s)} s"


async def lancia_sfida(q, bot, gid: str, modo: str) -> None:
    uid = q.from_user.id
    if not _gruppo(q.message):
        await q.answer("Il 1 contro 1 si lancia dal gruppo della lega.", show_alert=True)
        return
    puo, team_id = chi_gioca(uid)
    if not puo:
        await q.answer("🔒 I giochi sono per i GM della lega.", show_alert=True)
        return
    try:
        s = await asyncio.to_thread(sfide.apri, gid, modo, uid, team_id, q.message.chat_id)
    except (sfide.Errore, hol.Errore) as err:
        await q.answer(str(err), show_alert=True)
        return
    await q.answer()
    await _nel_turno(q.message.chat_id)
    m = await bot.send_message(q.message.chat_id, _testo_lobby(s), parse_mode="HTML", reply_markup=InlineKeyboardMarkup(
        [[B("⚔️ Accetto", callback_data=f"sf:ok:{s['id']}"), B("✖️ Ritira", callback_data=f"sf:no:{s['id']}")]]))
    sfide.segna_lobby(s["id"], m.message_id)
    _lancia(_scadenza_lobby(bot, s["id"]))


async def _scadenza_lobby(bot, sid: int) -> None:
    await asyncio.sleep(sfide.LOBBY + 1)
    s = await asyncio.to_thread(sfide.scadi, sid)
    if s and s["lobby_id"]:
        await _nel_turno(s["chat_id"])
        try:
            await bot.edit_message_text(f"⌛ La sfida di {e(sfide.nome(s['uid1'], s['team1']))} è scaduta: nessuno ha accettato.",
                                        chat_id=s["chat_id"], message_id=s["lobby_id"], parse_mode="HTML")
        except Exception as err:
            logger.info("Sfida %s scaduta, messaggio non aggiornato: %s", sid, err)


async def _card(bot, s: dict, caption: str, kb, nuova: bool = False) -> None:
    png = await asyncio.to_thread(lambda: hol.immagine(sfide.carta(s)))
    await _nel_turno(s["chat_id"])                  # in ordine: la risposta, il round chiuso, il round dopo
    if nuova:
        m = await bot.send_photo(s["chat_id"], io.BytesIO(png), caption=caption, reply_markup=kb)
        sfide.segna_card(s["id"], m.message_id)
        return
    # nel gruppo Telegram limita le modifiche: si aspetta e si riprova
    await _modifica(lambda: bot.edit_message_media(chat_id=s["chat_id"], message_id=s["card_id"],
                                                   media=InputMediaPhoto(io.BytesIO(png), caption=caption), reply_markup=kb))


async def _orologio(bot, sid: int, rnd: int) -> None:
    """Il conto alla rovescia del round: la didascalia ogni OGNI secondi, poi il round si chiude col tempo scaduto."""
    while True:
        s = await asyncio.to_thread(sfide.sfida, sid)
        if not s or s["fase"] != "domanda" or int(s["round"]) != rnd:
            return
        r = _rimasti(s)
        if r <= 0:
            await _chiudi(bot, sid, rnd, tempo=True)
            return
        attesa = r % sfide.OGNI or sfide.OGNI
        await asyncio.sleep(attesa)
        s = await asyncio.to_thread(sfide.sfida, sid)
        if not s or s["fase"] != "domanda" or int(s["round"]) != rnd:
            return
        if _rimasti(s) > 0 and s["card_id"] and _prenota(s["chat_id"], aspetta=False) is not None:
            try:
                await bot.edit_message_caption(chat_id=s["chat_id"], message_id=s["card_id"], caption=_didascalia(s),
                                               reply_markup=_kb_round(s))
            except Exception as err:
                logger.debug("Didascalia della sfida %s: %s", sid, err)


async def _chiudi(bot, sid: int, rnd: int, tempo: bool = False) -> None:
    res = await asyncio.to_thread(sfide.chiudi_round, sid, rnd, tempo)
    if not res:
        return
    s = res["s"]
    n1, n2 = sfide.nomi(s)
    if res.get("errore"):
        try:
            await bot.edit_message_caption(chat_id=s["chat_id"], message_id=s["card_id"], caption=f"⚠️ {res['errore']}")
        except Exception as err:
            logger.info("Sfida %s annullata: %s", sid, err)
        return
    if res["fine"]:
        if s["esito"] == "pari":
            cap = f"🤝 {n1} e {n2} pari, {s['punti1']} a {s['punti2']}"
        else:
            v, p = (n1, n2) if s["esito"] == "1" else (n2, n1)
            cap = f"🏆 Vince {v} contro {p}, {max(s['punti1'], s['punti2'])} a {min(s['punti1'], s['punti2'])}"
        await _card(bot, s, cap, _kb_fine(s))
        return
    await _card(bot, s, f"✅ Giusto tutti e due: il round {rnd + 1} tra un attimo", None)
    await asyncio.sleep(sfide.PAUSA)
    s2 = await asyncio.to_thread(sfide.prossimo_round, sid, rnd)
    if not s2:
        return
    try:
        await _card(bot, s2, _didascalia(s2), _kb_round(s2))
    except hol.Errore as err:
        await asyncio.to_thread(sfide.chiudi_round, sid, rnd + 1, True)
        logger.info("Sfida %s: %s", sid, err)
        return
    _lancia(_orologio(bot, sid, rnd + 1))


async def cb_sfida(update, context):
    q = update.callback_query
    p = q.data.split(":")
    uid, bot = q.from_user.id, context.bot
    try:
        sid = int(p[2])
        if p[1] == "ok":
            puo, team_id = chi_gioca(uid)
            if not puo:
                raise sfide.Errore("🔒 I giochi sono per i GM della lega.")
            s = await asyncio.to_thread(sfide.accetta, sid, uid, team_id)
            await q.answer("Si gioca!")
            n1, n2 = sfide.nomi(s)
            g = GIOCHI[s["gioco"]]
            await _nel_turno(s["chat_id"])
            await q.edit_message_text(f"⚔️ <b>{e(n1)}</b> contro <b>{e(n2)}</b> · {g.EMOJI} {e(g.NOME)} · "
                                      f"{e(g.MODI[s['modo']])}\nSi gioca qui sotto!", parse_mode="HTML")
            await _card(bot, s, _didascalia(s), _kb_round(s), nuova=True)
            _lancia(_orologio(bot, sid, 1))
        elif p[1] == "no":
            s = await asyncio.to_thread(sfide.ritira, sid, uid)
            await q.answer()
            await _nel_turno(s["chat_id"])
            await q.edit_message_text(f"✖️ {e(sfide.nome(s['uid1'], s['team1']))} ha ritirato la sfida.", parse_mode="HTML")
        elif p[1] == "r":
            rnd, verso = int(p[3]), p[4]
            s, tutti = await asyncio.to_thread(sfide.rispondi, sid, rnd, uid, verso)
            n1, n2 = sfide.nomi(s)
            altro = n2 if int(uid) == int(s["uid1"]) else n1
            su, giu = GIOCHI[s["gioco"]].bottoni_risposta(s["modo"])
            await q.answer(f"Hai risposto {su if verso == 'su' else giu}" + ("" if tutti else f": aspetta {altro}"))
            if tutti:
                await _chiudi(bot, sid, rnd)
            else:
                await _card(bot, s, _didascalia(s), _kb_round(s))
        else:
            await q.answer()
    except (sfide.Errore, hol.Errore) as err:
        await q.answer(str(err), show_alert=True)


async def al_avvio(bot) -> None:
    """Le sfide rimaste aperte dal processo di prima (il tempo era lì): annullate, e si dice nel gruppo."""
    for s in await asyncio.to_thread(sfide.annulla_al_riavvio):
        try:
            if s["card_id"]:
                await bot.edit_message_caption(chat_id=s["chat_id"], message_id=s["card_id"],
                                               caption="⚠️ Sfida annullata: il bot si è riavviato.")
            elif s["lobby_id"]:
                await bot.edit_message_text("⚠️ Sfida annullata: il bot si è riavviato.", chat_id=s["chat_id"],
                                            message_id=s["lobby_id"])
        except Exception as err:
            logger.info("Sfida %s annullata al riavvio: %s", s["id"], err)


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
         "Si gioca in privato e anche nel gruppo: una partita alla volta, i bottoni sono di chi l'ha iniziata.\n\n"
         "⚔️ <b>1 contro 1</b> (solo nel gruppo): dalla scheda del gioco, «⚔️ 1 contro 1» accanto alla modalità. Il primo "
         "GM che accetta gioca contro di te sulla stessa card: 60 secondi a round, si va avanti quando avete risposto "
         "tutti e due (chi non risponde sbaglia). Uno solo giusto: vince lui; tutti e due sbagliati: pari. La serie "
         "conta anche per il tuo record.")
    await update.effective_message.reply_text(t, parse_mode="HTML")


def get_handlers() -> list:
    return [CommandHandler(["start", "giochi"], cmd_giochi), CommandHandler("classifica_giochi", cmd_classifica),
            CommandHandler("hol", cmd_hol), CommandHandler("guida", cmd_guida),
            CommandHandler("dev_giochi", cmd_dev_giochi), CommandHandler("dev_giochi_imposta", cmd_dev_giochi_imposta),
            CallbackQueryHandler(cb_menu, pattern=r"^qf:"), CallbackQueryHandler(cb_hol, pattern=r"^hol:"),
            CallbackQueryHandler(cb_sfida, pattern=r"^sf:")]
