#!/usr/bin/env python3
"""Sinergie: quanto cambia X quando manca proprio il compagno Y (v7.49.1, Luca 03/12: «la cosa dei compagni out ci
sta se si riesce a notare determinate sinergie ma deve essere precisa»). Solo lettura, esperimento: non cambia i bot.
v7.49.1a (dopo il primo giro: le «sinergie» coi fondi panchina erano partite tirate, non assenze): solo assenze vere
(Y non è proprio a referto: inattivo, quasi sempre infortunio; non chi è a referto con 0 minuti per scelta del
coach), solo compagni della rotazione (prima di quella partita almeno MIN_MINUTI minuti e MIN_FP fantapunti di media
quando gioca) e soglia a 3 volte l'errore.
Nel container di loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] < strumenti/sinergie.py

- Y «manca» in una partita della sua squadra se in quel periodo era in squadra (tra la sua prima e la sua ultima
  partita con loro) e non è a referto (nessuna riga nel tabellino). Dai tabellini, non dagli snapshot.
- Per ogni coppia (X, Y) della stessa squadra: media di X con Y e senza Y. Conta solo con almeno MIN_SENZA partite
  senza Y (e MIN_CON con), ristretta verso 0 (× n_senza / (n_senza + RESTRINGI)) e solo se la differenza è almeno
  SOGLIA_T volte il suo errore (deviazione di X / radice delle partite): niente sinergie dal rumore.
- Più compagni assenti insieme: si sommano le sinergie di ognuno (prima approssimazione), al massimo ±TETTO.
1. Prova onesta: ogni partita di X in cui manca almeno un compagno, con le sinergie calcolate SOLO dalle partite
   prima; media pesata di /xpartita da sola contro media pesata + sinergie.
2. Le sinergie più forti di adesso (tutta la stagione), da guardare con occhio cestistico.
"""
import math
import statistics
import sys

import config
import db
import scenari as SC


def connetti():
    """Il pool di loucabot in sola lettura e senza migra(), come strumenti/verifica_scenari.py."""
    import os
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


MIN_SENZA, MIN_CON, RESTRINGI, SOGLIA_T, TETTO = 4, 5, 6.0, 3.0, 12.0
MIN_MINUTI, MIN_FP = 20.0, 15.0
MIN_PRIMA = 5


def pesata(v: list[float]) -> float:
    w = [SC.peso(len(v) - 1 - i) for i in range(len(v))]
    return sum(x * p for x, p in zip(v, w)) / sum(w)


def carica(s: str):
    """Partite della stagione in ordine; per ognuna e per squadra: {atleta: fp} di chi ha giocato."""
    partite = db.q("""SELECT espn_id, data_et, inizio, casa, trasferta FROM nba_partite
                      WHERE stagione = %s AND tipo = ANY(%s) AND stato = 'STATUS_FINAL' ORDER BY inizio""",
                   (s, [2, 5]), many=True) or []
    tab = db.q("""SELECT t.partita, t.atleta, t.squadra, t.fp, t.minuti, t.giocato, t.nome FROM nba_tabellini t
                  JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE p.stagione = %s AND p.tipo = ANY(%s) AND p.stato = 'STATUS_FINAL'""", (s, [2, 5]), many=True) or []
    per: dict = {}
    referto: dict = {}
    nomi = {}
    for t in tab:
        nomi[t["atleta"]] = t["nome"]
        referto.setdefault((t["partita"], t["squadra"]), set()).add(t["atleta"])
        if t["giocato"] and not (float(t["fp"] or 0) == 0 and not t["minuti"]):
            per.setdefault((t["partita"], t["squadra"]), {})[t["atleta"]] = (float(t["fp"] or 0), float(t["minuti"] or 0))
    serie = []                                            # [(data, squadra, {atleta: (fp, minuti)}, a referto)] in ordine
    for p in partite:
        for sq in (p["casa"], p["trasferta"]):
            g = per.get((p["espn_id"], sq))
            if g:
                serie.append((p["data_et"], sq, g, referto.get((p["espn_id"], sq), set())))
    return serie, nomi


def periodi_in_squadra(serie) -> dict:
    """(atleta, squadra) → (primo indice, ultimo indice) delle partite della squadra in cui ha giocato."""
    out: dict = {}
    for i, (_d, sq, g, _r) in enumerate(serie):
        for a in g:
            k = (a, sq)
            out[k] = (out[k][0], i) if k in out else (i, i)
    return out


def rotazione(cum: dict, y: str) -> bool:
    """Y è della rotazione? (medie fino a quel momento quando gioca)"""
    c = cum.get(y)
    return bool(c and c[2] >= 3 and c[1] / c[2] >= MIN_MINUTI and c[0] / c[2] >= MIN_FP)


def sinergia(con: list[float], senza: list[float]) -> float:
    """La differenza senza − con, ristretta, solo se chiara; 0 se no."""
    if len(senza) < MIN_SENZA or len(con) < MIN_CON:
        return 0.0
    d = statistics.mean(senza) - statistics.mean(con)
    sd = statistics.pstdev(con + senza) or 1.0
    err = sd * math.sqrt(1 / len(con) + 1 / len(senza))
    if abs(d) < SOGLIA_T * err:
        return 0.0
    return d * len(senza) / (len(senza) + RESTRINGI)


