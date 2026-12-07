import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
# v8.2.0 (Luca, 06/12): Indovina il /player (giochi/player.py, player.typ, handlers.py); v8.3.0: più card per partita,
# 1 contro 1 al meglio di, tutto configurabile (impostazioni: config/giochi/giochi.json, a mano o dal bot). Giocatori «Gioco *»,
# atleti «gq*», squadra «GQA»; i tempi accorciati per le prove col Telegram finto.
import asyncio, json, tempfile, types
from datetime import datetime, timedelta, timezone
import config
import db
db.init_db()
from shared import lettura as L
L.usa(lambda sql, params=None, one=False, many=False: db.q(sql, params, one=one, many=many))
import impostazioni as IMP
from giochi import hol, player as PL
import handlers as H
import sfide
import comandi

ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
S = config.stagione()
GM, GM2, GM3, GRUPPO = 101, 102, 103, -700
H.COOLDOWN = 0
_os.environ.setdefault("GIOCHI_CONFIG_PATH", _os.path.join(tempfile.mkdtemp(), "giochi", "giochi.json"))
_JSON = _os.environ["GIOCHI_CONFIG_PATH"]


def pulizia():
    db.q("DELETE FROM giochi_mosse"); db.q("DELETE FROM giochi_partite WHERE uid IN (101, 102, 103, 900)"); db.q("DELETE FROM giochi_record WHERE uid IN (101, 102, 103, 900)")
    db.q("DELETE FROM giochi_sfide"); db.q("DELETE FROM giochi_impostazioni")
    db.q("DELETE FROM nba_tabellini WHERE atleta LIKE 'gq%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'gq%%'")
    db.q("DELETE FROM nba_atleti WHERE atleta LIKE 'gq%%'"); db.q("DELETE FROM giocatori WHERE nome_common LIKE 'Gioco %%'")
    if _os.path.exists(_JSON):
        _os.remove(_JSON)
    IMP.svuota(); hol.svuota(); PL.svuota()


pulizia()
ora = datetime.now(timezone.utc)
for i in range(10):
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'GQA', 'GQB', 'STATUS_FINAL')""", (f"gq_p{i}", S, (ora - timedelta(days=20 - i)).date(), ora - timedelta(days=20 - i)))
for nome, atl, fp in (("Gioco Uno", "gq1", 40), ("Gioco Due", "gq2", 30), ("Gioco Tre", "gq3", 30), ("Gioco Quattro", "gq4", 22)):
    db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id, data_nascita) VALUES (%s, %s, %s, %s, '2000-03-14')",
         (nome, nome, nome.lower(), atl))
    db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES (%s, %s, 'GQA')", (atl, nome))
    for i in range(10):
        db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, giocato, minuti, pts, fp, oreb, dreb, ast)
                VALUES (%s, %s, %s, 'GQA', TRUE, 30, 20, %s, 1, 4, 5)""", (f"gq_p{i}", atl, nome, fp))
ID = {r["nome_common"]: int(r["id"]) for r in db.q("SELECT id, nome_common FROM giocatori WHERE nome_common LIKE 'Gioco %%'", many=True)}
UNO, DUE, TRE, QUATTRO = ID["Gioco Uno"], ID["Gioco Due"], ID["Gioco Tre"], ID["Gioco Quattro"]

# ── le impostazioni: un posto solo, config/giochi/giochi.json (a mano o dal bot), se no il codice ──
ok(IMP.get("player.tentativi") == 3 and IMP.da_dove("player.tentativi") == "codice" and IMP.get("player.giocatori") == 3,
   "di partenza: 3 tentativi, 3 giocatori a partita")
_os.makedirs(_os.path.dirname(_JSON), exist_ok=True)
json.dump({"_commento": "prova", "player.tentativi": 4, "player.punti": [9] * 8, "sfide.secondi": "tanti", "chiave.strana": 1},
          open(_JSON, "w"))
IMP.svuota()
ok(IMP.get("player.tentativi") == 4 and IMP.da_dove("player.tentativi") == "json" and IMP.get("player.punti") == [9] * 8
   and IMP.get("sfide.secondi") == 60, "il file vince sul codice; un valore sbagliato scritto a mano si ignora")
IMP.imposta("player.tentativi", "2", 900)
f = json.load(open(_JSON))
ok(IMP.get("player.tentativi") == 2 and f["player.tentativi"] == 2 and f["_commento"] == "prova" and f["chiave.strana"] == 1
   and f["sfide.secondi"] == "tanti" and IMP.da_dove("player.tentativi") == "json",
   "/dev_giochi_imposta scrive nel file e tiene tutto il resto")
ok(IMP.imposta("player.tentativi", "default", 900) == 3 and "player.tentativi" not in json.load(open(_JSON)), "«default»: la chiave esce dal file")
json.dump({"player.giocatori": 5}, open(_JSON, "w")); IMP.svuota()
ok(IMP.get("player.giocatori") == 5, "una modifica a mano vale (entro 5 secondi)")
open(_JSON, "w").write("{ rotto")
IMP.svuota()
try:
    IMP.imposta("player.giocatori", "2", 900); _e = None
except IMP.Errore as err:
    _e = str(err)
ok(_e and "non lo sovrascrivo" in _e and open(_JSON).read() == "{ rotto" and IMP.get("player.giocatori") == 3,
   "file rotto: il bot non lo sovrascrive e si usano i valori di partenza")
