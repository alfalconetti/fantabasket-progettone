"""
/xpartita (v7.47.0, Luca 01/12; mockup approvato): /partita con i fantapunti attesi (xFP) per chi deve ancora giocare,
il punteggio proiettato e la probabilità di vittoria. Stessa immagine di /partita (partita.typ) con la filigrana
«PROIEZIONE», gli xFP in corsivo viola e nel tabellone il punteggio vero di adesso e la barra delle probabilità.

xFP di un giocatore (`xfp`): media pesata delle sue partite della stagione (0 minuti non contano), le ultime 5 ×3,
dalla 6ª alla 10ª dall'ultima ×2, le altre ×1 (gli stessi pesi degli scenari, scenari.peso). A inizio stagione si
mescola con la media della stagione scorsa, che vale PRIOR partite finte e sparisce a PRIOR_FINO partite giocate.
Il singolo xFP si arrotonda al quarto (una partita vale multipli di 0,25: Luca, 01/12).

Solo la giornata in corso, o la prossima se nessuna è in corso (Luca, 01/12): la prima della stagione non ancora
calcolata. Argomenti: niente (la tua squadra), SQUADRA, o SQUADRA SQUADRA se si affrontano in quella giornata.

Il «Conta» atteso segue il calcolo (calcolo.punteggio_giocatori): la media delle partite della giornata, le vere per
quelle giocate e gli xFP per quelle che mancano (una partita in corso: i punti di adesso più gli xFP della parte che
manca), all'ottavo; senza partite da giocare il numero vero del calcolo (media per le squadre a media, 0). Out o
sospeso adesso: le partite che mancano non le gioca. FADD prevista: un titolare che non ha giocato e non giocherà
(0 e indisponibile adesso) lascia il posto al primo panchinaro del suo ruolo, come la FADD vera. Questionable e
gli altri: xFP pieni (Luca, 01/12).

Compagni Out (`compagni_out`, v7.50.0, Luca 03/12, dopo strumenti/correzione_assenze.py: la variante «A10»): per ogni
compagno della sua squadra NBA che è Out (o sospeso) nell'ultimo snapshot, è della rotazione (in stagione almeno
ROT_MINUTI minuti e ROT_FP fantapunti di media, su almeno 3 partite) e ha giocato in almeno una delle ultime
RECENTI partite della squadra, ogni partita da giocare vale b fantapunti in più (chi manca da più tempo è già nella
media pesata). b è dinamico (`b_assente`, Luca 03/12: «anche questo 1,75 dovrebbe essere dinamico»): ricalcolato una
volta al giorno sulle partite della stagione (quanto si supera la propria media pesata per ogni compagno della
rotazione assente di recente: minimi quadrati), mescolato con B_PARTENZA che vale B_PESO assenze (così con pochi dati
non si fida), tra 0 e B_MAX. strumenti/correzione_assenze.py usa la stessa funzione.

Probabilità di vittoria (`probabilita`): SIMULAZIONI giri delle partite NBA che mancano, ogni partita estratta da
una normale con gli xFP del giocatore e la sua deviazione pesata per k (in corso: per la parte che manca), poi esito
come calcolo.esito (bonus casa, scarto, supplementari con la panchina in ordine, pari → trasferta).

Out che rientrano e k (v7.51.0, Luca 03/12, dopo strumenti/calibra_probabilita.py: chi era Out alla vigilia poi ha
giocato più di una volta su due, e /xpartita era troppo sicura; «non voglio numeri fissi magici ma numeri ricalcolati
con metodo»). Chi è Out salta le partite fino al giorno del report (v8.32.0: solo la prossima, se la voce di ESPN è
più nuova dell'ultima partita della sua squadra, e quelle prima del rientro previsto); le altre le gioca con la quota di rientro: a
ogni giro o gioca (e niente FADD), o fa 0 e c'è la FADD prevista. La quota (`stime`) = dei titolari del fanta Out
alla vigilia delle giornate convalidate, quanti hanno poi giocato almeno una partita della giornata, (rientrati + 1)
/ (Out + 2) (Laplace: con pochi casi resta vicina al 50%). k = la dispersione di (fantapunti − xFP) / deviazione delle
partite (dalla 6ª) dei giocatori schierati, con le sole partite prima: 1 se la deviazione del motore è giusta.
Tutti e due ricalcolati una volta al giorno, come b.
"""
import html
import logging
import math
import random

import config
import db
from numeri import esatto, ottavi, testo as tp

logger = logging.getLogger(__name__)

SIMULAZIONI = 10000
PRIOR, PRIOR_FINO = 10.0, 20        # la stagione scorsa vale 10 partite, che calano fino a 0 a 20 partite giocate
DEV_MINIMA = 0.35                    # senza partite per la deviazione: il 35% della media
FINITA, SALTATE = "STATUS_FINAL", ("STATUS_POSTPONED", "STATUS_CANCELED")
FUORI = ("Out", "Suspension")


def _adesso():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


