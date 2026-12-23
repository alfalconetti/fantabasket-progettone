"""
Layer DB PostgreSQL per il bot principale.
Usa RealDictCursor — le righe si accedono come dict (r["campo"]).
"""
import os
import logging
from contextlib import contextmanager

import psycopg2
import psycopg2.pool
import psycopg2.extras

logger = logging.getLogger(__name__)

_pool: psycopg2.pool.ThreadedConnectionPool | None = None


def ping() -> str:
    """Verifica la connessione al DB e restituisce la versione PostgreSQL."""
    return _qval("SELECT version()")


def get_ultime_trade_approvate(n: int = 10) -> list:
    return _q(
        "SELECT * FROM trade WHERE stato = 'approvata' ORDER BY aggiornato DESC LIMIT %s",
        (n,), many=True
    ) or []


def init_db():
    global _pool
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError("DATABASE_URL non configurato")
    # Legge la password dal file secret se presente
    pw_file = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw_file):
        try:
            os.environ["PGPASSWORD"] = open(pw_file).read().strip()
        except Exception as e:
            logger.warning("Lettura pg_password_file fallita: %s", e)
    # Rimuove password_file= dalla DSN se presente
    if "password_file=" in dsn:
        import re
        dsn = re.sub(r'[?&]password_file=[^\s&]+', '', dsn)
    _pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=10, dsn=dsn)
    logger.info("Pool PostgreSQL inizializzato.")


def _allinea_check(tabella: str, valori: tuple, colonna: str = "tipo") -> None:
    """Ricrea il CHECK sulla colonna `colonna` (di solito `tipo`) di `tabella` con l'unione di: valori del
    codice, valori ammessi dal CHECK attuale, valori già presenti nei dati.
    Quindi non toglie mai niente: aggiunge solo quello che manca."""
    import re
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT DISTINCT {colonna} FROM {tabella}")
                tutti = set(valori) | {r[0] for r in cur.fetchall() if r[0]}
                cur.execute("""
                    SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint
                    WHERE conrelid = %s::regclass AND contype = 'c'
                      AND pg_get_constraintdef(oid) LIKE %s
                """, (tabella, f"%{colonna}%"))
                vecchi = cur.fetchall()
                for _, definizione in vecchi:
                    tutti |= set(re.findall(r"'([^']+)'", definizione))
                tutti = sorted(tutti)
                for nome, _ in vecchi:
                    cur.execute(f'ALTER TABLE {tabella} DROP CONSTRAINT "{nome}"')
                elenco = ", ".join("'" + v.replace("'", "''") + "'" for v in tutti)
                cur.execute(f"ALTER TABLE {tabella} ADD CONSTRAINT {tabella}_{colonna}_check "
                            f"CHECK ({colonna} IN ({elenco}))")
    except Exception as e:
        logger.error("Allineamento CHECK %s.tipo fallito: %s", tabella, e)


