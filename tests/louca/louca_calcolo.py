import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""loucabot v4: tabellini ESPN (risposta vera ridotta di NYK-SAS del 1/3/2026 in
tests/louca/espn-summary-20260301.json), fantapunti del regolamento, infortunati, punteggio del
giocatore nella giornata (partite, media, zero), FADD, supplementari, abbinamento con l'anagrafica."""
import asyncio, json, os
from datetime import date, datetime, timezone
import db, nba, calcolo
db.init_db()
db.q("TRUNCATE nba_tabellini, nba_infortuni, nba_atleti, lega_giornate, lega_partite, nba_partite")
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
QUI = os.path.dirname(os.path.abspath(__file__))
vero = json.load(open(os.path.join(QUI, "espn-summary-20260301.json")))

# ── tabellino vero e formula ──
tab = nba.leggi_tabellino(vero, "401810723")
fp = {r["nome"]: r["fp"] for r in tab}
ok((fp["Mikal Bridges"], fp["Josh Hart"], fp["Jalen Brunson"], fp["Victor Wembanyama"]) == (41.25, 31.75, 30.75, 29.75),
   "fantapunti del regolamento sul tabellino vero (Bridges 41,25, Hart 31,75, Brunson 30,75, Wembanyama 29,75)")
clarkson = next(r for r in tab if r["nome"] == "Jordan Clarkson")
ok(not clarkson["giocato"] and clarkson["fp"] == 0 and len(tab) == 28, "a referto senza entrare (DNP): giocato = no")
w = next(r for r in tab if r["nome"] == "Victor Wembanyama")
ok((w["squadra"], w["titolare"], w["minuti"], w["fgm"], w["fga"], w["tpm"], w["ftm"], w["fta"], w["oreb"], w["dreb"], w["tov"])
   == ("SAS", True, 34, 8, 17, 1, 8, 9, 1, 12, 7), "statistiche lette (sigla SA → SAS)")

# ── scaricamento: solo partite finite senza tabellino, una volta ──
def partita(pid, giorno, casa, trasf, stato="STATUS_FINAL", stagione="2026"):
    d = date.fromisoformat(giorno)
    db.salva_partite_nba([{"espn_id": pid, "stagione": stagione, "tipo": 2, "data_et": d,
                           "inizio": datetime(d.year, d.month, d.day, 23, 0, tzinfo=timezone.utc),
                           "casa": casa, "trasferta": trasf, "stato": stato}])
partita("401810723", "2026-03-01", "NYK", "SAS", stagione="2025")
partita("futura", "2026-03-02", "NYK", "BOS", "STATUS_SCHEDULED", stagione="2025")
ok(db.partite_senza_tabellino() == ["401810723"], "da scaricare: solo le partite finite senza tabellino")
import handlers_calcolo as _hc
ok(_hc.da_scaricare() == [] and _hc.da_scaricare(date(2026, 3, 1), date(2026, 3, 2)) == ["401810723"],
   "ogni mattina solo le partite della stagione in corso (le vecchie no); con le date (/dev_prova_calcolo) quelle dei giorni")
async def _vuoto(pid):
    return {}
_vecchio = nba.scarica_tabellini
async def _scarica_vuoto(ids, **k):
    return await _vecchio(ids, scarica=_vuoto, pausa=0)
_hc.nba.scarica_tabellini = _scarica_vuoto
_r = asyncio.run(_hc.aggiorna_tabellini(date(2026, 3, 1), date(2026, 3, 2)))
_hc.nba.scarica_tabellini = _vecchio
ok("NYK–SAS del 01/03/2026 (401810723: tabellino vuoto)" in _hc.testo_tabellini(_r), f"log: quale partita non si scarica e perché {_hc.testo_tabellini(_r)}")
async def finto(pid):
    return vero
r = asyncio.run(nba.scarica_tabellini(db.partite_senza_tabellino(), scarica=finto, pausa=0))
ok(r["partite"] == 1 and r["giocatori"] == 28 and db.partite_senza_tabellino() == [], "tabellino salvato, non si riscarica")
asyncio.run(nba.scarica_tabellini(["401810723"], scarica=finto, pausa=0))
ok(db.q("SELECT COUNT(*) AS n FROM nba_tabellini", one=True)["n"] == 28, "riscaricato a mano: sostituisce, niente doppioni")

# ── infortunati ──
voci = nba.leggi_infortuni(vero)
ok(len(voci) == 5 and {"atleta": "4066259", "nome": "De'Aaron Fox", "squadra": "SAS", "stato": "Day-To-Day"}.items()
   <= next(v for v in voci if v["nome"] == "De'Aaron Fox").items(), "infortunati letti dalla risposta vera")
solo_link = {"injuries": [{"abbreviation": "LAL", "injuries": [{"status": "Out", "athlete": {
    "displayName": "Prova Link", "links": [{"href": "https://www.espn.com/nba/player/_/id/12345/prova"}]}}]}]}
ok(nba.leggi_infortuni(solo_link) == [{"atleta": "12345", "nome": "Prova Link", "squadra": "LAL", "stato": "Out", "dettaglio": "",
                                       "aggiornato": None, "rientro": None}],
   "infortunati: id dal link quando manca il campo id")
# v8.32.0: la data della voce di ESPN e il rientro previsto
con_data = {"injuries": [{"abbreviation": "ATL", "injuries": [{"status": "Out", "date": "2026-12-15T18:49Z",
    "details": {"type": "Calf", "returnDate": "2026-12-27"}, "athlete": {"id": "2490149", "displayName": "CJ McCollum"}}]}]}
