#!/usr/bin/env python3
"""Quanto sono giuste le probabilità di vittoria di /xpartita, col motore vero di loucabot (v7.50.1, Luca 03/12:
nella fascia 80-90% la favorita vinceva circa il 70%; «vai con lo script in solitaria ma vedendo tutta la logica
dell'engine»). Solo lettura: legge tabellini, formazioni, infortuni e risultati convalidati, non scrive niente e non
cambia il bot. Nel container di loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] [GIRI] [DALLA] < strumenti/calibra_probabilita.py

Ogni sfida convalidata dalla giornata DALLA (di base la 3ª) è rifatta com'era alla vigilia (un minuto prima della
prima partita NBA della giornata) con le funzioni di xpartita.py: xpartita.xfp con le sole partite prima,
xpartita.squadra (xFP per partita, chi è Out non gioca quelle che mancano, FADD prevista, doppi, ceduti, compagni Out
con il b di xpartita.b_assente a quel giorno), xpartita.probabilita (scarto, bonus casa, supplementari). Lo script
mette solo i dati com'erano alla vigilia: partite NBA tutte da giocare, nessun tabellino, l'ultimo report infortuni
prima della vigilia, i compagni Out da quel report.
1. Gli Out alla vigilia: dei titolari Out quando la giornata comincia, quanti poi hanno giocato almeno una partita
   della giornata (per il fanta bastava una), per quante partite aveva la loro squadra dopo il giorno del report.
2. Le varianti, con gli stessi semi: il motore com'è; il motore con la deviazione per 1,3; senza infortuni (nessuno
   Out, niente FADD prevista); B (chi è Out salta solo le partite del giorno del report, quelle dopo le gioca); C (a
   ogni giro chi è Out gioca le partite dopo il report con la quota vista nei dati, ricalcolata senza la giornata
   che si prevede; se non gioca fa 0 e c'è la FADD prevista del motore); C con la deviazione per 1,2, 1,3, 1,4.
   Brier e log loss: più bassi meglio.
3. Ricalibrazione: p' = 1 / (1 + e^-(a + c·logit p)) sulle probabilità del motore e di C, stimata ogni volta senza
   la giornata che si prevede (così non impara le risposte).
4. Calibrazione per fascia del motore, di C e della variante migliore, con l'intervallo al 95% di quante ne vince
   davvero la favorita: se «prevista» ci cade dentro, lo scarto può essere solo caso.
Dalla v7.51.0 il motore lo fa da solo (xpartita.stime): la riga «motore v7.51» è /xpartita com'è adesso, «motore
fino alla v7.50» com'era prima (Out a 0 per tutta la giornata, deviazione com'è).
5. Di giornata in giornata, /xpartita v7.51 com'era alla vigilia contro la v7.50. Il metodo, provato qui prima:
   quota di rientro dei titolari del fanta Out alla vigilia delle giornate prima, (rientrati + 1) / (Out + 2) (la
   quota su tutta la NBA, v7.50.1b, veniva 18-26%: lì ci sono anche gli infortuni lunghi che nessuno schiera);
   k = dispersione di (fantapunti − xFP) / deviazione dei giocatori schierati nel fanta dalla 6ª partita, con
   xpartita.stima (su tutta la NBA veniva 5-8: i giocatori da pochi minuti hanno deviazioni minuscole). Favorite che
   hanno vinto e Brier di ogni giornata, /xpartita di adesso contro il metodo.
Limiti: le partite NBA rinviate sono tolte anche se alla vigilia non si sapeva; la squadra NBA di ognuno è quella del
calcolo della giornata.
"""
import math
import statistics
import sys
from datetime import timedelta

import config
import db
import risultati as R
import xpartita as XP


def connetti():
    """Il pool di loucabot in sola lettura e senza migra(), come strumenti/verifica_xpartita.py."""
    import os
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


S = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None
GIRI = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
DALLA = int(sys.argv[3]) if len(sys.argv) > 3 else 3
MOTORE = "motore fino alla v7.50 (Out a 0)"
NUOVO = "motore v7.51 (rientri e k del giorno)"
METODO_Q = "metodo: quota del fanta del giorno"
METODO = "metodo: quota del fanta e k del giorno"


# ── i dati com'erano alla vigilia ───────────────────────────────────────────────

def report_alla_vigilia(vigilia) -> tuple[dict[str, str], object]:
    """({atleta: stato}, giorno) dell'ultimo report prima della vigilia, come partita.dati prende l'ultimo di adesso."""
    ult = db.q("SELECT MAX(preso) AS p FROM nba_infortuni WHERE preso <= %s", (vigilia,), one=True)
    if not ult or not ult["p"]:
        return {}, None
    righe = db.q("SELECT atleta, stato, giorno FROM nba_infortuni WHERE preso = %s", (ult["p"],), many=True) or []
    return {r["atleta"]: r["stato"] for r in righe}, (righe[0]["giorno"] if righe else None)


def compagni_out_alla(squadre: list[str], stagione: str, vigilia) -> dict[str, list[str]]:
    """xpartita.compagni_out con il report di quel giorno invece dell'ultimo (stessi criteri, stesse soglie)."""
    squadre = [x for x in dict.fromkeys(squadre) if x]
    ultimo = db.q("SELECT MAX(giorno) AS g FROM nba_infortuni WHERE preso <= %s", (vigilia,), one=True)
    if not squadre or not ultimo or not ultimo["g"]:
        return {}
    out_ora = {r["atleta"]: r["nome"] for r in (db.q("""SELECT DISTINCT atleta, nome FROM nba_infortuni
                                                         WHERE giorno = %s AND preso <= %s AND stato = ANY(%s)""",
                                                      (ultimo["g"], vigilia, list(XP.FUORI)), many=True) or [])}
    if not out_ora:
        return {}
    res: dict[str, list[str]] = {}
    for sq in squadre:
        ultime = db.q("""SELECT espn_id FROM nba_partite WHERE stagione = %s AND tipo = ANY(%s) AND stato = %s
                         AND %s IN (casa, trasferta) AND inizio < %s ORDER BY inizio DESC LIMIT %s""",
                      (stagione, [2, 5], XP.FINITA, sq, vigilia, XP.RECENTI), many=True) or []
        recenti = {r["atleta"] for r in (db.q("""SELECT DISTINCT atleta FROM nba_tabellini WHERE partita = ANY(%s)
                                                  AND squadra = %s AND giocato AND minuti > 0""",
                                               ([u["espn_id"] for u in ultime], sq), many=True) or [])}
        cand = [a for a in recenti if a in out_ora]
        if not cand:
            continue
        medie = db.q("""SELECT t.atleta, AVG(t.minuti) AS mi, AVG(t.fp) AS fp, COUNT(*) AS n FROM nba_tabellini t
                        JOIN nba_partite p ON p.espn_id = t.partita
                        WHERE t.atleta = ANY(%s) AND p.stagione = %s AND p.tipo = ANY(%s) AND p.inizio < %s
                          AND t.giocato AND t.minuti > 0 GROUP BY t.atleta""",
                     (cand, stagione, [2, 5], vigilia), many=True) or []
        rot = [out_ora[m["atleta"]] for m in medie
               if m["n"] >= 3 and float(m["mi"]) >= XP.ROT_MINUTI and float(m["fp"]) >= XP.ROT_FP]
        if rot:
            res[sq] = sorted(rot)
    return res


def da_giocare(partite: list[dict]) -> dict:
    """partite_giorno di partita.dati con tutte le partite ancora da giocare (le rinviate restano rinviate)."""
    pg = {}
    for p in partite:
        q = p if p["stato"] in XP.SALTATE else {**p, "stato": "STATUS_SCHEDULED"}
        for sq in (p["casa"], p["trasferta"]):
            pg[(sq, p["data_et"])] = q
    return pg


