"""
🕵️ Indovina il /player (v8.2.0, Luca 06/12; mockup approvato): la scheda di /player di un giocatore coperta, gli
indizi si scoprono da soli a tempo; si scrive il nome in chat, prima lo indovini più punti prendi.

- Indizi a step (player.sequenza, v8.5.0: 8 step invece di 13 indizi), uno alla volta: minuti e punti; rimbalzi e
  assist; il resto delle 9 categorie; stagione scorsa, carriera e ultime 5 (media e partite); fantamedia, migliore e
  peggiore; età, posizioni e contratto; squadra NBA; squadra del fantabasket; poi tempo finito. Secondi tra uno step
  e l'altro: player.indizi_secondi (6, 6, 8, 12, 10, 10, 10, 10). Punti: player.punti (30, 24, 18, 13, 9, 6, 3, 1).
- **Una partita = player.giocatori card** (v8.3.0, Luca 06/12: 3, ognuna un giocatore diverso, ognuna un messaggio):
  i punti della partita sono la somma; una card non indovinata vale 0 e si passa alla prossima (dopo player.pausa
  secondi con la soluzione). Record = la partita migliore; in classifica anche il totale di tutte le partite.
- Si risponde scrivendo il nome in chat: il bot guarda solo i messaggi di chi gioca, in quella chat, a partita
  aperta. Un messaggio che non è un giocatore non conta; più giocatori possibili: lo si dice e non conta;
  player.tentativi (3) per card, finiti i quali la card è persa. «🏳️ Passo»: la card vale 0, si va alla prossima.
- **1 contro 1** (v8.3.0): nel gruppo, sfida aperta; chi la lancia sceglie «al meglio di» (player.sfida.scelte,
  di partenza player.sfida.meglio_di). Stessa card per tutti e due: vince la card chi indovina per primo
  (player.sfida.tentativi a testa); se nessuno la indovina non conta e si gioca un giocatore in più; vince chi
  arriva prima a meglio_di//2+1 card, o l'altro se uno si arrende. Stato in giochi_sfide (gioco «player»).
- Giocatori: quelli della modalità attuale di Higher or lower (anagrafica con ESPN, almeno il 20% delle partite),
  filtrati per livello (v8.3.0, Luca 06/12: «è troppo difficile, vanno messe delle modalità»): facile fantamedia almeno
  player.soglia_facile (22), medio almeno player.soglia_medio (17), difficile almeno player.soglia_difficile (12),
  impossibile tutti. Ogni livello ha record, classifica e sfide sue.
- Nel gruppo **una partita alla volta** di questo gioco (da solo o sfida): le card si aggiornano ogni pochi secondi e
  Telegram ha un limite per gruppo.

La card è giochi/player.typ: la scheda di shared/giocatore.typ con nome e foto coperti, i campi non usciti col
lucchetto e quelli appena usciti bordati di verde. Partita da solo in giochi_partite: a = id del giocatore della
card in corso, passo = indizio, errori, visti = nomi provati in questa card, scadenza e battito del prossimo
passaggio, serie = punti fatti, stato_gioco = {giocatori, punti, esiti}; fase «domanda» (card in corso) o «pausa»
(la soluzione in vista, poi la card dopo). Il tempo lo tiene handlers.py e dopo un riavvio riprende (riprendi).
"""
import difflib
import logging
import json
import os
import random
import secrets

import config
import db
import impostazioni as IMP
from shared import lettura as L
from shared import parole_nome as PN

GIOCO = "player"
SFIDA = True                     # ha il 1 contro 1 (v8.3.0, qui sotto)
NOME = "Indovina il /player"
EMOJI = "🕵️"
DESCRIZIONE = ("La scheda di /player di un giocatore, coperta: gli indizi escono da soli, uno alla volta. Scrivi il "
               "nome in chat: prima lo indovini, più punti prendi. Una partita sono più giocatori, i punti si sommano.")
MODI = {"facile": "Facile", "medio": "Medio", "difficile": "Difficile", "impossibile": "Impossibile"}
SOGLIE = {"facile": "player.soglia_facile", "medio": "player.soglia_medio", "difficile": "player.soglia_difficile"}
MODO_BASE = "facile"


def soglia(modo: str) -> float | None:
    """La fantamedia minima del livello (None: impossibile, nessun limite)."""
    return float(IMP.get(SOGLIE[modo])) if modo in SOGLIE else None


def etichetta_modo(modo: str) -> str:
    """«Facile · fantamedia 20+», «Impossibile · tutti»: per schede e classifiche (le soglie sono nelle impostazioni)."""
    v = soglia(modo)
    return f"{MODI[modo]} · " + (f"fantamedia {v:g}+" if v is not None else "tutti")
TPL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "player.typ")

# (chiave nella card, nome dell'indizio); i secondi e i punti sono nelle impostazioni
# v8.5.0: gli step (player.sequenza, Luca 07/12: da 13 indizi a 8, i campi accorpati); ogni step scopre più campi
SECONDI_PROVA = None             # le prove accorciano i tempi (un numero per tutti gli indizi)
PAUSA_PROVA = None               # e la pausa tra una card e l'altra

logger = logging.getLogger(__name__)


class Errore(Exception):
    pass


def sequenza() -> list[tuple[list[str], str]]:
    """Gli step: [(campi, nome)]."""
    return [(list(campi), nome) for nome, campi in IMP.get("player.sequenza")]


def n_step() -> int:
    return len(IMP.get("player.sequenza"))


_AVVISATI: set = set()


def _per_step(chiave: str, i: int):
    """Il valore dello step i (da 0) di player.punti o player.indizi_secondi. Se la lista non ha un valore per step
    (cambiata la sequenza e non lei) vale quella di partenza, se ha la lunghezza giusta, altrimenti l'ultimo valore."""
    lst, n = IMP.get(chiave), n_step()
    if len(lst) != n:
        if (chiave, len(lst), n) not in _AVVISATI:          # una volta sola, non a ogni card
            _AVVISATI.add((chiave, len(lst), n))
            logger.warning("%s ha %d valori ma gli step sono %d", chiave, len(lst), n)
        if len(IMP.DEFAULT[chiave][0]) == n:
            lst = IMP.DEFAULT[chiave][0]
    return lst[max(0, min(i, len(lst) - 1))]