_os.remove(_JSON)
db.q("INSERT INTO giochi_impostazioni (chiave, valore, da) VALUES ('player.tentativi', '5', 900), ('hol.visti', '7', 900)")
json.dump({"hol.visti": 9}, open(_JSON, "w"))
ok(IMP.migra_dal_database() == ["player.tentativi"] and json.load(open(_JSON)) == {"hol.visti": 9, "player.tentativi": 5}
   and not db.q("SELECT 1 FROM giochi_impostazioni", one=True), "all'avvio i valori nel database di prima passano nel file (quelli già nel file restano)")
_os.remove(_JSON); IMP.svuota()
for k, v in (("player.punti", "[1,-2,3]"), ("player.indizi_secondi", "[8,0]"), ("player.sequenza", '[["Tutto", ["min"]]]'),
             ("player.sequenza", '[["Uno", ["min", "pts"]], ["Due", ["min"]]]'), ("player.sfida.meglio_di", "2"),
             ("player.sfida.scelte", "[1,2]"), ("gruppo.cooldown", "-1"), ("sfide.lobby", "0"), ("player.giocatori", "0")):
    try:
        IMP.imposta(k, v, 900); _e = None
    except IMP.Errore as err:
        _e = str(err)
    ok(_e is not None, f"impostazioni: {k}={v} rifiutato ({_e})")
ok(IMP.imposta("player.sfida.scelte", "[5,1,3,3]", 900) == [1, 3, 5] and IMP.imposta("gruppo.cooldown", "0", 900) == 0,
   "le scelte in ordine e senza doppioni; cooldown 0 = nessun limite")
t = H.testo_impostazioni()
ok("📄 giochi.json" in t and "💻 codice" in t and all(k in t for k in IMP.DEFAULT) and _JSON in t, "/dev_giochi: tutte le chiavi, da dove arrivano, il file")
_os.remove(_JSON); IMP.svuota()

# ── i giocatori, i nomi ──
pool = PL.giocatori()
ok(UNO in pool and DUE in pool and pool[UNO]["atleta"] == "gq1", "i giocatori di Higher or lower attuale, con l'id dell'anagrafica")
ok([g["id"] for g in PL.riconosci("Gioco Uno")] == [UNO] and [g["id"] for g in PL.riconosci("uno gioco")] == [UNO]
   and [g["id"] for g in PL.riconosci("'Gioco Uno'")] == [UNO], "il nome, anche in un altro ordine o tra apici")
ok([g["id"] for g in PL.riconosci("Gioco Unoo")] == [UNO], "un errore di battitura nel nome intero")
ok(len(PL.riconosci("Gioco")) == 4, "una parola di più giocatori: tutti")
# v8.3.5: errori di battitura anche su una parola sola (stessa prima lettera, soglie per lunghezza: player.fuzzy)
ok([g["id"] for g in PL.riconosci("Quatro")] == [QUATTRO] and [g["id"] for g in PL.riconosci("Gioko Uno")] == [UNO]
   and [g["id"] for g in PL.riconosci("gioco quatttro")] == [QUATTRO], "un errore di battitura su una parola sola")
ok(PL.riconosci("Uni") == [] and PL.riconosci("Qtro") == [] and PL.riconosci("Zebra") == [],
   "parola corta o troppo diversa: niente")
# v8.3.7: più largo, basta una regola (suono, errori anche sul suono, somiglianza, inizio della parola)
ok([g["id"] for g in PL.riconosci("Kuattro")] == [QUATTRO] and PL.suono("Kuattro") == PL.suono("Quattro") == "cuatro",
   "il suono: k/q = c, doppie singole")
ok([g["id"] for g in PL.riconosci("Quatt")] == [QUATTRO] and [g["id"] for g in PL.riconosci("Gioco Quatt")] == [QUATTRO]
   and PL.riconosci("Quat") == [], "l'inizio della parola da 5 lettere (v8.3.8, Luca: 4 era rischioso)")
ok(PL.suono("Yokic") == PL.suono("Jokic") and PL.distanza("yokic", "jokic") == 0 and PL.distanza("dosummu", "dosunmu") is not None,
   "Yokic = Jokic, Dosummu ≈ Dosunmu")
IMP.imposta("player.fuzzy_inizio", "0", 900); IMP.imposta("player.fuzzy_suono", "false", 900)
ok(PL.riconosci("Quat") == [] and PL.distanza("kuat", "quat") is None and [g["id"] for g in PL.riconosci("Kuattro")] == [QUATTRO],
   "regole spente dal file (inizio e suono); gli errori contati restano")
IMP.imposta("player.fuzzy_suono", "true", 900)
ok(PL.distanza("kuat", "quat") == 0, "col suono: kuat = quat anche sotto le 5 lettere")
IMP.imposta("player.fuzzy_inizio", "default", 900); IMP.imposta("player.fuzzy_suono", "default", 900)
IMP.imposta("player.fuzzy", "[[5, 0]]", 900); IMP.imposta("player.fuzzy_somiglianza", "0", 900); IMP.imposta("player.fuzzy_suono", "false", 900)
ok(PL.riconosci("Quatro") == [] and [g["id"] for g in PL.riconosci("Quattro")] == [QUATTRO], "0 errori dal file: l'errore non passa più")
IMP.imposta("player.fuzzy_somiglianza", "default", 900); IMP.imposta("player.fuzzy_suono", "default", 900)
IMP.imposta("player.fuzzy", "default", 900)
# v8.3.6 (Luca, 07/12: «Dosomnu» e «Dosommu» non prendevano Dosunmu): errori contati, anche lettere scambiate
ok(PL.errori_battitura("dosomnu", "dosunmu") == 2 and PL.errori_battitura("dosommu", "dosunmu") == 2
   and PL.errori_battitura("embid", "embiid") == 1 and PL.errori_battitura("ab", "ba") == 1, "gli errori di battitura contati (scambi compresi)")