_vd = nba.leggi_infortuni(con_data)[0]
ok(_vd["aggiornato"] == datetime(2026, 12, 15, 18, 49, tzinfo=timezone.utc) and _vd["rientro"] == date(2026, 12, 27),
   f"infortunati: quando ESPN ha aggiornato la voce e il rientro previsto {_vd}")
ok(nba._quando("boh") is None and nba._giorno("x") is None, "date storte: niente")
# v9.4.27 (Luca 25/12: «sembra il nome: Knee Sorber, Groin Strain Peterson»): tipo e commento separati, «Not Specified» via;
# nei report il tipo in grassetto e il commento tagliato a una frase o a una parola, mai a metà; il vecchio formato
# confrontato col nuovo non è un aggiornamento
from shared import infortunio as INF
_sep = {"injuries": [{"abbreviation": "PHI", "injuries": [
    {"status": "Out", "details": {"type": "Knee"}, "shortComment": "Sorber underwent an arthroscopic knee procedure Tuesday.", "athlete": {"id": "1", "displayName": "Thomas Sorber"}},
    {"status": "Day-To-Day", "details": {"type": "Ankle", "detail": "Not Specified"}, "shortComment": "Garland appeared to tweak his ankle.", "athlete": {"id": "2", "displayName": "Darius Garland"}}]}]}
_vs = nba.leggi_infortuni(_sep)
ok([v["dettaglio"] for v in _vs] == ["Knee — Sorber underwent an arthroscopic knee procedure Tuesday.", "Ankle — Garland appeared to tweak his ankle."],
   f"infortunati: «Knee — Sorber…», non più «Knee Sorber…» {[v['dettaglio'] for v in _vs]}")
_lungo = INF.componi("Achilles", "Tendinitis", "Wiggins has been diagnosed with left Achilles tendinitis and will be re-evaluated in 10-14 days, Brad Rowland of the Locked On Podcast Network reports.")
_h, _hc = INF.html_voce(_lungo), INF.html_voce(_lungo, 120)
ok(_h == "<blockquote expandable><b>Achilles Tendinitis</b> · " + _lungo.split(" — ", 1)[1] + "</blockquote>" and INF.etichetta(_lungo) == "Achilles Tendinitis",
   f"v9.4.28 report: tipo in grassetto e commento intero nel blocco espandibile {_h}")
ok(_hc.endswith("…</blockquote>") and "Netwo" not in _hc, f"e, se il messaggio non sta, tagliato a una parola {_hc}")
# v9.4.31: le voci salvate prima, col nome del giocatore: il tipo è quello prima del cognome (se è corto)
ok(INF.parti("Achilles Surgery DiVincenzo (Achilles) is listed", "Donte DiVincenzo") == ("Achilles Surgery", "DiVincenzo (Achilles) is listed")
   and INF.parti("Wrist Bruise Shannon (wrist) out", "Terrence Shannon Jr.") == ("Wrist Bruise", "Shannon (wrist) out")
   and INF.parti("Ankle Not Specified Garland (ankle) x", "Darius Garland") == ("Ankle", "Garland (ankle) x")
   and INF.parti("Achilles Surgery Head coach Chris Finch said DiVincenzo was", "Donte DiVincenzo")[0] == ""
   and INF.parti("Calf strain", "Ja Morant") == ("", "Calf strain"), "voci vecchie: tipo e commento dal cognome, solo se il tipo è corto")
ok(INF.entro(lambda n: "x" * (5000 if n is None else 100)) == "x" * 100 and INF.entro(lambda n: "breve") == "breve", "entro: interi se stanno, se no accorciati")
ok(INF.normale(_lungo) == INF.normale("Achilles Tendinitis Wiggins has been diagnosed with left Achilles tendinitis and will be re-evaluated in 10-14 days, Brad Rowland of the Locked On Podcast Network reports.")
   and INF.normale("Ankle — Garland x") == INF.normale("Ankle Not Specified Garland x"), "il formato nuovo e il vecchio sono la stessa voce")
async def finti_inf():
    return vero
asyncio.run(nba.scarica_infortuni(scarica=finti_inf))
ok(db.q("SELECT COUNT(*) AS n FROM nba_infortuni", one=True)["n"] == 5, "snapshot degli infortunati salvato")
asyncio.run(nba.scarica_infortuni(scarica=finti_inf))
ok(db.q("SELECT COUNT(DISTINCT preso) AS n FROM nba_infortuni", one=True)["n"] == 2, "un secondo snapshot si aggiunge, non sostituisce")
async def finti_con_data():
    return con_data
asyncio.run(nba.scarica_infortuni(scarica=finti_con_data))
_sd = db.q("SELECT aggiornato, rientro FROM nba_infortuni WHERE atleta = '2490149'", one=True)
ok(_sd and _sd["aggiornato"] == datetime(2026, 12, 15, 18, 49, tzinfo=timezone.utc) and _sd["rientro"] == date(2026, 12, 27),
   "snapshot: salvati anche la data della voce e il rientro previsto")

# quale snapshot conta per il calcolo: l'ultimo prima della prima partita del giorno; pulizia dopo 7 giorni
from datetime import datetime as _dt, timezone as _tz, timedelta as _td
db.q("TRUNCATE nba_infortuni, nba_tabellini, nba_partite CASCADE")
G1 = date(2026, 11, 10)
def snap(quando, stato):
    db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, stato, preso) VALUES (%s, '77', 'Gioc 77', %s, %s)", (G1, stato, quando))
inizio = _dt(2026, 11, 11, 0, 0, tzinfo=_tz.utc)                       # 19:00 a New York
db.salva_partite_nba([{"espn_id": "s1", "stagione": "2026", "tipo": 2, "data_et": G1, "casa": "NYK", "trasferta": "BOS",
                       "inizio": inizio, "stato": "STATUS_FINAL"}])
