"""
Higher or lower (v8.0.0, Luca 04-06/12; mockup approvato il 06/12): il bot mostra due giocatori, il primo col suo
valore e il secondo coperto; si indovina se il secondo ha il valore più alto o più basso. Se è giusto il secondo
diventa il primo della domanda dopo e la serie va avanti; al primo errore la partita finisce. A pari valore vanno
bene tutte e due le risposte. Il record è per modalità.

Modalità:
- attuale: la fantamedia della stagione in corso (tabellini ESPN, come /player e /giocatori), tra chi è in
  anagrafica (firmati, diritti, FA) e ha giocato almeno `hol.attuale.soglia_partite` delle partite della sua squadra;
- picco e media (la «storica»): il picco in carriera (la stagione migliore tra quelle con almeno
  `hol.storica.soglia_partite` delle partite di quella stagione) e la media in carriera (pesata sulle partite), da
  Basketball-Reference (dal 1979-80, la stagione in corso compresa), tra i giocatori di ieri e di oggi con almeno
  `hol.storica.min_stagioni` stagioni nella top N per fantamedia dell'anno, N secondo `hol.storica.fasce`;
- prime (v8.10.0, Luca 09/12): la media migliore su `hol.prime.stagioni` (6) stagioni consecutive della carriera,
  pesata sulle partite, tra quelli della storica con almeno `hol.prime.min_carriera` (10) stagioni;
- anno (v8.10.0): la fantamedia di una stagione scelta da chi gioca (modo «anno:2016» = 2015-16), tra i primi
  `hol.anno.top` dell'anno con almeno `hol.storica.soglia_partite` delle partite. Il record è per stagione (modo
  «anno:2016»); la classifica di /giochi ha il migliore di ognuno con la sua stagione, /classifica_hol_anno quella di
  una stagione.
Le partite di una stagione sono quelle di chi ne ha giocate di più quell'anno (le partite di una squadra).

Ogni partita ha un seme: la sequenza dei giocatori viene da lì (random.Random(seme:passo)).

1 contro 1 (v8.1.0, sfide.py): le funzioni sfida_* danno a sfide.py lo stato del gioco (i due giocatori in campo e i
già visti), dicono se una risposta è giusta, passano al round dopo con la stessa sequenza del seme e fanno la card.
"""
import datetime
import json
import logging
import os
import random
import secrets
from collections import Counter

import config
import db
import impostazioni as IMP
from shared import lettura as L
from shared.numeri import testo as tp

logger = logging.getLogger(__name__)

GIOCO = "hol"
SFIDA = True                     # ha il 1 contro 1 (sfide.py)
NOME = "Higher or lower"
EMOJI = "↕️"
DESCRIZIONE = ("Due giocatori: il primo col suo valore, il secondo coperto. Ha il valore più alto o più basso? "
               "Se indovini il secondo diventa il primo e la serie va avanti; al primo errore finisce.")
MODI = {"attuale": "Attuale · fantamedia di quest'anno", "picco": "Storica · picco in carriera",
        "media": "Storica · media in carriera", "prime": "Storica · prime", "anno": "Storica · media di un anno"}
FEMMINILE = {"attuale": True, "picco": False, "media": True, "prime": False, "anno": True}   # «più alta» / «più alto»


def base(modo: str) -> str:
    """La modalità senza la stagione: «anno:2016» → «anno»."""
    return (modo or "").split(":")[0]


def femminile(modo: str) -> bool:
    return FEMMINILE.get(base(modo), True)


def stagione_di(modo: str) -> int | None:
    """«anno:2016» → 2016 (Basketball-Reference: 2016 = 2015-16), se no None."""
    p = (modo or "").split(":")
    return int(p[1]) if base(modo) == "anno" and len(p) == 2 and p[1].isdigit() else None


def nome_stagione(s: int) -> str:
    return f"{int(s) - 1}-{str(int(s))[-2:]}"


def leggi_stagione(t: str) -> int | None:
    """«2015-16», «2015/16», «2016», «15-16» → 2016 (l'anno in cui finisce), se no None."""
    import re
    t = (t or "").strip()
    m = re.fullmatch(r"(\d{2}|\d{4})\s*[-/]\s*(\d{2}|\d{4})", t)
    if m:
        fine = int(m[2])
        inizio = int(m[1])
        inizio = inizio if inizio > 99 else (1900 + inizio if inizio >= 50 else 2000 + inizio)
        return inizio + 1 if (fine % 100) == ((inizio + 1) % 100) else None
    if re.fullmatch(r"\d{4}", t):
        return int(t)
    return None


def valido(modo: str) -> bool:
    """Si può giocare: le modalità di MODI, ma «anno» solo con la stagione («anno:2016») e se c'è."""
    if base(modo) not in MODI:
        return False
    if base(modo) == "anno":
        return stagione_di(modo) in stagioni_anno()
    return ":" not in modo
def visti_max() -> int:
    """Quanti giocatori già usciti non tornano nella stessa partita (impostazione hol.visti)."""
    return int(IMP.get("hol.visti"))
