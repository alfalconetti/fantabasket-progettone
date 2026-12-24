"""
Le azioni della dashboard su loucabot (v195→v196, progettone v9.1.0, shared/ponte_dashboard.py): dati per le pagine
grafiche, calcolati con le funzioni del bot. Niente qui scrive: tabellini, status, congelamento, calcolo e convalida
passano dai comandi e dai bottoni di loucabot.

  giornata.calcolo   una giornata (di default l'ultima iniziata): le notti con partite, tabellini mancanti e
                     congelamento; lo stato della giornata; la proposta di calcolo (versione, risultati, avvisi) e la
                     convalida
  lega.classifica    la classifica (vittorie, sconfitte, media dei punti fatti), per la colonna della Cap e roster
"""
import json
from datetime import date

import config
import db
import nba


def _nomi() -> dict:
    return {t["id"]: t["nome"] for t in config.squadre()}


def _giornata(s: str, numero) -> dict | None:
    if numero:
        return db.giornata(s, int(numero))
    oggi = nba.oggi_et()
    iniziate = [g for g in db.giornate(s) if g["dal"] <= oggi]
    if not iniziate:
        return None
    da_convalidare = [g for g in iniziate if not _convalidata(s, g["numero"])]
    return (da_convalidare or iniziate)[-1]


