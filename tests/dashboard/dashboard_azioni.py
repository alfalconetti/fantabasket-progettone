import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.1.0: le azioni della dashboard (dati calcolati dai bot per le pagine grafiche e i costruttori).

Bot principale: lega.squadre, lega.cap_roster (gli stessi numeri di cap_occupato_team e slot_occupati), squadra.asset,
trade.anteprima (cap e slot prima e dopo; gli errori sono quelli di valida_trade sulla stessa trade salvata dal suo
testo con il parser di /import_trade, e il testo ridà gli stessi asset: l'anteprima e la trade vera coincidono).
IPanchinari: giornata.quintetti, squadra.panchina. Loucabot: giornata.calcolo, lega.classifica (in un processo loro).
Il ponte: un'azione sconosciuta è un errore, un'azione dà un'uscita «dati»; nella coda il tipo «azione» è ammesso e le
azioni vecchie si puliscono; la dashboard aspetta la risposta di un'azione e cancella la riga."""
import asyncio, json, os, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)

import database as db
db.init_db(); db.migrate_db()
import settings
import teams as tm
from handlers import dashboard_azioni as A
from shared import ponte_dashboard as P

S = settings.stagione_corrente()
TEAMS = [t["id"] for t in tm.get_all_teams()]
T1, T2 = TEAMS[2], TEAMS[3]


def gioc(nome, team, importo, anni):
    gid = db._q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES (%s, %s, %s) RETURNING id", (nome, nome, nome.lower()), one=True)["id"]
    db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) "
          "VALUES (%s, %s, %s, %s, %s, 'normale', TRUE)", (gid, team, importo, anni, S))
    return gid


SUF = str(int(time.time()))[-5:]           # nomi nuovi a ogni giro: il parser cerca per nome
a1 = gioc(f"Dashboard Primo {SUF}", T1, 12, 2)
a2 = gioc(f"Dashboard Secondo {SUF}", T1, 3, 1)
b1 = gioc(f"Dashboard Terzo {SUF}", T2, 7, 3)

sq = A.squadre({}, {})
ok([t["id"] for t in sq] == TEAMS and all("gm_ids" in t for t in sq), "lega.squadre: tutte, con i GM")

cr = A.cap_roster({}, {})
per = {r["id"]: r for r in cr["squadre"]}
ok(cr["stagioni"] == [S, str(int(S) + 1), str(int(S) + 2)], f"lega.cap_roster: tre stagioni {cr['stagioni']}")
ok(all(per[t]["cap"][S] == db.cap_occupato_team(t, S) and per[t]["slot"] == db.slot_occupati(db.get_roster_team(t)) for t in TEAMS),
   "lega.cap_roster: cap e slot gli stessi di /roster (cap_occupato_team, slot_occupati)")
ok(per[T1]["cap"][str(int(S) + 1)] == db.cap_occupato_team(T1, str(int(S) + 1)), "e la stagione dopo (contratti x1 che scadono)")
ok(per[T1]["ultimo_anno"] >= 1, "contratti all'ultimo anno contati")

asx = A.asset({"team_id": T1}, {})
ids = [g["giocatore_id"] for g in asx["giocatori"]]
ok(a1 in ids and a2 in ids and isinstance(asx["pick"], list), "squadra.asset: roster e pick della squadra")
ok(all({"espn_id", "nba", "stato"} <= set(g) for g in asx["giocatori"]), "v9.4.0: con id ESPN (foto), squadra NBA e stato")

# v9.4.0: contesto della lega e ricerca dei giocatori
import comandi as C
cx = A.contesto({"team_id": T1}, {"id": 900})
ok(cx["fase"] == settings.fase() and all(settings.fase() not in set(v) for v in cx["chiusi"].values())
   and set(cx["chiusi"]) == {c for c, v in C._fasi_comando().items() if settings.fase() not in v},
   f"contesto.lega: la fase e i comandi chiusi in questa fase, come il menu di Telegram ({len(cx['chiusi'])} chiusi)")
