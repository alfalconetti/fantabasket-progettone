"""
Fantaschedine (v8.13.0, Luca 11/12): loucabot fa da banco delle quote; le schedine, i saldi e i pagamenti li tiene
QF Games (fantabasket-giochi/schedine.py), che legge queste tabelle. Numeri in shared/schedine_regole.py (margini,
giocatori per quintetto, metà vita), metodo e affidabilità in fantabasket-giochi/docs/fantaschedine.md.

- **Partite** (lega_quote): la probabilità di vittoria di /xpartita (partita.dati con la proiezione, 10.000
  simulazioni); margine sulla vincita (v8.13.1, Luca 11/12): quota = 1 + (1/p − 1) × (1 − margine), cioè il banco
  tiene una parte fissa della vincita netta giusta (poco sui favoriti, di più sulle sorprese). Solo la giornata di /xpartita (la prima non calcolata) di regular
  season; quando nella giornata non c'è più niente da giocare la partita non si offre più.
- **Giocatori** (lega_quote_giocatori): over/under dei fantapunti in una notte della giornata, **tutte le notti
  ancora da giocare** (v8.14.0; prima solo la prossima). Per ogni notte e ogni
  quintetto (congelato se la giornata è chiusa, se no quello di adesso) i migliori N titolari per fantapunti attesi
  che giocano quella notte, non Out o sospesi. Centro: media pesata con metà vita (la partita di N partite fa vale
  la metà), stagione scorsa come prior come in xpartita.stima, +b di xpartita per ogni compagno della rotazione Out.
  Forma: gli errori standardizzati di tutti i giocatori della stagione (`forma`, in memoria per giorno); linea =
  la mediana di quella curva al mezzo punto; p(over) = la parte della curva sopra la linea.
- **Quando**: job ogni 5 minuti (`job_quote`). Dalla v8.21.0 (Luca 12/12: niente «live») si gioca solo sulla
  giornata non ancora iniziata, dalla convalida della precedente fino alla sua prima palla a due (`chiusura`, in
  lega_quote_stato «chiude»); poi le quote restano com'erano e lega_quote_stato dice «chiuso». Fino ad allora si
  ricalcola una partita solo se cambia la sua firma (quintetti e panchine, ultimo report infortuni): a ogni
  infortunio, appena un GM cambia il quintetto. Ogni ricalcolo va in lega_quote_storico (le prove mensili usano le quote della vigilia).
- **Esiti** (`esiti`): un giocatore è deciso alla **convalida** della sua partita del fanta (v8.14.0, come le
  partite; con la notte congelata); prima «provvisorio» appena la sua partita NBA è finita. Non entra in campo, partita rinviata o
  fantapunti uguali alla linea: rimborso. Una partita è decisa alla convalida (lega_risultati.convalidato). Un esito
  che cambia dopo (tabellino corretto, notte scongelata, giornata ricalcolata) alza esito_versione: QF Games rifà
  i conti di quelle schedine.
"""
import bisect
import hashlib
import json
import logging
import math
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import config
import db
import risultati as R
import scenari as SC
import xpartita as XP
from shared import schedine_regole as SR

logger = logging.getLogger(__name__)
ET = ZoneInfo("America/New_York")
FUORI = ("Out", "Suspension")
FASI = ("regular-season-fa", "regular-season-deadline")
MIN_FORMA = 200


