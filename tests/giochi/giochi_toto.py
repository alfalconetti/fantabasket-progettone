import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""🎰 Totofantabasket (v8.16.0, toto.py): la giornata aperta fino alla prima palla a due; colonna secca (tocco = metti,
cambia, togli), solo completa, costo dal saldo, più colonne fino al massimo; chiuso dopo la prima partita; alla
convalida 50/30/20 a chi fa 12/11/10, diviso tra le colonne; fascia vuota = riporto alla giornata dopo (jackpot);
ricalcolo che cambia la colonna giusta = correzioni nel saldo; /promemoria; la mattina il messaggio nel gruppo e i
promemoria solo a chi non ha giocato e non l'ha spento; esito nel gruppo una volta; classifica; il gruppo apre il privato."""
import asyncio, json, os, subprocess, types
from datetime import datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db.init_db()
r = subprocess.run([_sys.executable, "-c", "import db, quote; db.init_db(); quote.migra()"], cwd=os.path.join(ROOT, "fantabasket-loucabot"),
                   env={**os.environ, "PYTHONPATH": ".:.."}, capture_output=True, text=True)
ok(r.returncode == 0, "tabelle di loucabot " + r.stderr[-300:])
import schedine as SC
SC.SR.DEFAULT["schedine.ricarica"] = (100,) + SC.SR.DEFAULT["schedine.ricarica"][1:]   # v8.27.0: le prove sono fatte coi saldi da 100
SC.migra()
import toto as T
T.migra()

G = json.load(open(config.GLOBALS_PATH))
G["fase"] = "regular-season-fa"; G["gruppo_lega_id"] = -777
json.dump(G, open(config.GLOBALS_PATH, "w"))
S = config.stagione()
for t in ("giochi_toto_colonne", "giochi_toto_bozze", "giochi_toto_giornate", "giochi_promemoria", "giochi_toto_inviati",
          "giochi_fs_movimenti", "giochi_fs_messaggi"):
    db.q(f"DELETE FROM {t}")
for t in ("lega_risultati", "lega_partite", "lega_giornate"):
    db.q(f"DELETE FROM {t} WHERE stagione = %s", (S,))
db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'tt%%'")
A, A2, B_, C, D_ = 101, 111, 102, 103, 104

