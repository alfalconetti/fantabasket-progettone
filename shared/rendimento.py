"""
/rendimento GIOCATORE e /rendimento_carriera GIOCATORE (v7.4.0, Luca 09/11, mockup approvato): in loucabot e nel
bot principale (lì solo in privato, come /player). Disegno in rendimento.typ, stile di /carriera.

/rendimento: la stagione in corso partita per partita dai tabellini ESPN, tutte le partite (regular season, play-in
e playoff; play-in e playoff accorpati, in fondo dorato, col rombo). Punti col colore della squadra del fantabasket in
cui era quel giorno (dal registro dei movimenti: l'ultimo movimento prima della palla a due; grigio se libero), × se
non ha giocato (o 0 con 0 minuti: non fa media, come in /player). Due linee: media delle ultime 5 e media dall'inizio
della stagione. Sotto, una fascia per ogni periodo in una squadra, con la sua media. In alto la media della stagione
come in /player (regular season e play-in), e quella dei playoff se ci sono.

/rendimento_carriera: una barra per stagione con la fantamedia di Basketball-Reference (regular season, l'ultima
istantanea di ogni stagione; chi ha cambiato squadra: la riga del totale e sotto tutte le squadre in ordine), la
stagione in corso dai tabellini ESPN (lo stesso numero di /player); il tondo della squadra del fantabasket (a fine
stagione, o adesso). Se il nome non è nell'anagrafica del bot cerca tra tutti i nomi di Basketball-Reference: anche
i giocatori storici (i dati partono dal 1979-80).
"""
import html
import json
import os
from datetime import date, datetime, timezone


from shared import giocatore as G
from shared import lettura as L
from shared import non_ufficiale as NU
from shared import pagine as PG
from shared.numeri import testo as tp

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rendimento.typ")
# /rendimento_carriera resta col disegno di prima (Luca, 11/11): il suo template a parte
TEMPLATE_CARRIERA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rendimento_carriera.typ")
TIPI_TUTTE = (2, 3, 5)           # regular season, playoff, play-in (la preseason no)
LIBERO = "#A7B0C0"


def e(x) -> str:
    return html.escape(str(x), quote=False)


def _t(x: float) -> str:
    return tp(x)        # v8.5.1 (Luca, 07/12): le medie esatte, l'ottavo solo nei punteggi


def _iniziali(nome: str) -> str:
    p = [x for x in (nome or "").split() if x[:1].isalpha()]
    return "".join(x[0] for x in p[:2]).upper() or "?"


def etichetta_stagione(s: int | str) -> str:
    """Basketball-Reference: «2025» è la 2024-25 → «24-25»."""
    s = int(s)
    return f"{(s - 1) % 100:02d}-{s % 100:02d}"


# ── squadre del fantabasket nel tempo ─────────────────────────────────────────

def movimenti(gid: int) -> list[dict]:
    """I movimenti del giocatore (vista movimenti_giocatori del registro), in ordine."""
    return L.q("""SELECT team_id_a, timestamp FROM movimenti_giocatori WHERE giocatore_id = %s
                  ORDER BY timestamp, id""", (gid,), many=True) or []


def squadra_al(mov: list[dict], quando) -> str | None:
    """La squadra del fantabasket a un istante: quella dell'ultimo movimento fino ad allora (None = libero)."""
    team = None
    for m in mov:
        if m["timestamp"] <= quando:
            team = m["team_id_a"]
        else:
            break
    return team


# senza un colore scelto con /palette (colore_header) ogni squadra ne prende uno di questi, sempre lo stesso (ordine di
# teams.json): così due squadre non hanno lo stesso blu di default
TAVOLOZZA = ["#7A1F2B", "#1F6E43", "#1F4E79", "#8E5A00", "#5B2C83", "#00695C", "#B23A48", "#2E7D32", "#283593", "#6D4C41",
             "#AD1457", "#00838F", "#9E6B00", "#455A64", "#4E342E", "#1565C0", "#827717", "#6A1B9A", "#C62828", "#2E4057",
             "#00796B", "#5D4037", "#3949AB", "#7B1FA2"]


def colore_squadra(t: dict) -> str:
    if t.get("colore_header") and L.colore(t) == t.get("colore_header"):
        return L.colore(t)
    ids = [x["id"] for x in L.squadre()]
    i = ids.index(t["id"]) if t.get("id") in ids else sum(map(ord, t.get("id", ""))) 
    return TAVOLOZZA[i % len(TAVOLOZZA)]


def _info_squadra(team_id: str | None) -> dict:
    if not team_id:
        return {"nome": "Libero", "colore": LIBERO, "logo": ""}
    t = L.squadra(team_id) or {"id": team_id, "nome": team_id}
    return {"nome": t.get("nome", team_id), "colore": colore_squadra(t), "logo": L.logo(team_id)}


def _testata(gid: int | None, nome: str, etichetta: bool = False) -> dict:
    """Foto, iniziali e la riga sotto il nome (squadra NBA, età, squadra del fantabasket e contratto). Con etichetta
    (v7.16.0, Luca 16/11, mockup approvato: /rendimento e /confronto della stagione) la squadra del fantabasket e il
    contratto non stanno nella riga ma in «contratto» {squadra, colore, importo, anni, testo}, per l'etichetta in
    evidenza come nel roster; /rendimento_carriera e /confronto_carriera restano com'erano."""
    if gid is None:
        return {"nome": nome, "iniziali": _iniziali(nome), "foto": "", "sotto": "dati storici di Basketball-Reference · non è nel bot"}
    g = L.q("SELECT nome_common, espn_id, data_nascita FROM giocatori WHERE id = %s", (gid,), one=True) or {}
    pezzi = []
    if g.get("espn_id"):
        nba = L.squadre_roster([g["espn_id"]]).get(g["espn_id"])
        if nba:
            pezzi.append(nba)
    if g.get("data_nascita"):
        pezzi.append(f"{G.eta(g['data_nascita'])} anni")
    c = L.q("SELECT team_id, importo, anni_originali, stagione_firma FROM contratti WHERE giocatore_id = %s AND attivo LIMIT 1",
            (gid,), one=True)
    out = {"nome": g.get("nome_common") or nome, "iniziali": _iniziali(g.get("nome_common") or nome),
           "foto": L.foto(g.get("espn_id")) or ""}
    if etichetta:
        out["sotto"] = " · ".join(pezzi)
        out["contratto"] = etichetta_contratto(gid)
        return out
    pezzi.append(f"{L.nome(c['team_id'])}, {tp(c['importo'])} × {c['anni_originali']}" if c else "free agent")
    return {**out, "sotto": " · ".join(pezzi)}


