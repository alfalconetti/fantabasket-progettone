"""
Comandi e bottoni di QF Games (v8.0.0). Il menu (/start, /giochi) elenca i giochi di giochi/__init__.py; ogni gioco
ha la sua scheda (regole, modalità, i tuoi record) e le classifiche. Solo i 24 GM (più il dev, per provare): la
guardia shared/solo_lega fa il resto (in privato solo GM, admin e dev; nei gruppi solo quelli della lega).
Higher or lower si gioca anche nel gruppo: una partita per GM, i bottoni solo di chi l'ha iniziata.

Bottoni: qf:home (menu), qf:g:GIOCO (scheda), qf:cls (classifiche); hol:n:MODO (partita nuova), hol:r:ID:su|giu
(risposta), hol:a:ID (il vecchio avanti: dalla v8.4.0 la risposta giusta passa da sola alla domanda dopo), hol:p:ID e
hol:c:ID (⏸️ pausa e ▶️ riprendi, nel gruppo, v8.5.0).

1 contro 1 (v8.1.0, sfide.py): nel gruppo la scheda di ogni gioco ha «⚔️ 1 contro 1» accanto a ogni modalità
(qf:s:GIOCO:MODO, sfida aperta); sf:ok:ID accetta, sf:no:ID la ritira, sf:r:ID:ROUND:su|giu risponde. Il tempo
(60 secondi a round, la didascalia ogni 10, 10 minuti per accettare) sono task asyncio di questo processo: al
riavvio le sfide aperte riprendono da dove erano (al_avvio, v8.1.3).
"""
import asyncio
import json
import html
import io
from datetime import datetime
import logging
import math
import time

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup, InputMediaPhoto
from telegram.error import BadRequest, NetworkError, RetryAfter, TimedOut
from telegram.ext import CallbackQueryHandler, CommandHandler, MessageHandler, filters

import config
import impostazioni as IMP
import sfide
from giochi import GIOCHI
from giochi import hol
from giochi import player as PL
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)
e = lambda x: html.escape(str(x), quote=False)


def _lbl(g, modo: str) -> str:
    """Il nome della modalità (anche «anno:2016» di Higher or lower, v8.10.0)."""
    if hasattr(g, "etichetta"):
        return g.etichetta(modo)
    if hasattr(g, "etichetta_modo") and modo in g.MODI:
        return g.etichetta_modo(modo)
    return g.MODI.get(modo, modo)


def chi_gioca(uid) -> tuple[bool, str | None]:
    """(può giocare, squadra): i GM con la loro squadra; il dev anche senza squadra (per provare)."""
    t = config.squadra_del_gm(uid)
    if t:
        return True, t["id"]
    return config.is_dev(uid), None


# ── il menu, le schede, le classifiche ─────────────────────────────────────────

def menu() -> tuple[str, InlineKeyboardMarkup]:
    righe = [[B(f"{g.EMOJI} {g.NOME}", callback_data=f"qf:g:{gid}")] for gid, g in GIOCHI.items()]
    righe.append([B("🎟 Fantaschedine", callback_data="fs:home"), B("🎰 Totofantabasket", callback_data="tt:home")])   # v8.13.0, v8.16.0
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
    nomi = {m: (g.etichetta_modo(m) if hasattr(g, "etichetta_modo") else lbl) for m, lbl in g.MODI.items()}
    rec = [f"• {e(nomi[m])}: record <b>{e(g.record_testo(uid, m) if hasattr(g, 'record_testo') else g.record(uid, m))}</b>"
           for m in g.MODI]
    t = f"{g.EMOJI} <b>{e(g.NOME)}</b>\n{e(g.DESCRIZIONE)}\n\n<b>I tuoi record</b>\n" + "\n".join(rec)
    sfida = getattr(g, "SFIDA", False)                  # il 1 contro 1 solo nei giochi che lo hanno
    if sfida:
        t += ("\n\n⚔️ <b>1 contro 1</b>: sfida aperta, il primo GM che accetta gioca contro di te, in tempo reale."
              if gruppo else "\n\n<i>⚔️ Il 1 contro 1 si lancia dal gruppo della lega.</i>")
    def _cb(m, dove):                                   # «anno» di Higher or lower: prima la stagione (v8.10.0)
        if gid == "hol" and m == "anno":
            return f"hol:y:{dove}"
        return f"{gid}:n:{m}" if dove == "n" else f"qf:s:{gid}:{m}"
    righe = [[B(nomi[m], callback_data=_cb(m, "n"))] + ([B("⚔️ 1 contro 1", callback_data=_cb(m, "s"))] if gruppo and sfida else [])
             for m in g.MODI]
    righe.append([B("🏆 Classifica", callback_data="qf:cls"), B("⬅️ Giochi", callback_data="qf:home")])
    return t, InlineKeyboardMarkup(righe)


def testo_classifiche() -> str:
    out = ["🏆 <b>Classifiche di QF Games</b>"]
    for gid, g in GIOCHI.items():
        out.append(f"\n{g.EMOJI} <b>{e(g.NOME)}</b>")
        for m, lbl in g.MODI.items():
            lbl = g.etichetta_modo(m) if hasattr(g, "etichetta_modo") else lbl
            righe = g.classifica(m)
            out.append(f"\n<i>{e(lbl)}</i>")                # v8.3.0: una riga vuota tra una classifica e l'altra
            if not righe:
                out.append("nessuno ancora")
            for i, r in enumerate(righe, 1):
                tot = f" · totale {r['totale']}" if r.get("totale") is not None else ""
                if r.get("stagione"):                    # v8.10.0: «media di un anno», la stagione del record
                    tot += f" · {hol.nome_stagione(r['stagione'])}"
                out.append(f"{i}. {e(sfide.nome(r['uid'], r['team_id']))} · <b>{r['record']}</b>{tot}")
            if gid == "hol" and m == "anno" and righe:
                out.append("<i>Per stagione: /classifica_hol_anno</i>")
        if not getattr(g, "SFIDA", False):
            continue
        b = sfide.bilancio(gid)
        out.append("\n<i>⚔️ 1 contro 1 · punti (3 la vittoria, 1 il pari) · vinte-perse-pari</i>")
        if not b:
            out.append("nessuna sfida ancora")
        for i, r in enumerate(b[:12], 1):
            out.append(f"{i}. {e(sfide.nome(r['uid'], r['team_id']))} · <b>{r['punti']} pt</b> · {r['v']}-{r['p']}-{r['n']}")
    return "\n".join(out)


async def cmd_giochi(update, context):
    if getattr(context, "args", None) and context.args[0] == "fs" and not _gruppo(update.effective_message):
        import schedine                                # v8.13.1: dal bottone 🎟 nel gruppo, t.me/BOT?start=fs
        return await schedine.cmd_fantaschedine(update, context)
    if getattr(context, "args", None) and context.args[0] == "tt" and not _gruppo(update.effective_message):
        import toto                                    # v8.16.0: dal bottone 🎰 nel gruppo
        return await toto.cmd_toto(update, context)
    t, kb = menu()
    await update.effective_message.reply_text(t, parse_mode="HTML", reply_markup=kb)


LIMITE = 3800                                            # Telegram: 4096 caratteri a messaggio, con margine


def pezzi(t: str, limite: int = LIMITE) -> list[str]:
    """Un testo lungo in più messaggi (v8.3.0), tagliato tra un blocco e l'altro (righe vuote), mai a metà riga."""
    out, cur = [], ""
    for blocco in t.split("\n\n"):
        cand = blocco if not cur else cur + "\n\n" + blocco
        if len(cand) <= limite:
            cur = cand
            continue
        if cur:
            out.append(cur)
        cur = ""
        for riga in blocco.split("\n"):                 # un blocco solo troppo lungo: a righe
            cand = riga if not cur else cur + "\n" + riga
            if len(cand) > limite and cur:
                out.append(cur)
                cand = riga
            cur = cand
    if cur:
        out.append(cur)
    return out or [""]


