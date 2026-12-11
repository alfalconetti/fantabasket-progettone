"""
Le prove delle quote dei giocatori delle Fantaschedine (v8.13.0): il codice di strumenti/quote_giocatori.py (i metodi
A normale, B partite vere, C forma comune) e di strumenti/quote_recenti.py (i pesi: attuale, uguali, metà vita, minuti,
scarti recenti), qui perché li usa anche controlli_mensili.py (il 1° del mese, sul canale log). Gli script in
strumenti/ li chiamano e stampano lo stesso testo. Solo lettura. `dal`: si valutano solo le partite da quel giorno
(la storia di ognuno usa comunque tutte quelle prima).
"""
import bisect
import math

import db
import scenari as SC
import xpartita as XP

MARGINE = 0.18                      # sulla vincita, come schedine.margine_giocatori (v8.13.1)
MIN_FORMA = 200
VITE = (3, 5, 8, 12)

def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _carica_metodi(s: str) -> list[tuple]:
    """[(inizio, atleta, fp)] delle partite giocate della stagione (0 minuti e 0 punti: non ha giocato), in ordine."""
    r = db.q("""SELECT p.inizio, t.atleta, t.fp FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                WHERE p.stagione = %s AND p.tipo = ANY(%s) AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0)
                ORDER BY p.inizio, t.atleta""", (s, [2, 5]), many=True) or []
    return [(x["inizio"], x["atleta"], float(x["fp"] or 0)) for x in r]


def _pesi_scenari(n: int) -> list[float]:
    return [SC.peso(n - 1 - i) for i in range(n)]


