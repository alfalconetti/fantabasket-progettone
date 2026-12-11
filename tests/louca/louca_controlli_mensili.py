import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""controlli_mensili.py (v8.13.0): le prove del 1° del mese. Il mese prima; /xpartita con la probabilità della vigilia
(l'ultima prima della prima partita NBA, non quella dopo); le quote vere dei giocatori; i rientri; il job manda il
riassunto e il .md sul canale log; una parte che si rompe non ferma le altre."""
import asyncio, types
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
import quote as Q; Q.migra()
import controlli_mensili as CM
S = config.stagione()
db.q("TRUNCATE lega_quote, lega_quote_giocatori, lega_quote_storico, lega_giornate, nba_tabellini, nba_partite, nba_infortuni")
ok(CM.mese_prima(date(2026, 12, 1)) == (date(2026, 11, 1), date(2026, 12, 1)) and CM.mese_prima(date(2027, 1, 1))[0] == date(2026, 12, 1),
   "il mese prima")
D = date(2026, 11, 10)
db.q("INSERT INTO lega_giornate (stagione, numero, dal, al) VALUES (%s, 7, %s, %s)", (S, D, D + timedelta(days=2)))
db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
        VALUES ('cm1', %s, 2, %s, %s, 'AAA', 'BBB', 'STATUS_FINAL')""", (S, D, datetime(2026, 11, 11, 0, tzinfo=timezone.utc)))
VIG = datetime(2026, 11, 10, 20, tzinfo=timezone.utc)
for i, (p_vig, p_dopo, esito) in enumerate(((0.85, 0.2, "casa"), (0.82, 0.9, "trasferta"), (0.3, 0.3, "trasferta"), (0.55, 0.5, "casa"))):
    rid = db.q("""INSERT INTO lega_quote (stagione, giornata, casa, trasferta, p_casa, q_casa, q_trasferta, esito)
                  VALUES (%s, 7, %s, %s, %s, 1.5, 2.5, %s) RETURNING id""", (S, f"t{i}a", f"t{i}b", p_dopo, esito), one=True)["id"]
    db.q("INSERT INTO lega_quote_storico (quando, tipo, rif, p) VALUES (%s, 'partita', %s, %s)", (VIG, rid, p_vig))
    db.q("INSERT INTO lega_quote_storico (quando, tipo, rif, p) VALUES (%s, 'partita', %s, %s)", (VIG + timedelta(days=1), rid, p_dopo))
cal = CM.calibrazione_partite(S, date(2026, 11, 1), date(2026, 12, 1))
ok(cal[0].startswith("  4 partite") and any("favorita 80%-90%: ha vinto 1/2" in x for x in cal),
   f"/xpartita: la probabilità della vigilia (85% e 82%, una vinta e una persa), non quella dopo\n" + "\n".join(cal))
for k in range(40):
    db.q("""INSERT INTO lega_quote_giocatori (stagione, giornata, notte, atleta, linea, p_over, q_over, q_under, esito)
            VALUES (%s, 7, %s, %s, 40.5, %s, 1.8, 1.8, %s)""", (S, D + timedelta(days=k % 3), f"cm{k}", 0.47, "over" if k % 2 else "under"))
db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, stato, preso) VALUES (%s, 'cm1', 'x', 'Out', %s)", (D - timedelta(days=3), VIG))
qv = CM.quote_vere(S, date(2026, 11, 1), date(2026, 12, 1))
ok(qv[0].startswith("  40 decisi: over 50% (previsto 47%)"), "le quote vere: over uscito contro previsto\n" + "\n".join(qv))
ri = CM.rientri(S, date(2026, 11, 1), date(2026, 12, 1))
ok(any("rientrati" in x and "su 1" in x for x in ri) and any("gli altri" in x and "su 39" in x for x in ri), "i rientri\n" + "\n".join(ri))
CM.metodi = lambda s, dal: 1 / 0                                    # una parte che si rompe
t = CM.report(date(2026, 12, 1))
ok("Prove del mese · 11/2026" in t and "2. Giocatori, i metodi\n  ⚠️ non riuscita" in t and "6. Il banco" in t,
   "il report: una parte rotta non ferma le altre\n" + t)


class Bot:
    def __init__(s): s.m, s.d = [], []
    async def send_message(s, chat_id, text, **k): s.m.append((chat_id, text))
    async def send_document(s, chat_id, document, **k): s.d.append((chat_id, document.name))
bot = Bot()
asyncio.run(CM.job_mensile(types.SimpleNamespace(bot=bot)))
ok(len(bot.m) == 1 and bot.m[0][0] == config.canale_log() and len(bot.d) == 1 and bot.d[0][1].startswith("prove_"),
   f"sul canale log: il riassunto e il .md {bot.m} {bot.d}")
db.q("TRUNCATE lega_quote, lega_quote_giocatori, lega_quote_storico, lega_giornate, nba_tabellini, nba_partite, nba_infortuni")
