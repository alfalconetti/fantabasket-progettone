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
    if dati.get("numero") not in (None, ""):
        return _partita_di(s, int(dati["numero"]), team)        # v9.4.21: dalle giornate della Home (convalidata, prossima)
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


def _senza_file(d: dict) -> dict:
    """Al posto dei file di foto e loghi gli id (le immagini le dà la mini app)."""
    for sq in d["squadre"]:
        sq.pop("logo", None)
        for riga in sq["righe"]:
            riga.pop("foto", None)
        for t in sq.get("tribuna") or []:
            if isinstance(t, dict):
                t.pop("foto", None)
    return d


def partita_ultima(dati: dict, utente: dict) -> dict:
    """v9.4.20 (Luca 24/12: «l'ultima partita calcolata deve restare nella home nella sezione la tua partita anche senza
    cliccare»): i dati di /partita della squadra nell'ultima giornata calcolata (o convalidata), per la Home della mini
    app quando non c'è il live. {"calcolata": False} se non ce n'è nessuna."""
    import time
    import partita as PA
    team = dati.get("team_id")
    if not team:
        return {"calcolata": False}
    s = config.stagione()
    for r in db.q("SELECT giornata FROM lega_calcoli WHERE stagione = %s ORDER BY giornata DESC", (s,), many=True) or []:
        p = db.partita_squadra(s, r["giornata"], team)
        if not p:
            continue
        chiave = ("ultima", r["giornata"], p["casa"], p["trasferta"])
        if _partita_cache.get(chiave) and time.monotonic() - _partita_cache[chiave][0] < 60:
            return {**_partita_cache[chiave][1], "mia": team}
        out = {"calcolata": True, "numero": r["giornata"], **_senza_file(PA.dati(s, r["giornata"], p["casa"], p["trasferta"]))}
        _partita_cache[chiave] = (time.monotonic(), out)
        return {**out, "mia": team}
    return {"calcolata": False}


def _partita_di(s: str, n: int, team: str | None) -> dict:
    """v9.4.21: i dati di /partita di quella squadra nella giornata n (calcolata, convalidata o da giocare); tenuti 60 s."""
    import time
    import partita as PA
    p = db.partita_squadra(s, n, team) if team else None
    if not p:
        return {"in_corso": False, "calcolata": False}
    chiave = ("giornata", n, p["casa"], p["trasferta"])
    if _partita_cache.get(chiave) and time.monotonic() - _partita_cache[chiave][0] < 60:
        return {**_partita_cache[chiave][1], "mia": team}
    out = {"in_corso": False, "calcolata": True, "numero": n, **_senza_file(PA.dati(s, n, p["casa"], p["trasferta"]))}
    _partita_cache[chiave] = (time.monotonic(), out)
    return {**out, "mia": team}


def _giornata_righe(s: str, n: int, calcolo: dict | None) -> list[dict]:
    """Le partite della giornata n: coi punti del calcolo (lega_calcoli.risultati) se c'è, se no solo gli accoppiamenti."""
    nomi = lambda t: {"id": t, "nome": config.nome(t)}
    if calcolo:
        return [{"casa": {**nomi(r["casa"]), "punti": r.get("punti_casa"), "supp": r.get("supp_casa")},
                 "tras": {**nomi(r["trasferta"]), "punti": r.get("punti_trasferta"), "supp": r.get("supp_trasferta")},
                 "vince": r.get("vince")} for r in calcolo["risultati"]]
    return [{"casa": nomi(p["casa"]), "tras": nomi(p["trasferta"])} for p in db.partite_giornata(s, n)]


def _prossima_partita(s: str, g: dict, team: str | None) -> dict | None:
    """La partita della squadra nella giornata g (da giocare): le due squadre col record di adesso."""
    import classifica
    import partita as PA
    p = db.partita_squadra(s, g["numero"], team) if team else None
    if not p:
        return None
    conv = classifica.risultati(s)
    lato = lambda t: {"id": t, "nome": config.nome(t), "record": PA.record(conv, t, g["numero"])["record"]}
    return {"casa": lato(p["casa"]), "tras": lato(p["trasferta"])}


def _calcoli(s: str) -> dict:
    return {r["giornata"]: r for r in db.q("SELECT giornata, stato, risultati FROM lega_calcoli WHERE stagione = %s",
                                           (s,), many=True) or []}


def _vista(s: str, g: dict, team: str | None, calcoli: dict, adesso, piena: bool = False) -> dict:
    """v9.4.21: una giornata per la Home e per Giornata. stato: convalidata / calcolata (partita di /partita e risultati),
    in_corso (partita di /partita, accoppiamenti), da_giocare (le due squadre col record, accoppiamenti)."""
    c = calcoli.get(g["numero"])
    iniziata = bool(g.get("prima_partita") and g["prima_partita"] <= adesso)
    stato = ("convalidata" if c["stato"] == "convalidata" else "calcolata") if c else "in_corso" if iniziata else "da_giocare"
    out = {"numero": g["numero"], "dal": g["dal"].isoformat(), "al": g["al"].isoformat(), "stato": stato,
           "convalidata": stato == "convalidata", "partite": _giornata_righe(s, g["numero"], c)}
    if stato == "da_giocare":
        out["prossima"] = _prossima_partita(s, g, team)
        if piena:                                      # in Giornata anche la partita come /partita, con la formazione di adesso
            out["partita"] = _partita_di(s, g["numero"], team)
    else:
        out["partita"] = _partita_di(s, g["numero"], team)
    return out