ok(isinstance(cx["trade_da_votare"], list) and isinstance(cx["bozze"], int), "e per la squadra trade da votare e bozze")
tutti_ = A.giocatori_cerca({"filtri": "tutti"}, {"id": 900})
ok(tutti_["totale"] >= 4 and {"id", "nome", "espn_id", "pos", "media", "situazione", "team_id"} <= set(tutti_["righe"][0]),
   f"giocatori.cerca: i giocatori coi dati per la scheda ({tutti_['totale']})")
mio = A.giocatori_cerca({"filtri": f"squadra:{T1}"}, {"id": 900})
ok({r["id"] for r in mio["righe"]} >= {a1, a2} and all(r["team_id"] == T1 for r in mio["righe"]), "con un filtro di /giocatori (squadra:)")
ok(A.giocatori_cerca({"filtri": "media:abc"}, {})["errore"], "un filtro scritto male: l'errore di /giocatori")

# v9.4.17: i free agent per il completamento in Mercato, e le aste live (FA e RFA)
fa_id = db._q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
              (f"Dario Šarić {SUF}", f"Dario Šarić {SUF}", f"dario saric {SUF}", f"fa{SUF}"), one=True)["id"]
fa = A.fa_elenco({}, {"id": 900})["righe"]
ok(any(x["id"] == fa_id for x in fa) and not any(x["id"] in (a1, a2, b1) for x in fa),
   f"fa.elenco: il free agent nuovo c'è, i firmati no ({len(fa)} free agent)")
from shared import aste_sqlite as _AS                         # le tabelle delle aste, come le crea il bot aste
with db.get_conn() as _c:
    with _c.cursor() as _cur:
        _AS.crea_pg(_cur)
gm1 = (tm.get_team_by_id(T1).get("gm_ids") or [0])[0]
x1 = db._q("""INSERT INTO aste (tipo, giocatore, giocatore_id, stato, offerta_corrente, offerente_team_id, anni_offerti, creata_at, scade_at, stagione)
              VALUES ('FA', %s, %s, 'APERTA', 9, %s, 2, NOW()::text, (NOW() + INTERVAL '2 hours')::text, %s) RETURNING id""",
           (f"Dario Šarić {SUF}", fa_id, T2, S), one=True)["id"]
db._q("INSERT INTO aste_offerte (asta_id, team_id, importo, timestamp) VALUES (%s, %s, 7, NOW()::text), (%s, %s, 9, NOW()::text)", (x1, T1, x1, T2))
db._q("INSERT INTO aste_watch (asta_id, gm_id) VALUES (%s, %s)", (x1, gm1))
x2 = db._q("""INSERT INTO aste (tipo, giocatore, giocatore_id, squadra_proprietaria, vecchio_compenso, stato, offerta_corrente, offerente_team_id,
                               anni_offerti, creata_at, scade_at, conclusa_at, stagione)
              VALUES ('RFA', %s, %s, %s, 6, 'PAREGGIO', 14, %s, 3, NOW()::text, NOW()::text, NOW()::text, %s) RETURNING id""",
           (f"Dashboard Secondo {SUF}", a2, T1, T2, S), one=True)["id"]
al = A.aste_live({}, {"id": gm1})
mie = {x["id"]: x for x in al["aste"]}
ok(x1 in mie and mie[x1]["tuo"] == "superato" and mie[x1]["seguita"] and mie[x1]["offerte"] == 2 and mie[x1]["guida_nome"],
   f"aste.live: la FA aperta, superato, seguita, 2 offerte ({ {k: mie.get(x1, {}).get(k) for k in ('tuo', 'seguita', 'offerte')} })")
ok(x2 in mie and mie[x2]["tipo"] == "RFA" and mie[x2]["tuo"] == "pareggio" and mie[x2]["fine"],
   f"aste.live: la RFA che aspetta il pareggio del proprietario, con la scadenza ({mie.get(x2, {}).get('fine')})")
db._q("DELETE FROM aste_offerte WHERE asta_id IN (%s, %s)", (x1, x2)); db._q("DELETE FROM aste_watch WHERE asta_id = %s", (x1,))
db._q("DELETE FROM aste WHERE id IN (%s, %s)", (x1, x2))
si = A.squadra_info({"team_id": T1}, {})
ok(si["nome"] and len(si["colori"]) == 6 and all(c["effettivo"].startswith("#") for c in si["colori"]),
   "squadra.info: nomi e i sei colori di /palette, scelti o automatici")
