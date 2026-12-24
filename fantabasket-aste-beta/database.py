"""
Il database delle aste.

v8.7.0 (Luca, 19/11 e 08/12): con PG_URL (sul server, sempre) le aste stanno in **PostgreSQL**, nel database
principale (tabelle aste, aste_offerte, aste_contratti, aste_watch: shared/aste_sqlite.py); senza PG_URL (bot aste da
solo, prove «isolate») restano nel file SQLite di sempre. Le funzioni qui sotto sono le stesse per tutti e due: le query
si scrivono come prima (`?`, nomi di tabella del file) e `_Pg` le traduce.

Al primo avvio con Postgres, se le tabelle sono vuote e c'è il vecchio /data/aste.db, il file si importa da solo
(aste_sqlite.importa: una transazione, conteggi controllati; se non torna, il bot non parte). Il file resta com'è.
Con PG_URL e Postgres che non risponde il bot **non** torna al file: sarebbero due database diversi.
"""
import logging
import os
import re
import sqlite3
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)

DB_PATH = os.environ.get("DB_PATH", "/data/aste.db")

_pool = None


def usa_pg() -> bool:
    return bool(os.environ.get("PG_URL"))


def _pg_pool():
    global _pool
    if _pool is None:
        import psycopg2.pool
        import pg_client
        _pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=5, dsn=pg_client._build_dsn())
    return _pool


_TAB = [(re.compile(r"\bofferte\b"), "aste_offerte"), (re.compile(r"\bcontratti\b"), "aste_contratti")]


def _traduci(sql: str) -> str:
    """Dalla query scritta per il file a quella per Postgres: segnaposto e nomi delle tabelle. Gli ORDER BY sono scritti
    per dare lo stesso ordine nei due database: i NULL (in SQLite primi in ASC, ultimi in DESC; in Postgres il
    contrario) con «(colonna IS NULL)», e l'id in fondo per i pari (prove: tests/aste/migrazione_pg.py)."""
    sql = sql.replace("?", "%s")
    for r, t in _TAB:
        sql = r.sub(t, sql)
    return sql


class _Cur:
    def __init__(self, cur, nuovo_id=None, padre=None):
        self._cur, self.lastrowid = cur, nuovo_id
        self._padre = padre                 # tiene viva la connessione finché serve il cursore (get_conn() senza with)

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    @property
    def rowcount(self):
        return self._cur.rowcount


class _Pg:
    """Come una connessione sqlite3 (execute, with: commit o rollback), su Postgres. Le righe sono dict
    (r["colonna"], dict(r), r.keys())."""

    def __init__(self):
        from psycopg2.extras import RealDictCursor
        from shared import pool_pg                # v9.4.0: connessioni morte (Postgres riavviato) buttate
        self._pool = _pg_pool()
        self._c = pool_pg.prendi(self._pool)
        self._c.autocommit = False
        self._cur = self._c.cursor(cursor_factory=RealDictCursor)

    def execute(self, sql, params=()):
        q = _traduci(sql)
        nuovo = q.lstrip().upper().startswith("INSERT") and "RETURNING" not in q.upper() and "ASTE_WATCH" not in q.upper()
        if nuovo:
            q += " RETURNING id"
        self._cur.execute(q, tuple(params))
        nid = self._cur.fetchone()["id"] if nuovo else None
        return _Cur(self._cur, nid, self)

    def commit(self):
        self._c.commit()

    def _rendi(self):
        if self._c is not None:
            from shared import pool_pg
            try:
                self._cur.close()
            except Exception:
                pass
            finally:
                pool_pg.rendi(self._pool, self._c)
                self._c = None

    def __enter__(self):
        return self

    def __exit__(self, tipo, *_):
        try:
            if tipo is None:
                self._c.commit()
            else:
                from shared import pool_pg
                pool_pg.annulla(self._c)
        finally:
            self._rendi()
        return False

    def __del__(self):                                  # usata senza «with» (le prove): si chiude da sola
        try:
            if self._c is not None:
                from shared import pool_pg
                pool_pg.annulla(self._c)
                self._rendi()
        except Exception:
            pass


