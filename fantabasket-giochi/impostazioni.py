"""
Le impostazioni dei giochi, **tutte** (v8.0.0 le soglie di Higher or lower; v8.3.0 tutto, Luca 06/12: «voglio full
configurabile», «Dev imposta non scrive sul JSON? Io quello intendevo»). Un posto solo: il file
`config/giochi/giochi.json` sul server (cartella montata in scrittura solo per questo bot; GIOCHI_CONFIG_PATH per un
altro percorso), che non sta nel repo né negli zip: `{"player.tentativi": 3, "sfide.secondi": 60, …}`; esempio con
tutte le chiavi in giochi.json.esempio. Le chiavi che mancano hanno il valore di partenza qui sotto (DEFAULT).
- Si cambia a mano (vale entro 5 secondi) o dal bot: /dev_giochi_imposta CHIAVE VALORE **scrive nel file** (tiene
  il resto e le chiavi «_…», file temporaneo e poi sostituzione, il file resta del proprietario della cartella);
  «default» toglie la chiave. Se il file non si legge il bot non lo sovrascrive.
- Un valore sbagliato scritto a mano si ignora (un avviso nel log). Ogni cambio svuota le cache dei giochi.
- I valori salvati nel database dalle versioni di prima (tabella giochi_impostazioni) passano nel file all'avvio
  (migra_dal_database) e la tabella si svuota.
"""
import json
import logging
import os
import tempfile
import time

import db

logger = logging.getLogger(__name__)

# Indovina il /player: i campi della card che si scoprono (giochi/player.typ), da mettere tutti in player.sequenza
CAMPI = ("min", "pts", "reb", "ast", "resto", "storico", "u5", "ultime", "fm", "mp", "eta", "contratto", "nba", "fanta")
# v8.5.0 (Luca, 07/12: 13 indizi «troppo difficile, noioso»): 8 step, i campi accorpati
SEQUENZA = [["Minuti e punti", ["min", "pts"]], ["Rimbalzi e assist", ["reb", "ast"]],
            ["Il resto delle 9 categorie", ["resto"]], ["Stagione scorsa, carriera e ultime 5", ["storico", "u5", "ultime"]],
            ["Fantamedia, migliore e peggiore", ["fm", "mp"]], ["Età, posizioni e contratto", ["eta", "contratto"]],
            ["Squadra NBA", ["nba"]], ["Squadra del fantabasket", ["fanta"]]]

