-- La coda tra la dashboard di Luca e i bot (v9.0.0). SQL puro (niente comandi psql): lo esegue deploy.sh prima di
-- setup_db.sql, e le prove direttamente. Rilanciabile.
--
-- dashboard_coda: la dashboard scrive una richiesta (stato 'attesa'), il bot indicato la prende ('in_corso', con
-- FOR UPDATE SKIP LOCKED: mai due volte), la esegue come un aggiornamento di Telegram e scrive le risposte ('fatta' o
-- 'errore'). Non presa entro dashboard_secondi_scadenza: 'scaduta', mai eseguita dopo. Le righe restano: sono la
-- cronologia della dashboard (pulizia in shared/ponte_dashboard.py, numeri in settings.json).
-- dashboard_bot: ogni bot scrive qui all'avvio i suoi comandi per ruolo (e le azioni che accetta), e ogni minuto che è vivo.
CREATE TABLE IF NOT EXISTS dashboard_coda (
    id          BIGSERIAL PRIMARY KEY,
    creata      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    bot         TEXT NOT NULL,
    da_id       BIGINT NOT NULL,                 -- chi usa la dashboard (Luca)
    utente      JSONB NOT NULL,                  -- per chi agisce: {"id", "nome"} (Luca, o chi impersona)
    tipo        TEXT NOT NULL,                   -- comando, testo, bottone, azione (vincolo sotto)
    testo       TEXT,
    data        TEXT,                            -- callback_data del bottone
    messaggio   JSONB,                           -- il messaggio col bottone (id, testo, tastiera)
    stato       TEXT NOT NULL DEFAULT 'attesa' CHECK (stato IN ('attesa', 'in_corso', 'fatta', 'errore', 'scaduta')),
    iniziata    TIMESTAMPTZ,
    finita      TIMESTAMPTZ,
    uscite      JSONB,
    errore      TEXT,
    file_tolti  BOOLEAN NOT NULL DEFAULT FALSE
);
-- v9.1.0: «azione» = dati pronti per una funzione del bot (shared/ponte_dashboard.py, elenco chiuso per bot)
ALTER TABLE dashboard_coda DROP CONSTRAINT IF EXISTS dashboard_coda_tipo_check;
ALTER TABLE dashboard_coda ADD CONSTRAINT dashboard_coda_tipo_check CHECK (tipo IN ('comando', 'testo', 'bottone', 'azione', 'inoltra'));
-- v9.4.1: inoltra = un'immagine o un file già arrivato in una risposta, mandato dal bot nella chat vera di chi la chiede
CREATE INDEX IF NOT EXISTS idx_dashboard_coda_attesa ON dashboard_coda (bot, id) WHERE stato = 'attesa';
CREATE INDEX IF NOT EXISTS idx_dashboard_coda_creata ON dashboard_coda (creata DESC);

CREATE TABLE IF NOT EXISTS dashboard_bot (
    bot         TEXT PRIMARY KEY,
    versione    TEXT,
    comandi     JSONB,
    avviato     TIMESTAMPTZ,
    visto       TIMESTAMPTZ
);
-- v9.3.2: chi usa i bot (Dev, admin, GM, ospiti), scritto dal bot principale ogni minuto: la mini app lo legge da qui
ALTER TABLE dashboard_bot ADD COLUMN IF NOT EXISTS persone JSONB;

-- v9.2.0: da dove arriva la richiesta (dashboard di Luca o mini app) e una regola sulle righe: l'utente della mini app
-- vede e scrive solo le richieste della mini app (non la cronologia della dashboard). I bot col proprietario delle
-- tabelle (fantabasket) e gli altri utenti (dashboard, klra, giochi) vedono tutto, come prima.
ALTER TABLE dashboard_coda ADD COLUMN IF NOT EXISTS origine TEXT NOT NULL DEFAULT 'dashboard';
ALTER TABLE dashboard_coda ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS solo_le_sue ON dashboard_coda;
CREATE POLICY solo_le_sue ON dashboard_coda
    USING (current_user <> 'miniapp' OR origine = 'miniapp')
    WITH CHECK (current_user <> 'miniapp' OR origine = 'miniapp');

