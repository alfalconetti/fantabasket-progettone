import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""loucabot v13: calcolo definitivo di una giornata dai quintetti congelati e dalle panchine di
IPanchinari, foglio "Calcolo GN" (le formule devono dare gli stessi numeri del bot: il foglio si
ricalcola con LibreOffice e si confronta), proposta, convalida, risultati sul Calendario."""
import asyncio, csv, importlib.util, io, json, os, shutil, subprocess, tempfile, types
from datetime import date, datetime, timedelta, timezone
import db, config, calcolo, risultati as R

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
spec = importlib.util.spec_from_file_location("ipadb", os.path.join(ROOT, "fantabasket-ipanchinari", "db.py"))

ipadb = importlib.util.module_from_spec(spec); spec.loader.exec_module(ipadb)
db.init_db(); ipadb.init_db()
db.q("TRUNCATE nba_tabellini, nba_infortuni, nba_atleti, lega_giornate, lega_partite, nba_partite, lega_risultati, "
     "lega_calcoli, lega_calcoli_storico, lega_status_validi")
db.q("TRUNCATE ipa_formazioni, ipa_panchine, ipa_stato_giornata")
import congelamento as _CGm; _CGm.migra(); db.q("TRUNCATE lega_controlli_notte")
import live as _LVm; _LVm.migra()                      # lega_live serve già a /giornata (su un database di prova nuovo non c'era ancora)
S = config.stagione()
N = 7
DAL, AL = date(2026, 11, 10), date(2026, 11, 12)

# giocatori dell'anagrafica con id ESPN (r1…r40); i ruoli della panchina sono quelli congelati
for _t in ("cambi_ruolo", "contratti"):                       # avanzi di una prova interrotta
    db.q(f"DELETE FROM {_t} WHERE giocatore_id IN (SELECT id FROM giocatori WHERE espn_id LIKE 'r%%' AND nome_common LIKE 'Prova %%')")
db.q("DELETE FROM giocatori WHERE espn_id LIKE 'r%%' AND nome_common LIKE 'Prova %%'")   # avanzi di una prova interrotta
gid = {}
for i in range(1, 41):
    gid[i] = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
                  (f"Prova {i}", f"Prova {i}", f"prova {i}", f"r{i}"), one=True)["id"]

def partita(pid, giorno, casa, trasf, stato="STATUS_FINAL"):
    db.salva_partite_nba([{"espn_id": pid, "stagione": S, "tipo": 2, "data_et": giorno, "casa": casa, "trasferta": trasf,
                           "inizio": datetime(giorno.year, giorno.month, giorno.day, 23, 0, tzinfo=timezone.utc), "stato": stato}])

def tab(pid, righe):
    db.salva_tabellino(pid, [{"partita": pid, "atleta": a, "nome": a, "squadra": sq, "titolare": True, "giocato": minuti is not None,
                              "minuti": minuti or 0, "pts": 0, "fgm": 0, "fga": 0, "tpm": 0, "tpa": 0, "ftm": 0, "fta": 0, "oreb": 0,
                              "dreb": 0, "ast": 0, "stl": 0, "blk": 0, "tov": 0, "pf": 0, "fp": fp or 0} for a, sq, fp, minuti in righe])

# stagione prima della giornata (per le medie)
partita("v1", date(2026, 11, 1), "IND", "NOP"); tab("v1", [("r5", "IND", 40, 30), ("r15", "NOP", 20, 30), ("r30", "NOP", 18, 30)])
partita("v2", date(2026, 11, 3), "IND", "MIA"); tab("v2", [("r5", "IND", 36, 30), ("r16", "IND", 22, 30)])
# la giornata: tre notti; IND e NOP non giocano (a media)
partita("g1", DAL, "NYK", "BOS"); partita("g2", DAL + timedelta(days=1), "NYK", "PHX"); partita("g3", AL, "BOS", "PHX")
partita("g4", DAL, "MEM", "UTA")
partita("g5", AL, "NYK", "MIA")   # r1: tre notti, 30 20 21 → media 23,67 → all'ottavo 23,625
tab("g1", [("r1", "NYK", 30, 30), ("r2", "NYK", 25, 30), ("r3", "BOS", 18, 30), ("r11", "NYK", 24, 30), ("r12", "BOS", 21, 30),
           ("r13", "BOS", 0, 22), ("r6", "NYK", 12, 20), ("r21", "NYK", 27, 30), ("r22", "BOS", 33, 30)])
tab("g2", [("r1", "NYK", 20, 30), ("r4", "PHX", 35, 30), ("r11", "NYK", 14, 30), ("r14", "PHX", 28, 30),
           ("r6", "NYK", 0, 0), ("r21", "NYK", 31, 30), ("r24", "PHX", 15, 30), ("r7", "PHX", 9, 15)])
tab("g3", [("r3", "BOS", 22, 30), ("r4", "PHX", 15, 30), ("r12", "BOS", 19, 30), ("r14", "PHX", 30, 30), ("r13", "BOS", 10, 25),
           ("r22", "BOS", 29, 30), ("r24", "PHX", 17, 30), ("r8", "BOS", 6, 12)])
tab("g5", [("r1", "NYK", 21, 30)])
tab("g4", [("r9", "UTA", 11, 25), ("r10", "MEM", None, None), ("r23", "UTA", 26, 30), ("r25", "MEM", 12, 30), ("r26", "UTA", 8, 18)])
# snapshot: r10 (MEM, gioca) Out tutta la giornata → FADD; r5 (IND, a media) Out tutta la giornata → FADD; r16 sano
for d in (DAL, DAL + timedelta(days=1), AL):
    db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, stato, preso) VALUES (%s, 'r10', 'r10', 'Out', %s), (%s, 'r5', 'r5', 'Out', %s)",
         (d, datetime(d.year, d.month, d.day, 18, 0, tzinfo=timezone.utc), d, datetime(d.year, d.month, d.day, 18, 0, tzinfo=timezone.utc)))

db.q("INSERT INTO lega_giornate (stagione, numero, dal, al) VALUES (%s, %s, %s, %s)", (S, N, DAL, AL))
db.q("INSERT INTO lega_partite (stagione, giornata, casa, trasferta) VALUES (%s, %s, 'team01', 'team02'), (%s, %s, 'team03', 'team04')",
     (S, N, S, N))

def schiera(team, q, panca):
    for ruolo, i in zip(R.RUOLI, q):
        db.q("INSERT INTO ipa_formazioni (stagione, giornata, team_id, ruolo, giocatore_id) VALUES (%s, %s, %s, %s, %s)",
             (S, N, team, ruolo, gid[i] if i else None))
    if panca is not None:
        ipadb.salva_panchina(S, N, team, None, [{"giocatore_id": gid[i], "testo": f"P{i}", "ruolo": r} for i, r in panca])

# Alfa: r10 PG (MEM) Out → FADD con r6 (PG); r6 ha uno 0 con 0 minuti il 11/11 (non conta)
schiera("team01", [10, 2, 3, 4, 9], [(7, "SF"), (6, "PG"), (8, "C"), (16, "PF"), (15, "SG")])
# Beta: tutti giocano; r13 ha uno 0 con dei minuti (conta)
schiera("team02", [11, 12, 13, 14, 1], [(21, "PG"), (22, "SG"), (24, "SF"), (23, "PF"), (25, "C")])
# Gamma: r5 PG (IND, a media) Out tutta la giornata → FADD anche se IND non gioca; r30 (NOP) a media
# in fondo alla panchina r21, che è anche titolare (quintetto copiato da Yahoo): esce dalla panchina
schiera("team03", [5, 21, 22, 24, 23], [(30, "SG"), (16, "PG"), (26, "C"), (21, "PG")])
# Delta: niente panchina (avviso), un ruolo vuoto
schiera("team04", [25, 26, None, 9, 12], None)
db.q("INSERT INTO ipa_stato_giornata (stagione, giornata, chiusa) VALUES (%s, %s, NOW())", (S, N))

ok(R.giornata_chiusa(S, N), "giornata chiusa su IPanchinari: si può calcolare")
# ── formazioni sul foglio di controllo appena congelate (prima del calcolo) ──
import formazioni_foglio as FF
FF.migra(); db.q("TRUNCATE lega_foglio_formazioni")
_t0 = datetime(2026, 11, 10, 23, 0, tzinfo=timezone.utc)
db.q("UPDATE lega_giornate SET prima_partita = %s WHERE stagione = %s AND numero = %s", (_t0, S, N))
_inviati = []
async def _gas_ff(payload):
    _inviati.append(payload); return {"ok": True}
# il giorno NBA di «adesso» è quello di _t0 (sera del 10/11): senza, dall'11/11 vero la prima notte risulta finita
import calcolo as _CAff
_oggi_vero = _CAff.oggi_et
_CAff.oggi_et = lambda: date(2026, 11, 10)
ff = asyncio.run(FF.aggiorna(ora=_t0 + timedelta(hours=1), manda=_gas_ff))
_CAff.oggi_et = _oggi_vero
_tab = _inviati[0]["righe"] if _inviati else []
_cel = [c for r in _tab for c in r]
ok(len(ff) == 1 and _inviati[0]["nome"] == f"Calcolo G{N}" and "Q-PG" in _cel and "P1" in _cel and "panchina non mandata" in _cel
   and any("questa posizione vale 0" in str(x) for x in _cel) and not any(str(x).startswith("=") for x in _cel),
   "alla scadenza: tab «Calcolo GN» coi soli schierati (quintetti, panchine in ordine), niente formule")
ok(asyncio.run(FF.aggiorna(ora=_t0 + timedelta(hours=1), manda=_gas_ff)) == [] and len(_inviati) == 1, "niente cambi: non riscrive")
db.q("UPDATE ipa_formazioni SET giocatore_id = %s WHERE stagione = %s AND giornata = %s AND team_id = 'team01' AND ruolo = 'C'",
     (gid[16], S, N))
ff2 = asyncio.run(FF.aggiorna(ora=_t0 + timedelta(hours=2), manda=_gas_ff))
ok(len(ff2) == 1 and "aggiornate" in ff2[0] and len(_inviati) == 2, "un admin corregge una formazione: il tab si riscrive")
db.q("UPDATE ipa_formazioni SET giocatore_id = %s WHERE stagione = %s AND giornata = %s AND team_id = 'team01' AND ruolo = 'C'",
     (gid[9], S, N))
# ── foglio provvisorio a metà giornata (alle 10 dei giorni in mezzo; Luca, 23/10) ──
import calcolo as _CA
_oggi_vero = _CA.oggi_et
_CA.oggi_et = lambda: DAL                                  # primo giorno: nessuna notte finita
ok(asyncio.run(FF.parziali(ora=_t0 + timedelta(hours=3), manda=_gas_ff, scarica=False)) == [], "prima notte non ancora finita: niente foglio provvisorio")
_CA.oggi_et = lambda: DAL + timedelta(days=1)              # finita la prima notte
_n0 = len(_inviati)
_fp = asyncio.run(FF.parziali(ora=_t0 + timedelta(hours=3), manda=_gas_ff, scarica=False))
_tp = _inviati[-1]["righe"] if len(_inviati) > _n0 else []
ok(len(_fp) == 1 and f"fino al {DAL:%d/%m}" in _fp[0] and "PROVVISORIO" in str(_tp[0][0]) and f"notti fino al {DAL:%d/%m}" in str(_tp[0][0])
   and any(str(x).startswith("=") for r in _tp for x in r),
   "dopo la prima notte: tab col calcolo (formule) e PROVVISORIO nel titolo, notti fino a ieri")
ok(asyncio.run(FF.aggiorna(ora=_t0 + timedelta(hours=3), manda=_gas_ff)) == [], "dopo il provvisorio il job delle formazioni non lo sovrascrive")
db.q("UPDATE ipa_formazioni SET giocatore_id = %s WHERE stagione = %s AND giornata = %s AND team_id = 'team01' AND ruolo = 'C'",
     (gid[16], S, N))
_ff3 = asyncio.run(FF.aggiorna(ora=_t0 + timedelta(hours=4), manda=_gas_ff))
ok(len(_ff3) == 1 and "provvisorio" in _ff3[0] and "PROVVISORIO" in str(_inviati[-1]["righe"][0][0]),
   "correzione di un admin a giornata iniziata: il tab si riscrive col calcolo provvisorio, non con le sole formazioni")
db.q("UPDATE ipa_formazioni SET giocatore_id = %s WHERE stagione = %s AND giornata = %s AND team_id = 'team01' AND ruolo = 'C'",
     (gid[9], S, N))
_CA.oggi_et = _oggi_vero
db.q("UPDATE lega_giornate SET prima_partita = NULL WHERE stagione = %s AND numero = %s", (S, N))

# ── panchinario ceduto prima della scadenza: esce dalla panchina, gli altri scalano (v34) ──
_scad = datetime(2026, 11, 10, 23, 0, tzinfo=timezone.utc)
db.q("UPDATE lega_giornate SET prima_partita = %s WHERE stagione = %s AND numero = %s", (_scad, S, N))
db.q("DELETE FROM transazioni WHERE note = 'prova ceduti'")
for _g, _mov in [(gid[7], [("signed", None, "team01", 30), ("trade", "team01", "team02", 1)]),     # ceduto prima
                 (gid[6], [("signed", None, "team01", 30), ("trade", "team01", "team02", -1)]),    # ceduto dopo la scadenza
                 (gid[2], [("signed", None, "team01", 30), ("cut", "team01", None, 2)])]:         # titolare tagliato prima
    for _tipo, _da, _a, _ore_prima in _mov:
        db.q("INSERT INTO transazioni (tipo, oggetto, giocatore_id, team_id_da, team_id_a, stagione, timestamp, note) "
             "VALUES (%s, 'giocatore', %s, %s, %s, %s, %s, 'prova ceduti')", (_tipo, _g, _da, _a, S, _scad - timedelta(hours=_ore_prima)))
_c = R.calcola(S, N)
_alfa = next(r for r in _c["risultati"] if "team01" in (r["casa"], r["trasferta"]))
_sa = _alfa["sc"] if _alfa["casa"] == "team01" else _alfa["st"]
_nomi = R._giocatori([gid[7], gid[6], gid[2]], S)
_at = {x["atleta"] for x in _sa["panchina"] + _sa["titolari"]}   # r6 entra con la FADD
ok(_nomi[gid[7]]["espn_id"] not in _at and _nomi[gid[6]]["espn_id"] in _at,
   "panchinario ceduto prima della scadenza: fuori dalla panchina; ceduto dopo: conta per la vecchia squadra")
ok(any("ceduto prima della scadenza" in a and _nomi[gid[7]]["nome_common"] in a and "penalità" in a for a in _c["avvisi"]),
   "avviso agli admin: ceduto in panchina (penalità)")
ok(any("titolare non più in squadra alla scadenza" in a and _nomi[gid[2]]["nome_common"] in a for a in _c["avvisi"]),
   "titolare tagliato prima della scadenza: avviso (si corregge da Yahoo)")
_gr = R.griglia(_c)
_rig = [r for r in _gr["righe"] if len(r) > 3 and r[3] == _nomi[gid[7]]["nome_common"]]
ok(_rig and "ceduto prima della scadenza" in str(_rig[0][-1]), "foglio di controllo: riga del ceduto con la nota")
_ff = FF.griglia(S, N)
ok(any("ceduto prima della scadenza" in str(c) for r in _ff["righe"] for c in r)
   and any("non più in squadra alla scadenza" in str(c) for r in _ff["righe"] for c in r),
   "tab delle formazioni: ceduti segnati")
db.q("DELETE FROM transazioni WHERE note = 'prova ceduti'")
db.q("UPDATE lega_giornate SET prima_partita = NULL WHERE stagione = %s AND numero = %s", (S, N))
c = R.calcola(S, N)
r1, r2 = c["risultati"]
ok(r1["sc"]["fadd"] and r1["sc"]["fadd"]["esce"]["atleta"] == "r10" and r1["sc"]["fadd"]["entra"]["atleta"] == "r6",
   "FADD: titolare Out tutta la giornata mentre la sua squadra gioca")
ok(c["punti"]["r6"]["fp"] == 12, "uno 0 con 0 minuti non fa media (r6: 12 e 0 senza minuti → 12)")
ok(c["punti"]["r13"]["fp"] == 5, f"uno 0 con dei minuti fa media (r13: 0 in 22 minuti e 10 → {c['punti']['r13']['fp']})")
ok(r2["sc"]["fadd"] and r2["sc"]["fadd"]["esce"]["atleta"] == "r5" and r2["sc"]["fadd"]["entra"]["atleta"] == "r16",
   "FADD anche se la squadra del titolare non gioca (a media) e lui è indisponibile")
ok(c["punti"]["r30"]["come"] == "media" and c["punti"]["r30"]["fp"] == 18, "squadra a media, disponibile: media della stagione")
ok(any("Delta: panchina non mandata" in a for a in c["avvisi"]) and any("Delta: quintetto incompleto (Q-SF)" in a for a in c["avvisi"]),
   "avvisi: panchina mancante e quintetto incompleto")
ok([x["atleta"] for x in r2["sc"]["panchina"]] == ["r30", "r26", "r21"] and r2["sc"]["panchina"][2]["fp"] == 0
   and any("Gamma: titolare e anche in panchina: Prova 21" in a for a in c["avvisi"]),
   "dopo la FADD la panchina di Gamma scala; r21, titolare e anche in panchina, resta al suo posto e vale 0 (con l'avviso)")
ok(r1["supplementari"] == 1 and r1["supp_casa"] == 9 and r1["supp_trasferta"] == 29,
   f"partita 1 ai supplementari: soli punti dei supplementari {r1['punti_casa']} {r1['punti_trasferta']} {r1['supp_casa']} {r1['supp_trasferta']}")

# ── il foglio rifà i conti del bot ──
from numeri import ottavi, testo as tp
ok([ottavi(x) for x in (0.01, 0.26, 10 / 3, -0.0625, 0.4375)] == [0.0, 0.25, 3.375, -0.125, 0.5]
   and [tp(x) for x in (0.125, 0.375, 0.625, 0.875, -3.375)] == ["0,13", "0,38", "0,63", "0,88", "-3,38"],
   "all'ottavo: solo ,00 ,13 ,25 ,38 ,50 ,63 ,75 ,88 (la metà per eccesso, come ROUND dei fogli)")
ok(c["punti"]["r1"]["fp"] == 23.625, f"tre notti: media all'ottavo ({c['punti']['r1']['fp']})")
ok(all(float(v) * 8 == int(float(v) * 8) for v in [p["fp"] for p in c["punti"].values()] + [r1["punti_casa"], r1["punti_trasferta"]]),
   "punteggi e totali del calcolo: multipli di 0,125")
gr = R.griglia(c)
ok(R.payload_foglio(gr)["congela"] == {"righe": 0, "colonne": 0}, "niente righe né colonne bloccate (e si sbloccano quelle dei tab vecchi)")
ok(all(len(x) == len(gr["righe"][0]) for k in ("righe", "sfondi", "testi", "pesi", "formati") for x in gr[k])
   and len(gr["righe"]) == len(gr["sfondi"]) == len(gr["formati"]), "matrici della stessa forma per il gas")
if shutil.which("soffice"):
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active
    for i, riga in enumerate(gr["righe"], 1):
        for j, v in enumerate(riga, 1):
            if v != "":
                ws.cell(row=i, column=j, value=v)
    d = tempfile.mkdtemp()
    wb.save(os.path.join(d, "c.xlsx"))
    subprocess.run(["soffice", "--headless", "--convert-to", "csv", "--outdir", d, os.path.join(d, "c.xlsx")],
                   capture_output=True, timeout=180)
    foglio = list(csv.reader(io.open(os.path.join(d, "c.csv"), encoding="utf-8", errors="replace")))
    shutil.rmtree(d, ignore_errors=True)
    num = lambda x: round(float(x), 6) if x not in ("", None) else None
    ris_foglio = [foglio[i] for i in range(4, 4 + len(c["risultati"]))]
    for k, (rb, rf) in enumerate(zip(c["risultati"], ris_foglio), 1):
        vince_bot = config.nome(rb["casa"]) if rb["vince"] == "casa" else config.nome(rb["trasferta"])
        ok((num(rf[2]), num(rf[4]), int(float(rf[5])), rf[8]) == (rb["punti_casa"], rb["punti_trasferta"], rb["supplementari"], vince_bot)
           and (num(rf[6]), num(rf[7])) == (rb["supp_casa"], rb["supp_trasferta"]),
           f"partita {k}: il foglio dà gli stessi risultati del bot {rf[:9]} / {rb['punti_casa']} {rb['punti_trasferta']} "
           f"{rb['supplementari']} {rb['supp_casa']} {rb['supp_trasferta']} {vince_bot}")
    ip = gr["colonne"]["punteggio"]
    nomi = {f"Prova {i}": f"r{i}" for i in range(1, 41)}
    doppio = lambda r: r[1].startswith("P") and ("tolto dalla panchina" in r[-1] or "questa posizione vale 0" in r[-1])
    diversi = [(r[3], r[ip], c["punti"][nomi[r[3]]]["fp"]) for r in foglio if len(r) > ip and r[3] in nomi and not doppio(r)
               and num(r[ip]) != c["punti"][nomi[r[3]]]["fp"]]
    ok(not diversi, f"punteggio di ogni giocatore: foglio = bot {diversi[:3]}")
    dd = [r for r in foglio if len(r) > ip and r[3] == "Prova 21" and doppio(r)]
    ok(len(dd) == 1 and num(dd[0][ip]) == 0, f"foglio: il titolare che è anche in panchina, lì vale 0 (e tiene la sua posizione) {dd}")
else:
    print("⚠️ LibreOffice non c'è: confronto col foglio saltato")

async def _gas(payload):
    return {"ok": True, "tab": payload["nome"], "righe": len(payload["righe"]), "errori": 3, "sintassi": "punto e virgola"}
ok("3 formule danno #ERROR!" in asyncio.run(R.scrivi_foglio(c, manda=_gas)), "se il gas trova formule in errore, il bot lo dice")
async def _gas_ok(payload):
    ok(payload["action"] == "calcolo" and payload["nome"] == "Calcolo G7" and payload["formati"]
       and all(f["range"][0].isalpha() for f in payload["formati"]), "payload per il gas: tab, formati come intervalli")
    return {"ok": True, "tab": payload["nome"], "righe": len(payload["righe"]), "errori": 0, "sintassi": "virgole"}
ok(asyncio.run(R.scrivi_foglio(c, manda=_gas_ok)).startswith("tab «Calcolo G7» scritto"), "tab scritto senza errori")

# ── proposta e convalida ──
v = R.salva_calcolo(c)
ok(v == 1 and db.q("SELECT stato FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (S, N), one=True)["stato"] == "da_convalidare",
   "proposta salvata, da convalidare")
ok(R.salva_calcolo(c) == 2, "ricalcolo: versione 2")
R.convalida(S, N, 900)
lr = db.q("SELECT * FROM lega_risultati WHERE stagione = %s AND giornata = %s ORDER BY casa", (S, N), many=True)
ok(len(lr) == 2 and all(x["convalidato"] for x in lr) and float(lr[0]["punti_casa"]) == r1["punti_casa"],
   "convalida: risultati in lega_risultati (quelli che vanno sul Calendario)")
# storico del calcolo (v6.9.0): ogni versione resta, con la convalida e cosa cambia tra una e l'altra
_st = R.storico(S, N)
ok([x["versione"] for x in _st] == [1, 2] and _st[1]["convalidato"] and not _st[0]["convalidato"],
   "storico del calcolo: tutte le versioni, segnata quella convalidata")
import copy as _cp
_c99 = _cp.deepcopy(c); _c99["giornata"] = dict(c["giornata"], numero=99)
R.salva_calcolo(_c99)
R.salva_calcolo(_c99)
_c99["risultati"][0]["punti_casa"] = float(_c99["risultati"][0]["punti_casa"]) + 10
R.salva_calcolo(_c99)
_ts = R.testo_storico(S, 99)
ok("<b>v1</b>" in _ts and "prima versione" in _ts and "stessi risultati della versione prima" in _ts
   and "<b>v3</b>" in _ts and _ts.count("punti ") == 1 and "→ <b>" in _ts,
   "/storico_calcolo: per ogni versione cosa cambia rispetto alla precedente\n" + _ts)
_rs = []
class _MsgS:
    async def reply_text(self, t, **k): _rs.append(t)
import handlers_risultati as HR
asyncio.run(HR.cmd_storico_calcolo(types.SimpleNamespace(effective_message=_MsgS(), effective_user=types.SimpleNamespace(id=config.admin_ids()[0])),
                                   types.SimpleNamespace(args=["G99"])))
ok(_rs and "Storico del calcolo · giornata 99" in _rs[0], "/storico_calcolo G99 (admin)")
db.q("DELETE FROM lega_calcoli WHERE giornata = 99"); db.q("DELETE FROM lega_calcoli_storico WHERE giornata = 99")
import handlers as _H
_risp = []
class _Msg:
    async def reply_text(self, t, **k): _risp.append(t)
_upd = types.SimpleNamespace(effective_message=_Msg(), effective_user=types.SimpleNamespace(id=1))
asyncio.run(_H._mostra_giornata(_upd, db.giornata(S, N)))
from numeri import testo as _tp
ok(f"{_tp(lr[0]['punti_casa'])} – {_tp(lr[0]['punti_trasferta'])}" in _risp[0] and "<b>" in _risp[0].split("\n\n", 1)[1]
   and "supp." in _risp[0], "/giornata: risultati convalidati, vincente in grassetto, supplementari " + _risp[0][-300:])
ok(_H._argomenti(["7", "Beta"]) == (7, "Beta") and _H._argomenti(["buffalo", "brownies"]) == (None, "buffalo brownies"),
   "/calendario: numero e squadra in qualsiasi ordine")
t_beta = _H._squadra(_upd, "team02")[0]
ok(t_beta and t_beta["id"] == "team02" and _H._squadra(_upd, "GA")[0]["id"] == "team01"
   and _H._squadra(_upd, "zzzz")[1], "squadra per id, per nome del GM; non trovata: lo dice")
tf = _H.testo_calendario_full(S, t_beta)
rb = lr[0] if lr[0]["trasferta"] == "team02" or lr[0]["casa"] == "team02" else lr[1]
mio = rb["punti_trasferta"] if rb["trasferta"] == "team02" else rb["punti_casa"]
ok(f"G{N} ·" in tf and _tp(mio) in tf and ("✅ V" in tf or "❌ S" in tf) and "Calendario di Beta" in tf,
   "/calendario_full: tutte le giornate della squadra, col risultato (i suoi punti prima) " + tf)
t = R.testo(c, 2)
ok("Giornata 7 calcolata</b> (ricalcolo 1)" in t and "FADD: esce Prova 10, entra Prova 6" in t and "Delta: panchina non mandata" in t,
   "messaggio per il gruppo admin: risultati, FADD, avvisi")
# in fondo alla proposta i titolari rimasti a 0 senza FADD, da controllare a mano (Luca, 31/10: caso Kawhi)
import copy as _cpz
_cz = _cpz.deepcopy(c)
_tz = _cz["risultati"][0]["sc"]["titolari"]
_tz[1] = {**_tz[1], "fp": 0.0, "come": "zero", "nota": "non ha giocato", "nome": "Kawhi Prova", "fadd": False}
_tzt = R.testo(_cz, 1)
ok("Titolari a 0 senza FADD</b> (1): da controllare se DNP per scelta tecnica o infortunio" in _tzt and "• Kawhi Prova (" in _tzt
   and f"/set_valid_status GIOCATORE {N}" in _tzt and "Prova 10" not in _tzt.split("Titolari a 0")[1],
   "proposta: in fondo i titolari a 0 senza FADD (non chi è uscito con la FADD), con il comando per correggerli\n" + _tzt[-400:])
ok(not R.titolari_a_zero({"risultati": [{**r, "sc": {**r["sc"], "titolari": [x for x in r["sc"]["titolari"] if x.get("come") != "zero"]},
                                         "st": {**r["st"], "titolari": [x for x in r["st"]["titolari"] if x.get("come") != "zero"]}}
                                        for r in c["risultati"]]}),
   "proposta: nessun titolare a 0, nessuna sezione")
# v7.29.0 (Luca, 25/11): non chi avrebbe la FADD ma non ha un panchinaro del ruolo (già negli avvisi accanto al punteggio)
_tz[1] = {**_tz[1], "fadd_senza_panchinaro": "Out"}
ok(not R.titolari_a_zero(_cz) and "Titolari a 0" not in R.testo(_cz, 1), "0 da controllare: non chi è senza panchinaro del ruolo")
# v8.25.0 (Luca, 14/12): gli schierati Out a media (titolari, panchinari, chi è uscito con la FADD) in una sezione loro
_cf = _cpz.deepcopy(c)
_sf = _cf["risultati"][0]["sc"]
_sf["titolari"][2] = {**_sf["titolari"][2], "fp": 0.0, "come": "zero", "nome": "Tit Fuori", "fuori": "Out", "fadd": False}
_sf["panchina"][0] = {**_sf["panchina"][0], "fp": 0.0, "come": "zero", "nome": "Pan Fuori", "fuori": "Suspension"}
_sf["fadd"] = {"esce": {"atleta": "x9", "nome": "Esce Fuori", "fuori": "Out"}, "entra": {"atleta": "x8", "nome": "Entra"}, "motivo": "Out"}
_ff = R.fuori_a_media(_cf)
ok([(f["nome"], f["dove"], f["stato"]) for f in _ff if f["team"] == _cf["risultati"][0]["casa"]] == [("Tit Fuori", "titolare", "Out"), ("Esce Fuori", "titolare, sostituito con la FADD", "Out"),
                                                       ("Pan Fuori", "panchina 1", "Suspension")], f"Out a media: titolari, chi esce con la FADD, panchina {_ff}")
_ft = R.testo(_cf, 1)
ok(f"Out a media</b> ({len(_ff)})" in _ft and "• Tit Fuori (" in _ft and "• Pan Fuori (" in _ft
   and "Titolari a 0" not in _ft and "Out a media" in R.testo_breve(_cf), "proposta: sezione Out a media, non doppia nei titolari a 0\n" + _ft[-500:])
for _r in _cf["risultati"]:
    for _sq in (_r["sc"], _r["st"]):
        _sq["fadd"] = None
        for _x in _sq["titolari"] + _sq["panchina"]:
            _x.pop("fuori", None)
ok(not R.fuori_a_media(_cf) and "Out a media" not in R.testo(_cf, 1), "nessuno Out a media: nessuna sezione")
_cl = _cpz.deepcopy(c)
_cl["risultati"][0].update(punti_casa=100.0, punti_trasferta=90.0, supplementari=0)
_cl["risultati"][1].update(punti_casa=100.0, punti_trasferta=89.875)
_tcl = R.testo(_cl, 1)
ok([r is _cl["risultati"][0] for r in R.close(_cl)] == [True] and "Partite close</b> (entro 10 punti" in _tcl
   and "100,00–90,00" in _tcl.split("Partite close")[1], f"partite close: entro 10 punti compresi ({_tcl.split('Partite close')[1][:120]})")
_tb = R.testo_breve(_cl, 2, "https://t.me/+audit")
ok("da convalidare" in _tb and "(ricalcolo 1)" in _tb and "Partite close" in _tb and 'href="https://t.me/+audit"' in _tb
   and "FADD: esce" not in _tb, "proposta breve: da convalidare, close, link al gruppo di audit, niente dettagli")

# ── proposta al gruppo admin, convalida coi bottoni, controllo delle 10 ──
import json as _json, handlers_risultati as HR
G = _json.load(open(config.GLOBALS_PATH)); G["admin_group_id"] = -2; G["log_channel_id_louca"] = -3
_json.dump(G, open(config.GLOBALS_PATH, "w"))
db.q("DELETE FROM lega_calcoli"); db.q("DELETE FROM lega_calcoli_storico"); db.q("DELETE FROM lega_risultati")
from shared import azioni as _A; _A.migra(db.q); db.q("DELETE FROM registro_azioni WHERE bot = 'louca'")
class Bot:
    def __init__(s): s.mandati, s.n = [], 100
    async def send_message(s, chat_id, text, **k):
        s.n += 1; s.mandati.append({"chat_id": chat_id, "text": text, "id": s.n, **k}); return types.SimpleNamespace(message_id=s.n)
    async def edit_message_reply_markup(s, **k): s.mandati.append({"tolti_bottoni": k.get("message_id")})
BOT = Bot()
# v6.17.0: notte senza partite niente sul log; fuori stagione i controlli della notte non girano
_bv = Bot()
ok(asyncio.run(HR.controllo_notte(_bv, date(2026, 7, 15))) == "nessuna partita" and not _bv.mandati,
   "controllo finale di una notte senza partite: niente sul log")
_fase = config.fase()
_Gf = _json.load(open(config.GLOBALS_PATH)); _Gf["fase"] = "offseason-rinnovi"; _json.dump(_Gf, open(config.GLOBALS_PATH, "w"))
_ctx = types.SimpleNamespace(bot=_bv)
asyncio.run(HR.job_controllo_finale(_ctx)); asyncio.run(HR.job_primo_controllo(_ctx))
ok(not config.snapshot_attivi() and not _bv.mandati, "fuori stagione: controllo finale e primo controllo non girano")
_Gf["fase"] = _fase; _json.dump(_Gf, open(config.GLOBALS_PATH, "w"))
asyncio.run(HR.esegui(BOT, S, N))
prop = [x for x in BOT.mandati if x.get("chat_id") == -2]
ok(len(prop) == 1 and "Giornata 7 calcolata" in prop[0]["text"] and "non configurato" in prop[0]["text"]
   and [b.callback_data for r in prop[0]["reply_markup"].inline_keyboard for b in r] == [f"rc:ok:{N}:1", f"rc:re:{N}"],
   "alle 7:45: proposta al gruppo admin con Convalida e Ricalcola (foglio non configurato: lo dice)")
asyncio.run(HR.esegui(BOT, S, N, "prova"))
# /giornata e /risultati di una giornata calcolata e non convalidata: i risultati calcolati, in attesa della convalida
import handlers as _HGx, nba as _NBx
_vo = _NBx.oggi_et; _NBx.oggi_et = lambda: db.giornata(S, N)["al"] + timedelta(days=1)
_vg2 = []
class _MsgG2:
    async def reply_text(self, t, **k): _vg2.append(t)
asyncio.run(_HGx.cmd_risultati(types.SimpleNamespace(effective_message=_MsgG2(), effective_user=types.SimpleNamespace(id=900)),
                              types.SimpleNamespace(args=[str(N)], bot=None)))
_NBx.oggi_et = _vo
ok(_vg2 and "risultati calcolati, in attesa della convalida di un admin" in _vg2[0] and "ufficiali quando un admin li convalida" in _vg2[-1],
   "/giornata di una giornata calcolata e non convalidata: i risultati calcolati, detto chiaramente")
ok({"tolti_bottoni": prop[0]["id"]} in BOT.mandati and any("Superata dal ricalcolo" in x.get("text", "") for x in BOT.mandati),
   "ricalcolo: la proposta vecchia perde i bottoni e rimanda alla nuova")
class Q:
    def __init__(s, data): s.data, s.risposte, s.message = data, [], types.SimpleNamespace(chat_id=-2, message_id=1)
    async def answer(s, t=None, show_alert=False): s.risposte.append(t)
    async def edit_message_reply_markup(s, **k): pass
def premi(uid, data):
    q = Q(data); u = types.SimpleNamespace(callback_query=q, effective_user=types.SimpleNamespace(id=uid, full_name="Admin"))
    asyncio.run(HR.cb_risultati(u, types.SimpleNamespace(bot=BOT, application=None))); return q
ok(premi(101, f"rc:ok:{N}:2").risposte == ["Solo admin."], "convalida: solo admin")
ok("non è più valida" in premi(900, f"rc:ok:{N}:1").risposte[-1], "il bottone di una proposta superata non convalida")
# v7.43.0 (Luca, 29/11): prima della convalida i quintetti controllati da un admin; se no l'elenco e «Convalida lo stesso»
if db.q("SELECT to_regclass('ipa_controlli') IS NOT NULL AND to_regclass('ipa_solo_bot') IS NOT NULL AS c", one=True)["c"]:
    db.q("DELETE FROM ipa_controlli WHERE stagione = %s AND giornata = %s", (S, N))
    _mc = HR.controlli_mancanti(S, N)
    _q0 = premi(900, f"rc:ok:{N}:2")
    _avv = [x for x in BOT.mandati if "non convalidata" in x.get("text", "")]
    _kb = [b.callback_data for r in _avv[-1]["reply_markup"].inline_keyboard for b in r] if _avv and _avv[-1].get("reply_markup") else []
    ok(_mc and _avv and _kb == [f"rc:ok:{N}:2:forza"] and "non è consigliato" in _avv[-1]["text"]
       and not db.q("SELECT COUNT(*) AS n FROM lega_risultati WHERE stagione = %s AND giornata = %s AND convalidato IS NOT NULL", (S, N), one=True)["n"],
       f"convalida con quintetti non controllati: ferma, l'elenco nel gruppo e «Convalida lo stesso» ({_mc}, {_kb})")
    ok("Quintetti non ancora controllati" in HR.testo_mancanti(S, N), "la proposta dice quali quintetti mancano")
    for _t in _mc[1:]:
        db.q("INSERT INTO ipa_controlli (stagione, giornata, team_id, da, da_nome) VALUES (%s, %s, %s, 900, 'Adm')", (S, N, _t))
    _sb = db.q("INSERT INTO ipa_solo_bot (team_id, dal) VALUES (%s, NOW() - INTERVAL '400 days') RETURNING id", (_mc[0],), one=True)["id"]
    ok(HR.controlli_mancanti(S, N) == [] and HR.testo_mancanti(S, N) == "", "controllate tutte (le «solo bot» non servono): niente avviso")
    db.q("DELETE FROM ipa_solo_bot WHERE id = %s", (_sb,))
    db.q("INSERT INTO ipa_controlli (stagione, giornata, team_id, da, da_nome) VALUES (%s, %s, %s, 900, 'Adm')", (S, N, _mc[0]))
premi(900, f"rc:ok:{N}:2")
ok(db.q("SELECT COUNT(*) AS n FROM lega_risultati WHERE stagione = %s AND giornata = %s AND convalidato IS NOT NULL", (S, N), one=True)["n"] == 2
   and any("convalidata da Admin" in x.get("text", "") for x in BOT.mandati), "convalida: risultati salvati, conferma nel gruppo")
_tk = [x.get("text", "") for x in BOT.mandati if "Tanking a consuntivo" in x.get("text", "")]
ok(_tk and "non riuscito" not in _tk[-1] and db.q("SELECT COUNT(*) AS n FROM lega_tanking WHERE stagione = %s AND giornata = %s", (S, N), one=True)["n"] == 4,
   "convalida: tanking a consuntivo al gruppo admin e nello storico " + (_tk[-1][:300] if _tk else ""))
# senza cambiare ruoli (Luca, 07/11): con tutti di ruolo C, la formazione migliore riempie solo il posto da C
for _i in (1, 2, 3):
    db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) "
         "VALUES (%s, 'team01', 1, 1, %s, 'normale', TRUE)", (gid[_i], S))
    db.q("INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_a, stagione, tipo) VALUES (%s, 'team01', 'C', %s, 'iniziale')", (gid[_i], S))
import tanking as TK
_cons = TK.consuntivo(S, N)
ok(_cons and all(set(x["formazione"]) <= {"C"} for x in _cons) and any(x["formazione"] for x in _cons if x["team"] == "team01"),
   "consuntivo: ognuno solo nel posto del suo ruolo, niente cambi ruolo")
db.q("DELETE FROM cambi_ruolo WHERE giocatore_id = ANY(%s)", ([gid[1], gid[2], gid[3]],))
db.q("DELETE FROM contratti WHERE giocatore_id = ANY(%s) AND team_id = 'team01' AND importo = 1", ([gid[1], gid[2], gid[3]],))
ok("non è più valida" in premi(900, f"rc:ok:{N}:2").risposte[-1], "una seconda convalida dello stesso bottone non fa niente")
# ricalcolo di una giornata convalidata: cosa cambia rispetto ai risultati convalidati (Luca, 26/10)
_lc = db.q("SELECT risultati FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (S, N), one=True)["risultati"]
_ris = _lc if isinstance(_lc, list) else json.loads(_lc)
ok(R.differenze(S, N, _ris) == [] and "Stessi risultati della convalida" in R.testo_differenze(R.differenze(S, N, _ris)),
   "ricalcolo uguale alla convalida: «stessi risultati»")
_mod = [dict(x) for x in _ris]
_mod[0]["supp_casa"], _mod[0]["supp_trasferta"] = 12.5, 14.0
_mod[0]["vince"] = "trasferta" if _mod[0]["vince"] == "casa" else "casa"
_d = R.differenze(S, N, _mod)
ok(len(_d) == 1 and "supplementari" in _d[0] and "⚠️ <b>vince" in _d[0] and "cambiano 1 partita" in R.testo_differenze(_d),
   f"ricalcolo diverso: la partita cambiata, coi supplementari e il vincitore nuovo {_d}")
ok(R.differenze(S, 999, _ris) is None and R.testo_differenze(None) == "", "giornata mai convalidata: niente confronto")
_reg = db.q("SELECT veste, azione, chi_id, dopo FROM registro_azioni WHERE bot = 'louca' ORDER BY id", many=True)
ok([(r["veste"], r["azione"]) for r in _reg] == [("sistema", "giornata calcolata"), ("sistema", "giornata ricalcolata"),
                                                  ("admin", "giornata convalidata")] and _reg[-1]["chi_id"] == 900,
   f"registro: calcolo e ricalcolo del job (sistema), convalida dell'admin {[(r['veste'], r['azione']) for r in _reg]}")
# ── controllo finale delle 20 (v58, Luca 30/10): ESPN corregge r12 (schierato), si chiede la verifica su Yahoo ──
import congelamento as CG
_d1 = db.q("SELECT data_et FROM nba_partite WHERE espn_id = 'g1'", one=True)["data_et"]
_r12_prima = dict(db.q("SELECT * FROM nba_tabellini WHERE atleta = 'r12' AND partita = 'g1'", one=True))
async def finto_scarica(ids, **k):
    if k.get("salva", True):
        db.q("UPDATE nba_tabellini SET fp = 25, ast = ast + 2 WHERE atleta = 'r12' AND partita = 'g1'")
    return {"partite": len(ids), "giocatori": 0, "errori": [], "letti": {}}
_vero = HR.nba.scarica_tabellini; HR.nba.scarica_tabellini = finto_scarica
BOT.mandati.clear()
_es = asyncio.run(HR.controllo_notte(BOT, _d1))
HR.nba.scarica_tabellini = _vero
avv = [x for x in BOT.mandati if x.get("chat_id") == -2]
_cb = [b.callback_data for r in avv[0]["reply_markup"].inline_keyboard for b in r] if avv else []
ok(len(avv) == 1 and "Controllo finale, notte del" in avv[0]["text"] and "Yahoo" in avv[0]["text"]
   and "21,00 → <b>25,00</b>" in avv[0]["text"] and "assist" in avv[0]["text"] and "1 tabellino di" in avv[0]["text"]
   and _cb[:2] == [x for x in _cb if x.startswith("cn:")] and len([x for x in _cb if x.startswith("cn:")]) == 2 and f"rc:re:{N}" in _cb,
   f"controllo finale delle 20: cambio di uno schierato col dettaglio delle statistiche, ✅/❌ Yahoo e Ricalcola {avv[0]['text'] if avv else ''}")
# ❌ non corrisponde a Yahoo: tornano i valori di prima
class QY(Q):
    def __init__(s, data):
        super().__init__(data); s.message = types.SimpleNamespace(chat_id=-2, message_id=888, text_html="🔎 controllo")
    async def edit_message_text(s, t, **k): s.testo, s.k = t, k
_cid = [x for x in _cb if x.startswith("cn:no:")][0]
_qy = QY(_cid)
asyncio.run(HR.cb_controllo(types.SimpleNamespace(callback_query=_qy, effective_user=types.SimpleNamespace(id=900, full_name="Admin")),
                            types.SimpleNamespace(bot=BOT, application=None)))
_r12_ora = db.q("SELECT * FROM nba_tabellini WHERE atleta = 'r12' AND partita = 'g1'", one=True)
ok(float(_r12_ora["fp"]) == float(_r12_prima["fp"]) and _r12_ora["ast"] == _r12_prima["ast"] and "Non corrisponde a Yahoo" in _qy.testo
   and [b.callback_data for r in _qy.k["reply_markup"].inline_keyboard for b in r] == [f"rc:re:{N}"],
   "❌ non corrisponde a Yahoo: rimessi i valori di prima (anche le statistiche), resta il bottone Ricalcola")
_qy2 = QY(_cid.replace(":no:", ":ok:"))
asyncio.run(HR.cb_controllo(types.SimpleNamespace(callback_query=_qy2, effective_user=types.SimpleNamespace(id=900, full_name="Admin")),
                            types.SimpleNamespace(bot=BOT, application=None)))
ok(_qy2.risposte == ["Già deciso."], "una volta deciso, l'altro bottone non fa niente")
# primo controllo delle 11:05 a giornata convalidata (live chiuso): log col dettaglio e admin con Ricalcola (v60)
async def finto3(ids, **k):
    db.q("UPDATE nba_tabellini SET fp = fp + 1, stl = stl + 1 WHERE atleta = 'r12' AND partita = 'g1'")
    return {"partite": len(ids), "giocatori": 0, "errori": [], "letti": {}}
HR.nba.scarica_tabellini = finto3
BOT.mandati.clear()
_ep = asyncio.run(HR.primo_controllo(BOT, _d1))
HR.nba.scarica_tabellini = _vero
_adm = [x for x in BOT.mandati if x.get("chat_id") == -2]
ok(_ep == "1 cambi" and any("Primo controllo (11:05)" in x.get("text", "") and "recuperi" in x.get("text", "") for x in BOT.mandati if x.get("chat_id") == -3)
   and _adm and [b.callback_data for r in _adm[0]["reply_markup"].inline_keyboard for b in r] == [f"rc:re:{N}"],
   f"primo controllo delle 11:05 a giornata calcolata: dettaglio sul log e agli admin con Ricalcola {_adm[0]['text'] if _adm else ''}")
db.q("UPDATE nba_tabellini SET fp = fp - 1, stl = stl - 1 WHERE atleta = 'r12' AND partita = 'g1'")
# le altre notti della giornata: solo informazione sul log, niente salvato (Luca, 30/10)
_d2 = _d1 + timedelta(days=1)
_r12 = dict(db.q("SELECT * FROM nba_tabellini WHERE atleta = 'r12' AND partita = 'g1'", one=True))
async def finto2(ids, **k):
    if k.get("salva", True) is False:
        return {"partite": 0, "giocatori": 0, "errori": [], "letti": {"g1": [{**_r12, "fp": 99, "pts": int(_r12["pts"]) + 30}]}}
    return {"partite": len(ids), "giocatori": 0, "errori": [], "letti": {}}
HR.nba.scarica_tabellini = finto2
BOT.mandati.clear()
if [p for p in db.partite_nba(_d2, _d2) if p["stato"] == "STATUS_FINAL"]:
    asyncio.run(HR.controllo_notte(BOT, _d2))
    # (Luca, 30/10) agli admin col dettaglio e coi bottoni ✅ aggiorna come Yahoo / ❌ lascia com'è; niente salvato finché non si preme
    _info = [x for x in BOT.mandati if x.get("chat_id") == -2 and "Niente è stato salvato" in x.get("text", "")]
    _cbi = [b.callback_data for r in _info[0]["reply_markup"].inline_keyboard for b in r] if _info else []
    ok(_info and "r12" in _info[0]["text"] and "punti" in _info[0]["text"] and "Niente è stato salvato" in _info[0]["text"]
       and [x.split(":")[1] for x in _cbi] == ["ag", "la"]
       and any(x.get("chat_id") == -3 and "da verificare su Yahoo" in x.get("text", "") for x in BOT.mandati)
       and float(db.q("SELECT fp FROM nba_tabellini WHERE atleta = 'r12' AND partita = 'g1'", one=True)["fp"]) == float(_r12["fp"]),
       f"le notti prima della stessa giornata: agli admin col dettaglio e i bottoni Yahoo, niente salvato {_info[0]['text'] if _info else ''}")
    _tutte_g1 = [dict(x) for x in db.q("SELECT * FROM nba_tabellini WHERE partita = 'g1'", many=True)]
    _qa = QY(_cbi[0])
    asyncio.run(HR.cb_controllo(types.SimpleNamespace(callback_query=_qa, effective_user=types.SimpleNamespace(id=900, full_name="Admin")),
                                types.SimpleNamespace(bot=BOT, application=None)))
    ok(float(db.q("SELECT fp FROM nba_tabellini WHERE atleta = 'r12' AND partita = 'g1'", one=True)["fp"]) == 99
       and "valori nuovi salvati" in _qa.testo and [b.callback_data for r in _qa.k["reply_markup"].inline_keyboard for b in r] == [f"rc:re:{N}"],
       "✅ su Yahoo è così: salvati i valori di ESPN della notte congelata, resta Ricalcola")
    _ql = QY(_cbi[1])
    asyncio.run(HR.cb_controllo(types.SimpleNamespace(callback_query=_ql, effective_user=types.SimpleNamespace(id=900, full_name="Admin")),
                                types.SimpleNamespace(bot=BOT, application=None)))
    ok(_ql.risposte == ["Già deciso."], "notte congelata: deciso una volta, l'altro bottone non fa niente")
    db.q("DELETE FROM nba_tabellini WHERE partita = 'g1'")
    from db import _COLONNE_TAB as _CT
    for _x in _tutte_g1:
        db.q(f"INSERT INTO nba_tabellini ({', '.join(_CT)}) VALUES ({', '.join('%(' + k + ')s' for k in _CT)})", {k: _x[k] for k in _CT})
    # ❌ lascia com'è: niente cambia
    BOT.mandati.clear()
    asyncio.run(HR.controllo_notte(BOT, _d2))
    _cbi = [b.callback_data for x in BOT.mandati if x.get("chat_id") == -2 and "Niente è stato salvato" in x.get("text", "")
            for r in x["reply_markup"].inline_keyboard for b in r]
    _ql = QY(_cbi[1])
    asyncio.run(HR.cb_controllo(types.SimpleNamespace(callback_query=_ql, effective_user=types.SimpleNamespace(id=900, full_name="Admin")),
                                types.SimpleNamespace(bot=BOT, application=None)))
    ok(float(db.q("SELECT fp FROM nba_tabellini WHERE atleta = 'r12' AND partita = 'g1'", one=True)["fp"]) == float(_r12["fp"])
       and "Lasciata com'era" in _ql.testo and _ql.k.get("reply_markup") is None, "❌ lascia com'è: niente cambia, niente bottoni")
    # la sera dopo ESPN la dà ancora uguale a prima: non si ripete agli admin, solo una riga sul log
    BOT.mandati.clear()
    asyncio.run(HR.controllo_notte(BOT, _d2))
    ok(not any(x.get("chat_id") == -2 and "Niente è stato salvato" in x.get("text", "") for x in BOT.mandati)
       and any(x.get("chat_id") == -3 and "come già segnalato" in x.get("text", "") for x in BOT.mandati),
       "stessa differenza già lasciata com'era: la sera dopo non si ripete agli admin")
else:
    ok(False, "manca una partita finita nella seconda notte della giornata di prova")
HR.nba.scarica_tabellini = _vero
# premuto 🔄 Ricalcola sull'avviso: il bottone sparisce e resta scritto chi l'ha avviato (Luca, 24/10)
_modifiche = []
class QC(Q):
    def __init__(s, data):
        super().__init__(data); s.message = types.SimpleNamespace(chat_id=-2, message_id=777, text_html="🔎 avviso")
    async def edit_message_text(s, t, **k): _modifiche.append((t, k))
async def _no_avvia(context, coro): coro.close()
_avvia_vero = HR._avvia; HR._avvia = _no_avvia
_qc = QC(f"rc:re:{N}")
asyncio.run(HR.cb_risultati(types.SimpleNamespace(callback_query=_qc, effective_user=types.SimpleNamespace(id=900, full_name="Admin")),
                            types.SimpleNamespace(bot=BOT, application=None)))
HR._avvia = _avvia_vero
ok(_modifiche and _modifiche[-1][1].get("reply_markup") is None and "Ricalcolo avviato da Admin" in _modifiche[-1][0]
   and _modifiche[-1][0].startswith("🔎 avviso"), "🔄 Ricalcola premuto sull'avviso: il bottone sparisce, sotto chi l'ha avviato")
_lcm = db.q("SELECT messaggio FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (S, N), one=True)["messaggio"]
class QP(QC):
    def __init__(s, data):
        super().__init__(data); s.message = types.SimpleNamespace(chat_id=-2, message_id=_lcm, text_html="📊 proposta")
_modifiche.clear()
HR._avvia = _no_avvia
asyncio.run(HR.cb_risultati(types.SimpleNamespace(callback_query=QP(f"rc:re:{N}"), effective_user=types.SimpleNamespace(id=900, full_name="Admin")),
                            types.SimpleNamespace(bot=BOT, application=None)))
HR._avvia = _avvia_vero
ok(_modifiche and _modifiche[-1][1].get("reply_markup") is None and "Ricalcolo avviato" in _modifiche[-1][0],
   "🔄 Ricalcola premuto sulla proposta: anche lì i bottoni spariscono subito (risposta unica)")

# ── /dev_prova_calcolo: la prova prima che si giochi (quintetti di adesso, panchine mandate, notti NBA indicate) ──
db.q("DELETE FROM ipa_quintetto")
db.q("INSERT INTO ipa_quintetto (team_id, ruolo, giocatore_id, fonte) SELECT team_id, ruolo, giocatore_id, 'import' "
     "FROM ipa_formazioni WHERE stagione = %s AND giornata = %s AND giocatore_id IS NOT NULL", (S, N))
async def _niente(*a, **k): return {"giorni": 0, "partite": 0, "errori": [], "giocatori": 0, "abbinamento": {}}
import handlers_calcolo as HC2
_s, _t = HR.nba.sincronizza, HC2.aggiorna_tabellini
HR.nba.sincronizza, HC2.aggiorna_tabellini = _niente, _niente
class Msg2:
    def __init__(s): s.risposte = []
    async def reply_text(s, t, **k): s.risposte.append(t)
BOT.mandati.clear(); m2 = Msg2()
u = types.SimpleNamespace(effective_user=types.SimpleNamespace(id=config.dev_id()), effective_message=m2,
                          effective_chat=types.SimpleNamespace(id=config.dev_id()))
# la giornata «in corso» è quella delle prove, qualunque sia il giorno vero (dal 13/11 il calendario vero non ne ha più)
import calendario as _calp
_corr = _calp.corrente
_calp.corrente = lambda s, *a, **k: db.giornata(S, N)
asyncio.run(HR.cmd_dev_prova_calcolo(u, types.SimpleNamespace(bot=BOT, args=[f"{DAL:%d/%m/%Y}", f"{AL:%d/%m/%Y}"], application=None)))
_calp.corrente = _corr
HR.nba.sincronizza, HC2.aggiorna_tabellini = _s, _t
prova = [x for x in BOT.mandati if x.get("chat_id") == config.dev_id()]
ok(prova and "PROVA" in prova[0]["text"] and "Giornata 0 calcolata" in prova[0]["text"] and "reply_markup" not in prova[0]
   and f"{r1['punti_casa']:.2f}".replace(".", ",") in prova[0]["text"],
   "/dev_prova_calcolo: stessi conti con i quintetti di adesso e le panchine mandate, solo al dev, senza bottoni")
ok(db.q("SELECT COUNT(*) AS n FROM lega_calcoli WHERE giornata = 0", one=True)["n"] == 0, "la prova non salva niente")
db.q("DELETE FROM ipa_quintetto")

db.q("UPDATE nba_partite SET stato = 'STATUS_SCHEDULED' WHERE espn_id = 'g4'")
c_s = R.calcola(S, N)
ok(c_s["risultati"][0]["sc"]["fadd"] is None and not any("r10" in x or "Prova 10" in x for x in c_s["avvisi"] if "snapshot" in x),
   "la squadra del titolare deve ancora giocare (live): niente FADD e niente avviso, si decide dopo")
db.q("UPDATE nba_partite SET stato = 'STATUS_FINAL' WHERE espn_id = 'g4'")

# ── squadra NBA dai roster ESPN di adesso (cambi di squadra d'estate) ──
gN = db.giornata(S, N)
ok(calcolo.punteggio_giocatori(S, gN, ["r30"])["r30"]["come"] == "media", "r30: ultimo tabellino coi NOP, che non giocano: media")
db.salva_atleti([{"atleta": "r30", "nome": "r30", "squadra": "NYK"}])
# v7.19.0: «oggi» fisso a fine giornata: i roster ESPN di adesso valgono solo per giornate finite da meno di una
# settimana, e con le date fisse della prova dal 21/11/2026 non lo era più
_oggi_vero = calcolo.oggi_et
calcolo.oggi_et = lambda: gN["al"]
p30 = calcolo.punteggio_giocatori(S, gN, ["r30"])["r30"]
calcolo.oggi_et = _oggi_vero
ok(p30["squadra"] == "NYK" and p30["come"] == "zero", "passato ai Knicks (roster ESPN), che giocano: non prende la media")
db.salva_atleti([{"atleta": f"x{i}", "nome": "x", "squadra": sq} for i, sq in enumerate(sorted(__import__("nba").NBA))])
ok(calcolo.punteggio_giocatori(S, gN, ["r30"])["r30"]["squadra"] == "NOP", "non più in nessun roster: vale l'ultimo tabellino")
import nba as _nba
_ro = _nba.leggi_roster({"athletes": [{"id": 1, "displayName": "Esordiente", "experience": {"years": 0}},
                                      {"id": 2, "displayName": "Veterano", "experience": {"years": 9}},
                                      {"id": 3, "displayName": "Senza Dato"}]}, "BOS")
ok([a["esperienza"] for a in _ro] == [0, 9, None], "roster ESPN: anni di esperienza (0 = esordiente), se ci sono")
db.salva_atleti(_ro)
db.salva_atleti([{"atleta": "1", "nome": "Esordiente", "squadra": "BOS"}])
ok(db.q("SELECT esperienza FROM nba_atleti WHERE atleta = '1'", one=True)["esperienza"] == 0, "esperienza: un roster senza il dato non la cancella")
db.q("TRUNCATE nba_atleti")

# ── punteggi live (v18) ──
import live as LV
from zoneinfo import ZoneInfo
ROMA = ZoneInfo("Europe/Rome")
LV.migra(); db.q("TRUNCATE lega_live")
G = _json.load(open(config.GLOBALS_PATH)); G["main_channel_id"] = -1; _json.dump(G, open(config.GLOBALS_PATH, "w"))
g7 = {**db.giornata(S, N), "stagione": S}
nn = LV.notti(g7)
ok([d for d, _, _ in nn] == [DAL, DAL + timedelta(days=1), AL] and nn[0][1] == datetime(2026, 11, 10, 23, 0, tzinfo=timezone.utc)
   and nn[0][2] == datetime(2026, 11, 11, 8, 0, tzinfo=ROMA), "notti: dalla prima partita alle 8 del mattino dopo")
t0 = nn[0][1]
ok(LV.cosa_fare(g7, t0 - timedelta(minutes=1), None) == (None, None), "prima della palla a due: niente")
ok(LV.cosa_fare(g7, t0, None) == ("live", DAL), "alla palla a due: si pubblica")
st_ = {"message_id": 5, "aggiornato": t0}
ok(LV.cosa_fare(g7, t0 + timedelta(minutes=4), st_) == (None, None) and LV.cosa_fare(g7, t0 + timedelta(minutes=5), st_) == ("live", DAL),
   "poi ogni 5 minuti fino alle 2 (v6.15.0)")
_t2 = datetime(2026, 11, 11, 2, 30, tzinfo=ROMA)
_st2 = {"message_id": 5, "aggiornato": _t2}
ok(LV.cosa_fare(g7, _t2 + timedelta(minutes=5), _st2) == (None, None) and LV.cosa_fare(g7, _t2 + timedelta(minutes=10), _st2) == ("live", DAL),
   "dalle 2 ogni 10 minuti")
_f = LV.FREQUENZA
ok(LV.intervallo(datetime(2026, 11, 11, 1, 59, tzinfo=ROMA), _f) == timedelta(minutes=5)
   and LV.intervallo(datetime(2026, 11, 11, 2, 0, tzinfo=ROMA), _f) == timedelta(minutes=10)
   and LV.intervallo(datetime(2026, 11, 11, 18, 30, tzinfo=ROMA), _f) == timedelta(minutes=5)
   and LV.intervallo(datetime(2026, 11, 11, 23, 45, tzinfo=ROMA), {**_f, "tardi_dalle": "23:30"}) == timedelta(minutes=10)
   and LV.intervallo(datetime(2026, 11, 11, 1, 0, tzinfo=ROMA), {**_f, "tardi_dalle": "23:30"}) == timedelta(minutes=10)
   and LV.intervallo(datetime(2026, 11, 11, 20, 0, tzinfo=ROMA), {**_f, "tardi_dalle": "23:30"}) == timedelta(minutes=5),
   "frequenza: 5 fino all'ora del cambio, 10 dopo fino al mattino; anche con un'ora del cambio prima di mezzanotte")
_rf = []
class _MsgFr:
    async def reply_text(self, t, **k): _rf.append(t)
_upd = lambda uid: types.SimpleNamespace(effective_user=types.SimpleNamespace(id=uid, full_name="Dev"), effective_message=_MsgFr())
asyncio.run(LV.cmd_dev_live_frequenza(_upd(config.dev_id()), types.SimpleNamespace(args=[], bot=Bot())))
ok(_rf and "5 minuti" in _rf[-1] and "02:00" in _rf[-1], "/dev_live_frequenza: la frequenza di adesso")
db.q("TRUNCATE lega_live")
ok(LV.righe_stato_live(t0) == ["Nessun live aperto."], "stato del live: nessuno aperto")
db.q("INSERT INTO lega_live (stagione, giornata, chat_id, message_id, aggiornato) VALUES (%s, %s, -1, 5, %s)", (S, N, t0))
_rs = LV.righe_stato_live(t0 + timedelta(minutes=3), LV.FREQUENZA)
ok(len(_rs) == 1 and "3 min fa" in _rs[0] and f"{(t0 + timedelta(minutes=5)).astimezone(ROMA):%H:%M}" in _rs[0],
   f"stato del live: ultimo aggiornamento, minuti passati, prossimo giro ({_rs[0]})")
db.q("UPDATE lega_live SET prossimo = %s", (t0 + timedelta(minutes=10),))
ok("errore di ESPN" in LV.righe_stato_live(t0 + timedelta(minutes=3), LV.FREQUENZA)[0], "stato del live: dopo un errore, quando riprova")
db.q("TRUNCATE lega_live")
asyncio.run(LV.cmd_dev_live_frequenza(_upd(config.dev_id()), types.SimpleNamespace(args=["1", "10", "02:00"], bot=Bot())))
ok("Uso" in _rf[-1] and LV.frequenza() == LV.FREQUENZA, "/dev_live_frequenza: sotto i 2 minuti rifiutato")
asyncio.run(LV.cmd_dev_live_frequenza(_upd(config.dev_id()), types.SimpleNamespace(args=["4", "8", "1:30"], bot=Bot())))
ok(LV.frequenza() == {"minuti": 4, "minuti_tardi": 8, "tardi_dalle": "01:30"} and "✅" in _rf[-1],
   "/dev_live_frequenza 4 8 1:30: salvata, vale dal giro dopo")
_n = len(_rf)
asyncio.run(LV.cmd_dev_live_frequenza(_upd(123456), types.SimpleNamespace(args=["6", "12", "03:00"], bot=Bot())))
ok(len(_rf) == _n and LV.frequenza()["minuti"] == 4, "/dev_live_frequenza: solo il dev")
db.q("DELETE FROM louca_impostazioni WHERE chiave LIKE 'live_%%'")
ok(LV.frequenza() == LV.FREQUENZA, "senza righe: i default (5, 10, 02:00)")
ok(LV.cosa_fare(g7, datetime(2026, 11, 11, 9, 0, tzinfo=ROMA), {**st_, "aggiornato": datetime(2026, 11, 11, 7, 55, tzinfo=ROMA)}) == (None, None),
   "dalle 8 alle 11 niente")
ok(LV.cosa_fare(g7, datetime(2026, 11, 11, 11, 6, tzinfo=ROMA), {**st_, "aggiornato": datetime(2026, 11, 11, 7, 55, tzinfo=ROMA)})
   == ("controllo", DAL), "alle 11:05 il primo controllo della notte")
ok(LV.cosa_fare(g7, t0 + timedelta(minutes=30), {**st_, "prossimo": t0 + timedelta(minutes=40)}) == (None, None), "dopo un errore si aspetta")
# v6.17.0: banda NBA con la notte che arriva dal mezzogiorno di New York (come /notte), con un giro apposta
_n2 = nn[1][0]
_cb = LV.cambio_notte(_n2)
ok(_cb == datetime(_n2.year, _n2.month, _n2.day, 18, 0, tzinfo=ROMA), f"cambio di notte: mezzogiorno a New York = 18 italiane ({_cb})")
_stb = {"message_id": 5, "aggiornato": datetime(2026, 11, 11, 11, 5, tzinfo=ROMA)}
ok(LV.cosa_fare(g7, _cb - timedelta(minutes=1), _stb) == (None, None) and LV.cosa_fare(g7, _cb, _stb) == ("banda", None)
   and LV.cosa_fare(g7, _cb + timedelta(minutes=30), {**_stb, "aggiornato": _cb + timedelta(minutes=1)}) == (None, None),
   "alle 18 un giro solo per la banda, una volta")
ok(LV.cosa_fare(g7, _cb, {}) == (None, None), "senza messaggio del live, niente giro della banda")
ok(LV.notte_banda(g7, _cb - timedelta(minutes=1)) == DAL and LV.notte_banda(g7, _cb) == _n2
   and LV.notte_banda(g7, LV.cambio_notte(AL + timedelta(days=1)) + timedelta(hours=1)) == AL,
   "banda: la notte di ieri fino alle 18, poi quella che arriva; dopo l'ultima notte della giornata restano i suoi risultati")

class BotL(Bot):
    async def edit_message_text(s, chat_id, message_id, text, **k):
        s.mandati.append({"chat_id": chat_id, "id": message_id, "text": text, "modifica": True})
    async def send_photo(s, chat_id, photo, caption=None, **k):
        s.n += 1; s.mandati.append({"chat_id": chat_id, "foto": photo, "text": caption or "", "id": s.n}); return types.SimpleNamespace(message_id=s.n)
    async def edit_message_media(s, chat_id, message_id, media, **k):
        s.mandati.append({"chat_id": chat_id, "id": message_id, "text": media.caption, "modifica": True, "foto": media.media})
BL = BotL()
scaricate = []
async def finta(g, d, controllo=False):
    scaricate.append((d, controllo))
db.q("UPDATE lega_giornate SET prima_partita = %s WHERE stagione = %s AND numero = %s", (t0, S, N))
fatti = asyncio.run(LV.tick(BL, ora=t0 + timedelta(seconds=30), scarica_fn=finta))
pub = [x for x in BL.mandati if x.get("chat_id") == -1]
c_ora = LV.calcolo(S, N)
r0 = c_ora["risultati"][0]
_tx = LV.testo(c_ora, t0 + timedelta(seconds=30))
ok(len(pub) == 1 and pub[0]["foto"][:8] == b"\x89PNG\r\n\x1a\n" and f"Giornata {N} · live" in pub[0]["text"]
   and "aggiornato alle 00:00" in pub[0]["text"] and "/live_results" in pub[0]["text"] and scaricate == [(DAL, False)],
   "tipoff: sul canale principale l'immagine del tabellone (Typst), didascalia con l'ora e /live_results")
ok("punteggi live" in _tx and "provvisori" in _tx and "convalida un admin" in _tx and "Ultimo aggiornamento: 11/11 alle 00:00" in _tx
   and f"{LV.tp(r0['punti_casa'])} – {LV.tp(r0['punti_trasferta'])}" in _tx, "il testo del live (per /live_results): calcolo, provvisorio, ora")
asyncio.run(LV.tick(BL, ora=t0 + timedelta(minutes=4), scarica_fn=finta))
ok(len([x for x in BL.mandati if x.get("chat_id") == -1]) == 1 and len(scaricate) == 1, "4 minuti dopo: niente")
asyncio.run(LV.tick(BL, ora=t0 + timedelta(minutes=11), scarica_fn=finta))
mod = [x for x in BL.mandati if x.get("modifica")]
ok(len(mod) == 1 and mod[0]["id"] == pub[0]["id"] and len(scaricate) == 2 and mod[0]["foto"],
   "10 minuti dopo: si sostituisce la foto dello stesso messaggio")
# un live di prima (messaggio di testo): la foto non si può mettere al suo posto → cancellato e foto nuova
class BotT(BotL):
    async def edit_message_media(s, **k): raise RuntimeError("Bad Request: there is no media in the message to edit")
    async def delete_message(s, chat_id, message_id): s.mandati.append({"cancellato": message_id})
BT = BotT()
asyncio.run(LV.aggiorna(BT, {**LV.db.giornata(S, N), "stagione": S}, None, t0 + timedelta(minutes=15)))
ok({"cancellato": pub[0]["id"]} in BT.mandati and any(x.get("foto") and x.get("chat_id") == -1 for x in BT.mandati)
   and LV.stato(S, N)["message_id"] == BT.n, "live di testo di prima: cancellato e sostituito da una foto nuova")
# timeout di Telegram sulla sostituzione: niente cancellazione, niente foto nuova, giro saltato (Luca, 26/10)
from telegram.error import TimedOut as _TO
class BotTO(BotL):
    async def edit_message_media(s, **k): raise _TO()
    async def delete_message(s, chat_id, message_id): s.mandati.append({"cancellato": message_id})
BTO = BotTO()
_id_prima = LV.stato(S, N)["message_id"]
try:
    asyncio.run(LV.aggiorna(BTO, {**LV.db.giornata(S, N), "stagione": S}, None, t0 + timedelta(minutes=16)))
    _errore = False
except _TO:
    _errore = True
ok(_errore and not any("cancellato" in x for x in BTO.mandati) and not any(x.get("foto") for x in BTO.mandati)
   and LV.stato(S, N)["message_id"] == _id_prima, "timeout di Telegram: il live NON si cancella e non se ne manda un altro, si salta il giro")
class BotAltro(BotL):
    async def edit_message_media(s, **k): raise RuntimeError("Forbidden: bot is not a member of the channel chat")
    async def delete_message(s, chat_id, message_id): s.mandati.append({"cancellato": message_id})
BA_ = BotAltro()
try:
    asyncio.run(LV.aggiorna(BA_, {**LV.db.giornata(S, N), "stagione": S}, None, t0 + timedelta(minutes=16)))
    _errore = False
except RuntimeError:
    _errore = True
ok(_errore and not BA_.mandati, "altri errori di Telegram: niente cancellazione né messaggi nuovi, si salta il giro")
LV._salva(S, N, aggiornato=t0 + timedelta(minutes=11))      # come se non fosse successo: i giri dopo restano quelli
async def rotta(g, d, controllo=False):
    raise RuntimeError("429 Too Many Requests")
BL.mandati.clear()
asyncio.run(LV.tick(BL, ora=t0 + timedelta(minutes=22), scarica_fn=rotta))
stl = LV.stato(S, N)
ok(stl["prossimo"] == t0 + timedelta(minutes=32) and any("aggiornamento saltato" in x["text"] for x in BL.mandati if x["chat_id"] == -3)
   and not any(x.get("modifica") for x in BL.mandati), "ESPN in errore: giro saltato, si riprova fra 10 minuti, una riga sul log")
asyncio.run(LV.tick(BL, ora=t0 + timedelta(minutes=30), scarica_fn=finta))
ok(len(scaricate) == 2, "prima dei 10 minuti non riprova")
BL.mandati.clear()
asyncio.run(LV.tick(BL, ora=t0 + timedelta(minutes=33), scarica_fn=rotta))
ok(any("aggiornamento saltato" in x["text"] for x in BL.mandati if x["chat_id"] == -3),
   "secondo giro saltato di fila: la riga sul log c'è di nuovo (v57: prima una all'ora, i salti dopo non si vedevano)")
db.q("UPDATE lega_live SET prossimo = NULL WHERE stagione = %s AND giornata = %s", (S, N))
# una partita che non risponde non blocca il giro: tabellone aggiornato, riga sul log
async def una_rotta(g, d, controllo=False):
    return {"errori": ["401909871: Expecting value: line 1 column 1 (char 0)"]}
BL.mandati.clear()
_agg = asyncio.run(LV.aggiorna(BL, {**LV.db.giornata(S, N), "stagione": S}, DAL, t0 + timedelta(minutes=44), scarica_fn=una_rotta))
ok(any(x.get("modifica") or x.get("foto") for x in BL.mandati if x.get("chat_id") == -1)
   and any("1 tabellini non scaricati" in x["text"] for x in BL.mandati if x["chat_id"] == -3),
   "una partita senza risposta da ESPN: il tabellone si aggiorna con le altre, riga sul log")
# ESPN che risponde vuoto: si riprova (v57)
import nba as _NB
class _R:
    def __init__(s, ok_): s.ok_ = ok_; s.status_code = 200
    def raise_for_status(s): pass
    def json(s):
        if not s.ok_: raise ValueError("Expecting value: line 1 column 1 (char 0)")
        return {"ok": 1}
class _Cl:
    def __init__(s, seq): s.seq = list(seq); s.n = 0
    async def get(s, url, params=None):
        s.n += 1; return _R(s.seq.pop(0))
_vsl = _NB.asyncio.sleep
async def _nosleep(x): pass
_NB.asyncio.sleep = _nosleep
_c1 = _Cl([False, True])
_ok1 = asyncio.run(_NB._json(_c1, "u")) == {"ok": 1} and _c1.n == 2
_c2 = _Cl([False, False, False])
try:
    asyncio.run(_NB._json(_c2, "u")); _ok2 = False
except ValueError:
    _ok2 = _c2.n == 3
_NB.asyncio.sleep = _vsl
ok(_ok1 and _ok2, "ESPN risponde vuoto: riprova fino a 3 volte, poi l'errore")
asyncio.run(LV.tick(BL, ora=datetime(2026, 11, 11, 11, 6, tzinfo=ROMA), scarica_fn=finta))
ok(scaricate[-1] == (DAL, True), "alle 11:05 riscarica i tabellini della notte")
_rg = lambda nome, fp, mi, ast: {"nome": nome, "fp": fp, "minuti": mi, "ast": ast}
async def con_cambi(g, d, controllo=False):
    return {"cambi": {("g1", "r1"): (_rg("Prova 1", 30.0, 30, 2), _rg("Prova 1", 32.5, 31, 3)),
                      ("g1", "r99"): (_rg("Nessuno", 5.0, 10, 0), _rg("Nessuno", 6.0, 10, 0))}}
db.q("UPDATE lega_live SET aggiornato = %s WHERE stagione = %s AND giornata = %s", (datetime(2026, 11, 12, 7, 55, tzinfo=ROMA), S, N))
BL.mandati.clear()
asyncio.run(LV.tick(BL, ora=datetime(2026, 11, 12, 11, 6, tzinfo=ROMA), scarica_fn=con_cambi))
righe_log = [x["text"] for x in BL.mandati if x.get("chat_id") == -3 and "primo controllo (11:05)" in x.get("text", "")]
ok(len(righe_log) == 1 and "Prova 1: 30,00 → <b>32,50</b> (minuti 30 → 31, assist 2 → 3)" in righe_log[0] and "Nessuno" not in righe_log[0]
   and "notte del 11/11" in righe_log[0], "11:05: tabellini cambiati di giocatori schierati sul canale log (gli altri no)")
# tabellino parziale: la partita resta senza tabellino (il definitivo si riscarica a partita finita)
db.salva_tabellino("g5", [{"partita": "g5", "atleta": "r1", "nome": "r1", "squadra": "NYK", "titolare": True, "giocato": True,
                           "minuti": 10, "pts": 0, "fgm": 0, "fga": 0, "tpm": 0, "tpa": 0, "ftm": 0, "fta": 0, "oreb": 0,
                           "dreb": 0, "ast": 0, "stl": 0, "blk": 0, "tov": 0, "pf": 0, "fp": 21}], finale=False)
ok(db.q("SELECT tabellino FROM nba_partite WHERE espn_id = 'g5'", one=True)["tabellino"] is None and "g5" in db.partite_senza_tabellino(),
   "tabellino live: partita ancora da riscaricare")
db.q("UPDATE nba_partite SET stato = 'STATUS_IN_PROGRESS' WHERE espn_id = 'g5'")
c_ora = LV.calcolo(S, N)
r_b = next(r for r in c_ora["risultati"] if r["trasferta"] == "team02" or r["casa"] == "team02")
lato = r_b["st"] if r_b["trasferta"] == "team02" else r_b["sc"]
tl = LV.testo(c_ora, t0)
ok(LV._da_giocare(c_ora, lato["titolari"])[0] >= 1 and "🏀 in campo" in tl, "partita in corso: giocatori in campo")
ok("▶ al momento vince" in tl, "pochi giocatori ancora da giocare (al massimo 4 su 10): l'esito, al momento")
_stati = db.q("SELECT espn_id, stato FROM nba_partite", many=True)
db.q("UPDATE nba_partite SET stato = 'STATUS_SCHEDULED'")
tl0 = LV.testo(LV.calcolo(S, N), t0)
ok("▶" not in tl0 and "devono giocare" in tl0, "più di 4 dei 10 ancora da giocare: nessun esito, solo chi deve giocare")
_di0 = LV.dati_immagine(LV.calcolo(S, N), t0)
ok(all(p["avanti"] == "" for p in _di0["partite"]) and any(p["nota"] == "HANNO GIOCATO IN MENO DI 6" for p in _di0["partite"])
   and all(p["casa"]["giocare"] + p["casa"]["media"] + p["tras"]["giocare"] + p["tras"]["media"] >= 1 for p in _di0["partite"]
           if p["nota"].startswith("HANNO")), "tabellone: nessuno avanti e «HANNO GIOCATO IN MENO DI 6» finché mancano più di 4 su 10")
import re as _re
_m = _re.search(r"devono giocare (\d+) · devono rigiocare (\d+)", tl0)
ok(_m and int(_m.group(1)) + int(_m.group(2)) >= 1 and "⏳ da giocare" not in tl0,
   f"live, per squadra e per esteso: devono giocare, devono rigiocare (Luca, 23/10) {_m and _m.group(0)}")
_cc = LV.calcolo(S, N); _rr = _cc["risultati"][0]
_dg, _dr, _ballo = LV.ancora_in_ballo(_cc, _rr["sc"]["titolari"])
ok(_dr > 0 or _ballo == 0, f"finora: solo i punti di chi deve rigiocare ({_dg}, {_dr}, {_ballo})")
_vp = LV.db.partite_nba
from datetime import date as _d
LV.db.partite_nba = lambda dal, al: [
    {"casa": "AAA", "trasferta": "BBB", "stato": "STATUS_FINAL", "data_et": _d(2026, 11, 10)},
    {"casa": "AAA", "trasferta": "CCC", "stato": "STATUS_SCHEDULED", "data_et": _d(2026, 11, 11)},
    {"casa": "DDD", "trasferta": "EEE", "stato": "STATUS_SCHEDULED", "data_et": _d(2026, 11, 11)}]
_cf = {"giornata": {"dal": _d(2026, 11, 10), "al": _d(2026, 11, 11)},
       "punti": {"x": {"squadra": "AAA"}, "y": {"squadra": "AAA"}, "z": {"squadra": "DDD"}, "w": {"squadra": "BBB"}},
       "dettaglio": {"notti": {"x": {_d(2026, 11, 10): 30.5}, "y": {_d(2026, 11, 10): 30.0}, "w": {_d(2026, 11, 10): 12.0}}, "medie": {}}}
ok(LV.ancora_in_ballo(_cf, [{"atleta": a} for a in "xyzw"]) == (1, 2, 60.5),
   "2 devono rigiocare (finora 30,5 + 30), 1 deve giocare, chi ha finito non conta")
LV.db.partite_nba = _vp
for _x in _stati:
    db.q("UPDATE nba_partite SET stato = %s WHERE espn_id = %s", (_x["stato"], _x["espn_id"]))
db.q("UPDATE nba_partite SET stato = 'STATUS_FINAL' WHERE espn_id = 'g5'")
tl = LV.testo(LV.calcolo(S, N), t0)
ok("▶ al momento vince Beta ai supplementari (1): " in tl and "▶ al momento vince Gamma" in tl,
   "tutti hanno finito: l'esito, supplementari compresi")
_cf2 = LV.calcolo(S, N); _di = LV.dati_immagine(_cf2, t0)
_pb = next(p for p in _di["partite"] if "SUPPL." in p["nota"])
_png = LV.immagine(_di)
# v7.4.2 (Luca, 10/11): la fascia «prendono la media» di /partita anche nel tabellone live e finale
ok(LV.media_nba({"media": ["SAS", "BOS"]}) == "SAS, BOS" and LV.media_nba({"media": None, "media_file": ["UTA"]}) == "UTA"
   and LV.media_nba({"media": [], "media_file": ["UTA"]}) == "", "squadre che prendono la media: quelle della giornata (vuoto se l'admin le ha tolte)")
ok(_di["media_nba"] == LV.media_nba(_cf2["giornata"]), "il live le ha nei dati")
_pm = LV.immagine({**_di, "media_nba": "SAS, BOS"})
ok(_pm[:4] == b"\x89PNG" and len(_pm) != len(_png), "immagine del live con la fascia")
if __import__("os").environ.get("LIVE_PNG"):
    open(__import__("os").environ["LIVE_PNG"], "wb").write(_pm)
ok(_pb["avanti"] in ("casa", "trasferta") and any(p["avanti"] for p in _di["partite"]) and _png[:8] == b"\x89PNG\r\n\x1a\n"
   and _di["soglia"] == 6 and _di["notte"] == f"del {DAL:%d/%m}", f"tabellone a partite finite: chi è avanti, supplementari ({_pb['nota']}), immagine")
# v6.13.0: banda NBA in alto, con le partite vere della notte (Luca, 31/10)
_np = db.partite_nba(DAL, DAL)
ok(_di["nba_notte"] == f"{DAL:%d/%m}", "banda: titolo con la notte («NOTTE DEL …»)")
ok(len(_di["nba"]) == len(_np) > 0 and all(x["stato"] in ("live", "finale", "dopo") for x in _di["nba"])
   and 5 <= _di["nba_colonne"] <= 8, f"banda NBA: tutte le partite della notte ({len(_np)})")
_p0 = dict(_np[0])
_p0.update(stato="STATUS_IN_PROGRESS", periodo=3, orologio="4:12", punti_casa=90, punti_trasferta=87)
ok(LV.stato_nba(_p0) == ("live", "3° Q · 4:12"), "banda: in corso, quarto e cronometro")
ok(LV.stato_nba({**_p0, "stato": "STATUS_HALFTIME"}) == ("live", "INTERVALLO")
   and LV.stato_nba({**_p0, "stato": "STATUS_END_PERIOD", "periodo": 1}) == ("live", "FINE 1° Q")
   and LV.stato_nba({**_p0, "periodo": 5}) == ("live", "OT · 4:12")
   and LV.stato_nba({**_p0, "stato": "STATUS_FINAL", "periodo": 4}) == ("finale", "FINALE")
   and LV.stato_nba({**_p0, "stato": "STATUS_FINAL", "periodo": 6}) == ("finale", "FINALE · 2OT")
   and LV.stato_nba({**_p0, "stato": "STATUS_POSTPONED"}) == ("dopo", "RINVIATA"), "banda: intervallo, fine quarto, supplementari, finale, rinviata")
# v7.16.0 (Luca, 16/11): in /partita, per chi sta giocando, sotto i punti il quarto e il minuto
import partita as PA
_sqp, _dp = _p0["casa"], _p0["data_et"]
_c1 = PA._cella(None, "atl_live", _sqp, _dp, {(_sqp, _dp): _p0}, {("atl_live", _dp): {"giocato": True, "fp": 12.5, "minuti": 20}})
_c2 = PA._cella(None, "atl_live", _sqp, _dp, {(_sqp, _dp): {**_p0, "stato": "STATUS_HALFTIME"}}, {})
_c3 = PA._cella(None, "atl_live", _sqp, _dp, {(_sqp, _dp): {**_p0, "stato": "STATUS_FINAL"}}, {("atl_live", _dp): {"giocato": True, "fp": 12.5, "minuti": 20}})
ok(_c1["k"] == "live" and _c1["q"] == "3° Q · 4:12" and _c2["k"] == "live" and _c2["q"] == "INTERVALLO" and "q" not in _c3,
   f"/partita live: quarto e minuto sotto i punti (anche senza tabellino), non a partita finita ({_c1}, {_c2})")
_s, _t = LV.stato_nba({**_p0, "stato": "STATUS_SCHEDULED"})
ok(_s == "dopo" and _t == f"{_p0['inizio'].astimezone(LV.ROMA):%H:%M}", f"banda: non iniziata, l'ora italiana ({_t})")
# v7.39.0 (Luca, 28/11): contro chi, sotto i punti (anche a partita finita); chi ha confermato il quintetto
_vs = ("vs " + _p0["trasferta"])
ok(_c1.get("vs") == _vs and _c3.get("vs") == _vs and _c3["k"] == "fp", f"/partita: l'avversario sotto i punti, in corso e finita ({_c1}, {_c3})")
# v7.43.0 (Luca, 29/11; mockup approvato): il punteggio vero sotto, prima la sua squadra; a partita finita W o L
_pl = {**_p0, "stato": "STATUS_IN_PROGRESS", "punti_casa": 78, "punti_trasferta": 71}
_pf = {**_p0, "stato": "STATUS_FINAL", "punti_casa": 101, "punti_trasferta": 104}
_tb = {("atl_live", _dp): {"giocato": True, "fp": 12.5, "minuti": 20}}
_sqt = _p0["trasferta"]
ok(PA._cella(None, "atl_live", _sqp, _dp, {(_sqp, _dp): _pl}, _tb)["sc"] == "78–71"
   and PA._cella(None, "x", _sqt, _dp, {(_sqt, _dp): _pl}, {})["sc"] == "71–78"
   and PA._cella(None, "atl_live", _sqp, _dp, {(_sqp, _dp): _pf}, _tb)["sc"] == "L 101–104"
   and PA._cella(None, "atl_live", _sqt, _dp, {(_sqt, _dp): _pf}, _tb)["sc"] == "W 104–101"
   and PA._cella(None, "atl_live", _sqp, _dp, {(_sqp, _dp): {**_pl, "punti_casa": None}}, _tb)["sc"] == "",
   "/partita: il punteggio vero, prima la sua squadra (live), con W o L a partita finita; senza punti niente")
_g = db.giornata(S, N)
_ora = (_g.get("prima_partita") or datetime.now(timezone.utc)) + timedelta(hours=1)
db.q("UPDATE lega_giornate SET prima_partita = %s WHERE stagione = %s AND numero = %s", (_ora - timedelta(hours=1), S, N))
_g = db.giornata(S, N)
_esiste = db.q("SELECT to_regclass('ipa_controlli') AS c, to_regclass('ipa_solo_bot') AS b", one=True)
if _esiste["c"] and _esiste["b"]:
    db.q("DELETE FROM ipa_controlli WHERE stagione = %s AND giornata = %s", (S, N))
    db.q("INSERT INTO ipa_controlli (stagione, giornata, team_id, da, da_nome) VALUES (%s, %s, 'team01', 900, 'Adm')", (S, N))
    _sb = db.q("INSERT INTO ipa_solo_bot (team_id, dal) VALUES ('team02', NOW() - INTERVAL '400 days') RETURNING id", one=True)["id"]
    _cf = PA.conferme(S, N, _g, _ora)
    ok(_cf is not None and _cf["team01"]["k"] == "admin" and _cf["team01"]["chi"] == "Adm" and _cf.get("team02", {}).get("k") == "solo_bot"
       and "team03" not in _cf, f"conferme: admin con nome e ora, «solo bot» in automatico, le altre da confermare ({_cf})")
    ok(PA.conferme(S, N, _g, _ora - timedelta(hours=2)) is None, "prima che la giornata inizi: niente etichetta")
    _dopo = db.q("SELECT MAX(numero) AS n FROM lega_giornate WHERE stagione = %s", (S,), one=True)["n"]
    db.q("INSERT INTO lega_giornate (stagione, numero, tipo, dal, al, prima_partita) VALUES (%s, %s, 'regular', %s, %s, %s), (%s, %s, 'regular', %s, %s, %s)",
         (S, _dopo + 1, _ora.date(), _ora.date(), _ora, S, _dopo + 2, _ora.date(), _ora.date(), _ora))
    ok(PA.conferme(S, N, _g, _ora) is None if N < _dopo + 1 else True, "due giornate dopo: niente etichetta (solo in corso e quella prima)")
    db.q("DELETE FROM lega_giornate WHERE stagione = %s AND numero IN (%s, %s)", (S, _dopo + 1, _dopo + 2))
    db.q("DELETE FROM ipa_solo_bot WHERE id = %s", (_sb,))
    db.q("DELETE FROM ipa_controlli WHERE stagione = %s AND giornata = %s", (S, N))
else:
    ok(PA.conferme(S, N, _g, _ora) is None, "senza le tabelle di IPanchinari: niente etichetta")
ok([LV.colonne_banda(n) for n in (1, 5, 8, 10, 15)] == [5, 5, 8, 5, 8], "banda: al massimo due righe da 8, mai meno di 5 colonne")
db.q("UPDATE nba_partite SET punti_casa = 101, punti_trasferta = 99, periodo = 4 WHERE espn_id = %s", (_np[0]["espn_id"],))
_b = LV.banda_nba(DAL)
_x = next(x for x in _b if x["casa"]["sigla"] == _np[0]["casa"])
ok(_x["pc"] in ("101", "") and LV.immagine({**_di, "nba": _b, "nba_colonne": LV.colonne_banda(len(_b))})[:4] == b"\x89PNG",
   "banda: punteggi dal database, l'immagine si disegna")
_vuota = LV.immagine({**_di, "nba": [], "nba_colonne": 5})
ok(_vuota[:4] == b"\x89PNG", "senza partite NBA (prima della prima notte) la banda non c'è")
_nm = sum(LV.a_media(_cf2, r[k]["titolari"]) for r in _cf2["risultati"] for k in ("sc", "st"))
ok(sum(p[x]["media"] for p in _di["partite"] for x in ("casa", "tras")) == _nm
   and ((_nm == 0) or "📈 prendono media" in LV.testo(_cf2, t0)), f"chi prende la media: nel tabellone e nel testo ({_nm})")
# /live_results: il testo completo, anche in più messaggi
_rl = []
class _MsgL:
    async def reply_text(self, t, **k): _rl.append(t)
asyncio.run(LV.cmd_live_results(types.SimpleNamespace(effective_message=_MsgL()), types.SimpleNamespace(args=[str(N)])))
ok(_rl and "punteggi live" in _rl[0] and all(len(x) <= 4096 for x in _rl), "/live_results N: il testo completo del live")
# /live N per tutti (v6.20.0): l'immagine del live a chi la chiede
_fl = []
class _MsgImg:
    async def reply_photo(self, p, **k): _fl.append((p, k))
    async def reply_text(self, t, **k): _fl.append((t, k))
db.q("INSERT INTO lega_live (stagione, giornata, chat_id, message_id, aggiornato) VALUES (%s, %s, -1, 9, %s) "
     "ON CONFLICT (stagione, giornata) DO UPDATE SET message_id = 9, chiuso = NULL", (S, N, t0))
asyncio.run(LV.cmd_live_img(types.SimpleNamespace(effective_message=_MsgImg()), types.SimpleNamespace(args=[str(N)])))
ok(_fl and isinstance(_fl[-1][0], bytes) and _fl[-1][0][:4] == b"\x89PNG" and "live" in _fl[-1][1].get("caption", ""),
   "/live N: l'immagine del live con la didascalia")
# /top (v6.22.0): classifica per fantamedia, minimo 40% delle partite della squadra
import top_giocatori as TG
ok(TG.leggi_argomenti([]) == (1, 20, False, None) and TG.leggi_argomenti(["50"])[:3] == (1, 50, False)
   and TG.leggi_argomenti(["80", "50", "firmati"])[:3] == (50, 80, True) and TG.leggi_argomenti(["50-80"])[:2] == (50, 80),
   "/top: argomenti (20, N, da A a B anche in ordine inverso, firmati)")
_cl = TG.classifica(S)
ok(_cl and all(_cl[i]["media"] >= _cl[i + 1]["media"] for i in range(len(_cl) - 1)), f"/top: in ordine di fantamedia ({len(_cl)})")
_ff = TG.classifica(S, True)
ok(all(x["fanta"] != "libero" for x in _ff) and len(_ff) <= len(_cl), "/top firmati: solo i giocatori sotto contratto")
_t, _k = TG.testo(S, 1, 3, False)
ok("40%" in _t and _t.count("\n1. ") + _t.startswith("1. ") >= 1 and _k == min(3, len(_cl)), "/top: intestazione col minimo di partite e le righe")
_fl2 = []
class _MsgTop:
    async def reply_text(self, t, **k): _fl2.append(("t", t))
    async def reply_document(self, **k): _fl2.append(("d", k))
_vl = TG.LIMITE; TG.LIMITE = 50
asyncio.run(TG.cmd_top(types.SimpleNamespace(effective_message=_MsgTop()), types.SimpleNamespace(args=["10"])))
TG.LIMITE = _vl
ok(_fl2 and _fl2[-1][0] == "d" and "troppo lunga" in _fl2[-1][1]["caption"], "/top: se non sta in un messaggio, un file .md")
# /giornata come immagine (v6.23.0): il tabellone del live; a giornata calcolata coi risultati, «modo» finale
_g9 = db.giornata(S, N)
_tb = LV.dati_tabellone(S, _g9, datetime(2026, 11, 20, tzinfo=timezone.utc))
ok(_tb is None or _tb.get("media_nba") == LV.media_nba(_g9), "/giornata (tabellone finale): anche la fascia della media")
_cs = db.q("SELECT stato FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (S, N), one=True)
ok(_tb and (_tb.get("modo") == "finale") == bool(_cs) and len(_tb["partite"]) == len(db.partite_giornata(S, N))
   and LV.immagine(_tb)[:4] == b"\x89PNG", f"/giornata: tabellone ({_tb.get('modo', 'live')}, {_cs})")
_gf = dict(_g9); _gf["numero"] = 999; _gf["prima_partita"] = datetime(2099, 1, 1, tzinfo=timezone.utc)
ok(LV.dati_tabellone(S, _gf) is None, "/giornata: giornata non ancora iniziata → testo")
_fin = {**_tb, "modo": "finale", "etichetta": "CONVALIDATA", "colore_stato": "#1B8A4B", "ora_label": "CALCOLATA", "ora": "12/11",
        "nota_finale": "Risultati convalidati", "nba": []}
ok(LV.immagine(_fin)[:4] == b"\x89PNG", "tabellone in modo finale: compila")
_fg = []
class _MsgGi:
    async def reply_photo(self, p, **k): _fg.append(("foto", k))
    async def reply_text(self, t, **k): _fg.append(("testo", t))
import handlers as _HGi
asyncio.run(_HGi.cmd_giornata(types.SimpleNamespace(effective_message=_MsgGi(), effective_user=types.SimpleNamespace(id=900)),
                              types.SimpleNamespace(args=[str(N)])))
ok(_fg and _fg[0][0] == "foto" and "/risultati" in _fg[0][1]["caption"], "/giornata N: l'immagine, il testo con /risultati")
# /pdf_giornata e /pdf_partite (v6.22.0)
import pdf_partite as PP
from pypdf import PdfReader as _PR
import io as _io
_pg = PP.pdf_giornata(S, N)
ok(len(_pg) == 1 and len(_PR(_io.BytesIO(_pg[0])).pages) == 1 + len(db.partite_giornata(S, N)),
   f"/pdf_giornata: prima pagina coi risultati e una pagina per partita ({len(db.partite_giornata(S, N))})")
_pp, _np2 = PP.pdf_partite(S, db.partite_giornata(S, N)[0]["casa"], ora=datetime(2026, 11, 20, tzinfo=timezone.utc))
ok(_np2 >= 1 and len(_PR(_io.BytesIO(_pp[0])).pages) == _np2, f"/pdf_partite: una pagina per giornata iniziata ({_np2})")
_vlim = PP.LIMITE; PP.LIMITE = 1
_div = PP.unisci([_pg[0], _pg[0]])
PP.LIMITE = _vlim
ok(len(_div) == 2, "PDF oltre il limite di Telegram: in più file")
_dock = open(os.path.join(os.path.dirname(LV.TEMPLATE), "Dockerfile")).read()
ok("fonts-noto-color-emoji" in _dock and '"Noto Color Emoji"' in open(LV.TEMPLATE).read() and LV.font_emoji(),
   "emoji del tabellone: il font nel Dockerfile di loucabot e nel template (e c'è qui, dove girano le prove)")
ok(LV._pezzi("a" * 3000 + "\n\n" + "b" * 3000) == ["a" * 3000, "b" * 3000], "/live_results lungo: più messaggi, tagliati tra una partita e l'altra")
av = LV.avvisi_brevi(LV.calcolo(S, N))
ok(any(x.startswith("• Delta: ") and "manca SF" in x and "senza panchina" in x for x in av), f"anteprima: avvisi brevi per squadra {av}")
class BotD(BotL):
    async def send_document(s, chat_id, document, filename, caption=None, **k):
        s.mandati.append({"chat_id": chat_id, "file": filename, "contenuto": document.read().decode()})
BD = BotD()
c_ant = LV.calcolo(S, N)
asyncio.run(LV.manda_anteprima(BD, 900, c_ant, t0))
ok(len(BD.mandati) == 1 and "Avvisi del calcolo" in BD.mandati[0]["text"] and "Delta: manca SF" in BD.mandati[0]["text"],
   "anteprima: avvisi nello stesso messaggio se ci stanno")
c_ant["avvisi"] = [f"Squadra {i}: senza id ESPN, contano 0: {'Nome Lunghissimo ' * 8}" for i in range(60)]
BD.mandati.clear(); asyncio.run(LV.manda_anteprima(BD, 900, c_ant, t0))
msg_a = [x for x in BD.mandati if x.get("chat_id") == 900]
fil = [x for x in BD.mandati if x.get("file")]
ok(len(msg_a) == 1 and len(msg_a[0]["text"]) <= 4096 and "file sul canale log" in msg_a[0]["text"]
   and fil and fil[0]["chat_id"] == -3 and fil[0]["file"] == f"avvisi-G{N}.md" and "Squadra 59" in fil[0]["contenuto"],
   "avvisi troppo lunghi: messaggio senza avvisi, file .md sul canale log")
c_v = LV.calcolo(S, N)
for x in c_v["risultati"][1]["st"]["titolari"]:
    x["atleta"] = None
ok("⚠️ quintetto vuoto: Delta" in LV.testo(c_v, t0) and "▶ al momento vince Gamma" not in LV.testo(c_v, t0),
   "quintetto vuoto: nessun esito (non c'è niente da stimare)")
rr = {"punti_casa": 3.0, "punti_trasferta": 0.0, "vince": "trasferta", "supplementari": 5, "esito": {"casa": 3.0, "trasferta": 0.0},
      "sc": {"panchina": []}, "st": {"panchina": []}}
ok(LV.esito_live(rr, "A", "B") == "al momento vince B (nessuna delle due ha la panchina: niente supplementari)", "senza panchine: niente supplementari nel testo")

# ── /dev_prova_live: il live su notti vere (preseason), solo al dev, niente nel database ──
import prova_live as PL
db.q("TRUNCATE ipa_quintetto")
db.q("INSERT INTO ipa_quintetto (team_id, ruolo, giocatore_id, fonte) SELECT team_id, ruolo, giocatore_id, 'prova' FROM ipa_formazioni "
     "WHERE stagione = %s AND giornata = %s AND giocatore_id IS NOT NULL", (S, N))
DP = date(2026, 10, 14)
inizio_p = datetime(2026, 10, 14, 23, 30, tzinfo=timezone.utc)
async def giorno_finto(d):
    return {"events": [{"id": "pre1", "date": inizio_p.isoformat().replace("+00:00", "Z"), "season": {"year": 2027, "type": 1},
                        "competitions": [{"competitors": [{"homeAway": "home", "team": {"abbreviation": "NYK"}},
                                                          {"homeAway": "away", "team": {"abbreviation": "BOS"}}],
                                          "status": {"type": {"name": "STATUS_IN_PROGRESS"}}}]}]}
async def partita_finta(pid):
    return {"boxscore": {"players": [{"team": {"abbreviation": "NYK"}, "statistics": [{"keys": ["minutes", "points"],
            "athletes": [{"athlete": {"id": "r1", "displayName": "Prova 1"}, "starter": True, "stats": ["20", "40"]}]}]}]}}
conta = lambda: (db.q("SELECT count(*) AS n FROM nba_tabellini", one=True)["n"], db.q("SELECT count(*) AS n FROM nba_partite", one=True)["n"],
                 db.q("SELECT count(*) AS n FROM lega_live", one=True)["n"])
prima_db = conta()
import calendario as _cal
stp = {"giorni": [DP], "chat": 900, "vera": _cal.corrente(S) or db.giornata(S, N), "accoppiamenti": db.partite_giornata(S, N),
       "partite": [], "tabellini": [], "finite": set(), "fatti_10": set(), "message_id": None, "aggiornato": None}
orig = (db.partite_nba, db.tabellini_atleti)
BP = BotL()
asyncio.run(PL.giro(BP, stp, inizio_p + timedelta(minutes=2), forza=True, scarica_giorno=giorno_finto, scarica_partita=partita_finta))
txt = BP.mandati[0]["text"] if BP.mandati else ""
ok(len(BP.mandati) == 1 and BP.mandati[0]["chat_id"] == 900 and "preseason, solo a te" in txt and "🏀 in campo" in txt,
   "prova del live: messaggio solo al dev, con le partite in corso " + txt[:300])
ok(conta() == prima_db and (db.partite_nba, db.tabellini_atleti) == orig, "prova del live: niente scritto nel database, funzioni rimesse a posto")
ok(PL.cosa_fare(stp, inizio_p + timedelta(minutes=5)) is None and PL.cosa_fare(stp, inizio_p + timedelta(minutes=13)) == "live"
   and PL.cosa_fare(stp, datetime(2026, 10, 15, 11, 6, tzinfo=ROMA)) == "controllo", "prova del live: stessi orari del live")
ok(not PL.finita(stp, datetime(2026, 10, 15, 11, 6, tzinfo=ROMA)) and PL.finita(stp, datetime(2026, 10, 15, 11, 20, tzinfo=ROMA)),
   "prova del live: finisce dopo le 11:05 dell'ultimo giorno")
db.q("TRUNCATE ipa_quintetto")

# ── convalida (Luca, 23/10): risultati definitivi sul canale; il live non si aggiorna più e (v7.9.3, Luca 14/11) non si
# cancella: diventa il tabellone della giornata convalidata, con la convalida nella didascalia ──
class BotC(BotL):
    async def delete_message(s, chat_id, message_id): s.mandati.append({"cancellato": message_id, "chat_id": chat_id})
BC = BotC()
LV._salva(S, N, chat_id=-1, message_id=555, chiuso=None, definitivo_id=None)
es = asyncio.run(LV.pubblica_definitivo(BC, S, N, "Admin"))
dfn = [x for x in BC.mandati if x.get("chat_id") == -1 and "risultati definitivi" in x.get("text", "")]
ok(len(dfn) == 1 and "Giornata 7 · risultati definitivi" in dfn[0]["text"] and "Convalidati da Admin" in dfn[0]["text"]
   and not any("cancellato" in x for x in BC.mandati) and "live segnato come convalidato" in es
   and any(x.get("modifica") and x.get("id") == 555 and x.get("foto") is not None
           and f"Giornata {N} · convalidata</b> da Admin" in x["text"] for x in BC.mandati),
   "convalida: risultati definitivi sul canale, il live resta e diventa il tabellone convalidato " + es)
ok("📊 <b>In questa giornata</b>" in dfn[0]["text"] and "🔝 Miglior punteggio" in dfn[0]["text"] and "⭐" in dfn[0]["text"],
   "risultati definitivi: in fondo miglior e peggior punteggio e la prestazione migliore " + dfn[0]["text"][-400:])
ok(LV.stato(S, N)["chiuso"] is not None and LV.stato(S, N)["definitivo_id"] == dfn[0]["id"], "il live risulta chiuso, col messaggio definitivo")
BC.mandati.clear()
asyncio.run(LV.tick(BC, ora=t0 + timedelta(minutes=20), scarica_fn=finta))
ok(not BC.mandati, "live chiuso: il job non lo ripubblica né lo aggiorna")
ok(N not in [g["numero"] for g in LV.giornate_attive(S, t0 + timedelta(minutes=20))],
   "giornata convalidata: fuori dalle giornate attive, quindi anche /live non la ripubblica (Luca, 26/10)")
asyncio.run(LV.pubblica_definitivo(BC, S, N, "Admin"))
ok([x for x in BC.mandati if x.get("modifica") and x.get("id") == dfn[0]["id"]] and not any("cancellato" in x for x in BC.mandati)
   and [x for x in BC.mandati if x.get("modifica") and x.get("id") == 555],
   "nuova convalida (dopo un ricalcolo): si modificano lo stesso messaggio definitivo e il live")
ok(not any("cambia un risultato" in x.get("text", "") for x in BC.mandati), "stessi esiti: niente messaggio in più")
_r1 = db.q("SELECT casa, vince FROM lega_risultati WHERE stagione = %s AND giornata = %s AND convalidato IS NOT NULL LIMIT 1", (S, N), one=True)
db.q("UPDATE lega_risultati SET vince = %s WHERE stagione = %s AND giornata = %s AND casa = %s",
     ("trasferta" if _r1["vince"] == "casa" else "casa", S, N, _r1["casa"]))
BC.mandati.clear()
_es = asyncio.run(LV.pubblica_definitivo(BC, S, N, "Admin"))
_avv = [x for x in BC.mandati if "cambia un risultato" in x.get("text", "")]
ok(len(_avv) == 1 and "Ora vince" in _avv[0]["text"] and _avv[0].get("reply_to_message_id") == dfn[0]["id"]
   and any(x.get("modifica") and "Aggiornati dopo il ricontrollo" in x["text"] for x in BC.mandati),
   "cambia chi vince: messaggio definitivo modificato e un avviso in più, in risposta " + _es)
db.q("UPDATE lega_risultati SET vince = %s WHERE stagione = %s AND giornata = %s AND casa = %s", (_r1["vince"], S, N, _r1["casa"]))

# ── /notte (Luca, 21/10) ──
import notte as NT
from datetime import date as _date
ok(NT.notte_di_default(datetime(2026, 11, 11, 10, 0, tzinfo=ROMA)) == _date(2026, 11, 10)
   and NT.notte_di_default(datetime(2026, 11, 11, 20, 0, tzinfo=ROMA)) == _date(2026, 11, 11),
   "notte di default: la mattina quella appena passata, la sera quella di stasera")
_tn = NT.testo_notte(S, config.squadra("team01"), DAL)
ok("notte del 10/11" in _tn and "giornata 7" in _tn and "<b>Quintetto</b>" in _tn and "Titolari stanotte" in _tn
   and ("vs " in _tn or "@ " in _tn),
   "/notte: quintetto e panchina della squadra in quella notte\n" + _tn)
_tf = NT.testo_notte(S, config.squadra("team01"), _date(2026, 8, 1))
ok("fuori giornata" in _tf and "Nessuna giornata in corso" in _tf and "Panchina" not in _tf and "provvisori" not in _tf
   and "Nessuna giornata" not in _tn,
   "/notte fuori giornata: una riga lo dice, niente panchina (v182)\n" + _tf)

# ── /partita (Luca, 21 e 23/10) ──
import partita as PA
from numeri import testo as tp
_c7 = LV.calcolo(S, N); _r7 = _c7["risultati"][0]
_d7 = PA.dati(S, N, _r7["casa"], _r7["trasferta"])
_s0 = _d7["squadre"][0]
ok(len(_d7["notti"]) == 3 and _d7["notti"][0].endswith(f"{DAL:%d/%m}") and len(_s0["righe"]) >= 5
   and all(len(x["celle"]) == 3 for x in _s0["righe"]) and _s0["lato"] == "casa",
   f"/partita: una colonna per notte (con la data), quintetto e panchina {_d7['notti']}")
_k = {c["k"] for x in _d7["squadre"][0]["righe"] + _d7["squadre"][1]["righe"] for c in x["celle"]}
ok(_k <= {"fp", "dnp", "prossima", "live", "rinviata", "vuota"} and "fp" in _k, f"/partita: celle fp / DNP / vs @ / vuote {_k}")
# record W-L sotto i loghi (Luca, 09/11): quello di adesso; quello di prima solo se dopo se ne sono convalidate altre
_rr = lambda g, c, t, v: {"giornata": g, "casa": c, "trasferta": t, "vince": v}
_righe = [_rr(1, "A", "B", "casa"), _rr(2, "C", "A", "casa"), _rr(3, "A", "D", "casa"), _rr(4, "E", "A", "trasferta"), _rr(4, "B", "C", "casa")]
ok(PA.record(_righe, "A", 4) == {"record": "3-1", "record_prima": ""}, "record: ultima giornata convalidata, niente «prima»")
ok(PA.record(_righe, "A", 2) == {"record": "3-1", "record_prima": "1-0"}, "record: giornata vecchia, il record di adesso e quello di prima (1-0)")
ok(PA.record(_righe, "A", 5) == {"record": "3-1", "record_prima": ""}, "record: giornata non convalidata, record di adesso = quello di prima")
ok(PA.record(_righe, "Z", 1) == {"record": "0-0", "record_prima": ""}, "record: squadra senza partite 0-0")
ok(PA.record(_righe + [_rr(5, "A", "B", "pari")], "A", 5)["record"] == "3-1-1", "record: un pareggio (solo klra) come terzo numero")
import classifica as _CLr
_conv7 = _CLr.risultati(S)
ok(all(sq["record"] == PA.record(_conv7, sq["id"], N)["record"] and "record_prima" in sq for sq in _d7["squadre"]),
   f"/partita: il record dai risultati convalidati {[(sq['id'], sq['record'], sq['record_prima']) for sq in _d7['squadre']]}")
ok(PA.immagine({**_d7, "squadre": [{**_d7["squadre"][0], "record": "6-3", "record_prima": "4-2"}, _d7["squadre"][1]]})[:4] == b"\x89PNG",
   "/partita: immagine col record e «prima di questa partita»")
_png = PA.immagine(_d7)
if _os_t := __import__("os").environ.get("PARTITA_TEMPI"):
    import time as _tm, cProfile as _cp, pstats as _ps
    _t0x = _tm.perf_counter(); _dx = PA.dati(S, N, _r7["casa"], _r7["trasferta"]); _t1x = _tm.perf_counter(); PA.immagine(_dx); _t2x = _tm.perf_counter()
    print(f"TEMPI dati {_t1x - _t0x:.3f}s immagine {_t2x - _t1x:.3f}s")
    _pr = _cp.Profile(); _pr.enable(); PA.dati(S, N, _r7["casa"], _r7["trasferta"]); _pr.disable()
    _ps.Stats(_pr).sort_stats("cumulative").print_stats(18)
if _os_pa := __import__("os").environ.get("PARTITA_PNG"): open(_os_pa, "wb").write(_png)
# v7.5.3 (Luca, 11/11): le partite da giocare con l'orario di Roma; lo status dell'ultimo report finché la giornata si gioca
_pp = {"casa": "LAL", "trasferta": "BOS", "stato": "STATUS_SCHEDULED", "inizio": datetime(2026, 11, 12, 0, 30, tzinfo=timezone.utc)}
ok(PA._cella({}, "x", "LAL", "d", {("LAL", "d"): _pp}, {}) == {"t": "vs BOS", "k": "prossima", "o": "01:30"}
   and PA._cella({}, "x", "BOS", "d", {("BOS", "d"): {**_pp, "inizio": None}}, {})["o"] == "", "/partita: da giocare con l'orario (Roma)")
_a7 = next(r for r in _c7["squadre"][_r7["casa"]]["quintetto"] if r.get("atleta"))["atleta"]
db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, squadra, stato, dettaglio, preso) VALUES (%s, %s, 'x', 'LAL', 'Questionable', '', %s)",
     (date.today(), _a7, datetime.now(timezone.utc) + timedelta(days=4000)))
_sc_vero = PA._stato_calcolo
PA._stato_calcolo = lambda s, n: None
_d7g = PA.dati(S, N, _r7["casa"], _r7["trasferta"], ora=datetime(2000, 1, 1, tzinfo=timezone.utc))
PA._stato_calcolo = _sc_vero
_ri = {r["nome"]: r for r in _d7g["squadre"][0]["righe"]}
ok(_d7g["stato"] == "da giocare" and any(r["inf"] == "Q" and r["inf_k"] == "dubbio" for r in _ri.values())
   and all(r["inf"] == "" for r in _d7["squadre"][0]["righe"]), "/partita: lo status abbreviato finché si gioca, non a giornata calcolata")
ok(PA.immagine(_d7g)[:4] == b"\x89PNG", "/partita: immagine con lo status")
# ── /xpartita (v7.47.0, Luca 01/12; mockup approvato): xFP, «Conta» atteso, FADD prevista, probabilità di vittoria ──
import xpartita as XP
ok(XP.quarti(28.4) == 28.5 and XP.quarti(28.37) == 28.25 and XP.quarti(-1.1) == -1.0, "xFP della singola partita al quarto")
_st = XP.stima([20.0] * 10, [40.0] * 30)
ok(abs(_st["mu"] - (20 * 25 + 40 * 5) / 30) < 1e-9 and _st["n"] == 10,
   f"10 partite: pesi 5×3 + 5×2 = 25, la stagione scorsa vale 10 × (1 − 10/20) = 5 partite ({_st['mu']:.2f})")
ok(XP.stima([30.0] * 25, [10.0] * 30)["mu"] == 30 and XP.stima([], [12.0, 14.0])["mu"] == 13
   and XP.stima([], [])["mu"] == 0 and XP.stima([25.0, 25.0], [])["sd"] == XP.DEV_MINIMA * 25,
   "dopo 20 partite solo quest'anno; senza partite la stagione scorsa; senza niente 0; poche partite: deviazione dalla scorsa o il 35%")
ok(XP.trascorso({"stato": "STATUS_HALFTIME"}) == 0.5 and XP.trascorso({"stato": "STATUS_IN_PROGRESS", "periodo": 3, "orologio": "6:00"}) == 0.625
   and XP.trascorso({"stato": "STATUS_IN_PROGRESS", "periodo": 5, "orologio": "1:00"}) == 0.97, "partita in corso: quanta ne è passata")
_g5 = lambda v, att=(): {"fisso": v, "vere": [v] if not att else [], "attese": list(att)}
_sq = lambda tit, pan: {"tit": [_g5(v) for v in tit], "pan": [_g5(v) for v in pan]}
ok(XP.probabilita(_sq([22] * 5, [10] * 4), _sq([20] * 5, [10] * 4), 3.0, 50) == (1.0, 0.0)
   and XP.probabilita(_sq([20] * 5, [10] * 4), _sq([20] * 5, [10] * 4), 3.0, 50) == (0.0, 1.0),
   "senza niente da giocare: 113 – 100 vince la casa; 103 – 100 con panchine uguali resta sotto lo scarto, vince la trasferta")
_pc, _pt = XP.probabilita({"tit": [_g5(0, [(20, 8)])] * 5, "pan": [_g5(0, [(10, 5)])] * 4},
                          {"tit": [_g5(0, [(20, 8)])] * 5, "pan": [_g5(0, [(10, 5)])] * 4}, 3.0, 4000, "x")
ok(0.3 < _pc < 0.7 and abs(_pc + _pt - 1) < 1e-9, f"squadre uguali da giocare: vicino a metà ({_pc:.2f})")
ok([XP._pct(x) for x in (0.0, 0.003, 0.5, 0.996, 1.0)] == [0, 1, 50, 99, 100], "percentuali: 0 e 100 solo se certe")
_pid = [p["espn_id"] for p in db.partite_nba(_g["dal"], _g["al"])]
_vecchi = db.q("SELECT espn_id, stato FROM nba_partite WHERE espn_id = ANY(%s)", (_pid,), many=True)
_sq_tit = (_c7["punti"].get(_a7) or {}).get("squadra")
_ultima = db.q("SELECT espn_id FROM nba_partite WHERE espn_id = ANY(%s) AND %s IN (casa, trasferta) ORDER BY inizio DESC LIMIT 1",
              (_pid, _sq_tit), one=True)
ok(_ultima is not None, f"/xpartita: una partita NBA della giornata per {_sq_tit} da rimettere «da giocare»")
db.q("UPDATE nba_partite SET stato = 'STATUS_SCHEDULED' WHERE espn_id = %s", (_ultima["espn_id"],))
PA._stato_calcolo = lambda s, n: None
_dx = PA.dati(S, N, _r7["casa"], _r7["trasferta"], proiezione=True)
_dn = PA.dati(S, N, _r7["casa"], _r7["trasferta"])
# v7.50.0: compagni Out (+b a partita per ciascuno), con b e assenti finti: le celle salgono di b, la nota lo dice
_nba_x = next(c_ for sq in _dx["squadre"] for r_ in sq["righe"] for c_ in [r_] if any(cc.get("x") for cc in r_["celle"]))["nba"]
_co, _bx = XP.compagni_out, XP.b_assente
XP.compagni_out = lambda squadre, s_, prima: {_nba_x: ["Compagno Finto", "Altro Finto"]}
XP.b_assente = lambda s_, prima=None: (1.5, 321)
PA._stato_calcolo = lambda s, n: None
db.q("UPDATE nba_partite SET stato = 'STATUS_SCHEDULED' WHERE espn_id = %s", (_ultima["espn_id"],))
_dxo = PA.dati(S, N, _r7["casa"], _r7["trasferta"], proiezione=True)
for _r0 in _vecchi:
    db.q("UPDATE nba_partite SET stato = %s WHERE espn_id = %s", (_r0["stato"], _r0["espn_id"]))
PA._stato_calcolo = _sc_vero
XP.compagni_out, XP.b_assente = _co, _bx
_cx = lambda d_: [c_["x"] for sq in d_["squadre"] for r_ in sq["righe"] if r_["nba"] == _nba_x for c_ in r_["celle"] if c_.get("x")]
ok(_cx(_dxo) and all(abs(float(b_.replace(",", ".")) - float(a_.replace(",", ".")) - 3.0) <= 0.25 for a_, b_ in zip(_cx(_dx), _cx(_dxo))),
   f"compagni Out: due assenti × 1,5 = +3 a partita nelle celle ({_cx(_dx)} → {_cx(_dxo)})")
ok(any(nt.startswith("Compagni Out: +1,50") and "321 partite" in nt and "mancano Compagno Finto, Altro Finto" in nt for nt in _dxo["note"]),
   "compagni Out: la nota col b del giorno e chi manca")
if _os_xo := __import__("os").environ.get("XPARTITA_OUT_PNG"): open(_os_xo, "wb").write(PA.immagine(_dxo))
PA._stato_calcolo = _sc_vero
for _r0 in _vecchi:
    db.q("UPDATE nba_partite SET stato = %s WHERE espn_id = %s", (_r0["stato"], _r0["espn_id"]))
_pr7 = _dx.get("proiezione") or {}
_xc = [c for sq in _dx["squadre"] for r in sq["righe"] for c in r["celle"] if c.get("x")]
ok(_pr7 and sum(_pr7["vittoria"]) == 100 and _dx["filigrana"] == "PROIEZIONE" and _xc,
   f"/xpartita: gli xFP nelle notti da giocare, la probabilità, la filigrana {_pr7}")
ok(_pr7 and abs(sum(_pr7["p"]) - 1) < 1e-9 and abs(_pr7["p"][0] * 100 - _pr7["vittoria"][0]) <= 1,
   "v8.13.0: anche le probabilità esatte (per le quote delle Fantaschedine)")
ok(all(float(c["x"].replace(",", ".")) * 4 == int(float(c["x"].replace(",", ".")) * 4) for c in _xc), "gli xFP nelle celle sono al quarto")
ok(any(r["tag"] in ("x", "xentra") for sq in _dx["squadre"] for r in sq["righe"]) and "proiezione" not in _dn
   and not any(k.startswith("_") for sq in _dn["squadre"] for r in sq["righe"] for k in r),
   "/xpartita: il «Conta» atteso in corsivo; /partita resta com'era, senza i campi di lavoro")
_tot = [float(sq["totale"].replace(",", ".")) for sq in _dx["squadre"]]
ok(all(abs(round(t * 8) / 8 - t) <= 0.005 for t in _tot), f"totali attesi all'ottavo {_tot}")
_ix = PA.immagine(_dx)
import struct as _stx
ok(_ix[:4] == b"\x89PNG" and max(_stx.unpack(">II", _ix[16:24])) <= PA.LATO_TELEGRAM,
   f"/xpartita: l'immagine (filigrana, barra delle probabilità), mai oltre {PA.LATO_TELEGRAM} px (Telegram la ricomprimerebbe) {_stx.unpack('>II', _ix[16:24])}")
ok(_dx["note"][0].startswith("xFP = fantapunti attesi"), "/xpartita: cosa sono gli xFP, in cima alle note")
if _os_xp := __import__("os").environ.get("XPARTITA_PNG"): open(_os_xp, "wb").write(PA.immagine(_dx))
# v7.51.0: gli Out rientrano con la quota del giorno; deviazione per k (strumenti/calibra_probabilita.py)
from datetime import date as _dq
_qg1, _qg2 = _dq(2026, 12, 1), _dq(2026, 12, 2)
_qpg = {(sq_, d_): {"espn_id": f"q{d_.day}", "casa": "AAA", "trasferta": "BBB", "data_et": d_, "stato": "STATUS_SCHEDULED"}
        for d_ in (_qg1, _qg2) for sq_ in ("AAA", "BBB")}
_qrow = lambda a, ruolo: {"_a": a, "_ruolo": ruolo, "_ceduto": False, "nome": a.upper(), "nba": "AAA",
                          "celle": [{}, {}], "conta": "", "tag": ""}
_qpun = {a: {"fp": 0.0, "come": "zero", "squadra": "AAA"} for a in ["q0", "q1", "q2", "q3", "q4", "qp0", "qp1"]}
def _qsq(mu_pg=30.0, mu_pan=10.0, sd=0.0):
    righe = [_qrow(a, r) for a, r in zip(["q0", "q1", "q2", "q3", "q4"], ["PG", "SG", "SF", "PF", "C"])] + \
            [_qrow("qp0", "C"), _qrow("qp1", "PG")]
    xx = {a: {"mu": 20.0, "sd": sd, "n": 10} for a in _qpun}
    xx["q0"], xx["qp1"] = {"mu": mu_pg, "sd": sd, "n": 10}, {"mu": mu_pan, "sd": sd, "n": 10}
    return {"righe": righe}, xx
_qs, _qx = _qsq()
_sxq = XP.squadra(_qs, {"fadd": None}, {"punti": _qpun}, [_qg1, _qg2], _qpg, {}, {"q0": "Out"}, _qx, {"b": 0.0},
                  {"quota": 0.6, "giorno": _qg1})
_r0q, _rpq = _qs["righe"][0], _qs["righe"][6]
ok(_r0q["celle"][0].get("out") and _r0q["celle"][1].get("x") == "30,00" and _r0q["celle"][1].get("quota") == "60%"
   and not _r0q["celle"][0].get("x"), f"Out: OUT nel giorno del report, xFP e quota nelle partite dopo ({_r0q['celle']})")
ok(_r0q["tag"] == "xforse" and _r0q["conta"] == "30,00" and _r0q["quota"] == "60%" and _rpq["tag"] == "xse"
   and _rpq["quota"] == "40%" and _sxq["fadd_forse"] and not _sxq["fadd"] and _sxq["se_gioca"],
   f"Out: «se gioca» con la quota, chi entra con la FADD col resto ({_r0q['tag']} {_r0q['conta']} {_r0q.get('quota')}; "
   f"{_rpq['tag']} {_rpq['conta']} {_rpq.get('quota')})")
ok(abs(_sxq["totale"] - (80.0 + 0.6 * 30.0 + 0.4 * 10.0)) < 0.01, f"Out: totale atteso con la quota ({_sxq['totale']})")
# v8.32.0 (Luca, 16/12: «il report e lo status restano dal giorno prima»): con la data della voce di ESPN salta di
# sicuro solo la prossima partita, e solo se la voce è più nuova dell'ultima partita della sua squadra
from datetime import datetime as _dtq, timezone as _tzq
_ult = _dtq(2026, 11, 30, 0, 30, tzinfo=_tzq.utc)
def _qprova(agg, ritorno=None):
    qs, qx = _qsq()
    XP.squadra(qs, {"fadd": None}, {"punti": _qpun}, [_qg1, _qg2], _qpg, {}, {"q0": "Out"}, qx, {"b": 0.0},
               {"quota": 0.6, "giorno": _qg1, "info": {"q0": {"aggiornato": agg, "rientro": ritorno}}, "ultime": {"AAA": _ult}})
    return [("OUT" if c.get("out") else c.get("quota")) for c in qs["righe"][0]["celle"]]
ok(_qprova(_dtq(2026, 11, 30, 4, 0, tzinfo=_tzq.utc)) == ["OUT", "60%"],
   "voce aggiornata dopo l'ultima partita: la prossima la salta, quella dopo con la quota")
ok(_qprova(_dtq(2026, 11, 29, 18, 0, tzinfo=_tzq.utc)) == ["60%", "60%"],
   "voce più vecchia dell'ultima partita (stato rimasto dalla sera prima): anche la prossima con la quota")
ok(_qprova(_dtq(2026, 11, 29, 18, 0, tzinfo=_tzq.utc), _dq(2026, 12, 3)) == ["OUT", "OUT"]
   and _qprova(_dtq(2026, 11, 29, 18, 0, tzinfo=_tzq.utc), _dq(2026, 12, 2)) == ["OUT", "60%"],
   "rientro previsto da ESPN: le partite prima di quel giorno le salta")
_qs5, _qx5 = _qsq()
XP.squadra(_qs5, {"fadd": None}, {"punti": _qpun}, [_qg1, _qg2], _qpg, {}, {"q0": "Out"}, _qx5, {"b": 0.0},
           {"quota": 0.6, "giorno": _qg1, "info": {}, "ultime": {}})
ok([("OUT" if c.get("out") else c.get("quota")) for c in _qs5["righe"][0]["celle"]] == ["OUT", "60%"],
   "snapshot senza la data di ESPN: come prima, fino al giorno del report")
# probabilità: punteggi fissi (deviazione 0): Alfa 110 se l'Out gioca, 90 se entra il panchinaro; l'altra 102,5
# → vince Alfa solo se l'Out gioca, la probabilità è la quota
_qs2, _qx2 = _qsq()
_avv = XP.squadra(_qs2, {"fadd": None}, {"punti": _qpun}, [_qg1, _qg2], _qpg, {}, {}, {a: {"mu": 20.5, "sd": 0.0, "n": 10} for a in _qpun},
                  {"b": 0.0}, {"quota": 0.6, "giorno": _qg1})
_pq = XP.probabilita(_sxq, _avv, 0.0, n=4000, seme="q")[0]
ok(abs(_pq - 0.6) < 0.03, f"probabilità: l'Out che decide la sfida gioca con la sua quota ({_pq:.3f} ≈ 0,60)")
_qs3, _qx3 = _qsq()
_vecchio = XP.squadra(_qs3, {"fadd": None}, {"punti": _qpun}, [_qg1, _qg2], _qpg, {}, {"q0": "Out"}, _qx3, {"b": 0.0})
ok(_vecchio["fadd"] and not _vecchio["se_gioca"] and XP.probabilita(_vecchio, _avv, 0.0, n=500, seme="q")[0] == 0.0,
   "senza quota (come prima della v7.51.0): l'Out non gioca, FADD prevista, Alfa perde sempre")
_qs4, _qx4 = _qsq(sd=4.0)
_s4 = XP.squadra(_qs4, {"fadd": None}, {"punti": _qpun}, [_qg1, _qg2], _qpg, {}, {}, _qx4, {"b": 0.0}, {"quota": 0.6, "giorno": _qg1})
_qs5, _ = _qsq(sd=4.0)
_s5 = XP.squadra(_qs5, {"fadd": None}, {"punti": _qpun}, [_qg1, _qg2], _qpg, {}, {}, {a: {"mu": 18.0, "sd": 4.0, "n": 10} for a in _qpun},
                 {"b": 0.0}, {"quota": 0.6, "giorno": _qg1})
_p1, _p3 = XP.probabilita(_s4, _s5, 0.0, n=3000, seme="k")[0], XP.probabilita(_s4, _s5, 0.0, n=3000, seme="k", k=3.0)[0]
ok(_p1 > _p3 > 0.5, f"k: deviazione più larga, favorita meno sicura ({_p1:.3f} → {_p3:.3f})")
XP._STIME_CACHE.clear()
_stq = XP.stime(S)
ok(0 < _stq["quota"] < 1 and _stq["k"] > 0 and _stq["out"] >= _stq["rientrati"] >= 0 and XP.stime(S) is _stq,
   f"stime del giorno: quota (Laplace) e k sulla stagione, in memoria per il giorno ({_stq})")
_dxq = json.loads(json.dumps(_dx, default=str))
_rq = _dxq["squadre"][0]["righe"]
_rq[0].update(tag="xforse", conta="26,00", quota="55%")
_rq[0]["celle"][0].update(k="prossima", t="vs NYK", out=True)
_rq[5].update(tag="xse", conta="15,00", quota="45%")
_rq[5]["celle"][0].update(k="prossima", t="@BOS", x="15,50", quota="45%")
_iq = PA.immagine(_dxq)
ok(_iq[:4] == b"\x89PNG", "/xpartita: l'immagine con un Out (OUT, xFP più chiari con la quota, chi entra se non gioca)")
if _os_xq := __import__("os").environ.get("XPARTITA_RIENTRO_PNG"): open(_os_xq, "wb").write(_iq)
_ng = XP.giornata(S)
ok(_ng is None or not PA._stato_calcolo(S, _ng["numero"]), f"/xpartita: la prima giornata non calcolata ({_ng and _ng['numero']})")
_rx = []
class _MsgX:
    async def reply_text(self, t, **k): _rx.append(("t", t))
    async def reply_photo(self, p, **k): _rx.append(("f", k))
asyncio.run(XP.cmd_xpartita(types.SimpleNamespace(effective_message=_MsgX(), effective_user=types.SimpleNamespace(id=1)),
                            types.SimpleNamespace(args=["G3"])))
ok(_rx and _rx[-1][0] == "t" and "solo per la giornata in corso" in _rx[-1][1], "/xpartita G3: rifiutato, solo la giornata in corso")
db.q("DELETE FROM nba_infortuni WHERE atleta = %s AND preso > NOW() + INTERVAL '3000 days'", (_a7,))
ok(_png[:8] == b"\x89PNG\r\n\x1a\n" and len(_png) > 20000, "/partita: immagine Typst")
# «dati aggiornati alle…» (Luca, 01/11): l'ultimo giro del live o l'ultimo tabellino definitivo della giornata
_g7 = db.giornata(S, N)
db.q("UPDATE nba_partite SET tabellino = %s WHERE data_et BETWEEN %s AND %s",
     (datetime(2026, 11, 12, 7, 30, tzinfo=timezone.utc), _g7["dal"], _g7["al"]))
db.q("DELETE FROM lega_live WHERE stagione = %s AND giornata = %s", (S, N))
ok(PA.dati_alle(S, N, _g7, datetime(2026, 11, 12, 10, 0, tzinfo=timezone.utc)) == "dati aggiornati alle 08:30"
   and PA.dati_alle(S, N, _g7, datetime(2026, 11, 13, 10, 0, tzinfo=timezone.utc)) == "dati aggiornati il 12/11 alle 08:30",
   "/partita: dati aggiornati alle… (oggi solo l'ora, un altro giorno anche la data)")
db.q("INSERT INTO lega_live (stagione, giornata, aggiornato) VALUES (%s, %s, %s)", (S, N, datetime(2026, 11, 12, 8, 5, tzinfo=timezone.utc)))
ok(PA.dati_alle(S, N, _g7, datetime(2026, 11, 12, 10, 0, tzinfo=timezone.utc)) == "dati aggiornati alle 09:05",
   "/partita: il giro del live più recente del tabellino vale lui")
db.q("DELETE FROM lega_live WHERE stagione = %s AND giornata = %s", (S, N))
# tribuna (Luca, 02/11): a roster alla scadenza, né in quintetto né in panchina, col punteggio della giornata
_gt = db.giornata(S, N)
_casa = _r7["casa"]
_np7 = db.partite_nba(_gt["dal"], _gt["al"])
import collections as _col
_sq1 = _col.Counter(t for p in _np7 if p["stato"] == "STATUS_FINAL" for t in (p["casa"], p["trasferta"])).most_common(1)[0][0]
db.q("DELETE FROM transazioni WHERE note = 'prova tribuna'"); db.q("DELETE FROM nba_tabellini WHERE atleta LIKE 'trib%%'")
db.q("DELETE FROM giocatori WHERE nome_common LIKE 'Trib %%'")
_tg = {}
for _nome, _espn, _sq in [("Trib Due Partite", "trib1", _sq1), ("Trib Senza Squadra", None, None), ("Trib Ceduto Dopo", "trib3", "ZZZ"),
                          ("Trib Arrivato Dopo", "trib4", _sq1)]:
    _tg[_nome] = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
                      (_nome, _nome, _nome.lower(), _espn), one=True)["id"]
    if _espn:
        db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES (%s, %s, %s) ON CONFLICT (atleta) DO UPDATE SET squadra = EXCLUDED.squadra",
             (_espn, _nome, _sq))
_pre, _post = _gt["prima_partita"] - timedelta(days=2), _gt["prima_partita"] + timedelta(hours=3)
for _nome, _movs in [("Trib Due Partite", [(None, _casa, _pre)]), ("Trib Senza Squadra", [(None, _casa, _pre)]),
                     ("Trib Ceduto Dopo", [(None, _casa, _pre), (_casa, "team99", _post)]), ("Trib Arrivato Dopo", [(None, _casa, _post)])]:
    for _da, _a, _ts in _movs:
        db.q("INSERT INTO transazioni (tipo, oggetto, giocatore_id, team_id_da, team_id_a, stagione, timestamp, note) "
             "VALUES ('signed', 'giocatore', %s, %s, %s, %s, %s, 'prova tribuna')", (_tg[_nome], _da, _a, S, _ts))
_due = [p for p in _np7 if _sq1 in (p["casa"], p["trasferta"]) and p["stato"] == "STATUS_FINAL"][:2]
for _p, _f in zip(_due, (20.0, 30.0)):
    db.q("INSERT INTO nba_tabellini (partita, atleta, nome, squadra, giocato, minuti, fp) VALUES (%s, 'trib1', 'Trib Due Partite', %s, TRUE, 30, %s)",
         (_p["espn_id"], _sq1, _f))
_d9 = PA.dati(S, N, _r7["casa"], _r7["trasferta"], ora=_gt["prima_partita"] + timedelta(days=3))
_tr = {x["nome"]: x for x in _d9["squadre"][0]["tribuna"]}
_attesa = "25,00 (20,00 · 30,00)" if len(_due) == 2 else ("20,00" if _due else None)
ok("Trib Due Partite" in _tr and (_attesa is None or _tr["Trib Due Partite"]["t"] == _attesa)
   and _tr["Trib Senza Squadra"]["t"] == "NA" and _tr["Trib Ceduto Dopo"]["t"] == "—" and "Trib Arrivato Dopo" not in _tr,
   f"/partita, tribuna: media e partite, NA, ceduto dopo la scadenza nella squadra vecchia, arrivato dopo no ({_tr})")
ok(list(_tr)[0] == "Trib Due Partite" and list(_tr)[-1] == "Trib Senza Squadra", "tribuna: prima i punteggi, NA in fondo")
_sch = {x["nome"] for x in _d9["squadre"][0]["righe"]}
ok(not (_sch & set(_tr)), "tribuna: niente schierati")
ok(PA.immagine(_d9)[:4] == b"\x89PNG", "/partita: immagine con la tribuna")
db.q("DELETE FROM nba_tabellini WHERE atleta = 'trib1'"); db.q("DELETE FROM transazioni WHERE note = 'prova tribuna'")
db.q("DELETE FROM nba_atleti WHERE atleta IN ('trib1', 'trib3', 'trib4')"); db.q("DELETE FROM giocatori WHERE id = ANY(%s)", (list(_tg.values()),))
_pd = PA.immagine({**_d7, "dati_alle": "dati aggiornati alle 08:30"})
if _os_pa: open(_os_pa, "wb").write(_pd)
ok(_pd[:4] == b"\x89PNG", "/partita: immagine con l'ora dei dati")
_sl = db.q("SELECT * FROM lega_risultati WHERE stagione = %s AND giornata = %s AND casa = %s", (S, N, _r7["casa"]), one=True)
if _sl and _sl.get("convalidato"):
    db.q("UPDATE lega_risultati SET punti_casa = punti_casa + 1 WHERE stagione = %s AND giornata = %s AND casa = %s", (S, N, _r7["casa"]))
    _d8 = PA.dati(S, N, _r7["casa"], _r7["trasferta"])
    ok(_d8["squadre"][0]["punti"] == tp(float(_sl["punti_casa"]) + 1) and "risultato convalidato" in _d8["note"][0],
       "giornata convalidata: in testa il risultato salvato; se il ricalcolo di oggi differisce lo dice")
    db.q("UPDATE lega_risultati SET punti_casa = punti_casa - 1 WHERE stagione = %s AND giornata = %s AND casa = %s", (S, N, _r7["casa"]))
_sq = config.squadre()
ok(PA.leggi_argomenti(["Alfa", "G3"], _sq)[:2] == ([config.squadra("team01")], 3), "/partita Alfa G3")
ok([t["id"] for t in PA.leggi_argomenti(["Alfa", "-", "Beta"], _sq)[0]] == ["team01", "team02"]
   and [t["id"] for t in PA.leggi_argomenti(["Alfa", "Beta"], _sq)[0]] == ["team01", "team02"], "/partita Alfa - Beta e Alfa Beta")
ok(PA.leggi_argomenti(["Nessunaaa", "Zzzz"], _sq)[2], "squadra che non c'è: errore")
_conv = {x["giornata"] for x in db.q("SELECT giornata FROM lega_calcoli WHERE stagione = %s AND stato = 'convalidata'", (S,), many=True) or []}
_aperte = [g["numero"] for g in db.giornate(S) if g["numero"] not in _conv]
ok(PA.giornata_di_default(S)["numero"] == (min(_aperte) if _aperte else max(g["numero"] for g in db.giornate(S))),
   "giornata di default: la prima non convalidata (la stessa fino alla convalida)")
from datetime import date as _dd, datetime as _dt, timezone as _tz, timedelta as _td
_vg, _vq = PA.db.giornate, PA.db.q
PA.db.giornate = lambda s_: [{"numero": 1, "dal": _dd(2026, 10, 20), "al": _dd(2026, 10, 22)},
                             {"numero": 2, "dal": _dd(2026, 10, 23), "al": _dd(2026, 10, 25)}]
PA.db.q = lambda sql, params=None, **k: [{"giornata": 1}] if "stato = 'convalidata'" in sql else _vq(sql, params, **k)
ok(PA.giornata_di_default(S, datetime(2026, 10, 23, 15, 59, tzinfo=ROMA))["numero"] == 1
   and PA.giornata_di_default(S, datetime(2026, 10, 23, 16, 0, tzinfo=ROMA))["numero"] == 2,
   "G1 convalidata: la G2 solo dalle 16 del suo primo giorno, prima ancora la G1")
PA.db.q = lambda sql, params=None, **k: [] if "stato = 'convalidata'" in sql else _vq(sql, params, **k)
ok(PA.giornata_di_default(S, datetime(2026, 10, 24, 12, 0, tzinfo=ROMA))["numero"] == 1, "G1 non ancora convalidata: resta la G1")
# /giornata e /risultati senza numero: la stessa giornata di /partita (Luca, 25/10)
import calendario as _CAL, handlers as _HG
_vista = []
class _MsgG:
    async def reply_text(self, t, **k): _vista.append(t)
_vero_dm = _CAL.da_mostrare
_CAL.da_mostrare = lambda s_, ora=None: db.giornate(s_)[0]
import nba as _NBg
_vog = _NBg.oggi_et; _NBg.oggi_et = lambda: _dd(2026, 10, 1)   # giornata non ancora iniziata: l'elenco delle partite
asyncio.run(_HG.cmd_risultati(types.SimpleNamespace(effective_message=_MsgG(), effective_user=types.SimpleNamespace(id=900)),
                             types.SimpleNamespace(args=[], bot=None)))
_CAL.da_mostrare = _vero_dm
_NBg.oggi_et = _vog
ok(_vista and f"iornata {db.giornate(S)[0]['numero']}" in _vista[0] and PA.giornata_di_default(S) == _CAL.da_mostrare(S),
   "/giornata e /risultati senza numero: stessa regola di /partita (la finita resta fino alle 16 del primo giorno della nuova)")
PA.db.giornate, PA.db.q = _vg, _vq
ok(PA.sfide(S, _r7["casa"], _r7["trasferta"]) and all(x["giornata"] for x in PA.sfide(S, _r7["casa"])), "sfide tra due squadre")
# v8.34.0 (bug, Luca 17/12: «/partita Henry Brownie» → NameError): due squadre che si affrontano più volte, i bottoni
_sq2 = config.squadre()[:2]
_sfv = PA.sfide
setattr(PA, "sfide", lambda s_, a_, b_=None: [{"giornata": 3, "casa": _sq2[0]["id"], "trasferta": _sq2[1]["id"]},
                                            {"giornata": 14, "casa": _sq2[1]["id"], "trasferta": _sq2[0]["id"]}])
class _MsgPv:
    def __init__(s_): s_.kb = None
    async def reply_text(s_, t, reply_markup=None, **k): s_.t, s_.kb = t, reply_markup
_mpv = _MsgPv()
asyncio.run(PA.cmd_partita(types.SimpleNamespace(effective_message=_mpv, effective_user=types.SimpleNamespace(id=1)),
                           types.SimpleNamespace(args=[_sq2[0]["nome"], "-", _sq2[1]["nome"]])))
setattr(PA, "sfide", _sfv)
_bpv = [b for r_ in (_mpv.kb.inline_keyboard if _mpv.kb else []) for b in r_]
ok(_mpv.t == "Quale partita?" and [b.text[:3] for b in _bpv] == ["G3:", "G14"] and _bpv[1].callback_data.startswith("pt:14:"),
   f"due squadre che si affrontano due volte: un bottone per partita {[b.text for b in _bpv]}")

# ── /player ──
import player as PLY
gid1 = next(v for k, v in gid.items() if db.q("SELECT espn_id FROM giocatori WHERE id = %s", (v,), one=True)["espn_id"] == "r1")
_nc = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES ('Noah Clowney', 'Noah Clowney', 'noah clowney') RETURNING id", one=True)["id"]
ok([g["id"] for g in PLY.cerca("Clowney Noah")] == [_nc] and [g["id"] for g in PLY.cerca("clowny noah")] == [_nc],
   "/player: cognome e nome invertiti, anche con un errore (Luca, 31/10)")
db.q("DELETE FROM giocatori WHERE id = %s", (_nc,))
sc = PLY.scheda(gid1)
ok("🇺🇸 NBA:" in sc and "🏆 Fantabasket: <b>" in sc and "media <b>" in sc and "Ultime partite" in sc and "fantapunti" in sc,
   "/player: NBA, fantabasket, media e ultime partite\n" + sc)
# v87: media delle ultime 5 giocate, solo da 6 in su (Luca, 09/11)
import calcolo as _CAu
from numeri import ottavi as _ott
_a1 = db.q("SELECT espn_id FROM giocatori WHERE id = %s", (gid1,), one=True)["espn_id"]
_tu = db.q("""SELECT t.* FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
               WHERE t.atleta = %s AND p.stagione = %s AND p.tipo = ANY(%s) ORDER BY p.inizio""", (_a1, S, list(PLY.TIPI)), many=True) or []
_cu = [r for r in _tu if _CAu.conta(r)]
if len(_cu) > 5:
    _att = tp(_ott(sum(float(r["fp"]) for r in _cu[-5:]) / 5))
    ok(f"📈 Ultime 5 giocate: media <b>{_att}</b> fantapunti" in sc, f"/player: media delle ultime 5 giocate ({_att}, {len(_cu)} giocate)")
else:
    ok("Ultime 5 giocate" not in sc, f"/player: con {len(_cu)} giocate niente media delle ultime 5 (sarebbe quella della stagione)")
_orig_q = PLY.db.q
_fin = [{"partita": f"u{i}", "data_et": _dd(2026, 10, 20 + i), "casa": "NYK", "trasferta": "BOS", "squadra": "NYK", "giocato": True,
         "minuti": 0 if i == 6 else 20 + i, "fp": 0.0 if i == 6 else 10.0 + i, **{k: 1 for k in ("pts", "oreb", "dreb", "ast", "stl", "blk", "tov", "fgm", "fga", "tpm", "tpa", "ftm", "fta")}}
        for i in range(8)]
PLY.db.q = lambda sql, *a, **k: _fin if "FROM nba_tabellini t JOIN nba_partite" in sql else _orig_q(sql, *a, **k)
try:
    _sf = PLY.scheda(gid1)
finally:
    PLY.db.q = _orig_q
# la 6 con 0 minuti e 0 punti non conta (come nella media della stagione): ultime 5 = 12, 13, 14, 15, 17 → 14,20 (esatta, v8.5.1); minuti 22..25 e 27
ok("📈 Ultime 5 giocate: media <b>14,20</b> fantapunti · 24,2 min" in _sf, "/player: media delle ultime 5 senza la partita a 0 minuti\n" + _sf)
# data di nascita ed età; partite saltate di fila in una riga sola (Luca, 25/10)
from datetime import date as _dd, datetime as _dt, timezone as _tz, timedelta as _td
ok(PLY.eta(_dd(2004, 1, 4), _dd(2026, 1, 3)) == 21 and PLY.eta(_dd(2004, 1, 4), _dd(2026, 1, 4)) == 22, "/player: età giusta il giorno prima e il giorno del compleanno")
db.q("UPDATE giocatori SET data_nascita = '2004-01-04' WHERE id = %s", (gid1,))
ok("🎂 04/01/2004 (" in PLY.scheda(gid1), "/player: data di nascita con l'età")
# v7.1.0: la prossima partita NBA
from datetime import datetime as _dt2, timezone as _tz2, date as _d2
db.salva_partite_nba([{"espn_id": "pp1", "stagione": S, "tipo": 2, "data_et": _d2(2030, 1, 4), "casa": "ZZB", "trasferta": "ZZA",
                       "inizio": _dt2(2030, 1, 5, 0, 30, tzinfo=_tz2.utc), "stato": "STATUS_SCHEDULED"},
                      {"espn_id": "pp0", "stagione": S, "tipo": 2, "data_et": _d2(2030, 1, 2), "casa": "ZZA", "trasferta": "ZZC",
                       "inizio": _dt2(2030, 1, 3, 0, 0, tzinfo=_tz2.utc), "stato": "STATUS_POSTPONED"}])
_pp = PLY.prossima_partita("ZZA", _dt2(2030, 1, 1, tzinfo=_tz2.utc))
ok(_pp == "📅 Prossima: @ <b>ZZB</b>, sab 05/01 ore 01:30", f"/player: prossima partita (trasferta, ora italiana, saltata la rinviata) {_pp}")
ok(PLY.prossima_partita("ZZA", _dt2(2030, 2, 1, tzinfo=_tz2.utc)) == "", "/player: nessuna partita in calendario, nessuna riga")
db.q("DELETE FROM nba_partite WHERE espn_id IN ('pp0', 'pp1')")
db.q("UPDATE giocatori SET data_nascita = NULL WHERE id = %s", (gid1,))
_P = lambda i, d: {"espn_id": f"x{i}", "data_et": d, "casa": "NYK", "trasferta": "BOS", "squadra": "NYK"}
_parts = [_P(i, _dd(2026, 11, i)) for i in range(1, 15)]
_tb = [{"partita": "x1", "data_et": _dd(2026, 11, 1), "squadra": "NYK", "casa": "NYK", "trasferta": "BOS", "minuti": 30, "pts": 20,
        "oreb": 1, "dreb": 4, "ast": 3, "fp": 30.5, "giocato": True},
       {"partita": "x12", "data_et": _dd(2026, 11, 12), "squadra": "NYK", "casa": "NYK", "trasferta": "BOS", "minuti": 0, "pts": 0,
        "oreb": 0, "dreb": 0, "ast": 0, "fp": 0, "giocato": False},
       {"partita": "x14", "data_et": _dd(2026, 11, 14), "squadra": "NYK", "casa": "NYK", "trasferta": "BOS", "minuti": 25, "pts": 10,
        "oreb": 0, "dreb": 3, "ast": 2, "fp": 18.0, "giocato": True}]
_ul = PLY.ultime(_tb, _parts)
ok(any("dal 02/11 al 11/11: <i>10 partite saltate</i>" in x for x in _ul) and any("13/11 vs BOS: <i>saltata</i>" in x for x in _ul)
   and any("12/11" in x and "non è entrato" in x for x in _ul) and len(_ul) == 5,
   f"/player: 10 saltate di fila in una riga, una sola «saltata», «non è entrato» a parte {_ul}")
ok(PLY.testo_su(_parts) == " su 14 della squadra"
   and PLY.testo_su([{**x, "arrivato": _dd(2026, 11, 1)} for x in _parts]) == " su 14 da quando è a NYK (dal 01/11)"
   and PLY.testo_su(_parts[:3] + [{**x, "squadra": "BOS"} for x in _parts[3:5]]) == " su 5 (NYK poi BOS)",
   "/player: partite giocate su quelle della squadra, da quando è arrivato, o con lo scambio")
# media della stagione prima, da Basketball-Reference (Luca, 26/10): bref numera col secondo anno
_nb = db.q("SELECT nome_common FROM giocatori WHERE id = %s", (gid1,), one=True)["nome_common"]
_tabb = db.q("SELECT to_regclass('bref_stats') AS t", one=True)["t"]
if _tabb:
    db.q("""INSERT INTO bref_stats (timestamp, stagione, nome_bref, g, pts, fga, fgm, ftm, fta, fg3m, orb, drb, ast, stl, blk, tov)
            VALUES (NOW(), %s, %s, 70, 20, 15, 7, 4, 5, 2, 1, 5, 4, 1, 1, 2)""", (str(int(S)), _nb))
    db.q("""INSERT INTO bref_stats (timestamp, stagione, nome_bref, g, pts, fga, fgm, ftm, fta, fg3m, orb, drb, ast, stl, blk, tov)
            VALUES (NOW(), %s, %s, 10, 40, 15, 7, 4, 5, 2, 1, 5, 4, 1, 1, 2)""", (str(int(S) + 1), _nb))
    _ap = PLY.anno_prima(gid1, S)
    ok(_ap and f"Stagione {int(S) - 1}-{str(S)[-2:]}" in _ap and "in 70 partite" in _ap and _ap in PLY.scheda(gid1),
       f"/player: media della stagione prima (la riga di bref di quella stagione, non di quella in corso) {_ap}")
    db.q("DELETE FROM bref_stats WHERE nome_bref = %s", (_nb,))
else:
    ok(PLY.anno_prima(gid1, S) is None, "/player: senza bref_stats niente media della stagione prima (e niente errori)")
ok(PLY.cerca("prova 1") and PLY.cerca("prova 1")[0]["id"] == gid1, "/player: ricerca per nome")
db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo) VALUES (%s, 'team01', 12, 3, %s, 'normale')",
     (gid1, S))
sc = PLY.scheda(gid1)
ok("🏆 Fantabasket: <b>Alfa</b>" in sc and "12M × 3 anni rimasti" in sc and "📋 Posizioni eleggibili" in sc and "🎽 Ruolo" in sc,
   "/player: posizioni eleggibili, squadra, ruolo e stato del contratto\n" + sc)
db.q("UPDATE contratti SET stagione_firma = %s WHERE giocatore_id = %s", (str(int(S) - 3), gid1))
ok((PLY.NOTA_FIRMA in sc) == (str(S) == PLY.ANNO_BOT), "/player: firmato nella prima stagione del bot → nota in corsivo sull'anno di firma")
ok(PLY.NOTA_FIRMA not in PLY.scheda(gid1) and "contratto finito (x0)" in PLY.scheda(gid1), "/player: contratto x0 e RFA (firmato prima: niente nota)")
db.q("DELETE FROM contratti WHERE giocatore_id = %s", (gid1,))
ok("svincolato</b> (free agent)" in PLY.scheda(gid1), "/player: svincolato")
# diritti di una 2nd non firmata: la scadenza dalla regola (10 giorni prima della deadline della stagione dopo il draft)
_Sx = int(S)
ok(PLY.scadenza_diritti({"round": 2, "anno_draft": str(_Sx)}, S) == f"scadono 10 giorni prima della trade deadline del {_Sx + 1}-{str(_Sx + 2)[-2:]}"
   and PLY.scadenza_diritti({"round": 1, "anno_draft": str(_Sx)}, S) == "",
   "/player: diritti del draft di quest'anno, scadono nella stagione dopo; le prime scelte niente scadenza")
_G = json.load(open(os.environ["GLOBALS_PATH"])); _dl = _G.get("trade_deadline"); _G["trade_deadline"] = f"{_Sx + 1}-02-05"; json.dump(_G, open(os.environ["GLOBALS_PATH"], "w"))
ok(PLY.scadenza_diritti({"round": 2, "anno_draft": str(_Sx - 1)}, S) == f"scadono il 26/01/{_Sx + 1}, 10 giorni prima della trade deadline",
   "/player: diritti al secondo anno, con la deadline fissata: la data (deadline − 10 giorni)")
_G.pop("trade_deadline") if _dl is None else _G.update(trade_deadline=_dl); json.dump(_G, open(os.environ["GLOBALS_PATH"], "w"))
# ── foto ESPN (Luca, 23/10): di notte una alla volta, poi /player con la foto ──
import foto as FO, tempfile, os
FO.CARTELLA = tempfile.mkdtemp(); FO.INDICE = os.path.join(FO.CARTELLA, "indice.json")
db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo) VALUES (%s, 'team01', 5, 2, %s, 'normale')", (gid1, S))
ok("r1" in FO.da_scaricare(), "foto: il giocatore a roster senza foto è in coda")
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 3000
class _Risp:
    def __init__(s, c, b): s.status_code, s.content = c, b
class _Cli:
    def __init__(s, codici): s.codici, s.url = list(codici), []
    async def get(s, url): s.url.append(url); c = s.codici.pop(0); return _Risp(c, PNG if c == 200 else b"")
    async def aclose(s): pass
_c = _Cli([404, 200])
ok(asyncio.run(FO.scarica("r1", _c)) and FO.percorso("r1") and "combiner" in _c.url[0] and "w=520" in _c.url[0] and "full/r1.png" in _c.url[1],
   "foto: prima la piccola (combiner), se non c'è l'intera; salvata in cartella")
ok("r1" not in FO.da_scaricare(), "foto presa: esce dalla coda")
ok(not asyncio.run(FO.scarica("r2", _Cli([404, 404]))) and FO._indice()["r2"].get("mancante"), "foto che ESPN non ha: segnata mancante")
import base64 as _b64                      # una PNG vera (1×1 trasparente) per comporre la foto con Typst
open(os.path.join(FO.CARTELLA, "r1.png"), "wb").write(_b64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="))
_im = PLY.immagine(gid1, FO.percorso("r1"))
ok(_im[:8] == b"\x89PNG\r\n\x1a\n" and len(_im) > 5000, "/player: la foto composta su sfondo viola (Typst)")
_inviate = []
class _MsgF:
    async def reply_photo(s, f, caption=None, **k): _inviate.append(("foto", caption))
    async def reply_text(s, t, **k): _inviate.append(("testo", t))
asyncio.run(PLY.manda(_MsgF(), gid1))
ok(_inviate and _inviate[0][0] == "foto" and (_inviate[0][1] or (len(_inviate) > 1 and "Prova 1" in _inviate[1][1])),
   "/player con la foto (didascalia, o foto e testo sotto se lungo)")
ok(asyncio.run(FO.job_foto(types.SimpleNamespace())) is None, "job delle foto: fuori dalla notte americana non fa niente (o una sola foto)")
db.q("DELETE FROM contratti WHERE giocatore_id = %s", (gid1,))
# 7:45: prima del calcolo riscarica TUTTI i tabellini della giornata, anche quelli presi nella notte (Luca, 24/10)
import handlers_calcolo as _HC3
_ord, _logs = [], []
async def _sinc(*a, **k): _ord.append("sincronizza")
async def _agg(*a, **k): _ord.append("mancanti")
async def _risc(g): _ord.append("riscarica"); return {("p", "a"): ((10.0, 30, "X"), (12.0, 30, "X"))}
async def _es(bot, s_, n_, *a, **k): _ord.append("calcolo")
async def _lg(bot, t): _logs.append(t)
import handlers as _HH
_salva = (HR.nba.sincronizza, _HC3.aggiorna_tabellini, HR._riscarica, HR.pronta, HR.esegui, HR.db.giornate, HR.nba.oggi_et, _HH.log)
HR.nba.sincronizza, _HC3.aggiorna_tabellini, HR._riscarica, HR.esegui, _HH.log = _sinc, _agg, _risc, _es, _lg
HR.pronta = lambda s_, g: None
HR.db.giornate = lambda s_: [{"numero": 99, "dal": date(2030, 1, 1), "al": date(2030, 1, 2), "stagione": s_}]
HR.nba.oggi_et = lambda: date(2030, 1, 3)
asyncio.run(HR.job_calcolo(types.SimpleNamespace(bot=BOT)))
(HR.nba.sincronizza, _HC3.aggiorna_tabellini, HR._riscarica, HR.pronta, HR.esegui, HR.db.giornate, HR.nba.oggi_et, _HH.log) = _salva
ok(_ord == ["sincronizza", "mancanti", "riscarica", "calcolo"] and any("1 righe di tabellino corrette" in t for t in _logs),
   f"calcolo delle 7:45: riscarica tutti i tabellini della giornata prima di calcolare, e dice se ESPN ne ha corretti {_ord}")
# ── congelamento per notte (v58, Luca 30/10, come Yahoo): ogni notte si ricontrolla fino alle 20 del giorno dopo ──
from datetime import date as _dg
_GG = [{"numero": i, "dal": _dg(2026, 10, 20) + timedelta(days=3 * (i - 1)), "al": _dg(2026, 10, 21) + timedelta(days=3 * (i - 1))}
       for i in range(1, 7)]                      # G4: notti del 29 e del 30/10
_vgg = CG.db.giornate
CG.db.giornate = lambda s_: _GG
db.q("DELETE FROM lega_congelamento"); CG.migra(); db.q("DELETE FROM lega_notti_congelate")
_R = lambda g, m, h, mi=0: datetime(2026, m, g, h, mi, tzinfo=ROMA)
ok(not CG.notte_congelata(_dg(2026, 10, 29), S, _R(30, 10, 19, 59)) and CG.notte_congelata(_dg(2026, 10, 29), S, _R(30, 10, 20)),
   "la notte del 29/10 si congela alle 20 del 30/10")
_st = CG.stati(S, _R(31, 10, 12))
ok(_st[4]["stato"] == "aperta" and _st[3]["stato"] == "congelata" and _st[5]["stato"] in ("in corso", "da giocare"),
   "giornata finita: aperta finché l'ultima notte non è congelata, le precedenti congelate")
ok(CG.stati(S, _R(31, 10, 20, 1))[4]["stato"] == "congelata", "alle 20 del giorno dopo l'ultima notte: la giornata è congelata")
CG.adesso = lambda: _R(31, 10, 12)
CG.oggi_et = lambda: _dg(2026, 10, 31)
class _MsgC:
    def __init__(s): s.t = []
    async def reply_text(s, t, **k): s.t.append(t)
class _BotC:
    def __init__(s): s.m = []
    async def send_message(s, chat_id, text, **k): s.m.append((chat_id, text))
def _cmd(f, args, uid=900):
    m, b = _MsgC(), _BotC()
    asyncio.run(f(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid, full_name="Admin")),
                  types.SimpleNamespace(args=args, bot=b)))
    return m.t, b.m
_t, _m = _cmd(CG.cmd_congela, ["4"])
ok(CG.congelata(S, 4) and CG.stati(S)[4]["a_mano"] and CG.notte_congelata(_dg(2026, 10, 30), S)
   and any(c == -1 and "Giornata 4 congelata" in x for c, x in _m) and any(c == -3 for c, x in _m),
   "/congela 4: tutte le sue notti congelate (anche quella ancora aperta), sul canale principale e sul log")
_t, _m = _cmd(CG.cmd_scongela, ["G1"])
ok(not CG.congelata(S, 1) and not CG.notte_congelata(_dg(2026, 10, 20), S) and any("Giornata 1 scongelata" in x for c, x in _m if c == -1),
   "/scongela G1: le notti della vecchia si riaprono")
db.q("DELETE FROM lega_congelamento")
_t, _m = _cmd(CG.cmd_scongela_notte, ["27/10"])
ok(not CG.notte_congelata(_dg(2026, 10, 27), S) and CG.stati(S)[3]["stato"] == "aperta" and any("Notte del 27/10 scongelata" in x for c, x in _m if c == -1),
   "/scongela_notte 27/10: quella notte si riapre (e la sua giornata torna aperta)")
_t, _m = _cmd(CG.cmd_congela_notte, ["30/10"])
ok(CG.notte_congelata(_dg(2026, 10, 30), S) and CG.stati(S)[4]["stato"] == "congelata", "/congela_notte 30/10: congelata prima delle 20")
ok(_cmd(CG.cmd_congela_notte, ["31/10"])[0][0].startswith("La notte del 31/10 non è ancora finita")
   and _cmd(CG.cmd_congela_notte, ["29/10"], uid=101)[0] == ["⛔ Solo admin."], "/congela_notte: solo notti finite, solo admin")
_tn = CG.testo_notti(S, _R(31, 10, 12))
ok("🧊 30/10 (G4): congelata <i>(a mano)</i>" in _tn and "🧊 29/10 (G4): congelata" in _tn and "🔄 27/10" in _tn,
   f"/congelamento_notti: le notti delle ultime giornate, con le scelte a mano {_tn}")
_reg = [r["azione"] for r in db.q("SELECT azione FROM registro_azioni WHERE bot = 'louca' ORDER BY id", many=True)]
ok("giornata congelata" in _reg and "notte scongelata" in _reg and "notte congelata" in _reg, "congela e scongela (giornate e notti) nel registro")
CG.db.giornate = _vgg
db.q("DELETE FROM lega_congelamento"); db.q("DELETE FROM lega_notti_congelate")
CG.adesso = lambda: datetime(2026, 11, 1, tzinfo=timezone.utc)      # le notti della giornata N (novembre) ancora aperte
# una notte congelata non si riscarica (v58): la partita g1 col tabellino, a notte congelata, si tiene
db.q("INSERT INTO lega_notti_congelate (data_et, congelata) VALUES (%s, TRUE)", (_d1,))
ok(CG.da_tenere(["g1"]) == {"g1"}, "notte congelata: la partita col tabellino non si riscarica")
db.q("DELETE FROM lega_notti_congelate")
ok(CG.da_tenere(["g1"]) == set(), "notte aperta: si riscarica")
# /ricontrolla [GG/MM] (Luca, 31/10): ricontrollo a mano di una notte aperta, come quello delle 11:05
_vsc = HR.nba.scarica_tabellini
async def _fr(ids, **k):
    db.q("UPDATE nba_tabellini SET fp = fp + 1, stl = stl + 1 WHERE atleta = 'r12' AND partita = 'g1'")
    return {"partite": len(ids), "giocatori": 0, "errori": [], "letti": {}}
HR.nba.scarica_tabellini = _fr
_t, _m = _cmd(HR.cmd_ricontrolla, [f"{_d1:%d/%m}"])
HR.nba.scarica_tabellini = _vsc
db.q("UPDATE nba_tabellini SET fp = fp - 1, stl = stl - 1 WHERE atleta = 'r12' AND partita = 'g1'")
ok(_t and f"Notte del {_d1:%d/%m}: 1 cambi" in _t[-1] and any("Ricontrollo a mano di Admin" in x and "recuperi" in x for c, x in _m),
   f"/ricontrolla: la notte aperta si riscarica, i cambi degli schierati col dettaglio {_t}")
db.q("INSERT INTO lega_notti_congelate (data_et, congelata) VALUES (%s, TRUE)", (_d1,))
_t, _m = _cmd(HR.cmd_ricontrolla, [f"{_d1:%d/%m}"])
db.q("DELETE FROM lega_notti_congelate")
ok("già chiusa" in _t[0] and "/controllo_notte" in _t[0] and not _m, "/ricontrolla su una notte chiusa: rimanda a /controllo_notte")
ok(_cmd(HR.cmd_ricontrolla, [], uid=101)[0] == ["⛔ Solo admin."], "/ricontrolla: solo admin")
# /calcola [N]: come /ricalcola, che calcola solo se le partite sono tutte finite (pronta)
_rc = []
_vrc = HR._ricalcola
async def _frc(bot, s_, n, chi, rispondi, user=None): _rc.append((n, chi))
HR._ricalcola = _frc
_vav = HR._avvia
async def _sub(context, coro): await coro
HR._avvia = _sub
_t, _m = _cmd(HR.cmd_calcola, ["G7"])
HR._ricalcola, HR._avvia = _vrc, _vav
ok(_rc == [(7, "/calcola di Admin")] and "controllo che le partite NBA siano tutte finite" in _t[0], f"/calcola G7 {_rc}")
db.q("UPDATE nba_partite SET stato = 'STATUS_IN_PROGRESS' WHERE espn_id = 'g3'")
ok(HR.pronta(S, db.giornata(S, N)) == "1 partite NBA non ancora finite", "calcolo prima delle 7:45: solo a partite tutte finite")
db.q("UPDATE nba_partite SET stato = 'STATUS_FINAL' WHERE espn_id = 'g3'")
# /correggi_tabellino: i fantapunti di una partita, senza riscaricare; registro, canale log, canale principale
ok(CG.leggi_correzione(["Norman", "Powell", "G1", "16"]) == ("Norman Powell", 1, 16.0, None)
   and CG.leggi_correzione(["Powell", "1", "16,5", "24/10"]) == ("Powell", 1, 16.5, (24, 10)) and CG.leggi_correzione(["Powell", "16"]) is None,
   "/correggi_tabellino: lettura di nome, giornata, valore e data")
CG.oggi_et = lambda: db.giornata(S, N)["al"] + timedelta(days=1)
_fp_prima = db.q("SELECT partita, atleta, fp FROM nba_tabellini", many=True)
_nome12 = db.q("SELECT nome_common FROM giocatori WHERE espn_id = 'r1'", one=True)["nome_common"]
_d12 = db.q("""SELECT p.data_et FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
               WHERE t.atleta = 'r1' ORDER BY p.inizio LIMIT 1""", one=True)["data_et"]
_t, _m = _cmd(CG.cmd_correggi, _nome12.split() + [f"G{N}", "33"])
ok(_m == [] and "aggiungi la data" in _t[0],
   "/correggi_tabellino: più partite nella giornata → chiede la data, coi comandi già scritti")
_t, _m = _cmd(CG.cmd_correggi, _nome12.split() + [f"G{N}", "33", f"{_d12:%d/%m}"])
ok(float(db.q("""SELECT t.fp FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                 WHERE t.atleta = 'r1' AND p.data_et = %s""", (_d12,), one=True)["fp"]) == 33.0
   and any(c == -1 and "Correzione G" in x and "→ <b>33,00</b>" in x for c, x in _m) and any(c == -3 for c, x in _m)
   and "/ricalcola" in _t[0] and "resta anche quando il bot riscarica" in _t[0] and "annulla" in _t[0],
   f"/correggi_tabellino: corretto, sul canale principale e sul log; resta anche se il bot riscarica {_t}")
# v7.20.3 (Luca, 21/11): cosa fare dipende dallo stato della giornata
_st_c = db.q("SELECT stato FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (config.stagione(), N), one=True)
ok(("già convalidata" in _t[0]) if _st_c and _st_c["stato"] == "convalidata" else ("non convalidata" in _t[0]) if _st_c else ("non serve" in _t[0]),
   f"/correggi_tabellino: il suggerimento segue lo stato della giornata ({_st_c})")
ok("non serve fare altro" in CG.cosa_fare(config.stagione(), 999) and "/ricalcola" not in CG.cosa_fare(config.stagione(), 999),
   "giornata non calcolata: niente /ricalcola")

# v7.17.0 (Luca, 17/11): la correzione resta quando ESPN riscarica (salva_tabellino, controllo delle 20, nuovi pesi)
_pid12 = db.q("""SELECT t.partita FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                 WHERE t.atleta = 'r1' AND p.data_et = %s""", (_d12,), one=True)["partita"]
_fp12 = lambda: float(db.q("SELECT fp FROM nba_tabellini WHERE partita = %s AND atleta = 'r1'", (_pid12,), one=True)["fp"])
_riga12 = dict(db.q("SELECT * FROM nba_tabellini WHERE partita = %s AND atleta = 'r1'", (_pid12,), one=True))
from db import _COLONNE_TAB as _CT
_tutte12 = [dict(r) for r in db.q("SELECT * FROM nba_tabellini WHERE partita = %s", (_pid12,), many=True)]
db.salva_tabellino(_pid12, [{k: (r[k] if r["atleta"] != "r1" or k != "fp" else 12.0) for k in _CT} for r in _tutte12])
ok(_fp12() == 33.0, "ESPN riscarica il tabellino (con un altro valore): la correzione a mano resta")
ok(db.correzioni([_pid12])[(_pid12, "r1")]["espn"] is not None, "la correzione ricorda il valore di ESPN di quando si è corretto")
_tc = HR.testo_correzioni(S, N)
ok("Correzioni a mano" in _tc and "33,00" in _tc and "(ESPN 30,00, ESPN ora 12,00)" in _tc,
   f"nella proposta agli admin le correzioni a mano della giornata, con quello che ESPN dà adesso {_tc!r}")
_tc2 = HR.testo_correzioni(ids=[_pid12], titolo="Corrette a mano nella notte")
ok("Corrette a mano nella notte" in _tc2 and "33,00" in _tc2, "nel controllo delle 20: le correzioni di quella notte")
db.salva_tabellino(_pid12, [{k: (r[k] if r["atleta"] != "r1" or k != "fp" else 33.0) for k in _CT} for r in _tutte12])
ok("si può togliere" in HR.testo_correzioni(S, N), "ESPN ora dà lo stesso valore: lo dice (la correzione si può togliere)")
_t, _m = _cmd(CG.cmd_correggi, _nome12.split() + [f"G{N}", "33", f"{_d12:%d/%m}"])
ok(_fp12() == 33.0 and len(db.correzioni([_pid12])) == 1, "correggere di nuovo: una correzione sola")
ok(CG.leggi_correzione(["Powell", "G1", "annulla"]) == ("Powell", 1, None, None), "«annulla» al posto del valore")
_t, _m = _cmd(CG.cmd_correggi, _nome12.split() + [f"G{N}", "annulla", f"{_d12:%d/%m}"])
ok(not db.correzioni([_pid12]) and _fp12() == 30.0 and "annullata" in _t[0],
   f"annulla: torna il valore di ESPN e la correzione sparisce ({_t[0][:120]})")
_t, _m = _cmd(CG.cmd_correggi, _nome12.split() + [f"G{N}", "annulla", f"{_d12:%d/%m}"])
ok("non ha correzioni" in _t[0], "annulla senza correzione: lo dice")
db.q("DELETE FROM tabellini_corretti")
# v7.17.1: la migrazione deve funzionare anche su un database senza la tabella (in 7.17.0 l'ALTER veniva prima della CREATE)
db.q("DROP TABLE tabellini_corretti")
try:
    db.migra(); _mig = None
except Exception as _e:
    _mig = _e
ok(_mig is None and db.q("SELECT to_regclass('tabellini_corretti') AS t", one=True)["t"], f"migra() su un database senza tabellini_corretti ({_mig})")
for _x in _fp_prima:
    db.q("UPDATE nba_tabellini SET fp = %s WHERE partita = %s AND atleta = %s", (_x["fp"], _x["partita"], _x["atleta"]))
# una giornata congelata non si riscarica, nemmeno con /ricalcola o alle 7:45 (v58: il filtro è in scarica_tabellini)
db.q("INSERT INTO lega_congelamento (stagione, giornata, congelata) VALUES (%s, %s, TRUE)", (S, N))
_scar = []
async def _fs(pid):
    _scar.append(pid); return {}
_rr = asyncio.run(HR.nba.scarica_tabellini(["g1"], scarica=_fs, pausa=0))
ok(not _scar and _rr["congelate"] == 1, "giornata congelata: i tabellini già presi non si riscaricano")
_rr = asyncio.run(HR.nba.scarica_tabellini(["g1"], scarica=_fs, pausa=0, forza=True))
ok(_scar == ["g1"], "il controllo finale (forza) riscarica anche a notte congelata")
db.q("DELETE FROM lega_congelamento")
# Top 20 della notte (Luca, 30/10): schierati in classifica, sotto i firmati non schierati che sarebbero entrati
import top as TOP
for _g in gid.values():
    db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo) VALUES (%s, 'team01', 5, 2, %s, 'normale')", (_g, S))
_tt = TOP.testo(S, _d1)
_sch = TOP.schierati(S, db.giornata(S, N))
_tutte = TOP.righe_notte(_d1)
ok(_tt and f"Top 20 della notte</b> · {_d1:%d/%m} (G{N})" in _tt and "1. <b>" in _tt and "non ancora ricontrollati" in _tt
   and "Prestazioni notevoli" not in _tt and _sch and all(r["giocatore_id"] in _sch for r in _tutte),
   "top 20 della notte: schierati, coi fantapunti; tutti schierati → niente prestazioni notevoli\n" + (_tt or ""))
_primo = _tutte[0]
_vs = TOP.schierati
TOP.schierati = lambda s_, g_: {k: v for k, v in _vs(s_, g_).items() if k != _primo["giocatore_id"]}
_tt2 = TOP.testo(S, _d1)
TOP.schierati = _vs
ok("👀 <b>Prestazioni notevoli di giocatori firmati non schierati</b>" in _tt2
   and _tt2.index(_primo["nome"]) > _tt2.index("Prestazioni notevoli"),
   "top 20: un firmato non schierato da top 20 va sotto, nelle prestazioni notevoli")
ok(TOP.testo(S, _d1 - timedelta(days=400)) is None, "top 20: notte fuori dalle giornate, niente messaggio")
_inv = []
class _BotT:
    async def send_message(self, chat, t, **k): _inv.append((chat, t))
_vg = config.globali
config.globali = lambda: dict(_vg(), gruppo_lega_id=-100777)
_vieri = TOP.ieri
TOP.ieri = lambda: _d1
asyncio.run(TOP.job_top_notte(types.SimpleNamespace(bot=_BotT())))
config.globali = _vg
asyncio.run(TOP.job_top_notte(types.SimpleNamespace(bot=_BotT())))
TOP.ieri = _vieri
ok(len(_inv) == 1 and _inv[0][0] == -100777 and "Top 20" in _inv[0][1], "top 20: alle 9 nel gruppo della lega; senza gruppo_lega_id non pubblica")
# controllo del tanking, parte 1 (Luca, 25/10 e 30/10): indizi al gruppo admin il mattino dopo la prima notte
import tanking as TK
ok(TK.nettamente_meglio(20, 12) and TK.nettamente_meglio(13.5, 10) and not TK.nettamente_meglio(12, 10)
   and not TK.nettamente_meglio(5, 0) and TK.nettamente_meglio(8, 0), "tanking: soglia +8 di media oppure +30%")
_G = lambda gid_, nome, media, partite, stato=None, pos=("SF",): {"gid": gid_, "nome": nome, "media": media, "partite": partite,
                                                               "restano": 0, "giocate": 0, "ultima": date(2026, 11, 10),
                                                               "stato": stato, "posizioni": set(pos)}
_sq = {"dal": date(2026, 11, 10), "quintetto": {"PG": 1, "SG": 2, "SF": 3, "PF": 4, "C": None},
       "panchina": None,
       "giocatori": {1: _G(1, "Titolare Out", 25, 2, "Out", ("PG",)), 2: _G(2, "Titolare Senza Partite", 10, 0, None, ("SG",)),
                     3: _G(3, "Titolare Scarso", 10, 2), 4: _G(4, "Titolare Ok", 30, 2, None, ("PF",)),
                     5: _G(5, "Escluso Forte", 24, 2, None, ("SF", "PG")), 6: _G(6, "Escluso Out", 50, 2, "Out", ("SF", "PF")),
                     7: _G(7, "Escluso Senza Partite", 60, 0, None, ("SG", "SF"))}}
_ind = TK.indizi(_sq)
_j = "\n".join(_ind)
ok(any(x.startswith("• PG: titolare <b>Out alle 21</b> e non ha giocato Titolare Out") and "Escluso Forte" in x for x in _ind)
   and any(x.startswith("• SF: Titolare Scarso") and "fuori Escluso Forte" in x and "+14,00" in x for x in _ind)
   and "C: <b>posto vuoto</b>" in _j and "panchina non mandata" in _j
   and "SG:" not in _j and "PF:" not in _j and "Escluso Out" not in _j and "Escluso Senza Partite" not in _j,
   "tanking: titolare indisponibile con un sano in rosa, escluso nettamente migliore, posto vuoto, panchina; "
   "niente per chi non ha partite (prende la media) né per gli esclusi infortunati o senza partite\n" + _j)
# «dato Out e che non rigioca» (Luca, 31/10): Out che poi ha giocato, o che gioca ancora, alle 11 no; a fine giornata sì
_tit = lambda **k: {**_sq, "giocatori": {**_sq["giocatori"], 1: {**_sq["giocatori"][1], **k}}}
ok(not any("PG:" in x for x in TK.indizi(_tit(giocate=1))), "tanking: titolare Out alle 21 che poi ha giocato: niente")
ok(not any("PG:" in x for x in TK.indizi(_tit(restano=1, ultima=date(2026, 11, 12)))),
   "tanking: titolare Out la cui squadra gioca ancora: alle 11 niente (può rientrare)")
ok(any("PG: titolare <b>Out alle 21</b>" in x for x in TK.indizi(_tit(ultima=date(2026, 11, 12)), fine=True))
   and TK.indizi(_tit(ultima=date(2026, 11, 12)), fine=True) == [x for x in TK.indizi(_tit(ultima=date(2026, 11, 12)), fine=True) if "Out alle 21" in x]
   and not TK.indizi(_sq, fine=True),
   "tanking a fine giornata: solo i titolari Out alle 21 rimasti fuori, giocando dopo la prima notte (gli altri erano già alle 11)")
ok(not any("PG:" in x for x in TK.indizi(_tit(stato="Questionable"))) and not any("PG:" in x for x in TK.indizi(_tit(stato="Day-To-Day"))),
   "tanking: Questionable e Day-To-Day sono scommesse legittime, non indizi")
# l'injury report che conta: le 21 italiane del primo giorno, o la scadenza se è prima
_gr = dict(db.giornata(S, N))
ok(TK.riferimento({**_gr, "prima_partita": datetime(2026, 11, 11, 0, 30, tzinfo=timezone.utc)}) == datetime(2026, 11, 10, 21, 0, tzinfo=TK.ROMA)
   and TK.riferimento({**_gr, "prima_partita": datetime(2026, 11, 10, 17, 0, tzinfo=timezone.utc)}) == datetime(2026, 11, 10, 17, 0, tzinfo=timezone.utc),
   "tanking: conta l'injury report delle 21, o della scadenza se la prima partita è prima")
_s21, _t21 = TK.stati_al(["r10", "r5", "r1"], datetime(2026, 11, 10, 21, 0, tzinfo=TK.ROMA))
ok(_s21.get("r10") == "Out" and "r1" not in _s21 and _t21 is not None, f"tanking: stati dall'ultimo snapshot prima delle 21 {_s21}")
# escluso che adesso ha un altro ruolo: si segnala che servirebbe un cambio ruolo (Luca, 31/10)
_sqr = {**_sq, "giocatori": {**_sq["giocatori"], 5: {**_sq["giocatori"][5], "ruolo": "PG"}}}
_indr = TK.indizi(_sqr)
ok(any(x.startswith("• SF:") and "ora è PG: servirebbe un cambio ruolo" in x for x in _indr)
   and not any(x.startswith("• PG:") and "cambio ruolo" in x for x in _indr),
   "tanking: escluso di un altro ruolo → segnalato che servirebbe un cambio ruolo (nel suo ruolo no)")
_ok2 = TK.indizi({"quintetto": {"PG": 5, "SG": 2, "SF": 3, "PF": 4, "C": 8}, "panchina": [{"giocatore_id": 7}],
                  "giocatori": {5: _G(5, "A", 24, 2, None, ("PG",)), 2: _G(2, "B", 10, 0, None, ("SG",)), 3: _G(3, "C", 21, 2),
                                4: _G(4, "D", 30, 2, None, ("PF",)), 8: _G(8, "E", 15, 2, None, ("C",)), 7: _G(7, "F", 60, 0, None, ("C",))}})
ok(_ok2 == [], f"tanking: formazione plausibile, nessun indizio {_ok2}")
_tk = TK.testo(S, db.giornata(S, N))
ok(f"Controllo tanking · giornata {N}" in _tk and "Delta" in _tk and "posto vuoto" in _tk and "panchina non mandata" in _tk
   and "Solo per gli admin" in _tk, "tanking: il report della giornata (Delta senza panchina e con un posto vuoto)\n" + _tk[:600])
# lo stato è quello alla scadenza: uno status deciso da un admin (per la FADD) non conta qui (Luca, 31/10)
db.set_status_valido(S, N, "r25", "Out", 900)
_d0 = TK.dati(S, db.giornata(S, N))
db.togli_status_valido(S, N, "r25")
ok(next(x for x in _d0["team01"]["giocatori"].values() if x["atleta"] == "r25")["stato"] is None,
   "tanking: lo status deciso da un admin per la FADD non conta, vale l'injury report alla scadenza")
_vgo = TK.giornata_di_oggi
TK.giornata_di_oggi = lambda s_: db.giornata(S, N)
_mt = []
class _BotK:
    async def send_message(self, chat_id, text, **k): _mt.append((chat_id, text))
asyncio.run(TK.job_tanking(types.SimpleNamespace(bot=_BotK())))
TK.giornata_di_oggi = _vgo
ok(_mt and _mt[0][0] == config.gruppo_admin() and "Controllo tanking" in _mt[0][1], "tanking: il mattino dopo la prima notte, solo al gruppo admin")
# /dev_foto (v6.9.0): quante foto dei giocatori a roster, quali mancano
import foto as FT, tempfile as _tf
_cart = _tf.mkdtemp()
FT.CARTELLA, FT.INDICE = _cart, os.path.join(_cart, "indice.json")
open(os.path.join(_cart, "r1.png"), "wb").write(b"\x89PNG\r\n\x1a\n" + b"0" * 2000)
FT._salva_indice({"r1": {"preso": datetime.now(timezone.utc).isoformat(), "squadra": "NYK"},
                  "r2": {"preso": datetime.now(timezone.utc).isoformat(), "squadra": "NYK", "mancante": True}})
_sf = FT.stato_foto()
ok(_sf["roster"] >= len(gid) and _sf["con_foto"] == 1 and [x["espn_id"] for x in _sf["espn_non_ha"]] == ["r2"]
   and len(_sf["da_prendere"]) + len(_sf["senza_espn"]) == _sf["roster"] - 2 and _sf["in_cartella"] == 1, f"/dev_foto: presenti, ESPN non ce l'ha, da prendere {_sf['roster']}")
# tutti i giocatori attivi in NBA (Luca, 30/10), dopo quelli a roster
db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES ('zz9', 'Attivo Non Firmato', 'NYK'), ('zz8', 'Fuori Roster', NULL) ON CONFLICT DO NOTHING")
_coda = FT.da_scaricare()
_rost = [a for a in _coda if a.startswith("r")]
ok("zz9" in _coda and "zz8" in _coda and "r1" not in _coda and _coda.index("zz9") > max(_coda.index(a) for a in _rost)
   and _coda.index("zz8") > _coda.index("zz9") and FT.stato_foto()["attivi"] >= 1 and FT.stato_foto()["tutti"] >= len(gid) + 2,
   "foto: dopo quelli a roster tutti gli attivi in NBA, poi tutti gli altri del database")
# chi non gioca: foto rinnovata dopo 90 giorni (non 14), mancante riprovata dopo 30 (non 3)
_vi = FT._indice()
_vi["zz8"] = {"preso": (datetime.now(timezone.utc) - timedelta(days=20)).isoformat(), "squadra": None}
_vi["zz9"] = {"preso": (datetime.now(timezone.utc) - timedelta(days=20)).isoformat(), "squadra": "NYK"}
FT._salva_indice(_vi)
open(os.path.join(_cart, "zz8.png"), "wb").write(b"x"); open(os.path.join(_cart, "zz9.png"), "wb").write(b"x")
_coda = FT.da_scaricare()
ok("zz9" in _coda and "zz8" not in _coda, "foto vecchia di 20 giorni: si rinnova per chi gioca, non per chi è fuori dalla NBA")
for _x in ("zz8", "zz9"):
    os.remove(os.path.join(_cart, f"{_x}.png"))
db.q("DELETE FROM nba_atleti WHERE atleta IN ('zz9', 'zz8')")
_rf = []
class _MsgF:
    async def reply_text(self, t, **k): _rf.append(t)
asyncio.run(FT.cmd_dev_foto(types.SimpleNamespace(effective_user=types.SimpleNamespace(id=config.dev_id()), effective_message=_MsgF()), None))
ok(_rf and "1 su " in _rf[0] and "ESPN non ce l'ha" in _rf[0], "/dev_foto: il messaggio al dev")
db.q("DELETE FROM contratti WHERE giocatore_id = ANY(%s)", (list(gid.values()),))
# tanking parte 2, a consuntivo (v6.25.0): formazione migliore per posizioni eleggibili, efficienza, storico
_gg = lambda i, pos, pt: {"gid": i, "nome": f"G{i}", "posizioni": set(pos), "punti": pt}
_ros = [_gg(1, ["PG", "SG"], 40), _gg(2, ["PG"], 30), _gg(3, ["SG"], 10), _gg(4, ["SF", "PF"], 20), _gg(5, ["PF"], 25),
        _gg(6, ["C"], 15), _gg(7, ["C", "PF"], 35)]
_m, _f = TK.migliore(_ros)
ok(_m == 30 + 40 + 20 + 25 + 35 and {r: g["gid"] for r, g in _f.items()} == {"PG": 2, "SG": 1, "SF": 4, "PF": 5, "C": 7},
   f"tanking a consuntivo: formazione migliore, ognuno una volta e solo nei suoi ruoli ({_m})")
_m2, _f2 = TK.migliore([_gg(1, ["PG"], 10), _gg(2, ["PG"], 8)])
ok(_m2 == 10 and set(_f2) == {"PG"}, "tanking a consuntivo: ruolo senza nessuno che può giocarlo = posto vuoto")
_sq = [t["id"] for t in config.squadre()]
db.q("DROP TABLE IF EXISTS lega_tanking")
_righe = [{"team": _sq[0], "schierati": 70.0, "migliore": 100.0, "efficienza": 0.70, "formazione": {"PG": _gg(2, ["PG"], 30)}},
          {"team": _sq[1], "schierati": 95.0, "migliore": 100.0, "efficienza": 0.95, "formazione": {}}]
TK.salva(S, 1, _righe)
TK.salva(S, 2, _righe)
_t = TK.testo_consuntivo(S, 2, _righe)
ok(config.nome(_sq[0]) in _t and config.nome(_sq[1]) not in _t and "70%" in _t and "2ª volta" in _t and "G2" in _t,
   "tanking a consuntivo: sotto l'80% elencata con efficienza, volte in stagione e formazione migliore; sopra no")
TK.salva(S, 2, _righe)
ok(db.q("SELECT COUNT(*) AS n FROM lega_tanking", one=True)["n"] == 4, "tanking a consuntivo: riconvalidare la giornata non duplica lo storico")
ok("Tutte le squadre sopra" in TK.testo_consuntivo(S, 3, _righe[1:]), "tanking a consuntivo: nessuna sotto soglia")
# v7.23.0 (Luca, 22/11): chi è stato messo invece, ruolo per ruolo, dalla scelta più cara
_x = {"team": _sq[0], "schierati": 60.0, "migliore": 100.0, "efficienza": 0.60,
      "formazione": {"PG": _gg(2, ["PG"], 30), "SG": _gg(1, ["SG"], 40), "SF": _gg(4, ["SF"], 20), "PF": _gg(5, ["PF"], 25), "C": _gg(7, ["C"], 35)},
      "messi": {"PG": {"nome": "Panca", "punti": 5.0, "fadd": False}, "SG": {"nome": "G1", "punti": 40.0, "fadd": False},
                "SF": {"nome": "G4", "punti": 20.0, "fadd": False}, "PF": {"nome": "Entrato", "punti": 20.0, "fadd": True}}}
_sc = TK.scelte(_x)
ok(_sc[0].strip().startswith("C: posto vuoto — c'era G7 35,00 (−35,00)") and _sc[1].strip().startswith("PG: schierato Panca 5,00 — c'era G2 30,00 (−25,00)")
   and "PF: schierato Entrato (FADD) 20,00 — c'era G5 25,00 (−5,00)" in _sc[2] and "negli altri ruoli" in _sc[-1] and len(_sc) == 4,
   f"tanking a consuntivo: schierato e migliore dove differiscono, dal più caro, FADD segnato {_sc}")
_t2 = TK.testo_consuntivo(S, 3, [_x])
ok("schierato Panca" in _t2 and "migliore:" not in _t2, "nel report le scelte al posto della sola formazione migliore")
ok("migliore:" in TK.testo_consuntivo(S, 3, _righe), "senza i titolari (storico vecchio) la formazione migliore com'era")
db.q("DROP TABLE lega_tanking")

# v7.29.0 (Luca, 25/11): col gruppo di audit il dettaglio va lì, nel principale la proposta breve coi bottoni
_Ga = _json.load(open(config.GLOBALS_PATH)); _Ga["audit_group_id"] = -7; _Ga["audit_group_link"] = "https://t.me/+audit"
_json.dump(_Ga, open(config.GLOBALS_PATH, "w"))
BOT.mandati.clear()
_n_au = db.q("SELECT MAX(giornata) AS n FROM lega_calcoli WHERE stagione = %s", (S,), one=True)["n"] or N
asyncio.run(HR.esegui(BOT, S, _n_au, "prova"))
_au = [x for x in BOT.mandati if x.get("chat_id") == -7]
_pr = [x for x in BOT.mandati if x.get("chat_id") == -2 and "calcolata" in x.get("text", "")]
ok(_au and "FADD: esce" in _au[0]["text"] and _pr and "da convalidare" in _pr[0]["text"] and "FADD: esce" not in _pr[0]["text"]
   and 'href="https://t.me/+audit"' in _pr[0]["text"] and _pr[0].get("reply_markup") is not None,
   "col gruppo di audit: dettaglio lì, nel principale la proposta breve coi bottoni")
del _Ga["audit_group_id"], _Ga["audit_group_link"]; _json.dump(_Ga, open(config.GLOBALS_PATH, "w"))

# v7.47.1: strumenti/verifica_xpartita.py (sola lettura) sulle giornate di questa prova: le tre parti, niente scritto
import contextlib as _cl, io as _io2, runpy as _rp, sys
_cont = lambda: db.q("SELECT (SELECT COUNT(*) FROM lega_risultati) + (SELECT COUNT(*) FROM nba_tabellini) AS n", one=True)["n"]
_prima_vx = _cont()
_out_vx = _io2.StringIO()
_argv = sys.argv
sys.argv = ["verifica_xpartita.py", S, "200"]
_vx_ok = True
try:
    with _cl.redirect_stdout(_out_vx), _cl.redirect_stderr(_io2.StringIO()):
        _rp.run_path(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                  "strumenti", "verifica_xpartita.py"), run_name="__main__")
except Exception as _err:
    _vx_ok = _err
sys.argv = _argv
db.init_db()                                     # lo script lascia il pool in sola lettura
_tx = _out_vx.getvalue()
ok(_vx_ok is True and "1. FORMA" in _tx and "2. QUANTO SBAGLIA" in _tx and "3. PROVA ALL'INDIETRO" in _tx,
   f"verifica_xpartita: le tre parti ({_vx_ok if _vx_ok is not True else 'ok'})\n" + _tx[-1500:])
ok(_cont() == _prima_vx, "verifica_xpartita: non ha scritto niente")
_vm = _rp.run_path(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                "strumenti", "verifica_xpartita.py"), run_name="x")
import random as _rnd
_G, _pc = _vm["Giocatore"], _vm["p_casa"]
_rg = _rnd.Random(3)
_gb = _vm["Giocatore"]([10.0, 20.0, -2.0, 50.0], [30.0] * 4, 1, 0.0)
_estr = {_gb.bootstrap(_rg) for _ in range(500)}
ok(_estr <= {10.0, 20.0, -2.0, 50.0, 30.0} and -2.0 in _estr and 50.0 in _estr,
   f"bootstrap: estrae solo partite vere (anche i negativi e le serate enormi) {sorted(_estr)}")
_g0 = _G([], [], 0, 17.5)
ok(_g0.normale(_rg) == 17.5 and _g0.bootstrap(_rg) == 17.5, "senza partite nella giornata: il valore fisso (media o 0)")
_forte = ([_G([30.0] * 20, [], 1, 0.0)] * 5, [_G([10.0] * 20, [], 1, 0.0)] * 4)
_debole = ([_G([20.0] * 20, [], 1, 0.0)] * 5, [_G([10.0] * 20, [], 1, 0.0)] * 4)
ok(_pc(_forte, _debole, 3.0, 5.0, 4, "bootstrap", _rg, 50) == 1.0 and _pc(_debole, _forte, 3.0, 5.0, 4, "normale", _rg, 50) == 0.0,
   "prova all'indietro: con punteggi fissi vince sempre la più forte, coi due modelli")
# v7.47.5: strumenti/verifica_totali.py (sola lettura): totali salvati contro il ricalcolo
_vt_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "strumenti", "verifica_totali.py")
_vt = _rp.run_path(_vt_path, run_name="x")
_r0 = db.q("SELECT * FROM lega_risultati WHERE stagione = %s ORDER BY giornata, casa LIMIT 1", (S,), one=True)
ok(_r0 is not None and _vt["confronta"](S) == [], f"verifica_totali: appena calcolati, nessuna differenza ({_vt['confronta'](S)[:1]})")
db.q("UPDATE lega_risultati SET punti_casa = punti_casa + 0.05 WHERE stagione = %s AND giornata = %s AND casa = %s",
     (S, _r0["giornata"], _r0["casa"]))
_d1 = _vt["confronta"](S)
db.q("UPDATE lega_risultati SET punti_casa = punti_casa - 0.05 WHERE stagione = %s AND giornata = %s AND casa = %s",
     (S, _r0["giornata"], _r0["casa"]))
ok(len(_d1) == 1 and _d1[0]["tipo"] == "arrotondamento" and not _d1[0]["cambia"],
   f"verifica_totali: un totale salvato spostato di 0,05 → «arrotondamento», stesso vincitore {_d1}")
_vince_altro = "trasferta" if _r0["vince"] == "casa" else "casa"
db.q("UPDATE lega_risultati SET vince = %s WHERE stagione = %s AND giornata = %s AND casa = %s",
     (_vince_altro, S, _r0["giornata"], _r0["casa"]))
_d2 = _vt["confronta"](S)
db.q("UPDATE lega_risultati SET vince = %s WHERE stagione = %s AND giornata = %s AND casa = %s",
     (_r0["vince"], S, _r0["giornata"], _r0["casa"]))
ok(len(_d2) == 1 and _d2[0]["cambia"], "verifica_totali: vincitore salvato diverso → segnalato")
_prima_vt = _cont()
_out_vt = _io2.StringIO()
sys.argv = ["verifica_totali.py", S]
with _cl.redirect_stdout(_out_vt):
    _rp.run_path(_vt_path, run_name="__main__")
sys.argv = _argv
db.init_db()
ok("Nessuna differenza" in _out_vt.getvalue() and _cont() == _prima_vt, "verifica_totali da riga di comando: niente da segnalare, niente scritto")
# v7.47.6: strumenti/dettaglio_sfide.py (sola lettura): perché il salvato è diverso da oggi
db.q("UPDATE lega_risultati SET punti_casa = punti_casa + 10 WHERE stagione = %s AND giornata = %s AND casa = %s",
     (S, _r0["giornata"], _r0["casa"]))
_out_ds = _io2.StringIO()
sys.argv = ["-", f"G{_r0['giornata']}"]
_ds_ok = True
try:
    with _cl.redirect_stdout(_out_ds):
        _rp.run_path(_vt_path.replace("verifica_totali", "dettaglio_sfide"), run_name="__main__")
except Exception as _err:
    _ds_ok = _err
sys.argv = _argv
db.init_db()
db.q("UPDATE lega_risultati SET punti_casa = punti_casa - 10 WHERE stagione = %s AND giornata = %s AND casa = %s",
     (S, _r0["giornata"], _r0["casa"]))
_tds = _out_ds.getvalue()
ok(_ds_ok is True and "▶" in _tds and "differenza 10,00" in _tds and "titolari di oggi" in _tds
   and "non viene da nessun calcolo del bot" in _tds and _tds.count("▶") == 1,
   f"dettaglio_sfide: solo la sfida diversa, con la differenza, i titolari di oggi e da dove viene il salvato ({_ds_ok})\n" + _tds[-1200:])
_dsm = _rp.run_path(_vt_path.replace("verifica_totali", "dettaglio_sfide"), run_name="x")
_g7 = db.giornata(S, _r0["giornata"])
_o7 = _io2.StringIO()
with _cl.redirect_stdout(_o7):
    _dsm["senza_tabellino"](_g7, {"atleta": "nessuno_xyz", "nome": "Nessuno Xyz"})
ok("snapshot infortuni:" in _o7.getvalue() and "primo tabellino dopo la giornata: nessuno" in _o7.getvalue(),
   "v7.47.6b: per chi non ha tabellini dice cosa c'è negli snapshot, il primo tabellino dopo e la squadra ESPN\n" + _o7.getvalue())

_scritto = False
try:
    exec(open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "strumenti",
                           "verifica_xpartita.py")).read().split("\nS = sys.argv")[0] + "\nconnetti()\n", {"__name__": "x"})
    db.q("INSERT INTO lega_live (stagione, giornata, chat_id, message_id) VALUES ('x', 0, 0, 0)")
    _scritto = True
except Exception:
    pass
db.init_db()
if _scritto:
    db.q("DELETE FROM lega_live WHERE stagione = 'x'")
ok(not _scritto, "verifica_xpartita: il pool dello script è in sola lettura")

# v7.50.1: strumenti/calibra_probabilita.py (sola lettura, motore di xpartita.py): Out alla vigilia, varianti, ricalibrazione, fasce
import math as _m
_cp_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "strumenti", "calibra_probabilita.py")
_prima_cp = _cont()
_out_cp = _io2.StringIO()
_argv = sys.argv
sys.argv = ["calibra_probabilita.py", S, "100", "1"]
_cp_ok = True
try:
    with _cl.redirect_stdout(_out_cp), _cl.redirect_stderr(_io2.StringIO()):
        _rp.run_path(_cp_path, run_name="__main__")
except Exception as _err:
    _cp_ok = _err
sys.argv = _argv
db.init_db()
_tc = _out_cp.getvalue()
ok(_cp_ok is True and "1. TITOLARI OUT" in _tc and "2. LE VARIANTI" in _tc and "3. RICALIBRAZIONE" in _tc and "4. CALIBRAZIONE" in _tc,
   f"calibra_probabilita: le quattro parti ({_cp_ok if _cp_ok is not True else 'ok'})\n" + _tc[-1500:])
ok("Nessuna giornata" not in _tc and "la migliore:" in _tc, "calibra_probabilita: ha simulato le sfide della prova")
ok("5. DI GIORNATA IN GIORNATA" in _tc and "motore v7.51 (rientri e k del giorno)" in _tc, "calibra_probabilita: il metodo e la tabella per giornata")
ok(_cont() == _prima_cp, "calibra_probabilita: non ha scritto niente")
_cm = _rp.run_path(_cp_path, run_name="x")
_rg = _rnd.Random(4)
_pp = [0.9] * 100 + [0.1] * 100
_ee = [1] * 70 + [0] * 30 + [0] * 70 + [1] * 30           # dice 90%, vince il 70%: troppo sicura
_a, _c = _cm["platt"](_pp, _ee)
_q = 1 / (1 + _m.exp(-(_a + _c * _m.log(9))))
ok(_c < 1 and abs(_q - 0.7) < 0.01, f"ricalibrazione: 90% che vince il 70% → c sotto 1 e 90% diventa 70% ({_c:.3f}, {_q:.3f})")
_lo, _hi = _cm["wilson"](70, 100)
ok(0.60 < _lo < 0.70 < _hi < 0.79, f"intervallo di Wilson di 70/100 ({_lo:.3f}-{_hi:.3f})")
from datetime import date as _dd, datetime as _dt, timezone as _tz, timedelta as _td
_pp1 = [{"espn_id": "z1", "casa": "AAA", "trasferta": "BBB", "data_et": _dd(2026, 12, 1), "stato": "STATUS_FINAL"},
        {"espn_id": "z2", "casa": "CCC", "trasferta": "DDD", "data_et": _dd(2026, 12, 2), "stato": "STATUS_POSTPONED"}]
_pg = _cm["da_giocare"](_pp1)
ok(_pg[("AAA", _dd(2026, 12, 1))]["stato"] == "STATUS_SCHEDULED" and _pg[("DDD", _dd(2026, 12, 2))]["stato"] == "STATUS_POSTPONED"
   and _pp1[0]["stato"] == "STATUS_FINAL", "alla vigilia: le partite finite tornano da giocare, le rinviate restano, l'originale non cambia")
_vv = _cm["vero_alla_vigilia"]({"a": {"fp": 31.0, "come": "partite", "squadra": "AAA"},
                                "b": {"fp": 22.0, "come": "media", "squadra": "EEE"}}, {"AAA", "BBB"})
ok(_vv["a"] == {"fp": 0.0, "come": "zero", "squadra": "AAA"} and _vv["b"]["come"] == "media",
   "alla vigilia: chi ha partite da giocare è a 0 «zero» (niente punti veri), chi non ne ha tiene la media")
# il motore vero con le righe dello script: PG titolare Out alla vigilia → FADD prevista col PG della panchina
_gg = [_dd(2026, 12, 1)]
_sqc = {"quintetto": [{"atleta": f"t{i}", "ruolo": r, "nome": f"T{i}", "gid": i + 1} for i, r in enumerate(["PG", "SG", "SF", "PF", "C"])],
        "panchina": [{"atleta": "p0", "ruolo": "C", "nome": "P0", "gid": 10}, {"atleta": "p1", "ruolo": "PG", "nome": "P1", "gid": 11}]}
_pun = {a: {"fp": 0.0, "come": "zero", "squadra": "AAA"} for a in ["t0", "t1", "t2", "t3", "t4", "p0", "p1"]}
_xx = {a: {"mu": 20.0, "sd": 5.0, "n": 10} for a in _pun}
_sx = XP.squadra(_cm["righe_squadra"](_sqc, _pun, _gg), {"fadd": None}, {"punti": _pun}, _gg, _pg, {}, {"t0": "Out"}, _xx, {"b": 0.0})
ok(_sx["fadd"] and _sx["fadd"][0]["riga"]["_a"] == "t0" and _sx["fadd"][1]["riga"]["_a"] == "p1"
   and [g["riga"]["_a"] for g in _sx["pan"]] == ["p0"],
   f"motore: titolare Out alla vigilia → FADD prevista col primo della panchina del suo ruolo ({_sx['fadd'] and [g['riga']['_a'] for g in _sx['pan']]})")
_sxk = _cm["con_k"](_sx, 1.4)
ok(all(abs(s2 - 1.4 * s1) < 1e-9 for g1, g2 in zip(_sx["tit"], _sxk["tit"]) for (_m1, s1), (_m2, s2) in zip(g1["attese"], g2["attese"]))
   and _sx["tit"][1]["attese"] == [(20.0, 5.0)], "con_k: deviazione per k su una copia, il motore non cambia")
# C: chi è Out rientra; B: salta solo il giorno del report
_g1, _g2 = _dd(2026, 12, 1), _dd(2026, 12, 2)
ok(_cm["dopo_report"]([_g1, _g2], _g1) == 1 and _cm["dopo_report"]([_g1], _g1) == 0 and _cm["dopo_report"]([_g1, _g2], None) == 2,
   "partite dopo il giorno del report (0, 1, 2 o più)")
_qr = _cm["quota_rientri"]({1: {1: [4, 1]}, 2: {1: [4, 3], 0: [2, 0]}}, senza=1)
ok(_qr[1] == 0.75 and _qr[0] == 0.0 and _qr[2] == 0.5, f"quote di rientro senza la giornata prevista; senza casi la quota di tutti ({_qr})")
_gg2 = [_g1, _g2]
_pp2 = _cm["da_giocare"]([{"espn_id": "z1", "casa": "AAA", "trasferta": "BBB", "data_et": _g1, "stato": "STATUS_FINAL"},
                          {"espn_id": "z3", "casa": "BBB", "trasferta": "AAA", "data_et": _g2, "stato": "STATUS_FINAL"}])
_inf2 = {"t0": "Out"}
_fai = lambda key: XP.squadra(_cm["righe_squadra"](_sqc, _pun, _gg2), {"fadd": None}, {"punti": _pun}, _gg2, _pp2, {},
                              {a: v for a, v in _inf2.items() if a not in key}, _xx, {"b": 0.0})
_ver = _cm["versioni"](_fai, [("t0", 1)], {a: _gg2 for a in _pun}, _g1)
_v0, _v1 = _ver(frozenset()), _ver(frozenset({"t0"}))
_t0 = next(g for g in _v1["tit"] if g["riga"]["_a"] == "t0")
ok(_v0["fadd"] and not _v1["fadd"] and len(_t0["attese"]) == 1 and len(_v1["tit"][1]["attese"]) == 2,
   "C/B: se non rientra FADD del motore; se rientra niente FADD e solo la partita dopo il report (gli altri tutte e due)")
_cas = _cm["versioni"](_fai, [("t0", 1)], {a: _gg2 for a in _pun}, _g1)
_tra = _cm["versioni"](lambda key: XP.squadra(_cm["righe_squadra"](_sqc, _pun, _gg2), {"fadd": None}, {"punti": _pun}, _gg2, _pp2,
                                              {}, {a: {"mu": 10.0, "sd": 0.0, "n": 10} for a in _pun}, {"b": 0.0}), [], {}, _g1)
ok(_cm["probabilita_rientri"](_cas, _tra, [("t0", 1)], [], lambda d: 0.0, 3.0, 300, "x") == 1.0,
   "probabilità coi rientri: 20 a testa contro 10 vince sempre, anche con la FADD")
# il metodo: quota con Laplace sulle sole giornate finite prima; k dagli errori standardizzati prima
_qa = _cm["quota_al"]({3: {1: [2, 1], 0: [1, 0]}, 4: {1: [2, 2]}, 5: {2: [5, 5]}}, 5)
ok(_qa == (3 + 1) / (5 + 2) and _cm["quota_al"]({}, 1) == 0.5,
   f"quota del metodo: titolari Out delle giornate prima, (rientrati+1)/(Out+2); senza casi 50% ({_qa})")
_t0 = _dt(2026, 11, 1, tzinfo=_tz.utc)
_zz = [(_t0 + _td(days=i), x) for i, x in enumerate([1.0, -1.0, 2.0, -2.0])]
ok(abs(_cm["k_al"](_zz, _t0 + _td(days=2)) - 1.0) < 1e-9 and abs(_cm["k_al"](_zz, _t0 + _td(days=9)) - _m.sqrt(2.5)) < 1e-9
   and _cm["k_al"]([], _t0) == 1.0, "k del metodo: dispersione degli errori standardizzati prima della data; senza dati 1")
_fps = [10.0, 20.0, 10.0, 20.0, 12.0, 30.0, 18.0]
_es = _cm["errori_standard"]({"a": [(_t0 + _td(days=i), fp) for i, fp in enumerate(_fps)],
                              "b": [(_t0 + _td(days=i), 50.0 + i) for i in range(7)]}, {}, {"a"})
_st = XP.stima(_fps[:6], [])
ok(len(_es) == 2 and abs(_es[-1][1] - (18.0 - _st["mu"]) / _st["sd"]) < 1e-9,
   "errori standardizzati: solo gli schierati, dalla 6ª partita, con xpartita.stima sulle sole partite prima")

# pulizia
db.q("DELETE FROM giocatori WHERE id = ANY(%s)", (list(gid.values()),))
db.q("TRUNCATE nba_tabellini, nba_infortuni, lega_giornate, lega_partite, nba_partite, lega_risultati, lega_calcoli, lega_calcoli_storico, lega_live")
db.q("TRUNCATE ipa_formazioni, ipa_panchine, ipa_stato_giornata")
_ = (asyncio, json, types)
