"""
La scheda di un giocatore (/player, v5.4.0 in loucabot; v7.3.0 in shared/, anche nel bot principale, Luca 09/11):
dove gioca nella realtà e nel fantabasket, con la media e le statistiche della stagione. Solo lettura: anagrafica
e contratti del bot principale, tabellini, roster e infortunati di ESPN già nel database (niente richieste a ESPN).

- NBA: squadra dei roster ESPN di adesso (se no quella dell'ultimo tabellino), status dall'ultimo
  snapshot degli infortunati (assente = sano), prossima partita.
- Fantabasket (Luca, 23/10): posizioni eleggibili sempre; se firmato squadra, ruolo della stagione
  (o la dichiarazione aperta) e stato del contratto (importo × anni rimasti e fino a quando, rookie,
  10-day, DPE, x0 e RFA); se no free agent o diritti rookie di chi.
- Stagione: partite di regular season e play-in che contano (come la media del calcolo: uno 0 con
  0 minuti no), media dei fantapunti (esatta, v8.5.1: l'ottavo solo nei punteggi), medie per partita e percentuali al tiro, media delle ultime 5.
- Ultime 5 partite.
Con più giocatori dallo stesso nome, bottoni (callback pl:<id>). I comandi li fa `handlers(scheda)`: ogni bot
passa la sua scheda (klra in loucabot la sostituisce per aggiungere il sistema).
"""
from datetime import datetime
import html
import logging
import os

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K

from shared import lettura as L
from shared.parole_nome import senza_apici as PN_senza
from shared.numeri import testo as tp
from shared import non_ufficiale as NU          # v7.41.0: in klra i fantapunti del sistema (fuori, quelli della lega)

logger = logging.getLogger(__name__)

def scadenza_diritti(r: dict, stagione: str) -> str:
    """Quando scadono i diritti di una 2nd non firmata (regolamento, come il bot principale:
    database.info_scadenza_diritti): 10 giorni prima della trade deadline della stagione dopo
    quella del draft. Con la deadline in globals (`trade_deadline`) la data, se no la regola
    (Luca, 23/10: prima si leggeva rookie.scadenza_diritti, un campo vecchio e sbagliato).
    "" per le prime scelte (i diritti non scadono così)."""
    from datetime import date, timedelta
    try:
        if int(r.get("round") or 0) != 2 or not r.get("anno_draft"):
            return ""
        anno_scade = int(r["anno_draft"]) + 1                 # la stagione in cui scadono (2026 → 2027-28)
    except (TypeError, ValueError):
        return ""
    stag = lambda y: f"{y}-{str(y + 1)[-2:]}"
    dl = L.globali().get("trade_deadline")
    if dl and int(stagione) == anno_scade:
        try:
            return f"scadono il {date.fromisoformat(dl) - timedelta(days=10):%d/%m/%Y}, 10 giorni prima della trade deadline"
        except ValueError:
            pass
    if int(stagione) > anno_scade:
        return "scaduti: li chiude un admin"
    return f"scadono 10 giorni prima della trade deadline del {stag(anno_scade)}"


ANNO_BOT = "2026"            # prima stagione del bot
NOTA_FIRMA_FINO_AL = 2028    # fino a quando /player spiega l'anno di firma dei contratti di prima del bot
NOTA_FIRMA = ("Il bot è nato nel 2026: i contratti firmati prima risultano firmati nel 2026-27, "
              "anche se la firma vera è di una stagione precedente.")
TIPI = (2, 5)          # regular season e play-in, come la media della stagione


ROMANI = {1: "I", 2: "II", 3: "III", 4: "IV"}


def draft(gid: int, stagione: str, firmato: bool) -> str:
    """Il draft di un rookie (v7.9.2, Luca 14/11), per chi ha il contratto rookie (`firmato`) o i diritti:
    «Draft 2025 · 1° giro, pick 5 · scelto da Squadra A con la pick di Squadra B · scala: II anno su IV». Chi l'ha scelto dalla
    pick usata (tabella pick: chi l'aveva al draft, e di chi era in origine), se si trova: rookie.team_id cambia con le
    trade dei diritti. Il punto della scala solo per i firmati. "" se nella tabella rookie non c'è."""
    r = L.q(f"""SELECT round, pick_numero, anno_draft, anno_firma, pick_id FROM rookie WHERE giocatore_id = %s
                AND {'firmato' if firmato else 'NOT firmato AND NOT diritti_scaduti'} ORDER BY id DESC LIMIT 1""", (gid,), one=True)
    if not r or not r.get("anno_draft"):
        return ""
    t = f"Draft {r['anno_draft']} · {r['round']}° giro, pick {r['pick_numero']}"
    pk = (L.q("SELECT proprietario_orig, proprietario_att FROM pick WHERE id = %s", (r["pick_id"],), one=True)   # v7.36.0
          if r.get("pick_id") else
          L.q("""SELECT proprietario_orig, proprietario_att FROM pick WHERE anno = %s AND round = %s AND numero_scelta = %s
                 ORDER BY id LIMIT 1""", (str(r["anno_draft"]), r["round"], r["pick_numero"]), one=True))
    if pk:
        t += f" · scelto da {L.nome(pk['proprietario_att'])}"
        if pk["proprietario_orig"] != pk["proprietario_att"]:
            t += f" con la pick di {L.nome(pk['proprietario_orig'])}"
    if firmato and r.get("anno_firma"):
        try:
            k = int(stagione) - int(r["anno_firma"]) + 1
        except (TypeError, ValueError):
            k = 0
        if k in ROMANI:
            t += f" · scala: {ROMANI[k]} anno su IV"
    return t


def e(x) -> str:
    return html.escape(str(x), quote=False)


