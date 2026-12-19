"""
Posizioni eleggibili (Yahoo) — import da CSV.

  /import_posizioni_eleggibili (admin, privato) → invio file CSV → anteprima → conferma
  /set_posizioni_eleggibili <nome> <PG,SG> (admin) → correzione puntuale (fonte 'manuale')

CSV esportato dalle pagine giocatori Yahoo:
    yahoo_id;nome;team;posizioni
    5352;Nikola Jokić;DEN;C

Abbinamento al DB, in ordine:
  1. yahoo_id già salvato su giocatori
  2. nome esatto (nome_yahoo, nome_common, nome_bref), normalizzato
  3. nome senza suffissi (Jr., III, ...)
  4. iniziale + cognome ("K. Caldwell-Pope"), solo se univoco

Tabella posizioni_eleggibili = event log: si aggiunge una riga SOLO se il set di
posizioni di un giocatore cambia (prima riga = primo import). Vista posizioni_attuali.
L'import salva su giocatori anche yahoo_id e nome_yahoo.
Tutto in un'unica transazione.
"""
import csv
import html
import io
import logging
import re
from collections import defaultdict

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    ContextTypes, CommandHandler, CallbackQueryHandler, ConversationHandler,
    MessageHandler, filters,
)

import database as db
import settings
import teams as tm
from settings import solo_privato
from utils import normalizza

logger = logging.getLogger(__name__)

ATTENDI_FILE, CONFERMA = range(2)
POS_ORDINE = ["PG", "SG", "G", "SF", "PF", "F", "C"]
_SUFFISSI  = {"jr", "sr", "ii", "iii", "iv", "v"}
_MAX_LISTA = 25


# ── logica pura (testabile) ───────────────────────────────────────────────────

def posizioni_canoniche(raw: str) -> str | None:
    """'SF, PG' → 'PG,SF' (anche 'SF/PG', 'SF PG'). None se contiene posizioni non valide o è vuota."""
    import re
    pos = {p.strip().upper() for p in re.split(r"[,/\s]+", raw or "") if p.strip()}
    if not pos or not pos <= set(POS_ORDINE):
        return None
    return ",".join(p for p in POS_ORDINE if p in pos)


def _chiave(nome: str) -> str:
    n = normalizza(nome).replace(".", " ").replace("'", "").replace("’", "")
    return " ".join(n.split())


def _senza_suffisso(k: str) -> str:
    t = k.split()
    while len(t) > 1 and t[-1] in _SUFFISSI:
        t.pop()
    return " ".join(t)


def nome_abbreviato(nome: str) -> bool:
    """'K. Caldwell-Pope': forma accorciata della lista giocatori Yahoo, non il nome vero."""
    return bool(re.match(r"^[A-Z]\. ", nome or ""))


def leggi_csv(contenuto: str) -> tuple[list, list]:
    """Ritorna (righe valide, errori)."""
    righe, errori = [], []
    reader = csv.DictReader(io.StringIO(contenuto.lstrip("\ufeff")), delimiter=";")
    attese = {"yahoo_id", "nome", "team", "posizioni"}
    if not reader.fieldnames or not attese <= {f.strip() for f in reader.fieldnames}:
        return [], [f"Intestazione non valida: serve {';'.join(sorted(attese))}"]
    for n, r in enumerate(reader, start=2):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        pos = posizioni_canoniche(r["posizioni"])
        if not r["yahoo_id"].isdigit():
            errori.append(f"riga {n}: yahoo_id non valido ({r['yahoo_id']!r})")
        elif not r["nome"]:
            errori.append(f"riga {n}: nome mancante")
        elif pos is None:
            errori.append(f"riga {n}: posizioni non valide ({r['posizioni']!r})")
        else:
            righe.append({**r, "yahoo_id": int(r["yahoo_id"]), "posizioni": pos})
    return righe, errori


