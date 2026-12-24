"""
Classifica (v27, decisa con Luca il 13 e il 16/10). Solo i risultati convalidati (lega_risultati).

Punti fatti e subiti: i regolamentari col bonus casa (i supplementari decidono solo chi vince).
Ordine: vittorie; a parità (v7.9.4) prima la vincitrice della Quasi NBA Cup (🏆 accanto al nome solo se è servito), poi gli scontri diretti tra le squadre a pari (classifica avulsa, solo
vittorie e sconfitte, mai lo scarto; si riapplica ai sottogruppi ancora a pari; se tra loro non si
sono mai incontrate non conta), poi la media dei punti fatti, poi la differenza punti.

/classifica: immagine verticale (vittorie, sconfitte, punti fatti e subiti, media, striscia).
/classifica_full: immagine orizzontale con in più media delle ultime 10, migliori di giornata,
massimo e minimo, età media, record subiti, coefficiente di variazione, fantapunti, percentuali
di partite giocate, età del quintetto, scarti medi, supplementari.

«Migliore di giornata» = punteggio più alto della giornata (anche a pari merito). «Record positivi
subiti» = volte in cui l'avversario ha fatto contro di te il suo massimo della stagione; «negativi
subiti» = il suo minimo (Luca, 16/10). Roster di adesso (contratti attivi senza 10-day); quintetto
= il migliore possibile per fantapunti dal roster di adesso, uno per ruolo (PG SG SF PF C, ruoli
della stagione), non quello schierato (Luca, 16/10); fantapunti = media della stagione di ognuno
(come nel calcolo), partite giocate = sue partite che contano / partite della sua squadra NBA.
giocate_notte_per_notte (v7.15.0, Luca 15/11) è solo per il report di fine regular season: /classifica_full resta così.

/classifica_conference: la generale filtrata per conference (gli ex aequo si risolvono sulla
generale, non tra le squadre della conference); conference da config/divisions.json, chiave
"conference": {"Nome": ["A", "B", "C"], ...} (division di team_div).
"""
import json
import logging
import os
import statistics
from datetime import date

import config
import db
from numeri import testo as tp

logger = logging.getLogger(__name__)
LOGHI = os.path.join(os.path.dirname(os.environ.get("TEAMS_PATH", "/config/teams.json")), "loghi")
ULTIME = 10


def risultati(stagione: str) -> list[dict]:
    """I risultati convalidati della regular season (v7.10.0: le giornate P dei playoff non contano in classifica)."""
    return db.q("""SELECT * FROM lega_risultati r WHERE r.stagione = %s AND r.convalidato IS NOT NULL
                     AND NOT EXISTS (SELECT 1 FROM lega_giornate g WHERE g.stagione = r.stagione AND g.numero = r.giornata
                                     AND g.tipo = 'playoff')
                   ORDER BY r.giornata, r.casa""", (stagione,), many=True) or []


def partite_squadra(ris: list[dict]) -> dict[str, list[dict]]:
    """{team: [{giornata, avv, fatti, subiti, vinta, supp}]} in ordine di giornata."""
    out: dict[str, list[dict]] = {}
    for r in ris:
        pc, pt = float(r["punti_casa"]), float(r["punti_trasferta"])
        supp = r["supp_casa"] is not None
        out.setdefault(r["casa"], []).append({"giornata": r["giornata"], "avv": r["trasferta"], "fatti": pc, "subiti": pt,
                                              "vinta": r["vince"] == "casa", "supp": supp, "casa": True})
        out.setdefault(r["trasferta"], []).append({"giornata": r["giornata"], "avv": r["casa"], "fatti": pt, "subiti": pc,
                                                   "vinta": r["vince"] == "trasferta", "supp": supp, "casa": False})
    return out


def _striscia(p: list[dict]) -> str:
    if not p:
        return "—"
    ultima = p[-1]["vinta"]
    n = 0
    for x in reversed(p):
        if x["vinta"] != ultima:
            break
        n += 1
    return f"{n}{'W' if ultima else 'L'}"