async def cmd_classifica(update, context):
    for t in pezzi(testo_classifiche()):
        await update.effective_message.reply_text(t, parse_mode="HTML")


async def cb_menu(update, context):
    q = update.callback_query
    p = q.data.split(":")
    if p[1] == "s" and len(p) > 3:
        modo = ":".join(p[3:])                          # hol «anno:2016» (v8.10.0)
        if p[2] == "hol" and hol.base(modo) == "anno":
            modo = _anno_caso(modo)
            if modo == "anno":
                await q.answer()
                await _scegli_anno(q, "s")
                return
        await lancia_sfida(q, context.bot, p[2], modo)
        return
    await q.answer()
    if p[1] == "home":
        t, kb = menu()
    elif p[1] == "g" and len(p) > 2 and p[2] in GIOCHI:
        t, kb = scheda(p[2], q.from_user.id, _gruppo(q.message))
    elif p[1] == "cls":
        tt = pezzi(testo_classifiche())                 # lunga: il primo pezzo al posto del menu, gli altri sotto
        kb = InlineKeyboardMarkup([[B("⬅️ Giochi", callback_data="qf:home")]])
        if q.message and q.message.photo:
            for i, t in enumerate(tt):
                await q.message.reply_text(t, parse_mode="HTML", reply_markup=kb if i == len(tt) - 1 else None)
            return
        await q.edit_message_text(tt[0], parse_mode="HTML", reply_markup=kb if len(tt) == 1 else None)
        for i, t in enumerate(tt[1:], 1):
            await q.message.reply_text(t, parse_mode="HTML", reply_markup=kb if i == len(tt) - 1 else None)
        return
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
COOLDOWN = None                                          # le prove lo forzano; se no l'impostazione gruppo.cooldown


def _cd() -> float:
    return float(COOLDOWN if COOLDOWN is not None else IMP.get("gruppo.cooldown"))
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
        import salute                                      # v8.20.0: nel report della salute
        salute.conta("tocco rifiutato nel gruppo (limite dei secondi)")
        return None
    turno = max(ora, libero)
    _PROSSIMO[int(chat_id)] = turno + _cd()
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
    if not esito or esito.get("prima"):                 # v8.4.0: dopo una giusta, subito i bottoni della domanda dopo
        su, giu = hol.bottoni_risposta(p["modo"])
        righe = [[B(su, callback_data=f"hol:r:{p['id']}:{p['passo']}:su"),          # v8.8.6: col numero della domanda
                  B(giu, callback_data=f"hol:r:{p['id']}:{p['passo']}:giu")]]
        if _in_gruppo(p.get("chat_id")):               # v8.5.0: la pausa, solo nel gruppo (in privato non blocca nessuno)
            righe.append([B("⏸️ Pausa", callback_data=f"hol:p:{p['id']}")])
        return InlineKeyboardMarkup(righe)
    if esito["giusto"]:
        return InlineKeyboardMarkup([[B("➡️ Avanti", callback_data=f"hol:a:{p['id']}")]])
    return InlineKeyboardMarkup([[B("🔁 Rigioca", callback_data=f"hol:n:{p['modo']}"), B("🎮 Giochi", callback_data="qf:home")],
                                 [B("📋 Recap", callback_data=f"rec:p:{p['id']}")]])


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
            m = await bot.send_photo(chat_id, io.BytesIO(png), caption=hol.didascalia(p), reply_markup=tastiera(p))
            break
        except RetryAfter as err:                       # nel gruppo Telegram frena: si aspetta e si riprova
            if prova == 2:
                raise
            await asyncio.sleep(_secondi(err) + 0.5)
    hol.segna_messaggio(p["id"], chat_id, m.message_id)
    return None


async def cmd_hol(update, context):
    """/hol [attuale|picco|media|prime|anno [STAGIONE]]: senza modalità la scheda del gioco."""
    msg, uid = update.effective_message, update.effective_user.id
    modo = (context.args[0].lower() if context.args else "")
    if modo == "anno":                                  # v8.10.0: /hol anno [2015-16]
        s = hol.leggi_stagione(" ".join(context.args[1:])) if len(context.args) > 1 else None
        if s not in hol.stagioni_anno():
            t, kb = testo_anni("n")
            await msg.reply_text(("Stagione non disponibile. " if len(context.args) > 1 else "") + t, parse_mode="HTML",
                                 reply_markup=kb)
            return
        modo = f"anno:{s}"
    if not hol.valido(modo):
        t, kb = scheda("hol", uid, _gruppo(msg))
        await msg.reply_text(t, parse_mode="HTML", reply_markup=kb)
        return
    err = await inizia(context.bot, msg.chat_id, uid, modo)
    if err:
        await msg.reply_text(err)


# ── media di un anno (v8.10.0, Luca 09/12): la stagione coi bottoni, prima il decennio poi l'anno ────────────────
# hol:y:DOVE (i decenni) e hol:y:DOVE:DECENNIO (le stagioni); DOVE: n partita, s sfida, c classifica (hol:k:STAGIONE)

def _anno_caso(modo: str) -> str:
    if modo == "anno:caso":
        import random
        ss = hol.stagioni_anno()
        return f"anno:{random.choice(ss)}" if ss else "anno"
    return modo


def _decennio(s: int) -> int:
    return (int(s) - 1) // 10 * 10


def testo_anni(dove: str, dec: int | None = None) -> tuple[str, InlineKeyboardMarkup]:
    ss = hol.stagioni_anno()
    cosa = {"n": "per la partita", "s": "per la sfida", "c": "di cui vedere la classifica"}[dove]
    if dec is None:
        decenni = sorted({_decennio(s) for s in ss})
        bott = [B(f"{d}-{str(d + 9)[-2:]}", callback_data=f"hol:y:{dove}:{d}") for d in decenni]
        righe = [bott[i:i + 3] for i in range(0, len(bott), 3)]
        if dove != "c":
            righe.append([B("🎲 A caso", callback_data="hol:n:anno:caso" if dove == "n" else "qf:s:hol:anno:caso")])
        return f"📅 <b>Quale stagione?</b> ({cosa})", InlineKeyboardMarkup(righe)
    anni = [s for s in ss if _decennio(s) == dec]
    def cb(s):
        return {"n": f"hol:n:anno:{s}", "s": f"qf:s:hol:anno:{s}", "c": f"hol:k:{s}"}[dove]
    bott = [B(hol.nome_stagione(s), callback_data=cb(s)) for s in anni]
    righe = [bott[i:i + 4] for i in range(0, len(bott), 4)] + [[B("↩️ Indietro", callback_data=f"hol:y:{dove}")]]
    return f"📅 <b>Quale stagione?</b> ({cosa}) · {dec}-{str(dec + 9)[-2:]}", InlineKeyboardMarkup(righe)


async def _scegli_anno(q, dove: str, dec: int | None = None) -> None:
    t, kb = testo_anni(dove, dec)
    if q.message and q.message.photo:                   # dal bottone sotto una card: un messaggio nuovo
        await q.message.reply_text(t, parse_mode="HTML", reply_markup=kb)
    else:
        await q.edit_message_text(t, parse_mode="HTML", reply_markup=kb)


def testo_classifica_anno(s: int) -> str:
    righe = hol.classifica(f"anno:{s}", 20)
    out = [f"📅 <b>Higher or lower · media di un anno · {hol.nome_stagione(s)}</b>"]
    if not righe:
        out.append("Nessun record su questa stagione, per ora.")
    for i, r in enumerate(righe, 1):
        out.append(f"{i}. {e(sfide.nome(r['uid'], r['team_id']))} · <b>{r['record']}</b>")
    return "\n".join(out)


