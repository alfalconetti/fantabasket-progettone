"""
Parser per trade in formato testuale.

Formato supportato:

  TRADE

  GM_A cede:
  Giocatore 25x2
  1st round pick 2027 by GM_X
  2nd round pick 2028 by GM_Y
  Diritti di Nome Rookie

  GM_B cede:
  Altro Giocatore 10x1

  # Per trade a 3+ squadre, sezioni riceve opzionali:
  GM_A riceve:
  ...

Regole di parsing:
- Giocatore: riga con suffisso NxM (es. "Julius Randle 29x1")
- Pick: "1st/2nd round pick ANNO [by] GMNOME" ("by" facoltativo)
- Pick corrente: "16th pick" (anno corrente dal DB)
- Diritti: "Diritti di NOME"
- Protezione (v7.27.0, Luca 23/11): "1st round pick 2027 by GM_A protetta 1-4" (solo la propria 1st, ceduta la
  prima volta)
"""
import re
import unicodedata
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


# ── normalizzazione ───────────────────────────────────────────────────────────

def _norm(s: str) -> str:
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower().strip()


# ── risoluzione nomi GM ───────────────────────────────────────────────────────

def _trova_team(nome_raw: str, tutti_team: list) -> dict | None:
    """Fuzzy match su gm_nome e nome squadra."""
    import difflib
    nome_n = _norm(nome_raw)
    candidati = {}
    for t in tutti_team:
        for campo in [t.get("gm_nome", ""), t.get("nome", "")]:
            if campo:
                candidati[_norm(campo)] = t
    # Exact
    if nome_n in candidati:
        return candidati[nome_n]
    # Singola parola di gm_nome o nome squadra (es. "Birra" → "Alex Birra"),
    # accettata solo se corrisponde a una sola squadra
    per_parola = {
        t["id"]: t for t in tutti_team
        if any(nome_n in _norm(campo).split()
               for campo in (t.get("gm_nome", ""), t.get("nome", "")) if campo)
    }
    if len(nome_n) >= 3 and len(per_parola) == 1:
        return next(iter(per_parola.values()))
    # Fuzzy
    match = difflib.get_close_matches(nome_n, candidati.keys(), n=1, cutoff=0.7)
    return candidati[match[0]] if match else None


# ── risoluzione giocatori su DB ───────────────────────────────────────────────

def _trova_giocatore_db(nome_raw: str) -> tuple[int | None, str | None]:
    """
    Cerca il giocatore in PostgreSQL per nome_norm.
    Restituisce (giocatore_id, nome_common) o (None, None).
    """
    import database as _db
    import difflib
    nome_n = _norm(nome_raw)
    rows = _db.cerca_giocatori(nome_n)
    if not rows:
        return None, None
    if len(rows) == 1:
        return rows[0]["id"], rows[0]["nome_common"]
    # Più match: prendi il più simile
    nomi = [_norm(r["nome_common"]) for r in rows]
    match = difflib.get_close_matches(nome_n, nomi, n=1, cutoff=0.6)
    if match:
        r = next(r for r in rows if _norm(r["nome_common"]) == match[0])
        return r["id"], r["nome_common"]
    return rows[0]["id"], rows[0]["nome_common"]  # primo risultato


# ── parsing singola riga ──────────────────────────────────────────────────────

@dataclass
class ParsedItem:
    tipo: str               # giocatore | pick | diritti
    raw: str                # riga originale
    # giocatore
    nome_raw: str  = ""
    importo: int   = 0
    anni: int      = 0
    giocatore_id: int | None = None
    nome_resolved: str = ""
    # pick
    round: int     = 0
    anno: str      = ""
    by_raw: str    = ""
    by_team_id: str = ""
    pick_id: int | None = None
    pick_proprietario_att: str = ""
    protezione: dict | None = None
    # diritti
    diritti_detentore: str = ""
    # errori
    errori: list   = field(default_factory=list)


_RE_GIOCATORE = re.compile(r'^(.+?)\s+(\d+)x(\d+)\s*$', re.IGNORECASE)
_RE_PICK      = re.compile(r'^(1st|2nd)\s+round\s+pick\s+(\d{4})\s+(?:by\s+)?(.+)$', re.IGNORECASE)
_RE_PICK_N    = re.compile(r'^(\d+)(?:st|nd|rd|th)\s+pick\s*$', re.IGNORECASE)
_RE_DIRITTI   = re.compile(r'^diritti\s+di\s+(.+)$', re.IGNORECASE)