def base(ris: list[dict], squadre: list[str]) -> dict[str, dict]:
    """Le voci della classifica per squadra."""
    per = partite_squadra(ris)
    out = {}
    for t in squadre:
        p = per.get(t, [])
        n = len(p)
        fatti = sum(x["fatti"] for x in p)
        subiti = sum(x["subiti"] for x in p)
        out[t] = {"team": t, "g": n, "w": sum(x["vinta"] for x in p), "l": sum(not x["vinta"] for x in p),
                  "pf": fatti, "ps": subiti, "media": fatti / n if n else 0.0, "diff": fatti - subiti,
                  "striscia": _striscia(p), "partite": p}
    return out


def _h2h(gruppo: list[str], per: dict[str, list[dict]]) -> dict[str, tuple[int, int]]:
    """(vinte, giocate) di ciascuna contro le altre del gruppo."""
    g = set(gruppo)
    return {t: (sum(x["vinta"] for x in per.get(t, []) if x["avv"] in g),
                sum(1 for x in per.get(t, []) if x["avv"] in g)) for t in gruppo}


def _ordina_pari(gruppo: list[str], st: dict[str, dict], per: dict[str, list[dict]], nomi: dict | None = None) -> list[str]:
    """Squadre con le stesse vittorie: avulsa (ricorsiva), poi media punti fatti, poi differenza.
    nomi: {team: nome} già letti (v7.37.0: le simulazioni degli scenari non rileggono teams.json a ogni giro)."""
    if len(gruppo) <= 1:
        return list(gruppo)
    nome = nomi.get if nomi is not None else config.nome
    resto = lambda ts: sorted(ts, key=lambda t: (-st[t]["media"], -st[t]["diff"], nome(t)))
    h = _h2h(gruppo, per)
    if not any(gioc for _, gioc in h.values()):
        return resto(gruppo)
    perc = {t: (v / gioc if gioc else 0.5) for t, (v, gioc) in h.items()}
    livelli = sorted(set(perc.values()), reverse=True)
    if len(livelli) == 1:
        return resto(gruppo)
    out = []
    for lv in livelli:
        sotto = [t for t in gruppo if perc[t] == lv]
        out += _ordina_pari(sotto, st, per, nomi) if len(sotto) < len(gruppo) else resto(sotto)
    return out


def ordina(st: dict[str, dict], campione: str | None = None, nomi: dict | None = None) -> list[str]:
    """v7.9.4 (Luca, 14/11): a pari record la vincitrice della Quasi NBA Cup (`campione`) passa davanti a tutte,
    prima degli scontri diretti; quando succede, st[campione]["cup_tb"] = True (il 🏆 accanto al nome)."""
    per = {t: s["partite"] for t, s in st.items()}
    out = []
    for w in sorted({s["w"] for s in st.values()}, reverse=True):
        gruppo = [t for t, s in st.items() if s["w"] == w]
        # a parità di vittorie, prima chi ha giocato meno (meno sconfitte)
        for l in sorted({st[t]["l"] for t in gruppo}):
            pari = [t for t in gruppo if st[t]["l"] == l]
            if campione in pari and len(pari) > 1:
                st[campione]["cup_tb"] = True
                out += [campione] + _ordina_pari([t for t in pari if t != campione], st, per, nomi)
            else:
                out += _ordina_pari(pari, st, per, nomi)
    return out


def campione_cup(s: str) -> str | None:
    try:
        from shared import quasi_cup
        return quasi_cup.campione(s)
    except Exception as err:                         # tabelle non ancora create: niente Cup
        logger.info("Quasi Cup in classifica: %s", err)
        return None