ok(PL.distanza("dosomnu", "dosunmu") is not None and PL.distanza("dosommu", "dosunmu") is not None
   and PL.distanza("antetokunpo", "antetokounmpo") is not None
   and PL.distanza("davvero", "davion") is None and PL.distanza("domani", "dosunmu") is None and PL.distanza("allora", "alvarado") is None,
   "errori e somiglianza sui nomi; le parole della chat no")
ok([g["id"] for g in PL.riconosci("Gioco Quatrot")] == [QUATTRO], "due errori su una parola di 7 lettere nel nome")
_t = H.testo_guida_player()
ok("30, 24, 18, 13, 9, 6, 3, 1 punti" in _t and "facile fantamedia 22+" in _t and "ogni 6-12 secondi" in _t
   and "minuti e punti; rimbalzi e assist" in _t
   and "3 tentativi" in _t and "inizio del nome da 5 lettere" in _t and "Yokic = Jokic" in _t, "/guida coi valori in vigore")
IMP.imposta("player.tentativi", "2", 900); IMP.imposta("player.soglia_facile", "21", 900)
_t = H.testo_guida_player()
ok("2 tentativi" in _t and "facile fantamedia 21+" in _t, "/guida segue il file")
IMP.imposta("player.tentativi", "default", 900); IMP.imposta("player.soglia_facile", "default", 900)
ok(PL.riconosci("ok") == [] and PL.riconosci("no") == [] and PL.riconosci("ma dai che ridere oggi ahah") == []
   and PL.riconosci("/hol") == [] and PL.riconosci("x" * 50) == [], "i messaggi della chat che non sono nomi non contano")

# ── i livelli (v8.3.0; v8.5.0 Luca 07/12: facile 22+, medio 17+, difficile 12+), impossibile tutti ──
ok(list(PL.MODI) == ["facile", "medio", "difficile", "impossibile"] and PL.etichetta_modo("facile") == "Facile · fantamedia 22+"
   and PL.etichetta_modo("impossibile") == "Impossibile · tutti", "quattro livelli")
ok({UNO, DUE, TRE, QUATTRO} <= set(PL.giocatori("facile")) and all(x["fm"] >= 22 for x in PL.giocatori("facile").values())
   and all(x["fm"] >= 17 for x in PL.giocatori("medio").values()) and len(PL.giocatori("impossibile")) >= len(PL.giocatori("difficile")) >= len(PL.giocatori("medio")) >= len(PL.giocatori("facile")),
   "i giocatori di ogni livello, per fantamedia")
IMP.imposta("player.soglia_facile", "25", 900)
ok(QUATTRO not in PL.giocatori("facile") and UNO in PL.giocatori("facile") and PL.etichetta_modo("facile") == "Facile · fantamedia 25+",
   "la soglia dal file: Gioco Quattro (22) esce dal facile a 25")
IMP.imposta("player.soglia_facile", "default", 900)
pm = PL.nuova(GM, "team01", 5, None, "medio")
ok(pm["modo"] == "medio" and all(g in PL.giocatori("medio") for g in pm["stato_gioco"]["giocatori"]) and "medio" in PL.didascalia(pm)
   and PL.carta(pm)["card"].endswith("MEDIO"), "una partita media: giocatori del medio, il livello nella card")
db.q("UPDATE giochi_partite SET stato = 'finita' WHERE id = %s", (pm["id"],))
try:
    PL.nuova(GM, "team01", 5, None, "boh"); _e = None
except PL.Errore as err:
    _e = str(err)
ok(_e and "Livello" in _e, "livello sconosciuto")

# ── la partita da solo, a più card ──
p = PL.nuova(GM, "team01", GRUPPO, [UNO, DUE, TRE])
d = PL.carta(p)
ok(d["svelati"] == ["min", "pts"] and d["nuovi"] == ["min", "pts"] and d["indizio"] == 1 and d["punti"] == 30 and d["tentativi"] == "⬜ ⬜ ⬜"
   and d["chi"] == "Alfa" and d["card"] == "1 / 3 · FACILE" and d["totale"] == 0 and "fine" not in d, "card 1 di 3, step 1 (minuti e punti): 30 punti, 3 tentativi")
ok(PL.immagine(d)[:4] == b"\x89PNG", "l'immagine della card coperta")
if _o := _os.environ.get("PLAYER_PNG"): open(_o, "wb").write(PL.immagine(d))
try:
    PL.nuova(GM2, "team02", GRUPPO); _e = None
except PL.Errore as err:
    _e = str(err)
ok(_e and "Alfa" in _e, f"nel gruppo una partita alla volta ({_e})")
ok(PL.nuova(GM2, "team02", 5)["stato"] == "aperta", "in privato sì")
p2 = PL.avanza(p["id"], 1)
ok(p2["passo"] == 2 and PL.avanza(p["id"], 1) is None and PL.carta(p2)["punti"] == 24 and PL.carta(p2)["nuovi"] == ["reb", "ast"]
   and PL.carta(p2)["svelati"] == ["min", "pts", "reb", "ast"], "lo step dopo, una volta sola: due campi nuovi")
