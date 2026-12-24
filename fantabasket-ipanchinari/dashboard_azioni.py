"""
Le azioni della dashboard su IPanchinari (v54→v55, progettone v9.1.0, shared/ponte_dashboard.py): dati per le
pagine grafiche, calcolati con le funzioni del bot. Niente qui scrive: quintetti e panchine si mandano coi comandi e
coi bottoni del bot (il quintetto coi bottoni q:s/q:ok, la panchina col messaggio delle righe o /panchina_admin).

  giornata.quintetti   per ogni squadra della giornata: quintetto (confermato, modificato, niente), panchina
                       (mandata, quando, in ritardo), controllo dell'admin a giornata chiusa, «solo bot», problemi
  controllo.yahoo      (v9.4.7) il giro del controllo su Yahoo per la mini app: formazioni congelate, GM, già
                       controllate, roster per ruolo; si scrive coi bottoni cq: di /controllo_quintetto
  squadra.panchina     il costruttore di una squadra: roster con ruolo, squadra NBA, partite della giornata, stato
                       ESPN e media; quintetto attuale; panchina mandata; soprannomi salvati
"""
import config
import db
from comune import adesso, giornata_in_corso, in_gioco, partite_squadre_nba
from quintetti import RUOLI, giornata_comandi, incompatibilita


def _giornata(dati: dict) -> dict | None:
    """Quella chiesta (numero), se no come /stato: la giornata in corso fino alle 6, se no la prossima."""
    s = config.stagione()
    if dati.get("numero"):
        return db.giornata(s, int(dati["numero"]))
    g, blocco = giornata_comandi(s)
    return blocco or g or giornata_in_corso(s)


def _g(g: dict) -> dict:
    return {"numero": g["numero"], "dal": g["dal"].isoformat(), "al": g["al"].isoformat(),
            "prima_partita": g["prima_partita"].isoformat() if g.get("prima_partita") else None}


def giornata_quintetti(dati: dict, utente: dict) -> dict:
    s = config.stagione()
    g = _giornata(dati)
    if not g:
        return {"giornata": None, "squadre": []}
    conf, panche = db.conferme(s, g["numero"]), db.panchine(s, g["numero"])
    chiusa = bool(db.stato_giornata(s, g["numero"]).get("chiusa"))
    ctrl = db.controlli(s, g["numero"]) if chiusa else {}
    solo = db.solo_bot_in(g["dal"], g["al"])
    out = []
    for t in in_gioco(s, g):
        c, p, k = conf.get(t["id"]), panche.get(t["id"]), ctrl.get(t["id"])
        out.append({
            "id": t["id"], "nome": t["nome"], "gm_nome": t.get("gm_nome"),
            "quintetto": "confermato" if c and c["stato"] == "confermato" else "modificato" if c else "niente",
            "panchina": ({"inviata": p["inviata"].isoformat() if p.get("inviata") else None,
                          "in_ritardo": bool(p.get("in_ritardo")), "da_nome": p.get("da_nome"), "fonte": p.get("fonte")}
                         if p else None),
            "controllo": ({"da_nome": k.get("da_nome"), "quando": k["quando"].isoformat() if k.get("quando") else None,
                           "solo_bot": bool(k.get("solo_bot"))} if k else None),
            "solo_bot": t["id"] in solo,
            "problemi": incompatibilita(t["id"], breve=True),
        })
    return {"giornata": _g(g), "chiusa": chiusa, "adesso": adesso().isoformat(), "squadre": out}


def squadra_panchina(dati: dict, utente: dict) -> dict:
    s = config.stagione()
    team_id = dati["team_id"]
    team = config.squadra(team_id) or {"id": team_id, "nome": team_id}
    g = _giornata(dati)
    roster = db.roster(team_id, s)
    ids = [x["id"] for x in roster]
    nba = db.squadre_nba_giocatori(ids)
    st, quando = db.stati_espn(ids)
    md = db.medie_fp(ids, s)
    partite = partite_squadre_nba(g) if g else {}
    giocatori = []
    for x in roster:
        sigla = nba.get(x["id"])
        giocatori.append({
            "id": x["id"], "nome": x["nome_common"], "ruolo": x.get("ruolo"), "nba": sigla, "espn_id": x.get("espn_id"),   # v9.4.15: la foto
            "media": round(md[x["id"]], 2) if x["id"] in md else None,
            "stato": (st.get(x["id"]) or {}).get("stato"),
            "partite": [{"data": p["data_et"].isoformat(), "casa": p["in_casa"], "avversario": p["avversario"],
                         "rinviata": p["stato"] in ("STATUS_POSTPONED", "STATUS_CANCELED")}
                        for p in partite.get(sigla or "", [])],
        })
    q = db.quintetto(team_id)
    p = db.panchina(s, g["numero"], team_id) if g else None
    al = db.alias(team_id, ids)                       # {soprannome: giocatore}
    soprannomi = {}
    for a, gid in al.items():
        soprannomi.setdefault(str(gid), []).append(a)
    return {"team_id": team_id, "nome": team["nome"], "giornata": _g(g) if g else None,
            "aperta": bool(g and g.get("prima_partita") and adesso() < g["prima_partita"]),
            "stati_quando": quando.isoformat() if quando else None,
            "giocatori": giocatori, "ruoli": RUOLI, "quintetto": {r: q.get(r) for r in RUOLI},
            "panchina": ({"righe": p["righe"], "titolo": p.get("titolo"),
                          "inviata": p["inviata"].isoformat() if p.get("inviata") else None} if p else None),
            "soprannomi": soprannomi, "giocatori_panchina": _panchinari(),
            # v9.4.20: squadra «solo bot» nella giornata (fa fede il quintetto nel bot: un titolare non può stare in
            # panchina, come in /panchina); per le altre fa fede Yahoo e si può, con un avviso
            "solo_bot": bool(g and team_id in (db.solo_bot_in(g["dal"], g["al"]) or {}))}


