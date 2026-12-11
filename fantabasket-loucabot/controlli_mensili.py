"""
Le prove del 1° del mese (v8.13.0, Luca 11/12: «segna queste opzioni che poi si testeranno da sole e manderanno i
log», anche per /xpartita): alle orari.controlli_mensili, sul canale log di loucabot, un riassunto e il file .md
completo del mese appena finito. Solo lettura: niente cambia da solo, si decide guardando i numeri.

1. /xpartita: le probabilità di vittoria salvate alla vigilia (lega_quote_storico, l'ultima prima della prima
   partita NBA della giornata) contro chi ha vinto davvero, fascia per fascia, e il Brier.
2. Giocatori, i metodi (verifiche_quote.valuta_metodi: A normale, B partite vere, C forma comune) sulle partite del
   mese: log loss, e qual è il più giusto.
3. Giocatori, i pesi del centro (verifiche_quote.valuta_pesi: attuale, uguali, metà vita 3/5/8/12, minuti, scarti):
   errore, log loss, e quanto guadagnerebbe chi li usa contro le quote dei gradini. È anche la prova dei pesi di
   /xpartita (gli xFP sono gli stessi «attuale»).
4. Le quote vere offerte (lega_quote_giocatori decise nel mese): quante volte è uscito l'over, calibrazione.
5. I rientri: i giocatori Out in un report dei 10 giorni prima della notte, contro gli altri (vanno più spesso
   under? allora serve una correzione).
6. Il banco: puntato, pagato e guadagno per mercato (singole partite, singoli giocatori, multiple), dalle tabelle
   di QF Games.
Una variante «batte le quote» solo con almeno MIN_SCOMMESSE scommesse e guadagno sopra 0: allora la riga lo dice.
"""
import logging
import math
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import config
import db

logger = logging.getLogger(__name__)
ROMA = ZoneInfo("Europe/Rome")
MIN_SCOMMESSE = 300
FASCE = ((0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01))


def mese_prima(oggi: date) -> tuple[date, date]:
    """(primo giorno, primo giorno del mese dopo) del mese prima di `oggi`."""
    fine = oggi.replace(day=1)
    inizio = (fine - timedelta(days=1)).replace(day=1)
    return inizio, fine


def _pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def calibrazione_partite(s: str, dal: date, al: date) -> list[str]:
    righe = db.q("""SELECT q.id, q.giornata, q.esito, g.dal FROM lega_quote q
                    JOIN lega_giornate g ON g.stagione = q.stagione AND g.numero = q.giornata
                    WHERE q.stagione = %s AND q.esito IS NOT NULL AND g.dal >= %s AND g.dal < %s""", (s, dal, al), many=True) or []
    punti = []
    for r in righe:
        primo = db.q("SELECT MIN(inizio) AS i FROM nba_partite WHERE data_et = %s", (r["dal"],), one=True)
        p = db.q("""SELECT p FROM lega_quote_storico WHERE tipo = 'partita' AND rif = %s AND quando < %s
                    ORDER BY quando DESC LIMIT 1""", (r["id"], primo["i"] or datetime.max.replace(tzinfo=timezone.utc)), one=True)
        if p and p["p"] is not None:
            punti.append((float(p["p"]), r["esito"] == "casa"))
    if not punti:
        return ["  nessuna partita con la quota della vigilia"]
    brier = sum((p - v) ** 2 for p, v in punti) / len(punti)
    out = [f"  {len(punti)} partite, Brier {brier:.3f} (50/50 = 0,250; più basso meglio)"]
    for a, b in FASCE:
        g = [(max(p, 1 - p), (p >= 0.5) == v) for p, v in punti if a <= max(p, 1 - p) < b]
        if g:
            out.append(f"  favorita {a:.0%}-{min(b, 1):.0%}: ha vinto {sum(x for _, x in g)}/{len(g)} "
                       f"({_pct(sum(x for _, x in g) / len(g))}, prevista {_pct(sum(p for p, _ in g) / len(g))})")
    return out


