"""
L'archivio delle mosse dei giochi (v8.3.7, Luca 07/12: «tiene archivio delle mani giocate?»): una riga per ogni mossa,
per le statistiche (giocatore più indovinato o sbagliato, a che indizio indovina in media ogni GM, nomi più sbagliati…).
Tabella giochi_mosse (db.migra). Righe piccole: qualche migliaio a stagione, meno di 1 MB.

- Higher or lower da solo: ogni risposta (bersaglio = il giocatore coperto, risposta su/giu, giusto o no).
- Higher or lower 1 contro 1: alla chiusura del round le risposte dei due (risposta vuota = tempo scaduto).
- Indovina il /player, da solo e in sfida: ogni tentativo che conta (risposta = il nome riconosciuto, testo = quello
  scritto, giusto o no, indizio); e a fine card l'esito (tempo, tentativi, passo, nessuno) senza risposta.
- v8.6.0: `dettaglio` (Higher or lower: a, na, va, nb, vb, il primo e il secondo coi valori, che cambiano ogni giorno);
  le pause di Higher or lower (esito pausa/ripresa).
Scrivere qui non deve mai fermare una partita: gli errori finiscono nel log.
"""
import json
import logging

import db

logger = logging.getLogger(__name__)


def segna(gioco: str, modo: str, tipo: str, ident: int, uid: int | None, team_id: str | None = None, card: int | None = None,
          indizio: int | None = None, bersaglio=None, risposta: str | None = None, testo: str | None = None,
          giusto: bool | None = None, esito: str | None = None, dettaglio: dict | None = None) -> None:
    """tipo: «partita» (giochi_partite) o «sfida» (giochi_sfide); ident = id della partita o della sfida."""
    try:
        db.q("""INSERT INTO giochi_mosse (gioco, modo, tipo, ident, uid, team_id, card, indizio, bersaglio, risposta, testo,
                                          giusto, esito, dettaglio)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
             (gioco, modo, tipo, ident, uid, team_id, card, indizio, None if bersaglio is None else str(bersaglio),
              risposta, (testo or "")[:60] or None, giusto, esito, json.dumps(dettaglio) if dettaglio else None))
    except Exception as err:
        logger.warning("Mossa non archiviata (%s %s %s): %s", gioco, tipo, ident, err)