def extra(ris: list[dict], st: dict[str, dict]) -> None:
    """Le voci di /classifica_full che vengono dai soli risultati."""
    per_g: dict[int, list[float]] = {}
    for t, s in st.items():
        for x in s["partite"]:
            per_g.setdefault(x["giornata"], []).append(x["fatti"])
    massimi = {g: max(v) for g, v in per_g.items()}
    max_sq = {t: max((x["fatti"] for x in s["partite"]), default=None) for t, s in st.items()}
    min_sq = {t: min((x["fatti"] for x in s["partite"]), default=None) for t, s in st.items()}
    for t, s in st.items():
        p = s["partite"]
        punti = [x["fatti"] for x in p]
        ult = punti[-ULTIME:]
        s["media_ult"] = sum(ult) / len(ult) if ult else 0.0      # v8.5.1: esatta
        s["n_ult"] = len(ult)
        s["migliore"] = sum(x["fatti"] == massimi[x["giornata"]] for x in p)
        s["max"] = max(punti) if punti else 0.0
        s["min"] = min(punti) if punti else 0.0
        # record subiti: l'avversario ha fatto contro di te il suo massimo (minimo) della stagione
        s["rec_pos_subiti"] = sum(x["subiti"] == max_sq[x["avv"]] for x in p)
        s["rec_neg_subiti"] = sum(x["subiti"] == min_sq[x["avv"]] for x in p)
        s["cv"] = (statistics.pstdev(punti) / statistics.mean(punti) * 100) if len(punti) > 1 and statistics.mean(punti) else 0.0
        vin = [x["fatti"] - x["subiti"] for x in p if x["vinta"] and not x["supp"]]
        per_ = [x["subiti"] - x["fatti"] for x in p if not x["vinta"] and not x["supp"]]
        s["vantaggio"] = sum(vin) / len(vin) if vin else None
        s["svantaggio"] = sum(per_) / len(per_) if per_ else None
        sup = [x for x in p if x["supp"]]
        s["supp"] = len(sup)
        s["supp_w"] = sum(x["vinta"] for x in sup)


def _eta(dn) -> float | None:
    if not dn:
        return None
    oggi = date.today()
    dn = dn if isinstance(dn, date) else date.fromisoformat(str(dn))
    return oggi.year - dn.year - ((oggi.month, oggi.day) < (dn.month, dn.day))


def roster_stats(stagione: str, st: dict[str, dict]) -> None:
    """Età, fantapunti e partite giocate di roster e quintetto di adesso."""
    roster = db.q("""SELECT c.team_id, g.id, g.espn_id, g.data_nascita,
                            (SELECT r.ruolo FROM ruolo_attuale r WHERE r.giocatore_id = g.id AND r.stagione = %s LIMIT 1) AS ruolo
                     FROM contratti c JOIN giocatori g ON g.id = c.giocatore_id
                     WHERE c.attivo AND c.tipo <> '10day'""", (stagione,), many=True) or []
    atleti = [r["espn_id"] for r in roster if r["espn_id"]]
    medie = db.medie_stagione(atleti, stagione, date(2999, 1, 1), esatta=True) if atleti else {}
    squadra_nba = {**db.ultima_squadra(atleti, date(2999, 1, 1)), **db.squadre_roster(atleti)} if atleti else {}
    gare_sq: dict[str, int] = {}
    for r in db.q("""SELECT casa, trasferta FROM nba_partite WHERE stagione = %s AND tipo = ANY(%s) AND stato = 'STATUS_FINAL'""",
                  (stagione, [2, 5]), many=True) or []:
        for sq in (r["casa"], r["trasferta"]):
            gare_sq[sq] = gare_sq.get(sq, 0) + 1

    def perc(a):
        sq = squadra_nba.get(a)
        tot = gare_sq.get(sq, 0)
        if not a or not tot:
            return None
        return min(100.0, 100 * (medie.get(a, {}).get("partite", 0)) / tot)

    def media(xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) / len(xs) if xs else None

    per_t: dict[str, list[dict]] = {}
    for r in roster:
        per_t.setdefault(r["team_id"], []).append(r)
    for t, s in st.items():
        rs = per_t.get(t, [])
        qs = miglior_quintetto(rs, medie)
        s["eta"] = media(_eta(r["data_nascita"]) for r in rs)
        s["eta_q"] = media(_eta(r["data_nascita"]) for r in qs)
        s["fp_roster"] = media((medie.get(r["espn_id"]) or {}).get("media") for r in rs)
        s["fp_q"] = media((medie.get(r["espn_id"]) or {}).get("media") for r in qs)
        s["gioc_roster"] = media(perc(r["espn_id"]) for r in rs)
        s["gioc_q"] = media(perc(r["espn_id"]) for r in qs)



def _squadra_nba_al(punti_sq: dict, a: str, d) -> str | None:
    """La squadra NBA di un atleta un certo giorno, dai punti noti (tabellini e movimenti) in ordine di data."""
    from bisect import bisect_right
    pp = punti_sq.get(a) or []
    if not pp:
        return None
    i = bisect_right([x[0] for x in pp], d) - 1
    return pp[i][1] if i >= 0 else pp[0][1]