ADESSO = datetime.now(timezone.utc)
INIZI = {}
for k, n in enumerate((70, 71, 72)):
    giorno = (ADESSO + timedelta(days=2 + 3 * k)).date()
    INIZI[n] = datetime(giorno.year, giorno.month, giorno.day, 23, 0, tzinfo=timezone.utc)
    db.q("INSERT INTO lega_giornate (stagione, numero, dal, al) VALUES (%s, %s, %s, %s)", (S, n, giorno, giorno + timedelta(days=1)))
    for i in range(12):
        db.q("INSERT INTO lega_partite (stagione, giornata, casa, trasferta) VALUES (%s, %s, %s, %s)",
             (S, n, f"team{2 * i + 1:02d}", f"team{2 * i + 2:02d}"))
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'AAA', 'BBB', 'STATUS_SCHEDULED')""", (f"tt{n}", S, giorno, INIZI[n]))

g = T.aperta()
ok(g and g["numero"] == 70 and g["chiude"] == INIZI[70], f"aperta la prima giornata con la prima partita da iniziare {g}")
GIUSTA = "121212121212"

def compila(uid, scelte):
    T.svuota(uid)
    for i, x in enumerate(scelte):
        T.scegli(uid, i, x)

ok(T.scegli(A, 0, "1") is None and T.bozza(A, g)[0] == "1" and T.scegli(A, 0, "2") is None and T.bozza(A, g)[0] == "2"
   and T.scegli(A, 0, "2") is None and T.bozza(A, g)[0] == ".", "tocco: mette, cambia, ritocco toglie")
ok(T.gioca(A) == {"ok": False, "motivo": "mancano 12 partite"}, "solo la colonna completa")
compila(A, GIUSTA)
r1 = T.gioca(A)
ok(r1["ok"] and r1["n"] == 1 and SC.saldo(A) == 95 and T.bozza(A, g) == "." * 12, f"colonna giocata: 5 dal saldo, bozza vuota {r1}")
compila(A, GIUSTA[:11] + "1")                          # 11: sbaglia l'ultima
compila_b = "2" + GIUSTA[1:]                           # 11: sbaglia la prima
T.gioca(A)
compila(B_, compila_b); T.gioca(B_)
compila(C, "21" + GIUSTA[2:]); T.gioca(C)              # 10
for _ in range(10):
    compila(D_, "2" * 12); T.gioca(D_)                 # 6 giuste
compila(D_, "2" * 12)
ok("al massimo 10 colonne" in T.gioca(D_)["motivo"] and SC.saldo(D_) == 50, "al massimo 10 colonne a giornata")
t, kb = T.testo(A)
bb = [b.text for riga in kb.inline_keyboard for b in riga]
ok("giornata 70" in t and "Montepremi <b>120</b> (con i 50 del bot)" in t and "Colonna 3" in t and len(kb.inline_keyboard) == 14
   and bb[0] == "1 Alfa" and "🎰 Gioca la colonna (5) · mancano 12" in bb, f"la schermata {t!r} {bb[:3]} {bb[-4:]}")
compila(A, "1" * 12)
bb = [b.text for riga in T.testo(A)[1].inline_keyboard for b in riga]
ok(bb[0] == "✅ 1 Alfa" and bb[1] == "2 Beta" and "🎰 Gioca la colonna (5)" in bb, "✅ sulle scelte, la colonna completa")
dopo = INIZI[70] + timedelta(minutes=1)
g71 = T.aperta(dopo)
ok(g71["numero"] == 71 and T.bozza(A, g71) == "." * 12 and "mancano 12" in T.gioca(A, dopo)["motivo"],
   "dopo la prima palla a due la 70 è chiusa: si gioca la 71, la colonna lasciata a metà sulla 70 non vale")
T.svuota(A)
G["fase"] = "offseason-fa"; json.dump(G, open(config.GLOBALS_PATH, "w"))
ok(T.aperta() is None and "chiuso" in T.scegli(A, 0, "1"), "fuori dalla regular season: chiuso")
G["fase"] = "regular-season-fa"; json.dump(G, open(config.GLOBALS_PATH, "w"))

# ── pagamento alla convalida ──
ok(T.paga(S) == [], "niente convalidato: niente pagato")
for i, p in enumerate(T.partite(S, 70)):
    db.q("""INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta, vince, convalidato)
            VALUES (%s, 70, %s, %s, 100, 90, %s, NOW())""", (S, p["casa"], p["trasferta"], "casa" if GIUSTA[i] == "1" else "trasferta"))
nuove = T.paga(S)
cc = {c["id"]: c for c in db.q("SELECT * FROM giochi_toto_colonne WHERE giornata = 70", many=True)}
vA = sorted(float(c["vincita"]) for c in cc.values() if c["uid"] == A)
ok(nuove == [{"giornata": 70, "giusta": GIUSTA}] and vA == [18.0, 60.0], f"montepremi 70 + 50 del bot: il 12 prende 60, l'11 diviso in due 18 {vA}")
ok(float(next(c for c in cc.values() if c["uid"] == C)["vincita"]) == 24.0 and SC.saldo(A) == 100 - 10 + 78
   and SC.saldo(B_) == 100 - 5 + 18, "il 10 prende 14; saldi")
ok(T.paga(S) == [] and SC.saldo(A) == 168, "di nuovo: niente cambia, niente pagato due volte")
t = T.testo_esito(S, 70)
ok("Giusta: <code>1 2 1 2" in t and "<b>12</b> · Alfa · <b>60</b>" in t and "<b>11</b> · " in t and "18</b> a colonna" in t,
   f"l'esito nel gruppo {t!r}")

# ── jackpot: giornata 71 senza vincitori ──
T.svuota(B_)
compila_71 = "2" * 12
for i, x in enumerate(compila_71):
    T.scegli(B_, i, x, dopo)
ok(T.gioca(B_, dopo)["ok"], "una colonna sulla 71")
for i, p in enumerate(T.partite(S, 71)):
    db.q("""INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta, vince, convalidato)
            VALUES (%s, 71, %s, %s, 100, 90, %s, NOW())""", (S, p["casa"], p["trasferta"], "casa" if GIUSTA[i] == "1" else "trasferta"))
T.paga(S)
jp = T.jackpot(S, 72)
ok(jp == {12: 27.5, 11: 16.5, 10: 11.0}, f"nessuno fa 12, 11 o 10: tutto passa alla 72, coi 50 del bot divisi {jp}")
ok("il jackpot sale a <b>27,50</b>" in T.testo_esito(S, 71), "nel gruppo: il jackpot sale")

# ── ricalcolo che cambia la colonna giusta ──
db.q("UPDATE lega_risultati SET vince = 'casa' WHERE stagione = %s AND giornata = 70 AND casa = 'team23'", (S,))   # l'ultima: 2 → 1
T.paga(S)
cc = {c["id"]: c for c in db.q("SELECT * FROM giochi_toto_colonne WHERE giornata = 70 ORDER BY id", many=True)}
a1, a2 = [c for c in cc.values() if c["uid"] == A]
ok(a1["giuste"] == 11 and a2["giuste"] == 12 and float(a2["vincita"]) == 60.0, "ricalcolo: ora il 12 è l'altra colonna di Alfa")
corr = db.q("SELECT COUNT(*) AS n FROM giochi_fs_movimenti WHERE tipo = 'toto_correzione'", one=True)["n"]
tot70 = sum(float(c["vincita"]) for c in cc.values())
g70 = db.q("SELECT premi FROM giochi_toto_giornate WHERE giornata = 70", one=True)["premi"]
ok(corr > 0 and abs(tot70 + sum(v["riporto"] for v in g70.values()) - 120) < 0.05, f"correzioni nel saldo, il montepremi torna sempre ({tot70}, {g70})")

# ── promemoria e mattina ──
ok(T.promemoria_attivo(B_, "totofantabasket"), "promemoria acceso di partenza")
class Bot:
    def __init__(s): s.m = []
    async def send_message(s, chat_id, text, **k):
        s.m.append((chat_id, text)); return types.SimpleNamespace(message_id=len(s.m))
def upd(uid, args):
    msgs = []
    async def reply_text(t, **k): msgs.append(t)
    return (types.SimpleNamespace(effective_user=types.SimpleNamespace(id=uid), effective_chat=types.SimpleNamespace(type="private"),
                                  effective_message=types.SimpleNamespace(reply_text=reply_text)),
            types.SimpleNamespace(args=args), msgs)
u, c_, msgs = upd(B_, ["totofantabasket", "no"])
asyncio.run(T.cmd_promemoria(u, c_))
ok(not T.promemoria_attivo(B_, "totofantabasket") and "<b>no</b>" in msgs[0], f"/promemoria totofantabasket no {msgs}")
u, c_, msgs = upd(B_, ["boh"])
asyncio.run(T.cmd_promemoria(u, c_))
ok(msgs and msgs[0].startswith("Uso:"), "/promemoria sbagliato: l'uso")
MATT = INIZI[72] - timedelta(hours=10)
for i, x in enumerate("1" * 12):
    T.scegli(C, i, x, MATT)
ok(T.gioca(C, MATT)["ok"], "Gamma ha già giocato la 72")
bot = Bot()
r = asyncio.run(T.mattina(bot, MATT))
dest = sorted(c for c, _t in bot.m if c != -777)
ok(r["gruppo"] == 1 and r["promemoria"] == len(dest) and {A, A2, D_} <= set(dest) and B_ not in dest and C not in dest,
   f"la mattina: il gruppo e i promemoria a chi non ha giocato e non l'ha spento {r} {dest}")
ok(any(c == -777 and "giornata 72" in t and "Premio del 12 di partenza: <b>52,50</b>" in t for c, t in bot.m), "nel gruppo il jackpot")
bot2 = Bot()
ok(asyncio.run(T.mattina(bot2, MATT + timedelta(hours=1))) == {"gruppo": 0, "promemoria": 0} and not bot2.m, "una volta sola")
ok(asyncio.run(T.mattina(Bot(), INIZI[72] - timedelta(hours=30))) == {"gruppo": 0, "promemoria": 0}, "troppo presto: niente")

# ── esito nel gruppo una volta, classifica, gruppo ──
db.q("DELETE FROM giochi_fs_messaggi WHERE chiave LIKE 'toto_esito%%'")
db.q("UPDATE giochi_toto_giornate SET decisa = NULL WHERE giornata = 70")
ctx = types.SimpleNamespace(bot=Bot())
asyncio.run(T.job_paga(ctx))
asyncio.run(T.job_paga(ctx))
ok(len([1 for c, t in ctx.bot.m if c == -777 and "giornata 70" in t]) == 1, "l'esito nel gruppo una volta sola")
cl = T.classifica(S)
ok(cl[0]["uid"] == A and float(cl[0]["guadagno"]) > 0, f"classifica sul guadagno {[(x['uid'], x['guadagno']) for x in cl]}")
ok("Alfa" in T.testo_classifica()[0], "il testo della classifica")
t, _ = T.testo_mie(A)
ok("Giornata 70" in t and "12 su 12 · ✅ +60" in t and "Giusta:" in t, f"le mie colonne {t!r}")
import grafiche
for d_, n_ in ((T.dati_colonna(a2["id"]), "colonna"), (T.dati_apertura(T.aperta(MATT)), "apertura"), (T.dati_esito(S, 70), "esito")):
    png_ = grafiche.compila("toto.typ", d_)
    ok(png_[:4] == b"\x89PNG" and len(png_) > 15000, f"v8.17.0: la grafica {n_} ({len(png_)} byte)")
    open(os.path.join("/tmp", f"t_{n_}.png"), "wb").write(png_)
dc = T.dati_colonna(a2["id"])
ok(dc["giuste"] == 12 and dc["premio"] == "60" and all(x["stato"] == "giusta" for x in dc["partite"]) and dc["numero"] == "2",
   f"i dati della colonna decisa {dc['giuste']} {dc['premio']}")
de = T.dati_esito(S, 70)
ok(de["giusta"] == list("121212121211") and de["vincitori"][0]["fascia"] == 12, f"i dati dell'esito {de['vincitori']}")
png_ = grafiche.compila("grafiche.typ", grafiche.classifica_toto())
ok(png_[:4] == b"\x89PNG", "la classifica del Totofantabasket")
open("/tmp/t_classifica.png", "wb").write(png_)
class _QG:
    def __init__(s):
        s.data, s.from_user, s.risposte = "tt:home", types.SimpleNamespace(id=A), []
        s.message = types.SimpleNamespace(chat=types.SimpleNamespace(type="supergroup"))
    async def answer(s, testo=None, show_alert=False, url=None):
        s.risposte.append(url)
q = _QG()
asyncio.run(T.cb_toto(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=types.SimpleNamespace(username="QFBot"))))
ok(q.risposte == ["https://t.me/QFBot?start=tt"], "nel gruppo il bottone apre il privato")
