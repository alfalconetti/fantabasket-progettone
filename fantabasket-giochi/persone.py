"""
Chi gioca, persona per persona (v8.9.0, Luca 08/12: «per i GM doppi contare per persona»).

Una squadra può avere più GM (`gm_ids` di teams.json). Partite, record, classifiche, sfide e /stats_giochi sono di
chi gioca (uid), non della squadra: due GM della stessa squadra hanno ognuno la sua riga. Per distinguerli, quando
la squadra ha più di un GM che gioca (almeno due con partite o sfide) il nome diventa «Squadra (Nome)», col nome Telegram (`giochi_nomi`, aggiornato a ogni
messaggio o bottone; se due hanno lo stesso nome, nome e cognome). Chi non si è ancora visto: «Squadra (GM 2)».
Una squadra con un GM solo, o in cui gioca uno solo, resta «Squadra».
"""
import config
import db

_VISTI: dict[int, str] = {}                 # uid → nome già salvato (per non scrivere a ogni tocco)


def segna(uid, nome: str | None) -> None:
    """Il nome Telegram di chi scrive o tocca un bottone (solo se è cambiato)."""
    nome = (nome or "").strip()
    if not uid or not nome or _VISTI.get(int(uid)) == nome:
        return
    db.q("""INSERT INTO giochi_nomi (uid, nome) VALUES (%s, %s)
            ON CONFLICT (uid) DO UPDATE SET nome = EXCLUDED.nome, quando = NOW()""", (int(uid), nome))
    _VISTI[int(uid)] = nome


def nomi(uids) -> dict[int, str]:
    uids = [int(u) for u in uids if u]
    if not uids:
        return {}
    return {int(r["uid"]): r["nome"] for r in db.q("SELECT uid, nome FROM giochi_nomi WHERE uid = ANY(%s)", (uids,),
                                                    many=True) or []}


def _squadra(team_id) -> dict | None:
    return next((t for t in config.squadre_e_ospiti() if t["id"] == team_id), None) if team_id else None


def gm_della_squadra(team_id) -> list[int]:
    return [int(x) for x in (_squadra(team_id) or {}).get("gm_ids", [])]


def giocano(team_id) -> set[int]:
    """Chi della squadra ha giocato (partite o sfide)."""
    r = db.q("""SELECT uid FROM giochi_partite WHERE team_id = %s
                UNION SELECT uid1 FROM giochi_sfide WHERE team1 = %s
                UNION SELECT uid2 FROM giochi_sfide WHERE team2 = %s""", (team_id, team_id, team_id), many=True) or []
    return {int(x["uid"]) for x in r if x["uid"] is not None}


def persona(uid, team_id) -> str | None:
    """Solo il nome della persona, se nella squadra giocano più GM («Marco»), se no None."""
    gm = gm_della_squadra(team_id)
    if len(gm) < 2 or uid is None or len(giocano(team_id) & set(gm)) < 2:
        return None
    nn = nomi(gm)
    mio = nn.get(int(uid))
    if not mio:
        return f"GM {gm.index(int(uid)) + 1}" if int(uid) in gm else str(uid)
    primo = mio.split()[0]
    stessi = [n for u, n in nn.items() if u != int(uid) and n.split() and n.split()[0].lower() == primo.lower()]
    return mio if stessi else primo


def nome(uid, team_id) -> str:
    """«Squadra», o «Squadra (Nome)» se la squadra ha più GM; senza squadra «Dev» o l'id."""
    if not team_id:
        return "Dev" if uid is not None and config.is_dev(uid) else str(uid)
    base = config.nome(team_id)
    p = persona(uid, team_id)
    return f"{base} ({p})" if p else base


def cerca(testo: str, esatto: bool = False) -> tuple[int, str] | None:
    """Un GM di una squadra con più GM cercato col suo nome Telegram (tutto o l'inizio, senza maiuscole e accenti):
    (uid, team_id), o None se nessuno o più d'uno."""
    from shared.squadre import normalizza
    q = normalizza(testo)
    if not q:
        return None
    doppie = {int(u): t["id"] for t in config.squadre() if len(t.get("gm_ids", [])) > 1 for u in t["gm_ids"]}
    nn = nomi(doppie)
    prove = [lambda n: normalizza(n) == q]
    if not esatto:
        prove += [lambda n: normalizza(n).startswith(q), lambda n: any(w.startswith(q) for w in normalizza(n).split())]
    for prova in prove:
        trovati = [u for u, n in nn.items() if prova(n)]
        if len(trovati) == 1:
            return trovati[0], doppie[trovati[0]]
        if trovati:
            return None
    return None
