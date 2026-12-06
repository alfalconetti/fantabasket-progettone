"""
1 contro 1 (v8.1.0, Luca 06/12): la sfida in tempo reale tra due GM, per ogni gioco e modalità.

- Si lancia **solo nel gruppo**, dalla scheda del gioco (/giochi → gioco → «⚔️ 1 contro 1» accanto alla modalità):
  è una **sfida aperta**, il primo GM che tocca «Accetto» gioca. Nessuno accetta in 10 minuti: scaduta.
- Una card sola nel gruppo, gli stessi giocatori per tutti e due (il seme della sfida). Ogni round ha **60 secondi**
  (il conto alla rovescia nella didascalia, ogni 10): si va avanti solo quando hanno risposto tutti e due (o è finito
  il tempo; chi non risponde sbaglia). Cosa ha scelto l'altro non si vede finché il round non è chiuso.
- Tutti e due giusti: round dopo. Uno solo giusto: vince lui. **Tutti e due sbagliati: ci si ferma, pari.**
- Le risposte giuste di ognuno sono la sua serie: conta anche per il suo record della modalità.
- Classifica delle sfide: vinte, perse, pari per GM.

Qui c'è solo lo stato nel database (giochi_sfide) e le regole; i messaggi, i bottoni e il tempo sono in handlers.py.
Il gioco dà le sue funzioni segna_record, sfida_inizio, sfida_giusto, sfida_avanti, sfida_risposta, sfida_carta (vedi giochi/hol.py).
Ogni passaggio è un UPDATE condizionato sulla fase e sul round: due tocchi o il tempo che scade insieme a una
risposta non contano due volte.
"""
import json
import secrets

import config
import db
from giochi import GIOCHI

SECONDI = 60            # per rispondere a ogni round
OGNI = 10               # il conto alla rovescia nella didascalia
LOBBY = 600             # una sfida che nessuno accetta scade dopo 10 minuti
PAUSA = 4               # secondi con la risposta in vista prima del round dopo
ATTIVE = ("attesa", "domanda", "rivelata")


class Errore(Exception):
    pass


def nome(uid, team_id) -> str:
    return config.nome(team_id) if team_id else ("Dev" if config.is_dev(uid) else str(uid))


def sfida(sid: int) -> dict | None:
    return db.q("SELECT * FROM giochi_sfide WHERE id = %s", (sid,), one=True)


def nomi(s: dict) -> tuple[str, str]:
    return nome(s["uid1"], s["team1"]), nome(s["uid2"], s["team2"])


def in_corso(uid: int) -> dict | None:
    return db.q(f"""SELECT * FROM giochi_sfide WHERE (uid1 = %s OR uid2 = %s) AND fase IN {ATTIVE} ORDER BY id DESC LIMIT 1""",
                (uid, uid), one=True)


def apri(gioco: str, modo: str, uid: int, team_id: str | None, chat_id: int) -> dict:
    g = GIOCHI.get(gioco)
    if not g or modo not in g.MODI:
        raise Errore("Gioco o modalità sconosciuti.")
    if in_corso(uid):
        raise Errore("Hai già una sfida in corso o in attesa.")
    seme = secrets.token_hex(4)
    st = g.sfida_inizio(modo, seme)
    return db.q("""INSERT INTO giochi_sfide (gioco, modo, chat_id, uid1, team1, seme, stato_gioco, scadenza)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, NOW() + make_interval(secs => %s)) RETURNING *""",
                (gioco, modo, chat_id, uid, team_id, seme, json.dumps(st), LOBBY), one=True)


def segna_lobby(sid: int, message_id: int) -> None:
    db.q("UPDATE giochi_sfide SET lobby_id = %s WHERE id = %s", (message_id, sid))


def segna_card(sid: int, message_id: int) -> None:
    db.q("UPDATE giochi_sfide SET card_id = %s WHERE id = %s", (message_id, sid))


