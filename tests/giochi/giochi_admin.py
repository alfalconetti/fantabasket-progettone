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
SC.SR.DEFAULT["schedine.ricarica"] = (100,) + SC.SR.DEFAULT["schedine.ricarica"][1:]   # v8.27.0: le prove sono fatte coi saldi da 100
import toto as T; T.migra()
import admin_giochi as AG; AG.migra()
G = json.load(open(config.GLOBALS_PATH))
G["fase"] = "regular-season-fa"; G["gruppo_lega_id"] = -777; G["log_channel_id_giochi"] = -999
ADMIN = int((G.get("admin_ids") or [900])[0])
G["admin_ids"] = sorted(set(G.get("admin_ids", []) + [ADMIN]))
json.dump(G, open(config.GLOBALS_PATH, "w"))
S = config.stagione()
for t in ("giochi_gioca_per", "giochi_toto_colonne", "giochi_toto_bozze", "giochi_toto_giornate", "giochi_fs_movimenti",
          "giochi_fs_eventi", "giochi_fs_schedine", "giochi_fs_bozze", "lega_quote", "lega_quote_giocatori", "lega_quote_stato"):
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

# v8.26.0: le immagini, i bottoni, l'annullo con conferma
import grafiche
ok(db.q("SELECT da_admin FROM giochi_fs_schedine WHERE id = %s", (sc["id"],), one=True)["da_admin"] == ADMIN
   and db.q("SELECT da_admin FROM giochi_toto_colonne WHERE id = %s", (col["id"],), one=True)["da_admin"] == ADMIN,
   "schedina e colonna giocate da un admin restano segnate")
R = AG.dati_riepilogo(s_, g_)
pb = [x for x in R["persone"] if x["nome"].startswith("Beta")]
ok(R["kpi"][0]["valore"] == "1" and R["kpi"][1]["valore"] == "10" and R["kpi"][2] == {"nome": "Vincita max", "valore": "19"}
   and R["kpi"][3]["valore"] == "1" and R["kpi"][4]["valore"] == "55" and pb and pb[0]["admin"] and pb[0]["toto"] == "5" and "aperta fino a" in R["sotto"]
   and "🛂" in R["nota"] and "giocati" in R["nota"], f"riepilogo: totali, persona, montepremi {R}")
P = AG.dati_persona(s_, g_, B_)
ok(len(P["biglietti"]) == 1 and P["biglietti"][0]["admin"] and P["biglietti"][0]["vincita"] == "19" and P["biglietti"][0]["eventi"][0]["lettera"] == "A"
   and len(P["colonne"]) == 1 and P["colonne"][0]["scelte"] == ["1"] * 12 and len(P["partite"]) == 12 and not P["giusta"]
   and "saldo 85 · 1 schedina (10) · 1 colonna (5)" in P["sotto"] and "❌" in P["nota"], f"persona: biglietti, colonne, saldo {P}")
for d in (R, P, AG.dati_riepilogo(s_, 79), AG.dati_persona(s_, g_, C)):
    png = grafiche.compila("admin.typ", d)
    ok(png[:4] == b"\x89PNG", f"admin.typ compila ({d['tipo']}, {d['titolo']})")
open("/tmp/admin_riepilogo.png", "wb").write(grafiche.compila("admin.typ", R))
open("/tmp/admin_persona.png", "wb").write(grafiche.compila("admin.typ", P))
kr = [b.callback_data for riga in AG.tastiera_riepilogo(s_, g_).inline_keyboard for b in riga]
ok(f"ag:p:{g_}:{B_}" in kr and f"ag:f:{g_}" in kr and f"ag:r:{g_ - 1}" in kr and not any(x == f"ag:r:{g_ + 1}" for x in kr), f"bottoni del riepilogo {kr}")
kp = [b.callback_data for riga in AG.tastiera_persona(s_, g_, B_).inline_keyboard for b in riga]
ok(f"ag:x:s:{sc['id']}:{g_}:{B_}" in kp and f"ag:x:c:{col['id']}:{g_}:{B_}" in kp and any(x.startswith(f"ag:g:{B_}:") for x in kp)
   and f"ag:r:{g_}" in kp, f"bottoni della persona {kp}")
class QA(Q):
    def __init__(s2, data, uid=ADMIN):
        super().__init__(data)
        s2.from_user = types.SimpleNamespace(id=uid)
        s2.didascalie = []
        async def reply_document(document=None, **k): s2.file = document.name
        s2.message = types.SimpleNamespace(chat=types.SimpleNamespace(type="private"), chat_id=ADMIN, message_id=7, reply_document=reply_document)
    async def edit_message_caption(s2, caption=None, parse_mode=None, reply_markup=None):
        s2.didascalie.append((caption, [b.callback_data for riga in reply_markup.inline_keyboard for b in riga]))
modifiche = []
async def edit_message_media(chat_id, message_id, media, reply_markup=None): modifiche.append((message_id, reply_markup))
bot.edit_message_media = edit_message_media
async def tocca_a(data, uid=ADMIN):
    q = QA(data, uid)
    await AG.cb_admin(types.SimpleNamespace(callback_query=q), ctx)
    return q
asyncio.run(tocca_a(f"ag:p:{g_}:{B_}"))
ok(modifiche and modifiche[-1][0] == 7, "il bottone di una persona cambia l'immagine nello stesso messaggio")
q = asyncio.run(tocca_a(f"ag:f:{g_}"))
ok(getattr(q, "file", "") == f"giocate_giornata_{g_}.md", "📄 manda il file")
q = asyncio.run(tocca_a(f"ag:x:s:{sc['id']}:{g_}:{B_}"))
ok(q.didascalie and f"schedina #{sc['id']}" in q.didascalie[0][0] and "10" in q.didascalie[0][0]
   and q.didascalie[0][1] == [f"ag:y:s:{sc['id']}:{g_}:{B_}", f"ag:p:{g_}:{B_}"]
   and db.q("SELECT stato FROM giochi_fs_schedine WHERE id = %s", (sc["id"],), one=True)["stato"] == "aperta",
   f"❌ chiede conferma, niente ancora annullato {q.didascalie}")