snap(inizio - _td(hours=8), "Questionable"); snap(inizio - _td(minutes=30), "Out"); snap(inizio + _td(hours=3), "Day-To-Day")
ok(db.snapshot_del_giorno([G1])[G1] == inizio - _td(minutes=30) and db.infortuni(["77"], [G1]) == {("77", G1): "Out"},
   "conta lo snapshot subito prima della prima partita (quello di notte durante le partite no)")
# per la FADD conta l'ultimo snapshot prima della partita della SUA squadra (Luca, 31/10: Kawhi Out alle 23:24,
# dopo la prima partita della notte ma prima di quella dei Clippers): '78' dei LAL, che giocano 4 ore dopo
db.salva_partite_nba([{"espn_id": "s2", "stagione": "2026", "tipo": 2, "data_et": G1, "casa": "LAL", "trasferta": "LAC",
                       "inizio": inizio + _td(hours=4), "stato": "STATUS_FINAL"}])
db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, stato, preso) VALUES (%s, '78', 'Gioc 78', 'Out', %s)", (G1, inizio + _td(hours=3)))
_ap = db.infortuni_alla_partita({"77": "NYK", "78": "LAL", "79": "MIA"}, [G1])
ok(_ap.get(("78", G1)) == "Out" and _ap.get(("77", G1)) == "Out" and ("79", G1) not in _ap
   and db.infortuni(["78"], [G1]) == {},
   f"Out dell'ultimo minuto: conta lo snapshot prima della partita della sua squadra (senza partita, quello del giorno) {_ap}")
ok(db.pulisci_snapshot(G1 + _td(days=3)) == 0 and db.q("SELECT COUNT(*) AS n FROM nba_infortuni", one=True)["n"] == 4,
   "nell'ultima settimana si tengono tutti")
ok(db.pulisci_snapshot(G1 + _td(days=8)) == 1 and db.infortuni(["77"], [G1]) == {("77", G1): "Out"}
   and db.infortuni_alla_partita({"78": "LAL"}, [G1]) == {("78", G1): "Out"},
   "più vecchi di una settimana: restano quello del giorno e l'ultimo prima di ogni partita, il calcolo non cambia")
db.q("TRUNCATE nba_infortuni, nba_tabellini, nba_partite CASCADE")

# ── punteggio del giocatore nella giornata ──
def riga(pid, atleta, squadra, fp, giocato=True):
    db.salva_tabellino(pid, [x for x in db.q("SELECT * FROM nba_tabellini WHERE partita = %s", (pid,), many=True) or []] + [{
        "partita": pid, "atleta": atleta, "nome": f"Gioc {atleta}", "squadra": squadra, "titolare": True,
        "giocato": giocato, "minuti": 30 if giocato else 0, "pts": 0, "fgm": 0, "fga": 0, "tpm": 0, "tpa": 0,
        "ftm": 0, "fta": 0, "oreb": 0, "dreb": 0, "ast": 0, "stl": 0, "blk": 0, "tov": 0, "pf": 0, "fp": fp}])
partita("p00", "2026-10-29", "DEN", "PHX"); riga("p00", "6", "DEN", 18)
partita("p0", "2026-10-28", "MIA", "NYK"); riga("p0", "4", "MIA", 24); riga("p0", "5", "MIA", 16)
partita("p1", "2026-11-02", "NYK", "SAS"); riga("p1", "1", "NYK", 40); riga("p1", "2", "SAS", 10)
riga("p1", "3", "NYK", 0, giocato=False); riga("p1", "9", "SAS", 8)
partita("p2", "2026-11-03", "NYK", "BOS"); riga("p2", "1", "NYK", 20); riga("p2", "8", "NYK", 12)
partita("p3", "2026-11-03", "DEN", "LAL", "STATUS_POSTPONED")
G = {"numero": 5, "dal": date(2026, 11, 2), "al": date(2026, 11, 3), "media": ["MIA"], "media_file": []}
db.salva_infortuni(date(2026, 11, 2), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"},
                                       {"atleta": "3", "nome": "Gioc 3", "stato": "Questionable"}])
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"},
                                       {"atleta": "3", "nome": "Gioc 3", "stato": "Out"},
                                       {"atleta": "4", "nome": "Gioc 4", "stato": "Probable"}])
P = calcolo.punteggio_giocatori("2026", G, ["1", "2", "3", "4", "5", "6", "8", "9", "ignoto"])
ok(P["1"]["fp"] == 30 and P["1"]["come"] == "partite", "due partite nella giornata: media matematica (40 e 20 → 30)")
ok(P["2"]["fp"] == 10, "una partita: i suoi fantapunti")
ok(P["3"]["fp"] == 0 and P["3"]["come"] == "zero", "la sua squadra gioca, lui no (DNP): 0")
ok(P["4"]["fp"] == 24 and P["4"]["come"] == "media", "squadra a media (MIA), disponibile (Probable): media della stagione")
ok(P["5"]["fp"] == 0 and "niente media" in P["5"]["nota"] and P["5"].get("fuori"), "squadra a media ma Out in tutti i giorni: 0, niente media")
ok(P["6"]["fp"] == 18 and "rinviata" in P["6"]["nota"], "solo partita rinviata: media della stagione")
ok(P["ignoto"]["fp"] == 0 and "sconosciuta" in P["ignoto"]["nota"], "giocatore mai visto: 0")
db.q("DELETE FROM nba_infortuni WHERE giorno = '2026-11-03'")
P2 = calcolo.punteggio_giocatori("2026", G, ["5"])
ok(P2["5"]["fp"] == 0, "indisponibile nell'unico snapshot della giornata: 0")
db.q("TRUNCATE nba_infortuni")
P3 = calcolo.punteggio_giocatori("2026", G, ["5"])
ok(P3["5"]["fp"] == 16 and "non verificata" in P3["5"]["nota"], "nessuno snapshot: media, con l'avviso")
db.salva_infortuni(date(2026, 11, 2), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"},
                                       {"atleta": "3", "nome": "Gioc 3", "stato": "Questionable"}])
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"},
                                       {"atleta": "3", "nome": "Gioc 3", "stato": "Out"}])