def pianifica_import(righe: list, giocatori: list, attuali: dict, sotto_contratto: set) -> dict:
    """
    giocatori: dict con id, nome_common, nome_bref, nome_yahoo, yahoo_id
    attuali:   {giocatore_id: 'PG,SG'} (ultima riga di posizioni_eleggibili)
    Non scrive nulla: restituisce il piano.
    """
    per_yid = {g["yahoo_id"]: g["id"] for g in giocatori if g.get("yahoo_id")}
    yid_di  = {g["id"]: g.get("yahoo_id") for g in giocatori}
    nome_y  = {g["id"]: g.get("nome_yahoo") for g in giocatori}
    nome_c  = {g["id"]: g["nome_common"] for g in giocatori}

    esatto, base, iniz = defaultdict(set), defaultdict(set), defaultdict(set)
    for g in giocatori:
        for campo in ("nome_yahoo", "nome_common", "nome_bref"):
            if g.get(campo):
                k = _chiave(g[campo]); esatto[k].add(g["id"])
                b = _senza_suffisso(k); base[b].add(g["id"])
                t = b.split()
                if len(t) >= 2:
                    iniz[(t[0][0], " ".join(t[1:]))].add(g["id"])

    piano = {"aggiornamenti": [], "non_trovati": [], "ambigui": [], "conflitti": [],
             "metodi": defaultdict(int)}
    usati = {}
    for r in righe:
        gid, metodo = per_yid.get(r["yahoo_id"]), "yahoo_id"
        if gid is None:
            k = _chiave(r["nome"]); b = _senza_suffisso(k)
            m = re.match(r"^([a-z]) (.+)$", b)
            fasi = (("nome", esatto.get(k, set())),
                    ("senza suffisso", base.get(b, set())),
                    ("iniziale+cognome", iniz.get((m.group(1), m.group(2)), set()) if m else set()))
            for metodo, cand in fasi:
                if len(cand) == 1:
                    gid = next(iter(cand)); break
                if len(cand) > 1:
                    piano["ambigui"].append((r, sorted(f"{nome_c[c]} [id {c}]" for c in cand))); break
            if gid is None:
                if not any(len(c) > 1 for _, c in fasi):
                    piano["non_trovati"].append(r)
                continue
            if yid_di.get(gid) and yid_di[gid] != r["yahoo_id"]:
                piano["conflitti"].append((r, f"{nome_c[gid]} ha già yahoo_id {yid_di[gid]}"))
                continue
        if gid in usati:
            piano["conflitti"].append((r, f"{nome_c[gid]} già abbinato a '{usati[gid]}'"))
            continue
        usati[gid] = r["nome"]
        piano["metodi"][metodo] += 1

        vecchie = attuali.get(gid)
        stato = "nuovo" if vecchie is None else ("invariato" if vecchie == r["posizioni"] else "cambiato")
        # Il nome accorciato della lista Yahoo non va in nome_yahoo: si tiene
        # quello già salvato o, se manca, il nome comune
        nome_yahoo = (nome_y.get(gid) or nome_c[gid]) if nome_abbreviato(r["nome"]) else r["nome"]
        piano["aggiornamenti"].append({
            "giocatore_id": gid, "nome": nome_c[gid], "riga": r, "metodo": metodo,
            "vecchie": vecchie, "nuove": r["posizioni"], "stato": stato,
            "nome_yahoo": nome_yahoo,
            "set_yahoo": yid_di.get(gid) != r["yahoo_id"] or nome_y.get(gid) != nome_yahoo,
        })

    piano["sotto_contratto_mancanti"] = sorted(
        nome_c[g] for g in sotto_contratto if g not in usati and g in nome_c)
    return piano


