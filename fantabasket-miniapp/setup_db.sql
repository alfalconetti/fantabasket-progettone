-- Mini app di Telegram (v9.2.0): utente PostgreSQL `miniapp`. Da eseguire come superutente (l'utente fantabasket del
-- container postgres), collegati al database della lega, DOPO fantabasket-dashboard/coda.sql. Lo fa deploy.sh a ogni
-- rilascio; si può rilanciare quante volte si vuole.
--
-- Variabili psql: pw (password, da secrets/pg_password_miniapp.txt, la crea deploy.sh). Uso a mano:
--   { printf "\\set pw '%s'\n" "$(cat secrets/pg_password_miniapp.txt)"; cat fantabasket-dashboard/coda.sql \
--     fantabasket-miniapp/setup_db.sql; } | docker compose exec -T postgres psql -U fantabasket -d fantabasket -v ON_ERROR_STOP=1 -q
--
-- Cosa ottiene: l'utente della mini app (l'unica cosa su internet) NON legge le tabelle della lega. Vede solo:
--   * dashboard_bot (i comandi dei bot per ruolo), in lettura;
--   * dashboard_coda, e lì solo le righe della mini app (regola solo_le_sue di coda.sql): scrive le richieste, legge le
--     risposte, cancella le azioni lette.
-- I dati delle schermate li danno i bot (azioni), a nome di chi è entrato.

\if :{?pw}
\else
  \echo 'Manca la password: \\set pw ...'
  \quit
\endif

SELECT 'CREATE ROLE miniapp LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'miniapp') \gexec
ALTER ROLE miniapp WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 10 PASSWORD :'pw';
ALTER ROLE miniapp SET statement_timeout = '10s';
ALTER ROLE miniapp SET idle_in_transaction_session_timeout = '30s';
SELECT format('GRANT CONNECT ON DATABASE %I TO miniapp', current_database()) \gexec
GRANT USAGE ON SCHEMA public TO miniapp;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM miniapp;
GRANT SELECT ON dashboard_bot TO miniapp;
GRANT SELECT, INSERT, UPDATE, DELETE ON dashboard_coda TO miniapp;
GRANT USAGE ON SEQUENCE dashboard_coda_id_seq TO miniapp;
-- v9.4.0: gli accessi (per il Dev): la mini app li scrive e basta, non li rilegge
GRANT INSERT ON miniapp_accessi TO miniapp;
GRANT USAGE ON SEQUENCE miniapp_accessi_id_seq TO miniapp;
-- v9.4.12: il battito e chi è dentro (miniapp_stato), le richieste del bot «Quasi Fanta» (reboot) e gli indirizzi bloccati
GRANT SELECT, INSERT, UPDATE ON miniapp_stato TO miniapp;
GRANT SELECT, UPDATE ON miniapp_manutenzione TO miniapp;
GRANT SELECT ON miniapp_bloccati TO miniapp;
-- v9.4.15: chi può entrare finché è «solo tester»
GRANT SELECT ON miniapp_tester, miniapp_regole TO miniapp;