def valuta_metodi(s: str, min_xfp: float = 20.0, min_partite: int = 10, dal=None) -> list[dict]:
    """Le partite valutate, ognuna con linea, esito e la probabilità dell'over per ogni metodo."""
    ora = _carica_metodi(s)
    scorsa: dict[str, list[float]] = {}
    for _i, a, fp in _carica_metodi(str(int(s) - 1)):
        scorsa.setdefault(a, []).append(fp)
    storia: dict[str, list[float]] = {}
    z_tutti: list[float] = []          # errori standardizzati delle partite prima (k di A, forma di C)
    z2 = 0.0
    righe = []
    i = 0
    while i < len(ora):                # una notte alla volta: le partite della stessa sera non si vedono tra loro
        giorno = ora[i][0].date()
        j = i
        while j < len(ora) and ora[j][0].date() == giorno:
            j += 1
        nuovi_z = []
        k = math.sqrt(z2 / len(z_tutti)) if len(z_tutti) >= 30 else 1.0
        forma = z_tutti if len(z_tutti) >= MIN_FORMA else None          # tenuta in ordine (bisect)
        for _ini, a, fp in ora[i:j]:
            xs = storia.get(a, [])
            st = XP.stima(xs, scorsa.get(a, []))
            mu, sd = st["mu"], st["sd"]
            if sd > 0 and len(xs) >= 5:
                nuovi_z.append((fp - mu) / sd)
            if len(xs) >= min_partite and mu >= min_xfp and sd > 0 and (dal is None or giorno >= dal):
                linea = round(mu * 2) / 2
                if fp != linea:
                    w = _pesi_scenari(len(xs))
                    sopra = sum(p for x, p in zip(xs, w) if x > linea) / sum(w)
                    pa = 1 - _phi((linea - mu) / (sd * k))
                    pb = (sopra * len(xs) + 1) / (len(xs) + 2)
                    if forma:
                        soglia = (linea - mu) / sd
                        pc = (len(forma) - bisect.bisect_right(forma, soglia) + 1) / (len(forma) + 2)
                    else:
                        pc = pa
                    # le mediane dei metodi (per la parte 5)
                    med_a = mu
                    ordinati = sorted(zip(xs, w))
                    cum, med_b = 0.0, ordinati[-1][0]
                    for x, p in ordinati:
                        cum += p
                        if cum >= sum(w) / 2:
                            med_b = x
                            break
                    med_c = mu + sd * forma[len(forma) // 2] if forma else mu
                    righe.append({"a": a, "giorno": giorno, "fp": fp, "linea": linea, "over": fp > linea,
                                  "p": {"A": pa, "B": pb, "C": pc}, "ultime5": xs[-5:], "ultima": xs[-1],
                                  "med": {"A": med_a, "B": med_b, "C": med_c}})
            storia.setdefault(a, []).append(fp)
        for z in nuovi_z:
            bisect.insort(z_tutti, z)
            z2 += z * z
        i = j
    return righe


def _brier(r, m):
    return sum((x["p"][m] - x["over"]) ** 2 for x in r) / len(r)


def _logloss(r, m):
    e = 1e-4
    return -sum(math.log(min(max(x["p"][m] if x["over"] else 1 - x["p"][m], e), 1 - e)) for x in r) / len(r)


def _quote(p: float) -> tuple[float, float]:
    """(over, under) col margine sulla vincita, come quote.quota (senza arrotondare)."""
    p = min(max(p, 0.02), 0.98)
    return 1 + (1 / p - 1) * (1 - MARGINE), 1 + (1 / (1 - p) - 1) * (1 - MARGINE)


def _guadagno(r, m, scegli) -> tuple[float, int]:
    """(guadagno per fantasoldo puntato, scommesse) giocando 1 sul lato scelto (None = non gioca) alle quote di m."""
    punt, vinto = 0, 0.0
    for x in r:
        lato = scegli(x)
        if lato is None:
            continue
        qo, qu = _quote(x["p"][m])
        punt += 1
        if lato == "over" and x["over"]:
            vinto += qo
        elif lato == "under" and not x["over"]:
            vinto += qu
    return ((vinto - punt) / punt if punt else 0.0), punt


def testo_metodi(r: list[dict], s: str) -> str:
    if not r:
        return "Nessuna partita da valutare (servono giocatori con abbastanza partite e xFP sopra la soglia)."
    out = []
    n = len(r)
    over = sum(x["over"] for x in r)
    giocatori = len({x["a"] for x in r})
    scarti = [x["fp"] - x["linea"] for x in r]
    media = sum(scarti) / n
    dev = math.sqrt(sum((v - media) ** 2 for v in scarti) / n) or 1
    asim = sum(((v - media) / dev) ** 3 for v in scarti) / n
    out.append(f"Stagione {s}: {n} partite valutate di {giocatori} giocatori, margine {MARGINE:.0%} della vincita.")
    out.append("")
    out.append("1. FORMA DEI FANTAPUNTI")
    out.append(f"  sopra la linea (xFP al mezzo punto): {over / n:.1%}  (50% = linea pari)")
    out.append(f"  scarto medio dalla linea: {media:+.2f}   asimmetria: {asim:+.2f}  (0 = simmetrica; sotto 0 = "
               "le serate storte sono più lontane di quelle buone)")
    out.append("")
    out.append("2. I TRE METODI  (Brier e log loss: più bassi meglio)")
    nomi = {"A": "A. normale", "B": "B. partite vere", "C": "C. forma comune"}
    for m in "ABC":
        lati = sum((x["p"][m] > 0.5) == x["over"] for x in r if x["p"][m] != 0.5) / max(1, sum(1 for x in r if x["p"][m] != 0.5))
        out.append(f"  {nomi[m]:<18} Brier {_brier(r, m):.4f}   log loss {_logloss(r, m):.4f}   lati giusti {lati:.1%}")
    out.append(f"  {'sempre 50%':<18} Brier {0.25:.4f}   log loss {math.log(2):.4f}")
    migliore = min("ABC", key=lambda m: _logloss(r, m))
    out.append("")
    out.append("3. CALIBRAZIONE  (probabilità data all'over → quante volte è uscito)")
    fasce = [(0, .35), (.35, .4), (.4, .45), (.45, .5), (.5, .55), (.55, .6), (.6, .65), (.65, 1.01)]
    for m in "ABC":
        pezzi = []
        for a, b in fasce:
            g = [x for x in r if a <= x["p"][m] < b]
            if len(g) >= 10:
                pezzi.append(f"{a:.0%}-{min(b, 1):.0%}: {sum(x['over'] for x in g) / len(g):.0%} ({len(g)})")
        out.append(f"  {nomi[m]}: " + " · ".join(pezzi))
    out.append("")
    out.append(f"4. SI BATTE IL BANCO?  (guadagno per fantasoldo puntato, alle quote del metodo, margine {MARGINE:.0%} della vincita)")
    strat = {
        "sempre over": lambda x: "over",
        "sempre under": lambda x: "under",
        "media delle ultime 5 contro la linea": lambda x: "over" if sum(x["ultime5"]) / len(x["ultime5"]) > x["linea"] else "under",
        "l'ultima partita contro la linea": lambda x: "over" if x["ultima"] > x["linea"] else "under",
    }
    for m in "ABC":
        out.append(f"  quote di {nomi[m]}:")
        for nome, f in strat.items():
            g, quante = _guadagno(r, m, f)
            out.append(f"    {nome:<38} {g:+.1%}  ({quante})")
        for altro in "ABC":
            if altro == m:
                continue
            def col_metodo(x, altro=altro, m=m):
                qo, qu = _quote(x["p"][m])
                po = x["p"][altro]
                if po * qo > 1:
                    return "over"
                if (1 - po) * qu > 1:
                    return "under"
                return None
            g, quante = _guadagno(r, m, col_metodo)
            out.append(f"    {'chi usa ' + nomi[altro]:<38} {g:+.1%}  ({quante})")
    out.append("")
    out.append("5. LINEA ALLA MEDIANA DEL METODO  (quante volte esce l'over; 50% è giusto)")
    for m in "ABC":
        g = [x for x in r if x["fp"] != round(x["med"][m] * 2) / 2]
        if g:
            out.append(f"  {nomi[m]}: {sum(x['fp'] > round(x['med'][m] * 2) / 2 for x in g) / len(g):.1%}  ({len(g)})")
    out.append("")
    out.append(f"Il più giusto (log loss): {nomi[migliore]}.")
    return "\n".join(out)


def _carica_pesi(s: str) -> list[tuple]:
    r = db.q("""SELECT p.inizio, t.atleta, t.fp, t.minuti FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                WHERE p.stagione = %s AND p.tipo = ANY(%s) AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0)
                ORDER BY p.inizio, t.atleta""", (s, [2, 5]), many=True) or []
    return [(x["inizio"], x["atleta"], float(x["fp"] or 0), float(x["minuti"] or 0)) for x in r]


def _media_dev(xs: list[float], w: list[float]) -> tuple[float, float]:
    tot = sum(w)
    mu = sum(x * p for x, p in zip(xs, w)) / tot
    return mu, math.sqrt(sum(p * (x - mu) ** 2 for x, p in zip(xs, w)) / tot)


def _con_prior(mu, sd, n, prima: list[float]):
    """Come xpartita.stima: la stagione scorsa vale PRIOR partite, che spariscono a PRIOR_FINO; sotto 5 partite la
    deviazione della scorsa."""
    if not prima:
        return mu, (sd if n >= 5 else XP.DEV_MINIMA * mu)
    mp, sp = XP._media_dev(prima)
    k = XP.PRIOR * max(0.0, 1 - n / XP.PRIOR_FINO)
    mu = (mu * n + mp * k) / (n + k) if k else mu
    return mu, (sd if n >= 5 else sp)


def _vita(n: int, h: float) -> list[float]:
    return [0.5 ** ((n - 1 - i) / h) for i in range(n)]


def _normalizza(w: list[float]) -> list[float]:
    s = sum(w)
    return [x * len(w) / s for x in w]


def _varianti(xs, mins, prima, residui, beta) -> dict[str, tuple[float, float]]:
    n = len(xs)
    st = XP.stima(xs, prima)
    out = {"attuale": (st["mu"], st["sd"])}
    out["uguali"] = _con_prior(*_media_dev(xs, [1.0] * n), n, prima)
    for h in VITE:
        out[f"metà vita {h}"] = _con_prior(*_media_dev(xs, _normalizza(_vita(n, h))), n, prima)
    w = [SC.peso(n - 1 - i) for i in range(n)]
    tot_min = sum(m * p for m, p in zip(mins, w))
    if tot_min > 0 and st["mu"] > 0:
        fpm = sum(x * p for x, p in zip(xs, w)) / tot_min
        mrec, _ = _media_dev(mins, _vita(n, 3))
        mu = fpm * mrec
        out["minuti"] = (mu, st["sd"] * mu / st["mu"])
    else:
        out["minuti"] = out["attuale"]
    rec = residui[-5:]
    out["scarti"] = (st["mu"] + beta * (sum(rec) / len(rec) if rec else 0.0), st["sd"])
    return out


def valuta_pesi(s: str, min_xfp: float = 20.0, min_partite: int = 10, dal=None):
    ora = _carica_pesi(s)
    scorsa: dict[str, list[float]] = {}
    for _i, a, fp, _m in _carica_pesi(str(int(s) - 1)):
        scorsa.setdefault(a, []).append(fp)
    storia: dict[str, list[float]] = {}
    minuti: dict[str, list[float]] = {}
    residui: dict[str, list[float]] = {}
    forme: dict[str, list[float]] = {}
    sxy = sxx = 0.0
    righe = []
    i = 0
    while i < len(ora):
        giorno = ora[i][0].date()
        j = i
        while j < len(ora) and ora[j][0].date() == giorno:
            j += 1
        beta = sxy / sxx if sxx > 0 else 0.0
        nuovi = []
        for _ini, a, fp, mi in ora[i:j]:
            xs, ms, rs = storia.get(a, []), minuti.get(a, []), residui.get(a, [])
            if len(xs) >= 5:
                v = _varianti(xs, ms, scorsa.get(a, []), rs, beta)
                mu0 = v["attuale"][0]
                nuovi.append((a, fp, v, (sum(rs[-5:]) / len(rs[-5:])) if rs else None, fp - mu0))
                if len(xs) >= min_partite and mu0 >= min_xfp and v["attuale"][1] > 0 and (dal is None or giorno >= dal):
                    linea = round(mu0 * 2) / 2
                    if fp != linea:
                        p = {}
                        for nome, (mu, sd) in v.items():
                            f = forme.get(nome, [])
                            if sd <= 0:
                                p[nome] = 0.5
                            elif len(f) >= MIN_FORMA:
                                p[nome] = (len(f) - bisect.bisect_right(f, (linea - mu) / sd) + 1) / (len(f) + 2)
                            else:
                                p[nome] = 1 - 0.5 * (1 + math.erf((linea - mu) / sd / math.sqrt(2)))
                        righe.append({"fp": fp, "linea": linea, "over": fp > linea, "p": p, "giorno": giorno,
                                      "centro": {k: m for k, (m, _s) in v.items()}})
        for a, fp, v, rmedio, r in nuovi:           # dopo la notte: forme, β e storia
            for nome, (mu, sd) in v.items():
                if sd > 0:
                    bisect.insort(forme.setdefault(nome, []), (fp - mu) / sd)
            if rmedio is not None:
                sxy += rmedio * r
                sxx += rmedio * rmedio
            residui.setdefault(a, []).append(r)
        for _ini, a, fp, mi in ora[i:j]:
            storia.setdefault(a, []).append(fp)
            minuti.setdefault(a, []).append(mi)
        i = j
    return righe, (sxy / sxx if sxx > 0 else 0.0)


def testo_pesi(righe, beta, s) -> str:
    if not righe:
        return "Nessuna partita da valutare."
    nomi = list(righe[0]["p"])
    n = len(righe)
    out = [f"Stagione {s}: {n} partite valutate, margine {MARGINE:.0%} della vincita.", "",
           "1. IL CENTRO  (errore dei fantapunti rispetto al centro della variante: più basso meglio)"]
    for k in nomi:
        e = [x["fp"] - x["centro"][k] for x in righe]
        out.append(f"  {k:<14} RMSE {math.sqrt(sum(v * v for v in e) / n):6.2f}   MAE {sum(abs(v) for v in e) / n:6.2f}"
                   f"   scarto medio {sum(e) / n:+.2f}")
    out += ["", "2. OVER/UNDER ALLA LINEA DEL BOT  (Brier e log loss: più bassi meglio; 50% = 0,2500 e 0,6931)"]
    ll = {}
    for k in nomi:
        b = sum((x["p"][k] - x["over"]) ** 2 for x in righe) / n
        ll[k] = -sum(math.log(min(max(x["p"][k] if x["over"] else 1 - x["p"][k], 1e-4), 1 - 1e-4)) for x in righe) / n
        out.append(f"  {k:<14} Brier {b:.4f}   log loss {ll[k]:.4f}")
    out += ["", f"3. CONTRO LE QUOTE DI ADESSO  (attuale, forma comune, margine {MARGINE:.0%} della vincita: chi scommette con la variante "
                "quando gli conviene)"]
    for k in nomi:
        if k == "attuale":
            continue
        punt, vinto = 0, 0.0
        for x in righe:
            pa = min(max(x["p"]["attuale"], 0.02), 0.98)
            qo, qu = _quote(pa)
            pv = x["p"][k]
            if pv * qo > 1:
                punt += 1
                vinto += qo if x["over"] else 0
            elif (1 - pv) * qu > 1:
                punt += 1
                vinto += qu if not x["over"] else 0
        g = (vinto - punt) / punt if punt else 0.0
        out.append(f"  {k:<14} {g:+.1%}  ({punt} scommesse)")
    out += ["", f"4. β DEGLI SCARTI RECENTI: {beta:+.3f}  (0 = la forma delle ultime 5 è già tutta nell'xFP; "
                "0,2 = un giocatore 5 sopra l'xFP nelle ultime 5 vale +1 stanotte)", "",
            f"La migliore sull'over/under (log loss): {min(ll, key=ll.get)}."]
    return "\n".join(out)