def quarti(x: float) -> float:
    return round(x * 4) / 4


def _media_dev(v: list[float]) -> tuple[float, float]:
    import scenari
    w = [scenari.peso(len(v) - 1 - i) for i in range(len(v))]
    tot = sum(w)
    mu = sum(x * p for x, p in zip(v, w)) / tot
    return mu, math.sqrt(sum(p * (x - mu) ** 2 for x, p in zip(v, w)) / tot)


def partite_stagione(atleti: list[str], stagione: str, prima) -> dict[str, list[float]]:
    """{atleta: [fantapunti]} delle partite giocate della stagione prima di `prima`, in ordine."""
    righe = db.q("""SELECT t.atleta, t.fp FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                    WHERE t.atleta = ANY(%s) AND p.stagione = %s AND p.tipo = ANY(%s) AND p.inizio < %s
                      AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0) ORDER BY p.inizio""",
                 (list(atleti), stagione, [2, 5], prima), many=True) or []
    out: dict[str, list[float]] = {}
    for r in righe:
        out.setdefault(r["atleta"], []).append(float(r["fp"] or 0))
    return out


def stima(adesso: list[float], prima: list[float]) -> dict:
    """xFP (media), deviazione e partite di quest'anno da quelle di quest'anno e della scorsa."""
    n = len(adesso)
    mu_prima, sd_prima = _media_dev(prima) if prima else (None, None)
    if n:
        mu, sd = _media_dev(adesso)
        tot = sum(__import__("scenari").peso(n - 1 - i) for i in range(n))
        k = PRIOR * max(0.0, 1 - n / PRIOR_FINO) if mu_prima is not None else 0.0
        mu = (mu * tot + mu_prima * k) / (tot + k) if k else mu
        if n < 5:
            sd = sd_prima if sd_prima else DEV_MINIMA * mu
    elif mu_prima is not None:
        mu, sd = mu_prima, sd_prima
    else:
        return {"mu": 0.0, "sd": 0.0, "n": 0}
    return {"mu": mu, "sd": max(sd or 0.0, 0.0), "n": n}


def xfp(atleti: list[str], stagione: str, prima) -> dict[str, dict]:
    atleti = [a for a in dict.fromkeys(atleti) if a]
    if not atleti:
        return {}
    ora = partite_stagione(atleti, stagione, prima)
    scorsa = partite_stagione(atleti, str(int(stagione) - 1), prima)
    return {a: stima(ora.get(a, []), scorsa.get(a, [])) for a in atleti}


def trascorso(p: dict) -> float:
    """Quanta parte della partita NBA in corso è passata (0–1), da periodo e orologio."""
    st, per = p.get("stato") or "", int(p.get("periodo") or 1)
    if st == "STATUS_HALFTIME":
        return 0.5
    if per > 4:
        return 0.97
    if st == "STATUS_END_PERIOD":
        return min(per / 4, 0.97)
    try:
        m, sec = (p.get("orologio") or "12:00").split(":")
        resto = (int(m) + float(sec) / 60) / 12
    except ValueError:
        resto = 0.5
    return min(max((per - 1 + (1 - resto)) / 4, 0.0), 0.97)


B_PARTENZA, B_PESO, B_MAX = 1.75, 200.0, 4.0        # 1,75: la stima del 03/12 (strumenti/correzione_assenze.py)
ROT_MINUTI, ROT_FP, RECENTI = 20.0, 15.0, 10
_B_CACHE: dict = {}