def get_conn():
    if usa_pg():
        return _Pg()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    if usa_pg():
        _init_pg()
        return
    with get_conn() as conn:
        conn.executescript("""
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
                stagione             TEXT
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
        """)

    # Migrazioni additive: aggiunge colonne se non esistono già
    _migrate()


def _init_pg():
    """Le tabelle in Postgres; la prima volta, se sono vuote e c'è il vecchio file, l'import (una volta sola)."""
    from shared import aste_sqlite as AS
    pool = _pg_pool()
    c = pool.getconn()
    try:
        with c.cursor() as cur:
            AS.crea_pg(cur)
            vuote = not any(AS.conteggi_pg(cur).values())
        c.commit()
        if vuote and os.path.isfile(DB_PATH) and os.path.getsize(DB_PATH) > 0:
            n = AS.importa(DB_PATH, c)
            logger.warning("Aste importate da %s in PostgreSQL: %s (il file resta com'è)", DB_PATH,
                           {k: v for k, v in n.items() if k != "righe_orfane"})
            for t, rr in n["righe_orfane"].items():     # v8.7.1: righe di aste cancellate a mano, lasciate fuori
                for r in rr:
                    logger.warning("Aste: %s di un'asta che non c'è più, non importata: %s", t, r)
    except Exception:
        c.rollback()
        logger.exception("Database delle aste su PostgreSQL: avvio non riuscito")
        raise
    finally:
        pool.putconn(c)


def _migrate():
    """Aggiunge colonne nuove a DB esistenti senza perdere dati (solo il file: in Postgres le tabelle nascono complete)."""
    migrazioni = [
        "ALTER TABLE aste ADD COLUMN anni_contratto INTEGER",
        "ALTER TABLE aste ADD COLUMN firmato_at TEXT",
        "ALTER TABLE aste ADD COLUMN stagione TEXT",
        "ALTER TABLE aste ADD COLUMN notifica_15min INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE aste ADD COLUMN pareggio_preimpostato TEXT",  # JSON {importo, anni}
        "ALTER TABLE aste ADD COLUMN rifiuto_preimpostato INTEGER NOT NULL DEFAULT 0",
        # v57: id del giocatore su PostgreSQL, deciso all'apertura (il nome resta per i messaggi)
        "ALTER TABLE aste ADD COLUMN giocatore_id INTEGER",
        # v65: anni RFA assegnati d'ufficio (il vincitore non ha scelto in tempo), per l'annuncio
        "ALTER TABLE aste ADD COLUMN anni_automatici INTEGER NOT NULL DEFAULT 0",
        # v65: chi ha firmato davvero e a quanto (col pareggio è il proprietario, a volte a un importo
        # diverso dall'offerta), e le cose decise d'ufficio a tempo scaduto (una per riga)
        "ALTER TABLE aste ADD COLUMN team_firma TEXT",
        "ALTER TABLE aste ADD COLUMN importo_firma INTEGER",
        "ALTER TABLE aste ADD COLUMN note_tempo TEXT",
    ]
    with get_conn() as conn:
        for sql in migrazioni:
            try:
                conn.execute(sql)
            except Exception:
                ingoiato()  # colonna già esistente, ignora


# ── aste ──────────────────────────────────────────────────────────────────────

def crea_asta(tipo, giocatore, squadra_proprietaria, creata_at, scade_at, vecchio_compenso=None, stagione=None,
              giocatore_id=None):
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO aste
               (tipo, giocatore, squadra_proprietaria, vecchio_compenso, creata_at, scade_at, stagione, giocatore_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (tipo, giocatore, squadra_proprietaria, vecchio_compenso, creata_at, scade_at, stagione, giocatore_id),
        )
        return cur.lastrowid


def get_asta(asta_id):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM aste WHERE id=?", (asta_id,)).fetchone()


def get_aste_aperte():
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM aste WHERE stato='APERTA' ORDER BY scade_at, id"
        ).fetchall()


def get_aste_chiuse():
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM aste WHERE stato='CHIUSA' ORDER BY id"
        ).fetchall()


