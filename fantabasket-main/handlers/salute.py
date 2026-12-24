"""
Controllo di salute del database (v7.43.0, Luca 29/11): oltre al controllo di coerenza di sempre (registro movimenti
↔ stato di oggi), le cose strane che non dovrebbero esserci. Solo letture (tranne la prova di ripristino, che lavora
in un database a parte e poi lo cancella).

Ogni voce è 🔴 (da sistemare) o 🟡 (da guardare):
  job_salute        ogni notte (orari.coerenza, 01:00): al dev i 🔴, solo se ce ne sono; il lunedì anche i 🟡 e la
                    prova di ripristino del backup, sempre (il riepilogo della settimana)
  /dev_salute       tutto su richiesta (dev): 🔴 e 🟡; `/dev_salute ripristino` anche la prova di ripristino
  /dev_coerenza     resta com'era (solo la coerenza)

Le sezioni: Registro (coerenza, movimenti senza la riga del registro delle azioni, firme del bot aste senza contratto),
Ruoli, Roster e contratti, Pick, Partite, Aste (v8.8.4: incrociate coi contratti in SQL, ora che stanno in Postgres),
Richieste ferme, Tecnico. I controlli sono funzioni `_c_*` che
restituiscono le voci: una che fallisce diventa una voce 🟡 («controllo non riuscito»), non ferma le altre.
"""
import html
import logging
import os
import sqlite3
from datetime import datetime, timedelta, timezone

from telegram import Update
from telegram.ext import CommandHandler, ContextTypes

import database as db
import settings
import teams as tm
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)

ROSSO, GIALLO = "🔴", "🟡"
SEZIONI = ("Registro", "Ruoli", "Roster e contratti", "Pick", "Partite", "Aste", "Richieste ferme", "Tecnico")
GIORNI_RICHIESTE = 5                  # Luca: dopo 5 giorni si segnala (a 7 scadono: handlers/scadenze_settimana.py)
FINESTRA_REGISTRO = 30                # minuti tra il movimento e la sua riga nel registro delle azioni
ANNI_MAX = 3                          # il contratto più lungo
# movimenti fatti dal sistema senza una riga nel registro: l'impianto iniziale, le pick create, i contratti finiti
TIPI_SENZA_REGISTRO = ("iniziale", "pick", "expired", "creata", "rookie_scala", "rookie_fine_scala")


def v(liv: str, sez: str, testo: str) -> dict:
    return {"liv": liv, "sez": sez, "testo": testo}


def _squadre() -> set[str]:
    return {t["id"] for t in tm.get_all_teams()}


def _nome(tid: str | None) -> str:
    return (tm.get_team_by_id(tid) or {}).get("nome", tid or "—") if tid else "—"


def _q(sql: str, params=()) -> list[dict]:
    return db._q(sql, params, many=True) or []


# ── Registro ──────────────────────────────────────────────────────────────────

def _c_coerenza() -> list[dict]:
    return [v(ROSSO, "Registro", p) for p in db.controlli_coerenza()]


def _c_movimenti_senza_registro() -> list[dict]:
    """Movimenti degli ultimi 7 giorni senza una riga del registro delle azioni vicina (stesso giocatore, la stessa
    trade, o un'operazione in blocco di admin o sistema su quella squadra): un'operazione a metà o fatta fuori dal bot."""
    righe = _q(f"""
        SELECT t.id, t.tipo, t.timestamp, t.team_id_da, t.team_id_a, g.nome_common FROM transazioni t
        LEFT JOIN giocatori g ON g.id = t.giocatore_id
        WHERE t.timestamp > NOW() - INTERVAL '7 days' AND t.tipo <> ALL(%s)
          AND NOT EXISTS (SELECT 1 FROM registro_azioni r
                          WHERE r.quando BETWEEN t.timestamp - INTERVAL '{FINESTRA_REGISTRO} minutes'
                                             AND t.timestamp + INTERVAL '{FINESTRA_REGISTRO} minutes'
                            AND (r.giocatore_id = t.giocatore_id
                                 OR (t.trade_id IS NOT NULL AND r.dettagli->>'trade_id' = t.trade_id::text)
                                 -- le operazioni in blocco degli admin e del sistema (diritti scaduti, ritiri): una riga
                                 -- sola con le squadre e senza giocatore
                                 OR (r.giocatore_id IS NULL AND r.veste IN ('admin', 'dev', 'sistema')
                                     AND (t.team_id_a = ANY(r.squadre) OR t.team_id_da = ANY(r.squadre)))))
        ORDER BY t.timestamp""", (list(TIPI_SENZA_REGISTRO),))
    return [v(ROSSO, "Registro", f"movimento #{r['id']} «{r['tipo']}» di {r['nome_common'] or '—'} "
                                 f"({_nome(r['team_id_da'])} → {_nome(r['team_id_a'])}, {r['timestamp']:%d/%m %H:%M}) "
                                 f"senza la riga nel registro delle azioni") for r in righe]


def _aste_db():
    """Una copia del file del bot aste (in WAL e montato in sola lettura qui: aprirlo direttamente non si può, serve
    scrivere il file -shm). La copia è quella verificata del backup (scheduler._snapshot_aste), in memoria."""
    import scheduler
    a = scheduler.aste_db()                         # v8.7.0: da Postgres (o dal file, prima del bot aste nuovo)
    if not a:
        return None
    dati = bytearray(a[0])
    dati[18:20] = b"\x01\x01"                       # da WAL a journal normale: in memoria il WAL non si apre
    c = sqlite3.connect(":memory:")
    c.deserialize(bytes(dati))
    c.row_factory = sqlite3.Row
    return c


