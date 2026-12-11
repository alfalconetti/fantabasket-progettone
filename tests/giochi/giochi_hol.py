import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
# v8.0.0 (Luca, 04-06/12): QF Games, higher or lower (giochi/hol.py). Gira dopo loucabot e il bot principale (le
# tabelle giocatori, nba_*, bref_stats). Giocatori «Gioco *», atleti «gq*», squadra NBA «GQA».
import asyncio, json, random, types
from datetime import datetime, timedelta, timezone
import config
import db
db.init_db()
from shared import lettura as L
L.usa(lambda sql, params=None, one=False, many=False: db.q(sql, params, one=one, many=many))
import impostazioni as IMP
from giochi import GIOCHI, hol
import handlers as H
import comandi
H.COOLDOWN = 0                                    # il ritmo nei gruppi ha la sua prova in fondo

ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
S = config.stagione()
GM, GM2 = 101, 102                       # team01 e team02 della config delle prove


def pulizia():
    db.q("DELETE FROM giochi_mosse WHERE uid IN (101, 102, 111, 900) OR uid IS NULL"); db.q("DELETE FROM giochi_sfide WHERE uid1 IN (101, 102, 103, 111, 900)"); db.q("DELETE FROM giochi_partite WHERE uid IN (101, 102, 111, 900)"); db.q("DELETE FROM giochi_record WHERE uid IN (101, 102, 111, 900)")
    db.q("DELETE FROM giochi_nomi")
    db.q("DELETE FROM giochi_impostazioni")
    if _os.path.exists(IMP.percorso_json()):
        _os.remove(IMP.percorso_json())
    IMP.svuota()
    db.q("DELETE FROM nba_tabellini WHERE atleta LIKE 'gq%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'gq%%'")
    db.q("DELETE FROM nba_atleti WHERE atleta LIKE 'gq%%'"); db.q("DELETE FROM bref_stats WHERE nome_bref LIKE 'Gioco %%'")
    db.q("DELETE FROM giocatori WHERE nome_common LIKE 'Gioco %%'")
    hol.svuota()


pulizia()
# ── storica: Basketball-Reference 1990 e 1991 ──
def bref(nome, stagione, g, pts, team="CHI"):
    # fantamedia = pts × 0,5 col trigger/colonna generata: si mettono i soli punti
    db.q("""INSERT INTO bref_stats (stagione, nome_bref, team, g, mp, fgm, fga, ftm, fta, fg3m, orb, drb, ast, stl, blk, tov, pts)
            VALUES (%s, %s, %s, %s, 30, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, %s)""", (str(stagione), nome, team, g, pts))


for nome, righe in (("Gioco Alfa", [(1990, 80, 100), (1991, 82, 104)]), ("Gioco Beta", [(1990, 80, 80), (1991, 75, 82)]),
                    ("Gioco Gamma", [(1990, 80, 60), (1991, 10, 120)]), ("Gioco Delta", [(1990, 80, 70), (1991, 80, 72)])):
    for s, g, p in righe:
        bref(nome, s, g, p)
db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES ('Gioco Alfa', 'Gioco Alfa Vero', 'gioco alfa', 'gq9')")
bref("Gioco Alfa", int(S) + 1, 20, 400)              # la stagione in corso: 200 di fantamedia, non deve contare
st = hol.stagioni_bref()
ok((int(S) + 1, "gioco alfa") not in st and (1991, "gioco alfa") in st, "v8.3.0: la storica senza la stagione in corso")
ok(st[(1991, "gioco alfa")]["fm"] == 52.0 and st[(1991, "gioco gamma")]["g"] == 10, "stagioni di Basketball-Reference: fantamedia e partite")
IMP.imposta("hol.storica.fasce", "[[2005, 2], [9999, 3]]", 900)
amm, maxg = hol.ammessi_storica(st)
gioco = {n for n in amm if n.startswith("gioco ")}
ok(gioco == {"gioco alfa", "gioco beta"} and maxg[1991] >= 82,
   f"storica: almeno 2 stagioni nella top 2 dell'anno; la stagione da 10 partite su 82 non conta; il terzo fuori ({gioco})")
pic, med = hol.giocatori("picco"), hol.giocatori("media")
a = pic.get("gioco alfa")
ok(a and a["v"] == 52.0 and a["nome"] == "Gioco Alfa Vero" and a["sotto"] == "1989-1991" and a["dettaglio"] == "1990-91 · CHI · 82 partite"
   and "gioco delta" not in pic, f"picco: la stagione migliore, il nome dell'anagrafica, gli anni ({a})")
ok(abs(med["gioco alfa"]["v"] - (50 * 80 + 52 * 82) / 162) < 1e-9 and med["gioco alfa"]["dettaglio"] == "162 partite in 2 stagioni",
   "media in carriera pesata sulle partite")
IMP.imposta("hol.storica.min_stagioni", "1", 900)
IMP.imposta("hol.storica.fasce", "[[2005, 4], [9999, 3]]", 900)
ok(hol.giocatori("picco")["gioco gamma"]["v"] == 30.0, "picco: la stagione con troppe poche partite non conta (60 su 10 partite)")
try:
    IMP.imposta("hol.storica.fasce", "[[2015, 50], [2005, 30]]", 900); _e = None
except IMP.Errore as err:
    _e = str(err)
ok(_e and "ordine" in _e, f"impostazioni: fasce fuori ordine rifiutate ({_e})")
for k, v in (("hol.attuale.soglia_partite", "2"), ("hol.storica.min_stagioni", "0"), ("nessuna", "1")):
    try:
        IMP.imposta(k, v, 900); _e = None
    except IMP.Errore as err:
        _e = str(err)
    ok(_e is not None, f"impostazioni: {k}={v} rifiutato ({_e})")
IMP.imposta("hol.storica.min_stagioni", "default", 900)
ok(IMP.get("hol.storica.min_stagioni") == 2 and IMP.get("hol.attuale.soglia_partite") == 0.2 and any(c == "json" for _k, _v, c, _d in IMP.tutte()),
   "impostazioni: «default» toglie la chiave dal file; tutte() dice cosa sta nel file")

import sfide
# ── v8.10.0 (Luca, 09/12): prime (6 stagioni consecutive, almeno 10 in carriera) e media di un anno ──
for i, s_ in enumerate(range(1980, 1991)):          # 11 stagioni: il prime dal 1982-83 al 1987-88 (fantamedia 60)
    bref("Gioco Prime", s_, 80, 120 if 1983 <= s_ <= 1988 else 40)
for s_ in range(1980, 1989):                        # 9 stagioni: niente prime
    bref("Gioco Corto", s_, 80, 160)
hol.svuota()
pr = hol.giocatori("prime")
x = pr.get("gioco prime")
ok(x and x["v"] == 60.0 and x["dettaglio"] == "Prime 1982-83 → 1987-88 · 480 partite" and x["coperto"] == "il suo prime di 6 stagioni"
   and "gioco corto" not in pr and "gioco corto" in hol.giocatori("media"),
   f"prime: le 6 stagioni consecutive migliori; chi ha meno di 10 stagioni non entra ({x})")
IMP.imposta("hol.prime.stagioni", "3", 900)
ok(hol.giocatori("prime")["gioco prime"]["dettaglio"].startswith("Prime 1982-83 → 1984-85"), "prime: quante stagioni si imposta")
IMP.imposta("hol.prime.stagioni", "default", 900)
ok(hol.etichetta("prime") == "Storica · prime (6 stagioni)" and "prime di Gioco" in hol.domanda("prime", "Gioco Prime")
   and not hol.femminile("prime") and "10 stagioni in carriera" in hol.fonte("prime"), "prime: etichetta, domanda, fonte")
for t, atteso in (("1990-91", 1991), ("90-91", 1991), ("1991", 1991), ("2015/16", 2016), ("1990-92", None), ("boh", None)):
    ok(hol.leggi_stagione(t) == atteso, f"la stagione scritta: «{t}» → {atteso}")
IMP.imposta("hol.anno.min_giocatori", "3", 900)
IMP.imposta("hol.anno.top", "3", 900)
ss = hol.stagioni_anno()
ok(1991 in ss and 1990 in ss and (int(S) + 1) not in ss, f"le stagioni da scegliere: con abbastanza giocatori, mai quella in corso ({ss[-3:]})")
an = hol.giocatori("anno:1991")
gg = {k for k in an if k.startswith("gioco ")}
ok(gg == {"gioco alfa", "gioco beta", "gioco delta"} and an["gioco alfa"]["v"] == 52.0
   and an["gioco alfa"]["sotto"] == "CHI · 1990-91" and an["gioco alfa"]["dettaglio"] == "82 partite",
   f"media di un anno: i primi della stagione con abbastanza partite (Gamma 10 su 82 no) ({gg})")
