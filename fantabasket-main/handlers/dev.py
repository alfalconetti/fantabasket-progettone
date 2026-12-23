"""
Comandi riservati al dev (dev_id in globals.json).

Comandi:
  /dev              — lista comandi dev
  /dev_version      — versione corrente del bot
  /dev_log [N]      — ultime N righe di log in memoria (default 30)
  /dev_trade [N]    — ultime N trade approvate (default 10)
  /dev_pg           — stato connessione PostgreSQL
  /dev_roster <id>  — dump roster raw da DB
  /job_status       — job attivi nella JobQueue
  /broadcast <msg>  — messaggio a tutti i GM in privato
"""
import logging
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import ContextTypes, CommandHandler

import database as db
import settings
import teams as tm
from utils import format_dt, now_rome

logger = logging.getLogger(__name__)


def _is_dev(user_id: int) -> bool:
    return user_id == settings.dev_id()


# ── /dev ──────────────────────────────────────────────────────────────────────

async def cmd_dev(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    testo = (
        "<b>Comandi dev</b>\n\n"
        "/guida_dev — il promemoria tecnico del bot (file .md)\n"
        "/dev_version — versione corrente del bot\n"
        "/dev_log [N] — ultime N righe di log in memoria (default 30)\n"
        "/dev_trade [N] — ultime N trade approvate (default 10)\n"
        "/dev_pg — stato connessione PostgreSQL\n"
        "/dev_roster &lt;team_id&gt; — dump roster raw da DB\n"
        "/dev_ospiti · /dev_ospite_aggiungi ID Nome [giochi] [loucabot] · /dev_ospite_togli ID — gli ospiti di QF Games e loucabot\n"
        "/dev_player &lt;nome&gt; — anagrafica e contratto di un giocatore, modificabili (/annulla_dev per uscire)\n"
        "/nuovo_giocatore &lt;nome&gt; | &lt;nome_bref&gt; [AAAA-MM-GG] — crea un giocatore in anagrafica\n"
        "/sync_sheets — sincronizza tutti i roster su Google Sheets\n"
        "/dev_coerenza — contratti, pick e diritti contro il registro delle transazioni\n"
        "/dev_stagione — anteprima del prossimo cambio di stagione (rookie, x0); <code>rifai</code> riapplica quello in corso\n"
        "/job_status — job attivi nella JobQueue\n"
        "/broadcast &lt;testo&gt; — manda messaggio a tutti i GM\n"
        "/backup — backup manuale al canale log\n"
        "/reboot — riavvia il bot\n"
    )
    await update.effective_message.reply_text(testo, parse_mode="HTML")


# ── /dev_version ──────────────────────────────────────────────────────────────

async def cmd_dev_version(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    import bot as _bot
    ver = getattr(_bot, "BOT_VERSION", "sconosciuta")
    await update.effective_message.reply_text(
        f"🤖 <b>Fantabasket Main Bot {ver}</b>", parse_mode="HTML"
    )


# ── /dev_log ──────────────────────────────────────────────────────────────────

async def cmd_dev_log(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    try:
        n = int(context.args[0]) if context.args else 30
        if not 1 <= n <= 100:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text("❌ N deve essere un intero tra 1 e 100.")
        return
    try:
        import log_buffer
        righe = list(log_buffer.buffer)[-n:]
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Errore accesso log buffer: {e}")
        return
    if not righe:
        await update.effective_message.reply_text("Nessuna riga di log in memoria.")
        return
    testo = "\n".join(righe)
    if len(testo) > 3800:
        testo = "...\n" + testo[-3800:]
    await update.effective_message.reply_text(f"<pre>{testo}</pre>", parse_mode="HTML")


# ── /dev_trade ────────────────────────────────────────────────────────────────

async def cmd_dev_trade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    try:
        n = int(context.args[0]) if context.args else 10
        if not 1 <= n <= 50:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text("❌ N deve essere un intero tra 1 e 50.")
        return

    trade_list = db.get_ultime_trade_approvate(n)
    if not trade_list:
        await update.effective_message.reply_text("Nessuna trade approvata nel DB.")
        return

    righe = [f"🔄 <b>Ultime {len(trade_list)} trade approvate</b>\n"]
    for t in trade_list:
        data = format_dt(t["aggiornato"]) if t.get("aggiornato") else "—"
        righe.append(f"<b>{t['trade_ref']}</b> — {data}\n  {t.get('descrizione', '')}")

    from shared.messaggi import manda_lungo
    await manda_lungo(update.get_bot(), update.effective_chat.id, "\n".join(righe), "dev")


# ── /dev_pg ───────────────────────────────────────────────────────────────────

async def cmd_dev_pg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    try:
        result = db.ping()
        await update.effective_message.reply_text(
            f"✅ PostgreSQL OK — {result}", parse_mode="HTML"
        )
    except Exception as e:
        await update.effective_message.reply_text(f"❌ PostgreSQL KO: {e}")


# ── /dev_roster ───────────────────────────────────────────────────────────────

async def cmd_dev_roster(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    if not context.args:
        await update.effective_message.reply_text("Uso: /dev_roster &lt;team_id&gt;", parse_mode="HTML")
        return
    team_id = context.args[0]
    roster = db.get_roster_team(team_id)
    if not roster:
        await update.effective_message.reply_text(f"Nessun giocatore per {team_id}.")
        return
    stagione = settings.stagione_corrente()
    righe = [f"🏀 <b>Roster {team_id}</b> — stagione {stagione}\n"]
    for r in roster:
        anni_res = r.get("anni_originali", "?")
        flag = r.get("tipo_contratto", "N")
        righe.append(
            f"{r['nome_common']} — {r.get('importo', '?')}M × {anni_res} [{flag}]"
        )
    from shared.messaggi import manda_lungo
    await manda_lungo(update.get_bot(), update.effective_chat.id, "\n".join(righe), "dev")


# ── /job_status ───────────────────────────────────────────────────────────────

async def cmd_job_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    jobs = context.application.job_queue.jobs()
    if not jobs:
        await update.effective_message.reply_text("Nessun job attivo.")
        return
    now = datetime.now(timezone.utc)
    righe = [f"⚙️ <b>Job attivi: {len(jobs)}</b>\n"]
    for job in sorted(jobs, key=lambda j: j.next_t or now):
        next_t = job.next_t
        if next_t:
            diff = next_t - now
            m = int(diff.total_seconds() // 60)
            s = int(diff.total_seconds() % 60)
            prossima = f"tra {m}m {s}s ({format_dt(next_t)})"
        else:
            prossima = "—"
        righe.append(f"• <code>{job.name or 'senza nome'}</code>\n  ↳ {prossima}")
    from shared.messaggi import manda_lungo
    await manda_lungo(update.get_bot(), update.effective_chat.id, "\n".join(righe), "dev")


# ── /broadcast ────────────────────────────────────────────────────────────────

async def cmd_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_dev(update.effective_user.id):
        return
    if not context.args:
        await update.effective_message.reply_text(
            "Uso: /broadcast &lt;testo&gt; (a tutti i GM)\noppure, solo ad alcune squadre:\n/broadcast squadre: SQUADRA1, SQUADRA2\n&lt;testo&gt;",
            parse_mode="HTML"
        )
        return
    # v9.4.0: il testo com'è scritto, a capo compresi (prima " ".join(args) li perdeva: un messaggio su più righe
    # arrivava ai GM tutto su una riga)
    testo = (update.effective_message.text or "").split(maxsplit=1)[1].strip()
    tutti_team = tm.get_all_teams()
    # v9.4.5 (Luca 23/12): solo ad alcune squadre, con «squadre: A, B» nella prima riga
    scelte = None
    if testo.lower().startswith("squadre:"):
        prima, _, resto = testo.partition("\n")
        nomi = [x.strip() for x in prima.split(":", 1)[1].split(",") if x.strip()]
        trovate, ignote = [], []
        for n in nomi:
            t = tm.get_team_by_query(n)
            (trovate.append(t["id"]) if t else ignote.append(n))
        if ignote or not trovate or not resto.strip():
            await update.effective_message.reply_text(
                ("❌ Squadre non trovate: " + ", ".join(ignote) if ignote else "❌ Scrivi il messaggio sotto la riga delle squadre."),
            )
            return
        scelte, testo = set(trovate), resto.strip()
        tutti_team = [t for t in tutti_team if t["id"] in scelte]
    ok = 0
    fail = 0
    falliti = []
    già_contattati: set[int] = set()
    for team in tutti_team:
        for gm_id in team.get("gm_ids", []):
            if gm_id in già_contattati:
                continue
            già_contattati.add(gm_id)
            try:
                await context.bot.send_message(chat_id=gm_id, text=testo, parse_mode="HTML")
                ok += 1
            except Exception as e:
                fail += 1
                falliti.append(f"  • {team['nome']} (id {gm_id}): {e}")

    riepilogo = (
        f"📢 <b>Broadcast completato</b>\n"
        f"✅ Inviati: {ok}\n"
        f"❌ Falliti: {fail}"
    )
    if falliti:
        riepilogo += "\n\n<b>Falliti:</b>\n" + "\n".join(falliti)

    from handlers.registro import segna            # registro + riga sul canale log
    await segna(context.bot, update.effective_user, "dev", "broadcast ai GM", oggetto=testo[:300],
                squadre=sorted(scelte) if scelte else None,
                dopo=f"{ok} inviati, {fail} falliti",
                nota="; ".join(f.strip(" •") for f in falliti)[:500] or None)
    await update.effective_message.reply_text(riepilogo, parse_mode="HTML")


# ── handlers ──────────────────────────────────────────────────────────────────

async def cmd_nuovo_giocatore(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /nuovo_giocatore <nome_common> | <nome_bref> [data_nascita YYYY-MM-DD]
    Es: /nuovo_giocatore Ben Simmons | simmonbe01 1996-07-20
    Solo dev.
    """
    if not _is_dev(update.effective_user.id):
        return
    if not context.args:
        await update.effective_message.reply_text(
            "Uso: /nuovo_giocatore <nome_common> | <nome_bref> [YYYY-MM-DD]\n"
            "Es: /nuovo_giocatore Ben Simmons | simmonbe01 1996-07-20"
        )
        return

    testo = " ".join(context.args)
    parti = testo.split("|")
    if len(parti) < 2:
        await update.effective_message.reply_text("❌ Separatore | mancante tra nome e nome_bref.")
        return

    nome_common = parti[0].strip()
    resto       = parti[1].strip().split()
    nome_bref   = resto[0] if resto else nome_common.lower().replace(" ", "")
    data_nascita = resto[1] if len(resto) > 1 else None
    nome_norm   = nome_common.lower()

    # Controlla se esiste già
    esistenti = db.cerca_giocatori(nome_norm)
    if esistenti:
        nomi = ", ".join(g["nome_common"] for g in esistenti[:5])
        await update.effective_message.reply_text(
            f"⚠️ Trovati giocatori simili: {nomi}\nContinuo comunque con l'inserimento."
        )

    try:
        if data_nascita:
            db._q(
                "INSERT INTO giocatori (nome_bref, nome_yahoo, nome_common, nome_norm, data_nascita) "
                "VALUES (%s, %s, %s, %s, %s)",
                (nome_bref, nome_common, nome_common, nome_norm, data_nascita)
            )
        else:
            db._q(
                "INSERT INTO giocatori (nome_bref, nome_yahoo, nome_common, nome_norm) "
                "VALUES (%s, %s, %s, %s)",
                (nome_bref, nome_common, nome_common, nome_norm)
            )
        from handlers.registro import segna
        await segna(context.bot, update.effective_user, "dev", "giocatore creato",
                    giocatore_id=db._qval("SELECT id FROM giocatori WHERE nome_bref = %s ORDER BY id DESC LIMIT 1", (nome_bref,)),
                    oggetto=nome_common, dopo=f"bref {nome_bref}" + (f", nato il {data_nascita}" if data_nascita else ""))
        await update.effective_message.reply_text(
            f"✅ Giocatore inserito:\n"
            f"Nome: <b>{nome_common}</b>\n"
            f"Bref: <code>{nome_bref}</code>\n"
            f"Nascita: {data_nascita or 'non specificata'}",
            parse_mode="HTML"
        )
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Errore: {e}")



async def cmd_guida_dev(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/guida_dev — promemoria tecnico del bot (docs/guida_dev.md), solo dev."""
    if not _is_dev(update.effective_user.id):
        return
    import os
    path = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "docs", "guida_dev.md"))
    try:
        with open(path, "rb") as f:
            await context.bot.send_document(chat_id=update.effective_user.id, document=f,
                                            filename="guida_dev_main.md", caption="🛠 Guida dev — bot principale")
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Errore: {e}")


def get_handlers() -> list:
    return [
        CommandHandler("dev",          cmd_dev),
        CommandHandler("dev_version",  cmd_dev_version),
        CommandHandler("dev_log",      cmd_dev_log),
        CommandHandler("dev_trade",    cmd_dev_trade),
        CommandHandler("dev_pg",       cmd_dev_pg),
        CommandHandler("dev_roster",   cmd_dev_roster),
        CommandHandler("job_status",   cmd_job_status),
        CommandHandler("broadcast",        cmd_broadcast),
        CommandHandler("nuovo_giocatore",  cmd_nuovo_giocatore),
        CommandHandler("guida_dev",        cmd_guida_dev),
    ]