def _aste_in_pg() -> bool:
    """Le aste stanno in Postgres (v8.7.x): i controlli le incrociano coi contratti direttamente in SQL."""
    from shared import aste_sqlite as AS
    with db.get_conn() as c:
        with c.cursor() as cur:
            return AS.fonte(cur, os.environ.get("ASTE_DB_PATH", "/data_aste/aste.db")) == "pg"


def _c_firme_aste() -> list[dict]:
    """Aste firmate negli ultimi 7 giorni: il giocatore deve avere il contratto attivo con chi ha vinto e il movimento."""
    if _aste_in_pg():
        limite = datetime.now(timezone.utc) - timedelta(days=7)
        aste = _q("SELECT id, giocatore, giocatore_id, offerente_team_id, firmato_at FROM aste "
                  "WHERE firmato_at IS NOT NULL AND firmato_at > %s", (limite.isoformat(),))
        return _firme_senza_contratto(aste)
    c = _aste_db()
    if c is None:
        return []
    try:
        limite = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        aste = [dict(r) for r in c.execute("SELECT id, giocatore, giocatore_id, offerente_team_id, firmato_at FROM aste "
                                           "WHERE firmato_at IS NOT NULL AND firmato_at > ?", (limite,))]
    finally:
        c.close()
    return _firme_senza_contratto(aste)


def _firme_senza_contratto(aste: list[dict]) -> list[dict]:
    out = []
    for a in aste:
        if not a.get("giocatore_id") or not a.get("offerente_team_id"):
            continue
        quando = datetime.fromisoformat(a["firmato_at"])
        con = db._q("SELECT team_id FROM contratti WHERE giocatore_id = %s AND attivo", (a["giocatore_id"],), one=True)
        mov = db._qval("SELECT count(*) FROM transazioni WHERE giocatore_id = %s AND tipo = 'signed' AND timestamp > %s",
                       (a["giocatore_id"], quando - timedelta(hours=1)))
        if not mov:
            out.append(v(ROSSO, "Registro", f"asta #{a['id']} di {a['giocatore']} firmata il {quando:%d/%m} senza il movimento di firma"))
        elif not con:
            out.append(v(GIALLO, "Registro", f"asta #{a['id']} di {a['giocatore']}: firmato il {quando:%d/%m}, oggi senza contratto "
                                             f"(tagliato o scambiato dopo? se no, manca)"))
    return out


# ── Ruoli ─────────────────────────────────────────────────────────────────────

def _in_rs() -> bool:
    from shared.ruoli_core import FASI_RUOLI_RS
    return settings.fase() in FASI_RUOLI_RS


def _c_ruoli() -> list[dict]:
    if not _in_rs():
        return []
    s = settings.stagione_corrente()
    out = []
    for r in _q("""SELECT ra.nome_common, ra.team_id FROM roster_attuale ra
                   LEFT JOIN ruolo_attuale u ON u.giocatore_id = ra.giocatore_id AND u.stagione = %s AND u.team_id = ra.team_id
                   WHERE u.ruolo IS NULL AND NOT EXISTS (SELECT 1 FROM ruoli_pendenti p WHERE p.giocatore_id = ra.giocatore_id)
                   ORDER BY ra.team_id, ra.nome_common""", (s,)):
        out.append(v(ROSSO, "Ruoli", f"{r['nome_common']} ({_nome(r['team_id'])}): a roster senza ruolo, e non è da dichiarare"))
    for r in _q("""SELECT ra.nome_common, ra.team_id, u.ruolo, u.tipo, p.posizioni FROM roster_attuale ra
                   JOIN ruolo_attuale u ON u.giocatore_id = ra.giocatore_id AND u.stagione = %s AND u.team_id = ra.team_id
                   JOIN posizioni_attuali p ON p.giocatore_id = ra.giocatore_id
                   WHERE u.tipo NOT IN ('saedro', 'forzato_admin')
                     AND NOT (u.ruolo = ANY(string_to_array(replace(p.posizioni, ' ', ''), ',')))
                   ORDER BY ra.team_id""", (s,)):
        out.append(v(GIALLO, "Ruoli", f"{r['nome_common']} ({_nome(r['team_id'])}): ruolo {r['ruolo']} non più tra le posizioni "
                                      f"eleggibili ({r['posizioni']})"))
    for r in _q("""SELECT * FROM (SELECT DISTINCT ON (c.giocatore_id, c.stagione) c.*, g.nome_common FROM cambi_ruolo c
                                  JOIN giocatori g ON g.id = c.giocatore_id
                                  ORDER BY c.giocatore_id, c.stagione, c.timestamp DESC, c.id DESC) x
                   WHERE tipo = 'saedro' AND scadenza < NOW() - INTERVAL '1 hour' AND ruolo_ripristino IS NOT NULL"""):
        out.append(v(ROSSO, "Ruoli", f"{r['nome_common']} ({_nome(r['team_id'])}): Saedro finita il {r['scadenza']:%d/%m %H:%M} "
                                     f"e ancora {r['ruolo_a']} (doveva tornare {r['ruolo_ripristino']}: il job delle Saedro gira?)"))
    return out


# ── Roster e contratti ────────────────────────────────────────────────────────

