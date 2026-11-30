#!/usr/bin/env python3
"""Top quintetto e infortuni (v7.44.3, Luca 30/11). Solo lettura: non scrive niente. Si lancia nel container di
loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] < strumenti/top_quintetto.py

Per ogni giornata convalidata e ogni squadra:
- top quintetto: i 5 migliori per fantamedia della stagione PRIMA della giornata, uno per ruolo, ognuno nel posto
  del suo ruolo alla scadenza (cambi_ruolo fino alla prima partita: niente cambi ruolo, come il consuntivo del
  tanking), con la rosa alla scadenza (shared/rosa);
- «infortunio»: almeno uno dei 5 era Out o Doubtful nell'injury report delle 21 del primo giorno (o della scadenza,
  se prima: tanking.riferimento) e non ha giocato nella giornata. Che fosse titolare (e sia entrata la FADD), in
  panchina o in tribuna non cambia;
- «top»: nessuno dei 5 nel caso sopra e i titolari schierati sono proprio quei 5;
- altrimenti («altro»: scelta del GM, riposo, quintetto diverso) la giornata non conta.
Percentuale = top / (top + infortunio).

A: per ogni GM, gli AVVERSARI che ha incontrato (quanto spesso li ha trovati al completo).
B: per ogni GM, la SUA squadra (quanto spesso ha potuto schierare il top).
Avvertenze: le posizioni sono i ruoli del bot (cambi_ruolo), le medie dai tabellini ESPN; gli snapshot degli
infortunati più vecchi di 7 giorni sono ridotti a uno per giorno, quindi per le giornate vecchie lo stato «alle 21»
è il più vicino rimasto.
"""
import sys

import calcolo as CA
import config
import db
import tanking as T
from shared import rosa


def connetti():
    """Il pool di loucabot in sola lettura, senza migra() (come strumenti/verifica_scenari.py)."""
    import os
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


KO = ("Out", "Doubtful")


def ruoli_alla(s: str, quando) -> dict[int, str]:
    righe = db.q("""SELECT DISTINCT ON (giocatore_id) giocatore_id, ruolo_a FROM cambi_ruolo
                    WHERE stagione = %s AND timestamp <= %s ORDER BY giocatore_id, timestamp DESC, id DESC""",
                 (s, quando), many=True) or []
    return {r["giocatore_id"]: r["ruolo_a"] for r in righe if r["ruolo_a"]}


def esito_giornata(s: str, n: int) -> dict[str, dict]:
    """{team: {"esito": top|infortunio|altro, "ko": [nomi]}} della giornata n."""
    import risultati as R
    g = db.giornata(s, n)
    scad = g.get("prima_partita") or T.riferimento(g)
    tutti = {r["id"]: r for r in (db.q("SELECT id, nome_common, espn_id FROM giocatori", many=True) or [])}
    dove = {r["giocatore_id"]: r["team_id"] for r in (db.q("SELECT giocatore_id, team_id FROM contratti WHERE attivo",
                                                             many=True) or [])}
    dove.update(rosa.squadre_al(db.q, list(tutti), scad))
    in_rosa = [gid for gid, t in dove.items() if t and gid in tutti]
    atleti = [tutti[gid]["espn_id"] for gid in in_rosa if tutti[gid]["espn_id"]]
    medie = db.medie_stagione(atleti, s, g["dal"])
    stato, _ = T.stati_al(atleti, T.riferimento(g))
    giocate = set()
    for r in db.tabellini_atleti(atleti, g["dal"], g["al"]):
        if CA.conta(r):
            giocate.add(r["atleta"])
    ruoli = ruoli_alla(s, scad)
    sch = R.schieramenti(s, n)
    out = {}
    for t in {t for t in dove.values() if t}:
        rosa_t = [{"gid": gid, "nome": tutti[gid]["nome_common"], "posizioni": {ruoli[gid]} if gid in ruoli else set(),
                   "punti": float((medie.get(tutti[gid]["espn_id"]) or {}).get("media") or 0.0)}
                  for gid in in_rosa if dove[gid] == t]
        _, form = T.migliore(rosa_t)
        top = {x["gid"]: x for x in form.values() if x}
        if len(top) < 5:
            continue
        ko = [x["nome"] for gid, x in top.items()
              if stato.get(tutti[gid]["espn_id"]) in KO and tutti[gid]["espn_id"] not in giocate]
        messi = {gid for gid in ((sch.get(t) or {}).get("quintetto") or {}).values() if gid}
        out[t] = {"esito": "infortunio" if ko else "top" if messi == set(top) else "altro", "ko": ko}
    return out


def main():
    connetti()
    s = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else config.stagione()
    giornate = [r["giornata"] for r in (db.q("SELECT giornata FROM lega_calcoli WHERE stagione = %s AND stato = 'convalidata' "
                                             "ORDER BY giornata", (s,), many=True) or [])]
    a, b = {}, {}                       # team → {"top": n, "infortunio": n, "altro": n}
    for n in giornate:
        es = esito_giornata(s, n)
        for p in db.q("SELECT casa, trasferta FROM lega_partite WHERE stagione = %s AND giornata = %s", (s, n), many=True) or []:
            for io, lui in ((p["casa"], p["trasferta"]), (p["trasferta"], p["casa"])):
                if lui in es:
                    a.setdefault(io, {"top": 0, "infortunio": 0, "altro": 0})[es[lui]["esito"]] += 1
                if io in es:
                    b.setdefault(io, {"top": 0, "infortunio": 0, "altro": 0})[es[io]["esito"]] += 1
        print(f"G{n}: " + ", ".join(f"{config.nome(t)} ✗ {'/'.join(x['ko'])}" for t, x in sorted(es.items()) if x["esito"] == "infortunio"),
              file=sys.stderr)

    def tabella(titolo, d, nota):
        print(f"\n{titolo}\n{nota}\n")
        righe = []
        for t, c in d.items():
            den = c["top"] + c["infortunio"]
            righe.append((c["top"] / den if den else None, t, c, den))
        print(f"{'#':>2}  {'squadra':<28} {'top %':>6}  {'top':>3} {'inf':>3} {'altro':>5}")
        for i, (p, t, c, den) in enumerate(sorted(righe, key=lambda x: (x[0] is None, -(x[0] or 0), -x[3], config.nome(x[1]))), 1):
            pc = f"{p * 100:>5.1f}%" if p is not None else f"{'—':>6}"
            print(f"{i:>2}. {config.nome(t)[:28]:<28} {pc}  {c['top']:>3} {c['infortunio']:>3} {c['altro']:>5}")

    print(f"Stagione {s}: {len(giornate)} giornate convalidate (G{giornate[0]}–G{giornate[-1]})" if giornate
          else f"Stagione {s}: nessuna giornata convalidata")
    tabella("A · avversari al completo", a, "Per ogni GM: quante volte l'avversario aveva il suo top quintetto "
            "(in alto chi ha trovato più spesso squadre al completo: meno fortunato)")
    tabella("B · la propria squadra", b, "Per ogni GM: quante volte ha schierato il suo top quintetto invece di "
            "perderne un pezzo per infortunio (in alto chi è stato più sano)")
    print("\ntop = top quintetto schierato · inf = uno dei 5 Out/Doubtful alle 21 e non ha giocato · "
          "altro = scelta diversa senza infortuni (non conta). % = top / (top + inf)")


main()