def scarti_assenze(stagione: str, prima=None) -> list[tuple[float, float]]:
    """[(fantapunti − media pesata, quanti compagni della rotazione assenti di recente)] per ogni partita giocata della
    stagione (dalla 6ª di ogni giocatore, prima di `prima`). Assente: in squadra in quel periodo, non a referto, della
    rotazione con le partite fino a lì, e ha giocato in una delle ultime RECENTI della squadra."""
    import scenari
    partite = db.q("""SELECT espn_id, casa, trasferta FROM nba_partite WHERE stagione = %s AND tipo = ANY(%s)
                      AND stato = %s""" + (" AND inizio < %s" if prima else "") + " ORDER BY inizio",
                   (stagione, [2, 5], FINITA) + ((prima,) if prima else ()), many=True) or []
    tab = db.q("""SELECT t.partita, t.atleta, t.squadra, t.fp, t.minuti, t.giocato FROM nba_tabellini t
                  JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE p.stagione = %s AND p.tipo = ANY(%s) AND p.stato = %s""" + (" AND p.inizio < %s" if prima else ""),
               (stagione, [2, 5], FINITA) + ((prima,) if prima else ()), many=True) or []
    per, referto = {}, {}
    for t in tab:
        referto.setdefault((t["partita"], t["squadra"]), set()).add(t["atleta"])
        if t["giocato"] and not (float(t["fp"] or 0) == 0 and not t["minuti"]):
            per.setdefault((t["partita"], t["squadra"]), {})[t["atleta"]] = (float(t["fp"] or 0), float(t["minuti"] or 0))
    serie = [(sq, per[(p["espn_id"], sq)], referto.get((p["espn_id"], sq), set()))
             for p in partite for sq in (p["casa"], p["trasferta"]) if (p["espn_id"], sq) in per]
    periodi: dict = {}
    for i, (sq, g, _r) in enumerate(serie):
        for a in g:
            periodi[(a, sq)] = (periodi[(a, sq)][0], i) if (a, sq) in periodi else (i, i)
    per_sq: dict = {}
    for (a, sq), pp in periodi.items():
        per_sq.setdefault(sq, []).append((a, pp))
    cum, storia, giocate, out = {}, {}, {}, []
    rot = lambda a: a in cum and cum[a][2] >= 3 and cum[a][1] / cum[a][2] >= ROT_MINUTI and cum[a][0] / cum[a][2] >= ROT_FP
    for i, (sq, g, a_ref) in enumerate(serie):
        ultime = giocate.get(sq, [])[-RECENTI:]
        n_ass = sum(1 for a, (p0, p1) in per_sq.get(sq, []) if p0 <= i <= p1 and a not in a_ref and rot(a)
                    and any(a in gg for gg in ultime))
        for x, (fp, _mi) in g.items():
            h = storia.get(x, [])
            if len(h) >= 5:
                w = [scenari.peso(len(h) - 1 - j) for j in range(len(h))]
                out.append((fp - sum(v * q for v, q in zip(h, w)) / sum(w), float(n_ass)))
        giocate.setdefault(sq, []).append(set(g))
        for x, (fp, mi) in g.items():
            storia.setdefault(x, []).append(fp)
            c = cum.setdefault(x, [0.0, 0.0, 0])
            c[0] += fp; c[1] += mi; c[2] += 1
    return out


def b_assente(stagione: str, prima=None, partenza: float = B_PARTENZA) -> tuple[float, int]:
    """(b, quante partite con assenti l'hanno stimato): minimi quadrati mescolati con `partenza`, tra 0 e B_MAX.
    In memoria per giorno (il bot lo calcola alla prima /xpartita del giorno)."""
    from datetime import datetime, timezone
    chiave = (stagione, (prima or datetime.now(timezone.utc)).date(), partenza)
    if chiave not in _B_CACHE:
        rr = scarti_assenze(stagione, prima)
        num = sum(r * f for r, f in rr)
        den = sum(f * f for _r, f in rr)
        b = (num + B_PESO * partenza) / (den + B_PESO)
        _B_CACHE.clear()
        _B_CACHE[chiave] = (min(max(b, 0.0), B_MAX), sum(1 for _r, f in rr if f))
    return _B_CACHE[chiave]


_STIME_CACHE: dict = {}


def report_al(momento) -> tuple[dict[str, str], object]:
    """({atleta: stato}, giorno) dell'ultimo report infortuni fino a `momento`."""
    ult = db.q("SELECT MAX(preso) AS p FROM nba_infortuni WHERE preso <= %s", (momento,), one=True)
    if not ult or not ult["p"]:
        return {}, None
    righe = db.q("SELECT atleta, stato, giorno FROM nba_infortuni WHERE preso = %s", (ult["p"],), many=True) or []
    return {r["atleta"]: r["stato"] for r in righe}, (righe[0]["giorno"] if righe else None)


def stime(stagione: str, prima=None) -> dict:
    """{quota, out, rientrati, k, partite} (v7.51.0): quota di rientro degli Out e k, coi soli dati prima di `prima`.
    In memoria per giorno (il bot le calcola alla prima /xpartita del giorno), come b_assente."""
    from datetime import datetime, timezone
    prima = prima or datetime.now(timezone.utc)
    chiave = (stagione, prima.date())
    if chiave not in _STIME_CACHE:
        _STIME_CACHE.clear()
        _STIME_CACHE[chiave] = _calcola_stime(stagione, prima)
    return _STIME_CACHE[chiave]


def _calcola_stime(stagione: str, prima) -> dict:
    """Quota: dei titolari Out alla vigilia (un minuto prima della prima partita NBA) delle giornate convalidate e
    finite prima, quanti hanno giocato almeno una partita della giornata; (rientrati + 1) / (Out + 2). k: dispersione
    di (fantapunti − xFP) / deviazione delle partite dalla 6ª dei giocatori schierati in quelle giornate."""
    from datetime import timedelta
    import risultati as R
    conv = db.q("SELECT DISTINCT giornata FROM lega_risultati WHERE stagione = %s AND convalidato IS NOT NULL",
                (stagione,), many=True) or []
    out = rientrati = 0
    schierati: set[str] = set()
    for n in sorted(r["giornata"] for r in conv):
        g = db.giornata(stagione, n)
        if not g or not g.get("prima_partita") or g["prima_partita"] >= prima or g["al"] >= prima.date():
            continue
        inf, _giorno = report_al(g["prima_partita"] - timedelta(minutes=1))
        giocano = {sq for p in db.partite_nba(g["dal"], g["al"]) if p["stato"] not in SALTATE for sq in (p["casa"], p["trasferta"])}
        c = R.calcola(stagione, n)
        for t in c["squadre"].values():
            schierati.update(y["atleta"] for y in t["quintetto"] + t["panchina"] if y.get("atleta"))
            for y in t["quintetto"]:
                a = y.get("atleta")
                p = c["punti"].get(a) or {} if a else {}
                if a and p.get("squadra") in giocano and inf.get(a) in FUORI:
                    out += 1
                    rientrati += p.get("come") == "partite"
    k, partite = _k(stagione, prima, schierati)
    return {"quota": (rientrati + 1) / (out + 2), "out": out, "rientrati": rientrati, "k": k, "partite": partite}