def _c_contratti() -> list[dict]:
    from handlers import dieci_giorni as DG
    s = int(settings.stagione_corrente())
    sq = _squadre()
    out = []
    for r in _q("""SELECT c.*, g.nome_common FROM contratti c JOIN giocatori g ON g.id = c.giocatore_id WHERE c.attivo
                   ORDER BY c.team_id, g.nome_common"""):
        chi = f"{r['nome_common']} ({_nome(r['team_id'])})"
        if r["team_id"] not in sq:
            out.append(v(ROSSO, "Roster e contratti", f"{r['nome_common']}: contratto attivo con «{r['team_id']}», che non è una squadra"))
        if r["tipo"] not in ("rookie", "10day") and not (1 <= int(r["anni_originali"] or 0) <= ANNI_MAX):
            out.append(v(GIALLO, "Roster e contratti", f"{chi}: contratto di {r['anni_originali']} anni (si va da 1 a {ANNI_MAX})"))
        if r["tipo"] != "10day" and int(r["importo"] or 0) <= 0:
            out.append(v(GIALLO, "Roster e contratti", f"{chi}: contratto da {r['importo']}M"))
        if str(r["stagione_firma"] or "").isdigit() and int(r["stagione_firma"]) > s:
            out.append(v(ROSSO, "Roster e contratti", f"{chi}: firmato nella stagione {r['stagione_firma']}, che non è ancora cominciata"))
        # v7.44.1: con la regola del bot (dieci_giorni.scaduto): se alla scadenza c'è una giornata non convalidata con
        # lui in campo, il 10-day dura fino alla convalida. Un'ora di margine per il job (ogni 15 minuti)
        if (r["tipo"] == "10day" and r["scadenza_10day"]
                and DG.scaduto(r["scadenza_10day"], datetime.now(timezone.utc) - timedelta(hours=1))):
            out.append(v(ROSSO, "Roster e contratti", f"{chi}: 10-day scaduto ({DG.testo_scadenza(r['scadenza_10day'])}) e ancora "
                                                       f"attivo (il job dei 10-day gira?)"))
    for r in _q("""SELECT t.id, t.team_id_da, t.timestamp, g.nome_common, c.importo FROM transazioni t
                   JOIN giocatori g ON g.id = t.giocatore_id LEFT JOIN contratti c ON c.id = t.contratto_id
                   WHERE t.tipo = 'cut' AND t.timestamp > NOW() - INTERVAL '30 days' AND COALESCE(c.importo, 0) > 0
                     AND NOT COALESCE(t.gratuito, FALSE)                  -- i tagli 1x1 gratuiti non hanno rate
                     AND NOT EXISTS (SELECT 1 FROM impatto_taglio i WHERE i.transazione_id = t.id)"""):
        out.append(v(GIALLO, "Roster e contratti", f"taglio di {r['nome_common']} ({_nome(r['team_id_da'])}, {r['timestamp']:%d/%m}): "
                                                   f"nessuna rata sul cap"))
    return out


def _c_roster() -> list[dict]:
    from shared import ruoli_core as core
    s = settings.stagione_corrente()
    rs = _in_rs()
    out = []
    for t in tm.get_all_teams():
        # gli slot come il resto del bot: senza 10-day e senza il giocatore in DPE (che libera uno slot)
        n = db.slot_occupati(db.get_roster_team(t["id"]) or [])
        if n > settings.max_roster():
            out.append(v(GIALLO, "Roster e contratti", f"{t['nome']}: {n} giocatori a roster (massimo {settings.max_roster()})"))
        if rs and n < settings.min_roster():
            out.append(v(GIALLO, "Roster e contratti", f"{t['nome']}: {n} giocatori a roster (minimo {settings.min_roster()})"))
        if rs:
            try:
                d = core.deficit_team(db._q, t["id"], s)
            except Exception:
                d = 0
            if d > 0:
                out.append(v(GIALLO, "Roster e contratti", f"{t['nome']}: ai minimi di ruolo (4 G, 4 F, 2 C) mancano {d} posti"))
        try:
            occ, tetto = db.cap_occupato_team(t["id"], s), settings.cap_limite_team(t)
            if occ > tetto:
                out.append(v(GIALLO, "Roster e contratti", f"{t['nome']}: cap occupato {occ}M, sopra il tetto di {tetto}M"))
        except Exception as err:
            logger.warning("Salute, cap di %s: %s", t["id"], err)
    return out


# ── Pick ──────────────────────────────────────────────────────────────────────

def _c_pick() -> list[dict]:
    sq = _squadre()
    out = []
    for r in _q("SELECT anno, round, count(*) AS n FROM pick GROUP BY anno, round ORDER BY anno, round"):
        if int(r["n"]) != len(sq):
            out.append(v(ROSSO, "Pick", f"draft {r['anno']}, {r['round']}° giro: {r['n']} pick invece di {len(sq)}"))
    for r in _q("SELECT id, anno, round, proprietario_orig, proprietario_att FROM pick WHERE NOT scattata"):
        if r["proprietario_att"] not in sq:
            out.append(v(ROSSO, "Pick", f"pick {r['anno']} {r['round']}° giro di {_nome(r['proprietario_orig'])}: proprietaria "
                                        f"«{r['proprietario_att']}», che non è una squadra"))
    return out


# ── Partite (tabelle di loucabot e IPanchinari, stesso database) ─────────────

