import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v7.49.0 (Luca, 03/12: «non dovevano averlo tutti?»): shared/sentinella.py, Telegram giù col bot acceso e job
giornalieri saltati, per bot principale, bot aste e IPanchinari (come loucabot/avvio.py)."""
import asyncio, types
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
import database as db
db.init_db(); db.migrate_db()
from shared import sentinella as SN
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
ROMA = ZoneInfo("Europe/Rome")
db._q("DELETE FROM job_eseguiti WHERE nome LIKE 'prova:%%'")


class JQ:
    def __init__(self): self.messi, self.giorn = [], []
    def run_once(self, cb, when, name=None): self.messi.append((name, when, cb))
    def run_daily(self, cb, time, name=None): self.giorn.append((name, time, cb))


app = types.SimpleNamespace(job_queue=JQ())
avvisi = []
async def avvisa(bot, t): avvisi.append(t)
risposte = {"ok": True}
S = SN.Sentinella("bot di prova", controllo=lambda: risposte["ok"], q=db._q, prefisso="prova:", avvisa=avvisa,
                  nomi={"report": "report del mattino"})
S.pausa = 0
fatti = []
async def job_report(ctx): fatti.append("report")
S.giornaliero(app, "report", time(9, 30, tzinfo=ROMA), job_report)
ok(app.job_queue.giorn and app.job_queue.giorn[0][0] == "report", "giornaliero: run_daily col nome")
# primo avvio: nessuna riga → si segna adesso, non si rifà niente
ok(S.recupera(app, datetime(2026, 12, 3, 10, 0, tzinfo=ROMA)) == [] and S.ultimo("report") is not None,
   "prima volta (deploy): niente da rifare, si segna l'ora")
ok(db._q("SELECT 1 FROM job_eseguiti WHERE nome = 'prova:report'", one=True), "job_eseguiti col prefisso del bot")
# saltato: l'ultima volta ieri alle 9:30, adesso sono le 11 → da rifare
S.segna("report", datetime(2026, 12, 2, 9, 30, tzinfo=ROMA))
nomi = S.recupera(app, datetime(2026, 12, 3, 11, 0, tzinfo=ROMA))
ok(nomi == ["report"] and app.job_queue.messi[-1][0] == "recupero_report" and "report del mattino" in S.testo_recuperati(nomi),
   "saltato: si rifà (uno al minuto dopo l'avvio) e il messaggio lo dice")
asyncio.run(app.job_queue.messi[-1][2](None))
ok(fatti == ["report"] and S.ultimo("report") > datetime(2026, 12, 3, tzinfo=ROMA), "rifatto con Telegram ok: si segna")
# finito con Telegram giù: non si segna
risposte["ok"] = False
prima = S.ultimo("report")
asyncio.run(app.job_queue.giorn[0][2](None))
ok(S.ultimo("report") == prima and S.giu["dal"] is not None, "finito con Telegram giù: non si segna, e si sa da quando")
ctx = types.SimpleNamespace(application=app, bot=None)
ok(asyncio.run(S.job(ctx)) == "", "sentinella: ancora giù, niente")
risposte["ok"] = True
S.giu["dal"] = datetime.now(ROMA) - timedelta(minutes=9)
S.segna("report", datetime.now(ROMA) - timedelta(days=1, hours=1))
t = asyncio.run(S.job(ctx))
ok("bot di prova" in t or "Rete" in t, f"tornato: chi, dalle–alle {t!r}")
ok("(9 min)" in t and avvisi and avvisi[-1] == t, "durata vera e avviso sul canale di log")
# un getMe fallito e poi ok: non è giù
seq = iter([False, True])
S.controllo = lambda: next(seq, True)
ok(asyncio.run(S.job(ctx)) == "" and S.giu["dal"] is None, "un getMe fallito e il secondo ok: non è giù")
# giù davvero ma per pochi secondi, niente da rifare: solo log del container
S.recuperabili = {}
seq2 = iter([False] * SN.RIPROVE + [True])
S.controllo = lambda: next(seq2, True)
n = len(avvisi)
ok(asyncio.run(S.job(ctx)) == "" and S.giu["dal"] is None and len(avvisi) == n, "interruzione breve: niente nel canale")
# senza PostgreSQL (bot aste senza PG): niente recupero, solo l'avviso
S2 = SN.Sentinella("bot aste", controllo=lambda: True, q=None, avvisa=avvisa)
S2.giornaliero(app, "x", time(13, 0, tzinfo=ROMA), job_report)
ok(S2.recupera(app) == [] and S2.ultimo("x") is None, "senza q: niente job_eseguiti, niente recupero")
db._q("DELETE FROM job_eseguiti WHERE nome LIKE 'prova:%%'")