def metodi(s: str, dal: date) -> list[str]:
    import verifiche_quote as VQ
    r = VQ.valuta_metodi(s, dal=dal)
    if not r:
        return ["  nessuna partita da valutare"]
    nomi = {"A": "A normale", "B": "B partite vere", "C": "C forma comune"}
    ll = {m: VQ._logloss(r, m) for m in "ABC"}
    out = [f"  {len(r)} partite · " + " · ".join(f"{nomi[m]} {ll[m]:.4f}" for m in "ABC") + " (moneta 0,6931)"]
    out.append(f"  il più giusto: {nomi[min(ll, key=ll.get)]} (in uso: C)")
    return out


def pesi(s: str, dal: date) -> list[str]:
    import verifiche_quote as VQ
    r, beta = VQ.valuta_pesi(s, dal=dal)
    if not r:
        return ["  nessuna partita da valutare"]
    n = len(r)
    out = [f"  {n} partite, β della forma recente {beta:+.3f}"]
    for k in r[0]["p"]:
        e = [x["fp"] - x["centro"][k] for x in r]
        rmse = math.sqrt(sum(v * v for v in e) / n)
        ll = -sum(math.log(min(max(x["p"][k] if x["over"] else 1 - x["p"][k], 1e-4), 1 - 1e-4)) for x in r) / n
        riga = f"  {k:<13} errore {rmse:5.2f} · log loss {ll:.4f}"
        if k != "attuale":
            punt, vinto = 0, 0.0
            for x in r:
                pa = min(max(x["p"]["attuale"], 0.02), 0.98)
                qo, qu = 1 / (pa * 1.10), 1 / ((1 - pa) * 1.10)
                pv = x["p"][k]
                if pv * qo > 1:
                    punt += 1
                    vinto += qo if x["over"] else 0
                elif (1 - pv) * qu > 1:
                    punt += 1
                    vinto += qu if not x["over"] else 0
            g = (vinto - punt) / punt if punt else 0.0
            riga += f" · contro le quote {g:+.1%} su {punt}"
            if punt >= MIN_SCOMMESSE and g > 0:
                riga += "  ⚠️ batte le quote: da guardare"
        out.append(riga)
    return out


def quote_vere(s: str, dal: date, al: date) -> list[str]:
    r = db.q("""SELECT p_over, esito FROM lega_quote_giocatori WHERE stagione = %s AND notte >= %s AND notte < %s
                AND esito IN ('over', 'under')""", (s, dal, al), many=True) or []
    if not r:
        return ["  nessun over/under deciso"]
    over = sum(x["esito"] == "over" for x in r)
    brier = sum((float(x["p_over"]) - (x["esito"] == "over")) ** 2 for x in r) / len(r)
    out = [f"  {len(r)} decisi: over {_pct(over / len(r))} (previsto {_pct(sum(float(x['p_over']) for x in r) / len(r))}), "
           f"Brier {brier:.4f} (moneta 0,2500)"]
    for a, b in ((0, 0.45), (0.45, 0.5), (0.5, 0.55), (0.55, 1.01)):
        g = [x for x in r if a <= float(x["p_over"]) < b]
        if len(g) >= 10:
            out.append(f"  over dato {a:.0%}-{min(b, 1):.0%}: uscito {_pct(sum(x['esito'] == 'over' for x in g) / len(g))} ({len(g)})")
    return out


def rientri(s: str, dal: date, al: date) -> list[str]:
    r = db.q("""SELECT q.atleta, q.notte, q.esito,
                       EXISTS (SELECT 1 FROM nba_infortuni i WHERE i.atleta = q.atleta AND i.stato IN ('Out', 'Suspension')
                               AND i.giorno >= q.notte - 10 AND i.giorno < q.notte) AS rientro
                FROM lega_quote_giocatori q WHERE q.stagione = %s AND q.notte >= %s AND q.notte < %s
                AND q.esito IN ('over', 'under')""", (s, dal, al), many=True) or []
    if not r:
        return ["  nessun over/under deciso"]
    out = []
    for nome, g in (("rientrati (Out nei 10 giorni prima)", [x for x in r if x["rientro"]]), ("gli altri", [x for x in r if not x["rientro"]])):
        if g:
            out.append(f"  {nome}: over {_pct(sum(x['esito'] == 'over' for x in g) / len(g))} su {len(g)}")
    return out