def _esiste(tabella: str) -> bool:
    return bool(db._qval("SELECT to_regclass(%s) IS NOT NULL", (tabella,)))


def _c_partite() -> list[dict]:
    if not (_esiste("lega_risultati") and _esiste("lega_partite")):
        return []
    s = settings.stagione_corrente()
    out = []
    for r in _q("""SELECT g.numero, (SELECT count(*) FROM lega_partite p WHERE p.stagione = g.stagione AND p.giornata = g.numero) AS attese,
                          (SELECT count(*) FROM lega_risultati r WHERE r.stagione = g.stagione AND r.giornata = g.numero AND r.convalidato IS NOT NULL) AS conv
                   FROM lega_giornate g WHERE g.stagione = %s
                     AND EXISTS (SELECT 1 FROM lega_risultati r WHERE r.stagione = g.stagione AND r.giornata = g.numero AND r.convalidato IS NOT NULL)
                   ORDER BY g.numero""", (s,)):
        if int(r["conv"]) != int(r["attese"]):
            out.append(v(ROSSO, "Partite", f"G{r['numero']} convalidata con {r['conv']} risultati su {r['attese']} partite"))
    if _esiste("lega_classifica_oggi"):
        conti = {}
        for r in _q("SELECT casa, trasferta, vince FROM lega_risultati WHERE stagione = %s AND convalidato IS NOT NULL", (s,)):
            for t, vinta in ((r["casa"], r["vince"] == "casa"), (r["trasferta"], r["vince"] == "trasferta")):
                w, l = conti.get(t, (0, 0))
                conti[t] = (w + vinta, l + (not vinta))
        for r in _q("SELECT team, w, l FROM lega_classifica_oggi WHERE stagione = %s", (s,)):
            if conti and conti.get(r["team"], (0, 0)) != (int(r["w"]), int(r["l"])):
                w, l = conti.get(r["team"], (0, 0))
                out.append(v(GIALLO, "Partite", f"classifica di {_nome(r['team'])}: salvata {r['w']}-{r['l']}, dai risultati {w}-{l}"))
    if _esiste("ipa_formazioni"):
        for r in _q("""SELECT f.giornata, f.team_id, f.ruolo, gi.nome_common, m.team_id_a FROM ipa_formazioni f
                       JOIN lega_giornate g ON g.stagione = f.stagione AND g.numero = f.giornata
                       JOIN giocatori gi ON gi.id = f.giocatore_id
                       LEFT JOIN LATERAL (SELECT team_id_a FROM movimenti_giocatori mg WHERE mg.giocatore_id = f.giocatore_id
                                          AND mg.timestamp <= COALESCE(g.prima_partita, g.dal::timestamptz)
                                          ORDER BY mg.timestamp DESC, mg.id DESC LIMIT 1) m ON TRUE
                       WHERE f.stagione = %s AND g.dal > CURRENT_DATE - 21 AND m.team_id_a IS DISTINCT FROM f.team_id
                       ORDER BY f.giornata, f.team_id""", (s,)):
            out.append(v(GIALLO, "Partite", f"G{r['giornata']} {_nome(r['team_id'])}: in quintetto ({r['ruolo']}) {r['nome_common']}, "
                                            f"che all'inizio della giornata era di {_nome(r['team_id_a'])}"))
    if _esiste("nba_tabellini") and _esiste("nba_partite"):
        for r in _q("""SELECT t.nome, t.minuti, p.data_et FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                       WHERE p.data_et > CURRENT_DATE - 30 AND t.minuti > 65"""):
            out.append(v(GIALLO, "Partite", f"tabellino di {r['nome']} del {r['data_et']:%d/%m}: {r['minuti']} minuti"))
    return out


# ── Aste ──────────────────────────────────────────────────────────────────────

ORE_CHIUSA = 24          # 🟡 il vincitore non ha scelto gli anni
GIORNI_PAREGGIO = 2      # 🟡 il pareggio dell'RFA non si chiude
DAL_BOT = "2026-07-26"   # le firme da confrontare coi contratti: da quando c'è il database della lega (team_diff, v8.3.1)
APERTE = "('APERTA', 'CHIUSA', 'PAREGGIO')"