async def cmd_classifica_hol_anno(update, context):
    """/classifica_hol_anno [STAGIONE] (v8.10.0): la classifica di una stagione di «media di un anno»."""
    msg = update.effective_message
    s = hol.leggi_stagione(" ".join(context.args)) if context.args else None
    if s is None or s not in hol.stagioni_anno():
        t, kb = testo_anni("c")
        await msg.reply_text(("Stagione non trovata. " if context.args else "") + t, parse_mode="HTML", reply_markup=kb)
        return
    await msg.reply_text(testo_classifica_anno(s), parse_mode="HTML")


async def cb_hol(update, context):
    q = update.callback_query
    p = q.data.split(":")
    uid = q.from_user.id
    chat = q.message.chat_id
    if p[1] == "y":                                     # v8.10.0: la scelta della stagione
        await q.answer()
        await _scegli_anno(q, p[2], int(p[3]) if len(p) > 3 else None)
        return
    if p[1] == "k":
        await q.answer()
        await q.edit_message_text(testo_classifica_anno(int(p[2])), parse_mode="HTML",
                                  reply_markup=InlineKeyboardMarkup([[B("↩️ Altra stagione", callback_data="hol:y:c")]]))
        return
    prima = _PROSSIMO.get(int(chat), 0.0) if _in_gruppo(chat) else 0.0
    if p[1] in ("n", "r", "a", "p", "c") and _prenota(chat, aspetta=False) is None:
        await q.answer(f"⏳ Nel gruppo un tocco ogni {_cd():g} secondi (limite di Telegram): riprova tra {_attesa(chat)}. "
                       "In privato col bot si gioca senza attese.", show_alert=False)
        return
    try:
        if p[1] == "n":
            await q.answer()
            _libera(chat, prima)                         # inizia prenota da sé il suo turno
            modo = _anno_caso(":".join(p[2:]))           # «anno:2016», «anno:caso» (v8.10.0)
            if modo == "anno":
                await _scegli_anno(q, "n")
                return
            err = await inizia(context.bot, chat, uid, modo)
            if err:
                await q.message.reply_text(err)
            return
        pid = int(p[2])
        if p[1] == "r":
            passo, verso = (int(p[3]), p[4]) if len(p) == 5 else (None, p[3])     # i bottoni di prima della v8.8.6: senza
            esito = await asyncio.to_thread(hol.rispondi, pid, uid, verso, passo)
            partita = esito["p"]
            d = await asyncio.to_thread(hol.carta, partita, esito)
        elif p[1] == "a":
            partita, esito = await asyncio.to_thread(hol.avanti, pid, uid), None
            d = await asyncio.to_thread(hol.carta, partita)
        elif p[1] in ("p", "c"):                        # v8.5.0: ⏸️ Pausa / ▶️ Riprendi: cambiano solo didascalia e bottoni
            if p[1] == "p":
                partita, scaduta = await asyncio.to_thread(hol.metti_in_pausa, pid, uid), False
                kb, avviso = InlineKeyboardMarkup([[B("▶️ Riprendi", callback_data=f"hol:c:{pid}")]]), "⏸️ In pausa: il gruppo è libero"
            else:
                partita, scaduta = await asyncio.to_thread(hol.togli_pausa, pid, uid)
                if scaduta:
                    kb, avviso = tastiera(partita, {"giusto": False}), "⌛ La pausa è durata troppo: partita chiusa"
                else:
                    kb, avviso = tastiera(partita), "▶️ Si riprende"
            await _modifica(lambda: q.edit_message_caption(caption=hol.didascalia(partita), reply_markup=kb), q, avviso)
            return
        else:
            await q.answer()
            return
    except hol.Errore as err:
        _libera(chat, prima)
        if p[1] in ("r", "a") and await _rinfresca(q, int(p[2]), uid):    # v8.8.6: la card rimasta indietro si aggiorna
            return
        await q.answer(str(err), show_alert=True)
        return
    png = await _png(d)
    avviso = f"✅ Giusto! Serie {partita['serie']}" if esito and esito.get("giusto") else None
    await _modifica(lambda: q.edit_message_media(InputMediaPhoto(io.BytesIO(png), caption=hol.didascalia(partita, esito)),
                                              reply_markup=tastiera(partita, esito)), q, avviso)


async def _rinfresca(q, pid: int, uid: int) -> bool:
    """v8.8.6 (Luca, 08/12: un errore di rete a metà, la risposta salvata ma la card no; poi «è già andata avanti o è
    chiusa» e chi giocava restava lì): un bottone di una card rimasta indietro la rimette com'è la partita adesso.
    Solo per chi gioca. → True se l'ha fatto."""
    p = await asyncio.to_thread(hol.partita, pid)
    if not p or int(p["uid"]) != int(uid):
        return False
    if p["stato"] == "aperta" and p["fase"] == "avanti":          # rimasta a metà tra la risposta e la domanda dopo
        p = await asyncio.to_thread(hol._passa, pid)
    if p["stato"] == "aperta" and p["fase"] == "domanda":
        png = await _png(await asyncio.to_thread(hol.carta, p))
        await _modifica(lambda: q.edit_message_media(InputMediaPhoto(io.BytesIO(png), caption=hol.didascalia(p)),
                                                  reply_markup=tastiera(p)), q,
                        "🔄 La card era rimasta indietro (problema di rete): ecco la domanda di adesso")
        return True
    if p["stato"] in ("finita", "abbandonata"):
        fine = {"giusto": False}
        await _modifica(lambda: q.edit_message_caption(caption=hol.didascalia(p, fine), reply_markup=tastiera(p, fine)), q,
                        f"🔄 La partita era già finita (problema di rete): serie {p['serie']}")
        return True
    if p["stato"] == "in_pausa":
        await _modifica(lambda: q.edit_message_caption(caption=hol.didascalia(p), reply_markup=InlineKeyboardMarkup(
            [[B("▶️ Riprendi", callback_data=f"hol:c:{pid}")]])), q, "🔄 La partita è in pausa")
        return True
    return False


def _secondi(err) -> float:
    r = getattr(err, "retry_after", 3)
    return float(r.total_seconds() if hasattr(r, "total_seconds") else r)


async def _modifica(fare, q=None, avviso: str | None = None) -> None:
    """Modifica la card; se Telegram frena (RetryAfter: nei gruppi circa 20 modifiche al minuto, v8.1.1) aspetta e
    riprova, e a chi ha toccato lo dice. La risposta è già salvata: senza riprovare la partita restava ferma."""
    for prova in range(3):
        try:
            await fare()
            if q is not None:
                await q.answer(avviso)
            return
        except RetryAfter as err:
            sec = _secondi(err)
            if q is not None:
                import salute
                salute.conta("Telegram fa aspettare (troppe mosse nel gruppo)")
                await q.answer(f"⏳ Troppe mosse nel gruppo: Telegram ci fa aspettare {round(sec)} secondi, poi la card "
                               "si aggiorna da sola. Per giocare veloce, gioca in privato col bot.", show_alert=True)
                q = None
            if prova == 2:
                raise
            await asyncio.sleep(sec + 0.5)
        except BadRequest as err:                    # (è una NetworkError per python-telegram-bot: non si riprova)
            if "not modified" in str(err).lower():
                if q is not None:
                    await q.answer(avviso)
                return
            raise
        except (NetworkError, TimedOut):             # v8.8.6: la rete che salta (httpx.ConnectError): si riprova
            if prova == 2:
                import salute
                salute.conta("rete: card non aggiornata dopo 3 tentativi")
                if q is not None:
                    try:
                        await q.answer("⚠️ Problema di rete: la mossa è salvata, tocca di nuovo un bottone e la card "
                                       "si aggiorna.", show_alert=True)
                    except Exception:
                        ingoiato()
                raise
            await asyncio.sleep(1 + prova)


# ── 1 contro 1 ─────────────────────────────────────────────────────────────────

_TASK: set = set()