# ── squadra: FADD ──
Q = [{"atleta": "1", "ruolo": "SF", "nome": "Uno"}, {"atleta": "3", "ruolo": "PG", "nome": "Tre"},
     {"atleta": "2", "ruolo": "C", "nome": "Due"}, {"atleta": "4", "ruolo": "SG", "nome": "Quattro"},
     {"atleta": "6", "ruolo": "PF", "nome": "Sei"}]
B = [{"atleta": "9", "ruolo": "SF", "nome": "Nove"}, {"atleta": "8", "ruolo": "PG", "nome": "Otto"},
     {"atleta": "5", "ruolo": "PG", "nome": "Cinque"}]
S = calcolo.punteggio_squadra(G, Q, B, P)
ok(S["fadd"] and S["fadd"]["esce"]["atleta"] == "3" and S["fadd"]["entra"]["atleta"] == "8" and S["totale"] == 94,
   f"FADD: il titolare PG senza partite e sempre col tag lascia il posto al primo panchinaro PG (totale 94) {S['fadd']}")
ok([x["atleta"] for x in S["panchina"]] == ["9", "5"], "dopo la FADD la panchina scala")
# titolare messo anche in panchina (quintetto corretto copiando Yahoo): in panchina quella posizione vale 0,
# gli altri non scalano (Luca, 23/10)
Bd = [{"atleta": "1", "ruolo": "SF", "nome": "Uno"}, {"atleta": "3", "ruolo": "PG", "nome": "Tre"}] + B
Sd = calcolo.punteggio_squadra(G, Q, Bd, P)
ok([x["atleta"] for x in Sd["panchina"]] == ["1", "3", "9", "5"] and [x["fp"] for x in Sd["panchina"][:2]] == [0.0, 0.0]
   and Sd["fadd"]["entra"]["atleta"] == "8" and Sd["totale"] == 94,
   "titolare anche in panchina: resta al suo posto in panchina e vale 0 (gli altri non scalano), niente FADD con lui")
Es = calcolo.esito({"totale": 100, "panchina": Sd["panchina"]}, {"totale": 103, "panchina": [{"fp": 10.0}] * 4}, 0)
ok(Es["supplementari"] >= 1 and Es["casa"] == 100 and Es["trasferta"] == 113,
   "nei supplementari, al giro del doppione la squadra prende 0")
# v7.47.4 (Luca, 02/12): con una media di Basketball-Reference (due decimali, non in ottavi) il totale resta esatto
_tit = [{"fp": 27.43}, {"fp": 20.125}, {"fp": 18.5}, {"fp": 30.0}, {"fp": 12.875}]
_e = calcolo.esito({"totale": calcolo.esatto(sum(x["fp"] for x in _tit)), "panchina": []}, {"totale": 100.0, "panchina": []}, 3.0)
ok(_e["casa"] == 111.93 and _e["regolamentari"] == (111.93, 100.0),
   f"totale con una media bref: 108,93 + 3 = 111,93, non 111,88 all'ottavo ({_e['casa']})")
S2 = calcolo.punteggio_squadra(G, Q, [B[0]], P)
ok(S2["fadd"] is None and S2["totale"] == 82 and any("nessun panchinaro" in a for a in S2["avvisi"]),
   "FADD possibile ma nessun panchinaro del ruolo: resta lo 0, con l'avviso")
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"},
                                       {"atleta": "3", "nome": "Gioc 3", "stato": "Probable"}])
ok(calcolo.punteggio_squadra(G, Q, B, P)["fadd"] is None, "FADD: senza il tag in tutti i giorni non si sostituisce")
partita("p4", "2026-11-04", "NYK", "CHI")
G3 = {**G, "al": date(2026, 11, 4)}
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "3", "nome": "Gioc 3", "stato": "Out"}])
S3 = calcolo.punteggio_squadra(G3, Q, B, calcolo.punteggio_giocatori("2026", G3, ["1", "2", "3", "4", "6", "8", "9", "5"]))
_oggi = calcolo.oggi_et
calcolo.oggi_et = lambda: date(2026, 12, 1)                       # giornata finita
S3 = calcolo.punteggio_squadra(G3, Q, B, calcolo.punteggio_giocatori("2026", G3, ["1", "2", "3", "4", "6", "8", "9", "5"]))
ok(S3["fadd"] is None and any("decide un admin" in a for a in S3["avvisi"]), "FADD: manca lo snapshot di un giorno → decide un admin")
calcolo.oggi_et = lambda: date(2026, 11, 4)                       # il giorno senza snapshot è oggi (live)
S3 = calcolo.punteggio_squadra(G3, Q, B, calcolo.punteggio_giocatori("2026", G3, ["1", "2", "3", "4", "6", "8", "9", "5"]))
ok(S3["fadd"] is None and not any("snapshot" in a for a in S3["avvisi"]), "giornata in corso: lo snapshot di oggi e dei prossimi giorni non manca ancora")
calcolo.oggi_et = _oggi

