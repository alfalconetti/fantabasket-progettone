"""
1 contro 1 (v8.1.0, Luca 06/12): la sfida in tempo reale tra due GM, per ogni gioco e modalità.

- Si lancia **solo nel gruppo**, dalla scheda del gioco (/giochi → gioco → «⚔️ 1 contro 1» accanto alla modalità):
  è una **sfida aperta**, il primo GM che tocca «Accetto» gioca. Nessuno accetta in 10 minuti: scaduta.
- Una card sola nel gruppo, gli stessi giocatori per tutti e due (il seme della sfida). Ogni round ha **60 secondi**
  (il conto alla rovescia nella didascalia, ogni 10): si va avanti solo quando hanno risposto tutti e due (o è finito
  il tempo; chi non risponde sbaglia). Cosa ha scelto l'altro non si vede finché il round non è chiuso.
- Tutti e due giusti: round dopo. Uno solo giusto: vince lui. **Tutti e due sbagliati: ci si ferma, pari.**
- Le risposte giuste di ognuno sono la sua serie: conta anche per il suo record della modalità.
- Classifica delle sfide: punti (3 la vittoria, 1 il pari, v8.6.0), vinte, perse, pari per GM.
- Al riavvio del bot le sfide riprendono (riprendi, v8.1.3): il round si allunga del tempo da spento.

Qui c'è solo lo stato nel database (giochi_sfide) e le regole; i messaggi, i bottoni e il tempo sono in handlers.py.
Il gioco dà le sue funzioni segna_record, sfida_inizio, sfida_giusto, sfida_avanti, sfida_risposta, sfida_carta (vedi giochi/hol.py).
Ogni passaggio è un UPDATE condizionato sulla fase e sul round: due tocchi o il tempo che scade insieme a una
risposta non contano due volte.
"""
import json
import secrets

import db
from giochi import GIOCHI

import impostazioni as IMP

# v8.3.0: i tempi dalle impostazioni (sfide.secondi, sfide.conto_ogni, sfide.lobby, sfide.pausa: config/giochi/giochi.json
# > codice); qui solo le forzature delle prove (None = impostazione)
SECONDI = OGNI = LOBBY = PAUSA = None


def secondi() -> float:
    """Per rispondere a ogni round (Higher or lower)."""
    return SECONDI if SECONDI is not None else IMP.get("sfide.secondi")


def ogni() -> float:
    """Il conto alla rovescia nella didascalia."""
    return OGNI if OGNI is not None else IMP.get("sfide.conto_ogni")


def lobby() -> float:
    """Una sfida che nessuno accetta scade dopo tanti secondi."""
    return LOBBY if LOBBY is not None else IMP.get("sfide.lobby")


def pausa() -> float:
    """Secondi con la risposta in vista prima del round dopo."""
    return PAUSA if PAUSA is not None else IMP.get("sfide.pausa")
ATTIVE = ("attesa", "domanda", "rivelata")


class Errore(Exception):
    pass


def nome(uid, team_id) -> str:
    """«Squadra», o «Squadra (Nome)» se la squadra ha più GM (v8.9.0, persone.py)."""
    import persone
    return persone.nome(uid, team_id)


def sfida(sid: int) -> dict | None:
    return db.q("SELECT * FROM giochi_sfide WHERE id = %s", (sid,), one=True)


def nomi(s: dict) -> tuple[str, str]:
    return nome(s["uid1"], s["team1"]), nome(s["uid2"], s["team2"])


def in_corso(uid: int) -> dict | None:
    return db.q(f"""SELECT * FROM giochi_sfide WHERE (uid1 = %s OR uid2 = %s) AND fase IN {ATTIVE} ORDER BY id DESC LIMIT 1""",
                (uid, uid), one=True)