def _k(stagione: str, prima, atleti: set[str]) -> tuple[float, int]:
    """(k, quante partite): radice della media di ((fantapunti − xFP) / deviazione)², con xFP e deviazione di stima
    sulle sole partite prima (dalla 6ª); 1 senza dati."""
    if not atleti:
        return 1.0, 0
    ora = partite_stagione(list(atleti), stagione, prima)
    scorsa = partite_stagione(list(atleti), str(int(stagione) - 1), prima)
    z2 = []
    for a, xs in ora.items():
        for i in range(5, len(xs)):
            st = stima(xs[:i], scorsa.get(a, []))
            if st["sd"] > 0:
                z2.append(((xs[i] - st["mu"]) / st["sd"]) ** 2)
    return (math.sqrt(sum(z2) / len(z2)), len(z2)) if z2 else (1.0, 0)


def compagni_out(squadre: list[str], stagione: str, prima) -> dict[str, list[str]]:
    """{squadra NBA: [nomi dei compagni della rotazione Out adesso, che hanno giocato in una delle ultime RECENTI]}."""
    squadre = [x for x in dict.fromkeys(squadre) if x]
    if not squadre:
        return {}
    ultimo = db.q("SELECT MAX(giorno) AS g FROM nba_infortuni", one=True)
    if not ultimo or not ultimo["g"]:
        return {}
    out_ora = {r["atleta"]: r["nome"] for r in (db.q("""SELECT DISTINCT atleta, nome FROM nba_infortuni
                                                         WHERE giorno = %s AND stato = ANY(%s)""",
                                                      (ultimo["g"], list(FUORI)), many=True) or [])}
    if not out_ora:
        return {}
    res: dict[str, list[str]] = {}
    for sq in squadre:
        ultime = db.q("""SELECT espn_id FROM nba_partite WHERE stagione = %s AND tipo = ANY(%s) AND stato = %s
                         AND %s IN (casa, trasferta) AND inizio < %s ORDER BY inizio DESC LIMIT %s""",
                      (stagione, [2, 5], FINITA, sq, prima, RECENTI), many=True) or []
        recenti = {r["atleta"] for r in (db.q("""SELECT DISTINCT atleta FROM nba_tabellini WHERE partita = ANY(%s)
                                                  AND squadra = %s AND giocato AND minuti > 0""",
                                               ([u["espn_id"] for u in ultime], sq), many=True) or [])}
        cand = [a for a in recenti if a in out_ora]
        if not cand:
            continue
        medie = db.q("""SELECT t.atleta, AVG(t.minuti) AS mi, AVG(t.fp) AS fp, COUNT(*) AS n FROM nba_tabellini t
                        JOIN nba_partite p ON p.espn_id = t.partita
                        WHERE t.atleta = ANY(%s) AND p.stagione = %s AND p.tipo = ANY(%s) AND p.inizio < %s
                          AND t.giocato AND t.minuti > 0 GROUP BY t.atleta""", (cand, stagione, [2, 5], prima), many=True) or []
        rot = [out_ora[m["atleta"]] for m in medie
               if m["n"] >= 3 and float(m["mi"]) >= ROT_MINUTI and float(m["fp"]) >= ROT_FP]
        if rot:
            res[sq] = sorted(rot)
    return res