pa = A.pannello_admin({}, {})
ok(pa["voci"] and all(v["data"] for v in pa["voci"]) and any(v["data"] == "adm:trade" for v in pa["voci"]),
   f"pannello.admin: le voci di /admin_menu per la fase ({len(pa['voci'])})")

# trade.anteprima ↔ trade vera
scelti = [{"tipo": "giocatore", "giocatore_id": a1, "da": T1, "a": T2}, {"tipo": "giocatore", "giocatore_id": b1, "da": T2, "a": T1}]
an = A.trade_anteprima({"squadre": [T1, T2], "asset": scelti}, {})
s1 = next(x for x in an["squadre"] if x["team_id"] == T1)
ok(s1["cap_prima"] == db.cap_occupato_team(T1, S) and s1["cap_dopo"] == s1["cap_prima"] - 12 + 7,
   f"trade.anteprima: cap prima e dopo ({s1['cap_prima']} → {s1['cap_dopo']})")
ok(s1["slot_dopo"] == s1["slot_prima"], "slot invariati in un uno contro uno")
from handlers.trade_parser import parsa_trade, crea_trade_da_parse
from validators.trade import valida_trade
squadre_p, err_p = parsa_trade(an["testo"], S, tm.get_all_teams())
ok(not err_p, f"il testo dell'anteprima si legge con il parser di /import_trade {err_p}\n{an['testo']}")
tid = crea_trade_da_parse(squadre_p, S, "admin")
items = db.get_items_trade(tid)
ok(sorted((i["tipo"], i["giocatore_id"], i["team_id_da"], i["team_id_a"]) for i in items)
   == sorted(("giocatore", a["giocatore_id"], a["da"], a["a"]) for a in scelti), "e dà la stessa trade (asset, da chi, a chi)")
vok, verr = valida_trade(tid)
ok(vok == an["ok"] and verr == an["errori"], f"la validazione dell'anteprima è quella di valida_trade sulla trade salvata ({an['errori']})")
an0 = A.trade_anteprima({"squadre": [T1, T2], "asset": []}, {})
ok(not an0["ok"] and an0["testo"] == "" and len(an0["squadre"]) == 2, "senza asset: niente testo, non valida")
T3 = TEAMS[0]
an3 = A.trade_anteprima({"squadre": [T1, T2, T3], "asset": scelti + [{"tipo": "giocatore", "giocatore_id": a2, "da": T1, "a": T3}]}, {})
ok("riceve:" in an3["testo"], "a tre squadre il testo ha anche i «riceve»")
sp3, e3 = parsa_trade(an3["testo"], S, tm.get_all_teams())
ok(not e3, f"e si legge {e3}")
db._q("DELETE FROM trade_items WHERE trade_id = %s", (tid,)); db._q("DELETE FROM trade_squadre WHERE trade_id = %s", (tid,)); db._q("DELETE FROM trade WHERE id = %s", (tid,))

# il ponte (gli errori voluti non vanno nel log: run.sh conterebbe il Traceback)
import logging
logging.getLogger('shared.ponte_dashboard').setLevel(logging.CRITICAL)
async def ponte():
    P._azioni["prova"] = {"doppio": lambda d, u: {"x": d["n"] * 2, "chi": u.get("id")}, "rotta": lambda d, u: 1 / 0}
    r = await P.esegui(None, {"tipo": "azione", "testo": "doppio", "messaggio": {"n": 21}, "utente": {"id": 900}}, "prova")
    ok(r == {"uscite": [{"tipo": "dati", "dati": {"x": 42, "chi": 900}}], "errore": None}, f"un'azione: un'uscita «dati» {r}")
    r = await P.esegui(None, {"tipo": "azione", "testo": "sconosciuta"}, "prova")
    ok(r["errore"] == "azione sconosciuta: sconosciuta", "un'azione fuori dall'elenco: errore")
    r = await P.esegui(None, {"tipo": "azione", "testo": "rotta"}, "prova")
    ok(r["errore"].startswith("ZeroDivisionError"), "un'azione che si rompe: l'errore, il bot va avanti")
