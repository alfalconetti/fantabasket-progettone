"""
IPanchinari — panchine e quintetti della lega. Le panchine arrivano come messaggi di testo
(soprannomi compresi) e si pubblicano sul canale Panchinari; i quintetti restano da una
giornata all'altra e si confermano dal promemoria. Stesso PostgreSQL e stessa config del
progettone; scrive solo le sue tabelle (ipa_*).
"""
import logging
from shared import attesa_telegram          # v7.19.0: avvio senza crash se Telegram non risponde
import os
from datetime import timedelta

from telegram import Update
from telegram.ext import ApplicationBuilder  # noqa: F401

from shared import rete_telegram  # v8.29.0: errori di connessione riprovati, tempi più larghi

import config
import db

logging.basicConfig(format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", level=logging.INFO)
# niente riga per ogni chiamata all'API di Telegram: contiene il token nell'URL e riempie i log
for _nome in ("httpx", "httpcore"):
    logging.getLogger(_nome).setLevel(logging.WARNING)
logger = logging.getLogger(__name__)
try:
    from shared import dev_comune
    dev_comune.installa_log()                     # per /dev_log
except ImportError:
    pass

BOT_VERSION = config.versione()


def _token() -> str:
    path = os.environ.get("BOT_TOKEN_FILE")
    if path and os.path.exists(path):
        return open(path).read().strip()
    raise RuntimeError("Token non trovato (BOT_TOKEN_FILE)")


async def post_init(app):
    from comandi import registra_comandi
    await registra_comandi(app.bot)
    from shared import ponte_dashboard          # v9.0.0: la dashboard di Luca esegue i comandi come da Telegram
    import dashboard_azioni
    await ponte_dashboard.avvia(app, "ipa", BOT_VERSION, azioni=dashboard_azioni.AZIONI, canale_log=config.canale_log)
    from shared import errori                    # v9.4.18: gli errori lasciati andare, una riga al giorno
    errori.installa(app, "IPanchinari", config.canale_log)
    if config.canale_log():
        try:
            await app.bot.send_message(chat_id=config.canale_log(), text=f"🪑 IPanchinari {BOT_VERSION} avviato" + attesa_telegram.nota_avvio())
        except Exception as e:
            logger.warning("Avviso di avvio: %s", e)


def main():
    db.init_db()
    import handlers
    import panchine
    import quintetti
    import controllo_quintetto                    # v7.43.0: /controllo_quintetto a carosello
    import soprannomi
    import cessioni
    import report
    import infortuni
    app = rete_telegram.costruttore(_token()).post_init(post_init).build()
    # comandi admin e dev solo in privato e nel gruppo admin (Luca, 31/10): prima di tutto il resto
    # solo per la lega (Luca, 31/10): GM, admin e dev in privato, solo i gruppi e i canali della lega
    from shared import solo_lega
    solo_lega.installa(app)
    from shared import solo_gruppo_admin
    from comandi import comandi_pubblici
    solo_gruppo_admin.installa(app, comandi_pubblici(), config.gruppo_admin)
    from shared import dev_comune
    for h in (handlers.get_handlers() + quintetti.get_handlers() + controllo_quintetto.get_handlers() + panchine.get_handlers() + soprannomi.get_handlers() + report.get_handlers() + infortuni.get_handlers()
              + dev_comune.get_handlers(handlers._is_dev, lambda: db.q("SELECT version() AS v", one=True)["v"])):
        app.add_handler(h)
    app.add_error_handler(dev_comune.error_handler("IPanchinari", config.canale_log, config.dev_id))
    app.job_queue.run_repeating(quintetti.job_giornate, interval=timedelta(minutes=5), first=30)
    app.job_queue.run_repeating(quintetti.job_avviso_controlli, interval=timedelta(minutes=5), first=60)   # v8.35.0
    app.job_queue.run_repeating(cessioni.job_cessioni, interval=timedelta(minutes=5), first=90)
    app.job_queue.run_repeating(infortuni.job_injury, interval=timedelta(minutes=2), first=100)   # avvisi dell'injury report ai GM
    # v7.49.0 (Luca, 03/12): Telegram giù col bot acceso, come in loucabot. Niente job giornalieri da recuperare (i
    # job qui girano ogni pochi minuti), quindi niente job_eseguiti: solo l'avviso sul canale di log, con la durata vera
    from shared.sentinella import Sentinella

    async def _log(bot, testo):
        if config.canale_log():
            await bot.send_message(chat_id=config.canale_log(), text=testo)
    tk = _token()
    sentinella = Sentinella("IPanchinari", controllo=lambda: attesa_telegram.risponde(tk), avvisa=_log)
    app.job_queue.run_repeating(sentinella.job, interval=timedelta(minutes=5), first=300)
    from shared import menu_admin                  # v8.9.0: il menu di chi diventa o non è più admin, una volta al giorno
    from comandi import registra_comandi
    menu_admin.installa(app, registra_comandi, config.globali)
    logger.info("IPanchinari %s avviato.", BOT_VERSION)
    attesa_telegram.attendi(_token(), "IPanchinari")       # v7.19.0: niente crash se Telegram non risponde
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
