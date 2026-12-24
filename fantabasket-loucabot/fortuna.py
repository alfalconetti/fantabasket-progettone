"""
/fortuna_calendario (v7.45.0, Luca 30/11): quanto il calendario vero ha aiutato o penalizzato ogni squadra nelle
giornate già convalidate.

1. Rifà il calcolo di ogni giornata convalidata (risultati.calcola, come la convalida): per ogni squadra il punteggio
   e la panchina, che non dipendono dall'avversario. Se gli esiti rifatti non tornano con quelli salvati lo dice
   (una correzione arrivata dopo: contano i punteggi di adesso).
2. Estrae CALENDARI calendari con lo schema del sorteggio vero (shared/calendario_sorteggio.genera: struttura di
   Henry, mai più di 2 di fila in casa o fuori) e le conference vere, e prende le prime giornate, tante quante le
   convalidate.
3. Rigioca ogni calendario con le regole della partita (calcolo.esito: bonus casa, scarto minimo, supplementari con la
   panchina vera) e la classifica del bot (classifica.ordina).

Per squadra: vittorie vere, media e 10°–90° percentile, fortuna = vere − media, in quanti calendari avrebbe vinto meno
/ uguale / di più (Luca, 30/11: «percentuale di calendari in cui sarebbe peggio e meglio»), % playoff e bye, posto
medio. Il risultato resta in memoria finché non cambiano le giornate convalidate.
Anche da riga di comando, in sola lettura: strumenti/fortuna_calendario.py.
"""
import asyncio
import html
import io
import json
import logging
import os
import random
import statistics

import calcolo as CA
import classifica as C
import config
import db
import risultati as R
from shared import calendario_sorteggio as CS
from shared import regole
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)
CALENDARI = 2000
QUANTE, BYE = 6, 2
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fortuna.typ")
_CACHE: dict = {}
e = lambda x: html.escape(str(x), quote=False)


def giornate_convalidate(s: str) -> list[int]:
    return [r["giornata"] for r in (db.q("""SELECT c.giornata FROM lega_calcoli c JOIN lega_giornate g
                                           ON g.stagione = c.stagione AND g.numero = c.giornata
                                           WHERE c.stagione = %s AND c.stato = 'convalidata' AND g.tipo = 'regular'
                                           ORDER BY c.giornata""", (s,), many=True) or [])]


def punteggi(s: str, giornate: list[int]) -> tuple[dict, list[str]]:
    """{giornata: {team: punteggio_squadra}} e le giornate in cui gli esiti rifatti non tornano con quelli salvati."""
    out, diversi = {}, []
    for n in giornate:
        c = R.calcola(s, n)
        out[n] = {}
        for r in c["risultati"]:
            out[n][r["casa"]], out[n][r["trasferta"]] = r["sc"], r["st"]
        salvati = {(x["casa"], x["trasferta"]): x["vince"] for x in (db.q(
            "SELECT casa, trasferta, vince FROM lega_risultati WHERE stagione = %s AND giornata = %s AND convalidato IS NOT NULL",
            (s, n), many=True) or [])}
        rifatti = {(r["casa"], r["trasferta"]): r["vince"] for r in c["risultati"]}
        if salvati and salvati != rifatti:
            diversi.append(f"G{n} ({sum(salvati.get(k) != v for k, v in rifatti.items())} partite)")
    return out, diversi


def stato(partite: list[tuple], squadre: list[str]) -> dict:
    """partite: [(giornata, casa, trasferta, esito)] → lo stato per classifica.ordina."""
    p = {t: [] for t in squadre}
    for g, c, tr, es in partite:
        vc = es["vince"] == "casa"
        p[c].append({"giornata": g, "avv": tr, "fatti": es["casa"], "subiti": es["trasferta"], "vinta": vc,
                     "supp": bool(es["supplementari"]), "casa": True})
        p[tr].append({"giornata": g, "avv": c, "fatti": es["trasferta"], "subiti": es["casa"], "vinta": not vc,
                      "supp": bool(es["supplementari"]), "casa": False})
    st = {}
    for t, x in p.items():
        w, f, su = sum(y["vinta"] for y in x), sum(y["fatti"] for y in x), sum(y["subiti"] for y in x)
        st[t] = {"team": t, "w": w, "l": len(x) - w, "media": f / len(x) if x else 0.0, "diff": f - su, "partite": x}
    return st