def etichetta_contratto(gid: int) -> dict:
    """{squadra, colore, importo, anni, testo} per l'etichetta: la bolla come nel roster («25M», «×3»; 10-day «10d»,
    contratto finito «×0»); per i free agent «svincolato» e per chi ha solo i diritti rookie «diritti»."""
    c = L.q("""SELECT team_id, importo, anni_originali, stagione_firma, tipo FROM contratti
               WHERE giocatore_id = %s AND attivo LIMIT 1""", (gid,), one=True)
    if c:
        anni = int(c["anni_originali"]) - (int(L.stagione()) - int(c["stagione_firma"]))
        return {"squadra": L.nome(c["team_id"]), "colore": colore_squadra(L.squadra(c["team_id"]) or {"id": c["team_id"]}),
                "importo": f"{c['importo']}M", "anni": "10d" if c["tipo"] == "10day" else f"×{max(anni, 0)}", "testo": ""}
    d = L.q("""SELECT team_id FROM rookie WHERE giocatore_id = %s AND NOT firmato AND NOT diritti_scaduti
               ORDER BY id DESC LIMIT 1""", (gid,), one=True)
    if d:
        return {"squadra": L.nome(d["team_id"]), "colore": colore_squadra(L.squadra(d["team_id"]) or {"id": d["team_id"]}),
                "importo": "", "anni": "", "testo": "diritti rookie"}
    return {"squadra": "Free agent", "colore": "#1B8A4B", "importo": "", "anni": "", "testo": "svincolato"}


# ── /rendimento: la stagione ──────────────────────────────────────────────────

MESI = ("", "gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic")
MIN_PARTITE = 5          # sotto, /rendimento non disegna niente: troppo pochi dati (Luca, 11/11)

def partite(atleta: str, stagione: str) -> list[dict]:
    return L.q("""SELECT t.*, p.tipo, p.inizio, p.data_et, p.casa, p.trasferta FROM nba_tabellini t
                  JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE t.atleta = %s AND p.stagione = %s AND p.tipo = ANY(%s) ORDER BY p.inizio""",
               (atleta, stagione, list(TIPI_TUTTE)), many=True) or []