def _fanta_al(mov: dict, g: int, quando) -> str | None:
    team = None
    for m in mov.get(g, []):
        if m["timestamp"] <= quando:
            team = m["team_id_a"]
        else:
            break
    return team


def _scesi_e_squadre(partite: list) -> tuple[dict, dict]:
    """Per atleta: le partite in cui è sceso in campo e i punti noti (giorno, squadra NBA) da tabellini e movimenti."""
    ids = [p["espn_id"] for p in partite]
    tab = db.q("""SELECT atleta, partita, squadra, (giocato AND NOT (fp = 0 AND minuti = 0)) AS sceso
                  FROM nba_tabellini WHERE partita = ANY(%s)""", (ids,), many=True) or []
    giorno = {p["espn_id"]: p["data_et"] for p in partite}
    scesi: dict[str, set] = {}
    punti_sq: dict[str, list] = {}                       # atleta → [(giorno, squadra NBA)] noti
    for t in tab:
        if t["sceso"]:
            scesi.setdefault(t["atleta"], set()).add(t["partita"])
        punti_sq.setdefault(t["atleta"], []).append((giorno[t["partita"]], t["squadra"]))
    atleti = sorted(scesi)                               # chi non ha mai giocato è fuori
    if not atleti:
        return scesi, punti_sq
    for m in db.q("SELECT atleta, giorno, da, a FROM nba_movimenti WHERE atleta = ANY(%s)", (atleti,), many=True) or []:
        if m["da"]:
            punti_sq.setdefault(m["atleta"], []).append((m["giorno"] - __import__("datetime").timedelta(days=1), m["da"]))
        if m["a"]:
            punti_sq.setdefault(m["atleta"], []).append((m["giorno"], m["a"]))
    for a in punti_sq:
        punti_sq[a].sort()
    return scesi, punti_sq


def _roster_giocate(atleti: list, scesi: dict, punti_sq: dict, per_sq: dict) -> tuple[dict, dict]:
    """Partite possibili e giocate per squadra del fanta, con chi c'era all'ora della palla a due."""
    gid = {r["espn_id"]: r["id"] for r in db.q("SELECT id, espn_id FROM giocatori WHERE espn_id = ANY(%s)", (atleti,), many=True) or []}
    mov: dict[int, list] = {}
    if gid:
        for m in db.q("""SELECT giocatore_id, team_id_a, timestamp FROM movimenti_giocatori WHERE giocatore_id = ANY(%s)
                         ORDER BY timestamp, id""", (list(gid.values()),), many=True) or []:
            mov.setdefault(m["giocatore_id"], []).append(m)
    poss: dict[str, int] = {}
    fatte: dict[str, int] = {}
    for a in atleti:
        g = gid.get(a)
        if g is None or not mov.get(g):
            continue
        for sq in {x[1] for x in punti_sq.get(a, [])}:
            for p in per_sq.get(sq, []):
                if _squadra_nba_al(punti_sq, a, p["data_et"]) != sq:
                    continue
                t = _fanta_al(mov, g, p["inizio"])
                if not t:
                    continue
                poss[t] = poss.get(t, 0) + 1
                if p["espn_id"] in scesi[a]:
                    fatte[t] = fatte.get(t, 0) + 1
    return poss, fatte


def _quintetto_giocate(stagione: str, scesi: dict, punti_sq: dict, per_sq: dict) -> tuple[dict, dict]:
    """I titolari schierati in ogni giornata convalidata di regular season, sulle partite della loro squadra NBA."""
    q_poss: dict[str, int] = {}
    q_fatte: dict[str, int] = {}
    try:
        righe = db.q("""SELECT f.team_id, g2.espn_id, gg.dal, gg.al FROM ipa_formazioni f
                        JOIN lega_giornate gg ON gg.stagione = f.stagione AND gg.numero = f.giornata AND gg.tipo = 'regular'
                        JOIN lega_calcoli c ON c.stagione = f.stagione AND c.giornata = f.giornata AND c.stato = 'convalidata'
                        JOIN giocatori g2 ON g2.id = f.giocatore_id
                        WHERE f.stagione = %s AND g2.espn_id IS NOT NULL""", (stagione,), many=True) or []
    except Exception:
        righe = []
    for r in righe:
        a = r["espn_id"]
        if a not in scesi:
            continue
        for sq in {x[1] for x in punti_sq.get(a, [])}:
            for p in per_sq.get(sq, []):
                if r["dal"] <= p["data_et"] <= r["al"] and _squadra_nba_al(punti_sq, a, p["data_et"]) == sq:
                    q_poss[r["team_id"]] = q_poss.get(r["team_id"], 0) + 1
                    if p["espn_id"] in scesi[a]:
                        q_fatte[r["team_id"]] = q_fatte.get(r["team_id"], 0) + 1
    return q_poss, q_fatte


