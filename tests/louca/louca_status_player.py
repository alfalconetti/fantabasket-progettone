import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""/status_player GIOCATORE (v9.4.7): la cronologia dell'injury status degli ultimi 7 giorni, un rigo per ogni aggiornamento."""
import asyncio, types
from datetime import datetime, timedelta, timezone
import db, status as ST
from shared import status_giocatore as SG
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
db.q("TRUNCATE nba_infortuni")
db.q("DELETE FROM contratti WHERE giocatore_id IN (SELECT id FROM giocatori WHERE nome_bref LIKE 'Stp %%')")
db.q("DELETE FROM giocatori WHERE nome_bref LIKE 'Stp %%'")
gid = {}
for i, espn in ((1, "p1"), (2, "p2"), (3, None)):
    gid[i] = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
                  (f"Stp {i}", f"Stp Giocatore{i}", f"stp giocatore{i}", espn), one=True)["id"]
db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) "
     "VALUES (%s, 'team01', 5, 2, '2026', 'normale', TRUE)", (gid[1],))
ora = datetime.now(timezone.utc).replace(microsecond=0)
riemp = [("x%d" % k, "Out") for k in range(10)]           # altri giocatori: snapshot completi
def snap(giorni_fa, voci, riempi=True):
    p = ora - timedelta(days=giorni_fa)
    for a, st, det, rien in voci + ([(a, s, None, None) for a, s in riemp] if riempi else []):
        db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, squadra, stato, dettaglio, preso, rientro) VALUES (%s,%s,%s,'MEM',%s,%s,%s,%s)",
             ((p - timedelta(hours=5)).date(), a, a, st, det, p, rien))
snap(10, [("p1", "Out", "Vecchio", None)])                  # fuori dalla settimana
snap(9, [])                                                 # esce (fuori dalla settimana)
snap(6, [("p1", "Day-To-Day", "Calf soreness", None)])      # entra
snap(5, [("p1", "Day-To-Day", "Calf soreness", None)])      # uguale: niente rigo
snap(4.5, [], riempi=False)                                 # snapshot incompleto (nessuno): non conta
snap(4, [("p1", "Questionable", "Calf soreness", None)])    # cambia stato
snap(3, [("p1", "Questionable", "Calf strain, MRI", None)]) # cambia solo il dettaglio
snap(2, [("p1", "Out", "Calf strain", (ora + timedelta(days=5)).date())])   # stato e rientro
snap(1, [("p1", "Out", "Calf strain", (ora + timedelta(days=5)).date()), ("p2", "Probable", None, None)])
snap(0.5, [("p1", "Out", "Calf strain", (ora + timedelta(days=5)).date())])  # p2 esce
d = SG.dati(gid[1])
tipi = [c["tipo"] for c in d["cambi"]]
ok(tipi == ["stato", "nota", "stato", "entra"], f"un rigo per ogni aggiornamento, dal più recente, senza quelli fuori dalla settimana né lo snapshot incompleto ({tipi})")
ok(d["ora"]["stato"] == "Out" and d["ora"]["rientro"] and d["squadra"] and d["squadra_nba"] == "MEM", "adesso: Out col rientro, squadra NBA e del fantabasket")
ok(d["cambi"][0]["da"] == "Questionable" and d["cambi"][0]["rientro"], "il cambio Questionable → Out col rientro")
t = SG.testo(gid[1])
ok("Questionable → <b>Out</b>" in t and "entra nella lista: <b>Day-To-Day</b>" in t and "Calf strain, MRI" in t and "aggiornato" in t, "il testo")
d2 = SG.dati(gid[2])
ok([c["tipo"] for c in d2["cambi"]] == ["esce", "entra"] and d2["ora"] is None and d2["squadra"] is None, "free agent: entra ed esce, adesso disponibile")
ok("disponibile" in SG.testo(gid[2]), "disponibile nel testo")
ok("Non abbinato a ESPN" in SG.testo(gid[3]), "senza ESPN: status sconosciuto")
a = SG.azione({"giocatore_id": gid[1]})
ok(a["ora"]["colore"] == "rosso" and a["cambi"][-1]["colore"] == "giallo" and isinstance(a["cambi"][0]["quando"], str), "azione per la mini app: JSON coi colori")
import json; json.dumps(a)
risp = []
class M:
    async def reply_text(s, x, **k): risp.append(x)
asyncio.run(SG.cmd_status_player(types.SimpleNamespace(effective_message=M(), effective_user=types.SimpleNamespace(id=101)),
                                 types.SimpleNamespace(args=["Stp", "Giocatore1"])))
ok(risp and "Status di Stp Giocatore1" in risp[-1], "/status_player NOME")
asyncio.run(SG.cmd_status_player(types.SimpleNamespace(effective_message=M(), effective_user=types.SimpleNamespace(id=101)),
                                 types.SimpleNamespace(args=[])))
ok("Uso:" in risp[-1], "senza argomenti: l'uso")
ok(any(getattr(h, "commands", None) == frozenset({"status_player"}) for h in ST.get_handlers()), "in loucabot c'è /status_player")
# v9.4.27: il dettaglio salvato nel formato nuovo («Knee — Sorber…») dopo quello vecchio («Knee Sorber…») non è un
# aggiornamento; il testo mostra il tipo in grassetto
db.q("TRUNCATE nba_infortuni")
snap(3, [("p1", "Out", "Ankle Not Specified Sorber had surgery", None)])
snap(2, [("p1", "Out", "Ankle — Sorber had surgery", None)])
snap(1, [("p1", "Out", "Ankle — Sorber had surgery, out a month", None)])
d = SG.dati(gid[1])
ok([c["tipo"] for c in d["cambi"]] == ["nota", "entra"], f"il cambio di formato non è un aggiornamento, il commento nuovo sì {[c['tipo'] for c in d['cambi']]}")
ok("<blockquote expandable><b>Ankle</b> · Sorber had surgery, out a month</blockquote>" in SG.testo(gid[1]), "nel testo il tipo in grassetto e il commento intero, espandibile")
_az = SG.azione({"giocatore_id": gid[1]})
ok(_az["ora"]["infortunio"] == "Ankle" and _az["ora"]["commento"] == "Sorber had surgery, out a month"
   and _az["cambi"][-1]["infortunio"] == "" and _az["cambi"][-1]["commento"].startswith("Ankle Not Specified Sorber"),
   f"v9.4.31: per la mini app tipo e commento separati (la voce vecchia senza il cognome nel commento resta intera) {_az['cambi'][-1]}")
ok(SG.testo(gid[1]).split("Adesso:")[1].split("\n\n")[0].count("Sorber had surgery, out a month") == 1, "v9.4.29: il commento anche sotto «Adesso»")
db.q("TRUNCATE nba_infortuni")
db.q("DELETE FROM contratti WHERE giocatore_id = ANY(%s)", (list(gid.values()),))
db.q("DELETE FROM giocatori WHERE id = ANY(%s)", (list(gid.values()),))
