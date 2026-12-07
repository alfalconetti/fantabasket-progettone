"""
Nel gruppo **una partita alla volta, di qualsiasi gioco**, da solo o sfida (v8.3.9, Luca 07/12: «non voglio neanche
partite di giochi diversi nel gruppo»; prima, v8.3.8, una per gioco). Le partite di chi vuole giocare non lo bloccano
(iniziarne una nuova chiude le sue). Le partite morte non bloccano: Higher or lower da solo ferma da più di
hol.gruppo_inattiva secondi si chiude qui (una in pausa, v8.5.0, non blocca e si chiude dopo hol.pausa_max); Indovina il /player e le sfide finiscono col loro tempo; una sfida che
nessuno accetta scade (sfide.lobby).
"""
import db
import impostazioni as IMP

ATTIVE = ("attesa", "domanda", "rivelata")


def occupato(chat_id: int | None, uid: int | None = None) -> str | None:
    """→ «Higher or lower di Squadra», «Indovina il /player di Squadra e Squadra (sfida)», o None se il gruppo è libero
    (in privato sempre libero). uid: chi vuole giocare (le sue partite da solo non contano; le sue sfide sì)."""
    if chat_id is None or int(chat_id) >= 0:
        return None
    from giochi import GIOCHI
    from sfide import nome
    db.q("""UPDATE giochi_partite SET stato = 'abbandonata', finita = NOW()
            WHERE gioco = 'hol' AND chat_id = %s AND stato = 'aperta'
              AND aggiornata < NOW() - make_interval(secs => %s)""", (chat_id, float(IMP.get("hol.gruppo_inattiva"))))
    db.q("""UPDATE giochi_partite SET stato = 'abbandonata', finita = NOW()          -- v8.5.0: le pause scadute
            WHERE gioco = 'hol' AND chat_id = %s AND stato = 'in_pausa'
              AND aggiornata < NOW() - make_interval(secs => %s)""", (chat_id, float(IMP.get("hol.pausa_max"))))
    p = db.q("""SELECT gioco, uid, team_id FROM giochi_partite WHERE chat_id = %s AND stato = 'aperta'
                AND (%s::bigint IS NULL OR uid <> %s::bigint) ORDER BY id DESC LIMIT 1""", (chat_id, uid, uid), one=True)
    if p:
        g = GIOCHI.get(p["gioco"])
        return f"{g.NOME if g else p['gioco']} di {nome(p['uid'], p['team_id'])}"
    s = db.q(f"""SELECT * FROM giochi_sfide WHERE chat_id = %s AND fase IN {ATTIVE} ORDER BY id DESC LIMIT 1""",
             (chat_id,), one=True)
    if s:
        g = GIOCHI.get(s["gioco"])
        chi = nome(s["uid1"], s["team1"]) + (f" e {nome(s['uid2'], s['team2'])}" if s["uid2"] else "")
        return f"{g.NOME if g else s['gioco']} di {chi} (sfida)"
    return None


def messaggio(chi: str) -> str:
    return f"Nel gruppo c'è già una partita di {chi}: aspetta che finisca (o gioca in privato col bot)."