TPL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hol.typ")

_CACHE: dict = {}


def svuota() -> None:
    _CACHE.clear()
    _VERSIONE.update(quando=0.0, v=None)


# v8.8.0 (Luca, 08/12): la cache dei giocatori legata ai tabellini, non al giorno. Prima la chiave era la data del
# container (UTC: cambiava all'1 italiana) e i tabellini della notte arrivano alle 8:30 (loucabot, sync_nba): chi
# giocava tra l'1 e le 8:30 caricava i giocatori senza l'ultima notte, e restavano così tutto il giorno.
_VERSIONE = {"quando": 0.0, "v": None}
CONTROLLO_TABELLINI = 300          # ogni quanti secondi si guarda se sono arrivati tabellini nuovi


def versione_tabellini() -> str:
    """Quando sono stati scaricati gli ultimi tabellini (nba_partite.tabellino), guardato al più ogni 5 minuti; se non
    si legge, il giorno italiano."""
    import time
    ora = time.monotonic()
    if _VERSIONE["v"] is None or ora - _VERSIONE["quando"] >= CONTROLLO_TABELLINI:
        try:
            r = db.q("SELECT MAX(tabellino) AS t FROM nba_partite", one=True)
            v = str(r["t"]) if r and r["t"] else None
        except Exception:
            v = None
        if v is None:
            from zoneinfo import ZoneInfo
            v = datetime.datetime.now(ZoneInfo("Europe/Rome")).date().isoformat()
        _VERSIONE.update(quando=ora, v=v)
    return _VERSIONE["v"]


IMP.alla_modifica(svuota)


class Errore(Exception):
    pass


def etichetta(modo: str) -> str:
    if modo == "attuale":
        s = int(config.stagione())
        return f"Attuale · fantamedia {s}-{str(s + 1)[-2:]}"
    if base(modo) == "prime":
        return f"Storica · prime ({int(IMP.get('hol.prime.stagioni'))} stagioni)"
    if stagione_di(modo):
        return f"Storica · media di un anno · {nome_stagione(stagione_di(modo))}"
    return MODI.get(base(modo), modo)


# ── i giocatori in gioco ───────────────────────────────────────────────────────

def giocatori(modo: str) -> dict[str, dict]:
    """{chiave: giocatore} della modalità. Attuale: ricalcolati quando arrivano tabellini nuovi (v8.8.0); storiche:
    una volta per stagione (la stagione in corso non c'entra, quindi non cambiano). E quando il dev cambia le soglie."""
    k = (modo, versione_tabellini() if modo == "attuale" else config.stagione())
    if k not in _CACHE:
        for vecchia in [x for x in _CACHE if x[0] == modo]:
            del _CACHE[vecchia]
        _CACHE[k] = (_attuale() if modo == "attuale" else _anno(stagione_di(modo)) if stagione_di(modo)
                     else {} if base(modo) == "anno" else _storica(modo))
    return _CACHE[k]


def _bref() -> dict:
    """stagioni_bref() una volta per stagione (per le modalità storiche, che la rileggono tutte)."""
    k = ("_bref", config.stagione())
    if k not in _CACHE:
        for vecchia in [x for x in _CACHE if x[0] == "_bref"]:
            del _CACHE[vecchia]
        _CACHE[k] = stagioni_bref()
    return _CACHE[k]


def _partite_stagione(st: dict) -> dict[int, int]:
    maxg: dict[int, int] = {}
    for (s, _n), x in st.items():
        maxg[s] = max(maxg.get(s, 0), x["g"])
    return maxg


def _pool_anno(st: dict, s: int) -> list[tuple[str, dict]]:
    """I primi hol.anno.top della stagione s per fantamedia, con almeno hol.storica.soglia_partite delle partite."""
    soglia = float(IMP.get("hol.storica.soglia_partite"))
    maxg = _partite_stagione(st).get(s, 0)
    righe = [(n, x) for (ss, n), x in st.items() if ss == s and maxg and x["g"] >= soglia * maxg]
    righe.sort(key=lambda t: (-t[1]["fm"], t[0]))
    return righe[:int(IMP.get("hol.anno.top"))]


def stagioni_anno() -> list[int]:
    """Le stagioni che si possono scegliere: con almeno hol.anno.min_giocatori giocatori."""
    k = ("_stagioni_anno", config.stagione())
    if k not in _CACHE:
        for vecchia in [x for x in _CACHE if x[0] == "_stagioni_anno"]:
            del _CACHE[vecchia]
        st = _bref()
        minimo = int(IMP.get("hol.anno.min_giocatori"))
        _CACHE[k] = sorted(s for s in {s for s, _n in st} if len(_pool_anno(st, s)) >= minimo)
    return _CACHE[k]