def secondi(i: int) -> float:
    """Secondi dopo lo step i (da 0) prima del successivo."""
    return SECONDI_PROVA if SECONDI_PROVA is not None else float(_per_step("player.indizi_secondi", i))


def punti(passo: int) -> int:
    return int(_per_step("player.punti", passo - 1))


def nome_step(passo: int) -> str:
    seq = sequenza()
    return seq[max(0, min(passo, len(seq)) - 1)][1]


def pausa() -> float:
    return PAUSA_PROVA if PAUSA_PROVA is not None else float(IMP.get("player.pausa"))


_CACHE: dict = {}


def svuota() -> None:
    _CACHE.clear()


IMP.alla_modifica(svuota)


def giocatori(modo: str = "impossibile") -> dict[int, dict]:
    """{id anagrafica: {id, nome, atleta, fm}}: i giocatori della modalità attuale di Higher or lower, con la
    fantamedia almeno la soglia del livello (impossibile: tutti)."""
    from giochi import hol
    k = ("giocatori", hol.versione_tabellini())        # v8.8.0: come Higher or lower attuale
    if k not in _CACHE:
        pool = hol.giocatori("attuale")
        righe = db.q("SELECT id, nome_common, espn_id FROM giocatori WHERE espn_id = ANY(%s)", (list(pool),), many=True) or []
        for x in [x for x in _CACHE if x[0] == "giocatori"]:
            del _CACHE[x]
        _CACHE[k] = {int(r["id"]): {"id": int(r["id"]), "nome": r["nome_common"], "atleta": r["espn_id"],
                                    "fm": float(pool[r["espn_id"]]["v"])} for r in righe}
    tutti = _CACHE[k]
    v = soglia(modo) if modo in MODI else None
    return tutti if v is None else {g: x for g, x in tutti.items() if x["fm"] >= v}


def _anagrafica() -> list[dict]:
    from datetime import date
    k = ("anagrafica", date.today().isoformat())
    if k not in _CACHE:
        _CACHE[k] = [{"id": int(r["id"]), "nome": r["nome_common"], "parole": PN.parole(r["nome_common"])}
                     for r in db.q("SELECT id, nome_common FROM giocatori WHERE nome_common IS NOT NULL", many=True) or []]
    return _CACHE[k]


def errori_battitura(a: str, b: str) -> int:
    """Quante correzioni servono da a a b: lettera sbagliata, mancante, in più, o due vicine scambiate
    (Damerau-Levenshtein, «optimal string alignment»)."""
    n, m = len(a), len(b)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            c = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[n][m]


def suono(w: str) -> str:
    """La parola come si sente: k/q → c, y/j → i, w → v, ph → f, z/x → s, doppie singole (v8.3.7: «Yokic» = Jokic,
    «Dosummu» ≈ Dosunmu)."""
    import re
    w = (w or "").lower()
    for a, b in (("ph", "f"), ("k", "c"), ("q", "c"), ("y", "i"), ("j", "i"), ("w", "v"), ("z", "s"), ("x", "s")):
        w = w.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", w)


def _max_errori(n: int) -> int:
    m = 0
    for da, e in IMP.get("player.fuzzy"):
        if n >= da:
            m = e
    return m


def distanza(parola: str, w: str) -> int | None:
    """Quanto una parola scritta è lontana da una parola del nome (0 = uguale), o None se non la può voler dire
    (v8.3.7, Luca 07/12: «perché non più fuzzy? deve pure capire»). Basta una regola, ognuna nelle impostazioni:
    stesso suono (suono()); errori di battitura contati, anche sul suono (player.fuzzy, per lunghezza); somiglianza
    di difflib da 5 lettere (player.fuzzy_somiglianza); inizio della parola (player.fuzzy_inizio lettere). Sotto le
    4 lettere solo uguale."""
    if parola == w:
        return 0
    if len(parola) < 4 or not w:
        return None
    sp, sw = suono(parola), suono(w)
    if IMP.get("player.fuzzy_suono") and sp == sw:
        return 0
    # v8.6.0 (Luca, 07/12: «Ammazzafi» preso per Maxey): gli errori ammessi dalla parola più corta, cioè di solito quella
    # del nome (5 lettere: uno), non da quella scritta (9 lettere: tre, che bastavano per arrivare a «maxey»)
    m = _max_errori(min(len(parola), len(w)))
    e = min(errori_battitura(parola, w), errori_battitura(sp, sw) if IMP.get("player.fuzzy_suono") else 99)
    if m and e <= m:
        return e
    soglia = float(IMP.get("player.fuzzy_somiglianza"))
    if soglia and len(parola) >= 5 and difflib.SequenceMatcher(None, parola, w).ratio() >= soglia:
        return max(e, 1)
    inizio = int(IMP.get("player.fuzzy_inizio"))
    if inizio and len(parola) >= inizio and w.startswith(parola):
        return 1
    return None


