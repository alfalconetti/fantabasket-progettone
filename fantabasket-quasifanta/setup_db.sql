-- Bot «Quasi Fanta» (v9.4.12): utente PostgreSQL `quasifanta`. Da eseguire come superutente (l'utente fantabasket del
-- container postgres), collegati al database della lega, DOPO fantabasket-dashboard/coda.sql. Lo fa deploy.sh a ogni
-- rilascio che lo riavvia; si può rilanciare quante volte si vuole.
--
-- Variabili psql: pw (password, da secrets/pg_password_quasifanta.txt, la crea deploy.sh). Uso a mano:
--   { printf "\\set pw '%s'\n" "$(cat secrets/pg_password_quasifanta.txt)"; cat fantabasket-quasifanta/setup_db.sql; } \
--     | docker compose exec -T postgres psql -U fantabasket -d fantabasket -v ON_ERROR_STOP=1 -q
--
-- Cosa ottiene: niente tabelle della lega. Legge gli accessi alla mini app, il suo stato (battito, chi è dentro), della
-- coda solo le colonne per contare (non i testi né le risposte), la versione dei bot; scrive le richieste di
-- manutenzione (reboot) e la lista degli indirizzi bloccati.

\if :{?pw}
\else
  \echo 'Manca la password: \\set pw ...'
  \quit
\endif

SELECT 'CREATE ROLE quasifanta LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'quasifanta') \gexec
ALTER ROLE quasifanta WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 5 PASSWORD :'pw';
ALTER ROLE quasifanta SET statement_timeout = '10s';
ALTER ROLE quasifanta SET idle_in_transaction_session_timeout = '30s';
SELECT format('GRANT CONNECT ON DATABASE %I TO quasifanta', current_database()) \gexec
GRANT USAGE ON SCHEMA public TO quasifanta;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM quasifanta;
GRANT SELECT ON miniapp_accessi, miniapp_stato TO quasifanta;
GRANT SELECT (id, bot, tipo, stato, origine, creata, iniziata, finita) ON dashboard_coda TO quasifanta;   -- v9.4.18: iniziata e finita per /tempi
GRANT SELECT (bot, versione, visto) ON dashboard_bot TO quasifanta;
GRANT SELECT, INSERT ON miniapp_manutenzione TO quasifanta;
GRANT USAGE ON SEQUENCE miniapp_manutenzione_id_seq TO quasifanta;
GRANT SELECT, INSERT, UPDATE, DELETE ON miniapp_bloccati TO quasifanta;
-- v9.4.15: i tester della mini app (e l'elenco delle persone della lega, per trovarli per nome)
GRANT SELECT, INSERT, UPDATE, DELETE ON miniapp_tester, miniapp_regole TO quasifanta;
GRANT SELECT (persone) ON dashboard_bot TO quasifanta;
