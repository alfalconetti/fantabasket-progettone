import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v7.44.4 (Luca, 30/11): strumenti/fortuna_calendario.py (sola lettura). 24 squadre in due conference, 4 giornate
convalidate, punteggi finti senza avversario (risultati.calcola sostituito): la più forte vince sempre (media 4,
fortuna 0, playoff 100%), la più debole mai; i calendari estratti hanno le partite intraconference nelle prime
giornate; un esito salvato diverso dal ricalcolo è segnalato; il pool è in sola lettura."""
import contextlib
import io
import json
import shutil
import sys
from datetime import date, timedelta

import config
import db
import risultati as R
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
TP = config.TEAMS_PATH
DIV = _os.path.join(_os.path.dirname(TP), "divisions.json")
shutil.copy(TP, TP + ".bak")
aveva_div = _os.path.exists(DIV)
if aveva_div:
    shutil.copy(DIV, DIV + ".bak")
T = [f"fc{i:02d}" for i in range(1, 25)]
json.dump({"teams": [{"id": t, "nome": f"Squadra {t[-2:]}", "gm_ids": [], "gm_nome": t} for t in T]}, open(TP, "w"))
json.dump({"conference": {"Est": ["E1"], "Ovest": ["O1"]}, "team_div": {t: ("E1" if i < 12 else "O1") for i, t in enumerate(T)}},
          open(DIV, "w"))
try:
    db.init_db()
    S = config.stagione()
    for t in ("lega_giornate", "lega_risultati", "lega_partite", "lega_calcoli", "lega_cup"):
        db.q(f"TRUNCATE {t}")
    forza = {t: 400 - 15 * i for i, t in enumerate(T)}          # fc01 la più forte di tutte, fc24 la più debole
    PUNTI = {n: {t: {"totale": float(forza[t] + (n * 7 + i * 13) % 9), "panchina": [{"fp": 10.0}, {"fp": 8.0}]}
                 for i, t in enumerate(T)} for n in range(1, 5)}
    for n in range(1, 5):
        dal = date(int(S), 1, 1) + timedelta(days=7 * n)
        db.q("INSERT INTO lega_giornate (stagione, numero, tipo, dal, al) VALUES (%s, %s, 'regular', %s, %s)", (S, n, dal, dal + timedelta(days=2)))
        db.q("INSERT INTO lega_calcoli (stagione, giornata, stato, versione, calcolato, risultati) VALUES (%s, %s, 'convalidata', 1, NOW(), '[]')", (S, n))
        giro = T[:1] + T[1:][n % 23:] + T[1:][:n % 23]
        for i in range(12):
            c, tr = giro[i], giro[23 - i]
            db.q("INSERT INTO lega_partite (stagione, giornata, casa, trasferta) VALUES (%s, %s, %s, %s)", (S, n, c, tr))
            import calcolo as CA
            vince = CA.esito(PUNTI[n][c], PUNTI[n][tr])["vince"]
            if n == 2 and i == 0:
                vince = "trasferta" if vince == "casa" else "casa"     # un esito salvato diverso dal ricalcolo
            db.q("""INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta, vince, convalidato)
                    VALUES (%s, %s, %s, %s, 1, 0, %s, NOW())""", (S, n, c, tr, vince))
    import calcolo as CA

    def finto(s, n, **k):
        partite = db.q("SELECT casa, trasferta FROM lega_partite WHERE stagione = %s AND giornata = %s", (s, n), many=True)
        out = []
        for p in partite:
            sc, st = PUNTI[n][p["casa"]], PUNTI[n][p["trasferta"]]
            out.append({"casa": p["casa"], "trasferta": p["trasferta"], "sc": sc, "st": st, "vince": CA.esito(sc, st)["vince"]})
        return {"risultati": out}
    R.calcola = finto
    radice = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    _os.environ["DATABASE_URL"] = _os.environ["PG_URL"]
    sys.argv = ["fortuna_calendario.py", "-", "300"]
    out, err = io.StringIO(), io.StringIO()
    spazio = {"__name__": "__main__"}
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        exec(compile(open(_os.path.join(radice, "strumenti", "fortuna_calendario.py"), encoding="utf-8").read(), "fortuna_calendario.py", "exec"), spazio)
    o = out.getvalue()
    riga = lambda t: next((x for x in o.splitlines() if x.startswith(f"Squadra {t[-2:]} ")), "")
    ok("300 calendari" in o and "── Est ──" in o and "── Ovest ──" in o and sum(x.startswith("Squadra ") for x in o.splitlines()) == 24,
       f"le due conference, 24 squadre, 300 calendari\n{o[:600]}")
    r1, r24 = riga("fc01").split(), riga("fc24").split()
    ok(r1[2] == "4" and r1[3] == "4.0" and r1[5] == "+0.0" and r1[6] == "0%" and r1[7] == "0%" and r1[8] == "100%", f"la più forte: 4 vinte su 4 sempre, fortuna 0, playoff 100% ({riga('fc01')})")
    ok(r24[2] == "0" and r24[3] == "0.0" and r24[8] == "0%", f"la più debole: mai ({riga('fc24')})")
    ok("⚠️ rifacendo il calcolo" in o and "G2 (1 partite)" in o, "l'esito salvato diverso dal ricalcolo è segnalato")
    ok(db.q("SELECT current_setting('default_transaction_read_only') AS r", one=True)["r"] == "on", "il pool dello script è in sola lettura")
    # v7.45.0 (Luca, 30/11): /fortuna_calendario, l'immagine, i calendari meglio / peggio, la cache
    import fortuna as F
    d = F.calcola(S, 400, seme=3)
    righe = {r["team"]: r for c in d["conf"] for r in c["righe"]}
    ok(all(r["meno"] + r["uguale"] + r["piu"] == 100 for r in righe.values()) and righe["fc01"]["meno"] == righe["fc01"]["piu"] == 0
       and any(r["meno"] > 0 for r in righe.values()) and any(r["piu"] > 0 for r in righe.values()),
       "calendari in cui avrebbe vinto meno / uguale / di più: sommano a 100, la più forte sempre uguale")
    medio = next(r for r in righe.values() if 0 < r["meno"] and 0 < r["piu"])
    ok((medio["fortuna"] > 0) == (medio["meno"] > medio["piu"]) or abs(medio["fortuna"]) < 0.3, f"fortuna e meglio/peggio vanno d'accordo {medio}")
    png = F.immagine(d)
    if _os.environ.get("FORTUNA_PNG"):
        open(_os.environ["FORTUNA_PNG"], "wb").write(png)
    cap = F.didascalia(d)
    ok(png[:4] == b"\x89PNG" and "Fortuna del calendario" in cap and "Più aiutata" in cap and "⚠️ Ricalcolo diverso" in cap
       and d["lbl"] == f"{S}-{str(int(S) + 1)[-2:]}", f"immagine e didascalia ({cap})")
    import psycopg2.pool as _pp
    db._pool = _pp.ThreadedConnectionPool(1, 2, dsn=_os.environ["PG_URL"])
    chiamate = []
    _vero = F.calcola
    F.calcola = lambda s=None, *a, **k: chiamate.append(s) or _vero(s, 50, seme=1)
    F._CACHE.clear(); F.calcola_cache(S); F.calcola_cache(S)
    ok(len(chiamate) == 1, "la cache: una volta sola finché le giornate convalidate non cambiano")
    db.q("UPDATE lega_calcoli SET versione = 2, convalidato = NOW() + INTERVAL '1 second' WHERE stagione = %s AND giornata = 4", (S,))
    F.calcola_cache(S)
    ok(len(chiamate) == 2, "una giornata riconvalidata: si rifà")
    import types, asyncio
    class M:
        chat_id = 1
        def __init__(s): s.foto, s.testi = [], []
        async def reply_text(s, t, **k): s.testi.append(t); return types.SimpleNamespace(delete=lambda: asyncio.sleep(0), edit_text=lambda t: asyncio.sleep(0, s.testi.append(t)))
        async def reply_photo(s, f, caption=None, **k): s.foto.append(caption)
    m = M()
    asyncio.run(F.cmd_fortuna_calendario(types.SimpleNamespace(effective_message=m), types.SimpleNamespace()))
    ok(m.foto and "Fortuna del calendario" in m.foto[0], f"il comando manda l'immagine {m.testi}")
    F.calcola = _vero
    import comandi as CM
    ok("fortuna_calendario" in CM.ORDINE_GM and "fortuna_calendario" in {c.command for c in CM.liste_comandi()["gm"]}, "nel menu")
    from shared import calendario_sorteggio as CS
    cal = CS.genera(T[:12], T[12:], "ab" * 32)
    ok(all((c in T[:12]) == (tr in T[:12]) for g in cal[:11] for c, tr in g) and all(len(g) == 12 for g in cal),
       "i calendari estratti: le prime 11 giornate dentro la conference, 12 partite a giornata")
finally:
    import psycopg2.pool, os
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=os.environ["PG_URL"])
    for t in ("lega_giornate", "lega_risultati", "lega_partite", "lega_calcoli"):
        db.q(f"TRUNCATE {t}")
    shutil.move(TP + ".bak", TP)
    if aveva_div:
        shutil.move(DIV + ".bak", DIV)
    else:
        _os.remove(DIV)
