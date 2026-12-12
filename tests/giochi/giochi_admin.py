import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""🛂 Comandi admin di Fantaschedine e Totofantabasket (v8.22.0, admin_giochi.py): solo admin e dev in privato;
gioca per (squadra, nome, ambiguità, sé stessi, 30 minuti, stop): schedine e colonne finiscono alla persona, la
schermata ha il banner, le immagini vanno all'admin, canale log e persona avvisati; /admin_giocate (riassunto, file,
dettaglio di una squadra); /admin_annulla schedina e colonna con rimborso, non dopo l'inizio della giornata."""
import asyncio, json, os, subprocess, types
from datetime import datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db.init_db()
subprocess.run([_sys.executable, "-c", "import db, quote; db.init_db(); quote.migra()"], cwd=os.path.join(ROOT, "fantabasket-loucabot"),
               env={**os.environ, "PYTHONPATH": ".:.."}, capture_output=True, text=True)
import schedine as SC; SC.migra()
import toto as T; T.migra()
import admin_giochi as AG; AG.migra()
G = json.load(open(config.GLOBALS_PATH))
G["fase"] = "regular-season-fa"; G["gruppo_lega_id"] = -777; G["log_channel_id_giochi"] = -999
ADMIN = int((G.get("admin_ids") or [900])[0])
G["admin_ids"] = sorted(set(G.get("admin_ids", []) + [ADMIN]))
json.dump(G, open(config.GLOBALS_PATH, "w"))
S = config.stagione()
for t in ("giochi_gioca_per", "giochi_toto_colonne", "giochi_toto_bozze", "giochi_toto_giornate", "giochi_fs_movimenti",
          "giochi_fs_schedine", "giochi_fs_eventi", "giochi_fs_bozze", "lega_quote", "lega_quote_giocatori", "lega_quote_stato"):
    db.q(f"DELETE FROM {t}")
for t in ("lega_risultati", "lega_partite", "lega_giornate"):
    db.q(f"DELETE FROM {t} WHERE stagione = %s", (S,))
db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'ad%%'")
A, A2, B_, C = 101, 111, 102, 103
giorno = (datetime.now(timezone.utc) + timedelta(days=2)).date()
INIZIO = datetime(giorno.year, giorno.month, giorno.day, 23, 0, tzinfo=timezone.utc)
db.q("INSERT INTO lega_giornate (stagione, numero, dal, al) VALUES (%s, 80, %s, %s)", (S, giorno, giorno))
for i in range(12):
    db.q("INSERT INTO lega_partite (stagione, giornata, casa, trasferta) VALUES (%s, 80, %s, %s)", (S, f"team{2 * i + 1:02d}", f"team{2 * i + 2:02d}"))
