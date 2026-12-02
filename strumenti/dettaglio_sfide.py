#!/usr/bin/env python3
"""Perché il ricalcolo di oggi è diverso dal risultato salvato (v7.47.6, Luca 02/12: le «altro» di
verifica_totali.py, «penso sia roba di FADD»). Solo lettura. Nel container di loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - GN [GN…] < strumenti/dettaglio_sfide.py

Per ogni sfida della giornata col totale salvato diverso da quello di oggi (oltre 0,07, cioè non l'ottavo):
- salvato e oggi, squadra per squadra, e la differenza;
- i calcoli del bot di quella giornata (lega_calcoli_storico): quante versioni, quale convalidata e coi punti di
  quella versione; se il salvato non viene da nessuna versione del bot è stato messo a mano o importato;
- i titolari di oggi (punti, come: partite / media / 0, la nota del calcolo), la FADD di oggi;
- i «sospetti»: un giocatore (o una FADD, entra − esce) che vale proprio la differenza;
- cosa è cambiato dopo la convalida: tabellini corretti a mano, status decisi da un admin, correzioni nel registro.
"""
import json
import sys

import config
import db
import risultati as R
from numeri import testo as tp


def connetti():
    import os
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


SOGLIA = 0.07


def _q(sql, args, **k):
    try:
        return db.q(sql, args, **k)
    except Exception as err:                              # una tabella che manca o non si può leggere: si dice e si va avanti
        print(f"   (non leggo: {str(err).splitlines()[0][:100]})")
        return None


def versioni(s: str, n: int) -> list[dict]:
    righe = _q("SELECT * FROM lega_calcoli_storico WHERE stagione = %s AND giornata = %s ORDER BY versione", (s, n), many=True) or []
    for r in righe:
        if isinstance(r["risultati"], str):
            r["risultati"] = json.loads(r["risultati"])
    return righe


from zoneinfo import ZoneInfo

ROMA = ZoneInfo("Europe/Rome")


def _ora(t) -> str:
    return f"{t.astimezone(ROMA):%d/%m %H:%M}" if t else "?"


def senza_tabellino(g: dict, t: dict) -> None:
    """Un titolare a 0 «nessun tabellino»: ci sono tabellini della giornata con lo stesso nome ma un altro id ESPN?
    (v7.47.6a: Anthony Black, G1, 20,50 punti salvati e 0 oggi)"""
    righe = _q("""SELECT t.atleta, t.fp, t.giocato, p.data_et FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE p.data_et BETWEEN %s AND %s AND lower(t.nome) = lower(%s) ORDER BY p.data_et""",
               (g["dal"], g["al"], t.get("nome") or ""), many=True) or []
    if righe:
        print(f"       ↳ ci sono tabellini di «{t.get('nome')}» nella giornata con un altro id ESPN: "
              + ", ".join(f"{r['data_et']:%d/%m} id {r['atleta']} {tp(r['fp'])}" for r in righe)
              + f" · nella formazione l'id è {t.get('atleta') or 'nessuno'} → l'id del giocatore è cambiato dopo")
    else:
        print(f"       ↳ nessun tabellino di «{t.get('nome')}» nella giornata, con nessun id")
    # v7.47.6b: perché oggi la squadra NBA è «sconosciuta» (e la FADD non scatta): cosa c'è negli snapshot infortuni
    # di quei giorni, il primo tabellino dopo la giornata, l'anagrafica ESPN di adesso
    a = t.get("atleta")
    if not a:
        return
    giorni = [g["dal"] + __import__("datetime").timedelta(days=i) for i in range((g["al"] - g["dal"]).days + 1)]
    con = _q("SELECT COUNT(DISTINCT giorno) AS n FROM nba_infortuni WHERE giorno = ANY(%s)", (giorni,), one=True) or {}
    sn = _q("""SELECT giorno, squadra, stato, COUNT(*) AS n FROM nba_infortuni WHERE atleta = %s AND giorno = ANY(%s)
               GROUP BY giorno, squadra, stato ORDER BY giorno""", (a, giorni), many=True) or []
    print(f"       ↳ snapshot infortuni: {con.get('n', 0)} giorni su {len(giorni)} ne hanno; lui ci compare "
          + ("in " + ", ".join(f"{r['giorno']:%d/%m} {r['stato']} squadra {r['squadra'] or 'NON SCRITTA'}" for r in sn) if sn else "mai"))
    dopo = _q("""SELECT t.squadra, p.data_et FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                 WHERE t.atleta = %s AND p.data_et > %s ORDER BY p.data_et LIMIT 1""", (a, g["al"]), one=True)
    ana = _q("SELECT squadra FROM nba_atleti WHERE atleta = %s", (a,), one=True)
    print(f"       ↳ primo tabellino dopo la giornata: " + (f"{dopo['data_et']:%d/%m} con {dopo['squadra']}" if dopo else "nessuno")
          + f" · squadra ESPN di adesso: {(ana or {}).get('squadra') or '?'}")