def home_giornate(dati: dict, utente: dict, adesso=None) -> dict:
    """v9.4.21 (Luca 24/12): le giornate della Home quando non c'è il live, con la stessa regola di /partita senza
    argomenti (calendario.da_mostrare). Dalla convalida all'ora di partita_nuova (regole, di solito le 16) del primo
    giorno della successiva: la partita e la giornata convalidate, poi la prossima partita e la prossima giornata. Da
    lì solo la prossima. Prima della convalida, se è già calcolata: quella. {"live": True} se c'è una giornata in
    corso (la Home mostra il live). adesso: solo per le prove."""
    from datetime import datetime, timezone
    import calendario
    import live as LV
    from shared import regole
    team = dati.get("team_id")
    s = config.stagione()
    adesso = adesso or datetime.now(timezone.utc)
    if LV.giornate_attive(s, adesso):
        return {"live": True}
    gg = db.giornate(s)
    g = calendario.da_mostrare(s, adesso)
    if not g:
        return {"live": False}
    calcoli = _calcoli(s)
    i = next(k for k, x in enumerate(gg) if x["numero"] == g["numero"])
    out = {"live": False, "ora_nuova": regole.orario("partita_nuova").strftime("%H:%M")}
    c = calcoli.get(g["numero"])
    if c:                                              # già calcolata (convalidata o no): partita e giornata
        out["fatta"] = _vista(s, g, team, calcoli, adesso)
        pross = gg[i + 1] if c["stato"] == "convalidata" and i + 1 < len(gg) else None
    else:
        pross = g
    if pross:
        out["prossima"] = _vista(s, pross, team, calcoli, adesso)
    return out


def giornata_vista(dati: dict, utente: dict) -> dict:
    """v9.4.21 (Luca 24/12: «in giornata voglio poterle scorrere… le giornate vecchie con la stessa visualizzazione della
    home»): i numeri delle giornate, quella di /partita senza argomenti e, col numero, quella giornata (_vista)."""
    from datetime import datetime, timezone
    import calendario
    s = config.stagione()
    adesso = datetime.now(timezone.utc)
    gg = db.giornate(s)
    d = calendario.da_mostrare(s, adesso)
    calcoli = _calcoli(s)
    stato = lambda g: (("convalidata" if calcoli[g["numero"]]["stato"] == "convalidata" else "calcolata") if g["numero"] in calcoli
                       else "in_corso" if g.get("prima_partita") and g["prima_partita"] <= adesso else "da_giocare")
    out = {"numeri": [g["numero"] for g in gg], "corrente": d["numero"] if d else None,
           "giornate": [{"numero": g["numero"], "dal": g["dal"].isoformat(), "al": g["al"].isoformat(), "stato": stato(g)} for g in gg]}
    if dati.get("numero") not in (None, ""):
        g = next((x for x in gg if x["numero"] == int(dati["numero"])), None)
        if not g:
            raise ValueError("Giornata non trovata")
        out["vista"] = _vista(s, g, dati.get("team_id"), calcoli, adesso, piena=True)
    return out


def lega_calendario(dati: dict, utente: dict) -> dict:
    """v9.4.22 (Luca 24/12: «manca una sezione calendario in lega»): tutte le giornate della stagione con le loro partite
    (risultati dal calcolo se c'è, se no gli accoppiamenti) e lo stato; corrente = quella di /partita senza argomenti.
    La mini app ne fa le due viste (la squadra dello switch, tutta la lega). Tre query in tutto; tenuto 60 secondi."""
    import time
    from datetime import datetime, timezone
    import calendario
    if _cal_cache.get("t") and time.monotonic() - _cal_cache["t"] < 60:
        return _cal_cache["d"]
    s = config.stagione()
    adesso = datetime.now(timezone.utc)
    calcoli = _calcoli(s)
    partite = {}
    for p in db.q("SELECT giornata, casa, trasferta FROM lega_partite WHERE stagione = %s ORDER BY giornata, id", (s,), many=True) or []:
        partite.setdefault(p["giornata"], []).append(p)
    nomi = lambda t: {"id": t, "nome": config.nome(t)}
    out = []
    for g in db.giornate(s):
        c = calcoli.get(g["numero"])
        if c:
            righe = [{"casa": {**nomi(r["casa"]), "punti": r.get("punti_casa")}, "tras": {**nomi(r["trasferta"]), "punti": r.get("punti_trasferta")},
                      "vince": r.get("vince")} for r in c["risultati"]]
            stato = "convalidata" if c["stato"] == "convalidata" else "calcolata"
        else:
            righe = [{"casa": nomi(p["casa"]), "tras": nomi(p["trasferta"])} for p in partite.get(g["numero"], [])]
            stato = "in_corso" if g.get("prima_partita") and g["prima_partita"] <= adesso else "da_giocare"
        out.append({"numero": g["numero"], "tipo": g.get("tipo"), "dal": g["dal"].isoformat(), "al": g["al"].isoformat(), "stato": stato, "partite": righe})
    d = calendario.da_mostrare(s, adesso)
    res = {"giornate": out, "corrente": d["numero"] if d else None}
    _cal_cache.update(t=time.monotonic(), d=res)
    return res


_cal_cache: dict = {}


AZIONI = {"giornata.calcolo": giornata_calcolo, "live.partita": live_partita, "lega.classifica": lega_classifica, "live.giornata": live_giornata,
          "partita.ultima": partita_ultima, "home.giornate": home_giornate,
          "giornata.vista": giornata_vista, "lega.calendario": lega_calendario}