def get_aste_in_pareggio():
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM aste WHERE stato='PAREGGIO' ORDER BY (conclusa_at IS NOT NULL), conclusa_at, id"
        ).fetchall()


def giocatore_gia_in_asta(giocatore):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM aste WHERE giocatore=? AND stato IN ('APERTA','CHIUSA','PAREGGIO')",
            (giocatore,)
        ).fetchone()
        return row is not None


def team_ha_rfa_stagione(team_id: str, stagione: str) -> bool:
    """True se il team ha già usato la sua RFA in questa stagione."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM aste WHERE squadra_proprietaria=? AND tipo='RFA' AND stagione=?",
            (team_id, stagione),
        ).fetchone()
        return row is not None


def aggiorna_offerta(asta_id, team_id, importo, nuova_scadenza):
    with get_conn() as conn:
        conn.execute(
            """UPDATE aste
               SET offerta_corrente=?, offerente_team_id=?, scade_at=?, notifica_15min=0
               WHERE id=?""",
            (importo, team_id, nuova_scadenza, asta_id),
        )


def chiudi_asta(asta_id, conclusa_at):
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET stato='CHIUSA', conclusa_at=? WHERE id=?",
            (conclusa_at, asta_id),
        )


def set_anni_offerti(asta_id, anni, automatici: bool = False):
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET anni_offerti=?, anni_automatici=?, stato='PAREGGIO' WHERE id=?",
            (anni, 1 if automatici else 0, asta_id),
        )


def concludi_asta(asta_id, anni_contratto=None, firmato_at=None, team_firma=None, importo_firma=None,
                   note_tempo: list[str] | None = None):
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET stato='CONCLUSA', anni_contratto=?, firmato_at=?, team_firma=?, importo_firma=?, "
            "note_tempo=? WHERE id=?",
            (anni_contratto, firmato_at, team_firma, importo_firma, "\n".join(note_tempo) if note_tempo else None, asta_id),
        )


def annulla_asta(asta_id):
    with get_conn() as conn:
        conn.execute("UPDATE aste SET stato='ANNULLATA' WHERE id=?", (asta_id,))


# ── offerte ───────────────────────────────────────────────────────────────────

def registra_offerta(asta_id, team_id, importo, timestamp):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO offerte (asta_id, team_id, importo, timestamp) VALUES (?,?,?,?)",
            (asta_id, team_id, importo, timestamp),
        )


def get_offerte(asta_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM offerte WHERE asta_id=? ORDER BY id", (asta_id,)
        ).fetchall()


# ── contratti ─────────────────────────────────────────────────────────────────

def registra_contratto(asta_id, giocatore, team_id, importo, anni, ruolo, firmato_at):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO contratti (asta_id, giocatore, team_id, importo, anni, ruolo, firmato_at)
               VALUES (?,?,?,?,?,?,?)""",
            (asta_id, giocatore, team_id, importo, anni, ruolo, firmato_at),
        )


# ── notifica 15min ────────────────────────────────────────────────────────────

def notifica_15min_inviata(asta_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT notifica_15min FROM aste WHERE id=?", (asta_id,)
        ).fetchone()
        return bool(row["notifica_15min"]) if row else True


def segna_notifica_15min(asta_id: int):
    with get_conn() as conn:
        conn.execute("UPDATE aste SET notifica_15min=1 WHERE id=?", (asta_id,))


# ── cap/slot virtuale ─────────────────────────────────────────────────────────

# Stati in cui l'offerta vincente impegna cap e slot di chi la detiene: anche CHIUSA
# (asta finita, il vincitore deve ancora scegliere anni/ruolo — fino a 48h): prima
# non era contata e in quel lasso il cap risultava di nuovo libero per altre aste.
STATI_IMPEGNO = ("APERTA", "CHIUSA", "PAREGGIO")


def get_cap_virtuale(team_id: str) -> int:
    with get_conn() as conn:
        row = conn.execute(
            """SELECT COALESCE(SUM(offerta_corrente), 0) as totale
               FROM aste
               WHERE offerente_team_id=? AND stato IN ('APERTA','CHIUSA','PAREGGIO')""",
            (team_id,),
        ).fetchone()
        return row["totale"] if row else 0