ok(hol.valido("anno:1991") and not hol.valido("anno") and not hol.valido("anno:1850") and hol.valido("prime")
   and not hol.valido("prime:3"), "le modalità valide: «anno» solo con una stagione che c'è")
try:
    hol.nuova(GM, "team01", "anno", 5); _e = None
except hol.Errore as err:
    _e = str(err)
ok(_e and "Stagione" in _e, "«anno» senza stagione: no")
pa = hol.nuova(GM, "team01", "anno:1991", 5)
d = hol.carta(pa)
ok(d["modo"] == "Storica · media di un anno · 1990-91" and "fantamedia 1990-91 più alta" in d["domanda"]
   and "stagione 1990-91" in d["fonte"], f"la card: la stagione nel titolo e nella domanda ({d['domanda']})")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE id = %s", (pa["id"],))
hol._segna_record(GM, "team01", "anno:1991", 5); hol._segna_record(GM, "team01", "anno:1990", 7)
hol._segna_record(GM2, "team02", "anno:1991", 6)
c = [(r["uid"], r["record"], r["stagione"]) for r in hol.classifica("anno")]
ok(c[:2] == [(GM, 7, 1990), (GM2, 6, 1991)], f"classifica unica: il migliore di ognuno con la sua stagione ({c})")
ok([(r["uid"], r["record"]) for r in hol.classifica("anno:1991")] == [(GM2, 6), (GM, 5)], "la classifica di una stagione")
ok(hol.record(GM, "anno") == 7 and hol.record_testo(GM, "anno") == "7 (1989-90)" and hol.record(GM, "anno:1991") == 5,
   "il record: il migliore, con la stagione nella scheda")
tc = H.testo_classifiche()
ok("<b>7</b> · 1989-90" in tc and "/classifica_hol_anno" in tc, "/classifica_giochi: la stagione accanto al record")
t_, kb_ = H.testo_anni("n")
cbs = [b.callback_data for r in kb_.inline_keyboard for b in r]
ok("hol:y:n:1980" in cbs and "hol:y:n:1990" in cbs and "hol:n:anno:caso" in cbs, f"la scelta: i decenni e 🎲 a caso ({cbs})")
t_, kb_ = H.testo_anni("c", 1990)
cbs = [b.callback_data for r in kb_.inline_keyboard for b in r]
ok("hol:k:1991" in cbs and "hol:k:1990" not in cbs and cbs[-1] == "hol:y:c" and "🎲" not in str(kb_),
   "le stagioni del decennio (1990-91 nei '90), Indietro; per la classifica niente «a caso»")
t_, kb_ = H.testo_anni("s", 1990)
ok("qf:s:hol:anno:1991" in [b.callback_data for r in kb_.inline_keyboard for b in r], "per la sfida: lancia la sfida su quella stagione")
class M_:
    def __init__(s): s.out = []
    async def reply_text(s, t, **k): s.out.append((t, k.get("reply_markup")))
def cmd_(f, args):
    m = M_()
    asyncio.run(f(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=GM2)),
                  types.SimpleNamespace(args=args, bot=None)))
    return m.out
o = cmd_(H.cmd_classifica_hol_anno, ["1990-91"])
ok("1990-91" in o[0][0] and o[0][0].index("Beta") < o[0][0].index("Alfa"), "/classifica_hol_anno 1990-91")
o = cmd_(H.cmd_classifica_hol_anno, [])
ok("Quale stagione" in o[0][0] and o[0][1], "/classifica_hol_anno senza stagione: i bottoni")
o = cmd_(H.cmd_classifica_hol_anno, ["1850"])
ok(o[0][0].startswith("Stagione non trovata"), "stagione che non c'è")
sch, kbs = H.scheda("hol", GM, True)
cbs = [b.callback_data for r in kbs.inline_keyboard for b in r]
ok("hol:y:n" in cbs and "hol:y:s" in cbs and "hol:n:prime" in cbs and "record <b>7 (1989-90)</b>" in sch,
   "la scheda: prime e media di un anno (la stagione prima), il record con la stagione")
db.q("DELETE FROM giochi_record WHERE modo LIKE 'anno:%%'")
s_ = sfide.apri("hol", "anno:1991", GM, "team01", -1009)
ok(s_["modo"] == "anno:1991" and "1990-91" in H._testo_lobby(s_), "la sfida su una stagione: nel messaggio")
sfide.ritira(s_["id"], GM)
try:
    sfide.apri("hol", "anno", GM, "team01", -1009); _e = None
except sfide.Errore as err:
    _e = str(err)
ok(_e, "sfida su «anno» senza stagione: no")
IMP.imposta("hol.anno.min_giocatori", "default", 900); IMP.imposta("hol.anno.top", "default", 900)
db.q("DELETE FROM bref_stats WHERE nome_bref IN ('Gioco Prime', 'Gioco Corto')")
hol.svuota()

# ── attuale: la stagione in corso dai tabellini ESPN ──
ora = datetime.now(timezone.utc)
for i in range(10):
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'GQA', 'GQB', 'STATUS_FINAL')""", (f"gq_p{i}", S, (ora - timedelta(days=20 - i)).date(), ora - timedelta(days=20 - i)))
for nome, atl, partite, fp in (("Gioco Uno", "gq1", 10, 40), ("Gioco Due", "gq2", 5, 30), ("Gioco Tre", "gq3", 1, 50)):
    db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s)", (nome, nome, nome.lower(), atl))
    db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES (%s, %s, 'GQA')", (atl, nome))
    for i in range(partite):
        db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, giocato, minuti, pts, fp)
                VALUES (%s, %s, %s, 'GQA', TRUE, 30, 10, %s)""", (f"gq_p{i}", atl, nome, fp))
hol.svuota()
att = hol.giocatori("attuale")
ok(att.get("gq1", {}).get("v") == 40.0 and att["gq1"]["valore"] == "40,00" and "GQA" in att["gq1"]["sotto"] and "free agent" in att["gq1"]["sotto"]
   and "gq2" in att and "gq3" not in att, "attuale: fantamedia ESPN; chi ha giocato meno del 20% delle partite della squadra no")
IMP.imposta("hol.attuale.soglia_partite", "0.6", 900)
ok("gq2" not in hol.giocatori("attuale") and "gq1" in hol.giocatori("attuale"), "attuale: la soglia cambiata dal dev ricalcola i giocatori")
IMP.imposta("hol.attuale.soglia_partite", "default", 900)

# ── la partita ──
def nostra(p):                                     # le prove girano su un database con altri giocatori: si forza la coppia
    db.q("UPDATE giochi_partite SET a = 'gq1', b = 'gq2' WHERE id = %s", (p["id"],))
    return hol.partita(p["id"])


p = nostra(hol.nuova(GM, "team01", "attuale", -1, seme="prova"))
p2 = hol.nuova(GM, "team01", "attuale", -1, seme="prova")
ok(hol.partita(p["id"])["stato"] == "abbandonata" and p2["stato"] == "aperta", "una partita aperta per GM: la nuova chiude la vecchia")
p = nostra(p2)
d = hol.carta(p)
ok(d["chi"] == "Alfa" and hol.didascalia(p) == "🎮 Gioca Alfa · serie 0", "v8.1.2: si vede chi gioca, nella card e nella didascalia")
ok(d["a"]["valore"] == "40,00" and d["b"]["valore"] == "30,00" and d["domanda"].startswith("Gioco Due ha la fantamedia")
   and d["serie"] == 0 and d["record"] == 0, "la card della domanda")
for f, m in ((lambda: hol.rispondi(p["id"], GM2, "su"), "È la partita di Alfa"), (lambda: hol.avanti(p["id"], GM), "già andata avanti")):
    try:
        f(); _e = None
    except hol.Errore as err:
        _e = str(err)
    ok(_e and m in _e, f"errore giusto: {_e}")
es = hol.rispondi(p["id"], GM, "giu")                 # 30 < 40: più bassa, giusto
ok(es["giusto"] and es["p"]["serie"] == 1 and es["record"] == 1 and hol.record(GM, "attuale") == 1, "risposta giusta: serie e record")
p3 = es["p"]                                            # v8.4.0: niente «Avanti», la partita è già alla domanda dopo
ok(p3["a"] == "gq2" and p3["b"] not in ("gq2",) and p3["passo"] == 1 and p3["fase"] == "domanda" and "gq2" in p3["visti"],
   "v8.4.0: risposta giusta, subito la domanda dopo: il secondo diventa il primo, uno nuovo coperto, i già visti segnati")
