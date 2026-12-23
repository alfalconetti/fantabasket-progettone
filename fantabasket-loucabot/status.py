"""
/status [SQUADRA] (tutti, v7.1.0): il codice sta in shared/status_squadra.py dalla v7.3.0 (anche nel bot principale).
"""
from telegram.ext import CallbackQueryHandler, CommandHandler

from shared.prospetto_rinnovi import cmd_prospetto_rinnovi   # v7.33.0: il prospetto dei rinnovi (anche nel principale)

from shared.status_squadra import ORDINE, ROMA, cmd_status, dati, e, testo  # noqa: F401
from shared.top_quintetto import cmd_top_quintetto                 # v7.48.0: anche nel principale


def get_handlers() -> list:
    from shared import status_giocatore as SGI          # v9.4.7: /status_player, anche nei gruppi
    return [CommandHandler("status", cmd_status),
            CommandHandler("status_player", SGI.cmd_status_player), CallbackQueryHandler(SGI.cb_status_player, pattern=SGI.PATTERN),
            CommandHandler("prospetto_rinnovi", cmd_prospetto_rinnovi, block=False),
            CommandHandler("top_quintetto", cmd_top_quintetto, block=False)]