def get_slot_virtuali(team_id: str) -> int:
    with get_conn() as conn:
        row = conn.execute(
            """SELECT COUNT(*) as totale
               FROM aste
               WHERE offerente_team_id=? AND stato IN ('APERTA','CHIUSA','PAREGGIO')""",
            (team_id,),
        ).fetchone()
        return row["totale"] if row else 0


def aste_rfa_in_corso() -> list:
    """Aste RFA non ancora concluse (APERTA/CHIUSA/PAREGGIO)."""
    with get_conn() as conn:
        return conn.execute("SELECT * FROM aste WHERE tipo='RFA' AND stato IN ('APERTA','CHIUSA','PAREGGIO') ORDER BY id").fetchall()


def set_squadra_proprietaria(asta_id: int, team_id: str) -> None:
    """RFA scambiato durante l'asta (v58): i diritti passano alla squadra che lo riceve."""
    with get_conn() as conn:
        conn.execute("UPDATE aste SET squadra_proprietaria=? WHERE id=?", (team_id, asta_id))


def rfa_giocatore_stagione(giocatore_id: int | None, giocatore: str, stagione: str) -> bool:
    """True se il giocatore ha già avuto un'asta RFA in questa stagione (qualsiasi stato)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM aste WHERE tipo='RFA' AND stagione=? AND (giocatore_id=? OR giocatore=?)",
            (stagione, giocatore_id, giocatore)).fetchone()
        return row is not None


def get_rfa_proprietario(team_id: str) -> list:
    """RFA attive (APERTA/CHIUSA/PAREGGIO) di cui il team è proprietario."""
    with get_conn() as conn:
        return conn.execute(
            """SELECT giocatore, vecchio_compenso FROM aste
               WHERE squadra_proprietaria=? AND tipo='RFA'
               AND stato IN ('APERTA','CHIUSA','PAREGGIO') ORDER BY id""",
            (team_id,),
        ).fetchall()


def get_offerte_vincenti_team(team_id: str) -> list:
    with get_conn() as conn:
        return conn.execute(
            """SELECT id, tipo, giocatore, offerta_corrente, scade_at
               FROM aste
               WHERE offerente_team_id=? AND stato IN ('APERTA','CHIUSA','PAREGGIO')
               ORDER BY scade_at, id""",
            (team_id,),
        ).fetchall()


def get_offerte_team_24h(team_id: str) -> list:
    """Tutte le offerte fatte da team_id nelle ultime 24h con dati asta."""
    from datetime import datetime, timedelta, timezone
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT a.giocatore, a.tipo, a.stato, a.offerente_team_id,
                      a.scade_at, a.offerta_corrente, o.importo, o.timestamp
               FROM offerte o
               JOIN aste a ON o.asta_id = a.id
               WHERE o.team_id = ? AND o.timestamp >= ?
               ORDER BY o.timestamp DESC, o.id DESC""",
            (team_id, cutoff),
        ).fetchall()
        return [dict(r) for r in rows]


# ── gestione offerte ─────────────────────────────────────────────────────────

