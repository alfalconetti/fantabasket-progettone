"""
Le soglie dei giochi (v8.0.0, Luca 06/12: «falle tutte settabili», «anche dal bot solo per il Dev»). I valori di
partenza sono qui; quelli cambiati dal dev con /dev_giochi_imposta stanno in giochi_impostazioni e vincono. Ogni
cambio svuota le cache dei giochi (i giocatori in gioco si ricalcolano).
"""
import json
import logging

import db

logger = logging.getLogger(__name__)

# chiave: (valore di partenza, descrizione)
DEFAULT = {
    "hol.attuale.soglia_partite": (0.2, "Higher or lower, attuale: frazione delle partite della sua squadra NBA che un "
                                        "giocatore deve aver giocato quest'anno (0.2 = 20%)"),
    "hol.storica.soglia_partite": (0.2, "Higher or lower, storica: frazione delle partite di quella stagione perché la "
                                        "stagione conti (classifica dell'anno e picco)"),
    "hol.storica.min_stagioni": (2, "Higher or lower, storica: quante stagioni nella top N servono per entrare"),
    "hol.storica.fasce": ([[2005, 30], [2015, 50], [2020, 100], [9999, 150]],
                          "Higher or lower, storica: [ultima stagione della fascia (anno di fine), top N]: fino al "
                          "2004-05 top 30, poi fino al 2014-15 top 50, fino al 2019-20 top 100, dopo top 150"),
}
_svuota = []


def alla_modifica(f) -> None:
    """Una funzione da chiamare quando un'impostazione cambia (le cache dei giochi)."""
    _svuota.append(f)


def _salvate() -> dict:
    try:
        return {r["chiave"]: r["valore"] for r in db.q("SELECT chiave, valore FROM giochi_impostazioni", many=True) or []}
    except Exception as err:
        logger.warning("Impostazioni dei giochi non lette: %s", err)
        return {}


def get(chiave: str):
    s = _salvate()
    return s[chiave] if chiave in s else DEFAULT[chiave][0]


def tutte() -> list[tuple[str, object, bool, str]]:
    """[(chiave, valore, cambiata dal dev, descrizione)]."""
    s = _salvate()
    return [(k, s.get(k, v), k in s, d) for k, (v, d) in DEFAULT.items()]


class Errore(Exception):
    pass


def _valida(chiave: str, v):
    base = DEFAULT[chiave][0]
    if isinstance(base, float):
        if not isinstance(v, (int, float)) or not 0 < float(v) <= 1:
            raise Errore("serve un numero tra 0 e 1 (0.2 = 20%)")
        return float(v)
    if isinstance(base, int):
        if not isinstance(v, int) or v < 1:
            raise Errore("serve un intero da 1 in su")
        return v
    if chiave == "hol.storica.fasce":
        if (not isinstance(v, list) or not v or not all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, int) for y in x)
                                                        and x[1] > 0 for x in v)):
            raise Errore("servono coppie [ultima stagione, top N], es. [[2005,30],[2015,50],[9999,150]]")
        anni = [x[0] for x in v]
        if anni != sorted(anni) or len(set(anni)) != len(anni):
            raise Errore("le fasce vanno in ordine di anno, senza ripetere")
        return v
    return v


def imposta(chiave: str, testo: str, uid: int | None) -> object:
    """Salva il valore (JSON: 0.25, 3, [[2005,30],…]; «default» torna a quello di partenza)."""
    if chiave not in DEFAULT:
        raise Errore(f"chiave sconosciuta: {chiave}")
    if testo.strip().lower() in ("default", "predefinito"):
        db.q("DELETE FROM giochi_impostazioni WHERE chiave = %s", (chiave,))
        v = DEFAULT[chiave][0]
    else:
        try:
            v = json.loads(testo.replace(",", ".") if isinstance(DEFAULT[chiave][0], float) else testo)
        except ValueError:
            raise Errore("il valore non si legge (es. 0.25, 3, [[2005,30],[9999,150]])")
        v = _valida(chiave, v)
        db.q("""INSERT INTO giochi_impostazioni (chiave, valore, da) VALUES (%s, %s, %s)
                ON CONFLICT (chiave) DO UPDATE SET valore = EXCLUDED.valore, da = EXCLUDED.da, quando = NOW()""",
             (chiave, json.dumps(v), uid))
    for f in _svuota:
        f()
    return v