def _convalidata(s: str, n: int) -> bool:
    r = db.q("SELECT stato FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (s, n), one=True)
    return bool(r and r["stato"] == "convalidata")


def giornata_calcolo(dati: dict, utente: dict) -> dict:
    import congelamento as CG
    s = config.stagione()
    g = _giornata(s, dati.get("numero"))
    if not g:
        return {"giornata": None}
    oggi = nba.oggi_et()
    nomi = _nomi()
    notti = []
    for d in CG.notti(g):
        partite = db.partite_nba(d, d)
        senza = db.partite_senza_tabellino(fino=d, dal=d) if d < oggi else []
        notti.append({"data": d.isoformat(), "partite": len(partite),
                      "finite": sum(1 for p in partite if p.get("stato") == "STATUS_FINAL"),
                      "senza_tabellino": len(senza), "futura": d > oggi, "in_corso": d == oggi,
                      "congelata": d < oggi and CG.notte_congelata(d, s),
                      "fine_controllo": CG.fine_notte(d).isoformat()})
    stato = (CG.stati(s).get(g["numero"]) or {})
    c = db.q("SELECT * FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (s, g["numero"]), one=True)
    calcolo = None
    if c:
        ris = c["risultati"] if not isinstance(c["risultati"], str) else json.loads(c["risultati"])
        avv = c.get("avvisi")
        avv = json.loads(avv) if isinstance(avv, str) else (avv or [])
        calcolo = {"stato": c["stato"], "versione": c["versione"], "calcolato": c["calcolato"].isoformat(),
                   "convalidato": c["convalidato"].isoformat() if c.get("convalidato") else None,
                   "avvisi": avv if isinstance(avv, list) else [str(avv)],
                   "risultati": [{**r, "casa_nome": nomi.get(r["casa"], r["casa"]),
                                  "trasferta_nome": nomi.get(r["trasferta"], r["trasferta"])} for r in ris]}
    partite_fanta = [{"casa": p["casa"], "trasferta": p["trasferta"], "casa_nome": nomi.get(p["casa"], p["casa"]),
                      "trasferta_nome": nomi.get(p["trasferta"], p["trasferta"])} for p in db.partite_giornata(s, g["numero"])]
    return {"giornata": {"numero": g["numero"], "dal": g["dal"].isoformat(), "al": g["al"].isoformat()},
            "stato": stato.get("stato"), "a_mano": bool(stato.get("a_mano")), "notti": notti,
            "calcolo": calcolo, "partite": partite_fanta, "oggi": oggi.isoformat() if isinstance(oggi, date) else str(oggi)}


def lega_classifica(dati: dict, utente: dict) -> dict:
    import classifica
    righe, giornate = classifica.calcola(config.stagione())
    try:                                               # v9.4.15: la conference di ogni squadra (config/divisions.json)
        conf = classifica.conference()
    except Exception:
        conf = {}
    return {"giornate": giornate, "conference": conf if len(set(conf.values())) >= 2 else {},
            "squadre": [{"id": r["team"], "pos": r["pos"], "g": r["g"], "w": r["w"], "l": r["l"],
                         "media": round(r["media"], 2), "pf": r["pf"], "ps": r["ps"]} for r in righe]}


_live_cache: dict = {}


def live_giornata(dati: dict, utente: dict) -> dict:
    """v9.4.0: il live della giornata in corso, coi dati dell'immagine di /live (live.dati_immagine: punti, chi è in
    campo, chi deve giocare, la banda delle partite NBA). Al posto dei file dei loghi, l'id della squadra (le immagini
    le dà la mini app). Tenuto 30 secondi: lo chiedono tutti quelli che aprono la Home."""
    import time
    from datetime import datetime, timezone
    import live as LV
    ora_ = time.monotonic()
    team = dati.get("team_id")
    if _live_cache.get("t") and ora_ - _live_cache["t"] < 30:
        return {**_live_cache["d"], "miei": (_live_cache.get("miei") or {}).get(team) or []}
    s = config.stagione()
    adesso = datetime.now(timezone.utc)
    att = LV.giornate_attive(s, adesso)
    if not att:
        d = {"in_corso": False}
    else:
        g = att[-1]
        c = LV.calcolo(s, g["numero"])
        d = LV.dati_immagine(c, adesso)
        for p, r in zip(d["partite"], c["risultati"]):
            for lato, t in (("casa", r["casa"]), ("tras", r["trasferta"])):
                p[lato]["id"] = t
                p[lato].pop("logo", None)
        for b in d.get("nba") or []:
            for lato in ("casa", "tras"):
                (b.get(lato) or {}).pop("logo", None)
        d = {"in_corso": True, "numero": g["numero"], **d}
        # v9.4.5: per ogni squadra i suoi titolari, giocatore per giocatore (punti, come, in campo / finito / da giocare)
        partite = LV.db.partite_nba(g["dal"], g["al"])
        miei = {}
        for r in c["risultati"]:
            for lato, t in (("sc", r["casa"]), ("st", r["trasferta"])):
                miei[t] = [_titolare(c, x, partite) for x in (r.get(lato) or {}).get("titolari") or []]
        _live_cache["miei"] = miei
    _live_cache.update(t=ora_, d=d)
    return {**d, "miei": (_live_cache.get("miei") or {}).get(team) or []}


def _titolare(c: dict, x: dict, partite: list[dict]) -> dict:
    import live as LV
    a = x.get("atleta")
    p = (c["punti"].get(a) or {}) if a else {}
    sq = p.get("squadra")
    sue = [q for q in partite if sq and sq in (q["casa"], q["trasferta"])]
    if p.get("come") == "media":
        stato = "a media"
    elif any(q["stato"] not in LV.FINITE and q["stato"] not in LV.NON_INIZIATE for q in sue):
        stato = "in campo"
    elif sue and not any(q["stato"] not in LV.FINITE for q in sue):
        stato = "finito"
    elif sue:
        stato = "da giocare"
    else:
        stato = "non gioca"
    return {"nome": x.get("nome") or x.get("giocatore") or "?", "ruolo": x.get("ruolo"), "atleta": a,
            "punti": round(float(p.get("fp") or 0), 1), "stato": stato, "nba": sq}


_partita_cache: dict = {}


def live_partita(dati: dict, utente: dict) -> dict:
    """v9.4.13 (Luca 23/12: «il tuo live nella home deve avere il dettaglio nelle notti che compongono la giornata,
    analogo a partita»): i dati di /partita (partita.dati: righe per giocatore, una casella per notte, punti effettivi,
    panchina, supplementari, note) della partita di quella squadra nella giornata in corso. Al posto dei file di foto e
    loghi gli id (le immagini le dà la mini app). Tenuto 30 secondi per partita."""
    import time
    from datetime import datetime, timezone
    import live as LV
    import partita as PA
    team = dati.get("team_id")
    s = config.stagione()
    adesso = datetime.now(timezone.utc)
    att = LV.giornate_attive(s, adesso)
    if not att or not team:
        return {"in_corso": False}
    g = att[-1]
    c = LV.calcolo(s, g["numero"])
    r = next((x for x in c["risultati"] if team in (x["casa"], x["trasferta"])), None)
    if not r:
        return {"in_corso": False}
    chiave = (g["numero"], r["casa"], r["trasferta"])
    if _partita_cache.get(chiave) and time.monotonic() - _partita_cache[chiave][0] < 30:
        return {**_partita_cache[chiave][1], "mia": team}
    d = PA.dati(s, g["numero"], r["casa"], r["trasferta"], adesso)
    for sq in d["squadre"]:
        sq.pop("logo", None)
        for riga in sq["righe"]:
            riga.pop("foto", None)
        for t in sq.get("tribuna") or []:
            if isinstance(t, dict):
                t.pop("foto", None)
    from shared import regole as RG
    # v9.4.17: le regole della partita per il simulatore (scarto per vincere, panchinari nei supplementari)
    out = {"in_corso": True, "numero": g["numero"], **d,
           "regole": {"scarto": RG.scarto_minimo(), "panchina": RG.giocatori_panchina()}}
    _partita_cache[chiave] = (time.monotonic(), out)
    return {**out, "mia": team}


AZIONI = {"giornata.calcolo": giornata_calcolo, "live.partita": live_partita, "lega.classifica": lega_classifica, "live.giornata": live_giornata}
