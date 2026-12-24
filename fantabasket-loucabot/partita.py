"""
/partita (Luca, 21 e 23/10): una sfida del fantabasket come immagine (Typst, partita.typ), in verticale:
tabellone in alto (loghi, punteggio, supplementari, stato), poi le due squadre una sotto l'altra con
quintetto e panchina, una colonna per ogni notte della giornata (la data in testa) e la colonna
«Conta», cioè quello che il giocatore porta davvero alla squadra (la media delle sue partite nella
giornata, la media della stagione se la sua squadra NBA non gioca, 0, o niente se è uscito per la
FADD). In fondo le spiegazioni: FADD, giocatori a media, supplementari, avvisi del calcolo.

Celle delle notti: i fantapunti se ha giocato, DNP se la sua squadra ha giocato ma lui no, «vs XXX» o
«@XXX» se deve ancora giocare quella notte (in futuro o in corso), vuota se la sua squadra non gioca.

Argomenti: niente (la propria squadra, la giornata in corso: la stessa fino alla convalida, poi la
successiva), SQUADRA [GN], SQUADRA SQUADRA (le loro sfide della stagione: se più d'una si sceglie coi
bottoni). Squadre per nome, id o GM.
"""
import html
import json
import logging
import os
from datetime import datetime, timedelta, timezone

import config
import db
import risultati as R
from numeri import testo as tp

logger = logging.getLogger(__name__)
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "partita.typ")
LOGHI = os.path.join(os.path.dirname(os.environ.get("TEAMS_PATH", "/config/teams.json")), "loghi")
RUOLI = ["PG", "SG", "SF", "PF", "C"]
FINITA, SALTATE = "STATUS_FINAL", ("STATUS_POSTPONED", "STATUS_CANCELED")
GIORNI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def e(x) -> str:
    return html.escape(str(x), quote=False)


def _logo(team_id: str) -> str:
    for ext in ("png", "jpg", "jpeg"):
        p = os.path.join(LOGHI, f"{team_id}_logo.{ext}")
        if os.path.exists(p):
            return p
    return ""


def _wl(righe: list[dict], team: str) -> tuple[int, int, int]:
    """Vinte, perse e pari di una squadra in queste righe (come lega_risultati: casa, trasferta, vince)."""
    w = l = p = 0
    for r in righe:
        if team not in (r["casa"], r["trasferta"]):
            continue
        lato = "casa" if r["casa"] == team else "trasferta"
        if r["vince"] == lato:
            w += 1
        elif r["vince"] == "pari":                 # solo klra: la lega non ha pareggi
            p += 1
        else:
            l += 1
    return w, l, p


def testo_record(x: tuple[int, int, int]) -> str:
    return f"{x[0]}-{x[1]}" + (f"-{x[2]}" if x[2] else "")


def record(righe: list[dict], team: str, n: int) -> dict:
    """v87 (Luca, 09/11): il record W-L di adesso (tutte le giornate convalidate della stagione) e, se non è
    semplicemente quello di prima della giornata n più il risultato di questa partita (cioè se dopo ne sono state
    convalidate altre), anche quello di prima. righe = risultati convalidati della stagione (anche quelli di klra)."""
    ora = _wl(righe, team)
    prima = _wl([r for r in righe if int(r["giornata"]) < n], team)
    questa = _wl([r for r in righe if int(r["giornata"]) == n], team)
    atteso = tuple(a + b for a, b in zip(prima, questa))
    return {"record": testo_record(ora), "record_prima": testo_record(prima) if ora != atteso else ""}