ok(PL.prova(p["id"], GM, "ciao a tutti") is None and PL.prova(p["id"], GM2, "Gioco Uno") is None, "chat e messaggi degli altri: niente")
r = PL.prova(p["id"], GM, "Gioco")
ok(r and r["ambiguo"] and PL.partita(p["id"])["errori"] == 0, "più giocatori: lo si dice, il tentativo non conta")
r = PL.prova(p["id"], GM, "Gioco Due")
ok(not r["giusto"] and r["p"]["errori"] == 1 and PL.tentativi_txt(r["p"]) == "❌ ⬜ ⬜" and not r["fine_card"], "nome sbagliato: un tentativo")
ok(PL.prova(p["id"], GM, "gioco due").get("gia") and PL.partita(p["id"])["errori"] == 1, "lo stesso nome sbagliato due volte non conta")
r = PL.prova(p["id"], GM, "Gioco Uno")
q = r["p"]
ok(r["giusto"] and r["punti"] == 24 and q["stato"] == "aperta" and q["fase"] == "pausa" and q["serie"] == 24
   and q["stato_gioco"]["punti"] == [24] and q["stato_gioco"]["esiti"] == ["giusto"], "card 1 giusta al 2° indizio: 24, poi la pausa")
dq = PL.carta(q)
ok(dq["fine"]["testo"] == "✅ Era Gioco Uno · +24 punti al 2° indizio" and dq["card"] == "1 / 3 · FACILE" and dq["totale"] == 24
   and PL.tentativi_txt(q) == "❌ ✅ ⬜" and "tra poco il giocatore 2 di 3" in PL.didascalia(q), "la card 1 finita: la soluzione")
ok(PL.prova(p["id"], GM, "Gioco Due") is None and PL.prossima_card(p["id"])["a"] == str(DUE), "in pausa i nomi non contano; poi la card 2")
q = PL.partita(p["id"])
ok(q["passo"] == 1 and q["errori"] == 0 and q["visti"] == [] and q["message_id"] is None and PL.carta(q)["card"] == "2 / 3 · FACILE"
   and PL.carta(q)["totale"] == 24, "card 2: si riparte dal primo indizio, tentativi nuovi, messaggio nuovo")
for n in ("Gioco Uno", "Gioco Tre", "Gioco Quattro"):
    r = PL.prova(p["id"], GM, n)
ok(r["fine_card"] and r["p"]["fase"] == "pausa" and r["p"]["stato_gioco"]["esiti"] == ["giusto", "tentativi"]
   and PL.fine_card_txt(r["p"])["testo"] == "❌ Tentativi finiti · era Gioco Due", "card 2: tre errori, 0 punti, si va avanti")
PL.prossima_card(p["id"])
q = PL.passo_card(p["id"], GM)
ok(q["stato"] == "finita" and q["fase"] == "fine" and q["serie"] == 24 and q["stato_gioco"]["esiti"] == ["giusto", "tentativi", "passo"]
   and PL.record(GM) == 24 and "24 + 0 + 0 = 24 punti" in PL.didascalia(q), "card 3: passo; la partita finisce, 24 + 0 + 0, record")
ok(PL.fine_card_txt(q)["testo"] == "🏳️ Passo · era Gioco Tre", "la fascia del passo")
# tempo finito
p = PL.nuova(GM, "team01", GRUPPO, [UNO])
for k in range(1, 8):
    PL.avanza(p["id"], k)
q = PL.partita(p["id"])
_dq = PL.carta(q)
ok(q["passo"] == 8 and _dq["nuovi"] == ["fanta"] and sorted(_dq["svelati"]) == sorted(IMP.CAMPI) and _dq["punti"] == 1,
   "ultimo step: la squadra del fantabasket, 1 punto, tutti i campi scoperti")
q = PL.avanza(p["id"], 8)
ok(q["stato"] == "finita" and q["stato_gioco"]["esiti"] == ["tempo"] and "Tempo finito" in PL.fine_card_txt(q)["testo"], "dopo l'ultimo: tempo finito")
ok([c for c, _n in PL.sequenza()] == [["min", "pts"], ["reb", "ast"], ["resto"], ["storico", "u5", "ultime"], ["fm", "mp"],
                                      ["eta", "contratto"], ["nba"], ["fanta"]]
   and IMP.get("player.punti") == [30, 24, 18, 13, 9, 6, 3, 1] and IMP.get("player.indizi_secondi") == [6, 6, 8, 12, 10, 10, 10, 10],
   "v8.5.0: gli 8 step, i punti e il ritmo decisi (Luca 07/12)")
# v8.5.0: la sequenza dal file; punti e secondi della lunghezza sbagliata non rompono
IMP.imposta("player.sequenza", '[["Tutto il resto", ["min","pts","reb","ast","resto","storico","u5","ultime","fm","mp","eta","contratto"]], '
                               '["Le squadre", ["nba","fanta"]]]', 900)
ok(PL.n_step() == 2 and PL.punti(2) == 24 and PL.secondi(0) == 6 and PL.nome_step(2) == "Le squadre",
   "sequenza a 2 step: punti e secondi della lunghezza sbagliata, si prende quello che c'è")
IMP.imposta("player.punti", "[5,1]", 900)
ok(PL.punti(1) == 5 and PL.punti(2) == 1, "e coi punti giusti per 2 step")
IMP.imposta("player.sequenza", "default", 900); IMP.imposta("player.punti", "default", 900)
ok(PL.n_step() == 8 and PL.punti(1) == 30, "tornati di partenza")
c = PL.classifica()
ok(c and c[0]["team_id"] == "team01" and c[0]["record"] == 24 and c[0]["totale"] == 24 and PL.classifica("medio") == [],
   "classifica per livello: record e totale")
t = H.testo_classifiche()
ok("🕵️ <b>Indovina il /player</b>" in t and "Alfa · <b>24</b> · totale 24" in t and t.count("1 contro 1") == 2
   and "<i>Facile · fantamedia 22+</i>" in t and "<i>Impossibile · tutti</i>" in t, "/classifica_giochi: il gioco nuovo, i livelli, le sfide")
