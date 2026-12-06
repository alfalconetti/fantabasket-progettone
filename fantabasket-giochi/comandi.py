"""Comandi Telegram (menu "/") di QF Games: GM (in privato e nei gruppi), dev in più i suoi. Si registrano all'avvio."""
import logging

from telegram import BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats, BotCommandScopeChat, BotCommandScopeDefault

import config

logger = logging.getLogger(__name__)


def liste_comandi() -> dict:
    gm = [BotCommand("giochi", "I giochi della lega"),
          BotCommand("hol", "Higher or lower [attuale|picco|media]"),
          BotCommand("indovina", "Indovina il /player [facile|medio|difficile|impossibile]"),
          BotCommand("classifica_giochi", "Record e sfide 1 contro 1"),
          BotCommand("guida", "Come si gioca")]
    dev = gm + [BotCommand("dev_giochi", "Impostazioni dei giochi e giocatori in gioco"),
                BotCommand("dev_giochi_imposta", "Cambia un'impostazione: CHIAVE VALORE"),
                BotCommand("dev_log", "Ultime righe di log [N]"),
                BotCommand("dev_pg", "Connessione a PostgreSQL"),
                BotCommand("reboot", "Riavvia il bot")]
    return {"gm": gm, "dev": dev}


def comandi_pubblici() -> set[str]:
    return {x.command for x in liste_comandi()["gm"]} | {"start"}


async def registra_comandi(bot) -> None:
    c = liste_comandi()
    try:
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeDefault())
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeAllPrivateChats())
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeAllGroupChats())
        if config.dev_id():
            try:
                await bot.set_my_commands(c["dev"], scope=BotCommandScopeChat(chat_id=config.dev_id()))
            except Exception:
                pass
        logger.info("Comandi registrati.")
    except Exception as err:
        logger.warning("Registrazione comandi fallita: %s", err)
