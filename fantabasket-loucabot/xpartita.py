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

Probabilità di vittoria (`probabilita`): SIMULAZIONI giri delle partite NBA che mancano, ogni partita estratta da
una normale con gli xFP del giocatore e la sua deviazione pesata (in corso: per la parte che manca), poi esito come
calcolo.esito (bonus casa, scarto, supplementari con la panchina in ordine, pari → trasferta).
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


def _giocatore(riga: dict, x: dict | None, giorni: list, partite_giorno: dict, tab: dict, inf: dict, vero: dict) -> dict:
    """{vere: [fp], attese: [(media, dev)], fuori} di un giocatore nella giornata; aggiunge gli xFP alle celle."""
    a, sq = riga["_a"], riga["nba"]
    fuori = inf.get(a) in FUORI
    vere, attese = [], []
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
        if fuori or not x:
            continue
        if p["stato"] == "STATUS_SCHEDULED":
            attese.append((x["mu"], x["sd"]))
            cella["x"] = tp(quarti(x["mu"]))
        else:                                             # in corso: i punti di adesso più la parte che manca
            f = trascorso(p)
            ora = float(t["fp"] or 0) if t and t.get("giocato") else 0.0
            attese.append((ora + x["mu"] * (1 - f), x["sd"] * math.sqrt(1 - f)))
    return {"vere": vere, "attese": attese, "fuori": fuori, "vero": vero}


def _atteso(g: dict) -> float:
    v = g["vere"] + [quarti(m) for m, _ in g["attese"]]
    return ottavi(sum(v) / len(v)) if v else float(g["vero"].get("fp", 0.0))


def _estrai(g: dict, rng: random.Random) -> float:
    if not g["attese"]:
        return g["fisso"]
    v = g["vere"] + [rng.gauss(m, s) for m, s in g["attese"]]
    return sum(v) / len(v)


def squadra(sq: dict, sq_calc: dict, c: dict, giorni, partite_giorno, tab, inf, x: dict) -> dict:
    """Titolari e panchina attesi di una squadra (FADD prevista compresa); scrive conta e tag nelle righe."""
    righe = sq["righe"]
    gg = []
    for i, riga in enumerate(righe):
        a = riga["_a"]
        g = _giocatore(riga, x.get(a), giorni, partite_giorno, tab, inf, (c["punti"].get(a) or {}) if a else {}) \
            if a else {"vere": [], "attese": [], "fuori": False, "vero": {}}
        g["fisso"] = _atteso(g) if a else 0.0
        g["riga"], g["titolare"] = riga, i < 5
        gg.append(g)
    tit, pan = gg[:5], gg[5:]
    titolari_a = {g["riga"]["_a"] for g in tit if g["riga"]["_a"]}
    for g in pan:                                          # come calcolo.punteggio_squadra: doppio a 0, ceduto fuori
        if g["riga"]["_a"] and g["riga"]["_a"] in titolari_a:
            g.update(fisso=0.0, attese=[], vere=[], doppio=True)
    pan = [g for g in pan if not g["riga"]["_ceduto"]]
    fadd = sq_calc.get("fadd")
    if fadd:                                               # la FADD vera, già decisa
        esce = next((g for g in tit if g["riga"]["_a"] == fadd["esce"].get("atleta")), None)
        entra = next((g for g in pan if g["riga"]["_a"] == fadd["entra"].get("atleta")), None)
    else:                                                  # prevista: non ha giocato, non giocherà, indisponibile
        esce = next((g for g in tit if g["riga"]["_a"] and not g["vere"] and not g["attese"]
                     and g["vero"].get("come") == "zero" and inf.get(g["riga"]["_a"]) and inf.get(g["riga"]["_a"]) != "Probable"), None)
        entra = next((g for g in pan if not g.get("doppio") and esce and g["riga"]["_ruolo"] == esce["riga"]["_ruolo"]), None) if esce else None
        if not entra:
            esce = None
    if esce and entra:
        tit = [entra if g is esce else g for g in tit]
        pan = [g for g in pan if g is not entra]
    for g in gg:                                           # cosa scrivere nella colonna «Punti effettivi»
        riga = g["riga"]
        if g is esce:
            riga["conta"], riga["tag"] = "—", "esce"
        elif g is entra:
            riga["conta"], riga["tag"] = tp(g["fisso"]), "xentra" if g["attese"] else "entra"
        elif g in tit and riga["tag"] not in ("vuoto",):
            riga["conta"] = tp(g["fisso"])
            riga["tag"] = "x" if g["attese"] else ("media" if g["vero"].get("come") == "media" else "")
        elif not g["titolare"] and riga["tag"] not in ("ceduto", "doppio"):
            riga["conta"], riga["tag"] = "", ""            # i supplementari attesi non si scrivono (sono nella probabilità)
    return {"tit": tit, "pan": pan, "fadd": (esce, entra) if esce and entra and not fadd else None,
            "totale": esatto(sum(g["fisso"] for g in tit))}