t, kb = H.scheda("player", GM, True)
ok(kb.inline_keyboard[0][0].callback_data == "player:n:facile" and kb.inline_keyboard[0][1].callback_data == "qf:s:player:facile"
   and [r[0].callback_data for r in kb.inline_keyboard[:4]] == [f"player:n:{m}" for m in PL.MODI] and kb.inline_keyboard[0][0].text == "Facile · fantamedia 22+",
   "scheda nel gruppo: i quattro livelli, ⚔️ 1 contro 1 per livello")
ok("indovina" in {x.command for x in comandi.liste_comandi()["gm"]}, "il comando /indovina")
# impostazioni che cambiano il gioco
IMP.imposta("player.giocatori", "2", 900); IMP.imposta("player.tentativi", "1", 900); IMP.imposta("player.punti", "[50,1,1,1,1,1,1,1]", 900)
p = PL.nuova(GM, "team01", GRUPPO)
r = PL.prova(p["id"], GM, "Gioco Uno" if p["a"] != str(UNO) else "Gioco Due")
ok(len(p["stato_gioco"]["giocatori"]) == 2 and r["fine_card"] and PL.carta(PL.partita(p["id"]))["card"] == "1 / 2 · FACILE", "dal bot: 2 giocatori, 1 tentativo")
PL.prossima_card(p["id"])
q = PL.partita(p["id"])
r = PL.prova(p["id"], GM, PL.scheda(int(q["a"]))["nome"])
ok(r["punti"] == 50 and r["p"]["serie"] == 50 and r["p"]["stato"] == "finita", "dal bot: i punti")
_os.path.exists(_JSON) and _os.remove(_JSON); IMP.svuota()


# ── col Telegram finto ──
class Bot:
    def __init__(s): s.log, s.n = [], 300
    async def send_photo(s, chat_id, photo, caption=None, reply_markup=None):
        s.n += 1; s.log.append(("foto", chat_id, caption, reply_markup, s.n)); return types.SimpleNamespace(message_id=s.n)
    async def send_message(s, chat_id, text, parse_mode=None, reply_markup=None):
        s.n += 1; s.log.append(("msg", chat_id, text, reply_markup, s.n)); return types.SimpleNamespace(message_id=s.n)
    async def edit_message_media(s, chat_id, message_id, media, reply_markup=None):
        s.log.append(("media", message_id, media.caption, reply_markup))
    async def edit_message_text(s, text, chat_id=None, message_id=None, parse_mode=None, reply_markup=None):
        s.log.append(("testo", message_id, text, reply_markup))


class Msg:
    def __init__(s, testo, chat, uid):
        s.text, s.chat_id, s.risposte, s.uid = testo, chat, [], uid
    async def reply_text(s, t, **k): s.risposte.append(t)


class Q:
    def __init__(s, data, uid, chat=GRUPPO):
        s.data, s.from_user, s.risposte, s.testi = data, types.SimpleNamespace(id=uid), [], []
        s.message = types.SimpleNamespace(chat_id=chat, chat=types.SimpleNamespace(type="supergroup", id=chat), photo=None)
    async def answer(s, t=None, show_alert=False): s.risposte.append((t, show_alert))
    async def edit_message_text(s, t, parse_mode=None, reply_markup=None): s.testi.append((t, reply_markup))


bot = Bot()
ctx = types.SimpleNamespace(bot=bot)
MSG = []                                           # i messaggi scritti, con le risposte del bot


def scrivi(testo, uid, chat=GRUPPO):
    m = Msg(testo, chat, uid)
    MSG.append(m)
    return H.msg_player(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid)), ctx)
premi = lambda data, uid, cb, chat=GRUPPO: (lambda q: (cb(types.SimpleNamespace(callback_query=q), ctx), q))(Q(data, uid, chat))


async def tocca(data, uid, cb, chat=GRUPPO):
    q = Q(data, uid, chat)
    await cb(types.SimpleNamespace(callback_query=q), ctx)
    return q


async def aspetta(cond, secondi=10.0):
    for _ in range(int(secondi * 20)):
        if cond():
            return True
        await asyncio.sleep(0.05)
    return False