def calcola(s: str | None = None, k: int = CALENDARI, seme: int | None = None, avanzamento=None) -> dict:
    """I numeri (dict, anche per strumenti/fortuna_calendario.py). ValueError se non si può."""
    s = s or config.stagione()
    giornate = giornate_convalidate(s)
    if not giornate:
        raise ValueError("nessuna giornata di regular season convalidata")
    conf = C.conference()
    nomi_conf = sorted(set(conf.values()))
    if len(nomi_conf) != 2:
        raise ValueError("conference non configurate (config/divisions.json)")
    conf_a, conf_b = ([t for t in sorted(conf) if conf[t] == nc] for nc in nomi_conf)
    if len(conf_a) != 12 or len(conf_b) != 12:
        raise ValueError("servono due conference da 12 squadre")
    squadre = conf_a + conf_b
    nomi = {t: config.nome(t) for t in squadre}
    camp = C.campione_cup(s)
    bonus = float(regole.bonus_casa())
    pt, diversi = punteggi(s, giornate)

    def gioca(abbinamenti):
        partite = [(g, c, tr, CA.esito(pt[g][c], pt[g][tr], bonus)) for g, c, tr in abbinamenti
                   if c in pt[g] and tr in pt[g]]
        st = stato(partite, squadre)
        ordine = C.ordina(st, camp, nomi)
        posto = {}
        for nc in nomi_conf:
            for i, t in enumerate([t for t in ordine if conf.get(t) == nc], 1):
                posto[t] = i
        return st, posto, sum(1 for *_, es in partite if es["supplementari"])

    veri = [(n, r["casa"], r["trasferta"]) for n in giornate
            for r in (db.q("SELECT casa, trasferta FROM lega_partite WHERE stagione = %s AND giornata = %s", (s, n), many=True) or [])]
    st_vero, posto_vero, _ = gioca(veri)
    rng = random.Random(seme)
    vinte = {t: [] for t in squadre}
    posti = {t: [] for t in squadre}
    supp = 0
    for i in range(k):
        cal = CS.genera(conf_a, conf_b, "%064x" % rng.getrandbits(256))
        st, posto, ns = gioca([(n, c, tr) for n, partite in zip(giornate, cal) for c, tr in partite])
        supp += ns
        for t in squadre:
            vinte[t].append(st[t]["w"])
            posti[t].append(posto[t])
        if avanzamento and (i + 1) % 500 == 0:
            avanzamento(i + 1, k)
    conferenze = []
    for nc in nomi_conf:
        righe = []
        for t in [t for t in squadre if conf[t] == nc]:
            v, vere = vinte[t], st_vero[t]["w"]
            q = statistics.quantiles(v, n=10) if len(set(v)) > 1 else [v[0]] * 9
            meno, piu = sum(x < vere for x in v) / k, sum(x > vere for x in v) / k
            righe.append({"team": t, "nome": nomi[t], "vere": vere, "media": statistics.fmean(v),
                          "p10": q[0], "p90": q[-1], "fortuna": vere - statistics.fmean(v),
                          # in quanti calendari avrebbe vinto meno (il vero l'ha aiutata), uguale, di più
                          "meno": round(meno * 100), "piu": round(piu * 100), "uguale": 100 - round(meno * 100) - round(piu * 100),
                          "po": round(sum(p <= QUANTE for p in posti[t]) / k * 100),
                          "bye": round(sum(p <= BYE for p in posti[t]) / k * 100),
                          "posto": statistics.fmean(posti[t]), "vero": posto_vero[t]})
        conferenze.append({"nome": nc, "righe": sorted(righe, key=lambda x: (-x["media"], x["nome"]))})
    # la stagione della lega: «2026» è la 2026-27
    return {"stagione": s, "lbl": f"{s}-{str(int(s) + 1)[-2:]}", "giornate": giornate, "n": len(giornate), "calendari": k, "diversi": diversi,
            "supp": supp / k, "totale": len(giornate) * 12, "conf": conferenze}