def riconosci(testo: str, modo: str | None = None) -> list[dict]:
    """I giocatori che un messaggio può voler dire. Pensato per la chat (si scrive anche altro): da 1 a 4 parole,
    ognuna una parola del nome (cognome, nome, in qualsiasi ordine; «'Nome Esatto'» tra apici); se nessuna è
    esatta, con distanza() (suono, errori, somiglianza, inizio). Tra più giocatori: quelli più vicini, poi, se uno
    solo è nel livello (modo) o nel gioco, è lui. Parole troppo corte da sole («ok», «no») non contano.
    → [] se il messaggio non è un giocatore."""
    t = (testo or "").strip()
    if not t or len(t) > 40 or t.startswith("/"):
        return []
    v = PN.verbatim(t)
    ana = _anagrafica()
    if v is not None:
        return [g for g in ana if PN.identico(v, g["nome"])]
    pq = PN.parole(t)
    if not pq or len(pq) > 4 or (len(pq) == 1 and len(pq[0]) < 3):
        return []
    trovati = [g for g in ana if all(p in g["parole"] for p in pq)]
    if not trovati:
        punteggi = []
        for g in ana:
            tot = 0
            for p in pq:
                d = [x for x in (distanza(p, w) for w in g["parole"]) if x is not None]
                if not d:
                    break
                tot += min(d)
            else:
                punteggi.append((tot, g))
        if punteggi:
            meglio = min(x for x, _g in punteggi)
            trovati = [g for x, g in punteggi if x == meglio]
    if not trovati and len(pq) >= 2:
        nomi = {PN.ordinata(g["nome"]): g for g in ana}
        trovati = [nomi[x] for x in difflib.get_close_matches(PN.ordinata(t), list(nomi), n=3, cutoff=0.8)]
    if len(trovati) > 1:
        for pool in ((giocatori(modo),) if modo in MODI else ()) + (giocatori(),):
            nel_gioco = [g for g in trovati if g["id"] in pool]
            if len(nel_gioco) == 1:
                return nel_gioco
    return trovati


def _pesca(n: int, escludi: set, rng: random.Random, modo: str = "impossibile") -> list[int]:
    pool = sorted(giocatori(modo))
    if not pool:
        raise Errore("Non ci sono giocatori per questo livello.")
    scelta = [g for g in pool if g not in escludi]
    if len(scelta) < n:
        scelta = pool
    return rng.sample(scelta, min(n, len(scelta))) + ([rng.choice(pool) for _ in range(n - len(scelta))] if n > len(scelta) else [])


# ── la partita da solo ────────────────────────────────────────────────────────

def record(uid: int, modo: str = MODO_BASE) -> int:
    r = db.q("SELECT record FROM giochi_record WHERE uid = %s AND gioco = %s AND modo = %s", (uid, GIOCO, modo), one=True)
    return int(r["record"]) if r else 0


def segna_record(uid: int, team_id: str | None, modo: str, totale: int) -> int:
    r = db.q("""INSERT INTO giochi_record (uid, gioco, modo, team_id, record) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (uid, gioco, modo) DO UPDATE SET
                  quando = CASE WHEN EXCLUDED.record > giochi_record.record THEN NOW() ELSE giochi_record.quando END,
                  record = GREATEST(giochi_record.record, EXCLUDED.record), team_id = EXCLUDED.team_id
                RETURNING record""", (uid, GIOCO, modo, team_id, totale), one=True)
    return int(r["record"])


def classifica(modo: str = MODO_BASE, quanti: int = 10) -> list[dict]:
    """Record (la partita migliore) e totale dei punti di ogni GM nel livello, per record."""
    return db.q("""SELECT r.uid, r.team_id, r.record, r.quando,
                          COALESCE((SELECT SUM(p.serie) FROM giochi_partite p WHERE p.gioco = r.gioco AND p.uid = r.uid
                                     AND p.modo = r.modo AND p.stato = 'finita'), 0) AS totale
                   FROM giochi_record r WHERE r.gioco = %s AND r.modo = %s AND r.record > 0
                   ORDER BY r.record DESC, totale DESC, r.quando ASC LIMIT %s""", (GIOCO, modo, quanti), many=True) or []


def occupato(chat_id: int, uid: int | None = None) -> str | None:
    """Nel gruppo una partita alla volta, di qualsiasi gioco (gruppo.py, v8.3.9)."""
    import gruppo
    return gruppo.occupato(chat_id, uid)


def _ultimi(uid: int) -> set[int]:
    n = int(IMP.get("player.visti"))
    righe = db.q("""SELECT stato_gioco FROM giochi_partite WHERE gioco = %s AND uid = %s AND stato_gioco IS NOT NULL
                    ORDER BY id DESC LIMIT %s""", (GIOCO, uid, max(1, n)), many=True) or []
    out: list[int] = []
    for r in righe:
        out += [int(x) for x in (r["stato_gioco"] or {}).get("giocatori", [])]
    return set(out[:n])


def nuova(uid: int, team_id: str | None, chat_id: int, gids: list[int] | None = None, modo: str = MODO_BASE) -> dict:
    """Una partita nuova di player.giocatori card nel livello (quella aperta di prima del GM si chiude). Nel gruppo
    una alla volta."""
    if modo not in MODI:
        raise Errore("Livello sconosciuto.")
    chi_c = occupato(chat_id, uid)
    if chi_c:
        import gruppo
        raise Errore(gruppo.messaggio(chi_c))
    n = int(IMP.get("player.giocatori"))
    gids = gids or _pesca(n, _ultimi(uid), random.Random(secrets.token_hex(4)), modo)
    st = {"giocatori": gids, "punti": [], "esiti": []}
    db.q("UPDATE giochi_partite SET stato = 'abbandonata', finita = NOW() WHERE uid = %s AND stato IN ('aperta', 'in_pausa')", (uid,))
    return db.q("""INSERT INTO giochi_partite (gioco, modo, uid, team_id, chat_id, seme, a, b, visti, passo, fase,
                                               errori, scadenza, battito, stato_gioco)
                   VALUES (%s, %s, %s, %s, %s, '', %s, '', '[]', 1, 'domanda', 0,
                           NOW() + make_interval(secs => %s), NOW(), %s) RETURNING *""",
                (GIOCO, modo, uid, team_id, chat_id, str(gids[0]), secondi(0), json.dumps(st)), one=True)


def partita(pid: int) -> dict | None:
    return db.q("SELECT * FROM giochi_partite WHERE id = %s", (pid,), one=True)


def segna_messaggio(pid: int, message_id: int) -> None:
    db.q("UPDATE giochi_partite SET message_id = %s WHERE id = %s", (message_id, pid))


def battito(pid: int) -> None:
    db.q("UPDATE giochi_partite SET battito = NOW() WHERE id = %s", (pid,))