def migrate_db():
    """Applica migrazioni incrementali al DB."""
    # CHECK sui tipi allineati al codice (v3.5.0, v3.6.0). Il DB di produzione era
    # nato da uno schema più vecchio di schema.sql. Si ricrea il CHECK con l'unione
    # dei valori del codice e di quelli già presenti nella tabella, così nessuna riga
    # esistente diventa non valida. Rilanciabile a ogni avvio; se fallisce non blocca il bot.
    _allinea_check("transazioni", (
        "signed", "traded", "cut", "renewed", "expired", "decadimento", "decaduto",
        "dpe_attivata", "10day_firma", "10day_scadenza", "rookie_firma", "rookie_diritti_scaduti",
        "firma", "taglio", "trade", "rookie", "dpe", "iniziale",
        "rookie_scala", "rookie_fine_scala", "creata"))
    _allinea_check("cambi_ruolo", (
        "iniziale", "ordinario", "erminio", "saedro", "forzato_admin",
        "post_trade", "post_firma", "dpe_extra", "cup"))
    # v7.43.0 (Luca, 29/11): la proposta di trade che i GM non votano in 7 giorni scade (handlers/scadenze_settimana.py)
    _allinea_check("trade", ("bozza", "proposta", "in_approvazione", "approvata", "rifiutata_gm", "rifiutata_admin",
                             "annullata", "scaduta"), colonna="stato")
    _q("""CREATE TABLE IF NOT EXISTS job_eseguiti (
            nome   TEXT PRIMARY KEY,
            ultimo TIMESTAMPTZ NOT NULL)""")                   # v7.43.0: anche i job del bot principale (come loucabot)
    _q("""CREATE TABLE IF NOT EXISTS avvisi_inviati (
            chiave TEXT PRIMARY KEY,
            quando TIMESTAMPTZ NOT NULL DEFAULT NOW())""")      # v7.43.0: i promemoria mandati una volta sola
    # v5.8.0 — fantamedia di bref_stats coi pesi dei fantapunti di settings.json (trigger)
    try:
        from shared import regole
        regole.allinea_bref(_q)
    except Exception as e:
        logger.warning("bref_stats.fantamedia: trigger non aggiornato (%s)", e)
    # v3.7.0 — giocatori trovati su Basketball-Reference e non in anagrafica:
    # proposti al dev, che li crea tutti o li ignora (gli ignorati non tornano)
    _q("""
        CREATE TABLE IF NOT EXISTS bref_nuovi (
            nome_bref  TEXT PRIMARY KEY,
            team       TEXT,
            g          INT,
            stato      TEXT NOT NULL DEFAULT 'proposto',   -- proposto | creato | ignorato
            visto      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            deciso     TIMESTAMPTZ,
            da         TEXT
        )
    """)
    # v5.4.1 — id per i bottoni (il nome bref può superare i 64 byte di un callback)
    _q("ALTER TABLE bref_nuovi ADD COLUMN IF NOT EXISTS id SERIAL")
    # v3.6.0 — richieste ai admin (DPE, Saedro, decadimento): una sola aperta per
    # giocatore e tipo; Approva/Rifiuta la chiudono in modo atomico (niente doppie
    # gestioni, niente "rifiutata" dopo un'approvazione)
    _q("""
        CREATE TABLE IF NOT EXISTS richieste_admin (
            id        SERIAL PRIMARY KEY,
            tipo      TEXT NOT NULL,              -- dpe | saedro | decadimento
            chiave    INT  NOT NULL,              -- giocatore_id
            team_id   TEXT NOT NULL,
            stato     TEXT NOT NULL DEFAULT 'aperta',  -- aperta | approvata | rifiutata | scaduta
            creato    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            chiuso    TIMESTAMPTZ,
            da        TEXT
        )
    """)
    _q("CREATE UNIQUE INDEX IF NOT EXISTS idx_richieste_admin_aperte "
       "ON richieste_admin (tipo, chiave) WHERE stato = 'aperta'")
    _q("""
        CREATE TABLE IF NOT EXISTS cap_anticipato (
            team_id      TEXT PRIMARY KEY,
            importo      INTEGER NOT NULL CHECK (importo > 0),
            richiesto_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            scade_at     TIMESTAMPTZ NOT NULL DEFAULT NOW() + INTERVAL '48 hours',
            message_id   BIGINT
        )
    """)
    _q("""
        CREATE TABLE IF NOT EXISTS slot_anticipato (
            team_id      TEXT PRIMARY KEY,
            quantita     INTEGER NOT NULL CHECK (quantita > 0),
            richiesto_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            scade_at     TIMESTAMPTZ NOT NULL DEFAULT NOW() + INTERVAL '48 hours',
            message_id   BIGINT
        )
    """)
    _q("""
        CREATE TABLE IF NOT EXISTS dpe (
            id               SERIAL PRIMARY KEY,
            giocatore_id     INTEGER NOT NULL REFERENCES giocatori(id),
            team_id          TEXT NOT NULL,
            stagione         TEXT NOT NULL,
            importo_originale INTEGER NOT NULL,
            importo_dpe      INTEGER NOT NULL,
            pre_deadline     BOOLEAN NOT NULL DEFAULT TRUE,
            approvata_da     TEXT,
            timestamp        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            UNIQUE (giocatore_id, stagione)
        )
    """)
    _q("""
        CREATE TABLE IF NOT EXISTS gas_sync_queue (
            id         SERIAL PRIMARY KEY,
            motivo     TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    # v3.1.0 — posizioni eleggibili Yahoo (event log) + yahoo_id sui giocatori
    _q("ALTER TABLE giocatori ADD COLUMN IF NOT EXISTS yahoo_id INTEGER")
    _q("CREATE UNIQUE INDEX IF NOT EXISTS idx_giocatori_yahoo_id "
       "ON giocatori (yahoo_id) WHERE yahoo_id IS NOT NULL")
    # v4.1.1 — id e nome ESPN (li scrive loucabot: abbinamento per i tabellini e il calcolo)
    _q("ALTER TABLE giocatori ADD COLUMN IF NOT EXISTS espn_id TEXT")
    _q("ALTER TABLE giocatori ADD COLUMN IF NOT EXISTS nome_espn TEXT")
    _q("CREATE UNIQUE INDEX IF NOT EXISTS idx_giocatori_espn_id ON giocatori (espn_id) WHERE espn_id IS NOT NULL")
    _q("""
        CREATE TABLE IF NOT EXISTS posizioni_eleggibili (
            id            SERIAL PRIMARY KEY,
            giocatore_id  INT NOT NULL REFERENCES giocatori(id),
            posizioni     TEXT NOT NULL,
            fonte         TEXT NOT NULL,
            timestamp     TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)
    _q("CREATE INDEX IF NOT EXISTS idx_posizioni_giocatore "
       "ON posizioni_eleggibili (giocatore_id, timestamp DESC)")
    _q("""
        CREATE OR REPLACE VIEW posizioni_attuali AS
        SELECT DISTINCT ON (giocatore_id) giocatore_id, posizioni, fonte, timestamp
        FROM posizioni_eleggibili
        ORDER BY giocatore_id, timestamp DESC, id DESC
    """)

    # v3.3.1 — data in cui Yahoo ha aggiunto la posizione (Erminio rule), inserita dagli admin
    _q("ALTER TABLE posizioni_eleggibili ADD COLUMN IF NOT EXISTS data_yahoo DATE")

    # v3.3.0 — dichiarazioni di ruolo in sospeso in regular season (48h, poi estrazione)
    _q("""
        CREATE TABLE IF NOT EXISTS ruoli_pendenti (
            id            SERIAL PRIMARY KEY,
            giocatore_id  INT  NOT NULL REFERENCES giocatori(id),
            team_id       TEXT NOT NULL,
            origine       TEXT NOT NULL,          -- trade | firma | rookie
            riferimento   TEXT,                   -- es. TRADE-2026-031
            creato        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            scadenza      TIMESTAMPTZ NOT NULL,
            stato         TEXT NOT NULL DEFAULT 'aperta',  -- aperta | dichiarata | estratta | annullata | senza_posizioni
            ruolo         TEXT,
            chiuso        TIMESTAMPTZ
        )
    """)
    _q("CREATE INDEX IF NOT EXISTS idx_ruoli_pendenti_aperti ON ruoli_pendenti (team_id) WHERE stato = 'aperta'")
    # v6.2.0 (Luca, 23/10): i ruoli di una trade in un messaggio unico sul canale, aggiornato; anche
    # quelli assegnati in automatico (stato «assegnata», con la nota del perché) stanno qui
    _q("ALTER TABLE ruoli_pendenti ADD COLUMN IF NOT EXISTS nota TEXT")
    _q("""CREATE TABLE IF NOT EXISTS ruoli_messaggi (
            riferimento  TEXT PRIMARY KEY,           -- es. TRADE-2026-031
            chat_id      BIGINT NOT NULL,
            message_id   BIGINT NOT NULL,
            aggiornato   TIMESTAMPTZ NOT NULL DEFAULT NOW())""")

    # v3.2.0 — dichiarazione ruoli: bozze persistenti (sopravvivono ai riavvii)
    _q("""
        CREATE TABLE IF NOT EXISTS ruoli_bozze (
            team_id       TEXT NOT NULL,
            stagione      TEXT NOT NULL,
            giocatore_id  INT  NOT NULL REFERENCES giocatori(id),
            ruolo         TEXT NOT NULL CHECK (ruolo IN ('PG','SG','SF','PF','C')),
            aggiornato    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            PRIMARY KEY (team_id, stagione, giocatore_id)
        )
    """)

    # v3.10.0 — registro unico: anche pick e diritti in transazioni
    _migra_registro_unico()
    # v3.11.0 — cambio di stagione: dichiarazioni RFA, contratti rookie "a pezzi"
    _migra_stagioni()
    # v6.0.0 — registro delle azioni (accountability), condiviso con gli altri bot
    from shared import azioni
    azioni.migra(_q)
    from shared import watchlist          # v7.8.0: la watchlist dei GM
    watchlist.crea(_q)
    from shared import quasi_cup          # v7.9.0: Quasi NBA Cup (risultati di Q1/Q2: li scrive loucabot)
    quasi_cup.crea(_q)


# ── registro unico (v3.10.0) ──────────────────────────────────────────────────
#
# `transazioni` registra TUTTO quello che si muove in lega, con la colonna `oggetto`:
#   giocatore  movimento di un giocatore con contratto (firma, trade, taglio, …)
#   diritti    diritti di una 2nd non firmata (trade, attivazione, scadenza)
#   pick       una pick (trade, draft)
#   squadra    evento della sola squadra (es. tagli gratuiti pre-bot da contare)
# Il roster si ricostruisce SOLO dalla vista `movimenti_giocatori`: un diritto ceduto
# non deve mai sembrare un giocatore in rosa. La prova tests/docs/letture_transazioni.py
# vieta di leggere `transazioni` fuori dalle funzioni ammesse.

def _migra_registro_unico() -> None:
    _q("ALTER TABLE transazioni ADD COLUMN IF NOT EXISTS oggetto TEXT NOT NULL DEFAULT 'giocatore'")
    _q("ALTER TABLE transazioni ADD COLUMN IF NOT EXISTS pick_id INT REFERENCES pick(id)")
    _q("ALTER TABLE transazioni ALTER COLUMN giocatore_id DROP NOT NULL")
    # tagli gratuiti pre-bot inseriti a mano agganciandoli a un giocatore qualsiasi (il primo
    # id): per il bot aste quel giocatore risultava tagliato → evento della sola squadra
    righe = _q("""UPDATE transazioni SET oggetto = 'squadra', giocatore_id = NULL
                  WHERE oggetto = 'giocatore' AND tipo = 'cut' AND gratuito AND contratto_id IS NULL
                    AND note LIKE 'Taglio gratuito registrato manualmente%%'
                  RETURNING id, team_id_da""", many=True) or []
    if righe:
        logger.warning("Registro unico: %d tagli gratuiti pre-bot staccati dal giocatore (%s)",
                       len(righe), ", ".join(r["team_id_da"] for r in righe))
    _q("""DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'transazioni_oggetto_check') THEN
              ALTER TABLE transazioni ADD CONSTRAINT transazioni_oggetto_check CHECK (
                (oggetto = 'giocatore' AND giocatore_id IS NOT NULL AND pick_id IS NULL) OR
                (oggetto = 'diritti'   AND giocatore_id IS NOT NULL AND pick_id IS NULL) OR
                (oggetto = 'pick'      AND pick_id IS NOT NULL AND giocatore_id IS NULL) OR
                (oggetto = 'squadra'   AND giocatore_id IS NULL AND pick_id IS NULL));
            END IF;
          END $$""")
    _q("CREATE INDEX IF NOT EXISTS idx_transazioni_pick ON transazioni (pick_id, timestamp DESC) "
       "WHERE pick_id IS NOT NULL")
    _q("CREATE OR REPLACE VIEW movimenti_giocatori AS SELECT * FROM transazioni WHERE oggetto = 'giocatore'")
    # roster_attuale (usata dai ruoli: minimi, regola 60 giorni, posizioni) prendeva l'ultimo
    # movimento CON una squadra di arrivo: chi era stato tagliato o era decaduto restava nel
    # roster della squadra di prima. Ora = contratti attivi, come tutto il resto.
    _q("""CREATE OR REPLACE VIEW roster_attuale AS
          SELECT g.id AS giocatore_id, g.nome_common, g.nome_norm, c.team_id,
                 u.tipo AS ultimo_movimento, u.timestamp, c.importo, c.anni_originali,
                 c.stagione_firma, c.tipo AS tipo_contratto
          FROM contratti c JOIN giocatori g ON g.id = c.giocatore_id
          LEFT JOIN LATERAL (SELECT m.tipo, m.timestamp FROM movimenti_giocatori m
                             WHERE m.giocatore_id = g.id ORDER BY m.timestamp DESC, m.id DESC LIMIT 1) u ON TRUE
          WHERE c.attivo = TRUE""")
    _q("DROP VIEW IF EXISTS firme")
    _q("""CREATE VIEW firme AS
          SELECT t.*, g.nome_common, g.nome_norm, c.importo, c.anni_originali
          FROM movimenti_giocatori t
          JOIN giocatori g ON g.id = t.giocatore_id
          LEFT JOIN contratti c ON c.id = t.contratto_id
          WHERE t.tipo IN ('signed', 'rookie_firma', '10day_firma')""")
    # trade eseguite ma rimaste 'annullata' (vecchio /annulla_trade_admin che andava in errore
    # a metà): movimenti di esecuzione presenti, nessun annullamento → era ed è approvata
    corrette = _q("""UPDATE trade t SET stato = 'approvata'
                     WHERE t.stato = 'annullata' AND t.approvata_at IS NOT NULL AND t.trade_ref IS NOT NULL
                       AND EXISTS (SELECT 1 FROM transazioni x WHERE x.trade_id = t.id AND x.oggetto = 'giocatore'
                                     AND COALESCE(x.note, '') NOT LIKE 'ANNULLAMENTO%%')
                       AND NOT EXISTS (SELECT 1 FROM transazioni x WHERE x.trade_id = t.id
                                         AND x.note LIKE 'ANNULLAMENTO%%')
                     RETURNING trade_ref""", many=True) or []
    if corrette:
        logger.warning("Registro unico: trade eseguite ma segnate annullate, rimesse approvate: %s",
                       ", ".join(r["trade_ref"] for r in corrette))
    try:
        crea_storico_pick_diritti()
    except Exception as e:
        logger.error("Storico pick e diritti NON creato (nessuna modifica): %s", e)


# ── anni dei contratti e cambio di stagione (v3.11.0) ─────────────────────────
#
# Gli anni residui si CALCOLANO: anni_originali − (stagione − stagione_firma), senza minimo.
# Un contratto finito è x0: resta attivo durante l'offseason (si vede, si può scambiare,
# dichiarare RFA, rinnovare se è un rookie), ma NON pesa: né cap né slot. L'unico x0 che
# pesa è l'RFA dichiarato, sul cap e non sugli slot. Scade all'inizio della FA.
# Ogni cambio di importo (rookie al II e al IV anno, rinnovi) = contratto nuovo.

# Anni residui, frammenti SQL e conti di cap e slot: un'implementazione sola per i due bot
# in shared/cap.py (v3.12.0). Qui restano i nomi che il resto del bot usa già.
from shared import cap as _cap                                   # noqa: E402
from shared.cap import anni_residui, SQL_IN_CORSO, SQL_RFA       # noqa: E402,F401  (riesportati)


def _migrazione_fatta(nome: str) -> bool:
    return bool(_qval("SELECT 1 FROM migrazioni WHERE nome = %s", (nome,)))


def _migra_stagioni() -> None:
    _q("""CREATE TABLE IF NOT EXISTS migrazioni (
            nome     TEXT PRIMARY KEY,
            eseguita TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
    # v8.10.0 (Luca, 08/12): le versioni già annunciate sul canale log del main (rilasci.py)
    # v8.11.0 (Luca, 10/12: «ben distinti tra i dati ben formattati poiché originati nel bot e le cose importate
    # parzialmente»): i dati importati da fuori (archivi degli anni prima del bot, parziali, ognuno col suo formato)
    # nello schema `storico`, che scrivono solo i comandi di import del dev; quelli che nascono nel bot restano qui.
    _q("CREATE SCHEMA IF NOT EXISTS storico")
    _q("""DO $$ BEGIN                              -- una prova della v8.11.0 nello schema public: via
             IF to_regclass('public.gm_genealogia') IS NOT NULL THEN DROP TABLE public.gm_genealogia; END IF;
           END $$""")
    _q("""CREATE TABLE IF NOT EXISTS storico.gm_genealogia (    -- importata: la catena dei GM prima del bot
            team_id TEXT NOT NULL,
            ordine  INT  NOT NULL,
            gm      TEXT NOT NULL,
            nota    TEXT,
            PRIMARY KEY (team_id, ordine))""")
    _q("""CREATE TABLE IF NOT EXISTS gm_passaggi (               -- del bot: ogni /riassegna, con la data
            id       SERIAL PRIMARY KEY,
            team_id  TEXT NOT NULL,
            da_gm    TEXT,
            a_gm     TEXT NOT NULL,
            quando   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            da_chi   TEXT)""")
    _q("""CREATE TABLE IF NOT EXISTS rilasci_annunciati (
            versione TEXT PRIMARY KEY,
            quando   TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
    # dichiarazioni RFA: una per squadra e stagione; nelle trade decade prima delle aste RFA,
    # segue il giocatore con le aste aperte (settings.rfa_perso_in_trade)
    _q("""CREATE TABLE IF NOT EXISTS rfa_dichiarati (
            id            SERIAL PRIMARY KEY,
            stagione      TEXT NOT NULL,
            team_id       TEXT NOT NULL,
            giocatore_id  INT  NOT NULL REFERENCES giocatori(id),
            contratto_id  INT  NOT NULL REFERENCES contratti(id),
            stato         TEXT NOT NULL DEFAULT 'attiva' CHECK (stato IN ('attiva', 'revocata')),
            da            TEXT,
            creato        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            chiuso        TIMESTAMPTZ)""")
    _q("ALTER TABLE rfa_dichiarati ADD COLUMN IF NOT EXISTS nota TEXT")
    # v7.27.0 (Luca, 23/11): la protezione che chi cede la 1st per la prima volta mette nella trade
    _q("ALTER TABLE trade_items ADD COLUMN IF NOT EXISTS protezione JSONB")
    # v7.27.0 (Luca, 23/11): il draft a turni. Una riga per scelta (48: due giri da 24), con la pick (di chi era),
    # le posizioni perse per le penalità; chi sceglie si decide al momento (la pick si scambia fino alla scelta)
    try:                                   # v7.27.1: classifica finale, sanzioni, lottery (handlers/lottery.py)
        from handlers.lottery import migra as _migra_lottery
        _migra_lottery()
    except Exception as e:
        logger.warning("Migrazione della lottery: %s", e)
    _q("""CREATE TABLE IF NOT EXISTS draft (
            anno        TEXT PRIMARY KEY,
            stato       TEXT NOT NULL DEFAULT 'pronto' CHECK (stato IN ('pronto', 'in_corso', 'pausa', 'finito')),
            avviato_at  TIMESTAMPTZ,
            finito_at   TIMESTAMPTZ)""")
    _q("""CREATE TABLE IF NOT EXISTS draft_scelte (
            id              SERIAL PRIMARY KEY,
            anno            TEXT NOT NULL,
            giro            INT NOT NULL CHECK (giro IN (1, 2)),
            numero          INT NOT NULL,
            pick_id         INT NOT NULL REFERENCES pick(id),
            penalita        INT NOT NULL DEFAULT 0,
            stato           TEXT NOT NULL DEFAULT 'attesa' CHECK (stato IN ('attesa', 'proposta', 'approvata', 'fatta')),
            squadra         TEXT,
            via             TEXT,
            protetta        TEXT,
            nome_proposto   TEXT,
            proposto_da     BIGINT,
            giocatore_id    INT REFERENCES giocatori(id),
            fatta_at        TIMESTAMPTZ,
            UNIQUE (anno, numero))""")
    # messaggi sul canale che il bot aggiorna invece di riscrivere (v3.13.3: riepilogo RFA)
    _q("""CREATE TABLE IF NOT EXISTS messaggi_fissi (
            chiave      TEXT PRIMARY KEY,
            chat_id     BIGINT NOT NULL,
            message_id  BIGINT NOT NULL,
            aggiornato  TIMESTAMPTZ NOT NULL DEFAULT NOW())""")    # v3.13.1: "trade <id>" se decaduta con una trade
    # v7.36.0: il rookie legato alla pick con cui è stato scelto (il draft consuma la pick e crea il rookie legato a lei);
    # i rookie di prima si legano alla pick usata con lo stesso anno, giro e numero. Via scadenza_diritti, un campo vecchio
    # con date sbagliate che nessuno legge più (la scadenza dei diritti si calcola dalla trade deadline)
    _q("ALTER TABLE rookie ADD COLUMN IF NOT EXISTS pick_id INT REFERENCES pick(id)")
    _q("""UPDATE rookie r SET pick_id = p.id FROM pick p
          WHERE r.pick_id IS NULL AND p.scattata AND p.anno::text = r.anno_draft::text AND p.round = r.round
            AND p.numero_scelta = r.pick_numero
            AND NOT EXISTS (SELECT 1 FROM rookie r2 WHERE r2.pick_id = p.id)""")
    _q("CREATE UNIQUE INDEX IF NOT EXISTS idx_rookie_pick ON rookie (pick_id) WHERE pick_id IS NOT NULL")
    _q("ALTER TABLE rookie DROP COLUMN IF EXISTS scadenza_diritti")
    # v7.35.4: quando è cominciata ogni stagione della lega (entrata nei rinnovi): la stagione di una data passata
    # viene da qui e non dal 1° luglio, perché i rinnovi possono cadere prima o dopo
    _q("""CREATE TABLE IF NOT EXISTS inizi_stagione (
            stagione TEXT PRIMARY KEY,
            inizio   TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
    # v7.32.0 (Luca, 26/11): i rinnovi normali, uno da ¼ e uno da ½ per squadra e stagione. Annullabili entro 24
    # ore (annullato = quando): la riga resta, il rinnovo torna libero
    _q("""CREATE TABLE IF NOT EXISTS rinnovi_normali (
            id                SERIAL PRIMARY KEY,
            stagione          TEXT NOT NULL,
            team_id           TEXT NOT NULL,
            tipo              TEXT NOT NULL CHECK (tipo IN ('quarto', 'mezzo')),
            giocatore_id      INT  NOT NULL REFERENCES giocatori(id),
            contratto_vecchio INT  NOT NULL,
            contratto_nuovo   INT  NOT NULL,
            prima             TEXT NOT NULL,
            dopo              TEXT NOT NULL,
            da                TEXT,
            creato            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            annullato         TIMESTAMPTZ)""")
    _q("CREATE UNIQUE INDEX IF NOT EXISTS idx_rinnovi_normali ON rinnovi_normali (stagione, team_id, tipo) WHERE annullato IS NULL")
    # v7.38.0 (azioni annullabili): le spalmature tolte da un decadimento (ritiro, altra lega) o da /ritiro_fa, per
    # poterle rimettere annullandoli. gruppo = «dec:<movimento>» o «rit:<giocatore>:<epoch>»
    _q("""CREATE TABLE IF NOT EXISTS spalmature_tolte (
            id              SERIAL PRIMARY KEY,
            gruppo          TEXT NOT NULL,
            team_id         TEXT NOT NULL,
            giocatore_id    INT  NOT NULL,
            stagione_taglio TEXT NOT NULL,
            stagione        TEXT NOT NULL,
            importo         INT  NOT NULL,
            transazione_id  INT,
            tolta           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            rimessa         TIMESTAMPTZ)""")
    _q("CREATE INDEX IF NOT EXISTS idx_spalmature_tolte ON spalmature_tolte (gruppo)")
    _q("CREATE UNIQUE INDEX IF NOT EXISTS idx_rfa_squadra ON rfa_dichiarati (stagione, team_id) WHERE stato = 'attiva'")
    _q("CREATE UNIQUE INDEX IF NOT EXISTS idx_rfa_giocatore ON rfa_dichiarati (stagione, giocatore_id) WHERE stato = 'attiva'")
    # contratti rookie: fino alla v3.10 stagione_firma era l'anno di firma della scala per
    # tutti i "pezzi" (II, III, IV anno), con gli anni del pezzo in corso. Con gli anni
    # calcolati un II anno risulterebbe già x0: stagione_firma = stagione in corso per i
    # pezzi successivi al I anno. Una volta sola.
    if not _migrazione_fatta("rookie_pezzi_v3_11"):
        from settings import stagione_corrente
        st = stagione_corrente()
        righe = _q("""UPDATE contratti c SET stagione_firma = %s
                      FROM rookie r
                      WHERE c.tipo = 'rookie' AND c.attivo AND r.giocatore_id = c.giocatore_id AND r.firmato
                        AND r.anno_firma IS NOT NULL AND c.stagione_firma = r.anno_firma
                        AND %s::int - r.anno_firma::int BETWEEN 1 AND 3
                      RETURNING c.id""", (st, st), many=True) or []
        _q("INSERT INTO migrazioni (nome) VALUES ('rookie_pezzi_v3_11') ON CONFLICT DO NOTHING")
        logger.warning("Contratti rookie: %d pezzi successivi al I anno portati alla stagione %s.", len(righe), st)


# Una dichiarazione vale finché il contratto x0 a cui si riferisce è attivo: quando l'asta
# RFA si conclude il bot aste lo chiude (firma del vincitore, pareggio o rilascio) e la
# dichiarazione smette di pesare da sola, senza che il bot aste debba toccarla.

def rfa_dichiarato(giocatore_id: int, stagione: str) -> dict | None:
    """La dichiarazione RFA in vigore del giocatore in quella stagione, se c'è."""
    return _q("""SELECT rd.* FROM rfa_dichiarati rd JOIN contratti c ON c.id = rd.contratto_id AND c.attivo
                 WHERE rd.giocatore_id = %s AND rd.stagione = %s AND rd.stato = 'attiva'""",
              (giocatore_id, stagione), one=True)


def rfa_squadra(team_id: str, stagione: str) -> dict | None:
    """L'RFA dichiarato dalla squadra in quella stagione e ancora in vigore (con il nome)."""
    return _q("""SELECT rd.*, g.nome_common, c.importo FROM rfa_dichiarati rd
                 JOIN giocatori g ON g.id = rd.giocatore_id
                 JOIN contratti c ON c.id = rd.contratto_id AND c.attivo
                 WHERE rd.team_id = %s AND rd.stagione = %s AND rd.stato = 'attiva'""",
              (team_id, stagione), one=True)


def rfa_usata(team_id: str, stagione: str) -> dict | None:
    """La dichiarazione della squadra nella stagione anche se l'asta è già conclusa (una sola
    RFA a stagione)."""
    return _q("""SELECT rd.*, g.nome_common FROM rfa_dichiarati rd JOIN giocatori g ON g.id = rd.giocatore_id
                 WHERE rd.team_id = %s AND rd.stagione = %s AND rd.stato = 'attiva'""",
              (team_id, stagione), one=True)


def sposta_rfa_trade(cur, giocatore_id: int, team_da: str, team_a: str, stagione: str) -> None:
    """Trade con le aste RFA aperte: la dichiarazione segue il giocatore (dentro la transazione
    della trade; il bot aste allinea da solo il proprietario dell'asta)."""
    cur.execute("UPDATE rfa_dichiarati SET team_id = %s WHERE giocatore_id = %s AND team_id = %s "
                "AND stagione = %s AND stato = 'attiva'", (team_a, giocatore_id, team_da, stagione))


def get_messaggio_fisso(chiave: str) -> dict | None:
    return _q("SELECT * FROM messaggi_fissi WHERE chiave = %s", (chiave,), one=True)


def set_messaggio_fisso(chiave: str, chat_id: int, message_id: int) -> None:
    _q("""INSERT INTO messaggi_fissi (chiave, chat_id, message_id) VALUES (%s, %s, %s)
          ON CONFLICT (chiave) DO UPDATE SET chat_id = EXCLUDED.chat_id, message_id = EXCLUDED.message_id,
                                             aggiornato = NOW()""", (chiave, chat_id, message_id))


def rfa_stagione(stagione: str) -> list[dict]:
    """Dichiarazioni RFA in vigore della stagione (anche ad asta conclusa), con nome e importo."""
    return _q("""SELECT rd.*, g.nome_common, c.importo FROM rfa_dichiarati rd
                 JOIN giocatori g ON g.id = rd.giocatore_id JOIN contratti c ON c.id = rd.contratto_id
                 WHERE rd.stagione = %s AND rd.stato = 'attiva' ORDER BY rd.team_id""", (stagione,), many=True) or []


def revoca_rfa_trade(cur, giocatore_id: int, team_da: str, stagione: str, trade_id: int) -> bool:
    """Trade prima delle aste RFA: la dichiarazione decade. Resta alla squadra che l'aveva fatta,
    revocata e segnata con la trade (per l'annullamento): quella squadra può dichiararne un altro."""
    cur.execute("UPDATE rfa_dichiarati SET stato = 'revocata', chiuso = NOW(), nota = %s "
                "WHERE giocatore_id = %s AND team_id = %s AND stagione = %s AND stato = 'attiva'",
                (f"trade {trade_id}", giocatore_id, team_da, stagione))
    return cur.rowcount > 0


def ripristina_rfa_trade(cur, giocatore_id: int, team_id: str, stagione: str, trade_id: int) -> bool:
    """Annullamento di una trade che aveva fatto decadere la dichiarazione: torna in vigore, se
    intanto la squadra non ne ha dichiarato un altro e nessuno ha dichiarato il giocatore."""
    cur.execute("""UPDATE rfa_dichiarati rd SET stato = 'attiva', chiuso = NULL,
                          nota = 'tornata con l''annullamento della trade ' || %s
                   WHERE rd.giocatore_id = %s AND rd.team_id = %s AND rd.stagione = %s
                     AND rd.stato = 'revocata' AND rd.nota = %s
                     AND NOT EXISTS (SELECT 1 FROM rfa_dichiarati x WHERE x.stagione = rd.stagione
                                     AND x.stato = 'attiva' AND (x.team_id = rd.team_id OR x.giocatore_id = rd.giocatore_id))""",
                (str(trade_id), giocatore_id, team_id, stagione, f"trade {trade_id}"))
    return cur.rowcount > 0


def peso_cap_giocatore(giocatore_id: int, stagione: str) -> int:
    """Quanto pesa sul cap il contratto attivo del giocatore: importo (o DPE) se è in corso
    o è un RFA dichiarato, 0 se è un x0 non dichiarato o non c'è contratto."""
    return _cap.peso_cap(_q, giocatore_id, stagione)


def occupa_slot(giocatore_id: int, stagione: str) -> bool:
    """Il contratto attivo del giocatore occupa uno slot (in corso, senza DPE pre-deadline)."""
    return _cap.occupa_slot(_q, giocatore_id, stagione)


class StoricoNonCoerente(Exception):
    """Lo storico ricostruito non porta allo stato di oggi: non si scrive niente."""


def storico_pick_diritti_presente(cur=None) -> bool:
    """Lo storico di pick e diritti esiste (righe 'iniziale'). Finché non c'è, trade,
    attivazioni e scadenze NON scrivono righe di pick/diritti: lo storico si crea tutto
    insieme con crea_storico_pick_diritti(), mai a metà."""
    sql = "SELECT 1 FROM transazioni WHERE tipo = 'iniziale' AND oggetto IN ('pick', 'diritti') LIMIT 1"
    if cur is not None:
        cur.execute(sql)
        return cur.fetchone() is not None
    return bool(_qval(sql))


def _eventi_trade_asset(cur) -> dict:
    """{('pick', pick_id) | ('diritti', giocatore_id): [eventi]} dalle trade eseguite.
    Evento = (timestamp, da, a, trade_id, nota). Una trade annullata con /annulla_trade_admin
    ha i movimenti 'ANNULLAMENTO …' dei giocatori: lì c'è l'ora dell'annullamento."""
    cur.execute("""SELECT t.id, t.trade_ref, t.stato, t.approvata_at, t.aggiornato,
                          (SELECT MIN(x.timestamp) FROM transazioni x WHERE x.trade_id = t.id
                             AND x.note LIKE 'ANNULLAMENTO%%') AS annullata_at
                   FROM trade t WHERE t.approvata_at IS NOT NULL""")
    trade = {r["id"]: r for r in cur.fetchall()}
    cur.execute("SELECT * FROM trade_items WHERE tipo IN ('pick', 'diritti') ORDER BY id")
    eventi = {}
    for i in cur.fetchall():
        t = trade.get(i["trade_id"])
        if not t:
            continue
        chiave = ("pick", i["pick_id"]) if i["tipo"] == "pick" else ("diritti", i["giocatore_id"])
        lista = eventi.setdefault(chiave, [])
        lista.append([t["approvata_at"], i["team_id_da"], i["team_id_a"], t["id"], t["trade_ref"], t])
        if t["annullata_at"]:
            lista.append([t["annullata_at"], i["team_id_a"], i["team_id_da"], t["id"],
                          f"ANNULLAMENTO {t['trade_ref']}", t])
    return eventi


def crea_storico_pick_diritti(forza: bool = False) -> dict:
    """Crea lo storico di pick e diritti in `transazioni` (una volta sola), ricostruendolo
    dalle trade eseguite, in un'unica transazione DB:
      1. per ogni pick e diritto si parte dal proprietario di OGGI e si annullano all'indietro
         le trade che l'hanno mosso → proprietario all'inizio del bot;
      2. riga 'iniziale' a quella data + una riga per ogni trade (e annullamento);
      3. si VERIFICA che rigiocando tutto si arrivi al proprietario di oggi.
    Se un solo pick/diritto non torna → StoricoNonCoerente e nessuna riga scritta.
    Una trade di sole pick annullata non lascia movimenti con l'ora: se lo stato di oggi
    dice che è stata annullata, si considera annullata all'ora di `aggiornato`."""
    import psycopg2.extras
    if storico_pick_diritti_presente() and not forza:
        return {"gia_presente": True}
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if forza:
                cur.execute("DELETE FROM transazioni WHERE oggetto IN ('pick', 'diritti')")
            cur.execute("SELECT MIN(timestamp) AS t0 FROM transazioni")
            t0 = (cur.fetchone() or {}).get("t0")
            cur.execute("SELECT NOW() AS ora")
            ora = cur.fetchone()["ora"]
            t0 = t0 or ora
            cur.execute("SELECT id, proprietario_att, scattata FROM pick")
            pick = {r["id"]: r for r in cur.fetchall()}
            cur.execute("SELECT giocatore_id, team_id, firmato, diritti_scaduti FROM rookie WHERE round = 2")
            diritti = {r["giocatore_id"]: r for r in cur.fetchall()}
            eventi = _eventi_trade_asset(cur)

            def oggi(chiave):
                if chiave[0] == "pick":
                    p = pick.get(chiave[1])
                    return None if (not p or p["scattata"]) else p["proprietario_att"]
                d = diritti.get(chiave[1])
                return None if (not d or d["firmato"] or d["diritti_scaduti"]) else d["team_id"]

            # asset da ricostruire: tutte le pick, i diritti attivi e quelli mossi in trade
            chiavi = {("pick", pid) for pid in pick}
            chiavi |= {("diritti", g) for g, d in diritti.items() if not d["firmato"] and not d["diritti_scaduti"]}
            chiavi |= set(eventi)
            # diritti chiusi dopo l'inizio del bot (attivati/scaduti): riga di chiusura
            chiusure = {}
            cur.execute("""SELECT giocatore_id, MIN(timestamp) AS ts, MIN(team_id_a) AS team FROM transazioni
                           WHERE oggetto = 'giocatore' AND tipo = 'rookie_firma' GROUP BY giocatore_id""")
            for r in cur.fetchall():
                if ("diritti", r["giocatore_id"]) in chiavi:
                    chiusure[("diritti", r["giocatore_id"])] = (r["ts"], "rookie_firma")

            righe, problemi = [], []
            for chiave in sorted(chiavi, key=str):
                ev = sorted(eventi.get(chiave, []), key=lambda e: e[0])
                proprietario = oggi(chiave)
                chiusura = chiusure.get(chiave)
                if chiusura:
                    # chiuso con l'attivazione: prima dell'attivazione era di chi l'ha attivato
                    proprietario = diritti[chiave[1]]["team_id"]
                elif proprietario is None and chiave[0] == "diritti":
                    problemi.append(f"{chiave}: diritti chiusi senza attivazione registrata")
                    continue
                aggiunti = []
                for e in reversed(ev):
                    ts, da, a, tid, nota, t = e
                    if proprietario == a:
                        proprietario = da
                    elif proprietario == da and t["stato"] != "approvata" and not t["annullata_at"] \
                            and not nota.startswith("ANNULLAMENTO"):
                        # eseguita e poi annullata senza lasciare l'ora: annullata a `aggiornato`
                        aggiunti.append([t["aggiornato"], a, da, tid, f"ANNULLAMENTO {t['trade_ref']}", t])
                    else:
                        problemi.append(f"{chiave}: {nota} sposta {da}→{a}, ma il proprietario risulta {proprietario}")
                        break
                ev = sorted(ev + aggiunti, key=lambda e: e[0])
                if any(e[0] < t0 for e in ev):
                    problemi.append(f"{chiave}: trade precedente all'inizio del registro")
                righe.append((chiave, proprietario, ev, chiusura))
            if problemi:
                raise StoricoNonCoerente("; ".join(problemi[:20]))

            nuove = 0
            for (oggetto, ident), iniziale, ev, chiusura in righe:
                col = "pick_id" if oggetto == "pick" else "giocatore_id"
                def ins(ts, tipo, da, a, trade_id=None, nota=None):
                    cur.execute(f"INSERT INTO transazioni (oggetto, {col}, tipo, team_id_da, team_id_a, "
                                f"stagione, trade_id, note, timestamp) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                                (oggetto, ident, tipo, da, a, _stagione_di(ts), trade_id, nota, ts))
                if iniziale is not None:
                    ins(t0, "iniziale", None, iniziale, nota="Situazione all'avvio del registro (v3.10.0)")
                    nuove += 1
                for ts, da, a, tid, nota, _t in ev:
                    ins(ts, "traded", da, a, tid, nota)
                    nuove += 1
                if chiusura:
                    ins(chiusura[0], chiusura[1], diritti[ident]["team_id"], None,
                        nota="Diritti attivati")
                    nuove += 1

            # verifica: l'ultimo movimento di ogni pick/diritto = proprietario di oggi
            errori = _verifica_storico_asset(cur)
            if errori:
                raise StoricoNonCoerente("verifica finale: " + "; ".join(errori[:20]))
    if righe:
        logger.warning("Registro unico: storico di pick e diritti creato (%d righe, %d asset).", nuove, len(righe))
    return {"righe": nuove, "asset": len(righe)}


def controlli_coerenza() -> list[str]:
    """Controllo notturno (v3.10.0): stato di oggi e registro devono dire la stessa cosa.
      - ogni giocatore: squadra del contratto attivo = squadra dell'ultimo movimento;
      - nessun giocatore con due contratti attivi;
      - pick e diritti: proprietario di oggi = ultimo movimento (se lo storico esiste).
    Restituisce i problemi trovati (lista vuota = tutto a posto)."""
    import psycopg2.extras
    problemi = []
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                WITH ult AS (SELECT DISTINCT ON (giocatore_id) giocatore_id, team_id_a, tipo
                             FROM movimenti_giocatori ORDER BY giocatore_id, timestamp DESC, id DESC),
                     att AS (SELECT giocatore_id, team_id FROM contratti WHERE attivo = TRUE)
                SELECT g.nome_common, att.team_id AS contratto, ult.team_id_a AS movimento, ult.tipo
                FROM giocatori g LEFT JOIN att ON att.giocatore_id = g.id LEFT JOIN ult ON ult.giocatore_id = g.id
                WHERE att.team_id IS DISTINCT FROM ult.team_id_a
                  AND (att.team_id IS NOT NULL OR ult.team_id_a IS NOT NULL)
                ORDER BY g.nome_common""")
            for r in cur.fetchall():
                problemi.append(f"{r['nome_common']}: contratto {r['contratto'] or 'nessuno'}, "
                                f"ultimo movimento {r['movimento'] or 'fuori squadra'} ({r['tipo'] or '—'})")
            cur.execute("""SELECT g.nome_common, count(*) AS n FROM contratti c JOIN giocatori g ON g.id = c.giocatore_id
                           WHERE c.attivo = TRUE GROUP BY g.nome_common HAVING count(*) > 1""")
            for r in cur.fetchall():
                problemi.append(f"{r['nome_common']}: {r['n']} contratti attivi")
            if storico_pick_diritti_presente(cur):
                problemi += _verifica_storico_asset(cur)
            else:
                problemi.append("storico di pick e diritti non ancora creato (vedi log di avvio)")
            problemi += _verifica_contratti_stagione(cur)
    return problemi


FASI_CON_X0 = ("offseason-rinnovi", "offseason-draft", "offseason-rfa")


def _verifica_contratti_stagione(cur) -> list[str]:
    """v3.11: contratti finiti (x0) ancora attivi fuori dalle fasi in cui possono esserci
    (rinnovi, draft, RFA: all'inizio della FA scadono) e rookie oltre il IV anno di scala."""
    import settings
    s = settings.stagione_corrente()
    errori = []
    if settings.fase() not in FASI_CON_X0:
        cur.execute(f"""SELECT g.nome_common, c.team_id FROM contratti c JOIN giocatori g ON g.id = c.giocatore_id
                        WHERE c.attivo AND NOT ({SQL_IN_CORSO}) AND NOT {SQL_RFA} ORDER BY c.team_id""", (s, s))
        errori += [f"{r['nome_common']} ({r['team_id']}): contratto finito (x0) ancora attivo" for r in cur.fetchall()]
    cur.execute("""SELECT g.nome_common, c.team_id, r.anno_firma FROM contratti c
                   JOIN rookie r ON r.giocatore_id = c.giocatore_id AND r.firmato
                   JOIN giocatori g ON g.id = c.giocatore_id
                   WHERE c.attivo AND c.tipo = 'rookie' AND %s::int - r.anno_firma::int >= 4""", (s,))
    errori += [f"{r['nome_common']} ({r['team_id']}): contratto rookie oltre il IV anno (firma {r['anno_firma']}): "
               f"manca il passaggio di fine scala (/dev_stagione rifai)" for r in cur.fetchall()]
    return errori


def segna_inizio_stagione(stagione) -> None:
    """v7.35.4: la stagione `stagione` comincia adesso (entrando nei rinnovi). Solo la prima volta."""
    _q("INSERT INTO inizi_stagione (stagione) VALUES (%s) ON CONFLICT (stagione) DO NOTHING", (str(stagione),))


def stagione_al(ts) -> int:
    """v7.35.4: la stagione della lega a una data. Dagli inizi registrati (l'ultima cominciata prima di quella data);
    prima del primo registrato, la regola del 1° luglio ma mai oltre la stagione prima di quella registrata."""
    if isinstance(ts, str):
        from datetime import datetime as _dt
        ts = _dt.fromisoformat(ts)
    regola = ts.year if ts.month >= 7 else ts.year - 1
    try:
        r = _q("SELECT stagione FROM inizi_stagione WHERE inizio <= %s ORDER BY inizio DESC LIMIT 1", (ts,), one=True)
        if r:
            return int(r["stagione"])
        r = _q("SELECT stagione FROM inizi_stagione WHERE inizio > %s ORDER BY inizio LIMIT 1", (ts,), one=True)
    except Exception:
        r = None
    return min(regola, int(r["stagione"]) - 1) if r else regola


def get_impatto_taglio_team_at(team_id: str, stagione: str, timestamp_iso: str) -> list:
    """v7.35.4: le rate dei tagli che pesano sulla stagione, ma solo dei tagli fatti entro quella data (senza
    movimento collegato: rate vecchie, contano sempre)."""
    return _q("""SELECT cs.*, g.nome_common FROM impatto_taglio cs JOIN giocatori g ON g.id = cs.giocatore_id
                 LEFT JOIN movimenti_giocatori t ON t.id = cs.transazione_id
                 WHERE cs.team_id = %s AND cs.stagione = %s AND (t.id IS NULL OR t.timestamp <= %s)""",
              (team_id, str(stagione), timestamp_iso), many=True) or []


def cap_at(team_id: str, timestamp_iso: str) -> int:
    """v7.35.4: il cap occupato a una data, dal registro: contratti di quel momento che pesano (x0 fuori tranne gli
    RFA, 10-day fuori), con la DPE già approvata e il minimo Cam Thomas, più le rate dei tagli già fatti."""
    s = str(stagione_al(timestamp_iso))
    dpe = get_dpe_at(team_id, s, timestamp_iso)
    tot = 0
    for r in get_roster_team_at(team_id, timestamp_iso):
        if r.get("tipo_contratto") == "10day" or (r.get("x0") and not r.get("rfa")):
            continue
        proprio = int(r.get("importo_originale") or r.get("importo") or 0)
        proprio = int(dpe.get(r["giocatore_id"], proprio))
        tot += max(proprio, int(r.get("cam_thomas") or 0))
    return tot + sum(int(i["importo"]) for i in get_impatto_taglio_team_at(team_id, s, timestamp_iso))


def _stagione_di(ts) -> str:
    """Stagione della lega a una data: da luglio quella che inizia."""
    return str(ts.year if ts.month >= 7 else ts.year - 1)


def _verifica_storico_asset(cur) -> list[str]:
    """Pick e diritti il cui ultimo movimento non porta al proprietario di oggi."""
    cur.execute("""SELECT p.id, p.proprietario_orig, p.anno, p.round, p.proprietario_att, p.scattata, u.team_id_a
                   FROM pick p LEFT JOIN LATERAL (
                       SELECT team_id_a FROM transazioni t WHERE t.oggetto = 'pick' AND t.pick_id = p.id
                       ORDER BY t.timestamp DESC, t.id DESC LIMIT 1) u ON TRUE
                   WHERE u.team_id_a IS DISTINCT FROM (CASE WHEN p.scattata THEN NULL ELSE p.proprietario_att END)""")
    errori = [f"pick {r['anno']} r{r['round']} di {r['proprietario_orig']}: oggi {r['proprietario_att']}, "
              f"storico {r['team_id_a']}" for r in cur.fetchall()]
    cur.execute("""SELECT r.giocatore_id, g.nome_common, r.team_id, r.firmato, r.diritti_scaduti, u.team_id_a, u.c
                   FROM rookie r JOIN giocatori g ON g.id = r.giocatore_id
                   LEFT JOIN LATERAL (
                       SELECT team_id_a, 1 AS c FROM transazioni t WHERE t.oggetto = 'diritti' AND t.giocatore_id = r.giocatore_id
                       ORDER BY t.timestamp DESC, t.id DESC LIMIT 1) u ON TRUE
                   WHERE r.round = 2 AND (
                     (NOT r.firmato AND NOT r.diritti_scaduti AND u.team_id_a IS DISTINCT FROM r.team_id)
                     OR ((r.firmato OR r.diritti_scaduti) AND u.c IS NOT NULL AND u.team_id_a IS NOT NULL))""")
    errori += [f"diritti di {r['nome_common']}: oggi {r['team_id'] if not (r['firmato'] or r['diritti_scaduti']) else 'chiusi'}, "
               f"storico {r['team_id_a']}" for r in cur.fetchall()]
    return errori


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


def _q(sql: str, params=(), *, many=False, one=False):
    """Esegue una query e restituisce righe come dict."""
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            if one:
                return cur.fetchone()
            if many:
                return cur.fetchall()
            return None


def _qval(sql: str, params=()):
    """Esegue una query e restituisce il valore scalare della prima colonna."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return row[0] if row else None


# ── giocatori ─────────────────────────────────────────────────────────────────

def get_giocatore(gid: int) -> dict | None:
    return _q("SELECT * FROM giocatori WHERE id = %s", (gid,), one=True)

def movimenti_carriera(gid: int, dal) -> list:
    """Per /carriera (v6.5.0): i movimenti del giocatore e dei suoi diritti rookie dal giorno `dal`,
    in ordine, col contratto. Legge `transazioni` perché servono anche i diritti (oggetto
    'diritti'): solo lettura, solo questo giocatore."""
    return _q("""SELECT t.id, t.timestamp, t.tipo, t.oggetto, t.team_id_da, t.team_id_a, t.stagione, t.trade_id,
                        t.rookie_scale, t.note, c.importo, c.anni_originali, c.stagione_firma, c.tipo AS tipo_contratto,
                        tr.trade_ref
                 FROM transazioni t LEFT JOIN contratti c ON c.id = t.contratto_id LEFT JOIN trade tr ON tr.id = t.trade_id
                 WHERE t.giocatore_id = %s AND t.oggetto IN ('giocatore', 'diritti') AND t.timestamp >= %s
                 ORDER BY t.timestamp, t.id""", (gid, dal), many=True) or []

def cerca_giocatori(nome_norm: str) -> list:
    """Il pezzo di nome dentro nome_norm; se non c'è e le parole sono più d'una, ognuna in qualsiasi ordine
    («clowney noah» trova Noah Clowney; Luca, 31/10)."""
    from shared.parole_nome import identico, verbatim
    v = verbatim(nome_norm)
    if v is not None:                    # v7.25.0: tra apici solo il nome esatto, suffissi compresi (Luca, 22/11)
        return [g for g in (_q("SELECT * FROM giocatori ORDER BY nome_common", many=True) or []) if identico(v, g["nome_common"])]
    righe = _q("SELECT * FROM giocatori WHERE nome_norm ILIKE %s ORDER BY nome_common", (f"%{nome_norm}%",), many=True)
    parole = [p for p in (nome_norm or "").split() if p]
    if righe or len(parole) < 2:
        return righe
    return _q("SELECT * FROM giocatori WHERE " + " AND ".join(["nome_norm ILIKE %s"] * len(parole)) + " ORDER BY nome_common",
              tuple(f"%{p}%" for p in parole), many=True)

def get_roster_team(team_id: str, senza_10day: bool = False) -> list:
    """Roster attuale con data_nascita e anni_scala per il PNG roster.
    L'importo tiene conto della DPE attiva per la stagione corrente. `senza_10day`: per le
    liste di chi si può scambiare, tagliare, mettere in DPE o far decadere (il 10-day no)."""
    from settings import stagione_corrente
    stagione = stagione_corrente()
    righe = _q(
        f"""SELECT g.id AS giocatore_id, g.nome_common, g.nome_norm, g.data_nascita,
                  GREATEST(COALESCE(d.importo_dpe, c.importo), COALESCE({_cap.SQL_CAM_THOMAS}, 0)) AS importo,
                  c.importo AS importo_originale, c.id AS contratto_id,
                  {_cap.SQL_CAM_THOMAS} AS cam_thomas,
                  c.anni_originali, c.stagione_firma, c.tipo AS tipo_contratto,
                  CASE WHEN c.tipo = 'rookie' AND r.anno_firma IS NOT NULL
                       THEN %s::int - r.anno_firma::int ELSE 0 END AS anni_scala,
                  (c.anni_originali - (%s::int - c.stagione_firma::int)) AS anni_residui,
                  {_cap.sql_rfa(_q)} AS rfa,
                  {_cap.colonne_roster(_q)},
                  (d.id IS NOT NULL) AS ha_dpe
           FROM contratti c
           JOIN giocatori g ON g.id = c.giocatore_id
           LEFT JOIN rookie r ON r.giocatore_id = g.id AND r.firmato = TRUE
           LEFT JOIN dpe d ON d.giocatore_id = g.id AND d.team_id = c.team_id AND d.stagione = %s
           WHERE c.team_id = %s AND c.attivo = TRUE""",
        (stagione, stagione, stagione) + (stagione,) * 5 + (stagione, team_id), many=True
    ) or []
    for r in righe:
        r["x0"] = r["anni_residui"] <= 0
    if senza_10day:
        righe = [r for r in righe if r["tipo_contratto"] != "10day"]
    return righe


def cap_roster(roster: list) -> int:
    """Cap dei contratti di un roster di get_roster_team / get_roster_team_at (senza l'impatto
    dei tagli): le righe di get_roster_team hanno già `pesa_cap` da shared/cap.py; per i
    roster a una data vale la stessa regola sui campi della riga (niente x0 tranne gli RFA)."""
    return sum(int(r.get("importo") or 0) for r in roster
               if (r["pesa_cap"] if "pesa_cap" in r else (not r.get("x0") or r.get("rfa"))))


def slot_occupati(roster: list, pre_deadline: bool | None = None) -> int:
    """Quanti slot occupa un roster di get_roster_team: `occupa_slot` di ogni riga, calcolato
    da shared/cap.py (in corso, senza DPE approvata prima della deadline). `pre_deadline` non
    serve più (conta il momento dell'approvazione della DPE) e resta per compatibilità."""
    return sum(1 for r in roster if r.get("occupa_slot"))


# ── contratti ─────────────────────────────────────────────────────────────────

def get_contratto_attivo(giocatore_id: int) -> dict | None:
    return _q(
        "SELECT * FROM contratti WHERE giocatore_id = %s AND attivo = TRUE",
        (giocatore_id,), one=True
    )

def get_contratti_team(team_id: str) -> list:
    return _q(
        "SELECT c.*, g.nome_common FROM contratti c JOIN giocatori g ON g.id = c.giocatore_id "
        "WHERE c.team_id = %s AND c.attivo = TRUE ORDER BY c.importo DESC",
        (team_id,), many=True
    )

def cap_occupato_team(team_id: str, stagione: str) -> int:
    """Cap totale occupato = contratti che pesano (in corso, o x0 dichiarati RFA), con la DPE
    della stagione, + impatto dei tagli della stagione. Calcolo in shared/cap.py, lo stesso
    del bot aste (v3.12.0)."""
    return _cap.cap_occupato(_q, team_id, stagione)


# ── trade ─────────────────────────────────────────────────────────────────────

def _next_bozza_num(team_id: str) -> int:
    """Calcola il prossimo bozza_num per questo team."""
    val = _qval(
        "SELECT COALESCE(MAX(bozza_num), 0) + 1 FROM trade "
        "WHERE proposta_da = %s",
        (team_id,)
    )
    return val or 1


def crea_trade_bozza(team_id: str, n_squadre: int, stagione: str) -> int:
    """Crea una bozza di trade con bozza_num progressivo per team."""
    num = _next_bozza_num(team_id)
    return _qval(
        "INSERT INTO trade (stagione, stato, n_squadre, proposta_da, bozza_num) "
        "VALUES (%s, 'bozza', %s, %s, %s) RETURNING id",
        (stagione, n_squadre, team_id, num)
    )


def approva_trade(trade_id: int, trade_ref: str, approvata_da: str):
    """Segna la trade come approvata con trade_ref, admin e timestamp."""
    _q(
        "UPDATE trade SET stato = 'approvata', trade_ref = %s, "
        "approvata_da = %s, approvata_at = NOW(), bozza_num = NULL, "
        "aggiornato = NOW() WHERE id = %s",
        (trade_ref, approvata_da, trade_id)
    )

def get_trade(trade_id: int) -> dict | None:
    return _q("SELECT * FROM trade WHERE id = %s", (trade_id,), one=True)

def get_bozza_by_num(team_id: str, bozza_num: int) -> dict | None:
    return _q(
        "SELECT * FROM trade WHERE proposta_da = %s AND bozza_num = %s AND stato = 'bozza'",
        (team_id, bozza_num), one=True
    )


def get_bozze_team(team_id: str) -> list:
    return _q(
        "SELECT * FROM trade WHERE proposta_da = %s AND stato = 'bozza' ORDER BY aggiornato DESC",
        (team_id,), many=True
    )

def get_trade_in_votazione(team_id: str) -> list:
    """Trade in votazione dove questo team deve ancora votare."""
    return _q(
        """SELECT t.* FROM trade t
           JOIN trade_voti v ON v.trade_id = t.id
           WHERE v.team_id = %s AND v.voto = 'pending' AND t.stato = 'proposta'
           ORDER BY t.timestamp DESC""",
        (team_id,), many=True
    )

def aggiungi_squadra_trade(trade_id: int, team_id: str, ordine: int):
    _q(
        "INSERT INTO trade_squadre (trade_id, team_id, ordine) VALUES (%s, %s, %s) "
        "ON CONFLICT DO NOTHING",
        (trade_id, team_id, ordine)
    )

def get_squadre_trade(trade_id: int) -> list:
    return _q(
        "SELECT * FROM trade_squadre WHERE trade_id = %s ORDER BY ordine",
        (trade_id,), many=True
    )

def aggiungi_item_trade(trade_id: int, tipo: str, team_id_da: str, team_id_a: str,
                         giocatore_id: int | None = None, pick_id: int | None = None) -> int:
    return _qval(
        "INSERT INTO trade_items (trade_id, tipo, giocatore_id, pick_id, team_id_da, team_id_a) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
        (trade_id, tipo, giocatore_id, pick_id, team_id_da, team_id_a)
    )

def rimuovi_item_trade(item_id: int):
    _q("DELETE FROM trade_items WHERE id = %s", (item_id,))

def get_items_trade(trade_id: int) -> list:
    return _q(
        """SELECT ti.*, g.nome_common, g.nome_norm,
                  c.importo AS giocatore_importo,
                  c.anni_originali AS giocatore_anni,
                  c.stagione_firma AS giocatore_stagione_firma,
                  c.tipo AS giocatore_tipo_contratto,
                  r.anno_firma AS giocatore_anno_firma,
                  p.anno AS pick_anno, p.round AS pick_round,
                  p.proprietario_orig AS pick_orig, p.protezioni AS protezioni
           FROM trade_items ti
           LEFT JOIN giocatori g ON g.id = ti.giocatore_id
           LEFT JOIN contratti c ON c.giocatore_id = ti.giocatore_id AND c.attivo = TRUE
           LEFT JOIN rookie r ON r.giocatore_id = ti.giocatore_id AND r.firmato = TRUE
           LEFT JOIN pick p ON p.id = ti.pick_id
           WHERE ti.trade_id = %s
           ORDER BY ti.team_id_da, ti.tipo""",
        (trade_id,), many=True
    )

def aggiorna_stato_trade(trade_id: int, stato: str, note: str | None = None,
                          validazione_ok: bool | None = None, validazione_note: str | None = None):
    _q(
        "UPDATE trade SET stato = %s, aggiornato = NOW(), note = COALESCE(%s, note), "
        "validazione_ok = COALESCE(%s, validazione_ok), "
        "validazione_note = COALESCE(%s, validazione_note) "
        "WHERE id = %s",
        (stato, note, validazione_ok, validazione_note, trade_id)
    )

def cambia_stato_trade(trade_id: int, da: tuple, a: str, note: str | None = None) -> bool:
    """Passaggio di stato atomico: avviene solo se la trade è ancora in uno degli
    stati `da`. False se nel frattempo qualcun altro l'ha già cambiata."""
    return _qval(
        "UPDATE trade SET stato = %s, aggiornato = NOW(), note = COALESCE(%s, note) "
        "WHERE id = %s AND stato = ANY(%s) RETURNING id",
        (a, note, trade_id, list(da))
    ) is not None


def chiudi_voto_se_tutti_accettano(trade_id: int) -> bool:
    """proposta → in_approvazione solo se tutti i voti sono 'accettato' (atomico:
    con due voti quasi simultanei la trade va agli admin una volta sola)."""
    return _qval(
        "UPDATE trade SET stato = 'in_approvazione', aggiornato = NOW() "
        "WHERE id = %s AND stato = 'proposta' AND NOT EXISTS ("
        "  SELECT 1 FROM trade_voti WHERE trade_id = %s AND voto <> 'accettato') RETURNING id",
        (trade_id, trade_id)
    ) is not None


def get_trade_team(team_id: str, limite: int = 15) -> list:
    """Trade di una squadra per /my_trades: proposte da lei o in cui è coinvolta.
    Escluse le annullate e le bozze delle altre squadre (non ancora inviate)."""
    return _q(
        """SELECT t.* FROM trade t
           WHERE t.stato <> 'annullata'
             AND (t.proposta_da = %s
                  OR (t.stato <> 'bozza' AND EXISTS (
                      SELECT 1 FROM trade_squadre s WHERE s.trade_id = t.id AND s.team_id = %s)))
           ORDER BY t.aggiornato DESC
           LIMIT %s""",
        (team_id, team_id, limite), many=True
    ) or []


def clona_trade_in_bozza(trade_id: int, team_id: str, stagione: str) -> int:
    """Copia una trade (squadre e asset) in una nuova bozza di `team_id`.
    L'originale resta com'è, con il suo stato."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT n_squadre FROM trade WHERE id = %s", (trade_id,))
            n_squadre = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(MAX(bozza_num), 0) + 1 FROM trade WHERE proposta_da = %s", (team_id,))
            num = cur.fetchone()[0]
            cur.execute("INSERT INTO trade (stagione, stato, n_squadre, proposta_da, bozza_num) "
                        "VALUES (%s, 'bozza', %s, %s, %s) RETURNING id", (stagione, n_squadre, team_id, num))
            nuovo = cur.fetchone()[0]
            cur.execute("INSERT INTO trade_squadre (trade_id, team_id, ordine) "
                        "SELECT %s, team_id, ordine FROM trade_squadre WHERE trade_id = %s", (nuovo, trade_id))
            cur.execute("INSERT INTO trade_items (trade_id, tipo, giocatore_id, pick_id, team_id_da, team_id_a) "
                        "SELECT %s, tipo, giocatore_id, pick_id, team_id_da, team_id_a "
                        "FROM trade_items WHERE trade_id = %s", (nuovo, trade_id))
            return nuovo


def set_trade_ref(trade_id: int, trade_ref: str):
    _q("UPDATE trade SET trade_ref = %s WHERE id = %s", (trade_ref, trade_id))

def inizializza_voti(trade_id: int, team_ids: list[str]):
    with get_conn() as conn:
        with conn.cursor() as cur:
            for tid in team_ids:
                cur.execute(
                    "INSERT INTO trade_voti (trade_id, team_id, voto) VALUES (%s, %s, 'pending') "
                    "ON CONFLICT DO NOTHING",
                    (trade_id, tid)
                )

def registra_voto(trade_id: int, team_id: str, voto: str):
    _q(
        "UPDATE trade_voti SET voto = %s, timestamp = NOW() WHERE trade_id = %s AND team_id = %s",
        (voto, trade_id, team_id)
    )

def get_voti_trade(trade_id: int) -> list:
    return _q(
        "SELECT * FROM trade_voti WHERE trade_id = %s ORDER BY team_id",
        (trade_id,), many=True
    )

def tutti_hanno_votato(trade_id: int) -> bool:
    pending = _qval(
        "SELECT COUNT(*) FROM trade_voti WHERE trade_id = %s AND voto = 'pending'",
        (trade_id,)
    )
    return pending == 0

def conferma_squadra_trade(trade_id: int, team_id: str):
    _q(
        "UPDATE trade_squadre SET confermata = TRUE WHERE trade_id = %s AND team_id = %s",
        (trade_id, team_id)
    )


# ── pick ─────────────────────────────────────────────────────────────────────

def get_pick_team(team_id: str) -> list:
    return _q(
        "SELECT * FROM pick WHERE proprietario_att = %s AND scattata = FALSE ORDER BY anno, round",
        (team_id,), many=True
    )

def get_rookie_scale_per_anno(anno_draft: int) -> dict:
    """
    Ritorna i dati per una colonna della rookie scale:
    (v6.5.4: i nomi sono quelli di Basketball-Reference, come nel resto del foglio Roster)
    - picks: lista di 24 slot (None se vuoto) con nome e flag # se non più in scala
    - diritti: lista di giocatori con diritti 2nd attivati (firmato=TRUE) in quell'anno
    """
    # Pick round 1 — ordinate per pick_numero, max 24
    picks_raw = _q(
        """SELECT r.pick_numero, COALESCE(NULLIF(TRIM(g.nome_bref), ''), g.nome_common) AS nome_common,
                  (r.firmato = TRUE AND c.tipo != 'rookie') AS fuori_scala
           FROM rookie r
           JOIN giocatori g ON g.id = r.giocatore_id
           LEFT JOIN contratti c ON c.giocatore_id = r.giocatore_id AND c.attivo = TRUE
           WHERE r.round = 1 AND r.anno_draft = %s
           ORDER BY r.pick_numero""",
        (str(anno_draft),), many=True
    ) or []

    # Costruisci lista di 24 slot con gap
    picks_by_num = {p["pick_numero"]: p for p in picks_raw}
    picks = []
    for n in range(1, 25):
        p = picks_by_num.get(n)
        if p:
            nome = p["nome_common"]
            if p["fuori_scala"]:
                nome = f"#{nome}"
            picks.append(nome)
        else:
            picks.append(None)

    # Diritti 2nd attivati in quell'anno (firmato=TRUE, anno_firma=anno_draft)
    diritti_raw = _q(
        """SELECT COALESCE(NULLIF(TRIM(g.nome_bref), ''), g.nome_common) AS nome_common
           FROM rookie r
           JOIN giocatori g ON g.id = r.giocatore_id
           WHERE r.round = 2 AND r.firmato = TRUE AND r.anno_firma = %s
           ORDER BY g.nome_common""",
        (str(anno_draft),), many=True
    ) or []

    return {
        "anno":    anno_draft,
        "picks":   picks,
        "diritti": [d["nome_common"] for d in diritti_raw],
    }

def gas_queue_max_id() -> int | None:
    """ID massimo in coda sync GAS, None se vuota."""
    return _qval("SELECT MAX(id) FROM gas_sync_queue")

def gas_queue_svuota_fino(max_id: int) -> None:
    """Cancella le richieste di sync fino a max_id (incluso)."""
    _q("DELETE FROM gas_sync_queue WHERE id <= %s", (max_id,))

def get_dpe_attive_team(team_id: str, stagione: str) -> list:
    """Ritorna tutte le DPE attive per un team in una stagione, con dati contratto."""
    return _q(
        """SELECT d.*, g.nome_common, c.anni_originali, c.stagione_firma
           FROM dpe d
           JOIN giocatori g ON g.id = d.giocatore_id
           JOIN contratti c ON c.giocatore_id = d.giocatore_id AND c.team_id = d.team_id AND c.attivo = TRUE
           WHERE d.team_id = %s AND d.stagione = %s""",
        (team_id, stagione), many=True
    ) or []

def get_stepien_anni() -> int:
    """Legge il parametro N della Stepien Rule da settings."""
    import settings
    return settings.stepien_anni()

def get_all_picks_by_orig(team_id: str) -> list:
    """Tutte le pick con proprietario_orig == team_id (ovunque siano ora), non scattate."""
    return _q(
        "SELECT * FROM pick WHERE proprietario_orig = %s AND scattata = FALSE ORDER BY anno, round",
        (team_id,), many=True
    ) or []

def get_pick_by_orig_anno_round(proprietario_orig: str, anno: str, round: int) -> dict | None:
    """Cerca una pick per proprietario originale, anno e round — usata dal trade parser."""
    return _q(
        "SELECT * FROM pick WHERE proprietario_orig = %s AND anno = %s AND round = %s AND scattata = FALSE",
        (proprietario_orig, anno, round), one=True
    )

def get_pick(pick_id: int) -> dict | None:
    return _q("SELECT * FROM pick WHERE id = %s", (pick_id,), one=True)


# ── rookie ────────────────────────────────────────────────────────────────────

def scadi_diritti_anno(anno_draft: int) -> list:
    """Marca come scaduti tutti i diritti 2nd non firmati del draft indicato, con il loro
    movimento nel registro (v3.10.0), in un'unica istruzione. anno_draft è TEXT nel DB:
    prima l'intero mandava in errore la conferma della scadenza.
    Restituisce le righe scadute (giocatore_id, team_id, nome_common)."""
    from settings import stagione_corrente
    registra = storico_pick_diritti_presente()
    return _q(
        """WITH s AS (
               UPDATE rookie r SET diritti_scaduti = TRUE
               FROM giocatori g
               WHERE g.id = r.giocatore_id
                 AND r.round = 2 AND r.anno_draft = %s
                 AND r.firmato = FALSE AND r.diritti_scaduti = FALSE
               RETURNING r.giocatore_id, r.team_id, g.nome_common),
           m AS (
               INSERT INTO transazioni (oggetto, tipo, giocatore_id, team_id_da, team_id_a, stagione, note)
               SELECT 'diritti', 'rookie_diritti_scaduti', giocatore_id, team_id, NULL, %s,
                      'Diritti 2nd scaduti (draft ' || %s || ')'
               FROM s WHERE %s)
           SELECT * FROM s""",
        (str(anno_draft), stagione_corrente(), str(anno_draft), registra), many=True
    ) or []


def conta_diritti_attivi_anno(anno_draft: int) -> int:
    # anno_draft è TEXT nel DB: con l'intero la query andava in errore (v3.10.0)
    return _qval(
        "SELECT count(*) FROM rookie WHERE round = 2 AND anno_draft = %s "
        "AND firmato = FALSE AND diritti_scaduti = FALSE",
        (str(anno_draft),)
    ) or 0


def info_scadenza_diritti() -> dict | None:
    """Scadenza dei diritti 2nd al secondo anno (regolamento: 10 giorni prima
    della trade deadline). L'anno di draft che scade è stagione_corrente - 1.
    Ritorna None se manca la deadline in globals."""
    from settings import load_globals
    from datetime import date, timedelta
    g = load_globals()
    deadline_str = g.get("trade_deadline")
    if not deadline_str:
        return None
    try:
        deadline = date.fromisoformat(deadline_str)
    except ValueError:
        return None
    scadenza = deadline - timedelta(days=10)
    return {
        "anno_draft":      int(g.get("stagione_corrente", "2026")) - 1,
        "deadline":        deadline,
        "scadenza":        scadenza,
        "giorni_mancanti": (scadenza - date.today()).days,
    }


def get_diritti_scadenza_imminente(giorni: int = 3) -> dict | None:
    """Info scadenza se mancano al massimo 'giorni' giorni alla scadenza dei
    diritti (o se è già passata) e ci sono ancora diritti attivi da far scadere."""
    info = info_scadenza_diritti()
    if not info or info["giorni_mancanti"] > giorni:
        return None
    n = conta_diritti_attivi_anno(info["anno_draft"])
    if not n:
        return None
    return {**info, "n_diritti": n}


def get_diritti_2nd_team(team_id: str) -> list:
    return _q(
        "SELECT r.*, g.nome_common FROM rookie r JOIN giocatori g ON g.id = r.giocatore_id "
        "WHERE r.team_id = %s AND r.round = 2 AND r.firmato = FALSE AND r.diritti_scaduti = FALSE "
        "ORDER BY r.anno_draft",
        (team_id,), many=True
    )

def get_rookie(rookie_id: int) -> dict | None:
    return _q("SELECT * FROM rookie WHERE id = %s", (rookie_id,), one=True)


# ── impatto taglio ──────────────────────────────────────────────────────────────

def get_impatto_taglio_team(team_id: str, stagione: str) -> list:
    return _q(
        "SELECT cs.*, g.nome_common FROM impatto_taglio cs "
        "JOIN giocatori g ON g.id = cs.giocatore_id "
        "WHERE cs.team_id = %s AND cs.stagione = %s",
        (team_id, stagione), many=True
    )


def get_impatti_taglio_team_futuri(team_id: str, stagione: str) -> list:
    """Tutte le rate di impatto taglio dalla stagione corrente in poi, ordinate per stagione."""
    return _q(
        "SELECT cs.*, g.nome_common FROM impatto_taglio cs "
        "JOIN giocatori g ON g.id = cs.giocatore_id "
        "WHERE cs.team_id = %s AND cs.stagione >= %s "
        "ORDER BY cs.giocatore_id, cs.stagione",
        (team_id, stagione), many=True
    ) or []


# ── cap/slot anticipato ──────────────────────────────────────────────────────

def get_cap_anticipato(team_id: str) -> int:
    row = _q(
        "SELECT importo FROM cap_anticipato WHERE team_id = %s AND scade_at > NOW()",
        (team_id,), one=True
    )
    return row["importo"] if row else 0

def set_cap_anticipato(team_id: str, importo: int, message_id: int = None) -> None:
    _q(
        """INSERT INTO cap_anticipato (team_id, importo, richiesto_at, scade_at, message_id)
           VALUES (%s, %s, NOW(), NOW() + INTERVAL '48 hours', %s)
           ON CONFLICT (team_id) DO UPDATE
           SET importo=EXCLUDED.importo, richiesto_at=NOW(),
               scade_at=NOW() + INTERVAL '48 hours', message_id=EXCLUDED.message_id""",
        (team_id, importo, message_id)
    )

def reset_cap_anticipato(team_id: str) -> None:
    _q("DELETE FROM cap_anticipato WHERE team_id = %s", (team_id,))

def get_cap_anticipati_scaduti() -> list:
    return _q(
        "SELECT * FROM cap_anticipato WHERE scade_at <= NOW()",
        many=True
    ) or []

def get_slot_anticipato(team_id: str) -> int:
    row = _q(
        "SELECT quantita FROM slot_anticipato WHERE team_id = %s AND scade_at > NOW()",
        (team_id,), one=True
    )
    return row["quantita"] if row else 0

def set_slot_anticipato(team_id: str, quantita: int, message_id: int = None) -> None:
    _q(
        """INSERT INTO slot_anticipato (team_id, quantita, richiesto_at, scade_at, message_id)
           VALUES (%s, %s, NOW(), NOW() + INTERVAL '48 hours', %s)
           ON CONFLICT (team_id) DO UPDATE
           SET quantita=EXCLUDED.quantita, richiesto_at=NOW(),
               scade_at=NOW() + INTERVAL '48 hours', message_id=EXCLUDED.message_id""",
        (team_id, quantita, message_id)
    )

def reset_slot_anticipato(team_id: str) -> None:
    _q("DELETE FROM slot_anticipato WHERE team_id = %s", (team_id,))

def get_anticipati_scaduti() -> list:
    """Restituisce cap e slot anticipati scaduti per notifica e pulizia."""
    cap = _q("SELECT *, 'cap' as tipo FROM cap_anticipato WHERE scade_at <= NOW()", many=True) or []
    slot = _q("SELECT *, 'slot' as tipo FROM slot_anticipato WHERE scade_at <= NOW()", many=True) or []
    return cap + slot


# ── dpe ──────────────────────────────────────────────────────────────────────

def get_dpe_attiva(giocatore_id: int, stagione: str) -> dict | None:
    """Restituisce la DPE attiva per un giocatore in questa stagione, se esiste."""
    return _q(
        "SELECT * FROM dpe WHERE giocatore_id = %s AND stagione = %s",
        (giocatore_id, stagione), one=True
    )

def get_dpe_team(team_id: str, stagione: str) -> list:
    """Lista DPE attive per un team in questa stagione."""
    return _q(
        "SELECT d.*, g.nome_common FROM dpe d "
        "JOIN giocatori g ON g.id = d.giocatore_id "
        "WHERE d.team_id = %s AND d.stagione = %s",
        (team_id, stagione), many=True
    ) or []

def inserisci_dpe(giocatore_id: int, team_id: str, stagione: str,
                  importo_originale: int, importo_dpe: int,
                  pre_deadline: bool, approvata_da: str) -> int:
    """Inserisce una DPE approvata. Restituisce l'id."""
    return _qval(
        "INSERT INTO dpe (giocatore_id, team_id, stagione, importo_originale, "
        "importo_dpe, pre_deadline, approvata_da) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (giocatore_id, team_id, stagione, importo_originale, importo_dpe,
         pre_deadline, approvata_da)
    )


# ── transazioni ───────────────────────────────────────────────────────────────

def get_tagli_gratuiti_usati(team_id: str, stagione: str) -> int:
    """Conta i tagli 1x1 gratuiti usati da questo team in questa stagione."""
    return _qval(
        "SELECT COUNT(*) FROM transazioni "
        "WHERE tipo = 'cut' AND team_id_da = %s AND stagione = %s AND gratuito = TRUE",
        (team_id, stagione)
    ) or 0


def registra_transazione(tipo: str, giocatore_id: int, team_id_da: str | None,
                          team_id_a: str | None, stagione: str,
                          contratto_id: int | None = None, trade_id: int | None = None,
                          rookie_scale: bool = False, gratuito: bool = False,
                          note: str | None = None) -> int:
    return _qval(
        "INSERT INTO transazioni (tipo, giocatore_id, team_id_da, team_id_a, stagione, "
        "contratto_id, trade_id, rookie_scale, gratuito, note) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (tipo, giocatore_id, team_id_da, team_id_a, stagione,
         contratto_id, trade_id, rookie_scale, gratuito, note)
    )


def registra_decadimento(giocatore_id: int, team_id: str, stagione: str,
                          contratto_id: int | None = None, note: str | None = None,
                          tutte_le_squadre: bool = False) -> list[str]:
    """
    Registra il decadimento di un contratto (ritiro, altra lega, ecc.), tutto in
    un'unica transazione DB:
    - transazione tipo 'decadimento' con team_id_a = NULL
    - contratto disattivato
    - impatti taglio futuri del giocatore eliminati: della sola squadra, oppure
      (tutte_le_squadre, ritiro / altra lega) anche di chi l'aveva tagliato in passato
      — regolamento: "il suo stipendio non peserà più neanche se in passato è stato
      tagliato da una franchigia"
    Restituisce le ALTRE squadre a cui sono state tolte spalmature.
    """
    altre = []
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO transazioni (tipo, giocatore_id, team_id_da, team_id_a, stagione, contratto_id, note) "
                "VALUES ('decadimento', %s, %s, NULL, %s, %s, %s) RETURNING id",
                (giocatore_id, team_id, stagione, contratto_id, note))
            tid = cur.fetchone()[0]
            if tutte_le_squadre:
                altre = _togli_spalmature(cur, f"dec:{tid}", "giocatore_id = %s AND team_id <> %s AND stagione >= %s",
                                          (giocatore_id, team_id, stagione))
            cur.execute(
                "UPDATE contratti SET attivo = FALSE WHERE giocatore_id = %s AND team_id = %s AND attivo = TRUE",
                (giocatore_id, team_id))
            # v7.35.3: un RFA dichiarato che decade non resta «in vigore»: la squadra non lo perde come RFA usato
            cur.execute("UPDATE rfa_dichiarati SET stato = 'revocata', chiuso = NOW(), nota = 'decaduto' "
                        "WHERE giocatore_id = %s AND stato = 'attiva'", (giocatore_id,))
            _togli_spalmature(cur, f"dec:{tid}", "giocatore_id = %s AND team_id = %s AND stagione >= %s",
                              (giocatore_id, team_id, stagione))
    return altre


def _togli_spalmature(cur, gruppo: str, dove: str, params: tuple) -> list[str]:
    """v7.38.0: DELETE da impatto_taglio salvando le righe in spalmature_tolte (per rimetterle annullando).
    Ritorna le squadre toccate."""
    cur.execute(f"DELETE FROM impatto_taglio WHERE {dove} "
                "RETURNING team_id, giocatore_id, stagione_taglio, stagione, importo, transazione_id", params)
    righe = cur.fetchall()
    for r in righe:
        cur.execute("INSERT INTO spalmature_tolte (gruppo, team_id, giocatore_id, stagione_taglio, stagione, importo, "
                    "transazione_id) VALUES (%s, %s, %s, %s, %s, %s, %s)", (gruppo, *r))
    return sorted({r[0] for r in righe})


def _rimetti_spalmature(cur, gruppo: str) -> list[str]:
    cur.execute("""UPDATE spalmature_tolte SET rimessa = NOW() WHERE gruppo = %s AND rimessa IS NULL
                   RETURNING team_id, giocatore_id, stagione_taglio, stagione, importo, transazione_id""", (gruppo,))
    righe = cur.fetchall()
    for r in righe:
        cur.execute("INSERT INTO impatto_taglio (team_id, giocatore_id, stagione_taglio, stagione, importo, transazione_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s)", r)
    return sorted({r[0] for r in righe})


def decadimenti_recenti(giorni: int = 180, limite: int = 12) -> list[dict]:
    """I decadimenti degli ultimi `giorni`, dal più recente (v7.19.0: per correggerne la causa)."""
    return _q("""SELECT t.id, t.timestamp, t.giocatore_id, t.team_id_da, t.stagione, t.note, g.nome_common
                 FROM movimenti_giocatori t JOIN giocatori g ON g.id = t.giocatore_id
                 WHERE t.tipo = 'decadimento' AND t.timestamp > NOW() - make_interval(days => %s)
                 ORDER BY t.timestamp DESC LIMIT %s""", (giorni, limite), many=True) or []


def decadimento(tid: int) -> dict | None:
    return _q("""SELECT t.id, t.timestamp, t.giocatore_id, t.team_id_da, t.stagione, t.note, t.contratto_id, g.nome_common,
                        c.importo, c.anni_originali, c.attivo, c.team_id AS team_contratto
                 FROM movimenti_giocatori t JOIN giocatori g ON g.id = t.giocatore_id
                 LEFT JOIN contratti c ON c.id = t.contratto_id
                 WHERE t.id = %s AND t.tipo = 'decadimento'""", (tid,), one=True)


def spalmature_di(gruppo: str) -> list[dict]:
    """Le spalmature tolte e non ancora rimesse di un gruppo (v7.38.0)."""
    return _q("""SELECT team_id, stagione, importo FROM spalmature_tolte WHERE gruppo = %s AND rimessa IS NULL
                 ORDER BY team_id, stagione""", (gruppo,), many=True) or []


def perche_no_annulla_decadimento(d: dict) -> str | None:
    """v7.38.0: perché il decadimento `d` (riga di decadimento()) non si può annullare, o None."""
    if not d.get("contratto_id") or d.get("attivo") is None:
        return "il decadimento non ha il contratto collegato"
    if d["attivo"] or d["team_contratto"] != d["team_id_da"]:
        return "il contratto non è più quello decaduto"
    if get_contratto_attivo(d["giocatore_id"]):
        return "il giocatore ha di nuovo un contratto"
    if not spalmature_di(f"dec:{d['id']}") and _q(
            """SELECT 1 FROM registro_azioni WHERE giocatore_id = %s AND nota LIKE '%%tolte le spalmature%%'
               AND quando BETWEEN %s - INTERVAL '1 minute' AND %s + INTERVAL '10 minutes'""",
            (d["giocatore_id"], d["timestamp"], d["timestamp"]), one=True):
        return ("le spalmature tolte alle altre squadre prima della v7.38.0 non sono state salvate: "
                "il bot non le può rimettere")
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, d["giocatore_id"], d["id"]):
                return "dopo il decadimento il giocatore ha avuto altri movimenti"
    return None


def annulla_decadimento(tid: int) -> list[str]:
    """Il contratto torna attivo, tornano le spalmature tolte (anche agli altri), torna l'RFA dichiarato revocato dal
    decadimento, sparisce il movimento (la Cam Thomas exception non vale più). Una transazione sola; ritorna le altre
    squadre a cui si rimettono spalmature; ValueError se non si può."""
    d = decadimento(tid)
    if not d:
        raise ValueError("decadimento non trovato")
    perche = perche_no_annulla_decadimento(d)
    if perche:
        raise ValueError(perche)
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, d["giocatore_id"], tid):
                raise ValueError("dopo il decadimento il giocatore ha avuto altri movimenti")
            cur.execute("UPDATE contratti SET attivo = TRUE WHERE id = %s AND attivo = FALSE RETURNING id", (d["contratto_id"],))
            if not cur.fetchone():
                raise ValueError("il contratto è già attivo")
            squadre = _rimetti_spalmature(cur, f"dec:{tid}")
            cur.execute("""UPDATE rfa_dichiarati r SET stato = 'attiva', chiuso = NULL, nota = NULL
                           WHERE r.giocatore_id = %s AND r.stato = 'revocata' AND r.nota = 'decaduto'
                             AND r.chiuso BETWEEN %s - INTERVAL '1 minute' AND %s + INTERVAL '1 minute'
                             AND NOT EXISTS (SELECT 1 FROM rfa_dichiarati x WHERE x.stato = 'attiva' AND x.stagione = r.stagione
                                             AND (x.team_id = r.team_id OR x.giocatore_id = r.giocatore_id))""",
                        (d["giocatore_id"], d["timestamp"], d["timestamp"]))   # se nel frattempo ne ha dichiarato un altro, resta quello
            cur.execute("DELETE FROM transazioni WHERE id = %s AND tipo = 'decadimento'", (tid,))
    return [t for t in squadre if t != d["team_id_da"]]


def correggi_causa_decadimento(tid: int, nota: str, togli_altre: bool) -> list[str]:
    """Nuova nota del decadimento `tid`; con `togli_altre` (la causa diventa ritiro o altra lega) anche le
    spalmature degli altri che l'avevano tagliato, come registra_decadimento(tutte_le_squadre=True).
    Ritorna le altre squadre a cui sono state tolte. Una transazione sola."""
    altre = []
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT giocatore_id, team_id_da, stagione FROM movimenti_giocatori WHERE id = %s AND tipo = 'decadimento'",
                        (tid,))
            r = cur.fetchone()
            if not r:
                raise ValueError("decadimento non trovato")
            if togli_altre:
                altre = _togli_spalmature(cur, f"dec:{tid}", "giocatore_id = %s AND team_id <> %s AND stagione >= %s",
                                          (r[0], r[1], r[2]))
            cur.execute("UPDATE transazioni SET note = %s WHERE id = %s", (nota, tid))
    return altre


def cancella_spalmate_ritirato(giocatore_id: int, stagione: str) -> list[dict]:
    """Giocatore ritirato o andato in un'altra lega mentre era free agent: le spalmature
    dei tagli passati smettono di pesare (dalla stagione corrente). Restituisce
    [{team_id, importo}] di quanto tolto. v7.38.0: le righe tolte restano in spalmature_tolte (annulla_ritiro_fa)."""
    import time
    gruppo = f"rit:{giocatore_id}:{int(time.time())}"
    with get_conn() as conn:
        with conn.cursor() as cur:
            _togli_spalmature(cur, gruppo, "giocatore_id = %s AND stagione >= %s", (giocatore_id, stagione))
    return _q("SELECT team_id, importo FROM spalmature_tolte WHERE gruppo = %s ORDER BY id", (gruppo,), many=True) or []


def ritiri_fa_recenti(giorni: int = 180) -> list[dict]:
    """v7.38.0: i /ritiro_fa con delle spalmature tolte e non ancora rimesse, dal più recente."""
    return _q("""SELECT s.gruppo, s.giocatore_id, g.nome_common, MIN(s.tolta) AS quando,
                        array_agg(s.team_id || ' ' || s.stagione || ' ' || s.importo || 'M' ORDER BY s.team_id, s.stagione) AS righe,
                        array_agg(DISTINCT s.team_id) AS squadre
                 FROM spalmature_tolte s JOIN giocatori g ON g.id = s.giocatore_id
                 WHERE s.gruppo LIKE 'rit:%%' AND s.rimessa IS NULL AND s.tolta > NOW() - make_interval(days => %s)
                 GROUP BY s.gruppo, s.giocatore_id, g.nome_common ORDER BY MIN(s.tolta) DESC LIMIT 12""",
              (giorni,), many=True) or []


def annulla_ritiro_fa(gruppo: str) -> list[str]:
    """Rimette le spalmature tolte da un /ritiro_fa. Ritorna le squadre; ValueError se non c'è niente o il giocatore
    ha poi firmato (le spalmature di un giocatore di nuovo sotto contratto contano normalmente: si rimettono lo stesso)."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            squadre = _rimetti_spalmature(cur, gruppo)
    if not squadre:
        raise ValueError("niente da rimettere (già annullato?)")
    return squadre


def get_prima_transazione() -> str | None:
    """Timestamp della prima transazione presente nel DB (ISO format)."""
    return _qval("SELECT MIN(timestamp) FROM movimenti_giocatori")


def get_roster_team_at(team_id: str, timestamp_iso: str) -> list:
    """Roster di una squadra a una data specifica (event sourcing).
    Prende l'ultima transazione per ogni giocatore <= timestamp_iso,
    poi filtra su team_id_a = team_id.
    """
    righe = _q(
        """SELECT * FROM (
               SELECT DISTINCT ON (t.giocatore_id)
                   g.id AS giocatore_id,
                   g.nome_common, g.nome_norm, g.data_nascita,
                   t.tipo AS ultimo_movimento, t.team_id_a, t.timestamp,
                   c.id AS contratto_id,
                   c.importo, c.anni_originali, c.stagione_firma, c.tipo AS tipo_contratto,
                   r.anno_firma
               FROM movimenti_giocatori t
               JOIN giocatori g ON g.id = t.giocatore_id
               LEFT JOIN contratti c ON c.id = t.contratto_id
               LEFT JOIN rookie r ON r.giocatore_id = g.id AND r.firmato = TRUE
               WHERE t.timestamp <= %s
               ORDER BY t.giocatore_id, t.timestamp DESC, t.id DESC
           ) last_tx
           WHERE team_id_a = %s""",
        (timestamp_iso, team_id), many=True
    ) or []
    # anno di scala dei rookie calcolato sulla stagione di quella data (v3.11.0)
    stagione_at = stagione_al(timestamp_iso)              # v7.35.4: dagli inizi registrati, non dal 1° luglio
    rfa = {x["contratto_id"] for x in _q(
        """SELECT contratto_id FROM rfa_dichiarati WHERE stagione = %s AND creato <= %s
           AND (stato = 'attiva' OR chiuso > %s)""", (str(stagione_at), timestamp_iso, timestamp_iso), many=True) or []}
    for r in righe:
        r["anni_scala"] = (stagione_at - int(r["anno_firma"])) if (r.get("tipo_contratto") == "rookie"
                                                                    and r.get("anno_firma")) else 0
        if r.get("anni_originali") is not None:
            r["anni_residui"] = anni_residui(r, stagione_at)
            r["x0"] = r["anni_residui"] <= 0
            r["rfa"] = r.get("contratto_id") in rfa
        # v7.29.3: Cam Thomas exception a quella data (riottenuto dalla squadra che l'aveva fatto decadere)
        ct = minimo_cam_thomas(r["giocatore_id"], team_id, timestamp_iso) if r.get("importo") is not None else None
        if ct and ct > int(r["importo"]):
            r["importo_originale"], r["importo"], r["cam_thomas"] = r["importo"], ct, ct
    return righe


def get_dpe_at(team_id: str, stagione: str, timestamp_iso: str) -> dict:
    """{giocatore_id: importo_dpe} delle DPE della squadra in quella stagione già
    approvate a quella data (per /team_diff)."""
    rows = _q("SELECT giocatore_id, importo_dpe FROM dpe WHERE team_id = %s AND stagione = %s "
              "AND timestamp <= %s", (team_id, stagione, timestamp_iso), many=True) or []
    return {r["giocatore_id"]: r["importo_dpe"] for r in rows}


def get_contratti_team_at(team_id: str, timestamp_iso: str) -> list:
    """Contratti attivi di una squadra a una data specifica."""
    return _q(
        """SELECT c.*, g.nome_common FROM contratti c
           JOIN giocatori g ON g.id = c.giocatore_id
           WHERE c.team_id = %s
             AND c.attivo = TRUE
             AND EXISTS (
                 SELECT 1 FROM movimenti_giocatori t
                 WHERE t.contratto_id = c.id
                   AND t.timestamp <= %s
             )
           ORDER BY c.importo DESC""",
        (team_id, timestamp_iso), many=True
    ) or []


# ── query per team_diff ───────────────────────────────────────────────────────

def get_pick_at(team_id: str, timestamp_iso: str) -> list:
    """Pick possedute da team_id a una certa data: ultimo movimento della pick nel registro
    fino a quella data. Senza storico (registro non ancora creato) ricade sul proprietario
    di oggi, come prima della v3.10.0."""
    if not storico_pick_diritti_presente():
        return _q("SELECT * FROM pick WHERE proprietario_att = %s AND scattata = FALSE",
                  (team_id,), many=True) or []
    return _q(
        """SELECT p.* FROM pick p
           JOIN LATERAL (SELECT t.team_id_a FROM transazioni t
                         WHERE t.oggetto = 'pick' AND t.pick_id = p.id AND t.timestamp <= %s
                         ORDER BY t.timestamp DESC, t.id DESC LIMIT 1) u ON TRUE
           WHERE u.team_id_a = %s""",
        (timestamp_iso, team_id), many=True
    ) or []


def pick_al(timestamp_iso: str) -> list[dict]:
    """v7.36.0 (event sourcing delle pick): tutte le pick com'erano a quella data, dal registro. Solo quelle che c'erano
    già (un movimento fino ad allora); proprietario dall'ultimo movimento, usata se il draft l'aveva già consumata (col
    numero, se no None), protezione se la trade che l'ha messa era già fatta e non ancora annullata."""
    righe = _q("""SELECT p.*, u.team_id_a AS proprietario_al,
                         EXISTS (SELECT 1 FROM transazioni t2 WHERE t2.oggetto = 'pick' AND t2.pick_id = p.id
                                 AND t2.tipo = 'rookie' AND t2.timestamp <= %s) AS usata_al,
                         (SELECT ti.protezione FROM transazioni t3
                            JOIN trade_items ti ON ti.trade_id = t3.trade_id AND ti.pick_id = t3.pick_id
                           WHERE t3.oggetto = 'pick' AND t3.pick_id = p.id AND t3.tipo = 'traded' AND t3.timestamp <= %s
                             AND ti.protezione IS NOT NULL
                             AND (SELECT count(*) FROM transazioni t4 WHERE t4.oggetto = 'pick' AND t4.pick_id = p.id
                                  AND t4.trade_id = t3.trade_id AND t4.timestamp <= %s) = 1
                           ORDER BY t3.timestamp, t3.id LIMIT 1) AS protezione_al
                  FROM pick p
                  JOIN LATERAL (SELECT t.team_id_a FROM transazioni t WHERE t.oggetto = 'pick' AND t.pick_id = p.id
                                AND t.timestamp <= %s ORDER BY t.timestamp DESC, t.id DESC LIMIT 1) u ON TRUE""",
               (timestamp_iso,) * 4, many=True) or []
    for r in righe:
        r["proprietario_att"] = r.pop("proprietario_al")
        r["scattata"] = bool(r.pop("usata_al"))
        if not r["scattata"]:
            r["numero_scelta"] = None
        r["protezioni"] = r.pop("protezione_al")
    return righe


def get_diritti_at(team_id: str, timestamp_iso: str) -> list:
    """Diritti di 2nd posseduti da team_id a una certa data (ultimo movimento dei diritti)."""
    if not storico_pick_diritti_presente():
        return _q("SELECT * FROM rookie WHERE team_id = %s AND firmato = FALSE AND diritti_scaduti = FALSE",
                  (team_id,), many=True) or []
    return _q(
        """SELECT r.* FROM rookie r
           JOIN LATERAL (SELECT t.team_id_a FROM transazioni t
                         WHERE t.oggetto = 'diritti' AND t.giocatore_id = r.giocatore_id AND t.timestamp <= %s
                         ORDER BY t.timestamp DESC, t.id DESC LIMIT 1) u ON TRUE
           WHERE r.round = 2 AND u.team_id_a = %s""",
        (timestamp_iso, team_id), many=True
    ) or []


def movimento_asset_periodo(oggetto: str, chiave: int, da_iso: str, a_iso: str) -> dict | None:
    """Ultimo movimento di una pick (oggetto 'pick', chiave pick_id) o di diritti
    ('diritti', giocatore_id) nel periodo: per l'etichetta di /team_diff."""
    col = "pick_id" if oggetto == "pick" else "giocatore_id"
    return _q(f"""SELECT * FROM transazioni WHERE oggetto = %s AND {col} = %s
                  AND timestamp > %s AND timestamp <= %s ORDER BY timestamp DESC, id DESC LIMIT 1""",
              (oggetto, chiave, da_iso, a_iso), one=True)


def get_transazioni_giocatore_periodo(giocatore_id: int,
                                       da_iso: str, a_iso: str) -> list:
    """Transazioni di un giocatore in un periodo, ordinate per timestamp."""
    return _q(
        """SELECT * FROM movimenti_giocatori
           WHERE giocatore_id = %s
             AND timestamp >= %s
             AND timestamp <= %s
           ORDER BY timestamp, id""",
        (giocatore_id, da_iso, a_iso), many=True
    ) or []


def get_primo_trade_pick_periodo(pick_id: int, da_iso: str, a_iso: str) -> dict | None:
    """Prima trade item che coinvolge questa pick nel periodo."""
    return _q(
        """SELECT ti.* FROM trade_items ti
           JOIN trade t ON t.id = ti.trade_id
           WHERE ti.pick_id = %s
             AND t.stato = 'approvata'
             AND t.approvata_at >= %s
             AND t.approvata_at <= %s
           ORDER BY t.approvata_at
           LIMIT 1""",
        (pick_id, da_iso, a_iso), one=True
    )


def get_proprie_1st_pick_storico(team_id: str) -> list:
    """
    Tutte le 1st pick originali di questo team, scattate e non.
    Usata solo per la verifica Stepien Rule.
    """
    return _q(
        "SELECT id, anno, scattata, proprietario_att FROM pick "
        "WHERE proprietario_orig = %s AND round = 1 "
        "ORDER BY anno",
        (team_id,), many=True
    ) or []


def get_trade_count_approvate(stagione: str) -> int:
    """Numero più alto già usato nei trade_ref della stagione (approvate o meno)."""
    val = _qval(
        """SELECT COALESCE(MAX(CAST(SPLIT_PART(trade_ref, '-', 3) AS INTEGER)), 0)
           FROM trade
           WHERE stagione = %s AND trade_ref IS NOT NULL
             AND trade_ref ~ '^TRADE-[0-9]+-[0-9]+$'""",
        (stagione,)
    )
    return int(val) if val else 0


def get_rookie_by_giocatore(giocatore_id: int) -> dict | None:
    return _q(
        "SELECT * FROM rookie WHERE giocatore_id = %s ORDER BY anno_draft DESC LIMIT 1",
        (giocatore_id,), one=True
    )


def elimina_trade(trade_id: int):
    """Elimina una bozza di trade con tutti i suoi item e squadre."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM trade_voti    WHERE trade_id = %s", (trade_id,))
            cur.execute("DELETE FROM trade_squadre WHERE trade_id = %s", (trade_id,))
            cur.execute("DELETE FROM trade_items   WHERE trade_id = %s", (trade_id,))
            cur.execute("DELETE FROM trade         WHERE id = %s",       (trade_id,))


def assegna_destinatario_item(item_id: int, team_id_a: str):
    """Assegna il destinatario a un singolo item di trade."""
    _q("UPDATE trade_items SET team_id_a = %s WHERE id = %s", (team_id_a, item_id))


def get_item_trade(item_id: int) -> dict | None:
    return _q("SELECT * FROM trade_items WHERE id = %s", (item_id,), one=True)


def storia_pick(pick_id: int) -> list[dict]:
    """/pick (v7.3.0): i movimenti di una pick nel registro, in ordine, col numero e lo stato della trade."""
    return _q("""SELECT t.*, tr.trade_ref, tr.stato AS stato_trade FROM transazioni t
                 LEFT JOIN trade tr ON tr.id = t.trade_id
                 WHERE t.oggetto = 'pick' AND t.pick_id = %s ORDER BY t.timestamp, t.id""", (pick_id,), many=True) or []


def get_max_pick_anno() -> int:
    """Anno massimo di pick presenti nel DB."""
    val = _qval("SELECT MAX(anno) FROM pick")
    return int(val) if val else 2032


def get_trade_by_ref(trade_ref: str) -> dict | None:
    return _q("SELECT * FROM trade WHERE trade_ref = %s", (trade_ref,), one=True)


# ── richieste agli admin (v3.6.0) ─────────────────────────────────────────────

GIORNI_RICHIESTA = 7   # una richiesta aperta da più giorni non blocca più una nuova


def apri_richiesta(tipo: str, chiave: int, team_id: str) -> bool:
    """Registra una richiesta aperta. False se ce n'è già una aperta (recente) per
    lo stesso tipo e giocatore."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE richieste_admin SET stato = 'scaduta', chiuso = NOW() "
                        "WHERE tipo = %s AND chiave = %s AND stato = 'aperta' "
                        "AND creato < NOW() - (%s || ' days')::interval",
                        (tipo, chiave, str(GIORNI_RICHIESTA)))
            cur.execute("INSERT INTO richieste_admin (tipo, chiave, team_id) VALUES (%s, %s, %s) "
                        "ON CONFLICT (tipo, chiave) WHERE stato = 'aperta' DO NOTHING RETURNING id",
                        (tipo, chiave, team_id))
            return cur.fetchone() is not None