def _c_aste() -> list[dict]:
    """Le aste (v8.8.4, Luca 08/12: «comandi di controllo database riferiti anche alle aste ora che è tutto sullo
    stesso»): con le aste in Postgres, incrociate coi contratti e le squadre; prima, dal file, solo le scadute."""
    if not _aste_in_pg():
        return _c_aste_file()
    out = []
    ora = datetime.now(timezone.utc)
    # 🔴 scadute e ancora aperte
    for r in _q("SELECT id, tipo, giocatore, scade_at FROM aste WHERE stato = 'APERTA' AND scade_at < %s",
                ((ora - timedelta(minutes=30)).isoformat(),)):
        out.append(v(ROSSO, "Aste", f"asta {r['tipo']} #{r['id']} di {r['giocatore']}: scaduta il "
                                    f"{datetime.fromisoformat(r['scade_at']):%d/%m %H:%M} e ancora aperta (il bot aste la chiude?)"))
    # 🔴 asta FA in corso su chi ha già un contratto
    for r in _q(f"""SELECT a.id, a.giocatore, c.team_id FROM aste a JOIN contratti c ON c.giocatore_id = a.giocatore_id AND c.attivo
                    WHERE a.tipo = 'FA' AND a.stato IN {APERTE} ORDER BY a.id"""):
        out.append(v(ROSSO, "Aste", f"asta FA #{r['id']} di {r['giocatore']} in corso, ma ha già un contratto con {_nome(r['team_id'])}"))
    # 🔴 due aste in corso sullo stesso giocatore
    for r in _q(f"""SELECT string_agg('#' || id, ', ' ORDER BY id) AS ids, MIN(giocatore) AS giocatore FROM aste
                    WHERE stato IN {APERTE} GROUP BY COALESCE(giocatore_id::text, lower(giocatore)) HAVING count(*) > 1"""):
        out.append(v(ROSSO, "Aste", f"due aste in corso su {r['giocatore']}: {r['ids']}"))
    # 🔴 l'offerta in testa diversa dall'ultima registrata; offerte che scendono
    for r in _q(f"""SELECT a.id, a.giocatore, a.offerta_corrente, a.offerente_team_id, o.importo, o.team_id FROM aste a
                    JOIN LATERAL (SELECT importo, team_id FROM aste_offerte WHERE asta_id = a.id ORDER BY id DESC LIMIT 1) o ON TRUE
                    WHERE a.stato IN {APERTE} AND a.offerta_corrente > 0
                      AND (o.importo <> a.offerta_corrente OR o.team_id IS DISTINCT FROM a.offerente_team_id) ORDER BY a.id"""):
        out.append(v(ROSSO, "Aste", f"asta #{r['id']} di {r['giocatore']}: in testa {_nome(r['offerente_team_id'])} a "
                                    f"{r['offerta_corrente']}M, ma l'ultima offerta è di {_nome(r['team_id'])} a {r['importo']}M"))
    for r in _q(f"""SELECT a.id, a.giocatore, count(*) AS n FROM aste a JOIN (
                      SELECT asta_id, importo, LAG(importo) OVER (PARTITION BY asta_id ORDER BY id) AS prima FROM aste_offerte) o
                      ON o.asta_id = a.id
                    WHERE a.stato IN {APERTE} AND o.importo < o.prima GROUP BY a.id, a.giocatore ORDER BY a.id"""):
        out.append(v(ROSSO, "Aste", f"asta #{r['id']} di {r['giocatore']}: {r['n']} offerte più basse di quella prima"))
    # 🔴 la firma dell'asta diversa dal contratto (squadra, importo, anni)
    for r in _q("""SELECT a.id, a.giocatore, COALESCE(a.team_firma, a.offerente_team_id) AS team,
                           COALESCE(a.importo_firma, a.offerta_corrente) AS importo, a.anni_contratto AS anni
                    FROM aste a WHERE a.stato = 'CONCLUSA' AND a.firmato_at >= %s AND a.giocatore_id IS NOT NULL
                      AND a.anni_contratto IS NOT NULL
                      AND NOT EXISTS (SELECT 1 FROM contratti c WHERE c.giocatore_id = a.giocatore_id
                                        AND c.importo = COALESCE(a.importo_firma, a.offerta_corrente)
                                        AND c.anni_originali = a.anni_contratto)    -- la squadra no: dopo una trade cambia
                    ORDER BY a.id""", (DAL_BOT,)):
        out.append(v(ROSSO, "Aste", f"asta #{r['id']} di {r['giocatore']} firmata con {_nome(r['team'])} a {r['importo']}M per "
                                    f"{r['anni']} anni: nessun contratto così (importo o anni diversi, o manca)"))
    for r in _q("""SELECT k.asta_id, k.giocatore, k.team_id, k.importo, k.anni, a.anni_contratto,
                          COALESCE(a.team_firma, a.offerente_team_id) AS team, COALESCE(a.importo_firma, a.offerta_corrente) AS imp
                   FROM aste_contratti k JOIN aste a ON a.id = k.asta_id
                   -- v8.8.5 (Luca, 08/12: «questi sono gli RFA di quest'estate»): in un'RFA pareggiata firma la squadra
                   -- proprietaria, non chi ha fatto l'offerta più alta (e le aste di allora non hanno team_firma)
                   WHERE (k.team_id IS DISTINCT FROM COALESCE(a.team_firma, a.offerente_team_id)
                          AND NOT (a.tipo = 'RFA' AND a.team_firma IS NULL AND k.team_id = a.squadra_proprietaria))
                      OR k.importo IS DISTINCT FROM COALESCE(a.importo_firma, a.offerta_corrente)
                      OR k.anni IS DISTINCT FROM a.anni_contratto ORDER BY k.asta_id"""):
        out.append(v(ROSSO, "Aste", f"asta #{r['asta_id']} di {r['giocatore']}: la firma del bot aste ({_nome(r['team_id'])}, "
                                    f"{r['importo']}M, {r['anni']} anni) diversa dall'asta ({_nome(r['team'])}, {r['imp']}M, "
                                    f"{r['anni_contratto']} anni)"))
    # 🔴 squadre che non esistono
    sq = _squadre()
    for sql, cosa in (("SELECT DISTINCT offerente_team_id AS t FROM aste", "aste (in testa)"),
                      ("SELECT DISTINCT team_firma AS t FROM aste", "aste (firma)"),
                      ("SELECT DISTINCT squadra_proprietaria AS t FROM aste", "aste (RFA, proprietaria)"),
                      ("SELECT DISTINCT team_id AS t FROM aste_offerte", "offerte"),
                      ("SELECT DISTINCT team_id AS t FROM aste_contratti", "firme del bot aste")):
        strane = sorted(r["t"] for r in _q(sql) if r["t"] and r["t"] not in sq)
        if strane:
            out.append(v(ROSSO, "Aste", f"{cosa}: squadre che non esistono {', '.join(strane)}"))
    # 🟡 ferme: vincitore che non sceglie gli anni, pareggio che non si chiude
    for stato, limite, testo in (("CHIUSA", timedelta(hours=ORE_CHIUSA), f"chiusa da più di {ORE_CHIUSA} ore: il vincitore non ha scelto gli anni"),
                                 ("PAREGGIO", timedelta(days=GIORNI_PAREGGIO), f"in pareggio da più di {GIORNI_PAREGGIO} giorni")):
        for r in _q("SELECT id, giocatore, conclusa_at FROM aste WHERE stato = %s AND conclusa_at < %s ORDER BY id",
                    (stato, (ora - limite).isoformat())):
            out.append(v(GIALLO, "Aste", f"asta #{r['id']} di {r['giocatore']} {testo} (dal "
                                         f"{datetime.fromisoformat(r['conclusa_at']):%d/%m %H:%M})"))
    # 🟡 giocatore non riconosciuto
    for r in _q(f"SELECT id, giocatore FROM aste WHERE stato IN {APERTE} AND giocatore_id IS NULL ORDER BY id"):
        out.append(v(GIALLO, "Aste", f"asta #{r['id']} di {r['giocatore']}: giocatore non riconosciuto (il 10-day e i controlli "
                                     f"sul contratto non la vedono)"))
    # 🟡 in testa a più aste oltre il cap libero (offerte vincenti in corso)
    stagione = str(settings.stagione_corrente())
    for r in _q(f"""SELECT offerente_team_id AS t, SUM(offerta_corrente) AS tot, count(*) AS n FROM aste
                    WHERE stato IN {APERTE} AND offerente_team_id IS NOT NULL GROUP BY offerente_team_id"""):
        team = tm.get_team_by_id(r["t"])
        if not team:
            continue
        libero = settings.cap_limite_team(team) - db.cap_occupato_team(r["t"], stagione) + db.get_cap_anticipato(r["t"])
        if int(r["tot"]) > libero:
            out.append(v(GIALLO, "Aste", f"{_nome(r['t'])} in testa a {r['n']} aste per {r['tot']}M, ma ha {libero}M di cap libero "
                                         f"(cambiato qualcosa dopo le offerte?)"))
    # 🟡 «segui» di chi non è più nella lega
    from shared import solo_lega
    dentro = solo_lega.autorizzati()
    fuori = sorted({int(r["gm_id"]) for r in _q("SELECT DISTINCT gm_id FROM aste_watch")} - dentro)
    if fuori:
        out.append(v(GIALLO, "Aste", f"«segui» di {len(fuori)} utenti che non sono più nella lega: {', '.join(map(str, fuori))}"))
    return out