def n_card(p: dict) -> tuple[int, int]:
    """(card in corso da 1, card della partita)."""
    st = p.get("stato_gioco") or {}
    return len(st.get("esiti", [])) + (1 if p["fase"] == "domanda" else 0), len(st.get("giocatori", [])) or 1


def _chiudi_card(p: dict, esito: str, pt: int, cond: str = "", params: tuple = ()) -> dict | None:
    """La card in corso finisce (giusto, tentativi, tempo, passo): i punti si sommano; se era l'ultima la partita
    finisce (record), se no «pausa» con la soluzione in vista, poi la card dopo (prossima_card)."""
    st = dict(p["stato_gioco"] or {})
    st["punti"] = list(st.get("punti", [])) + [pt]
    st["esiti"] = list(st.get("esiti", [])) + [esito]
    ultima = len(st["esiti"]) >= len(st.get("giocatori", []))
    tot = sum(st["punti"])
    q = db.q(f"""UPDATE giochi_partite SET stato_gioco = %s, serie = %s, fase = %s,
                   stato = CASE WHEN %s THEN 'finita' ELSE stato END, finita = CASE WHEN %s THEN NOW() END,
                   scadenza = NOW() + make_interval(secs => %s), battito = NOW()
                 WHERE id = %s AND stato = 'aperta' AND fase = 'domanda' AND passo = %s{cond} RETURNING *""",
             (json.dumps(st), tot, "fine" if ultima else "pausa", ultima, ultima, pausa(), p["id"], p["passo"]) + params, one=True)
    if q:
        import mosse
        mosse.segna(GIOCO, q["modo"], "partita", q["id"], q["uid"], q["team_id"], card=len(st["esiti"]), indizio=int(p["passo"]),
                    bersaglio=p["a"], giusto=esito == "giusto", esito=esito)
    if q and ultima:
        q["record"] = segna_record(q["uid"], q["team_id"], q["modo"], tot)
    return q


def _chiudi_card_sicura(pid: int, esito: str, pt: int) -> dict | None:
    """Come _chiudi_card, ma se nel frattempo è uscito un indizio (il passo è cambiato) rilegge e riprova: senza,
    «Passo» o il terzo errore nell'istante di un indizio non chiudevano la card."""
    for _ in range(5):
        p = partita(pid)
        if not p or p["stato"] != "aperta" or p["fase"] != "domanda":
            return None
        q = _chiudi_card(p, esito, pt)
        if q:
            return q
    return None


def avanza(pid: int, passo: int) -> dict | None:
    """L'indizio dopo; dopo l'ultimo la card è persa (tempo). Una volta sola per passo. → la partita o None."""
    p = partita(pid)
    if not p or p["stato"] != "aperta" or p["fase"] != "domanda" or int(p["passo"]) != int(passo):
        return None
    if passo >= n_step():
        return _chiudi_card(p, "tempo", 0)
    return db.q("""UPDATE giochi_partite SET passo = passo + 1, scadenza = NOW() + make_interval(secs => %s), battito = NOW()
                   WHERE id = %s AND stato = 'aperta' AND fase = 'domanda' AND passo = %s RETURNING *""",
                (secondi(passo), pid, passo), one=True)


def prossima_card(pid: int) -> dict | None:
    """Dopo la pausa: la card col giocatore dopo (il messaggio nuovo lo manda handlers)."""
    p = partita(pid)
    if not p or p["stato"] != "aperta" or p["fase"] != "pausa":
        return None
    st = p["stato_gioco"] or {}
    i = len(st.get("esiti", []))
    return db.q("""UPDATE giochi_partite SET a = %s, passo = 1, errori = 0, visti = '[]', fase = 'domanda', message_id = NULL,
                     scadenza = NOW() + make_interval(secs => %s), battito = NOW()
                   WHERE id = %s AND stato = 'aperta' AND fase = 'pausa' RETURNING *""",
                (str(st["giocatori"][i]), secondi(0), pid), one=True)


def prova(pid: int, uid: int, testo: str) -> dict | None:
    """Un messaggio di chi gioca. → None se non è un giocatore (non conta); {"ambiguo": [nomi]} se sono più
    giocatori (non conta); {"p", "giusto", "nome", "punti", "fine_card"} se è un tentativo."""
    p = partita(pid)
    if not p or p["stato"] != "aperta" or p["fase"] != "domanda" or int(p["uid"]) != int(uid):
        return None
    trovati = riconosci(testo, p["modo"])
    if not trovati:
        return None
    if len(trovati) > 1:
        return {"ambiguo": [g["nome"] for g in trovati[:5]], "altri": max(0, len(trovati) - 5)}
    g = trovati[0]
    import mosse
    card_n = len((p.get("stato_gioco") or {}).get("esiti", [])) + 1
    if g["nome"] not in (p["visti"] or []) or g["id"] == int(p["a"]):
        mosse.segna(GIOCO, p["modo"], "partita", pid, uid, p["team_id"], card=card_n, indizio=int(p["passo"]), bersaglio=p["a"],
                    risposta=g["nome"], testo=testo, giusto=g["id"] == int(p["a"]))
    if g["id"] == int(p["a"]):
        pt = punti(int(p["passo"]))
        q = _chiudi_card(p, "giusto", pt)
        if not q:                                       # è uscito un indizio proprio adesso: si riprova sul nuovo
            return prova(pid, uid, testo)
        return {"p": q, "giusto": True, "nome": g["nome"], "punti": pt, "fine_card": True}
    if g["nome"] in (p["visti"] or []):
        return {"p": p, "giusto": False, "nome": g["nome"], "gia": True, "fine_card": False}
    tent = int(IMP.get("player.tentativi"))
    q = db.q("""UPDATE giochi_partite SET errori = errori + 1, visti = visti || %s::jsonb
                WHERE id = %s AND stato = 'aperta' AND fase = 'domanda' RETURNING *""", (json.dumps([g["nome"]]), pid), one=True)
    if not q:
        return None
    if int(q["errori"]) >= tent:
        q2 = _chiudi_card_sicura(pid, "tentativi", 0)
        return {"p": q2 or q, "giusto": False, "nome": g["nome"], "fine_card": bool(q2)}
    return {"p": q, "giusto": False, "nome": g["nome"], "fine_card": False}


