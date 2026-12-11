#!/usr/bin/env python3
"""Fantaschedine: premiare di più le ultime partite migliora le quote dei giocatori? (Luca, 11/12, dopo
strumenti/quote_giocatori.py). Solo lettura: non scrive niente e non cambia i bot. Nel container di loucabot:

    docker compose exec -T loucabot python - [STAGIONE] [MIN_XFP] [MIN_PARTITE] < strumenti/quote_recenti.py

Come quote_giocatori.py, ogni partita giocata è rifatta com'era prima (solo le notti prima). Varianti del centro e
della larghezza della curva del giocatore, tutte con la forma comune (il metodo C):
  attuale     xpartita.stima: ultime 5 ×3, dalla 6ª alla 10ª ×2, le altre ×1, prior della stagione scorsa
  uguali      tutte le partite della stagione con lo stesso peso
  metà vita H ogni partita pesa la metà di quella H partite dopo (H = 3, 5, 8, 12): cala piano, non a gradini
  minuti      fantapunti al minuto della stagione × minuti delle ultime partite (metà vita 3)
  scarti      attuale + β × media degli scarti delle ultime 5 (fantapunti − xFP di allora); β stimato sulle notti
              prima (minimi quadrati): 0 = la forma recente è già tutta nell'xFP
1. Il centro: errore medio (RMSE, MAE) dei fantapunti rispetto al centro di ogni variante, e lo scarto medio.
2. Over/under alla linea del bot (xFP attuale al mezzo punto): Brier e log loss di ogni variante.
3. Contro le quote di adesso (attuale, forma comune, margine 18% della vincita): quanto guadagnerebbe chi scommette con la
   variante quando gli conviene. Sopra 0 = la variante sa qualcosa che le quote di adesso non sanno.
4. Il β degli scarti alla fine della stagione.
Limiti: i compagni Out (+b di /xpartita) non ci sono; tutti i giocatori NBA sopra MIN_XFP.
"""
# v8.13.0: il codice sta in fantabasket-loucabot/verifiche_quote.py (lo usano anche le prove del 1° del mese)
import sys

import config
import db
import verifiche_quote as VQ


def connetti():
    import os
    import re
    import psycopg2.pool
    pw = os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")
    if os.path.exists(pw):
        os.environ["PGPASSWORD"] = open(pw).read().strip()
    dsn = re.sub(r"[?&]password_file=[^\s&]+", "", os.environ["DATABASE_URL"])
    db._pool = psycopg2.pool.ThreadedConnectionPool(1, 2, dsn=dsn, options="-c default_transaction_read_only=on")


if __name__ == "__main__":
    connetti()
    S = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else config.stagione()
    MIN_XFP = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
    MIN_PARTITE = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    r, b = VQ.valuta_pesi(S, MIN_XFP, MIN_PARTITE)
    print(VQ.testo_pesi(r, b, S))
