import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""/top_quintetto [SQUADRA] (v7.48.0, Luca 03/12): i 5 migliori per fantamedia bref, uno per ruolo, tra chi ha giocato
almeno il 20% delle partite delle sue squadre NBA nei periodi in cui c'era (shared/top_quintetto.py)."""
import asyncio, types
from datetime import date, datetime, timezone
import config, db
from shared import top_quintetto as TQ
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
S = config.stagione()
db.q("DELETE FROM contratti WHERE giocatore_id IN (SELECT id FROM giocatori WHERE nome_bref LIKE 'Tq %%')")
db.q("DELETE FROM cambi_ruolo WHERE giocatore_id IN (SELECT id FROM giocatori WHERE nome_bref LIKE 'Tq %%')")
db.q("DELETE FROM giocatori WHERE nome_bref LIKE 'Tq %%'")
db.q("DELETE FROM bref_stats WHERE nome_bref LIKE 'Tq %%'")
db.q("DELETE FROM nba_movimenti WHERE atleta LIKE 'tq%%'"); db.q("DELETE FROM nba_atleti WHERE atleta LIKE 'tq%%'")
db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'tqp%%'")
# 20 partite finite di AAA e 20 di BBB, dal 01/11 al 20/11; una di AAA ancora da giocare non conta
for i in range(20):
    d = date(2026, 11, 1 + i)
    for sq, avv in (("AAA", "XXX"), ("BBB", "YYY")):
        db.salva_partite_nba([{"espn_id": f"tqp{sq}{i}", "stagione": S, "tipo": 2, "data_et": d, "casa": sq, "trasferta": avv,
                               "inizio": datetime(2026, 11, 1 + i, 23, 0, tzinfo=timezone.utc), "stato": "STATUS_FINAL"}])
db.salva_partite_nba([{"espn_id": "tqpAAAx", "stagione": S, "tipo": 2, "data_et": date(2026, 11, 25), "casa": "AAA", "trasferta": "XXX",
                       "inizio": datetime(2026, 11, 25, 23, 0, tzinfo=timezone.utc), "stato": "STATUS_SCHEDULED"}])
GIOC = [  # nome, ruolo, fantamedia, partite giocate, squadra ESPN di adesso
    ("Tq Pg1", "PG", 30.0, 18, "AAA"), ("Tq Pg2", "PG", 35.0, 3, "AAA"),      # Pg2 più media ma 3 su 20 (15%): escluso
    ("Tq Sg1", "SG", 22.5, 4, "AAA"),                                       # 4 su 20 = 20% esatto: entra
    ("Tq Sf1", "SF", 25.0, 10, "BBB"),                                      # trade AAA → BBB il 11/11: 10 su 20
    ("Tq Pf1", "PF", 18.0, 20, "AAA"), ("Tq Pf2", "PF", 12.0, 20, "AAA"),
]
gid = {}
for n, ruolo, fm, g, sq in GIOC:
    a = "tq" + n[3:].lower()
    gid[n] = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
                  (n, n, n.lower(), a), one=True)["id"]
    db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) "
         "VALUES (%s, 'team01', 5, 2, %s, 'normale', TRUE)", (gid[n], S))
    db.q("INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_a, stagione, tipo) VALUES (%s, 'team01', %s, %s, 'iniziale')", (gid[n], ruolo, S))
    db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES (%s, %s, %s) ON CONFLICT (atleta) DO UPDATE SET squadra = EXCLUDED.squadra", (a, n, sq))
    z = ", fga, fgm, ftm, fta, fg3m, orb, drb, ast, stl, blk, tov) VALUES (%s, %s, %s, %s, %s, 0,0,0,0,0,0,0,0,0,0,0)"
    # la fantamedia la calcola il trigger dalle statistiche: con tutto a 0 tranne i punti, metà dei punti
    db.q("INSERT INTO bref_stats (timestamp, stagione, nome_bref, g, pts" + z, ("2026-11-15", str(int(S) + 1), n, g, 2))
    db.q("INSERT INTO bref_stats (timestamp, stagione, nome_bref, g, pts" + z, ("2026-11-21 08:00+00", str(int(S) + 1), n, g, 2 * fm))
# v8.33.0: chi non gioca da tempo ha l'ultima riga bref vecchia (lo scraper salva solo quando cambia qualcosa):
# Pf3 ha giocato 2 partite fino al 02/11 e basta; le partite di AAA si contano fino all'ultima rilevazione (20), non 2
_a3 = "tqpf3"
gid["Tq Pf3"] = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES ('Tq Pf3', 'Tq Pf3', 'tq pf3', %s) RETURNING id",
                     (_a3,), one=True)["id"]