def vero_alla_vigilia(punti: dict, giocano: set[str]) -> dict:
    """c["punti"] com'era alla vigilia (calcolo.punteggio_giocatori senza tabellini): chi ha partite da giocare è
    ancora a 0 «zero»; chi non ne ha tiene quello del calcolo (media o zero), che non dipende dalle partite."""
    out = {}
    for a, p in punti.items():
        sq = p.get("squadra")
        out[a] = {"fp": 0.0, "come": "zero", "squadra": sq} if sq in giocano else p
    return out


def righe_squadra(sq_c: dict, punti: dict, giorni: list) -> dict:
    """{"righe"} come le costruisce partita.dati: quintetto e panchina in ordine, coi campi che usa xpartita.squadra."""
    righe = []
    for i, x in enumerate(sq_c["quintetto"] + sq_c["panchina"]):
        tit = i < len(sq_c["quintetto"])
        a = x.get("atleta")
        nba = ((punti.get(a) or {}).get("squadra") or "") if a else ""
        righe.append({"_a": a, "_ruolo": x.get("ruolo") or "", "_ceduto": bool(x.get("ceduto")),
                      "nome": x.get("nome") or "—", "nba": nba, "celle": [{} for _ in giorni], "conta": "",
                      "tag": "vuoto" if tit and not x.get("gid") else ""})
    return {"righe": righe}


def con_k(sx: dict, k: float) -> dict:
    """La stessa squadra con la deviazione di ogni partita attesa moltiplicata per k."""
    g2 = lambda g: {**g, "attese": [(m, s * k) for m, s in g["attese"]]}
    return {**sx, "tit": [g2(g) for g in sx["tit"]], "pan": [g2(g) for g in sx["pan"]]}


# ── gli Out della vigilia che rientrano (varianti B e C) ─────────────────────────

def dopo_report(giorni_squadra: list, giorno_report) -> int:
    """Quante partite della sua squadra cadono dopo il giorno del report (0, 1, 2 = due o più)."""
    return min(sum(1 for d in giorni_squadra if giorno_report is None or d > giorno_report), 2)


def versioni(fai, out: list[tuple], giorni_sq: dict, giorno_report, k: float = 1.0):
    """key (gli Out che in questo giro giocano) → squadra del motore. Chi gioca non è più Out per xpartita.squadra
    (niente FADD su di lui) e tiene solo le partite dopo il giorno del report (tutte, se dopo non ne ha)."""
    cache: dict = {}

    def per(key: frozenset) -> dict:
        if key not in cache:
            sx = fai(key)
            for g in sx["tit"] + sx["pan"]:
                a = (g.get("riga") or {}).get("_a")
                if a in key and g["attese"]:
                    gs = giorni_sq.get(a, [])
                    tenute = [m for d, m in zip(gs, g["attese"]) if d > giorno_report] if giorno_report else g["attese"]
                    if tenute:
                        g["attese"] = tenute
            cache[key] = con_k(sx, k) if k != 1.0 else sx
        return cache[key]
    return per


def probabilita_rientri(casa, trasf, out_c: list, out_t: list, pp, bonus: float, giri: int, seme: str) -> float:
    """xpartita.probabilita con, a ogni giro, chi era Out che gioca con probabilità pp(partite dopo il report);
    se non gioca vale la squadra del motore (Out: 0 e FADD prevista). → probabilità che vinca la casa."""
    import random
    from shared import regole
    scarto, quanti = float(regole.scarto_minimo()), regole.giocatori_panchina()
    rng = random.Random(seme)
    vinte = 0
    for _ in range(giri):
        sc = casa(frozenset(a for a, d in out_c if rng.random() < pp(d)))
        st = trasf(frozenset(a for a, d in out_t if rng.random() < pp(d)))
        c = sum(XP._estrai(g, rng) for g in sc["tit"]) + bonus
        t = sum(XP._estrai(g, rng) for g in st["tit"])
        j = 0
        while abs(c - t) < scarto and j < quanti:
            c += XP._estrai(sc["pan"][j], rng) if j < len(sc["pan"]) else 0.0
            t += XP._estrai(st["pan"][j], rng) if j < len(st["pan"]) else 0.0
            j += 1
        vinte += abs(c - t) >= scarto and c > t
    return vinte / giri