async def flusso():
    PL.SECONDI_PROVA, PL.PAUSA_PROVA = 0.3, 0.5
    db.q("UPDATE giochi_partite SET stato = 'finita' WHERE uid IN (101, 102) AND stato = 'aperta'")
    err = await H.inizia_player(bot, GRUPPO, 555)
    ok(err and "GM" in err, "chi non è GM non gioca")
    IMP.imposta("player.giocatori", "2", 900)
    err = await H.inizia_player(bot, GRUPPO, GM)
    pid = H._APERTE.get((GRUPPO, GM), (None, None))[1]
    ok(err is None and pid and bot.log[-1][0] == "foto" and "Gioca Alfa · facile · giocatore 1 di 2" in bot.log[-1][2]
       and bot.log[-1][3].inline_keyboard[0][0].callback_data == f"player:x:{pid}", "la partita nel gruppo: card 1 di 2, «Passo»")
    db.q("UPDATE giochi_partite SET a = %s, stato_gioco = %s WHERE id = %s", (str(UNO), json.dumps({"giocatori": [UNO, DUE], "punti": [], "esiti": []}), pid))
    err = await H.inizia_player(bot, GRUPPO, GM2)
    ok(err and "Alfa" in err, "un altro GM nel gruppo: aspetta")
    ok(await aspetta(lambda: PL.partita(pid)["passo"] >= 3), "gli indizi escono da soli")
    ok(any(x[0] == "media" and "indizio 2" in (x[2] or "") for x in bot.log), "la card si aggiorna a ogni indizio")
    await scrivi("ma che dici", GM2)
    await scrivi("Gioco Due", GM)
    ok(PL.partita(pid)["errori"] == 1, "il nome sbagliato scritto in chat è un tentativo")
    ok(MSG[-2].risposte == [] and MSG[-1].risposte == ["❌ Gioco Due: no · 2 tentativi rimasti"],
       "v8.3.2: il bot risponde al tentativo (i messaggi degli altri no)")
    await scrivi("gioco due", GM)
    ok(MSG[-1].risposte == ["↩️ Gioco Due l'hai già provato (non conta)"] and PL.partita(pid)["errori"] == 1, "già provato: lo dice, non conta")
    await scrivi("Gioco Uno", GM)
    p = PL.partita(pid)
    ok(MSG[-1].risposte == [f"✅ Gioco Uno! +{p['serie']} punti"], "giusto: lo dice coi punti")
    ok(p["stato_gioco"]["esiti"] == ["giusto"] and p["serie"] > 0, f"il nome giusto: card 1 indovinata ({p['serie']} punti)")
    foto = sum(1 for x in bot.log if x[0] == "foto")
    ok(await aspetta(lambda: sum(1 for x in bot.log if x[0] == "foto") == foto + 1), "dopo la pausa la card 2: un messaggio nuovo")
    p = PL.partita(pid)
    ok(p["a"] == str(DUE) and p["message_id"] == bot.log[-1][4] and "giocatore 2 di 2" in bot.log[-1][2], "la card 2 è un altro giocatore")
    await scrivi("Gioco Due", GM)
    ok(await aspetta(lambda: PL.partita(pid)["stato"] == "finita") and (GRUPPO, GM) not in H._APERTE, "card 2 indovinata: partita finita")
    _m = db.q("SELECT card, risposta, testo, giusto, esito FROM giochi_mosse WHERE gioco = 'player' AND tipo = 'partita' AND ident = %s ORDER BY id", (pid,), many=True)
    ok([(x["card"], x["risposta"], x["giusto"], x["esito"]) for x in _m][:3] == [(1, "Gioco Due", False, None), (1, "Gioco Uno", True, None), (1, None, True, "giusto")]
       and _m[-1]["esito"] == "giusto" and _m[-1]["card"] == 2 and _m[0]["testo"] == "Gioco Due",
       "v8.3.7: l'archivio delle mosse (tentativi col testo scritto, esito di ogni card; i doppioni no)")
    ok(await aspetta(lambda: any(x[0] == "media" and "Partita finita" in (x[2] or "") for x in bot.log)), "la card finale con la somma")
    fin = [x for x in bot.log if x[0] == "media" and "Partita finita" in (x[2] or "")][-1]
    ok(fin[3] is None, "l'ultima card senza bottoni")
    ok(await aspetta(lambda: any(x[0] == "msg" and x[2].startswith("🏁 Alfa · Indovina il /player, facile:") for x in bot.log)),
       "v8.3.3: il messaggio conclusivo in fondo alla chat")
    _fm = [x for x in bot.log if x[0] == "msg" and x[2].startswith("🏁 Alfa")]
    ok(len(_fm) == 1 and _fm[0][3].inline_keyboard[0][0].callback_data == "player:n:facile" and "punti" in _fm[0][2],
       "una volta sola, coi punti e «Rigioca» dello stesso livello")
    # tempo finito su tutte le card
    IMP.imposta("player.giocatori", "1", 900)
    await H.inizia_player(bot, GRUPPO, GM)
    pid2 = H._APERTE[(GRUPPO, GM)][1]
    _fin = await aspetta(lambda: PL.partita(pid2)["stato"] == "finita" and (GRUPPO, GM) not in H._APERTE, 15)
    _p2 = PL.partita(pid2)
    ok(_fin and _p2["stato_gioco"]["esiti"] == ["tempo"] and (GRUPPO, GM) not in H._APERTE,
       f"nessuno l'indovina: dopo l'ultimo indizio, tempo finito ({_p2['stato']}, {_p2['fase']}, {_p2['stato_gioco']}, {H._APERTE.get((GRUPPO, GM))})")
    await H.inizia_player(bot, GRUPPO, GM2)
    pid3 = H._APERTE[(GRUPPO, GM2)][1]
    q = await tocca(f"player:x:{pid3}", GM, H.cb_player)
    ok(q.risposte[0][1] and PL.partita(pid3)["stato"] == "aperta", "passo: solo chi gioca")
    q = await tocca(f"player:x:{pid3}", GM2, H.cb_player)
    ok(PL.partita(pid3)["stato"] == "finita" and (GRUPPO, GM2) not in H._APERTE, "chi gioca passa (era l'ultima card)")
    _os.path.exists(_JSON) and _os.remove(_JSON); IMP.svuota()

    # ── 1 contro 1 ──
    sfide.LOBBY = 600
    PL.PAUSA_PROVA = 1.0
    q = await tocca("qf:s:player:facile", GM, H.cb_menu)
    s = db.q("SELECT * FROM giochi_sfide WHERE uid1 = %s AND gioco = 'player'", (GM,), one=True)
    ok(s and s["fase"] == "attesa" and s["stato_gioco"]["meglio_di"] == 3 and bot.log[-1][0] == "msg" and "al meglio di 3" in bot.log[-1][2],
       "la sfida aperta, al meglio di 3")
    kb = bot.log[-1][3].inline_keyboard
    ok([b.callback_data for b in kb[0][1:]] == [f"sp:m:{s['id']}:{n}" for n in (1, 3, 5)] and "• 3 •" in [b.text for b in kb[0]],
       "chi la lancia sceglie: 1, 3, 5")
    sid = s["id"]
    q = await tocca(f"sp:m:{sid}:5", GM2, H.cb_sfida_player)
    ok(q.risposte[0][1] and PL.sfida(sid)["stato_gioco"]["meglio_di"] == 3, "la scelta è solo di chi la lancia")
    q = await tocca(f"sp:m:{sid}:5", GM, H.cb_sfida_player)
    ok(PL.sfida(sid)["stato_gioco"]["meglio_di"] == 5 and "al meglio di 5" in q.testi[0][0], "al meglio di 5")
    await tocca(f"sp:m:{sid}:3", GM, H.cb_sfida_player)
    err = await H.inizia_player(bot, GRUPPO, GM3)
    ok(err and "sfida" in err, "con una sfida nel gruppo non si gioca da soli")
    q = await tocca(f"sp:ok:{sid}", GM2, H.cb_sfida_player)
    s = PL.sfida(sid)
    ok(s["fase"] == "domanda" and s["round"] == 1 and bot.log[-1][0] == "foto" and "Alfa 0 – 0 Beta" in bot.log[-1][2]
       and s["card_id"] == bot.log[-1][4] and H._APERTE.get((GRUPPO, GM)) == ("s", sid) and H._APERTE.get((GRUPPO, GM2)) == ("s", sid),
       "accettata: la card 1 nel gruppo, tutti e due leggono")
    d = PL.carta_sfida(s)
    ok(d["sfida"]["punteggio"] == "Alfa 0 – 0 Beta" and d["sfida"]["meglio_di"] == "FACILE · AL MEGLIO DI 3" and d["sfida"]["card"] == "GIOCATORE 1"
       and PL.immagine(d)[:4] == b"\x89PNG", "la card della sfida")
    def gid(): return int(PL.sfida(sid)["stato_gioco"]["gid"])
    def nome_giusto(): return PL.scheda(gid())["nome"]
    def nome_sbagliato(): return next(PL.scheda(g)["nome"] for g in (UNO, DUE, TRE, QUATTRO) if g != gid())
    await scrivi(nome_sbagliato(), GM)
    _st = PL.sfida(sid)["stato_gioco"]
    ok(_st["errori"] == {"1": 1, "2": 0}, "un errore di Alfa")
    ok(MSG[-1].risposte == [f"❌ {MSG[-1].text}: no · 2 tentativi rimasti"], "sfida: il bot risponde al tentativo sbagliato")
    # v8.3.0: un indizio che esce mentre arriva un tentativo non lo cancella (prima riscriveva tutto lo stato)
    _s0 = PL.sfida(sid)
    db.q("UPDATE giochi_sfide SET stato_gioco = jsonb_set(stato_gioco, '{errori,2}', '\"1\"') WHERE id = %s", (sid,))
    PL.sfida_avanza(sid, int(_s0["round"]), int(_s0["stato_gioco"]["passo"]))
    _st = PL.sfida(sid)["stato_gioco"]
    ok(int(_st["errori"]["2"]) == 1 and _st["passo"] == _s0["stato_gioco"]["passo"] + 1, "l'indizio nuovo tiene i tentativi arrivati nel frattempo")
    db.q("UPDATE giochi_sfide SET stato_gioco = jsonb_set(stato_gioco, '{errori,2}', '0') WHERE id = %s", (sid,))
    await scrivi(nome_giusto(), GM2)
    ok(MSG[-1].risposte == [f"✅ {MSG[-1].text}! La card è di Beta"], "sfida: giusto, di chi è la card")
    s = PL.sfida(sid)
    ok((s["punti1"], s["punti2"]) == (0, 1) and s["stato_gioco"]["esiti"][:1] == ["2"], "Beta lo indovina per primo: 0-1")
    ok(await aspetta(lambda: any(x[0] == "media" and "Alfa 0 – 1 Beta" in (x[2] or "") for x in bot.log)), "la card dice chi l'ha indovinato")
    ok(await aspetta(lambda: PL.sfida(sid)["round"] == 2), "dopo la pausa il giocatore 2")
    ok(gid() not in PL.sfida(sid)["stato_gioco"]["visti"][:1], "un altro giocatore")
    # nessuno: card nulla
    sbagliati = [PL.scheda(g)["nome"] for g in (UNO, DUE, TRE, QUATTRO) if g != gid()]
    for n in sbagliati:
        await scrivi(n, GM)
    s = PL.sfida(sid)
    ok(s["stato_gioco"]["errori"]["1"] == 3, "Alfa finisce i tentativi")
    ok(PL.sfida_prova(sid, GM, nome_giusto()) is None, "finiti i tentativi non si risponde più")
    for n in sbagliati:
        await scrivi(n, GM2)
    s = PL.sfida(sid)
    ok(s["stato_gioco"]["esiti"] == ["2", "nessuno"] and (s["punti1"], s["punti2"]) == (0, 1),
       "tutti e due senza tentativi: la card non conta")
    ok(await aspetta(lambda: PL.sfida(sid)["round"] == 3), "si gioca un giocatore in più")
    ok(await aspetta(lambda: PL.sfida(sid)["round"] == 4, 15) and PL.sfida(sid)["stato_gioco"]["esiti"][2] == "nessuno",
       "nessuno risponde: tempo finito, non conta")
    await scrivi(nome_giusto(), GM)
    ok(await aspetta(lambda: PL.sfida(sid)["round"] == 5) and (PL.sfida(sid)["punti1"], PL.sfida(sid)["punti2"]) == (1, 1), "1-1")
    await scrivi(nome_giusto(), GM)
    s = PL.sfida(sid)
    ok(s["fase"] == "finita" and s["esito"] == "1" and (s["punti1"], s["punti2"]) == (2, 1) and (GRUPPO, GM) not in H._APERTE,
       "Alfa arriva a 2: vince al meglio di 3")
    ok(await aspetta(lambda: any(x[0] == "media" and "Vince Alfa" in (x[2] or "") for x in bot.log)), "la card finale: vince Alfa " + str([x[2] for x in bot.log if x[0] in ("media", "foto")][-3:]))
    ok(PL.carta_sfida(s)["sfida"]["verdetto"] == "🏆 Vince Alfa · 2 a 1", "il verdetto nella card")
    ok(await aspetta(lambda: any(x[0] == "msg" and x[2] == f"🏆 Alfa vince la sfida a Indovina il /player (facile, al meglio di 3): 2–1 contro Beta · sfida SI-{s['numero']}"
                                 and x[3].inline_keyboard[0][0].callback_data == "qf:s:player:facile" for x in bot.log)),
       "v8.3.3: il messaggio conclusivo della sfida, con la rivincita")
    b = {r["team_id"]: (r["v"], r["p"], r["n"]) for r in sfide.bilancio("player")}
    ok(b == {"team01": (1, 0, 0), "team02": (0, 1, 0)}, "vinte-perse in classifica")
    # resa
    await tocca("qf:s:player:facile", GM2, H.cb_menu)
    sid2 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM2,), one=True)["id"]
    await tocca(f"sp:m:{sid2}:1", GM2, H.cb_sfida_player)
    await tocca(f"sp:ok:{sid2}", GM3, H.cb_sfida_player)
    q = await tocca(f"sp:x:{sid2}", GM, H.cb_sfida_player)
    ok(q.risposte[0][1] and PL.sfida(sid2)["fase"] == "domanda", "arrendersi: solo chi gioca")
    await tocca(f"sp:x:{sid2}", GM3, H.cb_sfida_player)
    s = PL.sfida(sid2)
    ok(s["fase"] == "finita" and s["esito"] == "1" and "si arrende" in PL.carta_sfida(s)["fine"]["testo"], "chi si arrende perde")
    ok(await aspetta(lambda: any(x[0] == "msg" and x[2].startswith("🏳️ Gamma si è arreso: vince Beta") for x in bot.log)),
       "il messaggio conclusivo della resa")
    # riavvio
    for t in list(H._TASK):
        t.cancel()
    PL.SECONDI_PROVA = None
    await tocca("qf:s:player:facile", GM, H.cb_menu)
    sid3 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM,), one=True)["id"]
    await tocca(f"sp:ok:{sid3}", GM2, H.cb_sfida_player)
    for t in list(H._TASK):
        t.cancel()
    db.q("UPDATE giochi_sfide SET battito = NOW() - INTERVAL '30 seconds', scadenza = NOW() - INTERVAL '24 seconds' WHERE id = %s", (sid3,))
    p = PL.nuova(GM3, "team03", 77, [UNO, DUE])
    PL.segna_messaggio(p["id"], 999)
    db.q("UPDATE giochi_partite SET battito = NOW() - INTERVAL '30 seconds', scadenza = NOW() - INTERVAL '24 seconds' WHERE id = %s", (p["id"],))
    H._APERTE.clear()
    await H.riprendi_player(bot)
    r = (PL.partita(p["id"])["scadenza"] - datetime.now(timezone.utc)).total_seconds()
    r2 = (PL.sfida(sid3)["scadenza"] - datetime.now(timezone.utc)).total_seconds()
    ok(H._APERTE.get((77, GM3)) == ("p", p["id"]) and 5 <= r <= 7, f"al riavvio la partita riprende col tempo che mancava ({r:.0f} s)")
    ok(H._APERTE.get((GRUPPO, GM)) == ("s", sid3) and 5 <= r2 <= 7, f"e la sfida ({r2:.0f} s)")
    for t in list(H._TASK):
        t.cancel()