db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) "
     "VALUES (%s, 'team01', 5, 2, %s, 'normale', TRUE)", (gid["Tq Pf3"], S))
db.q("INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_a, stagione, tipo) VALUES (%s, 'team01', 'PF', %s, 'iniziale')", (gid["Tq Pf3"], S))
db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES (%s, 'Tq Pf3', 'AAA') ON CONFLICT (atleta) DO UPDATE SET squadra = 'AAA'", (_a3,))
db.q("INSERT INTO bref_stats (timestamp, stagione, nome_bref, g, pts" + z, ("2026-11-02 08:00+00", str(int(S) + 1), "Tq Pf3", 2, 60))
db.q("INSERT INTO nba_movimenti (atleta, giorno, da, a) VALUES ('tqsf1', '2026-11-11', 'AAA', 'BBB')")
per = TQ.periodi("tqsf1", date(2026, 11, 1), date(2026, 11, 21))
ok(per == [("BBB", date(2026, 11, 11), date(2026, 11, 21)), ("AAA", date(2026, 11, 1), date(2026, 11, 10))],
   f"periodi: BBB dall'11/11, AAA prima {per}")
ok(TQ.partite_squadre(per, S) == 20, "partite delle sue squadre nei periodi: 10 di AAA + 10 di BBB")
d = TQ.dati("team01")
r = {x["ruolo"]: x for x in d["righe"]}
ok(r["PG"]["nome"] == "Tq Pg1" and r["PG"]["media"] == "30,00" and r["PG"]["gp"] == 18 and r["PG"]["tot"] == 20,
   "PG: Pg2 ha più media ma il 15%: entra Pg1 (ultima rilevazione bref)")
ok(r["SG"]["nome"] == "Tq Sg1" and r["SG"]["perc"] == 20, "20% esatto: entra")
ok(r["SF"]["nome"] == "Tq Sf1" and r["SF"]["tot"] == 20 and r["SF"]["perc"] == 50 and r["SF"]["nba"] == "BBB",
   "dopo un trade: partite di tutte e due le squadre, nei suoi periodi")
ok(r["PF"]["nome"] == "Tq Pf1" and r["C"]["nome"] == "" and r["C"]["media"] == "–", "il migliore del ruolo; ruolo senza nessuno: vuoto")
_pf3 = next((x for x in d["esclusi"] if x["nome"] == "Tq Pf3"), None)
ok(_pf3 and _pf3["gp"] == 2 and _pf3["tot"] == 20 and _pf3["perc"] == 10,
   f"chi non gioca da tempo: partite della squadra fino all'ultima rilevazione, 2 su 20, escluso {_pf3}")
ok([x["nome"] for x in d["esclusi"]] == ["Tq Pg2", "Tq Pf3"] and d["esclusi"][0]["perc"] == 15, "esclusi: solo chi sarebbe entrato per media")
ok(d["somma"] == "95,50" and "21/11" in d["nota"], f"somma delle 4 medie e data della rilevazione ({d['somma']})")
ok(TQ.immagine(d)[:4] == b"\x89PNG", "immagine")
if _os.environ.get("TOPQ_PNG"):
    open(_os.environ["TOPQ_PNG"], "wb").write(TQ.immagine(d))
risp = []
class M:
    async def reply_text(s, x, **k): risp.append(("t", x))
    async def reply_photo(s, p, **k): risp.append(("f", k.get("caption")))
asyncio.run(TQ.cmd_top_quintetto(types.SimpleNamespace(effective_message=M(), effective_user=types.SimpleNamespace(id=101)),
                                 types.SimpleNamespace(args=[])))
ok(risp and risp[-1][0] == "f" and "somma 95,50" in risp[-1][1], f"senza argomenti: la squadra del GM {risp[-1:]}")
asyncio.run(TQ.cmd_top_quintetto(types.SimpleNamespace(effective_message=M(), effective_user=types.SimpleNamespace(id=999)),
                                 types.SimpleNamespace(args=["xyzxyz"])))
ok(risp[-1][0] == "t" and "non trovata" in risp[-1][1], "squadra sbagliata")
db.q("DELETE FROM contratti WHERE giocatore_id = ANY(%s)", (list(gid.values()),))
db.q("DELETE FROM cambi_ruolo WHERE giocatore_id = ANY(%s)", (list(gid.values()),))
db.q("DELETE FROM giocatori WHERE id = ANY(%s)", (list(gid.values()),))
db.q("DELETE FROM bref_stats WHERE nome_bref LIKE 'Tq %%'")
db.q("DELETE FROM nba_movimenti WHERE atleta LIKE 'tq%%'"); db.q("DELETE FROM nba_atleti WHERE atleta LIKE 'tq%%'")
db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'tqp%%'")
