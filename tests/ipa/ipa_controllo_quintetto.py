import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v7.43.0 (Luca, 29/11; mockup approvato): /controllo_quintetto, il controllo delle formazioni a carosello. Confermo
segna e va alla prossima, Salta la rimanda, Modifico cambia la formazione congelata (solo quella giornata) e «Fatto» la
segna; le «solo bot» non ci sono; la giornata di default è l'ultima chiusa non convalidata."""
import asyncio, importlib.util, os, types
from datetime import datetime, timedelta, timezone
import config, db
import controllo_quintetto as CQ
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
spec = importlib.util.spec_from_file_location("louca_db", os.path.join(ROOT, "fantabasket-loucabot", "db.py"))
ldb = importlib.util.module_from_spec(spec); spec.loader.exec_module(ldb); ldb.init_db()
db.init_db()
db.q("TRUNCATE ipa_formazioni, ipa_stato_giornata, ipa_controlli, ipa_conferme, ipa_panchine, lega_giornate")
db.q("DELETE FROM ipa_solo_bot")
db.q("DELETE FROM lega_risultati")
S = config.stagione()
ora = datetime.now(timezone.utc)
for n, giorni in ((1, 20), (2, 10), (3, -5)):
    d = (ora - timedelta(days=giorni)).date()
    db.q("INSERT INTO lega_giornate (stagione, numero, dal, al, prima_partita) VALUES (%s, %s, %s, %s, %s)",
         (S, n, d, d + timedelta(days=2), ora - timedelta(days=giorni)))
for n in (1, 2):
    db.stato_giornata(S, n); db.segna_stato(S, n, "chiusa")
db.q("INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta, vince, convalidato) "
     "VALUES (%s, 1, 'team01', 'team02', 1, 0, 'casa', NOW())", (S,))
squadre = [t["id"] for t in config.squadre()]
gid = {}
for t in squadre:
    for r in db.RUOLI:
        nome = f"CQ {t} {r}"
        gid[(t, r)] = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES (%s, %s, %s) RETURNING id",
                           (nome, nome, nome.lower()), one=True)["id"]
        db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) VALUES (%s, %s, 5, 2, %s, 'normale', TRUE)",
             (gid[(t, r)], t, S))
        db.q("INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_a, stagione, tipo) VALUES (%s, %s, %s, %s, 'iniziale')", (gid[(t, r)], t, r, S))
    db.salva_formazione(S, 2, t, {r: gid[(t, r)] for r in db.RUOLI})
altro_pg = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES ('CQ Riserva', 'CQ Riserva', 'cq riserva') RETURNING id", one=True)["id"]
db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) VALUES (%s, %s, 5, 2, %s, 'normale', TRUE)", (altro_pg, squadre[0], S))
db.q("INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_a, stagione, tipo) VALUES (%s, %s, 'PG', %s, 'iniziale')", (altro_pg, squadre[0], S))
sb = db.q("INSERT INTO ipa_solo_bot (team_id, dal) VALUES (%s, NOW() - INTERVAL '400 days') RETURNING id", (squadre[-1],), one=True)["id"]

ok(CQ.giornata_default(S)["numero"] == 2, "giornata di default: l'ultima chiusa non convalidata (la 1 è convalidata, la 3 non è chiusa)")
log = []
class Bot:
    async def send_message(self, chat_id=None, text="", **k): log.append(text)
import comune; comune.log = lambda bot, t: asyncio.sleep(0, log.append(t))
import avvisi_gm
avvisati = []
async def _avv(bot, team_id, user, cosa, dettaglio=""): avvisati.append((team_id, dettaglio)); return 1
avvisi_gm.avvisa = _avv
ADM = types.SimpleNamespace(id=900, first_name="Adm", full_name="Adm", username="adm")
class Q:
    def __init__(s, data): s.data, s.t, s.kb, s.risposte = data, None, None, []
    async def answer(s, t=None, show_alert=False): s.risposte.append(t)
    async def edit_message_text(s, t, **k): s.t, s.kb = t, k.get("reply_markup")
def premi(data, uid=900):
    q = Q(data)
    u = types.SimpleNamespace(callback_query=q, effective_user=types.SimpleNamespace(**{**vars(ADM), "id": uid}))
    asyncio.run(CQ.cb_controllo_quintetto(u, types.SimpleNamespace(bot=Bot(), args=[])))
    return q
def bottoni(kb): return [b.callback_data for r in kb.inline_keyboard for b in r] if kb else []
class M:
    def __init__(s): s.r = []
    async def reply_text(s, t, **k): s.r.append((t, k.get("reply_markup")))
def comando(args=(), uid=900):
    m = M()
    asyncio.run(CQ.cmd_controllo_quintetto(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid, first_name="X")),
                                           types.SimpleNamespace(bot=Bot(), args=list(args))))
    return m.r
r = comando()
ok(r and "Controllo quintetti · G2" in r[0][0] and config.nome(squadre[0]) in r[0][0] and f"cq:ok:2:{squadre[0]}" in bottoni(r[0][1])
   and f"CQ {squadre[0]} PG" in r[0][0] and "0/" + str(len(squadre) - 1) in r[0][0], f"il comando: la prima squadra da fare, la formazione e i bottoni ({r[0][0][:300] if r else r})")