def quota_rientri(rientri: dict, senza: int | None = None) -> dict[int, float]:
    """{partite dopo il report: quota di Out che hanno giocato}, senza la giornata `senza` (non impara le risposte)."""
    tot: dict[int, list] = {}
    for n, per_d in rientri.items():
        if n == senza:
            continue
        for d, (k, g) in per_d.items():
            v = tot.setdefault(d, [0, 0])
            v[0] += k
            v[1] += g
    tutti = [sum(v[0] for v in tot.values()), sum(v[1] for v in tot.values())]
    base = tutti[1] / tutti[0] if tutti[0] else 0.5
    return {d: (tot[d][1] / tot[d][0] if tot.get(d) and tot[d][0] else base) for d in (0, 1, 2)}


# ── il metodo: quota di rientro e k ricalcolati coi dati di prima della vigilia ───────────

def quota_al(rientri: dict, n: int) -> float:
    """Quota di rientro alla vigilia della giornata n: dei titolari del fanta Out alla vigilia delle giornate prima,
    quanti hanno poi giocato, (rientrati + 1) / (casi + 2) (Laplace: con pochi casi resta vicina al 50%)."""
    k = g = 0
    for m, per_d in rientri.items():
        if m < n:
            for kk, gg in per_d.values():
                k += kk
                g += gg
    return (g + 1) / (k + 2)


def errori_standard(partite: dict, scorsa: dict, chi: set | None = None) -> list[tuple]:
    """[(inizio, z)] per ogni partita dalla 6ª dei giocatori `chi` (quelli schierati nel fanta): z = (fantapunti − xFP)
    / deviazione, con xFP e deviazione di xpartita.stima sulle sole partite prima, come li avrebbe usati /xpartita."""
    out = []
    for a, v in partite.items():
        if chi is not None and a not in chi:
            continue
        prima = scorsa.get(a, [])
        xs = [fp for _t, fp in v]
        for i, (t, fp) in enumerate(v):
            if i < 5:
                continue
            st = XP.stima(xs[:i], prima)
            if st["sd"] > 0:
                out.append((t, (fp - st["mu"]) / st["sd"]))
    return out


def k_al(z: list[tuple], prima) -> float:
    """La dispersione vera degli errori standardizzati prima di `prima`: 1 = la deviazione del motore è giusta."""
    v = [x for t, x in z if t < prima]
    return math.sqrt(statistics.mean(x * x for x in v)) if v else 1.0


def partite_fp(stagione: str) -> dict[str, list[tuple]]:
    """{atleta: [(inizio, fp)]} delle partite giocate, in ordine (come xpartita.partite_stagione)."""
    righe = db.q("""SELECT t.atleta, p.inizio, t.fp FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                    WHERE p.stagione = %s AND p.tipo = ANY(%s) AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0)
                    ORDER BY p.inizio""", (stagione, [2, 5]), many=True) or []
    out: dict[str, list[tuple]] = {}
    for r in righe:
        out.setdefault(r["atleta"], []).append((r["inizio"], float(r["fp"] or 0)))
    return out


# ── le sfide ───────────────────────────────────────────────────────────────────