def probabilita(casa: dict, trasf: dict, bonus: float, n: int = SIMULAZIONI, seme: str = "") -> tuple[float, float]:
    from shared import regole
    scarto, quanti = float(regole.scarto_minimo()), regole.giocatori_panchina()
    rng = random.Random(seme)
    vinte = 0
    for _ in range(n):
        c = sum(_estrai(g, rng) for g in casa["tit"]) + bonus
        t = sum(_estrai(g, rng) for g in trasf["tit"])
        k = 0
        while abs(c - t) < scarto and k < quanti:
            c += _estrai(casa["pan"][k], rng) if k < len(casa["pan"]) else 0.0
            t += _estrai(trasf["pan"][k], rng) if k < len(trasf["pan"]) else 0.0
            k += 1
        vinte += abs(c - t) >= scarto and c > t
    return vinte / n, 1 - vinte / n


def _pct(x: float) -> int:
    """Intera, 0 e 100 solo se certe."""
    v = round(x * 100)
    return 1 if v == 0 and x > 0 else 99 if v == 100 and x < 1 else v


def applica(d: dict, *, s, n, giorni, partite_giorno, tab, inf, c, r, bonus, ora) -> None:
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
    sq_x = [squadra(sq, calc[i], c, giorni, partite_giorno, tab, inf, x) for i, sq in enumerate(d["squadre"])]
    pc, pt = probabilita(sq_x[0], sq_x[1], float(bonus), seme=f"{s}-{n}-{d['squadre'][0]['id']}-{d['aggiornato']}")
    for i, (sq, sx) in enumerate(zip(d["squadre"], sq_x)):
        b = float(bonus) if i == 0 else 0.0
        sq.update(totale=tp(sx["totale"]), punti=tp(esatto(sx["totale"] + b)), supp="", favorita=(pc, pt)[i] > 0.5)
        if sx["fadd"]:
            esce, entra = sx["fadd"]
            d["note"].insert(0, f"FADD {sq['nome']} prevista: esce {esce['riga']['nome']} ({inf.get(esce['riga']['_a'])}), "
                                f"entra {entra['riga']['nome']} dalla panchina, stesso ruolo")
    d["note"] = [nt for nt in d["note"] if not nt.startswith("Supplementari:")]
    quante = f"{SIMULAZIONI:,}".replace(",", ".")
    d["note"].insert(0, "xFP = fantapunti attesi (in corsivo viola con la ~): per ogni partita che deve ancora giocare, la media "
                        "della sua stagione con le ultime 10 partite che contano il doppio e le ultime 5 il triplo (a inizio "
                        "stagione conta anche la media della stagione scorsa, sempre meno fino a 20 partite giocate), al quarto. "
                        "Punti effettivi attesi = la media delle sue partite della giornata, quelle giocate coi punti veri e "
                        "quelle da giocare con gli xFP; chi è Out adesso non gioca quelle che mancano.")
    d["note"].append(f"Probabilità di vittoria: la percentuale su {quante} simulazioni delle partite rimaste, ognuna attorno "
                     "agli xFP del giocatore con la sua variabilità (bonus casa, scarto e supplementari compresi). È una "
                     "proiezione, non un risultato.")
    d["supplementari"] = 0
    d["proiezione"] = {"etichetta": "PROIEZIONE · xFP", "ora": adesso, "vittoria": [_pct(pc), _pct(pt)]}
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
