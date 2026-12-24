import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.4.17: shared/file_json — globals.json, teams.json e settings.json scritti in modo atomico e, per leggi-cambia-scrivi,
sotto lock (anche tra processi). Prima open(…, "w") + json.dump: un processo morto a metà lasciava il file troncato, e due
scritture quasi insieme perdevano una modifica."""
import json, multiprocessing, os, stat, tempfile, threading

ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
from shared import file_json as FJ

d = tempfile.mkdtemp()
p = os.path.join(d, "globals.json")
json.dump({"a": 1}, open(p, "w"))
os.chmod(p, 0o640)
FJ.scrivi(p, {"a": 2, "nome": "Šarić"})
ok(FJ.leggi(p) == {"a": 2, "nome": "Šarić"} and stat.S_IMODE(os.stat(p).st_mode) == 0o640, "scrivi: il contenuto nuovo, i permessi di prima")
ok(not [f for f in os.listdir(d) if f.endswith(".tmp")], "nessun file temporaneo rimasto")


class Boom(Exception):
    pass


orig = json.dumps
try:
    json.dumps = lambda *a, **k: (_ for _ in ()).throw(Boom())     # si rompe prima di scrivere: il file resta com'era
    FJ.scrivi(p, {"a": 3})
except Boom:
    pass
finally:
    json.dumps = orig
ok(FJ.leggi(p)["a"] == 2, "un errore a metà non tocca il file")

# leggi-cambia-scrivi in parallelo: 8 thread × 25 incrementi, nessuno perso
FJ.scrivi(p, {"n": 0})
def piu():
    for _ in range(25):
        FJ.aggiorna(p, lambda g: g.__setitem__("n", g["n"] + 1))
th = [threading.Thread(target=piu) for _ in range(8)]
[t.start() for t in th]; [t.join() for t in th]
ok(FJ.leggi(p)["n"] == 200, f"aggiorna tra thread: nessuna modifica persa ({FJ.leggi(p)['n']}/200)")


def piu_processo(path):
    from shared import file_json as F
    for _ in range(25):
        F.aggiorna(path, lambda g: g.__setitem__("n", g["n"] + 1))


FJ.scrivi(p, {"n": 0})
pr = [multiprocessing.Process(target=piu_processo, args=(p,)) for _ in range(4)]
[x.start() for x in pr]; [x.join() for x in pr]
ok(FJ.leggi(p)["n"] == 100, f"e tra processi (il lock sul file .lock): {FJ.leggi(p)['n']}/100")
ok(FJ.aggiorna(p, lambda g: "valore") == "valore", "aggiorna restituisce quello che restituisce la funzione")

# i punti del bot principale che scrivono la configurazione passano da qui
import settings, teams as tm
g = settings.load_globals(); g["prova_file_json"] = 1; settings.save_globals(g)
ok(settings.load_globals().get("prova_file_json") == 1, "settings.save_globals scrive (atomica)")
settings.aggiorna_globals(lambda g: g.pop("prova_file_json", None))
ok("prova_file_json" not in settings.load_globals(), "settings.aggiorna_globals")
t0 = tm.get_all_teams()[0]["id"]
tm.set_campo_team(t0, "alias", "prova")
ok(tm.get_team_by_id(t0).get("alias") == "prova", "teams.set_campo_team (sotto lock)")
tm.set_campo_team(t0, "alias", "")
ok("alias" not in tm.get_team_by_id(t0), "e il campo vuoto si toglie come prima")
src = "".join(open(os.path.join(os.environ.get("ROOT_PROGETTONE", "."), f), encoding="utf-8").read() for f in
              ("settings.py", "teams.py", "handlers/ruoli.py", "handlers/admin_panel.py", "handlers/ospiti.py", "handlers/impostazioni.py"))
ok('open(GLOBALS_PATH, "w"' not in src and 'open(TEAMS_PATH, "w"' not in src and 'json.dump(g, open(' not in src,
   "nessuna scrittura diretta di globals.json o teams.json nel bot principale")