def _stato_calcolo(s: str, n: int) -> str | None:
    r = db.q("SELECT stato FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (s, n), one=True)
    return r["stato"] if r else None


# ── quale giornata, quali squadre ─────────────────────────────────────────────

def giornata_di_default(s: str, ora: datetime | None = None) -> dict | None:
    """La giornata da mostrare senza numero: in calendario.da_mostrare (v52, la stessa per /giornata e /risultati)."""
    import calendario
    return calendario.da_mostrare(s, ora)


def sfide(s: str, a: str, b: str | None = None) -> list[dict]:
    """Le partite del calendario di a (con b, se c'è): [{giornata, casa, trasferta}] in ordine."""
    out = []
    for g in db.giornate(s):
        p = db.partita_squadra(s, g["numero"], a)
        if p and (not b or b in (p["casa"], p["trasferta"])):
            out.append({"giornata": g["numero"], "casa": p["casa"], "trasferta": p["trasferta"]})
    return out


def leggi_argomenti(args: list[str], squadre: list[dict]) -> tuple[list[dict], int | None, str | None]:
    """(squadre trovate, giornata, errore). La giornata: «G5», «P3» o «5» (shared/codici_giornata.py). Due squadre separate da «-»,
    «vs», «,» oppure, se no, provando a dividere le parole in due nomi."""
    from shared.squadre import cerca_squadra
    import re
    n = None
    resto = []
    for a in args:
        from shared import codici_giornata as CG     # v7.9.5: G, P (P1 = la giornata dopo la regular season)
        if n is None and CG.e_codice(a) and CG.numero(a) is not None:
            n = CG.numero(a)
        else:
            resto.append(a)
    testo = " ".join(resto).strip()
    if not testo:
        return [], n, None
    pezzi = [p.strip() for p in re.split(r"\s+(?:-|–|vs\.?|contro)\s+|,", testo, flags=re.I) if p.strip()]
    if len(pezzi) == 2:
        tt = [cerca_squadra(p, squadre) for p in pezzi]
        return ([t for t in tt if t], n, None) if all(tt) else ([], n, f"Squadra non trovata: «{pezzi[tt.index(None)]}»")
    intera = cerca_squadra(testo, squadre)
    parole = testo.split()
    # due nomi attaccati («Squadra A Squadra B»): una divisione in cui entrambe le metà sono squadre (nome esatto o inizio)
    from shared.squadre import campi_ricerca, normalizza, per_parole
    def esatta(q):
        qn = normalizza(q)
        return next((t for t in squadre if t["id"] == q or any(normalizza(c).startswith(qn) for c in campi_ricerca(t))),
                    None) or per_parole(q, squadre)
    for i in range(1, len(parole)):
        x, y = esatta(" ".join(parole[:i])), esatta(" ".join(parole[i:]))
        if x and y and x["id"] != y["id"] and not (intera and normalizza(intera.get("nome", "")) == normalizza(testo)):
            return [x, y], n, None
    return ([intera] if intera else []), n, (None if intera else f"Squadra non trovata: «{testo}»")


# ── dati per l'immagine ────────────────────────────────────────────────────────

# lo status dell'ultimo report infortuni accanto al nome (Luca, 11/11): rosso Out, arancio gli altri
INF_BREVE = {"Out": "OUT", "Doubtful": "D", "Questionable": "Q", "Day-To-Day": "DTD", "Probable": "PROB", "Suspension": "SOSP"}

def punteggio(p: dict, sq: str, finita: bool = False) -> str:
    """v7.43.0 (Luca, 29/11): il punteggio della partita NBA vera, prima i punti della squadra del giocatore; a partita
    finita con W o L davanti. "" senza punteggio (prima dell'inizio)."""
    pc, pt = p.get("punti_casa"), p.get("punti_trasferta")
    if pc is None or pt is None:
        return ""
    suoi, altri = (int(pc), int(pt)) if p["casa"] == sq else (int(pt), int(pc))
    return (("W " if suoi > altri else "L " if suoi < altri else "") if finita else "") + f"{suoi}–{altri}"


def _cella(x: dict | None, a: str | None, sq: str | None, d, partite_giorno: dict, tab: dict) -> dict:
    """La casella della notte d: {t: testo, k: tipo} (k: fp, live, dnp, prossima, rinviata, vuota)."""
    p = partite_giorno.get((sq, d)) if sq else None
    if not p:
        return {"t": "", "k": "vuota"}
    vs = ("vs " if p["casa"] == sq else "@") + (p["trasferta"] if p["casa"] == sq else p["casa"])
    r = tab.get((a, d)) if a else None
    if p["stato"] in SALTATE:
        return {"t": "rinv.", "k": "rinviata"}
    if p["stato"] == FINITA:
        if r and r.get("giocato") and not (float(r["fp"] or 0) == 0 and not r.get("minuti")):
            return {"t": tp(r["fp"]), "k": "fp", "vs": vs, "sc": punteggio(p, sq, True)}   # v7.39.0: contro chi; v7.43.0: W/L
        return {"t": "DNP", "k": "dnp"}
    if p["stato"] == "STATUS_SCHEDULED":                          # con l'orario di Roma (Luca, 11/11)
        ora = p["inizio"].astimezone(__import__("zoneinfo").ZoneInfo("Europe/Rome")).strftime("%H:%M") if p.get("inizio") else ""
        return {"t": vs, "k": "prossima", "o": ora}
    import live                                                   # v7.16.0 (Luca, 16/11): quarto e minuto sotto
    q = live.stato_nba(p)[1] if p.get("stato") else ""
    sc = punteggio(p, sq)                                         # v7.43.0 (Luca, 29/11; mockup approvato)
    if r and r.get("giocato"):                                    # in corso, tabellino parziale
        return {"t": tp(r["fp"]), "k": "live", "q": q, "vs": vs, "sc": sc}  # v7.39.0: e contro chi, sotto il minuto
    return {"t": vs, "k": "live", "q": q, "sc": sc}


def conferme(s: str, n: int, g: dict, ora: datetime) -> dict[str, dict] | None:
    """v7.39.0 (Luca, 28/11; mockup approvato): chi ha confermato il quintetto (IPanchinari, /controlli) o «solo bot».
    Solo a giornata iniziata e solo per la giornata in corso e quella prima (della stessa stagione); None = niente
    etichetta. {team: {k: admin|solo_bot, chi, ora}}; le squadre assenti non sono ancora confermate."""
    if not (g.get("prima_partita") and g["prima_partita"] <= ora):
        return None
    ultima = db.q("""SELECT MAX(numero) AS n FROM lega_giornate WHERE stagione = %s
                     AND (prima_partita <= %s OR (prima_partita IS NULL AND dal <= %s))""",
                  (s, ora, ora.date()), one=True)
    if not ultima or ultima["n"] is None or n not in (ultima["n"], ultima["n"] - 1):
        return None
    out = {}
    try:
        roma = __import__("zoneinfo").ZoneInfo("Europe/Rome")
        for r in db.q("SELECT team_id, da_nome, quando FROM ipa_controlli WHERE stagione = %s AND giornata = %s",
                      (s, n), many=True) or []:
            out[r["team_id"]] = {"k": "admin", "chi": r["da_nome"] or "un admin",
                                 "ora": f"{r['quando'].astimezone(roma):%H:%M del %d/%m}"}
        for r in db.q("""SELECT team_id FROM ipa_solo_bot WHERE dal::date <= %s AND (al IS NULL OR al::date >= %s)""",
                      (g["al"], g["dal"]), many=True) or []:
            out[r["team_id"]] = {"k": "solo_bot"}
    except Exception as e:                                   # tabelle di IPanchinari che mancano
        logger.warning("Conferme dei quintetti G%s: %s", n, e)
        return None
    return out


def _infortuni(atleti: list, ora: datetime) -> tuple[dict, object, dict, dict]:
    """Lo status degli infortunati (Luca, 11/11): dall'ultimo report, solo finché la giornata si gioca. Restituisce
    (stato per atleta, giorno del report, aggiornamento e rientro per atleta, inizio dell'ultima partita per squadra NBA)."""
    righe_inf = db.q(
        "SELECT atleta, stato, giorno, aggiornato, rientro FROM nba_infortuni WHERE atleta = ANY(%s) "
        "AND preso = (SELECT MAX(preso) FROM nba_infortuni)", (atleti,), many=True) or []
    inf = {x["atleta"]: x["stato"] for x in righe_inf}
    giorno_inf = righe_inf[0]["giorno"] if righe_inf else None     # v7.51.0: gli Out saltano fino a questo giorno
    # v8.32.0 (Luca, 16/12: «il report e lo status restano dal giorno prima»): per ogni Out quando ESPN l'ha
    # aggiornato e il rientro previsto, e per ogni squadra NBA l'inizio della sua ultima partita
    inf_info = {x["atleta"]: {"aggiornato": x.get("aggiornato"), "rientro": x.get("rientro")} for x in righe_inf}
    ultime_nba = {}
    try:
        ultime_nba = {x["s"]: x["inizio"] for x in db.q(
            """SELECT s, MAX(inizio) AS inizio FROM (SELECT casa AS s, inizio, stato FROM nba_partite UNION ALL
                      SELECT trasferta, inizio, stato FROM nba_partite) p
               WHERE inizio <= %s AND stato NOT IN ('STATUS_POSTPONED', 'STATUS_CANCELED') GROUP BY s""",
            (ora,), many=True) or []}
    except Exception as err:
        logger.warning("/xpartita, ultime partite NBA: %s", err)
    return inf, giorno_inf, inf_info, ultime_nba


def _conta_e_tag(x: dict, a, p: dict, tit: bool, stato: str, esce, entra, tit_atleti: set, in_supp: list) -> tuple[str, str]:
    """La colonna «Conta» di una riga e la sua etichetta (vuoto, esce, entra, media, ceduto, doppio, S1…)."""
    if not x.get("gid"):
        return ("0" if tit else ""), ("vuoto" if tit else "")
    if tit and a and a == esce:
        return "—", "esce"
    if tit:
        return (tp(p.get("fp", 0.0)) if stato != "da giocare" else ""), ("media" if p.get("come") == "media" else "")
    if a and a == entra:
        return tp(p.get("fp", 0.0)), "entra"
    if x.get("ceduto"):
        return "", "ceduto"
    if a and a in tit_atleti:                     # titolare anche in panchina: lì vale 0 (Luca, 23/10)
        return "0", "doppio"
    if a and a in in_supp:
        return tp(p.get("fp", 0.0)), f"S{in_supp.index(a) + 1}"
    return "", ""


def _righe_squadra(c: dict, orig: dict, sq_calc: dict, supp: int, stato: str, giorni: list, partite_giorno: dict,
                   tab: dict, inf: dict, note: list) -> list[dict]:
    """Le righe di una squadra (quintetto e panchina), una casella per notte; aggiunge a `note` chi prende la media."""
    import foto
    fadd = sq_calc.get("fadd")
    esce = fadd["esce"].get("atleta") if fadd else None
    entra = fadd["entra"].get("atleta") if fadd else None
    in_supp = [b.get("atleta") for b in sq_calc["panchina"][:supp]]
    tit_atleti = {y.get("atleta") for y in orig["quintetto"] if y.get("atleta")}
    medie = (c.get("dettaglio") or {}).get("medie", {})
    righe = []
    for i, x in enumerate(orig["quintetto"] + orig["panchina"]):
        tit = i < len(orig["quintetto"])
        a = x.get("atleta")
        p = c["punti"].get(a) or {}
        sq_nba = p.get("squadra")
        celle = [_cella(x, a, sq_nba, d, partite_giorno, tab) for d in giorni]
        conta, tag = _conta_e_tag(x, a, p, tit, stato, esce, entra, tit_atleti, in_supp)
        if p.get("come") == "media" and (tit or tag in ("entra",) or tag.startswith("S")):
            note.append(f"{x.get('nome')}: {p.get('nota') or 'prende la media'}")
        m = medie.get(a) if a else None
        righe.append({"_a": a, "_ruolo": x.get("ruolo") or "", "_ceduto": bool(x.get("ceduto")), "_gid": bool(x.get("gid")),
                      "gid": x.get("gid"), "espn": a or "",       # v9.4.13: per la mini app (scheda del giocatore, foto)
                      "posto": (x.get("ruolo") or "") if tit else str(i - len(orig["quintetto"]) + 1),
                      # in panchina il ruolo (quello della giornata: congelato alla scadenza) tra parentesi
                      "ruolo": "" if tit else (x.get("ruolo") or ""),
                      "titolare": tit, "nome": x.get("nome") or "—", "nba": sq_nba or "", "celle": celle,
                      "media": tp(m) if m is not None else ("0,00" if a else ""),
                      "conta": conta, "tag": tag, "foto": (foto.percorso(a) or "") if a else "",
                      # v9.4.17: per il simulatore della mini app, il punteggio della giornata com'è adesso (anche
                      # per i panchinari che non entrano) e come nasce (partite, media, zero)
                      "fp": round(float(p.get("fp") or 0.0), 4) if a else 0.0, "come": p.get("come") or "",
                      "inf": INF_BREVE.get(inf.get(a), inf.get(a) or "") if a else "",
                      "inf_k": "out" if inf.get(a) in ("Out", "Suspension") else "dubbio" if inf.get(a) else ""})
    return righe


def _punti_lato(salvato, es: dict, lato: str) -> tuple[str, str]:
    """Punti regolamentari e supplementari di un lato: quelli convalidati se ci sono, se no quelli di adesso."""
    i = 0 if lato == "casa" else 1
    if salvato:
        punti = tp(salvato["punti_casa" if lato == "casa" else "punti_trasferta"])
        supp = tp(salvato["supp_casa" if lato == "casa" else "supp_trasferta"]) if salvato["supp_casa"] is not None else ""
    else:
        punti = tp(es["regolamentari"][i])
        supp = tp(es["punti_supplementari"][i]) if es.get("punti_supplementari") else ""
    return punti, supp


def _squadra(t: str, lato: str, c: dict, r: dict, salvato, es: dict, ctx: dict, note: list) -> dict:
    """Una squadra della partita per il template: intestazione, righe, tribuna."""
    orig, sq_calc = c["squadre"][t], r["sc" if lato == "casa" else "st"]
    righe = _righe_squadra(c, orig, sq_calc, r["supplementari"], ctx["stato"], ctx["giorni"], ctx["partite_giorno"],
                           ctx["tab"], ctx["inf"], note)
    fadd = sq_calc.get("fadd")
    if fadd:
        note.append(f"FADD {config.nome(t)}: esce {fadd['esce'].get('nome')} ({fadd.get('motivo')}), "
                    f"entra {fadd['entra'].get('nome')} dalla panchina, stesso ruolo")
    bonus = c["bonus"] if lato == "casa" else 0
    punti, supp = _punti_lato(salvato, es, lato)
    schierati = {x.get("gid") for x in orig["quintetto"] + orig["panchina"] if x.get("gid")}
    return {
        "id": t, "nome": config.nome(t), "gm": (config.squadra(t) or {}).get("gm_nome", ""), "logo": _logo(t),
        "lato": lato, "totale": tp(sq_calc["totale"]), "bonus": tp(bonus) if bonus else "",
        "punti": punti, "supp": supp,
        "vince": (salvato["vince"] if salvato else r["vince"]) == lato, "righe": righe,
        "tribuna": tribuna(t, ctx["g"], ctx["ora"], ctx["iniziata"], schierati, ctx["giorni"], ctx["partite_giorno"]),
        "panchina_mandata": orig["panchina"] != [] or bool(sq_calc["panchina"])}


def _risultato_salvato(s: str, n: int, casa: str, turno, stato_c):
    """Giornata convalidata: il risultato salvato (quello ufficiale), della giornata o del turno di Cup."""
    import cup
    if stato_c != "convalidata":
        return None
    if turno:
        return cup.salvati(s, turno).get(casa)
    return db.q("SELECT * FROM lega_risultati WHERE stagione = %s AND giornata = %s AND casa = %s AND convalidato IS NOT NULL",
                (s, n, casa), one=True)


def _da_cup(s: str, n: int, turno: int, casa: str, squadre_out: list, note: list) -> dict:
    """Quasi NBA Cup: il piazzamento in qualificazione al posto del record, le note, la fase."""
    import cup
    posti = cup.seed(s)
    for sq in squadre_out:
        sq["record"] = f"{posti[sq['id']]}ª QUALIFICATA" if sq["id"] in posti else ""
        sq["record_prima"] = ""
    note.insert(0, f"Partita della Quasi NBA Cup: stesse formazioni e stessi punti della giornata {n} (la partita di "
                   "campionato non cambia); in casa la meglio classificata, col bonus casa.")
    if cup.provvisorio(s, turno):
        note.insert(1, "Se finisse oggi: la qualificazione non è ancora tutta convalidata, le semifinali possono cambiare.")
    return {"cup": {"fase": cup.nome_fase(s, turno, casa)}}


def _diverso_dal_salvato(salvato, es: dict, r: dict) -> bool:
    return bool(salvato) and (abs(float(salvato["punti_casa"] or 0) - es["regolamentari"][0]) > 0.001
                              or abs(float(salvato["punti_trasferta"] or 0) - es["regolamentari"][1]) > 0.001
                              or salvato["vince"] != r["vince"])


def _partita_e_dati(s: str, n: int, casa: str, trasferta: str, turno):
    """Il calcolo della giornata (o del turno di Cup), la partita, le date, tabellini e partite NBA dei giocatori."""
    import cup
    import live
    g = db.giornata(s, n)
    c = live.calcolo(s, n)
    if turno:
        c = {**c, "risultati": cup.completi(s, n, c["risultati"], anche_provvisori=True)}
    r = next((x for x in c["risultati"] if x["casa"] == casa and x["trasferta"] == trasferta), None)
    if not r:
        raise ValueError(f"nella {'Q' + str(turno) if turno else 'giornata ' + str(n)} non c'è "
                         f"{config.nome(casa)} – {config.nome(trasferta)}")
    giorni = [g["dal"] + timedelta(days=i) for i in range((g["al"] - g["dal"]).days + 1)]
    atleti = [x["atleta"] for t in (casa, trasferta) for x in c["squadre"][t]["quintetto"] + c["squadre"][t]["panchina"] if x.get("atleta")]
    tab = {(row["atleta"], row["data_et"]): row for row in db.tabellini_atleti(atleti, g["dal"], g["al"])}
    partite_giorno = {}
    for p in db.partite_nba(g["dal"], g["al"]):
        for sq in (p["casa"], p["trasferta"]):
            partite_giorno[(sq, p["data_et"])] = p
    return g, c, r, giorni, atleti, tab, partite_giorno


def dati(s: str, n: int, casa: str, trasferta: str, ora: datetime | None = None, turno: int | None = None,
         proiezione: bool = False) -> dict:
    """Con `turno` (1, 2: v7.9.1) la partita della Quasi NBA Cup giocata nella giornata n (cup.py): stesse formazioni
    e stessi punti di squadra, avversario e bonus casa della Cup. Con `proiezione` (v7.47.0) i dati di /xpartita:
    xpartita.applica sui dati di adesso (gli xFP per chi deve ancora giocare, la probabilità di vittoria).
    (v9.4.20: divisa in funzioni più piccole, stesso risultato.)"""
    import cup
    ora = ora or datetime.now(timezone.utc)
    g, c, r, giorni, atleti, tab, partite_giorno = _partita_e_dati(s, n, casa, trasferta, turno)
    stato_c = cup.stato_turno(s, turno, n) if turno else _stato_calcolo(s, n)
    # giornata convalidata: in testa il risultato salvato (quello ufficiale); se il ricalcolo di oggi
    # desse altro (tabellini corretti dopo, decisioni cambiate) lo si dice nelle note
    salvato = _risultato_salvato(s, n, casa, turno, stato_c)
    iniziata = bool(g.get("prima_partita") and g["prima_partita"] <= ora)
    stato = ("convalidata" if stato_c == "convalidata" else "calcolata" if stato_c else
             "in corso" if iniziata else "da giocare")
    es = r["esito"]
    inf, giorno_inf, inf_info, ultime_nba = {}, None, {}, {}
    if stato in ("da giocare", "in corso") and atleti:
        inf, giorno_inf, inf_info, ultime_nba = _infortuni(atleti, ora)
    note: list[str] = []
    ctx = {"stato": stato, "giorni": giorni, "partite_giorno": partite_giorno, "tab": tab, "inf": inf, "g": g, "ora": ora,
           "iniziata": iniziata}
    squadre_out = [_squadra(t, lato, c, r, salvato, es, ctx, note) for t, lato in ((casa, "casa"), (trasferta, "trasferta"))]
    conf = conferme(s, n, g, ora)
    if conf is not None:
        for sq in squadre_out:
            sq["conferma"] = conf.get(sq["id"], {"k": "manca"})
    import classifica                                  # i convalidati della stagione (come la classifica)
    convalidati = classifica.risultati(s)
    for sq in squadre_out:
        sq.update(record(convalidati, sq["id"], n))
    extra = _da_cup(s, n, turno, casa, squadre_out, note) if turno else {}
    if _diverso_dal_salvato(salvato, es, r):
        note.insert(0, f"In testa il risultato convalidato. Ricalcolando oggi verrebbe {tp(es['regolamentari'][0])} – "
                       f"{tp(es['regolamentari'][1])} (tabellini o decisioni cambiati dopo la convalida): la tabella è quella di oggi")
    supp = r["supplementari"]
    if supp == 0 and salvato and salvato["supp_casa"] is not None:
        supp = 1
    media_nba = g.get("media") if g.get("media") is not None else (g.get("media_file") or [])
    if supp:
        note.append(f"Supplementari: scarto sotto {tp(__import__('shared.regole', fromlist=['x']).scarto_minimo())} punti, "
                    f"{supp} {'giro' if supp == 1 else 'giri'} di panchinari in ordine (S1, S2…)")
    nomi = {config.nome(casa), config.nome(trasferta)}
    note += [a for a in c["avvisi"] if a.split(": ")[0] in nomi and "FADD" not in a]
    out = {
        **extra,
        "titolo": f"Q{turno} · Giornata {n}" if turno else f"Giornata {n}", "date": f"{g['dal']:%d/%m} – {g['al']:%d/%m}",
        "stato": stato,
        "notti": [f"{GIORNI[d.weekday()]} {d:%d/%m}" for d in giorni],
        "notti_data": [f"{d:%d/%m}" for d in giorni],          # v9.4.13: per /prestazione GIOCATORE DATA dalla mini app
        "squadre": squadre_out, "supplementari": supp, "bonus": tp(c["bonus"]),
        "media_nba": ", ".join(media_nba) if media_nba else "",
        "note": list(dict.fromkeys(note)),
        "aggiornato": f"{ora.astimezone(__import__('zoneinfo').ZoneInfo('Europe/Rome')):%d/%m alle %H:%M}",
        "dati_alle": dati_alle(s, n, g, ora) if stato != "da giocare" else "",
    }
    if proiezione:
        import xpartita
        xpartita.applica(out, s=s, n=n, giorni=giorni, partite_giorno=partite_giorno, tab=tab, inf=inf, c=c, r=r,
                         bonus=c["bonus"], ora=ora, giorno_inf=giorno_inf, inf_info=inf_info, ultime_nba=ultime_nba)
    for sq in out["squadre"]:                          # i campi di lavoro (atleta, ruolo…) non vanno al template
        for riga in sq["righe"]:
            for k in [k for k in riga if k.startswith("_")]:
                del riga[k]
    return out


def rosa_al(team_id: str, quando) -> list[int]:
    """I giocatori della squadra in quel momento, dal registro dei movimenti (come shared/rosa)."""
    righe = db.q("""SELECT DISTINCT ON (giocatore_id) giocatore_id, team_id_a FROM movimenti_giocatori
                    WHERE timestamp <= %s AND oggetto = 'giocatore'
                    ORDER BY giocatore_id, timestamp DESC, id DESC""", (quando,), many=True) or []
    return [x["giocatore_id"] for x in righe if x["team_id_a"] == team_id]


def _in_tribuna(x: dict, tab: dict, giorni: list, partite_giorno: dict) -> dict:
    """Un giocatore della tribuna: testo, tipo e chiave d'ordine (vedi tribuna)."""
    a = x.get("espn_id")
    righe = tab.get(a, []) if a else []
    sq = (righe[-1]["squadra"] if righe else None) or x.get("squadra")
    nome = x.get("nome_common") or "—"
    if not a or not sq:
        return {"nome": nome, "t": "NA", "k": "na", "o": (4, 0)}
    fp = [float(rr["fp"]) for rr in righe if rr.get("giocato") and not (float(rr["fp"] or 0) == 0 and not rr.get("minuti"))]
    if fp:
        m = sum(fp) / len(fp)
        t = tp(m) + (f" ({' · '.join(tp(v) for v in fp)})" if len(fp) > 1 else "")
        return {"nome": nome, "t": t, "k": "fp", "o": (0, -m)}
    sue = [partite_giorno[(sq, d)] for d in giorni if (sq, d) in partite_giorno]
    if not sue:
        return {"nome": nome, "t": "—", "k": "vuota", "o": (3, 0)}
    prossime = [p for p in sue if p["stato"] not in (FINITA,) + SALTATE]
    if prossime:
        p = prossime[0]
        vs = ("vs " if p["casa"] == sq else "@") + (p["trasferta"] if p["casa"] == sq else p["casa"])
        return {"nome": nome, "t": vs, "k": "prossima", "o": (1, p["inizio"].timestamp() if p.get("inizio") else 0)}
    return {"nome": nome, "t": "DNP", "k": "dnp", "o": (2, 0)}


def tribuna(team_id: str, g: dict, ora: datetime, iniziata: bool, schierati: set, giorni: list, partite_giorno: dict) -> list[dict]:
    """La tribuna di /partita (Luca, 02/11): i giocatori a roster né in quintetto né in panchina, col loro punteggio
    della giornata. A roster alla scadenza (prima partita della giornata; prima, adesso): chi è ceduto dopo resta
    nella tribuna della squadra vecchia fino a fine giornata, come per tutto il resto. Per ognuno `t`:
    - la media delle partite in cui è entrato, e tra parentesi le singole se sono più d'una («25,00 (20,00 · 30,00)»);
    - «vs XXX» / «@XXX» se non ha ancora giocato e la sua squadra deve giocare;
    - «DNP» se la squadra ha giocato e lui no; «—» se la sua squadra NBA non gioca nella giornata;
    - «NA» se non ha una squadra NBA (o non è abbinato a ESPN).
    In ordine: punteggi dal più alto, poi chi deve giocare, poi DNP, «—», NA."""
    try:
        quando = g["prima_partita"] if iniziata and g.get("prima_partita") else ora
        gids = [x for x in rosa_al(team_id, quando) if x not in schierati]
    except Exception as err:                       # registro dei movimenti non leggibile: niente tribuna
        logger.warning("Tribuna %s: %s", team_id, err)
        return []
    if not gids:
        return []
    info = {x["id"]: x for x in db.q("""SELECT g.id, g.nome_common, g.espn_id, a.squadra FROM giocatori g
                                         LEFT JOIN nba_atleti a ON a.atleta = g.espn_id WHERE g.id = ANY(%s)""",
                                      (gids,), many=True) or []}
    atleti = [x["espn_id"] for x in info.values() if x.get("espn_id")]
    tab = {}
    for row in db.tabellini_atleti(atleti, g["dal"], g["al"]) if atleti else []:
        tab.setdefault(row["atleta"], []).append(row)
    out = [_in_tribuna(info.get(gid) or {}, tab, giorni, partite_giorno) for gid in gids]
    out.sort(key=lambda z: (z["o"], z["nome"]))
    return [{k: v for k, v in z.items() if k != "o"} for z in out]


def ultimo_aggiornamento(s: str, n: int, g: dict) -> datetime | None:
    """Quando sono stati scaricati gli ultimi tabellini della giornata: l'ultimo giro del live (lega_live.aggiornato)
    o l'ultimo tabellino definitivo delle sue partite NBA (nba_partite.tabellino), il più recente (Luca, 01/11)."""
    live = db.q("SELECT aggiornato FROM lega_live WHERE stagione = %s AND giornata = %s", (s, n), one=True) or {}
    tab = db.q("SELECT MAX(tabellino) AS t FROM nba_partite WHERE data_et BETWEEN %s AND %s", (g["dal"], g["al"]), one=True) or {}
    tempi = [x for x in (live.get("aggiornato"), tab.get("t")) if x]
    return max(tempi) if tempi else None


def dati_alle(s: str, n: int, g: dict, ora: datetime) -> str:
    """«dati aggiornati alle 01:35» (oggi) o «… il 31/10 alle 08:30»; vuoto se non c'è ancora niente."""
    from zoneinfo import ZoneInfo
    t = ultimo_aggiornamento(s, n, g)
    if not t:
        return ""
    roma = ZoneInfo("Europe/Rome")
    t, oggi = t.astimezone(roma), ora.astimezone(roma).date()
    return f"dati aggiornati alle {t:%H:%M}" if t.date() == oggi else f"dati aggiornati il {t:%d/%m} alle {t:%H:%M}"


LATO_TELEGRAM = 2560                                   # oltre, Telegram rimpicciolisce e ricomprime la foto (sgranata)


def immagine(d: dict, ppi: int = 170) -> bytes:
    """v7.47.0a (Luca, 01/12: «esce un po' sgranata»): se il lato lungo supera LATO_TELEGRAM si ridisegna con meno ppi,
    così la riduce Typst (nitida) e non Telegram."""
    import struct
    import typst
    dati_json = json.dumps(d, ensure_ascii=False)
    png = typst.compile(TEMPLATE, root="/", format="png", ppi=ppi, sys_inputs={"dati": dati_json})
    lato = max(struct.unpack(">II", png[16:24]))
    if lato > LATO_TELEGRAM:
        png = typst.compile(TEMPLATE, root="/", format="png", ppi=int(ppi * LATO_TELEGRAM / lato) - 1,
                            sys_inputs={"dati": dati_json})
    return png


# ── comando ────────────────────────────────────────────────────────────────────

async def _manda(msg, s: str, n: int, casa: str, trasferta: str, turno: int | None = None, x: bool = False):
    import asyncio
    d = await asyncio.to_thread(dati, s, n, casa, trasferta, None, turno, x)
    if x and d.get("proiezione") is None:              # /xpartita senza partite NBA da giocare: niente da proiettare
        await msg.reply_text(f"Nella giornata {n} non c'è più niente da giocare: il risultato è su /partita.")
        return
    png = await asyncio.to_thread(immagine, d)
    sq = d["squadre"]
    testa = f"🏅 Quasi NBA Cup · {d['cup']['fase']} (Q{turno}, giornata {n})" if turno else f"🏀 Giornata {n}"
    if x:
        pr = d["proiezione"]
        did = (f"{e(sq[0]['nome'])} ~{sq[0]['punti']} – ~{sq[1]['punti']} {e(sq[1]['nome'])} · vittoria "
               f"{pr['vittoria'][0]}% – {pr['vittoria'][1]}%")
        await msg.reply_photo(png, caption=f"🔮 Proiezione · {testa} · {did}\n<i>xFP = fantapunti attesi: la media della "
                                           "stagione con le ultime 10 partite che contano il doppio e le ultime 5 il triplo</i>",
                              parse_mode="HTML")
        return
    did = f"{e(sq[0]['nome'])} {sq[0]['punti']} – {sq[1]['punti']} {e(sq[1]['nome'])}"
    await msg.reply_photo(png, caption=f"{testa} · {did} · {d['stato']}", parse_mode="HTML")


async def _partita_cup(update, s: str, t: int, args: list[str]):
    """/partita Q1 [SQUADRA] (v7.9.1): la semifinale (Q2 la finale) della tua squadra o di SQUADRA; senza la tua
    squadra in Cup, la prima del turno."""
    import cup
    from shared import quasi_cup as QC
    msg = update.effective_message
    motivo = cup.senza_squadre(s, t)
    if motivo:
        await msg.reply_text(motivo)
        return
    sq, _n, err = leggi_argomenti(args, config.squadre())
    if err:
        await msg.reply_text(f"❌ {err}")
        return
    coppie = QC.abbinamenti(s, t)
    ids = [x["id"] for x in sq]
    if not ids:
        mia = config.squadra_del_gm(update.effective_user.id)
        ids = [mia["id"]] if mia and any(mia["id"] in cp for cp in coppie) else []
    scelta = next((cp for cp in coppie if all(i in cp for i in ids)), None) if ids else coppie[0]
    if not scelta:
        elenco = "; ".join(f"{config.nome(a)} – {config.nome(b)}" for a, b in coppie)
        await msg.reply_text(f"{', '.join(config.nome(i) for i in ids)}: non nella Q{t} della Quasi NBA Cup. "
                             f"Le partite: {elenco}.")
        return
    try:
        await _manda(msg, s, cup.giornata_turno(s, t)["numero"], scelta[0], scelta[1], turno=t)
    except Exception as err:
        logger.warning("/partita Q%s: %s", t, err)
        await msg.reply_text(f"❌ Non riesco a preparare la partita: {e(str(err))[:200]}", parse_mode="HTML")


async def cmd_partita(update, context):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
    msg = update.effective_message
    cmd = "partita"
    s = config.stagione()
    import cup
    turno, args = cup.leggi_turno(context.args)
    if turno:
        await _partita_cup(update, s, turno, args)
        return
    sq, n, err = leggi_argomenti(args, config.squadre())
    if err:
        from shared import esempi as ES
        a, b = ES.due()
        await msg.reply_text(f"❌ {err}\nUso: /{cmd} [SQUADRA] [GN] oppure /{cmd} SQUADRA SQUADRA "
                             f"(es. /{cmd} {a} G3, /{cmd} {a} - {b}; Quasi NBA Cup: /{cmd} Q1, /{cmd} Q2)")
        return
    if not sq:
        mia = config.squadra_del_gm(update.effective_user.id)
        if not mia:
            from shared import esempi as ES
            await msg.reply_text(f"Uso: /{cmd} SQUADRA [GN] oppure /{cmd} SQUADRA SQUADRA (es. /{cmd} {ES.squadra()} G3).")
            return
        sq = [mia]
    if len(sq) == 2:
        lista = sfide(s, sq[0]["id"], sq[1]["id"])
        if n:
            lista = [x for x in lista if x["giornata"] == n]
        if not lista:
            await msg.reply_text(f"{e(sq[0]['nome'])} e {e(sq[1]['nome'])} non si affrontano"
                                 + (f" nella giornata {n}." if n else " in questa stagione."), parse_mode="HTML")
            return
        if len(lista) > 1:
            kb = [[B(f"G{y['giornata']}: {config.nome(y['casa'])} – {config.nome(y['trasferta'])}",
                     callback_data=f"pt:{y['giornata']}:{y['casa']}:{y['trasferta']}")] for y in lista]
            await msg.reply_text("Quale partita?", reply_markup=K(kb))
            return
        sfida = lista[0]
    else:
        g = db.giornata(s, n) if n else giornata_di_default(s)
        if not g:
            await msg.reply_text("Nessuna giornata in calendario." if not n else f"Giornata {n} non trovata.")
            return
        p = db.partita_squadra(s, g["numero"], sq[0]["id"])
        if not p:
            await msg.reply_text(f"{e(sq[0]['nome'])} non gioca nella giornata {g['numero']}.", parse_mode="HTML")
            return
        sfida = {"giornata": g["numero"], "casa": p["casa"], "trasferta": p["trasferta"]}
    try:
        await _manda(msg, s, sfida["giornata"], sfida["casa"], sfida["trasferta"])
    except Exception as err:
        logger.warning("/%s: %s", cmd, err)
        await msg.reply_text(f"❌ Non riesco a preparare la partita: {e(str(err))[:200]}", parse_mode="HTML")


async def cb_partita(update, context):
    q = update.callback_query
    _, n, casa, tr = q.data.split(":")
    await q.answer()
    try:
        await q.edit_message_text(f"⏳ Giornata {n}: {config.nome(casa)} – {config.nome(tr)}…")
        await _manda(q.message, config.stagione(), int(n), casa, tr)
    except Exception as err:
        logger.warning("/partita: %s", err)
        await q.message.reply_text(f"❌ Non riesco a preparare la partita: {e(str(err))[:200]}")


def get_handlers() -> list:
    from telegram.ext import CallbackQueryHandler, CommandHandler
    return [CommandHandler("partita", cmd_partita), CallbackQueryHandler(cb_partita, pattern=r"^pt:\d+:")]