def _giocatore(riga: dict, x: dict | None, giorni: list, partite_giorno: dict, tab: dict, inf: dict, vero: dict,
               bonus_out: float = 0.0, rientro: dict | None = None) -> dict:
    """{vere: [fp], attese: [(media, dev)], fuori, forse, quota} di un giocatore nella giornata; aggiunge gli xFP alle
    celle. Out con `rientro` ({quota, giorno} del report): le partite fino al giorno del report «out», quelle dopo in
    `forse` (le gioca con la quota).
    v8.32.0 (Luca, 16/12: lo snapshot del mattino è ancora lo stato della sera prima): con la data della voce di ESPN
    (`rientro["info"][atleta]["aggiornato"]`) salta di sicuro solo la prima partita da giocare, e solo se la voce è
    stata aggiornata dopo l'inizio dell'ultima partita della sua squadra (`rientro["ultime"]`): è il report per la
    prossima. Una voce più vecchia è uno stato rimasto: tutte con la quota. Col rientro previsto da ESPN, le partite
    prima di quel giorno le salta di sicuro. Senza la data (snapshot di prima) come prima: fino al giorno del report."""
    a, sq = riga["_a"], riga["nba"]
    fuori = inf.get(a) in FUORI
    vere, attese, forse = [], [], []
    quota = (rientro or {}).get("quota") or 0.0
    giorno = (rientro or {}).get("giorno")
    info = ((rientro or {}).get("info") or {}).get(a) or {}
    agg, ritorno = info.get("aggiornato"), info.get("rientro")
    ultima = ((rientro or {}).get("ultime") or {}).get(sq)
    fresco = agg is not None and (ultima is None or agg > ultima)
    prima_fatta = False
    for d, cella in zip(giorni, riga["celle"]):
        p = partite_giorno.get((sq, d)) if sq else None
        if not p or p["stato"] in SALTATE:
            continue
        t = tab.get((a, d))
        giocato = bool(t and t.get("giocato") and not (float(t["fp"] or 0) == 0 and not t.get("minuti")))
        if p["stato"] == FINITA:
            if giocato:
                vere.append(float(t["fp"]))
            continue
        if fuori and rientro is not None and p["stato"] == "STATUS_SCHEDULED":
            if agg is None:                               # snapshot senza la data di ESPN: come prima
                certo = bool(giorno and d <= giorno)
            else:
                certo = bool(ritorno and d < ritorno) or (fresco and not prima_fatta)
            prima_fatta = True
            if certo or not quota or not x:
                cella["out"] = True                       # la salta: è nel report di oggi
            else:
                forse.append((x["mu"] + bonus_out, x["sd"]))
                cella["x"], cella["quota"] = tp(quarti(x["mu"] + bonus_out)), f"{round(quota * 100)}%"
            continue
        if fuori or not x:
            continue
        if p["stato"] == "STATUS_SCHEDULED":
            attese.append((x["mu"] + bonus_out, x["sd"]))
            cella["x"] = tp(quarti(x["mu"] + bonus_out))
        else:                                             # in corso: i punti di adesso più la parte che manca
            f = trascorso(p)
            ora = float(t["fp"] or 0) if t and t.get("giocato") else 0.0
            attese.append((ora + (x["mu"] + bonus_out) * (1 - f), x["sd"] * math.sqrt(1 - f)))
    return {"vere": vere, "attese": attese, "fuori": fuori, "vero": vero, "forse": forse, "quota": quota if forse else 0.0}


def _atteso(g: dict) -> float:
    v = g["vere"] + [quarti(m) for m, _ in g["attese"]]
    return ottavi(sum(v) / len(v)) if v else float(g["vero"].get("fp", 0.0))


def _se_gioca(g: dict) -> float:
    """Il «Conta» atteso di un Out se rientra: le sue partite vere e gli xFP delle partite dopo il report."""
    v = g["vere"] + [quarti(m) for m, _ in g["attese"] + g.get("forse", [])]
    return ottavi(sum(v) / len(v)) if v else 0.0


def _estrai(g: dict, rng: random.Random, k: float = 1.0, gioca: bool | None = None) -> float:
    """Un giro: le partite vere più le attese estratte (deviazione per k). Un Out che può rientrare gioca le sue
    partite dopo il report con la sua quota (o come dice `gioca`), se no vale il fisso (0)."""
    att = g["attese"]
    if g.get("forse"):
        if gioca is None:
            gioca = rng.random() < g["quota"]
        if gioca:
            att = att + g["forse"]
    if not att:
        return g["fisso"]
    v = g["vere"] + [rng.gauss(m, s * k) for m, s in att]
    return sum(v) / len(v)


def _attesi(righe: list, c: dict, giorni, partite_giorno, tab, inf, x: dict, assenti: dict | None, rientro: dict | None) -> list[dict]:
    """Per ogni riga i punti veri e attesi del giocatore (`fisso`: quello che porta se non ci sono sorprese)."""
    gg = []
    for i, riga in enumerate(righe):
        a = riga["_a"]
        extra = (assenti or {}).get("b", 0.0) * len((assenti or {}).get(riga.get("nba"), []))
        g = _giocatore(riga, x.get(a), giorni, partite_giorno, tab, inf, (c["punti"].get(a) or {}) if a else {}, extra,
                       rientro) if a else {"vere": [], "attese": [], "fuori": False, "vero": {}, "forse": [], "quota": 0.0}
        g["fisso"] = _atteso(g) if a else 0.0
        g["riga"], g["titolare"] = riga, i < 5
        gg.append(g)
    return gg