asyncio.run(flusso())
# v8.6.0 (Luca, 07/12: «Ammazzafi» preso per Maxey): gli errori ammessi dalla parola più corta
ok(PL.distanza("ammazzafi", "maxey") is None and PL.distanza("dosommu", "dosunmu") is not None and PL.distanza("barns", "barnes") is not None,
   "fuzzy: una parola lunga non arriva a un cognome corto con tre errori; «dosommu», «barns» sì")
import storico, codici
_pp = db.q("SELECT * FROM giochi_partite WHERE gioco = 'player' AND id IN (SELECT ident FROM giochi_mosse WHERE tipo = 'partita' AND risposta IS NOT NULL) ORDER BY id LIMIT 1", one=True)
_d = storico.dati(storico.leggi_filtri([codici.di_partita(_pp)]))
_r = _d["partite"][0]["righe"]
ok(_d["partite"][0]["titolo"].startswith("Indovina il /player") and any(x[3].startswith("«") and "→ Gioco" in x[3] for x in _r)
   and codici.di_partita(_pp).startswith("I-"), f"lo storico di Indovina: card, tentativi scritti e riconosciuti {_r[:3]}")
_ss = db.q("SELECT * FROM giochi_sfide WHERE gioco = 'player' AND id IN (SELECT ident FROM giochi_mosse WHERE tipo = 'sfida') ORDER BY id LIMIT 1", one=True)
if _ss:
    _d = storico.dati(storico.leggi_filtri([codici.di_sfida(_ss)]))
    ok(_d["partite"][0]["titolo"].startswith("1 contro 1 · Indovina") and _d["partite"][0]["righe"], f"lo storico di una sfida di Indovina {_d['partite'][0]['righe'][:2]}")
    ok(storico.crea(_d)[:4] == b"\x89PNG", "e la sua immagine")
ok(" · partita I-" in PL.testo_fine({**_pp, "stato_gioco": {"punti": [5]}, "serie": 5}), "il messaggio finale con l'ID")
pulizia()
