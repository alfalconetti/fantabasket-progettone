"""
/controllo_quintetto [N] (v7.43.0, Luca 29/11; mockup approvato): il controllo delle formazioni a carosello, una
squadra alla volta. Le squadre «solo bot» non ci sono (per loro fa fede il bot). Lo stesso segno di /controlli
(tabella ipa_controlli), che loucabot guarda prima di convalidare la giornata.

  ✅ Confermo   la formazione è quella di Yahoo: controllata, avanti con la prossima da fare
  ✏️ Modifico   si cambia la formazione congelata della giornata (ruolo → giocatore, o «🚫 Vuoto (0 punti)»: v7.47.3, per
                chi su Yahoo era schierato fuori ruolo); «✅ Fatto» la segna controllata
                e va avanti. Come /quintetto_admin SQUADRA GN: cambia solo la formazione di quella giornata, il GM lo sa
  ⏭ Salta      la prossima da fare (questa resta da fare: torna in fondo al giro)
  ✖️ Chiudi

Giornata: quella indicata, se no l'ultima chiusa non ancora convalidata (mai una già convalidata).
Callback: cq:v|ok|sk|m|fine:<N>:<team> · cq:r:<N>:<team>:<ruolo> · cq:s:<N>:<team>:<ruolo>:<gid> · cq:x
"""
import logging

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K, Update
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

import config
import db
import comune
from comune import ROMA, chi, e, in_gioco

logger = logging.getLogger(__name__)
RUOLI = db.RUOLI


def convalidata(s: str, n: int) -> bool:
    try:
        return bool(db.q("SELECT 1 FROM lega_risultati WHERE stagione = %s AND giornata = %s AND convalidato IS NOT NULL LIMIT 1",
                         (s, n), one=True))
    except Exception:
        return False


def giornata_default(s: str) -> dict | None:
    """L'ultima giornata chiusa (quintetti congelati) non ancora convalidata."""
    chiuse = [g for g in db.giornate(s) if db.stato_giornata(s, g["numero"])["chiusa"] and not convalidata(s, g["numero"])]
    return chiuse[-1] if chiuse else None


def da_controllare(s: str, g: dict) -> tuple[list[dict], dict]:
    """(squadre da controllare nel giro, controlli): le squadre in gioco tranne le «solo bot»."""
    ctrl = db.controlli(s, g["numero"])
    return [t for t in in_gioco(s, g) if not ctrl.get(t["id"], {}).get("solo_bot")], ctrl


def prossima(s: str, g: dict, dopo: str | None = None) -> str | None:
    """La prossima squadra da fare dopo `dopo` (nell'ordine, ricominciando dall'inizio); None se sono tutte fatte."""
    squadre, ctrl = da_controllare(s, g)
    ids = [t["id"] for t in squadre]
    if dopo in ids:
        i = ids.index(dopo)
        ids = ids[i + 1:] + ids[:i + 1]
    return next((t for t in ids if t not in ctrl), None)


def scheda(s: str, g: dict, team_id: str) -> tuple[str, K]:
    n = g["numero"]
    squadre, ctrl = da_controllare(s, g)
    fatte = sum(t["id"] in ctrl for t in squadre)
    f = db.formazione(s, n, team_id)
    nomi = db.nomi_giocatori([x for x in f.values() if x])
    cf = db.conferme(s, n).get(team_id)
    gm = "✅ confermato dal GM" if cf and cf["stato"] == "confermato" else "✏️ modificato dal GM" if cf else "— il GM non ha confermato"
    p = db.panchina(s, n, team_id)
    righe = [f"🔍 <b>Controllo quintetti · G{n}</b> · {fatte}/{len(squadre)} controllate, {len(squadre) - fatte} da fare", "",
             f"🏀 <b>{e(config.nome(team_id))}</b> <i>({gm})</i>"]
    righe += [f"<code>{r:<2}</code> {e(nomi.get(f.get(r), '—')) if f.get(r) else '— vuoto'}" for r in RUOLI]
    righe.append("Panchina mandata " + (f"il {p['inviata'].astimezone(ROMA):%d/%m alle %H:%M}" if p and p.get("inviata") else "")
                 if p else "Panchina non mandata")
    if team_id in ctrl:
        c = ctrl[team_id]
        righe.append(f"☑️ <i>già controllata da {e(c.get('da_nome') or '?')}</i>")
    righe += ["", "<i>Confronta con Yahoo: ✅ se è uguale, ✏️ per correggerla.</i>"]
    kb = K([[B("✅ Confermo", callback_data=f"cq:ok:{n}:{team_id}"), B("✏️ Modifico", callback_data=f"cq:m:{n}:{team_id}")],
            [B("⏭ Salta", callback_data=f"cq:sk:{n}:{team_id}"), B("✖️ Chiudi", callback_data="cq:x")]])
    return "\n".join(righe), kb