def giocate_notte_per_notte(stagione: str) -> dict[str, dict]:
    """v7.15.0 (Luca, 15/11): % di partite giocate notte per notte, per il report di fine regular season (non per
    /classifica_full, che resta sul roster di adesso).
    Roster: per ogni partita NBA della stagione (regular season e play-in, finite) in cui il giocatore era nella
    squadra del fantabasket (movimenti_giocatori, all'ora della palla a due) e la sua squadra NBA giocava, se è sceso
    in campo; % = scese in campo / partite possibili, sommate su tutta la squadra. Quintetto: i titolari schierati
    davvero (ipa_formazioni) in ogni giornata convalidata di regular season, sulle partite della loro squadra NBA
    in quella giornata. Fuori chi non ha mai giocato in tutta la stagione. → {team: {gioc_roster, gioc_q}} (%, o None).
    (v9.4.20: divisa in funzioni più piccole, stesso risultato.)"""
    partite = db.q("""SELECT espn_id, inizio, data_et, casa, trasferta FROM nba_partite
                      WHERE stagione = %s AND tipo = ANY(%s) AND stato = 'STATUS_FINAL' ORDER BY inizio""",
                   (stagione, [2, 5]), many=True) or []
    if not partite:
        return {}
    scesi, punti_sq = _scesi_e_squadre(partite)
    atleti = sorted(scesi)
    if not atleti:
        return {}
    per_sq: dict[str, list] = {}
    for p in partite:
        per_sq.setdefault(p["casa"], []).append(p)
        per_sq.setdefault(p["trasferta"], []).append(p)
    poss, fatte = _roster_giocate(atleti, scesi, punti_sq, per_sq)
    q_poss, q_fatte = _quintetto_giocate(stagione, scesi, punti_sq, per_sq)
    out = {}
    for t in set(poss) | set(q_poss):
        out[t] = {"gioc_roster": 100 * fatte.get(t, 0) / poss[t] if poss.get(t) else None,
                  "gioc_q": 100 * q_fatte.get(t, 0) / q_poss[t] if q_poss.get(t) else None}
    return out


RUOLI = ("PG", "SG", "SF", "PF", "C")


def miglior_quintetto(roster: list[dict], medie: dict) -> list[dict]:
    """Per ogni ruolo il giocatore del roster con la media fantapunti più alta (chi non ha
    partite vale 0): il quintetto migliore possibile adesso."""
    out = []
    for ruolo in RUOLI:
        cand = [r for r in roster if r.get("ruolo") == ruolo]
        if cand:
            out.append(max(cand, key=lambda r: ((medie.get(r["espn_id"]) or {}).get("media") or 0.0)))
    return out


def conference() -> dict[str, str]:
    """{team_id: nome della conference} da config/divisions.json ("conference" + "team_div")."""
    path = os.path.join(os.path.dirname(os.environ.get("TEAMS_PATH", "/config/teams.json")), "divisions.json")
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}
    div_conf = {div: nome for nome, divs in (d.get("conference") or {}).items() for div in divs}
    return {t: div_conf[dv] for t, dv in (d.get("team_div") or {}).items() if dv in div_conf}


def calcola(stagione: str | None = None, full: bool = False) -> tuple[list[dict], int]:
    """(righe in ordine, giornate convalidate)."""
    s = stagione or config.stagione()
    ris = risultati(s)
    st = base(ris, [t["id"] for t in config.squadre()])
    if full:
        extra(ris, st)
        roster_stats(s, st)
    ordine = ordina(st, campione_cup(s))
    return [{**st[t], "pos": i + 1} for i, t in enumerate(ordine)], len({r["giornata"] for r in ris})


# ── immagine ───────────────────────────────────────────────────────────────────