def passo_card(pid: int, uid: int) -> dict:
    """«🏳️ Passo»: questa card vale 0, si va alla prossima."""
    p = partita(pid)
    if not p or int(p["uid"]) != int(uid):
        raise Errore(f"È la partita di {chi(p)}." if p else "Partita non trovata.")
    if p["stato"] != "aperta" or p["fase"] != "domanda":
        raise Errore("Questa card è già finita.")
    q = _chiudi_card_sicura(pid, "passo", 0)
    if not q:
        raise Errore("Questa card è già finita.")
    return q


def da_annunciare(pid: int) -> dict | None:
    """La partita finita, una volta sola (v8.3.3: il messaggio conclusivo in fondo alla chat). → la partita o None."""
    return db.q("""UPDATE giochi_partite SET stato_gioco = COALESCE(stato_gioco, '{}'::jsonb) || '{"annunciata": true}'::jsonb
                   WHERE id = %s AND stato = 'finita' AND NOT COALESCE(stato_gioco ? 'annunciata', FALSE) RETURNING *""",
                (pid,), one=True)


def sfida_da_annunciare(sid: int) -> dict | None:
    return db.q("""UPDATE giochi_sfide SET stato_gioco = stato_gioco || '{"annunciata": true}'::jsonb
                   WHERE id = %s AND fase = 'finita' AND NOT COALESCE(stato_gioco ? 'annunciata', FALSE) RETURNING *""",
                (sid,), one=True)


def testo_fine(p: dict) -> str:
    st = p.get("stato_gioco") or {}
    somma = " + ".join(str(x) for x in st.get("punti", [])) or "0"
    tot = int(p["serie"] or 0)
    rec = record(p["uid"], p["modo"])
    coda = " · 🏆 record!" if tot and tot >= rec else f" · record {rec}"
    import codici
    return (f"🏁 {chi(p)} · {NOME}, {MODI.get(p['modo'], p['modo']).lower()}: {somma} = {tot} punti{coda}"
            f" · partita {codici.di_partita(p)}")


def testo_fine_sfida(s: dict) -> str:
    from sfide import nome
    n1, n2 = nome(s["uid1"], s["team1"]), nome(s["uid2"], s["team2"])
    v, p_ = (n1, n2) if s["esito"] == "1" else (n2, n1)
    st = s["stato_gioco"]
    import codici
    cod = f" · sfida {codici.di_sfida(s)}"                       # v8.6.0: l'ID
    if st.get("resa"):
        return f"🏳️ {p_} si è arreso: vince {v} la sfida a {NOME} ({MODI.get(s['modo'], s['modo']).lower()}){cod}"
    return (f"🏆 {v} vince la sfida a {NOME} ({MODI.get(s['modo'], s['modo']).lower()}, al meglio di {st.get('meglio_di', 3)}): "
            f"{max(s['punti1'], s['punti2'])}–{min(s['punti1'], s['punti2'])} contro {p_}{cod}")


def riprendi() -> list[dict]:
    """All'avvio: le partite aperte riprendono; il passaggio in corso si allunga del tempo da spento (come le sfide)."""
    db.q("""UPDATE giochi_partite SET battito = NOW(),
              scadenza = GREATEST(LEAST(scadenza + (NOW() - COALESCE(battito, creata)), NOW() + INTERVAL '15 seconds'),
                                  NOW() + INTERVAL '5 seconds')
            WHERE gioco = %s AND stato = 'aperta' AND scadenza IS NOT NULL""", (GIOCO,))
    return db.q("SELECT * FROM giochi_partite WHERE gioco = %s AND stato = 'aperta' ORDER BY id", (GIOCO,), many=True) or []


# ── 1 contro 1 (giochi_sfide, gioco «player») ─────────────────────────────────

ATTIVE = ("attesa", "domanda", "rivelata")


def sfida(sid: int) -> dict | None:
    return db.q("SELECT * FROM giochi_sfide WHERE id = %s", (sid,), one=True)


def sfida_apri(uid: int, team_id: str | None, chat_id: int, modo: str = MODO_BASE) -> dict:
    import sfide
    if modo not in MODI:
        raise Errore("Livello sconosciuto.")
    if int(chat_id) >= 0:
        raise Errore("Il 1 contro 1 si lancia dal gruppo della lega.")
    if sfide.in_corso(uid):
        raise Errore("Hai già una sfida in corso o in attesa.")
    chi_c = occupato(chat_id)
    if chi_c:
        import gruppo
        raise Errore(gruppo.messaggio(chi_c))
    st = {"meglio_di": int(IMP.get("player.sfida.meglio_di")), "passo": 0, "errori": {"1": 0, "2": 0},
          "tentati": {"1": [], "2": []}, "visti": [], "gid": None, "esiti": []}
    return db.q("""INSERT INTO giochi_sfide (gioco, modo, chat_id, uid1, team1, seme, stato_gioco, scadenza)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, NOW() + make_interval(secs => %s)) RETURNING *""",
                (GIOCO, modo, chat_id, uid, team_id, secrets.token_hex(4), json.dumps(st), sfide.lobby()), one=True)


def sfida_meglio_di(sid: int, uid: int, n: int) -> dict:
    s = sfida(sid)
    if not s or int(s["uid1"]) != int(uid):
        raise Errore("Lo sceglie chi ha lanciato la sfida.")
    if n not in IMP.get("player.sfida.scelte"):
        raise Errore("Scelta non valida.")
    st = dict(s["stato_gioco"]); st["meglio_di"] = n
    q = db.q("UPDATE giochi_sfide SET stato_gioco = %s WHERE id = %s AND fase = 'attesa' RETURNING *", (json.dumps(st), sid), one=True)
    if not q:
        raise Errore("La sfida è già partita o è chiusa.")
    return q


