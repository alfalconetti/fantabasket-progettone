"""Comandi Telegram (menu "/") di QF Games: GM (in privato e nei gruppi), dev in più i suoi. Si registrano all'avvio."""
import logging

from telegram import BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats, BotCommandScopeChat, BotCommandScopeDefault

import config
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)


def liste_comandi() -> dict:
    gm = [BotCommand("giochi", "I giochi della lega"),
          BotCommand("hol", "Higher or lower [attuale|picco|media|prime|anno]"),
          BotCommand("classifica_hol_anno", "Higher or lower: classifica di una stagione [2015-16]"),
          BotCommand("indovina", "Indovina il /player [facile|medio|difficile|impossibile]"),
          BotCommand("classifica_giochi", "Record e sfide 1 contro 1"),
          BotCommand("stats_giochi", "Le tue statistiche (o di un altro: [SQUADRA o GM])"),
          BotCommand("fantaschedine", "🎟 Fantaschedine: scommesse coi fantasoldi"),
          BotCommand("classifica_schedine", "Fantaschedine: classifica [storica]"),
          BotCommand("banco_schedine", "Fantaschedine: quanto guadagna il banco"),
          BotCommand("guida_schedine", "Fantaschedine: le regole"),
          BotCommand("puntata", "Fantaschedine: puntata della schedina, N"),
          BotCommand("totofantabasket", "🎰 Totofantabasket: indovina le 12 partite della giornata"),
          BotCommand("guida_toto", "Totofantabasket: le regole"),
          BotCommand("promemoria", "I tuoi promemoria: [totofantabasket sì|no]"),
          BotCommand("guida", "Come si gioca")]
    admin = gm + [BotCommand("admin_partite", "Storico delle partite: [giorni:N] [SQUADRA] [gioco:…] [giocatore:…] [sfide], un ID o aiuto"),
                  BotCommand("admin_giocate", "Schedine e colonne della giornata in immagini: [SQUADRA] [giornata:N]"),
                  BotCommand("admin_gioca_per", "Gioca Fantaschedine e Totofantabasket per un GM: SQUADRA [NOME] o stop"),
                  BotCommand("admin_annulla", "Annulla e rimborsa: schedina ID o colonna ID")]
    dev = admin + [BotCommand("dev_giochi", "Impostazioni dei giochi e giocatori in gioco"),
                BotCommand("dev_giochi_imposta", "Cambia un'impostazione: CHIAVE VALORE"),
                BotCommand("dev_fantasoldi", "Dà o toglie fantasoldi: SQUADRA [NOME] o tutti, IMPORTO [motivo]"),
                BotCommand("dev_log", "Ultime righe di log [N]"),
                BotCommand("dev_pg", "Connessione a PostgreSQL"),
                BotCommand("reboot", "Riavvia il bot")]
    return {"gm": gm, "admin": admin, "dev": dev}


# v8.6.1 (Luca, 07/12): /admin_partite anche nel gruppo della lega, eccezione alla guardia dei comandi admin
# (shared/solo_gruppo_admin): passa nei gruppi, ma risponde solo se lo scrive un admin (lo controlla il comando)
ANCHE_NEI_GRUPPI = {"admin_partite"}


def comandi_pubblici() -> set[str]:
    return {x.command for x in liste_comandi()["gm"]} | {"start"}


async def registra_comandi(bot) -> None:
    c = liste_comandi()
    try:
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeDefault())
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeAllPrivateChats())
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeAllGroupChats())
        for a in config.admin_ids():                  # v8.6.0: /admin_partite nel menu degli admin
            if a != config.dev_id():
                try:
                    await bot.set_my_commands(c["admin"], scope=BotCommandScopeChat(chat_id=a))
                except Exception:
                    ingoiato()
        if config.dev_id():
            try:
                await bot.set_my_commands(c["dev"], scope=BotCommandScopeChat(chat_id=config.dev_id()))
            except Exception:
                ingoiato()
        logger.info("Comandi registrati.")
    except Exception as err:
        logger.warning("Registrazione comandi fallita: %s", err)