def _parse_riga(riga: str, tutti_team: list, stagione: str) -> ParsedItem | None:
    """Parsea una singola riga asset. Restituisce None se la riga va ignorata."""
    r = riga.strip()
    if not r:
        return None

    import database as _db

    # Diritti
    m = _RE_DIRITTI.match(r)
    if m:
        nome_r = m.group(1).strip()
        gid, nome_res = _trova_giocatore_db(nome_r)
        item = ParsedItem(tipo="diritti", raw=r, nome_raw=nome_r,
                          giocatore_id=gid, nome_resolved=nome_res or nome_r)
        if not gid:
            item.errori.append(f"Giocatore non trovato: '{nome_r}'")
            return item
        attivi = _db._q(
            "SELECT team_id FROM rookie WHERE giocatore_id = %s "
            "AND firmato = FALSE AND diritti_scaduti = FALSE "
            "ORDER BY anno_draft DESC LIMIT 1",
            (gid,), one=True,
        )
        if not attivi:
            item.errori.append(f"Nessun diritto attivo su {nome_res or nome_r}")
        else:
            item.diritti_detentore = attivi["team_id"]
        return item

    # Pick Nth (draft corrente)
    m = _RE_PICK_N.match(r)
    if m:
        pos = int(m.group(1))
        item = ParsedItem(tipo="pick", raw=r, round=1, anno=stagione, by_raw=f"posizione {pos}")
        # Cerca pick nel DB con posizione = pos
        # Per ora la segniamo come non risolta — da gestire separatamente
        item.errori.append(f"Pick draft corrente ({pos}a scelta) — verifica manuale nel DB")
        return item

    # Pick 1st/2nd (v7.27.0: con «protetta 1-4» in fondo)
    from shared import protezioni as P
    try:
        prot = P.leggi(r)
    except P.Errore as er:
        return ParsedItem(tipo="pick", raw=r, errori=[str(er)])
    m = _RE_PICK.match(P.togli(r) if prot else r)
    if m:
        rnd    = 1 if m.group(1).lower() == "1st" else 2
        anno   = m.group(2)
        by_raw = m.group(3).strip()
        team_by = _trova_team(by_raw, tutti_team)
        item = ParsedItem(tipo="pick", raw=r, round=rnd, anno=anno, by_raw=by_raw)
        if not team_by:
            item.errori.append(f"GM/squadra non trovato: '{by_raw}'")
            return item
        item.by_team_id = team_by["id"]
        # "by" = proprietario originale: la pick va cercata per proprietario_orig,
        # indipendentemente da chi la detiene ora (il possesso si verifica in parsa_trade)
        match_pick = _db.get_pick_by_orig_anno_round(team_by["id"], anno, rnd)
        if match_pick:
            item.pick_id = match_pick["id"]
            item.pick_proprietario_att = match_pick["proprietario_att"]
            if prot:
                if P.proteggibile(match_pick, match_pick["proprietario_att"], _db.pick_scambiata_prima(match_pick["id"])) \
                        and match_pick["proprietario_att"] == team_by["id"]:
                    item.protezione = prot
                else:
                    item.errori.append(f"«{P.testo(prot)}»: la protezione la mette solo chi cede la propria 1st la prima volta")
        else:
            item.errori.append(
                f"Pick non trovata nel DB: {rnd}° giro {anno} di {team_by['nome']}"
            )
        return item

    # Giocatore (NxM alla fine)
    m = _RE_GIOCATORE.match(r)
    if m:
        nome_r  = m.group(1).strip()
        importo = int(m.group(2))
        anni    = int(m.group(3))
        gid, nome_res = _trova_giocatore_db(nome_r)
        item = ParsedItem(tipo="giocatore", raw=r, nome_raw=nome_r,
                          importo=importo, anni=anni,
                          giocatore_id=gid, nome_resolved=nome_res or nome_r)
        if not gid:
            item.errori.append(f"Giocatore non trovato: '{nome_r}'")
        return item

    # Riga non riconosciuta
    item = ParsedItem(tipo="sconosciuto", raw=r)
    item.errori.append(f"Riga non riconosciuta: '{r}'")
    return item


# ── parsing testo completo ────────────────────────────────────────────────────

@dataclass
class SezioneGM:
    team_id: str
    team_nome: str
    cede: list = field(default_factory=list)   # list[ParsedItem]
    riceve: list = field(default_factory=list)  # list[ParsedItem]


_RE_SEZIONE = re.compile(r'^(.+?)\s+(cede|riceve)\s*:\s*$', re.IGNORECASE)