def _panchinari() -> int:
    from shared import regole
    return int(regole.giocatori_panchina())


def contesto(dati: dict, utente: dict) -> dict:
    """v9.4.0 (Luca 23/12: «deve farti iniziare le azioni solo quando è il momento»): panchina e quintetto si possono
    mandare adesso? Con le regole del bot (quintetti.giornata_comandi, comune.panchine_bloccate): dalla scadenza di una
    giornata alle 6 del giorno dopo la sua ultima notte, niente. Per la squadra: panchina mandata, quintetto confermato."""
    from comune import fine_blocco, scadenza, testo_panchine_bloccate
    from quintetti import testo_quintetto_bloccato
    s = config.stagione()
    g, blocco = giornata_comandi(s)
    out = {"adesso": adesso().isoformat(), "in_corso": _g(blocco) if blocco else None, "prossima": _g(g) if g else None}
    if blocco:
        riapre = fine_blocco(blocco).isoformat()
        out["panchina"] = {"aperta": False, "riapre": riapre, "motivo": testo_panchine_bloccate(blocco)}
        out["quintetto"] = {"aperta": False, "riapre": riapre, "motivo": testo_quintetto_bloccato(blocco)}
    elif g:
        sc = scadenza(g)
        out["panchina"] = out["quintetto"] = {"aperta": True, "scadenza": sc.isoformat() if sc else None, "giornata": g["numero"]}
    else:
        out["panchina"] = out["quintetto"] = {"aperta": False, "motivo": "Nessuna giornata in calendario."}
    team_id = dati.get("team_id")
    if team_id and (g or blocco):
        n = (g or blocco)["numero"]
        p = db.panchina(s, n, team_id)
        c = db.conferme(s, n).get(team_id)
        out["squadra"] = {"team_id": team_id, "giornata": n,
                          "panchina": {"inviata": p["inviata"].isoformat() if p and p.get("inviata") else None} if p else None,
                          "quintetto": ("confermato" if c and c["stato"] == "confermato" else "modificato" if c else "niente"),
                          "problemi": incompatibilita(team_id, breve=True)}
    return out


def controllo_yahoo(dati: dict, utente: dict) -> dict:
    """v9.4.7 (Luca 23/12: «il controllo del quintetto rispetto a quello di Yahoo, una cosa fast»): il giro di
    /controllo_quintetto in una volta, per la schermata veloce della mini app. Per ogni squadra da controllare (le
    «solo bot» no) la formazione congelata coi nomi, il GM (confermato o no), se è già controllata, e il roster per
    ruolo per correggere. Le scritture restano i bottoni del bot (cq:ok, cq:s, cq:fine), con le sue regole."""
    import controllo_quintetto as CQ
    s = config.stagione()
    g = db.giornata(s, int(dati["numero"])) if dati.get("numero") else CQ.giornata_default(s)
    if not g:
        return {"giornata": None, "motivo": "Nessuna giornata chiusa da controllare (quelle chiuse sono già convalidate)."}
    n = g["numero"]
    if not db.stato_giornata(s, n)["chiusa"]:
        return {"giornata": n, "motivo": f"La giornata {n} non è ancora chiusa: i quintetti non sono congelati.", "squadre": []}
    if CQ.convalidata(s, n):
        return {"giornata": n, "motivo": f"La giornata {n} è già convalidata.", "squadre": []}
    squadre, ctrl = CQ.da_controllare(s, g)
    conf = db.conferme(s, n)
    out = []
    for t in squadre:
        f = db.formazione(s, n, t["id"])
        rost = db.roster(t["id"], s)
        nomi = db.nomi_giocatori([x for x in f.values() if x])
        espn = {x["id"]: x.get("espn_id") for x in rost}
        c, k = conf.get(t["id"]), ctrl.get(t["id"])
        out.append({"id": t["id"], "nome": t["nome"], "gm_nome": t.get("gm_nome"),
                    "gm": "confermato" if c and c["stato"] == "confermato" else "modificato" if c else "niente",
                    "formazione": {r: ({"id": f[r], "nome": nomi.get(f[r], "?"), "espn_id": espn.get(f[r])} if f.get(r) else None)
                                   for r in RUOLI},
                    "controllata": ({"da_nome": k.get("da_nome")} if k else None),
                    "roster": {r: [{"id": x["id"], "nome": x["nome_common"], "espn_id": x.get("espn_id")}
                                   for x in rost if x.get("ruolo") == r] for r in RUOLI}})
    return {"giornata": n, "motivo": None, "ruoli": list(RUOLI), "squadre": out}


AZIONI = {"controllo.yahoo": controllo_yahoo, "giornata.quintetti": giornata_quintetti, "squadra.panchina": squadra_panchina, "contesto.giornata": contesto}