def chiudi_richiesta(tipo: str, chiave: int, esito: str, da: str | None = None) -> str:
    """Chiude la richiesta aperta. Restituisce:
    'ok'       → chiusa adesso da questa chiamata (si procede);
    'gestita'  → era già stata approvata/rifiutata, o è scaduta (v7.43.0) (non fare niente);
    'nessuna'  → nessuna richiesta registrata (messaggi di prima della v3.6.0: si procede)."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE richieste_admin SET stato = %s, chiuso = NOW(), da = %s "
                        "WHERE tipo = %s AND chiave = %s AND stato = 'aperta' RETURNING id",
                        (esito, da, tipo, chiave))
            if cur.fetchone():
                return "ok"
            # v7.43.0: anche 'scaduta' (7 giorni senza decisione): i bottoni vecchi non fanno più niente
            cur.execute("SELECT stato FROM richieste_admin WHERE tipo = %s AND chiave = %s ORDER BY id DESC LIMIT 1",
                        (tipo, chiave))
            r = cur.fetchone()
            if r and r[0] in ("approvata", "rifiutata", "scaduta"):
                return "gestita"
            cur.execute("SELECT 1 FROM richieste_admin WHERE tipo = %s AND chiave = %s "
                        "AND stato IN ('approvata', 'rifiutata') LIMIT 1", (tipo, chiave))
            return "gestita" if cur.fetchone() else "nessuna"


def riapri_richiesta(tipo: str, chiave: int) -> None:
    """Se l'esecuzione fallisce dopo la chiusura, la richiesta torna aperta."""
    _q("UPDATE richieste_admin SET stato = 'aperta', chiuso = NULL, da = NULL "
       "WHERE id = (SELECT id FROM richieste_admin WHERE tipo = %s AND chiave = %s "
       "ORDER BY id DESC LIMIT 1)", (tipo, chiave))