# chiave: (valore di partenza, tipo, descrizione)
DEFAULT = {
    "hol.attuale.soglia_partite": (0.2, "frazione", "Higher or lower, attuale: frazione delle partite della sua squadra NBA "
                                                    "che un giocatore deve aver giocato quest'anno (0.2 = 20%)"),
    "hol.storica.soglia_partite": (0.2, "frazione", "Higher or lower, storica: frazione delle partite di quella stagione "
                                                    "perché la stagione conti (classifica dell'anno e picco)"),
    "hol.storica.min_stagioni": (2, "intero1", "Higher or lower, storica: quante stagioni nella top N servono per entrare"),
    "hol.storica.fasce": ([[2005, 30], [2015, 50], [2020, 100], [9999, 150]], "fasce",
                          "Higher or lower, storica: [ultima stagione della fascia (anno di fine), top N]: fino al "
                          "2004-05 top 30, poi fino al 2014-15 top 50, fino al 2019-20 top 100, dopo top 150"),
    "hol.prime.stagioni": (6, "intero1", "Higher or lower, prime (v8.10.0): quante stagioni consecutive fanno il prime"),
    "hol.prime.min_carriera": (10, "intero1", "Higher or lower, prime: quante stagioni in carriera servono per entrare"),
    "hol.anno.top": (80, "intero1", "Higher or lower, media di un anno (v8.10.0): i primi N della stagione per fantamedia "
                                    "(con almeno hol.storica.soglia_partite delle partite)"),
    "hol.anno.min_giocatori": (40, "intero1", "Higher or lower, media di un anno: le stagioni con almeno tanti giocatori "
                                              "si possono scegliere"),
    "hol.visti": (40, "intero0", "Higher or lower: quanti giocatori già usciti non tornano nella stessa partita"),
    "hol.gruppo_inattiva": (120, "secondi", "Higher or lower nel gruppo (una partita alla volta): dopo quanti secondi "
                                            "senza mosse una partita da solo non blocca più gli altri (e si chiude)"),
    "hol.pausa_max": (86400, "secondi", "Higher or lower nel gruppo: quanto può restare in pausa una partita (⏸️, v8.5.0) "
                                        "prima di chiudersi (86400 = 24 ore)"),
    "giochi.tempo_max_mossa": (120, "secondi", "/stats_giochi, tempo giocato: quanto conta al massimo l'intervallo tra una "
                                               "mossa e l'altra (fermo su una domanda senza pausa non è tempo di gioco)"),
    "gruppo.cooldown": (4, "secondi0", "Nei gruppi: secondi minimi tra un aggiornamento e l'altro delle card (limite di "
                                       "Telegram, circa 20 al minuto per gruppo); 0 = nessun limite"),
    "sfide.secondi": (60, "secondi", "1 contro 1 di Higher or lower: secondi per rispondere a ogni round"),
    "sfide.conto_ogni": (10, "secondi", "1 contro 1: ogni quanti secondi si aggiorna il conto alla rovescia"),
    "sfide.lobby": (600, "secondi", "1 contro 1 (tutti i giochi): secondi per accettare una sfida aperta, poi scade"),
    "sfide.pausa": (4, "secondi0", "1 contro 1 di Higher or lower: secondi con la risposta in vista prima del round dopo"),
    "player.sequenza": (SEQUENZA, "sequenza",
                        "Indovina il /player: gli step, ognuno [nome, [campi]]; i campi (" + ", ".join(CAMPI) + ") tutti, una "
                        "volta sola. Se cambi il numero degli step cambia anche player.punti e player.indizi_secondi"),
    "player.indizi_secondi": ([6, 6, 8, 12, 10, 10, 10, 10], "lista_secondi",
                              "Indovina il /player: secondi dopo ogni step prima del successivo (l'ultimo: prima del tempo "
                              "finito), uno per step di player.sequenza"),
    "player.punti": ([30, 24, 18, 13, 9, 6, 3, 1], "lista_punti",
                     "Indovina il /player: punti se indovini al 1°, 2°, … step, uno per step di player.sequenza"),
    "player.soglia_facile": (22, "numero0", "Indovina il /player, livello facile: fantamedia minima dei giocatori"),
    "player.soglia_medio": (17, "numero0", "Indovina il /player, livello medio: fantamedia minima dei giocatori"),
    "player.soglia_difficile": (12, "numero0", "Indovina il /player, livello difficile: fantamedia minima (impossibile: "
                                               "tutti, sempre col 20% delle partite)"),
    "player.fuzzy": ([[5, 1], [7, 2], [9, 3]], "fuzzy", "Indovina il /player, errori di battitura: [da quante lettere, "
                                                        "errori ammessi] (lettere sbagliate, mancanti, in più o scambiate, "
                                                        "anche sul suono); sotto le 4 lettere solo parole esatte"),
    "player.fuzzy_somiglianza": (0.75, "soglia01", "Indovina il /player: somiglianza di difflib (0-1) che basta per una "
                                                   "parola da 5 lettere; 0 = regola spenta"),
    "player.fuzzy_inizio": (5, "intero0", "Indovina il /player: da quante lettere vale l'inizio di una parola del nome "
                                          "(«Dosun» → Dosunmu); 0 = regola spenta"),
    "player.fuzzy_suono": (True, "si_no", "Indovina il /player: confronta anche il suono (k/c, y/j/i, w/v, ph/f, z/x/s, "
                                          "doppie): «Yokic» = Jokic"),
    "player.tentativi": (3, "intero1", "Indovina il /player: tentativi per ogni giocatore"),
    "player.giocatori": (3, "intero1", "Indovina il /player: giocatori (card) in una partita da solo; punti = la somma"),
    "player.pausa": (5, "secondi0", "Indovina il /player: secondi tra la soluzione di un giocatore e la card del successivo"),
    "player.visti": (40, "intero0", "Indovina il /player: i giocatori delle ultime N card del GM non tornano"),
    "player.sfida.meglio_di": (3, "dispari", "Indovina il /player, 1 contro 1: al meglio di quanti giocatori (di partenza)"),
    "player.sfida.scelte": ([1, 3, 5], "lista_dispari", "Indovina il /player, 1 contro 1: le scelte di «al meglio di» per "
                                                        "chi lancia la sfida"),
    "player.sfida.tentativi": (3, "intero1", "Indovina il /player, 1 contro 1: tentativi a testa per ogni giocatore"),
}
# v8.13.0: i numeri delle Fantaschedine (li legge anche loucabot, in sola lettura)
from shared.schedine_regole import DEFAULT as _SCHEDINE  # noqa: E402
DEFAULT.update(_SCHEDINE)
_svuota = []
_CACHE = {"t": 0.0, "json": {}}
TTL = 5.0


class Errore(Exception):
    pass


def alla_modifica(f) -> None:
    """Una funzione da chiamare quando un'impostazione cambia (le cache dei giochi)."""
    _svuota.append(f)


def percorso_json() -> str:
    p = os.environ.get("GIOCHI_CONFIG_PATH")
    if p:
        return p
    return os.path.join(os.path.dirname(os.environ.get("GLOBALS_PATH", "/config/globals.json")), "giochi", "giochi.json")