def riepilogo(piano: dict, righe_tot: int, errori: list) -> str:
    agg = piano["aggiornamenti"]
    conta = lambda s: sum(1 for a in agg if a["stato"] == s)
    m = piano["metodi"]
    out = [
        "📥 <b>Anteprima import posizioni</b>\n",
        f"Righe valide: <b>{righe_tot}</b>" + (f" (scartate {len(errori)})" if errori else ""),
        f"Abbinate: <b>{len(agg)}</b> — " + ", ".join(f"{k} {v}" for k, v in m.items()),
        f"• nuove: <b>{conta('nuovo')}</b> · cambiate: <b>{conta('cambiato')}</b> · invariate: {conta('invariato')}",
        f"Non trovate: {len(piano['non_trovati'])} · ambigue: {len(piano['ambigui'])} · conflitti: {len(piano['conflitti'])}",
    ]
    cambiati = [a for a in agg if a["stato"] == "cambiato"]
    if cambiati:
        out.append("\n🔄 <b>Posizioni cambiate</b> (per la Erminio rule):")
        for a in cambiati[:_MAX_LISTA]:
            v, n = set(a["vecchie"].split(",")), set(a["nuove"].split(","))
            diff = " ".join([f"+{p}" for p in POS_ORDINE if p in n - v] +
                            [f"−{p}" for p in POS_ORDINE if p in v - n])
            out.append(f"• {a['nome']}: {a['vecchie']} → {a['nuove']} ({diff})")
        if len(cambiati) > _MAX_LISTA:
            out.append(f"… e altre {len(cambiati) - _MAX_LISTA}")
    if piano["sotto_contratto_mancanti"]:
        out.append(f"\n⚠️ <b>Sotto contratto senza posizioni ({len(piano['sotto_contratto_mancanti'])})</b>:")
        out.append(", ".join(piano["sotto_contratto_mancanti"][:_MAX_LISTA]))
    for titolo, lista in (("❓ Ambigue", piano["ambigui"]), ("⛔ Conflitti", piano["conflitti"])):
        if lista:
            out.append(f"\n{titolo}:")
            for r, info in lista[:_MAX_LISTA]:
                info = " / ".join(info) if isinstance(info, list) else info
                out.append(f"• {r['nome']} ({r['team']}): {info}")
    if errori:
        out.append("\n🚫 Righe scartate:\n" + "\n".join(errori[:10]))
    return "\n".join(out)


# ── DB ────────────────────────────────────────────────────────────────────────

def carica_dati() -> tuple[list, dict, set]:
    giocatori = db._q("SELECT id, nome_common, nome_bref, nome_yahoo, yahoo_id FROM giocatori", many=True) or []
    attuali = {r["giocatore_id"]: r["posizioni"]
               for r in db._q("SELECT giocatore_id, posizioni FROM posizioni_attuali", many=True) or []}
    sotto = {r["giocatore_id"] for r in db._q("SELECT giocatore_id FROM roster_attuale", many=True) or []}
    return giocatori, attuali, sotto


def applica_import(piano: dict, fonte: str = "import") -> tuple[int, int]:
    """Scrive tutto in un'unica transazione. Ritorna (righe posizioni inserite, giocatori aggiornati)."""
    inserite = aggiornati = 0
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            for a in piano["aggiornamenti"]:
                if a["set_yahoo"]:
                    cur.execute("UPDATE giocatori SET yahoo_id = %s, nome_yahoo = %s WHERE id = %s",
                                (a["riga"]["yahoo_id"], a["nome_yahoo"], a["giocatore_id"]))
                    aggiornati += 1
                if a["stato"] != "invariato":
                    cur.execute("INSERT INTO posizioni_eleggibili (giocatore_id, posizioni, fonte) "
                                "VALUES (%s, %s, %s)", (a["giocatore_id"], a["nuove"], fonte))
                    inserite += 1
    return inserite, aggiornati


# ── Telegram ──────────────────────────────────────────────────────────────────

def _is_admin(user_id: int) -> bool:
    return user_id in [int(a) for a in settings.admin_ids()]