def accetta(sid: int, uid: int, team_id: str | None) -> dict:
    s = sfida(sid)
    if not s:
        raise Errore("Sfida non trovata.")
    if s["fase"] != "attesa":
        raise Errore("Questa sfida è già partita o è chiusa.")
    if int(s["uid1"]) == int(uid):
        raise Errore("Non puoi accettare la tua sfida: aspetta un altro GM.")
    if in_corso(uid):
        raise Errore("Hai già una sfida in corso o in attesa.")
    q = db.q("""UPDATE giochi_sfide SET uid2 = %s, team2 = %s, fase = 'domanda', round = 1,
                  scadenza = NOW() + make_interval(secs => %s), aggiornata = NOW()
                WHERE id = %s AND fase = 'attesa' RETURNING *""", (uid, team_id, SECONDI, sid), one=True)
    if not q:
        raise Errore("Qualcuno ha accettato prima di te.")
    return q


def ritira(sid: int, uid: int) -> dict:
    s = sfida(sid)
    if not s or int(s["uid1"]) != int(uid):
        raise Errore("Solo chi l'ha lanciata può ritirarla.")
    q = db.q("""UPDATE giochi_sfide SET fase = 'ritirata', finita = NOW() WHERE id = %s AND fase = 'attesa' RETURNING *""",
             (sid,), one=True)
    if not q:
        raise Errore("La sfida è già partita o è chiusa.")
    return q


def scadi(sid: int) -> dict | None:
    """La sfida che nessuno ha accettato (dopo LOBBY secondi)."""
    return db.q("""UPDATE giochi_sfide SET fase = 'scaduta', finita = NOW() WHERE id = %s AND fase = 'attesa'
                   AND scadenza <= NOW() RETURNING *""", (sid,), one=True)


def rispondi(sid: int, rnd: int, uid: int, verso: str) -> tuple[dict, bool]:
    """→ (sfida, tutti e due hanno risposto)."""
    s = sfida(sid)
    if not s:
        raise Errore("Sfida non trovata.")
    a, b = nomi(s) if s["uid2"] else (nome(s["uid1"], s["team1"]), "?")
    if int(uid) not in (int(s["uid1"]), int(s["uid2"] or 0)):
        raise Errore(f"È la sfida tra {a} e {b}. Lancia la tua da /giochi.")
    if s["fase"] != "domanda" or int(s["round"]) != int(rnd):
        raise Errore("Questo round è già chiuso.")
    col = "r1" if int(uid) == int(s["uid1"]) else "r2"
    q = db.q(f"""UPDATE giochi_sfide SET {col} = %s, aggiornata = NOW()
                 WHERE id = %s AND fase = 'domanda' AND round = %s AND {col} IS NULL RETURNING *""", (verso, sid, rnd), one=True)
    if not q:
        raise Errore("Hai già risposto: aspetta l'altro.")
    return q, bool(q["r1"] and q["r2"])


def chiudi_round(sid: int, rnd: int, tempo: bool = False) -> dict | None:
    """Chiude il round (tutti e due hanno risposto, o `tempo` scaduto) una volta sola. → {"s", "giusti", "pari", "fine"}
    o None se il round era già chiuso (o il tempo non è ancora finito e manca una risposta)."""
    cond = "" if tempo else " AND r1 IS NOT NULL AND r2 IS NOT NULL"
    s = db.q(f"""UPDATE giochi_sfide SET fase = 'rivelata', aggiornata = NOW()
                 WHERE id = %s AND fase = 'domanda' AND round = %s{cond} RETURNING *""", (sid, rnd), one=True)
    if not s:
        return None
    g = GIOCHI[s["gioco"]]
    try:
        g1, pari = g.sfida_giusto(s["modo"], s["stato_gioco"], s["r1"])
        g2, _ = g.sfida_giusto(s["modo"], s["stato_gioco"], s["r2"])
    except Exception as err:                           # i giocatori del giorno sono cambiati: sfida annullata
        s = db.q("UPDATE giochi_sfide SET fase = 'annullata', finita = NOW() WHERE id = %s RETURNING *", (sid,), one=True)
        return {"s": s, "giusti": (False, False), "pari": False, "fine": True, "errore": str(err)}
    p1, p2 = s["punti1"] + int(g1), s["punti2"] + int(g2)
    fine = not (g1 and g2)
    esito = None if not fine else ("1" if g1 else "2" if g2 else "pari")
    s = db.q("""UPDATE giochi_sfide SET punti1 = %s, punti2 = %s, esito = %s, g1 = %s, g2 = %s,
                  fase = CASE WHEN %s THEN 'finita' ELSE 'rivelata' END, finita = CASE WHEN %s THEN NOW() END
                WHERE id = %s RETURNING *""", (p1, p2, esito, g1, g2, fine, fine, sid), one=True)
    if fine:
        for uid, team, punti in ((s["uid1"], s["team1"], p1), (s["uid2"], s["team2"], p2)):
            if punti:                                  # la serie conta anche per il record della modalità
                g.segna_record(uid, team, s["modo"], punti)
    return {"s": s, "giusti": (g1, g2), "pari": pari, "fine": fine}