def _lancia(coro) -> None:
    t = asyncio.get_running_loop().create_task(coro)
    _TASK.add(t)
    t.add_done_callback(_TASK.discard)


def _testo_lobby(s: dict) -> str:
    g = GIOCHI[s["gioco"]]
    return (f"⚔️ <b>{e(sfide.nome(s['uid1'], s['team1']))}</b> lancia una sfida 1 contro 1\n"
            f"{g.EMOJI} {e(g.NOME)} · {e(_lbl(g, s['modo']))}\n\n"
            f"Il primo GM che accetta gioca contro di lui, qui nel gruppo: stessi giocatori, {sfide.secondi():g} secondi "
            f"a round, si va avanti quando avete risposto tutti e due. Scade tra {max(1, round(sfide.lobby() / 60))} minuti.")


def _kb_round(s: dict) -> InlineKeyboardMarkup:
    su, giu = GIOCHI[s["gioco"]].bottoni_risposta(s["modo"])
    return InlineKeyboardMarkup([[B(su, callback_data=f"sf:r:{s['id']}:{s['round']}:su"),
                                  B(giu, callback_data=f"sf:r:{s['id']}:{s['round']}:giu")]])


def _kb_fine(s: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[B("⚔️ Rivincita", callback_data=f"qf:s:{s['gioco']}:{s['modo']}"),
                                  B("🎮 Giochi", callback_data="qf:home")], [B("📋 Recap", callback_data=f"rec:s:{s['id']}")]])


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
    if gid == PL.GIOCO:                                  # Indovina il /player: la sua sfida (al meglio di)
        await lancia_sfida_player(q, bot, modo)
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
    s = await asyncio.to_thread(sfide.sfida, sid)
    if not s or s["fase"] != "attesa":
        return
    await asyncio.sleep(_rimasti(s) + 1)            # fino alla scadenza salvata (anche dopo un riavvio)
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
        await asyncio.to_thread(sfide.battito, sid)
        r = _rimasti(s)
        if r <= 0:
            await _chiudi(bot, sid, rnd, tempo=True)
            return
        o = sfide.ogni()
        attesa = r % o or o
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
    await asyncio.sleep(sfide.pausa())
    await _round_dopo(bot, sid, rnd)


async def _round_dopo(bot, sid: int, rnd: int) -> None:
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
                                      f"{e(_lbl(g, s['modo']))}\nSi gioca qui sotto!", parse_mode="HTML")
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
    """Le sfide rimaste aperte dal processo di prima riprendono (v8.1.3; prima si annullavano): la sfida da accettare
    riparte col tempo che le restava, il round in corso col conto alla rovescia allungato del tempo da spento (sfide.riprendi;
    se avevano già risposto tutti e due si chiude subito), il round già chiuso passa al round dopo."""
    await riprendi_player(bot)
    for s in await asyncio.to_thread(sfide.riprendi):
        sid, rnd = s["id"], int(s["round"])
        logger.info("Sfida %s ripresa dopo il riavvio (fase %s, round %s)", sid, s["fase"], rnd)
        if s["fase"] == "attesa":
            _lancia(_scadenza_lobby(bot, sid))
        elif s["fase"] == "domanda" and s["r1"] and s["r2"]:
            _lancia(_chiudi(bot, sid, rnd))
        elif s["fase"] == "domanda" and not s["card_id"]:     # spento tra «Accetto» e la card: la card adesso
            try:
                await _card(bot, s, _didascalia(s), _kb_round(s), nuova=True)
            except Exception as err:
                logger.info("Sfida %s ripresa, card non mandata: %s", sid, err)
            _lancia(_orologio(bot, sid, rnd))
        elif s["fase"] == "domanda":
            if s["card_id"] and _prenota(s["chat_id"], aspetta=False) is not None:
                try:
                    await bot.edit_message_caption(chat_id=s["chat_id"], message_id=s["card_id"],
                                                   caption="▶️ Si riprende · " + _didascalia(s), reply_markup=_kb_round(s))
                except Exception as err:
                    logger.info("Sfida %s ripresa, didascalia non aggiornata: %s", sid, err)
            _lancia(_orologio(bot, sid, rnd))
        elif s["fase"] == "rivelata":
            _lancia(_round_dopo(bot, sid, rnd))


# ── Indovina il /player (v8.2.0; v8.3.0 più card per partita e 1 contro 1) ───────────────────────────────────
# Il tempo è un task per partita (_ritmo_player) o sfida (_ritmo_sfida_player); i messaggi di chi gioca arrivano a
# msg_player (nel gruppo il bot deve vedere i messaggi: privacy di BotFather disattivata, o bot amministratore).
# _APERTE: (chat, uid) → ("p", id partita) o ("s", id sfida), per scartare subito gli altri messaggi senza database.

_APERTE: dict[tuple[int, int], tuple[str, int]] = {}


def _kb_player(p: dict):
    if p["stato"] == "aperta" and p["fase"] == "domanda":
        return InlineKeyboardMarkup([[B("🏳️ Passo", callback_data=f"player:x:{p['id']}")]])
    return None                                       # finita: i bottoni sono nel messaggio conclusivo (v8.3.3)


def _kb_fine_player(p: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[B("🔁 Rigioca", callback_data=f"player:n:{p['modo']}"), B("🎮 Giochi", callback_data="qf:home")],
                                 [B("📋 Recap", callback_data=f"rec:p:{p['id']}")]])


async def _annuncia(bot, chat_id: int, testo: str, kb) -> None:
    """Il messaggio conclusivo in fondo alla chat (v8.3.3, Luca 07/12: «il messaggio della partita resta su»)."""
    await _nel_turno(chat_id)
    for prova in range(3):
        try:
            await bot.send_message(chat_id, testo, reply_markup=kb)
            return
        except RetryAfter as err:
            if prova == 2:
                return
            await asyncio.sleep(_secondi(err) + 0.5)
        except Exception as err:
            logger.info("Messaggio conclusivo non mandato: %s", err)
            return


async def _manda_card(bot, chat_id: int, png: bytes, caption: str, kb):
    await _nel_turno(chat_id)
    for prova in range(3):
        try:
            return await bot.send_photo(chat_id, io.BytesIO(png), caption=caption, reply_markup=kb)
        except RetryAfter as err:
            if prova == 2:
                raise
            await asyncio.sleep(_secondi(err) + 0.5)


async def inizia_player(bot, chat_id: int, uid: int, modo: str = PL.MODO_BASE) -> str | None:
    puo, team_id = chi_gioca(uid)
    if not puo:
        return "🔒 I giochi sono per i GM della lega."
    try:
        p = await asyncio.to_thread(PL.nuova, uid, team_id, chat_id, None, modo)
        png = await asyncio.to_thread(lambda: PL.immagine(PL.carta(p)))
    except PL.Errore as err:
        return f"⚠️ {err}"
    m = await _manda_card(bot, chat_id, png, PL.didascalia(p), _kb_player(p))
    PL.segna_messaggio(p["id"], m.message_id)
    for k, v in list(_APERTE.items()):                    # la partita di prima del GM (chiusa da nuova)
        if k[1] == int(uid) and v[0] == "p":
            del _APERTE[k]
    _APERTE[(int(chat_id), int(uid))] = ("p", p["id"])
    _lancia(_ritmo_player(bot, p["id"]))
    return None