# ── v7.1.0: chi non ha mai un tabellino (fuori da inizio stagione), giornata vecchia: la squadra NBA dagli snapshot
# infortuni di quei giorni, così la FADD avuta alla convalida resta anche nel ricalcolo (Coby White e Lively in G1)
_oggi2 = calcolo.oggi_et
calcolo.oggi_et = lambda: date(2026, 12, 1)                       # giornata finita da più di una settimana
db.salva_infortuni(date(2026, 11, 2), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"}, {"atleta": "3", "nome": "Gioc 3", "stato": "Questionable"},
                                       {"atleta": "77", "nome": "Gioc 77", "squadra": "NYK", "stato": "Out"}])
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "3", "nome": "Gioc 3", "stato": "Out"},
                                       {"atleta": "77", "nome": "Gioc 77", "squadra": "NYK", "stato": "Out"}])
Q77 = [dict(x) for x in Q]
Q77[1] = {"atleta": "77", "ruolo": "PG", "nome": "Settantasette"}
P77 = calcolo.punteggio_giocatori("2026", G, [x["atleta"] for x in Q77 + B])
ok(P77["77"]["squadra"] == "NYK" and P77["77"]["come"] == "zero", f"mai un tabellino, giornata vecchia: squadra dagli snapshot (NYK) {P77['77']}")
S77 = calcolo.punteggio_squadra(G, Q77, B, P77)
ok(S77["fadd"] and S77["fadd"]["esce"]["atleta"] == "77" and S77["fadd"]["entra"]["atleta"] == "8",
   "e quindi la FADD c'è anche nel ricalcolo")
ok(calcolo.punteggio_giocatori("2026", G, ["ignoto"])["ignoto"]["nota"].endswith("sconosciuta"), "chi non è nemmeno negli snapshot: ancora sconosciuto")
# v7.47.7 (Luca, 02/12): negli snapshot vecchi la squadra non c'è (G1 vera: Nesmith, Lively, Coby White, Black, squadra
# NON SCRITTA): la squadra di quel giorno dai roster di adesso a ritroso coi movimenti, poi dal primo tabellino dopo
db.salva_infortuni(date(2026, 11, 2), [{"atleta": "3", "nome": "Gioc 3", "stato": "Questionable"},
                                       {"atleta": "76", "nome": "Gioc 76", "stato": "Out"}, {"atleta": "75", "nome": "Gioc 75", "stato": "Out"}])
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "3", "nome": "Gioc 3", "stato": "Out"},
                                       {"atleta": "76", "nome": "Gioc 76", "stato": "Out"}, {"atleta": "75", "nome": "Gioc 75", "stato": "Out"}])
db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES ('76', 'Gioc 76', 'CHA') ON CONFLICT (atleta) DO UPDATE SET squadra = 'CHA'")
db.q("INSERT INTO nba_movimenti (atleta, giorno, da, a) VALUES ('76', '2026-11-20', 'NYK', 'CHA')")     # trade dopo la giornata
partita("p9", "2026-11-25", "NYK", "BOS"); riga("p9", "75", "NYK", 15)                                 # 75: rientra a fine mese
ok(db.squadra_alla_data(["76"], date(2026, 11, 3)) == {"76": "NYK"} and db.squadra_alla_data(["76"], date(2026, 11, 25)) == {"76": "CHA"},
   "squadra a una data: il roster di adesso a ritroso coi movimenti (CHA oggi, NYK prima del trade del 20/11)")
for _id in ("76", "75"):
    Qx = [dict(x) for x in Q]
    Qx[1] = {"atleta": _id, "ruolo": "PG", "nome": f"Gioc {_id}"}
    Px = calcolo.punteggio_giocatori("2026", G, [x["atleta"] for x in Qx + B])
    Sx = calcolo.punteggio_squadra(G, Qx, B, Px)
    ok(Px[_id]["squadra"] == "NYK" and Sx["fadd"] and Sx["fadd"]["esce"]["atleta"] == _id and Sx["fadd"]["entra"]["atleta"] == "8",
       f"snapshot senza squadra ({'trade dopo: a ritroso coi movimenti' if _id == '76' else 'solo il primo tabellino dopo'}): "
       f"squadra di quel giorno NYK e la FADD c'è {Px[_id]}")
_P1 = calcolo.punteggio_giocatori("2026", G, ["1", "2", "3", "4", "5", "6", "8", "9"])
ok(all(_P1[a] == P77.get(a, _P1[a]) for a in _P1 if a in P77), "chi una squadra la trovava già: niente cambia")
db.q("DELETE FROM nba_movimenti WHERE atleta = '76'"); db.q("DELETE FROM nba_atleti WHERE atleta = '76'")
db.q("DELETE FROM nba_tabellini WHERE partita = 'p9'"); db.q("DELETE FROM nba_partite WHERE espn_id = 'p9'")
calcolo.oggi_et = _oggi2