-- v9.4.0: gli accessi alla mini app (la pagina Accessi della dashboard, il riassunto quotidiano e gli avvisi al Dev).
-- esito: ok (entrato), firma (senza firma di Telegram o sbagliata), fuori (firma giusta, non della lega), limite (troppe)
CREATE TABLE IF NOT EXISTS miniapp_accessi (
    id        BIGSERIAL PRIMARY KEY,
    quando    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ip        TEXT,
    esito     TEXT NOT NULL CHECK (esito IN ('ok', 'firma', 'fuori', 'limite')),
    uid       BIGINT,
    nome      TEXT,
    percorso  TEXT,
    agente    TEXT
);
CREATE INDEX IF NOT EXISTS idx_miniapp_accessi_quando ON miniapp_accessi (quando DESC);


-- v9.4.12 (Luca 23/12: «quel bot solo per me diventa un modo di fare piccola manutenzione»): il bot «Quasi Fanta»
-- (fantabasket-quasifanta) parla con la mini app solo da qui, niente rete tra i due.
--   miniapp_stato        una riga: quando è partita, l'ultimo battito (ogni 10 s), chi ha la mini app aperta adesso
--   miniapp_manutenzione le richieste del bot (reboot): la mini app le vede al battito, segna «fatta» e si chiude da
--                        sola; Docker la riaccende (restart: unless-stopped)
--   miniapp_bloccati     gli indirizzi che la mini app rifiuta (/blocca, /sblocca), esito «bloccato» negli accessi
CREATE TABLE IF NOT EXISTS miniapp_stato (
    id       INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    avviata  TIMESTAMPTZ,
    visto    TIMESTAMPTZ,
    dentro   JSONB
);
CREATE TABLE IF NOT EXISTS miniapp_manutenzione (
    id       BIGSERIAL PRIMARY KEY,
    tipo     TEXT NOT NULL CHECK (tipo IN ('reboot')),
    chiesta  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    da       TEXT,
    fatta    TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS miniapp_bloccati (
    ip       TEXT PRIMARY KEY,
    quando   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    nota     TEXT
);
-- (gli esiti ammessi negli accessi: un solo vincolo, l'ultimo, in fondo al file; qui c'era quello della v9.4.12, che
-- rilanciando il file avrebbe rifiutato le righe con gli esiti nuovi)

-- v9.4.14 (Luca 23/12): le richieste della mini app portano la firma di Telegram di chi le fa (initData), che il bot
-- ricontrolla (shared/firma_telegram.py, firma Ed25519 di Telegram con l'id del bot della mini app); e le impostazioni
-- che servono ai bot, scritte dal deploy (miniapp_bot_id). La mini app non legge né scrive dashboard_config.
ALTER TABLE dashboard_coda ADD COLUMN IF NOT EXISTS firma TEXT;
CREATE TABLE IF NOT EXISTS dashboard_config (
    chiave  TEXT PRIMARY KEY,
    valore  TEXT
);

-- v9.4.15 (Luca 24/12: «al momento non voglio che la usino tutti ma solo dei tester che dico io»): chi può entrare
-- nella mini app quando è «solo tester» (miniapp_regole.solo_tester = '1'); il Dev entra sempre. Le gestisce il bot
-- «Quasi Fanta» (/tester, /tester_aggiungi, /tester_togli, /tester_tutti, /tester_solo); la mini app le legge e basta.
CREATE TABLE IF NOT EXISTS miniapp_tester (
    uid     BIGINT PRIMARY KEY,
    nome    TEXT,
    quando  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS miniapp_regole (
    chiave  TEXT PRIMARY KEY,
    valore  TEXT
);
ALTER TABLE miniapp_accessi DROP CONSTRAINT IF EXISTS miniapp_accessi_esito_check;
ALTER TABLE miniapp_accessi ADD CONSTRAINT miniapp_accessi_esito_check
    CHECK (esito IN ('ok', 'firma', 'fuori', 'limite', 'bloccato', 'tester'));
