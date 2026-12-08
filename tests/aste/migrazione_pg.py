import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""
v8.7.0 (Luca, 08/12: «l'importante è che questa cosa sia testata e simulata molteplici volte»): le aste da SQLite a
PostgreSQL. Simulazione su tanti aste.db finti fatti a caso (stati, offerte, firme, watch, pre-pareggi, vuoti, nomi
con accenti e apostrofi, buchi negli id, file del v48 senza le colonne nuove):

- import al primo avvio, e righe identiche andata e ritorno (file → Postgres → file ricreato);
- riavvio: nessun secondo import; il prossimo id dopo l'ultimo;
- letture uguali: ogni funzione di database.py sul file (com'era) e su Postgres dà lo stesso risultato;
- scritture uguali: la stessa sequenza a caso di operazioni sul file e su Postgres lascia le stesse righe;
- la «foto» del bot aste (cap libero per le offerte, slot) uguale sul file e su Postgres;
- import che fallisce (offerta senza asta, file rotto): niente a metà, il bot non parte;
- backup nuovo ripristinato (Postgres già pieno): nessun import; backup vecchio: reimporta_aste.py;
- il file non viene mai toccato (si può tornare alla versione di prima);
- più thread insieme sul pool.
"""
import hashlib
import json
import random
import shutil
import sqlite3
import tempfile
import threading
from datetime import datetime, timedelta, timezone

import psycopg2

import database as db
import pg_client as pg
import reimporta_aste
from shared import aste_sqlite as AS

pg.init_pg()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
PGURL = _os.environ["PG_URL"]
TMP = tempfile.mkdtemp()
SQUADRE = ["team01", "team02", "team03", "team04"]
NOMI = ["Nikola Jokić", "D'Angelo Russell", "Luka Dončić", "Shai Gilgeous-Alexander", "Ja Morant", "Tyrese Maxey",
        "Jalen Brunson", "Amen Thompson", "Ajay Mitchell", "Scottie Barnes", "O'Neale Royce", "Dāvis Bertāns"]


def drop():
    c = psycopg2.connect(PGURL); c.autocommit = True
    c.cursor().execute("DROP TABLE IF EXISTS aste_watch, aste_contratti, aste_offerte, aste CASCADE")
    c.close()


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def usa(modo, file=None):
    """«pg»: Postgres; «file»: il file SQLite (com'era prima della v8.7.0)."""
    if modo == "pg":
        _os.environ["PG_URL"] = PGURL
    else:
        _os.environ.pop("PG_URL", None)
    if file:
        db.DB_PATH = file


V48 = AS.SCHEMA_SQLITE
for c in ("pareggio_preimpostato TEXT,", "rifiuto_preimpostato INTEGER NOT NULL DEFAULT 0,", "giocatore_id         INTEGER,",
          "anni_automatici      INTEGER NOT NULL DEFAULT 0,", "team_firma           TEXT,", "importo_firma        INTEGER,"):
    V48 = V48.replace(c, "")
V48 = V48.replace("stagione             TEXT,\n", "stagione             TEXT\n").replace("    note_tempo           TEXT\n", "")


def file_a_caso(seme: int, vecchio: bool = False, n_max: int = 40) -> str:
    r = random.Random(seme)
    p = _os.path.join(TMP, f"aste_{seme}{'_v48' if vecchio else ''}.db")
    if _os.path.exists(p):
        _os.remove(p)
    con = sqlite3.connect(p)
    con.executescript(V48 if vecchio else AS.SCHEMA_SQLITE)
    con.execute("PRAGMA journal_mode=WAL")                         # com'è nel volume del server
    cols = AS.TABELLE[0][2] if not vecchio else [c for c in AS.TABELLE[0][2] if c not in (
        "pareggio_preimpostato", "rifiuto_preimpostato", "giocatore_id", "anni_automatici", "team_firma", "importo_firma", "note_tempo")]
    base = datetime(2026, 7, 1, tzinfo=timezone.utc)
    aid = 0
    for _ in range(r.randint(0, n_max)):
        aid += r.randint(1, 3)                                     # buchi negli id (aste cancellate a mano)
        stato = r.choice(["APERTA", "CHIUSA", "PAREGGIO", "CONCLUSA", "ANNULLATA"])
        t0 = base + timedelta(minutes=r.randint(0, 200000))
        off = r.choice([0, 0, r.randint(1, 60)])
        v = {"id": aid, "tipo": r.choice(["FA", "RFA"]), "giocatore": r.choice(NOMI) + ("" if r.random() < .7 else f" {aid}"),
             "squadra_proprietaria": r.choice([None, *SQUADRE]), "vecchio_compenso": r.choice([None, r.randint(1, 40)]),
             "canale_msg_id": r.choice([None, r.randint(1, 2 ** 40)]), "notifica_15min": r.randint(0, 1), "stato": stato,
             "offerta_corrente": off, "offerente_team_id": r.choice(SQUADRE) if off else None,
             "anni_offerti": r.choice([None, 1, 2, 3, 4]), "anni_contratto": r.choice([None, 1, 2, 3]),
             "creata_at": t0.isoformat(), "scade_at": (t0 + timedelta(hours=18)).isoformat(),
             "conclusa_at": r.choice([None, (t0 + timedelta(hours=20)).isoformat()]),
             "firmato_at": r.choice([None, (t0 + timedelta(hours=30)).isoformat()]), "stagione": r.choice([None, "2025", "2026"]),
             "pareggio_preimpostato": r.choice([None, json.dumps({"importo": r.randint(1, 30), "anni": r.randint(1, 3)})]),
             "rifiuto_preimpostato": r.choice([0, -1, 1, 2]), "giocatore_id": r.choice([None, r.randint(1, 5000)]),
             "anni_automatici": r.randint(0, 1), "team_firma": r.choice([None, *SQUADRE]),
             "importo_firma": r.choice([None, r.randint(1, 50)]),
             "note_tempo": r.choice([None, "il vincitore non ha scelto gli anni\nniente pareggio"])}
        con.execute(f"INSERT INTO aste ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [v[c] for c in cols])
        for k in range(r.randint(0, 8)):
            con.execute("INSERT INTO offerte (asta_id, team_id, importo, timestamp) VALUES (?, ?, ?, ?)",
                        (aid, r.choice(SQUADRE), r.randint(1, 60), (t0 + timedelta(minutes=k * 7)).isoformat()))
        if stato == "CONCLUSA" and r.random() < .8:
            con.execute("INSERT INTO contratti (asta_id, giocatore, team_id, importo, anni, ruolo, firmato_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (aid, v["giocatore"], r.choice(SQUADRE), r.randint(1, 50), r.randint(1, 4), r.choice([None, "PG", "C"]),
                         (t0 + timedelta(hours=30)).isoformat()))
        for gm in r.sample([101, 102, 103, 7_123_456_789, 900], r.randint(0, 3)):
            con.execute("INSERT INTO aste_watch (asta_id, gm_id) VALUES (?, ?)", (aid, gm))
    if r.random() < .3:                                             # un'offerta cancellata (annullata): buco negli id
        con.execute("DELETE FROM offerte WHERE id = (SELECT MAX(id) FROM offerte)")
    if aid and r.random() < .3:                                     # l'ultima asta cancellata a mano: il suo id non va riusato
        for t in ("offerte", "contratti", "aste_watch"):
            con.execute(f"DELETE FROM {t} WHERE asta_id = ?", (aid,))
        con.execute("DELETE FROM aste WHERE id = ?", (aid,))
    con.commit()
    con.close()                                                    # il WAL resta accanto, come sul server
    return p


def prossimo_id(f: str) -> int:
    """Il prossimo id che il file darebbe a un'asta nuova (AUTOINCREMENT: mai uno già usato)."""
    con = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
    try:
        m = con.execute("SELECT COALESCE(MAX(id), 0) FROM aste").fetchone()[0]
        s = con.execute("SELECT seq FROM sqlite_sequence WHERE name = 'aste'").fetchone()
        return max(m, s[0] if s else 0) + 1
    finally:
        con.close()


def norm(rr: dict) -> dict:
    out = dict(rr)
    out["aste"] = [AS._default_aste(AS.TABELLE[0][2], x) for x in rr["aste"]]
    return out


def pg_righe():
    c = psycopg2.connect(PGURL)
    try:
        return AS.righe_sqlite(AS.sqlite_da_pg(c))
    finally:
        c.close()


def conteggi():
    c = psycopg2.connect(PGURL)
    try:
        with c.cursor() as cur:
            return AS.conteggi_pg(cur)
    finally:
        c.close()


def letture():
    """Tutto quello che il bot legge dal database delle aste, in una forma confrontabile."""
    d = lambda x: [dict(r) for r in x] if isinstance(x, list) else (dict(x) if x is not None else None)
    ids = [a["id"] for a in db.get_all_aste()]
    out = {"tutte": db.get_all_aste(), "aperte": d(db.get_aste_aperte()), "chiuse": d(db.get_aste_chiuse()),
           "pareggio": d(db.get_aste_in_pareggio()), "rfa_in_corso": d(db.aste_rfa_in_corso()),
           "watchers_tutti": db.get_all_watchers(), "ultime_firme": db.get_ultime_firme(15)}
    for s in ("APERTA", "CHIUSA", "PAREGGIO", "CONCLUSA", "ANNULLATA"):
        out[f"stato_{s}"] = db.get_aste_per_stato(s)
    for st in ("2025", "2026"):
        out[f"rfa_{st}"] = db.get_rfa_stagione(st)
        for t in SQUADRE:
            out[f"ha_rfa_{t}_{st}"] = db.team_ha_rfa_stagione(t, st)
    for t in SQUADRE:
        out[f"cap_{t}"] = int(db.get_cap_virtuale(t))
        out[f"slot_{t}"] = int(db.get_slot_virtuali(t))
        out[f"rfa_prop_{t}"] = d(db.get_rfa_proprietario(t))
        out[f"vincenti_{t}"] = d(db.get_offerte_vincenti_team(t))
    for i in ids:
        a = db.get_asta(i)
        out[f"asta_{i}"] = dict(a)
        out[f"offerte_{i}"] = d(db.get_offerte(i))
        out[f"watch_{i}"] = sorted(db.get_watchers(i))
        out[f"rifiuto_{i}"] = db.get_rifiuto_preimpostato(i)
        out[f"pareggio_{i}"] = db.get_pareggio_preimpostato(i)
        out[f"notifica_{i}"] = db.notifica_15min_inviata(i)
        out[f"preview_{i}"] = db.preview_annulla_ultima_offerta(i)
        out[f"in_asta_{i}"] = db.giocatore_gia_in_asta(a["giocatore"])
        out[f"rfa_gioc_{i}"] = db.rfa_giocatore_stagione(a["giocatore_id"], a["giocatore"], a["stagione"] or "2026")
        for gm in (101, 900):
            out[f"segue_{i}_{gm}"] = db.is_watching(i, gm)
    out["nessuna"] = (db.get_asta(999999), db.get_rifiuto_preimpostato(999999), db.get_pareggio_preimpostato(999999),
                      db.notifica_15min_inviata(999999), db.preview_annulla_ultima_offerta(999999))
    return json.loads(json.dumps(out, default=str, sort_keys=True))


def scritture(seme: int, n: int = 40) -> list:
    """Una sequenza a caso di operazioni (sempre la stessa per lo stesso seme): → i valori restituiti."""
    r = random.Random(seme * 7919)
    ora = datetime(2026, 12, 8, 2, 0, tzinfo=timezone.utc)
    esiti = []
    for k in range(n):
        ids = [a["id"] for a in db.get_all_aste()]
        t = (ora + timedelta(minutes=k)).isoformat()
        op = r.choice(["crea", "offerta", "chiudi", "anni", "concludi", "annulla", "watch", "unwatch", "rifiuto",
                       "pareggio", "nopareggio", "annulla_offerta", "annulla_firma", "riapri", "scadenza", "canale",
                       "notifica", "proprietario", "contratto"] if ids else ["crea"])
        i = r.choice(ids) if ids else None
        if op == "crea":
            esiti.append(("crea", db.crea_asta(r.choice(["FA", "RFA"]), r.choice(NOMI), r.choice([None, *SQUADRE]), t,
                                              (ora + timedelta(hours=18)).isoformat(), r.choice([None, 5]), "2026",
                                              r.choice([None, r.randint(1, 5000)]))))
        elif op == "offerta":
            tm_, imp = r.choice(SQUADRE), r.randint(1, 80)
            db.registra_offerta(i, tm_, imp, t); db.aggiorna_offerta(i, tm_, imp, (ora + timedelta(hours=18, minutes=k)).isoformat())
        elif op == "chiudi":
            db.chiudi_asta(i, t)
        elif op == "anni":
            db.set_anni_offerti(i, r.randint(1, 4), r.random() < .5)
        elif op == "concludi":
            db.concludi_asta(i, r.randint(1, 3), t, r.choice(SQUADRE), r.randint(1, 40), r.choice([None, ["a", "b"]]))
        elif op == "annulla":
            db.annulla_asta(i)
        elif op == "watch":
            db.add_watch(i, r.choice([101, 102, 7_123_456_789])); db.add_watch(i, 101)
        elif op == "unwatch":
            db.remove_watch(i, 101)
        elif op == "rifiuto":
            db.set_rifiuto_preimpostato(i, r.choice([0, -1, 2]))
        elif op == "pareggio":
            db.set_pareggio_preimpostato(i, r.randint(1, 30), r.randint(1, 3))
        elif op == "nopareggio":
            db.clear_pareggio_preimpostato(i)
        elif op == "annulla_offerta":
            esiti.append(("annulla_offerta", db.annulla_ultima_offerta(i)))
        elif op == "annulla_firma":
            db.annulla_firma(i, t)
        elif op == "riapri":
            db.riapri_asta(i, t)
        elif op == "scadenza":
            db.set_scade_at(i, t)
        elif op == "canale":
            db.set_canale_msg_id(i, r.randint(1, 2 ** 40))
        elif op == "notifica":
            db.segna_notifica_15min(i)
        elif op == "proprietario":
            db.set_squadra_proprietaria(i, r.choice(SQUADRE))
        elif op == "contratto":
            db.registra_contratto(i, "Qualcuno", r.choice(SQUADRE), r.randint(1, 30), r.randint(1, 3), r.choice([None, "SF"]), t)
    esiti.append(("offerte_24h", {tm_: db.get_offerte_team_24h(tm_) for tm_ in SQUADRE}))
    return json.loads(json.dumps(esiti, default=str))


# ── 1. tanti file a caso: import, andata e ritorno, riavvio, letture e scritture uguali ─────────────────────────
SEMI = int(_os.environ.get("ASTE_SIM_N", 40))
BASE = int(_os.environ.get("ASTE_SIM_BASE", 0))       # per ripetere la simulazione su altri file: ASTE_SIM_BASE=1000
import_ok = ritorno_ok = riavvio_ok = id_ok = letture_ok = scritture_ok = file_intatto = 0
for k_ in range(SEMI):
    seme = BASE + k_
    vecchio = seme % 4 == 3
    f = file_a_caso(seme, vecchio)
    hash_prima = sha(f)
    atteso_id = prossimo_id(f)
    attese = norm(AS.righe_sqlite(f))
    drop(); usa("pg", f)
    db.init_db()                                                   # primo avvio: l'import
    n = conteggi()
    import_ok += n == {k: len(v) for k, v in attese.items()}
    ritorno_ok += pg_righe() == attese
    db.init_db()                                                   # riavvio: nessun secondo import
    riavvio_ok += conteggi() == n
    if k_ < 25:
        copia = _os.path.join(TMP, f"copia_{seme}.db")
        s_ = sqlite3.connect(f"file:{f}?mode=ro", uri=True); d_ = sqlite3.connect(copia); s_.backup(d_); d_.close(); s_.close()
        usa("file", copia); db.init_db()                           # il file com'era: anche le colonne del v48
        l_file = letture()
        usa("pg", f)
        l_pg = letture()
        letture_ok += l_file == l_pg
        if l_file != l_pg:
            diff = [k for k in l_file if l_file.get(k) != l_pg.get(k)][:5]
            print("   letture diverse, seme", seme, diff, [(l_file.get(k), l_pg.get(k)) for k in diff[:1]])
        usa("file", copia); e_file = scritture(seme); r_file = AS.righe_sqlite(copia)
        atteso_id = prossimo_id(copia)
        usa("pg", f); e_pg = scritture(seme); r_pg = pg_righe()
        uguali = e_file == e_pg and norm(r_file) == r_pg
        scritture_ok += uguali
        if not uguali:
            print("   scritture diverse, seme", seme, e_file == e_pg, [k for k in r_pg if norm(r_file)[k] != r_pg[k]])
        usa("pg", f)
        prossimo = db.crea_asta("FA", "Prossimo", None, "2026-12-08T00:00:00+00:00", "2026-12-09T00:00:00+00:00")
        id_ok += prossimo == atteso_id
    else:
        usa("pg", f)
        prossimo = db.crea_asta("FA", "Prossimo", None, "2026-12-08T00:00:00+00:00", "2026-12-09T00:00:00+00:00")
        id_ok += prossimo == atteso_id
    file_intatto += sha(f) == hash_prima
ok(import_ok == SEMI, f"{import_ok}/{SEMI} file a caso (uno su quattro del v48, senza le colonne nuove): importati, conteggi giusti")
ok(ritorno_ok == SEMI, f"{ritorno_ok}/{SEMI} andata e ritorno: il file ricreato da Postgres ha le stesse righe, colonna per colonna")
ok(riavvio_ok == SEMI, f"{riavvio_ok}/{SEMI} riavvio: nessun secondo import")
ok(id_ok == SEMI, f"{id_ok}/{SEMI} la prossima asta prende lo stesso id che le darebbe il file: mai uno già usato, anche da un'asta cancellata (i bottoni vecchi nel canale)")
ok(letture_ok == 25, f"{letture_ok}/25 letture: ogni funzione del database uguale sul file e su Postgres")
ok(scritture_ok == 25, f"{scritture_ok}/25 scritture: 40 operazioni a caso uguali sul file e su Postgres (righe e risultati)")
ok(file_intatto == SEMI, f"{file_intatto}/{SEMI} il file aste.db non viene mai toccato (si può tornare alla versione di prima)")

# ── 2. la «foto» del bot aste: cap libero per le offerte e slot, sul file e su Postgres ─────────────────────────
from handlers import offerte as OFF
import teams as TM
foto_ok = 0
for seme in range(100, 110):
    f = file_a_caso(seme)
    copia = _os.path.join(TMP, f"foto_{seme}.db"); shutil.copy(f, copia)
    if _os.path.exists(f + "-wal"):
        shutil.copy(f + "-wal", copia + "-wal")
    usa("file", copia); db.init_db()
    a = {t: (OFF._cap_libero(t), TM.check_slot_virtuale(t, 0), TM.check_slot_virtuale(t, 2)) for t in SQUADRE}
    drop(); usa("pg", f); db.init_db()
    b = {t: (OFF._cap_libero(t), TM.check_slot_virtuale(t, 0), TM.check_slot_virtuale(t, 2)) for t in SQUADRE}
    foto_ok += a == b
ok(foto_ok == 10, f"{foto_ok}/10 la foto del bot aste (cap libero per le offerte, slot) uguale col file e con Postgres")

# ── 3. casi limite: niente file, file vuoto, import che fallisce ───────────────────────────────────────────────
drop(); usa("pg", _os.path.join(TMP, "non_esiste.db")); db.init_db()
ok(conteggi() == {"aste": 0, "offerte": 0, "contratti": 0, "aste_watch": 0}, "niente file (server nuovo): tabelle vuote, nessun errore")
vuoto = _os.path.join(TMP, "vuoto.db"); open(vuoto, "wb").close()
drop(); usa("pg", vuoto); db.init_db()
ok(sum(conteggi().values()) == 0, "file di 0 byte: niente da importare")
solo_schema = _os.path.join(TMP, "solo_schema.db"); sqlite3.connect(solo_schema).executescript(AS.SCHEMA_SQLITE)
drop(); usa("pg", solo_schema); db.init_db()
ok(sum(conteggi().values()) == 0, "file senza aste: tabelle vuote")
import contextlib, logging
logging.disable(logging.CRITICAL)                                  # gli errori qui sotto sono voluti
rotto = file_a_caso(200, n_max=20)                                 # v8.7.1: come sul server, righe di aste cancellate a mano
con = sqlite3.connect(rotto); con.execute("PRAGMA foreign_keys=OFF")
_ids = [r[0] for r in con.execute("SELECT id FROM aste")]
con.execute("INSERT INTO offerte (asta_id, team_id, importo, timestamp) VALUES (987654, 'team08', 10, '2026-07-06T08:01:15+00:00')")
con.execute("INSERT INTO aste_watch (asta_id, gm_id) VALUES (987654, 824662437)")
con.execute("INSERT INTO aste_watch (asta_id, gm_id) VALUES (987655, 275627073)")
con.execute("INSERT INTO contratti (asta_id, giocatore, team_id, importo, anni, firmato_at) VALUES (987656, 'X', 'team01', 1, 1, '2026-07-01')")
if _ids:
    con.execute("UPDATE aste SET offerta_corrente = '12', vecchio_compenso = 7.0 WHERE id = ?", (_ids[0],))   # SQLite: testo e decimali
    con.execute("DELETE FROM aste_watch WHERE asta_id = ?", (_ids[0],))           # v8.7.2: «segui» messi fuori ordine (com'è sul server)
    for gm in (900, 103, 101):
        con.execute("INSERT INTO aste_watch (asta_id, gm_id) VALUES (?, ?)", (_ids[0], gm))
    if len(_ids) > 1:
        con.execute("INSERT OR IGNORE INTO aste_watch (asta_id, gm_id) VALUES (?, 555)", (_ids[1],))
        con.execute("INSERT OR IGNORE INTO aste_watch (asta_id, gm_id) VALUES (?, 554)", (_ids[0],))
con.commit(); con.close()
attese_r = AS.leggi_file(rotto)
drop(); usa("pg", rotto); db.init_db()
ok(conteggi() == attese_r["attesi"] and {k: len(v) for k, v in attese_r["orfane"].items() if v} == {"offerte": 1, "aste_watch": 2, "contratti": 1},
   f"righe di aste che non ci sono più (un'offerta, due «segui», una firma): l'import va, senza di loro {attese_r['attesi']}")
ok(pg_righe() == AS._in_ordine(attese_r["righe"]), "e il resto identico, anche i numeri scritti come testo o decimali nel file")
c_ = psycopg2.connect(PGURL)
try:
    _np = AS.importa(rotto, c_, svuota=True, prova=True)
    _prova_ok = _np["orfane"] == {"offerte": 1, "aste_watch": 2, "contratti": 1}
finally:
    c_.close()
ok(_prova_ok and pg_righe() == AS._in_ordine(attese_r["righe"]), "la prova generale (anche coi «segui» fuori ordine come sul server, v8.7.2) (prova=True): fa tutto, confronta e poi annulla, Postgres com'era")
import subprocess
AS_FILE = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), "shared", "aste_sqlite.py")
drop()
_out = subprocess.run([_sys.executable, AS_FILE, rotto], capture_output=True, text=True, env={**_os.environ, "PG_URL": PGURL})
ok(_out.returncode == 0 and "Prova passata" in _out.stdout and _out.stdout.count("⚠️") == 4 and sum(conteggi().values()) == 0 if AS.pg_ha_aste(psycopg2.connect(PGURL).cursor()) else
   _out.returncode == 0 and "Prova passata" in _out.stdout and _out.stdout.count("⚠️") == 4,
   f"python3 aste_sqlite.py (la prova da lanciare sul server prima del deploy): passa, elenca le 4 righe orfane, non lascia niente {_out.stdout[-300:]} {_out.stderr[-300:]}")
con = sqlite3.connect(rotto); con.execute("UPDATE aste SET offerta_corrente = 'dieci' WHERE id = (SELECT MIN(id) FROM aste)"); con.commit(); con.close()
drop(); usa("pg", rotto)
try:
    db.init_db(); _e = None
except Exception as err:
    _e = err
ok(_e is not None and sum(conteggi().values()) == 0,
   f"un numero che non è un numero: l'import fallisce, il bot non parte e in Postgres non resta niente a metà ({type(_e).__name__})")
_out = subprocess.run([_sys.executable, AS_FILE, rotto], capture_output=True, text=True, env={**_os.environ, "PG_URL": PGURL})
ok(_out.returncode == 1 and "NON passa" in _out.stdout, "e la prova generale lo dice prima")
spazzatura = _os.path.join(TMP, "spazzatura.db"); open(spazzatura, "wb").write(bytes(random.Random(1).randrange(256) for _ in range(5000)))
drop(); usa("pg", spazzatura)
try:
    db.init_db(); _e = None
except Exception as err:
    _e = err
ok(_e is not None and sum(conteggi().values()) == 0, f"file rotto: errore, niente a metà ({type(_e).__name__})")

# ── 4. backup e ripristino ──────────────────────────────────────────────────────────────────────────────────────
f1, f2 = file_a_caso(301), file_a_caso(302)
drop(); usa("pg", f1); db.init_db()
r1 = pg_righe()
usa("pg", f2); db.init_db()
ok(pg_righe() == r1, "backup nuovo ripristinato (le aste già in Postgres) e un aste.db diverso nel volume: nessun import, Postgres resta com'è")
import io
with contextlib.redirect_stdout(io.StringIO()):
    _r = reimporta_aste.main([f2])
ok(_r == 1 and pg_righe() == r1, "reimporta_aste senza --sostituisci su tabelle piene: no, niente cambia")
with contextlib.redirect_stdout(io.StringIO()):
    _r = reimporta_aste.main([f2, "--sostituisci"])
ok(_r == 0 and pg_righe() == norm(AS.righe_sqlite(f2)),
   "reimporta_aste --sostituisci (backup di prima della v8.7.0): le aste sono quelle del file")
with contextlib.redirect_stdout(io.StringIO()):
    _r = reimporta_aste.main([rotto, "--sostituisci"])
ok(_r == 1 and pg_righe() == norm(AS.righe_sqlite(f2)),
   "reimporta_aste con un file sbagliato: errore e le aste di prima restano tutte")
usa("pg", f2)
_n = db.crea_asta("FA", "Dopo il reimport", None, "2026-12-08T00:00:00+00:00", "2026-12-09T00:00:00+00:00")
ok(_n == prossimo_id(f2), "dopo il reimport gli id ripartono da dove era arrivato il file")
# il backup del bot aste (/backup_ora) e il file ricreato: si riapre e si reimporta uguale
import scheduler as SCH
import zipfile
z = zipfile.ZipFile(io.BytesIO(SCH._crea_backup_zip()))
dentro = _os.path.join(TMP, "dal_backup.db"); open(dentro, "wb").write(z.read("data/aste.db"))
ok(AS.righe_sqlite(dentro) == pg_righe() and sqlite3.connect(dentro).execute("PRAGMA integrity_check").fetchone()[0] == "ok",
   "/backup_ora: data/aste.db ricreato da Postgres, integro e con tutte le righe")
prima = pg_righe()
id_dentro = prossimo_id(dentro)
drop(); usa("pg", dentro); db.init_db()
ok(pg_righe() == prima, "e da quel file, su un Postgres vuoto, si torna alle stesse aste")
ok(id_dentro == _n + 1 and db.crea_asta("FA", "Ancora", None, "2026-12-08T00:00:00+00:00", "2026-12-09T00:00:00+00:00") == _n + 1,
   "il file ricreato si porta dietro il contatore degli id: andata e ritorno, la prossima asta è sempre la stessa")
db.annulla_asta(_n + 1)
c_ = psycopg2.connect(PGURL); c_.cursor().execute("DELETE FROM aste WHERE id = %s", (_n + 1,)); c_.commit(); c_.close()
z2 = zipfile.ZipFile(io.BytesIO(SCH._crea_backup_zip())); f3 = _os.path.join(TMP, "dopo_cancellata.db"); open(f3, "wb").write(z2.read("data/aste.db"))
ok(prossimo_id(f3) == _n + 2, "anche dopo un'asta cancellata in Postgres: nel file ricreato il suo id non torna")
con = sqlite3.connect(dentro)
ok([r[1] for r in con.execute("PRAGMA table_info(aste)")] == AS.TABELLE[0][2]
   and {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")} >= {"aste", "offerte", "contratti", "aste_watch"},
   "il file ricreato ha le stesse tabelle e colonne di sempre (strumenti vecchi e prova generale)")
con.close()

logging.disable(logging.NOTSET)

# ── 5. il vecchio codice legge il file ricreato (ritorno alla versione di prima con un backup nuovo) ────────────
usa("file", dentro)
ok(len(db.get_all_aste()) == len(prima["aste"]) and db.get_cap_virtuale("team01") >= 0, "il file ricreato si usa come prima, senza Postgres")

# ── 6. più thread insieme (il pool) e connessioni usate senza «with» ───────────────────────────────────────────
drop(); usa("pg", _os.path.join(TMP, "non_esiste.db")); db.init_db()
aid = db.crea_asta("FA", "Gara", None, "2026-12-08T00:00:00+00:00", "2026-12-09T00:00:00+00:00")
errori = []
def offre(k):
    try:
        for j in range(20):
            db.registra_offerta(aid, SQUADRE[k % 4], k * 100 + j, f"2026-12-08T00:{k:02d}:{j:02d}+00:00")
            db.get_asta(aid); db.get_cap_virtuale(SQUADRE[k % 4])
    except Exception as err:
        errori.append(err)
th = [threading.Thread(target=offre, args=(k,)) for k in range(4)]
[t.start() for t in th]; [t.join() for t in th]
ok(not errori and len(db.get_offerte(aid)) == 80, f"4 thread insieme, 80 offerte: tutte registrate, nessun errore del pool {errori[:1]}")
for _ in range(30):
    db.get_conn().execute("SELECT 1 FROM contratti WHERE asta_id=?", (aid,)).fetchone()
ok(db.get_asta(aid)["id"] == aid, "30 connessioni usate senza «with»: tornano al pool da sole")

drop()
shutil.rmtree(TMP, ignore_errors=True)