# ── status deciso da un admin (/set_valid_status): vince sugli snapshot ──
GS = {**G, "stagione": "2026"}
db.set_status_valido("2026", 5, "3", None, 900)                    # "sano": niente FADD anche se gli snapshot dicono Out
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "3", "nome": "Gioc 3", "stato": "Out"}, {"atleta": "5", "nome": "Gioc 5", "stato": "Out"}])
ok(calcolo.punteggio_squadra(GS, Q, B, P)["fadd"] is None, "status deciso dall'admin (disponibile): niente FADD")
db.set_status_valido("2026", 5, "3", "Out", 900)
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "3", "nome": "Gioc 3", "stato": "Probable"}])
SF = calcolo.punteggio_squadra(GS, Q, B, P)
ok(SF["fadd"] and SF["fadd"]["esce"]["atleta"] == "3", "status deciso dall'admin (Out): FADD anche se l'ultimo snapshot dice Probable")
db.set_status_valido("2026", 5, "5", None, 900)
P5 = calcolo.punteggio_giocatori("2026", GS, ["5"])
ok(P5["5"]["fp"] == 16 and "deciso da un admin" in P5["5"]["nota"], "squadra a media, l'admin lo dichiara disponibile: media")
db.togli_status_valido("2026", 5, "5"); db.togli_status_valido("2026", 5, "3")
ok("deciso" not in calcolo.punteggio_giocatori("2026", GS, ["5"])["5"]["nota"], "tolto lo status deciso: si torna agli snapshot")
import handlers_calcolo as HC
sn = db.snapshot_giocatore("3", date(2026, 11, 2), date(2026, 11, 3))
sc = HC._scelte(sn)
ok({"Out", "Probable", "Questionable"} <= set(sc) and set(sc) <= {x["stato"] for x in sn},
   f"le scelte del comando sono solo gli stati catturati dagli snapshot {sc}")
# il comando: schermata coi bottoni, scelta, ritorno agli snapshot
import asyncio as _aio, types as _ty, config as _c2
gid = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES ('Gioc Tre','Gioc Tre','gioc tre','3') RETURNING id", one=True)["id"]
db.q("INSERT INTO lega_giornate (stagione, numero, dal, al) VALUES (%s, 5, '2026-11-02', '2026-11-03') ON CONFLICT DO NOTHING", (_c2.stagione(),))
txt, kb = HC.schermata_status(gid, 5)
ok("Gioc Tre" in txt and "★" in txt and any(b.callback_data.startswith(f"sv:s:{gid}:5:") for r in kb.inline_keyboard for b in r),
   "/set_valid_status: gli snapshot del giocatore nella giornata (★ quello che conta) e un bottone per stato")
class _Q:
    def __init__(s, data): s.data, s.risposte, s.testi = data, [], []
    async def answer(s, t=None, show_alert=False): s.risposte.append(t)
    async def edit_message_text(s, t, **k): s.testi.append(t)
class _Bot:
    async def send_message(s, **k): pass
def _premi(uid, data):
    q = _Q(data); u = _ty.SimpleNamespace(callback_query=q, effective_user=_ty.SimpleNamespace(id=uid, full_name="Admin"))
    _aio.run(HC.cb_status(u, _ty.SimpleNamespace(bot=_Bot()))); return q
ok(_premi(101, f"sv:s:{gid}:5:0").risposte == ["Solo admin."], "/set_valid_status: solo admin")
i_out = HC._scelte(db.snapshot_giocatore("3", date(2026, 11, 2), date(2026, 11, 3))).index("Out")
q = _premi(900, f"sv:s:{gid}:5:{i_out}")
ok(db.status_validi(_c2.stagione(), 5, ["3"]) == {"3": "Out"} and "Deciso da un admin: Out" in q.testi[-1], "scelto Out: salvato per la giornata")
_premi(900, f"sv:a:{gid}:5")
ok(db.status_validi(_c2.stagione(), 5, ["3"]) == {}, "↩️ torna agli snapshot")
# v7.44.0 (Luca, 29/11): uno status che gli snapshot non hanno visto si può imporre, col warning
_kb = [b.callback_data for r in HC.schermata_status(gid, 5)[1].inline_keyboard for b in r]
ok(f"sv:f:{gid}:5" in _kb, "c'è «⚠️ Un altro status (non negli snapshot)»")
q = _premi(900, f"sv:f:{gid}:5")
ok("status imposto" in q.testi[-1] and "indisponibile" in q.testi[-1], "la schermata del warning")
_t, _k = HC.schermata_forza(gid, 5)
ok([b.callback_data for r in _k.inline_keyboard for b in r][:len(HC.FORZABILI)] == [f"sv:x:{gid}:5:{i}" for i in range(len(HC.FORZABILI))],
   "tutti gli status, anche quelli mai visti")
_i = HC.FORZABILI.index("Suspension")
q = _premi(900, f"sv:x:{gid}:5:{_i}")
_reg = db.q("SELECT nota FROM registro_azioni WHERE azione = 'status valido' AND giocatore_id = %s ORDER BY id DESC LIMIT 1", (gid,), one=True)
ok(db.status_validi(_c2.stagione(), 5, ["3"]) == {"3": "Suspension"} and "(imposto)" in (q.risposte[-1] or "")
   and "Deciso da un admin: Suspension" in q.testi[-1] and _reg and "imposto" in _reg["nota"], "imposto Suspension: salvato, nel registro come imposto")
_premi(900, f"sv:x:{gid}:5:{HC.FORZABILI.index('Out')}")
ok(db.status_validi(_c2.stagione(), 5, ["3"]) == {"3": "Out"} and "(imposto)" not in (_premi(900, f"sv:x:{gid}:5:{HC.FORZABILI.index('Out')}").risposte[-1] or ""),
   "uno status che gli snapshot hanno visto non è «imposto»")
_premi(900, f"sv:a:{gid}:5")
_g2 = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES ('Gioc Senza','Gioc Senza','gioc senza','999777') RETURNING id", one=True)["id"]
_t, _k = HC.schermata_status(_g2, 5)
ok(_k and f"sv:f:{_g2}:5" in [b.callback_data for r in _k.inline_keyboard for b in r], "anche chi negli snapshot è sempre sano si può imporre")
_premi(900, f"sv:x:{_g2}:5:{HC.FORZABILI.index('Out')}")
ok(db.status_validi(_c2.stagione(), 5, ["999777"]) == {"999777": "Out"}, "imposto Out a chi gli snapshot danno sempre sano")
db.q("DELETE FROM lega_status_validi WHERE atleta = '999777'")
db.q("DELETE FROM registro_azioni WHERE giocatore_id = %s", (_g2,)); db.q("DELETE FROM giocatori WHERE id = %s", (_g2,))
db.q("DELETE FROM giocatori WHERE id = %s", (gid,)); db.q("DELETE FROM lega_giornate WHERE numero = 5 AND stagione = %s", (_c2.stagione(),))