def _prova_onesta(serie: list, per: dict) -> tuple[dict, list, list, int, int]:
    """Storia per squadra (per ogni partita giocata da X, chi della squadra mancava: era in squadra e non ha giocato)
    e, partita per partita, l'errore della previsione senza e con le sinergie viste solo nelle partite prima."""
    storia: dict = {}                                     # (x, sq) → [(fp, frozenset dei mancanti)]
    err_base, err_sin, n_usate, n_con_sinergia = [], [], 0, 0
    cum: dict = {}                                        # atleta → [somma fp, somma minuti, partite] fino a qui
    for i, (_d, sq, g, a_referto) in enumerate(serie):
        in_squadra = [a for (a, s2), (p0, p1) in per.items() if s2 == sq and p0 <= i <= p1]
        mancanti = frozenset(a for a in in_squadra if a not in a_referto and rotazione(cum, a))
        for x, (fp, _mi) in g.items():
            h = storia.get((x, sq), [])
            if len(h) >= MIN_PRIMA and mancanti:
                base = pesata([f for f, _m in h])
                tot = 0.0
                for y in mancanti:                         # la sinergia con y, solo dalle partite prima
                    tot += sinergia([f for f, m in h if y not in m], [f for f, m in h if y in m])
                tot = max(-TETTO, min(TETTO, tot))
                err_base.append(fp - base)
                err_sin.append(fp - base - tot)
                n_usate += 1
                n_con_sinergia += tot != 0
        for x, (fp, mi) in g.items():
            storia.setdefault((x, sq), []).append((fp, mancanti))
            c = cum.setdefault(x, [0.0, 0.0, 0])
            c[0] += fp; c[1] += mi; c[2] += 1
    return storia, err_base, err_sin, n_usate, n_con_sinergia


def _stampa_errori(err_base: list, err_sin: list) -> None:
    sub = [(b, c) for b, c in zip(err_base, err_sin) if b != c]
    print("   previsione                         errore medio assoluto   errore quadratico medio   distorsione")
    for nome, e in (("media pesata (/xpartita adesso)", err_base), ("media pesata + sinergie", err_sin)):
        print(f"   {nome:<35} {statistics.mean(abs(v) for v in e):>10.2f}   {math.sqrt(statistics.mean(v * v for v in e)):>22.2f}"
              f"   {statistics.mean(e):>+11.2f}")
    if sub:
        print(f"   solo le {len(sub)} partite in cui la sinergia c'era:")
        for nome, e in (("media pesata (/xpartita adesso)", [b for b, _c in sub]), ("media pesata + sinergie", [c for _b, c in sub])):
            print(f"   {nome:<35} {statistics.mean(abs(v) for v in e):>10.2f}   {math.sqrt(statistics.mean(v * v for v in e)):>22.2f}"
                  f"   {statistics.mean(e):>+11.2f}")


def _sinergie_adesso(storia: dict) -> list:
    """Le sinergie chiare su tutta la stagione: (forza, valore, x, y, squadra, partite senza, media con, media senza)."""
    trovate = []
    for (x, sq), h in storia.items():
        for y in {y for _f, m in h for y in m}:
            con = [f for f, m in h if y not in m]
            senza = [f for f, m in h if y in m]
            v = sinergia(con, senza)
            if v:
                trovate.append((abs(v), v, x, y, sq, len(senza), statistics.mean(con), statistics.mean(senza)))
    trovate.sort(reverse=True)
    return trovate


def main():
    """(v9.4.20: divisa in funzioni più piccole, stessa stampa.)"""
    s = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else config.stagione()
    serie, nomi = carica(s)
    storia, err_base, err_sin, n_usate, n_con_sinergia = _prova_onesta(serie, periodi_in_squadra(serie))
    print(f"Stagione {s}: {len(serie)} partite di squadra. Assenti: solo chi non è a referto ed era della rotazione "
          f"(almeno {MIN_MINUTI:.0f} minuti e {MIN_FP:.0f} fantapunti di media); soglia {SOGLIA_T:.0f} volte l'errore.\n")
    print(f"1. PROVA ONESTA: {n_usate} partite di giocatori con almeno un compagno assente (dalla {MIN_PRIMA + 1}ª), "
          f"in {n_con_sinergia} c'era una sinergia chiara già prima")
    if err_base:
        _stampa_errori(err_base, err_sin)
    trovate = _sinergie_adesso(storia)
    print(f"\n2. LE SINERGIE CHIARE DI ADESSO: {len(trovate)} coppie (le prime 25; tra parentesi le medie con e senza, "
          "e quante partite senza)")
    for _a, v, x, y, sq, n, mc, ms in trovate[:25]:
        print(f"   {sq:<4} quando manca {nomi.get(y, y):<24} {nomi.get(x, x):<24} {v:>+6.2f}  ({mc:.1f} → {ms:.1f}, {n} senza)")
    print("\nSe la riga «+ sinergie» non abbassa l'errore, soprattutto nelle partite in cui la sinergia c'era, non si mette.")


if __name__ == "__main__":
    connetti()
    main()