def _leggi_sezioni(testo: str, stagione: str, tutti_team: list, errori: list) -> list[SezioneGM]:
    """Le sezioni «SQUADRA cede:» / «SQUADRA riceve:» con le loro righe, nell'ordine in cui compaiono."""
    sezioni: dict[str, SezioneGM] = {}  # team_id → SezioneGM
    ordine_squadre: list[str] = []
    righe = [r for r in testo.strip().splitlines() if r.strip().upper() != "TRADE"]
    sezione_corrente: SezioneGM | None = None
    tipo_corrente: str = ""  # "cede" | "riceve"
    for riga in righe:
        r = riga.strip()
        if not r:
            continue
        m = _RE_SEZIONE.match(r)
        if m:                                          # nuova sezione GM cede/riceve
            gm_raw, tipo_sez = m.group(1).strip(), m.group(2).lower()
            team = _trova_team(gm_raw, tutti_team)
            if not team:
                errori.append(f"GM/squadra non trovato: '{gm_raw}'")
                sezione_corrente = None
                continue
            tid = team["id"]
            if tid not in sezioni:
                sezioni[tid] = SezioneGM(team_id=tid, team_nome=team["nome"])
                ordine_squadre.append(tid)
            sezione_corrente, tipo_corrente = sezioni[tid], tipo_sez
            continue
        if sezione_corrente is None or r in ("/", "-", "—", "nulla", "niente"):   # v7.28.1: «cede: /» = niente
            continue
        item = _parse_riga(r, tutti_team, stagione)
        if item is None:
            continue
        if item.tipo == "sconosciuto":
            errori.extend(item.errori)
            continue
        (sezione_corrente.cede if tipo_corrente == "cede" else sezione_corrente.riceve).append(item)
    return [sezioni[tid] for tid in ordine_squadre]


def _chiave_asset(it):
    if it.tipo == "giocatore" and it.giocatore_id:
        return ("g", it.giocatore_id)
    if it.tipo == "pick" and it.pick_id:
        return ("p", it.pick_id)
    if it.tipo == "diritti" and it.giocatore_id:
        return ("d", it.giocatore_id)
    return None      # non risolto: l'errore è già sull'item


def _errori_destinazioni(squadre: list[SezioneGM]) -> list[str]:
    """Trade a 3-4: ogni asset ceduto deve comparire nel «riceve» di UNA sola altra squadra, e ogni asset ricevuto
    deve essere ceduto da qualcuno. Prima un asset senza «riceve» restava con destinatario '?' senza nessun errore."""
    errori = []
    ceduti = {}          # chiave → (squadra che cede, item)
    for sq in squadre:
        for it in sq.cede:
            k = _chiave_asset(it)
            if k:
                if k in ceduti:
                    errori.append(f"'{it.raw}': ceduto da più squadre")
                ceduti[k] = (sq, it)
    ricevuti = {}        # chiave → [squadre che lo ricevono]
    for sq in squadre:
        for it in sq.riceve:
            k = _chiave_asset(it)
            if not k:
                continue
            ricevuti.setdefault(k, []).append(sq)
            if k not in ceduti:
                errori.append(f"{sq.team_nome} riceve '{it.raw}', ma nessuna squadra lo cede")
            elif ceduti[k][0].team_id == sq.team_id:
                errori.append(f"{sq.team_nome}: '{it.raw}' è sia ceduto che ricevuto")
    for k, (sq, it) in ceduti.items():
        chi = ricevuti.get(k, [])
        if not chi:
            errori.append(f"{sq.team_nome} cede '{it.raw}', ma nessuna squadra lo riceve "
                          f"(aggiungilo nel 'riceve' giusto)")
        elif len(chi) > 1:
            errori.append(f"'{it.raw}' ricevuto da più squadre: " + ", ".join(s.team_nome for s in chi))
    return errori


def _controlla_detentori(squadre: list[SezioneGM], tutti_team: list) -> None:
    """Pick e diritti ceduti devono essere posseduti oggi da chi li cede (l'errore va sull'item)."""
    nomi = {t["id"]: t["nome"] for t in tutti_team}
    for sq in squadre:
        for item in sq.cede:
            if item.tipo == "pick" and item.pick_id:
                detentore_id = item.pick_proprietario_att
            elif item.tipo == "diritti" and item.diritti_detentore:
                detentore_id = item.diritti_detentore
            else:
                continue
            if detentore_id != sq.team_id:
                item.errori.append(f"'{item.raw}': detenuti da {nomi.get(detentore_id, detentore_id)}, non da {sq.team_nome}")