ok("Solo admin" in comando(uid=101)[0][0], "solo admin")
ok("già convalidata" in comando(["1"])[0][0] and "non è ancora chiusa" in comando(["G3"])[0][0], "una convalidata o non chiusa: no")
q = premi(f"cq:ok:2:{squadre[0]}")
ok(squadre[0] in db.controlli(S, 2) and config.nome(squadre[1]) in q.t and "1/" in q.t, "✅ Confermo: controllata e la prossima")
q = premi(f"cq:sk:2:{squadre[1]}")
ok(config.nome(squadre[2]) in q.t and squadre[1] not in db.controlli(S, 2), "⏭ Salta: la prossima, questa resta da fare")
q = premi(f"cq:m:2:{squadre[2]}")
ok("solo questa giornata" in q.t and f"cq:r:2:{squadre[2]}:PG" in bottoni(q.kb), "✏️ Modifico: l'editor coi ruoli")
q = premi(f"cq:r:2:{squadre[0]}:PG")
ok(f"cq:s:2:{squadre[0]}:PG:{altro_pg}" in bottoni(q.kb) and f"cq:s:2:{squadre[0]}:PG:{gid[(squadre[0], 'SG')]}" not in bottoni(q.kb),
   "scelta del giocatore: solo quelli del ruolo")
q = premi(f"cq:s:2:{squadre[0]}:PG:{gid[(squadre[0], 'SG')]}")
ok("Non è un giocatore di quel ruolo" in (q.risposte[-1] or ""), "un giocatore di un altro ruolo: no")
q = premi(f"cq:s:2:{squadre[0]}:PG:{altro_pg}")
ok(db.formazione(S, 2, squadre[0])["PG"] == altro_pg and "CQ Riserva" in q.t and avvisati and avvisati[-1][0] == squadre[0]
   and db.formazione(S, 2, squadre[0])["SG"] == gid[(squadre[0], "SG")], "cambio: solo quel ruolo della formazione G2, il GM lo sa")
ok(not db.q("SELECT 1 FROM ipa_quintetto WHERE team_id = %s AND giocatore_id = %s", (squadre[0], altro_pg), one=True),
   "il quintetto di oggi non cambia")
q = premi(f"cq:r:2:{squadre[0]}:PF")
ok(f"cq:s:2:{squadre[0]}:PF:0" in bottoni(q.kb), "v7.47.3: nella scelta c'è «🚫 Vuoto (0 punti)»")
q = premi(f"cq:s:2:{squadre[0]}:PF:0")
_f0 = db.formazione(S, 2, squadre[0])
ok(_f0["PF"] is None and _f0["PG"] == altro_pg and "PF</code> — vuoto" in q.t and avvisati[-1][0] == squadre[0]
   and "vuoto (0 punti)" in avvisati[-1][-1], f"ruolo vuoto: solo la PF della G2, il GM lo sa ({avvisati[-1]})")
db.salva_formazione(S, 2, squadre[0], {**_f0, "PF": gid[(squadre[0], "PF")]})
q = premi(f"cq:fine:2:{squadre[2]}")
ok(squadre[2] in db.controlli(S, 2) and config.nome(squadre[1]) in q.t, "✅ Fatto: controllata e avanti (torna quella saltata)")
q = premi(f"cq:ok:2:{squadre[1]}")
ok(q.t and "tutte le squadre sono controllate" in q.t and not q.kb, f"finite (la «solo bot» non c'è): il messaggio di fine ({q.t[:120]})")
ok("tutte le squadre sono controllate" in comando()[0][0], "il comando con tutto fatto")
# v9.4.7: l'azione della mini app (controllo veloce su Yahoo) vede lo stesso giro
import dashboard_azioni as DA
cy = DA.controllo_yahoo({"numero": 2}, {})
ok(cy["giornata"] == 2 and cy["squadre"] and all(t["controllata"] for t in cy["squadre"]) and cy["ruoli"] == list(CQ.RUOLI)
   and all(set(t["formazione"]) == set(CQ.RUOLI) and set(t["roster"]) == set(CQ.RUOLI) for t in cy["squadre"])
   and not any(t["id"] == squadre[-1] for t in cy["squadre"]), "azione controllo.yahoo: le squadre del giro (non la «solo bot»), formazione e roster per ruolo, già controllate")
import json; json.dumps(cy)
db.q("INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta, vince, convalidato) "
     "VALUES (%s, 2, 'team01', 'team02', 1, 0, 'casa', NOW())", (S,))
ok("già convalidata" in (premi(f"cq:ok:2:{squadre[0]}").risposte[-1] or ""), "a giornata convalidata i bottoni non fanno più niente")
ok(premi("cq:x").t.startswith("Controllo quintetti chiuso"), "✖️ Chiudi")
# pulizia
db.q("DELETE FROM ipa_solo_bot WHERE id = %s", (sb,))
ids = list(gid.values()) + [altro_pg]
db.q("DELETE FROM cambi_ruolo WHERE giocatore_id = ANY(%s)", (ids,)); db.q("DELETE FROM contratti WHERE giocatore_id = ANY(%s)", (ids,))
db.q("TRUNCATE ipa_formazioni, ipa_stato_giornata, ipa_controlli, lega_giornate"); db.q("DELETE FROM lega_risultati")
db.q("DELETE FROM giocatori WHERE id = ANY(%s)", (ids,))