# ── fantamedia per il roster (v3.6.0) ─────────────────────────────────────────

def stagione_fantamedia(as_of=None) -> str:
    """Stagione bref da mostrare nella colonna FM del roster (anno di fine: '2027' =
    2026-27). Si usa quella in corso solo se almeno metà dei giocatori sotto contratto
    nella lega ha già una fantamedia di quell'anno, altrimenti la precedente.
    Con `as_of` (roster a una data) tutto è calcolato a quella data: stagione NBA del
    momento, giocatori sotto contratto allora (event sourcing delle transazioni) e
    rilevazioni bref fino a quel giorno."""
    if as_of is None:
        from settings import stagione_corrente
        corrente = str(int(stagione_corrente()) + 1)
        r = _q("""SELECT count(*) AS tot,
                         count(*) FILTER (WHERE EXISTS (
                             SELECT 1 FROM bref_stats b WHERE b.nome_bref = g.nome_bref AND b.stagione = %s
                         )) AS con_fm
                  FROM contratti c JOIN giocatori g ON g.id = c.giocatore_id
                  WHERE c.attivo = TRUE""", (corrente,), one=True) or {}
    else:
        # da luglio si guarda alla stagione che deve iniziare: senza dati si ricade su quella finita
        corrente = str(as_of.year + 1 if as_of.month >= 7 else as_of.year)
        r = _q("""SELECT count(*) AS tot,
                         count(*) FILTER (WHERE EXISTS (
                             SELECT 1 FROM bref_stats b WHERE b.nome_bref = g.nome_bref
                               AND b.stagione = %s AND b.timestamp <= %s
                         )) AS con_fm
                  FROM (SELECT DISTINCT ON (t.giocatore_id) t.giocatore_id, t.team_id_a
                        FROM movimenti_giocatori t WHERE t.timestamp <= %s
                        ORDER BY t.giocatore_id, t.timestamp DESC, t.id DESC) ultimo
                  JOIN giocatori g ON g.id = ultimo.giocatore_id
                  WHERE ultimo.team_id_a IS NOT NULL""",
               (corrente, as_of, as_of), one=True) or {}
    tot, con_fm = r.get("tot") or 0, r.get("con_fm") or 0
    return corrente if tot and con_fm * 2 >= tot else str(int(corrente) - 1)


