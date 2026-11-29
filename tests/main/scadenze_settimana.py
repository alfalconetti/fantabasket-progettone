import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v7.43.0 (Luca, 29/11): proposte di trade non votate da 7 giorni → scadute (lo sanno i GM); trade che aspettano gli
admin da 7 giorni → un promemoria (una volta) coi bottoni; richieste al gruppo admin aperte da 7 giorni → scadute, il
GM avvisato e l'elenco nel gruppo; i bottoni vecchi rispondono «già gestita»."""
import asyncio, json, os
import database as db
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
import settings
S = settings.stagione_corrente()
g = json.load(open(os.environ["GLOBALS_PATH"])); g["admin_group_id"] = -100; json.dump(g, open(os.environ["GLOBALS_PATH"], "w"))
db._q("TRUNCATE trade RESTART IDENTITY CASCADE")
db._q("DELETE FROM richieste_admin"); db._q("DELETE FROM avvisi_inviati")
from handlers import scadenze_settimana as SC
import teams as tm
mandati = []
class Bot:
    async def send_message(self, chat_id=None, text="", **k): mandati.append((chat_id, text, k.get("reply_markup")))
vecchia = db.crea_trade_bozza("team01", 2, S)
db.aggiungi_squadra_trade(vecchia, "team01", 1); db.aggiungi_squadra_trade(vecchia, "team02", 2)
db._q("UPDATE trade SET stato='proposta', aggiornato = NOW() - INTERVAL '8 days' WHERE id=%s", (vecchia,))
db._q("INSERT INTO trade_voti (trade_id, team_id, voto) VALUES (%s, 'team02', 'pending')", (vecchia,))
nuova = db.crea_trade_bozza("team03", 2, S)
db._q("UPDATE trade SET stato='proposta', aggiornato = NOW() - INTERVAL '6 days' WHERE id=%s", (nuova,))
ferma = db.crea_trade_bozza("team04", 2, S)
db._q("UPDATE trade SET stato='in_approvazione', aggiornato = NOW() - INTERVAL '9 days' WHERE id=%s", (ferma,))
gid = db._qval("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES ('Scad Prova', 'Scad Prova', 'scad prova') RETURNING id")
db._q("INSERT INTO richieste_admin (tipo, chiave, team_id, creato) VALUES ('saedro', %s, 'team01', NOW() - INTERVAL '8 days')", (gid,))
db._q("INSERT INTO richieste_admin (tipo, chiave, team_id, creato) VALUES ('dpe', %s, 'team02', NOW() - INTERVAL '2 days')", (gid,))
n = asyncio.run(SC.esegui(Bot()))
ok(n == {"trade": 1, "promemoria": 1, "richieste": 1, "voti": 0}, f"un giro: una trade scaduta, un promemoria, una richiesta ({n})")
ok(db.get_trade(vecchia)["stato"] == "scaduta" and db.get_trade(nuova)["stato"] == "proposta" and db.get_trade(ferma)["stato"] == "in_approvazione",
   "scade solo la proposta di 8 giorni; quella di 6 e quella dagli admin restano")
gm = {str(x) for t in ("team01", "team02") for x in (tm.get_team_by_id(t) or {}).get("gm_ids", [])}
ok(gm and {str(c) for c, t, _ in mandati if "è <b>scaduta</b>: in 7 giorni" in t} >= gm and any("mancava" in t for _, t, _ in mandati),
   "i GM delle squadre della trade lo sanno (con chi non ha votato)")
pro = [x for x in mandati if x[0] == -100 and "Promemoria" in x[1]]
ok(len(pro) == 1 and {b.callback_data for r in pro[0][2].inline_keyboard for b in r} == {f"trade_admin:ok:{ferma}", f"trade_admin:no:{ferma}"},
   "promemoria nel gruppo admin coi bottoni Approva / Rifiuta")
ok(any(x[0] == -100 and "Richieste scadute" in x[1] and "Saedro" in x[1] for x in mandati)
   and any("richiesta di <b>Saedro</b>" in t for _, t, _ in mandati), "richiesta scaduta: il GM e il gruppo admin")
ok(db.chiudi_richiesta("saedro", gid, "approvata", "Adm") == "gestita", "il bottone vecchio di una richiesta scaduta: «già gestita»")
ok(db.apri_richiesta("saedro", gid, "team01") and db.chiudi_richiesta("saedro", gid, "approvata", "Adm") == "ok",
   "il GM la rifà: la nuova si approva")
mandati.clear()
n = asyncio.run(SC.esegui(Bot()))
ok(n == {"trade": 0, "promemoria": 0, "richieste": 0, "voti": 0} and not mandati, "il giro dopo: niente di doppio (il promemoria una volta sola)")
db._q("UPDATE trade SET aggiornato = NOW() - INTERVAL '8 days' WHERE id = %s", (ferma,))
ok(len(SC.approvazioni_vecchie()) == 1, "se la trade si muove (aggiornato cambia) e si ferma di nuovo, un altro promemoria")
# v7.43.1 (Luca, 29/11): al quinto giorno un promemoria coi bottoni ai GM che non hanno ancora votato, una volta
cinque = db.crea_trade_bozza("team01", 2, S)
db.aggiungi_squadra_trade(cinque, "team01", 1); db.aggiungi_squadra_trade(cinque, "team02", 2); db.aggiungi_squadra_trade(cinque, "team03", 3)
db._q("UPDATE trade SET stato='proposta', aggiornato = NOW() - INTERVAL '5 days 2 hours' WHERE id=%s", (cinque,))
db._q("INSERT INTO trade_voti (trade_id, team_id, voto) VALUES (%s, 'team02', 'accettato'), (%s, 'team03', 'pending')", (cinque, cinque))
mandati.clear()
n = asyncio.run(SC.esegui(Bot()))
g3 = {str(x) for x in (tm.get_team_by_id("team03") or {}).get("gm_ids", [])}
g2 = {str(x) for x in (tm.get_team_by_id("team02") or {}).get("gm_ids", [])}
pr = [x for x in mandati if "aspetta ancora il tuo voto" in x[1]]
ok(n["voti"] == 1 and pr and {str(c) for c, _, _ in pr} == g3 and not ({str(c) for c, _, _ in pr} & g2)
   and {b.callback_data for r in pr[0][2].inline_keyboard for b in r} == {f"trade_voto:si:{cinque}:team03", f"trade_voto:no:{cinque}:team03"}
   and "scade il" in pr[0][1] and db.get_trade(cinque)["stato"] == "proposta",
   "al quinto giorno: promemoria coi bottoni solo a chi non ha votato, la trade resta in voto")
mandati.clear()
ok(asyncio.run(SC.esegui(Bot()))["voti"] == 0 and not mandati, "il promemoria del voto una volta sola")
from handlers.trade_comune import _STATI
ok("scaduta" in _STATI and "scaduta" in db._q("SELECT pg_get_constraintdef(oid) AS d FROM pg_constraint WHERE conname = 'trade_stato_check'", one=True)["d"],
   "stato «scaduta» nel CHECK e nelle etichette")
import handlers.trade_esegui as TE, types
try:
    asyncio.run(TE._esegui_trade(types.SimpleNamespace(bot=Bot()), vecchia, "TRADE-X"))
    ok(False, "una trade scaduta non si esegue")
except TE.TradeNonEseguibile as e:
    ok("scaduta" in str(e), f"una trade scaduta non si esegue ({e})")
db._q("DELETE FROM richieste_admin WHERE chiave = %s", (gid,)); db._q("DELETE FROM giocatori WHERE id = %s", (gid,))
db._q("TRUNCATE trade RESTART IDENTITY CASCADE")