_m = db.q("SELECT bersaglio, risposta, giusto FROM giochi_mosse WHERE gioco = 'hol' AND ident = %s", (p["id"],), many=True)
ok(len(_m) == 1 and (_m[0]["bersaglio"], _m[0]["risposta"], _m[0]["giusto"]) == ("gq2", "giu", True), "v8.3.7: la risposta nell'archivio delle mosse")
dr = hol.carta(es["p"], es)
ok(dr.get("domanda") and dr.get("esito") is None and dr["prima"] == "✅ GIUSTO · Gioco Due era 30,00 · più bassa"
   and dr["serie"] == 1, f"v8.4.0: la card della domanda dopo, con la fascia verde della risposta: {dr.get('prima')}")
ok(hol.didascalia(es["p"], es) == "🎮 Gioca Alfa · serie 1", "v8.4.0: la didascalia è quella della domanda nuova")
for f in (lambda: hol.avanti(p["id"], GM), ):
    try:
        f(); _e = None
    except hol.Errore as err:
        _e = str(err)
    ok(_e and "già andata avanti" in _e, f"v8.4.0: il vecchio ➡️ Avanti di una card di prima non fa niente: {_e}")
db.q("UPDATE giochi_partite SET b = 'gq1' WHERE id = %s", (p["id"],))    # 40 contro 30: più alta
es = hol.rispondi(p["id"], GM, "giu")
dr = hol.carta(es["p"], es)
ok(hol.didascalia(es["p"], es) == f"🎮 Alfa · serie finita a 1 · partita H-{es['p']['numero']}", "didascalia a partita finita (v8.6.0: con l'ID)")
ok(not es["giusto"] and es["p"]["stato"] == "finita" and dr["esito"] == "sbagliato"
   and dr["risposta"] == "Sbagliato, era più alta · serie finita a 1 (record 1)", f"risposta sbagliata: la partita finisce ({dr['risposta']})")
# pari: vanno bene tutte e due
pp = nostra(hol.nuova(GM2, "team02", "attuale", -2))
db.q("UPDATE giochi_partite SET b = 'gq1', a = 'gq1' WHERE id = %s", (pp["id"],))
es = hol.rispondi(pp["id"], GM2, "su")
ok(es["giusto"] and es["pari"] and hol.carta(es["p"], es)["prima"] == "✅ PARI · Gioco Uno aveva lo stesso valore, 40,00",
   "a pari valore la risposta è giusta (v8.4.0: fascia verde «PARI»)")
# il seme: stessa sequenza
r1, r2 = random.Random("x:0"), random.Random("x:0")
ok([hol._scegli(list("abcdef"), r1, ["a"]) for _ in range(5)] == [hol._scegli(list("abcdef"), r2, ["a"]) for _ in range(5)],
   "stesso seme, stessi giocatori (per il futuro 1 contro 1)")
ok([r["team_id"] for r in hol.classifica("attuale")][:2] == ["team01", "team02"] or
   {r["team_id"] for r in hol.classifica("attuale")} >= {"team01", "team02"}, "classifica dei record")
# v8.3.8 (Luca, 07/12): nel gruppo una partita di Higher or lower alla volta, da solo o sfida
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE gioco = 'hol' AND stato = 'aperta'")
g1 = hol.nuova(GM, "team01", "attuale", -9)
try:
    hol.nuova(GM2, "team02", "attuale", -9); _e = None
except hol.Errore as err:
    _e = str(err)
ok(_e and "Alfa" in _e and hol.nuova(GM2, "team02", "attuale", 5)["stato"] == "aperta", f"gruppo occupato da un altro GM ({_e}); in privato sì")
ok(hol.nuova(GM, "team01", "attuale", -9)["stato"] == "aperta" and hol.partita(g1["id"])["stato"] == "abbandonata",
   "lo stesso GM ricomincia nel suo gruppo")
import sfide as SF
try:
    SF.apri("hol", "attuale", GM2, "team02", -9); _e = None
except SF.Errore as err:
    _e = str(err)
ok(_e and "Alfa" in _e, f"niente sfida di Higher or lower col gruppo occupato ({_e})")
db.q("UPDATE giochi_partite SET aggiornata = NOW() - INTERVAL '200 seconds' WHERE gioco = 'hol' AND chat_id = -9 AND stato = 'aperta'")
g3 = hol.nuova(GM2, "team02", "attuale", -9)
ok(g3["stato"] == "aperta" and db.q("SELECT COUNT(*) AS n FROM giochi_partite WHERE gioco = 'hol' AND chat_id = -9 AND stato = 'aperta'", one=True)["n"] == 1,
   "una partita ferma da più di 2 minuti non blocca il gruppo (e si chiude)")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE gioco = 'hol' AND chat_id IN (-9, 5)")
sf = SF.apri("hol", "attuale", GM, "team01", -9)
try:
    hol.nuova(GM2, "team02", "attuale", -9); _e = None
except hol.Errore as err:
    _e = str(err)
ok(_e and "sfida" in _e, f"con una sfida aperta nel gruppo niente partite da soli ({_e})")
db.q("UPDATE giochi_sfide SET fase = 'ritirata' WHERE id = %s", (sf["id"],))
# v8.3.9 (Luca, 07/12): nemmeno partite di giochi diversi nel gruppo
db.q("""INSERT INTO giochi_partite (gioco, modo, uid, team_id, chat_id, seme, a, b, visti)
        VALUES ('player', 'facile', %s, 'team02', -9, '', '1', '', '[]')""", (GM2,))
try:
    hol.nuova(GM, "team01", "attuale", -9); _e = None
except hol.Errore as err:
    _e = str(err)
ok(_e and "Indovina il /player di Beta" in _e, f"una partita di Indovina il /player blocca Higher or lower ({_e})")
try:
    SF.apri("hol", "attuale", GM, "team01", -9); _e = None
except SF.Errore as err:
    _e = str(err)
ok(_e and "Indovina il /player" in _e, "e anche la sfida di Higher or lower")
ok(hol.nuova(GM2, "team02", "attuale", -9)["stato"] == "aperta", "chi la sta giocando passa a Higher or lower (la sua si chiude)")
ok(db.q("SELECT stato FROM giochi_partite WHERE gioco = 'player' AND uid = %s AND chat_id = -9", (GM2,), one=True)["stato"] == "abbandonata",
   "una partita per GM, anche tra giochi diversi")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE chat_id = -9")
# la card picco e media: i testi al maschile e al femminile, l'immagine
pq = hol.nuova(GM, "team01", "picco", -1)
db.q("UPDATE giochi_partite SET a = 'gioco alfa', b = 'gioco beta' WHERE id = %s", (pq["id"],))
dq = hol.carta(hol.partita(pq["id"]))
ok(dq["domanda"] == "Il picco di Gioco Beta è più alto o più basso?" and hol.bottoni_risposta("picco") == ("⬆️ Più alto", "⬇️ Più basso")
   and dq["b"]["dettaglio_coperto"] == "la sua stagione migliore" and "Basketball-Reference" in dq["fonte"], "picco: domanda e bottoni al maschile")
png = hol.immagine(dq)
ok(png[:4] == b"\x89PNG", "l'immagine della card")
if _o := _os.environ.get("GIOCHI_PNG"): open(_o, "wb").write(png)

# ── menu, scheda, classifiche, comandi ──
t, kb = H.menu()
ok("QF Games" in t and kb.inline_keyboard[0][0].callback_data == "qf:g:hol" and "Classifiche" in kb.inline_keyboard[-1][0].text,
   "menu: i giochi e le classifiche")
t, kb = H.scheda("hol", GM)
ok("record <b>1</b>" in t and [r[0].callback_data for r in kb.inline_keyboard[:3]] == ["hol:n:attuale", "hol:n:picco", "hol:n:media"],
   "scheda di higher or lower: le modalità e i tuoi record")
ok("Alfa · <b>1</b>" in H.testo_classifiche(), "le classifiche coi nomi delle squadre")
ok("\n\n<i>Attuale" in H.testo_classifiche() and "\n\n<i>⚔️ 1 contro 1" in H.testo_classifiche(), "v8.3.0: una riga vuota tra le classifiche")
_lungo = "\n\n".join(f"<b>Gioco {i}</b>\n" + "\n".join(f"{j}. Squadra · <b>{j}</b>" for j in range(30)) for i in range(12))
_pz = H.pezzi(_lungo)
ok(len(_pz) > 1 and all(len(x) <= H.LIMITE for x in _pz) and "\n\n".join(_pz) == _lungo and all(x.startswith("<b>Gioco") for x in _pz),
   f"v8.3.0: la classifica lunga in più messaggi, tagliata tra un gioco e l'altro ({len(_pz)} pezzi)")
ok(H.pezzi("corto") == ["corto"] and all(len(x) <= 50 for x in H.pezzi("\n".join(["riga lunga venti car"] * 10), 50)), "un blocco solo troppo lungo: a righe")
ok(H.chi_gioca(GM) == (True, "team01") and H.chi_gioca(900) == (True, None) and H.chi_gioca(555) == (False, None),
   "giocano i GM e il dev; gli altri no")