asyncio.run(ponte())

import psycopg2
c = psycopg2.connect(os.environ["PG_URL"]); c.autocommit = True
cur = c.cursor()
cur.execute("DROP TABLE IF EXISTS dashboard_coda, dashboard_bot")
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
cur.execute("INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, creata) VALUES ('prova', 900, '{}', 'azione', 'doppio', NOW() - INTERVAL '2 hours') RETURNING id")
vecchia = cur.fetchone()[0]
try:
    cur.execute("INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo) VALUES ('prova', 900, '{}', 'altro', 'x')")
    ok(False, "un tipo sconosciuto non entra nella coda")
except psycopg2.errors.CheckViolation:
    ok(True, "nella coda il tipo «azione» sì, un tipo sconosciuto no")
os.environ["DATABASE_URL"] = os.environ["PG_URL"]
P.pulisci(P._connetti())
cur.execute("SELECT 1 FROM dashboard_coda WHERE id = %s", (vecchia,))
ok(cur.fetchone() is None, "un'azione rimasta in coda da più di un'ora si cancella")

# la dashboard aspetta la risposta di un'azione (un «bot» finto prende la coda)
sys.path.insert(0, os.path.join(ROOT, "fantabasket-dashboard"))
d = tempfile.mkdtemp(); open(os.path.join(d, "pw"), "w").write("segreta")
os.environ.update(PG_PASSWORD_FILE="/nonesiste", DASHBOARD_PASSWORD_FILE=os.path.join(d, "pw"))
import app as D
from fastapi.testclient import TestClient
fermo = threading.Event()


def finto_bot():
    cc = P._connetti()
    while not fermo.is_set():
        r = P.scadi_e_prendi(cc, "main")
        if r:
            P.chiudi(cc, r["id"], asyncio.run(P.esegui(None, r, "prova")))
        time.sleep(0.05)


th = threading.Thread(target=finto_bot, daemon=True); th.start()
cl = TestClient(D.app, base_url="https://testserver")      # v9.4.17: il cookie è Secure
cl.post("/api/accedi", json={"password": "segreta"})
r = cl.post("/api/azione", json={"bot": "main", "nome": "doppio", "dati": {"n": 5}})
ok(r.status_code == 200 and r.json()["dati"] == {"x": 10, "chi": 900}, f"/api/azione: la risposta del bot {r.text[:200]}")
r = cl.post("/api/azione", json={"bot": "main", "nome": "rotta"})
ok(r.status_code == 502 and "ZeroDivisionError" in r.json()["errore"], "un'azione rotta: l'errore alla pagina")
cur.execute("SELECT COUNT(*) FROM dashboard_coda WHERE tipo = 'azione'")
ok(cur.fetchone()[0] == 0, "le righe delle azioni si cancellano dopo la risposta")
ok(all(x["tipo"] != "azione" for x in cl.get("/api/cronologia").json()), "e non sono nella cronologia")
fermo.set(); th.join(2)
cur.execute("DROP TABLE dashboard_coda, dashboard_bot")

