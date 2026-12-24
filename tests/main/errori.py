import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.4.18: shared/errori — gli errori lasciati andare con dato=True si contano e una volta al giorno vanno sul canale
log di ogni bot in una riga sola (solo se ce ne sono); i log di Docker hanno un tetto in tutti i servizi."""
import asyncio, os, re, types

ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
from shared import errori as E

E._prendi()


def scenari():
    try:
        {}["x"]
    except Exception:
        E.ingoiato(dato=True)


def telegram():
    try:
        raise ValueError("messaggio già cancellato")
    except Exception:
        E.ingoiato()


for _ in range(3):
    scenari()
telegram()
voci = E._prendi()
ok(sum(voci.values()) == 3 and len(voci) == 1, "contati solo quelli con dato=True (3), non i passaggi di Telegram")
t = E.testo("loucabot", voci)
ok(t.startswith("🔇 <b>loucabot</b>") and "×3 · KeyError" in t and "(scenari)" in t and "main/errori.py:" in t,
   "la riga: bot, totale, file:riga, funzione, volte, eccezione")
ok(E.testo("loucabot", E._prendi()) is None, "dopo averlo preso il conto riparte da zero; niente da dire = niente riga")

# il job: mandato → conto azzerato; Telegram rifiuta → il conto resta per domani
mandati, rompi = [], [False]


class Bot:
    async def send_message(self, chat_id, text, parse_mode=None):
        if rompi[0]:
            raise RuntimeError("rete")
        mandati.append((chat_id, text, parse_mode))


job = {}
app = types.SimpleNamespace(job_queue=types.SimpleNamespace(run_daily=lambda f, time, name: job.update(f=f, time=time, name=name)))
E.installa(app, "bot aste", lambda: -100123)
ok(job["name"] == "riepilogo_ingoiati" and job["time"].strftime("%H:%M") == "09:55" and str(job["time"].tzinfo) == "Europe/Rome",
   "job giornaliero alle 09:55 di Roma (orari.riepilogo_ingoiati)")
ctx = types.SimpleNamespace(bot=Bot())
asyncio.run(job["f"](ctx))
ok(not mandati, "nessun errore: nessun messaggio")
scenari()
rompi[0] = True
asyncio.run(job["f"](ctx))
ok(not mandati and sum(E._conto.values()) == 1, "invio fallito: il conto resta")
rompi[0] = False
scenari()
asyncio.run(job["f"](ctx))
ok(len(mandati) == 1 and mandati[0][0] == -100123 and "<b>2</b>" in mandati[0][1] and mandati[0][2] == "HTML" and not E._conto,
   "il giorno dopo: una riga con tutti e 2, poi il conto riparte")

# più di MAX_RIGHE punti: si tagliano con «e altri N»
import collections
molti = collections.Counter({(f"x.py:{i}", "f", "KeyError"): 1 for i in range(E.MAX_RIGHE + 3)})
ok("e altri 3 punti" in E.testo("klra", molti), "oltre 10 punti diversi: «… e altri N»")

# ogni bot lo installa nel post_init
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
bot = {"bot principale": "fantabasket-main/bot.py", "bot aste": "fantabasket-aste-beta/bot.py", "loucabot": "fantabasket-loucabot/bot.py",
       "IPanchinari": "fantabasket-ipanchinari/bot.py", "QF Games": "fantabasket-giochi/bot.py", "klra": "fantabasket-klra/klra/bot.py"}
mancano = [n for n, f in bot.items() if f'errori.installa(' not in open(os.path.join(R, f)).read() or f'"{n}"' not in open(os.path.join(R, f)).read()]
ok(not mancano, f"tutti e 6 i bot installano il riepilogo {mancano or ''}")

# docker-compose: ogni servizio ha i log con un tetto
dc = open(os.path.join(R, "docker-compose.yml")).read()
servizi = re.findall(r"^  ([a-z][a-z0-9-]*):\n", dc.split("\nservices:\n", 1)[1].split("\nsecrets:\n", 1)[0], re.M)
blocchi = re.split(r"^  [a-z][a-z0-9-]*:\n", dc.split("\nservices:\n", 1)[1].split("\nsecrets:\n", 1)[0], flags=re.M)[1:]
ok(len(servizi) == 13 and all("    logging: *log\n" in b for b in blocchi), f"tutti i {len(servizi)} servizi hanno logging: *log")
ok(re.search(r'x-log: &log\n  driver: local\n  options:\n    max-size: "20m"\n    max-file: "5"', dc) is not None,
   "x-log: driver local, 5 file da 20 MB")
