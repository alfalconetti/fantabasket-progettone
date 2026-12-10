import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.10.0 (Luca, 08/12): al deploy il changelog e il messaggio per i GM sul canale log del main (rilasci.py)."""
import asyncio, tempfile
import database as db
import rilasci as R
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db._q("DELETE FROM rilasci_annunciati")

CL = """# Changelog

## v1.0.0 (2026-01-01)

- vecchia

## v1.1.0 (2026-01-02)

- **Nuovo** comando `/prova` <per tutti>

📣 Per i GM:
> 🎮 Riga uno
> riga **due**

## v1.1.0a (2026-01-03)

- rifatto lo zip
"""
vv = R.voci(CL)
ok([v for v, _ in vv] == ["1.0.0", "1.1.0", "1.1.0a"], f"le voci del CHANGELOG, anche con la lettera ({[v for v, _ in vv]})")
log, gm = R.dividi(vv[1][1])
ok(log == "- **Nuovo** comando `/prova` <per tutti>" and gm == "🎮 Riga uno\nriga **due**", f"il messaggio per i GM a parte ({gm!r})")
ok(R.dividi(vv[2][1])[1] is None, "senza messaggio per i GM: None")
ok(R.in_html(log) == "• <b>Nuovo</b> comando <code>/prova</code> &lt;per tutti&gt;", f"in HTML: {R.in_html(log)}")
ok([v for v, _ in R.da_annunciare(vv, set())] == ["1.1.0a"], "la prima volta: solo l'ultima")
ok([v for v, _ in R.da_annunciare(vv, {"1.0.0"})] == ["1.1.0", "1.1.0a"], "uno zip con più versioni: tutte quelle dopo l'ultima annunciata")
ok(R.da_annunciare(vv, {"1.0.0", "1.1.0a"}) == [], "già annunciata: niente")


class Bot:
    def __init__(s, rotto=False):
        s.inviati, s.rotto = [], rotto
    async def send_message(s, chat_id, text, **k):
        if s.rotto:
            raise Exception("Network")
        s.inviati.append((chat_id, text))


f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8"); f.write(CL); f.close()
b = Bot(True)
ok(asyncio.run(R.annuncia(b, -55, f.name)) == [] and R.fatte() == set(), "invio non riuscito: non si segna (si riprova al prossimo avvio)")
b = Bot()
ok(asyncio.run(R.annuncia(b, -55, f.name)) == ["1.1.0a"] and b.inviati[0][1].startswith("🚀 <b>Installata la v1.1.0a</b>\n\n• rifatto"),
   f"la prima volta l'ultima versione ({b.inviati})")
ok(asyncio.run(R.annuncia(Bot(), -55, f.name)) == [], "riavvio senza deploy: niente")
db._q("DELETE FROM rilasci_annunciati"); db._q("INSERT INTO rilasci_annunciati (versione) VALUES ('1.0.0')")
b = Bot()
ok(asyncio.run(R.annuncia(b, -55, f.name)) == ["1.1.0", "1.1.0a"] and len(b.inviati) == 3
   and "qui sotto" in b.inviati[0][1] and b.inviati[1][1] == "🎮 Riga uno\nriga <b>due</b>" and all(c == -55 for c, _ in b.inviati),
   "due versioni: changelog e messaggio per i GM a parte (da inoltrare)")
ok(asyncio.run(R.annuncia(Bot(), None, f.name)) == [], "senza canale log: niente")
lungo = "\n".join(f"- riga {i} " + "x" * 80 for i in range(200))
pp = R.pezzi(lungo)
ok(len(pp) > 1 and all(len(p) <= R.LIMITE for p in pp) and "\n".join(pp) == lungo, "lungo: in più messaggi, a righe")
_os.unlink(f.name)
vv = R.voci(open(R.PERCORSO, encoding="utf-8").read())
ok(vv and len(R.dividi(vv[-1][1])[0]) > 10, f"il CHANGELOG vero si legge: l'ultima voce è la v{vv[-1][0]}")
_gm = [v for v, c in vv if R.dividi(c)[1]]
ok("8.10.0" in _gm, "il messaggio per i GM della v8.10.0 si trova (le voci senza, per esempio solo per il dev, non lo hanno)")
db._q("DELETE FROM rilasci_annunciati")