def fp_testo(gids) -> dict[int, str]:
    """«FP 12.3» o «FP —» per ogni giocatore (v6.19.0, Luca 04/11: diritti in /assets, nelle trade e nella firma dei
    diritti; «—» per chi non ha una fantamedia, es. chi gioca in Europa). Stagione della colonna FP del roster
    (stagione_fantamedia); a inizio stagione chi non ce l'ha prende quella in corso, come nel roster."""
    ids = [int(g) for g in gids if g]
    if not ids:
        return {}
    try:
        from settings import stagione_corrente
        st = stagione_fantamedia()
        fm = fantamedie(ids, st)
        corrente = str(int(stagione_corrente()) + 1)
        if st != corrente:
            fm.update(fantamedie([i for i in ids if i not in fm], corrente))
    except Exception:
        fm = {}
    return {i: (f"FP {fm[i]:.1f}" if i in fm else "FP —") for i in ids}


def fantamedie(gids: list[int], stagione_bref: str, as_of=None) -> dict[int, float]:
    """Ultima fantamedia della stagione per ciascun giocatore, fino a `as_of` se dato
    (bref_stats è a snapshot: una riga per ogni aggiornamento). Chi non ce l'ha manca."""
    if not gids:
        return {}
    filtro, params = ("AND b.timestamp <= %s", (list(gids), stagione_bref, as_of)) if as_of \
        else ("", (list(gids), stagione_bref))
    righe = _q(f"""SELECT DISTINCT ON (g.id) g.id AS gid, b.fantamedia
                   FROM giocatori g JOIN bref_stats b ON b.nome_bref = g.nome_bref
                   WHERE g.id = ANY(%s) AND b.stagione = %s AND b.fantamedia IS NOT NULL {filtro}
                   ORDER BY g.id, b.timestamp DESC""", params, many=True) or []
    return {r["gid"]: float(r["fantamedia"]) for r in righe}


