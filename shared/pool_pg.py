"""
Le connessioni dei pool di PostgreSQL dei bot, robuste ai riavvii del database (v9.4.0, Luca 23/12: l'errore
«connection already closed» del bot delle aste a metà deploy).

Quando Postgres si riavvia, le connessioni ferme nel pool sono morte ma psycopg2 non lo sa finché non le usa: la prima
query su ognuna falliva, e il rollback dopo l'errore falliva a sua volta («connection already closed»), coprendo
l'errore vero. Qui:
  * prendi(pool): una connessione ferma da più di FERMA secondi si prova con SELECT 1; se è morta si butta e se ne
    prende un'altra (fino a 3 volte);
  * rendi(pool, conn, errore): dopo un errore il rollback non fa più fallire niente; una connessione chiusa o rotta
    si butta (putconn con close=True) invece di tornare nel pool.
"""
import time

import psycopg2

FERMA = 30                     # secondi: oltre, prima di usarla si controlla che sia viva
_usata: dict = {}


def _viva(conn) -> bool:
    if conn.closed:
        return False
    if time.monotonic() - _usata.get(id(conn), 0) < FERMA:
        return True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        conn.rollback()
        return True
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        return False


def prendi(pool):
    for _ in range(3):
        conn = pool.getconn()
        if _viva(conn):
            _usata[id(conn)] = time.monotonic()
            return conn
        try:
            pool.putconn(conn, close=True)
        except Exception:
            pass
        _usata.pop(id(conn), None)
    conn = pool.getconn()
    _usata[id(conn)] = time.monotonic()
    return conn


def annulla(conn) -> None:
    """Il rollback dopo un errore: se la connessione è già morta non c'è niente da annullare."""
    try:
        if not conn.closed:
            conn.rollback()
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        pass


def rendi(pool, conn) -> None:
    rotta = bool(conn.closed)
    if not rotta:
        try:
            rotta = conn.get_transaction_status() == psycopg2.extensions.TRANSACTION_STATUS_UNKNOWN
        except Exception:
            rotta = True
    if rotta:
        _usata.pop(id(conn), None)
    try:
        pool.putconn(conn, close=rotta)
    except Exception:
        pass