def prepara(s: str) -> tuple[list[dict], dict]:
    """Le giornate com'erano alla vigilia, e gli Out titolari: {giornata: {partite dopo il report: [Out, giocato]}}."""
    conv = db.q("""SELECT giornata, casa, trasferta, vince FROM lega_risultati
                   WHERE stagione = %s AND convalidato IS NOT NULL""", (s,), many=True) or []
    vere = {(r["giornata"], r["casa"]): r["vince"] for r in conv}
    gg, rientri, schierati = [], {}, set()
    for i_n, n in enumerate(sorted({r["giornata"] for r in conv})):
        g = db.giornata(s, n)
        if not g or g.get("tipo") != "regular" or not g.get("prima_partita"):
            continue
        vigilia = g["prima_partita"] - timedelta(minutes=1)
        giorni = [g["dal"] + timedelta(days=i) for i in range((g["al"] - g["dal"]).days + 1)]
        partite = db.partite_nba(g["dal"], g["al"])
        giorni_nba: dict[str, list] = {}
        for p in partite:
            if p["stato"] not in XP.SALTATE:
                for sq in (p["casa"], p["trasferta"]):
                    giorni_nba.setdefault(sq, []).append(p["data_et"])
        giorni_nba = {k: sorted(v) for k, v in giorni_nba.items()}
        c = R.calcola(s, n)
        punti = vero_alla_vigilia(c["punti"], set(giorni_nba))
        inf, giorno_rep = report_alla_vigilia(vigilia)
        atleti = [x["atleta"] for t in c["squadre"].values() for x in t["quintetto"] + t["panchina"] if x.get("atleta")]
        schierati.update(atleti)
        gs_ = {a: giorni_nba.get((punti.get(a) or {}).get("squadra"), []) for a in atleti}
        per_d = rientri.setdefault(n, {})
        for t in c["squadre"].values():                  # 1. i titolari Out alla vigilia hanno poi giocato?
            for y in t["quintetto"]:
                a = y.get("atleta")
                if a and gs_.get(a) and inf.get(a) in XP.FUORI:
                    v = per_d.setdefault(dopo_report(gs_[a], giorno_rep), [0, 0])
                    v[0] += 1
                    v[1] += (c["punti"].get(a) or {}).get("come") == "partite"
        if i_n < DALLA - 1:                              # le prime giornate servono solo allo storico dei rientri
            continue
        assenti = compagni_out_alla([(punti.get(a) or {}).get("squadra") for a in atleti], s, vigilia)
        ctx = {"n": n, "c": c, "punti": punti, "inf": inf, "giorno_rep": giorno_rep, "giorni": giorni,
               "pg": da_giocare(partite), "x": XP.xfp(atleti, s, vigilia), "assenti": assenti,
               "b": XP.b_assente(s, vigilia)[0] if assenti else 0.0,
               "giorni_sq": gs_, "vigilia": vigilia,
               "sfide": [(r, vere[(n, r["casa"])]) for r in c["risultati"] if vere.get((n, r["casa"]))],
               "quota_m": quota_al(rientri, n), "casi_m": sum(k for m, pd in rientri.items() if m < n for k, _g in pd.values()),
               "st": XP.stime(s, vigilia)}
        gg.append(ctx)
        print(f"   … giornata {n} pronta", file=sys.stderr)
    z = errori_standard(partite_fp(s), {a: [fp for _t, fp in v] for a, v in partite_fp(str(int(s) - 1)).items()}, schierati)
    for ctx in gg:
        ctx["k_m"] = k_al(z, ctx["vigilia"])
    return gg, rientri