def minimo_cam_thomas(giocatore_id: int, team_id: str, at: str | None = None) -> int | None:
    """Cam Thomas exception: se `team_id` ha fatto decadere il giocatore con questa
    regola nell'ultimo anno, l'importo del contratto di allora (minimo per rifirmarlo; v7.29.3: anche quanto
    pesa se lo riottiene via trade). `at`: a una data (ISO)."""
    return _cap.minimo_cam_thomas(_q, giocatore_id, team_id, at)


def peso_cap_in(giocatore_id: int, stagione: str, team_id: str) -> int:
    """v7.29.3: quanto peserebbe il giocatore in `team_id` (Cam Thomas compresa), per le trade."""
    return _cap.peso_cap_in(_q, giocatore_id, stagione, team_id)



# v7.3.0: /player, /status e /calendario anche qui (codice in shared/, con loucabot): le letture usano _q.
from shared import lettura as _lettura  # noqa: E402
_lettura.usa(lambda sql, params=None, one=False, many=False: _q(sql, params if params is not None else (), one=one, many=many))


# ── Annullare un taglio, annullare o correggere una firma registrata (v7.20.2, Luca 21/11) ─────────────────
# Si cancellano i movimenti sbagliati invece di aggiungerne di contrari: carriera, roster alla data e /team_diff
# non mostrano un taglio e una rifirma mai avvenuti. L'errore e la correzione restano in registro_azioni.