def annulla_ultima_offerta(asta_id: int) -> dict | None:
    """
    Elimina l'ultima offerta e ripristina quella precedente (o 0 se era la prima).
    Resetta notifica_15min a 0.
    Ritorna dict con info per aggiornare il canale, o None se non c'era offerta.
    """
    with get_conn() as conn:
        offerte = conn.execute(
            "SELECT * FROM offerte WHERE asta_id=? ORDER BY id", (asta_id,)
        ).fetchall()

        if not offerte:
            return None

        ultima = offerte[-1]
        conn.execute("DELETE FROM offerte WHERE id=?", (ultima["id"],))

        if len(offerte) >= 2:
            precedente = offerte[-2]
            nuovo_importo = precedente["importo"]
            nuovo_team = precedente["team_id"]
        else:
            # era la prima offerta
            nuovo_importo = 0
            nuovo_team = None

        # calcola nuova scadenza: 18h dall'offerta precedente o dalla creazione
        from datetime import datetime, timezone, timedelta
        import settings as _s
        ore = _s.durata_asta_ore()
        if len(offerte) >= 2:
            base_dt = datetime.fromisoformat(offerte[-2]["timestamp"])
        else:
            asta = conn.execute("SELECT creata_at FROM aste WHERE id=?", (asta_id,)).fetchone()
            base_dt = datetime.fromisoformat(asta["creata_at"])
        nuova_scadenza = (base_dt.replace(tzinfo=timezone.utc) + timedelta(hours=ore)).isoformat()

        conn.execute(
            """UPDATE aste SET offerta_corrente=?, offerente_team_id=?,
               scade_at=?, notifica_15min=0 WHERE id=?""",
            (nuovo_importo, nuovo_team, nuova_scadenza, asta_id),
        )
        return {
            "offerta_eliminata": ultima["importo"],
            "team_eliminato": ultima["team_id"],
            "nuovo_importo": nuovo_importo,
            "nuovo_team": nuovo_team,
            "nuova_scadenza": nuova_scadenza,
        }


def preview_annulla_ultima_offerta(asta_id: int) -> dict | None:
    """
    Simula annulla_ultima_offerta senza modificare il DB.
    Restituisce le stesse info di annulla_ultima_offerta, utile per
    controllare il cap virtuale del nuovo vincitore prima di eseguire.
    """
    with get_conn() as conn:
        offerte = conn.execute(
            "SELECT * FROM offerte WHERE asta_id=? ORDER BY id", (asta_id,)
        ).fetchall()
        if not offerte:
            return None
        ultima = offerte[-1]
        if len(offerte) >= 2:
            precedente = offerte[-2]
            nuovo_importo = precedente["importo"]
            nuovo_team    = precedente["team_id"]
        else:
            nuovo_importo = 0
            nuovo_team    = None
        return {
            "offerta_eliminata": ultima["importo"],
            "team_eliminato":    ultima["team_id"],
            "nuovo_importo":     nuovo_importo,
            "nuovo_team":        nuovo_team,
        }


# ── watch ─────────────────────────────────────────────────────────────────────

def add_watch(asta_id: int, gm_id: int):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO aste_watch (asta_id, gm_id) VALUES (?,?) ON CONFLICT DO NOTHING" if usa_pg() else
            "INSERT OR IGNORE INTO aste_watch (asta_id, gm_id) VALUES (?,?)",
            (asta_id, gm_id),
        )


def remove_watch(asta_id: int, gm_id: int):
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM aste_watch WHERE asta_id=? AND gm_id=?",
            (asta_id, gm_id),
        )


def is_watching(asta_id: int, gm_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM aste_watch WHERE asta_id=? AND gm_id=?",
            (asta_id, gm_id),
        ).fetchone()
        return row is not None


def get_watchers(asta_id: int) -> list[int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT gm_id FROM aste_watch WHERE asta_id=? ORDER BY gm_id", (asta_id,)
        ).fetchall()
        return [r["gm_id"] for r in rows]


# ── funzioni per comandi admin/dev ────────────────────────────────────────────

def set_scade_at(asta_id: int, scade_at: str):
    """Aggiorna la scadenza di un'asta."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET scade_at=? WHERE id=?",
            (scade_at, asta_id),
        )

def set_canale_msg_id(asta_id: int, msg_id: int):
    """Aggiorna il message_id del messaggio canale di un'asta."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET canale_msg_id=? WHERE id=?",
            (msg_id, asta_id),
        )

def get_all_aste() -> list:
    """Restituisce tutte le aste, qualsiasi stato, ordinate per id desc."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM aste ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]

def get_all_watchers() -> list:
    """
    Restituisce tutti i watcher attivi con info sull'asta associata.
    Usato da /dev_watched.
    """
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT w.asta_id, w.gm_id AS user_id, a.giocatore, a.stato
            FROM aste_watch w
            JOIN aste a ON a.id = w.asta_id
            ORDER BY w.asta_id, w.gm_id
            """
        ).fetchall()
        return [dict(r) for r in rows]