def sfide(gg: list[dict], rientri: dict) -> list[dict]:
    """Ogni sfida con la probabilità della casa per variante (stessi semi per tutte)."""
    out = []
    for ctx in gg:
        n, c, punti, inf = ctx["n"], ctx["c"], ctx["punti"], ctx["inf"]
        quota = quota_rientri(rientri, senza=n)
        for r, v in ctx["sfide"]:
            seme, bonus = f"{n}-{r['casa']}", float(c["bonus"])
            lati = (r["casa"], r["trasferta"])

            def una(t: str, inf_v: dict, ass_v: dict, rientro: dict | None = None) -> dict:
                return XP.squadra(righe_squadra(c["squadre"][t], punti, ctx["giorni"]), {"fadd": None}, {"punti": punti},
                                  ctx["giorni"], ctx["pg"], {}, inf_v, ctx["x"], ass_v, rientro)

            ass = {**ctx["assenti"], "b": ctx["b"]}
            base = tuple(una(t, inf, ass) for t in lati)
            prob = {MOTORE: XP.probabilita(*base, bonus, n=GIRI, seme=seme)[0]}
            st = ctx["st"]
            prob[NUOVO] = XP.probabilita(*(una(t, inf, ass, {"quota": st["quota"], "giorno": ctx["giorno_rep"]}) for t in lati),
                                         bonus, n=GIRI, seme=seme, k=st["k"])[0]
            prob["k 1.3"] = XP.probabilita(con_k(base[0], 1.3), con_k(base[1], 1.3), bonus, n=GIRI, seme=seme)[0]
            prob["senza infortuni (nessuno Out)"] = XP.probabilita(*(una(t, {}, ass) for t in lati), bonus, n=GIRI, seme=seme)[0]
            # gli Out di ogni lato (titolari e panchina) con le partite dopo il report
            outs = []
            for t in lati:
                sq = c["squadre"][t]
                tit_a = {y.get("atleta") for y in sq["quintetto"] if y.get("atleta")}
                cand = [y.get("atleta") for y in sq["quintetto"]] + \
                       [y.get("atleta") for y in sq["panchina"] if not y.get("ceduto") and y.get("atleta") not in tit_a]
                outs.append([(a, dopo_report(ctx["giorni_sq"][a], ctx["giorno_rep"])) for a in dict.fromkeys(cand)
                             if a and ctx["giorni_sq"].get(a) and inf.get(a) in XP.FUORI])

            def fai(t: str):
                return lambda key: una(t, {a: st for a, st in inf.items() if a not in key}, ass)

            qm, km = ctx["quota_m"], ctx["k_m"]
            for nome, pp, k in (("B: Out salta solo il giorno del report", lambda d: 1.0 if d else 0.0, 1.0),
                                ("C: Out rientra con la quota dei dati", lambda d: quota[d], 1.0),
                                ("C + k 1.2", lambda d: quota[d], 1.2),
                                (METODO_Q, lambda d: qm, 1.0), (METODO, lambda d: qm, km)):
                vc, vt = (versioni(fai(t), o, ctx["giorni_sq"], ctx["giorno_rep"], k) for t, o in zip(lati, outs))
                prob[nome] = probabilita_rientri(vc, vt, outs[0], outs[1], pp, bonus, GIRI, seme)
            out.append({"giornata": n, "prob": prob, "vince": 1 if v == "casa" else 0})
        print(f"   … giornata {n}: {len(out)} sfide simulate", file=sys.stderr)
    return out


# ── misure ─────────────────────────────────────────────────────────────────────

def brier(p: list[float], e: list[int]) -> float:
    return statistics.mean((a - b) ** 2 for a, b in zip(p, e))


def logloss(p: list[float], e: list[int]) -> float:
    return -statistics.mean(math.log(min(max(a if b else 1 - a, 1e-3), 1)) for a, b in zip(p, e))


def _logit(p: float) -> float:
    p = min(max(p, 1e-3), 1 - 1e-3)
    return math.log(p / (1 - p))


def platt(p: list[float], e: list[int]) -> tuple[float, float]:
    """a, c di p' = sigmoide(a + c·logit p) col metodo di Newton (regressione logistica a una variabile)."""
    xs = [_logit(x) for x in p]
    a, c = 0.0, 1.0
    for _ in range(50):
        ga = gc = haa = hac = hcc = 0.0
        for x, y in zip(xs, e):
            q = 1 / (1 + math.exp(-(a + c * x)))
            w = q * (1 - q)
            ga += q - y
            gc += (q - y) * x
            haa += w
            hac += w * x
            hcc += w * x * x
        det = haa * hcc - hac * hac
        if det <= 1e-12:
            break
        da, dc = (hcc * ga - hac * gc) / det, (haa * gc - hac * ga) / det
        a, c = a - da, c - dc
        if abs(da) + abs(dc) < 1e-9:
            break
    return a, c