def _dopo(cur, giocatore_id: int, tid: int) -> bool:
    """C'è un movimento del giocatore dopo il movimento `tid` (firmato da altri, scambiato, ritagliato…)."""
    cur.execute("""SELECT 1 FROM movimenti_giocatori m, movimenti_giocatori t WHERE t.id = %s AND m.giocatore_id = %s
                   AND m.id <> t.id AND (m.timestamp > t.timestamp OR (m.timestamp = t.timestamp AND m.id > t.id))""",
                (tid, giocatore_id))
    return cur.fetchone() is not None


def tagli_recenti(giorni: int = 90, limite: int = 12) -> list[dict]:
    """I tagli degli ultimi `giorni`, dal più recente, con contratto, rate e se si possono ancora annullare."""
    righe = _q("""SELECT t.id, t.timestamp, t.giocatore_id, t.team_id_da, t.stagione, t.contratto_id, t.gratuito, t.note,
                         g.nome_common, c.importo, c.anni_originali, c.stagione_firma, c.attivo
                  FROM movimenti_giocatori t JOIN giocatori g ON g.id = t.giocatore_id
                  LEFT JOIN contratti c ON c.id = t.contratto_id
                  WHERE t.tipo = 'cut' AND t.timestamp > NOW() - make_interval(days => %s)
                  ORDER BY t.timestamp DESC, t.id DESC LIMIT %s""", (giorni, limite), many=True) or []
    for r in righe:
        r["rate"] = _q("SELECT stagione, importo FROM impatto_taglio WHERE transazione_id = %s ORDER BY stagione",
                       (r["id"],), many=True) or []
    return righe


def taglio(tid: int) -> dict | None:
    return next((r for r in tagli_recenti(36500, 100000) if r["id"] == tid), None)


def perche_no_annulla_taglio(t: dict) -> str | None:
    """Perché il taglio `t` (riga di tagli_recenti) non si può annullare, o None."""
    if not t.get("contratto_id") or t.get("attivo") is None:
        return "il taglio non ha il contratto collegato"
    if t["attivo"]:
        return "il contratto è già attivo"
    if _q("SELECT 1 FROM contratti WHERE giocatore_id = %s AND attivo", (t["giocatore_id"],), one=True):
        return "il giocatore ha già un altro contratto"
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, t["giocatore_id"], t["id"]):
                return "dopo il taglio il giocatore ha avuto altri movimenti"
    return None


def annulla_taglio(tid: int) -> None:
    """Contratto di nuovo attivo, via le rate e il movimento del taglio (il taglio gratuito torna disponibile: si contano
    dai movimenti). Una transazione sola; ValueError se non si può."""
    t = taglio(tid)
    if not t:
        raise ValueError("taglio non trovato")
    perche = perche_no_annulla_taglio(t)
    if perche:
        raise ValueError(perche)
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, t["giocatore_id"], tid):
                raise ValueError("dopo il taglio il giocatore ha avuto altri movimenti")
            cur.execute("UPDATE contratti SET attivo = TRUE WHERE id = %s AND attivo = FALSE RETURNING id", (t["contratto_id"],))
            if not cur.fetchone():
                raise ValueError("il contratto è già attivo")
            cur.execute("DELETE FROM impatto_taglio WHERE transazione_id = %s", (tid,))
            cur.execute("DELETE FROM transazioni WHERE id = %s AND tipo = 'cut'", (tid,))


def firme_registrate(giorni: int = 90, limite: int = 12) -> list[dict]:
    """Le firme registrate a mano (/registra_firma) degli ultimi `giorni`, dal più recente: dalla v7.20.2 hanno la nota
    «firma registrata», prima si riconoscono dalla riga del registro delle azioni."""
    return _q("""SELECT t.id, t.timestamp, t.giocatore_id, t.team_id_a, t.stagione, t.contratto_id, g.nome_common,
                        c.importo, c.anni_originali, c.stagione_firma, c.attivo, c.team_id AS team_contratto
                 FROM movimenti_giocatori t JOIN giocatori g ON g.id = t.giocatore_id
                 JOIN contratti c ON c.id = t.contratto_id
                 WHERE t.tipo = 'signed' AND t.timestamp > NOW() - make_interval(days => %s)
                   AND (t.note = 'firma registrata' OR EXISTS (
                        SELECT 1 FROM registro_azioni r WHERE r.azione = 'firma registrata' AND r.giocatore_id = t.giocatore_id
                          AND r.quando BETWEEN t.timestamp - INTERVAL '1 minute' AND t.timestamp + INTERVAL '10 minutes'))
                 ORDER BY t.timestamp DESC, t.id DESC LIMIT %s""", (giorni, limite), many=True) or []


