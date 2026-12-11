#!/usr/bin/env python3
"""Fantaschedine, over/under dei fantapunti di un giocatore: quale metodo dà le quote più giuste (v8.13.0, Luca 11/12:
«basandosi sulla distribuzione o qualche metodo più raffinato, sempre con margine»). Solo lettura: legge i tabellini,
non scrive niente e non cambia il bot. Nel container di loucabot, dalla cartella del repo:

    docker compose exec -T loucabot python - [STAGIONE] [MIN_XFP] [MIN_PARTITE] < strumenti/quote_giocatori.py

Ogni partita giocata della stagione è rifatta com'era prima: per il giocatore le sole partite prima (e la stagione
scorsa come in /xpartita, xpartita.stima), la linea = il suo xFP arrotondato al mezzo punto, come la metterebbe il bot.
Si valutano i giocatori con almeno MIN_PARTITE partite prima (10) e xFP almeno MIN_XFP (20): quelli che il fanta
schiera davvero. Fantapunti uguali alla linea: la scommessa si rimborsa, la partita non conta. Tre metodi per la
probabilità dell'over:
  A. normale: media e deviazione pesate di /xpartita, deviazione per k (k dagli errori delle partite prima)
  B. partite vere: la quota delle sue partite (pesate come in /xpartita) sopra la linea, con Laplace
  C. forma comune: media e deviazione del giocatore, ma la forma della curva dagli errori standardizzati di tutti
     i giocatori nelle partite prima (asimmetrica se i fantapunti lo sono)
Tutto a finestra che cresce: k, la forma di C e tutto il resto usano solo le partite prima.
1. Forma dei fantapunti: quante volte si va sopra l'xFP, asimmetria degli errori.
2. I tre metodi: Brier e log loss (più bassi meglio), quanti lati giusti.
3. Calibrazione per fascia: delle volte che il metodo dà l'over al 40-45%, quante è uscito davvero.
4. Si batte il banco? Con le quote di ogni metodo e il margine (MARGINE) il guadagno di strategie semplici e degli
   altri due metodi usati per scegliere: se viene intorno a −10% il metodo regge; se una strategia guadagna, va
   sistemato (o il margine alzato).
5. La linea alla mediana: con la linea alla mediana del metodo invece che all'xFP, quante volte esce l'over (50% è
   giusto: le quote partono pari).
Limiti: i compagni Out (il +b di /xpartita) non ci sono; i giocatori sono tutti quelli NBA sopra MIN_XFP, non solo i
3 migliori di ogni quintetto del fanta.
"""
# v8.13.0: il codice sta in fantabasket-loucabot/verifiche_quote.py (lo usano anche le prove del 1° del mese)
import sys

import config
import db
import verifiche_quote as VQ


def connetti():
    """Il pool di loucabot in sola lettura e senza migra(), come strumenti/calibra_probabilita.py."""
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
    print(VQ.testo_metodi(VQ.valuta_metodi(S, MIN_XFP, MIN_PARTITE), S))
