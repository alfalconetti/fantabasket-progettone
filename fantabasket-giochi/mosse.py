"""
L'archivio delle mosse dei giochi (v8.3.7, Luca 07/12: «tiene archivio delle mani giocate?»): una riga per ogni mossa,
per le statistiche (giocatore più indovinato o sbagliato, a che indizio indovina in media ogni GM, nomi più sbagliati…).
Tabella giochi_mosse (db.migra). Righe piccole: qualche migliaio a stagione, meno di 1 MB.

- Higher or lower da solo: ogni risposta (bersaglio = il giocatore coperto, risposta su/giu, giusto o no).
- Higher or lower 1 contro 1: alla chiusura del round le risposte dei due (risposta vuota = tempo scaduto).
- Indovina il /player, da solo e in sfida: ogni tentativo che conta (risposta = il nome riconosciuto, testo = quello
  scritto, giusto o no, indizio); e a fine card l'esito (tempo, tentativi, passo, nessuno) senza risposta.
Scrivere qui non deve mai fermare una partita: gli errori finiscono nel log.
"""
import logging

import db

logger = logging.getLogger(__name__)


def segna(gioco: str, modo: str, tipo: str, ident: int, uid: int | None, team_id: str | None = None, card: int | None = None,
          indizio: int | None = None, bersaglio=None, risposta: str | None = None, testo: str | None = None,
          giusto: bool | None = None, esito: str | None = None) -> None:
    """tipo: «partita» (giochi_partite) o «sfida» (giochi_sfide); ident = id della partita o della sfida."""
    try:
        db.q("""INSERT INTO giochi_mosse (gioco, modo, tipo, ident, uid, team_id, card, indizio, bersaglio, risposta, testo,
                                          giusto, esito)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
             (gioco, modo, tipo, ident, uid, team_id, card, indizio, None if bersaglio is None else str(bersaglio),
              risposta, (testo or "")[:60] or None, giusto, esito))
    except Exception as err:
        logger.warning("Mossa non archiviata (%s %s %s): %s", gioco, tipo, ident, err)
