import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""🎟 Fantaschedine (v8.13.0, schedine.py): bottoni a lettere con ✅ e 🔒, il tocco mette e toglie (v8.13.1); ricarica una volta al mese e solo in regular season; le regole (propria
partita, giocatori dell'avversario sì, partita + suoi giocatori no, 2 per partita fanta, 1 per partita NBA, 8 eventi,
puntata); quote cambiate da confermare; saldo; annullo entro 5 minuti e a mercato aperto; chiuso mentre si gioca;
pagamenti (persa appena un evento è perso, rimborsi a 1, tutto rimborsato, correzione dopo, anche sotto zero);
annuncio solo per le vincenti da almeno 2 eventi; classifica (senza ricariche) e banco; quote nel gruppo (stesso
messaggio modificato, un .md per notte); le prove del mese di loucabot leggono il banco."""
import asyncio, json, os, subprocess, types
from datetime import date, datetime, timedelta, timezone
import config, db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db.init_db()
# le tabelle delle quote sono di loucabot: le crea il suo migra (come sul server)
r = subprocess.run([_sys.executable, "-c", "import db, quote; db.init_db(); quote.migra()"], cwd=os.path.join(ROOT, "fantabasket-loucabot"),
                   env={**os.environ, "PYTHONPATH": ".:.."}, capture_output=True, text=True)
ok(r.returncode == 0, "tabelle delle quote di loucabot " + r.stderr[-300:])
import schedine as SC
SC.migra()
from shared import schedine_regole as SR

G = json.load(open(config.GLOBALS_PATH))
def fase(f, gruppo=-777):
    G["fase"] = f
    G["gruppo_lega_id"] = gruppo
    json.dump(G, open(config.GLOBALS_PATH, "w"))
fase("regular-season-fa")
S = config.stagione()
for t in ("giochi_fs_eventi", "giochi_fs_schedine", "giochi_fs_movimenti", "giochi_fs_bozze", "giochi_fs_messaggi",
          "lega_quote", "lega_quote_giocatori", "lega_quote_stato", "lega_quote_storico"):
    db.q(f"DELETE FROM {t}")
db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'fs%%'")
A, B_, C = 101, 102, 103                              # Alfa (team01), Beta (team02), Gamma (team03)

def quota_p(casa, trasf, qc, qt, g=9):
    return db.q("""INSERT INTO lega_quote (stagione, giornata, casa, trasferta, p_casa, q_casa, q_trasferta, attivo, aggiornato)
                   VALUES (%s, %s, %s, %s, 0.5, %s, %s, TRUE, NOW()) RETURNING id""", (S, g, casa, trasf, qc, qt), one=True)["id"]

def quota_g(atleta, nome, team, casa, trasf, nba, linea=40.5, qo=1.82, qu=1.82):
    return db.q("""INSERT INTO lega_quote_giocatori (stagione, giornata, notte, atleta, nome, team_id, casa, trasferta, nba_partita,
                   nba_squadra, xfp, linea, p_over, q_over, q_under, attivo, aggiornato)
                   VALUES (%s, 9, %s, %s, %s, %s, %s, %s, %s, 'XXX', 41, %s, 0.5, %s, %s, TRUE, NOW()) RETURNING id""",
                (S, date(2026, 12, 15), atleta, nome, team, casa, trasf, nba, linea, qo, qu), one=True)["id"]

p12 = quota_p("team01", "team02", 1.59, 2.38)
p34 = quota_p("team03", "team04", 1.90, 1.90)
p56 = quota_p("team05", "team06", 1.36, 3.30)
g_a = quota_g("fa1", "Gioc Alfa", "team01", "team01", "team02", "fsn1")
g_b = quota_g("fb1", "Gioc Beta", "team02", "team01", "team02", "fsn1")
g_b2 = quota_g("fb2", "Gioc Beta Due", "team02", "team01", "team02", "fsn2")
g_c = quota_g("fc1", "Gioc Gamma", "team03", "team03", "team04", "fsn3")
g_c2 = quota_g("fc2", "Gioc Gamma Due", "team03", "team03", "team04", "fsn4")
g_d = quota_g("fd1", "Gioc Delta", "team04", "team03", "team04", "fsn3")

# ── ricarica (v8.27.0: 200 a ogni GM e ospite il 1° e il 15 alle 10:20; prima 100 al mese al primo uso) ──
SR = SC.SR
R0 = SC._ora()
_p = lambda y, m, d, h, mi: datetime(y, m, d, h, mi, tzinfo=SC.ROMA)
ok(SC.periodo_ricarica(_p(2026, 12, 15, 10, 19))[0] == "2026-12" and SC.periodo_ricarica(_p(2026, 12, 15, 10, 20))[0] == "2026-12-15"
   and SC.periodo_ricarica(_p(2026, 12, 31, 23, 0))[0] == "2026-12-15" and SC.periodo_ricarica(_p(2027, 1, 1, 10, 0))[0] == "2026-12-15"
   and SC.periodo_ricarica(_p(2027, 1, 1, 10, 20))[0] == "2027-01" and SC.periodo_ricarica(_p(2027, 1, 14, 22, 0))[0] == "2027-01",
   "mezzi mesi: dal 1° alle 10:20 (la chiave del mese di prima) e dal 15 alle 10:20")
ok(SC.ricarica(A, R0) == 200 and SC.ricarica(A, R0) == 0 and SC.saldo(A) == 200, "200 una volta per mezzo mese")
r = R0.astimezone(SC.ROMA)
dopo = _p(r.year, r.month, 15, 10, 30) if SC.periodo_ricarica(R0)[0][-3:] != "-15" else _p(r.year + (r.month == 12), r.month % 12 + 1, 1, 10, 30)
ok(SC.ricarica(A, dopo) == 200 and SC.saldo(A) == 400, f"il mezzo mese dopo altri 200 ({dopo:%d/%m %H:%M})")
db.q("DELETE FROM giochi_fs_movimenti WHERE uid = %s AND chiave LIKE %s", (A, f"%:{SC.periodo_ricarica(dopo)[0]}:%"))
fase("offseason-fa")
ok(SC.ricarica(B_, R0) == 0 and SC.ricarica_tutti(R0) == 0 and not SC.attivo() and SC.aperto()[0] is False,
   "fuori dalla regular season: niente ricarica, chiuso")
fase("regular-season-fa")
n_gm = sum(len(t.get("gm_ids", [])) for t in config.squadre_e_ospiti())
n = SC.ricarica_tutti(R0)
ok(n == n_gm - 1 and SC.saldo(B_) == 200 and SC.saldo(C) == 200 and SC.ricarica_tutti(R0) == 0 and SC.ricarica(C, R0) == 0,
   f"ricarica_tutti: a ogni GM e ospite che non l'ha ancora (A sì), una volta sola ({n} su {n_gm})")
# il resto delle prove è fatto coi saldi da 100 di prima: si riparte da lì
db.q("DELETE FROM giochi_fs_movimenti WHERE tipo = 'ricarica'")
SR.DEFAULT["schedine.ricarica"] = (100,) + SR.DEFAULT["schedine.ricarica"][1:]
ok(SC.ricarica(A, R0) == 100 and SC.ricarica(B_, R0) == 100 and SC.ricarica(C, R0) == 100, "(base delle prove: 100 a testa)")

# ── regole ──
ok(SC.aggiungi(A, "partita", p12, "casa") == "sulla tua partita non si scommette (solo sui giocatori dell'avversario)",
   "la propria partita no")
ok(SC.aggiungi(A, "giocatore", g_a, "over") == "sui tuoi giocatori non si scommette", "i propri giocatori no")
ok(SC.aggiungi(A, "giocatore", g_b, "under") is None, "i giocatori dell'avversario nella tua partita sì")
ok(SC.aggiungi(A, "giocatore", g_b2, "over") is None and SC.aggiungi(A, "giocatore", g_c, "over") is None, "due della stessa partita fanta")
ok(SC.aggiungi(A, "giocatore", g_c2, "over") is None, "Gamma Due (altra partita NBA)")
ok("2 giocatori della stessa partita del fanta" in (SC.aggiungi(A, "giocatore", g_d, "over") or ""),
   "terzo giocatore della stessa partita fanta: no")
SC.togli(A, 3)                                            # via Gamma Due
ok("1 giocatore della stessa partita NBA" in (SC.aggiungi(A, "giocatore", g_d, "over") or ""),
   "due giocatori della stessa partita NBA (Gamma e Delta): no")
ok(SC.aggiungi(A, "partita", p34, "casa") == "una partita e i suoi giocatori non vanno nella stessa schedina",
   "partita insieme ai suoi giocatori: no")
ok(SC.aggiungi(A, "giocatore", g_b, "over") is None and [x["scelta"] for x in SC.bozza(A)["eventi"]][-1] == "over"
   and len(SC.bozza(A)["eventi"]) == 3, "lo stesso evento cambia scelta, non si duplica")
ok(SC.imposta_puntata(A, 51) == "la puntata va da 1 a 50" and SC.imposta_puntata(A, 0) and SC.imposta_puntata(A, 20) is None,
   "puntata da 1 a 50")

# ── i bottoni (v8.13.1, Luca 11/12): lettere, ✅ sulle scelte, 🔒 su quello che le regole bloccano, il tocco toglie ──
def bottoni(kb):
    return [b.text for riga in kb.inline_keyboard for b in riga]
ev_a = [(x["tipo"], x["rif"]) for x in SC.bozza(A)["eventi"]]
ok(ev_a == [("giocatore", g_b2), ("giocatore", g_c), ("giocatore", g_b)], f"schedina di Alfa: A Beta Due, B Gamma, C Beta {ev_a}")
t, kb = SC.testo_partite(A)
bb = bottoni(kb)
ok(bb[0].startswith("🔒 1 ") and bb[1].startswith("🔒 2 "), f"la propria partita col lucchetto {bb[:2]}")
ok(bb[2].startswith("🔒 ") and bb[3].startswith("🔒 "), f"la partita di Gamma (già in schedina) col lucchetto {bb[2:4]}")
ok(not bb[4].startswith(("🔒", "✅")) and bb[-2] == "🎟 Schedina · 3 eventi · 6,03", f"le altre libere, il riepilogo {bb[4:]}")
t, kb = SC.testo_giocatori(A, 0)
bb = bottoni(kb)
ok(bb[0] == "📍 mar 15/12", f"v8.15.0: la notte sempre in cima, 📍 quella della pagina {bb[0]}")
ok(bb[1] == "🔒 1 Over 1,82" and bb[2] == "🔒 1 Under 1,82", f"il proprio giocatore col lucchetto {bb[1:3]}")
ok(bb[3] == "✅ C · 2 Over 1,82" and bb[4] == "2 Under 1,82", f"Beta: over con la lettera C, under libero {bb[3:5]}")
ok(bb[5].startswith("✅ A · 3 Over"), f"Beta Due con la A {bb[5:7]}")
ok("<b>2.</b> Gioc Beta (Beta) · linea <b>40,5</b>" in t and "📅 <b>notte di mar 15/12</b>" in t,
   f"v8.15.0: i nomi numerati nel testo, la notte in evidenza {t!r}")
ok("🔒" not in t and "tuo giocatore" not in t, "il motivo non nel testo (solo nell'avviso al tocco)")
t, kb = SC.testo_giocatori(A, 1)
bb = bottoni(kb)
ok(bb[1].startswith("✅ B · 1 Over") and not bb[3].startswith(("🔒", "✅")) and bb[5].startswith("🔒 3 Over"),
   f"Gamma con la B, Gamma Due libero, Delta (stessa partita NBA di Gamma) col lucchetto {bb[:7]}")
ok("fs:add:g:" in kb.inline_keyboard[1][0].callback_data and kb.inline_keyboard[1][0].callback_data.endswith(":1"),
   "il bottone si ricorda la pagina")
err, fatto = SC.tocca(A, "giocatore", g_d, "over")
ok(err and "partita NBA" in err, f"tocco sul lucchetto: il motivo {err}")
ok(SC.tocca(A, "giocatore", g_b, "over") == (None, "tolto") and len(SC.bozza(A)["eventi"]) == 2, "ritocco sulla ✅: esce")
ok(SC.tocca(A, "giocatore", g_b, "under") == (None, "messo") and SC.bozza(A)["eventi"][-1]["scelta"] == "under", "tocco: rientra")
t, kb = SC.testo_schedina(A)
bb = bottoni(kb)
ok("<b>A</b> · Gioc Beta Due (" in t and "over 40,5 FP la notte del mar 15/12" in t and "<b>C</b> · Gioc Beta (" in t and "3 eventi" in t,
   f"la schedina a lettere {t[:200]!r}")
ok(bb[:3] == ["🗑 Togli A", "🗑 Togli B", "🗑 Togli C"] and "✅ 20" in bb and "💰 10" in bb and "✅ Gioca 20 → 120,60" in bb,
   f"bottoni: togli con la lettera, puntata scelta, gioca con la vincita {bb}")
ok(SC.descr(SC.mercato("partita", p34), "partita", "trasferta").startswith("vince ") and
   SC.descr2(SC.mercato("partita", p34), "partita", "casa")[1].startswith("vince "), "descrizione della partita senza ripetere la squadra")
class _Q:                                                  # un tocco vero sul bottone: il messaggio si ridisegna
    def __init__(self, data):
        self.data, self.from_user, self.risposte, self.testi = data, types.SimpleNamespace(id=A), [], []
    async def answer(self, testo=None, show_alert=False):
        self.risposte.append((testo, show_alert))
    async def edit_message_text(self, t, parse_mode=None, reply_markup=None):
        self.testi.append((t, reply_markup))
q = _Q(f"fs:add:g:{g_c2}:o:1")
asyncio.run(SC.cb_schedine(types.SimpleNamespace(callback_query=q), None))
ok(q.testi and any(b.startswith("✅ D · 2 Over") for b in bottoni(q.testi[0][1])), f"tocco: la pagina 2 ridisegnata con la D {q.risposte}")
class _QG(_Q):                                            # lo stesso tocco nel gruppo
    def __init__(self, data):
        super().__init__(data)
        self.message = types.SimpleNamespace(chat=types.SimpleNamespace(type="supergroup"))
    async def answer(self, testo=None, show_alert=False, url=None):
        self.risposte.append((testo, show_alert, url))
q = _QG("fs:home")
asyncio.run(SC.cb_schedine(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=types.SimpleNamespace(username="QFBot"))))
ok(not q.testi and q.risposte == [(None, False, "https://t.me/QFBot?start=fs")], f"nel gruppo: il messaggio resta, si apre il privato {q.risposte}")
q = _Q(f"fs:add:g:{g_d}:o:1")
asyncio.run(SC.cb_schedine(types.SimpleNamespace(callback_query=q), None))
ok(not q.testi and q.risposte and q.risposte[0][1] and q.risposte[0][0].startswith("🔒 "), f"tocco sul lucchetto: solo l'avviso {q.risposte}")
SC._movimento(A, "ricarica", 300, nota="prova")                 # v8.14.0: puntata massima col saldo alto
ok(SC.max_puntata(A) == 100 and SC.imposta_puntata(A, 100) is None and SC.imposta_puntata(A, 101) == "la puntata va da 1 a 100"
   and "✅ 100" in bottoni(SC.testo_schedina(A)[1]),
   f"saldo 400: si punta fino a 100 (il 25%), col bottone del massimo ({SC.max_puntata(A)})")
SC._movimento(A, "ricarica", -300, nota="prova"); SC.imposta_puntata(A, 20)
ok(SC.max_puntata(A) == 50, "saldo 100: il massimo resta 50")
SC.svuota(A)
for gid_ in (p56,):
    SC.aggiungi(C, "partita", gid_, "casa")
ev = [{"tipo": "partita", "rif": p56, "scelta": "casa"}] * 9
ok("al massimo 8 eventi" in (SC.controlla(ev, {"team_id": "team09"}) or ""), "al massimo 8 eventi")

# ── giocare ──
SC.svuota(B_)
SC.aggiungi(B_, "partita", p34, "casa"); SC.aggiungi(B_, "partita", p56, "casa")
SC.imposta_puntata(B_, 20)
db.q("UPDATE lega_quote SET q_casa = 1.80 WHERE id = %s", (p34,))
r = SC.gioca(B_)
ok(not r["ok"] and r.get("cambiate") and r["cambiate"][0][1:] == (1.90, 1.80), f"quote cambiate: si mostrano {r}")
r = SC.gioca(B_)
ok(r["ok"] and r["quota"] == round(1.80 * 1.36, 2) and SC.saldo(B_) == 80, f"giocata alla quota nuova, saldo 100 → 80 {r}")
sid_b = r["id"]
SC.svuota(C); SC.aggiungi(C, "partita", p12, "trasferta"); SC.imposta_puntata(C, 50)
r = SC.gioca(C); sid_c = r["id"]
SC.aggiungi(C, "partita", p56, "trasferta"); SC.imposta_puntata(C, 50)
r = SC.gioca(C)
ok(r["ok"] and SC.saldo(C) == 0, "Gamma punta tutto: saldo 0")
sid_c2 = r["id"]
SC.aggiungi(C, "partita", p56, "casa"); SC.imposta_puntata(C, 5)
ok(SC.gioca(C)["motivo"].startswith("saldo insufficiente"), "senza saldo non si gioca")
SC.svuota(C)
ok(SC.annulla(C, sid_c2) is None and SC.saldo(C) == 50, "annullata subito: puntata restituita")
db.q("UPDATE giochi_fs_schedine SET creata = creata - interval '6 minutes' WHERE id = %s", (sid_c,))
ok("primi 5 minuti" in (SC.annulla(C, sid_c) or ""), "dopo 5 minuti non si annulla")
SC.aggiungi(A, "giocatore", g_b, "under"); SC.aggiungi(A, "giocatore", g_c, "over"); SC.imposta_puntata(A, 10)
sid_a = SC.gioca(A)["id"]
db.q("INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato) VALUES ('fsx', %s, 2, %s, %s, 'AAA', 'BBB', 'STATUS_IN_PROGRESS')",
     (S, datetime.now(timezone.utc).date(), datetime.now(timezone.utc) - timedelta(hours=1)))
ok(SC.aperto()[0] is False and SC.aggiungi(B_, "partita", p56, "trasferta") and SC.annulla(A, sid_a),
   "partita NBA in corso: niente aggiunte, niente annulli")
db.q("DELETE FROM nba_partite WHERE espn_id = 'fsx'")
# v8.21.0: si gioca fino alla prima palla a due della giornata (lega_quote_stato «chiude», scritto da loucabot)
_dopo = (datetime.now(timezone.utc) + timedelta(hours=5)).isoformat()
db.q("""INSERT INTO lega_quote_stato (chiave, valore, aggiornato) VALUES ('chiude', %s, NOW())
        ON CONFLICT (chiave) DO UPDATE SET valore = EXCLUDED.valore""", (_dopo,))
ok(SC.aperto()[0] and SC.testo_chiusura().startswith("⏳ Si gioca fino a <b>") and "⏳ Si gioca fino a" in SC.menu_testo(A)[0]
   and "⏳" in SC.testo_partite(A)[0], "prima della giornata: aperto, e ovunque fino a quando")
db.q("UPDATE lega_quote_stato SET valore = %s WHERE chiave = 'chiude'", ((datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),))
ok(SC.aperto() == (False, "la giornata è iniziata: si riapre con la prossima, dopo la convalida") and SC.testo_chiusura() is None
   and SC.aggiungi(B_, "partita", p56, "trasferta") and SC.annulla(A, sid_a), "dalla prima palla a due: chiuso, niente live, niente annulli")
_b = types.SimpleNamespace(m=[], foto=[])
async def _no(*a, **k): _b.m.append(1)
_b.send_message = _b.send_photo = _b.send_document = _b.edit_message_media = _b.edit_message_text = _no
asyncio.run(SC.pubblica_quote(_b))
ok(not _b.m, "a giornata iniziata niente nel gruppo")
db.q("DELETE FROM lega_quote_stato WHERE chiave = 'chiude'")

# ── pagamenti ──
ok(SC.paga() == [], "niente deciso: niente pagato")
db.q("UPDATE lega_quote SET esito = 'trasferta', esito_versione = 1 WHERE id = %s", (p34,))      # B: 3-4 casa → persa
pag = SC.paga()
ok([(x["id"], x["dopo"]) for x in pag] == [(sid_b, "persa")], f"persa appena un evento è perso (l'altro ancora da giocare) {pag}")
db.q("UPDATE lega_quote_giocatori SET esito = 'rimborso', esito_versione = 1 WHERE id = %s", (g_b,))
db.q("UPDATE lega_quote_giocatori SET esito = 'over', esito_versione = 1 WHERE id = %s", (g_c,))
pag = SC.paga()
x = next(x for x in pag if x["id"] == sid_a)
ok(x["dopo"] == "vinta" and x["vincita"] == 18.2 and x["annuncio"] and SC.saldo(A) == 100 - 10 + 18.2,
   f"un rimborso vale 1: 10 × 1,82 = 18,20, annunciata (2 eventi) {x}")
db.q("UPDATE lega_quote_giocatori SET esito = 'under', esito_versione = 2 WHERE id = %s", (g_c,))   # tabellino corretto
pag = SC.paga()
x = next(x for x in pag if x["id"] == sid_a)
ok(x["dopo"] == "persa" and x["diff"] == -18.2 and SC.saldo(A) == 90 and not x["annuncio"], f"correzione dopo: −18,20 dal saldo {x}")
db.q("UPDATE lega_quote SET esito = 'trasferta', esito_versione = 1 WHERE id = %s", (p12,))      # C: 1-2 trasferta → vinta (1 evento)
pag = SC.paga()
x = next(x for x in pag if x["id"] == sid_c)
ok(x["dopo"] == "vinta" and x["vincita"] == 119.0 and not x["annuncio"], "vinta la singola: 50 × 2,38, niente annuncio (1 evento)")
db.q("UPDATE lega_quote SET esito = 'casa', esito_versione = 2 WHERE id = %s", (p12,))           # giornata ricalcolata
SC.paga()
ok(SC.saldo(C) == 50 and db.q("SELECT stato FROM giochi_fs_schedine WHERE id = %s", (sid_c,), one=True)["stato"] == "persa",
   "ricalcolo che cambia chi vince: vincita tolta (Gamma di nuovo a 50)")
SC.aggiungi(B_, "giocatore", g_c2, "over"); SC.imposta_puntata(B_, 10)
sid_r = SC.gioca(B_)["id"]
db.q("UPDATE lega_quote_giocatori SET esito = 'rimborso', esito_versione = 1 WHERE id = %s", (g_c2,))
SC.paga()
ok(db.q("SELECT stato, vincita FROM giochi_fs_schedine WHERE id = %s", (sid_r,), one=True)["stato"] == "rimborsata"
   and SC.saldo(B_) == 80, "tutto rimborsato: puntata restituita")

# ── classifica e banco ──
cl = {x["uid"]: x for x in SC.classifica(S)}
ok(cl[A]["guadagno"] == -10 and cl[B_]["guadagno"] == -20 and cl[C]["guadagno"] == -50, f"classifica sul guadagno, ricariche escluse {cl}")
bn = SC.banco(S)
ok(bn["multiple"]["puntato"] == 30 and bn["multiple"]["pagato"] == 0 and bn["singole partite"]["puntato"] == 50
   and bn["singoli giocatori"]["pagato"] == 10, f"il banco per mercato {bn}")
t, _ = SC.testo_banco()
ok("singole partite" in t and "banco" in t, "/banco_schedine")
t, _ = SC.testo_mie(A)
ok(f"#{sid_a}" in t and "❌" in t, "le mie schedine")
_t, kb = SC.testo_mie(A)
ok(f"🖼 #{sid_a}" in bottoni(kb), "Le mie: un bottone per rivedere la grafica")
d = SC.dati_grafica(sid_a)
ok(d["stato"] == "persa" and [x["lettera"] for x in d["eventi"]] == ["A", "B"] and d["eventi"][1]["esito"] == "perso"
   and d["etichetta_vincita"] == "ha preso" and d["eventi"][0]["esito"] == "rimborso", f"v8.15.0: i dati della grafica {d}")
png = SC.immagine(sid_a)
ok(png and png[:4] == b"\x89PNG" and len(png) > 20000, f"la grafica in Typst: un PNG ({len(png or b'')} byte)")
open(os.path.join(os.environ.get("TMPDIR", "/tmp"), "fantaschedina_prova.png"), "wb").write(png)
t, _ = SC.testo_classifica()
ok("1. Alfa" in t and "-10,00" in t, "il testo della classifica\n" + t)

# ── nel gruppo ──
class Bot:
    def __init__(s): s.m, s.d, s.mod, s.foto = [], [], [], []
    async def send_message(s, chat_id, text, **k):
        s.m.append((chat_id, text)); return types.SimpleNamespace(message_id=len(s.m))
    async def edit_message_text(s, chat_id, message_id, text, **k):
        s.mod.append((chat_id, message_id, text))
    async def send_document(s, chat_id, document, caption=None, **k):
        s.d.append((chat_id, document.name, document.getvalue().decode())); return types.SimpleNamespace(message_id=99)
    async def edit_message_media(s, chat_id, message_id, media, **k):
        s.mod.append((chat_id, message_id, media.caption))
    async def send_photo(s, chat_id, photo, caption=None, **k):
        s.foto.append((chat_id, photo.name, caption, photo.getvalue()[:4])); return types.SimpleNamespace(message_id=98)
bot = Bot()
asyncio.run(SC.pubblica_quote(bot))
ok(not bot.m and len(bot.foto) == 1 and bot.foto[0][0] == -777 and "giornata 9" in bot.foto[0][2] and bot.foto[0][3] == b"\x89PNG",
   f"v8.17.0: le quote delle partite nel gruppo come immagine {bot.m} {[x[:3] for x in bot.foto]}")
import grafiche
dq = grafiche.quote_partite()
ok(dq["partite"][0]["q1"] == "1,59" and dq["partite"][0]["fav"] == "1", f"i dati delle quote {dq['partite'][0]}")
ok(len(bot.d) == 1 and "| Gioc Beta |" in bot.d[0][2] and bot.d[0][1].endswith("2026-12-15.md"), "il .md dei giocatori della notte")
asyncio.run(SC.pubblica_quote(bot))
ok(len(bot.foto) == 1 and len(bot.mod) == 0 and len(bot.d) == 1, "la seconda volta, quote uguali: niente di nuovo, niente .md doppio")
_ora_vera = SC._ora_roma
SC._ora_roma = lambda: datetime(2026, 12, 15, 12, 0, tzinfo=SC.ROMA)       # la finestra 9–23, a qualunque ora girino le prove
db.q("UPDATE lega_quote SET q_casa = 1.62 WHERE id = %s", (p12,))
asyncio.run(SC.job_aggiorna_quote(types.SimpleNamespace(bot=bot)))
ok(len(bot.foto) == 1 and len(bot.mod) == 1, "quote cambiate: ogni ora la stessa immagine sostituita (editMessageMedia)")
asyncio.run(SC.job_aggiorna_quote(types.SimpleNamespace(bot=bot)))
ok(len(bot.mod) == 1, "e non di nuovo se non cambiano")
db.q("UPDATE lega_quote SET q_casa = 1.66 WHERE id = %s", (p12,))
SC._ora_roma = lambda: datetime(2026, 12, 15, 23, 30, tzinfo=SC.ROMA)
asyncio.run(SC.job_aggiorna_quote(types.SimpleNamespace(bot=bot)))
ok(len(bot.mod) == 1, "dopo le 23 il job non tocca il gruppo, anche se le quote cambiano")
SC._ora_roma = _ora_vera
async def _rotta(*a_, **k_): raise RuntimeError("message can't be edited")
_vera = bot.edit_message_media
bot.edit_message_media = _rotta
db.q("UPDATE lega_quote SET q_casa = 1.70 WHERE id = %s", (p12,))
_prima = (len(bot.foto), len(bot.m), len(bot.d))
asyncio.run(SC.pubblica_quote(bot))
ok((len(bot.foto), len(bot.m), len(bot.d)) == _prima, "v8.22.1: se la modifica non riesce, nel gruppo niente messaggio nuovo né file di nuovo")
bot.edit_message_media = _vera
db.q("UPDATE lega_quote SET q_casa = 1.59 WHERE id = %s", (p12,))
for d_, n_ in ((grafiche.classifica_schedine(), "classifica"), (grafiche.banco(), "banco"), (dq, "quote")):
    png_ = grafiche.compila("grafiche.typ", d_)
    ok(png_[:4] == b"\x89PNG" and len(png_) > 15000, f"la grafica {n_} ({len(png_)} byte)")
    open(os.path.join("/tmp", f"g_{n_}.png"), "wb").write(png_)
ctx = types.SimpleNamespace(bot=Bot())
SC.aggiungi(B_, "partita", p56, "casa"); SC.aggiungi(B_, "giocatore", g_a, "over"); SC.imposta_puntata(B_, 10)
sid_v = SC.gioca(B_)["id"]
db.q("UPDATE lega_quote SET esito = 'casa', esito_versione = 1 WHERE id = %s", (p56,))
db.q("UPDATE lega_quote_giocatori SET esito = 'over', esito_versione = 1 WHERE id = %s", (g_a,))
asyncio.run(SC.job_paga(ctx))
ok(any(c == B_ and "vinta" in (d or "") and n_.startswith("fantaschedina_") for c, n_, d, png in ctx.bot.foto),
   f"v8.18.0: chi vince lo sa in privato, col biglietto {[x[:3] for x in ctx.bot.foto]}")
gg_ = SC.giornate_da_riassumere(S)
rie = [x for x in ctx.bot.foto if x[0] == -777 and x[1].startswith("riepilogo_")]
ok(len(rie) == 1 and "giornata 9" in rie[0][2] and not any(x[0] == -777 and x[1].startswith("fantaschedina_") for x in ctx.bot.foto)
   and gg_ == [], f"nel gruppo un riepilogo solo per la giornata, niente biglietti singoli {[x[:3] for x in ctx.bot.foto]} {gg_}")
d_ = grafiche.riepilogo_schedine(S, 9)
ok(d_["vincenti"] and d_["vincenti"][0]["id"] == sid_v and d_["top"][0]["etichetta"] == "la vincita più grossa",
   f"i dati del riepilogo {d_['vincenti']} {d_['giocate']} {d_['banco']}")
png_ = grafiche.compila("grafiche.typ", d_)
ok(png_[:4] == b"\x89PNG", "la grafica del riepilogo")
open("/tmp/g_riepilogo.png", "wb").write(png_)
asyncio.run(SC.job_paga(ctx))
ok(len([x for x in ctx.bot.foto if x[0] == -777 and x[1].startswith("riepilogo_")]) == 1, "il riepilogo una volta sola")

# ── le prove del mese di loucabot leggono il banco ──
r = subprocess.run([_sys.executable, "-c", "import db, controlli_mensili as CM; from datetime import date; db.init_db(); "
                    "print('\\n'.join(CM.banco(__import__('config').stagione(), date(2026, 1, 1), date(2030, 1, 1))))"],
                   cwd=os.path.join(ROOT, "fantabasket-loucabot"), env={**os.environ, "PYTHONPATH": ".:.."}, capture_output=True, text=True)
ok(r.returncode == 0 and "multiple" in r.stdout and "totale" in r.stdout, "prove del mese: il banco dalle tabelle di QF Games\n" + r.stdout + r.stderr[-300:])
for t in ("giochi_fs_eventi", "giochi_fs_schedine", "giochi_fs_movimenti", "giochi_fs_bozze", "giochi_fs_messaggi",
          "lega_quote", "lega_quote_giocatori"):
    db.q(f"DELETE FROM {t}")
fase("offseason-fa", None)