def editor(s: str, g: dict, team_id: str) -> tuple[str, K]:
    n = g["numero"]
    f = db.formazione(s, n, team_id)
    nomi = db.nomi_giocatori([x for x in f.values() if x])
    righe = [f"✏️ <b>Formazione G{n} di {e(config.nome(team_id))}</b> (solo questa giornata)", ""]
    righe += [f"<code>{r:<2}</code> {e(nomi.get(f.get(r), '—')) if f.get(r) else '— vuoto'}" for r in RUOLI]
    righe += ["", "Tocca un ruolo per cambiare il giocatore; «✅ Fatto» la segna controllata e passa alla prossima."]
    kb = K([[B(f"✏️ {r}", callback_data=f"cq:r:{n}:{team_id}:{r}") for r in RUOLI[:3]],
            [B(f"✏️ {r}", callback_data=f"cq:r:{n}:{team_id}:{r}") for r in RUOLI[3:]],
            [B("✅ Fatto, avanti", callback_data=f"cq:fine:{n}:{team_id}"), B("⬅️ Indietro", callback_data=f"cq:v:{n}:{team_id}")]])
    return "\n".join(righe), kb


def scelta_giocatore(s: str, g: dict, team_id: str, ruolo: str) -> tuple[str, K]:
    n = g["numero"]
    roster = [x for x in db.roster(team_id, s) if x.get("ruolo") == ruolo]
    tasti = [B(x["nome_common"][:30], callback_data=f"cq:s:{n}:{team_id}:{ruolo}:{x['id']}") for x in roster]
    kb = K([tasti[i:i + 2] for i in range(0, len(tasti), 2)]
           + [[B("🚫 Vuoto (0 punti)", callback_data=f"cq:s:{n}:{team_id}:{ruolo}:0")],
              [B("⬅️ Indietro", callback_data=f"cq:m:{n}:{team_id}")]])
    return (f"✏️ <b>{e(config.nome(team_id))} · G{n}</b>: chi gioca da <b>{ruolo}</b>?"
            + ("" if roster else "\n\nNessun giocatore di questo ruolo a roster."), kb)


def fine(n: int) -> str:
    return f"✅ <b>Controllo quintetti G{n}</b>: tutte le squadre sono controllate. Ora si può convalidare."


async def cmd_controllo_quintetto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not config.is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Solo admin.")
        return
    s = config.stagione()
    a = (context.args[0] if context.args else "").lstrip("Gg")
    n = int(a) if a.isdigit() else None
    g = db.giornata(s, n) if n else giornata_default(s)
    if not g:
        await update.effective_message.reply_text(f"La giornata {n} non c'è." if n else "Nessuna giornata chiusa da controllare "
                                                  "(quelle chiuse sono già convalidate).")
        return
    if not db.stato_giornata(s, g["numero"])["chiusa"]:
        await update.effective_message.reply_text(f"La giornata {g['numero']} non è ancora chiusa: i quintetti non sono congelati.")
        return
    if convalidata(s, g["numero"]):
        await update.effective_message.reply_text(f"La giornata {g['numero']} è già convalidata: per vederla c'è /controlli {g['numero']}.")
        return
    t = prossima(s, g)
    if not t:
        await update.effective_message.reply_text(fine(g["numero"]), parse_mode="HTML")
        return
    testo, kb = scheda(s, g, t)
    await update.effective_message.reply_text(testo, parse_mode="HTML", reply_markup=kb)


