"""La query di sempre dei bot, scritta una volta sola (v9.4.20, dalla review tecnica del 24/12: lo stesso q() era
copiato in ogni bot). Ogni bot passa la sua get_conn (il suo pool di connessioni); le righe sono dict (RealDictCursor).

    def q(sql, params=None, one=False, many=False):
        return query.esegui(get_conn, sql, params, one=one, many=many)

Il bot aste, la mini app, la dashboard, Quasi Fanta e klra restano coi loro: fanno anche altro (commit esplicito,
sola lettura, limiti, due database)."""
from __future__ import annotations

import psycopg2.extras


def esegui(get_conn, sql: str, params=None, one: bool = False, many: bool = False):
    """Una riga con one, tutte con many, None altrimenti (scritture)."""
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            if one:
                return cur.fetchone()
            if many:
                return cur.fetchall()
            return None