async def _aggiorna_player(bot, pid: int) -> None:
    """La card in corso com'è adesso: prima il turno nel gruppo, poi si rilegge e si disegna (l'ultima è sempre giusta)."""
    p = await asyncio.to_thread(PL.partita, pid)
    for _ in range(25):                                # la card appena partita sta arrivando: la si aspetta
        if not p or p["message_id"]:
            break
        await asyncio.sleep(0.2)
        p = await asyncio.to_thread(PL.partita, pid)
    if not p or not p["message_id"]:
        return
    await _nel_turno(p["chat_id"])
    p = await asyncio.to_thread(PL.partita, pid)
    if not p or not p["message_id"]:
        return
    png = await asyncio.to_thread(lambda: PL.immagine(PL.carta(p)))
    try:
        await _modifica(lambda: bot.edit_message_media(chat_id=p["chat_id"], message_id=p["message_id"],
                                                       media=InputMediaPhoto(io.BytesIO(png), caption=PL.didascalia(p)),
                                                       reply_markup=_kb_player(p)))
    except Exception as err:
        logger.info("Indovina il /player %s: card non aggiornata: %s", pid, err)
    if p["stato"] == "finita":
        f = await asyncio.to_thread(PL.da_annunciare, pid)
        if f:
            await _annuncia(bot, f["chat_id"], PL.testo_fine(f), _kb_fine_player(f))


def _chiusa(chat_id, uid, pid: int | None = None) -> None:
    """La chat non legge più i messaggi di quel GM per la partita da solo pid: solo se è ancora quella (se nel
    frattempo è in una sfida o in un'altra partita, quella resta)."""
    k = (int(chat_id), int(uid))
    v = _APERTE.get(k)
    if v and v[0] == "p" and (pid is None or v[1] == int(pid)):
        del _APERTE[k]


async def _ritmo_player(bot, pid: int) -> None:
    """Il tempo della partita: gli indizi (una volta sola per indizio), la card persa a tempo, la pausa con la
    soluzione e la card dopo (un messaggio nuovo), fino all'ultima."""
    import datetime
    while True:
        p = await asyncio.to_thread(PL.partita, pid)
        if not p or p["stato"] != "aperta":
            if p and p["stato"] == "abbandonata":            # ha iniziato un'altra partita: la card lo dice
                _chiusa(p["chat_id"], p["uid"], pid)
                await _aggiorna_player(bot, pid)
            return
        await asyncio.to_thread(PL.battito, pid)
        r = (p["scadenza"] - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
        if r > 0:
            await asyncio.sleep(min(r, 5))
            continue
        if p["fase"] == "domanda":
            q = await asyncio.to_thread(PL.avanza, pid, int(p["passo"]))
            if q:
                if q["stato"] != "aperta":
                    _chiusa(q["chat_id"], q["uid"], pid)
                await _aggiorna_player(bot, pid)
        elif p["fase"] == "pausa":
            q = await asyncio.to_thread(PL.prossima_card, pid)
            if q:
                png = await asyncio.to_thread(lambda: PL.immagine(PL.carta(q)))
                m = await _manda_card(bot, q["chat_id"], png, PL.didascalia(q), _kb_player(q))
                PL.segna_messaggio(pid, m.message_id)


async def _risultato_player(bot, pid: int, res: dict) -> None:
    if res.get("fine_card") and res["p"]["stato"] != "aperta":
        _chiusa(res["p"]["chat_id"], res["p"]["uid"], pid)
    await _aggiorna_player(bot, pid)


# 1 contro 1

def _testo_lobby_player(s: dict) -> str:
    st = s["stato_gioco"]
    return (f"⚔️ <b>{e(sfide.nome(s['uid1'], s['team1']))}</b> lancia una sfida 1 contro 1\n"
            f"{PL.EMOJI} {e(PL.NOME)} · {e(PL.etichetta_modo(s['modo']) if s['modo'] in PL.MODI else s['modo'])} · "
            f"<b>al meglio di {st['meglio_di']}</b>\n\n"
            f"Il primo GM che accetta gioca contro di lui, qui nel gruppo: stessa card per tutti e due, scrivete il nome "
            f"in chat; la card la vince chi lo indovina per primo ({IMP.get('player.sfida.tentativi')} tentativi a testa), "
            f"se nessuno la indovina non conta. Scade tra {max(1, round(sfide.lobby() / 60))} minuti.")


def _kb_lobby_player(s: dict) -> InlineKeyboardMarkup:
    st = s["stato_gioco"]
    scelte = [B(("• " if n == st["meglio_di"] else "") + f"{n}" + (" •" if n == st["meglio_di"] else ""),
                callback_data=f"sp:m:{s['id']}:{n}") for n in IMP.get("player.sfida.scelte")]
    return InlineKeyboardMarkup([[B("Al meglio di:", callback_data=f"sp:i:{s['id']}")] + scelte,
                                 [B("⚔️ Accetto", callback_data=f"sp:ok:{s['id']}"), B("✖️ Ritira", callback_data=f"sp:no:{s['id']}")]])


def _kb_sfida_player(s: dict):
    if s["fase"] == "domanda":
        return InlineKeyboardMarkup([[B("🏳️ Mi arrendo", callback_data=f"sp:x:{s['id']}")]])
    return None                                       # finita: i bottoni sono nel messaggio conclusivo (v8.3.3)


def _kb_fine_sfida_player(s: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[B("⚔️ Rivincita", callback_data=f"qf:s:player:{s['modo']}"), B("🎮 Giochi", callback_data="qf:home")],
                                 [B("📋 Recap", callback_data=f"rec:s:{s['id']}")]])


# v8.8.1 (Luca, 08/12): a fine partita «📋 Recap», l'immagine della partita come in /admin_partite ID, per rivederla
# subito. Solo chi ha giocato (o un admin); una volta per partita (poi: «già mandato»).
_RECAP_FATTI: set = set()


async def cb_recap(update, context):
    q = update.callback_query
    uid = q.from_user.id
    try:
        _r, tipo, ident = q.data.split(":")
        ident = int(ident)
    except ValueError:
        await q.answer()
        return
    t = "giochi_partite" if tipo == "p" else "giochi_sfide"
    import db
    r = await asyncio.to_thread(db.q, f"SELECT * FROM {t} WHERE id = %s", (ident,), True)
    if not r:
        await q.answer("Partita non trovata.", show_alert=True)
        return
    giocatori = {int(r["uid"])} if tipo == "p" else {int(x) for x in (r["uid1"], r["uid2"]) if x}
    if uid not in giocatori and not (config.is_dev(uid) or int(uid) in config.admin_ids()):
        await q.answer("Il recap lo chiede chi ha giocato.", show_alert=True)
        return
    if (tipo, ident) in _RECAP_FATTI:
        await q.answer("📋 Recap già mandato, qui sopra.")
        return
    _RECAP_FATTI.add((tipo, ident))
    await q.answer("📋 Preparo il recap…")
    import storico
    try:
        f = {**storico.leggi_filtri([]), "codice": (r["gioco"], "partita" if tipo == "p" else "sfida", r["numero"])}
        d = await asyncio.to_thread(storico.dati, f)
        png = await asyncio.to_thread(storico.crea, d)
    except Exception as err:
        _RECAP_FATTI.discard((tipo, ident))
        logger.warning("Recap non riuscito (%s %s): %s", tipo, ident, err)
        await q.answer("Recap non riuscito, riprova.", show_alert=True)
        return
    p = d["partite"][0]
    cap = f"📋 Recap · {p['id']} · {p['titolo']}"
    chat = q.message.chat_id
    if _in_gruppo(chat):
        await _nel_turno(chat)                        # il cooldown del gruppo, come le card
    w, h = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
    try:
        if h <= 19 * w and w + h <= 9500:
            await context.bot.send_photo(chat, io.BytesIO(png), caption=cap, reply_to_message_id=q.message.message_id)
        else:
            await context.bot.send_document(chat, io.BytesIO(png), filename=f"recap_{p['id']}.png", caption=cap,
                                            reply_to_message_id=q.message.message_id)
    except Exception as err:
        _RECAP_FATTI.discard((tipo, ident))
        logger.warning("Recap non mandato: %s", err)


