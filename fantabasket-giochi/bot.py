"""
QF Games (v8.0.0, Luca 04-06/12): i giochi della lega sui dati di fantabasket e NBA, solo per i 24 GM. Il primo è
Higher or lower (giochi/hol.py). Stesso PostgreSQL e stessa config del progettone; scrive solo le sue tabelle
(giochi_*), legge anagrafica, contratti, tabellini e Basketball-Reference.
"""
import logging
import os
from datetime import timedelta

from telegram import Update
from telegram.ext import ApplicationBuilder  # noqa: F401

from shared import rete_telegram  # v8.29.0: errori di connessione riprovati, tempi più larghi

import config
import db
from shared import attesa_telegram

logging.basicConfig(format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", level=logging.INFO)
for _nome in ("httpx", "httpcore"):               # le righe di ogni chiamata a Telegram hanno il token nell'URL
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
    await ponte_dashboard.avvia(app, "giochi", BOT_VERSION, azioni=dashboard_azioni.AZIONI, canale_log=config.canale_log)
    from shared import errori                    # v9.4.18: gli errori lasciati andare, una riga al giorno
    errori.installa(app, "QF Games", config.canale_log)
    import handlers
    await handlers.al_avvio(app.bot)                  # le sfide 1 contro 1 rimaste aperte: annullate
    if config.canale_log():
        try:
            await app.bot.send_message(chat_id=config.canale_log(),
                                       text=f"🎮 QF Games {BOT_VERSION} avviato" + attesa_telegram.nota_avvio())
        except Exception as err:
            logger.warning("Avviso di avvio: %s", err)


def main():
    db.init_db()
    import schedine                                    # v8.13.0: 🎟 Fantaschedine (quote e esiti da loucabot)
    schedine.migra()
    import toto                                        # v8.16.0: 🎰 Totofantabasket
    toto.migra()
    import salute                                      # v8.20.0: contatori dei problemi e report sul canale log
    salute.migra()
    import admin_giochi                                # v8.22.0: gli admin giocano per gli altri e vedono le giocate
    admin_giochi.migra()
    salute.installa_contatore()
    import impostazioni
    spostate = impostazioni.migra_dal_database()       # v8.3.0: i valori salvati col bot prima finiscono nel file
    if spostate:
        logger.info("Impostazioni passate dal database a %s: %s", impostazioni.percorso_json(), ", ".join(spostate))
    from shared import lettura as L
    L.usa(lambda sql, params=None, one=False, many=False: db.q(sql, params, one=one, many=many))
    import handlers
    app = rete_telegram.costruttore(_token()).post_init(post_init).build()
    from shared import solo_lega                  # solo i GM della lega (in privato) e i gruppi della lega
    solo_lega.installa(app, bot="giochi")         # v8.8.0: anche gli ospiti
    from telegram.ext import TypeHandler
    import persone

    async def _nome(update, context):              # v8.9.0: il nome di chi gioca, per i GM doppi («Squadra (Nome)»)
        u = update.effective_user
        if u and len(persone.gm_della_squadra((config.squadra_del_gm(u.id) or {}).get("id"))) > 1:
            try:
                persone.segna(u.id, u.full_name)
            except Exception as err:
                logger.warning("Nome di %s: %s", u.id, err)
    app.add_handler(TypeHandler(Update, _nome), group=-100)
    from shared import solo_gruppo_admin
    from comandi import ANCHE_NEI_GRUPPI, comandi_pubblici
    solo_gruppo_admin.installa(app, comandi_pubblici() | ANCHE_NEI_GRUPPI, config.gruppo_admin)
    from shared import dev_comune
    for h in schedine.get_handlers():                  # prima di handlers: il MessageHandler del /player prende il testo
        app.add_handler(h)
    schedine.installa(app)
    for h in toto.get_handlers():
        app.add_handler(h)
    toto.installa(app)
    for h in admin_giochi.get_handlers():
        app.add_handler(h)
    salute.installa(app)
    for h in handlers.get_handlers() + dev_comune.get_handlers(config.is_dev, lambda: db.q("SELECT version() AS v", one=True)["v"]):
        app.add_handler(h)
    app.add_error_handler(dev_comune.error_handler("QF Games", config.canale_log, config.dev_id))
    from shared.sentinella import Sentinella          # Telegram giù col bot acceso: l'avviso sul canale di log

    async def _log(bot, testo):
        if config.canale_log():
            await bot.send_message(chat_id=config.canale_log(), text=testo)
    tk = _token()
    sentinella = Sentinella("QF Games", controllo=lambda: attesa_telegram.risponde(tk), avvisa=_log)
    app.job_queue.run_repeating(sentinella.job, interval=timedelta(minutes=5), first=300)
    from shared import menu_admin                  # v8.9.0: il menu di chi diventa o non è più admin, una volta al giorno
    from comandi import registra_comandi
    menu_admin.installa(app, registra_comandi, config.globali)
    logger.info("QF Games %s avviato.", BOT_VERSION)
    attesa_telegram.attendi(_token(), "QF Games")
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
