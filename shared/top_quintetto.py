"""
/top_quintetto [SQUADRA] (v7.48.0, Luca 03/12; mockup approvato): i 5 migliori di una squadra (di default la propria)
per fantamedia della stagione, uno per ruolo del Fanta (PG, SG, SF, PF, C), tra chi ha giocato almeno il SOGLIA% delle
partite della sua squadra NBA. Nel bot principale e in loucabot, stesso codice e stessa immagine (top_quintetto.typ).

- Fantamedia e partite giocate: l'ultima rilevazione di Basketball-Reference della stagione (bref_stats, Luca: «vai
  di bref»), come le medie del calcolo.
- Partite della sua squadra: le partite NBA finite (regular season e NBA Cup) delle squadre in cui è stato, nei
  periodi in cui c'era (Luca: per chi ha cambiato squadra), fino al giorno della rilevazione bref. La squadra di
  ogni periodo: quella dei roster ESPN di adesso, a ritroso coi movimenti (nba_movimenti); senza roster, quella
  dell'ultimo tabellino.
- Esclusi: chi sarebbe entrato per media ma ha giocato meno della soglia.
- v8.33.0 (Luca, 17/12: «2 su 2? non ha senso»): le partite della squadra si contano fino all'**ultima rilevazione
  bref della stagione**, per tutti. Lo scraper salva una riga nuova solo quando cambiano partite o squadra, quindi
  l'ultima riga di chi non gioca da tempo (Kawhi Leonard: 2 partite a ottobre) è vecchia, e contando fino a quella
  le partite della sua squadra erano 2 invece di 26.
"""
import html
import json
import os
from datetime import timedelta

from shared import lettura as L
from shared.numeri import testo as tp

RUOLI = ("PG", "SG", "SF", "PF", "C")
SOGLIA = 20
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "top_quintetto.typ")
TIPI = [2, 5]


def e(x) -> str:
    return html.escape(str(x), quote=False)


def periodi(atleta: str, dal, al) -> list[tuple[str, object, object]]:
    """[(squadra NBA, dal, al)] tra dal e al: dai roster di adesso a ritroso coi movimenti."""
    r = L.q("SELECT squadra FROM nba_atleti WHERE atleta = %s", (atleta,), one=True)
    sq = (r or {}).get("squadra")
    if not sq:
        sq = L.ultima_squadra([atleta], al + timedelta(days=1)).get(atleta)
    mov = L.q("SELECT giorno, da, a FROM nba_movimenti WHERE atleta = %s AND giorno > %s ORDER BY giorno DESC, id DESC",
              (atleta, dal), many=True) or []
    out, fine = [], al
    for m in mov:
        if m["giorno"] > al:                               # dopo la rilevazione: quel giorno era ancora nella squadra di prima
            sq = m["da"]
            continue
        out.append((sq, m["giorno"], fine))                # dal giorno del movimento in poi era nella nuova
        fine, sq = m["giorno"] - timedelta(days=1), m["da"]
    out.append((sq, dal, fine))
    return [(s, a, b) for s, a, b in out if s and a <= b]


def partite_squadre(per: list[tuple], stagione: str) -> int:
    n = 0
    for sq, a, b in per:
        r = L.q("""SELECT COUNT(*) AS n FROM nba_partite WHERE stagione = %s AND tipo = ANY(%s) AND stato = 'STATUS_FINAL'
                   AND %s IN (casa, trasferta) AND data_et BETWEEN %s AND %s""", (stagione, TIPI, sq, a, b), one=True)
        n += int((r or {}).get("n") or 0)
    return n