def _anno(s: int) -> dict[str, dict]:
    st = _bref()
    anag = {r["n"]: r for r in db.q("""SELECT lower(nome_bref) AS n, nome_common, espn_id FROM giocatori
                                       WHERE nome_bref IS NOT NULL""", many=True) or []}
    out = {}
    lbl = nome_stagione(s)
    for n, x in _pool_anno(st, s):
        a = anag.get(n) or {}
        nome = a.get("nome_common") or x["nome"]
        out[n] = {"k": n, "nome": nome, "iniziali": _iniziali(nome), "foto": _foto(a.get("espn_id")),
                  "sotto": " · ".join(t for t in (x["team"], lbl) if t), "v": x["fm"], "valore": _num(x["fm"]),
                  "dettaglio": f"{x['g']} partite", "coperto": lbl}
    return out


def _iniziali(nome: str) -> str:
    return "".join(p[0] for p in nome.split()[:2]).upper()


def _foto(atleta: str | None) -> str | None:
    f = L.foto(atleta) if atleta else None
    return os.path.abspath(f) if f else None


def _num(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def partite_squadre(stagione: str) -> Counter:
    """Le partite finite di ogni squadra NBA nella stagione (regular season e play-in)."""
    c = Counter()
    for p in db.q("""SELECT casa, trasferta FROM nba_partite WHERE stagione = %s AND tipo = ANY(%s)
                     AND stato = 'STATUS_FINAL'""", (stagione, [2, 5]), many=True) or []:
        c[p["casa"]] += 1
        c[p["trasferta"]] += 1
    return c


def _attuale() -> dict[str, dict]:
    from shared import elenco_giocatori as EG
    s = int(config.stagione())
    soglia = float(IMP.get("hol.attuale.soglia_partite"))
    gs = partite_squadre(str(s))
    out = {}
    for x in EG.dati(s, s):
        if x["fonte"] != "espn" or x["media"] is None or not x["atleta"] or not x["nba"]:
            continue
        tot = gs.get(x["nba"], 0)
        if not tot or x["g"] < soglia * tot:
            continue
        tid = (x["contratto"] or {}).get("team_id")
        fanta = L.nome(tid) if tid else f"diritti {L.nome(x['diritti'])}" if x["diritti"] else "free agent"
        pos = ",".join(x["pos"])
        out[x["atleta"]] = {"k": x["atleta"], "nome": x["nome"], "iniziali": _iniziali(x["nome"]), "foto": _foto(x["atleta"]),
                            "sotto": " · ".join(p for p in (x["nba"], pos, fanta) if p), "v": float(x["media"]),
                            "valore": tp(x["media"]), "dettaglio": f"{x['g']} partite", "coperto": f"{x['g']} partite"}
    return out


def _fascia(stagione: int, fasce: list) -> int:
    for fino, top in fasce:
        if stagione <= fino:
            return top
    return fasce[-1][1]


def stagioni_bref() -> dict[tuple[int, str], dict]:
    """{(stagione, nome in minuscolo): {g, fm, team, nome}}: per ogni giocatore e stagione l'ultima istantanea, la
    riga dei totali (TOT, 2TM…) se ha cambiato squadra, se no quella con più partite (come rendimento.stagioni_bref)."""
    righe = db.q("""SELECT DISTINCT ON (stagione, lower(nome_bref), team) stagione, nome_bref, team, g, fantamedia
                    FROM bref_stats WHERE fantamedia IS NOT NULL
                    ORDER BY stagione, lower(nome_bref), team, timestamp DESC, id DESC""", many=True) or []
    corrente = int(config.stagione()) + 1                # Basketball-Reference: 2027 = 2026-27
    per: dict = {}
    for r in righe:
        if int(r["stagione"]) >= corrente:              # v8.3.0 (Luca, 06/12): la storica senza la stagione in corso
            continue
        per.setdefault((int(r["stagione"]), r["nome_bref"].lower()), []).append(r)
    out = {}
    for k, rr in per.items():
        tot = [r for r in rr if (r["team"] or "").upper() == "TOT" or (r["team"] or "").upper().endswith("TM")]
        base = tot[0] if tot else max(rr, key=lambda r: r["g"] or 0)
        squadre = [r["team"] for r in rr if r not in tot and r["team"]]
        out[k] = {"g": int(base["g"] or 0), "fm": float(base["fantamedia"]), "nome": base["nome_bref"],
                  "team": "·".join(squadre[:2]) if tot and squadre else (base["team"] or "")}
    return out


def ammessi_storica(st: dict) -> tuple[set[str], dict[int, int]]:
    """(chi entra nella storica, partite di ogni stagione): almeno min_stagioni stagioni nella top N dell'anno, tra
    le stagioni con abbastanza partite."""
    soglia = float(IMP.get("hol.storica.soglia_partite"))
    fasce = IMP.get("hol.storica.fasce")
    minimo = int(IMP.get("hol.storica.min_stagioni"))
    maxg: dict[int, int] = {}
    for (s, _n), x in st.items():
        maxg[s] = max(maxg.get(s, 0), x["g"])
    per_stagione: dict[int, list] = {}
    for (s, n), x in st.items():
        if maxg[s] and x["g"] >= soglia * maxg[s]:
            per_stagione.setdefault(s, []).append((x["fm"], n))
    conta = Counter()
    for s, v in per_stagione.items():
        for _fm, n in sorted(v, reverse=True)[:_fascia(s, fasce)]:
            conta[n] += 1
    return {n for n, c in conta.items() if c >= minimo}, maxg


def _storica(modo: str) -> dict[str, dict]:
    st = _bref()
    ammessi, maxg = ammessi_storica(st)
    soglia = float(IMP.get("hol.storica.soglia_partite"))
    anag = {r["n"]: r for r in db.q("""SELECT lower(nome_bref) AS n, nome_common, espn_id FROM giocatori
                                       WHERE nome_bref IS NOT NULL""", many=True) or []}
    carriere: dict[str, list] = {}
    for (s, n), x in st.items():
        if n in ammessi:
            carriere.setdefault(n, []).append((s, x))
    out = {}
    for n, cc in carriere.items():
        cc.sort()
        a = anag.get(n) or {}
        nome = a.get("nome_common") or cc[-1][1]["nome"]
        primo, ultimo = cc[0][0], cc[-1][0]
        arco = f"{primo - 1}-{ultimo}"                   # stagioni finite: fino all'ultima giocata
        sch = {"k": n, "nome": nome, "iniziali": _iniziali(nome), "foto": _foto(a.get("espn_id")), "sotto": arco}
        if modo == "prime":                            # v8.10.0: le N stagioni consecutive migliori, pesate sulle partite
            lung, minimo = int(IMP.get("hol.prime.stagioni")), int(IMP.get("hol.prime.min_carriera"))
            if len(cc) < max(minimo, lung):
                continue
            migliore = None
            for i in range(len(cc) - lung + 1):
                blocco = cc[i:i + lung]
                g = sum(x["g"] for _s, x in blocco)
                if not g:
                    continue
                fm = sum(x["fm"] * x["g"] for _s, x in blocco) / g
                if migliore is None or fm > migliore[0]:
                    migliore = (fm, blocco[0][0], blocco[-1][0], g)
            if not migliore:
                continue
            fm, da, a_, g = migliore
            out[n] = {**sch, "v": fm, "valore": _num(fm), "coperto": f"il suo prime di {lung} stagioni",
                      "dettaglio": f"Prime {nome_stagione(da)} → {nome_stagione(a_)} · " + f"{g:,}".replace(",", ".") + " partite"}
        elif modo == "picco":
            valide = [(x["fm"], s, x) for s, x in cc if maxg.get(s) and x["g"] >= soglia * maxg[s]]
            if not valide:
                continue
            fm, s, x = max(valide, key=lambda t: (t[0], -t[1]))
            out[n] = {**sch, "v": fm, "valore": _num(fm), "coperto": "la sua stagione migliore",
                      "dettaglio": f"{s - 1}-{str(s)[-2:]} · {x['team']} · {x['g']} partite"}
        else:
            g = sum(x["g"] for _s, x in cc)
            if not g:
                continue
            fm = sum(x["fm"] * x["g"] for _s, x in cc) / g
            out[n] = {**sch, "v": fm, "valore": _num(fm), "coperto": f"{len(cc)} stagioni",
                      "dettaglio": f"{g:,}".replace(",", ".") + f" partite in {len(cc)} {'stagione' if len(cc) == 1 else 'stagioni'}"}
    return out


# ── la partita ─────────────────────────────────────────────────────────────────

def _scegli(chiavi: list[str], rng: random.Random, escludi: list[str]) -> str:
    via = set(escludi)
    cand = [k for k in chiavi if k not in via] or [k for k in chiavi if k not in set(escludi[-1:])]
    return rng.choice(cand)


def record(uid: int, modo: str) -> int:
    if modo == "anno":                                  # v8.10.0: il migliore su tutte le stagioni
        r = db.q("""SELECT MAX(record) AS record FROM giochi_record WHERE uid = %s AND gioco = %s AND modo LIKE 'anno:%%'""",
                 (uid, GIOCO), one=True)
        return int(r["record"]) if r and r["record"] else 0
    r = db.q("SELECT record FROM giochi_record WHERE uid = %s AND gioco = %s AND modo = %s", (uid, GIOCO, modo), one=True)
    return int(r["record"]) if r else 0


def _segna_record(uid: int, team_id: str | None, modo: str, serie: int) -> int:
    r = db.q("""INSERT INTO giochi_record (uid, gioco, modo, team_id, record) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (uid, gioco, modo) DO UPDATE SET
                  quando = CASE WHEN EXCLUDED.record > giochi_record.record THEN NOW() ELSE giochi_record.quando END,
                  record = GREATEST(giochi_record.record, EXCLUDED.record), team_id = EXCLUDED.team_id
                RETURNING record""", (uid, GIOCO, modo, team_id, serie), one=True)
    return int(r["record"])


segna_record = _segna_record                  # per sfide.py


def record_testo(uid: int, modo: str) -> str:
    """Il record per la scheda: con la stagione per «anno» (v8.10.0)."""
    if modo == "anno":
        r = db.q("""SELECT record, split_part(modo, ':', 2)::int AS s FROM giochi_record WHERE uid = %s AND gioco = %s
                    AND modo LIKE 'anno:%%' AND record > 0 ORDER BY record DESC, quando ASC LIMIT 1""", (uid, GIOCO), one=True)
        return f"{r['record']} ({nome_stagione(r['s'])})" if r else "0"
    return str(record(uid, modo))


def occupato(chat_id: int | None, uid: int | None = None) -> str | None:
    """Nel gruppo una partita alla volta, di qualsiasi gioco (gruppo.py; v8.3.8 per Higher or lower, v8.3.9 per tutti)."""
    import gruppo
    return gruppo.occupato(chat_id, uid)


def nuova(uid: int, team_id: str | None, modo: str, chat_id: int | None, seme: str | None = None) -> dict:
    """Una partita nuova (quella aperta di prima si chiude: una per GM; nel gruppo una alla volta). → la riga."""
    if not valido(modo):
        raise Errore("Modalità sconosciuta." if base(modo) != "anno" else "Stagione non disponibile: scegline un'altra.")
    chi_c = occupato(chat_id, uid)
    if chi_c:
        import gruppo
        raise Errore(gruppo.messaggio(chi_c))
    chiavi = sorted(giocatori(modo))
    if len(chiavi) < 2:
        raise Errore("Non ci sono abbastanza giocatori per questa modalità.")
    db.q("UPDATE giochi_partite SET stato = 'abbandonata', finita = NOW() WHERE uid = %s AND stato IN ('aperta', 'in_pausa')", (uid,))
    seme = seme or secrets.token_hex(4)
    rng = random.Random(f"{seme}:0")
    a = rng.choice(chiavi)
    b = _scegli(chiavi, rng, [a])
    return db.q("""INSERT INTO giochi_partite (gioco, modo, uid, team_id, chat_id, seme, a, b, visti)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
                (GIOCO, modo, uid, team_id, chat_id, seme, a, b, json.dumps([a])), one=True)


def partita(pid: int) -> dict | None:
    return db.q("SELECT * FROM giochi_partite WHERE id = %s", (pid,), one=True)


def segna_messaggio(pid: int, chat_id: int, message_id: int) -> None:
    db.q("UPDATE giochi_partite SET chat_id = %s, message_id = %s WHERE id = %s", (chat_id, message_id, pid))


def _controlla(p: dict | None, uid: int, fase: str) -> None:
    if not p:
        raise Errore("Partita non trovata.")
    if int(p["uid"]) != int(uid):
        raise Errore(f"È la partita di {chi(p)}. Per giocare la tua: /giochi")
    if p["stato"] != "aperta" or p["fase"] != fase:
        raise Errore("Questa partita è già andata avanti o è chiusa.")


# v8.5.0 (Luca, 07/12: «evitare che si blocchi tutto il gruppo per uno che non può temporaneamente»): nel gruppo la
# partita si mette in pausa (stato in_pausa): non blocca il gruppo (gruppo.occupato guarda solo le aperte) e non si
# chiude dopo hol.gruppo_inattiva; si riprende solo a gruppo libero, entro hol.pausa_max secondi.

def metti_in_pausa(pid: int, uid: int) -> dict:
    p = partita(pid)
    _controlla(p, uid, "domanda")
    q = db.q("""UPDATE giochi_partite SET stato = 'in_pausa', aggiornata = NOW()
                WHERE id = %s AND stato = 'aperta' AND fase = 'domanda' RETURNING *""", (pid,), one=True)
    if not q:
        raise Errore("Questa partita è già andata avanti o è chiusa.")
    import mosse
    mosse.segna(GIOCO, q["modo"], "partita", pid, uid, q["team_id"], esito="pausa")
    return q


def togli_pausa(pid: int, uid: int) -> tuple[dict, bool]:
    """→ (la partita, scaduta): scaduta = la pausa è durata più di hol.pausa_max e la partita si è chiusa."""
    p = partita(pid)
    if not p:
        raise Errore("Partita non trovata.")
    if int(p["uid"]) != int(uid):
        raise Errore(f"È la partita di {chi(p)}. Per giocare la tua: /giochi")
    if p["stato"] != "in_pausa":
        raise Errore("Questa partita non è in pausa (è ripresa o chiusa).")
    q = db.q("""UPDATE giochi_partite SET stato = 'abbandonata', finita = NOW()
                WHERE id = %s AND stato = 'in_pausa' AND aggiornata < NOW() - make_interval(secs => %s) RETURNING *""",
             (pid, float(IMP.get("hol.pausa_max"))), one=True)
    if q:
        import mosse
        mosse.segna(GIOCO, q["modo"], "partita", pid, uid, q["team_id"], esito="pausa scaduta")
        return q, True
    import gruppo
    chi_c = gruppo.occupato(p["chat_id"])            # anche una partita sua di un altro gioco
    if chi_c:
        raise Errore(f"Nel gruppo c'è una partita di {chi_c}: riprendi quando è finita.")
    q = db.q("""UPDATE giochi_partite SET stato = 'aperta', aggiornata = NOW() WHERE id = %s AND stato = 'in_pausa'
                RETURNING *""", (pid,), one=True)
    if not q:
        raise Errore("Questa partita non è in pausa (è ripresa o chiusa).")
    import mosse
    mosse.segna(GIOCO, q["modo"], "partita", pid, uid, q["team_id"], esito="ripresa")
    return q, False


class Indietro(Errore):
    """Il bottone è di una domanda che non c'è più (la card è rimasta indietro: errore di rete, v8.8.6)."""


def rispondi(pid: int, uid: int, verso: str, passo: int | None = None) -> dict:
    """verso «su» (più alto) o «giu»; passo: la domanda del bottone (v8.8.6: i bottoni vecchi non rispondono alla
    domanda dopo, che chi gioca non ha visto). → {"p", "giusto", "pari", "record"}."""
    p = partita(pid)
    _controlla(p, uid, "domanda")
    if passo is not None and int(p["passo"]) != int(passo):
        raise Indietro("La card era rimasta indietro.")
    pool = giocatori(p["modo"])
    A, B = pool.get(p["a"]), pool.get(p["b"])
    if not A or not B:                                     # i giocatori del giorno sono cambiati
        db.q("UPDATE giochi_partite SET stato = 'finita', fase = 'fine', finita = NOW() WHERE id = %s", (pid,))
        raise Errore("I giocatori in gioco sono cambiati (nuovo giorno o soglie nuove): ricomincia da /giochi.")
    giusto = (verso == "su" and B["v"] >= A["v"]) or (verso == "giu" and B["v"] <= A["v"])
    if giusto:
        q = db.q("""UPDATE giochi_partite SET serie = serie + 1, fase = 'avanti', aggiornata = NOW()
                    WHERE id = %s AND fase = 'domanda' AND stato = 'aperta' AND passo = %s RETURNING *""",
                 (pid, p["passo"]), one=True)
    else:
        q = db.q("""UPDATE giochi_partite SET fase = 'fine', stato = 'finita', finita = NOW(), aggiornata = NOW()
                    WHERE id = %s AND fase = 'domanda' AND stato = 'aperta' AND passo = %s RETURNING *""",
                 (pid, p["passo"]), one=True)
    if not q:
        raise Errore("Hai già risposto a questa domanda.")
    import mosse
    mosse.segna(GIOCO, q["modo"], "partita", pid, uid, q["team_id"], indizio=int(p["passo"]) + 1, bersaglio=p["b"],
                risposta=verso, giusto=giusto, dettaglio={"a": p["a"], "na": A["nome"], "va": A["v"], "nb": B["nome"], "vb": B["v"]})
    rec = _segna_record(uid, q["team_id"], q["modo"], q["serie"]) if q["serie"] else record(uid, q["modo"])
    pari = B["v"] == A["v"]
    if giusto:                                  # v8.4.0 (Luca, 07/12): niente «Avanti», subito la domanda dopo
        alto, basso = ("più alta", "più bassa") if femminile(p["modo"]) else ("più alto", "più basso")
        prima = (f"✅ PARI · {B['nome']} aveva lo stesso valore, {B['valore']}" if pari else
                 f"✅ GIUSTO · {B['nome']} era {B['valore']} · {alto if B['v'] > A['v'] else basso}")
        q = _passa(pid)
        return {"p": q, "giusto": True, "pari": pari, "record": rec, "prima": prima}
    return {"p": q, "giusto": giusto, "pari": pari, "record": rec}


def avanti(pid: int, uid: int) -> dict:
    """Il vecchio «➡️ Avanti» (le card mandate prima della v8.4.0): ora la risposta giusta passa da sola alla domanda
    dopo, quindi qui di solito la partita è già andata avanti."""
    p = partita(pid)
    _controlla(p, uid, "avanti")
    return _passa(pid)


def _passa(pid: int) -> dict:
    """Dopo una risposta giusta: il secondo diventa il primo, uno nuovo coperto."""
    p = partita(pid)
    chiavi = sorted(giocatori(p["modo"]))
    visti = (list(p["visti"] or []) + [p["b"]])[-visti_max():] if visti_max() else []
    rng = random.Random(f"{p['seme']}:{p['passo'] + 1}")
    b = _scegli(chiavi, rng, visti + [p["b"]])
    q = db.q("""UPDATE giochi_partite SET a = %s, b = %s, passo = passo + 1, visti = %s, fase = 'domanda', aggiornata = NOW()
                WHERE id = %s AND fase = 'avanti' AND stato = 'aperta' RETURNING *""",
             (p["b"], b, json.dumps(visti), pid), one=True)
    if not q:
        raise Errore("Questa partita è già andata avanti.")
    return q


# ── 1 contro 1 (sfide.py) ──────────────────────────────────────────────────────

def sfida_inizio(modo: str, seme: str) -> dict:
    """Lo stato del primo round: gli stessi due giocatori che darebbe nuova() con lo stesso seme."""
    chiavi = sorted(giocatori(modo))
    if len(chiavi) < 2:
        raise Errore("Non ci sono abbastanza giocatori per questa modalità.")
    rng = random.Random(f"{seme}:0")
    a = rng.choice(chiavi)
    return {"a": a, "b": _scegli(chiavi, rng, [a]), "visti": [a]}


def _coppia(modo: str, st: dict) -> tuple[dict, dict]:
    pool = giocatori(modo)
    A, B = pool.get(st["a"]), pool.get(st["b"])
    if not A or not B:
        raise Errore("I giocatori in gioco sono cambiati (nuovo giorno o soglie nuove): sfida annullata.")
    return A, B


def sfida_giusto(modo: str, st: dict, verso: str | None) -> tuple[bool, bool]:
    """(giusto, pari) per una risposta «su»/«giu»; None (tempo scaduto) è sbagliata, anche a pari valore."""
    A, B = _coppia(modo, st)
    pari = B["v"] == A["v"]
    return (verso == "su" and B["v"] >= A["v"]) or (verso == "giu" and B["v"] <= A["v"]), pari


def sfida_avanti(modo: str, st: dict, seme: str, passo: int) -> dict:
    """Il round dopo (passo = quello appena giocato, da 0): come avanti() della partita da solo."""
    chiavi = sorted(giocatori(modo))
    visti = (list(st.get("visti") or []) + [st["b"]])[-visti_max():] if visti_max() else []
    rng = random.Random(f"{seme}:{passo + 1}")
    return {"a": st["b"], "b": _scegli(chiavi, rng, visti + [st["b"]]), "visti": visti}


def sfida_risposta(modo: str, verso: str | None) -> str:
    if verso is None:
        return "tempo scaduto"
    alto, basso = ("più alta", "più bassa") if femminile(modo) else ("più alto", "più basso")
    return alto if verso == "su" else basso


def sfida_carta(modo: str, st: dict, sfida: dict, nomi: tuple[str, str], rivelata: bool) -> dict:
    """I dati della card della sfida. `sfida` per hol.typ: round, giocatori (nome, stato, testo), verdetto."""
    A, B = _coppia(modo, st)
    d = {"gioco": NOME, "modo": f"{etichetta(modo)} · {nomi[0]} contro {nomi[1]}", "serie": 0, "record": 0,
         "a": _scheda(A), "b": _scheda(B), "fonte": fonte(modo), "sfida": sfida}
    if not rivelata:
        d["domanda"] = domanda(modo, B["nome"])
        return d
    alto, basso = ("più alta", "più bassa") if femminile(modo) else ("più alto", "più basso")
    if B["v"] == A["v"]:
        d.update(esito="giusto", risposta=f"Pari: {B['valore']} tutti e due")
    else:
        d.update(esito="giusto", risposta=f"Era {alto if B['v'] > A['v'] else basso}")
    return d


# ── la card ────────────────────────────────────────────────────────────────────

def fonte(modo: str) -> str:
    if modo == "attuale":
        pc = round(float(IMP.get("hol.attuale.soglia_partite")) * 100)
        return (f"Fantamedia della stagione dai tabellini ESPN (regular season e play-in) · solo chi ha "
                f"giocato almeno il {pc}% delle partite della sua squadra")
    pc = round(float(IMP.get("hol.storica.soglia_partite")) * 100)
    m = IMP.get("hol.storica.min_stagioni")
    s = int(config.stagione())
    if stagione_di(modo):                                # v8.10.0
        return (f"Basketball-Reference, stagione {nome_stagione(stagione_di(modo))} · i primi {IMP.get('hol.anno.top')} "
                f"dell'anno per fantamedia, con almeno il {pc}% delle partite · fantamedia della stagione")
    if base(modo) == "prime":
        return (f"Basketball-Reference dal 1979-80 al {s - 1}-{str(s)[-2:]}, senza la stagione in corso · giocatori con "
                f"almeno {IMP.get('hol.prime.min_carriera')} stagioni in carriera · prime: la media migliore su "
                f"{IMP.get('hol.prime.stagioni')} stagioni consecutive, pesata sulle partite")
    testo = (f"Basketball-Reference dal 1979-80 al {s - 1}-{str(s)[-2:]}, senza la stagione in corso · giocatori con almeno "
             f"{m} stagioni tra i migliori dell'anno")
    if modo == "picco":
        return testo + f" · picco: la stagione migliore con almeno il {pc}% delle partite"
    return testo + " · media in carriera pesata sulle partite"


def domanda(modo: str, nome_b: str) -> str:
    if modo == "attuale":
        return f"{nome_b} ha la fantamedia più alta o più bassa?"
    if modo == "picco":
        return f"Il picco di {nome_b} è più alto o più basso?"
    if base(modo) == "prime":
        return f"Il prime di {nome_b} è più alto o più basso?"
    if stagione_di(modo):
        return f"{nome_b} ha la fantamedia {nome_stagione(stagione_di(modo))} più alta o più bassa?"
    return f"{nome_b} ha la media in carriera più alta o più bassa?"


def bottoni_risposta(modo: str) -> tuple[str, str]:
    return ("⬆️ Più alta", "⬇️ Più bassa") if femminile(modo) else ("⬆️ Più alto", "⬇️ Più basso")


def _scheda(x: dict) -> dict:
    return {"nome": x["nome"], "iniziali": x["iniziali"], "foto": x["foto"], "sotto": x["sotto"], "valore": x["valore"],
            "dettaglio": x["dettaglio"], "dettaglio_coperto": x["coperto"]}


def chi(p: dict) -> str:
    """Chi sta giocando (v8.1.2: nel gruppo si deve vedere di chi è la partita): la squadra, o «Dev»."""
    import persone                                  # v8.9.0: «Squadra (Nome)» se la squadra ha più GM
    return persone.nome(p.get("uid"), p.get("team_id")) if p.get("team_id") else ("Dev" if config.is_dev(p["uid"]) else "?")


def didascalia(p: dict, esito: dict | None = None) -> str:
    if p["stato"] == "in_pausa":
        ore = float(IMP.get("hol.pausa_max")) / 3600
        return (f"⏸️ {chi(p)} · in pausa · serie {p['serie']} · il gruppo è libero. Riprendi quando nel gruppo non gioca "
                f"nessuno (entro {ore:g} {'ora' if ore == 1 else 'ore'})")
    if p["stato"] == "abbandonata":
        import codici
        return f"🎮 {chi(p)} · partita chiusa · serie {p['serie']} · partita {codici.di_partita(p)}"
    if esito and not esito["giusto"]:
        import codici
        return f"🎮 {chi(p)} · serie finita a {p['serie']} · partita {codici.di_partita(p)}"   # v8.6.0: l'ID
    return f"🎮 Gioca {chi(p)} · serie {p['serie']}"


def carta(p: dict, esito: dict | None = None) -> dict:
    """I dati della card: la domanda (esito None) o la risposta (l'esito di rispondi)."""
    pool = giocatori(p["modo"])
    A, B = pool.get(p["a"]), pool.get(p["b"])
    if not A or not B:
        raise Errore("I giocatori in gioco sono cambiati: ricomincia da /giochi.")
    rec = esito["record"] if esito else max(record(p["uid"], p["modo"]), p["serie"])
    d = {"gioco": NOME, "modo": etichetta(p["modo"]), "serie": p["serie"], "record": rec, "chi": chi(p),
         "a": _scheda(A), "b": _scheda(B), "fonte": fonte(p["modo"])}
    if not esito or esito.get("prima"):        # la domanda (dopo una risposta giusta con la fascia verde, v8.4.0)
        d["domanda"] = domanda(p["modo"], B["nome"])
        if esito:
            d["prima"] = esito["prima"]
        return d
    alto, basso = ("più alta", "più bassa") if femminile(p["modo"]) else ("più alto", "più basso")
    verso = alto if B["v"] > A["v"] else basso
    if esito["pari"]:
        d.update(esito="giusto", risposta=f"Pari: {B['valore']} tutti e due · serie {p['serie']}")
    elif esito["giusto"]:
        d.update(esito="giusto", risposta=f"Giusto, {verso} · serie {p['serie']}")
    else:
        d.update(esito="sbagliato", risposta=f"Sbagliato, era {verso} · serie finita a {p['serie']} (record {rec})")
    return d


def immagine(d: dict) -> bytes:
    import typst
    fonts = [x for x in ("/usr/share/fonts",) if os.path.isdir(x)]
    return typst.compile(TPL, root="/", format="png", ppi=160, font_paths=fonts,
                         sys_inputs={"dati": json.dumps(d, ensure_ascii=False)})


def classifica(modo: str, quanti: int = 10) -> list[dict]:
    """La classifica della modalità. «anno» (v8.10.0): il record migliore di ognuno su tutte le stagioni, con la sua
    stagione (`stagione`; due uguali: il primo fatto); «anno:2016» quella di una stagione."""
    if modo == "anno":
        return db.q("""SELECT * FROM (
                         SELECT DISTINCT ON (uid) uid, team_id, record, quando, split_part(modo, ':', 2)::int AS stagione
                         FROM giochi_record WHERE gioco = %s AND modo LIKE 'anno:%%' AND record > 0
                         ORDER BY uid, record DESC, quando ASC) x
                       ORDER BY record DESC, quando ASC LIMIT %s""", (GIOCO, quanti), many=True) or []
    return db.q("""SELECT uid, team_id, record, quando FROM giochi_record WHERE gioco = %s AND modo = %s AND record > 0
                   ORDER BY record DESC, quando ASC LIMIT %s""", (GIOCO, modo, quanti), many=True) or []