_AVVISATO: set = set()


def _avvisa(chiave, testo: str) -> None:
    """Un avviso sul file una volta sola per versione del file (si rilegge ogni 5 secondi)."""
    if chiave not in _AVVISATO:
        _AVVISATO.add(chiave)
        logger.warning(testo)


def _dal_json() -> dict:
    p = percorso_json()
    if not os.path.exists(p):
        return {}
    versione = (p, os.path.getmtime(p))
    try:
        with open(p, encoding="utf-8") as f:
            grezzo = json.load(f)
    except (OSError, ValueError) as err:
        _avvisa((versione, None), f"{p} non si legge: {err}")
        return {}
    out = {}
    for k, v in (grezzo or {}).items():
        if k.startswith("_"):                            # «_commento» e simili
            continue
        if k not in DEFAULT:
            _avvisa((versione, k), f"{p}: chiave sconosciuta {k} (ignorata)")
            continue
        try:
            out[k] = _valida(k, v)
        except Errore as err:
            _avvisa((versione, k), f"{p}: {k} non valida ({err}): ignorata")
    return out


def _carica(forza: bool = False) -> None:
    if forza or time.monotonic() - _CACHE["t"] > TTL:
        _CACHE.update(t=time.monotonic(), json=_dal_json())


def svuota() -> None:
    _CACHE["t"] = 0.0


def get(chiave: str):
    _carica()
    if chiave in _CACHE["json"]:
        return _CACHE["json"][chiave]
    return DEFAULT[chiave][0]


def da_dove(chiave: str) -> str:
    _carica()
    return "json" if chiave in _CACHE["json"] else "codice"


def tutte() -> list[tuple[str, object, str, str]]:
    """[(chiave, valore, da dove: json / codice, descrizione)]."""
    _carica(forza=True)
    return [(k, get(k), da_dove(k), d) for k, (_v, _t, d) in DEFAULT.items()]


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _serve(ok: bool, msg: str) -> None:
    if not ok:
        raise Errore(msg)


def _v_frazione(v, tipo):
    _serve(_num(v) and 0 < float(v) <= 1, "serve un numero tra 0 e 1 (0.2 = 20%)")
    return float(v)


def _v_intero(v, tipo):
    minimo = 1 if tipo == "intero1" else 0
    _serve(_int(v) and v >= minimo, f"serve un intero da {minimo} in su")
    return v


def _v_secondi(v, tipo):
    _serve(_num(v) and v >= 0 and not (tipo == "secondi" and v == 0),
           "servono dei secondi " + ("maggiori di 0" if tipo == "secondi" else "da 0 in su"))
    return v


def _v_numero0(v, tipo):
    _serve(_num(v) and v >= 0, "serve un numero da 0 in su")
    return v


def _v_dispari(v, tipo):
    _serve(_int(v) and v >= 1 and v % 2 != 0, "serve un numero dispari (1, 3, 5…)")
    return v


def _v_lista_dispari(v, tipo):
    _serve(isinstance(v, list) and v and all(_int(x) and x >= 1 and x % 2 for x in v), "serve una lista di numeri dispari, es. [1,3,5]")
    return sorted(set(v))


def _v_lista_secondi(v, tipo):
    _serve(isinstance(v, list) and v and all(_num(x) and x > 0 for x in v),
           "serve una lista di secondi maggiori di 0, uno per step, es. [6,6,8,12,10,10,10,10]")
    return v


def _v_lista_punti(v, tipo):
    _serve(isinstance(v, list) and v and all(_int(x) and x >= 0 for x in v),
           "serve una lista di punti interi da 0 in su, uno per step, es. [30,24,18,13,9,6,3,1]")
    return v


def _v_sequenza(v, tipo):
    _serve(isinstance(v, list) and v and all(isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and x[0].strip()
                                             and isinstance(x[1], list) and x[1] for x in v),
           'servono step [nome, [campi]], es. [["Minuti e punti", ["min", "pts"]], …]')
    campi = [c for x in v for c in x[1]]
    _serve(sorted(campi) == sorted(CAMPI), "i campi vanno messi tutti, una volta sola: " + ", ".join(CAMPI))
    return v


def _v_soglia01(v, tipo):
    _serve(_num(v) and 0 <= v <= 1, "serve un numero tra 0 e 1 (0 = spenta)")
    return float(v)


def _v_si_no(v, tipo):
    _serve(isinstance(v, bool), "serve true o false")
    return v


def _v_fuzzy(v, tipo):
    _serve(isinstance(v, list) and all(isinstance(x, list) and len(x) == 2 and _int(x[0]) and x[0] >= 1
                                       and _int(x[1]) and x[1] >= 0 for x in v),
           "servono coppie [da quante lettere, errori ammessi], es. [[5,1],[7,2],[10,3]]")
    return sorted(v)