c = comandi.liste_comandi()
ok({x.command for x in c["gm"]} == {"giochi", "hol", "classifica_hol_anno", "indovina", "classifica_giochi", "stats_giochi", "guida",
    "fantaschedine", "classifica_schedine", "banco_schedine", "guida_schedine", "puntata", "totofantabasket", "guida_toto",
    "promemoria"} and "dev_giochi_imposta" in {x.command for x in c["dev"]},
   "i comandi dei GM e del dev")


class Q:
    def __init__(s, data, uid):
        s.data, s.from_user, s.risposte, s.media = data, types.SimpleNamespace(id=uid), [], None
        s.message = types.SimpleNamespace(chat_id=-1, photo=[1], reply_text=s._rt)
    async def answer(s, t=None, show_alert=False): s.risposte.append((t, show_alert))
    async def edit_message_media(s, media, reply_markup=None): s.media = (media, reply_markup)
    async def edit_message_caption(s, caption=None, reply_markup=None): s.media = (types.SimpleNamespace(caption=caption), reply_markup)
    async def _rt(s, t, **k): s.risposte.append((t, "testo"))


pb = nostra(hol.nuova(GM, "team01", "attuale", -1))
q = Q(f"hol:r:{pb['id']}:su", GM2)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(q.risposte and q.risposte[0][1] is True and "Alfa" in q.risposte[0][0] and q.media is None, "bottone di un altro GM: avviso, niente cambia")
q = Q(f"hol:r:{pb['id']}:giu", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(q.media and q.media[0].caption == "🎮 Gioca Alfa · serie 1" and q.media[1].inline_keyboard[0][0].callback_data.startswith(f"hol:r:{pb['id']}:")
   and q.risposte == [("✅ Giusto! Serie 1", False)],
   "v8.4.0: risposta giusta coi bottoni: subito la domanda dopo coi suoi bottoni, avviso «✅ Giusto! Serie 1»")


class Lenta(Q):                                   # Telegram che frena una volta (v8.1.1)
    def __init__(s, *a):
        super().__init__(*a); s.volte = 0
    async def edit_message_media(s, media, reply_markup=None):
        s.volte += 1
        if s.volte == 1:
            from telegram.error import RetryAfter
            raise RetryAfter(1)
        s.media = (media, reply_markup)


H._PROSSIMO.clear()
pl = nostra(hol.nuova(GM, "team01", "attuale", -1))
q = Lenta(f"hol:r:{pl['id']}:giu", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(q.volte == 2 and q.media and q.media[1].inline_keyboard[0][0].callback_data.startswith(f"hol:r:{pl['id']}:")
   and len(q.risposte) == 1 and q.risposte[0][1] is True and "aspettare 1 secondi" in q.risposte[0][0],
   "v8.1.1: Telegram frena (flood control): avviso a chi ha toccato, si aspetta, la card si aggiorna lo stesso")


# v8.1.1: nel gruppo un tocco ogni COOLDOWN secondi, per gruppo; il tocco di troppo non conta e non salva niente
H.COOLDOWN = 4.0; H._PROSSIMO.clear()
pc = nostra(hol.nuova(GM, "team01", "attuale", -1))
q1 = Q(f"hol:r:{pc['id']}:giu", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q1), types.SimpleNamespace(bot=None)))
pd = nostra(hol.nuova(GM2, "team02", "attuale", -3))      # due partite nello stesso gruppo non si aprono più (v8.3.8):
db.q("UPDATE giochi_partite SET chat_id = -1 WHERE id = %s", (pd["id"],))   # qui serve per provare il cooldown
q2 = Q(f"hol:r:{pd['id']}:giu", GM2)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q2), types.SimpleNamespace(bot=None)))
ok(q1.media and not q2.media and "⏳" in q2.risposte[0][0] and q2.risposte[0][1] is False
   and hol.partita(pd["id"])["fase"] == "domanda", "cooldown nel gruppo: il secondo tocco (anche di un altro GM) non conta, niente salvato")
db.q("UPDATE giochi_partite SET a = 'gq1', b = 'gq2' WHERE id = %s", (pc["id"],))    # la domanda dopo: di nuovo 40 contro 30
q3 = Q(f"hol:r:{pc['id']}:giu", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q3), types.SimpleNamespace(bot=None)))
ok(not q3.media and hol.partita(pc["id"])["serie"] == 1, "anche la risposta dopo aspetta il suo turno")
H._PROSSIMO[-1] = 0
q3 = Q(f"hol:r:{pc['id']}:giu", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q3), types.SimpleNamespace(bot=None)))
ok(q3.media and hol.partita(pc["id"])["serie"] == 2, "passato il cooldown si risponde: la partita non resta bloccata")
H._PROSSIMO[-1] = 0
q4 = Q(f"hol:r:{pc['id']}:su", GM2)                 # tocco sbagliato (non è sua): il turno non si consuma
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q4), types.SimpleNamespace(bot=None)))
q5 = Q(f"hol:r:{pd['id']}:giu", GM2)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q5), types.SimpleNamespace(bot=None)))
ok(q4.risposte[0][1] is True and q5.media, "il tocco rifiutato per errore non occupa il turno")
H._PROSSIMO.clear()
q6 = Q(f"hol:r:{nostra(hol.nuova(GM, 'team01', 'attuale', 5))['id']}:giu", GM)
q6.message.chat_id = 5
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q6), types.SimpleNamespace(bot=None)))
pe = nostra(hol.nuova(GM2, "team02", "attuale", 6))
q7 = Q(f"hol:a:0", GM2); q7.message.chat_id = 6
ok(q6.media and H._prenota(5, aspetta=False) == 0.0, "in privato nessun limite")
H.COOLDOWN = 0; H._PROSSIMO.clear()

# v8.5.0 (Luca, 07/12): ⏸️ Pausa nel gruppo: la partita non blocca il gruppo, si riprende solo a gruppo libero
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE stato IN ('aperta', 'in_pausa')")
db.q("UPDATE giochi_sfide SET fase = 'finita' WHERE fase IN ('attesa', 'domanda', 'rivelata')")
def premi(data, uid, chat=-7):
    q = Q(data, uid); q.message.chat_id = chat
    asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
    return q
pz = nostra(hol.nuova(GM, "team01", "attuale", -7))
kb = H.tastiera(pz)
ok([b.callback_data for b in kb.inline_keyboard[1]] == [f"hol:p:{pz['id']}"]
   and len(H.tastiera(nostra(hol.nuova(GM2, "team02", "attuale", 8))).inline_keyboard) == 1,
   "sotto i due bottoni ⏸️ Pausa, solo nel gruppo (in privato no)")
q = premi(f"hol:p:{pz['id']}", GM2)
ok(q.risposte[0][1] is True and hol.partita(pz["id"])["stato"] == "aperta", "la pausa la mette solo chi gioca")
q = premi(f"hol:p:{pz['id']}", GM)
ok(hol.partita(pz["id"])["stato"] == "in_pausa" and [[b.callback_data for b in r] for r in q.media[1].inline_keyboard] == [[f"hol:c:{pz['id']}"]]
   and q.media[0].caption.startswith("⏸️ Alfa · in pausa · serie 0") and "24 ore" in q.media[0].caption
   and q.risposte == [("⏸️ In pausa: il gruppo è libero", False)], "⏸️ Pausa: spariscono i due bottoni, resta ▶️ Riprendi")
q = premi(f"hol:r:{pz['id']}:su", GM)
ok(hol.partita(pz["id"])["serie"] == 0 and q.media and q.media[0].caption.startswith("⏸️") and q.media[1].inline_keyboard[0][0].callback_data == f"hol:c:{pz['id']}"
   and q.risposte == [("🔄 La partita è in pausa", False)], "in pausa i vecchi bottoni non rispondono: la card torna quella della pausa (v8.8.6)")
db.q("UPDATE giochi_partite SET aggiornata = NOW() - INTERVAL '1 hour' WHERE id = %s", (pz["id"],))
altra = hol.nuova(GM2, "team02", "attuale", -7)
ok(altra["stato"] == "aperta" and hol.partita(pz["id"])["stato"] == "in_pausa",
   "in pausa il gruppo è libero (anche dopo più dei 2 minuti, la pausa non si chiude)")
q = premi(f"hol:c:{pz['id']}", GM)
ok(q.risposte[0][1] is True and "riprendi quando è finita" in q.risposte[0][0]
   and hol.partita(pz["id"])["stato"] == "in_pausa", f"gruppo occupato: non si riprende ({q.risposte[0][0]})")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE id = %s", (altra["id"],))