def _nuova_card_sfida(s: dict) -> dict:
    st = dict(s["stato_gioco"])
    rng = random.Random(f"{s['seme']}:{len(st.get('esiti', []))}")
    gid = _pesca(1, set(st.get("visti", [])), rng, s["modo"] if s["modo"] in MODI else "impossibile")[0]
    st.update(gid=gid, passo=1, errori={"1": 0, "2": 0}, tentati={"1": [], "2": []}, visti=list(st.get("visti", [])) + [gid])
    return st


def sfida_accetta(sid: int, uid: int, team_id: str | None) -> dict:
    import sfide
    s = sfida(sid)
    if not s:
        raise Errore("Sfida non trovata.")
    if s["fase"] != "attesa":
        raise Errore("Questa sfida è già partita o è chiusa.")
    if int(s["uid1"]) == int(uid):
        raise Errore("Non puoi accettare la tua sfida: aspetta un altro GM.")
    if sfide.in_corso(uid):
        raise Errore("Hai già una sfida in corso o in attesa.")
    st = _nuova_card_sfida(s)
    q = db.q("""UPDATE giochi_sfide SET uid2 = %s, team2 = %s, fase = 'domanda', round = 1, stato_gioco = %s,
                  scadenza = NOW() + make_interval(secs => %s), aggiornata = NOW(), battito = NOW()
                WHERE id = %s AND fase = 'attesa' RETURNING *""", (uid, team_id, json.dumps(st), secondi(0), sid), one=True)
    if not q:
        raise Errore("Qualcuno ha accettato prima di te.")
    return q


def serve(s: dict) -> int:
    """Card da vincere: al meglio di N → N//2+1."""
    return int(s["stato_gioco"].get("meglio_di", 3)) // 2 + 1


def _chiudi_card_sfida(s: dict, chi_vince: str | None, extra: str = "") -> dict | None:
    """La card della sfida finisce: chi_vince «1», «2» o None (nessuno: non conta). Se qualcuno arriva alle card che
    servono la sfida finisce, se no «rivelata» con la soluzione, poi la card dopo."""
    st = dict(s["stato_gioco"])
    st["esiti"] = list(st.get("esiti", [])) + [chi_vince or "nessuno"]
    p1, p2 = s["punti1"] + (chi_vince == "1"), s["punti2"] + (chi_vince == "2")
    fine = max(p1, p2) >= serve(s)
    esito = ("1" if p1 > p2 else "2") if fine else None
    q = db.q(f"""UPDATE giochi_sfide SET stato_gioco = %s, punti1 = %s, punti2 = %s, esito = %s,
                      fase = %s, finita = CASE WHEN %s THEN NOW() END, aggiornata = NOW(), battito = NOW(),
                      scadenza = NOW() + make_interval(secs => %s)
                    WHERE id = %s AND fase = 'domanda' AND round = %s AND (stato_gioco->>'passo')::int = %s{extra} RETURNING *""",
                (json.dumps(st), p1, p2, esito, "finita" if fine else "rivelata", fine, pausa(), s["id"], s["round"],
                 int(s["stato_gioco"]["passo"])), one=True)
    if q:
        import mosse
        mosse.segna(GIOCO, s["modo"], "sfida", s["id"], None, card=int(s["round"]), indizio=int(s["stato_gioco"]["passo"]),
                    bersaglio=s["stato_gioco"]["gid"], esito=chi_vince or "nessuno")
    return q


def _chiudi_card_sfida_sicura(sid: int, rnd: int, chi_vince: str | None) -> dict | None:
    """Come _chiudi_card_sfida, rileggendo se nel frattempo è uscito un indizio."""
    for _ in range(5):
        s = sfida(sid)
        if not s or s["fase"] != "domanda" or int(s["round"]) != int(rnd):
            return None
        q = _chiudi_card_sfida(s, chi_vince)
        if q:
            return q
    return None


def sfida_avanza(sid: int, rnd: int, passo: int) -> dict | None:
    s = sfida(sid)
    if not s or s["fase"] != "domanda" or int(s["round"]) != rnd or int(s["stato_gioco"]["passo"]) != passo:
        return None
    if passo >= n_step():
        return _chiudi_card_sfida(s, None)
    # solo il passo (jsonb_set): riscrivere tutto lo stato letto prima cancellava un tentativo arrivato nel frattempo
    return db.q("""UPDATE giochi_sfide SET stato_gioco = jsonb_set(stato_gioco, '{passo}', to_jsonb(%s::int)),
                     scadenza = NOW() + make_interval(secs => %s), battito = NOW()
                   WHERE id = %s AND fase = 'domanda' AND round = %s AND (stato_gioco->>'passo')::int = %s RETURNING *""",
                (passo + 1, secondi(passo), sid, rnd, passo), one=True)


def sfida_prossima(sid: int, rnd: int) -> dict | None:
    s = sfida(sid)
    if not s or s["fase"] != "rivelata" or int(s["round"]) != rnd:
        return None
    st = _nuova_card_sfida(s)
    return db.q("""UPDATE giochi_sfide SET stato_gioco = %s, round = round + 1, fase = 'domanda', card_id = NULL,
                     scadenza = NOW() + make_interval(secs => %s), battito = NOW(), aggiornata = NOW()
                   WHERE id = %s AND fase = 'rivelata' AND round = %s RETURNING *""", (json.dumps(st), secondi(0), sid, rnd), one=True)