def migra() -> None:
    db.q("""CREATE TABLE IF NOT EXISTS lega_quote (
            id          SERIAL PRIMARY KEY,
            stagione    TEXT NOT NULL,
            giornata    INT  NOT NULL,
            casa        TEXT NOT NULL,
            trasferta   TEXT NOT NULL,
            p_casa      DOUBLE PRECISION,
            q_casa      NUMERIC(7,2),
            q_trasferta NUMERIC(7,2),
            attivo      BOOLEAN NOT NULL DEFAULT TRUE,
            firma       TEXT,
            aggiornato  TIMESTAMPTZ,
            esito       TEXT,                    -- casa / trasferta, alla convalida
            esito_versione INT NOT NULL DEFAULT 0,
            esito_at    TIMESTAMPTZ,
            UNIQUE (stagione, giornata, casa))""")
    db.q("""CREATE TABLE IF NOT EXISTS lega_quote_giocatori (
            id          SERIAL PRIMARY KEY,
            stagione    TEXT NOT NULL,
            giornata    INT  NOT NULL,
            notte       DATE NOT NULL,           -- giorno NBA (costa est)
            atleta      TEXT NOT NULL,           -- id ESPN
            giocatore_id INT,
            nome        TEXT,
            team_id     TEXT,                    -- squadra del fanta che lo schiera
            casa        TEXT,                    -- la partita del fanta
            trasferta   TEXT,
            nba_partita TEXT,                    -- espn_id della partita NBA di quella notte
            nba_squadra TEXT,
            xfp         DOUBLE PRECISION,
            linea       NUMERIC(6,1),
            p_over      DOUBLE PRECISION,
            q_over      NUMERIC(7,2),
            q_under     NUMERIC(7,2),
            attivo      BOOLEAN NOT NULL DEFAULT TRUE,
            firma       TEXT,
            aggiornato  TIMESTAMPTZ,
            fp          NUMERIC(7,2),
            esito       TEXT,                    -- over / under / rimborso, a notte congelata
            esito_provv TEXT,                    -- lo stesso appena la partita è finita
            esito_versione INT NOT NULL DEFAULT 0,
            esito_at    TIMESTAMPTZ,
            UNIQUE (stagione, notte, atleta))""")
    db.q("""CREATE TABLE IF NOT EXISTS lega_quote_storico (
            id      BIGSERIAL PRIMARY KEY,
            quando  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            tipo    TEXT NOT NULL,               -- partita / giocatore
            rif     INT  NOT NULL,               -- id in lega_quote o lega_quote_giocatori
            p       DOUBLE PRECISION,
            q1      NUMERIC(7,2),
            q2      NUMERIC(7,2),
            linea   NUMERIC(6,1))""")
    db.q("CREATE INDEX IF NOT EXISTS idx_lega_quote_storico ON lega_quote_storico (tipo, rif, quando)")
    db.q("""CREATE TABLE IF NOT EXISTS lega_quote_stato (
            chiave     TEXT PRIMARY KEY,
            valore     TEXT,
            aggiornato TIMESTAMPTZ NOT NULL DEFAULT NOW())""")


# ── numeri ──────────────────────────────────────────────────────────────────────

def quota(p: float, margine: float) -> float:
    """Quota col margine sulla vincita (v8.13.1): il banco tiene `margine` della vincita netta giusta (1/p − 1)."""
    p = min(max(p, 0.02), 0.98)
    return max(1.01, round(1 + (1 / p - 1) * (1 - margine), 2))


def _media_dev(xs: list[float], w: list[float]) -> tuple[float, float]:
    tot = sum(w)
    mu = sum(x * p for x, p in zip(xs, w)) / tot
    return mu, math.sqrt(sum(p * (x - mu) ** 2 for x, p in zip(xs, w)) / tot)


def centro(xs: list[float], prima: list[float], meta_vita: float | None = None) -> tuple[float, float]:
    """(centro, deviazione) dei fantapunti: pesi con metà vita (normalizzati al numero di partite), la stagione
    scorsa che vale XP.PRIOR partite e sparisce a XP.PRIOR_FINO, sotto 5 partite la deviazione della scorsa."""
    h = float(meta_vita or SR.valore("schedine.meta_vita"))
    n = len(xs)
    mp, sp = XP._media_dev(prima) if prima else (None, None)
    if not n:
        return (mp, sp) if mp is not None else (0.0, 0.0)
    w = [0.5 ** ((n - 1 - i) / h) for i in range(n)]
    s = sum(w)
    w = [x * n / s for x in w]
    mu, sd = _media_dev(xs, w)
    if mp is not None:
        k = XP.PRIOR * max(0.0, 1 - n / XP.PRIOR_FINO)
        mu = (mu * n + mp * k) / (n + k) if k else mu
        if n < 5:
            sd = sp
    elif n < 5:
        sd = XP.DEV_MINIMA * mu
    return mu, max(sd or 0.0, 0.0)


