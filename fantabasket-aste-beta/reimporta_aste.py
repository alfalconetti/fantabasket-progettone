"""
Le aste da un aste.db in PostgreSQL, a mano (v8.7.0). Serve per ripristinare un backup di prima della v8.7.0 su un
server dove le tabelle delle aste ci sono già (con un database nuovo e vuoto non serve: al primo avvio il bot aste
importa da solo /data/aste.db). docs/RECOVERY.md, 3.4.

    docker compose stop bot-aste-beta
    docker compose run --rm --no-deps -v "$PWD/restore/db:/restore:ro" bot-aste-beta \
        python reimporta_aste.py /restore/aste.db --sostituisci
    docker compose start bot-aste-beta

Senza --sostituisci importa solo se le tabelle sono vuote. Con --sostituisci le svuota e importa, tutto in una
transazione: se i conteggi non tornano non cambia niente.
"""
import sys

import database as db
from shared import aste_sqlite as AS


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    if not db.usa_pg():
        print("❌ PG_URL non c'è: senza Postgres le aste stanno già nel file.")
        return 1
    pool = db._pg_pool()
    c = pool.getconn()
    try:
        n = AS.importa(argv[0], c, svuota="--sostituisci" in argv)
    except Exception as err:                  # conteggi, chiavi (un'offerta senza asta), file rotto: tutto annullato
        print(f"❌ Import non riuscito, non è cambiato niente: {type(err).__name__}: {err}")
        return 1
    finally:
        pool.putconn(c)
    print(f"✅ Aste importate in PostgreSQL: {dict((k, v) for k, v in n.items() if k != 'righe_orfane')}")
    for t, rr in n["righe_orfane"].items():
        for r in rr:
            print(f"   ⚠️ {t}: riga di un'asta che non c'è più, non importata: {r}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