def ricalibra(p: list[float], e: list[int], giornate: list[int]) -> tuple[list[float], tuple[float, float]]:
    """Ogni giornata ricalibrata con a, c stimati sulle altre; più a, c su tutte (quelli da usare nel bot)."""
    per = {}
    for n in sorted(set(giornate)):
        altre = [(x, y) for x, y, g in zip(p, e, giornate) if g != n]
        per[n] = platt([x for x, _ in altre], [y for _, y in altre]) if len({y for _, y in altre}) > 1 else (0.0, 1.0)
    out = [1 / (1 + math.exp(-(per[g][0] + per[g][1] * _logit(x)))) for x, g in zip(p, giornate)]
    return out, platt(p, e)


def wilson(v: int, n: int) -> tuple[float, float]:
    """Intervallo al 95% di una proporzione v/n (Wilson)."""
    if not n:
        return 0.0, 1.0
    zq, f = 1.96, v / n
    d = 1 + zq * zq / n
    m = (f + zq * zq / (2 * n)) / d
    h = zq * math.sqrt(f * (1 - f) / n + zq * zq / (4 * n * n)) / d
    return max(0.0, m - h), min(1.0, m + h)


def calibrazione(nome: str, p: list[float], e: list[int]) -> None:
    print(f"\n   {nome} (dalla parte della favorita)")
    print("   fascia     prevista   sfide   vinte dalla favorita   intervallo 95%")
    fasce: dict[int, list] = {}
    for x, y in zip(p, e):
        fav, vinta = (x, y) if x >= 0.5 else (1 - x, 1 - y)
        fasce.setdefault(min(int(fav * 10), 9), []).append((fav, vinta))
    for b in sorted(fasce):
        v = fasce[b]
        vinte = sum(y for _, y in v)
        lo, hi = wilson(vinte, len(v))
        prev = statistics.mean(x for x, _ in v)
        segno = "" if lo <= prev <= hi else "  ← fuori"
        print(f"   {b * 10:>2}-{b * 10 + 10:<3}%    {prev * 100:5.1f}%   {len(v):>5}   {vinte / len(v) * 100:16.1f}%"
              f"   {lo * 100:5.1f}-{hi * 100:.1f}%{segno}")