def _fadd_attesa(tit: list, pan: list, inf, fadd: dict | None):
    """Chi esce e chi entra: la FADD vera, già decisa; o prevista (non ha giocato, non giocherà, indisponibile)."""
    if fadd:
        esce = next((g for g in tit if g["riga"]["_a"] == fadd["esce"].get("atleta")), None)
        entra = next((g for g in pan if g["riga"]["_a"] == fadd["entra"].get("atleta")), None)
        return esce, entra
    esce = next((g for g in tit if g["riga"]["_a"] and not g["vere"] and not g["attese"]
                 and g["vero"].get("come") == "zero" and inf.get(g["riga"]["_a"]) and inf.get(g["riga"]["_a"]) != "Probable"), None)
    entra = next((g for g in pan if not g.get("doppio") and esce and g["riga"]["_ruolo"] == esce["riga"]["_ruolo"]), None) if esce else None
    return (esce if entra else None), entra


def _scrivi_conta(gg: list, tit: list, esce, entra, se_gioca, q_esce: float) -> None:
    """Cosa scrivere nella colonna «Punti effettivi» di ogni riga."""
    for g in gg:
        riga = g["riga"]
        if g is esce and se_gioca:
            riga["conta"], riga["tag"], riga["quota"] = tp(_se_gioca(g)), "xforse", f"{round(q_esce * 100)}%"
        elif g is entra and se_gioca:
            riga["conta"], riga["tag"], riga["quota"] = tp(g["fisso"]), "xse", f"{round((1 - q_esce) * 100)}%"
        elif g is esce:
            riga["conta"], riga["tag"] = "—", "esce"
        elif g.get("forse") and any(g is h for h in tit):
            riga["conta"], riga["tag"], riga["quota"] = tp(_se_gioca(g)), "xforse", f"{round(g['quota'] * 100)}%"
        elif g is entra:
            riga["conta"], riga["tag"] = tp(g["fisso"]), "xentra" if g["attese"] else "entra"
        elif g in tit and riga["tag"] not in ("vuoto",):
            riga["conta"] = tp(g["fisso"])
            riga["tag"] = "x" if g["attese"] else ("media" if g["vero"].get("come") == "media" else "")
        elif not g["titolare"] and riga["tag"] not in ("ceduto", "doppio"):
            riga["conta"], riga["tag"] = "", ""            # i supplementari attesi non si scrivono (sono nella probabilità)


def squadra(sq: dict, sq_calc: dict, c: dict, giorni, partite_giorno, tab, inf, x: dict, assenti: dict | None = None,
            rientro: dict | None = None) -> dict:
    """Titolari e panchina attesi di una squadra (FADD prevista compresa); scrive conta e tag nelle righe. Con
    `rientro` (v7.51.0) gli Out possono rientrare: se quello della FADD prevista rientra, la FADD non c'è ("se_gioca":
    titolari e panchina di quel caso). (v9.4.20: divisa in funzioni più piccole, stesso risultato.)"""
    gg = _attesi(sq["righe"], c, giorni, partite_giorno, tab, inf, x, assenti, rientro)
    tit, pan = gg[:5], gg[5:]
    titolari_a = {g["riga"]["_a"] for g in tit if g["riga"]["_a"]}
    for g in pan:                                          # come calcolo.punteggio_squadra: doppio a 0, ceduto fuori
        if g["riga"]["_a"] and g["riga"]["_a"] in titolari_a:
            g.update(fisso=0.0, attese=[], vere=[], doppio=True)
    pan = [g for g in pan if not g["riga"]["_ceduto"]]
    fadd = sq_calc.get("fadd")
    esce, entra = _fadd_attesa(tit, pan, inf, fadd)
    se_gioca = None
    if esce and entra:
        if esce.get("forse"):                              # v7.51.0: se rientra, niente FADD
            se_gioca = {"tit": tit, "pan": pan, "esce": esce}
        tit = [entra if g is esce else g for g in tit]
        pan = [g for g in pan if g is not entra]
    q_esce = esce["quota"] if se_gioca else 0.0
    _scrivi_conta(gg, tit, esce, entra, se_gioca, q_esce)

    # totale atteso: un Out che può rientrare vale quota × «se gioca» + il resto × «se no» (0, o chi entra con la FADD)
    def atteso(g: dict) -> float:
        if se_gioca and g is entra:
            return q_esce * _se_gioca(esce) + (1 - q_esce) * g["fisso"]
        if g.get("forse"):
            return g["quota"] * _se_gioca(g) + (1 - g["quota"]) * g["fisso"]
        return g["fisso"]
    return {"tit": tit, "pan": pan, "se_gioca": se_gioca,
            "fadd": (esce, entra) if esce and entra and not fadd and not se_gioca else None,
            "fadd_forse": (esce, entra) if se_gioca else None,
            "totale": esatto(sum(atteso(g) for g in tit))}


