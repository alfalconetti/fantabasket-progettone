"""
klra — loucabot coi sistemi di punteggio alternativi (Luca, 04/11/2026). Solo lettura sul database della lega
(klra/basi.py, setup_db.sql), tabelle sue nel database klra. Comandi in klra/comandi.py.
"""
import logging
from shared import attesa_telegram          # v7.19.0: avvio senza crash se Telegram non risponde
import os
import re
from zoneinfo import ZoneInfo

from telegram.ext import ApplicationBuilder  # noqa: F401

from shared import rete_telegram  # v8.29.0: errori di connessione riprovati, tempi più larghi

import config
from klra import basi, motore

logging.basicConfig(format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", level=logging.INFO)
for _nome in ("httpx", "httpcore"):
    logging.getLogger(_nome).setLevel(logging.WARNING)
logger = logging.getLogger(__name__)
ROME = ZoneInfo("Europe/Rome")


def versione() -> str:
    try:
        t = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "CHANGELOG.md"), encoding="utf-8").read()
        v = re.findall(r"^## (v\d+)", t, re.M)
        return v[-1] if v else "?"
    except OSError:
        return "?"


def canale_log():
    g = config.globali()
    return g.get("log_channel_id_klra") or g.get("dev_id")


def _token() -> str:
    path = os.environ.get("BOT_TOKEN_FILE")
    if path and os.path.exists(path):
        return open(path).read().strip()
    raise RuntimeError("Token non trovato (BOT_TOKEN_FILE)")


async def job_precalcola(context) -> None:
    """Ogni ora: le giornate convalidate nuove (o riconvalidate) per tutti i sistemi, in cache."""
    import asyncio
    try:
        n = await asyncio.to_thread(precalcola)
        if n:
            logger.info("Precalcolate %d giornate", n)
    except Exception:
        logger.exception("Precalcolo")


def precalcola() -> int:
    s = config.stagione()
    fatte = 0
    conv = motore.giornate_convalidate(s)
    for sist in basi.q("SELECT * FROM klra_sistemi ORDER BY id", many=True) or []:
        for n, c in conv.items():
            f = motore.firma_cache(motore.parametri(sist))
            r = basi.q("SELECT convalidato FROM klra_risultati WHERE sistema_id = %s AND firma = %s AND stagione = %s AND giornata = %s",
                       (sist["id"], f, s, n), one=True)
            if not r or r["convalidato"] != c:
                motore.risultati_giornata(sist, s, n, c)
                fatte += 1
    return fatte


async def post_init(app):
    from klra import comandi
    await comandi.registra(app.bot)
    from shared import ponte_dashboard          # v9.0.0: la dashboard di Luca esegue i comandi come da Telegram
    await ponte_dashboard.avvia(app, "klra", versione(), canale_log=canale_log)
    from shared import errori                    # v9.4.18: gli errori lasciati andare, una riga al giorno
    errori.installa(app, "klra", canale_log)
    if canale_log():
        try:
            await app.bot.send_message(chat_id=canale_log(), text=f"🧪 klra {versione()} avviato" + attesa_telegram.nota_avvio())
        except Exception as e:
            logger.warning("Avviso di avvio: %s", e)


def main():
    basi.apri_ufficiale()
    basi.apri_klra()
    motore.installa()
    # la cache fatta con un motore vecchio non serve più (VERSIONE_MOTORE)
    basi.q("DELETE FROM klra_risultati WHERE firma NOT LIKE %s", ("%:" + motore.VERSIONE_MOTORE,))
    app = rete_telegram.costruttore(_token()).post_init(post_init).build()
    from shared import solo_lega
    solo_lega.installa(app)
    from shared import solo_gruppo_admin
    from klra import comandi
    solo_gruppo_admin.installa(app, comandi.comandi_pubblici(), config.gruppo_admin)
    from shared import pagine as PG                       # v7.25.0: i «Quale?» a pagine e di chi ha cercato
    for h, gr in PG.handlers():
        app.add_handler(h, group=gr)
    for h in comandi.handlers():
        app.add_handler(h)
    app.job_queue.run_repeating(job_precalcola, interval=3600, first=60)
    logger.info("klra %s avviato", versione())
    attesa_telegram.attendi(_token(), "klra")              # v7.19.0: niente crash se Telegram non risponde
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