def squadra(c: dict, sq: dict, nome: str, delta: float, g: dict | None = None) -> None:
    print(f"   {nome}: titolari di oggi")
    for t in sq["titolari"]:
        p = c["punti"].get(t.get("atleta")) or {}
        extra = " ↑ entrato con la FADD" if t.get("fadd") else ""
        print(f"     {t.get('ruolo') or '':<2} {t.get('nome') or '— vuoto':<24} {tp(t.get('fp', 0)):>7}  {p.get('come', '')}"
              f"{' · ' + p['nota'] if p.get('nota') else ''}{extra}")
        if g and "nessun tabellino" in (p.get("nota") or t.get("nota") or ""):
            senza_tabellino(g, t)
    if sq.get("fadd"):
        f = sq["fadd"]
        print(f"     FADD di oggi: esce {f['esce'].get('nome')} ({tp(f['esce'].get('fp', 0))}), entra {f['entra'].get('nome')} "
              f"({tp(f['entra'].get('fp', 0))}), {f.get('motivo', '')}")
    sospetti = [t.get("nome") for t in sq["titolari"] if abs(abs(float(t.get("fp", 0))) - abs(delta)) <= 0.01]
    if sq.get("fadd"):
        d = float(sq["fadd"]["entra"].get("fp", 0)) - float(sq["fadd"]["esce"].get("fp", 0))
        if abs(abs(d) - abs(delta)) <= 0.01:
            sospetti.append(f"la FADD ({sq['fadd']['esce'].get('nome')} → {sq['fadd']['entra'].get('nome')})")
    if sospetti:
        print(f"     🔎 vale proprio la differenza ({tp(delta)}): {', '.join(sospetti)}")


def dopo_la_convalida(s: str, n: int, g: dict, atleti: list[str], quando, squadre: list[str]) -> None:
    if not quando:
        return
    corr = _q("""SELECT c.atleta, t.nome, c.fp, c.espn, c.chi, c.quando FROM tabellini_corretti c
                 JOIN nba_partite p ON p.espn_id = c.partita LEFT JOIN nba_tabellini t ON t.partita = c.partita AND t.atleta = c.atleta
                 WHERE p.data_et BETWEEN %s AND %s AND c.atleta = ANY(%s) AND c.quando > %s""",
              (g["dal"], g["al"], atleti, quando), many=True) or []
    for r in corr:
        print(f"   ✏️ dopo la convalida: tabellino di {r['nome'] or r['atleta']} corretto a mano {tp(r['espn'] or 0)} → {tp(r['fp'])} "
              f"({r['chi'] or '?'}, {_ora(r['quando'])})")
    st = _q("SELECT atleta, stato, quando FROM lega_status_validi WHERE stagione = %s AND giornata = %s AND quando > %s",
            (s, n, quando), many=True) or []
    for r in st:
        nome = (db.q("SELECT nome FROM nba_atleti WHERE atleta = %s", (r["atleta"],), one=True) or {}).get("nome") or r["atleta"]
        print(f"   ✏️ dopo la convalida: status di {nome} deciso «{r['stato'] or 'sano'}» ({_ora(r['quando'])})")
    # v7.47.6a: solo la formazione di QUESTA giornata (prima «G1%» prendeva anche G11, G16) e di queste due squadre
    reg = _q("""SELECT quando, chi_nome, azione, oggetto, prima, dopo FROM registro_azioni
                WHERE quando > %s AND squadre && %s AND (oggetto = %s OR oggetto LIKE %s) ORDER BY quando""",
             (quando, squadre, f"formazione G{n}", f"formazione G{n},%"), many=True) or []
    for r in reg:
        print(f"   ✏️ dopo la convalida (registro): {r['azione']} · {r['oggetto']} · {r['prima'] or ''} → {r['dopo'] or ''} "
              f"({r['chi_nome'] or '?'}, {_ora(r['quando'])})")