def probabilita(casa: dict, trasf: dict, bonus: float, n: int = SIMULAZIONI, seme: str = "",
                k: float = 1.0) -> tuple[float, float]:
    """A ogni giro: se l'Out della FADD prevista rientra (con la sua quota) titolari e panchina senza FADD; ogni
    partita attesa con la deviazione per k."""
    from shared import regole
    scarto, quanti = float(regole.scarto_minimo()), regole.giocatori_panchina()
    rng = random.Random(seme)
    vinte = 0
    for _ in range(n):
        lati = []
        for sq in (casa, trasf):
            alt = sq.get("se_gioca")
            if alt and rng.random() < alt["esce"]["quota"]:
                lati.append((alt["tit"], alt["pan"], alt["esce"]))
            else:
                lati.append((sq["tit"], sq["pan"], None))
        est = lambda g, rientra: _estrai(g, rng, k, True if g is rientra else None)
        (tc, pc, ec), (tt, pt, et) = lati
        c = sum(est(g, ec) for g in tc) + bonus
        t = sum(est(g, et) for g in tt)
        j = 0
        while abs(c - t) < scarto and j < quanti:
            c += est(pc[j], ec) if j < len(pc) else 0.0
            t += est(pt[j], et) if j < len(pt) else 0.0
            j += 1
        vinte += abs(c - t) >= scarto and c > t
    return vinte / n, 1 - vinte / n


def _pct(x: float) -> int:
    """Intera, 0 e 100 solo se certe."""
    v = round(x * 100)
    return 1 if v == 0 and x > 0 else 99 if v == 100 and x < 1 else v


def _compagni_assenti(d: dict, s: str, ora) -> tuple[dict, float, int]:
    """v7.50.0: compagni della rotazione Out di recente, +b a partita per ciascuno (b stimato ogni giorno)."""
    try:
        assenti = compagni_out([rg.get("nba") for sq in d["squadre"] for rg in sq["righe"] if rg["_a"]], s, ora or _adesso())
        b_out, n_b = b_assente(s) if assenti else (0.0, 0)
        return assenti, b_out, n_b
    except Exception as err:                               # la correzione non deve mai fermare /xpartita
        logger.warning("/xpartita, compagni Out: %s", err)
        return {}, 0.0, 0


def _stime_sicure(s: str, ora) -> dict | None:
    """v7.51.0: gli Out rientrano con la quota del giorno, deviazione per k (stimati sulla stagione, come b)."""
    try:
        return stime(s, ora or _adesso())
    except Exception as err:                               # le stime non devono mai fermare /xpartita
        logger.warning("/xpartita, quota di rientro e k: %s", err)
        return None


def _note_fadd(d: dict, sq: dict, sx: dict, inf) -> None:
    if sx["fadd"]:
        esce, entra = sx["fadd"]
        d["note"].insert(0, f"FADD {sq['nome']} prevista: esce {esce['riga']['nome']} ({inf.get(esce['riga']['_a'])}), "
                            f"entra {entra['riga']['nome']} dalla panchina, stesso ruolo")
    if sx["fadd_forse"]:
        esce, entra = sx["fadd_forse"]
        d["note"].insert(0, f"FADD {sq['nome']} possibile: se {esce['riga']['nome']} ({inf.get(esce['riga']['_a'])}) non "
                            f"gioca, entra {entra['riga']['nome']} dalla panchina, stesso ruolo")