# IPanchinari e loucabot, nei loro processi
PROVA = {
    "fantabasket-ipanchinari": """
import dashboard_azioni as A, db, config
db.init_db() if hasattr(db, 'init_db') else None
s = config.stagione()
g = db.giornate(s)
n = g[-1]['numero'] if g else None
q = A.giornata_quintetti({'numero': n} if n else {}, {})
t = config.squadre()[0]['id']
p = A.squadra_panchina({'team_id': t, **({'numero': n} if n else {})}, {})
cx = A.contesto({'team_id': t}, {})
print('ESITO', json.dumps({'q': sorted(q), 'nq': len(q['squadre']), 'chiavi': sorted(q['squadre'][0]) if q['squadre'] else [],
                           'p': sorted(p), 'ruoli': p['ruoli'], 'gp': p['giocatori_panchina'], 'sb': p['solo_bot'],
                           'cx': cx}, default=str))
""",
    "fantabasket-main": """
import database
database.init_db() if hasattr(database, 'init_db') else None
from handlers import dashboard_azioni as A
d = A.gestione_controlli({}, {})
r = A.gestione_richieste({}, {})
print('ESITO', json.dumps({'rk': sorted(r), 'rl': [type(r[x]).__name__ for x in sorted(r)],
                           'k': sorted(d), 'tutti': len(d['da_sistemare']) + len(d['info']) + len(d['a_posto']),
                           'righe_ok': all(x['n'] >= len(x['righe']) and len(x['righe']) <= 40 for x in d['da_sistemare'] + d['info'])}, default=str))
""",
    "fantabasket-loucabot": """
import dashboard_azioni as A, db, config
db.init_db() if hasattr(db, 'init_db') else None
s = config.stagione()
g = db.giornate(s)
c = A.giornata_calcolo({'numero': g[-1]['numero']} if g else {}, {})
k = A.lega_classifica({}, {})
lv = A.live_giornata({}, {})
lp = A.live_partita({'team_id': config.squadre()[0]['id']}, {})
pu = A.partita_ultima({'team_id': config.squadre()[0]['id']}, {})
pu0 = A.partita_ultima({}, {})
# v9.4.21: le giornate della Home e di Giornata su una stagione finta (2099): G1 convalidata il 10/01, G2 dal 12/01, G3 dopo
import datetime as DT, json as J, calendario
from zoneinfo import ZoneInfo
vera = config.stagione
config.stagione = lambda: "2099"
sq = [t["id"] for t in config.squadre()][:4]
db.q("DELETE FROM lega_giornate WHERE stagione = '2099'"); db.q("DELETE FROM lega_partite WHERE stagione = '2099'"); db.q("DELETE FROM lega_calcoli WHERE stagione = '2099'")
for n, dal in ((1, DT.date(2099, 1, 8)), (2, DT.date(2099, 1, 12)), (3, DT.date(2099, 1, 15))):
    db.q("INSERT INTO lega_giornate (stagione, numero, dal, al, prima_partita) VALUES ('2099', %s, %s, %s, %s)",
         (n, dal, dal + DT.timedelta(days=2), DT.datetime.combine(dal, DT.time(19), ZoneInfo("America/New_York"))))
    db.q("INSERT INTO lega_partite (stagione, giornata, casa, trasferta) VALUES ('2099', %s, %s, %s), ('2099', %s, %s, %s)", (n, sq[0], sq[1], n, sq[2], sq[3]))
ris = [{"casa": sq[0], "trasferta": sq[1], "punti_casa": 400.5, "punti_trasferta": 380, "supp_casa": None, "supp_trasferta": None, "supplementari": False, "vince": "casa"},
       {"casa": sq[2], "trasferta": sq[3], "punti_casa": 350, "punti_trasferta": 390, "supp_casa": None, "supp_trasferta": None, "supplementari": False, "vince": "trasferta"}]
db.q("INSERT INTO lega_calcoli (stagione, giornata, stato, risultati, convalidato) VALUES ('2099', 1, 'convalidata', %s, %s)",
     (J.dumps(ris), DT.datetime(2099, 1, 11, 9, tzinfo=DT.timezone.utc)))
db.q("INSERT INTO lega_live (stagione, giornata, chiuso) VALUES ('2099', 1, NOW()) ON CONFLICT DO NOTHING") if db.q("SELECT to_regclass('lega_live') AS t", one=True)["t"] else None
roma = lambda *a: DT.datetime(*a, tzinfo=ZoneInfo("Europe/Rome"))
hg = {k: A.home_giornate({"team_id": sq[0]}, {}, adesso=t) for k, t in
      (("dopo_conv", roma(2099, 1, 11, 12)), ("prima_16", roma(2099, 1, 12, 15)), ("dopo_16", roma(2099, 1, 12, 17)))}
riass = {k: {"live": v.get("live"), "fatta": (v.get("fatta") or {}).get("numero"), "fstato": (v.get("fatta") or {}).get("stato"),
             "prossima": (v.get("prossima") or {}).get("numero"), "pstato": (v.get("prossima") or {}).get("stato"),
             "pp": bool((v.get("prossima") or {}).get("prossima")), "righe": len((v.get("fatta") or v.get("prossima") or {}).get("partite") or []),
             "punti": ((v.get("fatta") or {}).get("partite") or [{}])[0].get("casa", {}).get("punti"),
             "ora": v.get("ora_nuova")} for k, v in hg.items()}
gv = A.giornata_vista({"numero": 1, "team_id": sq[0]}, {})
gvs = {"numeri": gv["numeri"], "stato": gv["vista"]["stato"], "righe": len(gv["vista"]["partite"])}
try:
    A.giornata_vista({"numero": 99}, {}); gvs["errore"] = False
except ValueError:
    gvs["errore"] = True
db.q("DELETE FROM lega_giornate WHERE stagione = '2099'"); db.q("DELETE FROM lega_partite WHERE stagione = '2099'"); db.q("DELETE FROM lega_calcoli WHERE stagione = '2099'")
config.stagione = vera
print('ESITO', json.dumps({'lv': lv, 'lp': lp, 'pu': pu, 'pu0': pu0, 'hg': riass, 'gv': gvs, 'c': sorted(c), 'notti': len(c.get('notti') or []), 'giorni': ((g[-1]['al'] - g[-1]['dal']).days + 1) if g else 0,
                           'k': len(k['squadre']), 'kc': k.get('conference'), 'squadre': len(config.squadre())}, default=str))
""",
    "fantabasket-giochi": """
import config, db, schedine, toto
db.init_db(); schedine.migra(); toto.migra()
import dashboard_azioni as A
dev = int(config.globali().get('dev_id') or 900)
r = A.riassunto({}, {'id': dev}); fuori = A.riassunto({}, {'id': 4242424242})
t = A.toto_stato({}, {'id': dev}); m = A.schedine_mercati({}, {'id': dev})
c = A.schedine_controlla({'eventi': []}, {'id': dev})
print('ESITO', json.dumps({'r': r, 'fuori': fuori, 't': sorted(t), 'm': sorted(m), 'c': c}, default=str))
""",
}
for cartella, codice in PROVA.items():
    pr = subprocess.run([sys.executable, "-c", "import json\n" + codice], cwd=os.path.join(ROOT, cartella),
                        env={**os.environ, "PYTHONPATH": ".:..", **({"PG_URL": os.environ.get("PG_URL") or os.environ.get("DATABASE_URL", "")}
                                                                    if cartella == "fantabasket-main" else {})},
                        capture_output=True, text=True, timeout=120)
    if "ESITO " not in pr.stdout:
        ok(False, f"{cartella}: {(pr.stdout + pr.stderr)[-1200:]}")
        continue
    e = json.loads(pr.stdout.split("ESITO ", 1)[1])
    if cartella == "fantabasket-main":
        ok(e["k"] == ["a_posto", "da_sistemare", "fase", "fase_nome", "info"] and e["tutti"] >= 10 and e["righe_ok"],
           f"v9.4.24: gestione.controlli (i controlli di /report_dati divisi in da sistemare, da sapere, a posto) {e}")
        ok(e["rk"] == ["accessi", "richieste", "trade"] and e["rl"] == ["list", "list", "list"],
           f"v9.4.26: gestione.richieste (trade in approvazione, richieste aperte, accessi) {e['rk']}")
        continue
    if "ipanchinari" in cartella:
        ok(e["q"] == ["adesso", "chiusa", "giornata", "squadre"] and e["nq"] > 0
           and e["chiavi"] == ["controllo", "gm_nome", "id", "nome", "panchina", "problemi", "quintetto", "solo_bot"],
           f"IPanchinari giornata.quintetti: una riga per squadra con quintetto, panchina, controllo, problemi {e}")
        ok({"giocatori", "quintetto", "panchina", "soprannomi", "aperta"} <= set(e["p"]) and e["ruoli"] == ["PG", "SG", "SF", "PF", "C"]
           and e["gp"] == 5, "IPanchinari squadra.panchina: roster, quintetto per ruolo, panchina, soprannomi")
        ok(e["sb"] in (True, False), "v9.4.20 squadra.panchina dice se la squadra è «solo bot» (le scelte cambiano)")
        cx = e["cx"]
        ok(set(cx["panchina"]) >= {"aperta"} and ("scadenza" in cx["panchina"] if cx["panchina"]["aperta"] else "motivo" in cx["panchina"])
           and "quintetto" in cx, f"IPanchinari contesto.giornata: panchina e quintetto aperti con la scadenza, o chiusi col motivo {cx['panchina']}")
    elif "loucabot" in cartella:
        ok({"giornata", "notti", "calcolo", "partite", "stato"} <= set(e["c"]) and e["notti"] == e["giorni"],
           f"loucabot giornata.calcolo: una casella per notte della giornata, il calcolo, le partite {e}")
        ok(e["k"] == e["squadre"], "loucabot lega.classifica: tutte le squadre")
        lv = e["lv"]
        ok("in_corso" in lv and (not lv["in_corso"] or all("id" in p["casa"] and "logo" not in p["casa"] for p in lv["partite"])),
           f"loucabot live.giornata: in corso o no; le partite con l'id delle squadre, senza i file dei loghi {str(lv)[:200]}")
        ok(isinstance(lv.get("miei"), list), "v9.4.5: e i titolari della squadra (vuoto se non in corso)")
        ok(isinstance(e.get("kc"), dict), f"v9.4.15: lega.classifica con la conference di ogni squadra (vuota se non configurate) {e.get('kc')}")
        lp = e["lp"]
        ok("in_corso" in lp and (not lp["in_corso"] or (lp["notti_data"] and lp["mia"] and all("foto" not in r and "gid" in r for sq in lp["squadre"] for r in sq["righe"]))),
           f"v9.4.13: live.partita (i dati di /partita della sua partita, senza file di foto) {str(lp)[:160]}")
        pu = e["pu"]
        ok(e["pu0"] == {"calcolata": False} and "calcolata" in pu and (not pu["calcolata"] or (pu["numero"] and pu["mia"] and pu["squadre"]
           and all("logo" not in sq and all("foto" not in r for r in sq["righe"]) for sq in pu["squadre"]))),
           f"v9.4.20: partita.ultima (l'ultima giornata calcolata della squadra, senza file; senza squadra niente) {str(pu)[:160]}")
        h = e["hg"]
        ok(h["dopo_conv"]["fatta"] == 1 and h["dopo_conv"]["fstato"] == "convalidata" and h["dopo_conv"]["prossima"] == 2
           and h["dopo_conv"]["pstato"] == "da_giocare" and h["dopo_conv"]["pp"] and h["dopo_conv"]["righe"] == 2 and h["dopo_conv"]["punti"] == 400.5,
           f"v9.4.21: dopo la convalida in Home la convalidata (risultati) e la prossima {h['dopo_conv']}")
        ok(h["prima_16"]["fatta"] == 1 and h["prima_16"]["prossima"] == 2, f"v9.4.21: fino all'ora della giornata nuova tutte e due {h['prima_16']}")
        ok(h["dopo_16"]["fatta"] is None and h["dopo_16"]["prossima"] == 2 and h["dopo_16"]["ora"] == "16:00",
           f"v9.4.21: dopo le 16 (partita_nuova) solo la prossima {h['dopo_16']}")
        ok(e["gv"]["numeri"] == [1, 2, 3] and e["gv"]["stato"] == "convalidata" and e["gv"]["righe"] == 2 and e["gv"]["errore"],
           f"v9.4.21: giornata.vista (i numeri, una giornata vecchia come in Home, una che non c'è) {e['gv']}")
    if "giochi" in cartella:
        ok(e["r"]["dentro"] and "saldo" in e["r"] and {"aperto", "motivo", "aperte"} <= set(e["r"]["schedine"]) and "colonne" in e["r"]["toto"]
           and e["fuori"] == {"dentro": False}, f"QF Games giochi.riassunto: saldo, schedine e toto per chi gioca, niente per gli altri {e['r']}")
        ok("aperto" in e["t"] and {"aperto", "partite", "giocatori", "bozza", "max_puntata", "saldo"} <= set(e["m"]) and e["c"] == {"motivo": None},
           "QF Games toto.stato, schedine.mercati, schedine.controlla")
