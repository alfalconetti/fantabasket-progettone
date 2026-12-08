"""
Il menu da admin degli altri bot quando cambiano gli admin (v8.9.0, Luca 08/12: «una volta al giorno, non ci
riempiamo»). Gli admin li cambia il dev dal bot principale (/dev_admin_aggiungi, /dev_admin_togli): i permessi
valgono subito ovunque (globals.json si rilegge a ogni controllo), il menu dei comandi di ogni bot invece si
registra all'avvio. Qui, una volta al giorno e all'avvio: a chi non è più admin (`admin_tolti` di globals.json) si
toglie il menu della sua chat (torna quello dei GM), poi il bot registra di nuovo i suoi menu (i nuovi admin).

    menu_admin.installa(app, registra_comandi, config.globali)
"""
import logging
from datetime import time
from zoneinfo import ZoneInfo

from telegram import BotCommandScopeChat

logger = logging.getLogger(__name__)
ORA = time(5, 17, tzinfo=ZoneInfo("Europe/Rome"))


def tolti(globali: dict) -> list[int]:
    ammessi = {int(x) for x in globali.get("admin_ids", [])}
    return [int(x) for x in globali.get("admin_tolti", []) if int(x) not in ammessi]


async def pulisci(bot, globali_fn) -> int:
    """Toglie il menu della chat a chi non è più admin. → quanti."""
    n = 0
    for uid in tolti(globali_fn()):
        try:
            await bot.delete_my_commands(scope=BotCommandScopeChat(chat_id=uid))
            n += 1
        except Exception as err:
            logger.warning("Menu admin di %s: %s", uid, err)
    return n


async def aggiorna(bot, registra, globali_fn) -> None:
    try:
        await pulisci(bot, globali_fn)
        await registra(bot)
    except Exception as err:
        logger.warning("Menu degli admin: %s", err)


def installa(app, registra, globali_fn) -> None:
    async def _job(context):
        await aggiorna(context.bot, registra, globali_fn)
    app.job_queue.run_daily(_job, time=ORA, name="menu_admin")

    async def _avvio(context):
        await pulisci(context.bot, globali_fn)
    app.job_queue.run_once(_avvio, when=20, name="menu_admin_avvio")