def applica(d: dict, *, s, n, giorni, partite_giorno, tab, inf, c, r, bonus, ora, giorno_inf=None, inf_info=None,
            ultime_nba=None) -> None:
    """Trasforma i dati di /partita in quelli di /xpartita. Giornata già calcolata o convalidata, o senza partite
    NBA da giocare: niente (d["proiezione"] resta assente)."""
    if d["stato"] in ("convalidata", "calcolata"):
        return
    if not any(p["stato"] != FINITA and p["stato"] not in SALTATE for p in partite_giorno.values()):
        return
    atleti = [rg["_a"] for sq in d["squadre"] for rg in sq["righe"] if rg["_a"]]
    x = xfp(atleti, s, ora)
    adesso = [sq["punti"] for sq in d["squadre"]] if d["stato"] != "da giocare" else None
    calc = (r["sc"], r["st"])
    assenti, b_out, n_b = _compagni_assenti(d, s, ora)
    st = _stime_sicure(s, ora)
    rientro = ({"quota": st["quota"], "giorno": giorno_inf, "info": inf_info or {}, "ultime": ultime_nba or {}}
               if st else None)
    k = st["k"] if st else 1.0
    sq_x = [squadra(sq, calc[i], c, giorni, partite_giorno, tab, inf, x, {**assenti, "b": b_out}, rientro)
            for i, sq in enumerate(d["squadre"])]
    pc, pt = probabilita(sq_x[0], sq_x[1], float(bonus), seme=f"{s}-{n}-{d['squadre'][0]['id']}-{d['aggiornato']}", k=k)
    for i, (sq, sx) in enumerate(zip(d["squadre"], sq_x)):
        b = float(bonus) if i == 0 else 0.0
        sq.update(totale=tp(sx["totale"]), punti=tp(esatto(sx["totale"] + b)), supp="", favorita=(pc, pt)[i] > 0.5)
        _note_fadd(d, sq, sx, inf)
    d["note"] = [nt for nt in d["note"] if not nt.startswith("Supplementari:")]
    quante = f"{SIMULAZIONI:,}".replace(",", ".")
    d["note"].insert(0, "xFP = fantapunti attesi (in corsivo viola con la ~): per ogni partita che deve ancora giocare, la media "
                        "della sua stagione con le ultime 10 partite che contano il doppio e le ultime 5 il triplo (a inizio "
                        "stagione conta anche la media della stagione scorsa, sempre meno fino a 20 partite giocate), al quarto. "
                        "Punti effettivi attesi = la media delle sue partite della giornata, quelle giocate coi punti veri e "
                        "quelle da giocare con gli xFP.")
    if st and any(g.get("forse") for sx in sq_x for g in sx["tit"] + sx["pan"] + ((sx["se_gioca"] or {}).get("tit") or [])):
        d["note"].insert(1, f"Out: salta di sicuro la prossima partita se ESPN l'ha aggiornato dopo l'ultima della sua squadra "
                            f"(e quelle prima del rientro previsto); le altre le gioca con la probabilità in "
                            f"arancione ({round(st['quota'] * 100)}% = dei titolari Out alla vigilia nelle giornate passate, "
                            f"{st['rientrati']} su {st['out']} hanno poi giocato).")
    if assenti and b_out:
        quali = "; ".join(f"{sq}: {'mancano' if len(v) > 1 else 'manca'} {', '.join(v)}" for sq, v in sorted(assenti.items()))
        d["note"].insert(1, f"Compagni Out: +{tp(b_out)} a partita per ogni compagno della rotazione assente che ha giocato in "
                            f"una delle ultime {RECENTI} della sua squadra (b stimato oggi su {n_b} partite con assenti). {quali}.")
    allargata = ""
    if st and st["partite"] and abs(k - 1) >= 0.005:
        allargata = (f", allargata ×{k:.2f}".replace(".", ",") + " (quanto sbagliano davvero gli xFP, stimato oggi su "
                     + f"{st['partite']:,}".replace(",", ".") + " partite)")
    d["note"].append(f"Probabilità di vittoria: la percentuale su {quante} simulazioni delle partite rimaste, ognuna attorno "
                     f"agli xFP del giocatore con la sua variabilità{allargata} (bonus casa, scarto e supplementari compresi). "
                     "È una proiezione, non un risultato.")
    d["supplementari"] = 0
    d["proiezione"] = {"etichetta": "PROIEZIONE · xFP", "ora": adesso, "vittoria": [_pct(pc), _pct(pt)],
                       "p": (pc, pt)}                     # v8.13.0: le probabilità esatte, per le quote delle Fantaschedine
    d["filigrana"], d["filigrana_colore"] = "PROIEZIONE", "#5F01D1"


# ── comando ────────────────────────────────────────────────────────────────────

def giornata(s: str) -> dict | None:
    """La giornata in corso, o la prossima: la prima non ancora calcolata (né convalidata)."""
    import partita
    return next((g for g in sorted(db.giornate(s), key=lambda g: g["numero"]) if not partita._stato_calcolo(s, g["numero"])), None)


async def cmd_xpartita(update, context):
    import partita
    msg = update.effective_message
    s = config.stagione()
    args = list(context.args or [])
    sq, n, err = partita.leggi_argomenti(args, config.squadre())
    if n is not None or any(a.upper() in ("Q1", "Q2") for a in args):
        await msg.reply_text("/xpartita vale solo per la giornata in corso (o la prossima): /xpartita [SQUADRA] o SQUADRA - SQUADRA.")
        return
    if err:
        await msg.reply_text(f"❌ {err}\nUso: /xpartita [SQUADRA] oppure /xpartita SQUADRA - SQUADRA")
        return
    if not sq:
        mia = config.squadra_del_gm(update.effective_user.id)
        if not mia:
            await msg.reply_text("Uso: /xpartita SQUADRA (o SQUADRA - SQUADRA).")
            return
        sq = [mia]
    g = giornata(s)
    if not g:
        await msg.reply_text("Nessuna giornata in corso o da giocare.")
        return
    p = db.partita_squadra(s, g["numero"], sq[0]["id"])
    if not p or (len(sq) == 2 and sq[1]["id"] not in (p["casa"], p["trasferta"])):
        chi = " e ".join(html.escape(x["nome"]) for x in sq)
        await msg.reply_text(f"{chi}: {'non si affrontano' if len(sq) == 2 else 'non gioca'} nella giornata {g['numero']}.",
                             parse_mode="HTML")
        return
    try:
        await partita._manda(msg, s, g["numero"], p["casa"], p["trasferta"], x=True)
    except Exception as err:
        logger.warning("/xpartita: %s", err)
        await msg.reply_text(f"❌ Non riesco a preparare la proiezione: {html.escape(str(err))[:200]}", parse_mode="HTML")


def get_handlers() -> list:
    from telegram.ext import CommandHandler
    return [CommandHandler("xpartita", cmd_xpartita)]