db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
        VALUES ('ad1', %s, 2, %s, %s, 'AAA', 'BBB', 'STATUS_SCHEDULED')""", (S, giorno, INIZIO))
p34 = db.q("""INSERT INTO lega_quote (stagione, giornata, casa, trasferta, p_casa, q_casa, q_trasferta, attivo, firma, aggiornato)
              VALUES (%s, 80, 'team03', 'team04', 0.5, 1.90, 1.90, TRUE, 'x', NOW()) RETURNING id""", (S,), one=True)["id"]
db.q("INSERT INTO lega_quote_stato (chiave, valore, aggiornato) VALUES ('aperto', '1', NOW()), ('chiude', %s, NOW())", (INIZIO.isoformat(),))

ok(not AG.admin(B_) and AG.admin(ADMIN) and AG.efficace(B_) == B_, "solo admin e dev")
ok(AG.inizia(ADMIN, "zzz")[0] is False and AG.inizia(ADMIN, "Alfa")[0] is False and "Più persone" in AG.inizia(ADMIN, "Alfa")[1],
   "nessuno o più GM della stessa squadra: lo dice")
okk, nome = AG.inizia(ADMIN, "Beta")
ok(okk and AG.efficace(ADMIN) == B_ and AG.efficace(B_) == B_ and "Stai giocando per" in AG.banner(ADMIN), f"gioca per Beta {nome}")

class Bot:
    username = "QFBot"
    def __init__(s): s.m, s.foto = [], []
    async def send_message(s, chat_id, text, **k): s.m.append((chat_id, text)); return types.SimpleNamespace(message_id=1)
    async def send_photo(s, chat_id, photo, caption=None, **k): s.foto.append(chat_id); return types.SimpleNamespace(message_id=2)
class Q:
    def __init__(s, data):
        s.data, s.from_user, s.risposte, s.testi = data, types.SimpleNamespace(id=ADMIN), [], []
        s.message = types.SimpleNamespace(chat=types.SimpleNamespace(type="private"), chat_id=ADMIN)
    async def answer(s, t=None, show_alert=False, url=None): s.risposte.append(t)
    async def edit_message_text(s, t, parse_mode=None, reply_markup=None): s.testi.append(t)
bot = Bot()
ctx = types.SimpleNamespace(bot=bot, args=[])
async def tocca(cb, data):
    q = Q(data)
    await cb(types.SimpleNamespace(callback_query=q), ctx)
    return q
asyncio.run(tocca(SC.cb_schedine, f"fs:add:p:{p34}:c"))
q = asyncio.run(tocca(SC.cb_schedine, "fs:gioca"))
sc = db.q("SELECT * FROM giochi_fs_schedine ORDER BY id DESC LIMIT 1", one=True)
ok(sc and sc["uid"] == B_ and SC.saldo(B_) == 90 and SC.saldo(ADMIN) in (0, 100) and q.testi and q.testi[0].startswith("🛂"),
   f"la schedina è di Beta, pagata dal suo saldo, col banner {sc and sc['uid']} {SC.saldo(B_)}")
ok(ADMIN in bot.foto and B_ not in bot.foto and any(c == -999 and f"#{sc['id']}" in t for c, t in bot.m)
   and any(c == B_ and "ha giocato per te" in t for c, t in bot.m), f"immagine all'admin, avvisi al canale log e a Beta {bot.m}")
for i in range(12):
    asyncio.run(tocca(T.cb_toto, f"tt:s:{i}:1"))
asyncio.run(tocca(T.cb_toto, "tt:gioca"))
col = db.q("SELECT * FROM giochi_toto_colonne ORDER BY id DESC LIMIT 1", one=True)
ok(col and col["uid"] == B_ and SC.saldo(B_) == 85 and any(c == B_ and f"colonna #{col['id']}" in t for c, t in bot.m),
   "anche la colonna del Totofantabasket è di Beta")

# le giocate
s_, g_ = AG.giornata_di_riferimento()
t, md = AG.testo_giocate(s_, g_)
ok(g_ == 80 and "Beta" in t and "1 schedine (10), 1 colonne" in t and f"#{sc['id']}" in md and "1 1 1 1" in md, f"/admin_giocate {t!r}")
t, _ = AG.testo_giocate(s_, g_, "Beta")
ok(f"#{sc['id']} · 10 a 1,90 · in gioco" in t and "colonna 1" in t, f"il dettaglio di una squadra {t!r}")

# stop e scadenza
AG.fine(ADMIN)
ok(AG.efficace(ADMIN) == ADMIN and AG.banner(ADMIN) == "", "stop: di nuovo per sé")
AG.inizia(ADMIN, "Gamma")
db.q("UPDATE giochi_gioca_per SET fino = NOW() - interval '1 minute'")
ok(AG.efficace(ADMIN) == ADMIN and not db.q("SELECT 1 FROM giochi_gioca_per", one=True), "dopo 30 minuti scade da solo")

# annulli admin
err, _ = AG.annulla("schedina", sc["id"])
ok(err is None and SC.saldo(B_) == 95 and db.q("SELECT stato FROM giochi_fs_schedine WHERE id = %s", (sc["id"],), one=True)["stato"] == "annullata",
   "annullo admin della schedina, anche dopo 5 minuti: rimborso")
ok(AG.annulla("schedina", sc["id"])[0], "due volte no")
db.q("UPDATE lega_quote_stato SET valore = %s WHERE chiave = 'chiude'", ((datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),))
db.q("UPDATE nba_partite SET inizio = NOW() - interval '1 minute' WHERE espn_id = 'ad1'")
ok("iniziata" in (AG.annulla("colonna", col["id"])[0] or ""), "a giornata iniziata la colonna non si annulla")
db.q("UPDATE nba_partite SET inizio = %s WHERE espn_id = 'ad1'", (INIZIO,))
err, _ = AG.annulla("colonna", col["id"])
ok(err is None and SC.saldo(B_) == 100 and not db.q("SELECT 1 FROM giochi_toto_colonne WHERE id = %s", (col["id"],), one=True),
   "prima dell'inizio la colonna si annulla: rimborso")
msgs = []
async def reply_text(t, **k): msgs.append(t)
u = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=B_), effective_chat=types.SimpleNamespace(type="private"),
                          effective_message=types.SimpleNamespace(reply_text=reply_text))
asyncio.run(AG.cmd_giocate(u, types.SimpleNamespace(args=[], bot=bot)))
ok(not msgs, "un GM non admin: niente")
