import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.4.0: le connessioni dei pool dopo un riavvio di Postgres (shared/pool_pg.py). Una connessione del pool uccisa
dal server (come quando Postgres si riavvia a metà deploy) non arriva più alla query: si butta e se ne prende una nuova;
il rollback su una connessione morta non fa più fallire niente; una connessione rotta non torna nel pool."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)

import psycopg2, psycopg2.pool
from shared import pool_pg as PP

PG = os.environ["PG_URL"]
pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=3, dsn=PG)
c1 = PP.prendi(pool)
pid = c1.get_backend_pid()
PP.rendi(pool, c1)
admin = psycopg2.connect(PG); admin.autocommit = True
admin.cursor().execute("SELECT pg_terminate_backend(%s)", (pid,))
PP._usata[id(c1)] = 0                                   # ferma da tanto: si controlla prima di usarla
c2 = PP.prendi(pool)
with c2.cursor() as k:
    k.execute("SELECT 1")
    ok(k.fetchone()[0] == 1 and c2.get_backend_pid() != pid, "dopo il riavvio la connessione morta si butta: query giusta su una nuova")
PP.rendi(pool, c2)

c3 = PP.prendi(pool)
admin.cursor().execute("SELECT pg_terminate_backend(%s)", (c3.get_backend_pid(),))
try:
    c3.cursor().execute("SELECT 1"); ok(False, "la query su una connessione uccisa doveva fallire")
except psycopg2.OperationalError:
    PP.annulla(c3)
    ok(True, "la query fallisce con l'errore vero, e il rollback non ne aggiunge un altro («connection already closed»)")
PP.rendi(pool, c3)
ok(all(not x.closed for x in pool._pool), "la connessione rotta non torna nel pool")
c4 = PP.prendi(pool)
with c4.cursor() as k:
    k.execute("SELECT 2"); ok(k.fetchone()[0] == 2, "e quella dopo funziona")
PP.rendi(pool, c4)
pool.closeall(); admin.close()