def prossimo_round(sid: int, rnd: int) -> dict | None:
    """Dopo un round con tutti e due giusti: i giocatori dopo, 60 secondi nuovi."""
    s = sfida(sid)
    if not s or s["fase"] != "rivelata" or int(s["round"]) != int(rnd):
        return None
    st = GIOCHI[s["gioco"]].sfida_avanti(s["modo"], s["stato_gioco"], s["seme"], rnd - 1)
    return db.q("""UPDATE giochi_sfide SET stato_gioco = %s, round = round + 1, r1 = NULL, r2 = NULL, g1 = NULL, g2 = NULL,
                     fase = 'domanda', scadenza = NOW() + make_interval(secs => %s), aggiornata = NOW()
                   WHERE id = %s AND fase = 'rivelata' AND round = %s RETURNING *""",
                (json.dumps(st), SECONDI, sid, rnd), one=True)


def annulla_al_riavvio() -> list[dict]:
    """All'avvio del bot: il tempo delle sfide aperte era nel processo di prima. Si annullano (si dice nel gruppo)."""
    return db.q(f"""UPDATE giochi_sfide SET fase = 'annullata', finita = NOW() WHERE fase IN {ATTIVE} RETURNING *""",
                many=True) or []


def carta(s: dict) -> dict:
    """I dati della card per il gioco: le caselle dei due GM, il verdetto a sfida finita."""
    n1, n2 = nomi(s)
    rivelata = s["fase"] in ("rivelata", "finita")
    g = GIOCHI[s["gioco"]]
    caselle = []
    for n, r, giusto, punti in ((n1, s["r1"], s["g1"], s["punti1"]), (n2, s["r2"], s["g2"], s["punti2"])):
        if not rivelata:
            caselle.append({"nome": n, "stato": "risposto" if r else "attesa"})
        else:
            caselle.append({"nome": n, "stato": "giusto" if giusto else "sbagliato",
                            "testo": f"{g.sfida_risposta(s['modo'], r)} · {punti}"})
    sf = {"round": s["round"], "giocatori": caselle}
    if s["fase"] == "finita":
        sf["verdetto"] = (f"Pari · {s['punti1']} a {s['punti2']}" if s["esito"] == "pari" else
                          f"Vince {n1 if s['esito'] == '1' else n2} · {max(s['punti1'], s['punti2'])} a {min(s['punti1'], s['punti2'])}")
    return g.sfida_carta(s["modo"], s["stato_gioco"], sf, (n1, n2), rivelata)


def bilancio(gioco: str) -> list[dict]:
    """Vinte, perse e pari per GM (per squadra) nelle sfide finite del gioco, tutte le modalità."""
    righe = db.q("""SELECT uid1, team1, uid2, team2, esito FROM giochi_sfide WHERE gioco = %s AND fase = 'finita'""",
                 (gioco,), many=True) or []
    t: dict = {}
    for r in righe:
        for io, uid, team in (("1", r["uid1"], r["team1"]), ("2", r["uid2"], r["team2"])):
            k = team or f"uid:{uid}"
            x = t.setdefault(k, {"team_id": team, "uid": uid, "v": 0, "p": 0, "n": 0})
            x["n" if r["esito"] == "pari" else "v" if r["esito"] == io else "p"] += 1
    return sorted(t.values(), key=lambda x: (-x["v"], x["p"], -x["n"]))