q = premi(f"hol:c:{pz['id']}", GM2)
ok(q.risposte[0][1] is True and hol.partita(pz["id"])["stato"] == "in_pausa", "riprende solo chi gioca")
q = premi(f"hol:c:{pz['id']}", GM)
ok(hol.partita(pz["id"])["stato"] == "aperta" and q.media[1].inline_keyboard[0][0].callback_data == f"hol:r:{pz['id']}:0:su"
   and q.media[1].inline_keyboard[1][0].callback_data == f"hol:p:{pz['id']}" and q.media[0].caption == "🎮 Gioca Alfa · serie 0"
   and q.risposte == [("▶️ Si riprende", False)], "▶️ Riprendi a gruppo libero: tornano i bottoni, la serie resta")
ok(hol.rispondi(pz["id"], GM, "giu")["giusto"], "e si gioca")
premi(f"hol:p:{pz['id']}", GM)
db.q("UPDATE giochi_partite SET aggiornata = NOW() - INTERVAL '25 hours' WHERE id = %s", (pz["id"],))
q = premi(f"hol:c:{pz['id']}", GM)
ok(hol.partita(pz["id"])["stato"] == "abbandonata" and q.media[1].inline_keyboard[0][0].callback_data == "hol:n:attuale"
   and "partita chiusa · serie 1" in q.media[0].caption and "⌛" in q.risposte[0][0], "dopo 24 ore la pausa scade: partita chiusa, 🔁 Rigioca")
pz2 = hol.nuova(GM, "team01", "attuale", -7)
hol.metti_in_pausa(pz2["id"], GM)
pz3 = hol.nuova(GM, "team01", "attuale", 8)
ok(hol.partita(pz2["id"])["stato"] == "abbandonata", "una partita nuova dello stesso GM chiude anche quella in pausa")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE stato IN ('aperta', 'in_pausa')")

# ── v8.6.0 (Luca, 07/12): numeri per gioco e ID, archivio più ricco, storico per gli admin, sfide a punti ──
import codici, storico, sfide
H._PROSSIMO.clear()
ps = nostra(hol.nuova(GM, "team01", "attuale", -7))
ps2 = hol.nuova(GM2, "team02", "attuale", 8)
ok(ps["numero"] and ps2["numero"] == ps["numero"] + 1 and codici.di_partita(ps) == f"H-{ps['numero']}",
   f"le partite hanno un numero per gioco e l'ID {codici.di_partita(ps)}")
ok(codici.leggi("h-12") == ("hol", "partita", 12) and codici.leggi("SI-3") == ("player", "sfida", 3) and codici.leggi("sh7") == ("hol", "sfida", 7)
   and codici.leggi("X-1") is None and codici.leggi("12") is None, "gli ID si leggono (anche minuscoli e senza trattino)")
hol.rispondi(ps["id"], GM, "giu")
hol.metti_in_pausa(ps["id"], GM)
hol.togli_pausa(ps["id"], GM)
_q = hol.partita(ps["id"])
db.q("UPDATE giochi_partite SET b = 'gq1' WHERE id = %s", (ps["id"],))       # Gioco Due 30 contro Gioco Uno 40: «giù» è sbagliato
es = hol.rispondi(ps["id"], GM, "giu")
_m = db.q("SELECT * FROM giochi_mosse WHERE tipo = 'partita' AND ident = %s ORDER BY id", (ps["id"],), many=True)
ok([m["esito"] for m in _m] == [None, "pausa", "ripresa", None] and _m[0]["dettaglio"] == {"a": "gq1", "na": "Gioco Uno", "va": 40.0, "nb": "Gioco Due", "vb": 30.0},
   f"l'archivio: il primo giocatore e i due valori, le pause {[m['esito'] for m in _m]}")
ok(not es["giusto"] and hol.didascalia(es["p"], es) == f"🎮 Alfa · serie finita a 1 · partita {codici.di_partita(ps)}",
   "a fine partita la didascalia con l'ID")
f = storico.leggi_filtri([codici.di_partita(ps).lower()])
d = storico.dati(f)
r = d["partite"][0]["righe"]
ok(d["singola"] and d["partite"][0]["id"] == codici.di_partita(ps) and d["partite"][0]["titolo"] == "Higher or lower · Attuale"
   and r[0][:7] == ["1", "Gioco Uno 40,00", "vs", "Gioco Due 30,00", "−10,00", "più bassa", "✓"] and r[1][5] == "⏸️ pausa" and r[2][5] == "▶️ ripresa"
   and r[3][:7] == ["2", "Gioco Due 30,00", "vs", "Gioco Uno 40,00", "+10,00", "più bassa", "✗"] and "serie 1" in d["partite"][0]["sotto"]
   and "nel gruppo" in d["partite"][0]["sotto"], f"lo storico di una partita: le mani coi valori e le pause {r}")
png = storico.crea(d)
ok(png[:4] == b"\x89PNG" and int.from_bytes(png[16:20], "big") > 1200, "una partita sola: un'immagine grande")
import statistiche as _ST
_atteso = storico.durata(_ST._durata_partita(ps, _m))
ok(d["partite"][0]["durata"] == _atteso and all("durata" in x for x in d["partite"]),
   f"v8.10.0: la durata della partita in alto a destra, come /stats_giochi ({_atteso})")
ok([storico.durata(x) for x in (45, 192, 3900)] == ["45 s", "3 min 12 s", "1 h 05 min"], "la durata scritta")
db.q("INSERT INTO giochi_mosse (gioco, modo, tipo, ident, uid, bersaglio, risposta, giusto) VALUES ('hol', 'attuale', 'partita', %s, %s, 'gq2', 'su', TRUE)", (ps2["id"], GM2))
d2 = storico.dati(storico.leggi_filtri([codici.di_partita(ps2)]))
ok(d2["partite"][0]["righe"][0][1:5] == ["—", "vs", "Gioco Due", "—"], f"le mosse di prima della v8.6.0: il primo non c'è, il secondo dal nome {d2['partite'][0]['righe'][0]}")
dd = storico.dati(storico.leggi_filtri(["giorni:1", "squadra:alfa"]))
ok(not dd["singola"] and dd["partite"] and all("Alfa" in x["sotto"] for x in dd["partite"]) and "Alfa" in dd["sotto"], "più partite: i filtri giorni e squadra")
pdf = storico.crea(dd)
ok(pdf[:4] == b"%PDF", "più partite: un PDF")
for a_, attesa in ((["boh:3"], "Non capisco"), (["squadra:Nessunanosuchteam"], "Nessuna squadra"), (["H-99999"], "non c'è")):
    try:
        storico.dati(storico.leggi_filtri(a_)); _e = ""
    except storico.Errore as err:
        _e = str(err)
    ok(attesa in _e, f"filtri sbagliati: {_e}")
class _Msg:
    def __init__(s): s.out = []
    async def reply_photo(s, photo, caption=None): s.out.append(("foto", caption))
    async def reply_document(s, document, filename=None, caption=None): s.out.append(("doc", filename))
    async def reply_text(s, t, **k): s.out.append(("testo", t))
def admin_cmd(uid, args):
    m = _Msg()
    asyncio.run(H.cmd_admin_partite(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid)),
                                    types.SimpleNamespace(args=args)))
    return m.out
_dev = config.is_dev
config.is_dev = lambda u: int(u) == 900
ok(admin_cmd(GM2, []) == [] or 102 in config.admin_ids(), "chi non è admin: niente")
ok(admin_cmd(900, [codici.di_partita(ps)]) == [("foto", f"🎮 {codici.di_partita(ps)} · Higher or lower · Attuale")], "/admin_partite ID: la foto")
_o = admin_cmd(900, ["giorni:2"])
ok(_o and _o[0][0] == "doc" and _o[0][1].endswith(".pdf"), f"/admin_partite: il PDF {_o}")
config.is_dev = _dev
ok("admin_partite" in [c.command for c in comandi.liste_comandi()["admin"]] and "admin_partite" not in comandi.comandi_pubblici(),
   "/admin_partite nel menu degli admin, non dei GM")
from shared import solo_gruppo_admin as SGA
_pub = comandi.comandi_pubblici() | comandi.ANCHE_NEI_GRUPPI
ok(not SGA.bloccato("supergroup", -5, "admin_partite", _pub, -2) and SGA.bloccato("supergroup", -5, "dev_giochi", _pub, -2),
   "v8.6.1: /admin_partite passa anche nel gruppo della lega (gli altri comandi admin no)")
_m = _Msg()
asyncio.run(H.cmd_admin_partite(types.SimpleNamespace(effective_message=_m, effective_user=types.SimpleNamespace(id=GM2)), types.SimpleNamespace(args=[])))
ok(_m.out == [] or 102 in config.admin_ids(), "nel gruppo un GM che non è admin: nessuna risposta")
# le sfide: un numero per gioco; la classifica a punti
db.q("DELETE FROM giochi_sfide WHERE uid1 IN (101, 102)")
def _sf(gioco, esito, u1=GM, u2=GM2):
    return db.q("""INSERT INTO giochi_sfide (gioco, modo, chat_id, uid1, team1, uid2, team2, seme, stato_gioco, fase, esito, punti1, punti2, finita)
                   VALUES (%s, 'attuale', -7, %s, 'team01', %s, 'team02', 'x', '{}', 'finita', %s, 2, 1, NOW()) RETURNING *""",
                (gioco, u1, u2, esito), one=True)
