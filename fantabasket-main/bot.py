"""
Fantabasket Main Bot — entry point
"""
import logging
from shared import attesa_telegram          # v7.19.0: avvio senza crash se Telegram non risponde
import os
import signal
import traceback

from telegram import Update
from shared import rete_telegram  # v8.29.0: errori di connessione riprovati, tempi più larghi
from telegram.ext import ApplicationBuilder, TypeHandler, CommandHandler, ContextTypes

import database as db
import settings
import log_buffer as _log_buffer_mod
from utils import ROME
from scheduler import backup_giornaliero, backup_settimanale, backup_shutdown, check_scadenza_diritti, sync_sheets_periodico, processa_coda_gas
from handlers.trade       import get_handlers as trade_handlers
from handlers.tagli       import get_handlers as tagli_handlers
from handlers.rookie      import get_handlers as rookie_handlers
from handlers.menu        import get_handlers as menu_handlers
from handlers.roster      import get_handlers as roster_handlers
from handlers.myteam      import get_handlers as myteam_handlers
from handlers.team_diff   import get_handlers as team_diff_handlers
from handlers.carriera    import get_handlers as carriera_handlers
from handlers.trova_trade import get_handlers as trova_trade_handlers
from handlers.pick        import get_handlers as pick_handlers
from handlers.lega        import get_handlers as lega_handlers
from handlers.admin_panel import get_handlers as admin_panel_handlers
from handlers.dev_player  import get_handlers as dev_player_handlers
from handlers.dev         import get_handlers as dev_handlers
from handlers.ospiti      import get_handlers as ospiti_handlers
from handlers.amministratori import get_handlers as amministratori_handlers
from handlers.genealogia import get_handlers as genealogia_handlers
from handlers.palette     import get_handlers as palette_handlers
from handlers.dpe         import get_handlers as dpe_handlers
from handlers.decadimento import get_handlers as decadimento_handlers
from handlers.posizioni   import get_handlers as posizioni_handlers
from handlers.ruoli       import get_handlers as ruoli_handlers
from handlers.ruoli_rs    import get_handlers as ruoli_rs_handlers
from handlers.cambi_ruolo import get_handlers as cambi_ruolo_handlers
from handlers.dieci_giorni import get_handlers as dieci_giorni_handlers
from handlers.penalita    import get_handlers as penalita_handlers
from handlers.gruppo_audit import get_handlers as gruppo_audit_handlers
from handlers.impostazioni import get_handlers as impostazioni_handlers
from handlers.report_ruoli import get_handlers as report_ruoli_handlers
from handlers.report_dati import get_handlers as report_dati_handlers
from handlers.registro import get_handlers as registro_handlers
from handlers.bref        import get_handlers as bref_handlers
from handlers.nascite     import get_handlers as nascite_handlers
from handlers.spalmature  import get_handlers as spalmature_handlers
from handlers.coerenza    import get_handlers as coerenza_handlers
from handlers.stagione    import get_handlers as stagione_handlers
from handlers.rinnovi     import get_handlers as rinnovi_handlers

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
# niente riga per ogni chiamata all'API di Telegram: contiene il token nell'URL e riempie i log
for _nome in ("httpx", "httpcore"):
    logging.getLogger(_nome).setLevel(logging.WARNING)
_log_buffer_mod.install()
logger = logging.getLogger(__name__)

def _leggi_versione() -> str:
    """Versione = ultima voce '## vX.Y.Z' del CHANGELOG.md (copiato nell'immagine)."""
    import re
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CHANGELOG.md")
        versioni = re.findall(r"^## (v[0-9][0-9A-Za-z.\-]*)", open(path, encoding="utf-8").read(), re.M)
        return versioni[-1] if versioni else "sconosciuta"
    except Exception:
        return "sconosciuta"


BOT_VERSION = _leggi_versione()