async def lancia_sfida_player(q, bot, modo: str = PL.MODO_BASE) -> None:
    uid, chat = q.from_user.id, q.message.chat_id
    puo, team_id = chi_gioca(uid)
    if not puo:
        await q.answer("🔒 I giochi sono per i GM della lega.", show_alert=True)
        return
    try:
        s = await asyncio.to_thread(PL.sfida_apri, uid, team_id, chat, modo)
    except PL.Errore as err:
        await q.answer(str(err), show_alert=True)
        return
    await q.answer()
    await _nel_turno(chat)
    m = await bot.send_message(chat, _testo_lobby_player(s), parse_mode="HTML", reply_markup=_kb_lobby_player(s))
    sfide.segna_lobby(s["id"], m.message_id)
    _lancia(_scadenza_lobby(bot, s["id"]))


async def _aggiorna_sfida_player(bot, sid: int) -> None:
    s = await asyncio.to_thread(PL.sfida, sid)
    for _ in range(25):                                # la card del giocatore appena partito sta arrivando: la si aspetta
        if not s or s["card_id"]:
            break
        await asyncio.sleep(0.2)
        s = await asyncio.to_thread(PL.sfida, sid)
    if not s or not s["card_id"]:
        return
    await _nel_turno(s["chat_id"])
    s = await asyncio.to_thread(PL.sfida, sid)
    if not s or not s["card_id"]:
        return
    png = await asyncio.to_thread(lambda: PL.immagine(PL.carta_sfida(s)))
    try:
        await _modifica(lambda: bot.edit_message_media(chat_id=s["chat_id"], message_id=s["card_id"],
                                                       media=InputMediaPhoto(io.BytesIO(png), caption=PL.didascalia_sfida(s)),
                                                       reply_markup=_kb_sfida_player(s)))
    except Exception as err:
        logger.info("Sfida %s (Indovina il /player): card non aggiornata: %s", sid, err)
    if s["fase"] == "finita":
        f = await asyncio.to_thread(PL.sfida_da_annunciare, sid)
        if f:
            await _annuncia(bot, f["chat_id"], PL.testo_fine_sfida(f), _kb_fine_sfida_player(f))


async def _card_sfida_nuova(bot, s: dict) -> None:
    png = await asyncio.to_thread(lambda: PL.immagine(PL.carta_sfida(s)))
    m = await _manda_card(bot, s["chat_id"], png, PL.didascalia_sfida(s), _kb_sfida_player(s))
    sfide.segna_card(s["id"], m.message_id)


def _apri_sfida_chat(s: dict) -> None:
    for u in (s["uid1"], s["uid2"]):
        if u:
            _APERTE[(int(s["chat_id"]), int(u))] = ("s", s["id"])


def _chiudi_sfida_chat(s: dict) -> None:
    for u in (s["uid1"], s["uid2"]):
        if u and _APERTE.get((int(s["chat_id"]), int(u))) == ("s", s["id"]):
            del _APERTE[(int(s["chat_id"]), int(u))]