@solo_privato
async def cmd_import_posizioni(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not _is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Comando riservato agli admin.")
        return ConversationHandler.END
    await update.effective_message.reply_text(
        "📥 Mandami il file CSV delle posizioni (<code>yahoo_id;nome;team;posizioni</code>).\n"
        "<i>Prima vedrai un'anteprima, niente viene salvato senza conferma.\n"
        "Per annullare: /annulla</i>", parse_mode="HTML")
    return ATTENDI_FILE


async def ricevi_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    doc = update.effective_message.document
    try:
        dati = await (await doc.get_file()).download_as_bytearray()
        contenuto = bytes(dati).decode("utf-8-sig")
    except UnicodeDecodeError:
        await update.effective_message.reply_text("❌ Il file non è in UTF-8. Risalvalo come UTF-8 e rimandalo.")
        return ATTENDI_FILE

    righe, errori = leggi_csv(contenuto)
    if not righe:
        await update.effective_message.reply_text("❌ Nessuna riga valida.\n" + "\n".join(errori[:10]))
        return ATTENDI_FILE

    piano = pianifica_import(righe, *carica_dati())
    context.user_data["import_posizioni_piano"] = piano
    await update.effective_message.reply_text(
        riepilogo(piano, len(righe), errori), parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Salva", callback_data="pos_imp_ok"),
            InlineKeyboardButton("❌ Annulla", callback_data="pos_imp_no"),
        ]]),
    )
    if piano["non_trovati"]:
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(["yahoo_id", "nome", "team", "posizioni"])
        for r in piano["non_trovati"]:
            w.writerow([r["yahoo_id"], r["nome"], r["team"], r["posizioni"]])
        await update.effective_message.reply_document(
            InputFile(io.BytesIO(buf.getvalue().encode("utf-8")), filename="posizioni_non_trovate.csv"),
            caption=f"{len(piano['non_trovati'])} righe non abbinate (di solito FA non presenti nel DB)")
    return CONFERMA