_FORMA: dict = {}


def forma(s: str, prima=None) -> list[float]:
    """Gli errori standardizzati (fantapunti − centro) / deviazione di tutte le partite della stagione prima di
    `prima`, ognuna col centro delle sole partite prima (dalla 6ª), in ordine. In memoria per giorno."""
    prima = prima or datetime.now(timezone.utc)
    chiave = (s, prima.astimezone(ET).date(), SR.valore("schedine.meta_vita"))
    if chiave in _FORMA:
        return _FORMA[chiave]
    righe = db.q("""SELECT t.atleta, t.fp FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                    WHERE p.stagione = %s AND p.tipo = ANY(%s) AND p.inizio < %s
                      AND t.giocato AND NOT (t.fp = 0 AND t.minuti = 0) ORDER BY p.inizio""",
                 (s, [2, 5], prima), many=True) or []
    scorsa = XP.partite_stagione([r["atleta"] for r in righe], str(int(s) - 1), prima) if righe else {}
    storia: dict[str, list[float]] = {}
    z = []
    for r in righe:
        xs = storia.setdefault(r["atleta"], [])
        if len(xs) >= 5:
            mu, sd = centro(xs, scorsa.get(r["atleta"], []))
            if sd > 0:
                z.append((float(r["fp"] or 0) - mu) / sd)
        xs.append(float(r["fp"] or 0))
    z.sort()
    _FORMA.clear()
    _FORMA[chiave] = z
    return z


def _mezzo(v: float) -> float:
    """Il ,5 più vicino: 28,2 → 28,5; 27,9 → 27,5."""
    return math.floor(v) + 0.5