async def _ritmo_sfida_player(bot, sid: int) -> None:
    import datetime
    while True:
        s = await asyncio.to_thread(PL.sfida, sid)
        if not s or s["fase"] not in ("domanda", "rivelata"):
            if s:
                _chiudi_sfida_chat(s)
            return
        await asyncio.to_thread(sfide.battito, sid)
        r = (s["scadenza"] - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
        if r > 0:
            await asyncio.sleep(min(r, 5))
            continue
        if s["fase"] == "domanda":
            q = await asyncio.to_thread(PL.sfida_avanza, sid, int(s["round"]), int(s["stato_gioco"]["passo"]))
            if q:
                await _aggiorna_sfida_player(bot, sid)
        else:
            q = await asyncio.to_thread(PL.sfida_prossima, sid, int(s["round"]))
            if q:
                await _card_sfida_nuova(bot, q)


async def cb_sfida_player(update, context):
    q = update.callback_query
    p = q.data.split(":")
    uid, bot = q.from_user.id, context.bot
    try:
        sid = int(p[2])
        if p[1] == "m":
            s = await asyncio.to_thread(PL.sfida_meglio_di, sid, uid, int(p[3]))
            await q.answer(f"Al meglio di {p[3]}")
            await q.edit_message_text(_testo_lobby_player(s), parse_mode="HTML", reply_markup=_kb_lobby_player(s))
        elif p[1] == "ok":
            puo, team_id = chi_gioca(uid)
            if not puo:
                raise PL.Errore("🔒 I giochi sono per i GM della lega.")
            s = await asyncio.to_thread(PL.sfida_accetta, sid, uid, team_id)
            await q.answer("Si gioca!")
            n1, n2 = sfide.nomi(s)
            await _nel_turno(s["chat_id"])
            await q.edit_message_text(f"⚔️ <b>{e(n1)}</b> contro <b>{e(n2)}</b> · {PL.EMOJI} {e(PL.NOME)} · al meglio di "
                                      f"{s['stato_gioco']['meglio_di']}\nSi gioca qui sotto: scrivete il nome in chat!", parse_mode="HTML")
            _apri_sfida_chat(s)
            await _card_sfida_nuova(bot, s)
            _lancia(_ritmo_sfida_player(bot, sid))
        elif p[1] == "no":
            s = await asyncio.to_thread(sfide.ritira, sid, uid)
            await q.answer()
            await _nel_turno(s["chat_id"])
            await q.edit_message_text(f"✖️ {e(sfide.nome(s['uid1'], s['team1']))} ha ritirato la sfida.", parse_mode="HTML")
        elif p[1] == "x":
            s = await asyncio.to_thread(PL.sfida_arrenditi, sid, uid)
            await q.answer()
            _chiudi_sfida_chat(s)
            await _aggiorna_sfida_player(bot, sid)
        else:
            await q.answer("Scegli il numero accanto.")
    except (PL.Errore, sfide.Errore) as err:
        await q.answer(str(err), show_alert=True)


def _testo_conferma(tipo: str, res: dict) -> str:
    """La risposta a un tentativo (Luca, 07/12: «deve risponderti quando rileva che hai provato un giocatore, altrimenti
    uno si perde la crocetta sopra»): giusto, sbagliato coi tentativi rimasti, già provato."""
    nome = res.get("nome", "?")
    if res.get("gia"):
        return f"↩️ {nome} l'hai già provato (non conta)"
    if tipo == "p":
        p = res["p"]
        if res["giusto"]:
            return f"✅ {nome}! +{res['punti']} punti"
        resti = int(IMP.get("player.tentativi")) - int(p["errori"] or 0)
    else:
        s = res["s"]
        if res["giusto"]:
            chi_v = sfide.nome(s["uid1"], s["team1"]) if res["io"] == "1" else sfide.nome(s["uid2"], s["team2"])
            return f"✅ {nome}! La card è di {chi_v}"
        resti = int(IMP.get("player.sfida.tentativi")) - int(s["stato_gioco"]["errori"][res["io"]])
    if resti <= 0:
        return f"❌ {nome}: no · tentativi finiti"
    return f"❌ {nome}: no · {resti} {'tentativo rimasto' if resti == 1 else 'tentativi rimasti'}"


async def _conferma(msg, testo: str) -> None:
    await _nel_turno(msg.chat_id)
    for prova in range(3):
        try:
            await msg.reply_text(testo)
            return
        except RetryAfter as err:
            if prova == 2:
                return
            await asyncio.sleep(_secondi(err) + 0.5)
        except Exception as err:
            logger.info("Indovina il /player: risposta al tentativo non mandata: %s", err)
            return


async def msg_player(update, context):
    """I messaggi di chi ha una partita o una sfida aperta in questa chat: un nome è un tentativo; il resto si scarta."""
    msg, u = update.effective_message, update.effective_user
    if not msg or not u or not msg.text:
        return
    k = _APERTE.get((int(msg.chat_id), int(u.id)))
    if not k:
        return
    tipo, ident = k
    res = await asyncio.to_thread(PL.prova if tipo == "p" else PL.sfida_prova, ident, u.id, msg.text)
    if res is None:
        if tipo == "p":
            p = await asyncio.to_thread(PL.partita, ident)
            if not p or p["stato"] != "aperta":
                _chiusa(msg.chat_id, u.id, ident)
        return
    if "ambiguo" in res:
        altri = f" e altri {res['altri']}" if res["altri"] else ""
        await _nel_turno(msg.chat_id)
        await msg.reply_text(f"🤔 Più giocatori: {', '.join(res['ambiguo'])}{altri}. Scrivi anche il nome (il tentativo non conta).")
        return
    await _conferma(msg, _testo_conferma(tipo, res))   # v8.3.2 (Luca, 07/12): la risposta al tuo tentativo, subito
    if res.get("gia"):
        return
    if tipo == "p":
        await _risultato_player(context.bot, ident, res)
    else:
        if res["s"]["fase"] == "finita":
            _chiudi_sfida_chat(res["s"])
        await _aggiorna_sfida_player(context.bot, ident)


async def cmd_indovina(update, context):
    """/indovina [facile|medio|difficile|impossibile]: senza livello la scheda del gioco."""
    msg, uid = update.effective_message, update.effective_user.id
    modo = (context.args[0].lower() if context.args else "")
    if modo not in PL.MODI:
        t, kb = scheda(PL.GIOCO, uid, _gruppo(msg))
        await msg.reply_text(t, parse_mode="HTML", reply_markup=kb)
        return
    err = await inizia_player(context.bot, msg.chat_id, uid, modo)
    if err:
        await msg.reply_text(err)


async def cb_player(update, context):
    q = update.callback_query
    p = q.data.split(":")
    uid, chat = q.from_user.id, q.message.chat_id
    if p[1] == "n":
        if _in_gruppo(chat) and time.monotonic() < _PROSSIMO.get(int(chat), 0.0):
            await q.answer(f"⏳ Riprova tra {_attesa(chat)} secondi (limite di Telegram nel gruppo).")
            return
        modo = p[2] if len(p) > 2 and p[2] in PL.MODI else PL.MODO_BASE
        err = await inizia_player(context.bot, chat, uid, modo)
        await q.answer(err.replace("⚠️ ", "") if err else None, show_alert=bool(err))
        return
    if p[1] == "x":
        try:
            r = await asyncio.to_thread(PL.passo_card, int(p[2]), uid)
        except PL.Errore as err:
            await q.answer(str(err), show_alert=True)
            return
        await q.answer()
        if r["stato"] != "aperta":
            _chiusa(r["chat_id"], r["uid"], r["id"])
        await _aggiorna_player(context.bot, r["id"])
        return
    await q.answer()


async def riprendi_player(bot) -> None:
    """All'avvio: le partite e le sfide di Indovina il /player rimaste aperte riprendono (il passaggio in corso si
    allunga del tempo da spento); senza card mandata (spento proprio lì) la card adesso."""
    for p in await asyncio.to_thread(PL.riprendi):
        if p["chat_id"] is None:
            continue
        if not p["message_id"] and p["fase"] == "domanda":
            png = await asyncio.to_thread(lambda: PL.immagine(PL.carta(p)))
            m = await _manda_card(bot, p["chat_id"], png, PL.didascalia(p), _kb_player(p))
            PL.segna_messaggio(p["id"], m.message_id)
        _APERTE[(int(p["chat_id"]), int(p["uid"]))] = ("p", p["id"])
        logger.info("Indovina il /player %s ripresa dopo il riavvio (indizio %s)", p["id"], p["passo"])
        _lancia(_ritmo_player(bot, p["id"]))
    for s in await asyncio.to_thread(PL.sfide_da_riprendere):
        if s["fase"] == "attesa":
            _lancia(_scadenza_lobby(bot, s["id"]))
            continue
        if not s["card_id"] and s["fase"] == "domanda":
            await _card_sfida_nuova(bot, s)
        _apri_sfida_chat(s)
        _lancia(_ritmo_sfida_player(bot, s["id"]))


# ── dev: le impostazioni ───────────────────────────────────────────────────────

def testo_impostazioni() -> str:
    """Tutte le impostazioni e da dove arrivano (v8.3.0): 📄 dal file config/giochi/giochi.json, 💻 di partenza."""
    icona = {"json": "📄 giochi.json", "codice": "💻 codice"}
    righe = ["⚙️ <b>Impostazioni dei giochi</b>\nStanno nel file <code>" + e(IMP.percorso_json()) + "</code> (sul server: "
             "<code>config/giochi/giochi.json</code>): cambiale lì a mano o con /dev_giochi_imposta CHIAVE VALORE, che ci "
             "scrive («default» toglie la chiave e torna al valore di partenza)."]
    for k, v, dove, desc in IMP.tutte():
        righe.append(f"\n<code>{e(k)}</code> = <b>{e(json.dumps(v))}</b> · {icona[dove]}\n<i>{e(desc)}</i>")
    try:
        conta = " · ".join(f"{e(lbl)}: {len(hol.giocatori(m))}" for m, lbl in hol.MODI.items() if m != "anno")
        ss = hol.stagioni_anno()
        if ss:
            conta += f" · media di un anno: {len(ss)} stagioni ({hol.nome_stagione(ss[0])} – {hol.nome_stagione(ss[-1])})"
        conta2 = " · ".join(f"{e(PL.etichetta_modo(m))}: {len(PL.giocatori(m))}" for m in PL.MODI)
        righe.append(f"\n<b>Giocatori in gioco oggi</b>\nHigher or lower: {conta}\nIndovina il /player: {conta2}")
    except Exception as err:
        righe.append(f"\n⚠️ Giocatori non calcolati: {e(err)}")
    return "\n".join(righe)


async def cmd_stats_giochi(update, context):
    """/stats_giochi [SQUADRA o GM]: le statistiche di chi scrive, o di un altro (v8.8.0, Luca 08/12). Anche nei gruppi."""
    msg, uid = update.effective_message, update.effective_user.id
    import statistiche
    from shared.squadre import cerca_squadra
    import persone
    if context.args:
        cercato = " ".join(context.args)
        u = persone.cerca(cercato, esatto=True)         # v8.9.0: il nome di uno dei GM di una squadra con più GM
        t = None if u else cerca_squadra(cercato, config.squadre_e_ospiti())
        u = u or (None if t else persone.cerca(cercato))
        if u:
            chi = [u]
        elif t:
            chi = [(g, t["id"]) for g in persone.gm_della_squadra(t["id"])] or [(0, t["id"])]
        else:
            await msg.reply_text(f"Nessuna squadra o GM con «{e(cercato)}». Es.: /stats_giochi "
                                 f"{e(config.squadre()[0]['nome'])}", parse_mode="HTML")
            return
    else:
        t = config.squadra_del_gm(uid)
        if not t:
            await msg.reply_text("Non hai una squadra: scrivi di chi vuoi le statistiche, es. /stats_giochi "
                                 f"{e(config.squadre()[0]['nome'])}", parse_mode="HTML")
            return
        chi = [(uid, t["id"])]
    for u, tid in chi:                                  # una squadra con più GM: uno per uno (per persona, v8.9.0)
        testo = await asyncio.to_thread(statistiche.testo, u, tid)
        await msg.reply_text(testo, parse_mode="HTML")


async def cmd_admin_partite(update, context):
    """/admin_partite [giorni:N] [squadra:NOME] [gioco:hol|indovina] [sfide] → PDF; /admin_partite ID → immagine
    (v8.6.0, Luca 07/12). Solo admin e dev."""
    msg, uid = update.effective_message, update.effective_user.id
    if not (config.is_dev(uid) or int(uid) in config.admin_ids()):
        return
    import storico
    try:
        f = storico.leggi_filtri(context.args or [])
        d = await asyncio.to_thread(storico.dati, f)
        if not d["singola"] and len(d["partite"]) > 100:
            await msg.reply_text(f"⏳ {len(d['partite'])} partite: preparo il PDF…")
        pezzi = storico.pezzi(d)
        out = await asyncio.to_thread(storico.crea, pezzi[0])
    except storico.Errore as err:
        t = str(err)
        await msg.reply_text(t if t.startswith("🗂️") else f"❌ {t}", parse_mode="HTML")
        return
    if d["singola"]:
        p = d["partite"][0]
        cap = f"🎮 {p['id']} · {p['titolo']}"
        w, h = int.from_bytes(out[16:20], "big"), int.from_bytes(out[20:24], "big")     # dall'intestazione del PNG
        if h <= 19 * w and w + h <= 9500:
            await msg.reply_photo(io.BytesIO(out), caption=cap)
        else:                                          # troppo alta per una foto di Telegram
            await msg.reply_document(io.BytesIO(out), filename=f"partita_{p['id']}.png", caption=cap)
        return
    for i, pz in enumerate(pezzi):                 # v8.8.1: più PDF se le partite sono tante
        if i:
            out = await asyncio.to_thread(storico.crea, pz)
        coda = f"_{i + 1}" if len(pezzi) > 1 else ""
        await msg.reply_document(io.BytesIO(out), filename=f"storico_partite_{datetime.now():%Y%m%d_%H%M}{coda}.pdf",
                                 caption=f"🎮 Storico delle partite · {pz['sotto']}"[:1000])


async def cmd_dev_giochi(update, context):
    if not config.is_dev(update.effective_user.id):
        return
    t = await asyncio.to_thread(testo_impostazioni)
    for pz in pezzi(t):
        await update.effective_message.reply_text(pz, parse_mode="HTML")


async def cmd_dev_giochi_imposta(update, context):
    if not config.is_dev(update.effective_user.id):
        return
    msg = update.effective_message
    parti = (msg.text or "").split(maxsplit=2)
    if len(parti) < 3:
        await msg.reply_text("Uso: /dev_giochi_imposta CHIAVE VALORE (es. hol.attuale.soglia_partite 0.25, "
                             "player.tentativi 3, player.punti [30,24,18,13,9,6,3,1]). Le chiavi: /dev_giochi")
        return
    try:
        v = IMP.imposta(parti[1], parti[2], update.effective_user.id)
    except IMP.Errore as err:
        await msg.reply_text(f"⚠️ {err}")
        return
    await msg.reply_text(f"✅ {parti[1]} = {json.dumps(v)}, scritto in {IMP.percorso_json()}. Vale da subito; i giocatori in "
                         "gioco si ricalcolano.")


def testo_guida_player() -> str:
    """La parte di /guida su Indovina il /player coi valori in vigore (v8.3.6: si cambiano dal file, il testo segue)."""
    sec = IMP.get("player.indizi_secondi")
    pt = IMP.get("player.punti")
    livelli = ", ".join(PL.etichetta_modo(m).lower().replace(" · ", " ") for m in PL.MODI)
    nomi = "; ".join(n.lower() for _k, n in PL.sequenza())
    ritmo = f"ogni {min(sec):g} secondi" if min(sec) == max(sec) else f"ogni {min(sec):g}-{max(sec):g} secondi"
    errori = "; ".join(f"da {da} lettere {e} {'errore' if e == 1 else 'errori'}" for da, e in IMP.get("player.fuzzy") if e)
    if IMP.get("player.fuzzy_inizio"):
        errori += f"; basta anche l'inizio del nome da {IMP.get('player.fuzzy_inizio')} lettere"
    if IMP.get("player.fuzzy_suono"):
        errori += "; vale anche il suono (Yokic = Jokic)"
    return (f"🕵️ <b>Indovina il /player</b> (/indovina [{'|'.join(PL.MODI)}]): livelli {livelli}. Una partita sono "
            f"{IMP.get('player.giocatori')} giocatori, una card ciascuno, punti sommati. La scheda di /player coperta: gli indizi "
            f"escono da soli ({ritmo}: {nomi}), quelli nuovi bordati di verde. Scrivi il nome in chat (basta il cognome; "
            f"errori di battitura: {errori or 'nessuno'}): "
            f"{', '.join(str(x) for x in pt)} punti secondo l'indizio. {IMP.get('player.tentativi')} tentativi per giocatore. "
            f"⚔️ 1 contro 1 nel gruppo, al meglio di {'/'.join(str(x) for x in IMP.get('player.sfida.scelte'))}. "
            f"Nel gruppo una partita alla volta.")


async def cmd_guida(update, context):
    t = ("🎮 <b>QF Games</b> · guida\n"
         "/giochi — i giochi: scegline uno, poi la modalità\n"
         "/hol [attuale|picco|media|prime|anno] — Higher or lower subito\n/classifica_hol_anno [2015-16] — la classifica di una stagione\n"
         "/indovina [livello] — Indovina il /player subito\n"
         "/classifica_giochi — i record di tutti\n\n"
         "↕️ <b>Higher or lower</b>: il primo giocatore ha il suo valore, il secondo è coperto. Più alto o più basso? "
         "Se indovini il secondo diventa il primo e la serie va avanti, al primo errore finisce; a pari valore vanno "
         "bene tutte e due. <b>Attuale</b>: la fantamedia di quest'anno, tra chi ha giocato almeno una parte delle "
         "partite della sua squadra. <b>Storica</b>: picco in carriera (la stagione migliore) o media in carriera, "
         "tra i giocatori di ieri e di oggi che sono stati più volte tra i migliori della loro stagione. <b>Prime</b>: la "
         "media migliore su 6 stagioni consecutive, tra chi ha almeno 10 stagioni. <b>Media di un anno</b>: scegli una "
         "stagione e si gioca sulla fantamedia di quell'anno; in classifica il record migliore con la sua stagione.\n"
         "Si gioca in privato e anche nel gruppo; nel gruppo una partita alla volta per tutti, di qualsiasi gioco (da solo o sfida), i "
         "bottoni sono di chi l'ha iniziata.\n\n"
         "⚔️ <b>1 contro 1</b> (solo nel gruppo): dalla scheda del gioco, «⚔️ 1 contro 1» accanto alla modalità. Il primo "
         f"GM che accetta gioca contro di te sulla stessa card: {sfide.secondi():g} secondi a round, si va avanti quando avete risposto "
         "tutti e due (chi non risponde sbaglia). Uno solo giusto: vince lui; tutti e due sbagliati: pari. La serie "
         "conta anche per il tuo record.\n\n"
         + testo_guida_player())
    await update.effective_message.reply_text(t, parse_mode="HTML")


def get_handlers() -> list:
    return [CommandHandler(["start", "giochi"], cmd_giochi), CommandHandler("classifica_giochi", cmd_classifica),
            CommandHandler("stats_giochi", cmd_stats_giochi),
            CommandHandler("hol", cmd_hol), CommandHandler("classifica_hol_anno", cmd_classifica_hol_anno), CommandHandler("guida", cmd_guida),
            CommandHandler("dev_giochi", cmd_dev_giochi), CommandHandler("admin_partite", cmd_admin_partite), CommandHandler("dev_giochi_imposta", cmd_dev_giochi_imposta),
            CallbackQueryHandler(cb_menu, pattern=r"^qf:"), CallbackQueryHandler(cb_hol, pattern=r"^hol:"),
            CallbackQueryHandler(cb_sfida, pattern=r"^sf:"),
            CommandHandler("indovina", cmd_indovina), CallbackQueryHandler(cb_player, pattern=r"^player:"),
            CallbackQueryHandler(cb_sfida_player, pattern=r"^sp:"), CallbackQueryHandler(cb_recap, pattern=r"^rec:"),
            MessageHandler(filters.TEXT & ~filters.COMMAND, msg_player)]