async def cb_controllo_quintetto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    u = update.effective_user
    if not config.is_admin(u.id):
        await q.answer("Solo admin.", show_alert=True)
        return
    parti = q.data.split(":")
    if parti[1] == "x":
        await q.answer()
        await q.edit_message_text("Controllo quintetti chiuso. Riprendi con /controllo_quintetto.", reply_markup=None)
        return
    azione, n, team_id = parti[1], int(parti[2]), parti[3]
    s = config.stagione()
    g = db.giornata(s, n)
    if not g or convalidata(s, n):
        await q.answer("La giornata è già convalidata: il controllo non serve più.", show_alert=True)
        return
    from registro import segna_sync
    nome_admin = getattr(u, "first_name", None) or getattr(u, "full_name", None) or str(u.id)
    vai = None                                         # la squadra dopo, se si passa avanti
    if azione in ("ok", "fine"):
        db.segna_controllo(s, n, team_id, u.id, nome_admin)
        segna_sync(u, "admin", "formazione controllata", squadre=team_id, oggetto=f"formazione G{n}",
                   prima="da controllare", dopo="☑️ controllata", nota="/controllo_quintetto" + (" dopo la correzione" if azione == "fine" else ""))
        await comune.log(context.bot, f"☑️ Formazione G{n} {e(config.nome(team_id))} controllata da {chi(update)}"
                               + (" (corretta)" if azione == "fine" else "") + " · /controllo_quintetto")
        await q.answer("Controllata")
        vai = prossima(s, g, team_id)
        if not vai:
            await q.edit_message_text(fine(n), parse_mode="HTML", reply_markup=None)
            return
    elif azione == "sk":
        vai = prossima(s, g, team_id)
        if vai in (team_id, None):
            vai = team_id
        await q.answer("È l'ultima da fare." if vai == team_id else None)
    elif azione == "v":
        await q.answer()
        vai = team_id
    elif azione == "m":
        await q.answer()
        testo, kb = editor(s, g, team_id)
        await q.edit_message_text(testo, parse_mode="HTML", reply_markup=kb)
        return
    elif azione == "r":
        await q.answer()
        testo, kb = scelta_giocatore(s, g, team_id, parti[4])
        await q.edit_message_text(testo, parse_mode="HTML", reply_markup=kb)
        return
    elif azione == "s":
        ruolo, gid = parti[4], int(parti[5])
        roster = {x["id"]: x for x in db.roster(team_id, s)}
        if gid and (gid not in roster or roster[gid].get("ruolo") != ruolo):
            await q.answer("Non è un giocatore di quel ruolo in squadra.", show_alert=True)
            return
        # gid 0 (v7.47.3, Luca 01/12): ruolo vuoto, vale 0 (es. su Yahoo un giocatore schierato fuori ruolo)
        dopo = roster[gid]["nome_common"] if gid else "vuoto (0 punti)"
        f = db.formazione(s, n, team_id)
        prima = db.nomi_giocatori([f[ruolo]]).get(f[ruolo]) if f.get(ruolo) else "vuoto"
        db.salva_formazione(s, n, team_id, {**{r: f.get(r) for r in RUOLI}, ruolo: gid or None})
        segna_sync(u, "admin", "formazione corretta", squadre=team_id, giocatore_id=gid or None, oggetto=f"formazione G{n}, {ruolo}",
                   prima=prima, dopo=dopo, nota="/controllo_quintetto, a giornata chiusa")
        await comune.log(context.bot, f"✏️ Formazione G{n} {e(config.nome(team_id))}: {ruolo} {e(prima)} → "
                               f"{e(dopo)} ({chi(update)}, /controllo_quintetto)")
        try:
            import avvisi_gm
            await avvisi_gm.avvisa(context.bot, team_id, u, f"corretto la formazione della giornata {n}",
                                   f"{ruolo}: {e(prima)} → <b>{e(dopo)}</b>")
        except Exception as err:
            logger.warning("Avviso al GM (controllo quintetto): %s", err)
        await q.answer("Fatto")
        testo, kb = editor(s, g, team_id)
        await q.edit_message_text(testo, parse_mode="HTML", reply_markup=kb)
        return
    testo, kb = scheda(s, g, vai)
    await q.edit_message_text(testo, parse_mode="HTML", reply_markup=kb)


def get_handlers() -> list:
    return [CommandHandler("controllo_quintetto", cmd_controllo_quintetto),
            CallbackQueryHandler(cb_controllo_quintetto, pattern=r"^cq:")]