s1, s2, s3 = _sf("hol", "1"), _sf("hol", "pari"), _sf("player", "2")
ok(s2["numero"] == s1["numero"] + 1 and codici.di_sfida(s1).startswith("SH-") and codici.di_sfida(s3).startswith("SI-"),
   f"le sfide: la loro numerazione, per gioco ({codici.di_sfida(s1)}, {codici.di_sfida(s2)}, {codici.di_sfida(s3)})")
_s4 = _sf("hol", "2")
b = {x["team_id"]: x for x in sfide.bilancio("hol")}
ok((b["team01"]["v"], b["team01"]["n"], b["team01"]["p"], b["team01"]["punti"]) == (1, 1, 1, 4) and b["team02"]["punti"] == 4,
   f"sfide: 3 punti la vittoria, 1 il pari, 0 la sconfitta {b}")
_s5 = _sf("hol", "1")
ok(sfide.bilancio("hol")[0]["team_id"] == "team01" and sfide.bilancio("hol")[0]["punti"] == 7 and sfide.bilancio("hol")[1]["punti"] == 4,
   "in testa chi ha più punti")
db.q("DELETE FROM giochi_sfide WHERE uid1 IN (101, 102)")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE stato IN ('aperta', 'in_pausa')")

# ── v8.8.0 (Luca, 08/12): /admin_partite con l'aiuto, la ricerca di /roster e giocatore:; /stats_giochi; ospiti ──
for a_ in (["aiuto"], ["?"], ["giorni:3", "help"]):
    try:
        storico.leggi_filtri(a_); _e = ""
    except storico.Errore as err:
        _e = str(err)
    ok(_e.startswith("🗂️") and "giocatore:Maxey" in _e, f"/admin_partite {' '.join(a_)}: l'aiuto")
# v8.8.1 (Luca, 08/12): le negazioni
_sq0, _sq1 = config.squadre()[0], config.squadre()[1]
f = storico.leggi_filtri(["giorni:2", f"-{_sq0['nome']}", "-gioco:indovina", "-sfide", "-giocatore:Gioco", "Due"])
ok(f["no_squadre"] == [_sq0["id"]] and f["no_giochi"] == ["player"] and f["no_sfide"] and [g["nome"] for g in f["no_giocatori"]] == ["Gioco Due"]
   and not f["squadra"] and not f["giocatore"], "un «-» davanti esclude: squadra, gioco, sfide, giocatore (le parole dopo continuano)")
ok(storico.leggi_filtri(["!" + _sq1["nome"]])["no_squadre"] == [_sq1["id"]], "anche col «!»")
dn = storico.dati(storico.leggi_filtri(["giorni:2", f"-{_sq0['nome']}"]))
dt = storico.dati(storico.leggi_filtri(["giorni:2"]))
ok(dn["partite"] and len(dn["partite"]) < len(dt["partite"]) and not any(x["sotto"].startswith(_sq0["nome"] + " ·") for x in dn["partite"])
   and f"senza {_sq0['nome']}" in dn["sotto"], f"-{_sq0['nome']}: le sue partite (e sfide) non ci sono")
dg2 = storico.dati(storico.leggi_filtri(["giorni:2", "-giocatore:Gioco", "Uno"]))
ok(dg2["partite"] and not any(any("Gioco Uno" in c for r_ in v["righe"] for c in r_) for v in dg2["partite"]), "-giocatore: niente partite con lui")
ok(all(not x["id"].startswith("S") for x in storico.dati(storico.leggi_filtri(["giorni:2", "-sfide"]))["partite"]), "-sfide: solo le partite")
ok(all(x["id"].startswith("I-") or x["id"].startswith("SI-") for x in storico.dati(storico.leggi_filtri(["giorni:2", "-gioco:hol"]))["partite"]),
   "-gioco:hol: solo Indovina")
for a_, attesa in ((["sfide", "-sfide"], "non danno niente"), ([_sq0["nome"], "squadra:" + _sq1["nome"]], "Una squadra sola")):
    try:
        storico.leggi_filtri(a_); _e = ""
    except storico.Errore as err:
        _e = str(err)
    ok(attesa in _e, f"filtri che si contraddicono: {_e}")
ok(f"<code>-{_sq0['nome']}</code>" in storico.aiuto(), "l'aiuto: l'esempio con una squadra vera presa da teams.json, e le negazioni")
# v8.8.6 (Luca, 08/12: «⚠️ errore di rete httpx.ConnectError · bottone hol:r:584:giu», e poi «la partita è finita o è
# andata avanti?»): la rete che salta si riprova; un bottone di una card rimasta indietro la rimette a posto
from telegram.error import NetworkError, BadRequest
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE stato IN ('aperta', 'in_pausa')")
H._PROSSIMO.clear()
pr = nostra(hol.nuova(GM, "team01", "attuale", 8))
class Rete(Q):
    def __init__(s, data, uid, cadute):
        super().__init__(data, uid); s.cadute = cadute
    async def edit_message_media(s, media, reply_markup=None):
        if s.cadute:
            s.cadute -= 1
            raise NetworkError("httpx.ConnectError: ")
        s.media = (media, reply_markup)
q = Rete(f"hol:r:{pr['id']}:0:giu", GM, 2)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(q.media and q.cadute == 0 and hol.partita(pr["id"])["serie"] == 1, "la rete salta due volte: si riprova e la card si aggiorna")
pr2 = hol.partita(pr["id"])
q = Rete(f"hol:r:{pr['id']}:{pr2['passo']}:su", GM, 3)                    # e se salta sempre: la mossa è salvata, la card no
try:
    asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None))); _e = None
except NetworkError as err:
    _e = err
dopo = hol.partita(pr["id"])
ok(_e is not None and q.media is None and any("tocca di nuovo un bottone" in (t or "") for t, _a in q.risposte) and dopo["passo"] != pr2["passo"] or dopo["stato"] == "finita",
   "la rete non torna: la mossa è salvata, a chi gioca «tocca di nuovo un bottone», e l'errore agli admin")
q = Q(f"hol:r:{pr['id']}:{pr2['passo']}:giu", GM)                         # il bottone della card rimasta indietro
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
dopo2 = hol.partita(pr["id"])
ok(q.media and q.risposte and q.risposte[0][0].startswith("🔄") and dopo2["serie"] == dopo["serie"] and dopo2["passo"] == dopo["passo"],
   f"il bottone vecchio non risponde alla domanda dopo (che non si è vista): la card torna quella di adesso ({q.risposte[0][0]})")
if dopo2["stato"] == "aperta":
    ok(q.media[1].inline_keyboard[0][0].callback_data == f"hol:r:{pr['id']}:{dopo2['passo']}:su", "coi bottoni della domanda di adesso")
    db.q("UPDATE giochi_partite SET stato = 'finita', fase = 'fine' WHERE id = %s", (pr["id"],))
q = Q(f"hol:r:{pr['id']}:{dopo2['passo']}:su", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(q.media and "serie finita" in q.media[0].caption and q.media[1].inline_keyboard[0][0].callback_data == "hol:n:attuale"
   and q.risposte[0][0].startswith("🔄 La partita era già finita"), "partita già finita: la card mostra la fine, con 🔁 Rigioca e 📋 Recap")
db.q("UPDATE giochi_partite SET fase = 'avanti', stato = 'aperta' WHERE id = %s", (pr["id"],))       # rimasta a metà
q = Q(f"hol:r:{pr['id']}:{dopo2['passo']}:su", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(hol.partita(pr["id"])["fase"] == "domanda" and q.media and q.risposte[0][0].startswith("🔄"), "rimasta a metà tra risposta e domanda dopo: si sblocca")
q = Q(f"hol:r:{pr['id']}:0:su", GM2)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(q.media is None and q.risposte[0][1] is True, "il bottone di un altro: niente rinfresco, solo l'avviso")
class NonModificato(Q):
    async def edit_message_media(s, media, reply_markup=None):
        raise BadRequest("Message is not modified")
q = NonModificato(f"hol:r:{pr['id']}:0:su", GM)
asyncio.run(H.cb_hol(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=None)))
ok(q.risposte and q.risposte[0][0].startswith("🔄"), "«non modificato» non è un errore")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE id = %s", (pr["id"],))
H._PROSSIMO.clear()

# v8.8.1 (Luca, 08/12): a fine partita «📋 Recap»
_kbf = H.tastiera(hol.partita(ps["id"]), {"giusto": False})
ok(_kbf.inline_keyboard[1][0].callback_data == f"rec:p:{ps['id']}", "a fine partita il bottone 📋 Recap")
class _QR:
    def __init__(s, data, uid):
        s.data, s.from_user, s.risposte = data, types.SimpleNamespace(id=uid), []
        s.message = types.SimpleNamespace(chat_id=8, message_id=77)
    async def answer(s, t=None, show_alert=False): s.risposte.append((t, show_alert))
class _BR:
    def __init__(s): s.inviati = []
    async def send_photo(s, c, f, caption=None, reply_to_message_id=None): s.inviati.append(("foto", c, caption, reply_to_message_id))
    async def send_document(s, c, f, filename=None, caption=None, reply_to_message_id=None): s.inviati.append(("doc", c, caption))
def recap(data, uid, bot):
    q = _QR(data, uid)
    asyncio.run(H.cb_recap(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=bot)))
    return q
