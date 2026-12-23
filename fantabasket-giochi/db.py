"""
PostgreSQL di QF Games: lo stesso database degli altri bot, tabelle sue con prefisso giochi_. Legge (mai scrive)
anagrafica, contratti, tabellini ESPN e Basketball-Reference. Le righe sono dict (RealDictCursor).
"""
import logging
import os
import re
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
import psycopg2.pool

logger = logging.getLogger(__name__)
_pool = None


def init_db():
    global _pool
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError("DATABASE_URL non configurato")
    pw_file = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw_file):
        os.environ["PGPASSWORD"] = open(pw_file).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", dsn)
    _pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=5, dsn=dsn)
    migra()


@contextmanager
def get_conn():
    from shared import pool_pg                    # v9.4.0: connessioni morte (Postgres riavviato) buttate, non usate
    conn = pool_pg.prendi(_pool)
    try:
        yield conn
        conn.commit()
    except Exception:
        pool_pg.annulla(conn)
        raise
    finally:
        pool_pg.rendi(_pool, conn)


def q(sql, params=None, one=False, many=False):
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            if one:
                return cur.fetchone()
            if many:
                return cur.fetchall()
            return None


def migra():
    """Tabelle di QF Games (solo aggiunte, si può rilanciare)."""
    # una partita: chi gioca, dove (il messaggio coi bottoni), il seme della sequenza (per il futuro 1 contro 1),
    # i due giocatori in campo (a scoperto, b da indovinare) e la fase: «domanda» aspetta la risposta, «avanti»
    # il bottone ➡️ dopo una risposta giusta
    q("""CREATE TABLE IF NOT EXISTS giochi_partite (
            id          SERIAL PRIMARY KEY,
            gioco       TEXT NOT NULL,
            modo        TEXT NOT NULL,
            uid         BIGINT NOT NULL,
            team_id     TEXT,
            chat_id     BIGINT,
            message_id  BIGINT,
            seme        TEXT NOT NULL,
            passo       INT NOT NULL DEFAULT 0,
            serie       INT NOT NULL DEFAULT 0,
            a           TEXT,
            b           TEXT,
            visti       JSONB NOT NULL DEFAULT '[]',
            fase        TEXT NOT NULL DEFAULT 'domanda',
            stato       TEXT NOT NULL DEFAULT 'aperta',
            creata      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            aggiornata  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            finita      TIMESTAMPTZ)""")
    q("CREATE INDEX IF NOT EXISTS idx_giochi_partite_uid ON giochi_partite (uid, stato)")
    q("""CREATE TABLE IF NOT EXISTS giochi_record (
            uid      BIGINT NOT NULL,
            gioco    TEXT NOT NULL,
            modo     TEXT NOT NULL,
            team_id  TEXT,
            record   INT NOT NULL DEFAULT 0,
            quando   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (uid, gioco, modo))""")
    q("""CREATE TABLE IF NOT EXISTS giochi_impostazioni (
            chiave  TEXT PRIMARY KEY,
            valore  JSONB NOT NULL,
            da      BIGINT,
            quando  TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
    # 1 contro 1 (v8.1.0, sfide.py): la sfida aperta nel gruppo (lobby_id), poi la card (card_id); round, risposte del
    # round (r1/r2 «su»/«giu», NULL = non ancora o tempo scaduto), giuste (g1/g2), punti = serie di ognuno;
    # fase attesa → domanda ⇄ rivelata → finita (o scaduta, ritirata, annullata); esito «1», «2» o «pari»
    q("""CREATE TABLE IF NOT EXISTS giochi_sfide (
            id           SERIAL PRIMARY KEY,
            gioco        TEXT NOT NULL,
            modo         TEXT NOT NULL,
            chat_id      BIGINT NOT NULL,
            lobby_id     BIGINT,
            card_id      BIGINT,
            uid1         BIGINT NOT NULL,
            team1        TEXT,
            uid2         BIGINT,
            team2        TEXT,
            seme         TEXT NOT NULL,
            round        INT NOT NULL DEFAULT 0,
            stato_gioco  JSONB NOT NULL,
            r1           TEXT,
            r2           TEXT,
            g1           BOOLEAN,
            g2           BOOLEAN,
            punti1       INT NOT NULL DEFAULT 0,
            punti2       INT NOT NULL DEFAULT 0,
            fase         TEXT NOT NULL DEFAULT 'attesa',
            esito        TEXT,
            scadenza     TIMESTAMPTZ,
            creata       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            aggiornata   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            finita       TIMESTAMPTZ)""")
    q("CREATE INDEX IF NOT EXISTS idx_giochi_sfide_fase ON giochi_sfide (fase)")
    # v8.1.3: l'ultimo «battito» del conto alla rovescia: dopo un riavvio il round si allunga del tempo da spento
    q("ALTER TABLE giochi_sfide ADD COLUMN IF NOT EXISTS battito TIMESTAMPTZ")
    # v8.2.0, Indovina il /player: i tentativi sbagliati, quando esce il prossimo indizio, l'ultimo battito del tempo
    q("ALTER TABLE giochi_partite ADD COLUMN IF NOT EXISTS errori INT NOT NULL DEFAULT 0")
    q("ALTER TABLE giochi_partite ADD COLUMN IF NOT EXISTS scadenza TIMESTAMPTZ")
    q("ALTER TABLE giochi_partite ADD COLUMN IF NOT EXISTS battito TIMESTAMPTZ")
    q("CREATE INDEX IF NOT EXISTS idx_giochi_partite_chat ON giochi_partite (gioco, chat_id, stato)")
    # v8.3.0, Indovina il /player a più card: {giocatori, punti, esiti} della partita
    q("ALTER TABLE giochi_partite ADD COLUMN IF NOT EXISTS stato_gioco JSONB")
    # v8.3.0: Indovina il /player a livelli; le partite di prima («attuale», senza soglia) sono del livello impossibile
    # v8.3.7: l'archivio delle mosse (mosse.py)
    q("""CREATE TABLE IF NOT EXISTS giochi_mosse (
            id         BIGSERIAL PRIMARY KEY,
            quando     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            gioco      TEXT NOT NULL,
            modo       TEXT,
            tipo       TEXT NOT NULL,
            ident      INT NOT NULL,
            uid        BIGINT,
            team_id    TEXT,
            card       INT,
            indizio    INT,
            bersaglio  TEXT,
            risposta   TEXT,
            testo      TEXT,
            giusto     BOOLEAN,
            esito      TEXT)""")
    q("CREATE INDEX IF NOT EXISTS idx_giochi_mosse_gioco ON giochi_mosse (gioco, uid)")
    # v8.6.0 (Luca, 07/12): l'archivio più ricco (Higher or lower: il primo giocatore e i due valori; le pause)
    q("ALTER TABLE giochi_mosse ADD COLUMN IF NOT EXISTS dettaglio JSONB")
    # v8.8.0: quando la sfida è partita davvero (accettata), per il tempo giocato di /stats_giochi
    q("ALTER TABLE giochi_sfide ADD COLUMN IF NOT EXISTS iniziata TIMESTAMPTZ")
    q("CREATE INDEX IF NOT EXISTS idx_giochi_mosse_ident ON giochi_mosse (tipo, ident)")
    # v8.9.0 (Luca, 08/12: i GM doppi per persona): il nome Telegram di chi gioca, per «Squadra (Nome)» (persone.py)
    q("""CREATE TABLE IF NOT EXISTS giochi_nomi (
           uid     BIGINT PRIMARY KEY,
           nome    TEXT NOT NULL,
           quando  TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
    # v8.6.0: il numero della partita e della sfida, uno per gioco (H-12, I-5, SH-3, SI-2), dato da un trigger
    q("""CREATE OR REPLACE FUNCTION giochi_numero() RETURNS trigger AS $$
         BEGIN
           IF NEW.numero IS NULL THEN
             PERFORM pg_advisory_xact_lock(hashtext(TG_TABLE_NAME || ':' || NEW.gioco));
             EXECUTE format('SELECT COALESCE(MAX(numero), 0) + 1 FROM %I WHERE gioco = $1', TG_TABLE_NAME)
               INTO NEW.numero USING NEW.gioco;
           END IF;
           RETURN NEW;
         END $$ LANGUAGE plpgsql""")
    for t in ("giochi_partite", "giochi_sfide"):
        q(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS numero INT")
        q(f"""UPDATE {t} x SET numero = s.n FROM (
                SELECT id, ROW_NUMBER() OVER (PARTITION BY gioco ORDER BY id)
                           + COALESCE((SELECT MAX(numero) FROM {t} y WHERE y.gioco = z.gioco), 0) AS n
                FROM {t} z WHERE numero IS NULL) s
              WHERE x.id = s.id""")
        q(f"CREATE INDEX IF NOT EXISTS idx_{t}_numero ON {t} (gioco, numero)")
        q(f"DROP TRIGGER IF EXISTS {t}_numero ON {t}")
        q(f"CREATE TRIGGER {t}_numero BEFORE INSERT ON {t} FOR EACH ROW EXECUTE FUNCTION giochi_numero()")
    for t in ("giochi_partite", "giochi_record", "giochi_sfide"):
        q(f"UPDATE {t} SET modo = 'impossibile' WHERE gioco = 'player' AND modo = 'attuale'")
