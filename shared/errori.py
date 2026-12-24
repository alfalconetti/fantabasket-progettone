"""
Gli errori lasciati andare, ma non più in silenzio (v9.4.17, dalla review tecnica del 24/12).

Molti «except Exception: pass» sono voluti: un messaggio già cancellato, un bottone già tolto, un admin che non ha
mai scritto al bot. Altri stanno in mezzo a un calcolo, e lì un errore vero spariva senza traccia. Con

    except Exception:
        ingoiato()

il bot va avanti come prima, ma nel log resta una riga: dove (file:riga) e quale eccezione. Sui passaggi di
Telegram il livello è INFO (sono quasi sempre normali); con dato=True, per i calcoli, è WARNING.

Non usarlo dentro un handler di logging (ricorsione) né per chiudere connessioni: lì resta pass.
"""
from __future__ import annotations

import logging
import sys

_log = logging.getLogger("ingoiato")


def ingoiato(dato: bool = False) -> None:
    tipo, err, _ = sys.exc_info()
    if err is None:
        return
    f = sys._getframe(1)
    dove = f"{'/'.join(f.f_code.co_filename.split('/')[-2:])}:{f.f_lineno}"
    _log.log(logging.WARNING if dato else logging.INFO, "lasciato andare in %s (%s): %s: %s",
             dove, f.f_code.co_name, tipo.__name__, str(err)[:200])