n0 = len(modifiche)
q = asyncio.run(tocca_a(f"ag:x:s:{sc['id']}:{g_}:{B_}", uid=B_))
ok(not q.didascalie and len(modifiche) == n0, "un GM non admin non può usare i bottoni")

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
# v8.26.0: ✅ Sì, annulla dal bottone (una schedina nuova di Beta, giocata da lui)
db.q("UPDATE lega_quote_stato SET valore = %s WHERE chiave = 'chiude'", (INIZIO.isoformat(),))
AG.fine(ADMIN)
q = types.SimpleNamespace()
bot.m.clear()
sc2 = db.q("""INSERT INTO giochi_fs_schedine (stagione, uid, team_id, puntata, quota, eventi, stato) SELECT stagione, uid, team_id, 5, 1.90, 1, 'aperta'
              FROM giochi_fs_schedine WHERE id = %s RETURNING id""", (sc["id"],), one=True)["id"]
db.q("INSERT INTO giochi_fs_eventi (schedina_id, tipo, rif, scelta, quota, descr) VALUES (%s, 'partita', %s, 'casa', 1.90, 'x')", (sc2, p34))
SC._movimento(B_, "puntata", -5, sc2)
q = asyncio.run(tocca_a(f"ag:y:s:{sc2}:{g_}:{B_}"))
ok(db.q("SELECT stato FROM giochi_fs_schedine WHERE id = %s", (sc2,), one=True)["stato"] == "annullata" and SC.saldo(B_) == 100
   and any(r and "annullata, rimborsati 5" in r for r in q.risposte) and any(c == -999 and f"#{sc2}" in t for c, t in bot.m)
   and any(c == B_ and f"#{sc2}" in t for c, t in bot.m) and modifiche[-1][0] == 7,
   f"✅ Sì: annullata, rimborso, avvisi, immagine ridisegnata {q.risposte} {bot.m}")
q = asyncio.run(tocca_a(f"ag:g:{C}:team03"))
ok(AG.efficace(ADMIN) == C and any("giocano per" in t for c, t in bot.m if c == ADMIN), "🛂 dal bottone: gioca per lui")
AG.fine(ADMIN)
msgs = []
async def reply_text(t, **k): msgs.append(t)
u = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=B_), effective_chat=types.SimpleNamespace(type="private"),
                          effective_message=types.SimpleNamespace(reply_text=reply_text))
asyncio.run(AG.cmd_giocate(u, types.SimpleNamespace(args=[], bot=bot)))
ok(not msgs, "un GM non admin: niente")

# v8.28.0: /dev_fantasoldi (solo il Dev): a una persona o a tutti, anche negativo, come una ricarica
DEV = config.dev_id()
pp, v, mot, err = AG.leggi_fantasoldi(["Beta", "100", "premio", "di", "Natale"])
ok(pp and pp[0]["uid"] == B_ and v == 100 and mot == "premio di Natale" and not err, f"legge squadra, importo e motivo {pp} {v} {mot}")
ok(AG.leggi_fantasoldi(["Beta"])[0] is None and "Uso" in AG.leggi_fantasoldi(["Beta"])[3]
   and AG.leggi_fantasoldi(["zzz", "10"])[0] is None and AG.leggi_fantasoldi(["Beta", "0"])[0] is None,
   "senza importo, persona che non c'è, importo zero: no")
tutti, v, _m, _e = AG.leggi_fantasoldi(["tutti", "-20,5"])
ok(len(tutti) == sum(len(t.get("gm_ids", [])) for t in config.squadre_e_ospiti()) and v == -20.5, "tutti, e negativo con la virgola")
s0, c0 = SC.saldo(B_), SC.saldo(C)
g0 = next((x["guadagno"] for x in SC.classifica(S) if x["uid"] == B_), 0)
msgs.clear(); bot.m.clear()
u = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=DEV), effective_chat=types.SimpleNamespace(type="private"),
                          effective_message=types.SimpleNamespace(reply_text=reply_text))
asyncio.run(AG.cmd_fantasoldi(u, types.SimpleNamespace(args=["Beta", "100", "premio"], bot=bot)))
ok(SC.saldo(B_) == s0 + 100 and msgs and "dato 100 fantasoldi a Beta (premio)" in msgs[0]
   and any(c == -999 and "Beta" in t for c, t in bot.m) and any(c == B_ and "ti ha dato 100" in t for c, t in bot.m)
   and next((x["guadagno"] for x in SC.classifica(S) if x["uid"] == B_), 0) == g0,
   f"a una persona: saldo, conferma, canale log, avviso; il guadagno non cambia {msgs} {bot.m}")
asyncio.run(AG.cmd_fantasoldi(u, types.SimpleNamespace(args=["tutti", "-10"], bot=bot)))
ok(SC.saldo(B_) == s0 + 90 and SC.saldo(C) == c0 - 10 and "tolto 10 fantasoldi a tutti" in msgs[-1], "a tutti, anche togliendo")
msgs.clear()
u.effective_user = types.SimpleNamespace(id=ADMIN if ADMIN != DEV else B_)
asyncio.run(AG.cmd_fantasoldi(u, types.SimpleNamespace(args=["Beta", "100"], bot=bot)))
ok(not msgs and SC.saldo(B_) == s0 + 90, "chi non è il Dev: niente")