def cerca(testo: str) -> list[dict]:
    """Giocatori dell'anagrafica col nome indicato (anche senza id ESPN), prima quelli a roster. Tra apici solo il
    nome esatto (v7.25.0)."""
    import difflib
    from shared.parole_nome import senza_apici
    n = L.norm(senza_apici(testo))
    if not n:
        return []
    tutti = L.q("""SELECT g.id, g.nome_common, g.espn_id,
                           EXISTS (SELECT 1 FROM contratti c WHERE c.giocatore_id = g.id AND c.attivo) AS a_roster
                    FROM giocatori g""", many=True) or []
    from shared import parole_nome as PN               # anche con le parole in un altro ordine (Luca, 31/10)
    ordine = lambda g: (not g["a_roster"], g["espn_id"] is None, g["nome_common"])
    v = PN.verbatim(testo)
    if v is not None:                                  # v7.25.0: tra apici, solo quel nome esatto
        return sorted([g for g in tutti if PN.identico(v, g["nome_common"])], key=ordine)
    esatti = [g for g in tutti if L.norm(g["nome_common"]) == n or PN.stesse_parole(testo, g["nome_common"])]
    trovati = esatti or [g for g in tutti if n in L.norm(g["nome_common"]) or PN.contiene_parole(testo, g["nome_common"])]
    if not trovati:
        nomi = {PN.ordinata(g["nome_common"]): g for g in tutti}
        trovati = [nomi[x] for x in difflib.get_close_matches(PN.ordinata(testo), list(nomi), n=5, cutoff=0.75)]
    return sorted(trovati, key=ordine)                 # tutti: i «Quale?» vanno a pagine (v7.25.0)


def _pct(fatti: int, tentati: int) -> str:
    return f"{100 * fatti / tentati:.1f}%".replace(".", ",") if tentati else "—"


