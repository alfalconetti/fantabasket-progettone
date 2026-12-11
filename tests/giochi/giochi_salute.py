import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""🩺 Salute di QF Games (v8.20.0, salute.py): gli avvisi del bot diventano eventi (chiave senza numeri, errori a parte,
niente ricorsione); il report delle ultime 24 ore con partite per modalità, sfide, persone coi nomi e chi è nuovo,
tempo, record, Fantaschedine e Totofantabasket, la salute tecnica e il ⚠️ in cima; il confronto coi 7 giorni prima;
l'immagine della settimana; il job manda sul canale log (la domenica anche l'immagine)."""
import asyncio, json, logging, os, subprocess, types
from datetime import datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db.init_db()
r = subprocess.run([_sys.executable, "-c", "import db, quote; db.init_db(); quote.migra()"], cwd=os.path.join(ROOT, "fantabasket-loucabot"),
                   env={**os.environ, "PYTHONPATH": ".:.."}, capture_output=True, text=True)
import schedine as SC; SC.migra()
import toto as T; T.migra()
import salute as SA; SA.migra()
for t in ("giochi_salute_eventi", "giochi_partite", "giochi_sfide", "giochi_record", "giochi_mosse", "giochi_fs_schedine",
          "giochi_fs_eventi", "giochi_fs_movimenti", "giochi_toto_colonne"):
    db.q(f"DELETE FROM {t}")
ORA = datetime.now(timezone.utc)

ok(SA.chiave("Grafica quote_12.png: boom 3") == "Grafica quote_N.png" and SA.chiave("") == "?", "la chiave: prima dei due punti, senza numeri")
SA.installa_contatore()
log = logging.getLogger("prova_salute")
log.warning("Fantaschedine, grafica #%s: %s", 12, "errore finto")
log.warning("Fantaschedine, grafica #%s: %s", 13, "errore finto")
log.error("Totofantabasket, pagamenti: %s", "rotto")
log.info("questo non conta")
SA.conta("tocco rifiutato nel gruppo (limite dei secondi)")
ev = {x["chiave"]: (x["livello"], int(x["n"])) for x in SA.eventi(ORA - timedelta(minutes=5), ORA + timedelta(minutes=5))}
ok(ev.get("Fantaschedine, grafica #N") == ("avviso", 2) and ev.get("Totofantabasket, pagamenti") == ("errore", 1)
   and "questo non conta" not in ev and ev.get("tocco rifiutato nel gruppo (limite dei secondi)") == ("avviso", 1),
   f"avvisi ed errori contati, le info no {ev}")

def partita(uid, team, gioco, modo, stato, quando, durata=120):
    return db.q("""INSERT INTO giochi_partite (gioco, modo, uid, team_id, seme, stato, creata, aggiornata, finita)
                   VALUES (%s, %s, %s, %s, 'x', %s, %s, %s, %s) RETURNING id""",
                (gioco, modo, uid, team, stato, quando, quando + timedelta(seconds=durata),
                 quando + timedelta(seconds=durata) if stato != "aperta" else None), one=True)["id"]

for k in range(4):
    partita(101, "team01", "hol", "attuale", "finita", ORA - timedelta(hours=2, minutes=k))
partita(102, "team02", "hol", "attuale", "abbandonata", ORA - timedelta(hours=3))
partita(103, "team03", "player", "facile", "finita", ORA - timedelta(hours=1))
partita(101, "team01", "hol", "attuale", "finita", ORA - timedelta(days=3))       # un'altra settimana: Alfa non è nuovo
db.q("""INSERT INTO giochi_sfide (gioco, modo, chat_id, uid1, team1, uid2, team2, seme, stato_gioco, fase, creata)
        VALUES ('hol', 'attuale', -1, 101, 'team01', 103, 'team03', 'x', '{}', 'finita', %s),
               ('hol', 'attuale', -1, 102, 'team02', NULL, NULL, 'x', '{}', 'scaduta', %s)""", (ORA - timedelta(hours=4), ORA - timedelta(hours=5)))
db.q("INSERT INTO giochi_record (uid, gioco, modo, team_id, record, quando) VALUES (101, 'hol', 'attuale', 'team01', 17, %s)", (ORA - timedelta(hours=2),))
n = SA.numeri(ORA - timedelta(hours=24), ORA)
ok(n["partite"] == 6 and n["finite"] == 5 and n["lasciate"] == 1 and n["sfide"] == {"lanciate": 2, "accettate": 1, "finite": 1, "scadute": 1},
   f"partite e sfide delle 24 ore {n['partite']} {n['finite']} {n['lasciate']} {n['sfide']}")
ok(n["persone"] == 3 and sorted(n["nuovi"]) == ["Beta", "Gamma"] and n["per_persona"][0]["nome"] == "Alfa" and n["per_persona"][0]["partite"] == 5,
   f"persone, chi è nuovo, chi ha giocato di più {n['persone']} {n['nuovi']} {n['per_persona'][:2]}")
ok(n["tempo"] >= 6 * 60 and n["record"] and n["record"][0]["nome"] == "Alfa" and n["record"][0]["assoluto"], f"tempo e record {n['tempo']} {n['record']}")
t = SA.report(ORA + timedelta(minutes=1))
ok(t.startswith("⚠️ <b>Da guardare</b>: 1 errori") and "🎮 <b>Partite</b>: 6" in t and "Alfa 5" in t and "per la prima volta: " in t
   and "Totofantabasket, pagamenti: 1" in t and "Higher or lower" in t and "🏅" in t, f"il report {t!r}")
ok("(0,1) ↑" in t, "il confronto coi 7 giorni prima")
db.q("DELETE FROM giochi_salute_eventi")
t = SA.report(ORA)
ok("⚠️" not in t.split("\n")[0] and "niente da segnalare" in t, "senza problemi: niente ⚠️")
d = SA.settimana(ORA)
ok(len(d["giorni"]) == 7 and d["giorni"][-1]["partite"] == 6 and d["chi"][0]["nome"] == "Alfa", f"i dati della settimana {d['giorni'][-1]} {d['chi'][:1]}")
import grafiche
png = grafiche.compila("grafiche.typ", d)
ok(png[:4] == b"\x89PNG", "l'immagine della settimana")
open("/tmp/g_settimana.png", "wb").write(png)

class Bot:
    def __init__(s): s.m, s.foto = [], []
    async def send_message(s, chat_id, text, **k): s.m.append((chat_id, text))
    async def send_photo(s, chat_id, photo, caption=None, **k): s.foto.append((chat_id, photo.name))
G = json.load(open(config.GLOBALS_PATH)); G["log_channel_id_giochi"] = -999; json.dump(G, open(config.GLOBALS_PATH, "w"))
ctx = types.SimpleNamespace(bot=Bot())
asyncio.run(SA.job_report(ctx))
dom = datetime.now(SA.ROMA).weekday() == 6
ok(ctx.bot.m and ctx.bot.m[0][0] == -999 and "QF Games · le ultime 24 ore" in ctx.bot.m[0][1] and (bool(ctx.bot.foto) == dom),
   f"il job: sul canale log, l'immagine solo la domenica ({len(ctx.bot.m)} messaggi, {ctx.bot.foto})")
