"""
Le aste su PostgreSQL e il file SQLite di sempre (v8.7.0, Luca 19/11 e 08/12).

Il bot aste teneva aste, offerte, firme e «segui» in un file SQLite (`/data/aste.db`). Dalla v8.7.0 stanno nel database
principale, con lo stesso schema e gli stessi nomi di colonna; le tabelle hanno il prefisso `aste` (in Postgres
`contratti` c'è già):

    SQLite        PostgreSQL
    aste          aste
    offerte       aste_offerte
    contratti     aste_contratti
    aste_watch    aste_watch

Le date restano testo ISO, come nel file: cambiare tipo vorrebbe dire toccare ogni handler che le legge, e il
confronto fra testi ISO funziona come prima.

Qui, per tutti e due i bot (aste e principale):
- `SCHEMA_SQLITE`: lo schema del file com'è oggi (anche le colonne aggiunte negli anni), per ricrearlo uguale;
- `crea_pg(cur)`: le tabelle in Postgres (idempotente);
- `pg_ha_aste(cur)`: le tabelle in Postgres ci sono già (dopo la v8.7.0);
- `importa(percorso, conn)`: dal file a Postgres, in una transazione, coi conteggi controllati; solo su tabelle vuote;
- `sqlite_da_pg(conn)`: il file SQLite ricreato da Postgres (backup `db/aste.db`, controlli, prova generale).
"""
import os
import sqlite3
import tempfile