def _media(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def eta(nato, oggi=None) -> int:
    from zoneinfo import ZoneInfo
    oggi = oggi or datetime.now(ZoneInfo("Europe/Rome")).date()
    return oggi.year - nato.year - ((oggi.month, oggi.day) < (nato.month, nato.day))


def partite_squadra(tab: list[dict], sq_ora: str | None, stagione: str, atleta: str | None = None) -> list[dict]:
    """Le partite finite delle sue squadre NBA nella stagione, mentre era in quella squadra: la prima
    dall'inizio della stagione, le altre dal giorno dopo l'ultima partita con la squadra prima, e mai prima
    dell'arrivo visto nei roster ESPN (nba_movimenti: firmato a stagione in corso); quella di adesso fino a
    oggi. [{espn_id, data_et, casa, trasferta, squadra}] in ordine."""
    tratti = []                                  # [(squadra, prima data, ultima data)] in ordine
    for r in tab:
        if tratti and tratti[-1][0] == r["squadra"]:
            tratti[-1][2] = r["data_et"]
        else:
            tratti.append([r["squadra"], r["data_et"], r["data_et"]])
    if sq_ora and (not tratti or tratti[-1][0] != sq_ora):
        tratti.append([sq_ora, None, None])
    if not tratti:
        return []
    arrivi = {}
    if atleta:
        for m in L.q("SELECT giorno, a FROM nba_movimenti WHERE atleta = %s AND a IS NOT NULL ORDER BY giorno",
                      (atleta,), many=True) or []:
            arrivi.setdefault(m["a"], []).append(m["giorno"])
    out = []
    for i, (sq, da, al) in enumerate(tratti):
        dal = None if i == 0 else tratti[i - 1][2]
        arrivo = [d for d in arrivi.get(sq, []) if da is None or d <= da]
        arrivato = arrivo[-1] if arrivo else None
        if arrivo:                               # entrato nel roster quel giorno: le partite da lì (comprese)
            from datetime import timedelta
            prima = arrivo[-1] - timedelta(days=1)
            dal = max(dal, prima) if dal else prima
        ultimo = i == len(tratti) - 1 and sq == sq_ora
        righe = L.q("""SELECT espn_id, data_et, casa, trasferta FROM nba_partite
                        WHERE stagione = %s AND tipo = ANY(%s) AND stato = 'STATUS_FINAL' AND %s IN (casa, trasferta)
                          AND (%s::date IS NULL OR data_et > %s) AND (%s::date IS NULL OR data_et <= %s)
                        ORDER BY inizio""",
                     (stagione, list(TIPI), sq, dal, dal, None if ultimo else al, None if ultimo else al), many=True) or []
        out += [{**x, "squadra": sq, "arrivato": arrivato} for x in righe]
    return out


def testo_su(partite: list[dict]) -> str:
    """« su 8 della squadra» · « su 8 da quando è a NYK (dal 12/12)» · « su 15 (BOS poi NYK)» (Luca, 26/10)."""
    if not partite:
        return ""
    squadre = []
    for p in partite:
        if not squadre or squadre[-1] != p["squadra"]:
            squadre.append(p["squadra"])
    if len(squadre) > 1:
        return f" su {len(partite)} ({' poi '.join(e(x) for x in squadre)})"
    if partite[0].get("arrivato"):
        return f" su {len(partite)} da quando è a {e(squadre[0])} (dal {partite[0]['arrivato']:%d/%m})"
    return f" su {len(partite)} della squadra"


def ultime(tab: list[dict], partite: list[dict], quante: int = 5) -> list[str]:
    """Le ultime partite: giocate, «non è entrato», e quelle saltate (assente dal tabellino), di fila in una
    riga sola (Luca, 25/10). Una serie di saltate conta come una voce."""
    sue = {r["partita"]: r for r in tab}
    voci = []                                    # in ordine: ("r", riga) o ("s", [partite saltate di fila])
    viste = set()
    for p in partite:
        viste.add(p["espn_id"])
        if p["espn_id"] in sue:
            voci.append(("r", sue[p["espn_id"]]))
        elif voci and voci[-1][0] == "s":
            voci[-1][1].append(p)
        else:
            voci.append(("s", [p]))
    for r in tab:                                # tabellini fuori dalle partite trovate (es. play-in): restano
        if r["partita"] not in viste:
            voci.append(("r", r))
    voci.sort(key=lambda v: (v[1]["data_et"] if v[0] == "r" else v[1][0]["data_et"]))
    out = []
    for tipo, x in voci[-quante:]:
        if tipo == "s":
            if len(x) == 1:
                p = x[0]
                dove, avv = ("vs", p["trasferta"]) if p["squadra"] == p["casa"] else ("@", p["casa"])
                out.append(f"• {p['data_et']:%d/%m} {dove} {e(avv)}: <i>saltata</i>")
            else:
                out.append(f"• dal {x[0]['data_et']:%d/%m} al {x[-1]['data_et']:%d/%m}: <i>{len(x)} partite saltate</i>")
            continue
        r = x
        avv = r["trasferta"] if r["squadra"] == r["casa"] else r["casa"]
        dove = "vs" if r["squadra"] == r["casa"] else "@"
        if not L.conta(r):
            out.append(f"• {r['data_et']:%d/%m} {dove} {e(avv)}: non è entrato")
            continue
        out.append(f"• {r['data_et']:%d/%m} {dove} {e(avv)}: {r['minuti']}′ · {r['pts']} pt · {r['oreb'] + r['dreb']} rb · "
                   f"{r['ast']} as → <b>{tp(NU.fp(r))}</b>")
    return out


def anno_prima(gid: int, stagione: str) -> str | None:
    """La media della stagione prima da Basketball-Reference (Luca, 26/10): l'ultima riga di bref di
    quella stagione (bref numera col secondo anno: la stagione 2026-27 della lega è la 2027, quella prima
    la 2026), dal nome di bref dell'anagrafica (o dal nome comune). Fantamedia coi pesi della lega."""
    try:
        r = L.q("""SELECT b.* FROM giocatori g
                    JOIN bref_stats b ON lower(b.nome_bref) IN (lower(g.nome_bref), lower(g.nome_common))
                    WHERE g.id = %s AND b.stagione = %s AND b.fantamedia IS NOT NULL
                    ORDER BY b.timestamp DESC LIMIT 1""", (gid, str(int(stagione))), one=True)
    except Exception:                            # tabelle del bot principale che mancano (prove, database vuoto)
        return None
    if not r:
        return None
    a = int(stagione)
    return (f"🗓️ Stagione {a - 1}-{str(a)[-2:]}: media <b>{tp(NU.fm_bref(r))}</b> fantapunti"
            + (f" in {r['g']} partite" if r.get("g") else "") + " <i>(Basketball-Reference)</i>")


FONTE = "<i>Dati NBA: tabellini, roster e infortunati di ESPN.</i>"


ULTIME_MEDIA = 5        # partite giocate per la «media delle ultime» (v87)

GIORNI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def prossima_partita(sq: str, ora: datetime | None = None) -> str:
    """v7.1.0 (Luca, 05/11): la prossima partita NBA della sua squadra, con avversario, casa/trasferta, giorno e ora
    italiana e la giornata del fantabasket in cui cade. "" se non ce n'è in calendario."""
    from datetime import timezone
    from zoneinfo import ZoneInfo
    ora = ora or datetime.now(timezone.utc)
    p = L.q("""SELECT * FROM nba_partite WHERE (casa = %s OR trasferta = %s) AND inizio > %s
                  AND stato NOT IN ('STATUS_FINAL', 'STATUS_POSTPONED', 'STATUS_CANCELED')
                ORDER BY inizio LIMIT 1""", (sq, sq, ora), one=True)
    if not p:
        return ""
    casa = p["casa"] == sq
    avv = p["trasferta"] if casa else p["casa"]
    t = p["inizio"].astimezone(ZoneInfo("Europe/Rome"))
    gg = L.q("SELECT numero FROM lega_giornate WHERE stagione = %s AND dal <= %s AND al >= %s LIMIT 1",
              (L.stagione(), p["data_et"], p["data_et"]), one=True)
    return (f"📅 Prossima: {'vs' if casa else '@'} <b>{e(avv)}</b>, {GIORNI[t.weekday()]} {t:%d/%m} ore {t:%H:%M}"
            + (f" · giornata {gg['numero']}" if gg else ""))


def scheda(gid: int) -> str:
    s = L.stagione()
    g = L.q("SELECT id, nome_common, espn_id, data_nascita FROM giocatori WHERE id = %s", (gid,), one=True)
    if not g:
        return "Giocatore non trovato."
    righe = [f"🏀 <b>{e(g['nome_common'])}</b>"]
    if g.get("data_nascita"):                    # data di nascita ed età (Luca, 25/10)
        righe.append(f"🎂 {g['data_nascita']:%d/%m/%Y} ({eta(g['data_nascita'])} anni)")
    righe.append("")
    a = g["espn_id"]

    # ── NBA ──
    if a:
        sq = (L.squadre_roster([a]).get(a) or L.ultima_squadra([a], "9999-12-31").get(a))
        ultimo = L.q("SELECT MAX(preso) AS p FROM nba_infortuni", one=True)
        inf = None
        if ultimo and ultimo["p"]:
            inf = L.q("SELECT stato, dettaglio FROM nba_infortuni WHERE atleta = %s AND preso = %s", (a, ultimo["p"]), one=True)
        stato = f" · 🩹 {e(inf['stato'])}" + (f" <i>({e(inf['dettaglio'][:80])})</i>" if inf.get("dettaglio") else "") if inf else ""
        righe.append(f"🇺🇸 NBA: <b>{e(sq) if sq else 'senza squadra'}</b>{stato}")
        pp = prossima_partita(sq) if sq else ""
        if pp:
            righe.append(pp)
    else:
        righe.append("🇺🇸 NBA: <i>non abbinato a ESPN (niente statistiche)</i>")

    # ── fantabasket (Luca, 23/10): posizioni eleggibili sempre; se firmato ruolo e stato del contratto ──
    def _q1(sql, params):
        try:
            return L.q(sql, params, one=True)
        except Exception:                      # tabella del bot principale che manca (prove, database vuoto)
            return None
    pos = _q1("SELECT posizioni FROM posizioni_attuali WHERE giocatore_id = %s", (gid,))
    eleg = [r for r in ("PG", "SG", "SF", "PF", "C") if r in set(((pos or {}).get("posizioni") or "").split(","))]
    righe.append("📋 Posizioni eleggibili: " + (f"<b>{', '.join(eleg)}</b>" if eleg else "<i>non registrate</i>"))
    c = L.q("""SELECT c.*, (SELECT r.ruolo FROM ruolo_attuale r WHERE r.giocatore_id = c.giocatore_id AND r.stagione = %s LIMIT 1) AS ruolo,
                       (SELECT d.importo_dpe FROM dpe d WHERE d.giocatore_id = c.giocatore_id AND d.team_id = c.team_id
                         AND d.stagione = %s LIMIT 1) AS importo_dpe
                FROM contratti c WHERE c.giocatore_id = %s AND c.attivo LIMIT 1""", (s, s, gid), one=True)
    if c:
        righe.append(f"🏆 Fantabasket: <b>{e(L.nome(c['team_id']))}</b>")
        # ruolo della stagione, o la dichiarazione ancora aperta
        pend = _q1("SELECT scadenza FROM ruoli_pendenti WHERE giocatore_id = %s AND team_id = %s AND stato = 'aperta' LIMIT 1",
                   (gid, c["team_id"]))
        if c.get("ruolo"):
            righe.append(f"🎽 Ruolo: <b>{e(c['ruolo'])}</b>")
        elif pend:
            righe.append(f"🎽 Ruolo: <i>da dichiarare entro {pend['scadenza'].astimezone(__import__('zoneinfo').ZoneInfo('Europe/Rome')):%d/%m %H:%M}</i>")
        else:
            righe.append("🎽 Ruolo: <i>non ancora ufficiale</i>")
        # stato del contratto
        anni = int(c["anni_originali"]) - (int(s) - int(c["stagione_firma"]))
        fine = int(c["stagione_firma"]) + int(c["anni_originali"]) - 1
        stagione_txt = lambda y: f"{y}-{str(y + 1)[-2:]}"
        if c["tipo"] == "10day":
            contratto = "10-day" + (f", firmato il {c['firmato_at']:%d/%m}" if c.get("firmato_at") else "")
        elif anni <= 0:
            rfa = _q1("SELECT 1 AS x FROM rfa_dichiarati WHERE contratto_id = %s AND stato = 'attiva'", (c["id"],))
            contratto = (f"{c['importo']}M, contratto finito (x0)" + (" · dichiarato RFA" if rfa else
                         " · a fine stagione la squadra può dichiararlo RFA"))
        else:
            contratto = (f"{c['importo']}M × {anni} {'anno' if anni == 1 else 'anni'} rimasti (fino al {stagione_txt(fine)}; "
                         f"firmato nel {stagione_txt(int(c['stagione_firma']))} per {c['anni_originali']})")
        if c["tipo"] == "rookie":
            contratto += " · contratto rookie"
        if c.get("importo_dpe") is not None:
            contratto += f" · 🏥 DPE quest'anno (pesa {c['importo_dpe']}M)"
        righe.append(f"📝 Contratto: {e(contratto)}")
        dr_t = draft(gid, s, True) if c["tipo"] == "rookie" else ""
        if dr_t:
            righe.append(e(dr_t))
        # il bot è nato nel 2026: i contratti firmati prima risultano firmati nel 2026-27 (Luca, 23/10;
        # la nota serve finché ci sono in giro contratti di prima, cioè fino al 2028)
        if c["tipo"] != "10day" and str(c["stagione_firma"]) == ANNO_BOT and datetime.now().year <= NOTA_FIRMA_FINO_AL:
            righe.append(f"<i>{NOTA_FIRMA}</i>")
    else:
        diritti = _q1("""SELECT team_id, round, anno_draft FROM rookie WHERE giocatore_id = %s AND NOT firmato
                         AND NOT diritti_scaduti ORDER BY id DESC LIMIT 1""", (gid,))
        if diritti:
            scad = scadenza_diritti(diritti, s)
            righe.append(f"🏆 Fantabasket: <b>svincolato</b>, diritti rookie di <b>{e(L.nome(diritti['team_id']))}</b>"
                         + (f" ({scad})" if scad else ""))
            dr_t = draft(gid, s, False)
            if dr_t:
                righe.append(e(dr_t))
        else:
            righe.append("🏆 Fantabasket: <b>svincolato</b> (free agent)")

    if not a:
        return "\n".join(righe)

    # ── stagione ──
    tab = L.q("""SELECT t.*, p.data_et, p.casa, p.trasferta FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE t.atleta = %s AND p.stagione = %s AND p.tipo = ANY(%s) ORDER BY p.inizio""",
               (a, s, list(TIPI)), many=True) or []
    contano = [r for r in tab if L.conta(r)]
    partite = partite_squadra(tab, L.squadre_roster([a]).get(a), s, a)
    su = testo_su(partite)
    righe.append("")
    prima = anno_prima(gid, s)
    if not contano:
        righe.append(f"📊 Stagione {e(s)}: nessuna partita giocata{su}" + (f" ({len(tab)} a referto senza entrare)" if tab else ""))
        if prima:
            righe.append(prima)
        if partite:
            righe += ["", "<b>Ultime partite</b>"] + ultime(tab, partite)
        return "\n".join(righe + ["", FONTE])
    n = len(contano)
    tot = {k: sum(int(r[k]) for r in contano) for k in ("minuti", "pts", "oreb", "dreb", "ast", "stl", "blk", "tov",
                                                       "fgm", "fga", "tpm", "tpa", "ftm", "fta")}
    media_fp = sum(NU.fp(r) for r in contano) / n
    righe += [f"📊 <b>Stagione {e(s)}</b>: {n} partite{su} · media <b>{tp(media_fp)}</b> fantapunti",
              f"{_media(tot['minuti'] / n)} min · {_media(tot['pts'] / n)} punti · {_media((tot['oreb'] + tot['dreb']) / n)} rimbalzi "
              f"· {_media(tot['ast'] / n)} assist · {_media(tot['stl'] / n)} recuperi · {_media(tot['blk'] / n)} stoppate "
              f"· {_media(tot['tov'] / n)} perse",
              f"Tiro {_pct(tot['fgm'], tot['fga'])} · da tre {_pct(tot['tpm'], tot['tpa'])} · liberi {_pct(tot['ftm'], tot['fta'])}"]
    # media delle ultime 5 giocate (Luca, 09/11): solo se ne ha giocate più di 5, se no è la media della stagione
    if n > ULTIME_MEDIA:
        recenti = contano[-ULTIME_MEDIA:]
        righe.append(f"📈 Ultime {ULTIME_MEDIA} giocate: media <b>{tp(sum(NU.fp(r) for r in recenti) / ULTIME_MEDIA)}</b> fantapunti"
                     f" · {_media(sum(int(r['minuti']) for r in recenti) / ULTIME_MEDIA)} min")
    if prima:
        righe.append(prima)

    # ── ultime 5 ──
    righe += ["", "<b>Ultime partite</b>"] + ultime(tab, partite)
    return "\n".join(righe + ["", FONTE])


def foto(gid: int) -> str | None:
    g = L.q("SELECT espn_id FROM giocatori WHERE id = %s", (gid,), one=True)
    return L.foto(g["espn_id"]) if g and g.get("espn_id") else None


def immagine(gid: int, f: str) -> bytes:
    """La foto ESPN (trasparente) su uno sfondo viola 640×420 col nome (foto_player.typ): su
    Telegram una PNG trasparente può uscire su fondo nero, e una foto piccola si vede sgranata."""
    import json
    import typst
    g = L.q("SELECT nome_common, espn_id FROM giocatori WHERE id = %s", (gid,), one=True) or {}
    sq = L.squadre_roster([g.get("espn_id")]).get(g.get("espn_id")) if g.get("espn_id") else None
    c = L.q("SELECT team_id FROM contratti WHERE giocatore_id = %s AND attivo LIMIT 1", (gid,), one=True)
    sotto = " · ".join(x for x in (sq or "", L.nome(c["team_id"]) if c else "") if x)
    tpl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "foto_player.typ")
    return typst.compile(tpl, root="/", format="png", ppi=144,
                         sys_inputs={"dati": json.dumps({"foto": os.path.abspath(f), "nome": g.get("nome_common", ""),
                                                          "sotto": sotto}, ensure_ascii=False)})