def linea_e_p(mu: float, sd: float, f: list[float]) -> tuple[float, float]:
    """(linea, probabilità dell'over): mediana della curva del giocatore con la forma comune; con pochi errori ancora
    (sotto MIN_FORMA) la campana. Linea sempre a ,5 (v8.15.0, Luca 11/12: 28,0 dava troppi rimborsi), la più vicina."""
    if len(f) >= MIN_FORMA and sd > 0:
        linea = _mezzo(mu + sd * f[len(f) // 2])
        p = (len(f) - bisect.bisect_right(f, (linea - mu) / sd) + 1) / (len(f) + 2)
    else:
        linea = _mezzo(mu)
        p = 0.5 if sd <= 0 else 1 - 0.5 * (1 + math.erf((linea - mu) / sd / math.sqrt(2)))
    return linea, p


# ── quando ──────────────────────────────────────────────────────────────────────

def chiusura(s: str, g: dict):
    """La prima palla a due della giornata (le partite NBA tra dal e al), o None."""
    r = db.q("SELECT MIN(inizio) AS i FROM nba_partite WHERE data_et BETWEEN %s AND %s", (g["dal"], g["al"]), one=True)
    return r["i"] if r else None


def aperto(ora: datetime | None = None) -> tuple[bool, str]:
    """(aperto, motivo). v8.21.0 (Luca 12/12: «limitare le scommesse al giorno di apertura della giornata, togliere i
    live»): si gioca solo sulla giornata non ancora iniziata (XP.giornata: la prima non calcolata, quindi dopo la
    convalida della precedente) fino alla sua prima palla a due; poi chiuso fino alla convalida. Chiuso anche fuori
    dalla regular season e mentre si gioca una partita NBA."""
    ora = ora or datetime.now(timezone.utc)
    if config.fase() not in FASI:
        return False, "fuori dalla regular season"
    s = config.stagione()
    g = XP.giornata(s)
    if not g or (g.get("tipo") or "regular") != "regular":
        return False, "fuori dalla regular season"
    ch = chiusura(s, g)
    if ch is None:
        return False, "le partite NBA della giornata non ci sono ancora"
    if ch <= ora:
        return False, "la giornata è iniziata: si riapre con la prossima, dopo la convalida"
    r = db.q("""SELECT COUNT(*) AS n FROM nba_partite WHERE inizio <= %s AND inizio > %s
                AND stato <> ALL(%s)""", (ora, ora - timedelta(hours=8), [XP.FINITA, *XP.SALTATE]), one=True)
    if r and r["n"]:
        return False, "partite NBA in corso"
    return True, ""


def _stato(chiave: str, valore: str) -> None:
    db.q("""INSERT INTO lega_quote_stato (chiave, valore, aggiornato) VALUES (%s, %s, NOW())
            ON CONFLICT (chiave) DO UPDATE SET valore = EXCLUDED.valore, aggiornato = NOW()""", (chiave, valore))


def _firma(*pezzi) -> str:
    return hashlib.sha1(json.dumps(pezzi, sort_keys=True, default=str).encode()).hexdigest()[:16]


# ── partite ─────────────────────────────────────────────────────────────────────

def _schieramenti(s: str, n: int) -> dict:
    return R.schieramenti(s, n) if R.giornata_chiusa(s, n) else R.schieramenti_attuali(s, n)


def aggiorna_partite(s: str, g: dict, ora: datetime, sch: dict, ult_inf) -> int:
    """Ricalcola le quote delle partite della giornata con la firma cambiata. → quante ricalcolate."""
    import partita
    n = g["numero"]
    tab = db.q("""SELECT COUNT(*) AS n, COALESCE(SUM(t.fp), 0) AS s FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE p.data_et BETWEEN %s AND %s""", (g["dal"], g["al"]), one=True)
    rifatte = 0
    m = SR.valore("schedine.margine_partite")
    for p in db.partite_giornata(s, n):
        c, t = p["casa"], p["trasferta"]
        firma = _firma(sch.get(c), sch.get(t), ult_inf, tab["n"], str(tab["s"]), m)
        vecchia = db.q("SELECT id, firma FROM lega_quote WHERE stagione = %s AND giornata = %s AND casa = %s",
                       (s, n, c), one=True)
        if vecchia and vecchia["firma"] == firma:
            continue
        try:
            d = partita.dati(s, n, c, t, ora, proiezione=True)
        except Exception as err:
            logger.warning("Quote, partita %s-%s: %s", c, t, err)
            continue
        pr = d.get("proiezione")
        if not pr:                                   # niente più da giocare: non si offre più
            db.q("UPDATE lega_quote SET attivo = FALSE, firma = %s, aggiornato = NOW() WHERE stagione = %s AND giornata = %s AND casa = %s",
                 (firma, s, n, c))
            continue
        pc = float(pr["p"][0])
        qc, qt = quota(pc, m), quota(1 - pc, m)
        r = db.q("""INSERT INTO lega_quote (stagione, giornata, casa, trasferta, p_casa, q_casa, q_trasferta, attivo, firma, aggiornato)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE, %s, NOW())
                    ON CONFLICT (stagione, giornata, casa) DO UPDATE SET trasferta = EXCLUDED.trasferta, p_casa = EXCLUDED.p_casa,
                      q_casa = EXCLUDED.q_casa, q_trasferta = EXCLUDED.q_trasferta, attivo = TRUE, firma = EXCLUDED.firma,
                      aggiornato = NOW() RETURNING id""", (s, n, c, t, pc, qc, qt, firma), one=True)
        db.q("INSERT INTO lega_quote_storico (tipo, rif, p, q1, q2) VALUES ('partita', %s, %s, %s, %s)", (r["id"], pc, qc, qt))
        rifatte += 1
    return rifatte


# ── giocatori ───────────────────────────────────────────────────────────────────

def prossima_notte(g: dict, ora: datetime):
    """Il giorno NBA della prossima notte della giornata con partite ancora da iniziare, o None."""
    oggi = ora.astimezone(ET).date()
    for p in db.partite_nba(max(g["dal"], oggi - timedelta(days=1)), g["al"]):
        if p["stato"] == "STATUS_SCHEDULED" and (p.get("inizio") is None or p["inizio"] > ora):
            return p["data_et"]
    return None


def prossime_notti(g: dict, ora: datetime) -> list:
    """I giorni NBA della giornata con partite ancora da iniziare (v8.14.0: tutte, non solo la prossima)."""
    oggi = ora.astimezone(ET).date()
    return sorted({p["data_et"] for p in db.partite_nba(max(g["dal"], oggi - timedelta(days=1)), g["al"])
                   if p["stato"] == "STATUS_SCHEDULED" and (p.get("inizio") is None or p["inizio"] > ora)})


def aggiorna_giocatori(s: str, g: dict, ora: datetime, sch: dict, inf: dict) -> int:
    """I mercati dei giocatori di tutte le notti della giornata ancora da giocare (v8.14.0, Luca 11/12: «una notte a
    scelta della giornata»). Chiusi quelli con la partita NBA già iniziata. → quanti scritti (nuovi o cambiati)."""
    db.q("""UPDATE lega_quote_giocatori q SET attivo = FALSE FROM nba_partite p
            WHERE q.stagione = %s AND q.attivo AND p.espn_id = q.nba_partita
              AND (p.stato <> 'STATUS_SCHEDULED' OR p.inizio <= %s)""", (s, ora))
    notti = prossime_notti(g, ora)
    db.q("UPDATE lega_quote_giocatori SET attivo = FALSE WHERE stagione = %s AND attivo AND NOT (notte = ANY(%s))",
         (s, notti or [date(1900, 1, 1)]))
    return sum(_giocatori_notte(s, g, ora, sch, inf, n) for n in notti)


def _giocatori_notte(s: str, g: dict, ora: datetime, sch: dict, inf: dict, notte) -> int:
    """I mercati di una notte: per ogni quintetto i migliori N titolari che giocano quella notte."""
    partite_notte = {}
    for p in db.partite_nba(notte, notte):
        if p["stato"] == "STATUS_SCHEDULED" and (p.get("inizio") is None or p["inizio"] > ora):
            for sq in (p["casa"], p["trasferta"]):
                partite_notte[sq] = p
    if not partite_notte:
        return 0
    sfide = {}
    for p in db.partite_giornata(s, g["numero"]):
        sfide[p["casa"]] = sfide[p["trasferta"]] = (p["casa"], p["trasferta"])
    ids = [gid for t in sfide for gid in ((sch.get(t) or {}).get("quintetto") or {}).values() if gid]
    gioc = R._giocatori(ids, s)
    atleti = [x["espn_id"] for x in gioc.values() if x.get("espn_id")]
    if not atleti:
        return 0
    sq_nba = {**db.ultima_squadra(atleti, notte + timedelta(days=1))}
    righe_nba = db.q("SELECT atleta, squadra FROM nba_atleti WHERE atleta = ANY(%s)", (atleti,), many=True) or []
    sq_nba.update({r["atleta"]: r["squadra"] for r in righe_nba if r.get("squadra")})
    ora_part = XP.partite_stagione(atleti, s, ora)
    scorsa = XP.partite_stagione(atleti, str(int(s) - 1), ora)
    try:
        assenti = XP.compagni_out(list(partite_notte), s, ora)
        b = XP.b_assente(s)[0] if assenti else 0.0
    except Exception as err:
        logger.warning("Quote, compagni Out: %s", err)
        assenti, b = {}, 0.0
    f = forma(s, ora)
    m = SR.valore("schedine.margine_giocatori")
    quanti = int(SR.valore("schedine.giocatori_per_quintetto"))
    offerti, scritti = [], 0
    for t, (casa, trasf) in sfide.items():
        cand = []
        for gid in ((sch.get(t) or {}).get("quintetto") or {}).values():
            x = gioc.get(gid) or {}
            a = x.get("espn_id")
            nba_sq = sq_nba.get(a)
            if not a or nba_sq not in partite_notte or inf.get(a) in FUORI:
                continue
            mu, sd = centro(ora_part.get(a, []), scorsa.get(a, []))
            if mu <= 0 or sd <= 0:
                continue
            mu += b * len([n for n in assenti.get(nba_sq, []) if n != x.get("nome_common")])
            cand.append((mu, sd, gid, a, x.get("nome_common") or a, nba_sq))
        for mu, sd, gid, a, nome, nba_sq in sorted(cand, reverse=True)[:quanti]:
            linea, p = linea_e_p(mu, sd, f)
            qo, qu = quota(p, m), quota(1 - p, m)
            firma = _firma(round(mu, 2), round(sd, 2), linea, round(p, 4), m)
            vecchia = db.q("SELECT id, firma, attivo FROM lega_quote_giocatori WHERE stagione = %s AND notte = %s AND atleta = %s",
                           (s, notte, a), one=True)
            offerti.append(a)
            if vecchia and vecchia["firma"] == firma and vecchia["attivo"]:
                continue
            r = db.q("""INSERT INTO lega_quote_giocatori (stagione, giornata, notte, atleta, giocatore_id, nome, team_id, casa,
                          trasferta, nba_partita, nba_squadra, xfp, linea, p_over, q_over, q_under, attivo, firma, aggiornato)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, %s, NOW())
                        ON CONFLICT (stagione, notte, atleta) DO UPDATE SET giocatore_id = EXCLUDED.giocatore_id,
                          nome = EXCLUDED.nome, team_id = EXCLUDED.team_id, casa = EXCLUDED.casa, trasferta = EXCLUDED.trasferta,
                          nba_partita = EXCLUDED.nba_partita, nba_squadra = EXCLUDED.nba_squadra, xfp = EXCLUDED.xfp,
                          linea = EXCLUDED.linea, p_over = EXCLUDED.p_over, q_over = EXCLUDED.q_over, q_under = EXCLUDED.q_under,
                          attivo = TRUE, firma = EXCLUDED.firma, aggiornato = NOW() RETURNING id""",
                     (s, g["numero"], notte, a, gid, nome, t, casa, trasf, partite_notte[nba_sq]["espn_id"], nba_sq, mu, linea,
                      p, qo, qu, firma), one=True)
            db.q("INSERT INTO lega_quote_storico (tipo, rif, p, q1, q2, linea) VALUES ('giocatore', %s, %s, %s, %s, %s)",
                 (r["id"], p, qo, qu, linea))
            scritti += 1
    db.q("UPDATE lega_quote_giocatori SET attivo = FALSE WHERE stagione = %s AND notte = %s AND attivo AND NOT (atleta = ANY(%s))",
         (s, notte, offerti or [""]))
    return scritti


# ── esiti ───────────────────────────────────────────────────────────────────────

def _esito_giocatore(r: dict) -> tuple[str | None, float | None, bool]:
    """(esito, fantapunti, partita finita) di un mercato del giocatore dai tabellini di adesso."""
    p = db.q("SELECT stato FROM nba_partite WHERE espn_id = %s", (r["nba_partita"],), one=True)
    if not p:
        return None, None, False
    if p["stato"] in XP.SALTATE:
        return "rimborso", None, True
    if p["stato"] != XP.FINITA:
        return None, None, False
    t = db.q("SELECT fp, minuti, giocato FROM nba_tabellini WHERE partita = %s AND atleta = %s",
             (r["nba_partita"], r["atleta"]), one=True)
    if not t or not t["giocato"] or not t["minuti"]:
        return "rimborso", None, True
    fp = float(t["fp"] or 0)
    linea = float(r["linea"])
    return ("over" if fp > linea else "under" if fp < linea else "rimborso"), fp, True


def esiti(s: str, ora: datetime | None = None) -> int:
    """Decide (o ridecide) gli esiti delle ultime 3 settimane. → quanti cambiati."""
    import congelamento
    ora = ora or datetime.now(timezone.utc)
    dal = ora.astimezone(ET).date() - timedelta(days=21)
    cambiati = 0
    ris = db.risultati(s)
    for r in db.q("""SELECT * FROM lega_quote_giocatori WHERE stagione = %s AND notte >= %s AND notte <= %s""",
                  (s, dal, ora.astimezone(ET).date()), many=True) or []:
        es, fp, finita = _esito_giocatore(r)
        x = ris.get((r["giornata"], r["casa"], r["trasferta"]))
        # v8.14.0 (Luca 11/12: «essere pagato a fine giornata»): deciso alla convalida della sua partita del fanta
        definitivo = (finita and bool(x and x.get("convalidato"))
                      and congelamento.notte_congelata(r["notte"], s, ora=ora))
        if es != r["esito_provv"]:
            db.q("UPDATE lega_quote_giocatori SET esito_provv = %s, fp = %s WHERE id = %s", (es, fp, r["id"]))
        nuovo = es if definitivo else r["esito"]
        if definitivo and nuovo != r["esito"]:
            db.q("""UPDATE lega_quote_giocatori SET esito = %s, fp = %s, esito_versione = esito_versione + 1, esito_at = NOW()
                    WHERE id = %s""", (nuovo, fp, r["id"]))
            cambiati += 1
    for r in db.q("SELECT * FROM lega_quote WHERE stagione = %s", (s,), many=True) or []:
        x = ris.get((r["giornata"], r["casa"], r["trasferta"]))
        nuovo = x["vince"] if x and x.get("convalidato") and x.get("vince") in ("casa", "trasferta") else None
        if nuovo and nuovo != r["esito"]:
            db.q("UPDATE lega_quote SET esito = %s, esito_versione = esito_versione + 1, esito_at = NOW() WHERE id = %s",
                 (nuovo, r["id"]))
            cambiati += 1
    return cambiati


# ── job ─────────────────────────────────────────────────────────────────────────

def aggiorna(ora: datetime | None = None) -> dict:
    """Un giro: esiti sempre; quote solo a mercato aperto. → {aperto, motivo, partite, giocatori, esiti}."""
    ora = ora or datetime.now(timezone.utc)
    s = config.stagione()
    out = {"esiti": esiti(s, ora), "partite": 0, "giocatori": 0}
    ok, motivo = aperto(ora)
    out.update(aperto=ok, motivo=motivo)
    _stato("aperto", "1" if ok else "0")
    _stato("motivo", motivo)
    if not ok:
        return out
    g = XP.giornata(s)
    ch = chiusura(s, g)
    _stato("chiude", ch.astimezone(timezone.utc).isoformat() if ch else "")
    if not g or (g.get("tipo") or "regular") != "regular":           # i playoff (e le serie) dopo
        db.q("UPDATE lega_quote SET attivo = FALSE WHERE stagione = %s AND attivo", (s,))
        db.q("UPDATE lega_quote_giocatori SET attivo = FALSE WHERE stagione = %s AND attivo", (s,))
        _stato("giornata", "")
        return out
    db.q("UPDATE lega_quote SET attivo = FALSE WHERE stagione = %s AND giornata <> %s AND attivo", (s, g["numero"]))
    db.q("UPDATE lega_quote_giocatori SET attivo = FALSE WHERE stagione = %s AND giornata <> %s AND attivo", (s, g["numero"]))
    _stato("giornata", str(g["numero"]))
    sch = _schieramenti(s, g["numero"])
    ult = db.q("SELECT MAX(preso) AS p FROM nba_infortuni WHERE preso <= %s", (ora,), one=True)
    inf, _giorno = XP.report_al(ora)
    out["partite"] = aggiorna_partite(s, g, ora, sch, ult["p"] if ult else None)
    out["giocatori"] = aggiorna_giocatori(s, g, ora, sch, inf)
    notte = prossima_notte(g, ora)
    _stato("notte", notte.isoformat() if notte else "")
    return out


async def job_quote(context) -> None:
    import asyncio
    try:
        r = await asyncio.to_thread(aggiorna)
        if r["partite"] or r["giocatori"] or r["esiti"]:
            logger.info("Quote: %s", r)
    except Exception as err:
        logger.warning("Quote delle Fantaschedine: %s", err)
