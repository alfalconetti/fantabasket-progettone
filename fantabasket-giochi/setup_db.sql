-- QF Games (v8.11.0, Luca 10/12: «utente Postgres in sola lettura per i giochi»): il bot dei giochi si collega con un
-- utente suo, `giochi`, che sul database della lega LEGGE tutto e SCRIVE solo le sue tabelle giochi_* (ne è il
-- proprietario). Da eseguire come superutente (l'utente fantabasket del container postgres), collegati al database
-- ufficiale. Lo fa deploy.sh prima di avviare il bot dei giochi, a ogni rilascio che lo riavvia; si può rilanciare
-- quante volte si vuole (serve anche dopo un ripristino del dump, che rimette le tabelle a fantabasket).
--
-- Variabili psql: pw (password, da secrets/pg_password_giochi.txt), ruolo (default giochi). Uso a mano:
--   { printf "\\set pw '%s'\n" "$(cat secrets/pg_password_giochi.txt)"; cat fantabasket-giochi/setup_db.sql; } \
--     | docker compose exec -T postgres psql -U fantabasket -d fantabasket -v ON_ERROR_STOP=1 -q
--
-- Cosa ottiene:
--   * utente giochi, proprietario delle tabelle giochi_* e della funzione giochi_numero (le crea e le modifica lui);
--   * su tutte le altre tabelle (anche quelle che verranno: privilegi di default) solo SELECT: non può scrivere i dati
--     della lega;
--   * CREATE sullo schema public, per le tabelle giochi_* nuove delle prossime versioni.

\if :{?ruolo}
\else
  \set ruolo giochi
\endif
\if :{?pw}
\else
  \echo 'Manca la password: \\set pw ...'
  \quit
\endif

SELECT format('CREATE ROLE %I LOGIN', :'ruolo') WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'ruolo') \gexec
ALTER ROLE :"ruolo" WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'pw';
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), :'ruolo') \gexec
SELECT format('GRANT USAGE, CREATE ON SCHEMA public TO %I', :'ruolo') \gexec

-- le tabelle giochi_* (e le loro sequenze, che seguono la tabella) e la funzione del numero: sue
SELECT format('ALTER TABLE %I OWNER TO %I', tablename, :'ruolo') FROM pg_tables
  WHERE schemaname = 'public' AND tablename LIKE 'giochi\_%' AND tableowner <> :'ruolo' \gexec
SELECT format('ALTER FUNCTION %s OWNER TO %I', p.oid::regprocedure, :'ruolo') FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace
  WHERE n.nspname = 'public' AND p.proname = 'giochi_numero' AND pg_get_userbyid(p.proowner) <> :'ruolo' \gexec

-- il resto: solo lettura, anche per le tabelle che la lega creerà dopo
SELECT format('REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON %I FROM %I', tablename, :'ruolo') FROM pg_tables
  WHERE schemaname = 'public' AND tablename NOT LIKE 'giochi\_%' \gexec
SELECT format('GRANT SELECT ON ALL TABLES IN SCHEMA public TO %I', :'ruolo') \gexec
SELECT format('GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO %I', :'ruolo') \gexec
SELECT format('ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT SELECT ON TABLES TO %I', current_user, :'ruolo') \gexec
