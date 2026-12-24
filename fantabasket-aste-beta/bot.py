import logging
from shared import attesa_telegram          # v7.19.0: avvio senza crash se Telegram non risponde
import os
import signal
import traceback
from datetime import datetime, timezone, timedelta

from telegram import Update
from shared import rete_telegram  # v8.29.0: errori di connessione riprovati, tempi più larghi
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler

import database as db
import utils
import settings
from handlers.admin   import get_handlers as admin_handlers
from handlers.offerte import get_handlers as offerte_handlers
from handlers.firma   import get_handlers as firma_handlers
from handlers.user    import get_handlers as user_handlers
from handlers.dev     import get_handlers as dev_handlers
from scheduler        import check_scadenze, ping_healthcheck, check_cap_stagionale

def _leggi_versione() -> str:
    """Versione = ultima voce '## vNN' del CHANGELOG.md del bot aste."""
    import re
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CHANGELOG.md")
        versioni = re.findall(r"^## (v[0-9][0-9A-Za-z.\-]*)", open(path, encoding="utf-8").read(), re.M)
        return versioni[-1] if versioni else "sconosciuta"
    except Exception:
        return "sconosciuta"


BOT_VERSION = _leggi_versione()

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
# niente riga per ogni chiamata all'API di Telegram: contiene il token nell'URL e riempie i log
for _nome in ("httpx", "httpcore"):
    logging.getLogger(_nome).setLevel(logging.WARNING)

import log_buffer as _log_buffer_mod
_log_buffer_mod.install()

logger = logging.getLogger(__name__)

_token_file = os.environ.get("BOT_TOKEN_FILE")
TOKEN = open(_token_file).read().strip() if _token_file else os.environ["BOT_TOKEN"]


def _ora() -> str:
    return utils.format_dt(datetime.now(timezone.utc).isoformat())