_b = _BR()
q = recap(f"rec:p:{ps['id']}", GM2, _b)
ok(q.risposte[0][1] is True and not _b.inviati, "il recap lo chiede chi ha giocato")
q = recap(f"rec:p:{ps['id']}", GM, _b)
ok(_b.inviati == [("foto", 8, f"📋 Recap · {codici.di_partita(ps)} · Higher or lower · Attuale", 77)], f"📋 Recap: l'immagine della partita, in risposta {_b.inviati}")
q = recap(f"rec:p:{ps['id']}", GM, _b)
ok(len(_b.inviati) == 1 and "già mandato" in q.risposte[0][0], "una volta sola per partita")
ok(H._kb_fine_player({"id": 5, "modo": "facile"}).inline_keyboard[1][0].callback_data == "rec:p:5"
   and H._kb_fine({"id": 6, "gioco": "hol", "modo": "attuale"}).inline_keyboard[1][0].callback_data == "rec:s:6"
   and H._kb_fine_sfida_player({"id": 7, "modo": "facile"}).inline_keyboard[1][0].callback_data == "rec:s:7",
   "il recap anche a fine Indovina e a fine sfida")
_per = storico.PER_PDF; storico.PER_PDF = 2              # v8.8.1 (Luca: «MA COME TROPPE»): tante partite, più PDF
_dd = storico.dati(storico.leggi_filtri(["giorni:2"]))
_pz = storico.pezzi(_dd)
ok(len(_dd["partite"]) > 2 and len(_pz) == (len(_dd["partite"]) + 1) // 2 and sum(len(x["partite"]) for x in _pz) == len(_dd["partite"])
   and _pz[0]["sotto"].endswith(f"parte 1 di {len(_pz)}"), f"{len(_dd['partite'])} partite: {len(_pz)} PDF, «parte 1 di {len(_pz)}»")
_o = admin_cmd(900, ["giorni:2"])
_docs = [x for x in _o if x[0] == "doc"]
ok(len(_docs) == len(_pz) and _docs[-1][1].endswith(f"_{len(_pz)}.pdf"), f"/admin_partite: arrivano tutti i PDF ({len(_docs)})")
storico.PER_PDF = _per
ok(storico.MASSIMO >= 10000 and storico.PER_PDF >= 1000, "niente più tetto a 300 partite")
_o = admin_cmd(900, ["aiuto"])
ok(_o and _o[0][0] == "testo" and "giorni:30" in _o[0][1], "/admin_partite aiuto: arriva il testo dell'aiuto")
_sq = config.squadre()[0]
f = storico.leggi_filtri(["giorni:2", _sq["nome"][:3].lower()])
ok(f["squadra"] == [_sq["id"]] and f["giorni"] == 2, f"la squadra con la ricerca di /roster: «{_sq['nome'][:3].lower()}» → {_sq['nome']}")
if _sq.get("gm_nome"):
    ok(storico.leggi_filtri([_sq["gm_nome"]])["squadra"] == [_sq["id"]], "anche col nome del GM")
f = storico.leggi_filtri(["giocatore:Gioco", "Uno", "giorni:2"])
ok(f["giocatore"] and f["giocatore"]["nome"] == "Gioco Uno" and f["giorni"] == 2 and not f["squadra"],
   "giocatore:Gioco Uno (le parole dopo continuano il nome)")
dg = storico.dati(storico.leggi_filtri(["giorni:2", "giocatore:Gioco", "Uno"]))
ok(dg["partite"] and all(any("Gioco Uno" in c for r_ in v["righe"] for c in r_) for v in dg["partite"]) and "con Gioco Uno" in dg["sotto"],
   f"solo le partite in cui è uscito Gioco Uno ({len(dg['partite'])})")
try:
    storico.leggi_filtri(["giocatore:Zzzyx"]); _e = ""
except storico.Errore as err:
    _e = str(err)
ok("Nessun giocatore NBA" in _e, "giocatore che non c'è: errore")
# /stats_giochi
import statistiche
db.q("UPDATE giochi_partite SET creata = NOW() - INTERVAL '10 minutes', finita = NOW() WHERE id = %s", (ps["id"],))
db.q("""UPDATE giochi_mosse SET quando = NOW() - INTERVAL '8 minutes' WHERE tipo = 'partita' AND ident = %s AND esito = 'pausa'""", (ps["id"],))
db.q("""UPDATE giochi_mosse SET quando = NOW() - INTERVAL '5 minutes' WHERE tipo = 'partita' AND ident = %s AND esito = 'ripresa'""", (ps["id"],))
_p = hol.partita(ps["id"])
_mm = db.q("SELECT * FROM giochi_mosse WHERE tipo = 'partita' AND ident = %s ORDER BY id", (ps["id"],), many=True)
# v8.8.7: gli intervalli tra le mosse, al massimo 2 minuti l'uno (giochi.tempo_max_mossa), senza le pause.
# Qui: 10' fa la partita, 8' fa la pausa (2' di gioco), 5' fa la ripresa (in pausa: niente), poi le mosse di adesso (5' fermo: 2')
ok(240 <= statistiche._durata_partita(_p, _mm) < 300,                       # + i secondi tra l'ultima mossa e la fine
   f"tempo di una partita: 2' prima della pausa, la pausa no, 5' fermo contano 2' ({statistiche._durata_partita(_p, _mm):.0f} s)")
import datetime as _dt
_t0 = _dt.datetime(2026, 12, 7, 22, 0, tzinfo=_dt.timezone.utc)
_m = lambda sec, esito=None: {"quando": _t0 + _dt.timedelta(seconds=sec), "esito": esito}
_ab = {"creata": _t0, "stato": "abbandonata", "finita": _t0 + _dt.timedelta(hours=10), "aggiornata": _t0 + _dt.timedelta(seconds=95)}
ok(statistiche._durata_partita(_ab, [_m(30), _m(65), _m(95)]) == 95,
   "Luca, 08/12: lasciata aperta la sera e chiusa la mattina con una partita nuova: conta fino all'ultima mossa, non 10 ore")
ok(statistiche._durata_partita(_ab, []) == 95, "anche senza l'archivio delle mosse (partite vecchie): fino all'ultima mossa")
_fi = dict(_ab, stato="finita", finita=_t0 + _dt.timedelta(seconds=3700))
ok(statistiche._durata_partita(_fi, [_m(30), _m(3600), _m(3700)]) == 30 + 120 + 100,
   "fermo un'ora su una domanda senza pausa: conta 2 minuti")
_ps = dict(_ab, stato="in_pausa", aggiornata=_t0 + _dt.timedelta(seconds=40))
ok(statistiche._durata_partita(_ps, [_m(30), _m(40, "pausa")]) == 40, "in pausa adesso: fino alla pausa")
_sc = dict(_ab, stato="abbandonata", aggiornata=_t0 + _dt.timedelta(seconds=40))
ok(statistiche._durata_partita(_sc, [_m(30), _m(40, "pausa")]) == 40, "pausa scaduta: fino alla pausa, non le 24 ore")
ok(statistiche.durata(42) == "42 s" and statistiche.durata(420) == "7 min" and statistiche.durata(3 * 3600 + 12 * 60) == "3 h 12 min", "il tempo scritto bene")
st = statistiche.dati(GM, "team01")
x = st["giochi"]["hol"]["modi"]["attuale"]
ok(x["partite"] >= 1 and x["record"] >= 1 and x["risposte"] >= 2 and 0 < x["giuste"] < x["risposte"] and st["tempo"] > 0,
   f"le statistiche di Alfa: partite, record, risposte giuste dall'archivio {x}")
_t = statistiche.testo(GM, "team01")
ok(_t.startswith("📊 <b>Statistiche giochi · Alfa</b>") and "Tempo giocato" in _t and "Higher or lower" in _t and "giuste" in _t,
   "il testo delle statistiche")
ok("Nessuna partita" in statistiche.testo(999999, "team04"), "chi non ha mai giocato")
class _MsgS(_Msg):
    async def reply_text(s, t, **k): s.out.append(("testo", t))