def _asse(valori: list[float]) -> tuple[int, int, int]:
    alto = max([40.0] + [v + 4 for v in valori])          # spazio sopra per le etichette
    basso = min([0.0] + valori)
    hi = int(-(-alto // 10) * 10)
    lo = int((basso // 10) * 10)
    passo = 10 if hi - lo <= 70 else 20
    return lo, hi, passo


def nostri_playoff(stagione: str | None = None) -> dict | None:
    """Le date dei nostri playoff (v7.9.7, Luca 15/11): dalle giornate P in calendario (lega_giornate, tipo playoff) o,
    prima del passaggio ai playoff, da quelle importate (lega_giornate_playoff). {dal, al, n} o None."""
    s = stagione or L.stagione()
    for sql in ("SELECT MIN(dal) AS dal, MAX(al) AS al, COUNT(*) AS n FROM lega_giornate WHERE stagione = %s AND tipo = 'playoff'",
                "SELECT MIN(dal) AS dal, MAX(al) AS al, COUNT(*) AS n FROM lega_giornate_playoff WHERE stagione = %s"):
        try:
            r = L.q(sql, (s,), one=True)
        except Exception:                                # tabella non ancora creata
            r = None
        if r and r.get("n"):
            return {"dal": r["dal"], "al": r["al"], "n": int(r["n"])}
    return None


def partite_tutte(atleta: str) -> list[dict]:
    """Tutte le partite del giocatore nei tabellini del bot, di ogni stagione (v7.20.2: periodi a cavallo di due
    stagioni), senza preseason, dalla più vecchia; ognuna con la sua `stagione`."""
    return L.q("""SELECT t.*, p.tipo, p.inizio, p.data_et, p.casa, p.trasferta, p.stagione FROM nba_tabellini t
                  JOIN nba_partite p ON p.espn_id = t.partita
                  WHERE t.atleta = %s AND p.tipo = ANY(%s) ORDER BY p.inizio""",
               (atleta, list(TIPI_TUTTE)), many=True) or []


def primo_dato():
    """Il giorno della prima partita (regular season, playoff, play-in) di cui il bot ha i tabellini, o None."""
    r = L.q("""SELECT MIN(p.data_et) AS d FROM nba_partite p WHERE p.tipo = ANY(%s)
               AND EXISTS (SELECT 1 FROM nba_tabellini t WHERE t.partita = p.espn_id)""", (list(TIPI_TUTTE),), one=True)
    return r["d"] if r else None


def nel_periodo(tab: list[dict], periodo) -> list[dict]:
    """Le partite (dalla più vecchia) dentro il periodo di shared.periodo (v7.20.2, Luca 21/11): da una data, tra due
    date, o dalla N-esima ultima partita giocata in poi (le DNP in mezzo restano, come tacche)."""
    if not periodo:
        return tab
    if periodo.ultime:
        giocate = [i for i, r in enumerate(tab) if L.conta(r)]
        return tab[giocate[-periodo.ultime]:] if len(giocate) >= periodo.ultime else tab[giocate[0]:] if giocate else []
    return [r for r in tab if (not periodo.dal or r["data_et"] >= periodo.dal) and (not periodo.al or r["data_et"] <= periodo.al)]


def _partite_txt(n: int) -> str:
    return f"{n} {'partita' if n == 1 else 'partite'}"


def stagione_principale(tab: list[dict]) -> str:
    """La stagione con più partite giocate tra quelle `tab` (a parità la più recente)."""
    conta = {}
    for r in tab:
        if L.conta(r):
            conta[r["stagione"]] = conta.get(r["stagione"], 0) + 1
    return max(conta or {r["stagione"]: 0 for r in tab}, key=lambda st: (conta.get(st, 0), st))


# ── v7.24.0 (Luca, 22/11, mockup approvato): la distribuzione dei fantapunti e il decile nella lega ──

MIN_LEGA = 10            # nel confronto con la lega entra chi ha almeno tante partite giocate (Luca, 22/11)


def quantile(v: list[float], q: float) -> float:
    """Il quantile `q` (0–1) di `v`, con l'interpolazione lineare (come numpy di default)."""
    s = sorted(v)
    if not s:
        return 0.0
    x = q * (len(s) - 1)
    i = int(x)
    return s[i] if i + 1 >= len(s) else s[i] + (s[i + 1] - s[i]) * (x - i)


def medie_lega(stagione: str | None = None, dal=None, al=None, tipi=None) -> dict[str, tuple[float, int]]:
    """La fantamedia di ogni giocatore della lega NBA, dai tabellini del bot: in una stagione o tra due giorni (data
    ET), solo le partite in cui ha giocato davvero (L.conta). {atleta: (media, partite)}."""
    tipi = list(tipi or G.TIPI)
    if stagione:
        righe = L.q("""SELECT t.* FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                       WHERE p.stagione = %s AND p.tipo = ANY(%s)""", (stagione, tipi), many=True) or []
    else:
        righe = L.q("""SELECT t.* FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                       WHERE p.data_et BETWEEN %s AND %s AND p.tipo = ANY(%s)""", (dal, al, tipi), many=True) or []
    fp = {}
    for r in righe:
        if L.conta(r):
            fp.setdefault(r["atleta"], []).append(NU.fp(r))
    return {a: (sum(v) / len(v), len(v)) for a, v in fp.items()}


def primo_nel_tratto(stagione: str | None = None, dal=None, al=None, tipi=None):
    """Il primo giorno coi tabellini del bot nello stesso tratto del confronto con la lega (la stagione o i giorni),
    non il primo in assoluto: la stagione 2025-26 ha solo qualche serata (Luca, 22/11)."""
    tipi = list(tipi or G.TIPI)
    filtro, arg = ("p.stagione = %s", (stagione,)) if stagione else ("p.data_et BETWEEN %s AND %s", (dal, al))
    r = L.q(f"""SELECT MIN(p.data_et) AS d FROM nba_partite p WHERE {filtro} AND p.tipo = ANY(%s)
                AND EXISTS (SELECT 1 FROM nba_tabellini t WHERE t.partita = p.espn_id)""", (*arg, tipi), one=True)
    return r["d"] if r else None


def decile(media: float, altri: list[float]) -> tuple[int, int]:
    """(decile 1–10, percentuale dei giocatori con una media più bassa) di `media` tra le medie `altri`."""
    if not altri:
        return 0, 0
    pct = 100 * sum(1 for x in altri if x < media) / len(altri)
    return min(10, int(pct // 10) + 1), int(pct)


# v7.34.0 (Luca, 22/11 e 26/11): il percentile nel ruolo, tra i giocatori eleggibili nello stesso gruppo di posizioni
GRUPPI_RUOLO = (("G", "guardie", {"PG", "SG"}), ("F", "ali", {"SF", "PF"}), ("C", "centri", {"C"}))


def posizioni_atleti() -> dict[str, set]:
    """{atleta ESPN: posizioni eleggibili} da posizioni_attuali del bot principale ({} se la tabella non c'è)."""
    try:
        rr = L.q("""SELECT g.espn_id, p.posizioni FROM posizioni_attuali p JOIN giocatori g ON g.id = p.giocatore_id
                    WHERE g.espn_id IS NOT NULL""", many=True) or []
    except Exception:
        return {}
    return {str(r["espn_id"]): set((r["posizioni"] or "").split(",")) - {""} for r in rr}


def testo_ruolo(media: float, atleta: str, tutte: dict, posizioni: dict) -> str:
    """«Tra le guardie: 8° decile, meglio del 74% (96 giocatori)», un pezzo per ogni gruppo in cui è eleggibile;
    stessi giocatori del decile della lega (almeno MIN_LEGA partite, lui escluso)."""
    sue = posizioni.get(str(atleta)) or set()
    pezzi = []
    for _, nome, pos in GRUPPI_RUOLO:
        if not sue & pos:
            continue
        altri = [m for a, (m, n) in tutte.items() if n >= MIN_LEGA and a != atleta and (posizioni.get(str(a)) or set()) & pos]
        if altri:
            dec, pct = decile(media, altri)
            pezzi.append(f"tra {'i' if nome == 'centri' else 'le'} {nome} {dec}° decile, meglio del {pct}% ({len(altri)})")
    return ("Nel ruolo: " + " · ".join(pezzi)) if pezzi else ""


def distribuzione(vals: list[float], media: float, atleta: str, stagione: str | None = None, dal=None, al=None,
                  tipi=None) -> dict | None:
    """Il box plot dei fantapunti (minimo, 10°, 25°, mediana, 75°, 90° percentile, massimo) e il decile della sua
    media tra i giocatori della lega con almeno MIN_LEGA partite nello stesso tratto (lui escluso dal conteggio)."""
    if len(vals) < MIN_PARTITE:
        return None
    pc = {k: quantile(vals, q) for k, q in (("d1", .1), ("q1", .25), ("med", .5), ("q3", .75), ("d9", .9))}
    lo = min(0, int(min(vals) // 10) * 10)
    scala = max(40, int(-(-(max(vals) + 1) // 10) * 10))
    testo = (f"mediana {_t(pc['med'])} · metà delle partite tra {_t(pc['q1'])} e {_t(pc['q3'])} · "
             f"8 su 10 tra {_t(pc['d1'])} e {_t(pc['d9'])}")
    lega = ""
    try:
        tutte = medie_lega(stagione, dal, al, tipi)
    except Exception:                                    # senza tabellini della lega: niente decile
        tutte = {}
    altri = [m for a, (m, n) in tutte.items() if n >= MIN_LEGA and a != atleta]
    if altri:
        dec, pct = decile(media, altri)
        pd = primo_nel_tratto(stagione, dal, al, tipi)
        lega = (f"{dec}° decile della lega: media migliore del {pct}% dei giocatori con almeno {MIN_LEGA} partite "
                f"({len(altri)} giocatori" + (f", dati dal {pd:%d/%m/%Y}" if pd else "") + ")")
        if len(vals) < MIN_LEGA:
            lega += f" · lui ne ha solo {len(vals)}: confronto indicativo"
    ruolo = testo_ruolo(media, atleta, tutte, posizioni_atleti()) if altri else ""
    return {**{k: round(v, 3) for k, v in pc.items()}, "min": min(vals), "max": max(vals), "lo": lo, "scala": scala,
            "testo": testo, "lega": lega, "ruolo": ruolo}


def _partite_stagione(tab: list, mov) -> tuple[list, list, list]:
    """Una voce per partita (punti, squadra del fanta di quel giorno, medie progressiva e delle ultime 5), più i
    fantapunti di regular season/play-in e di playoff NBA."""
    out, contano, reg, post = [], [], [], []
    for r in tab:
        conta = L.conta(r)
        fp = NU.fp(r) if conta else None                 # v7.20.1: in klra coi fantapunti del sistema
        sq = squadra_al(mov, r["inizio"])
        if fp is not None:
            contano.append(fp)
            (reg if r["tipo"] in G.TIPI else post).append(fp)
        avv = r["trasferta"] if r["squadra"] == r["casa"] else r["casa"]
        out.append({"fp": fp, "sq": sq or "_libero", "tipo": "rs" if r["tipo"] == 2 else "post", "media_player": r["tipo"] in G.TIPI,
                    "prog": round(sum(contano) / len(contano), 3) if fp is not None else None,
                    "mobile": round(sum(contano[-5:]) / 5, 3) if fp is not None and len(contano) >= 5 else None,
                    "data": r["data_et"], "avv": avv, "stagione": r["stagione"]})
    passo = max(1, round(len(out) / 8))
    for i, p in enumerate(out):
        giorno = p.pop("data")
        p["giorno"] = giorno.isoformat()                 # per /confronto: le partite dei due giocatori allineate per data
        p["data_lbl"] = f"{giorno:%d/%m}" if i % passo == 0 else ""
    return out, reg, post


def _fasce(out: list) -> list[dict]:
    """Periodi consecutivi nella stessa squadra del fantabasket, con la media e le partite di ognuno."""
    fasce = []
    for i, p in enumerate(out):
        if fasce and fasce[-1]["sq"] == p["sq"]:
            fasce[-1]["a"] = i
        else:
            fasce.append({"sq": p["sq"], "da": i, "a": i})
    for f in fasce:
        v = [p["fp"] for p in out[f["da"]:f["a"] + 1] if p["fp"] is not None]
        f["media"] = _t(sum(v) / len(v)) if v else "—"
        f["g"] = len(v)
    return fasce


def _riquadri(out: list, giocate: list, media: float, ha_media: bool, sotto: list, bi, stagioni: list) -> list[dict]:
    """I quattro riquadri della testata (v7.6.2): fantamedia, ultime 5, migliore, peggiore."""
    ult = [out[i]["fp"] for i in giocate[-5:]]
    u5 = sum(ult) / len(ult) if ult else 0.0
    wi = min(giocate, key=lambda i: out[i]["fp"], default=None)
    quando = lambda i: f"vs {out[i]['avv']} · {date.fromisoformat(out[i]['giorno']):%d/%m}" + (
        f"/{out[i]['giorno'][2:4]}" if len(stagioni) > 1 else "")
    sotto_fm = sotto[0] + (f" · {sotto[1]}" if len(sotto) > 2 else "")
    return [{"t": "Fantamedia", "v": _t(media) if ha_media else "—", "s": sotto_fm},
            {"t": "Ultime 5", "v": _t(u5) if ult else "—",
             "s": ("▲ sopra la media" if u5 >= media else "▼ sotto la media") if ult else ""},
            {"t": "Migliore", "v": _t(out[bi]["fp"]) if bi is not None else "—", "s": quando(bi) if bi is not None else ""},
            {"t": "Peggiore", "v": _t(out[wi]["fp"]) if wi is not None else "—", "s": quando(wi) if wi is not None else ""}]


def _sotto(tab: list, reg: list, post: list, out: list, bi) -> list[str]:
    sotto = [f"{len(reg)} partite su {sum(1 for r in tab if r['tipo'] in G.TIPI)}"]
    if post or any(r["tipo"] == 3 for r in tab):
        sotto.append(f"playoff {_t(sum(post) / len(post)) if post else '—'} ({len(post)})")
    if bi is not None:
        sotto.append(f"migliore {_t(out[bi]['fp'])}")
    return sotto


def _nostri_playoff_nel_grafico(out: list, stagioni: list, riquadri: list) -> tuple[dict | None, list]:
    """v7.9.7 (Luca, 15/11): i nostri playoff, fascia gialla e riquadro al posto del peggiore se ci ha giocato
    (v7.20.2: una fascia per ogni stagione del periodo). Cambia `riquadri` sul posto."""
    fanta_tutte, dentro_tutti, nn = [], [], []
    for st_ in stagioni:
        npo = nostri_playoff(st_)
        if not npo:
            continue
        dentro = [i for i, p in enumerate(out) if npo["dal"].isoformat() <= p["giorno"] <= npo["al"].isoformat()]
        if dentro:
            fanta_tutte.append({"da": dentro[0], "a": dentro[-1], "n": npo["n"]})
            dentro_tutti += dentro
            nn.append(npo["n"])
    v = [out[i]["fp"] for i in dentro_tutti if out[i]["fp"] is not None]
    if v:
        riquadri[3] = {"t": "Nei nostri playoff", "v": _t(sum(v) / len(v)),
                       "s": (f"P1–P{nn[0]} · " if len(nn) == 1 else "") + _partite_txt(len(v))}
    return (fanta_tutte[0] if fanta_tutte else None), fanta_tutte


def _asse_x(out: list) -> tuple[list, list]:
    """I mesi sull'asse e, v7.16.0 (Luca, 16/11), la data di una partita ogni 5, non attaccata all'inizio di un mese."""
    mesi, prima = [], None
    for i, p in enumerate(out):
        m = p["giorno"][:7]
        if m != prima:
            mesi.append({"i": i, "lbl": MESI[int(m[5:7])]})
            prima = m
    date_x = [{"i": i, "lbl": f"{p['giorno'][8:10]}/{p['giorno'][5:7]}"} for i, p in enumerate(out)
              if i % 5 == 2 and all(abs(i - m["i"]) > 1 for m in mesi)]
    return mesi, date_x


def _riquadro_periodo(tab: list, espn_id, n_p: int, media: float, ha_media: bool) -> dict:
    """Col periodo il primo riquadro: la media nel periodo e quella della stagione principale."""
    from shared import periodo as PER
    princ = stagione_principale(tab)
    rs = [NU.fp(r) for r in partite(espn_id, princ) if r["tipo"] in G.TIPI and L.conta(r)]
    return {"t": "Nel periodo", "v": _t(media) if ha_media else "—",
            "s": f"{_partite_txt(n_p)} · {PER.stagione_txt(princ)}: {_t(sum(rs) / len(rs)) if rs else '—'}"}


def _distribuzione_grafico(distr: bool, col_periodo: bool, base: list, media: float, espn_id, out: list, stagione: str, tipi):
    """v7.24.0: la distribuzione delle partite che fanno la media grande e il decile nella lega nello stesso tratto
    (la stagione, o i giorni del periodo). /confronto non la disegna (distr=False): niente giro sulla lega."""
    if not distr:
        return None
    if col_periodo:
        return distribuzione(base, media, espn_id, dal=date.fromisoformat(out[0]["giorno"]),
                             al=date.fromisoformat(out[-1]["giorno"]), tipi=tipi)
    return distribuzione(base, media, espn_id, stagione=stagione, tipi=tipi)


def dati_stagione(gid: int, stagione: str | None = None, periodo=None, distr: bool = True) -> dict | None:
    """Il JSON per rendimento.typ, la stagione partita per partita. Con `periodo` (shared.periodo.Periodo, v7.20.2) solo
    le partite del periodo, anche a cavallo di due stagioni (una linea dove inizia la nuova), con accanto la fantamedia
    della stagione principale (quella con più partite nel periodo, a parità la più recente).
    (v9.4.20: divisa in funzioni più piccole, stesso risultato.)"""
    from shared import periodo as PER
    stagione = stagione or L.stagione()
    g = L.q("SELECT nome_common, espn_id FROM giocatori WHERE id = %s", (gid,), one=True)
    if not g or not g.get("espn_id"):
        return None
    col_periodo = bool(periodo and (periodo.dal or periodo.al or periodo.ultime))
    if col_periodo:
        tab = nel_periodo(partite_tutte(g["espn_id"]), periodo)
    else:
        tab = [{**r, "stagione": stagione} for r in partite(g["espn_id"], stagione)]
    if not tab:
        return None
    out, reg, post = _partite_stagione(tab, movimenti(gid))
    fasce = _fasce(out)
    squadre = {s: _info_squadra(None if s == "_libero" else s) for s in {p["sq"] for p in out}}
    vals = [p["fp"] for p in out if p["fp"] is not None]
    lo, hi, passo_y = _asse(vals)
    bi = max((i for i, p in enumerate(out) if p["fp"] is not None), key=lambda i: out[i]["fp"], default=None)
    # v7.20.2: stagioni nel grafico, e per ognuna dove iniziano play-in e playoff NBA
    stagioni = list(dict.fromkeys(p["stagione"] for p in out))
    sep = [{"i": i, "lbl": PER.stagione_txt(p["stagione"])} for i, p in enumerate(out) if i and p["stagione"] != out[i - 1]["stagione"]]
    post_inizi = [i for i, p in enumerate(out) if p["tipo"] == "post" and (i == 0 or out[i - 1]["tipo"] != "post"
                                                                          or out[i - 1]["stagione"] != p["stagione"])]
    i_post = post_inizi[0] if post_inizi else None
    media = sum(reg) / len(reg) if reg else (sum(vals) / len(vals) if vals else 0.0)
    ha_media = bool(reg or vals)
    sotto = _sotto(tab, reg, post, out, bi)
    giocate = [i for i, p in enumerate(out) if p["fp"] is not None]
    riquadri = _riquadri(out, giocate, media, ha_media, sotto, bi, stagioni)
    titolo = PER.stagioni_txt(stagioni).capitalize()
    media_lbl = "media della stagione"
    if col_periodo:                                       # v7.20.2: col periodo, titolo che dice il vero
        riquadri[0] = _riquadro_periodo(tab, g["espn_id"], len(reg) if reg else len(vals), media, ha_media)
        titolo += " · " + PER.descrizione_vera(periodo, len(giocate), primo_dato())
        media_lbl = "media del periodo"
    fanta, fanta_tutte = _nostri_playoff_nel_grafico(out, stagioni, riquadri)
    mesi, date_x = _asse_x(out)
    # la distribuzione: regular season e play-in, o tutte se non ce ne sono
    distr = _distribuzione_grafico(distr, col_periodo, reg or vals, media, g["espn_id"], out, stagione, G.TIPI if reg else TIPI_TUTTE)
    return {"modo": "stagione", **_testata(gid, g["nome_common"], etichetta=True), "distr": distr,
            "riquadri": riquadri, "mesi": mesi, "date": date_x, "media_val": media, "giocate": len(giocate),
            "y_barre": max(40, int(-(-(max(vals, default=0) + 6) // 10) * 10)),
            "titolo": titolo, "media_lbl": media_lbl, "media_big": _t(media) if ha_media else "—",
            "media_sotto": " · ".join(sotto), "partite": out, "squadre": squadre, "fasce": fasce, "fanta": fanta,
            "fanta_tutte": fanta_tutte, "stagioni": stagioni, "stagioni_sep": sep, "post_inizi": post_inizi,
            "y_min": lo, "y_max": hi, "y_passo": passo_y, "post": i_post,
            "migliore": ({"i": bi, "fp": out[bi]["fp"], "t": f"{_t(out[bi]['fp'])} vs {out[bi]['avv']}"} if bi is not None
                         else {"i": 0, "fp": 0, "t": ""})}


# ── /rendimento_carriera ───────────────────────────────────────────────────────

BREF_STAT = "fgm, fga, fg3m, fg3a, ftm, fta, orb, drb, trb, ast, stl, blk, tov, pf, pts"   # per i pesi di klra
# v7.26.0: le 9 categorie in carriera, coi nomi dei tabellini ESPN ← colonne di Basketball-Reference
CAT_BREF = {"minuti": "mp", "pts": "pts", "reb": "trb", "ast": "ast", "stl": "stl", "blk": "blk", "tov": "tov",
            "tpm": "fg3m", "tpa": "fg3a", "fgm": "fgm", "fga": "fga", "ftm": "ftm", "fta": "fta"}


def stagioni_bref(nome_bref: str) -> list[dict]:
    """Per ogni stagione di Basketball-Reference: l'ultima istantanea di ogni riga (squadra o totale)."""
    righe = L.q(f"""SELECT DISTINCT ON (stagione, team) stagione, team, g, mp, fantamedia, id, {BREF_STAT},
                          MIN(id) OVER (PARTITION BY stagione, team) AS primo
                   FROM bref_stats WHERE nome_bref = %s AND fantamedia IS NOT NULL ORDER BY stagione, team, timestamp DESC, id DESC""",
                (nome_bref,), many=True) or []
    per = {}
    for r in righe:
        per.setdefault(r["stagione"], []).append(r)
    out = []
    for s, rr in sorted(per.items(), key=lambda x: int(x[0])):
        tot = [r for r in rr if (r["team"] or "").upper() in ("TOT",) or (r["team"] or "").upper().endswith("TM")]
        squadre = sorted([r for r in rr if r not in tot], key=lambda r: r["primo"])
        base = tot[0] if tot else max(rr, key=lambda r: r["g"] or 0)
        g = int(base["g"] or 0)
        out.append({"stagione": int(s), "g": g, "mp": float(base["mp"] or 0),
                    "fm": NU.fm_bref(base), "teams": [r["team"] for r in squadre if r["team"]] or [base["team"] or ""],
                    # v7.26.0: i totali della stagione (medie a partita × partite) per le 9 categorie in carriera
                    "tot": {k: float(base.get(c) or 0) * g for k, c in CAT_BREF.items()}})
    return out


def _righe_squadre(teams: list[str]) -> list[str]:
    if len(teams) <= 2:
        return ["·".join(teams)]
    meta = (len(teams) + 1) // 2
    return ["·".join(teams[:meta]), "·".join(teams[meta:])]


def stagione_in_corso(atleta: str, stagione: str) -> dict | None:
    """La stagione in corso dai tabellini ESPN, come la media di /player (regular season e play-in)."""
    tab = [r for r in partite(atleta, stagione) if r["tipo"] in G.TIPI]
    contano = [r for r in tab if L.conta(r)]
    if not contano:
        return None
    teams = []
    for r in tab:
        if r["squadra"] and r["squadra"] not in teams:
            teams.append(r["squadra"])
    tot = {k: float(sum(int(r.get(k) or 0) for r in contano)) for k in CAT_BREF if k != "reb"}
    tot["reb"] = float(sum(int(r.get("oreb") or 0) + int(r.get("dreb") or 0) for r in contano))
    return {"stagione": int(stagione) + 1, "g": len(contano), "mp": sum(int(r["minuti"] or 0) for r in contano) / len(contano),
            "fm": sum(NU.fp(r) for r in contano) / len(contano), "teams": teams, "in_corso": True, "tot": tot}


def nove_categorie(stagioni: list[dict]) -> tuple[list[dict], str]:
    """v7.26.0 (Luca, 23/11, mockup approvato): le 9 categorie a partita di tutta la carriera, come in /player: medie
    pesate sulle partite (i totali di ogni stagione insieme), FG% e FT% come segnati / tentati di tutta la carriera.
    (riquadri, riga sotto)."""
    n = sum(x["g"] for x in stagioni)
    if not n:
        return [], ""
    tot = {k: sum(x.get("tot", {}).get(k, 0.0) for x in stagioni) for k in CAT_BREF}
    m = lambda k: f"{tot[k] / n:.1f}".replace(".", ",")
    pc = lambda f, t: f"{100 * tot[f] / tot[t]:.1f}".replace(".", ",") if tot[t] else "—"
    medie = [{"t": "pts", "v": m("pts")}, {"t": "reb", "v": m("reb")}, {"t": "ast", "v": m("ast")}, {"t": "stl", "v": m("stl")},
             {"t": "blk", "v": m("blk")}, {"t": "to", "v": m("tov")}, {"t": "3pm", "v": m("tpm")},
             {"t": "FG%", "v": pc("fgm", "fga")}, {"t": "FT%", "v": pc("ftm", "fta")}]
    corso = next((x for x in stagioni if x.get("in_corso")), None)
    lbl = lambda y: f"{y - 1}-{y % 100:02d}"
    fonti = ("da Basketball-Reference" + (f", la {lbl(corso['stagione'])} dai tabellini ESPN" if corso else "")
             if len(stagioni) > (1 if corso else 0) else "dai tabellini ESPN")
    ns = len(stagioni)
    sotto = (f"{n:,}".replace(",", ".") + f" {'partita' if n == 1 else 'partite'} in {ns} {'stagione' if ns == 1 else 'stagioni'} · "
             f"{m('minuti')} min · FG {m('fgm')}/{m('fga')} · 3P {m('tpm')}/{m('tpa')}"
             + (f" ({pc('tpm', 'tpa')}%)" if tot["tpa"] else "") + " · "
             f"FT {m('ftm')}/{m('fta')} · {fonti}")
    return medie, sotto


def stagioni_carriera(gid: int | None, nome_bref: str) -> tuple[list[dict], dict | None]:
    """Le stagioni della carriera: Basketball-Reference fino alla passata, quella in corso dai tabellini ESPN
    (se il giocatore è abbinato); (stagioni, stagione in corso o None)."""
    s_ora = L.stagione()
    stagioni = [x for x in stagioni_bref(nome_bref) if x["stagione"] <= int(s_ora)]   # quella in corso: dai tabellini
    atleta = None
    if gid is not None:
        g = L.q("SELECT espn_id FROM giocatori WHERE id = %s", (gid,), one=True) or {}
        atleta = g.get("espn_id")
    corso = stagione_in_corso(atleta, s_ora) if atleta else None
    if corso:
        stagioni.append(corso)
    elif gid is None:
        stagioni += [x for x in stagioni_bref(nome_bref) if x["stagione"] > int(s_ora)]
    return stagioni, corso


def media_carriera(gid: int | None, nome_bref: str) -> dict | None:
    """La fantamedia in carriera pesata sulle partite, come /rendimento_carriera (v7.18.0, riquadro di /player):
    {"media", "stagioni", "g"} o None se non c'è nessuna partita."""
    stagioni, _ = stagioni_carriera(gid, nome_bref)
    tot_g = sum(x["g"] for x in stagioni)
    if not tot_g:
        return None
    return {"media": sum(x["fm"] * x["g"] for x in stagioni) / tot_g, "stagioni": len(stagioni), "g": tot_g}


def contratto_stagione(gid: int, team_id: str, anno_fine: int) -> str:
    """Il contratto del giocatore con quella squadra nella stagione che finisce in anno_fine (v7.18.0, Luca 18/11:
    nelle bolle di /rendimento_carriera): «38M ×3» (anni rimasti in quella stagione), «5M 10d», "" se non c'è.
    Una trade sposta il contratto (contratti.team_id cambia): per la squadra che l'ha ceduto vale il contratto
    della transazione 'traded' (stesso contratto, passato alla squadra nuova)."""
    st = anno_fine - 1                                     # anno d'inizio, come contratti.stagione_firma
    try:
        c = L.q("""SELECT c.importo, c.tipo, c.anni_originali, c.stagione_firma FROM contratti c
                   WHERE c.giocatore_id = %s AND CAST(c.stagione_firma AS INT) <= %s
                     AND (CAST(c.stagione_firma AS INT) + c.anni_originali > %s OR (c.tipo = '10day' AND CAST(c.stagione_firma AS INT) = %s))
                     AND (c.team_id = %s OR EXISTS (SELECT 1 FROM movimenti_giocatori t WHERE t.tipo = 'traded' AND t.contratto_id = c.id
                                                     AND t.team_id_da = %s))
                   ORDER BY (c.team_id = %s) DESC, c.attivo DESC, c.id DESC LIMIT 1""",
                (gid, st, st, st, team_id, team_id, team_id), one=True)
    except Exception:                                      # prove senza la tabella del bot principale
        return ""
    if not c:
        return ""
    if c["tipo"] == "10day":
        return f"{c['importo']}M 10d"
    anni = int(c["anni_originali"]) - (st - int(c["stagione_firma"]))
    return f"{c['importo']}M ×{anni}"


def dati_carriera(gid: int | None, nome_bref: str, nome: str | None = None) -> dict | None:
    s_ora = L.stagione()
    stagioni, corso = stagioni_carriera(gid, nome_bref)
    if not stagioni:
        return None
    mov = movimenti(gid) if gid is not None else []
    ora = datetime.now(timezone.utc)
    out = []
    for x in stagioni:
        fanta = []
        if gid is not None and x["stagione"] >= 2027:            # il fantabasket nel bot: dal 2026-27
            # tutte le squadre del fantabasket della stagione, in ordine (Luca, 10/11): quella all'inizio (1° agosto)
            # e quelle dei movimenti fino al 1° luglio dopo (o adesso)
            inizio = datetime(x["stagione"] - 1, 8, 1, tzinfo=timezone.utc)
            fine = min(datetime(x["stagione"], 7, 1, tzinfo=timezone.utc), ora)
            ids = [squadra_al(mov, inizio)] + [m["team_id_a"] for m in mov if inizio < m["timestamp"] <= fine]
            for t_id in ids:
                if t_id and t_id not in [f["id"] for f in fanta]:
                    info = _info_squadra(t_id)
                    fanta.append({"id": t_id, "nome": info["nome"], "colore": info["colore"], "logo": info["logo"],
                                  "sigla": "".join(p[0] for p in info["nome"].split()[:3]).upper(),
                                  # v7.18.0 (Luca, 18/11; mockup approvato): il contratto di quella stagione
                                  "contratto": contratto_stagione(gid, t_id, x["stagione"])})
            # v7.44.2 (Luca, 30/11): nella stessa stagione, se il contratto non cambia (una trade lo sposta e basta),
            # la bolla resta solo sotto la prima squadra
            for prima, dopo in zip(fanta, fanta[1:]):
                if dopo["contratto"] and dopo["contratto"] == (prima.get("_c") or prima["contratto"]):
                    dopo["_c"], dopo["contratto"] = dopo["contratto"], ""
            for f in fanta:
                f.pop("_c", None)
        out.append({"lbl": etichetta_stagione(x["stagione"]), "fm": round(x["fm"], 3), "fm_t": _t(x["fm"]), "g": x["g"],
                    "min": f"{x['mp']:.1f}".replace(".", ","), "team": _righe_squadre(x["teams"]),
                    "in_corso": bool(x.get("in_corso")), "fanta": fanta})
    tot_g = sum(x["g"] for x in stagioni)
    media = sum(x["fm"] * x["g"] for x in stagioni) / tot_g if tot_g else 0.0
    _, hi, passo = _asse([x["fm"] for x in stagioni])
    nota = ("Fantamedia di ogni stagione dalle medie di Basketball-Reference (regular season), con le partite giocate"
            + (", i minuti a partita" if len(out) <= 14 else "") + " e le squadre NBA in ordine")
    if gid is not None:
        nota += (" · i tondi e i nomi colorati: le squadre del fantabasket in cui è stato nella stagione (dal 2026-27),"
                 " sotto il contratto di quella stagione (importo × anni rimasti)")
    if corso:
        nota += " · la stagione in corso dai tabellini ESPN, come /player"
    nota += " · dati dal 1979-80"
    if NU.nota_bref():                                    # v7.20.1, klra: i bonus del sistema non si calcolano dalle medie
        nota += " · " + NU.nota_bref()
    test = _testata(gid, nome or nome_bref)
    # i quattro riquadri (Luca, 11/11); senza la stagione in corso lo dice
    mi = max(range(len(out)), key=lambda i: out[i]["fm"])
    a_ora = int(s_ora)
    ora_lbl = f"{a_ora}-{(a_ora + 1) % 100:02d}"
    ul = out[-1]
    riquadri = [{"t": "Fantamedia", "v": _t(media), "s": "in carriera, pesata sulle partite"},
                {"t": "Stagioni", "v": str(len(out)), "s": f"{tot_g:,} partite".replace(",", ".")},
                {"t": "Migliore", "v": out[mi]["fm_t"], "s": out[mi]["lbl"]},
                {"t": "In corso", "v": ul["fm_t"], "s": f"{ora_lbl} · {ul['g']} G"} if ul["in_corso"] else
                {"t": "In corso", "v": "—", "s": f"non gioca nel {ora_lbl} · ultima {ul['lbl']}"}]
    medie, sotto_medie = nove_categorie(stagioni)          # v7.26.0: le 9 categorie in carriera
    return {"modo": "carriera", **test, "titolo": "Rendimento in carriera", "media_big": _t(media), "riquadri": riquadri,
            "medie": medie, "sotto_medie": sotto_medie,
            "media_val": media,
            "media_sotto": f"fantamedia in carriera · {tot_g:,} partite in {len(out)} {'stagione' if len(out) == 1 else 'stagioni'}".replace(",", "."),
            "stagioni": out, "y_max": hi, "y_passo": passo, "nota": nota}


SOMIGLIANZA = 0.88      # un nome scritto male vale per quello giusto se gli somiglia almeno così…
STACCO = 0.06           # …e più degli altri di almeno tanto


def nomi_bref(testo: str) -> list[str]:
    """I nomi di Basketball-Reference (tutti, anche i giocatori storici) che corrispondono al testo."""
    import difflib
    from shared import parole_nome as PN
    n = L.norm(PN.senza_apici(testo))
    if not n:
        return []
    tutti = [r["nome_bref"] for r in (L.q("SELECT DISTINCT nome_bref FROM bref_stats", many=True) or [])]
    v = PN.verbatim(testo)
    if v is not None:                             # v7.25.0: tra apici solo il nome esatto
        return sorted(x for x in tutti if PN.identico(v, x))
    esatti = [x for x in tutti if L.norm(x) == n or PN.stesse_parole(testo, x)]
    trovati = esatti or [x for x in tutti if n in L.norm(x) or PN.contiene_parole(testo, x)]
    if not trovati:
        # nome scritto male (Luca, 10/11: «Micheal Jordan» dava anche Jordan Mickey): i simili in ordine di somiglianza,
        # e se il primo è nettamente il più vicino solo lui
        nomi = {PN.ordinata(x): x for x in tutti}
        simili = difflib.get_close_matches(PN.ordinata(testo), list(nomi), n=5, cutoff=0.8)
        voto = lambda x: difflib.SequenceMatcher(None, PN.ordinata(testo), x).ratio()
        simili.sort(key=voto, reverse=True)
        if simili and voto(simili[0]) >= SOMIGLIANZA and (len(simili) == 1 or voto(simili[0]) - voto(simili[1]) >= STACCO):
            simili = simili[:1]
        return [nomi[x] for x in simili]
    return sorted(trovati)                       # tutti: il «Quale?» va a pagine (v7.25.0)


def immagine(d: dict) -> bytes:
    import typst
    fonts = [f for f in ("/usr/share/fonts",) if os.path.isdir(f)]
    png = typst.compile(TEMPLATE_CARRIERA if d.get("modo") == "carriera" else TEMPLATE, root="/", format="png", ppi=170, font_paths=fonts,
                        sys_inputs={"dati": json.dumps(NU.marca(d), ensure_ascii=False, default=str)})
    return png[0] if isinstance(png, list) else png


# ── comandi ───────────────────────────────────────────────────────────────────

async def _manda(msg, d: dict | None, vuoto: str) -> None:
    import asyncio
    if not d:
        await msg.reply_text(vuoto)
        return
    png = await asyncio.to_thread(immagine, d)
    await msg.reply_photo(png)


async def _rendimento(msg, gid: int, periodo=None) -> None:
    import asyncio
    d = await asyncio.to_thread(dati_stagione, gid, None, periodo)
    con_periodo = bool(periodo and (periodo.dal or periodo.al or periodo.ultime))
    dove = "in questo periodo" if con_periodo else "in questa stagione"
    if d and d["giocate"] < MIN_PARTITE:
        n = d["giocate"]
        await msg.reply_text(f"Troppo pochi dati: {d['nome']} ha giocato {n} {'partita' if n == 1 else 'partite'} {dove}, "
                             f"per il grafico ne servono almeno {MIN_PARTITE}. Intanto c'è /player.")
        return
    await _manda(msg, d, f"Nessuna partita {dove} nei tabellini ESPN.")


async def _carriera(msg, gid: int | None, nome_bref: str | None) -> None:
    import asyncio
    if gid is not None and not nome_bref:
        g = L.q("SELECT nome_bref, nome_common FROM giocatori WHERE id = %s", (gid,), one=True) or {}
        nome_bref = g.get("nome_bref") or g.get("nome_common") or ""
    d = await asyncio.to_thread(dati_carriera, gid, nome_bref)
    await _manda(msg, d, "Nessuna stagione di questo giocatore nei dati di Basketball-Reference.")


USO = ("Uso: /rendimento NOME [periodo] (es. /rendimento Wembanyama): la stagione partita per partita.\n"
       "Periodo (facoltativo): una data (da lì a oggi), due date (l'intervallo) o un numero più grande di 5 (le ultime N "
       "partite giocate), es. /rendimento Wembanyama 01-11-26 o /rendimento Wembanyama 10.\n"
       "Per tutta la carriera: /rendimento_carriera NOME")


async def cmd_rendimento(update, context):
    from shared import periodo as PER
    msg = update.effective_message
    try:
        testo, periodo = PER.leggi(context.args or [])    # v7.20.2 (Luca, 21/11): il periodo come /rendimento_situazione
    except PER.Errore as er:
        await msg.reply_text(f"❌ {er}")
        return
    if not testo:
        await msg.reply_text(USO)
        return
    trovati = G.cerca(testo)
    if not trovati:
        await msg.reply_text(f"Nessun giocatore si chiama «{testo}». Per i giocatori di altre epoche: /rendimento_carriera NOME")
        return
    from shared.parole_nome import senza_apici
    if len(trovati) > 1 and L.norm(trovati[0]["nome_common"]) != L.norm(senza_apici(testo)):
        if getattr(context, "user_data", None) is not None:
            context.user_data["rendimento_periodo"] = periodo   # per il bottone «Quale?»
        await PG.manda(msg, context, [(x["nome_common"] + (" ✅" if x["a_roster"] else ""), f"rs:{x['id']}") for x in trovati])
        return
    await _rendimento(msg, trovati[0]["id"], periodo)


def _gid_da_bref(nome_bref: str) -> int | None:
    r = L.q("SELECT id FROM giocatori WHERE nome_bref = %s ORDER BY id LIMIT 1", (nome_bref,), one=True)
    return r["id"] if r else None


async def cmd_rendimento_carriera(update, context):
    """Il nome si cerca così (Luca, 09/11: «Deron Williams» dava i Williams della lega): prima i giocatori del bot con
    quel nome esatto; se no tutti i nomi di Basketball-Reference (anche gli storici: un nome che è nel bot si ricollega
    al giocatore, per il fantabasket e la stagione in corso); solo se lì non c'è niente, i nomi simili del bot."""
    from shared import parole_nome as PN
    msg = update.effective_message
    testo = " ".join(context.args or [])
    if not testo:
        await msg.reply_text("Uso: /rendimento_carriera NOME (es. /rendimento_carriera LeBron James): la fantamedia stagione per "
                             "stagione, anche dei giocatori che non sono nel fantabasket (dati dal 1979-80).")
        return
    x, voci = scegli_carriera(testo)
    if x:
        await _carriera(msg, x[0], x[1])
        return
    if voci:                                      # v7.25.0: a pagine
        await PG.manda(msg, context, voci)
        return
    await msg.reply_text(f"Nessun giocatore si chiama {'esattamente ' if PN.verbatim(testo) else ''}«{PN.senza_apici(testo)}», "
                         "nemmeno tra quelli di Basketball-Reference (dal 1979-80).")


def scegli_carriera(testo: str) -> tuple[tuple[int | None, str | None] | None, list[tuple[str, str]]]:
    """Chi cerca /rendimento_carriera (e /confronto_carriera): ((id del bot o None, nome di Basketball-Reference o
    None), []) se è uno solo, se no (None, voci del «Quale?»: (etichetta, rcb:<nome bref> o rc:<id>)). Prima i
    giocatori del bot col nome esatto, poi i nomi di Basketball-Reference, poi i simili del bot. Tra apici (v7.25.0)
    solo il nome esatto, suffissi compresi: 'Tim Hardaway' è il padre, non Tim Hardaway Jr."""
    from shared import parole_nome as PN
    v, pulito = PN.verbatim(testo), PN.senza_apici(testo)
    trovati = G.cerca(testo)
    esatti = trovati if v else [x for x in trovati if L.norm(x["nome_common"]) == L.norm(pulito) or PN.stesse_parole(pulito, x["nome_common"])]
    if len(esatti) == 1:
        return (esatti[0]["id"], None), []
    nomi = nomi_bref(testo)
    if len(nomi) == 1 or (not v and nomi and (L.norm(nomi[0]) == L.norm(pulito) or PN.stesse_parole(pulito, nomi[0]))
                          and sum(1 for x in nomi if L.norm(x) == L.norm(nomi[0])) == 1):
        return (_gid_da_bref(nomi[0]), nomi[0]), []
    if nomi:
        return None, [(x, f"rcb:{x}") for x in nomi]
    if trovati:                                   # niente in Basketball-Reference: i nomi simili del bot
        return None, [(x["nome_common"] + (" ✅" if x["a_roster"] else ""), f"rc:{x['id']}") for x in trovati]
    return None, []


async def cb_rendimento(update, context):
    q = update.callback_query
    await q.answer()
    tipo, _, val = q.data.partition(":")
    await q.edit_message_text("📈 ⬇️")
    if tipo == "rs":
        ud = getattr(context, "user_data", None)
        await _rendimento(q.message, int(val), ud.pop("rendimento_periodo", None) if ud is not None else None)
    elif tipo == "rc":
        await _carriera(q.message, int(val), None)
    else:
        await _carriera(q.message, _gid_da_bref(val), val)


PATTERN = r"^(rs|rc):\d+$|^rcb:.+$"