def dati(team_id: str) -> dict:
    s = L.stagione()
    gioc = L.q("""SELECT g.id, g.nome_common, g.nome_bref, g.espn_id, r.ruolo FROM contratti c
                   JOIN giocatori g ON g.id = c.giocatore_id
                   LEFT JOIN ruolo_attuale r ON r.giocatore_id = g.id AND r.stagione = %s
                   WHERE c.attivo AND c.team_id = %s""", (s, team_id), many=True) or []
    bref = {r["n"]: r for r in (L.q("""SELECT DISTINCT ON (lower(nome_bref)) lower(nome_bref) AS n, fantamedia, g, timestamp
                                         FROM bref_stats WHERE stagione = %s AND fantamedia IS NOT NULL
                                         ORDER BY lower(nome_bref), timestamp DESC, id DESC""",
                                      (str(int(s) + 1),), many=True) or [])}
    inizio = (L.q("SELECT MIN(data_et) AS d FROM nba_partite WHERE stagione = %s AND tipo = ANY(%s)", (s, TIPI), one=True) or {}).get("d")
    cand = []
    quando = (L.q("SELECT MAX(timestamp) AS t FROM bref_stats WHERE stagione = %s", (str(int(s) + 1),), one=True) or {}).get("t")
    al = quando.date() if hasattr(quando, "date") else quando        # v8.33.0: l'ultima rilevazione, uguale per tutti
    for g in gioc:
        b = bref.get((g.get("nome_bref") or "").lower())
        if not b or not g.get("ruolo") or not inizio or not al:
            continue
        per = periodi(g["espn_id"], inizio, al) if g.get("espn_id") else []
        tot = partite_squadre(per, s)
        gp = int(b["g"] or 0)
        cand.append({"ruolo": g["ruolo"], "nome": g["nome_common"], "media_n": float(b["fantamedia"]), "gp": gp, "tot": tot,
                     "perc": round(gp / tot * 100) if tot else 0, "nba": per[0][0] if per else "",
                     "ok": bool(tot) and gp * 100 >= SOGLIA * tot})
    righe, esclusi = [], []
    for ruolo in RUOLI:
        del_ruolo = sorted([c for c in cand if c["ruolo"] == ruolo], key=lambda c: -c["media_n"])
        top = next((c for c in del_ruolo if c["ok"]), None)
        esclusi += [c for c in del_ruolo if not c["ok"] and (top is None or c["media_n"] > top["media_n"])]
        righe.append({**top, "media": tp(top["media_n"])} if top else
                     {"ruolo": ruolo, "nome": "", "nba": "", "media": "–", "gp": 0, "tot": 0, "perc": 0})
    somma = sum(r["media_n"] for r in righe if r.get("media_n") is not None)
    from shared.periodo import stagione_txt
    return {"squadra": L.nome(team_id), "soglia": SOGLIA, "somma": tp(somma),
            "sotto": f"I 5 migliori per fantamedia della stagione {stagione_txt(s)}, uno per ruolo, tra chi ha giocato "
                     f"almeno il {SOGLIA}% delle partite della sua squadra NBA",
            "righe": righe, "esclusi": [{**x, "media": tp(x["media_n"])} for x in sorted(esclusi, key=lambda c: -c["media_n"])],
            "nota": ("Fantamedia e partite giocate da Basketball-Reference"
                     + (f" (rilevazione del {quando:%d/%m})" if quando else "")
                     + "; partite della sua squadra: quelle delle squadre in cui è stato, nei periodi in cui c'era. "
                       "Ruoli del Fanta, solo giocatori sotto contratto. /top_quintetto [SQUADRA]")}


def immagine(d: dict) -> bytes:
    import typst
    return typst.compile(TEMPLATE, root="/", format="png", ppi=170, sys_inputs={"dati": json.dumps(d, ensure_ascii=False, default=str)})


async def cmd_top_quintetto(update, context):
    import asyncio
    from shared.squadre import cerca_squadra
    msg = update.effective_message
    q = " ".join(context.args or []).strip()
    sq = cerca_squadra(q, L.squadre()) if q else L.squadra_del_gm(update.effective_user.id)
    if not sq:
        await msg.reply_text(f"Squadra non trovata: «{q}»." if q else "Uso: /top_quintetto SQUADRA (senza, la tua squadra).")
        return
    d = await asyncio.to_thread(dati, sq["id"])
    if not any(r["nome"] for r in d["righe"]):
        await msg.reply_text(f"{e(d['squadra'])}: nessun giocatore con la fantamedia di Basketball-Reference, per ora.", parse_mode="HTML")
        return
    png = await asyncio.to_thread(immagine, d)
    await msg.reply_photo(png, caption=f"🏀 Top quintetto di <b>{e(d['squadra'])}</b> · somma {d['somma']}", parse_mode="HTML")