def firma_registrata(tid: int) -> dict | None:
    return next((r for r in firme_registrate(36500, 100000) if r["id"] == tid), None)


def perche_no_firma(f: dict) -> str | None:
    """Perché la firma `f` (riga di firme_registrate) non si può più annullare o correggere, o None."""
    if not f["attivo"] or f["team_contratto"] != f["team_id_a"]:
        return "il contratto non è più attivo con quella squadra"
    if _q("SELECT 1 FROM rfa_dichiarati WHERE contratto_id = %s", (f["contratto_id"],), one=True):
        return "il giocatore è stato dichiarato RFA"
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, f["giocatore_id"], f["id"]):
                return "dopo la firma il giocatore ha avuto altri movimenti"
    return None


def annulla_firma(tid: int) -> None:
    """Via contratto e movimento della firma; le dichiarazioni di ruolo aperte dalla firma si chiudono (annullata) e il
    ruolo dichiarato dopo la firma si toglie. Una transazione sola; ValueError se non si può."""
    f = firma_registrata(tid)
    if not f:
        raise ValueError("firma non trovata")
    perche = perche_no_firma(f)
    if perche:
        raise ValueError(perche)
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, f["giocatore_id"], tid):
                raise ValueError("dopo la firma il giocatore ha avuto altri movimenti")
            cur.execute("DELETE FROM transazioni WHERE id = %s AND tipo = 'signed'", (tid,))
            cur.execute("UPDATE ruoli_pendenti SET stato = 'annullata', chiuso = NOW() WHERE giocatore_id = %s AND team_id = %s "
                        "AND origine = 'firma' AND creato >= %s - INTERVAL '1 minute' AND stato IN ('aperta', 'dichiarata', 'assegnata', 'estratta')",
                        (f["giocatore_id"], f["team_id_a"], f["timestamp"]))
            cur.execute("DELETE FROM cambi_ruolo WHERE giocatore_id = %s AND team_id = %s AND timestamp >= %s",
                        (f["giocatore_id"], f["team_id_a"], f["timestamp"]))
            cur.execute("DELETE FROM contratti WHERE id = %s AND attivo", (f["contratto_id"],))


def annulla_rinnovo(rinnovo_id: int) -> dict:
    """v7.32.0: via il contratto del rinnovo e il suo movimento, torna attivo quello di prima, il rinnovo torna libero.
    Una transazione sola; ValueError se non si può (contratto non più attivo, il giocatore si è mosso dopo)."""
    import psycopg2.extras
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM rinnovi_normali WHERE id = %s AND annullato IS NULL FOR UPDATE", (rinnovo_id,))
            r = cur.fetchone()
            if not r:
                raise ValueError("rinnovo già annullato")
            cur.execute("SELECT id FROM transazioni WHERE contratto_id = %s AND tipo = 'renewed' ORDER BY id DESC LIMIT 1",
                        (r["contratto_nuovo"],))
            t = cur.fetchone()
            cur.execute("SELECT 1 FROM contratti WHERE id = %s AND attivo AND team_id = %s", (r["contratto_nuovo"], r["team_id"]))
            if not t or not cur.fetchone():
                raise ValueError("il contratto del rinnovo non è più attivo in questa squadra")
            if _dopo(cur, r["giocatore_id"], t["id"]):
                raise ValueError("dopo il rinnovo il giocatore ha avuto altri movimenti")
            cur.execute("DELETE FROM transazioni WHERE id = %s", (t["id"],))
            cur.execute("DELETE FROM contratti WHERE id = %s", (r["contratto_nuovo"],))
            cur.execute("UPDATE contratti SET attivo = TRUE WHERE id = %s", (r["contratto_vecchio"],))
            cur.execute("UPDATE rinnovi_normali SET annullato = NOW() WHERE id = %s", (rinnovo_id,))
    return dict(r)


def correggi_firma(tid: int, importo: int, anni: int) -> dict:
    """Nuovi importo e anni del contratto della firma registrata `tid`; ritorna la firma prima della correzione."""
    f = firma_registrata(tid)
    if not f:
        raise ValueError("firma non trovata")
    perche = perche_no_firma(f)
    if perche:
        raise ValueError(perche)
    _q("UPDATE contratti SET importo = %s, anni_originali = %s WHERE id = %s", (importo, anni, f["contratto_id"]))
    return f


# ── v7.27.0 (Luca, 23/11): protezioni delle pick ──────────────────────────────

def pick_scambiata_prima(pick_id: int) -> bool:
    """La pick è già passata di mano in una trade approvata (e non annullata)?"""
    return bool(_q("""SELECT 1 FROM trade_items ti JOIN trade t ON t.id = ti.trade_id
                       WHERE ti.pick_id = %s AND t.stato = 'approvata' LIMIT 1""", (pick_id,), one=True))


def picks_proteggibili(trade_id: int) -> list[dict]:
    """Le pick della bozza a cui chi cede può mettere una protezione (shared/protezioni.proteggibile)."""
    from shared import protezioni as P
    out = []
    for i in get_items_trade(trade_id):
        if i["tipo"] != "pick" or not i.get("pick_id"):
            continue
        p = _q("SELECT * FROM pick WHERE id = %s", (i["pick_id"],), one=True)
        if p and P.proteggibile(p, i["team_id_da"], pick_scambiata_prima(p["id"])):
            out.append({**i, "pick": p})
    return out


def set_protezione_item(item_id: int, prot: dict | None) -> None:
    import json as _json
    _q("UPDATE trade_items SET protezione = %s WHERE id = %s", (_json.dumps(prot) if prot else None, item_id))


# ── v7.38.0: annullare DPE, attivazione dei diritti 2nd, cambio ruolo (docs/AZIONI_ANNULLABILI.md) ─────────────

def dpe_recenti(giorni: int = 180, limite: int = 12) -> list[dict]:
    return _q("""SELECT d.*, g.nome_common FROM dpe d JOIN giocatori g ON g.id = d.giocatore_id
                 WHERE d.timestamp > NOW() - make_interval(days => %s) ORDER BY d.timestamp DESC, d.id DESC LIMIT %s""",
              (giorni, limite), many=True) or []


def dpe_per_id(dpe_id: int) -> dict | None:
    return _q("SELECT d.*, g.nome_common FROM dpe d JOIN giocatori g ON g.id = d.giocatore_id WHERE d.id = %s",
              (dpe_id,), one=True)


def perche_no_annulla_dpe(d: dict) -> str | None:
    c = get_contratto_attivo(d["giocatore_id"])
    if not c or c["team_id"] != d["team_id"]:
        return "dopo la DPE il giocatore non è più sotto contratto con quella squadra"
    if not d["pre_deadline"]:
        post = _qval("SELECT count(*) FROM dpe WHERE team_id = %s AND stagione = %s AND NOT pre_deadline",
                     (d["team_id"], d["stagione"])) or 0
        usati = _qval("SELECT count(*) FROM cambi_ruolo WHERE team_id = %s AND stagione = %s AND tipo = 'dpe_extra'",
                      (d["team_id"], d["stagione"])) or 0
        if usati >= post:
            return "il cambio ruolo extra della DPE è già stato usato: prima annulla quel cambio ruolo"
    return None


def annulla_dpe(dpe_id: int) -> None:
    d = dpe_per_id(dpe_id)
    if not d:
        raise ValueError("DPE non trovata")
    perche = perche_no_annulla_dpe(d)
    if perche:
        raise ValueError(perche)
    _q("DELETE FROM dpe WHERE id = %s", (dpe_id,))


def attivazioni_recenti(giorni: int = 180, limite: int = 12) -> list[dict]:
    """Le attivazioni dei diritti 2nd (movimento rookie_firma della scala con la nota «Attivazione diritti 2nd»)."""
    return _q("""SELECT t.id, t.timestamp, t.giocatore_id, t.team_id_a, t.stagione, t.contratto_id, t.note, g.nome_common,
                        c.importo, c.anni_originali, c.attivo, c.team_id AS team_contratto
                 FROM movimenti_giocatori t JOIN giocatori g ON g.id = t.giocatore_id
                 LEFT JOIN contratti c ON c.id = t.contratto_id
                 WHERE t.tipo = 'rookie_firma' AND t.note LIKE 'Attivazione diritti 2nd%%'
                   AND t.timestamp > NOW() - make_interval(days => %s)
                 ORDER BY t.timestamp DESC, t.id DESC LIMIT %s""", (giorni, limite), many=True) or []


def attivazione(tid: int) -> dict | None:
    return next((r for r in attivazioni_recenti(36500, 100000) if r["id"] == tid), None)


def perche_no_annulla_attivazione(a: dict) -> str | None:
    if not a.get("contratto_id") or not a.get("attivo") or a.get("team_contratto") != a["team_id_a"]:
        return "il contratto non è più attivo con quella squadra"
    if _q("SELECT 1 FROM rfa_dichiarati WHERE contratto_id = %s", (a["contratto_id"],), one=True):
        return "il giocatore è stato dichiarato RFA"
    if _q("SELECT 1 FROM dpe WHERE giocatore_id = %s AND timestamp >= %s", (a["giocatore_id"], a["timestamp"]), one=True):
        return "dopo l'attivazione c'è stata una DPE: annulla prima quella"
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, a["giocatore_id"], a["id"]):
                return "dopo l'attivazione il giocatore ha avuto altri movimenti"
    return None


def annulla_attivazione(tid: int) -> None:
    """Via contratto e movimento, il rookie torna coi diritti (non firmato), si riaprono i diritti nel registro unico,
    chiuse le dichiarazioni di ruolo dell'attivazione e tolto il ruolo dichiarato dopo. Una transazione sola."""
    a = attivazione(tid)
    if not a:
        raise ValueError("attivazione non trovata")
    perche = perche_no_annulla_attivazione(a)
    if perche:
        raise ValueError(perche)
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, a["giocatore_id"], tid):
                raise ValueError("dopo l'attivazione il giocatore ha avuto altri movimenti")
            cur.execute("DELETE FROM transazioni WHERE id = %s AND tipo = 'rookie_firma'", (tid,))
            cur.execute("""DELETE FROM transazioni WHERE oggetto = 'diritti' AND tipo = 'rookie_firma' AND giocatore_id = %s
                           AND team_id_da = %s AND timestamp BETWEEN %s - INTERVAL '1 minute' AND %s + INTERVAL '1 minute'""",
                        (a["giocatore_id"], a["team_id_a"], a["timestamp"], a["timestamp"]))
            cur.execute("UPDATE rookie SET firmato = FALSE, anno_firma = NULL WHERE giocatore_id = %s AND team_id = %s "
                        "AND round = 2 AND firmato RETURNING id", (a["giocatore_id"], a["team_id_a"]))
            if not cur.fetchone():
                raise ValueError("riga del rookie non trovata")
            cur.execute("UPDATE ruoli_pendenti SET stato = 'annullata', chiuso = NOW() WHERE giocatore_id = %s AND team_id = %s "
                        "AND origine = 'rookie' AND creato >= %s - INTERVAL '1 minute' AND stato IN ('aperta', 'dichiarata', 'assegnata', 'estratta')",
                        (a["giocatore_id"], a["team_id_a"], a["timestamp"]))
            cur.execute("DELETE FROM cambi_ruolo WHERE giocatore_id = %s AND team_id = %s AND timestamp >= %s",
                        (a["giocatore_id"], a["team_id_a"], a["timestamp"]))
            cur.execute("DELETE FROM contratti WHERE id = %s AND attivo", (a["contratto_id"],))


TIPI_CAMBIO_ANNULLABILI = ("ordinario", "erminio", "saedro", "forzato_admin", "dpe_extra", "cup")


def cambi_ruolo_recenti(giorni: int = 60, limite: int = 15) -> list[dict]:
    """I cambi ruolo di regular season (non le dichiarazioni), dal più recente, con se sono l'ultimo del giocatore."""
    return _q("""SELECT c.*, g.nome_common,
                        NOT EXISTS (SELECT 1 FROM cambi_ruolo x WHERE x.giocatore_id = c.giocatore_id AND x.stagione = c.stagione
                                    AND (x.timestamp > c.timestamp OR (x.timestamp = c.timestamp AND x.id > c.id))) AS ultimo
                 FROM cambi_ruolo c JOIN giocatori g ON g.id = c.giocatore_id
                 WHERE c.tipo = ANY(%s) AND c.timestamp > NOW() - make_interval(days => %s)
                   AND NOT (c.tipo = 'saedro' AND c.scadenza IS NULL)      -- il ritorno a fine Saedro lo fa il bot
                 ORDER BY c.timestamp DESC, c.id DESC LIMIT %s""", (list(TIPI_CAMBIO_ANNULLABILI), giorni, limite), many=True) or []


def cambio_ruolo(cid: int) -> dict | None:
    return next((r for r in cambi_ruolo_recenti(36500, 100000) if r["id"] == cid), None)


def perche_no_annulla_cambio(c: dict) -> str | None:
    if not c["ultimo"]:
        return ("dopo c'è stato un altro cambio del giocatore (o il ritorno a fine Saedro): annulla prima quello"
                if c["tipo"] != "saedro" else "la Saedro è già finita (il giocatore è tornato al ruolo di prima)")
    r = get_contratto_attivo(c["giocatore_id"])
    if not r or r["team_id"] != c["team_id"]:
        return "il giocatore non è più in quella squadra"
    return None


def annulla_cambio_ruolo(cid: int) -> None:
    """Via la riga del cambio: il giocatore torna al ruolo di prima e il cambio torna disponibile (si contano le righe)."""
    c = cambio_ruolo(cid)
    if not c:
        raise ValueError("cambio non trovato")
    perche = perche_no_annulla_cambio(c)
    if perche:
        raise ValueError(perche)
    _q("DELETE FROM cambi_ruolo WHERE id = %s", (cid,))


def rinnovi_rookie_recenti(giorni: int = 180, limite: int = 12) -> list[dict]:
    """I rinnovi rookie III-IV (movimento renewed con la nota «Rinnovo rookie III-IV»), dal più recente."""
    return _q("""SELECT t.id, t.timestamp, t.giocatore_id, t.team_id_a, t.stagione, t.contratto_id, t.note, g.nome_common,
                        c.importo, c.anni_originali, c.attivo, c.team_id AS team_contratto,
                        (SELECT v.id FROM contratti v WHERE v.giocatore_id = t.giocatore_id AND v.team_id = t.team_id_a
                           AND v.tipo = 'rookie' AND NOT v.attivo AND v.id < t.contratto_id ORDER BY v.id DESC LIMIT 1) AS vecchio
                 FROM movimenti_giocatori t JOIN giocatori g ON g.id = t.giocatore_id
                 LEFT JOIN contratti c ON c.id = t.contratto_id
                 WHERE t.tipo = 'renewed' AND t.note LIKE 'Rinnovo rookie III-IV%%'
                   AND t.timestamp > NOW() - make_interval(days => %s)
                 ORDER BY t.timestamp DESC, t.id DESC LIMIT %s""", (giorni, limite), many=True) or []


def rinnovo_rookie(tid: int) -> dict | None:
    return next((r for r in rinnovi_rookie_recenti(36500, 100000) if r["id"] == tid), None)


def perche_no_annulla_rinnovo_rookie(r: dict) -> str | None:
    import settings as _st
    if str(r["stagione"]) != str(_st.stagione_corrente()):
        return "è di una stagione passata"
    if not r.get("attivo") or r.get("team_contratto") != r["team_id_a"]:
        return "il contratto del rinnovo non è più attivo con quella squadra"
    if not r.get("vecchio"):
        return "non trovo il contratto di prima"
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, r["giocatore_id"], r["id"]):
                return "dopo il rinnovo il giocatore ha avuto altri movimenti"
    return None


def annulla_rinnovo_rookie(tid: int) -> None:
    """Via il contratto del rinnovo e il suo movimento, torna attivo il contratto rookie di prima (x0: di nuovo da
    rinnovare o da dichiarare RFA). Una transazione sola."""
    r = rinnovo_rookie(tid)
    if not r:
        raise ValueError("rinnovo non trovato")
    perche = perche_no_annulla_rinnovo_rookie(r)
    if perche:
        raise ValueError(perche)
    with get_conn() as conn:
        with conn.cursor() as cur:
            if _dopo(cur, r["giocatore_id"], tid):
                raise ValueError("dopo il rinnovo il giocatore ha avuto altri movimenti")
            cur.execute("DELETE FROM transazioni WHERE id = %s AND tipo = 'renewed'", (tid,))
            cur.execute("DELETE FROM contratti WHERE id = %s AND attivo", (r["contratto_id"],))
            cur.execute("UPDATE contratti SET attivo = TRUE WHERE id = %s AND NOT attivo RETURNING id", (r["vecchio"],))
            if not cur.fetchone():
                raise ValueError("il contratto di prima è già attivo")
