"""
Le azioni di QF Games per la dashboard e la mini app (v9.4.5, Luca 23/12: «giochi deve essere proprio una cosa a parte»,
coi costruttori della colonna del Totofantabasket e della schedina). Solo letture, con le funzioni del bot (toto.py,
schedine.py): le giocate passano sempre dai bottoni del bot (tt:…, fs:…), come da Telegram.
"""
import schedine as SC
import toto as TT
import config
from shared import schedine_regole as SR


def _num(x) -> float:
    return round(float(x), 2)


def riassunto(dati: dict, utente: dict) -> dict:
    """Per la scheda Giochi: saldo, la schedina e la colonna in corso, le schedine aperte, il toto della giornata."""
    uid = int(utente["id"])
    io = SC.chi(uid)
    if not io:
        return {"dentro": False}
    SC.ricarica(uid)
    ok, motivo = SC.aperto()
    g = TT.aperta()
    aperte = [dict(id=r["id"], quota=_num(r["quota"]), puntata=_num(r["puntata"]), eventi=r["eventi"])
              for r in (SC.db.q("SELECT id, quota, puntata, eventi FROM giochi_fs_schedine WHERE uid = %s AND stato = 'aperta' ORDER BY id DESC",
                                (uid,), many=True) or [])]
    return {"dentro": True, "saldo": _num(SC.saldo(uid)), "schedine": {"aperto": ok, "motivo": motivo, "chiude": str(SC.chiusura() or ""),
            "bozza": len(SC.bozza(uid)["eventi"]), "aperte": aperte},
            "toto": {"aperto": bool(g), "giornata": g["numero"] if g else None, "chiude": str(g["chiude"]) if g else "",
                     "colonne": len(TT.colonne(uid, g["stagione"], g["numero"])) if g else 0}}


def toto_stato(dati: dict, utente: dict) -> dict:
    """La giornata del Totofantabasket: partite, la bozza, le colonne già giocate, costo, limite, montepremi."""
    uid = int(utente["id"])
    g = TT.aperta()
    if not g:
        return {"aperto": False, "motivo": "il Totofantabasket è chiuso: si riapre con la prossima giornata"}
    pp = TT.partite(g["stagione"], g["numero"])
    return {"aperto": True, "giornata": g["numero"], "chiude": str(g["chiude"]),
            "partite": [{"casa": p["casa"], "trasferta": p["trasferta"], "nome_casa": config.nome(p["casa"]),
                         "nome_trasferta": config.nome(p["trasferta"])} for p in pp],
            "bozza": TT.bozza(uid, g), "colonne": [c["scelte"] for c in TT.colonne(uid, g["stagione"], g["numero"])],
            "costo": int(SR.valore("toto.costo")), "max": int(SR.valore("toto.max_colonne")),
            "saldo": _num(SC.saldo(uid)), "premio_12": _num(TT.premio_12(g["stagione"], g["numero"]))}


def schedine_mercati(dati: dict, utente: dict) -> dict:
    """Le quote in gioco (partite e giocatori), la bozza, la puntata massima, il saldo."""
    uid = int(utente["id"])
    ok, motivo = SC.aperto()
    b = SC.bozza(uid)
    return {"aperto": ok, "motivo": motivo, "chiude": str(SC.chiusura() or ""), "saldo": _num(SC.saldo(uid)),
            "max_puntata": SC.max_puntata(uid), "max_eventi": int(SR.valore("schedine.max_eventi")), "bozza": b,
            "partite": [{"id": m["id"], "casa": m["casa"], "trasferta": m["trasferta"], "nome_casa": config.nome(m["casa"]),
                         "nome_trasferta": config.nome(m["trasferta"]), "q_casa": _num(m["q_casa"]), "q_trasferta": _num(m["q_trasferta"])}
                        for m in SC.partite()],
            "giocatori": [{"id": m["id"], "nome": m["nome"], "team_id": m["team_id"], "squadra": config.nome(m["team_id"]),
                           "notte": str(m["notte"]), "linea": _num(m["linea"]), "q_over": _num(m["q_over"]), "q_under": _num(m["q_under"])}
                          for m in SC.giocatori()]}


def schedine_controlla(dati: dict, utente: dict) -> dict:
    """La schedina che si sta preparando va bene? Le regole del bot (schedine.controlla), senza salvarla."""
    io = SC.chi(int(utente["id"]))
    if not io:
        return {"motivo": "le Fantaschedine sono per i GM della lega e gli ospiti"}
    ev = [{"tipo": e["tipo"], "rif": int(e["rif"]), "scelta": e["scelta"]} for e in (dati.get("eventi") or [])][:30]
    return {"motivo": SC.controlla(ev, io) if ev else None}


AZIONI = {"giochi.riassunto": riassunto, "toto.stato": toto_stato, "schedine.mercati": schedine_mercati,
          "schedine.controlla": schedine_controlla}