def banco(s: str, dal: date, al: date) -> list[str]:
    if not db.q("SELECT to_regclass('giochi_fs_schedine') AS t", one=True)["t"]:
        return ["  QF Games non ha ancora le tabelle delle Fantaschedine"]
    out = []
    tot_p = tot_v = 0.0
    for nome in ("singole partite", "singoli giocatori", "multiple"):
        x = db.q("""SELECT COUNT(*) AS n, COALESCE(SUM(puntata), 0) AS p, COALESCE(SUM(vincita), 0) AS v FROM giochi_fs_schedine s
                    WHERE s.stagione = %s AND s.creata >= %s AND s.creata < %s AND s.stato IN ('vinta', 'persa', 'rimborsata')
                    AND (CASE WHEN s.eventi > 1 THEN 'multiple'
                              WHEN EXISTS (SELECT 1 FROM giochi_fs_eventi e WHERE e.schedina_id = s.id AND e.tipo = 'partita')
                              THEN 'singole partite' ELSE 'singoli giocatori' END) = %s""", (s, dal, al, nome), one=True)
        if x["n"]:
            p, v = float(x["p"]), float(x["v"])
            tot_p += p
            tot_v += v
            out.append(f"  {nome}: {x['n']} schedine, puntati {p:.0f}, pagati {v:.0f}, il banco {p - v:+.0f} ({(p - v) / p:+.1%})")
    if not out:
        return ["  nessuna schedina decisa"]
    if tot_p:
        out.append(f"  totale: puntati {tot_p:.0f}, pagati {tot_v:.0f}, il banco {tot_p - tot_v:+.0f} ({(tot_p - tot_v) / tot_p:+.1%})")
    return out


def report(oggi: date | None = None) -> str:
    oggi = oggi or datetime.now(ROMA).date()
    s = config.stagione()
    dal, al = mese_prima(oggi)
    parti = [(f"1. /xpartita: probabilità della vigilia contro i risultati", lambda: calibrazione_partite(s, dal, al)),
             ("2. Giocatori, i metodi", lambda: metodi(s, dal)),
             ("3. Giocatori e xFP, i pesi del centro", lambda: pesi(s, dal)),
             ("4. Le quote vere dei giocatori", lambda: quote_vere(s, dal, al)),
             ("5. I rientri dagli infortuni", lambda: rientri(s, dal, al)),
             ("6. Il banco delle Fantaschedine", lambda: banco(s, dal, al))]
    out = [f"🧪 Prove del mese · {dal:%m/%Y} (dal {dal:%d/%m} al {al - timedelta(days=1):%d/%m})", ""]
    for titolo, f in parti:
        out.append(titolo)
        try:
            out += f()
        except Exception as err:
            logger.warning("Prove del mese, %s: %s", titolo, err)
            out.append(f"  ⚠️ non riuscita: {err}")
        out.append("")
    return "\n".join(out).rstrip()


async def job_mensile(context) -> None:
    import asyncio
    import io
    canale = config.canale_log()
    if not canale:
        return
    try:
        t = await asyncio.to_thread(report)
    except Exception as err:
        logger.warning("Prove del mese: %s", err)
        return
    corto = "\n".join(l for l in t.splitlines() if not l.startswith("  ") or "⚠️" in l or "il più giusto" in l
                      or "totale:" in l or "Brier" in l)
    try:
        await context.bot.send_message(chat_id=canale, text=corto[:4000])
        f = io.BytesIO(t.encode())
        f.name = f"prove_{datetime.now(ROMA):%Y_%m}.md"
        await context.bot.send_document(chat_id=canale, document=f)
    except Exception as err:
        logger.warning("Prove del mese, invio: %s", err)
