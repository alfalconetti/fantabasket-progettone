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
    db.q("DELETE FROM giochi_mosse WHERE uid IN (101, 102, 900) OR uid IS NULL"); db.q("DELETE FROM giochi_sfide WHERE uid1 IN (101, 102, 103, 900)"); db.q("DELETE FROM giochi_partite WHERE uid IN (101, 102, 900)"); db.q("DELETE FROM giochi_record WHERE uid IN (101, 102, 900)")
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
ok(hol.didascalia(es["p"], es) == "🎮 Alfa · serie finita a 1", "didascalia a partita finita")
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
ok({x.command for x in c["gm"]} == {"giochi", "hol", "indovina", "classifica_giochi", "guida"} and "dev_giochi_imposta" in {x.command for x in c["dev"]},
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
ok(q.risposte[0][1] is True and q.media is None, "in pausa i vecchi bottoni non rispondono")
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
ok(hol.partita(pz["id"])["stato"] == "aperta" and q.media[1].inline_keyboard[0][0].callback_data == f"hol:r:{pz['id']}:su"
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