def apri(gioco: str, modo: str, uid: int, team_id: str | None, chat_id: int) -> dict:
    g = GIOCHI.get(gioco)
    if not g or not (g.valido(modo) if hasattr(g, "valido") else modo in g.MODI):   # hol «anno:2016» (v8.10.0)
        raise Errore("Gioco o modalità sconosciuti.")
    if in_corso(uid):
        raise Errore("Hai già una sfida in corso o in attesa.")
    import gruppo                                      # v8.3.9: nel gruppo una partita alla volta, di qualsiasi gioco
    chi_c = gruppo.occupato(chat_id)
    if chi_c:
        raise Errore(gruppo.messaggio(chi_c))
    seme = secrets.token_hex(4)
    st = g.sfida_inizio(modo, seme)
    return db.q("""INSERT INTO giochi_sfide (gioco, modo, chat_id, uid1, team1, seme, stato_gioco, scadenza)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, NOW() + make_interval(secs => %s)) RETURNING *""",
                (gioco, modo, chat_id, uid, team_id, seme, json.dumps(st), lobby()), one=True)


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
    if team_id and team_id == s["team1"]:            # v8.9.0: due GM della stessa squadra non si sfidano
        raise Errore("È la sfida di un GM della tua squadra: aspetta un GM di un'altra squadra.")
    if in_corso(uid):
        raise Errore("Hai già una sfida in corso o in attesa.")
    q = db.q("""UPDATE giochi_sfide SET uid2 = %s, team2 = %s, fase = 'domanda', round = 1, iniziata = NOW(),
                  scadenza = NOW() + make_interval(secs => %s), aggiornata = NOW(), battito = NOW()
                WHERE id = %s AND fase = 'attesa' RETURNING *""", (uid, team_id, secondi(), sid), one=True)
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
    import mosse
    try:                                               # v8.6.0: i due giocatori coi valori (cambiano ogni giorno)
        A_, B_ = g._coppia(s["modo"], s["stato_gioco"]) if hasattr(g, "_coppia") else (None, None)
        det = {"a": s["stato_gioco"].get("a"), "na": A_["nome"], "va": A_["v"], "nb": B_["nome"], "vb": B_["v"]} if A_ else None
    except Exception:
        det = None
    for uid_m, team_m, r_m, giusto_m in ((s["uid1"], s["team1"], s["r1"], g1), (s["uid2"], s["team2"], s["r2"], g2)):
        mosse.segna(s["gioco"], s["modo"], "sfida", sid, uid_m, team_m, card=rnd, bersaglio=(s["stato_gioco"] or {}).get("b"),
                    risposta=r_m, giusto=giusto_m, esito=None if r_m else "tempo", dettaglio=det)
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
                     fase = 'domanda', scadenza = NOW() + make_interval(secs => %s), aggiornata = NOW(), battito = NOW()
                   WHERE id = %s AND fase = 'rivelata' AND round = %s RETURNING *""",
                (json.dumps(st), secondi(), sid, rnd), one=True)


def battito(sid: int) -> None:
    """Il conto alla rovescia è vivo (ogni OGNI secondi): serve a sapere per quanto il bot è stato spento."""
    db.q("UPDATE giochi_sfide SET battito = NOW() WHERE id = %s", (sid,))


def riprendi() -> list[dict]:
    """All'avvio del bot (v8.1.3, Luca 06/12: le sfide non si perdono più a un riavvio, prima si annullavano): le sfide
    aperte riprendono da dove erano. Il round in corso si allunga del tempo in cui il bot era spento (dall'ultimo
    battito), al massimo un round intero da adesso e almeno OGNI secondi; la sfida ancora da accettare tiene la sua
    scadenza. → le sfide da riprendere (attesa, domanda, rivelata)."""
    db.q("""UPDATE giochi_sfide SET battito = NOW(),
              scadenza = GREATEST(LEAST(scadenza + (NOW() - COALESCE(battito, aggiornata)), NOW() + make_interval(secs => %s)),
                                  NOW() + make_interval(secs => %s))
            WHERE fase = 'domanda' AND gioco = 'hol'""", (secondi(), ogni()))
    return db.q(f"SELECT * FROM giochi_sfide WHERE fase IN {ATTIVE} AND gioco = 'hol' ORDER BY id", many=True) or []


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
        import codici
        sf["verdetto"] = (f"Pari · {s['punti1']} a {s['punti2']}" if s["esito"] == "pari" else
                          f"Vince {n1 if s['esito'] == '1' else n2} · {max(s['punti1'], s['punti2'])} a {min(s['punti1'], s['punti2'])}")
        sf["verdetto"] += f" · sfida {codici.di_sfida(s)}"             # v8.6.0: l'ID
    return g.sfida_carta(s["modo"], s["stato_gioco"], sf, (n1, n2), rivelata)


def bilancio(gioco: str) -> list[dict]:
    """Vinte, perse e pari per GM (per persona, v8.9.0: i GM della stessa squadra hanno ognuno la sua riga) nelle sfide
    finite del gioco, tutte le modalità."""
    righe = db.q("""SELECT uid1, team1, uid2, team2, esito FROM giochi_sfide WHERE gioco = %s AND fase = 'finita'""",
                 (gioco,), many=True) or []
    t: dict = {}
    for r in righe:
        for io, uid, team in (("1", r["uid1"], r["team1"]), ("2", r["uid2"], r["team2"])):
            k = int(uid)
            x = t.setdefault(k, {"team_id": team, "uid": uid, "v": 0, "p": 0, "n": 0})
            x["n" if r["esito"] == "pari" else "v" if r["esito"] == io else "p"] += 1
    for x in t.values():                       # v8.6.0 (Luca, 07/12): 3 punti la vittoria, 1 il pari, 0 la sconfitta
        x["punti"] = 3 * x["v"] + x["n"]
    return sorted(t.values(), key=lambda x: (-x["punti"], -x["v"], x["p"]))
