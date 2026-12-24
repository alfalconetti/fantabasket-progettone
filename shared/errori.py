"""
Gli errori lasciati andare, ma non più in silenzio (v9.4.17, dalla review tecnica del 24/12).

Molti «except Exception: pass» sono voluti: un messaggio già cancellato, un bottone già tolto, un admin che non ha
mai scritto al bot. Altri stanno in mezzo a un calcolo, e lì un errore vero spariva senza traccia. Con

    except Exception:
        ingoiato()

il bot va avanti come prima, ma nel log resta una riga: dove (file:riga) e quale eccezione. Sui passaggi di
Telegram il livello è INFO (sono quasi sempre normali); con dato=True, per i calcoli, è WARNING.

Non usarlo dentro un handler di logging (ricorsione) né per chiudere connessioni: lì resta pass.

v9.4.18 (Luca 24/12: «ma dove mi arrivano?»): quelli con dato=True si contano anche in memoria, e una volta al giorno
(orari.riepilogo_ingoiati, 09:55) ogni bot manda sul suo canale log una riga sola, e solo se ce ne sono stati:

    🔇 loucabot · lasciati andare nelle ultime 24 ore: 3
    • loucabot/scenari.py:212 (stima) ×2 · KeyError

Si installa nel post_init: errori.installa(app, "loucabot", config.canale_log). Il conto riparte a ogni riavvio (il
dettaglio resta nel log di Docker). I passaggi di Telegram (INFO) non si contano: sono quasi sempre normali.
"""
from __future__ import annotations

import collections
import logging
import sys
import threading

_log = logging.getLogger("ingoiato")
_conto: collections.Counter = collections.Counter()      # (dove, funzione, tipo) → quante volte
_lock = threading.Lock()
MAX_RIGHE = 10


def ingoiato(dato: bool = False) -> None:
    tipo, err, _ = sys.exc_info()
    if err is None:
        return
    f = sys._getframe(1)
    dove = f"{'/'.join(f.f_code.co_filename.split('/')[-2:])}:{f.f_lineno}"
    _log.log(logging.WARNING if dato else logging.INFO, "lasciato andare in %s (%s): %s: %s",
             dove, f.f_code.co_name, tipo.__name__, str(err)[:200])
    if dato:
        with _lock:
            _conto[(dove, f.f_code.co_name, tipo.__name__)] += 1


def _prendi() -> collections.Counter:
    """Il conto fin qui, e si riparte da zero."""
    with _lock:
        voci = _conto.copy()
        _conto.clear()
    return voci


def _rimetti(voci: collections.Counter) -> None:
    with _lock:
        _conto.update(voci)


def testo(nome: str, voci: collections.Counter) -> str | None:
    """La riga giornaliera (HTML), o None se non c'è niente."""
    import html
    voci = voci.most_common()
    if not voci:
        return None
    righe = [f"🔇 <b>{html.escape(nome)}</b> · lasciati andare nelle ultime 24 ore: <b>{sum(n for _, n in voci)}</b>"]
    righe += [f"• <code>{html.escape(d)}</code> ({html.escape(fn)}) ×{n} · {html.escape(t)}" for (d, fn, t), n in voci[:MAX_RIGHE]]
    if len(voci) > MAX_RIGHE:
        righe.append(f"… e altri {len(voci) - MAX_RIGHE} punti (il dettaglio nel log: «lasciato andare»)")
    return "\n".join(righe)


def installa(app, nome: str, canale_log) -> None:
    """Il job della riga giornaliera. canale_log: una funzione che dà l'id del canale (si rilegge a ogni invio)."""
    from zoneinfo import ZoneInfo
    from shared import regole

    async def job(context):
        voci = _prendi()
        t, chat = testo(nome, voci), canale_log()
        if not t:
            return
        if not chat:
            _rimetti(voci)
            return
        try:
            await context.bot.send_message(chat_id=chat, text=t, parse_mode="HTML")
        except Exception as e:                     # il conto resta: ci riprova domani
            _rimetti(voci)
            _log.warning("riepilogo degli errori lasciati andare non mandato: %s", e)

    app.job_queue.run_daily(job, time=regole.orario("riepilogo_ingoiati").replace(tzinfo=ZoneInfo("Europe/Rome")),
                            name="riepilogo_ingoiati")
