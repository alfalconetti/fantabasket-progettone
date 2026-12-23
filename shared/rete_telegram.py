"""
La rete verso Telegram, uguale per tutti i bot (v8.29.0, Luca 15/12: «se gestiamo al meglio gli httpx error e i
timeout sarebbe top», dopo un httpx.ConnectError che ha fatto perdere un'immagine di /admin_giocate).

- `costruttore(token)`: l'ApplicationBuilder di ogni bot, con `richiesta()` per le chiamate normali e una per
  getUpdates. Il trasporto httpx riprova da solo (fino a TENTATIVI_CONNESSIONE volte, con attesa crescente) gli errori
  di **connessione** (ConnectError, ConnectTimeout): lì la richiesta non è mai partita, quindi riprovare non manda mai
  due volte lo stesso messaggio. Tempi più larghi di quelli di PTB (5 secondi), le foto fino a 60.
- `con_riprova(fare)`: per gli invii che contano (le immagini): riprova dopo un RetryAfter di Telegram (troppi
  messaggi, aspetta quanto dice lui, al massimo ATTESA_MASSIMA) e dopo un errore di connessione rimasto anche dopo i
  tentativi del trasporto. Mai dopo un timeout di lettura o un errore dopo l'invio: il messaggio potrebbe essere
  arrivato, e riprovare lo doppierebbe. `fare` è una funzione senza argomenti che rifà tutto (anche il file da
  mandare, che dopo un tentativo è già letto).
- v9.0.0: la richiesta è una `RichiestaCatturabile` (shared/cattura_telegram.py): fuori dalla dashboard è identica a
  HTTPXRequest; quando la dashboard esegue un comando, le risposte a chi agisce tornano a lei invece che a Telegram.
"""
import asyncio
import logging

import httpx
from telegram.error import BadRequest, NetworkError, RetryAfter, TimedOut
from telegram.request import HTTPXRequest

from shared.cattura_telegram import RichiestaCatturabile

logger = logging.getLogger(__name__)

TENTATIVI_CONNESSIONE = 3        # nel trasporto httpx, solo errori di connessione
TEMPI = {"connect_timeout": 10.0, "read_timeout": 20.0, "write_timeout": 20.0, "pool_timeout": 10.0,
         "media_write_timeout": 60.0}
ATTESA_MASSIMA = 60.0            # un RetryAfter più lungo non si aspetta: errore a chi chiama


def richiesta(connessioni: int = 256, **tempi) -> HTTPXRequest:
    t = {**TEMPI, **tempi}
    trasporto = httpx.AsyncHTTPTransport(retries=TENTATIVI_CONNESSIONE, limits=httpx.Limits(max_connections=connessioni))
    return RichiestaCatturabile(connection_pool_size=connessioni, httpx_kwargs={"transport": trasporto}, **t)


def costruttore(token: str):
    from telegram.ext import ApplicationBuilder
    return ApplicationBuilder().token(token).request(richiesta()).get_updates_request(richiesta(connessioni=1))


def di_connessione(err: Exception) -> bool:
    """Un errore in cui la richiesta non è partita: si può riprovare senza doppioni."""
    if isinstance(err, BadRequest) or not isinstance(err, NetworkError):
        return False
    t = str(err)
    return "ConnectError" in t or "ConnectTimeout" in t or "Pool timeout" in t


def _secondi(err: RetryAfter) -> float:
    ra = err.retry_after
    return ra.total_seconds() if hasattr(ra, "total_seconds") else float(ra)


async def con_riprova(fare, tentativi: int = 3, nome: str = ""):
    """await fare(), riprovando come detto sopra; l'ultimo errore passa a chi chiama."""
    for i in range(tentativi):
        try:
            return await fare()
        except RetryAfter as err:
            attesa = _secondi(err) + 0.5
            if i == tentativi - 1 or attesa > ATTESA_MASSIMA:
                raise
        except (NetworkError, TimedOut) as err:
            if i == tentativi - 1 or not di_connessione(err):
                raise
            attesa = 2.0 * (i + 1)
        logger.info("Telegram %s: riprovo tra %.0f s (tentativo %s di %s)", nome, attesa, i + 2, tentativi)
        await asyncio.sleep(attesa)
