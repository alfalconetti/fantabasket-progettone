-- Dashboard di Luca (v9.0.0): utente PostgreSQL `dashboard` e permessi sulla coda. Da eseguire come superutente
-- (l'utente fantabasket del container postgres), collegati al database della lega, DOPO coda.sql. Lo fa deploy.sh a
-- ogni rilascio che riavvia la dashboard; si può rilanciare quante volte si vuole (anche dopo un ripristino del dump).
--
-- Variabili psql: pw (password, da secrets/pg_password_dashboard.txt, la crea deploy.sh). Uso a mano:
--   { printf "\\set pw '%s'\n" "$(cat secrets/pg_password_dashboard.txt)"; cat fantabasket-dashboard/coda.sql \
--     fantabasket-dashboard/setup_db.sql; } | docker compose exec -T postgres psql -U fantabasket -d fantabasket -v ON_ERROR_STOP=1 -q
--
-- Cosa ottiene:
--   * utente dashboard: legge tutto (sezione Dati, sempre in transazioni di sola lettura con un timeout) e scrive solo
--     la coda: i comandi li eseguono i bot, con le loro regole;
--   * klra e QF Games (utenti limitati) possono prendere le loro richieste e scrivere le risposte, nient'altro.

\if :{?pw}
\else
  \echo 'Manca la password: \\set pw ...'
  \quit
\endif

SELECT 'CREATE ROLE dashboard LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dashboard') \gexec
ALTER ROLE dashboard WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 10 PASSWORD :'pw';
ALTER ROLE dashboard SET statement_timeout = '30s';
ALTER ROLE dashboard SET idle_in_transaction_session_timeout = '60s';
SELECT format('GRANT CONNECT ON DATABASE %I TO dashboard', current_database()) \gexec
GRANT USAGE ON SCHEMA public TO dashboard;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO dashboard;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO dashboard;           -- le tabelle nuove dei bot
SELECT 'ALTER DEFAULT PRIVILEGES FOR ROLE giochi IN SCHEMA public GRANT SELECT ON TABLES TO dashboard'
 WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'giochi') \gexec
SELECT 'GRANT USAGE ON SCHEMA storico TO dashboard' WHERE EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'storico') \gexec
SELECT 'GRANT SELECT ON ALL TABLES IN SCHEMA storico TO dashboard' WHERE EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'storico') \gexec
GRANT SELECT, INSERT, UPDATE, DELETE ON dashboard_coda, dashboard_bot TO dashboard;
GRANT USAGE ON SEQUENCE dashboard_coda_id_seq TO dashboard;

-- i bot con un utente limitato: solo la loro parte della coda
SELECT format('GRANT SELECT, UPDATE ON dashboard_coda TO %I', r) FROM unnest(ARRAY['klra', 'giochi']) r
 WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) \gexec
SELECT format('GRANT SELECT, INSERT, UPDATE ON dashboard_bot TO %I', r) FROM unnest(ARRAY['klra', 'giochi']) r
 WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) \gexec
-- v9.4.14: l'id del bot della mini app (per ricontrollare la firma di Telegram), in sola lettura
SELECT format('GRANT SELECT ON dashboard_config TO %I', r) FROM unnest(ARRAY['klra', 'giochi', 'dashboard']) r
 WHERE EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) \gexec