def _c_aste_file() -> list[dict]:
    """Prima della v8.7.x (aste nel file del bot aste): solo le aste scadute e ancora aperte."""
    c = _aste_db()
    if c is None:
        return []
    try:
        limite = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
        righe = [dict(r) for r in c.execute("SELECT id, tipo, giocatore, scade_at FROM aste WHERE stato = 'APERTA' AND scade_at < ?",
                                            (limite,))]
    finally:
        c.close()
    return [v(ROSSO, "Aste", f"asta {r['tipo']} #{r['id']} di {r['giocatore']}: scaduta il "
                             f"{datetime.fromisoformat(r['scade_at']):%d/%m %H:%M} e ancora aperta (il bot aste la chiude?)") for r in righe]


# ── Richieste ferme ───────────────────────────────────────────────────────────

def _c_richieste() -> list[dict]:
    from handlers.scadenze_settimana import NOMI_RICHIESTE
    out = []
    for r in _q(f"""SELECT r.*, g.nome_common FROM richieste_admin r LEFT JOIN giocatori g ON g.id = r.chiave
                    WHERE r.stato = 'aperta' AND r.creato < NOW() - INTERVAL '{GIORNI_RICHIESTE} days' ORDER BY r.creato"""):
        out.append(v(GIALLO, "Richieste ferme", f"{NOMI_RICHIESTE.get(r['tipo'], r['tipo'])} di {r['nome_common'] or r['chiave']} "
                                                f"({_nome(r['team_id'])}) aperta dal {r['creato']:%d/%m}: a 7 giorni scade"))
    from handlers.trade_comune import _trade_label
    for t in _q(f"""SELECT * FROM trade WHERE stato IN ('proposta', 'in_approvazione')
                    AND aggiornato < NOW() - INTERVAL '{GIORNI_RICHIESTE} days' ORDER BY aggiornato"""):
        cosa = "in voto tra i GM (a 7 giorni scade)" if t["stato"] == "proposta" else "in attesa degli admin (a 7 giorni il promemoria)"
        out.append(v(GIALLO, "Richieste ferme", f"trade {_trade_label(t)} {cosa} dal {t['aggiornato']:%d/%m}"))
    return out


# ── Tecnico ───────────────────────────────────────────────────────────────────

# job: (ore massime dall'ultima volta, solo in regular season e playoff)
JOB = {"main:backup": (14, False), "main:bref": (26, True), "sync_nba": (26, False), "calcolo": (26, True),
       "primo_controllo": (26, True), "controllo_notte": (26, True)}