def giornata(s: str, n: int) -> None:
    g = db.giornata(s, n)
    salvati = {r["casa"]: r for r in (db.q("SELECT * FROM lega_risultati WHERE stagione = %s AND giornata = %s", (s, n), many=True) or [])}
    c = R.calcola(s, n)
    vs = versioni(s, n)
    conv = next((v for v in reversed(vs) if v.get("convalidato")), None)
    print(f"═══ Giornata {n} · calcoli del bot: {len(vs)} {'versione' if len(vs) == 1 else 'versioni'}"
          + (f", convalidata la v{conv['versione']} il {_ora(conv['convalidato'])}" if conv else ", nessuna convalidata dal bot"))
    for x in c["risultati"]:
        v = salvati.get(x["casa"])
        if not v:
            continue
        es = x["esito"]
        oggi = (float(es["regolamentari"][0]), float(es["regolamentari"][1]))
        salv = (float(v["punti_casa"] or 0), float(v["punti_trasferta"] or 0))
        d = (salv[0] - oggi[0], salv[1] - oggi[1])
        if max(abs(d[0]), abs(d[1])) <= SOGLIA:
            continue
        nc, nt = config.nome(x["casa"]), config.nome(x["trasferta"])
        print(f"\n▶ {nc} – {nt}\n   salvato {tp(salv[0])} – {tp(salv[1])} · oggi {tp(oggi[0])} – {tp(oggi[1])} "
              f"· differenza {tp(d[0])} / {tp(d[1])}")
        provenienza = [f"v{ver['versione']}" for ver in vs for r in ver["risultati"]
                       if r["casa"] == x["casa"] and abs(float(r["punti_casa"] or 0) - salv[0]) <= 0.01
                       and abs(float(r["punti_trasferta"] or 0) - salv[1]) <= 0.01]
        print("   il salvato viene dal calcolo del bot " + ", ".join(provenienza) if provenienza
              else "   il salvato non viene da nessun calcolo del bot: messo a mano o importato")
        atleti = []
        for lato, t, dd in (("casa", x["casa"], d[0]), ("trasferta", x["trasferta"], d[1])):
            sq = x["sc"] if lato == "casa" else x["st"]
            atleti += [y.get("atleta") for y in sq["titolari"] + sq["panchina"] if y.get("atleta")]
            if abs(dd) > SOGLIA:
                squadra(c, sq, config.nome(t), dd, g)
        dopo_la_convalida(s, n, g, atleti, conv["convalidato"] if conv else None, [x["casa"], x["trasferta"]])
    print()


if __name__ == "__main__":
    connetti()
    s = config.stagione()
    numeri = [int(a.upper().lstrip("G")) for a in sys.argv[1:] if a.upper().lstrip("G").isdigit()]
    if not numeri:
        print("Uso: docker compose exec -T loucabot python - GN [GN…] < strumenti/dettaglio_sfide.py")
    for n in numeri:
        giornata(s, n)