# ── /player in immagine (v7.7.0, Luca 13/11) ─────────────────────────────────────

INF_BREVE = {"Out": "OUT", "Doubtful": "D", "Questionable": "Q", "Day-To-Day": "DTD", "Probable": "PROB", "Suspension": "SOSP"}


def _piano(t: str) -> str:
    """Il testo HTML delle righe di sempre senza tag né entità, per l'immagine."""
    import re
    return html.unescape(re.sub(r"<[^>]+>", "", t or ""))


def _num(x: float) -> str:
    return tp(x)        # v8.5.1 (Luca, 07/12): le medie esatte, l'ottavo solo nei punteggi


def dati_scheda(gid: int, foto_di=None) -> dict | None:
    """I dati dell'immagine di /player (giocatore.typ): le stesse cose della scheda in testo."""
    s = L.stagione()
    g = L.q("SELECT id, nome_common, nome_bref, espn_id, data_nascita FROM giocatori WHERE id = %s", (gid,), one=True)
    if not g:
        return None
    a = g["espn_id"]
    f = (foto_di or foto)(gid)
    d = {"nome": g["nome_common"], "iniziali": "".join(x[0] for x in g["nome_common"].split()[:2]).upper(),
         "foto": os.path.abspath(f) if f else "", "stagione": f"{s}-{str(int(s) + 1)[-2:]}",
         "nascita": f"🎂 {g['data_nascita']:%d/%m/%Y} · {eta(g['data_nascita'])} anni" if g.get("data_nascita") else "",
         "nba": "", "status": "", "status_k": "", "status_det": "", "prossima": "", "espn": bool(a)}

    def _q1(sql, params):
        try:
            return L.q(sql, params, one=True)
        except Exception:                      # tabella del bot principale che manca (prove, database vuoto)
            return None

    # ── NBA ──
    if a:
        sq = (L.squadre_roster([a]).get(a) or L.ultima_squadra([a], "9999-12-31").get(a))
        d["nba"] = sq or "senza squadra"
        ultimo = L.q("SELECT MAX(preso) AS p FROM nba_infortuni", one=True)
        if ultimo and ultimo["p"]:
            inf = L.q("SELECT stato, dettaglio FROM nba_infortuni WHERE atleta = %s AND preso = %s", (a, ultimo["p"]), one=True)
            if inf:
                d.update(status=INF_BREVE.get(inf["stato"], inf["stato"]), status_k="out" if inf["stato"] in ("Out", "Suspension") else "dubbio",
                         status_det=inf["stato"] + (f" · {inf['dettaglio'][:60]}" if inf.get("dettaglio") else ""))
        if sq:
            d["prossima"] = _piano(prossima_partita(sq)).replace("📅 Prossima: ", "")

    # ── fantabasket ──
    pos = _q1("SELECT posizioni FROM posizioni_attuali WHERE giocatore_id = %s", (gid,))
    d["pos"] = [r for r in ("PG", "SG", "SF", "PF", "C") if r in set(((pos or {}).get("posizioni") or "").split(","))]
    c = L.q("""SELECT c.*, (SELECT r.ruolo FROM ruolo_attuale r WHERE r.giocatore_id = c.giocatore_id AND r.stagione = %s LIMIT 1) AS ruolo,
                       (SELECT d.importo_dpe FROM dpe d WHERE d.giocatore_id = c.giocatore_id AND d.team_id = c.team_id
                         AND d.stagione = %s LIMIT 1) AS importo_dpe
                FROM contratti c WHERE c.giocatore_id = %s AND c.attivo LIMIT 1""", (s, s, gid), one=True)
    from shared.rendimento import colore_squadra
    if c:
        pend = _q1("SELECT scadenza FROM ruoli_pendenti WHERE giocatore_id = %s AND team_id = %s AND stato = 'aperta' LIMIT 1",
                   (gid, c["team_id"]))
        if c.get("ruolo"):
            ruolo, ruolo_txt = c["ruolo"], ""
        elif pend:
            ruolo, ruolo_txt = "", f"da dichiarare entro {pend['scadenza'].astimezone(__import__('zoneinfo').ZoneInfo('Europe/Rome')):%d/%m %H:%M}"
        else:
            ruolo, ruolo_txt = "", "non ancora ufficiale"
        anni = int(c["anni_originali"]) - (int(s) - int(c["stagione_firma"]))
        fine = int(c["stagione_firma"]) + int(c["anni_originali"]) - 1
        stagione_txt = lambda y: f"{y}-{str(y + 1)[-2:]}"
        # v7.16.0 (Luca, 16/11; mockup approvato): importo e anni nella bolla come nel roster, il resto accanto
        bolla_imp, bolla_anni = f"{c['importo']}M", ""
        if c["tipo"] == "10day":
            contratto = f"{c['importo']}M · 10-day" + (f", firmato il {c['firmato_at']:%d/%m}" if c.get("firmato_at") else "")
            bolla_anni, sotto = "10d", "10-day" + (f", firmato il {c['firmato_at']:%d/%m}" if c.get("firmato_at") else "")
        elif anni <= 0:
            rfa = _q1("SELECT 1 AS x FROM rfa_dichiarati WHERE contratto_id = %s AND stato = 'attiva'", (c["id"],))
            contratto = f"{c['importo']}M, contratto finito (x0)" + (" · dichiarato RFA" if rfa else " · a fine stagione può essere dichiarato RFA")
            bolla_anni = "×0"
            sotto = "contratto finito" + (" · dichiarato RFA" if rfa else " · a fine stagione può essere dichiarato RFA")
        else:
            contratto = (f"{c['importo']}M × {anni} {'anno' if anni == 1 else 'anni'} rimasti (fino al {stagione_txt(fine)}; "
                         f"firmato nel {stagione_txt(int(c['stagione_firma']))} per {c['anni_originali']})")
            bolla_anni = f"×{anni}"
            sotto = (f"{anni} {'anno rimasto' if anni == 1 else 'anni rimasti'} · fino al {stagione_txt(fine)} · "
                     f"firmato nel {stagione_txt(int(c['stagione_firma']))} per {c['anni_originali']}")
        if c["tipo"] == "rookie":
            contratto += " · rookie"
            sotto += " · rookie"
        if c.get("importo_dpe") is not None:
            contratto += f" · 🏥 DPE quest'anno (pesa {c['importo_dpe']}M)"
            sotto += f" · 🏥 DPE quest'anno (pesa {c['importo_dpe']}M)"
        nota = (NOTA_FIRMA if c["tipo"] != "10day" and str(c["stagione_firma"]) == ANNO_BOT
                and datetime.now().year <= NOTA_FIRMA_FINO_AL else "")
        d["fanta"] = {"tipo": "firmato", "squadra": L.nome(c["team_id"]), "colore": colore_squadra(L.squadra(c["team_id"]) or {"id": c["team_id"]}),
                      "contratto": contratto, "importo": bolla_imp, "anni": bolla_anni, "contratto_sotto": sotto,
                      "ruolo": ruolo, "ruolo_txt": ruolo_txt, "nota": nota,
                      "draft": draft(gid, s, True) if c["tipo"] == "rookie" else ""}
    else:
        dr = _q1("""SELECT team_id, round, anno_draft FROM rookie WHERE giocatore_id = %s AND NOT firmato
                    AND NOT diritti_scaduti ORDER BY id DESC LIMIT 1""", (gid,))
        if dr:
            scad = scadenza_diritti(dr, s)
            d["fanta"] = {"tipo": "diritti", "squadra": f"Diritti rookie di {L.nome(dr['team_id'])}",
                          "colore": colore_squadra(L.squadra(dr["team_id"]) or {"id": dr["team_id"]}),
                          "contratto": "svincolato" + (f" · diritti: {scad}" if scad else ""), "ruolo": "", "ruolo_txt": "", "nota": "",
                          "draft": draft(gid, s, False)}
        else:
            d["fanta"] = {"tipo": "fa", "squadra": "Free agent", "colore": "#1B8A4B", "contratto": "svincolato, nessuno ha i diritti",
                          "ruolo": "", "ruolo_txt": "", "nota": ""}

    # ── la stagione passata (Basketball-Reference) ──
    try:
        bp = L.q("""SELECT b.* FROM giocatori g
                    JOIN bref_stats b ON lower(b.nome_bref) IN (lower(g.nome_bref), lower(g.nome_common))
                    WHERE g.id = %s AND b.stagione = %s AND b.fantamedia IS NOT NULL
                    ORDER BY b.timestamp DESC, b.id DESC LIMIT 1""", (gid, str(int(s))), one=True)
    except Exception:
        bp = None
    ap = int(s)
    prima = {"t": f"Stagione {ap - 1}-{str(ap)[-2:]}", "v": _num(NU.fm_bref(bp)) if bp else "—",
             "s": (f"{bp['g']} partite · bref" if bp and bp.get("g") else "bref") if bp else "nessun dato"}

    # v7.18.0 (Luca, 18/11; mockup approvato): sotto i riquadri della stagione lo «storico», stagione passata e
    # carriera (pesata sulle partite, come /rendimento_carriera)
    from shared.rendimento import media_carriera
    try:
        mc = media_carriera(gid, g.get("nome_bref") or g["nome_common"])
    except Exception:
        mc = None
    carriera = ({"t": "Carriera", "v": _num(mc["media"]),
                 "s": f"{mc['stagioni']} {'stagione' if mc['stagioni'] == 1 else 'stagioni'} · {mc['g']:,} {'partita' if mc['g'] == 1 else 'partite'}".replace(",", ".")}
                if mc else {"t": "Carriera", "v": "—", "s": "nessun dato"})
    d.update(riquadri=[], storico=[prima, carriera], medie=[], sotto_medie="", ultime=[], nota_stagione="")
    if not a:
        d["riquadri"] = [{"t": "Fantamedia", "v": "—", "s": "non abbinato a ESPN"}]
        return d
    tab = L.q("""SELECT t.*, p.data_et, p.casa, p.trasferta FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE t.atleta = %s AND p.stagione = %s AND p.tipo = ANY(%s) ORDER BY p.inizio""",
               (a, s, list(TIPI)), many=True) or []
    contano = [r for r in tab if L.conta(r)]
    partite = partite_squadra(tab, L.squadre_roster([a]).get(a), s, a)
    su = _piano(testo_su(partite))
    su_breve = f" su {len(partite)}" if partite else ""          # nel riquadro, corto: «11 partite su 12»
    d["ultime"] = ultime_dati(tab, partite)
    # v7.20.1 (Luca, 21/11, mockup approvato): la giornata del fantabasket e dov'era (quintetto, panca, tribuna, FA)
    try:
        from shared import situazione as SIT
        sit = SIT.per_partita(gid, [u["partita"] for u in d["ultime"] if u.get("partita")])
        for u in d["ultime"]:
            u.update(sit.get(u.get("partita"), {}))
    except Exception as e:
        logger.warning("/player, situazione delle ultime partite: %s", e)
    if not contano:
        d["riquadri"] = [{"t": "Fantamedia", "v": "—", "s": "0 partite" + su_breve}]
        d["nota_stagione"] = f"Nessuna partita giocata nel {d['stagione']}" + su + (f" ({len(tab)} a referto senza entrare)" if tab else "")
        return d
    n = len(contano)
    fp = [NU.fp(r) for r in contano]
    media = sum(fp) / n
    quando = lambda r: f"{'vs' if r['squadra'] == r['casa'] else '@'} {r['trasferta'] if r['squadra'] == r['casa'] else r['casa']} · {r['data_et']:%d/%m}"
    bi = max(range(n), key=lambda i: fp[i])
    wi = min(range(n), key=lambda i: fp[i])
    if n > ULTIME_MEDIA:
        u5 = sum(fp[-ULTIME_MEDIA:]) / ULTIME_MEDIA
        r5 = {"t": f"Ultime {ULTIME_MEDIA}", "v": _num(u5), "s": "▲ sopra la media" if round(u5, 9) >= round(media, 9) else "▼ sotto la media"}
    else:
        r5 = {"t": f"Ultime {ULTIME_MEDIA}", "v": "—", "s": f"servono più di {ULTIME_MEDIA} partite"}
    # v7.28.1 (Luca, 24/11, mockup approvato): il minutaggio in evidenza, secondo riquadro
    mm = [int(r["minuti"]) for r in contano]
    mmedia = sum(mm) / n
    if n > ULTIME_MEDIA:
        m5 = sum(mm[-ULTIME_MEDIA:]) / ULTIME_MEDIA
        rmin = {"t": "Minuti", "v": _media(mmedia), "s": f"ultime {ULTIME_MEDIA}: {_media(m5)} " + ("▲" if round(m5, 1) >= round(mmedia, 1) else "▼")}
    else:
        rmin = {"t": "Minuti", "v": _media(mmedia), "s": "a partita"}
    d["riquadri"] = [{"t": "Fantamedia", "v": _num(media), "s": f"{n} {'partita' if n == 1 else 'partite'}{su_breve}"}, rmin, r5,
                     {"t": "Migliore", "v": tp(fp[bi]), "s": quando(contano[bi])},
                     {"t": "Peggiore", "v": tp(fp[wi]), "s": quando(contano[wi])}]
    tot = {k: sum(int(r[k]) for r in contano) for k in ("minuti", "pts", "oreb", "dreb", "ast", "stl", "blk", "tov",
                                                       "fgm", "fga", "tpm", "tpa", "ftm", "fta")}
    pc = lambda f, t: f"{100 * f / t:.1f}".replace(".", ",") if t else "—"
    # v7.18.0 (Luca, 18/11): le statistiche in sigle inglesi, come nelle ultime partite
    d["medie"] = [{"t": "pts", "v": _media(tot["pts"] / n)}, {"t": "reb", "v": _media((tot["oreb"] + tot["dreb"]) / n)},
                  {"t": "ast", "v": _media(tot["ast"] / n)}, {"t": "stl", "v": _media(tot["stl"] / n)},
                  {"t": "blk", "v": _media(tot["blk"] / n)}, {"t": "to", "v": _media(tot["tov"] / n)},
                  {"t": "3pm", "v": _media(tot["tpm"] / n)}, {"t": "FG%", "v": pc(tot["fgm"], tot["fga"])},
                  {"t": "FT%", "v": pc(tot["ftm"], tot["fta"])}]
    # il dettaglio delle partite per intero (anche «BOS poi NYK», «da quando è a NYK»): nel riquadro non ci sta (Luca, 13/11)
    d["sotto_medie"] = (f"{n} {'partita' if n == 1 else 'partite'}{su} · {_media(tot['minuti'] / n)} min · FG {_media(tot['fgm'] / n)}/{_media(tot['fga'] / n)} · "
                        f"3P {_media(tot['tpm'] / n)}/{_media(tot['tpa'] / n)} ({_pct(tot['tpm'], tot['tpa'])}) · "
                        f"FT {_media(tot['ftm'] / n)}/{_media(tot['fta'] / n)}")
    return d