# (tabella nel file, tabella in Postgres, colonne nell'ordine del file)
TABELLE = [
    ("aste", "aste", ["id", "tipo", "giocatore", "squadra_proprietaria", "vecchio_compenso", "canale_msg_id",
                      "notifica_15min", "stato", "offerta_corrente", "offerente_team_id", "anni_offerti",
                      "anni_contratto", "creata_at", "scade_at", "conclusa_at", "firmato_at", "stagione",
                      "pareggio_preimpostato", "rifiuto_preimpostato", "giocatore_id", "anni_automatici", "team_firma",
                      "importo_firma", "note_tempo"]),
    ("offerte", "aste_offerte", ["id", "asta_id", "team_id", "importo", "timestamp"]),
    ("contratti", "aste_contratti", ["id", "asta_id", "giocatore", "team_id", "importo", "anni", "ruolo", "firmato_at"]),
    ("aste_watch", "aste_watch", ["asta_id", "gm_id"]),
]
PG_DI = {s: p for s, p, _c in TABELLE}

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS aste (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo                 TEXT    NOT NULL CHECK(tipo IN ('RFA','FA')),
    giocatore            TEXT    NOT NULL,
    squadra_proprietaria TEXT,
    vecchio_compenso     INTEGER,
    canale_msg_id        INTEGER,
    notifica_15min       INTEGER NOT NULL DEFAULT 0,
    stato                TEXT    NOT NULL DEFAULT 'APERTA'
                                 CHECK(stato IN ('APERTA','CHIUSA','PAREGGIO','CONCLUSA','ANNULLATA')),
    offerta_corrente     INTEGER NOT NULL DEFAULT 0,
    offerente_team_id    TEXT,
    anni_offerti         INTEGER,
    anni_contratto       INTEGER,
    creata_at            TEXT    NOT NULL,
    scade_at             TEXT    NOT NULL,
    conclusa_at          TEXT,
    firmato_at           TEXT,
    stagione             TEXT,
    pareggio_preimpostato TEXT,
    rifiuto_preimpostato INTEGER NOT NULL DEFAULT 0,
    giocatore_id         INTEGER,
    anni_automatici      INTEGER NOT NULL DEFAULT 0,
    team_firma           TEXT,
    importo_firma        INTEGER,
    note_tempo           TEXT
);
CREATE TABLE IF NOT EXISTS offerte (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    asta_id   INTEGER NOT NULL REFERENCES aste(id),
    team_id   TEXT    NOT NULL,
    importo   INTEGER NOT NULL,
    timestamp TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS contratti (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    asta_id    INTEGER NOT NULL REFERENCES aste(id),
    giocatore  TEXT    NOT NULL,
    team_id    TEXT    NOT NULL,
    importo    INTEGER NOT NULL,
    anni       INTEGER NOT NULL,
    ruolo      TEXT    DEFAULT NULL,
    firmato_at TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS aste_watch (
    asta_id INTEGER NOT NULL REFERENCES aste(id),
    gm_id   INTEGER NOT NULL,
    PRIMARY KEY (asta_id, gm_id)
);
CREATE INDEX IF NOT EXISTS idx_aste_stato   ON aste(stato);
CREATE INDEX IF NOT EXISTS idx_offerte_asta ON offerte(asta_id);
CREATE INDEX IF NOT EXISTS idx_watch_asta   ON aste_watch(asta_id);
"""

SCHEMA_PG = [
    """CREATE TABLE IF NOT EXISTS aste (
        id                   SERIAL PRIMARY KEY,
        tipo                 TEXT    NOT NULL CHECK (tipo IN ('RFA','FA')),
        giocatore            TEXT    NOT NULL,
        squadra_proprietaria TEXT,
        vecchio_compenso     INTEGER,
        canale_msg_id        BIGINT,
        notifica_15min       INTEGER NOT NULL DEFAULT 0,
        stato                TEXT    NOT NULL DEFAULT 'APERTA'
                                     CHECK (stato IN ('APERTA','CHIUSA','PAREGGIO','CONCLUSA','ANNULLATA')),
        offerta_corrente     INTEGER NOT NULL DEFAULT 0,
        offerente_team_id    TEXT,
        anni_offerti         INTEGER,
        anni_contratto       INTEGER,
        creata_at            TEXT    NOT NULL,
        scade_at             TEXT    NOT NULL,
        conclusa_at          TEXT,
        firmato_at           TEXT,
        stagione             TEXT,
        pareggio_preimpostato TEXT,
        rifiuto_preimpostato INTEGER NOT NULL DEFAULT 0,
        giocatore_id         INTEGER,
        anni_automatici      INTEGER NOT NULL DEFAULT 0,
        team_firma           TEXT,
        importo_firma        INTEGER,
        note_tempo           TEXT)""",
    """CREATE TABLE IF NOT EXISTS aste_offerte (
        id        SERIAL PRIMARY KEY,
        asta_id   INTEGER NOT NULL REFERENCES aste(id),
        team_id   TEXT    NOT NULL,
        importo   INTEGER NOT NULL,
        timestamp TEXT    NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS aste_contratti (
        id         SERIAL PRIMARY KEY,
        asta_id    INTEGER NOT NULL REFERENCES aste(id),
        giocatore  TEXT    NOT NULL,
        team_id    TEXT    NOT NULL,
        importo    INTEGER NOT NULL,
        anni       INTEGER NOT NULL,
        ruolo      TEXT    DEFAULT NULL,
        firmato_at TEXT    NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS aste_watch (
        asta_id INTEGER NOT NULL REFERENCES aste(id),
        gm_id   BIGINT  NOT NULL,
        PRIMARY KEY (asta_id, gm_id))""",
    "CREATE INDEX IF NOT EXISTS idx_aste_stato ON aste (stato)",
    "CREATE INDEX IF NOT EXISTS idx_aste_offerte_asta ON aste_offerte (asta_id)",
    "CREATE INDEX IF NOT EXISTS idx_aste_watch_asta ON aste_watch (asta_id)",
]


class ImportNonRiuscito(Exception):
    pass


def crea_pg(cur) -> None:
    for sql in SCHEMA_PG:
        cur.execute(sql)


def pg_ha_aste(cur) -> bool:
    """Le tabelle delle aste ci sono in Postgres (cioè il bot aste è già della v8.7.0 o dopo)."""
    cur.execute("SELECT to_regclass('public.aste') IS NOT NULL AND to_regclass('public.aste_offerte') IS NOT NULL")
    return bool(_primo(cur.fetchone()))


def _primo(r):
    if r is None:
        return None
    return list(r.values())[0] if isinstance(r, dict) else r[0]


def fonte(cur, percorso: str | None) -> str | None:
    """Per chi legge le aste da fuori (bot principale): «pg» se le aste sono in Postgres, «file» se ci sono solo nel
    vecchio file (bot aste non ancora aggiornato, o non ancora ripartito dopo il deploy), None se non ci sono.
    Postgres con le tabelle ma vuote e il file pieno = import non ancora fatto: vale il file."""
    if pg_ha_aste(cur):
        cur.execute("SELECT EXISTS (SELECT 1 FROM aste)")
        if _primo(cur.fetchone()) or not (percorso and os.path.isfile(percorso)):
            return "pg"
    return "file" if percorso and os.path.isfile(percorso) else None


def conteggi_pg(cur) -> dict[str, int]:
    out = {}
    for s, p, _c in TABELLE:
        cur.execute(f"SELECT count(*) FROM {p}")
        out[s] = int(_primo(cur.fetchone()))
    return out


def _colonne_sqlite(con, tabella) -> list[str]:
    return [r[1] for r in con.execute(f"PRAGMA table_info({tabella})")]


def _apri_sqlite(percorso: str) -> sqlite3.Connection:
    """Il file in sola lettura. In WAL (com'è nel volume) serve scrivere il -shm: se non si può, una copia."""
    try:
        con = sqlite3.connect(f"file:{percorso}?mode=ro", uri=True, timeout=10)
        con.execute("SELECT count(*) FROM sqlite_master").fetchone()
        return con
    except sqlite3.Error:
        src = sqlite3.connect(percorso, timeout=10)
        dst = sqlite3.connect(":memory:")
        src.backup(dst)
        src.close()
        return dst


# Le colonne intere: SQLite accetta anche testo o decimali (affinità di tipo), Postgres no
INTERE = {"id", "vecchio_compenso", "canale_msg_id", "notifica_15min", "offerta_corrente", "anni_offerti", "anni_contratto",
          "rifiuto_preimpostato", "giocatore_id", "anni_automatici", "importo_firma", "asta_id", "importo", "anni", "gm_id"}


def _intero(v):
    if v is None or isinstance(v, bool) or isinstance(v, int):
        return v
    if isinstance(v, float) and v == int(v):
        return int(v)
    if isinstance(v, str) and v.strip().lstrip("-").replace(".", "", 1).isdigit() and float(v) == int(float(v)):
        return int(float(v))
    raise ImportNonRiuscito(f"valore non intero: {v!r}")


def leggi_file(percorso: str) -> dict:
    """Il file pronto per Postgres: {righe, attesi, orfane, seq}. Le righe di offerte, firme e «segui» di aste che non
    esistono più (cancellate a mano dal file: SQLite non controllava i riferimenti) non si importano: sono in
    `orfane`, da scrivere nel log (v8.7.1, Luca 08/12: un'offerta e quattro «segui» di aste cancellate a luglio)."""
    src = _apri_sqlite(percorso)
    try:
        righe, seq, orfane = {}, {}, {}
        try:                                       # AUTOINCREMENT: gli id già usati (anche di righe cancellate) non tornano
            seq = {n: int(v) for n, v in src.execute("SELECT name, seq FROM sqlite_sequence")}
        except sqlite3.Error:
            pass
        for s, _p, cols in TABELLE:
            presenti = _colonne_sqlite(src, s)
            if not presenti:                                 # tabella che non c'è (file vecchissimo o vuoto)
                righe[s] = []
                continue
            sel = ", ".join(c if c in presenti else f"NULL AS {c}" for c in cols)
            righe[s] = src.execute(f"SELECT {sel} FROM {s} ORDER BY rowid").fetchall()
    finally:
        src.close()
    for s, _p, cols in TABELLE:                              # gli interi come interi
        idx = [k for k, c in enumerate(cols) if c in INTERE]
        righe[s] = [tuple(_intero(v) if k in idx else v for k, v in enumerate(r)) for r in righe[s]]
    righe["aste"] = [_default_aste(TABELLE[0][2], r) for r in righe["aste"]]
    ids = {r[0] for r in righe["aste"]}
    for s, _p, cols in TABELLE[1:]:
        k = cols.index("asta_id")
        orfane[s] = [r for r in righe[s] if r[k] not in ids]
        righe[s] = [r for r in righe[s] if r[k] in ids]
    return {"righe": righe, "attesi": {s: len(v) for s, v in righe.items()}, "orfane": orfane, "seq": seq}


def importa(percorso: str, conn, svuota: bool = False, prova: bool = False) -> dict[str, int]:
    """Copia il file SQLite nelle tabelle Postgres (vuote) in **una transazione**: le righe con gli stessi id (senza
    le orfane, leggi_file), poi le sequenze allineate, poi il controllo dei conteggi; se qualcosa non torna, ROLLBACK
    e l'errore. `conn`: connessione psycopg2 (il commit lo fa questa funzione). `svuota`: prima svuota le tabelle,
    nella stessa transazione (reimporta_aste.py). `prova`: fa tutto e poi ROLLBACK (la prova generale sui dati veri,
    python3 aste_sqlite.py). → i conteggi importati, e in «orfane» le righe lasciate fuori."""
    f = leggi_file(percorso)
    righe, attesi, seq = f["righe"], f["attesi"], f["seq"]
    try:
        with conn.cursor() as cur:
            crea_pg(cur)
            if svuota:
                cur.execute("TRUNCATE aste_watch, aste_contratti, aste_offerte, aste RESTART IDENTITY")
            prima = conteggi_pg(cur)
            if any(prima.values()):
                raise ImportNonRiuscito(f"le tabelle delle aste in Postgres non sono vuote: {prima}")
            from psycopg2.extras import execute_values
            for s, p, cols in TABELLE:
                if righe[s]:
                    execute_values(cur, f"INSERT INTO {p} ({', '.join(cols)}) VALUES %s", righe[s], page_size=500)
            for s, p, cols in TABELLE:
                if "id" in cols:                   # il prossimo id: dopo il più alto mai usato nel file (sqlite_sequence)
                    cur.execute(f"SELECT setval(pg_get_serial_sequence('{p}', 'id'), GREATEST(COALESCE(MAX(id), 0), %s) + 1, false) FROM {p}",
                                (seq.get(s, 0),))
            dopo = conteggi_pg(cur)
            if dopo != attesi:
                raise ImportNonRiuscito(f"i conteggi non tornano: nel file {attesi}, in Postgres {dopo}")
            if prova:                              # stesso ordine dai due lati: per chiave (v8.7.2: i «segui» nel file
                ritorno = _in_ordine(righe_sqlite(sqlite_da_pg(conn)))   # sono nell'ordine in cui sono stati messi)
                righe = _in_ordine(righe)
                if ritorno != righe:
                    diverse = [s for s in righe if ritorno[s] != righe[s]]
                    raise ImportNonRiuscito(f"andata e ritorno diversi nelle tabelle {diverse}")
        if prova:
            conn.rollback()
        else:
            conn.commit()
        return {**dopo, "orfane": {s: len(v) for s, v in f["orfane"].items() if v}, "righe_orfane": f["orfane"]}
    except Exception:
        conn.rollback()
        raise


def _in_ordine(rr: dict) -> dict:
    """Le righe di ogni tabella ordinate per chiave (id; per aste_watch asta e GM), per confrontarle."""
    return {s: sorted(v, key=lambda r: (r[0], r[1]) if s == "aste_watch" else (r[0],)) for s, v in rr.items()}


def _default_aste(cols, r):
    r = list(r)
    for nome, val in (("notifica_15min", 0), ("rifiuto_preimpostato", 0), ("anni_automatici", 0),
                      ("offerta_corrente", 0), ("stato", "APERTA")):
        i = cols.index(nome)
        if r[i] is None:
            r[i] = val
    return tuple(r)


def sqlite_da_pg(conn) -> bytes:
    """Il file SQLite ricreato da Postgres: stesse tabelle, colonne e righe del vecchio aste.db (journal normale, un
    file solo). Legge soltanto."""
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "aste.db")
        dst = sqlite3.connect(f)
        try:
            dst.executescript(SCHEMA_SQLITE)
            with conn.cursor() as cur:
                for s, p, cols in TABELLE:
                    cur.execute(f"SELECT {', '.join(cols)} FROM {p} ORDER BY {'id' if 'id' in cols else 'asta_id, gm_id'}")
                    rr = [tuple(r.values()) if isinstance(r, dict) else tuple(r) for r in cur.fetchall()]
                    if rr:
                        dst.executemany(f"INSERT INTO {s} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", rr)
                    if "id" in cols:                   # il contatore degli id com'è in Postgres (mai riusare un id)
                        cur.execute(f"SELECT pg_get_serial_sequence('{p}', 'id')")
                        sq = _primo(cur.fetchone())
                        cur.execute(f"SELECT last_value, is_called FROM {sq}")
                        r = cur.fetchone()
                        lv, chiamata = (r["last_value"], r["is_called"]) if isinstance(r, dict) else r
                        usato = int(lv) if chiamata else int(lv) - 1
                        if usato > 0:
                            dst.execute("DELETE FROM sqlite_sequence WHERE name = ?", (s,))
                            dst.execute("INSERT INTO sqlite_sequence (name, seq) VALUES (?, ?)", (s, usato))
            dst.commit()
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("aste.db ricreato da Postgres: integrity_check non ok")
        finally:
            dst.close()
        with open(f, "rb") as fh:
            return fh.read()


def righe_sqlite(percorso_o_byte) -> dict[str, list[tuple]]:
    """Tutte le righe di un aste.db (file o bytes), tabella per tabella, colonne nell'ordine di TABELLE: per i confronti."""
    if isinstance(percorso_o_byte, (bytes, bytearray)):
        con = sqlite3.connect(":memory:")
        con.deserialize(bytes(percorso_o_byte))
    else:
        con = _apri_sqlite(percorso_o_byte)
    try:
        out = {}
        for s, _p, cols in TABELLE:
            presenti = _colonne_sqlite(con, s)
            sel = ", ".join(c if c in presenti else f"NULL AS {c}" for c in cols)
            out[s] = con.execute(f"SELECT {sel} FROM {s} ORDER BY {'id' if 'id' in cols else 'asta_id, gm_id'}").fetchall() if presenti else []
        return out
    finally:
        con.close()


if __name__ == "__main__":
    # La prova generale sui dati veri (v8.7.1), prima del deploy, nel container del bot aste che gira adesso:
    #   docker compose exec -T bot-aste-beta python3 - < aste_sqlite.py
    # Legge /data/aste.db, lo importa in Postgres in una transazione, ricrea il file da Postgres e confronta, poi
    # ROLLBACK: in Postgres non resta niente, il file non si tocca.
    import sys
    import psycopg2
    url = os.environ.get("PG_URL")
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
        import re
        url = re.sub(r"[?&]password_file=[^\s&]+", "", url or "")
    percorso = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DB_PATH", "/data/aste.db")
    c = psycopg2.connect(url)
    try:
        with c.cursor() as cur:
            if pg_ha_aste(cur) and any(conteggi_pg(cur).values()):
                print("ℹ️ Le aste sono già in Postgres: la prova serve prima della v8.7.x.")
                sys.exit(0)
        c.rollback()
        n = importa(percorso, c, prova=True)
    except Exception as err:
        print(f"❌ La prova NON passa, non installare: {type(err).__name__}: {err}")
        sys.exit(1)
    finally:
        c.rollback()
        c.close()
    print(f"✅ Prova passata: si importerebbero {dict((k, v) for k, v in n.items() if k not in ('orfane', 'righe_orfane'))}, "
          "andata e ritorno identici. In Postgres non è rimasto niente.")
    for t, rr in n["righe_orfane"].items():
        for r in rr:
            print(f"   ⚠️ {t}: riga di un'asta che non c'è più, non si importa: {r}")