def _n(x, dec: int = 2, pct: bool = False) -> str:
    if x is None:
        return "—"
    if dec == 2:
        return tp(x)
    t = f"{x:.{dec}f}".replace(".", ",")
    return t + ("%" if pct else "")


def _logo(team_id: str) -> str:
    for ext in ("png", "jpg", "jpeg"):
        p = os.path.join(LOGHI, f"{team_id}_logo.{ext}")
        if os.path.exists(p):
            return p
    return ""


# migliore (verde) e peggiore (rosso) di ogni colonna, tranne V/S, striscia e posizione (Luca, 28/10):
# chiave nel JSON → (chiave del valore, 1 se più alto è meglio, −1 se più basso è meglio). Supplementari esclusi
# (giocarne tanti non è né bene né male). Età: più giovane è meglio.
DIREZIONI = {"pf": ("pf", 1), "ps": ("ps", -1), "diff": ("diff", 1), "media": ("media", 1)}
DIREZIONI_FULL = {"media_ult": ("media_ult", 1), "migliore": ("migliore", 1), "max": ("max", 1), "min": ("min", 1),
                  "eta": ("eta", -1), "rec_pos": ("rec_pos_subiti", -1), "rec_neg": ("rec_neg_subiti", 1), "cv": ("cv", -1),
                  "fp_roster": ("fp_roster", 1), "fp_q": ("fp_q", 1), "gioc_roster": ("gioc_roster", 1), "gioc_q": ("gioc_q", 1),
                  "eta_q": ("eta_q", -1), "vantaggio": ("vantaggio", 1), "svantaggio": ("svantaggio", -1)}


def colori(righe: list[dict], full: bool) -> dict[str, dict[str, str]]:
    """{team: {colonna: "best" | "worst"}}: a pari valore colorate tutte; niente se la colonna è tutta uguale."""
    out = {r["team"]: {} for r in righe}
    for k, (campo, verso) in {**DIREZIONI, **(DIREZIONI_FULL if full else {})}.items():
        val = {r["team"]: float(r[campo]) for r in righe if r.get(campo) is not None}
        if len(set(val.values())) < 2:
            continue
        hi, lo = max(val.values()), min(val.values())
        best, worst = (hi, lo) if verso > 0 else (lo, hi)
        for t, v in val.items():
            if abs(v - best) < 1e-9:
                out[t][k] = "best"
            elif abs(v - worst) < 1e-9:
                out[t][k] = "worst"
    return out


def dati_typst(righe: list[dict], giornate: int, full: bool) -> dict:
    out = []
    col = colori(righe, full)
    for r in righe:
        x = {"pos": r["pos"], "nome": config.nome(r["team"]), "logo": _logo(r["team"]), "w": r["w"], "l": r["l"],
             "pf": _n(r["pf"]), "ps": _n(r["ps"]), "media": _n(r["media"]), "striscia": r["striscia"],
             "diff": ("+" if r["diff"] > 0 else "") + _n(r["diff"]), "col": col.get(r["team"], {}),
             "cup": bool(r.get("cup_tb"))}
        if full:
            x.update({"media_ult": _n(r["media_ult"]), "migliore": r["migliore"], "max": _n(r["max"]), "min": _n(r["min"]),
                      "eta": _n(r["eta"], 1), "rec_pos": r["rec_pos_subiti"], "rec_neg": r["rec_neg_subiti"],
                      "cv": _n(r["cv"], 1, True), "fp_roster": _n(r["fp_roster"], 1), "fp_q": _n(r["fp_q"], 1),
                      "gioc_roster": _n(r["gioc_roster"], 0, True), "gioc_q": _n(r["gioc_q"], 0, True),
                      "eta_q": _n(r["eta_q"], 1), "vantaggio": _n(r["vantaggio"], 1), "svantaggio": _n(r["svantaggio"], 1),
                      "supp": f"{r['supp']} ({r['supp_w']}-{r['supp'] - r['supp_w']})" if r["supp"] else "0"})
        out.append(x)
    n_ult = min(ULTIME, giornate)
    return {"titolo": f"Classifica {config.stagione()}-{str(int(config.stagione()) + 1)[-2:]}",
            "sotto": f"dopo {giornate} {'giornata' if giornate == 1 else 'giornate'} convalidate",
            "ult": f"Media ult. {n_ult}", "righe": out, "cup": any(x["cup"] for x in out)}


