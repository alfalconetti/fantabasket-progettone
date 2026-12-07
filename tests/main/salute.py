import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v7.43.0 (Luca, 29/11): il controllo di salute del database. Ogni controllo trova la sua stranezza, messa apposta;
il job di notte manda solo i 🔴 (niente se non ce ne sono), il lunedì tutto più la prova di ripristino del backup."""
import asyncio, json, os, sqlite3, tempfile, types
from datetime import datetime, timedelta, timezone
import database as db
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
import settings
from handlers import salute as SA
P = os.environ["GLOBALS_PATH"]
g = json.load(open(P)); g["fase"] = "regular-season-fa"; g["dev_id"] = 900; json.dump(g, open(P, "w"))
S = settings.stagione_corrente()
def voci(f): return [x["liv"] + " " + x["testo"] for x in f()]
def c(f, pezzo): return [x for x in voci(f) if pezzo in x]
nuovi = []
def gioc(nome):
    i = db._qval("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES (%s, %s, %s) RETURNING id", (nome, nome, nome.lower()))
    nuovi.append(i); return i
# Registro: un movimento senza la riga del registro, uno con
db._q("DELETE FROM registro_azioni WHERE giocatore_id IS NULL AND quando > NOW() - INTERVAL '1 hour'")
a, b = gioc("Salute Senza"), gioc("Salute Con")
db._q("INSERT INTO transazioni (tipo, giocatore_id, team_id_da, team_id_a, stagione) VALUES ('cut', %s, 'team01', NULL, %s)", (a, S))
db._q("INSERT INTO transazioni (tipo, giocatore_id, team_id_da, team_id_a, stagione) VALUES ('cut', %s, 'team01', NULL, %s)", (b, S))
db._q("INSERT INTO registro_azioni (quando, bot, veste, azione, giocatore_id, squadre) VALUES (NOW(), 'main', 'gm', 'taglio', %s, ARRAY['team01'])", (b,))
bl = gioc("Salute Blocco")
db._q("INSERT INTO transazioni (tipo, giocatore_id, team_id_da, team_id_a, stagione) VALUES ('decadimento', %s, 'team02', NULL, %s)", (bl, S))
db._q("INSERT INTO registro_azioni (quando, bot, veste, azione, squadre) VALUES (NOW(), 'main', 'admin', 'free agent ritirato', ARRAY['team02'])")
r = voci(SA._c_movimenti_senza_registro)
ok(not any("Salute Blocco" in x for x in r), "registro: un'operazione in blocco dell'admin (una riga, solo le squadre) copre i suoi movimenti")
ok(any("Salute Senza" in x and x.startswith("🔴") for x in r) and not any("Salute Con" in x for x in r),
   f"registro: il movimento senza la riga del registro sì, quello con no ({r})")
# Contratti
cc = gioc("Salute Contratto")
db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) VALUES (%s, 'teamXX', 0, 5, %s, 'normale', TRUE)",
      (cc, str(int(S) + 1)))
d10 = gioc("Salute Diecigiorni")
db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo, scadenza_10day) "
      "VALUES (%s, 'team02', 0, 1, %s, '10day', TRUE, NOW() - INTERVAL '1 day')", (d10, S))
r = voci(SA._c_contratti)
ok(c(SA._c_contratti, "«teamXX», che non è una squadra") and c(SA._c_contratti, "contratto di 5 anni (si va da 1 a 3)")
   and c(SA._c_contratti, "Salute Contratto (teamXX): contratto da 0M") and c(SA._c_contratti, "che non è ancora cominciata")
   and c(SA._c_contratti, "10-day scaduto") and not c(SA._c_contratti, "Salute Diecigiorni (team02): contratto da"),
   f"contratti: squadra inesistente, anni, importo, stagione futura, 10-day scaduto ({r})")
# v7.44.1: un 10-day con la scadenza dentro una giornata non ancora convalidata dura fino alla convalida: niente 🔴
if db._qval("SELECT to_regclass('public.lega_giornate') IS NOT NULL"):
    db._q("UPDATE contratti SET scadenza_10day = NOW() - INTERVAL '20 hours' WHERE giocatore_id = %s", (d10,))
    db._q("INSERT INTO lega_giornate (stagione, numero, dal, al, prima_partita) VALUES (%s, 98, CURRENT_DATE - 2, CURRENT_DATE + 1, NOW() - INTERVAL '2 days') "
          "ON CONFLICT DO NOTHING", (S,))
    ok(not c(SA._c_contratti, "Salute Diecigiorni") or not c(SA._c_contratti, "10-day scaduto"),
       f"10-day: in una giornata non convalidata dura fino alla convalida, come nel bot ({c(SA._c_contratti, '10-day')})")
    db._q("DELETE FROM lega_giornate WHERE stagione = %s AND numero = 98", (S,))
    ok(c(SA._c_contratti, "10-day scaduto"), "10-day: senza giornata aperta, scaduto è scaduto")
db._q("DELETE FROM contratti WHERE giocatore_id IN (%s, %s)", (cc, d10))
# v7.43.0a: il taglio 1x1 gratuito non ha rate (normale); quello normale senza rate sì
tg, tn = gioc("Salute Gratis"), gioc("Salute Normale")
for x, grat in ((tg, True), (tn, False)):
    cid = db._qval("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) "
                   "VALUES (%s, 'team01', 1, 1, %s, 'normale', FALSE) RETURNING id", (x, S))
    db._q("INSERT INTO transazioni (tipo, giocatore_id, team_id_da, stagione, contratto_id, gratuito) VALUES ('cut', %s, 'team01', %s, %s, %s)",
          (x, S, cid, grat))
ok(c(SA._c_contratti, "taglio di Salute Normale") and not c(SA._c_contratti, "taglio di Salute Gratis"), "tagli: il 1x1 gratuito senza rate va bene")
db._q("DELETE FROM transazioni WHERE giocatore_id IN (%s, %s)", (tg, tn)); db._q("DELETE FROM contratti WHERE giocatore_id IN (%s, %s)", (tg, tn))
ok(not c(SA._c_roster, "giocatori a roster (massimo"), "roster: gli slot come il resto del bot (db.slot_occupati: niente 10-day, niente DPE)")
# Ruoli: Saedro finita e non ripristinata
sr = gioc("Salute Saedro")
db._q("""INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_da, ruolo_a, stagione, tipo, scadenza, ruolo_ripristino)
         VALUES (%s, 'team01', 'PG', 'SG', %s, 'saedro', NOW() - INTERVAL '3 hours', 'PG')""", (sr, S))
ok(c(SA._c_ruoli, "Salute Saedro") and c(SA._c_ruoli, "doveva tornare PG"), "ruoli: la Saedro finita e non tornata")
g["fase"] = "offseason-fa"; json.dump(g, open(P, "w"))
ok(not SA._c_ruoli(), "ruoli: fuori dalla regular season niente controlli")
g["fase"] = "regular-season-fa"; json.dump(g, open(P, "w"))
db._q("DELETE FROM cambi_ruolo WHERE giocatore_id = %s", (sr,))
# Pick: una in più, una di una squadra che non c'è
db._q("INSERT INTO pick (proprietario_orig, proprietario_att, anno, round) VALUES ('team01', 'teamZZ', '2099', 1)")
ok(c(SA._c_pick, "draft 2099, 1° giro: 1 pick invece di") and c(SA._c_pick, "«teamZZ», che non è una squadra"), "pick: quante e di chi")
db._q("DELETE FROM pick WHERE anno = '2099'")
# Richieste ferme da più di 5 giorni
rq = gioc("Salute Richiesta")
db._q("INSERT INTO richieste_admin (tipo, chiave, team_id, creato) VALUES ('dpe', %s, 'team03', NOW() - INTERVAL '6 days')", (rq,))
ok(c(SA._c_richieste, "DPE di Salute Richiesta") and all(x.startswith("🟡") for x in voci(SA._c_richieste)), "richieste ferme da 5 giorni: 🟡")
db._q("DELETE FROM richieste_admin WHERE chiave = %s", (rq,))
# Aste: scaduta e ancora aperta
d = tempfile.mkdtemp(); p = os.path.join(d, "aste.db")
con = sqlite3.connect(p)
con.execute("CREATE TABLE aste (id INTEGER PRIMARY KEY, tipo TEXT, giocatore TEXT, giocatore_id INT, stato TEXT, offerente_team_id TEXT, scade_at TEXT, firmato_at TEXT)")
con.execute("INSERT INTO aste (tipo, giocatore, stato, scade_at) VALUES ('FA', 'Asta Ferma', 'APERTA', ?)", ((datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),))
con.execute("INSERT INTO aste (tipo, giocatore, stato, scade_at) VALUES ('FA', 'Asta Viva', 'APERTA', ?)", ((datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),))
con.execute("INSERT INTO aste (tipo, giocatore, giocatore_id, stato, offerente_team_id, scade_at, firmato_at) VALUES ('FA', 'Salute Senza', ?, 'CONCLUSA', 'team01', ?, ?)",
            (a, datetime.now(timezone.utc).isoformat(), (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()))
con.commit(); con.close()
os.environ["ASTE_DB_PATH"] = p
con = sqlite3.connect(p); con.execute("PRAGMA journal_mode=WAL"); con.close()
os.chmod(d, 0o555)                                   # v7.43.0a: come nel container, cartella in sola lettura e file in WAL
ok(c(SA._c_aste, "Asta Ferma") and not c(SA._c_aste, "Asta Viva"), "aste: la scaduta ancora aperta sì, quella in corso no")
ok(c(SA._c_firme_aste, "di Salute Senza firmata") , f"aste: firma senza movimento di firma ({voci(SA._c_firme_aste)})")
os.chmod(d, 0o755)
# Tecnico: coda del foglio ferma, job vecchio, doppi, orfani
db._q("INSERT INTO gas_sync_queue (motivo, created_at) VALUES ('prova', NOW() - INTERVAL '2 hours')")
db._q("INSERT INTO job_eseguiti (nome, ultimo) VALUES ('main:backup', NOW() - INTERVAL '20 hours') ON CONFLICT (nome) DO UPDATE SET ultimo = EXCLUDED.ultimo")
gioc("Salute Doppio"); x = gioc("Salute Doppio")
ok(c(SA._c_tecnico, "coda del foglio Google") and c(SA._c_tecnico, "🔴 job «main:backup»") and c(SA._c_tecnico, "giocatori doppi? Salute Doppio"),
   f"tecnico: coda del foglio, backup fermo, doppi ({voci(SA._c_tecnico)})")
SA.segna_job("main:backup")
ok(not c(SA._c_tecnico, "main:backup"), "segna_job: il backup appena fatto non si segnala")
db._q("DELETE FROM gas_sync_queue WHERE motivo = 'prova'")
# un controllo che si rompe non ferma gli altri
_vero = SA.CONTROLLI
SA.CONTROLLI = (lambda: 1 / 0,) + _vero[1:2]
tutte = SA.controlla()
ok(any("non riuscito" in x["testo"] for x in tutte) and any("Salute Senza" in x["testo"] for x in tutte), "un controllo rotto: 🟡 e si va avanti")
SA.CONTROLLI = _vero
t = SA.testo([SA.v("🔴", "Pick", "uno"), SA.v("🟡", "Registro", "due <b>")], "Salute")
ok(t.index("<b>Registro</b>") < t.index("<b>Pick</b>") and "due &lt;b&gt;" in t and "🔴 1 · 🟡 1" in t, "il testo: sezioni in ordine, HTML protetto")
# il job: di notte solo i 🔴; il lunedì tutto e la prova di ripristino
mandati = []
import shared.messaggi as MS
async def _manda(bot, chat, testo, nome): mandati.append((chat, testo))
MS.manda_lungo = _manda
SA.controlla = lambda: [SA.v("🔴", "Pick", "rosso"), SA.v("🟡", "Tecnico", "giallo")]
SA.prova_ripristino = lambda: (True, "✅ prova")
from datetime import date
GIORNO = [3]
SA.oggi_roma = lambda: date(2026, 11, GIORNO[0])          # il 2/11/2026 è lunedì
ctx = types.SimpleNamespace(bot=None)
asyncio.run(SA.job_salute(ctx))
ok(len(mandati) == 1 and "rosso" in mandati[0][1] and "giallo" not in mandati[0][1] and "prova" not in mandati[0][1], f"di notte: solo i 🔴 ({mandati})")
mandati.clear(); GIORNO[0] = 2
asyncio.run(SA.job_salute(ctx))
ok(len(mandati) == 1 and "giallo" in mandati[0][1] and "✅ prova" in mandati[0][1], "il lunedì: anche i 🟡 e la prova di ripristino")
mandati.clear(); GIORNO[0] = 4; SA.controlla = lambda: [SA.v("🟡", "Tecnico", "giallo")]
asyncio.run(SA.job_salute(ctx))
ok(not mandati, "di notte senza 🔴: niente messaggio")
for i in nuovi:
    for t in ("transazioni", "registro_azioni", "contratti"):
        db._q(f"DELETE FROM {t} WHERE giocatore_id = %s", (i,))
    db._q("DELETE FROM giocatori WHERE id = %s", (i,))
# la prova di ripristino vera, sul database delle prove
import importlib; importlib.reload(SA)
import scheduler as SCH
os.environ["DATABASE_URL"] = os.environ["PG_URL"]
os.environ["CONFIG_DIR"] = tempfile.mkdtemp()
os.environ["ASTE_DB_PATH"] = os.path.join(d, "non_esiste.db")
okr, riga = SA.prova_ripristino()
ok(okr and "riuscita" in riga and "contratti" in riga, f"prova di ripristino: backup fatto, ripristinato a parte, righe uguali ({riga[:200]})")
ok(not db._qval("SELECT 1 FROM pg_database WHERE datname = %s", (SA.DB_PROVA,)), "il database di prova viene cancellato")
_d = SCH._pg_dump
# v7.43.1: un dump di pg_dump 17 su un server 16 (SET transaction_timeout) si ripristina lo stesso, come nel ripristino vero
SCH._pg_dump = lambda database=None: b"SET transaction_timeout = 0;\nGRANT SELECT ON ALL TABLES IN SCHEMA public TO ruolo_che_non_esiste;\n" + _d(database)
okr, riga = SA.prova_ripristino()
ok(okr, f"gli errori innocui del ripristino vero (transaction_timeout, ruoli che non ci sono) non contano ({riga[:200]})")
SCH._pg_dump = lambda database=None: b"SELECT * FROM tabella_che_non_esiste;"
okr, riga = SA.prova_ripristino()
ok(not okr and "NON si ripristina" in riga, f"un backup rotto: 🔴 ({riga[:150]})")
SCH._pg_dump = _d

# v8.3.5 (Luca, 07/12): subito dopo /set_posizioni_eleggibili, se il ruolo non è più tra le posizioni lo si dice
from handlers import posizioni as PO
pz = gioc("Salute Posizioni")
db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) VALUES (%s, 'team01', 5, 2, %s, 'normale', TRUE)", (pz, S))
db._q("INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_a, stagione, tipo) VALUES (%s, 'team01', 'SG', %s, 'iniziale')", (pz, S))
ok(PO.ruolo_fuori_posizioni(pz, "SF") and PO.ruolo_fuori_posizioni(pz, "SF")["ruolo"] == "SG" and PO.ruolo_fuori_posizioni(pz, "PG,SG,SF") is None,
   "set_posizioni: il ruolo SG fuori da SF, dentro PG,SG,SF")
_r = []
async def _rispondi(t, **k): _r.append(t)
asyncio.run(PO._applica_set_posizioni(_rispondi, {"id": pz, "nome_common": "Salute Posizioni"}, "SF"))
ok(_r and "⚠️ Il suo ruolo <b>SG</b> non è tra le posizioni nuove" in _r[0], "set_posizioni: l'avviso subito nella risposta")
_r.clear()
asyncio.run(PO._applica_set_posizioni(_rispondi, {"id": pz, "nome_common": "Salute Posizioni"}, "PG,SG,SF"))
ok(_r and "⚠️" not in _r[0], "set_posizioni: col ruolo tra le posizioni nessun avviso")
for t in ("cambi_ruolo", "posizioni_eleggibili", "contratti", "registro_azioni"):
    db._q(f"DELETE FROM {t} WHERE giocatore_id = %s", (pz,))
db._q("DELETE FROM giocatori WHERE id = %s", (pz,))