def get_rfa_stagione(stagione: str) -> list:
    """
    Restituisce tutte le aste RFA di una stagione specifica.
    Usato da /dev_rfa.
    """
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM aste WHERE tipo='RFA' AND stagione=? ORDER BY id DESC",
            (stagione,),
        ).fetchall()
        return [dict(r) for r in rows]

def get_ultime_firme(n: int = 10) -> list:
    """
    Restituisce le ultime N aste concluse con firma (CONCLUSA con offerente).
    Usato da /dev_firme.
    """
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM aste
            WHERE stato='CONCLUSA' AND offerente_team_id IS NOT NULL
            ORDER BY (conclusa_at IS NULL), conclusa_at DESC, id DESC
            LIMIT ?
            """,
            (n,),
        ).fetchall()
        return [dict(r) for r in rows]

def get_aste_per_stato(stato: str) -> list:
    """Restituisce tutte le aste con un dato stato, ordinate per id desc."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM aste WHERE stato=? ORDER BY id DESC",
            (stato,),
        ).fetchall()
        return [dict(r) for r in rows]

def annulla_firma(asta_id: int, nuova_scadenza: str):
    """v7.38.0: la firma di un'asta conclusa si annulla e l'asta torna aperta (stessa offerta in testa, nuova scadenza)."""
    with get_conn() as conn:
        conn.execute("DELETE FROM contratti WHERE asta_id=?", (asta_id,))
        conn.execute("""UPDATE aste SET stato='APERTA', scade_at=?, anni_offerti=NULL, notifica_15min=0, anni_contratto=NULL,
                        firmato_at=NULL, team_firma=NULL, importo_firma=NULL, note_tempo=NULL WHERE id=?""",
                     (nuova_scadenza, asta_id))


def riapri_asta(asta_id: int, nuova_scadenza: str):
    """
    Riporta un'asta da CHIUSA/PAREGGIO ad APERTA con una nuova scadenza.
    Azzera anni_offerti per pulire lo stato del flusso RFA interrotto.
    """
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE aste
            SET stato='APERTA', scade_at=?, anni_offerti=NULL, notifica_15min=0
            WHERE id=?
            """,
            (nuova_scadenza, asta_id),
        )

def set_rifiuto_preimpostato(asta_id: int, valore: int):
    """
    Imposta il rifiuto preimpostato:
      0  = nessun rifiuto
     -1  = rifiuto assoluto (incompatibile con pre-pareggio)
      N (1-3) = rifiuto condizionale se vincitore offre >N anni (compatibile con pre-pareggio)
    """
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET rifiuto_preimpostato=? WHERE id=?",
            (valore, asta_id),
        )

def get_rifiuto_preimpostato(asta_id: int) -> int:
    """Restituisce il valore rifiuto: 0=nessuno, -1=assoluto, N=condizionale >N anni."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT rifiuto_preimpostato FROM aste WHERE id=?", (asta_id,)
        ).fetchone()
        return row["rifiuto_preimpostato"] if row else 0


def set_pareggio_preimpostato(asta_id: int, importo: int, anni: int):
    """Salva il pre-pareggio del proprietario RFA."""
    import json
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET pareggio_preimpostato=? WHERE id=?",
            (json.dumps({"importo": importo, "anni": anni}), asta_id),
        )

def clear_pareggio_preimpostato(asta_id: int):
    """Cancella il pre-pareggio."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE aste SET pareggio_preimpostato=NULL WHERE id=?",
            (asta_id,),
        )

def get_pareggio_preimpostato(asta_id: int) -> dict | None:
    """Restituisce il pre-pareggio se presente, altrimenti None."""
    import json
    with get_conn() as conn:
        row = conn.execute(
            "SELECT pareggio_preimpostato FROM aste WHERE id=?", (asta_id,)
        ).fetchone()
        if row and row["pareggio_preimpostato"]:
            return json.loads(row["pareggio_preimpostato"])
        return None
