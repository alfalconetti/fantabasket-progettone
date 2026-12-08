import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.8.0 (Luca, 08/12): gli ospiti, persone non GM che giocano a QF Games e usano le viste di loucabot. Dal bot
principale li gestisce il dev (/dev_ospiti, /dev_ospite_aggiungi, /dev_ospite_togli, bottone 👤 Ospite nella
richiesta di accesso); stanno in globals.json, il resto di globals.json non si tocca."""
import asyncio, json, os, types
import database as db
import settings
import teams as tm
from handlers import ospiti as OS
from handlers import accesso as AC
from shared import solo_lega as SL
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)

prima = json.load(open(settings.GLOBALS_PATH))
gm = tm.get_all_teams()[0]["gm_ids"][0]
o = OS.aggiungi(777, "Marco")
SL._cache.clear()
g = json.load(open(settings.GLOBALS_PATH))
ok(o == {"id": 777, "nome": "Marco", "bot": ["giochi", "loucabot"]} and g["ospiti"] == [o]
   and {k: v for k, v in g.items() if k != "ospiti"} == prima, "aggiunto in globals.json, il resto com'era")
OS.aggiungi(778, "Giulia", ["giochi"]); OS.aggiungi(777, "Marco Rossi"); SL._cache.clear()
ok([(x["id"], x["nome"], x["bot"]) for x in SL.ospiti()] == [(778, "Giulia", ["giochi"]), (777, "Marco Rossi", ["giochi", "loucabot"])],
   "riaggiungere lo stesso id lo aggiorna; si possono scegliere i bot")
for args, attesa in (((gm, "Un GM"), "già GM"), ((779, "  "), "Manca il nome"), ((779, "X", ["aste"]), "Bot non validi")):
    try:
        OS.aggiungi(*args); _e = ""
    except OS.Errore as err:
        _e = str(err)
    ok(attesa in _e, f"no: {_e}")
ok("Giulia" in OS.elenco() and "778" in OS.elenco(), "/dev_ospiti: l'elenco")
ok(OS.togli(778)["nome"] == "Giulia" and OS.togli(778) is None, "togli")

class M:
    def __init__(s): s.out = []
    async def reply_text(s, t, **k): s.out.append(t)
def cmd(f, uid, args):
    m = M()
    asyncio.run(f(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid)), types.SimpleNamespace(args=args)))
    return m.out
dev = settings.dev_id()
ok(cmd(OS.cmd_aggiungi, gm, ["800", "Ospite"]) == [] if int(gm) != int(dev) else True, "solo il dev")
_o = cmd(OS.cmd_aggiungi, dev, ["800", "Luca", "Bianchi", "giochi"])
SL._cache.clear()
ok(_o and "Luca Bianchi" in _o[0] and SL.ospite(800, "giochi") and not SL.ospite(800, "loucabot"), "/dev_ospite_aggiungi ID Nome giochi")
ok("Uso:" in cmd(OS.cmd_aggiungi, dev, ["abc"])[0], "uso sbagliato: l'aiuto")
ok("tolto" in cmd(OS.cmd_togli, dev, ["800"])[0], "/dev_ospite_togli")
kb = AC._kb_richiesta(999)
ok(any(b.callback_data == "riass:ospite:999" for r in kb.inline_keyboard for b in r), "richiesta di accesso: anche il bottone 👤 Ospite")
json.dump(prima, open(settings.GLOBALS_PATH, "w"), ensure_ascii=False, indent=2)