def stats_cmd(uid, args):
    m = _MsgS()
    asyncio.run(H.cmd_stats_giochi(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid)),
                                   types.SimpleNamespace(args=args)))
    return m.out
ok(stats_cmd(GM, [])[0][1].startswith("📊 <b>Statistiche giochi · Alfa"), "/stats_giochi: le proprie")
ok("Statistiche giochi · Alfa" in stats_cmd(GM2, ["alfa"])[0][1], "/stats_giochi alfa: quelle di un altro, con la ricerca di /roster")
ok("Nessuna squadra" in stats_cmd(GM2, ["zzzyyyxxx"])[0][1], "squadra che non c'è")
ok("stats_giochi" in comandi.comandi_pubblici(), "/stats_giochi è per tutti, anche nei gruppi")
# v8.9.0 (Luca, 08/12): i GM doppi della stessa squadra contano per persona
import persone
CO = 111                                          # il secondo GM di Alfa nella config delle prove
ok(persone.nome(GM2, "team02") == "Beta", "una squadra con un GM solo: il nome della squadra")
ok(persone.nome(GM, "team01") == "Alfa", "Alfa ha due GM ma ne gioca uno: «Alfa»")
db.q("INSERT INTO giochi_partite (gioco, modo, uid, team_id, stato, seme) VALUES ('hol', 'attuale', %s, 'team01', 'finita', 'x')", (CO,))
ok(persone.nome(CO, "team01") == "Alfa (GM 2)", f"giocano tutti e due, il secondo non ancora visto: «Alfa (GM 2)» ({persone.nome(CO, 'team01')})")
db.q("DELETE FROM giochi_partite WHERE uid = %s", (CO,))
persone.segna(GM, "Luca Rossi"); persone.segna(CO, "Marco Bianchi")
pco = hol.nuova(CO, "team01", "attuale", CO)
ok(persone.nome(GM, "team01") == "Alfa (Luca)" and persone.nome(CO, "team01") == "Alfa (Marco)", "«Squadra (Nome)» col nome Telegram")
persone.segna(CO, "Luca Bianchi")
ok(persone.nome(GM, "team01") == "Alfa (Luca Rossi)" and persone.nome(CO, "team01") == "Alfa (Luca Bianchi)", "stesso nome: nome e cognome")
persone.segna(CO, "Marco Bianchi")
ok(hol.chi(pco) == "Alfa (Marco)", "nella card si vede chi gioca")
hol._segna_record(CO, "team01", "attuale", 1)
_cl = H.testo_classifiche()
ok("Alfa (Marco)" in _cl and "Alfa (Luca)" in _cl, "nella classifica ognuno la sua riga")
_sf = sfide.apri("hol", "attuale", GM, "team01", -1001)
try:
    sfide.accetta(_sf["id"], CO, "team01"); _e = None
except sfide.Errore as err:
    _e = str(err)
ok(_e and "tua squadra" in _e, f"due GM della stessa squadra non si sfidano ({_e})")
sfide.ritira(_sf["id"], GM)
_o = stats_cmd(GM2, ["alfa"])
ok(len(_o) == 2 and "Alfa (Luca)" in _o[0][1] and "Alfa (Marco)" in _o[1][1], "/stats_giochi SQUADRA con due GM: uno per uno")
_o = stats_cmd(GM2, ["marco"])
ok(len(_o) == 1 and "Statistiche giochi · Alfa (Marco)" in _o[0][1] and "1 partite" in _o[0][1], f"/stats_giochi col nome di uno dei due: solo lui ({_o[0][1][:80]})")
_o = stats_cmd(CO, [])
ok(len(_o) == 1 and "Alfa (Marco)" in _o[0][1], "/stats_giochi senza niente: le proprie, non della squadra")
ok(statistiche.dati(GM, "team01")["partite"] > statistiche.dati(CO, "team01")["partite"] == 1, "le partite di ognuno")
db.q("DELETE FROM giochi_mosse WHERE uid = %s", (CO,)); db.q("DELETE FROM giochi_partite WHERE uid = %s", (CO,))
db.q("DELETE FROM giochi_record WHERE uid = %s", (CO,))
ok(persone.nome(GM, "team01") == "Alfa", "senza le partite del secondo: di nuovo «Alfa»")
# gli ospiti: stessa classifica, nome loro
import json as _json
from shared import solo_lega as _SL
_gp = _os.environ["GLOBALS_PATH"]
_g = _json.load(open(_gp))
_g["ospiti"] = [{"id": 555, "nome": "Marco Ospite"}, {"id": 556, "nome": "Solo Loucabot", "bot": ["loucabot"]}]
_json.dump(_g, open(_gp, "w")); _SL._cache.clear()
ok(config.squadra_del_gm(555) == {"id": "ospite:555", "nome": "Marco Ospite", "gm_nome": "Marco Ospite", "ospite": True, "gm_ids": [555]}
   and config.squadra_del_gm(556) is None and H.chi_gioca(555) == (True, "ospite:555"), "l'ospite gioca, con la sua «squadra» ospite:ID")
po = hol.nuova(555, "ospite:555", "attuale", 555)
ok(hol.chi(po) == "Marco Ospite" and config.nome("ospite:555") == "Marco Ospite", "nelle partite si vede il suo nome")
db.q("UPDATE giochi_partite SET serie = 99 WHERE id = %s", (po["id"],))
hol._segna_record(555, "ospite:555", "attuale", 99)
_cl = H.testo_classifica("hol") if hasattr(H, "testo_classifica") else None
rec = db.q("SELECT team_id FROM giochi_record WHERE gioco = 'hol' AND modo = 'attuale' ORDER BY record DESC LIMIT 1", one=True)
ok(rec and rec["team_id"] == "ospite:555", "nella stessa classifica dei GM")
ok("Statistiche giochi · Marco Ospite" in stats_cmd(GM, ["marco"])[0][1], "/stats_giochi di un ospite, cercato per nome")
ok(storico.leggi_filtri(["Marco", "Ospite"])["squadra"] == ["ospite:555"], "/admin_partite: anche gli ospiti")
_g.pop("ospiti"); _json.dump(_g, open(_gp, "w")); _SL._cache.clear()
ok(config.nome("ospite:555") == "Ospite" and config.squadra_del_gm(555) is None, "ospite tolto: non gioca più, le sue partite restano («Ospite»)")
db.q("DELETE FROM giochi_record WHERE uid = 555"); db.q("DELETE FROM giochi_mosse WHERE uid = 555"); db.q("DELETE FROM giochi_partite WHERE uid = 555")
# la cache dei giocatori: ricaricata quando arrivano tabellini nuovi, non quando cambia il giorno UTC
hol.svuota()
v1 = hol.versione_tabellini()
_pool = hol.giocatori("attuale")
ok(hol.giocatori("attuale") is _pool, "stessa versione dei tabellini: stesso elenco in memoria")
try:
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato, tabellino)
            VALUES ('prova_cache', '2026', 2, CURRENT_DATE, NOW(), 'AAA', 'BBB', 'STATUS_FINAL', NOW() + INTERVAL '1 day')""")
    _ins = True
except Exception:
    _ins = False
hol._VERSIONE["quando"] = -1e9                     # come se fossero passati i 5 minuti
v2 = hol.versione_tabellini()
ok(not _ins or (v2 != v1 and hol.giocatori("attuale") is not _pool), f"tabellini nuovi (loucabot alle 8:30): l'elenco si ricarica ({v1} → {v2})")
if _ins:
    db.q("DELETE FROM nba_partite WHERE espn_id = 'prova_cache'")
k_st = [k for k in hol._CACHE if k[0] == "picco"]
hol.giocatori("picco")
ok([k for k in hol._CACHE if k[0] == "picco"] == [("picco", config.stagione())], "storiche: una volta per stagione (non cambiano)")
hol.svuota()


class Bot:
    def __init__(s): s.foto = []
    async def send_photo(s, chat_id, photo, caption=None, reply_markup=None):
        s.foto.append((chat_id, reply_markup, caption)); return types.SimpleNamespace(message_id=77)


bot = Bot()
err = asyncio.run(H.inizia(bot, -5, 555, "attuale"))
ok(err and "GM" in err and not bot.foto, "chi non è GM non gioca")
err = asyncio.run(H.inizia(bot, -5, GM, "attuale"))
_pa = db.q("SELECT * FROM giochi_partite WHERE uid = %s AND stato = 'aperta'", (GM,), one=True)
ok(bot.foto and bot.foto[0][2] == "🎮 Gioca Alfa · serie 0", "la card nuova con la didascalia di chi gioca")
ok(err is None and bot.foto and bot.foto[0][0] == -5 and _pa["message_id"] == 77 and _pa["chat_id"] == -5, "una partita nuova: la card nella chat, il messaggio segnato")
pulizia()