def _read_secret(env_var: str) -> str:
    path = os.environ.get(env_var)
    if path and os.path.exists(path):
        return open(path).read().strip()
    raise RuntimeError(f"Secret non trovato: {env_var}")


async def cmd_sync_sheets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sync manuale di tutti i roster su Google Sheets — solo dev."""
    from settings import load_globals
    g = load_globals()
    if update.effective_user.id != g.get("dev_id"):
        return
    await update.effective_message.reply_text("⏳ Sync in corso (fino a 3 minuti)...")
    msg = update.effective_message

    async def lavoro():
        try:
            import asyncio
            import gas_client
            ok = await asyncio.to_thread(gas_client.sync_all, True)
            from handlers.registro import segna
            await segna(context.bot, update.effective_user, "dev", "sync dei fogli", oggetto="tutti i roster",
                        dopo="fatto" if ok else "fallito")
            await msg.reply_text("✅ Sync completato." if ok else "❌ Sync fallito — controlla i log.")
        except Exception as e:
            await msg.reply_text(f"❌ Errore: {e}")
    # in background (v6.0.1): GAS ci mette anche un paio di minuti, e nel frattempo il bot risponde agli altri
    app = getattr(context, "application", None)
    if app:
        app.create_task(lavoro())
    else:
        await lavoro()


async def cmd_annulla_globale(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler globale /annulla — pulisce user_data e notifica l'utente.
    Funziona anche se nessuna conversazione è attiva."""
    context.user_data.clear()
    await update.effective_message.reply_text(
        "✅ Conversazione terminata. Puoi ricominciare con un nuovo comando."
    )


async def post_stop(application):
    logger.info("Bot in arresto — esecuzione backup pre-stop.")
    await backup_shutdown(application)


# v7.49.0 (Luca, 03/12): Telegram giù col bot acceso e job giornalieri saltati, come in loucabot (shared/sentinella.py)
SENTINELLA = None
NOMI_JOB = {"cam_thomas": "Cam Thomas exception", "backup_00": "backup di mezzanotte", "backup_12": "backup di mezzogiorno",
            "promemoria_deadline_ruoli": "promemoria della deadline dei ruoli", "report_ruoli": "report dei ruoli",
            "watch_report": "report della watchlist", "report_posizioni": "report delle posizioni",
            "salute": "controllo di salute", "scadenza_diritti": "scadenza dei diritti"}


async def _log_main(bot, testo: str):
    canale = settings.load_globals().get("log_channel_id_main")
    if canale:
        await bot.send_message(chat_id=canale, text=testo)