async def cb_conferma(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    piano = context.user_data.pop("import_posizioni_piano", None)
    if query.data == "pos_imp_no" or not piano:
        await query.edit_message_text("Import annullato, nessuna modifica.")
        return ConversationHandler.END
    try:
        inserite, aggiornati = applica_import(piano)
    except Exception as e:
        logger.exception("Import posizioni fallito")
        await query.edit_message_text(f"❌ Import fallito, nessuna modifica salvata (rollback).\n<code>{e}</code>",
                                      parse_mode="HTML")
        return ConversationHandler.END
    await query.edit_message_text(
        f"✅ <b>Posizioni importate</b>\n"
        f"Nuove righe di posizioni: <b>{inserite}</b>\n"
        f"Giocatori con yahoo_id/nome Yahoo aggiornati: <b>{aggiornati}</b>", parse_mode="HTML")
    logger.info("Import posizioni: %d righe, %d giocatori aggiornati (da %s)",
                inserite, aggiornati, query.from_user.id)
    from handlers.registro import segna
    await segna(query.get_bot(), query.from_user, "admin", "posizioni eleggibili importate", oggetto="file Yahoo",
                dopo=f"{inserite} righe nuove, {aggiornati} giocatori aggiornati")
    return ConversationHandler.END


async def cmd_annulla(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.pop("import_posizioni_piano", None)
    await update.effective_message.reply_text("Import annullato.")
    return ConversationHandler.END


# ── /set_posizioni_eleggibili ────────────────────────────────────────────────

def _cerca_giocatori(nome: str) -> tuple[list, bool]:
    """(candidati, esatto). Esatto/senza suffisso su tutti i nomi, altrimenti i 5 più simili."""
    import difflib
    giocatori = db._q("SELECT id, nome_common, nome_bref, nome_yahoo FROM giocatori", many=True) or []
    from shared.parole_nome import identico, stesse_parole, verbatim
    v = verbatim(nome)
    if v is not None:                                  # v7.25.0: tra apici solo il nome esatto, suffissi compresi
        return sorted([g for g in giocatori if any(identico(v, g[c]) for c in ("nome_common", "nome_bref", "nome_yahoo")
                                                   if g.get(c))], key=lambda g: g["nome_common"]), True
    k = _senza_suffisso(_chiave(nome))
    esatti = [g for g in giocatori
              if any(_senza_suffisso(_chiave(g[c])) == k or stesse_parole(nome, g[c])
                     for c in ("nome_common", "nome_bref", "nome_yahoo") if g.get(c))]
    if esatti:
        return esatti, True
    simili = sorted(giocatori, key=lambda g: -difflib.SequenceMatcher(None, k, _chiave(g["nome_common"])).ratio())
    return simili[:5], False


def imposta_posizioni_manuali(gid: int, posizioni: str) -> tuple[str | None, bool]:
    """Aggiunge una riga all'event log se il set cambia. Ritorna (vecchie, cambiate)."""
    r = db._q("SELECT posizioni FROM posizioni_attuali WHERE giocatore_id = %s", (gid,), one=True)
    vecchie = r["posizioni"] if r else None
    if vecchie == posizioni:
        return vecchie, False
    db._q("INSERT INTO posizioni_eleggibili (giocatore_id, posizioni, fonte) VALUES (%s, %s, 'manuale')",
          (gid, posizioni))
    return vecchie, True


def separa_nome_posizioni(args: list[str]) -> tuple[str, str | None]:
    """(nome, posizioni) dagli argomenti: le posizioni sono le ultime parole fatte solo di posizioni, con o senza spazi
    e virgole («PG,SG,SF», «PG, SG, SF», «PG SG SF», «PG/SG/SF»). v8.3.4 (Luca, 07/12): prima si prendeva solo
    l'ultima parola, e con «PG, SG, SF» restava SF e «PG, SG,» finiva nel nome."""
    import re
    args = list(args or [])
    fine = len(args)
    while fine > 1:
        parti = [x for x in re.split(r"[,/]+", args[fine - 1]) if x]
        if parti and all(x.upper() in POS_ORDINE for x in parti):
            fine -= 1
        else:
            break
    if fine == len(args):
        return " ".join(args), None
    nome = " ".join(args[:fine]).strip().rstrip(",/").strip()
    return nome, posizioni_canoniche(" ".join(args[fine:]))


@solo_privato
async def cmd_set_posizioni(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Comando riservato agli admin.")
        return
    nome, pos = separa_nome_posizioni(context.args) if len(context.args or []) >= 2 else ("", None)
    if not pos or not nome:
        await update.effective_message.reply_text(
            "Uso: /set_posizioni_eleggibili <nome giocatore> <posizioni>\n"
            "Es: /set_posizioni_eleggibili Giannis Antetokounmpo PF,C (anche PF, C o PF C)")
        return
    candidati, esatto = _cerca_giocatori(nome)
    if esatto and len(candidati) == 1:
        await _applica_set_posizioni(update.effective_message.reply_text, candidati[0], pos, context.bot,
                                     update.effective_user)
        return
    if not candidati:
        await update.effective_message.reply_text(f"Nessun giocatore trovato per «{nome}».")
        return
    titolo = "Più giocatori con questo nome" if esatto else f"Nessun match esatto per «{nome}». Intendevi"
    from shared import pagine as PG                    # v7.25.0: a pagine, di chi ha cercato
    await PG.manda(update.effective_message, context,
                   [(f"{g['nome_common']} [id {g['id']}]", f"spe:{g['id']}:{pos}") for g in candidati] + [("❌ Annulla", "spe:no")],
                   f"{titolo}:")


def ruolo_fuori_posizioni(gid: int, pos: str) -> dict | None:
    """Il ruolo della stagione del giocatore a roster, se non è tra le posizioni pos (come la salute del database,
    «Ruoli»: non per Saedro e cambi forzati dall'admin). v8.3.5 (Luca, 07/12): controllato subito dopo
    /set_posizioni_eleggibili, invece di aspettare il giro della salute."""
    import settings
    r = db._q("""SELECT ra.team_id, u.ruolo FROM roster_attuale ra
                 JOIN ruolo_attuale u ON u.giocatore_id = ra.giocatore_id AND u.stagione = %s AND u.team_id = ra.team_id
                 WHERE ra.giocatore_id = %s AND u.tipo NOT IN ('saedro', 'forzato_admin')""",
              (settings.stagione_corrente(), gid), one=True)
    if r and r["ruolo"] not in (pos or "").split(","):
        return r
    return None


async def _applica_set_posizioni(rispondi, g: dict, pos: str, bot=None, user=None):
    vecchie, cambiate = imposta_posizioni_manuali(g["id"], pos)
    if cambiate:
        fuori = ruolo_fuori_posizioni(g["id"], pos)
        avviso = (f"\n⚠️ Il suo ruolo <b>{fuori['ruolo']}</b> non è tra le posizioni nuove: controlla (posizioni scritte "
                  f"bene? serve un cambio di ruolo?)" if fuori else "")
        await rispondi(f"✅ {g['nome_common']}: {vecchie or 'nessuna'} → <b>{pos}</b>{avviso}", parse_mode="HTML")
        from handlers.registro import segna
        await segna(bot, user, "admin", "posizioni eleggibili corrette", giocatore_id=g["id"], oggetto=g["nome_common"],
                    prima=vecchie or "nessuna", dopo=pos)
    else:
        await rispondi(f"ℹ️ {g['nome_common']} ha già le posizioni {pos}, nessuna modifica.")


async def cb_set_posizioni(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not _is_admin(query.from_user.id):
        await query.answer("⛔ Solo admin.", show_alert=True)
        return
    await query.answer()
    if query.data == "spe:no":
        await query.edit_message_text("Annullato.")
        return
    _, gid, pos = query.data.split(":")
    g = db._q("SELECT id, nome_common FROM giocatori WHERE id = %s", (int(gid),), one=True)
    if g and posizioni_canoniche(pos):
        await _applica_set_posizioni(query.edit_message_text, g, posizioni_canoniche(pos), context.bot, query.from_user)


@solo_privato
async def cmd_data_erminio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Data in cui Yahoo ha aggiunto l'ultima posizione del giocatore (finestra Erminio di 14 giorni)."""
    from datetime import date
    if not _is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Comando riservato agli admin.")
        return
    from shared.date_comandi import leggi_data
    giorno = leggi_data(context.args[-1]) if len(context.args or []) >= 2 else None
    if not giorno:
        await update.effective_message.reply_text("Uso: /data_erminio <nome giocatore> <GG/MM/AAAA> (anche GG/MM/AA o AAAA-MM-GG)")
        return
    nome = " ".join(context.args[:-1])
    candidati, esatto = _cerca_giocatori(nome)
    if not (esatto and len(candidati) == 1):
        nomi = ", ".join(f"{g['nome_common']} [id {g['id']}]" for g in candidati[:5])
        await update.effective_message.reply_text(f"Giocatore non univoco per «{nome}». Candidati: {nomi or 'nessuno'}")
        return
    g = candidati[0]
    r = db._q("""UPDATE posizioni_eleggibili SET data_yahoo = %s
                 WHERE id = (SELECT id FROM posizioni_eleggibili WHERE giocatore_id = %s
                             ORDER BY timestamp DESC, id DESC LIMIT 1)
                 RETURNING posizioni""", (giorno, g["id"]), one=True)
    if not r:
        await update.effective_message.reply_text(f"{g['nome_common']} non ha posizioni registrate.")
        return
    from handlers.registro import segna
    await segna(context.bot, update.effective_user, "admin", "data Erminio", giocatore_id=g["id"], oggetto=g["nome_common"],
                dopo=giorno.isoformat(), nota=f"posizioni {r['posizioni']}")
    avvisati = await avvisa_gm_erminio(context.bot, g, giorno)
    await update.effective_message.reply_text(
        f"✅ {g['nome_common']} ({r['posizioni']}): ultima posizione aggiunta su Yahoo il "
        f"{giorno.strftime('%d/%m/%Y')}. La finestra Erminio di 14 giorni parte da questa data."
        + (f"\n📨 Avvisato il GM ({avvisati})." if avvisati else ""))


async def avvisa_gm_erminio(bot, g: dict, giorno) -> str:
    """v7.1.0 (Luca, 05/11): con la data Erminio inserita, il GM della squadra che ha il giocatore riceve in privato
    le posizioni nuove e fino a quando può fare il cambio di ruolo Erminio (gratuito). Niente se la finestra è già
    chiusa o il giocatore è svincolato. → nome della squadra avvisata, o ""."""
    from datetime import timedelta
    from handlers.cambi_ruolo import ruoli_erminio
    from shared import regole
    import teams as tm
    nuove = sorted(ruoli_erminio(g["id"]))
    c = db.get_contratto_attivo(g["id"])
    team = tm.get_team_by_id(c["team_id"]) if c else None
    if not nuove or not team:
        return ""
    fino = giorno + timedelta(days=regole.giorni_erminio())
    testo = (f"📍 <b>Erminio</b>: Yahoo ha aggiunto a <b>{html.escape(g['nome_common'])}</b> "
             f"{'la posizione' if len(nuove) == 1 else 'le posizioni'} <b>{', '.join(nuove)}</b> il {giorno:%d/%m/%Y}.\n"
             f"Fino al {fino:%d/%m/%Y} puoi cambiargli ruolo verso {'questa posizione' if len(nuove) == 1 else 'una di queste'} "
             f"gratis (cambio Erminio) con /cambio_ruolo.")
    fatto = False
    for uid in team.get("gm_ids") or []:
        try:
            await bot.send_message(chat_id=int(uid), text=testo, parse_mode="HTML")
            fatto = True
        except Exception as err:
            logger.info("Avviso Erminio al GM %s non mandato: %s", uid, err)
    return team["nome"] if fatto else ""


# ── posizioni eleggibili mancanti: report automatico e /posizioni_mancanti (Luca, 24/10) ──────────
# Di tutti quelli che possono finire in una squadra: sotto contratto, e i free agent della lista FA del bot
# aste (stessa regola, shared/lista_fa.py: chi ha giocato quest'anno, e l'anno prima finché non c'è lo
# switch). Ogni mattina (orari.report_posizioni, 9:15) in privato al dev, solo se l'elenco è cambiato
# dall'ultimo mandato; il lunedì anche se è uguale, finché manca qualcuno. Elenco lungo → file (manda_lungo).
# L'ultimo elenco mandato sta in report_posizioni_inviato (impronta degli id).

def _c_e(tabella: str) -> bool:
    return bool(db._qval("SELECT to_regclass(%s) IS NOT NULL", (tabella,)))


def mancanti() -> list[dict]:
    """[{id, nome_common, team_id (None = free agent), squadra_nba}] senza posizioni eleggibili: prima i
    giocatori sotto contratto (per squadra), poi i free agent della lista FA (per nome)."""
    from shared import lista_fa
    if not _c_e("bref_stats"):
        stagioni = ()
    else:
        stagioni = lista_fa.stagioni_valide(db._q, settings.stagione_corrente())
    nba = "(SELECT a.squadra FROM nba_atleti a WHERE a.atleta = g.espn_id)" if _c_e("nba_atleti") else "NULL::text"
    bref = ("EXISTS (SELECT 1 FROM bref_stats b WHERE lower(b.nome_bref) = lower(g.nome_bref) AND b.stagione = ANY(%s))"
            if stagioni else "FALSE")
    righe = db._q(f"""SELECT g.id, g.nome_common, c.team_id, {nba} AS squadra_nba, ({bref}) AS gioca_bref
                      FROM giocatori g
                      LEFT JOIN contratti c ON c.giocatore_id = g.id AND c.attivo
                      LEFT JOIN posizioni_attuali p ON p.giocatore_id = g.id
                      WHERE COALESCE(TRIM(p.posizioni), '') = ''""", (list(stagioni),) if stagioni else (), many=True) or []
    out = [r for r in righe if r["team_id"] or r["gioca_bref"]]
    out.sort(key=lambda r: (r["team_id"] is None, r["team_id"] or "", r["nome_common"]))
    return out


def testo_mancanti(righe: list[dict]) -> str:
    if not righe:
        return "✅ Tutti i giocatori sotto contratto e i free agent della lista FA hanno le posizioni eleggibili."
    nome = lambda t: (tm.get_team_by_id(t) or {}).get("nome", t)
    firmati = [r for r in righe if r["team_id"]]
    fa = [r for r in righe if not r["team_id"]]
    out = [f"📋 <b>Posizioni eleggibili mancanti</b> ({len(righe)})"]
    if firmati:
        out += ["", f"<b>Sotto contratto</b> ({len(firmati)})"]
        out += [f"• {html.escape(nome(r['team_id']))}: {html.escape(r['nome_common'])}" for r in firmati]
    if fa:
        out += ["", f"<b>Free agent della lista FA</b> ({len(fa)})"]
        out += [f"• {html.escape(r['nome_common'])}" + (f" ({html.escape(r['squadra_nba'])})" if r.get("squadra_nba") else "")
                for r in fa]
    out += ["", "<i>Senza posizioni un giocatore non ha ruoli possibili (dichiarazione, cambi, minimi). Si aggiungono con "
                "/set_posizioni_eleggibili NOME PG,SG oppure /import_posizioni_eleggibili (CSV di Yahoo).</i>"]
    return "\n".join(out)


def _impronta(righe: list[dict]) -> str:
    import hashlib
    return hashlib.sha1(",".join(str(r["id"]) for r in sorted(righe, key=lambda r: r["id"])).encode()).hexdigest()


async def job_report_posizioni(context: ContextTypes.DEFAULT_TYPE):
    """Ogni mattina: in privato al dev (Luca, 24/10) se l'elenco è cambiato; il lunedì anche se è uguale (finché manca qualcuno)."""
    from datetime import datetime
    from utils import ROME
    try:
        db._q("""CREATE TABLE IF NOT EXISTS report_posizioni_inviato (
                   id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1), impronta TEXT NOT NULL, quando TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
        righe = mancanti()
        imp = _impronta(righe)
        prima = (db._q("SELECT impronta FROM report_posizioni_inviato WHERE id = 1", one=True) or {}).get("impronta")
        lunedi = datetime.now(ROME).weekday() == 0
        if (imp == prima and not (lunedi and righe)) or (not righe and prima is None):
            return
        dev = settings.dev_id()           # solo in privato al dev, non al gruppo admin (Luca, 24/10)
        if dev:
            from shared.messaggi import manda_lungo
            await manda_lungo(context.bot, dev, testo_mancanti(righe), "posizioni-mancanti")
        db._q("""INSERT INTO report_posizioni_inviato (id, impronta) VALUES (1, %s)
                 ON CONFLICT (id) DO UPDATE SET impronta = EXCLUDED.impronta, quando = NOW()""", (imp,))
    except Exception as e:
        logger.warning("Report posizioni mancanti: %s", e)


async def cmd_posizioni_mancanti(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Solo per gli admin.")
        return
    from shared.messaggi import manda_lungo
    await manda_lungo(context.bot, update.effective_chat.id, testo_mancanti(mancanti()), "posizioni-mancanti")


def testo_promemoria_yahoo() -> str | None:
    """v8.36.0 (Luca, 19/12): il martedì di regular season al Dev, di controllare se Yahoo ha cambiato i ruoli
    (le posizioni eleggibili). None fuori dalla regular season."""
    if not str(settings.fase()).startswith("regular-season"):
        return None
    return ("🗓 <b>È martedì: controlla se Yahoo ha cambiato i ruoli</b>\n"
            "Se sono cambiate delle posizioni eleggibili: /import_posizioni_eleggibili col CSV di Yahoo, o "
            "/set_posizioni_eleggibili NOME PG,SG per un giocatore solo.")


async def job_promemoria_yahoo(context: ContextTypes.DEFAULT_TYPE):
    """Martedì alle 8 (orari.promemoria_ruoli_yahoo), in privato al Dev, solo in regular season."""
    try:
        t = testo_promemoria_yahoo()
        if t and settings.dev_id():
            await context.bot.send_message(chat_id=settings.dev_id(), text=t, parse_mode="HTML")
    except Exception as e:
        logger.warning("Promemoria ruoli Yahoo: %s", e)


def get_handlers() -> list:
    return [
        CommandHandler("data_erminio", cmd_data_erminio),
        CommandHandler("set_posizioni_eleggibili", cmd_set_posizioni),
        CommandHandler("posizioni_mancanti", cmd_posizioni_mancanti),
        CallbackQueryHandler(cb_set_posizioni, pattern=r"^spe:(no|\d+:[A-Z,]+)$"),
        ConversationHandler(
        entry_points=[CommandHandler("import_posizioni_eleggibili", cmd_import_posizioni)],
        states={
            ATTENDI_FILE: [MessageHandler(filters.Document.ALL, ricevi_file)],
            CONFERMA:     [CallbackQueryHandler(cb_conferma, pattern=r"^pos_imp_(ok|no)$")],
        },
        fallbacks=[CommandHandler("annulla", cmd_annulla)],
        per_user=True, per_chat=True, per_message=False,
        conversation_timeout=600,
    ),
    ]
