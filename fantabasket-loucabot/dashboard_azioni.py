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
    return {"giornate": giornate,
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
    if _live_cache.get("t") and ora_ - _live_cache["t"] < 30:
        return _live_cache["d"]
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
    _live_cache.update(t=ora_, d=d)
    return d


AZIONI = {"giornata.calcolo": giornata_calcolo, "lega.classifica": lega_classifica, "live.giornata": live_giornata}