# ── fase: snapshot solo dai ruoli dell'offseason ai playoff ──
import json as _json, config as _cfg
_G = _json.load(open(_cfg.GLOBALS_PATH))
for f, atteso in (("offseason-fa", False), ("offseason-ruoli", True), ("regular-season-deadline", True), ("playoff", True), ("offseason-rinnovi", False)):
    _G["fase"] = f; _json.dump(_G, open(_cfg.GLOBALS_PATH, "w"))
    ok(_cfg.snapshot_attivi() == atteso, f"snapshot {'attivi' if atteso else 'fermi'} in {f}")

# ── 0 con 0 minuti non fa media, 0 con dei minuti sì ──
partita("pz", "2026-11-02", "PHX", "UTA"); partita("pz2", "2026-11-03", "PHX", "POR")
riga("pz", "z1", "PHX", 0); riga("pz2", "z1", "PHX", 30)                 # 0 con 30 minuti: conta → 15
riga("pz", "z2", "PHX", 20)
db.salva_tabellino("pz2", db.q("SELECT * FROM nba_tabellini WHERE partita = 'pz2'", many=True) + [{
    "partita": "pz2", "atleta": "z2", "nome": "Gioc z2", "squadra": "PHX", "titolare": False, "giocato": True, "minuti": 0,
    "pts": 0, "fgm": 0, "fga": 0, "tpm": 0, "tpa": 0, "ftm": 0, "fta": 0, "oreb": 0, "dreb": 0, "ast": 0, "stl": 0, "blk": 0,
    "tov": 0, "pf": 0, "fp": 0}])                                           # 0 con 0 minuti: non conta → 20
PZ = calcolo.punteggio_giocatori("2026", G, ["z1", "z2"])
ok(PZ["z1"]["fp"] == 15 and PZ["z2"]["fp"] == 20, f"0 con dei minuti fa media, 0 con 0 minuti no {PZ['z1']['fp']} {PZ['z2']['fp']}")

# ── FADD anche se la squadra del titolare non ha giocato (a media) ──
db.salva_infortuni(date(2026, 11, 2), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"}])
db.salva_infortuni(date(2026, 11, 3), [{"atleta": "5", "nome": "Gioc 5", "stato": "Out"}])
PM = calcolo.punteggio_giocatori("2026", G, ["5", "8", "9", "1", "2", "4", "6"])
QM = [{"atleta": "5", "ruolo": "C", "nome": "Cinque"}] + [x for x in Q if x["atleta"] in ("1", "2", "4", "6")]
SM = calcolo.punteggio_squadra(G, QM, [{"atleta": "9", "ruolo": "SF", "nome": "Nove"}, {"atleta": "8", "ruolo": "C", "nome": "Otto"},
                                       {"atleta": "3", "ruolo": "PF", "nome": "Tre bis"}], PM)
ok(PM["5"]["come"] == "zero" and SM["fadd"] and SM["fadd"]["esce"]["atleta"] == "5" and SM["fadd"]["entra"]["atleta"] == "8",
   "squadra a media e titolare indisponibile tutta la giornata: FADD")
ok(len(SM["panchina"]) == 2, "dopo la FADD la panchina scala, senza buchi")

# ── esito e supplementari ──
sq = lambda tot, pan=(): {"totale": tot, "panchina": [{"fp": x} for x in pan]}
ok(calcolo.esito(sq(100), sq(90))["vince"] == "casa", "scarto di 5 o più (bonus casa compreso): vince chi ha di più")
e1 = calcolo.esito(sq(100), sq(104), bonus=3)
ok(e1["regolamentari"] == (103, 104) and e1["supplementari"] >= 1, "scarto sotto 5 col bonus: supplementari")
e2 = calcolo.esito(sq(100, (10, 20)), sq(102, (10, 10)))
ok(e2["punti_supplementari"] == (30, 20), "sul foglio vanno i soli punti dei supplementari (30 e 20), non il totale")
e4 = calcolo.esito(sq(100, (1, 1, 1, 1)), sq(102, (1, 1, 1, 1, 9)))
ok(e4["supplementari"] == 5 and e4["punti_supplementari"] == (4, 13) and e4["vince"] == "trasferta",
   "panchina di 4 dopo la FADD: al quinto supplementare aggiunge 0")
ok((e2["vince"], e2["supplementari"], e2["casa"], e2["trasferta"]) == ("casa", 2, 133, 122),
   "supplementari: un panchinaro alla volta finché lo scarto è di almeno 5")
e3 = calcolo.esito(sq(100), sq(103))
ok(e3["vince"] == "trasferta" and e3["supplementari"] == 5, "pari fino al decimo uomo: vince la trasferta")
ok(calcolo.esito(sq(100), sq(102), bonus=5)["vince"] == "trasferta" and calcolo.esito(sq(100), sq(95), bonus=5)["vince"] == "casa",
   "playoff: bonus casa 5")

# ── abbinamento con l'anagrafica ──
if db.q("SELECT to_regclass('giocatori') AS t", one=True)["t"]:
    # migrazione dalla v4: lega_espn → giocatori.espn_id
    gv = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES ('Vecchio Abb', 'Vecchio Abb', 'vecchio abb') "
              "RETURNING id", one=True)["id"]
    db.q("CREATE TABLE lega_espn (giocatore_id INT PRIMARY KEY, atleta TEXT NOT NULL UNIQUE, nome_espn TEXT NOT NULL, "
         "metodo TEXT NOT NULL, aggiornato TIMESTAMPTZ NOT NULL DEFAULT NOW())")
    db.q("INSERT INTO lega_espn VALUES (%s, '777', 'Vecchio Abb ESPN', 'admin')", (gv,))
    db.migra()
    ok(db.abbinamenti().get(gv) == "777" and db.q("SELECT to_regclass('lega_espn') AS t", one=True)["t"] is None,
       "migrazione: gli abbinamenti della v4 passano in giocatori.espn_id, lega_espn eliminata")
    db.q("DELETE FROM giocatori WHERE id = %s", (gv,))
    ids = [db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES (%s, %s, %s) RETURNING id",
                (n, n, n.lower()), one=True)["id"] for n in ("Zyxw Testone Jr.", "Ábcd Pròva", "Dupl Icato", "Dupl Icato")]
    r = calcolo.abbina_auto({"901": "Zyxw Testone", "902": "Abcd Prova", "903": "Dupl Icato"})
    ab = db.abbinamenti()
    ok(r["nuovi"] == 2 and ab.get(ids[0]) == "901" and ab.get(ids[1]) == "902" and r["ambigui"] == ["Dupl Icato"],
       "abbinamento: nomi senza accenti e Jr. riconosciuti, omonimi lasciati all'admin")
    import handlers_calcolo as _hc2
    _t = _hc2.testo_tabellini({"partite": 0, "giocatori": 0, "errori": [], "abbinamento": r})
    ok(sorted(r["coppie"]) == [("Zyxw Testone Jr.", "Zyxw Testone"), ("Ábcd Pròva", "Abcd Prova")]
       and "Zyxw Testone Jr. = Zyxw Testone" in _t, "log delle 8:30: chi è stato abbinato, coi due nomi " + _t)
    db.abbina(ids[2], "903", "Dupl Icato", "admin")
    db.abbina(ids[3], "903", "Dupl Icato", "admin")
    ok(db.abbinamenti().get(ids[3]) == "903" and ids[2] not in db.abbinamenti(), "abbinamento a mano: l'ultimo sostituisce")
    nomi = {r["id"]: r["nome_espn"] for r in db.q("SELECT id, nome_espn FROM giocatori WHERE id = ANY(%s)", (ids,), many=True)}
    ok(nomi[ids[0]] == "Zyxw Testone" and nomi[ids[2]] is None, "id e nome ESPN nell'anagrafica (giocatori.espn_id, nome_espn)")
    db.q("DELETE FROM giocatori WHERE id = ANY(%s)", (ids,))
