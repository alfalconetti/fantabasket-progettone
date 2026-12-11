"""
Fantaschedine (v8.13.0): i numeri del gioco, in comune tra loucabot (che fa le quote) e QF Games (che tiene le
schedine). Stanno nel file delle impostazioni dei giochi, `config/giochi/giochi.json` (lo scrive /dev_giochi_imposta
di QF Games; loucabot lo legge in sola lettura), con le chiavi «schedine.*»; quelle che mancano hanno il valore qui
sotto. Si rileggono al più ogni 30 secondi.
"""
import json
import os
import time



def percorso() -> str:
    """Come impostazioni.percorso_json di QF Games: GIOCHI_CONFIG_PATH, se no giochi/giochi.json accanto a globals.json."""
    return os.environ.get("GIOCHI_CONFIG_PATH") or os.path.join(
        os.path.dirname(os.environ.get("GLOBALS_PATH", "/config/globals.json")), "giochi", "giochi.json")

# chiave: (valore di partenza, tipo per impostazioni.py di QF Games, descrizione)
DEFAULT = {
    "schedine.margine_partite": (0.10, "frazione", "Fantaschedine: parte della vincita netta giusta che tiene il banco "
                                                    "sulle partite (0.10: al 50/50 quota 1,90, al 94% 1,06)"),
    "schedine.margine_giocatori": (0.18, "frazione", "Fantaschedine: parte della vincita netta giusta che tiene il banco "
                                                     "sull'over/under dei giocatori (0.18: al 50/50 quota 1,82)"),
    "schedine.giocatori_per_quintetto": (3, "intero1", "Fantaschedine: quanti titolari di ogni quintetto (i migliori per "
                                                       "fantapunti attesi, che giocano quella notte) hanno l'over/under"),
    "schedine.meta_vita": (12, "intero1", "Fantaschedine: metà vita (in partite) dei pesi del centro dei giocatori: la "
                                          "partita di N partite fa vale la metà dell'ultima"),
    "schedine.max_eventi": (8, "intero1", "Fantaschedine: eventi al massimo in una schedina"),
    "schedine.max_puntata": (50, "intero1", "Fantaschedine: puntata massima di una schedina (fantasoldi), se il "
                                            "saldo è piccolo"),
    "toto.costo": (5, "intero1", "Totofantabasket: quanto costa una colonna (fantasoldi)"),
    "toto.max_colonne": (10, "intero1", "Totofantabasket: quante colonne a testa per giornata"),
    "toto.jackpot_fisso": (50, "intero0", "Totofantabasket: fantasoldi che il bot aggiunge ogni giornata al premio del 12 "
                                          "(oltre a quello che si gioca; se nessuno fa 12, passano avanti col resto)"),
    "toto.parte_12": (0.50, "frazione", "Totofantabasket: parte del montepremi a chi fa 12"),
    "toto.parte_11": (0.30, "frazione", "Totofantabasket: parte del montepremi a chi fa 11"),
    "toto.parte_10": (0.20, "frazione", "Totofantabasket: parte del montepremi a chi fa 10"),
    "schedine.max_puntata_saldo": (0.25, "frazione", "Fantaschedine: oltre max_puntata si può puntare fino a questa parte "
                                                     "del proprio saldo (0.25: con 400 fino a 100)"),
    "schedine.ricarica": (100, "intero1", "Fantaschedine: fantasoldi a inizio regular season e ogni 1° del mese"),
    "schedine.annulla_minuti": (5, "intero0", "Fantaschedine: minuti per annullare una schedina appena giocata"),
    "schedine.max_giocatori_partita": (2, "intero1", "Fantaschedine: giocatori della stessa partita fanta in una schedina"),
    "schedine.max_giocatori_nba": (1, "intero1", "Fantaschedine: giocatori della stessa partita NBA in una schedina"),
}

_CACHE = {"t": 0.0, "v": {}}


def _file() -> dict:
    if time.time() - _CACHE["t"] > 30:
        try:
            with open(percorso(), encoding="utf-8") as f:
                _CACHE["v"] = json.load(f)
        except (OSError, ValueError):
            _CACHE["v"] = {}
        _CACHE["t"] = time.time()
    return _CACHE["v"]


def valore(chiave: str):
    """Il valore del file se è del tipo giusto (numero), se no quello di partenza."""
    base = DEFAULT[chiave][0]
    v = _file().get(chiave)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return base
    return type(base)(v)


def ricarica_cache() -> None:
    _CACHE["t"] = 0.0
