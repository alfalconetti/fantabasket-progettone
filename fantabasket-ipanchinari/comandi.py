"""
Comandi Telegram (menu "/" del client) di IPanchinari, per scope come negli altri bot:
privato → panchina, quintetto, guida; admin (in privato e nel gruppo admin) → in più i comandi
admin; dev → in più quelli dev. Nei gruppi il bot non ha comandi. Si registrano all'avvio.
"""
import logging

from telegram import (BotCommand, BotCommandScopeAllChatAdministrators, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats,
                      BotCommandScopeChat, BotCommandScopeDefault)

import config
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)


def liste_comandi() -> dict:
    gm = [
        BotCommand("panchina",  "La panchina che hai mandato (per cambiarla rimandala)"),
        BotCommand("build_panchina", "Componi la panchina coi bottoni"),
        BotCommand("edit",      "Modifica la panchina mandata: ordine, cambi, soprannomi"),
        BotCommand("quintetto", "Il tuo quintetto (aggiornarlo non è obbligatorio)"),
        BotCommand("soprannomi", "I soprannomi della tua squadra (o di SQUADRA): vedili o cancellali"),
        BotCommand("toggle_injures", "Spegni o riaccendi gli avvisi dell'injury report"),
        BotCommand("guida",     "Guida per i GM"),
    ]
    admin = gm + [
        BotCommand("stato",            "Conferme e panchine della giornata [N]"),
        BotCommand("quintetti",        "Tutti i quintetti, una riga per squadra [N: giornata]"),
        BotCommand("controllo_quintetto", "Controllo delle formazioni a carosello, una squadra alla volta [N]"),
        BotCommand("controlli",        "Formazioni della giornata chiusa da controllare su Yahoo [N]"),
        BotCommand("solo_bot",         "Squadre che usano solo i bot: pulsantiera, o [SQUADRA] per cambiarla"),
        BotCommand("report_formazioni", "Quintetti e panchine di tutte le squadre, coi problemi (.md) [N]"),
        BotCommand("quintetto_admin",  "Quintetto di una squadra: coi bottoni, o SQUADRA e sotto i 5"),
        BotCommand("quintetti_import", "Quintetti di tutte le squadre (testo o file)"),
        BotCommand("panchina_admin",   "Panchina di una squadra (GN: giornata chiusa): coi bottoni o le righe sotto"),
        BotCommand("soprannomi",       "Soprannomi della tua squadra, di SQUADRA, o tutti (file)"),
        BotCommand("ripubblica_panchine", "Tutte le panchine della giornata [N] di nuovo sul canale"),
        BotCommand("avvisa_squadra",   "Il promemoria della giornata ai GM di SQUADRA"),
        BotCommand("guida_admin",      "Guida per gli admin"),
    ]
    dev = admin + [
        BotCommand("dev",         "Comandi dev"),
        BotCommand("guida_dev",   "Guida tecnica"),
        BotCommand("dev_version", "Versione del bot"),
        BotCommand("job_status",  "Job programmati"),
        BotCommand("dev_promemoria", "Anteprima del promemoria [SQUADRA]"),
        BotCommand("dev_log",     "Ultime righe di log [N]"),
        BotCommand("dev_pg",      "Connessione a PostgreSQL"),
        BotCommand("reboot",      "Riavvia il bot"),
    ]
    # v7.19.0 (Luca, 21/11): un ordine sensato per i GM; per admin e dev i loro comandi dopo, come prima
    from shared.ordine_comandi import ordina
    gm_ord = ordina(gm, ["build_panchina", "panchina", "edit", "quintetto", "soprannomi", "toggle_injures", "guida"])
    admin = gm_ord + [b for b in admin if b.command not in {x.command for x in gm}]
    dev = admin + [b for b in dev if b.command not in {x.command for x in admin}]
    return {"gm": gm_ord, "admin": admin, "dev": dev}


# solo in chat privata (filters.ChatType.PRIVATE o controllo nel comando): fuori dai menu dei gruppi (Luca, 30/10)
SOLO_PRIVATO = {"panchina", "build_panchina", "edit", "toggle_injures"}


def comandi_pubblici() -> set[str]:
    """I comandi che passano nei gruppi diversi dal gruppo admin (shared/solo_gruppo_admin, Luca 31/10): quelli
    del menu dei GM (che comprende quelli dei gruppi)."""
    return {x.command for x in liste_comandi()["gm"]}


async def registra_comandi(bot) -> None:
    c = liste_comandi()
    gruppi = [x for x in c["gm"] if x.command not in SOLO_PRIVATO]
    try:
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeDefault())
        await bot.set_my_commands(c["gm"], scope=BotCommandScopeAllPrivateChats())
        # gruppi, anche per chi ne è amministratore (Luca, 30/10)
        await bot.set_my_commands(gruppi, scope=BotCommandScopeAllGroupChats())
        await bot.set_my_commands(gruppi, scope=BotCommandScopeAllChatAdministrators())
        if config.gruppo_admin():
            try:
                await bot.set_my_commands([x for x in c["admin"] if x.command not in SOLO_PRIVATO],
                                          scope=BotCommandScopeChat(chat_id=config.gruppo_admin()))
            except Exception as e:
                logger.warning("Comandi nel gruppo admin: %s", e)
        dev = config.dev_id()
        for aid in config.admin_ids():
            if dev and aid == dev:
                continue
            try:
                await bot.set_my_commands(c["admin"], scope=BotCommandScopeChat(chat_id=aid))
            except Exception:
                ingoiato()
        if dev:
            try:
                await bot.set_my_commands(c["dev"], scope=BotCommandScopeChat(chat_id=dev))
            except Exception:
                ingoiato()
        logger.info("Comandi registrati.")
    except Exception as e:
        logger.warning("Registrazione comandi fallita: %s", e)