def segna_job(nome: str) -> None:
    """Il job `nome` del bot principale ha girato (stessa tabella dei job di loucabot). Non solleva."""
    try:
        db._q("""INSERT INTO job_eseguiti (nome, ultimo) VALUES (%s, NOW())
                 ON CONFLICT (nome) DO UPDATE SET ultimo = EXCLUDED.ultimo""", (nome,))
    except Exception as err:
        logger.warning("job_eseguiti %s: %s", nome, err)


def _c_tecnico() -> list[dict]:
    out = []
    for r in _q("SELECT count(*) AS n, min(created_at) AS da FROM gas_sync_queue HAVING min(created_at) < NOW() - INTERVAL '1 hour'"):
        out.append(v(ROSSO, "Tecnico", f"coda del foglio Google: {r['n']} sincronizzazioni in attesa dal {r['da']:%d/%m %H:%M}"))
    if _esiste("job_eseguiti"):
        ultimi = {r["nome"]: r["ultimo"] for r in _q("SELECT nome, ultimo FROM job_eseguiti")}
        ora, rs = datetime.now(timezone.utc), _in_rs()
        for nome, (ore, solo_rs) in JOB.items():
            if (solo_rs and not rs) or nome not in ultimi:
                continue
            if ultimi[nome] < ora - timedelta(hours=ore):
                out.append(v(ROSSO if nome == "main:backup" else GIALLO, "Tecnico",
                             f"job «{nome}»: l'ultima volta il {ultimi[nome]:%d/%m %H:%M} (doveva girare almeno ogni {ore} ore)"))
    for r in _q("""SELECT nome_norm, string_agg(nome_common || ' #' || id, ', ' ORDER BY id) AS chi FROM giocatori
                   WHERE nome_norm IS NOT NULL AND nome_norm <> '' GROUP BY nome_norm HAVING count(*) > 1"""):
        out.append(v(GIALLO, "Tecnico", f"giocatori doppi? {r['chi']}"))
    if _esiste("aste") and _esiste("aste_offerte"):       # v8.8.4: il contatore degli id delle aste (mai un id già usato)
        for tab in ("aste", "aste_offerte", "aste_contratti"):
            r = db._q(f"""SELECT (SELECT COALESCE(MAX(id), 0) FROM {tab}) AS m,
                                 (SELECT CASE WHEN is_called THEN last_value ELSE last_value - 1 END
                                  FROM {db._qval(f"SELECT pg_get_serial_sequence('{tab}', 'id')")}) AS usato""", one=True)
            if r and r["usato"] is not None and int(r["usato"]) < int(r["m"]):
                out.append(v(ROSSO, "Tecnico", f"{tab}: il contatore degli id è a {r['usato']} ma l'id più alto è {r['m']} "
                                               f"(la prossima riga prenderebbe un id già usato)"))
    for tab in ("contratti", "cambi_ruolo", "transazioni", "rookie", "dpe"):
        n = db._qval(f"SELECT count(*) FROM {tab} x WHERE x.giocatore_id IS NOT NULL "
                     f"AND NOT EXISTS (SELECT 1 FROM giocatori g WHERE g.id = x.giocatore_id)")
        if n:
            out.append(v(ROSSO, "Tecnico", f"{tab}: {n} righe di giocatori che non esistono più"))
    return out


CONTROLLI = (_c_coerenza, _c_movimenti_senza_registro, _c_firme_aste, _c_ruoli, _c_contratti, _c_roster, _c_pick,
             _c_partite, _c_aste, _c_richieste, _c_tecnico)


def controlla() -> list[dict]:
    voci = []
    for f in CONTROLLI:
        try:
            voci += f()
        except Exception as err:
            logger.warning("Salute, %s: %s", f.__name__, err)
            voci.append(v(GIALLO, "Tecnico", f"controllo {f.__name__.removeprefix('_c_')} non riuscito: {err}"))
    return voci


def testo(voci: list[dict], titolo: str, extra: list[str] = ()) -> str:
    rossi = sum(x["liv"] == ROSSO for x in voci)
    gialli = len(voci) - rossi
    righe = [f"🩺 <b>{titolo}</b> — {ROSSO} {rossi} · {GIALLO} {gialli}"]
    for s in SEZIONI:
        qui = [x for x in voci if x["sez"] == s]
        if qui:
            righe += ["", f"<b>{s}</b>"] + [f"{x['liv']} {html.escape(x['testo'], quote=False)}"
                                            for x in sorted(qui, key=lambda x: x["liv"] != ROSSO)]
    righe += list(extra)
    if not voci and not extra:
        righe.append("Tutto a posto ✅")
    return "\n".join(righe)


# ── prova di ripristino del backup (il lunedì) ────────────────────────────────

TABELLE_PROVA = ("giocatori", "contratti", "transazioni", "pick", "cambi_ruolo", "registro_azioni")
# gli errori che anche il ripristino vero ignora (docs/RECOVERY.md): il client di pg_dump più nuovo del server
# (transaction_timeout) e i ruoli che sul server di prova potrebbero non esserci (dashboard)
ERRORI_INNOCUI = ('unrecognized configuration parameter "transaction_timeout"', 'ERROR:  role "')
DB_PROVA = "fb_prova_ripristino"