async def post_init(application):
    """Registra i comandi (filtrati per fase) con scope appropriato all'avvio."""
    import comandi
    comandi.SOLO_PRIVATO = comandi.trova_solo_privato(application)
    await comandi.registra_comandi(application.bot)
    from shared import ponte_dashboard          # v9.0.0: la dashboard di Luca esegue i comandi come da Telegram
    from handlers import dashboard_azioni
    await ponte_dashboard.avvia(application, "main", BOT_VERSION, azioni=dashboard_azioni.AZIONI,
                                canale_log=lambda: settings.load_globals().get("log_channel_id_main"), dev=settings.dev_id)
    from shared import errori                    # v9.4.18: gli errori lasciati andare, una riga al giorno
    errori.installa(application, "bot principale", lambda: settings.load_globals().get("log_channel_id_main"))

    # Notifica avvio sul canale log
    g = settings.load_globals()
    log_channel_id = g.get("log_channel_id_main")
    if log_channel_id:
        try:
            from datetime import datetime
            ora = datetime.now(ROME).strftime("%d/%m/%Y %H:%M")
            await application.bot.send_message(
                chat_id=log_channel_id,
                text=f"🟢 <b>Fantabasket Main Bot {BOT_VERSION} avviato</b> — {ora}" + attesa_telegram.nota_avvio(),
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning("Notifica avvio fallita: %s", e)
        try:                                       # v8.10.0: il changelog della versione appena installata
            import rilasci
            await rilasci.annuncia(application.bot, log_channel_id)
        except Exception as e:
            logger.warning("Annuncio del rilascio fallito: %s", e)
    if SENTINELLA is not None:                     # v7.49.0: i job giornalieri saltati mentre il bot era giù
        try:
            nomi = SENTINELLA.recupera(application)
            if nomi:
                await _log_main(application.bot, SENTINELLA.testo_recuperati(nomi))
        except Exception as e:
            logger.warning("Recupero dei job saltati: %s", e)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Logga gli errori non gestiti e li manda al canale log e al dev."""
    from telegram.error import TimedOut, NetworkError
    g = settings.load_globals()
    log_channel_id = g.get("log_channel_id_main")
    dev_id = g.get("dev_id")

    user_info = ""
    if update and hasattr(update, "effective_user") and update.effective_user:
        u = update.effective_user
        user_info = f"👤 {u.first_name} (@{u.username or '?'}) · ID: {u.id}\n"

    if isinstance(context.error, (TimedOut, NetworkError)):
        logger.warning("Errore di rete: %s", context.error)
        testo = f"⚠️ <b>Errore di rete</b>\n{user_info}<code>{str(context.error)}</code>"
    elif "Message is not modified" in str(context.error):
        logger.debug("Message is not modified: %s", context.error)
        return
    else:
        logger.error("Eccezione non gestita:", exc_info=context.error)
        tb = "".join(traceback.format_exception(
            type(context.error), context.error, context.error.__traceback__
        ))
        testo = (
            f"❌ <b>Errore non gestito</b>\n"
            f"{user_info}\n"
            f"<code>{str(context.error)}</code>\n\n"
            f"<pre>{tb[-2000:]}</pre>"
        )

    if log_channel_id:
        try:
            await context.bot.send_message(
                chat_id=log_channel_id, text=testo, parse_mode="HTML"
            )
        except Exception as e:
            logger.warning("Impossibile inviare al canale log: %s", e)

    if dev_id and "Errore non gestito" in testo:
        try:
            await context.bot.send_message(chat_id=dev_id, text=testo, parse_mode="HTML")
        except Exception as e:
            logger.warning("Impossibile inviare errore al dev: %s", e)


async def cmd_backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Solo dev: invia backup manuale al canale log."""
    dev_id = settings.dev_id()
    if not dev_id or update.effective_user.id != dev_id:
        return
    from scheduler import invia_backup
    g = settings.load_globals()
    log_channel_id = g.get("log_channel_id_main")
    if not log_channel_id:
        await update.effective_message.reply_text("❌ log_channel_id non configurato.")
        return
    await update.effective_message.reply_text("⏳ Backup in corso...")
    await invia_backup(context, log_channel_id, "manuale", includi_aste_db=True)
    from handlers.registro import segna_sync
    segna_sync(update.effective_user, "dev", "backup manuale", dopo="inviato sul canale log")   # il backup è già lì
    await update.effective_message.reply_text("✅ Backup inviato.")


async def cmd_reboot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Solo dev: riavvia il bot."""
    dev_id = settings.dev_id()
    if not dev_id or update.effective_user.id != dev_id:
        return
    await update.effective_message.reply_text("🔄 Riavvio in corso...")
    logger.info("Reboot richiesto da dev %d", update.effective_user.id)
    from handlers.registro import segna_sync
    segna_sync(update.effective_user, "dev", "riavvio del bot")     # al riavvio arriva il messaggio di avvio
    os.kill(os.getpid(), signal.SIGTERM)


async def _guest_handler(update: Update, context) -> None:
    """Handler per guest_message: risponde a /roster e /assets da chat esterne."""
    from handlers.roster import _genera_roster_png, _genera_assets_png
    from telegram import InlineQueryResultCachedPhoto, InlineQueryResultArticle, InputTextMessageContent
    import re, os, uuid
    msg = update.guest_message
    if not msg or not msg.text:
        return
    guest_query_id = msg.guest_query_id
    if not guest_query_id:
        return
    text = msg.text.strip()
    m = re.search(r'/(roster|assets)\s*(.*)', text, re.IGNORECASE)
    if not m:
        return
    cmd  = m.group(1).lower()
    args = m.group(2).split() if m.group(2).strip() else []

    import teams as tm
    import settings
    user = msg.from_user
    team = None
    for arg in args:
        t = tm.get_team_by_id(arg)
        if t:
            team = t
            break
    if team is None:
        team = tm.get_team_by_gm(user.id) if user else None
    if team is None:
        await context.bot.answer_guest_query(
            guest_query_id=guest_query_id,
            result=InlineQueryResultArticle(
                id=str(uuid.uuid4()),
                title="Team non trovato",
                input_message_content=InputTextMessageContent("❌ Team non trovato."),
            ),
        )
        return

    stagione = settings.stagione_corrente()
    png_path = None
    try:
        if cmd == "roster":
            png_path = await _genera_roster_png(team, stagione)
        else:
            png_path = await _genera_assets_png(team, stagione)

        # Carica il PNG su log_channel per ottenere file_id
        log_channel = settings.load_globals().get("log_channel_id_main")
        with open(png_path, "rb") as f:
            sent = await context.bot.send_photo(chat_id=log_channel, photo=f)
        file_id = sent.photo[-1].file_id

        await context.bot.answer_guest_query(
            guest_query_id=guest_query_id,
            result=InlineQueryResultCachedPhoto(
                id=str(uuid.uuid4()),
                photo_file_id=file_id,
            ),
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).error("Guest handler error: %s", e)
        await context.bot.answer_guest_query(
            guest_query_id=guest_query_id,
            result=InlineQueryResultArticle(
                id=str(uuid.uuid4()),
                title="Errore",
                input_message_content=InputTextMessageContent(f"❌ Errore: {e}"),
            ),
        )
    finally:
        if png_path and os.path.exists(png_path):
            os.unlink(png_path)


async def _bref_scraper_job(context) -> None:
    """Job giornaliero (orari.bref, default 12:00; solo regular season e playoff): vedi handlers/bref.py."""
    from handlers.bref import job_bref
    await job_bref(context)


async def _ping_healthcheck(context) -> None:
    url = os.environ.get("HEALTHCHECK_URL", "")
    if not url:
        return
    try:
        import aiohttp
        async with aiohttp.ClientSession() as session:
            await session.get(url, timeout=aiohttp.ClientTimeout(total=5))
        logger.debug("Healthcheck ping OK")
    except Exception as e:
        logger.warning("Healthcheck ping fallito: %s", e)


def _solo_privato_viste(handlers: list) -> list:
    """v7.21.0 (Luca, 21/11): le viste (comandi.VISTE) anche in loucabot; qui solo in privato, nei gruppi risponde loucabot."""
    from telegram.ext import CommandHandler as _CH, filters as _f
    from comandi import VISTE
    for h in handlers:
        if isinstance(h, _CH) and set(h.commands) & VISTE:
            h.filters = h.filters & _f.ChatType.PRIVATE
    return handlers


def main():
    db.init_db()
    db.migrate_db()
    from handlers import penalita as _pen
    _pen.migra()
    logger.info("DB inizializzato e migrato.")

    token = _read_secret("BOT_TOKEN_FILE")
    app   = rete_telegram.costruttore(token).post_stop(post_stop).post_init(post_init).post_shutdown(backup_shutdown).build()

    # comandi admin e dev solo in privato e nel gruppo admin (Luca, 31/10): prima di tutto il resto
    # solo per la lega (Luca, 31/10): GM, admin e dev in privato, solo i gruppi e i canali della lega
    from shared import solo_lega
    from handlers import accesso
    solo_lega.installa(app, richiesta=accesso.richiedi)
    from shared import solo_gruppo_admin
    import comandi
    solo_gruppo_admin.installa(app, comandi.comandi_pubblici(), lambda: settings.load_globals().get("admin_group_id"))

    # /annulla globale — group=-1 per intercettare prima di qualsiasi ConversationHandler
    app.add_handler(CommandHandler("annulla", cmd_annulla_globale), group=-1)
    from shared import pagine as PG                       # v7.25.0: i «Quale?» a pagine e di chi ha cercato
    for h, gr in PG.handlers():
        app.add_handler(h, group=gr)
    app.add_handler(CommandHandler("sync_sheets", cmd_sync_sheets))

    from handlers.nav import get_handlers as nav_handlers   # ✖️ Chiudi, valido per tutti i menu (v6.1.0)
    for h in nav_handlers():
        app.add_handler(h)
    for h in menu_handlers():
        app.add_handler(h)
    for h in trade_handlers():
        app.add_handler(h)
    for h in tagli_handlers():
        app.add_handler(h)
    from handlers.annulla_azioni import get_handlers as annulla_handlers   # v7.20.2: annulla taglio, firme registrate
    for h in annulla_handlers():
        app.add_handler(h)
    for h in rookie_handlers():
        app.add_handler(h)
    from handlers.draft import get_handlers as draft_handlers   # v7.27.0: il draft
    for h in draft_handlers():
        app.add_handler(h)
    from handlers.lottery import get_handlers as lottery_handlers   # v7.27.1: sanzioni e lottery
    for h in lottery_handlers():
        app.add_handler(h)
    for h in _solo_privato_viste(roster_handlers()):
        app.add_handler(h)
    for h in myteam_handlers():
        app.add_handler(h)
    for h in _solo_privato_viste(team_diff_handlers()):
        app.add_handler(h)
    for h in _solo_privato_viste(carriera_handlers()):
        app.add_handler(h)
    for h in _solo_privato_viste(trova_trade_handlers()):
        app.add_handler(h)
    for h in _solo_privato_viste(pick_handlers()):
        app.add_handler(h)
    from handlers.watchlist import get_handlers as watch_handlers     # v7.8.0: la watchlist, solo in privato
    for h in watch_handlers():
        app.add_handler(h)
    for h in lega_handlers():                 # /player, /status, /calendario: solo in privato (nei gruppi loucabot)
        app.add_handler(h)
    for h in admin_panel_handlers():
        app.add_handler(h)
    for h in dev_player_handlers():
        app.add_handler(h)
    for h in palette_handlers():
        app.add_handler(h)
    for h in dpe_handlers():
        app.add_handler(h)
    for h in decadimento_handlers():
        app.add_handler(h)
    for h in posizioni_handlers():
        app.add_handler(h)
    for h in ruoli_handlers():
        app.add_handler(h)
    for h in ruoli_rs_handlers():
        app.add_handler(h)
    for h in cambi_ruolo_handlers():
        app.add_handler(h)
    for h in _solo_privato_viste(penalita_handlers()):
        app.add_handler(h)
    for h in gruppo_audit_handlers():                 # v7.29.0
        app.add_handler(h)
    for h in report_ruoli_handlers():
        app.add_handler(h)
    for h in report_dati_handlers():
        app.add_handler(h)
    for h in registro_handlers():
        app.add_handler(h)
    for h in dieci_giorni_handlers():
        app.add_handler(h)
    for h in bref_handlers():
        app.add_handler(h)
    for h in nascite_handlers():
        app.add_handler(h)
    for h in spalmature_handlers():
        app.add_handler(h)
    for h in coerenza_handlers():
        app.add_handler(h)
    from handlers.salute import get_handlers as salute_handlers          # v7.43.0
    for h in salute_handlers():
        app.add_handler(h)
    for h in stagione_handlers():
        app.add_handler(h)
    for h in rinnovi_handlers():
        app.add_handler(h)

    for h in dev_handlers():
        app.add_handler(h)
    for h in ospiti_handlers():                  # v8.8.0
        app.add_handler(h)
    for h in amministratori_handlers():          # v8.9.0
        app.add_handler(h)
    for h in genealogia_handlers():              # v8.11.0
        app.add_handler(h)

    app.add_handler(CommandHandler("backup", cmd_backup))
    app.add_handler(CommandHandler("reboot", cmd_reboot))
    # /settings e «⚙️ Impostazioni» del pannello admin: in fondo, così il suo «scrivi il valore» non
    # prende mai il testo destinato a un'altra conversazione in corso
    for h in impostazioni_handlers():
        app.add_handler(h)
    app.add_error_handler(error_handler)

    # Healthcheck ogni 5 minuti (solo se configurato)
    if os.environ.get("HEALTHCHECK_URL"):
        app.job_queue.run_repeating(_ping_healthcheck, interval=300, first=30)
    # Sync GAS: periodico ogni 2h + coda post-firma, sempre attivi
    app.job_queue.run_repeating(sync_sheets_periodico, interval=7200, first=600)
    app.job_queue.run_repeating(processa_coda_gas, interval=60, first=45)
    from handlers.lottery import job_lottery                     # v7.27.1: l'estrazione e il reveal, a passi
    app.job_queue.run_repeating(job_lottery, interval=20, first=60)
    from handlers.penalita import job_panchine_mancanti         # v7.28.3: penalità per le panchine mancanti
    app.job_queue.run_repeating(job_panchine_mancanti, interval=120, first=75)
    from handlers.decadimento import job_cam_thomas              # v7.30.0: Cam Thomas exception riconosciuta
    from datetime import time as _dtime
    global SENTINELLA
    from shared.sentinella import Sentinella
    from database import _q as _q_sent
    SENTINELLA = Sentinella("bot principale", controllo=lambda: attesa_telegram.risponde(token), q=_q_sent, prefisso="main:",
                            avvisa=_log_main, nomi=NOMI_JOB)
    giorn = lambda nome, ora, job: SENTINELLA.giornaliero(app, nome, ora, job)    # run_daily che si recupera
    giorn("cam_thomas", _dtime(9, 10, tzinfo=ROME), job_cam_thomas)

    # Backup giornaliero ogni 12 ore
    from datetime import time as dtime
    from shared import regole as _rg
    def _ora(nome):                       # orari dei job in settings.json («orari»), default in shared/regole.py
        return _rg.orario(nome).replace(tzinfo=ROME)
    for ora in [0, 12]:
        giorn(f"backup_{ora:02d}", dtime(ora, 0, tzinfo=ROME), backup_giornaliero)
    # Dichiarazione ruoli: promemoria deadline (10:00) e report sul canale log (17:00)
    from handlers.ruoli import job_promemoria_deadline, job_report_giornaliero
    giorn("promemoria_deadline_ruoli", _ora("promemoria_deadline_ruoli"), job_promemoria_deadline)
    giorn("report_ruoli", _ora("report_ruoli"), job_report_giornaliero)
    # Ruoli in regular season: estrazione per le dichiarazioni scadute (48h)
    from handlers.ruoli_rs import job_scadenze
    app.job_queue.run_repeating(job_scadenze, interval=900, first=120)
    from handlers.cambi_ruolo import job_fine_saedro
    app.job_queue.run_repeating(job_fine_saedro, interval=900, first=180)
    from handlers.dieci_giorni import job_scadenza as job_scadenza_10day
    app.job_queue.run_repeating(job_scadenza_10day, interval=900, first=240)
    # v7.43.0 (Luca, 29/11): proposte di trade e richieste agli admin scadono dopo 7 giorni; trade ferme dagli admin: promemoria
    from handlers.scadenze_settimana import job_scadenze_settimana
    app.job_queue.run_repeating(job_scadenze_settimana, interval=3600, first=300)
    # Backup settimanale sabato alle 00:30 (PTB: days 0 = domenica … 6 = sabato)
    app.job_queue.run_daily(
        backup_settimanale,
        time=_ora("backup_settimanale"),
        days=(6,),
    )
    # Scraper bref ogni giorno (orari.bref, default 12:00: basketball-reference aggiorna in tarda mattinata)
    app.job_queue.run_daily(
        _bref_scraper_job,
        time=_ora("bref"),
    )
    # e di nuovo la sera in cui inizia una giornata con squadre a media (la media è quella di bref, v7.6.0): alle 20 o
    # un'ora prima della prima partita (v7.37.0); la pianifica ogni giorno mezz'ora dopo il giro bref e all'avvio
    from handlers.bref import job_pianifica_vigilia
    _b = _ora("bref")
    app.job_queue.run_daily(job_pianifica_vigilia, time=_b.replace(hour=(_b.hour + (_b.minute + 30) // 60) % 24, minute=(_b.minute + 30) % 60))
    app.job_queue.run_once(job_pianifica_vigilia, when=60)
    # Watchlist (v7.8.0): gli avvisi ogni 5 minuti, il report della notte alle 9:30 (orari.watch_report)
    from handlers.watchlist import job_avvisi as _watch_avvisi, job_report as _watch_report
    app.job_queue.run_repeating(_watch_avvisi, interval=300, first=90)
    giorn("watch_report", _ora("watch_report"), _watch_report)
    # Date di nascita mancanti: report al dev il lunedì alle 9:30
    from handlers.nascite import job_report_nascite
    app.job_queue.run_daily(job_report_nascite, time=_ora("report_nascite"), days=(1,))  # PTB: 0 = domenica, 1 = lunedì
    # Posizioni eleggibili mancanti dei giocatori sotto contratto: ogni mattina, solo se l'elenco cambia (lunedì comunque)
    from handlers.posizioni import job_report_posizioni, job_promemoria_yahoo
    # v8.36.0 (Luca, 19/12): il martedì di regular season alle 8, al Dev: controllare se Yahoo ha cambiato i ruoli
    app.job_queue.run_daily(job_promemoria_yahoo, time=_ora("promemoria_ruoli_yahoo"), days=(2,))  # PTB: 2 = martedì
    giorn("report_posizioni", _ora("report_posizioni"), job_report_posizioni)
    # Spalmature di free agent (possibili ritirati): il 1° di ogni mese alle 9:45 al gruppo admin
    from handlers.spalmature import job_report_spalmature
    app.job_queue.run_monthly(job_report_spalmature, when=_ora("report_spalmature"), day=1)
    # Controllo di coerenza contratti/registro ogni notte all'01:00 (v3.10.0)
    # v7.43.0: il controllo di salute (handlers/salute.py) comprende la coerenza: i 🔴 ogni notte, il lunedì anche i 🟡
    # e la prova di ripristino del backup
    from handlers.salute import job_salute
    giorn("salute", _ora("coerenza"), job_salute)
    # Check scadenza diritti ogni mattina alle 9:00
    giorn("scadenza_diritti", _ora("scadenza_diritti"), check_scadenza_diritti)
    from datetime import timedelta as _td
    app.job_queue.run_repeating(SENTINELLA.job, interval=_td(minutes=5), first=300)   # v7.49.0: Telegram giù col bot acceso

    app.add_handler(TypeHandler(Update, _guest_handler), group=99)

    logger.info("Fantabasket Main Bot %s avviato.", BOT_VERSION)
    attesa_telegram.attendi(token, "bot principale")      # v7.19.0: niente crash se Telegram non risponde
    app.run_polling(
        drop_pending_updates=True,
        allowed_updates=["message", "callback_query", "edited_message",
                         "my_chat_member", "chat_member", "guest_message"],
    )


if __name__ == "__main__":
    main()