else:
    print("ℹ️ tabella giocatori assente (lancia prima le prove del bot principale): abbinamento non provato")
ok(calcolo.norm("Nikola Đurišić") == calcolo.norm("Nikola Durisic") and calcolo.norm("Kelly Oubre Jr.") == "kellyoubre",
   "nomi normalizzati")
# ── numeri del regolamento da config/settings.json (v31, shared/regole.py) ──
from shared import regole
import handlers_calcolo as HC
SP = os.environ["SETTINGS_PATH"]; _orig = json.load(open(SP)); _giro = [0]
def _scrivi(**k):
    json.dump({**_orig, **k}, open(SP, "w")); _giro[0] += 1
    os.utime(SP, (os.path.getmtime(SP) + 100 * _giro[0],) * 2)
_scrivi(scarto_minimo=3, giocatori_panchina=3, bonus_casa=0, bonus_casa_playoff=1)
ok(calcolo.esito(sq(100), sq(103.5))["vince"] == "trasferta" and calcolo.esito(sq(100), sq(103.5))["supplementari"] == 0,
   "scarto minimo e bonus casa da settings.json (3 e 0): 3,5 di scarto bastano")
e5 = calcolo.esito(sq(100, (1, 1, 1, 1, 9)), sq(101, (1, 1, 1, 1, 1)))
ok(e5["supplementari"] == 3 and e5["vince"] == "trasferta", "giocatori in panchina da settings.json (3): al massimo 3 supplementari")
bridges = next(r for r in tab if r["nome"] == "Mikal Bridges")
_scrivi(pesi_fantapunti={"pts": 1})
ok(nba.fantapunti(bridges) == 41.25 + 0.5 * bridges["pts"], "pesi dei fantapunti da settings.json (punto +1, gli altri come prima)")
partita("401810723", "2026-03-01", "NYK", "SAS", stagione="2025"); db.salva_tabellino("401810723", tab)
r = HC.ricalcola_fp("2025")
fp_db = float(db.q("SELECT fp FROM nba_tabellini WHERE partita = '401810723' AND nome = 'Mikal Bridges'", one=True)["fp"])
ok(r["tabellini"] == len(tab) and fp_db == 41.25 + 0.5 * bridges["pts"],
   f"/dev_ricalcola_fp: tabellini già salvati ricalcolati coi pesi nuovi ({r['tabellini']} righe, Bridges {fp_db})")
_scrivi()
HC.ricalcola_fp("2025")
ok(float(db.q("SELECT fp FROM nba_tabellini WHERE partita = '401810723' AND nome = 'Mikal Bridges'", one=True)["fp"]) == 41.25,
   "di nuovo i pesi del regolamento: 41,25")
json.dump(_orig, open(SP, "w"))
db.q("TRUNCATE nba_tabellini, nba_infortuni, nba_atleti, nba_partite, lega_status_validi")
