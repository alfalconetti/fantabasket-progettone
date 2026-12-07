"""Gli ID delle partite e delle sfide (v8.6.0, Luca 07/12): una lettera per gioco e il numero, che conta per gioco
(colonna numero, data da un trigger in db.migra). H-12 Higher or lower da solo, I-5 Indovina il /player da solo;
le sfide con la S davanti e la loro numerazione: SH-3, SI-2."""
import re

LETTERE = {"hol": "H", "player": "I"}
GIOCO_DI = {v: k for k, v in LETTERE.items()}
_RE = re.compile(r"^(S?)([A-Z])-?(\d+)$")


def codice(gioco: str, tipo: str, numero) -> str:
    """tipo «partita» o «sfida»."""
    if numero is None:
        return ""
    return f"{'S' if tipo == 'sfida' else ''}{LETTERE.get(gioco, '?')}-{int(numero)}"


def di_partita(p: dict) -> str:
    return codice(p["gioco"], "partita", p.get("numero"))


def di_sfida(s: dict) -> str:
    return codice(s["gioco"], "sfida", s.get("numero"))


def leggi(testo: str) -> tuple[str, str, int] | None:
    """«H-12», «sh12», «SI-2» → (gioco, tipo, numero) o None."""
    m = _RE.match((testo or "").strip().upper())
    if not m or m.group(2) not in GIOCO_DI:
        return None
    return GIOCO_DI[m.group(2)], "sfida" if m.group(1) else "partita", int(m.group(3))
