import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.11.0 (Luca, 10/12): il dump degli spareggi alla conferma dei seed (spareggi.py, shared/rich.py)."""
import asyncio
import classifica as C
import config
import spareggi as SP
from shared import rich
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
NOMI = {"a": "Aquile", "b": "Bisonti", "c": "Cobra", "d": "Delfini", "e": "Elfi", "f": "Falchi", "g": "Gufi"}
config.nome = lambda t: NOMI.get(t, t)


def p(avv, vinta, fatti=100.0):
    return {"avv": avv, "vinta": vinta, "fatti": fatti, "subiti": 90.0, "giornata": 1, "supp": False}


# a, b: 10-4, a 2-0 su b → scontri diretti · c, d: 8-6, 1-1, media → c · e, f, g: 5-9 tre a pari, avulsa e poi media
ST = {
    "a": {"w": 10, "l": 4, "media": 110.0, "diff": 50, "partite": [p("b", True), p("b", True)]},
    "b": {"w": 10, "l": 4, "media": 115.0, "diff": 60, "partite": [p("a", False), p("a", False)]},
    "c": {"w": 8, "l": 6, "media": 120.5, "diff": 10, "partite": [p("d", True), p("d", False)]},
    "d": {"w": 8, "l": 6, "media": 101.25, "diff": 20, "partite": [p("c", False), p("c", True)]},
    "e": {"w": 5, "l": 9, "media": 99.0, "diff": -5, "partite": [p("f", True), p("g", True)]},
    "f": {"w": 5, "l": 9, "media": 98.0, "diff": -6, "partite": [p("e", False), p("g", True)]},
    "g": {"w": 5, "l": 9, "media": 97.0, "diff": -7, "partite": [p("e", False), p("f", False)]},
    "h": {"w": 3, "l": 11, "media": 90.0, "diff": -9, "partite": []},
}
for t, s in ST.items():
    s["team"] = t
ordine = C.ordina(ST, None)
righe = [{**ST[t], "pos": i + 1} for i, t in enumerate(ordine)]
C.calcola = lambda s=None, full=False: (righe, 14)
ok(ordine[:7] == ["a", "b", "c", "d", "e", "f", "g"], f"l'ordine della classifica ({ordine})")
md = SP.testo("2026")
ok(md.startswith("# Risoluzione tie-break 26/27"), "il titolo con la stagione")
ok("## 10W" in md and "- Aquile 2-0 Bisonti" in md and "**Aquile avanti** su Bisonti (scontri diretti)" in md,
   "due squadre: gli scontri diretti e chi va avanti")
ok("- Cobra 1-1 Delfini" in md and "Media punti fatti: Cobra 120,50 · Delfini 101,25" in md
   and "**Cobra avanti** su Delfini (media punti fatti)" in md, "scontri pari: la media punti fatti")
ok("## 5W" in md and "Classifica avulsa (scontri diretti tra loro): Elfi 2-0 · Falchi 1-1 · Gufi 0-2" in md
   and "- Elfi 1-0 Falchi" in md and "- Falchi 1-0 Gufi" in md, "tre a pari: ogni coppia e la classifica avulsa")
ok("## 3W" not in md and "Posizioni: 1ª Aquile, 2ª Bisonti" in md, "chi è solo al suo record non c'è; le posizioni")
ST2 = {k: dict(v) for k, v in ST.items()}
ordine2 = C.ordina(ST2, "b")
righe[:] = [{**ST2[t], "pos": i + 1} for i, t in enumerate(ordine2)]
md2 = SP.testo("2026")
ok(ordine2[:2] == ["b", "a"] and "🏆 **Bisonti** davanti: vincitrice della Quasi Cup" in md2, "la vincitrice della Quasi Cup davanti")
righe[:] = [{**ST["a"], "pos": 1}, {**ST["h"], "pos": 2}]
ok("Nessuna squadra a pari record" in SP.testo("2026"), "nessun pari: lo dice")
righe[:] = [{**ST[t], "pos": i + 1} for i, t in enumerate(ordine)]

# rich: il rich message, se no l'HTML
h = rich.in_html("# Titolo\n## 10W\n- **A avanti** su B\n_nota_ <x>")
ok(h == "<b>TITOLO</b>\n<b>10W</b>\n• <b>A avanti</b> su B\n<i>nota</i> &lt;x&gt;", f"il ripiego in HTML ({h!r})")


class Bot:
    def __init__(s, rich_ok=True):
        s.rich_ok, s.api, s.msg, s.doc = rich_ok, [], [], []
    async def do_api_request(s, endpoint, api_kwargs=None, **k):
        if not s.rich_ok:
            raise Exception("Not Found: method not found")
        s.api.append((endpoint, api_kwargs))
    async def send_message(s, chat_id, text, **k):
        s.msg.append((chat_id, text))
    async def send_document(s, chat_id, document, **k):
        s.doc.append((chat_id, k.get("filename"), document.getvalue()))


config.gruppo_admin = lambda: -10
config.globali = lambda: {"main_channel_id": -20, "admin_group_id": -10}
b = Bot()
e = asyncio.run(SP.manda(b, "2026"))
ok([(x[0], x[1]["chat_id"]) for x in b.api] == [("sendRichMessage", -10), ("sendRichMessage", -20)]
   and b.api[0][1]["markdown"] == SP.testo("2026") and not b.msg, "rich message nel gruppo admin e sul canale")
ok(b.doc and b.doc[0][0] == -10 and b.doc[0][1] == "spareggi_2026.md" and b.doc[0][2].decode().startswith("# Risoluzione"),
   "il file .md nel gruppo admin")
ok(e == "spareggi gruppo admin e canale", e)
b = Bot(False)
asyncio.run(SP.manda(b, "2026"))
ok(not b.api and {c for c, _ in b.msg} == {-10, -20} and "<b>10W</b>" in b.msg[0][1], "rich message rifiutato: in HTML")
src = open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), "fantabasket-loucabot", "playoff.py")).read()
i = src.index("async def conferma(")
ok("spareggi.manda(bot, s)" in src[i:i + 1500], "alla conferma dei seed")
