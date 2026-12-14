import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.24.0 (dal mutation testing di calcolo.py, Luca 12/12): le regole del calcolo una per una, col database finto
(niente tabelle): esito (scarto esatto, supplementari che si fermano appena c'è lo scarto, pari e piccolo vantaggio
di casa dopo l'ultimo → trasferta, panchina corta = 0), FADD (il primo panchinaro dello stesso ruolo, la panchina
scala, il titolare messo anche in panchina non entra, senza id niente FADD, avvisi), _fadd_possibile (non a zero,
senza squadra, partite da giocare, solo i giorni giocati, a media tutta la giornata, deciso da un admin, snapshot
mancanti passati o di oggi, tutti i giorni indisponibile) e punteggio_giocatori (media di più partite, squadra a
media o rinviata, deciso da un admin, snapshot)."""
from datetime import date, timedelta
import calcolo as C
import db as DBM
from shared import regole
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
SCARTO, N = regole.scarto_minimo(), regole.giocatori_panchina()


def sq(totale, panchina=()):
    return {"totale": totale, "panchina": [{"fp": x} for x in panchina]}


# ── esito ──
e = C.esito(sq(100), sq(100 + 3 - SCARTO), bonus=3)
ok(e["vince"] == "casa" and e["supplementari"] == 0, f"scarto esatto col bonus: vince casa, niente supplementari {e}")
e = C.esito(sq(100, [10, 0, 0, 0]), sq(100 + 3 - SCARTO + 0.125, [0, 0, 0, 0]), bonus=3)
ok(e["supplementari"] == 1 and e["vince"] == "casa", f"un ottavo sotto lo scarto: supplementari, poi casa al primo {e}")
e = C.esito(sq(100, [1, 1, 20, 0]), sq(102, [1, 1, 1, 0]), bonus=0)
ok(e["supplementari"] == 3 and e["vince"] == "casa" and e["punti_supplementari"] == (22.0, 3.0),
   f"i supplementari si fermano appena c'è lo scarto {e}")
e = C.esito(sq(100, [2, 2, 2, 2]), sq(100, [2, 2, 2, 2]), bonus=0)
ok(e["vince"] == "trasferta" and e["supplementari"] == N, f"pari anche dopo l'ultimo supplementare: trasferta {e}")
e = C.esito(sq(103, [1, 1, 1, 1]), sq(100, [1, 1, 1, 1]), bonus=0)
ok(e["vince"] == "trasferta" and e["casa"] == 107 and e["trasferta"] == 104 and e["supplementari"] == N,
   f"casa avanti di meno dello scarto dopo tutti: trasferta {e}")
e = C.esito(sq(100, [1]), sq(100, [0, 0, 0, 0]), bonus=0)
ok(e["vince"] == "trasferta" and e["casa"] == 101 and e["supplementari"] == N, f"panchina corta: i posti che mancano valgono 0 {e}")
e = C.esito(sq(100, [3, 3]), sq(101, [3, 3, 3, 3]), bonus=0)
ok(e["casa"] == 106 and e["trasferta"] == 113 and e["vince"] == "trasferta", f"panchina di 2 contro 4: i posti che mancano 0 {e}")
ok(C.esito(sq(100), sq(100 - SCARTO), bonus=0)["supplementari"] == 0, "scarto esatto senza bonus: niente supplementari")

# ── FADD in punteggio_squadra (con _fadd_possibile finto) ──
vero = C._fadd_possibile
POSS = {}
C._fadd_possibile = lambda a, p, g: POSS.get(a, (False, ""))
P = {"t1": {"fp": 0.0, "come": "zero"}, "t2": {"fp": 30.0, "come": "partite"}, "t3": {"fp": 20.0, "come": "partite"},
     "t4": {"fp": 10.0, "come": "partite"}, "t5": {"fp": 5.0, "come": "partite"},
     "b1": {"fp": 7.0, "come": "partite"}, "b2": {"fp": 9.0, "come": "partite"}, "b3": {"fp": 11.0, "come": "partite"},
     "b4": {"fp": 13.0, "come": "partite"}}
Q5 = [{"atleta": "t1", "ruolo": "G", "nome": "Uno"}, {"atleta": "t2", "ruolo": "F"}, {"atleta": "t3", "ruolo": "C"},
      {"atleta": "t4", "ruolo": "G"}, {"atleta": "t5", "ruolo": "F"}]
B4 = [{"atleta": "b1", "ruolo": "F"}, {"atleta": "b2", "ruolo": "G"}, {"atleta": "b3", "ruolo": "G"}, {"atleta": "b4", "ruolo": "C"}]
POSS = {"t1": (True, "O")}
r = C.punteggio_squadra({}, Q5, B4, P)
ok(r["fadd"] and r["fadd"]["entra"]["atleta"] == "b2" and r["titolari"][0]["atleta"] == "b2" and r["titolari"][0]["fadd"] is True
   and r["totale"] == 9 + 30 + 20 + 10 + 5, f"FADD: entra il primo G della panchina {r['fadd']}")
ok([x["atleta"] for x in r["panchina"]] == ["b1", "b3", "b4"] and not r["avvisi"], "la panchina scala, niente avvisi")
r = C.punteggio_squadra({}, Q5, [{"atleta": "b1", "ruolo": "F"}, {"atleta": "b4", "ruolo": "C"}], P)
ok(r["fadd"] is None and r["titolari"][0]["fadd_senza_panchinaro"] == "O" and r["totale"] == 65
   and "nessun panchinaro del suo ruolo" in r["avvisi"][0], f"nessun G in panchina: niente FADD, avviso e segno {r['avvisi']}")
r = C.punteggio_squadra({}, Q5, [{"atleta": "t1", "ruolo": "G"}, {"atleta": "b3", "ruolo": "G"}], P)
ok(r["fadd"]["entra"]["atleta"] == "b3" and r["panchina"][0].get("doppio") is True and r["panchina"][0]["fp"] == 0,
   "il titolare messo anche in panchina non entra con la FADD e lì vale 0")
POSS = {"t1": (False, "manca lo snapshot")}
r = C.punteggio_squadra({}, Q5, B4, P)
ok(r["fadd"] is None and r["avvisi"] == ["Uno: manca lo snapshot"], f"non sostituibile ma con un motivo: l'avviso {r['avvisi']}")
POSS = {None: (True, "O")}
r = C.punteggio_squadra({}, [{"atleta": None, "ruolo": "G", "nome": "Senza id"}] + Q5[1:], B4, P)
ok(r["fadd"] is None and not r["avvisi"], "un titolare senza id ESPN: niente FADD")
POSS = {}
r = C.punteggio_squadra({}, Q5, B4 + [{"atleta": "b5", "ruolo": "G", "ceduto": True}], P)
ok(r["fadd"] is None and len(r["panchina"]) == 4, "senza candidati niente FADD; chi è ceduto esce dalla panchina")
C._fadd_possibile = vero


# ── _fadd_possibile col database finto: le funzioni del modulo db sostituite da quelle di un oggetto, poi rimesse ──
_ORIG = {}


def usa(finto):
    for nome in dir(finto):
        if not nome.startswith("_") and callable(getattr(finto, nome)):
            _ORIG.setdefault(nome, getattr(DBM, nome))
            setattr(DBM, nome, getattr(finto, nome))
    return finto


def ripristina():
    for nome, f in _ORIG.items():
        setattr(DBM, nome, f)

class DB:
    def __init__(self, partite=(), deciso=None, snap=None, stati=None):
        self.p, self.deciso, self.snap, self.stati = list(partite), deciso or {}, snap, stati or {}
        self.chiesto_deciso = False
    def partite_nba(self, dal, al): return self.p
    def status_validi(self, s, n, aa): self.chiesto_deciso = True; return self.deciso
    def giorni_con_snapshot(self, giorni): return set(giorni) if self.snap is None else self.snap
    def infortuni_alla_partita(self, sq_, giorni): return self.stati

vera_oggi = C.oggi_et
D1, D2, D3 = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)
C.oggi_et = lambda: date(2026, 11, 20)
G = {"dal": D1, "al": D3, "numero": 5, "stagione": "2026"}
PZ = {"come": "zero", "squadra": "BOS"}
def partita(d, stato="STATUS_FINAL", sq_="BOS"):
    return {"data_et": d, "stato": stato, "casa": sq_, "trasferta": "NYK"}
F = usa(DB([partita(D1), partita(D3)], stati={("t1", D1): "Out", ("t1", D3): "Out"}))
ok(C._fadd_possibile("t1", PZ, G) == (True, "Out"), "Out in tutti i giorni in cui ha giocato la sua squadra: FADD")
F = usa(DB([partita(D1), partita(D3)], stati={("t1", D1): "Out", ("t1", D3): "Probable"}))
ok(C._fadd_possibile("t1", PZ, G) == (False, ""), "un giorno disponibile: niente FADD")
F = usa(DB([partita(D1), partita(D2, "STATUS_POSTPONED"), partita(D3)], stati={("t1", D1): "Out", ("t1", D3): "Out", ("t1", D2): "Probable"}))
ok(C._fadd_possibile("t1", PZ, G) == (True, "Out"), "contano solo i giorni giocati (non la partita rinviata)")
F = usa(DB([partita(D1, "STATUS_IN_PROGRESS")]))
ok(C._fadd_possibile("t1", PZ, G) == (False, ""), "partita ancora da finire: si decide dopo")
F = usa(DB([], stati={("t1", D1): "Out", ("t1", D2): "Out", ("t1", D3): "Out"}))
ok(C._fadd_possibile("t1", PZ, G) == (True, "Out"), "squadra a media: tutti i giorni della giornata")
F = usa(DB([], stati={("t1", D1): "Out", ("t1", D2): "Out", ("t1", D3): None}))
ok(C._fadd_possibile("t1", PZ, G) == (False, ""), "a media: un giorno senza stato = disponibile")
ok(C._fadd_possibile("t1", {"come": "partite", "squadra": "BOS"}, G) == (False, "") and
   C._fadd_possibile("t1", {"come": "zero", "squadra": None}, G) == (False, ""), "chi ha giocato o non ha squadra: no")
F = usa(DB([], stati={("t1", D1): "Out", ("t1", D2): "Out", ("t1", D3): "Out"}))
ok(C._fadd_possibile("t1", {"come": "zero", "squadra": None}, G) == (False, ""), "a zero ma senza squadra: no, anche se Out")
F = usa(DB([partita(D1)], deciso={"t1": "Out"}, stati={("t1", D1): "Probable"}))
ok(C._fadd_possibile("t1", PZ, G) == (True, "Out, deciso da un admin"), "deciso da un admin indisponibile: vince sugli snapshot")
F = usa(DB([partita(D1)], deciso={"t1": "Available"}, stati={("t1", D1): "Out"}))
ok(C._fadd_possibile("t1", PZ, G) == (False, ""), "deciso da un admin disponibile: niente FADD")
F = usa(DB([partita(D1)], deciso={"t1": "Out"}, stati={("t1", D1): "Probable"}))
ok(C._fadd_possibile("t1", PZ, {**G, "stagione": None}) == (False, "") and not F.chiesto_deciso,
   "senza stagione non si chiede la decisione degli admin")
F = usa(DB([partita(D1), partita(D3)], snap={D1}, stati={("t1", D1): "Out"}))
ok(C._fadd_possibile("t1", PZ, G) == (False, "manca lo snapshot degli infortunati di qualche giorno: decide un admin"),
   "manca lo snapshot di un giorno passato: decide un admin")
C.oggi_et = lambda: D3
ok(C._fadd_possibile("t1", PZ, G) == (False, ""), "manca lo snapshot di oggi: si aspetta, niente avviso")
C.oggi_et = lambda: D2
F = usa(DB([partita(D1), partita(D3)], snap={D3}, stati={("t1", D3): "Out"}))
ok(C._fadd_possibile("t1", PZ, G) == (False, "manca lo snapshot degli infortunati di qualche giorno: decide un admin"),
   "manca un giorno passato anche se quello di domani c'è")


# ── punteggio_giocatori col database finto ──
class DB2:
    def __init__(self, tab=(), partite=(), medie=None, stati=None, decisi=None, snap=None, squadre=None):
        self.tab, self.p, self.m, self.s, self.d = list(tab), list(partite), medie or {}, stati or {}, decisi or {}
        self.snap, self.sq = snap, squadre or {}
    def tabellini_atleti(self, aa, dal, al): return self.tab
    def partite_nba(self, dal, al): return self.p
    def squadra_snapshot(self, aa, giorni): return self.sq
    def ultima_squadra(self, aa, d): return {}
    def squadre_roster(self, aa): return {}
    def prima_squadra_dopo(self, aa, d): return {}
    def squadra_alla_data(self, aa, d): return {}
    def medie_assenti(self, aa, s, g): return self.m
    def infortuni(self, aa, giorni): return self.s
    def status_validi(self, s, n, aa): return self.d
    def giorni_con_snapshot(self, giorni): return set(giorni) if self.snap is None else self.snap

C.oggi_et = lambda: date(2026, 11, 20)
riga = lambda a, fp, minuti=30, sq_="BOS": {"atleta": a, "fp": fp, "minuti": minuti, "giocato": True, "squadra": sq_}
F = usa(DB2([riga("a", 30), riga("a", 41), riga("a", 0, 0)], [partita(D1), partita(D3)]))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["come"] == "partite" and r["fp"] == 35.5 and r["nota"] == "2 partite", f"media delle partite giocate (lo 0 senza minuti no) {r}")
F = usa(DB2([riga("a", 30)], [partita(D1)]))
ok(C.punteggio_giocatori("2026", G, ["a"])["a"]["nota"] == "", "una partita sola: niente nota")
M = {"a": {"media": 27.5, "partite": 10}}
F = usa(DB2([], [partita(D1, sq_="LAL")], medie=M, squadre={"a": "BOS"}, stati={}))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["come"] == "media" and r["fp"] == 27.5 and "squadra senza partite" in r["nota"], f"squadra senza partite: la media {r}")
F = usa(DB2([], [partita(D1, "STATUS_POSTPONED")], medie=M, squadre={"a": "BOS"}))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["come"] == "media" and "partita rinviata" in r["nota"], f"solo partite rinviate: la media {r}")
F = usa(DB2([], [partita(D1, "STATUS_POSTPONED"), partita(D3)], medie=M, squadre={"a": "BOS"}))
ok(C.punteggio_giocatori("2026", G, ["a"])["a"]["come"] == "zero", "una rinviata e una giocata senza di lui: 0")
F = usa(DB2([], [], medie={}, squadre={"a": "BOS"}))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["fp"] == 0.0 and r["come"] == "media" and "nessuna partita giocata" in r["nota"], "a media senza media: 0")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, stati={("a", D1): "Out", ("a", D2): "Out", ("a", D3): "Out"}))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["come"] == "zero" and r["fp"] == 0.0, f"a media ma indisponibile tutti i giorni: 0 {r}")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, stati={("a", D1): "Out", ("a", D2): "Probable", ("a", D3): "Out"}))
ok(C.punteggio_giocatori("2026", G, ["a"])["a"]["fp"] == 27.5, "un giorno disponibile: la media")
# v8.25.0 (Luca, 14/12): senza media solo Out e squalificati; Day-To-Day, Questionable, Doubtful prendono la media
for _st in ("Day-To-Day", "Questionable", "Doubtful"):
    F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, stati={("a", D1): _st, ("a", D2): _st, ("a", D3): _st}))
    r = C.punteggio_giocatori("2026", G, ["a"])["a"]
    ok(r["fp"] == 27.5 and r["come"] == "media" and not r.get("fuori"), f"a media e {_st} tutti i giorni: prende la media")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, stati={("a", D1): "Suspension", ("a", D2): "Suspension", ("a", D3): "Suspension"}))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["fp"] == 0.0 and r["fuori"] == "Suspension", "a media e squalificato tutti i giorni: 0")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, stati={("a", D1): "Out", ("a", D2): "Day-To-Day", ("a", D3): "Out"}))
ok(C.punteggio_giocatori("2026", G, ["a"])["a"]["fp"] == 27.5, "Out ma un giorno Day-To-Day: la media")
ok(C.fuori("out ") and C.fuori("Suspension") and not C.fuori("Day-To-Day") and not C.fuori(None) and C.indisponibile("Day-To-Day"),
   "fuori solo Out e Suspension; per la FADD Day-To-Day resta indisponibile")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, snap=set()))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["fp"] == 27.5 and "nessuno snapshot" in r["nota"], "senza snapshot: la media, con la nota")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, decisi={"a": "Out"}))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["come"] == "zero" and r["fp"] == 0.0 and "deciso da un admin" in r["nota"], "a media, deciso indisponibile da un admin: 0")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, decisi={"a": "Questionable"}))
ok(C.punteggio_giocatori("2026", G, ["a"])["a"]["fp"] == 27.5, "a media, deciso Questionable da un admin: la media")
F = usa(DB2([], [], medie=M, squadre={"a": "BOS"}, decisi={"a": "Available"}, stati={("a", D1): "Out", ("a", D2): "Out", ("a", D3): "Out"}))
r = C.punteggio_giocatori("2026", G, ["a"])["a"]
ok(r["fp"] == 27.5 and "disponibile, deciso da un admin" in r["nota"], "deciso disponibile da un admin: la media anche se Out")
F = usa(DB2([], [], medie={}, squadre={"a": "BOS"}, decisi={"a": "Available"}))
ok(C.punteggio_giocatori("2026", G, ["a"])["a"]["fp"] == 0.0, "deciso disponibile ma senza media: 0")
F = usa(DB2([], [partita(D1)], medie=M, squadre={"a": "BOS"}, decisi={"a": "Available"}))
ok(C.punteggio_giocatori("2026", G, ["a"])["a"]["come"] == "zero", "la decisione degli admin non conta se la sua squadra ha giocato")
# la squadra di chi non ha tabellini: roster di adesso solo per una giornata recente, poi i ripieghi
class DB3(DB2):
    def __init__(self, **k):
        super().__init__(**k)
        self.ultima_d, self.roster_chiesto = None, False
    def ultima_squadra(self, aa, d): self.ultima_d = d; return {}
    def squadre_roster(self, aa): self.roster_chiesto = True; return {"a": "LAL"}
    def prima_squadra_dopo(self, aa, d): return {x: "MIA" for x in aa}
    def squadra_alla_data(self, aa, d): return {}
OGGI = date(2026, 11, 20)
C.oggi_et = lambda: OGGI
for al, recente in ((OGGI - timedelta(days=7), True), (OGGI - timedelta(days=8), False)):
    g_ = {"dal": al - timedelta(days=1), "al": al, "numero": 5, "stagione": "2026"}
    F = usa(DB3(medie=M))
    r = C.punteggio_giocatori("2026", g_, ["a"])["a"]
    ok(F.roster_chiesto == recente and r["squadra"] == ("LAL" if recente else "MIA") and F.ultima_d == al + timedelta(days=1),
       f"giornata finita {(OGGI - al).days} giorni fa: {'roster di adesso' if recente else 'il primo tabellino dopo'} ({r['squadra']})")
F = usa(DB3(medie=M, squadre={"a": "BOS"}))
DBM.squadre_roster = lambda aa: {}
ok(C.punteggio_giocatori("2026", {"dal": OGGI - timedelta(days=30), "al": OGGI - timedelta(days=29), "numero": 5, "stagione": "2026"},
                         ["a"])["a"]["squadra"] == "BOS", "chi ha la squadra negli snapshot non prende quella dei ripieghi")
# abbina_auto col database finto
class DB4:
    def __init__(self, anag, gia=None):
        self.anag, self.gia, self.fatti = anag, dict(gia or {}), []
    def giocatori_anagrafica(self): return self.anag
    def abbinamenti(self): return dict(self.gia)
    def abbina(self, gid, a, nome, chi): self.fatti.append((gid, a, chi))
ANAG = [{"id": 1, "nome_common": "Luka Doncic", "nome_bref": "Luka Dončić", "nome_yahoo": None},
        {"id": 2, "nome_common": "Jalen Williams", "nome_bref": "Jalen Williams", "nome_yahoo": None},
        {"id": 3, "nome_common": "Jaylin Williams", "nome_bref": "Jalen Williams", "nome_yahoo": None},
        {"id": 4, "nome_common": "Nicolas Claxton", "nome_bref": "Nicolas Claxton", "nome_yahoo": "Nic Claxton"}]
F = usa(DB4(ANAG))
r = C.abbina_auto({"e1": "Luka Dončić", "e2": "Jalen Williams", "e3": "Nessuno Sconosciuto", "e4": "Nic Claxton"})
ok(r["nuovi"] == 2 and (1, "e1", "auto") in F.fatti and (4, "e4", "auto") in F.fatti, f"abbinati i nomi unici (anche senza accenti, anche da Yahoo) {r}")
ok(r["ambigui"] == ["Jalen Williams"], f"due giocatori con quel nome: ambiguo; un nome che non c'è: non ambiguo {r['ambigui']}")
F = usa(DB4(ANAG[:1]))
r = C.abbina_auto({"e1": "Luka Doncic", "e9": "Luka Doncic"})
ok(r["nuovi"] == 0 and r["ambigui"] == ["Luka Doncic"], "due atleti ESPN con lo stesso nome: ambiguo, niente abbinamento")
F = usa(DB4(ANAG[:1], gia={1: "e7"}))
r = C.abbina_auto({"e7": "Luka Doncic", "e1": "Luka Doncic Jr"})
ok(r["nuovi"] == 0 and not F.fatti, "chi è già abbinato non si tocca, e il giocatore già preso non si riabbina")
ripristina()
C.oggi_et = vera_oggi
ok(C._giorni(D1, D3) == [D1, D2, D3] and C._media([]) == 0.0, "i giorni della giornata, media vuota 0")