def _v_fasce(v, tipo):
    _serve(isinstance(v, list) and v and all(isinstance(x, list) and len(x) == 2 and all(_int(y) for y in x) and x[1] > 0 for x in v),
           "servono coppie [ultima stagione, top N], es. [[2005,30],[2015,50],[9999,150]]")
    anni = [x[0] for x in v]
    _serve(anni == sorted(anni) and len(set(anni)) == len(anni), "le fasce vanno in ordine di anno, senza ripetere")
    return v


# v9.4.20: un controllo per tipo (prima un'unica funzione con tutti i casi in fila)
_VALIDATORI = {"frazione": _v_frazione, "intero1": _v_intero, "intero0": _v_intero, "secondi": _v_secondi,
               "secondi0": _v_secondi, "numero0": _v_numero0, "dispari": _v_dispari, "lista_dispari": _v_lista_dispari,
               "lista_secondi": _v_lista_secondi, "lista_punti": _v_lista_punti, "sequenza": _v_sequenza,
               "soglia01": _v_soglia01, "si_no": _v_si_no, "fuzzy": _v_fuzzy, "fasce": _v_fasce}


def _valida(chiave: str, v):
    tipo = DEFAULT[chiave][1]
    f = _VALIDATORI.get(tipo)
    return f(v, tipo) if f else v


def _leggi_grezzo() -> dict:
    """Il file com'è (anche le chiavi «_…» e quelle sbagliate), per riscriverlo senza perdere niente."""
    p = percorso_json()
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            v = json.load(f)
    except (OSError, ValueError) as err:
        raise Errore(f"{p} non si legge ({err}): sistemalo a mano, non lo sovrascrivo")
    if not isinstance(v, dict):
        raise Errore(f"{p} non è un oggetto JSON {{…}}: sistemalo a mano, non lo sovrascrivo")
    return v


def _scrivi(dati: dict) -> None:
    """Scrive il file: temporaneo nella stessa cartella e poi sostituzione (mai a metà); il file resta del
    proprietario della cartella (il bot gira da root, tu lo modifichi a mano col tuo utente)."""
    p = percorso_json()
    cartella = os.path.dirname(p) or "."
    try:
        os.makedirs(cartella, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".giochi-", suffix=".json", dir=cartella)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dati, f, ensure_ascii=False, indent=2)
            f.write("\n")
        st = os.stat(cartella)
        try:
            os.chown(tmp, st.st_uid, st.st_gid)
        except OSError:
            pass
        os.chmod(tmp, 0o644)
        os.replace(tmp, p)
    except OSError as err:
        raise Errore(f"non riesco a scrivere {p} ({err}): la cartella è montata in sola lettura?")


def imposta(chiave: str, testo: str, uid: int | None) -> object:
    """Scrive il valore nel file (JSON: 0.25, 3, [8,8,…], [[2005,30],…]); «default» toglie la chiave dal file (si
    torna al valore di partenza). → il valore in vigore."""
    if chiave not in DEFAULT:
        raise Errore(f"chiave sconosciuta: {chiave}")
    dati = _leggi_grezzo()
    if testo.strip().lower() in ("default", "predefinito"):
        dati.pop(chiave, None)
    else:
        try:
            v = json.loads(testo.replace(",", ".") if DEFAULT[chiave][1] == "frazione" else testo)
        except ValueError:
            raise Errore("il valore non si legge (es. 0.25, 3, [8,8,8], [[2005,30],[9999,150]])")
        dati[chiave] = _valida(chiave, v)
    _scrivi(dati)
    logger.info("Impostazione %s = %s (dal bot, uid %s)", chiave, dati.get(chiave, "default"), uid)
    _carica(forza=True)
    for f in _svuota:
        f()
    return get(chiave)


def migra_dal_database() -> list[str]:
    """All'avvio (v8.3.0): i valori cambiati col bot nelle versioni di prima (tabella giochi_impostazioni) passano nel
    file, se lì la chiave non c'è già; poi la tabella si svuota. → le chiavi spostate."""
    try:
        righe = db.q("SELECT chiave, valore FROM giochi_impostazioni", many=True) or []
    except Exception as err:
        logger.warning("Impostazioni nel database non lette: %s", err)
        return []
    if not righe:
        return []
    dati = _leggi_grezzo()
    spostate = []
    for r in righe:
        if r["chiave"] in DEFAULT and r["chiave"] not in dati:
            try:
                dati[r["chiave"]] = _valida(r["chiave"], r["valore"])
                spostate.append(r["chiave"])
            except Errore:
                pass
    if spostate:
        _scrivi(dati)
    db.q("DELETE FROM giochi_impostazioni")
    _carica(forza=True)
    return spostate
