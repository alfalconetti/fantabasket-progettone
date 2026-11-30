import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v7.44.3 (Luca, 30/11): strumenti/top_quintetto.py (sola lettura). Una giornata convalidata con quattro squadre:
team01 schiera il top (top), team02 ha il suo miglior PG Out alle 21 che non gioca (infortunio, anche se schierato:
entra la FADD), team03 lascia fuori un sano (altro, non conta), team04 ha il miglior C Doubtful ma che poi gioca (top).
A: team01 ha incontrato team02 (infortunio), team02 team01 (top), team03 team04 (top), team04 team03 (altro)."""
import contextlib
import io
import sys
from datetime import date, datetime, timedelta, timezone

import config
import db
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
db.init_db()
S = config.stagione()
for t in ("lega_giornate", "lega_risultati", "lega_partite", "lega_calcoli", "ipa_formazioni", "nba_infortuni"):
    db.q(f"TRUNCATE {t}")
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'tq%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'tq%'")
DAL = date(int(S), 1, 12)
PRIMA = datetime(int(S), 1, 12, 1, 0, tzinfo=timezone.utc)                      # 20:00 ET del 11/1: scadenza
db.q("INSERT INTO lega_giornate (stagione, numero, tipo, dal, al, prima_partita) VALUES (%s, 1, 'regular', %s, %s, %s)",
     (S, DAL, DAL + timedelta(days=1), PRIMA))
db.q("INSERT INTO lega_calcoli (stagione, giornata, stato, versione, calcolato, risultati) VALUES (%s, 1, 'convalidata', 1, NOW(), '[]')", (S,))
db.q("INSERT INTO lega_partite (stagione, giornata, casa, trasferta) VALUES (%s, 1, 'team01', 'team02'), (%s, 1, 'team03', 'team04')", (S, S))
RUOLI = ["PG", "SG", "SF", "PF", "C"]
gid, ids = {}, []
k = 0
for t in ("team01", "team02", "team03", "team04"):
    for r, media in [(r, 30.0 - i) for i, r in enumerate(RUOLI)] + [("PG", 10.0)]:       # 5 titolari forti + un PG scarso
        k += 1
        nome, atl = f"TQ {t} {r}{'b' if media == 10.0 else ''}", f"tq{k}"
        g = db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
                 (nome, nome, nome.lower(), atl), one=True)["id"]
        ids.append(g); gid[(t, r, media == 10.0)] = (g, atl)
        db.q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) VALUES (%s, %s, 5, 2, %s, 'normale', TRUE)",
             (g, t, S))
        db.q("INSERT INTO cambi_ruolo (timestamp, giocatore_id, team_id, ruolo_a, stagione, tipo) VALUES (%s, %s, %s, %s, %s, 'iniziale')",
             (PRIMA - timedelta(days=30), g, t, r, S))
        # una partita prima della giornata per la media, una nella giornata (gioca, tranne i casi sotto)
        for j, (giorno, fp) in enumerate(((DAL - timedelta(days=3), media), (DAL, media))):
            pid = f"tq{k}_{j}"
            db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato, aggiornato)
                    VALUES (%s, %s, 2, %s, %s, 'AAA', 'BBB', 'STATUS_FINAL', NOW())""",
                 (pid, S, giorno, datetime.combine(giorno, datetime.min.time(), timezone.utc) + timedelta(hours=1)))
            gioca = not (j == 1 and (t, r, media == 10.0) == ("team02", "PG", False))          # il PG di team02 non gioca
            db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, titolare, giocato, minuti, pts, fgm, fga, tpm, tpa, ftm, fta,
                    oreb, dreb, ast, stl, blk, tov, pf, fp) VALUES (%s, %s, %s, 'AAA', TRUE, %s, %s, 10, 4, 8, 0, 0, 2, 2, 1, 3, 2, 1, 0, 1, 2, %s)""",
                 (pid, atl, nome, gioca, 30 if gioca else 0, fp if gioca else 0))
# injury report alle 21 italiane del primo giorno (riferimento: la scadenza, prima)
snap = PRIMA - timedelta(hours=1)
db.q("INSERT INTO nba_infortuni (giorno, atleta, nome, stato, preso) VALUES (%s, %s, 'x', 'Out', %s), (%s, %s, 'y', 'Doubtful', %s)",
     (DAL, gid[("team02", "PG", False)][1], snap, DAL, gid[("team04", "C", False)][1], snap))
for t in ("team01", "team02", "team03", "team04"):
    for r in RUOLI:
        g = gid[(t, r, t == "team03" and r == "PG")][0]                                     # team03 schiera il PG scarso
        db.q("INSERT INTO ipa_formazioni (stagione, giornata, team_id, ruolo, giocatore_id) VALUES (%s, 1, %s, %s, %s)", (S, t, r, g))

sys.argv = ["top_quintetto.py", S]
radice = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
_os.environ["DATABASE_URL"] = _os.environ["PG_URL"]
src = open(_os.path.join(radice, "strumenti", "top_quintetto.py"), encoding="utf-8").read().replace("\nmain()\n", "\n")
spazio = {"__name__": "prova"}
exec(compile(src, "top_quintetto.py", "exec"), spazio)
es = spazio["esito_giornata"](S, 1)
ok({t: es[t]["esito"] for t in ("team01", "team02", "team03", "team04")}
   == {"team01": "top", "team02": "infortunio", "team03": "altro", "team04": "top"} and es["team02"]["ko"] == ["TQ team02 PG"],
   f"esiti: top, infortunio (Out e non ha giocato, anche schierato), altro (sano lasciato fuori), top (Doubtful che gioca) {es}")
out, err = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
    exec(compile(open(_os.path.join(radice, "strumenti", "top_quintetto.py"), encoding="utf-8").read(), "top_quintetto.py", "exec"),
         {"__name__": "prova"})
o = out.getvalue()
a, b = o.split("A · avversari")[1].split("B · la propria")
riga = lambda testo, t: next((x for x in testo.splitlines() if config.nome(t)[:28] in x), "")
ok("0.0%" in riga(a, "team01") and "100.0%" in riga(a, "team02") and "100.0%" in riga(a, "team03") and "—" in riga(a, "team04")
   and riga(a, "team04").split()[-1] == "1", f"A: gli avversari (team04 ha incontrato team03, che non conta) \n{a}")
ok("100.0%" in riga(b, "team01") and "0.0%" in riga(b, "team02") and "—" in riga(b, "team03") and riga(b, "team03").split()[-1] == "1" and "100.0%" in riga(b, "team04"),
   f"B: la propria squadra \n{b}")
ok("G1:" in err.getvalue() and "TQ team02 PG" in err.getvalue(), "per ogni giornata chi è saltato e perché")
ok(db.q("SELECT current_setting('default_transaction_read_only') AS r", one=True)["r"] == "on", "il pool dello script è in sola lettura")
# pulizia (il pool di prima, in scrittura)
import psycopg2.pool, os
db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=os.environ["PG_URL"])
for t in ("cambi_ruolo", "contratti"):
    db.q(f"DELETE FROM {t} WHERE giocatore_id = ANY(%s)", (ids,))
db.q("DELETE FROM nba_tabellini WHERE partita LIKE 'tq%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'tq%'")
for t in ("lega_giornate", "lega_partite", "lega_calcoli", "ipa_formazioni", "nba_infortuni"):
    db.q(f"TRUNCATE {t}")
db.q("DELETE FROM giocatori WHERE id = ANY(%s)", (ids,))