def prova_ripristino() -> tuple[bool, str]:
    """Fa il backup come quello vero, lo ripristina in un database a parte (DB_PROVA), confronta le righe delle tabelle
    principali e lo cancella. (riuscita, riga per il messaggio)."""
    import subprocess, tempfile, zipfile, io
    from urllib.parse import urlsplit, urlunsplit
    import scheduler
    zbytes = scheduler._crea_backup_zip()
    mb = len(zbytes) / 1024 / 1024
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    sql = z.read("db/fantabasket.sql")
    vivi = {t: int(db._qval(f"SELECT count(*) FROM {t}") or 0) for t in TABELLE_PROVA}
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        pg_pass = open(os.environ.get("PG_PASSWORD_FILE", "/run/secrets/pg_password")).read().strip()
        url = f"postgresql://fantabasket:{pg_pass}@postgres:5432/fantabasket"
    u = urlsplit(url)
    url_prova = urlunsplit((u.scheme, u.netloc, "/" + DB_PROVA, u.query, u.fragment))
    url_postgres = urlunsplit((u.scheme, u.netloc, "/postgres", u.query, u.fragment))

    def psql(dove, *argomenti, ferma=True):
        return subprocess.run(["psql", dove, *(["-v", "ON_ERROR_STOP=1"] if ferma else []), "-q", *argomenti],
                              capture_output=True, text=True)
    try:
        r = psql(url_postgres, "-c", f"DROP DATABASE IF EXISTS {DB_PROVA}")
        r = r if r.returncode else psql(url_postgres, "-c", f"CREATE DATABASE {DB_PROVA}")
        if r.returncode:
            return False, f"{ROSSO} prova di ripristino: non riesco a creare il database di prova ({r.stderr.strip()[:200]})"
        with tempfile.NamedTemporaryFile(suffix=".sql") as f:
            f.write(sql)
            f.flush()
            # come il ripristino vero (docs/RECOVERY.md): senza fermarsi al primo errore, perché alcuni sono innocui
            r = psql(url_prova, "-f", f.name, ferma=False)
        errori = [x for x in r.stderr.splitlines() if "ERROR:" in x and not any(i in x for i in ERRORI_INNOCUI)]
        if r.returncode or errori:
            return False, (f"{ROSSO} prova di ripristino: il backup NON si ripristina bene "
                           f"({'; '.join(errori[:3]) or r.stderr.strip()[:300]})")
        diversi = []
        for t, n in vivi.items():
            r = psql(url_prova, "-At", "-c", f"SELECT count(*) FROM {t}")
            m = int(r.stdout.strip() or -1) if not r.returncode else -1
            # chi scrive mentre si fa il backup (il registro) può avere qualche riga in più adesso: solo meno è strano
            if m < 0 or m > n or (n - m) > max(2, n // 100):
                diversi.append(f"{t} {m} su {n}")
        import scheduler as _sch
        if "db/aste.db" not in z.namelist() and _sch.aste_db() is not None:
            diversi.append("aste.db non c'è")
        if diversi:
            return False, f"{ROSSO} prova di ripristino: il backup si apre ma le righe non tornano ({'; '.join(diversi)})"
        return True, (f"✅ Prova di ripristino del backup riuscita ({mb:.1f} MB"
                      + (", vicino al limite di 50 MB di Telegram" if mb > 40 else "") + "): "
                      + ", ".join(f"{t} {n}" for t, n in vivi.items()))
    except Exception as err:
        return False, f"{ROSSO} prova di ripristino non riuscita: {err}"
    finally:
        psql(url_postgres, "-c", f"DROP DATABASE IF EXISTS {DB_PROVA}")


# ── job e comando ─────────────────────────────────────────────────────────────

def oggi_roma():
    return datetime.now(timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo("Europe/Rome")).date()


async def job_salute(context: ContextTypes.DEFAULT_TYPE):
    """Ogni notte: i 🔴 al dev se ce ne sono. Il lunedì il riepilogo della settimana: 🔴, 🟡 e la prova di ripristino."""
    import asyncio
    from shared.messaggi import manda_lungo
    try:
        voci = await asyncio.to_thread(controlla)
        dev = settings.dev_id()
        lunedi = oggi_roma().weekday() == 0
        logger.info("Salute: %d voci (%d rosse).", len(voci), sum(x["liv"] == ROSSO for x in voci))
        if not dev:
            return
        if lunedi:
            ok, riga = await asyncio.to_thread(prova_ripristino)
            await manda_lungo(context.bot, dev, testo(voci, "Salute del database · la settimana", ["", riga]), "salute")
        elif any(x["liv"] == ROSSO for x in voci):
            await manda_lungo(context.bot, dev, testo([x for x in voci if x["liv"] == ROSSO], "Salute del database"), "salute")
    except Exception as err:
        from handlers.helpers import log_job_error
        await log_job_error(context, "job_salute", err)


async def cmd_dev_salute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != settings.dev_id():
        return
    import asyncio
    from shared.messaggi import manda_lungo
    msg = await update.effective_message.reply_text("🩺 Controllo in corso…")
    voci = await asyncio.to_thread(controlla)
    extra = []
    if context.args and context.args[0].lower().startswith("ripr"):
        ok, riga = await asyncio.to_thread(prova_ripristino)
        extra = ["", riga]
    try:
        await msg.delete()
    except Exception:
        ingoiato()
    await manda_lungo(update.get_bot(), update.effective_chat.id, testo(voci, "Salute del database", extra), "salute")


def get_handlers() -> list:
    return [CommandHandler("dev_salute", cmd_dev_salute)]
