import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.9.0 (Luca, 08/12): gli admin della lega dal bot principale, solo il dev (/dev_admin, /dev_admin_aggiungi,
/dev_admin_togli), coi messaggi nel gruppo admin, nel canale principale e in privato; il menu degli altri bot una
volta al giorno (shared/menu_admin)."""
import asyncio, json, types
import database as db
import settings
from handlers import amministratori as AM
from shared import menu_admin
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
DEV = settings.dev_id()


class Bot:
    def __init__(s):
        s.inviati, s.tolti, s.menu = [], [], []
    async def send_message(s, chat_id, text, **k):
        if chat_id == 102:
            raise Exception("Forbidden: bot was blocked by the user")
        s.inviati.append((chat_id, text))
    async def get_chat(s, uid):
        if uid == 111:
            return types.SimpleNamespace(full_name="Marco Bianchi")
        raise Exception("chat not found")
    async def delete_my_commands(s, scope=None, **k):
        s.tolti.append(scope.chat_id if hasattr(scope, "chat_id") else scope)
    async def set_my_commands(s, cmds, scope=None, **k):
        s.menu.append(getattr(scope, "chat_id", type(scope).__name__))


prima = json.load(open(settings.GLOBALS_PATH))
ok(AM.candidati("12345") == [12345] and AM.candidati("team02") == [102] and AM.candidati("alfa") == [101, 111],
   "CHI: un id, una squadra (i suoi GM, anche due)")
try:
    AM.candidati("zzzyyyxxx"); _e = ""
except AM.Errore as err:
    _e = str(err)
ok("Nessuna squadra" in _e, "squadra che non c'è")
bot = Bot()
ok(asyncio.run(AM.nome(bot, 111)) == "Marco Bianchi (Alfa)" and asyncio.run(AM.nome(bot, 5555)) == "5555",
   "il nome: Telegram e la squadra; chi non si vede, l'id")
r = asyncio.run(AM.applica(bot, 111, "+"))
g = json.load(open(settings.GLOBALS_PATH))
ok(g["admin_ids"] == [900, 111] and "admin_tolti" not in g and {k: v for k, v in g.items() if k != "admin_ids"} == {k: v for k, v in prima.items() if k != "admin_ids"},
   "aggiunto in admin_ids, il resto di globals.json com'era")
ok(settings.is_admin(111), "è admin subito")
dove = {c: t for c, t in bot.inviati}
ok(set(dove) == {-2, -1, 111} and "Marco Bianchi (Alfa)" in dove[-2] and "nuovo admin" in dove[-1] and "Ora sei" in dove[111],
   "il messaggio nel gruppo admin, nel canale principale e a lui")
ok(111 in bot.menu and "✅ gruppo admin" in r and "✅ in privato" in r, f"il menu del bot principale subito, il resoconto al dev ({bot.menu})")
for uid, verso, attesa in ((111, "+", "già admin"), (DEV, "-", "dev non si toglie"), (102, "-", "Non è admin")):
    try:
        AM.controlla(uid, verso); _e = ""
    except AM.Errore as err:
        _e = str(err)
    ok(attesa in _e, f"no: {_e}")
bot = Bot()
asyncio.run(AM.applica(bot, 102, "+"))
r = asyncio.run(AM.applica(bot, 102, "-"))
g = json.load(open(settings.GLOBALS_PATH))
ok(g["admin_ids"] == [900, 111] and g["admin_tolti"] == [102] and 102 in bot.tolti and not settings.is_admin(102),
   "tolto: fuori da admin_ids, in admin_tolti, il suo menu del bot principale via")
ok("⚠️ in privato" in r and "non è più admin" in [t for c, t in bot.inviati if c == -1][-1], "chi ha bloccato il bot: ⚠️ nel resoconto, il resto parte")
asyncio.run(AM.applica(Bot(), 102, "+"))
g = json.load(open(settings.GLOBALS_PATH))
ok("admin_tolti" not in g and 102 in g["admin_ids"], "rientrato: non è più tra i tolti")
asyncio.run(AM.applica(Bot(), 102, "-"))
_el = asyncio.run(AM.elenco(Bot()))
ok("Marco Bianchi (Alfa)" in _el and "900" in _el and "dev" in _el and "102" not in _el, "/dev_admin: l'elenco")

# i comandi e i bottoni
class M:
    def __init__(s): s.out = []
    async def reply_text(s, t, **k): s.out.append((t, k.get("reply_markup")))
def cmd(f, uid, args):
    m = M()
    asyncio.run(f(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid)),
                  types.SimpleNamespace(args=args, bot=Bot())))
    return m.out
ok(cmd(AM.cmd_aggiungi, 101, ["team02"]) == [], "solo il dev")
_o = cmd(AM.cmd_aggiungi, DEV, ["team02"])
ok("Rendere" in _o[0][0] and [b.callback_data for b in _o[0][1].inline_keyboard[0]] == ["adml:si:+:102", "adml:no"], "una squadra con un GM: la conferma")
_o = cmd(AM.cmd_togli, DEV, ["alfa"])
ok("più GM" in _o[0][0] and [r[0].callback_data for r in _o[0][1].inline_keyboard] == ["adml:sc:-:101", "adml:sc:-:111", "adml:no"], "due GM: quale?")
ok("Non è admin" in cmd(AM.cmd_togli, DEV, ["team02"])[0][0], "togliere chi non è admin: subito l'errore")
ok("Uso:" in cmd(AM.cmd_aggiungi, DEV, [])[0][0], "senza CHI: l'uso")


class Q:
    def __init__(s, data, uid):
        s.data, s.from_user, s.testi, s.risposte = data, types.SimpleNamespace(id=uid), [], []
    async def answer(s, t=None, show_alert=False): s.risposte.append((t, show_alert))
    async def edit_message_text(s, t, **k): s.testi.append((t, k.get("reply_markup")))
def premi(data, uid=DEV):
    q = Q(data, uid)
    asyncio.run(AM.cb_admin(types.SimpleNamespace(callback_query=q), types.SimpleNamespace(bot=Bot())))
    return q
q = premi("adml:sc:-:111")
ok("Togliere" in q.testi[0][0] and q.testi[0][1].inline_keyboard[0][0].callback_data == "adml:si:-:111", "scelto il GM: la conferma")
q = premi("adml:si:-:111")
ok(not settings.is_admin(111) and "non è più admin" in q.testi[-1][0], "✅ Conferma: fatto")
q = premi("adml:si:-:111")
ok("Non è admin" in q.testi[-1][0], "doppio tocco: niente due volte")
q = premi("adml:si:+:111", 101)
ok(q.risposte == [("Solo il dev.", True)] and not settings.is_admin(111), "il bottone di un altro: no")
ok(premi("adml:no").testi[0][0] == "Annullato.", "❌ Annulla")

# v8.10.1 (Luca, 10/12: «qui sotto annulla non funziona»): i bottoni non li deve prendere nessun altro handler del bot
import re as _re, glob as _glob
_pat = []
for _f in _glob.glob(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), "fantabasket-main", "handlers", "*.py")):
    if _f.endswith("amministratori.py"):
        continue
    _pat += _re.findall(r"pattern=r?[\"']([^\"']+)[\"']", open(_f, encoding="utf-8").read())
_bott = ["adml:no", "adml:si:+:102", "adml:sc:-:111"]
_presi = [(p_, b_) for p_ in _pat for b_ in _bott if _re.match(p_, b_)]
ok(_pat and not _presi, f"i bottoni della gestione admin non li prende un altro handler ({_presi})")
ok(_re.match(r"^adm:[a-z_]+$", "adml:no") is None, "il pannello admin (adm:NOME) non prende «adml:no»")

# shared/menu_admin: gli altri bot
g = json.load(open(settings.GLOBALS_PATH))
ok(menu_admin.tolti(g) == [102, 111] or sorted(menu_admin.tolti(g)) == [102, 111], f"i tolti: {menu_admin.tolti(g)}")
ok(menu_admin.tolti({"admin_ids": [5], "admin_tolti": [5, 6]}) == [6], "chi è tornato admin non è tra i tolti")
bot = Bot(); fatti = []
async def registra(b): fatti.append(b)
asyncio.run(menu_admin.aggiorna(bot, registra, settings.load_globals))
ok(sorted(bot.tolti) == [102, 111] and fatti == [bot], "una volta al giorno: via il menu di chi non è più admin, poi i menu di nuovo")
class App:
    def __init__(s): s.jobs = []
    @property
    def job_queue(s): return s
    def run_daily(s, cb, time, name=None): s.jobs.append(("daily", name, time))
    def run_once(s, cb, when, name=None): s.jobs.append(("once", name, when))
a = App(); menu_admin.installa(a, registra, settings.load_globals)
ok([j[:2] for j in a.jobs] == [("daily", "menu_admin"), ("once", "menu_admin_avvio")], "installa: una volta al giorno, e all'avvio")
for b in ("loucabot", "ipanchinari", "giochi", "aste-beta"):
    p = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), f"fantabasket-{b}", "bot.py")
    ok("menu_admin.installa(" in open(p).read(), f"{b}: il menu degli admin una volta al giorno")
json.dump(prima, open(settings.GLOBALS_PATH, "w"), ensure_ascii=False, indent=2)
