import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""quote.py (v8.13.0, Fantaschedine): il banco delle quote di loucabot. Partite dalla probabilità di /xpartita (qui
finta) col margine; i 3 titolari migliori di ogni quintetto che giocano la prossima notte, Out esclusi; ricalcolo
solo se cambia la firma (quintetto); chiuso mentre si gioca; esiti dei giocatori a notte congelata (rimborso se non
entra), di nuovo se un tabellino cambia dopo; esiti delle partite alla convalida."""
import importlib.util, random
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("ipadb", _os.path.join(ROOT, "fantabasket-ipanchinari", "db.py"))
ipadb = importlib.util.module_from_spec(spec); spec.loader.exec_module(ipadb)
db.init_db(); ipadb.init_db()
import congelamento as CG; CG.migra()
import quote as Q; Q.migra()
import partita as PA, xpartita as XP
from shared import schedine_regole as SR
db.q("TRUNCATE nba_tabellini, nba_infortuni, nba_atleti, nba_partite, lega_giornate, lega_partite, lega_risultati, lega_calcoli")
db.q("TRUNCATE ipa_formazioni, ipa_panchine, ipa_stato_giornata, ipa_quintetto")
db.q("TRUNCATE lega_quote, lega_quote_giocatori, lega_quote_storico, lega_quote_stato")
db.q("DELETE FROM giocatori WHERE espn_id LIKE 'qq%%'")
S = config.stagione()
config.fase = lambda: "regular-season-fa"
D = date(2026, 12, 15)
N = 9
rng = random.Random(4)
gid = {}
for i in range(1, 21):
    gid[i] = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
                  (f"Quota {i}", f"Quota {i}", f"quota {i}", f"qq{i}"), one=True)["id"]
SQ = {i: ("AAA", "BBB", "CCC", "DDD")[(i - 1) // 5] for i in range(1, 21)}


def partita(pid, giorno, casa, trasf, stato="STATUS_FINAL", ora=23):
    db.salva_partite_nba([{"espn_id": pid, "stagione": S, "tipo": 2, "data_et": giorno, "casa": casa, "trasferta": trasf,
                           "inizio": datetime(giorno.year, giorno.month, giorno.day, ora, 0, tzinfo=timezone.utc), "stato": stato}])


def tab(pid, righe):
    db.salva_tabellino(pid, [{"partita": pid, "atleta": a, "nome": a, "squadra": sq, "titolare": True, "giocato": minuti is not None,
                              "minuti": minuti or 0, "pts": 0, "fgm": 0, "fga": 0, "tpm": 0, "tpa": 0, "ftm": 0, "fta": 0, "oreb": 0,
                              "dreb": 0, "ast": 0, "stl": 0, "blk": 0, "tov": 0, "pf": 0, "fp": fp or 0} for a, sq, fp, minuti in righe])


for k in range(40):                                  # la stagione fin qui: il giocatore i fa circa 18 + 2i
    d = D - timedelta(days=45 - k)
    for a, b in (("AAA", "BBB"), ("CCC", "DDD")):
        pid = f"qp{k}{a}"
        partita(pid, d, a, b)
        tab(pid, [(f"qq{i}", SQ[i], round((18 + 2 * i + rng.gauss(0, 6)) * 4) / 4, 30) for i in range(1, 21) if SQ[i] in (a, b)])
partita("qsera1", D, "AAA", "BBB", "STATUS_SCHEDULED")
partita("qsera2", D, "CCC", "DDD", "STATUS_SCHEDULED")
db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, stato, preso) VALUES (%s, 'qq5', 'Quota 5', 'Out', %s)",
     (D, datetime(D.year, D.month, D.day, 16, 0, tzinfo=timezone.utc)))
db.q("INSERT INTO lega_giornate (stagione, numero, dal, al) VALUES (%s, %s, %s, %s)", (S, N, D, D + timedelta(days=2)))
db.q("INSERT INTO lega_partite (stagione, giornata, casa, trasferta) VALUES (%s, %s, 'team01', 'team02'), (%s, %s, 'team03', 'team04')",
     (S, N, S, N))
for t, primo in (("team01", 1), ("team02", 6), ("team03", 11), ("team04", 16)):
    for j, ruolo in enumerate(("PG", "SG", "SF", "PF", "C")):
        db.q("INSERT INTO ipa_quintetto (team_id, ruolo, giocatore_id, fonte) VALUES (%s, %s, %s, 'gm')", (t, ruolo, gid[primo + j]))

PROB = {"team01": 0.6, "team03": 0.3}
chiamate = []


def dati_finti(s, n, casa, trasf, ora=None, turno=None, proiezione=False):
    chiamate.append(casa)
    return {"proiezione": {"p": (PROB[casa], 1 - PROB[casa])}}


PA.dati = dati_finti
ORA = datetime(D.year, D.month, D.day, 20, 0, tzinfo=timezone.utc)

r = Q.aggiorna(ORA)
ok(r["aperto"] and r["partite"] == 2, f"mercato aperto prima della palla a due: le due partite quotate {r}")
q1 = db.q("SELECT * FROM lega_quote WHERE casa = 'team01'", one=True)
m = SR.valore("schedine.margine_partite")
ok(float(q1["q_casa"]) == Q.quota(0.6, m) == 1.60 and float(q1["q_trasferta"]) == 2.35,
   f"60/40 col 10% della vincita: 1,60 e 2,35 ({q1['q_casa']}, {q1['q_trasferta']})")
ok(Q.quota(0.5, m) == 1.90 and Q.quota(0.94, m) == 1.06 and Q.quota(0.06, m) == 15.10,
   f"margine sulla vincita: 50% → 1,90, 94% → 1,06 (non 1,01), 6% → 15,10 ({Q.quota(0.94, m)}, {Q.quota(0.06, m)})")
ok(Q.quota(0.5, SR.valore("schedine.margine_giocatori")) == 1.82 and Q.quota(0.99, m) == Q.quota(0.98, m) == 1.02, "giocatori al 50/50 1,82; oltre il 98% come al 98% (1,02)")
gioc = db.q("SELECT * FROM lega_quote_giocatori WHERE attivo ORDER BY team_id, xfp DESC", many=True)
per_sq = {}
for x in gioc:
    per_sq.setdefault(x["team_id"], []).append(x)
ok(sorted(per_sq) == ["team01", "team02", "team03", "team04"] and all(len(v) == 3 for v in per_sq.values()),
   f"3 titolari per quintetto ({ {k: len(v) for k, v in per_sq.items()} })")
ok([x["atleta"] for x in per_sq["team01"]] == ["qq4", "qq3", "qq2"], f"i migliori per xFP, qq5 Out escluso {[x['atleta'] for x in per_sq['team01']]}")
ok(all(x["notte"] == D and x["nba_partita"] in ("qsera1", "qsera2") and x["casa"] in ("team01", "team03") for x in gioc),
   "la notte di stasera, con la partita NBA e la partita del fanta")
mg = SR.valore("schedine.margine_giocatori")
ok(all(float(x["q_over"]) == Q.quota(x["p_over"], mg) and float(x["q_under"]) == Q.quota(1 - x["p_over"], mg)
       and 0.3 < x["p_over"] < 0.7 for x in gioc), "giocatori col 18% della vincita, probabilità vicine al 50%")
ok(all(abs(float(x["linea"]) - x["xfp"]) <= 4 and float(x["linea"]) % 1 == 0.5 for x in gioc),
   "la linea sempre a ,5 (v8.15.0), vicina al centro")
ok(Q._mezzo(28.0) == 28.5 and Q._mezzo(27.9) == 27.5 and Q._mezzo(28.6) == 28.5, "il ,5 più vicino")
storico = db.q("SELECT tipo, COUNT(*) AS n FROM lega_quote_storico GROUP BY tipo ORDER BY tipo", many=True)
ok([(x["tipo"], x["n"]) for x in storico] == [("giocatore", 12), ("partita", 2)], f"ogni quota nello storico {storico}")

chiamate.clear()
r = Q.aggiorna(ORA + timedelta(minutes=5))
ok(r["partite"] == 0 and r["giocatori"] == 0 and not chiamate, "niente cambia: niente ricalcolo")
db.q("UPDATE ipa_quintetto SET giocatore_id = %s WHERE team_id = 'team02' AND ruolo = 'C'", (gid[5],))
PROB["team01"] = 0.55
r = Q.aggiorna(ORA + timedelta(minutes=10))
ok(r["partite"] == 1 and chiamate == ["team01"], f"un GM cambia il quintetto: si rifà solo la sua partita {chiamate}")
ok(float(db.q("SELECT q_casa FROM lega_quote WHERE casa = 'team01'", one=True)["q_casa"]) == Q.quota(0.55, m), "quota nuova")

partita("qcorso", D, "EEE", "FFF", "STATUS_IN_PROGRESS", ora=19)
r = Q.aggiorna(ORA + timedelta(minutes=15))
ok(not r["aperto"] and r["motivo"] in ("partite NBA in corso", "la giornata è iniziata: si riapre con la prossima, dopo la convalida") and db.q("SELECT valore FROM lega_quote_stato WHERE chiave = 'aperto'", one=True)["valore"] == "0",
   "una partita NBA in corso: tutto chiuso")
config.fase = lambda: "offseason-fa"
ok(Q.aperto(ORA - timedelta(hours=10)) == (False, "fuori dalla regular season"), "fuori dalla regular season: chiuso")
config.fase = lambda: "regular-season-fa"

# la notte si gioca: qq3 non entra, gli altri sopra o sotto la loro linea
db.q("DELETE FROM nba_partite WHERE espn_id = 'qcorso'")
db.q("UPDATE nba_partite SET stato = 'STATUS_FINAL' WHERE espn_id IN ('qsera1', 'qsera2')")
offerti = {x["atleta"]: x for x in db.q("SELECT * FROM lega_quote_giocatori WHERE attivo", many=True)}
righe = {"qsera1": [], "qsera2": []}
for a, x in offerti.items():
    i = int(a[2:])
    fp = None if a == "qq3" else float(x["linea"]) + (5 if i % 2 else -5)
    righe[x["nba_partita"]].append((a, SQ[i], fp, None if a == "qq3" else 30))
for pid, rr in righe.items():
    tab(pid, rr)
DOPO = ORA + timedelta(hours=12)                     # la mattina dopo: finita ma non congelata
Q.esiti(S, DOPO)
x3 = db.q("SELECT * FROM lega_quote_giocatori WHERE atleta = 'qq3'", one=True)
x4 = db.q("SELECT * FROM lega_quote_giocatori WHERE atleta = 'qq4'", one=True)
ok(x3["esito_provv"] == "rimborso" and x4["esito_provv"] == "under" and x4["esito"] is None,
   "la mattina dopo: provvisori (non entra = rimborso), non ancora decisi")
CONG = datetime(D.year, D.month, D.day, 23, 0, tzinfo=timezone.utc) + timedelta(days=1)   # dopo le 20 del giorno dopo
Q.esiti(S, CONG)
x4 = db.q("SELECT * FROM lega_quote_giocatori WHERE atleta = 'qq4'", one=True)
ok(x4["esito"] is None and x4["esito_provv"] == "under", "v8.14.0: notte congelata ma giornata non convalidata: ancora provvisorio")
db.q("""INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta, vince, convalidato)
        VALUES (%s, %s, 'team03', 'team04', 150, 140, 'casa', NOW())""", (S, N))
Q.esiti(S, CONG + timedelta(minutes=1))
ok(db.q("SELECT esito FROM lega_quote_giocatori WHERE atleta = 'qq4'", one=True)["esito"] is None
   and db.q("SELECT COUNT(*) AS n FROM lega_quote_giocatori WHERE casa = 'team03' AND esito IS NOT NULL", one=True)["n"] > 0,
   "convalidata l'altra partita: decisi solo i suoi giocatori")
db.q("""INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta, vince, convalidato)
        VALUES (%s, %s, 'team01', 'team02', 150, 140, 'casa', NOW())""", (S, N))
Q.esiti(S, CONG + timedelta(minutes=2))
x4 = db.q("SELECT * FROM lega_quote_giocatori WHERE atleta = 'qq4'", one=True)
x7 = db.q("SELECT * FROM lega_quote_giocatori WHERE atleta = 'qq7'", one=True)
ok(x4["esito"] == "under" and x7["esito"] == "over" and x4["esito_versione"] == 1 and float(x7["fp"]) == float(x7["linea"]) + 5,
   "notte congelata e partita convalidata: esiti decisi (versione 1)")
db.q("UPDATE nba_tabellini SET fp = fp + 20 WHERE atleta = 'qq4' AND partita = 'qsera1'")       # un admin corregge
Q.esiti(S, CONG + timedelta(minutes=5))
x4 = db.q("SELECT * FROM lega_quote_giocatori WHERE atleta = 'qq4'", one=True)
ok(x4["esito"] == "over" and x4["esito_versione"] == 2, "tabellino corretto dopo: esito nuovo, versione 2 (QF Games rifà i conti)")
db.q("UPDATE nba_tabellini SET fp = %s WHERE atleta = 'qq7' AND partita = 'qsera1'", (float(x7["linea"]),))
Q.esiti(S, CONG + timedelta(minutes=10))
ok(db.q("SELECT esito FROM lega_quote_giocatori WHERE atleta = 'qq7'", one=True)["esito"] == "rimborso", "fantapunti uguali alla linea: rimborso")

Q.esiti(S, CONG + timedelta(minutes=15))
q1 = db.q("SELECT * FROM lega_quote WHERE casa = 'team01'", one=True)
ok(q1["esito"] == "casa" and q1["esito_versione"] == 1, "alla convalida: esito della partita")
db.q("UPDATE lega_risultati SET vince = 'trasferta' WHERE stagione = %s AND giornata = %s AND casa = 'team01'", (S, N))
Q.esiti(S, CONG + timedelta(minutes=20))
q1 = db.q("SELECT * FROM lega_quote WHERE casa = 'team01'", one=True)
ok(q1["esito"] == "trasferta" and q1["esito_versione"] == 2, "ricalcolo che cambia chi vince: versione 2")

# v8.14.0 e v8.21.0: prima che inizi la giornata tutte le sue notti; dalla prima palla a due tutto chiuso
db.q("DELETE FROM lega_risultati WHERE stagione = %s AND giornata = %s", (S, N))
partita("qdom1", D + timedelta(days=1), "AAA", "CCC", "STATUS_SCHEDULED")
partita("qdom2", D + timedelta(days=2), "BBB", "DDD", "STATUS_SCHEDULED")
PRIMA = datetime(D.year, D.month, D.day, 10, 0, tzinfo=timezone.utc)      # prima della prima partita (19:00)
r = Q.aggiorna(PRIMA)
att = db.q("SELECT notte, team_id, nba_squadra FROM lega_quote_giocatori WHERE attivo AND notte > %s", (D,), many=True)
notti = sorted({x["notte"] for x in att})
ok(r["aperto"] and notti == [D + timedelta(days=1), D + timedelta(days=2)],
   f"prima della giornata: aperte tutte le notti che ci sono {notti}")
ok(all((x["nba_squadra"] in ("AAA", "CCC")) == (x["notte"] == D + timedelta(days=1)) for x in att),
   "ogni notte i titolari che giocano quella notte")
_ch = (db.q("SELECT valore FROM lega_quote_stato WHERE chiave = 'chiude'", one=True) or {}).get("valore")
_min = db.q("SELECT MIN(inizio) AS i FROM nba_partite WHERE data_et BETWEEN %s AND %s", (D, D + timedelta(days=2)), one=True)["i"]
ok(_ch and datetime.fromisoformat(_ch) == _min and _min > PRIMA,
   f"lega_quote_stato: quando chiude (la prima palla a due) {_ch}")
prima_n = db.q("SELECT COUNT(*) AS n FROM lega_quote_storico", one=True)["n"]
DOPO = datetime(D.year, D.month, D.day, 12, 0, tzinfo=timezone.utc) + timedelta(days=1)
r = Q.aggiorna(DOPO)
ok(not r["aperto"] and "la giornata è iniziata" in r["motivo"] and r["partite"] == 0 and r["giocatori"] == 0
   and db.q("SELECT COUNT(*) AS n FROM lega_quote_storico", one=True)["n"] == prima_n
   and db.q("SELECT valore FROM lega_quote_stato WHERE chiave = 'aperto'", one=True)["valore"] == "0",
   f"v8.21.0: la mattina dopo la prima notte tutto chiuso, niente live {r}")
db.q("DELETE FROM nba_partite WHERE espn_id IN ('qdom1', 'qdom2')")

# centro e linea
mu, sd = Q.centro([10.0] * 10 + [30.0] * 10, [])
ok(20 < mu < 30, f"metà vita: le partite recenti pesano un po' di più ({mu:.2f})")
_r = random.Random(2); _v = [_r.expovariate(1.0) for _ in range(2000)]; _mv = sum(_v) / len(_v)
f = sorted(x - _mv for x in _v)          # serate buone lontane: mediana sotto la media
linea, p = Q.linea_e_p(40.0, 10.0, f)
ok(linea < 40 and 0.4 < p < 0.6, f"forma asimmetrica: linea sotto il centro, quasi 50/50 ({linea}, {p:.2f})")
db.q("DELETE FROM giocatori WHERE espn_id LIKE 'qq%%'")
db.q("TRUNCATE nba_tabellini, nba_infortuni, nba_partite, lega_giornate, lega_partite, lega_risultati")   # niente avanzi per le altre prove
db.q("TRUNCATE ipa_quintetto, lega_quote, lega_quote_giocatori, lega_quote_storico, lega_quote_stato")