def sfida_prova(sid: int, uid: int, testo: str) -> dict | None:
    """Un messaggio di uno dei due. → None (non conta), {"ambiguo"}, o {"s", "giusto", "nome", "fine_card"}."""
    s = sfida(sid)
    if not s or s["fase"] != "domanda" or int(uid) not in (int(s["uid1"]), int(s["uid2"] or 0)):
        return None
    io = "1" if int(uid) == int(s["uid1"]) else "2"
    st = s["stato_gioco"]
    tent = int(IMP.get("player.sfida.tentativi"))
    if int(st["errori"][io]) >= tent:
        return None                                     # ha finito i tentativi di questa card
    trovati = riconosci(testo, s["modo"])
    if not trovati:
        return None
    if len(trovati) > 1:
        return {"ambiguo": [g["nome"] for g in trovati[:5]], "altri": max(0, len(trovati) - 5)}
    g = trovati[0]
    if g["nome"] not in st["tentati"][io] or g["id"] == int(st["gid"]):
        import mosse
        mosse.segna(GIOCO, s["modo"], "sfida", sid, uid, s["team1"] if io == "1" else s["team2"], card=int(s["round"]),
                    indizio=int(st["passo"]), bersaglio=st["gid"], risposta=g["nome"], testo=testo, giusto=g["id"] == int(st["gid"]))
    if g["id"] == int(st["gid"]):
        q = _chiudi_card_sfida(s, io)
        if not q:
            return sfida_prova(sid, uid, testo)
        return {"s": q, "giusto": True, "nome": g["nome"], "fine_card": True, "io": io}
    if g["nome"] in st["tentati"][io]:
        return {"s": s, "giusto": False, "gia": True, "fine_card": False, "nome": g["nome"], "io": io}
    st2 = json.loads(json.dumps(st))
    st2["errori"][io] = int(st2["errori"][io]) + 1
    st2["tentati"][io] = st2["tentati"][io] + [g["nome"]]
    q = db.q("""UPDATE giochi_sfide SET stato_gioco = %s WHERE id = %s AND fase = 'domanda' AND round = %s
                  AND (stato_gioco->>'passo')::int = %s AND stato_gioco->'errori'->>%s = %s RETURNING *""",
             (json.dumps(st2), sid, s["round"], st["passo"], io, str(st["errori"][io])), one=True)
    if not q:
        return sfida_prova(sid, uid, testo)
    if all(int(st2["errori"][x]) >= tent for x in ("1", "2")):   # tutti e due senza tentativi: card nulla
        q2 = _chiudi_card_sfida_sicura(sid, q["round"], None)
        return {"s": q2 or q, "giusto": False, "nome": g["nome"], "fine_card": bool(q2), "io": io}
    return {"s": q, "giusto": False, "nome": g["nome"], "fine_card": False, "io": io}


def sfida_arrenditi(sid: int, uid: int) -> dict:
    s = sfida(sid)
    if not s or int(uid) not in (int(s["uid1"]), int(s["uid2"] or 0)):
        raise Errore("Non è la tua sfida.")
    vince = "2" if int(uid) == int(s["uid1"]) else "1"
    q = db.q("""UPDATE giochi_sfide SET fase = 'finita', esito = %s, finita = NOW(), aggiornata = NOW(),
                  stato_gioco = stato_gioco || '{"resa": true}'::jsonb
                WHERE id = %s AND fase IN ('domanda', 'rivelata') RETURNING *""", (vince, sid), one=True)
    if not q:
        raise Errore("La sfida è già finita.")
    return q


def sfide_da_riprendere() -> list[dict]:
    db.q("""UPDATE giochi_sfide SET battito = NOW(),
              scadenza = GREATEST(LEAST(scadenza + (NOW() - COALESCE(battito, aggiornata)), NOW() + INTERVAL '15 seconds'),
                                  NOW() + INTERVAL '5 seconds')
            WHERE gioco = %s AND fase IN ('domanda', 'rivelata')""", (GIOCO,))
    return db.q(f"SELECT * FROM giochi_sfide WHERE gioco = %s AND fase IN {ATTIVE} ORDER BY id", (GIOCO,), many=True) or []


# ── la card ───────────────────────────────────────────────────────────────────

def chi(p: dict | None) -> str:
    if not p:
        return "?"
    import persone                                  # v8.9.0: «Squadra (Nome)» se la squadra ha più GM
    return persone.nome(p.get("uid"), p.get("team_id")) if p.get("team_id") else ("Dev" if config.is_dev(p["uid"]) else "?")


def _foto(gid: int) -> str | None:
    g = giocatori().get(int(gid))
    a = g["atleta"] if g else (db.q("SELECT espn_id FROM giocatori WHERE id = %s", (gid,), one=True) or {}).get("espn_id")
    f = L.foto(a) if a else None
    return os.path.abspath(f) if f else None


def scheda(gid: int) -> dict:
    """I dati di /player (shared/giocatore.dati_scheda), in memoria finché non arrivano tabellini nuovi (v8.8.0: prima
    restavano fino al riavvio)."""
    from giochi import hol
    k = ("scheda", int(gid), hol.versione_tabellini())
    if k not in _CACHE:
        for x in [x for x in _CACHE if x[0] == "scheda" and x[1] == int(gid)]:
            del _CACHE[x]
        from shared import giocatore as G
        d = G.dati_scheda(int(gid), foto_di=_foto)
        if not d:
            raise Errore("Giocatore non trovato.")
        _CACHE[k] = d
    return _CACHE[k]


def _quadratini(errori: int, giusto: bool, tent: int) -> str:
    fatti = ["❌"] * int(errori) + (["✅"] if giusto else [])
    return " ".join((fatti + ["⬜"] * tent)[:max(tent, len(fatti))])


def tentativi_txt(p: dict) -> str:
    st = p.get("stato_gioco") or {}
    giusto = p.get("fase") in ("pausa", "fine") and (st.get("esiti") or [None])[-1] == "giusto"
    return _quadratini(int(p.get("errori") or 0), giusto, int(IMP.get("player.tentativi")))