def ultime_dati(tab: list[dict], partite: list[dict], quante: int = 5) -> list[dict]:
    """Le ultime partite come ultime(), per l'immagine: [{data, avv, riga, fp, fpt}] (fp None: saltata o non entrato)."""
    sue = {r["partita"]: r for r in tab}
    voci, viste = [], set()
    for p in partite:
        viste.add(p["espn_id"])
        if p["espn_id"] in sue:
            voci.append(("r", sue[p["espn_id"]]))
        elif voci and voci[-1][0] == "s":
            voci[-1][1].append(p)
        else:
            voci.append(("s", [p]))
    for r in tab:
        if r["partita"] not in viste:
            voci.append(("r", r))
    voci.sort(key=lambda v: (v[1]["data_et"] if v[0] == "r" else v[1][0]["data_et"]))
    out = []
    for tipo, x in voci[-quante:]:
        if tipo == "s":
            if len(x) == 1:
                p = x[0]
                dove, avv = ("vs", p["trasferta"]) if p["squadra"] == p["casa"] else ("@", p["casa"])
                out.append({"data": f"{p['data_et']:%d/%m}", "avv": f"{dove} {avv}", "riga": "saltata", "fp": None, "fpt": "",
                            "partita": p["espn_id"]})
            else:
                out.append({"data": f"{x[0]['data_et']:%d/%m}", "avv": "",
                            "riga": f"{len(x)} partite saltate, fino al {x[-1]['data_et']:%d/%m}", "fp": None, "fpt": ""})
            continue
        r = x
        avv = r["trasferta"] if r["squadra"] == r["casa"] else r["casa"]
        dove = "vs" if r["squadra"] == r["casa"] else "@"
        if not L.conta(r):
            out.append({"data": f"{r['data_et']:%d/%m}", "avv": f"{dove} {avv}", "riga": "non è entrato", "fp": None, "fpt": "",
                        "partita": r["partita"]})
            continue
        # v7.18.0 (Luca, 18/11; mockup approvato): tutte le 9 categorie in sigle inglesi (quelle a 0 no), FG e FT
        # con fatti/tentati e percentuale
        pezzi = [f"{r['pts']} pts", f"{r['oreb'] + r['dreb']} reb", f"{r['ast']} ast"]
        pezzi += [f"{r[k]} {t}" for k, t in (("stl", "stl"), ("blk", "blk"), ("tpm", "3pm"), ("tov", "to")) if int(r[k] or 0)]
        pezzi += [f"{t} {r[f]}/{r[a]} {round(100 * int(r[f]) / int(r[a]))}%" for t, f, a in (("FG", "fgm", "fga"), ("FT", "ftm", "fta"))
                  if int(r[a] or 0)]
        out.append({"data": f"{r['data_et']:%d/%m}", "avv": f"{dove} {avv}", "riga": " · ".join(pezzi) + f" · {r['minuti']}′",
                    "fp": NU.fp(r), "fpt": tp(NU.fp(r)), "partita": r["partita"]})
    return out