def dati_conference(righe: list[dict], giornate: int, conf: dict[str, str]) -> dict:
    """La generale filtrata per conference: stesso ordine (ex aequo risolti sulla generale)."""
    base_ = dati_typst(righe, giornate, False)
    per_nome = {r["team"]: x for r, x in zip(righe, base_["righe"])}
    sezioni = []
    for nome in sorted(set(conf.values()), key=lambda n: min(r["pos"] for r in righe if conf.get(r["team"]) == n)):
        rs = [r for r in righe if conf.get(r["team"]) == nome]
        medie = [float(r["media"]) for r in rs if r.get("media") is not None]
        sezioni.append({"nome": nome, "righe": [{**per_nome[r["team"]], "pos": i + 1, "gen": r["pos"]} for i, r in enumerate(rs)],
                        # in fondo alla colonna Media, la media punti della conference (Luca, 31/10)
                        "media": _n(sum(medie) / len(medie)) if medie else "—"})
    return {**base_, "sezioni": sezioni}


def dati_home_away(righe: list[dict], giornate: int, stagione: str | None = None) -> dict:
    """/classifica_home_away (v7.13.0, Luca 15/11; mockup approvato): la struttura di /classifica_conference con
    due sezioni, in casa e in trasferta, tutte le squadre con le sole partite in casa (o fuori). A parità di
    vittorie media punti, poi differenza (gli scontri diretti qui non hanno senso). Gen.: la classifica generale.
    v7.14.1 (Luca, 15/11): in ordine di % di vittorie, con la colonna «% V» (le partite in casa non sono le stesse per tutti)."""
    base_ = dati_typst(righe, giornate, False)
    gen = {r["team"]: r["pos"] for r in righe}
    per = partite_squadra(risultati(stagione or config.stagione()))
    sezioni = []
    for nome, casa in (("In casa", True), ("In trasferta", False)):
        rr = []
        for t in gen:
            p = [x for x in per.get(t, []) if x["casa"] == casa]
            w = sum(1 for x in p if x["vinta"])
            pf, ps = sum(x["fatti"] for x in p), sum(x["subiti"] for x in p)
            rr.append({"team": t, "w": w, "l": len(p) - w, "pf": pf, "ps": ps, "media": pf / len(p) if p else None,
                       "diff": pf - ps, "striscia": _striscia(p)})
        for r in rr:                                     # Luca, 15/11: per % di vittorie (le partite in casa non sono uguali per tutti)
            g_ = r["w"] + r["l"]
            r["pct"] = r["w"] / g_ if g_ else None
        rr.sort(key=lambda r: (r["pct"] is None, -(r["pct"] or 0), -(r["media"] or 0), -r["diff"], gen[r["team"]]))
        medie = [r["media"] for r in rr if r["media"] is not None]
        col = {}
        for k in ("pf", "ps", "media"):
            vv = [r[k] for r in rr if r[k] is not None]
            if len(set(vv)) > 1:
                alto, basso = max(vv), min(vv)
                for r in rr:
                    if r[k] == alto:
                        col.setdefault(r["team"], {})[k] = "worst" if k == "ps" else "best"
                    elif r[k] == basso:
                        col.setdefault(r["team"], {})[k] = "best" if k == "ps" else "worst"
        sezioni.append({"nome": nome, "media": _n(sum(medie) / len(medie)) if medie else "—", "righe": [
            {"pos": i + 1, "nome": config.nome(r["team"]), "logo": _logo(r["team"]), "w": r["w"], "l": r["l"],
             "pct": f"{r['pct'] * 100:.1f}%".replace(".", ",") if r["pct"] is not None else "—",
             "pf": _n(r["pf"]), "ps": _n(r["ps"]), "media": _n(r["media"]) if r["media"] is not None else "—",
             "striscia": r["striscia"], "col": col.get(r["team"], {}), "cup": False, "gen": gen[r["team"]]}
            for i, r in enumerate(rr)]})
    return {**base_, "titolo": "Classifica in casa e in trasferta", "sezioni": sezioni, "media_lbl": "Media della lega", "pct": True,
            "nota": ("in ogni tabella solo le partite in casa (o fuori), in ordine di % di vittorie; a parità media punti, poi differenza · "
                     "Striscia: solo quelle partite · Gen.: posizione nella classifica generale")}


TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "classifica.typ")


def immagine(full: bool = False, stagione: str | None = None, per_conference: bool = False) -> tuple[bytes | None, int]:
    righe, giornate = calcola(stagione, full)
    if not giornate:
        return None, 0
    import typst
    if per_conference:
        conf = conference()
        if len(set(conf.values())) < 2:
            raise RuntimeError("conference non configurate: in config/divisions.json manca \"conference\" "
                               "(es. {\"Conference A\": [\"A\", \"B\", \"C\"], \"Conference B\": [\"D\", \"E\", \"F\"]})")
        dati = dati_conference(righe, giornate, conf)
    else:
        dati = dati_typst(righe, giornate, full)
    png = typst.compile(TEMPLATE, root="/", format="png", ppi=180,
                        sys_inputs={"dati": json.dumps(dati, ensure_ascii=False), "full": "1" if full else ""})
    return png, giornate


def immagini_home_away(stagione: str | None = None) -> tuple[list[tuple[str, bytes]], int]:
    """/classifica_home_away (Luca, 15/11): due immagini, una per sezione, in due messaggi. [(nome, png)], giornate."""
    righe, giornate = calcola(stagione, False)
    if not giornate:
        return [], 0
    import typst
    d = dati_home_away(righe, giornate, stagione)
    out = []
    for sez in d["sezioni"]:
        from shared import non_ufficiale as NU
        dd = NU.marca({**d, "titolo": f"Classifica {sez['nome'].lower()}", "sezioni": [sez]})   # v7.20.1: klra
        out.append((sez["nome"], typst.compile(TEMPLATE, root="/", format="png", ppi=180,
                                               sys_inputs={"dati": json.dumps(dd, ensure_ascii=False), "full": ""})))
    return out, giornate


# ── comandi ────────────────────────────────────────────────────────────────────

async def cmd_classifica(update, context, full: bool = False, per_conference: bool = False):
    import asyncio
    import io
    msg = update.effective_message
    try:
        png, giornate = await asyncio.to_thread(immagine, full, None, per_conference)
    except Exception as err:
        logger.exception("Classifica")
        await msg.reply_text(f"⚠️ Classifica non disponibile: {err}")
        return
    if not png:
        await msg.reply_text("Nessuna giornata convalidata: la classifica parte dalla prima convalida.")
        return
    nome = f"classifica{'_full' if full else ''}_G{giornate}.png"
    if full:      # larga: come file, così Telegram non la comprime
        await msg.reply_document(document=io.BytesIO(png), filename=nome,
                                 caption=f"📊 Classifica completa dopo {giornate} giornate convalidate")
    else:
        await msg.reply_photo(photo=io.BytesIO(png), caption=f"🏆 Classifica{' per conference' if per_conference else ''} dopo "
                                                            f"{giornate} giornate · /classifica_full per tutte le statistiche")


async def cmd_classifica_conference(update, context):
    await cmd_classifica(update, context, per_conference=True)


async def cmd_classifica_home_away(update, context):
    import asyncio
    import io
    msg = update.effective_message
    try:
        imm, giornate = await asyncio.to_thread(immagini_home_away)
    except Exception as err:
        logger.exception("Classifica home away")
        await msg.reply_text(f"⚠️ Classifica non disponibile: {err}")
        return
    if not imm:
        await msg.reply_text("Nessuna giornata convalidata: la classifica parte dalla prima convalida.")
        return
    for nome, png in imm:                                # due messaggi: in casa, poi in trasferta
        await msg.reply_photo(photo=io.BytesIO(png), caption=f"🏠 Classifica {nome.lower()} dopo {giornate} giornate"
                              if nome == "In casa" else f"✈️ Classifica {nome.lower()} dopo {giornate} giornate")


async def cmd_classifica_full(update, context):
    await cmd_classifica(update, context, full=True)


def get_handlers() -> list:
    from telegram.ext import CommandHandler
    return [CommandHandler("classifica", cmd_classifica), CommandHandler("classifica_full", cmd_classifica_full),
            CommandHandler("classifica_conference", cmd_classifica_conference),
            CommandHandler("classifica_home_away", cmd_classifica_home_away)]