def main():
    s = S or config.stagione()
    gg, rientri = prepara(s)
    tutte = sfide(gg, rientri)
    print(f"Stagione {s} · {len(tutte)} sfide convalidate dalla {DALLA}ª giornata · {GIRI} giri per sfida · motore di "
          "xpartita.py")
    if not tutte:
        print("Nessuna giornata convalidata utile.")
        return

    print("\n1. TITOLARI OUT ALLA VIGILIA: QUANTI HANNO POI GIOCATO ALMENO UNA PARTITA DELLA GIORNATA")
    print("   partite dopo il giorno del report   titolari Out   hanno giocato   quota")
    tot = {}
    for per_d in rientri.values():
        for d, (k, g) in per_d.items():
            v = tot.setdefault(d, [0, 0])
            v[0] += k
            v[1] += g
    for d in sorted(tot):
        k, g = tot[d]
        print(f"   {('2 o più' if d == 2 else str(d)):<35} {k:>12}   {g:>13}   {g / k * 100:5.1f}%")
    tn, tg = sum(v[0] for v in tot.values()), sum(v[1] for v in tot.values())
    if tn:
        print(f"   {'tutte':<35} {tn:>12}   {tg:>13}   {tg / tn * 100:5.1f}%   (/xpartita li dà a 0 per tutta la giornata)")
    print("   C usa queste quote, ricalcolate ogni volta senza la giornata che si prevede")

    esiti = [x["vince"] for x in tutte]
    giornate = [x["giornata"] for x in tutte]
    nomi = list(tutte[0]["prob"])
    prob = {nm: [x["prob"][nm] for x in tutte] for nm in nomi}
    print(f"\n2. LE VARIANTI ({len(esiti)} sfide; 50/50 = Brier 0,250 e log loss 0,693)")
    print("   variante                                      Brier   log loss")
    for nm in nomi:
        print(f"   {nm:<44} {brier(prob[nm], esiti):.4f}   {logloss(prob[nm], esiti):.4f}")
    migliore = min(nomi, key=lambda nm: brier(prob[nm], esiti))
    print(f"   la migliore: {migliore} ({brier(prob[migliore], esiti):.4f} contro {brier(prob[MOTORE], esiti):.4f} del motore)")

    c_nome = "C: Out rientra con la quota dei dati"
    print("\n3. RICALIBRAZIONE, stimata senza la giornata che si prevede")
    for nm in (MOTORE, c_nome, METODO, NUOVO):
        ric, (a, c) = ricalibra(prob[nm], esiti, giornate)
        print(f"   {nm:<44} Brier {brier(ric, esiti):.4f} · log loss {logloss(ric, esiti):.4f} · a {a:+.3f}, c {c:.3f}")
    print("   (c sotto 1 = probabilità troppo sicure)")

    print("\n4. CALIBRAZIONE PER FASCIA")
    for nm in dict.fromkeys((MOTORE, NUOVO, migliore)):
        calibrazione(nm, prob[nm], esiti)

    print("\n5. DI GIORNATA IN GIORNATA: /xpartita v7.51 COM'ERA ALLA VIGILIA (quota e k di xpartita.stime con i soli dati di prima)")
    print("   giornata  Out prima  quota      k   sfide   favorita vinta: v7.50  v7.51   Brier: v7.50  v7.51")
    acc = {MOTORE: [], NUOVO: [], "e": []}
    giuste = lambda p, e: sum((x >= 0.5) == bool(y) for x, y in zip(p, e))
    for ctx in gg:
        idx = [i for i, x in enumerate(tutte) if x["giornata"] == ctx["n"]]
        if not idx:
            continue
        e = [esiti[i] for i in idx]
        pa, pn = [prob[MOTORE][i] for i in idx], [prob[NUOVO][i] for i in idx]
        acc[MOTORE] += pa
        acc[NUOVO] += pn
        acc["e"] += e
        st = ctx["st"]
        print(f"   {ctx['n']:>8}  {st['out']:>9}  {st['quota'] * 100:4.0f}%   {st['k']:4.2f}"
              f"   {len(idx):>5}   {giuste(pa, e):>17}/{len(idx):<2} {giuste(pn, e):>4}/{len(idx):<2}"
              f"   {brier(pa, e):>11.4f}  {brier(pn, e):.4f}")
    print(f"   {'tutte':>8}  {'':>9}  {'':>5}   {'':>4}   {len(acc['e']):>5}   {giuste(acc[MOTORE], acc['e']):>17}/{len(acc['e']):<3}"
          f"{giuste(acc[NUOVO], acc['e']):>4}/{len(acc['e']):<3}  {brier(acc[MOTORE], acc['e']):>10.4f}  {brier(acc[NUOVO], acc['e']):.4f}")
    print("   quota: (rientrati + 1) / (Out + 2) tra i titolari del fanta Out alla vigilia delle giornate convalidate prima; k:"
          " dispersione di (fantapunti − xFP) / deviazione dei giocatori schierati, dalla 6ª partita, prima della vigilia")
    print("\nSe in una fascia «prevista» cade nell'intervallo al 95%, lo scarto può essere solo caso. Una variante vale la "
          "pena se abbassa il Brier di qualche millesimo e porta le fasce dentro l'intervallo.")


if __name__ == "__main__":
    connetti()
    main()