def immagine_scheda(d: dict) -> bytes:
    import json
    import typst
    tpl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "giocatore.typ")
    fonts = [x for x in ("/usr/share/fonts",) if os.path.isdir(x)]
    return typst.compile(tpl, root="/", format="png", ppi=180, font_paths=fonts,
                         sys_inputs={"dati": json.dumps(NU.marca(d), ensure_ascii=False, default=str)})


def didascalia(d: dict) -> str:
    """Il nome e il giorno, per cercarlo in chat (Luca, 13/11)."""
    from zoneinfo import ZoneInfo
    return f"{d['nome']} · {datetime.now(ZoneInfo('Europe/Rome')):%d/%m/%Y}"


def handlers(scheda_di, foto_di=None, dati_di=None, extra_di=None, bottoni_di=None):
    """(cmd_player, manda, cb_player) con la scheda del bot: scheda_di(gid) -> testo (se l'immagine non viene),
    chiamata ogni volta (così chi la sostituisce dopo vale anche qui). foto_di(gid) -> file della foto o None;
    dati_di(gid) -> i dati dell'immagine (di default dati_scheda); extra_di(gid) -> testo da mandare sotto
    l'immagine, o "" (klra: la stagione col sistema). bottoni_di(gid, chat) -> i bottoni sotto l'immagine o None
    (bot principale, in privato: «👁 Segui» della watchlist, v7.8.0)."""
    foto_di = foto_di or foto

    async def cmd_player(update, context):
        msg = update.effective_message
        testo = " ".join(context.args or [])
        if not testo:
            await msg.reply_text("Uso: /player NOME (es. /player Wembanyama)")
            return
        trovati = cerca(testo)
        if not trovati:
            await msg.reply_text(f"Nessun giocatore si chiama «{testo}».")
            return
        if len(trovati) > 1 and L.norm(trovati[0]["nome_common"]) != L.norm(PN_senza(testo)):
            from shared import pagine as PG
            await PG.manda(msg, context, [(x["nome_common"] + (" ✅" if x["a_roster"] else ""), f"pl:{x['id']}") for x in trovati])
            return
        await manda(msg, trovati[0]["id"])

    async def manda(msg, gid: int) -> None:
        """v7.7.0 (Luca, 13/11): la scheda in immagine (giocatore.typ), con la didascalia «nome · giorno» per
        cercarla in chat; sotto, il testo in più del bot se c'è (klra: la stagione col sistema). Se l'immagine
        non viene (Typst, foto rovinata), la scheda in testo di sempre."""
        import asyncio
        try:
            d = await asyncio.to_thread(dati_di, gid) if dati_di else await asyncio.to_thread(dati_scheda, gid, foto_di)
            img = await asyncio.to_thread(immagine_scheda, d) if d else None
        except Exception as err:
            import logging
            logging.getLogger(__name__).warning("Immagine di /player: %s", err)
            d = img = None
        if not img:
            await msg.reply_text(scheda_di(gid), parse_mode="HTML")
            return
        km = None
        if bottoni_di:
            try:
                km = bottoni_di(gid, msg.chat)
            except Exception:
                km = None
        await msg.reply_photo(img, caption=didascalia(d), **({"reply_markup": km} if km else {}))
        extra = extra_di(gid) if extra_di else ""
        if extra:
            await msg.reply_text(extra, parse_mode="HTML")

    async def cb_player(update, context):
        q = update.callback_query
        await q.answer()
        gid = int(q.data.split(":")[1])
        await q.edit_message_text("🏀 ⬇️")               # il «Quale?» si toglie, la scheda arriva sotto in immagine
        await manda(q.message, gid)

    return cmd_player, manda, cb_player