def fine_card_txt(p: dict) -> dict | None:
    """La fascia della card finita (fase pausa o fine), o None se la card è in corso."""
    if p["fase"] == "domanda" and p["stato"] == "aperta":
        return None
    nome = scheda(int(p["a"]))["nome"]
    st = p.get("stato_gioco") or {}
    esito = (st.get("esiti") or [None])[-1] if p["fase"] in ("pausa", "fine") else None
    pt = (st.get("punti") or [0])[-1] if st.get("punti") else 0
    if esito == "giusto":
        return {"giusto": True, "testo": f"✅ Era {nome} · +{pt} punti al {p['passo']}° indizio"}
    if esito == "tentativi":
        return {"giusto": False, "testo": f"❌ Tentativi finiti · era {nome}"}
    if esito == "tempo":
        return {"giusto": False, "testo": f"⌛ Tempo finito · era {nome}"}
    if esito == "passo":
        return {"giusto": False, "testo": f"🏳️ Passo · era {nome}"}
    return {"giusto": False, "testo": f"Partita chiusa · era {nome}"}


def _base(gid: int, passo: int) -> dict:
    d = dict(scheda(int(gid)))
    seq = sequenza()
    passo = max(1, min(passo, len(seq)))           # una partita iniziata con più step (cambiata la sequenza)
    d.update(svelati=[k for campi, _n in seq[:passo] for k in campi], nuovi=seq[passo - 1][0], indizio=passo,
             indizi=len(seq), punti=punti(passo))
    return d


def carta(p: dict) -> dict:
    n = int(p["passo"])
    d = _base(int(p["a"]), n)
    i, tot = n_card(p)
    if p["fase"] != "domanda":
        i = len((p.get("stato_gioco") or {}).get("esiti", []))
    d.update(tentativi=tentativi_txt(p), chi=chi(p), card=f"{max(i, 1)} / {tot} · {MODI.get(p['modo'], p['modo']).upper()}",
             totale=int(p["serie"] or 0))
    f = fine_card_txt(p)
    if f:
        d["fine"] = f
    return d


def didascalia(p: dict) -> str:
    i, tot = n_card(p)
    if p["stato"] == "aperta" and p["fase"] == "domanda":
        n = int(p["passo"])
        dopo = f" · poi: {nome_step(n + 1).lower()}" if n < n_step() else ""
        resti = int(IMP.get("player.tentativi")) - int(p["errori"] or 0)
        return (f"🕵️ Gioca {chi(p)} · {MODI.get(p['modo'], p['modo']).lower()} · giocatore {i} di {tot} · scrivi il nome in chat · {resti} "
                f"{'tentativo' if resti == 1 else 'tentativi'} · indizio {n}: {nome_step(n).lower()}{dopo}")
    f = fine_card_txt(p)
    testo = f["testo"] if f else "partita chiusa"
    if p["stato"] == "aperta":
        return f"🕵️ {chi(p)} · {testo} · totale {p['serie']} · tra poco il giocatore {len(p['stato_gioco']['esiti']) + 1} di {tot}"
    st = p.get("stato_gioco") or {}
    somma = " + ".join(str(x) for x in st.get("punti", [])) or "0"
    return f"🕵️ {chi(p)} · {testo}\n🏁 Partita finita: {somma} = {p['serie']} punti"


def carta_sfida(s: dict) -> dict:
    from sfide import nome
    st = s["stato_gioco"]
    n = int(st["passo"])
    d = _base(int(st["gid"]), n)
    n1, n2 = nome(s["uid1"], s["team1"]), nome(s["uid2"], s["team2"])
    tent = int(IMP.get("player.sfida.tentativi"))
    rivelata = s["fase"] in ("rivelata", "finita")
    ult = (st.get("esiti") or [None])[-1] if rivelata else None
    d.update(chi=None, sfida={"punteggio": f"{n1} {s['punti1']} – {s['punti2']} {n2}",
                              "tentativi": f"{n1} {_quadratini(st['errori']['1'], ult == '1', tent)}   ·   "
                                           f"{n2} {_quadratini(st['errori']['2'], ult == '2', tent)}",
                              "card": f"GIOCATORE {s['round']}",
                              "meglio_di": f"{MODI.get(s['modo'], s['modo']).upper()} · AL MEGLIO DI {st.get('meglio_di', 3)}"})
    if rivelata or s["fase"] in ("annullata",):
        nome_g = scheda(int(st["gid"]))["nome"]
        if st.get("resa"):
            vince = n1 if s["esito"] == "1" else n2
            testo = f"🏳️ {n2 if s['esito'] == '1' else n1} si arrende · vince {vince} · era {nome_g}"
            d["fine"] = {"giusto": False, "testo": testo}
        elif ult in ("1", "2"):
            d["fine"] = {"giusto": True, "testo": f"✅ {n1 if ult == '1' else n2} lo indovina: era {nome_g}"}
        else:
            d["fine"] = {"giusto": False, "testo": f"🤷 Nessuno lo indovina: era {nome_g} · non conta"}
        if s["fase"] == "finita":
            v = n1 if s["esito"] == "1" else n2
            d["sfida"]["verdetto"] = f"🏆 Vince {v} · {max(s['punti1'], s['punti2'])} a {min(s['punti1'], s['punti2'])}"
    return d


def didascalia_sfida(s: dict) -> str:
    from sfide import nome
    st = s["stato_gioco"]
    n1, n2 = nome(s["uid1"], s["team1"]), nome(s["uid2"], s["team2"])
    testa = (f"⚔️ {n1} {s['punti1']} – {s['punti2']} {n2} · {MODI.get(s['modo'], s['modo']).lower()} · al meglio di "
             f"{st.get('meglio_di', 3)} · giocatore {s['round']}")
    if s["fase"] == "domanda":
        n = int(st["passo"])
        return f"{testa} · scrivete il nome in chat, vince la card chi lo indovina per primo · indizio {n}: {nome_step(n).lower()}"
    if s["fase"] == "finita":
        v = n1 if s["esito"] == "1" else n2
        return f"{testa}\n🏆 Vince {v}!"
    return f"{testa} · tra poco il giocatore dopo"


def immagine(d: dict) -> bytes:
    import typst
    fonts = [x for x in ("/usr/share/fonts",) if os.path.isdir(x)]
    return typst.compile(TPL, root="/", format="png", ppi=150, font_paths=fonts,
                         sys_inputs={"dati": json.dumps(d, ensure_ascii=False, default=str)})
