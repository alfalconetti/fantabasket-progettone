import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.11.0 (Luca, 10/12): la genealogia dei GM (/genealogia_gm, /dev_genealogia_importa, aggiornata da /riassegna)."""
import asyncio, types
from datetime import date
import database as db
import teams as tm
from handlers import genealogia as G
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db._q("DELETE FROM storico.gm_genealogia"); db._q("DELETE FROM gm_passaggi")
cc = G.catene()
ok(len(cc) == len(tm.get_all_teams()) and all(len(v) == 1 for v in cc.values()), "senza genealogia: per ogni squadra il GM di oggi")
ok_, err = G.leggi("Alfa: Primo → Secondo -> Terzo\n\nBeta: Uno ➡️ Due\nZzzqqq: X\nGamma senza due punti")
ok(ok_ == {"team01": ["Primo", "Secondo", "Terzo"], "team02": ["Uno", "Due"]} and len(err) == 2, f"il testo: squadre con la ricerca, frecce →, ->, ➡️ ({err})")
G.importa(ok_)
cc = G.catene()
ok([x["gm"] for x in cc["team01"]] == ["Primo", "Secondo", "Terzo"] and [x["gm"] for x in cc["team02"]] == ["Uno", "Due"], "salvata")
G.importa({"team02": ["Solo"]})
ok([x["gm"] for x in G.catene()["team02"]] == ["Solo"] and len(G.catene()["team01"]) == 3, "reimportare una squadra la riscrive, le altre restano")
from datetime import datetime
from zoneinfo import ZoneInfo
R_ = ZoneInfo("Europe/Rome")
G.segna_riassegna("team01", "Terzo", "Quarto", datetime(2027, 3, 12, 10, tzinfo=R_), da_chi="Admin")
c1 = G.catene()["team01"]
ok([x["gm"] for x in c1] == ["Primo", "Secondo", "Terzo", "Quarto"] and c1[2]["al"] == date(2027, 3, 12) and c1[3]["dal"] == date(2027, 3, 12)
   and [x["fonte"] for x in c1] == ["importato"] * 3 + ["bot"], "/riassegna: il passaggio del bot dopo la catena importata, con la data")
ok(db._q("SELECT count(*) AS n FROM storico.gm_genealogia WHERE team_id = 'team01'", one=True)["n"] == 3
   and db._q("SELECT da_gm, a_gm, da_chi FROM gm_passaggi", many=True) == [{"da_gm": "Terzo", "a_gm": "Quarto", "da_chi": "Admin"}],
   "il bot scrive solo gm_passaggi, lo storico importato resta com'è")
G.segna_riassegna("team01", "Quarto", "Quarto")
ok(len(G.catene()["team01"]) == 4, "riassegnare allo stesso nome: niente")
G.segna_riassegna("team03", "Vecchio", "Nuovo", datetime(2027, 1, 2, 9, tzinfo=R_))
ok([(x["gm"], x["fonte"]) for x in G.catene()["team03"]] == [("Vecchio", "bot"), ("Nuovo", "bot")], "senza archivio: dal GM di prima del passaggio")
G.importa({"team01": ["Zero", "Primo", "Secondo", "Terzo"]})
ok([x["gm"] for x in G.catene()["team01"]] == ["Zero", "Primo", "Secondo", "Terzo", "Quarto"], "reimportare l'archivio non tocca i passaggi del bot")
G.segna_riassegna("team02", "Altro", "Ancora", datetime(2027, 5, 1, 9, tzinfo=R_))
ok([x["gm"] for x in G.catene()["team02"]] == ["Solo", "Altro", "Ancora"], "il primo passaggio parte da un GM che l'archivio non ha: si aggiunge")
t = G.testo_squadra(tm.get_team_by_id("team01"))
ok("Primo" in t and "<b>Quarto</b> · oggi" in t and "dal 12/03/2027" in t and "al 12/03/2027" in t and "archivio importato" in t,
   "/genealogia_gm SQUADRA: la catena con le date, e cosa viene dall'archivio")
d = G.dati()
ok(len(d["squadre"]) == len(tm.get_all_teams()) and "passaggi di mano" in d["stat"], f"i dati dell'immagine ({d['stat']})")
png = G.immagine()
ok(png[:4] == b"\x89PNG" and len(png) > 20000, "l'immagine")
class M:
    def __init__(s): s.out = []
    async def reply_text(s, t, **k): s.out.append(t)
    async def reply_photo(s, p, **k): s.out.append(("foto", len(p)))
def cmd(f, uid, args, testo=""):
    m = M(); m.text = testo
    asyncio.run(f(types.SimpleNamespace(effective_message=m, effective_user=types.SimpleNamespace(id=uid)), types.SimpleNamespace(args=args)))
    return m.out
import settings
DEV = int(settings.dev_id())
ok(cmd(G.cmd_genealogia, 101, [])[0][0] == "foto", "/genealogia_gm: l'immagine, per tutti")
ok("Primo" in cmd(G.cmd_genealogia, 101, ["alfa"])[0], "/genealogia_gm alfa")
ok(cmd(G.cmd_importa, 101, [], "/dev_genealogia_importa\nAlfa: A → B") == [], "importa: solo il dev")
o = cmd(G.cmd_importa, DEV, [], "/dev_genealogia_importa\nAlfa: A → B\nZzzqqq: C")
ok(o[0].startswith("❌ Non salvo niente") and len(G.catene()["team01"]) == 5, "un errore: non salva niente")
o = cmd(G.cmd_importa, DEV, [], "/dev_genealogia_importa\nAlfa: A → B")
ok(o[0].startswith("✅") and [x["gm"] for x in G.catene()["team01"]] == ["A", "B", "Terzo", "Quarto"], "importa dal dev (i passaggi del bot restano dopo)")
ok("Uso:" in cmd(G.cmd_importa, DEV, [], "/dev_genealogia_importa")[0], "senza testo: l'uso")
src = open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), "fantabasket-main", "handlers", "admin_panel.py")).read()
ok("genealogia.segna_riassegna(" in src, "/riassegna aggiorna la genealogia")
_t = db._q("SELECT table_schema, table_name FROM information_schema.tables WHERE table_name IN ('gm_genealogia', 'gm_passaggi') ORDER BY 2", many=True)
ok([(r["table_schema"], r["table_name"]) for r in _t] == [("storico", "gm_genealogia"), ("public", "gm_passaggi")],
   "l'archivio importato nello schema storico, i passaggi del bot tra le tabelle del bot")
db._q("DELETE FROM storico.gm_genealogia"); db._q("DELETE FROM gm_passaggi")