async def _send_log(bot, testo: str):
    """Invia messaggio al canale log se configurato."""
    log_channel_id = utils.get_log_channel_id()
    if log_channel_id:
        try:
            await bot.send_message(
                chat_id=log_channel_id,
                text=f"🕐 {_ora()}\n{testo}",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning("Impossibile inviare al canale log: %s", e)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    from telegram.error import TimedOut, NetworkError

    user_info = ""
    if update and hasattr(update, "effective_user") and update.effective_user:
        u = update.effective_user
        user_info = f"👤 {u.first_name} (@{u.username or '?'}) · ID: {u.id}\n"

    if isinstance(context.error, (TimedOut, NetworkError)):
        logger.warning("Errore di rete: %s", context.error)
        testo_log = f"⚠️ <b>Errore di rete</b>\n{user_info}<code>{str(context.error)}</code>"
        await _send_log(context.bot, testo_log)
        return

    # "Message is not modified" è innocuo ma vale la pena saperlo
    if "Message is not modified" in str(context.error):
        logger.debug("Message is not modified: %s", context.error)
        await _send_log(context.bot, f"ℹ️ Messaggio canale già aggiornato (nessun danno)\n{user_info}")
        return

    logger.error("Eccezione non gestita:", exc_info=context.error)
    tb = "".join(traceback.format_exception(type(context.error), context.error, context.error.__traceback__))
    testo = (
        f"❌ <b>Errore non gestito</b>\n"
        f"{user_info}\n"
        f"<code>{str(context.error)}</code>\n\n"
        f"<pre>{tb[-2000:]}</pre>"
    )
    await _send_log(context.bot, testo)
    dev_id = utils.load_globals().get("dev_id")
    if dev_id:
        try:
            await context.bot.send_message(chat_id=dev_id, text=testo, parse_mode="HTML")
        except Exception as e:
            logger.warning("Impossibile inviare errore al dev: %s", e)


async def recupera_stati_pendenti(context: ContextTypes.DEFAULT_TYPE):
    """
    Eseguito all'avvio: recupera aste in stato CHIUSA o PAREGGIO
    e ripristina i flussi interrotti da un eventuale restart.
    Rischedulia firma_automatica e pareggio_automatico con il tempo residuo
    corretto — non dall'inizio, ma da quanto manca alla scadenza originale.
    """
    from handlers.firma import (chiedi_anni, _chiedi_pareggio,
                                _chiedi_firma_proprietario_senza_offerte,
                                firma_automatica)
    from handlers.firma_pareggio import pareggio_automatico
    from handlers.helpers import aggiorna_canale, log_job_error

    try:
        ora = utils.format_dt(datetime.now(timezone.utc).isoformat())
        await _send_log(context.bot, f"🔄 Bot riavviato ({BOT_VERSION}) — {ora}" + attesa_telegram.nota_avvio())

        now = datetime.now(timezone.utc)

        chiuse = db.get_aste_chiuse()
        for asta in chiuse:
            asta_id = asta["id"]
            logger.info("Recupero asta CHIUSA id=%d giocatore=%s", asta_id, asta["giocatore"])

            if asta["offerente_team_id"]:
                await chiedi_anni(context, asta_id, schedula_job=False)

                # Rischedulia firma_automatica con tempo residuo
                conclusa_at = datetime.fromisoformat(asta["conclusa_at"])
                is_rfa = asta["tipo"] == "RFA"
                timeout_h = settings.timeout_firma_rfa_ore() if is_rfa else settings.timeout_firma_fa_ore()
                scadenza_firma = conclusa_at + timedelta(hours=timeout_h)
                residuo = (scadenza_firma - now).total_seconds()

                if residuo > 0:
                    context.job_queue.run_once(
                        firma_automatica,
                        when=residuo,
                        data={"asta_id": asta_id},
                        name=f"firma_auto_{asta_id}",
                    )
                    logger.info("Rischedulato firma_automatica: asta_id=%d residuo=%.0fs", asta_id, residuo)
                else:
                    # Timeout già scaduto durante il downtime — esegui subito
                    logger.warning("firma_automatica scaduta durante downtime: asta_id=%d — eseguo subito", asta_id)
                    context.job_queue.run_once(
                        firma_automatica,
                        when=5,
                        data={"asta_id": asta_id},
                        name=f"firma_auto_{asta_id}",
                    )
            else:
                await _chiedi_firma_proprietario_senza_offerte(context, asta_id)

            await aggiorna_canale(context, asta_id)

        in_pareggio = db.get_aste_in_pareggio()
        for asta in in_pareggio:
            asta_id = asta["id"]
            if not asta["anni_offerti"]:
                continue
            logger.info("Recupero asta PAREGGIO id=%d giocatore=%s", asta_id, asta["giocatore"])
            await _chiedi_pareggio(context, asta_id, asta["anni_offerti"], schedula_job=False)
            await aggiorna_canale(context, asta_id)

            # Rischedulia pareggio_automatico con tempo residuo
            conclusa_at = datetime.fromisoformat(asta["conclusa_at"])
            scadenza_pareggio = conclusa_at + timedelta(hours=settings.timeout_pareggio_ore())
            residuo = (scadenza_pareggio - now).total_seconds()

            if residuo > 0:
                context.job_queue.run_once(
                    pareggio_automatico,
                    when=residuo,
                    data={"asta_id": asta_id},
                    name=f"pareggio_auto_{asta_id}",
                )
                logger.info("Rischedulato pareggio_automatico: asta_id=%d residuo=%.0fs", asta_id, residuo)
            else:
                logger.warning("pareggio_automatico scaduto durante downtime: asta_id=%d — eseguo subito", asta_id)
                context.job_queue.run_once(
                    pareggio_automatico,
                    when=5,
                    data={"asta_id": asta_id},
                    name=f"pareggio_auto_{asta_id}",
                )

        if chiuse or in_pareggio:
            msg = f"🔄 Recuperate {len(chiuse)} aste CHIUSE e {len(in_pareggio)} in PAREGGIO."
            logger.info(msg)
            await _send_log(context.bot, msg)
    except Exception as e:
        await log_job_error(context, "recupera_stati_pendenti", e)


async def cmd_reboot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Solo dev_id può riavviare il bot."""
    dev_id = utils.load_globals().get("dev_id")
    if not dev_id or update.effective_user.id != dev_id:
        return
    await update.message.reply_text("🔄 Riavvio in corso...")
    logger.info("Reboot richiesto da dev %d", update.effective_user.id)
    os.kill(os.getpid(), signal.SIGTERM)


def main():
    db.init_db()
    logger.info("DB inizializzato.")

    import pg_client
    pg_client.init_pg()

    app = rete_telegram.costruttore(TOKEN).build()
    # comandi admin e dev solo in privato e nel gruppo admin (Luca, 31/10): prima di tutto il resto
    # solo per la lega (Luca, 31/10): GM, admin e dev in privato, solo i gruppi e i canali della lega
    from shared import solo_lega
    solo_lega.installa(app)
    from shared import solo_gruppo_admin
    from comandi import comandi_pubblici
    solo_gruppo_admin.installa(app, comandi_pubblici(), utils.get_admin_group_id)

    for h in admin_handlers():
        app.add_handler(h)
    for h in offerte_handlers():
        app.add_handler(h)
    for h in firma_handlers():
        app.add_handler(h)
    for h in user_handlers():
        app.add_handler(h)
    for h in dev_handlers():
        app.add_handler(h)

    app.add_handler(CommandHandler("reboot", cmd_reboot))
    app.add_error_handler(error_handler)
    app.job_queue.run_repeating(check_scadenze, interval=60, first=10)
    app.job_queue.run_once(recupera_stati_pendenti, when=5)

    # Healthcheck ogni 5 minuti
    if os.environ.get("HEALTHCHECK_URL"):
        app.job_queue.run_repeating(ping_healthcheck, interval=300, first=30)

    # Backup: non più qui. Il backup unico e completo (PG + aste.db + config + secrets
    # cifrati) lo fa il bot main; /backup_ora resta come copia d'emergenza del solo aste.db.
    from datetime import time as dtime
    from zoneinfo import ZoneInfo
    rome = ZoneInfo("Europe/Rome")

    # Check cap stagionale: ogni giorno alle 13:00
    from shared import regole as _rg
    # v7.49.0 (Luca, 03/12): Telegram giù col bot acceso, come in loucabot (shared/sentinella.py): il controllo del cap
    # stagionale saltato si rifà al ritorno e all'avvio (job_eseguiti sul PostgreSQL; senza PostgreSQL solo l'avviso)
    from shared.sentinella import Sentinella
    sentinella = Sentinella("bot aste", controllo=lambda: attesa_telegram.risponde(TOKEN),
                            q=pg_client.q if pg_client.pg_disponibile() else None, prefisso="aste:", avvisa=_send_log,
                            nomi={"check_cap_stagionale": "controllo del cap stagionale"})
    sentinella.giornaliero(app, "check_cap_stagionale", _rg.orario("check_cap_stagionale").replace(tzinfo=rome), check_cap_stagionale)
    app.job_queue.run_repeating(sentinella.job, interval=timedelta(minutes=5), first=300)
    from shared import menu_admin                  # v8.9.0: il menu di chi diventa o non è più admin, una volta al giorno
    import comandi as _comandi
    menu_admin.installa(app, lambda bot: _comandi.registra_comandi(bot, forza=True), utils.load_globals)

    # Validazione numero_teams vs teams.json all'avvio
    import teams as _tm_check
    n_teams_settings = settings.numero_teams()
    n_teams_reali = len(_tm_check.get_all_teams())
    if n_teams_settings != n_teams_reali:
        logger.warning(
            "⚠️ numero_teams in settings.json (%d) non corrisponde a teams.json (%d)",
            n_teams_settings, n_teams_reali
        )

    async def _register_commands(app):
        # menu per ruolo e per fase (comandi.py); ricontrollato ogni 5 minuti perché la
        # fase la cambia il bot principale
        from comandi import registra_comandi
        await registra_comandi(app.bot, forza=True)
        from shared import ponte_dashboard          # v9.0.0: la dashboard di Luca esegue i comandi come da Telegram
        await ponte_dashboard.avvia(app, "aste", BOT_VERSION, canale_log=utils.get_log_channel_id)
        from shared import errori                    # v9.4.18: gli errori lasciati andare, una riga al giorno
        errori.installa(app, "bot aste", utils.get_log_channel_id)
        try:                                          # v7.49.0: i job giornalieri saltati mentre il bot era giù
            nomi = sentinella.recupera(app)
            if nomi:
                await _send_log(app.bot, sentinella.testo_recuperati(nomi))
        except Exception as e:
            logger.warning("Recupero dei job saltati: %s", e)

    from comandi import job_aggiorna_comandi
    app.job_queue.run_repeating(job_aggiorna_comandi, interval=300, first=300)

    # v58: RFA dichiarati nel bot principale → aste aperte da sole nella fase RFA, e
    # proprietario delle aste RFA allineato alle trade (ogni 5 minuti, come la fase)
    from handlers.rfa import job_rfa
    app.job_queue.run_repeating(job_rfa, interval=300, first=90)

    app.post_init = _register_commands
    logger.info("Bot avviato.")
    attesa_telegram.attendi(TOKEN, "bot aste")              # v7.19.0: niente crash se Telegram non risponde
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