def parsa_trade(testo: str, stagione: str, tutti_team: list) -> tuple[list[SezioneGM], list[str]]:
    """
    Parsea il testo di una trade.
    Restituisce (sezioni, errori_globali). (v9.4.20: divisa in funzioni più piccole, stesso risultato.)
    """
    errori = []
    squadre = _leggi_sezioni(testo, stagione, tutti_team, errori)
    if len(squadre) == 2:                          # a 2 squadre senza «riceve»: dai «cede»
        if not squadre[0].riceve and not squadre[1].riceve:
            squadre[0].riceve = squadre[1].cede[:]
            squadre[1].riceve = squadre[0].cede[:]
    elif len(squadre) > 2:
        errori += _errori_destinazioni(squadre)
    _controlla_detentori(squadre, tutti_team)
    # Raccogli errori item: nelle trade a 2 squadre gli stessi item compaiono sia
    # in "cede" che in "riceve", quindi ogni item viene riportato una volta sola,
    # attribuito preferibilmente alla squadra che lo cede
    visti = set()
    for sq, item in ([(sq, i) for sq in squadre for i in sq.cede] +
                     [(sq, i) for sq in squadre for i in sq.riceve]):
        if id(item) in visti:
            continue
        visti.add(id(item))
        for e in item.errori:
            errori.append(f"[{sq.team_nome}] {e}")
    return squadre, errori


# ── creazione bozza da parse ──────────────────────────────────────────────────

def crea_trade_da_parse(squadre: list[SezioneGM], stagione: str, proposta_da: str) -> int:
    """
    Crea la bozza nel DB partendo dalle sezioni parsate.
    Restituisce il trade_id.
    """
    import database as _db

    n_squadre = len(squadre)
    trade_id = _db.crea_trade_bozza(proposta_da, n_squadre, stagione)

    for i, sq in enumerate(squadre):
        _db.aggiungi_squadra_trade(trade_id, sq.team_id, i + 1)

    # Determina i destinatari: usa le sezioni "riceve" per sapere team_id_a
    # Costruiamo mappa: (giocatore_id/pick_id/team_id_da) → team_id_a
    for sq in squadre:
        team_a_map: dict = {}
        # Per ogni altra squadra, guarda cosa riceve di questo team
        for altra in squadre:
            if altra.team_id == sq.team_id:
                continue
            for item in altra.riceve:
                # Se questo item corrisponde a qualcosa che sq cede
                if item.tipo == "giocatore" and item.giocatore_id:
                    team_a_map[("g", item.giocatore_id)] = altra.team_id
                elif item.tipo == "pick" and item.pick_id:
                    team_a_map[("p", item.pick_id)] = altra.team_id
                elif item.tipo == "diritti" and item.giocatore_id:
                    team_a_map[("d", item.giocatore_id)] = altra.team_id

        for item in sq.cede:
            if item.tipo == "giocatore" and item.giocatore_id:
                team_a = team_a_map.get(("g", item.giocatore_id), "?")
                _db.aggiungi_item_trade(trade_id, "giocatore", sq.team_id, team_a,
                                        giocatore_id=item.giocatore_id)
            elif item.tipo == "pick" and item.pick_id:
                team_a = team_a_map.get(("p", item.pick_id), "?")
                iid = _db.aggiungi_item_trade(trade_id, "pick", sq.team_id, team_a,
                                              pick_id=item.pick_id)
                if item.protezione:
                    _db.set_protezione_item(iid, item.protezione)
            elif item.tipo == "diritti" and item.giocatore_id:
                team_a = team_a_map.get(("d", item.giocatore_id), "?")
                _db.aggiungi_item_trade(trade_id, "diritti", sq.team_id, team_a,
                                        giocatore_id=item.giocatore_id)

    return trade_id


# ── formattazione output standard ────────────────────────────────────────────

def formatta_trade(squadre: list[SezioneGM]) -> str:
    """Produce il testo della trade nel formato standard della lega."""
    righe = []

    def _label(item: ParsedItem) -> str:
        if item.tipo == "giocatore":
            nome = item.nome_resolved or item.nome_raw
            return f"{nome} {item.importo}x{item.anni}"
        if item.tipo == "pick":
            rnd  = "1st" if item.round == 1 else "2nd"
            from shared import protezioni as P
            return f"{rnd} round pick {item.anno} by {item.by_raw}" + (f" {P.testo(item.protezione)}" if item.protezione else "")
        if item.tipo == "diritti":
            return f"Diritti di {item.nome_resolved or item.nome_raw}"
        return item.raw

    if len(squadre) == 2:
        # Formato compatto: solo sezioni "cede"
        for sq in squadre:
            righe.append(f"<b>{sq.team_nome} cede:</b>")
            for item in sq.cede:
                righe.append(f"  {_label(item)}")
            if not sq.cede:
                righe.append("  /")
            righe.append("")
    else:
        # Formato esteso: cede + riceve
        for sq in squadre:
            righe.append(f"<b>{sq.team_nome} cede:</b>")
            for item in sq.cede:
                righe.append(f"  {_label(item)}")
            if not sq.cede:
                righe.append("  /")
            righe.append("")
        for sq in squadre:
            righe.append(f"<b>{sq.team_nome} riceve:</b>")
            for item in sq.riceve:
                righe.append(f"  {_label(item)}")
            if not sq.riceve:
                righe.append("  /")
            righe.append("")

    return "\n".join(righe).strip()