def dati_immagine(d: dict) -> dict:
    return {**d, "sotto": f"Stagione {d['lbl']} · G{d['giornate'][0]}–G{d['giornate'][-1]} · {d['calendari']} calendari "
                          f"estratti con lo schema del sorteggio", "supp_t": f"{d['supp']:.1f}".replace(".", ",")}


def immagine(d: dict) -> bytes:
    import typst
    return typst.compile(TEMPLATE, root="/", format="png", ppi=160,
                         sys_inputs={"dati": json.dumps(dati_immagine(d), ensure_ascii=False, default=str)})


def _num(x: float) -> str:
    return f"{x:+.1f}".replace(".", ",").replace("-", "−")


def didascalia(d: dict) -> str:
    tutte = [r for c in d["conf"] for r in c["righe"]]
    fort, sfort = max(tutte, key=lambda r: r["fortuna"]), min(tutte, key=lambda r: r["fortuna"])
    t = (f"🍀 <b>Fortuna del calendario</b> · G{d['giornate'][0]}–G{d['giornate'][-1]}, {d['calendari']} calendari\n"
         f"Più aiutata: <b>{e(fort['nome'])}</b> ({_num(fort['fortuna'])} vittorie: con il {fort['meno']}% dei calendari "
         f"avrebbe vinto meno) · più penalizzata: <b>{e(sfort['nome'])}</b> ({_num(sfort['fortuna'])}: con il "
         f"{sfort['piu']}% avrebbe vinto di più)")
    if d["diversi"]:
        t += f"\n⚠️ Ricalcolo diverso dai risultati convalidati in {', '.join(d['diversi'])}: contano i punteggi di adesso."
    return t


def calcola_cache(s: str | None = None) -> dict:
    """Come calcola, ma una volta sola per stato delle giornate convalidate (versione e ora di convalida)."""
    s = s or config.stagione()
    firma = tuple((r["giornata"], r["versione"], str(r["convalidato"])) for r in (db.q(
        "SELECT giornata, versione, convalidato FROM lega_calcoli WHERE stagione = %s AND stato = 'convalidata' ORDER BY giornata",
        (s,), many=True) or []))
    if _CACHE.get("firma") != (s, firma):
        _CACHE.clear()
        _CACHE.update(firma=(s, firma), dati=calcola(s))
    return _CACHE["dati"]


async def cmd_fortuna_calendario(update, context):
    msg = update.effective_message
    attesa = await msg.reply_text("🍀 Rigioco le giornate con tanti calendari…")
    try:
        d = await asyncio.to_thread(calcola_cache, None)
        png = await asyncio.to_thread(immagine, d)
    except ValueError as err:
        await attesa.edit_text(f"Fortuna del calendario non disponibile: {err}.")
        return
    except Exception as err:
        logger.warning("Fortuna del calendario: %s", err)
        await attesa.edit_text(f"⚠️ Fortuna del calendario non disponibile: {err}")
        return
    try:
        await attesa.delete()
    except Exception:
        ingoiato()
    await msg.reply_photo(io.BytesIO(png), caption=didascalia(d), parse_mode="HTML", read_timeout=60, write_timeout=60)


def get_handlers() -> list:
    from telegram.ext import CommandHandler
    return [CommandHandler("fortuna_calendario", cmd_fortuna_calendario)]
