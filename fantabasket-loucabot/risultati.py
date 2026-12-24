"""
Calcolo definitivo di una giornata: dai quintetti congelati e dalle panchine di IPanchinari
(ipa_formazioni, ipa_panchine) ai risultati, con le regole di calcolo.py.

- calcola(stagione, n): punteggi di tutti i giocatori schierati, FADD, esito di ogni partita,
  avvisi per gli admin. Non scrive niente.
- griglia(c): il tab "Calcolo GN" del foglio di controllo: una riga per giocatore coi fantapunti
  di ogni notte, la media, gli status, e formule che rifanno il conto del bot (punteggio, totali,
  supplementari, vincitore), più il riquadro dei risultati in cima. Deve dare gli stessi numeri del
  bot: lo verifica tests/louca/louca_risultati.py ricalcolando il foglio con LibreOffice.
- salva_calcolo / convalida: lega_calcoli (la proposta da convalidare) e, alla convalida,
  lega_risultati (quello che va sul foglio Calendario); v7.9.0: anche le partite della Quasi Cup (c["cup"],
  lega_calcoli.cup → lega_cup, cup.py). Ogni versione resta in lega_calcoli_storico
  (v6.9.0): /storico_calcolo N (testo_storico) mostra cosa è cambiato da un ricalcolo all'altro.
"""
import json
import logging
from datetime import timedelta

import calcolo
import config
import db
from shared import regole, rosa

logger = logging.getLogger(__name__)
RUOLI = ("PG", "SG", "SF", "PF", "C")


# ── dati di IPanchinari (stesso database) ──────────────────────────────────────

def _c_e(tabella: str) -> bool:
    return bool(db.q("SELECT to_regclass(%s) AS t", (tabella,), one=True)["t"])


def giornata_chiusa(stagione: str, n: int) -> bool:
    """IPanchinari ha congelato i quintetti della giornata (la scadenza è passata)."""
    if not _c_e("ipa_stato_giornata"):
        return False
    r = db.q("SELECT chiusa FROM ipa_stato_giornata WHERE stagione = %s AND giornata = %s", (stagione, n), one=True)
    return bool(r and r["chiusa"])


def schieramenti(stagione: str, n: int) -> dict[str, dict]:
    """{team_id: {quintetto: [{ruolo, gid}], panchina: [{gid, ruolo, testo}]}} della giornata."""
    out: dict[str, dict] = {}
    if _c_e("ipa_formazioni"):
        for r in db.q("SELECT team_id, ruolo, giocatore_id FROM ipa_formazioni WHERE stagione = %s AND giornata = %s",
                      (stagione, n), many=True) or []:
            out.setdefault(r["team_id"], {"quintetto": {}, "panchina": None})["quintetto"][r["ruolo"]] = r["giocatore_id"]
    if _c_e("ipa_panchine"):
        for r in db.q("SELECT team_id, righe FROM ipa_panchine WHERE stagione = %s AND giornata = %s",
                      (stagione, n), many=True) or []:
            righe = r["righe"] if isinstance(r["righe"], list) else json.loads(r["righe"])
            out.setdefault(r["team_id"], {"quintetto": {}, "panchina": None})["panchina"] = righe
    return out


def _giocatori(ids: list[int], stagione: str) -> dict[int, dict]:
    if not ids:
        return {}
    righe = db.q("""SELECT g.id, g.nome_common, g.espn_id, r.ruolo FROM giocatori g
                    LEFT JOIN ruolo_attuale r ON r.giocatore_id = g.id AND r.stagione = %s
                    WHERE g.id = ANY(%s)""", (stagione, list(ids)), many=True) or []
    return {r["id"]: r for r in righe}


# ── calcolo ────────────────────────────────────────────────────────────────────

def _riga(gid, ruolo, gioc: dict, posto: str) -> dict:
    x = gioc.get(gid) or {}
    return {"gid": gid, "atleta": x.get("espn_id"), "ruolo": ruolo or x.get("ruolo"), "posto": posto,
            "nome": x.get("nome_common") or ("—" if not gid else f"giocatore {gid}")}


def schieramenti_attuali(stagione: str, n: int) -> dict[str, dict]:
    """Per la prova: i quintetti di adesso (ipa_quintetto) e le panchine mandate per la giornata n."""
    out = {t: {"quintetto": {}, "panchina": None} for t in [s["id"] for s in config.squadre()]}
    if _c_e("ipa_quintetto"):
        for r in db.q("SELECT team_id, ruolo, giocatore_id FROM ipa_quintetto", many=True) or []:
            out.setdefault(r["team_id"], {"quintetto": {}, "panchina": None})["quintetto"][r["ruolo"]] = r["giocatore_id"]
    for t, s in schieramenti(stagione, n).items():
        out.setdefault(t, {"quintetto": {}, "panchina": None})["panchina"] = s["panchina"]
    return out


def _squadra_schierata(t: str, s: dict, gioc: dict, scad, avvisi: list) -> dict:
    """Quintetto e panchina di una squadra per il calcolo, con gli avvisi per gli admin (posti vuoti, panchina non
    mandata, ceduti, doppi, senza id ESPN)."""
    q = [_riga(s["quintetto"].get(r), r, gioc, f"Q-{r}") for r in RUOLI]
    b = [_riga(x.get("giocatore_id"), x.get("ruolo"), gioc, f"P{i}") for i, x in enumerate(s["panchina"] or [], 1)]
    nome = config.nome(t)
    vuoti = [x["posto"] for x in q if not x["gid"]]
    if vuoti:
        avvisi.append(f"{nome}: quintetto incompleto ({', '.join(vuoti)}): 0 in quei ruoli")
    if s["panchina"] is None:
        avvisi.append(f"{nome}: panchina non mandata, si gioca senza supplementari (penalità: decidono gli admin)")
    # ceduti prima della scadenza (registro dei movimenti): il panchinario esce e gli altri scalano,
    # il titolare resta (fa fede Yahoo: lo correggono gli admin) ma c'è l'avviso (Luca, 18/10)
    ced_p = rosa.ceduti(db.q, t, [x["gid"] for x in b if x["gid"]], scad) if scad else set()
    for x in b:
        if x["gid"] in ced_p:
            x["ceduto"] = True
    if ced_p:
        avvisi.append(f"{nome}: in panchina ma ceduto prima della scadenza: "
                      f"{', '.join(x['nome'] for x in b if x.get('ceduto'))} (tolto dalla panchina, gli altri scalano; "
                      "penalità: decidono gli admin)")
    ced_q = rosa.ceduti(db.q, t, [x["gid"] for x in q if x["gid"]], scad) if scad else set()
    if ced_q:
        avvisi.append(f"{nome}: titolare non più in squadra alla scadenza: "
                      f"{', '.join(x['nome'] for x in q if x['gid'] in ced_q)} (contato com'è: correggere da Yahoo "
                      "con /quintetto_admin)")
    doppi = [x["nome"] for x in b if x["gid"] and x["gid"] in {y["gid"] for y in q if y["gid"]}]
    if doppi:
        avvisi.append(f"{nome}: titolare e anche in panchina: {', '.join(doppi)} (in panchina quella posizione vale 0, gli altri non scalano)")
    senza = [x["nome"] for x in q + b if x["gid"] and not x["atleta"]]
    if senza:
        avvisi.append(f"{nome}: senza id ESPN, contano 0: {', '.join(senza)} (/espn_abbina)")
    return {"quintetto": q, "panchina": b}


def _risultato(p: dict, g: dict, squadre: dict, punti: dict, bonus: float, avvisi: list) -> dict:
    sc = calcolo.punteggio_squadra(g, squadre[p["casa"]]["quintetto"], squadre[p["casa"]]["panchina"], punti)
    st = calcolo.punteggio_squadra(g, squadre[p["trasferta"]]["quintetto"], squadre[p["trasferta"]]["panchina"], punti)
    for t, s in ((p["casa"], sc), (p["trasferta"], st)):
        avvisi += [f"{config.nome(t)}: {a}" for a in s["avvisi"]]
    es = calcolo.esito(sc, st, bonus)
    sup = es["punti_supplementari"]
    return {"casa": p["casa"], "trasferta": p["trasferta"], "sc": sc, "st": st, "esito": es,
            "punti_casa": es["regolamentari"][0], "punti_trasferta": es["regolamentari"][1],
            "supp_casa": sup[0] if sup else None, "supp_trasferta": sup[1] if sup else None,
            "supplementari": es["supplementari"], "vince": es["vince"]}


def calcola(stagione: str, n: int, g: dict | None = None, sch: dict | None = None, stagione_nba: str | None = None,
            partite: list | None = None) -> dict:
    """Con g, sch e stagione_nba (solo /dev_prova_calcolo): una giornata finta, sulle partite NBA di
    altri giorni e con gli schieramenti indicati; le medie dalla stagione NBA di quei giorni.
    (v9.4.20: divisa in funzioni più piccole, stesso risultato.)"""
    stagione_nba = stagione_nba or stagione
    g = g or db.giornata(stagione, n)
    if not g:
        raise ValueError(f"giornata {n} non trovata")
    partite = partite if partite is not None else db.partite_giornata(stagione, n)
    sch = sch if sch is not None else schieramenti(stagione, n)
    ids = set()
    for s in sch.values():
        ids |= {x for x in s["quintetto"].values() if x}
        ids |= {r.get("giocatore_id") for r in (s["panchina"] or []) if r.get("giocatore_id")}
    gioc = _giocatori(list(ids), stagione)
    avvisi: list[str] = []
    squadre: dict[str, dict] = {}
    for p in partite:
        for t in (p["casa"], p["trasferta"]):
            squadre[t] = _squadra_schierata(t, sch.get(t, {"quintetto": {}, "panchina": None}), gioc, g.get("prima_partita"), avvisi)
    atleti = [x["atleta"] for s in squadre.values() for x in s["quintetto"] + s["panchina"] if x["atleta"]]
    punti = calcolo.punteggio_giocatori(stagione_nba, g, atleti)
    bonus = regole.bonus_casa(playoff=(g.get("tipo") == "playoff"))
    risultati = [_risultato(p, g, squadre, punti, bonus, avvisi) for p in partite]
    return {"stagione": stagione, "giornata": g, "bonus": bonus, "squadre": squadre, "punti": punti,
            "risultati": risultati, "avvisi": avvisi, "dettaglio": _dettaglio(stagione_nba, g, atleti)}


def _dettaglio(stagione: str, g: dict, atleti: list[str]) -> dict:
    """Per il foglio: fantapunti di ogni notte (solo le partite che contano), media della stagione,
    status di ogni notte (lo snapshot che conta, o quello deciso da un admin)."""
    giorni = [g["dal"] + timedelta(days=i) for i in range((g["al"] - g["dal"]).days + 1)]
    notti: dict[str, dict] = {}
    for r in db.tabellini_atleti(atleti, g["dal"], g["al"]):
        if calcolo.conta(r):
            notti.setdefault(r["atleta"], {})[r["data_et"]] = float(r["fp"])
    medie = db.medie_assenti(atleti, stagione, g)               # le stesse del calcolo (bref dalle giornate nuove)
    stati = db.infortuni_alla_partita(db.squadre_della_giornata(atleti, g["dal"], g["al"]), giorni)   # come la FADD (v68)
    con_snap = db.giorni_con_snapshot(giorni)
    decisi = db.status_validi(stagione, g["numero"], atleti)
    status = {}
    for a in atleti:
        if a in decisi:
            status[a] = {d: (decisi[a] or "sano") + " (admin)" for d in giorni}
        else:
            status[a] = {d: (stati.get((a, d)) or "sano") if d in con_snap else "—" for d in giorni}
    return {"giorni": giorni, "notti": notti, "medie": {a: m["media"] for a, m in medie.items()}, "status": status}


# ── testo per il gruppo admin ──────────────────────────────────────────────────

def _n(x) -> str:
    from numeri import testo as _testo
    return _testo(x)


def differenze(stagione: str, n: int, ris: list[dict]) -> list[str] | None:
    """Rispetto ai risultati già convalidati della giornata (Luca, 26/10: un ricalcolo aveva cambiato una
    partita ai supplementari e nessuno l'aveva detto): una riga per ogni partita con punti, supplementari o
    vincitore diversi. None se la giornata non era convalidata (niente da confrontare)."""
    vecchi = {r["casa"]: r for r in (db.q("SELECT * FROM lega_risultati WHERE stagione = %s AND giornata = %s "
                                          "AND convalidato IS NOT NULL", (stagione, n), many=True) or [])}
    if not vecchi:
        return None
    return confronta(vecchi, ris)


def confronta(vecchi: dict, ris: list[dict], nuova: str = "partita nuova, non c'era nella convalida") -> list[str]:
    """Una riga per ogni partita di `ris` con punti, supplementari o vincitore diversi da `vecchi` ({casa: risultato})."""
    import html
    def diversi(a, b) -> bool:                   # in lega_risultati 2 decimali, nel calcolo gli ottavi (96,625 → 96,63)
        a, b = list(a), list(b)
        if any(x is None for x in a + b):
            return a != b
        return any(abs(float(x) - float(y)) > 0.01 for x, y in zip(a, b))
    out = []
    for r in ris:
        v = vecchi.get(r["casa"])
        casa, tr = html.escape(config.nome(r["casa"])), html.escape(config.nome(r["trasferta"]))
        if not v:
            out.append(f"• {casa} – {tr}: {nuova}")
            continue
        pezzi = []
        if diversi((v["punti_casa"], v["punti_trasferta"]), (r["punti_casa"], r["punti_trasferta"])):
            pezzi.append(f"punti {_n(v['punti_casa'])}–{_n(v['punti_trasferta'])} → <b>{_n(r['punti_casa'])}–{_n(r['punti_trasferta'])}</b>")
        if diversi((v["supp_casa"], v["supp_trasferta"]), (r.get("supp_casa"), r.get("supp_trasferta"))):
            prima = f"{_n(v['supp_casa'])}–{_n(v['supp_trasferta'])}" if v["supp_casa"] is not None else "nessuno"
            dopo = f"{_n(r['supp_casa'])}–{_n(r['supp_trasferta'])}" if r.get("supp_casa") is not None else "nessuno"
            pezzi.append(f"supplementari {prima} → <b>{dopo}</b>")
        if v["vince"] != r["vince"]:
            chi = lambda x: casa if x == "casa" else tr
            pezzi.append(f"⚠️ <b>vince {chi(r['vince'])}</b> (prima {chi(v['vince'])})")
        if pezzi:
            out.append(f"• {casa} – {tr}: " + " · ".join(pezzi))
    return out


def testo_differenze(diff: list[str] | None) -> str:
    if diff is None:
        return ""
    if not diff:
        return "\n\n✅ <b>Stessi risultati della convalida</b>: nessuna partita cambia."
    return (f"\n\n🔁 <b>Rispetto ai risultati convalidati cambiano {len(diff)} "
            f"{'partita' if len(diff) == 1 else 'partite'}</b>:\n" + "\n".join(diff))


def titolari_a_zero(c: dict) -> list[dict]:
    """I titolari rimasti a 0 senza FADD, nella proposta agli admin, da controllare a mano (Luca, 31/10): rete di
    sicurezza per i casi che la FADD non copre da sola (non convocato o scelta tecnica senza status, Out arrivato
    dopo l'ultimo snapshot prima della sua partita, snapshot mancante). Kawhi (Out dopo la prima partita della notte)
    dalla v68 prende la FADD da solo. Non chi è entrato con la FADD, non chi ha giocato (anche a 0)."""
    out = []
    for r in c["risultati"]:
        for team, sq in ((r["casa"], r["sc"]), (r["trasferta"], r["st"])):
            for t in sq["titolari"]:
                # posti vuoti e giocatori senza id ESPN sono già negli avvisi
                # v7.29.0 (Luca, 25/11): non chi avrebbe la FADD ma non ha un panchinaro del ruolo (è già negli avvisi
                # accanto al punteggio): restano DNP per scelta tecnica, Out arrivato tardi, snapshot mancante
                # v8.25.0: non chi è Out a media (ha la sua sezione, testo_fuori)
                if (t.get("atleta") and t.get("come") == "zero" and not t.get("fadd") and not t.get("fadd_senza_panchinaro")
                        and not t.get("fuori") and float(t.get("fp") or 0) == 0):
                    out.append({"team": team, "nome": t.get("nome") or t.get("atleta") or "—", "nota": t.get("nota") or ""})
    return out


def fuori_a_media(c: dict) -> list[dict]:
    """v8.25.0 (Luca, 14/12): gli schierati (titolari, panchinari, chi è uscito con la FADD) di squadre NBA a media
    o con la partita rinviata che hanno preso 0 perché Out o squalificati: da controllare a fine giornata."""
    out = []
    for r in c["risultati"]:
        for team, sq in ((r["casa"], r["sc"]), (r["trasferta"], r["st"])):
            esce = [(sq["fadd"]["esce"], "titolare, sostituito con la FADD")] if sq.get("fadd") else []
            for x, dove in ([(t, "titolare") for t in sq["titolari"]] + esce
                            + [(b, f"panchina {i}") for i, b in enumerate(sq["panchina"], 1)]):
                if x.get("atleta") and x.get("fuori"):
                    out.append({"team": team, "nome": x.get("nome") or x["atleta"], "dove": dove, "stato": x["fuori"]})
    return out


def testo_fuori(c: dict) -> list[str]:
    import html
    e = html.escape
    ff = fuori_a_media(c)
    if not ff:
        return []
    return ([f"📈 <b>Out a media</b> ({len(ff)}): schierati di squadre a media o rinviate, a 0 perché Out o squalificati"]
            + [f"• {e(f['nome'])} ({e(config.nome(f['team']))}, {e(f['dove'])}): {e(f['stato'])}" for f in ff]
            + [f"<i>Se uno non era Out: /set_valid_status GIOCATORE {c['giornata']['numero']}, poi 🔄 Ricalcola.</i>"])


SCARTO_CLOSE = 10    # v7.29.0 (Luca, 25/11): partite finite entro 10 punti (supplementari compresi): un ricalcolo può cambiarle


def close(c: dict) -> list[dict]:
    return [r for r in c["risultati"] if abs(float(r["punti_casa"]) - float(r["punti_trasferta"])) <= SCARTO_CLOSE]


def testo_zeri(c: dict) -> list[str]:
    import html
    e = html.escape
    zeri = titolari_a_zero(c)
    if not zeri:
        return []
    return ([f"🩺 <b>Titolari a 0 senza FADD</b> ({len(zeri)}): da controllare se DNP per scelta tecnica o infortunio"]
            + [f"• {e(z['nome'])} ({e(config.nome(z['team']))})" + (f": {e(z['nota'])}" if z.get("nota") else "") for z in zeri]
            + [f"<i>Si correggono con /set_valid_status GIOCATORE {c['giornata']['numero']} (lo status vale per tutta la "
               "giornata), poi 🔄 Ricalcola.</i>"])


def testo_close(c: dict) -> list[str]:
    import html
    e = html.escape
    cc = close(c)
    if not cc:
        return []
    return ([f"⚖️ <b>Partite close</b> (entro {SCARTO_CLOSE} punti, supplementari compresi: un ricalcolo può cambiare l'esito)"]
            + [f"• {e(config.nome(r['casa']))} {_n(r['punti_casa'])}–{_n(r['punti_trasferta'])} {e(config.nome(r['trasferta']))}"
               + (f" · {r['supplementari']} suppl." if r["supplementari"] else "") for r in cc])


def testo_breve(c: dict, versione: int = 1, link: str | None = None) -> str:
    """v7.29.0 (Luca, 25/11): la proposta nel gruppo admin principale quando c'è il gruppo di audit: da convalidare,
    gli 0 da controllare e le partite close; tutti i punteggi nel gruppo di audit."""
    import html
    g = c["giornata"]
    righe = [f"📊 <b>Giornata {g['numero']} calcolata</b>" + (f" (ricalcolo {versione - 1})" if versione > 1 else "")
             + f" · notti {g['dal']:%d/%m}–{g['al']:%d/%m}: <b>da convalidare</b>"]
    for pezzo in (testo_zeri(c), testo_fuori(c), testo_close(c)):
        if pezzo:
            righe += [""] + pezzo
    if not testo_zeri(c) and not testo_fuori(c) and not testo_close(c):
        righe += ["", "Niente 0 da controllare, nessuna partita close."]
    if c["avvisi"]:
        righe += ["", f"⚠️ {len(c['avvisi'])} {'avviso' if len(c['avvisi']) == 1 else 'avvisi'} nel dettaglio."]
    righe += ["", "Tutti i punteggi nel " + (f'<a href="{html.escape(link)}">gruppo di audit</a>' if link else "gruppo di audit")
              + f" e nel tab «{nome_tab(g, c.get('stagione'))}» del foglio di calcolo."]
    return "\n".join(righe)


def testo(c: dict, versione: int = 1) -> str:
    import html
    e = html.escape
    g = c["giornata"]
    righe = [f"📊 <b>Giornata {g['numero']} calcolata</b>" + (f" (ricalcolo {versione - 1})" if versione > 1 else "")
             + f" · notti {g['dal']:%d/%m}–{g['al']:%d/%m}", ""]
    for i, r in enumerate(c["risultati"]):
        if i:
            righe.append("")                       # una riga vuota tra una partita e l'altra (Luca, 23/10)
        casa, tr = config.nome(r["casa"]), config.nome(r["trasferta"])
        v = casa if r["vince"] == "casa" else tr
        riga = f"{e(casa)} <b>{_n(r['punti_casa'])}</b> – <b>{_n(r['punti_trasferta'])}</b> {e(tr)}"
        if r["supplementari"]:
            riga += f" · {r['supplementari']} suppl. {_n(r['supp_casa'])}–{_n(r['supp_trasferta'])}"
        riga += f" → <b>{e(v)}</b>"
        fadd = [s["fadd"] for s in (r["sc"], r["st"]) if s["fadd"]]
        for f in fadd:
            riga += f"\n   ↪️ FADD: esce {e(f['esce']['nome'])}, entra {e(f['entra']['nome'])}"
        righe.append(riga)
    if c["avvisi"]:
        righe += ["", "⚠️ " + "\n⚠️ ".join(e(a) for a in c["avvisi"])]
    for pezzo in (testo_zeri(c), testo_fuori(c), testo_close(c)):   # v7.29.0: + le close; v8.25.0: + Out a media
        if pezzo:
            righe += [""] + pezzo
    righe += ["", f"Controlla il tab «{nome_tab(g, c.get('stagione'))}» del foglio di calcolo, poi convalida. "
                  "Per correggere: /set_valid_status, /quintetto_admin SQUADRA GN, /panchina_admin SQUADRA GN "
                  "(su IPanchinari), poi 🔄 Ricalcola."]
    return "\n".join(righe)


# ── foglio "Calcolo GN" ────────────────────────────────────────────────────────

def nome_tab(g: dict | int, s: str | None = None) -> str:
    """Il nome del tab del foglio di calcolo: «Calcolo G12», nei playoff «Calcolo P3» (v7.15.0, Luca 15/11)."""
    if isinstance(g, int):
        g = db.giornata(s or config.stagione(), g) or {"numero": g}
    if g.get("tipo") == "playoff":
        from shared import codici_giornata as CG
        u = CG.ultima_rs(g.get("stagione") or s or config.stagione())
        if u is not None:
            return f"Calcolo P{g['numero'] - u}"
    return f"Calcolo G{g['numero']}"

BLU, NERO, VERDE = "#0000ff", "#000000", "#008000"
SF_TESTA, SF_PART, SF_PANCA, SF_FADD, SF_TOT, SF_PARAM = "#1f3864", "#d9e1f2", "#f2f2f2", "#fce4d6", "#e2efda", "#fff2cc"
# Sfondo esplicito anche per le celle «normali» (Luca, 23/10): senza, col tema scuro di Google Fogli
# (app) le celle vuote diventano scure e il testo blu e nero non si legge. Bianco = uguale nei due temi.
SF_BIANCO = "#ffffff"
SF_PROVVISORIO = "#fce4d6"            # titolo del tab provvisorio (giornata in corso), arancio chiaro


def _col(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


class _Griglia:
    """Le matrici del tab «Calcolo GN» costruite riga per riga (v9.4.20: prima tutto dentro griglia)."""

    def __init__(self, c: dict):
        self.c, self.det = c, c["dettaglio"]
        self.giorni = self.det["giorni"]
        nd = self.nd = len(self.giorni)
        self.COL = ["Squadra", "Posto", "Ruolo", "Giocatore", "NBA"] + [f"Notte {d:%d/%m}" for d in self.giorni] + \
                   ["Media stagione", "Squadra NBA a media?"] + [f"Status {d:%d/%m}" for d in self.giorni] + \
                   ["Indisponibile?", "Punteggio", "Come", "In campo", "Ordine suppl.", "Note"]
        self.W = len(self.COL)
        self.iN0 = 5                       # prima notte
        self.iMED, self.iAM = self.iN0 + nd, self.iN0 + nd + 1
        self.iS0 = self.iAM + 1
        self.iIND = self.iS0 + nd
        self.iPUN, self.iCOME, self.iCAMPO, self.iORD = self.iIND + 1, self.iIND + 2, self.iIND + 3, self.iIND + 4
        self.L = {k: _col(v) for k, v in dict(N0=self.iN0, NN=self.iN0 + nd - 1, MED=self.iMED, AM=self.iAM, IND=self.iIND,
                                               PUN=self.iPUN, CAMPO=self.iCAMPO, ORD=self.iORD).items()}
        self.righe, self.sf, self.tx, self.pe, self.fo = [], [], [], [], []

    def nuova(self, valori=None, sfondo=SF_BIANCO, colore=NERO, peso="normal", formato=""):
        v = list(valori or []) + [""] * (self.W - len(valori or []))
        self.righe.append(v[:self.W])
        self.sf.append([sfondo] * self.W)
        self.tx.append([colore] * self.W)
        self.pe.append([peso] * self.W)
        self.fo.append([formato] * self.W)
        return len(self.righe)                      # numero di riga (1 = prima)

    def intestazione(self) -> tuple[str, str]:
        """Titolo, parametri (bonus casa e scarto, in blu), testata dei risultati e delle colonne; restituisce le celle
        di bonus e scarto per le formule."""
        c, g = self.c, self.c["giornata"]
        titolo = f"Calcolo giornata {g['numero']} · stagione {c['stagione']} · notti {g['dal']:%d/%m}–{g['al']:%d/%m}"
        if c.get("provvisorio"):                   # giornata in corso (formazioni_foglio.scrivi_parziale)
            self.nuova([f"{titolo} · PROVVISORIO: {c['provvisorio']}"], sfondo=SF_PROVVISORIO, peso="bold")
        else:
            self.nuova([titolo], peso="bold")
        r_par = self.nuova(["Bonus casa", c["bonus"], "Scarto minimo", regole.scarto_minimo(),
                            "Dati del bot in blu, formule in nero: il foglio rifà i conti del bot. Le correzioni si fanno dal bot "
                            "(/set_valid_status, quintetto e panchina della giornata), poi Ricalcola: il tab si riscrive."])
        for i in (1, 3):
            self.sf[-1][i], self.tx[-1][i] = SF_PARAM, BLU
        return f"$B${r_par}", f"$D${r_par}"

    def giocatore(self, t: str, nome_t: str, x: dict, s: dict, tit_atleti: set, in_campo: set, ordine: dict) -> None:
        """La riga di un giocatore: notti, media, status, e le formule di punteggio e «come»."""
        c, det, L = self.c, self.det, self.L
        fadd = s["fadd"]
        esce = fadd["esce"]["atleta"] if fadd else None
        entra = fadd["entra"]["atleta"] if fadd else None
        a = x["atleta"]
        p = c["punti"].get(a, {"fp": 0.0, "come": "zero", "nota": "senza id ESPN" if x["gid"] else "vuoto"})
        doppio = x["posto"].startswith("P") and (a in tit_atleti or x.get("ceduto"))
        if doppio:              # niente notti: ceduto (fuori, senza ordine, gli altri scalano) o anche titolare
            # (vale 0 ma tiene la sua posizione nell'ordine dei supplementari, Luca 23/10)
            p = {"fp": 0.0, "come": "zero", "squadra": p.get("squadra"),
                 "nota": ("ceduto prima della scadenza: tolto dalla panchina, gli altri scalano" if x.get("ceduto")
                          else "anche titolare: in panchina questa posizione vale 0, gli altri non scalano")}
        # le due colonne che la formula del punteggio usa, come le ha usate il bot:
        # a media = la sua squadra non ha giocato (media, o 0 perché indisponibile)
        zero_indisp = p["come"] == "zero" and p.get("nota", "").startswith("indisponibile")
        a_media = p["come"] == "media" or zero_indisp
        indisp = zero_indisp or (a is not None and a == esce)
        nota = p.get("nota", "")
        if a and a == esce:
            nota = f"FADD: esce ({fadd['motivo']}), entra {fadd['entra']['nome']}. " + nota
        if a and a == entra:
            nota = f"FADD: entra al posto di {fadd['esce']['nome']}. " + nota
        riga_n = len(self.righe) + 1
        notti = [det["notti"].get(a, {}).get(d, "") if a and not doppio else "" for d in self.giorni]
        stati = [det["status"].get(a, {}).get(d, "—") if a else "—" for d in self.giorni]
        rn = f"{L['N0']}{riga_n}:{L['NN']}{riga_n}"
        punteggio = (f'=IF(COUNT({rn})>0,ROUND(AVERAGE({rn})*8,0)/8,'
                     f'IF(AND({L["AM"]}{riga_n}="sì",{L["IND"]}{riga_n}="no"),{L["MED"]}{riga_n},0))')
        come = (f'=IF(COUNT({rn})>0,"partite",IF(AND({L["AM"]}{riga_n}="sì",{L["IND"]}{riga_n}="no"),"media","0"))')
        valori = [nome_t, x["posto"], x["ruolo"] or "", x["nome"], p.get("squadra") or ""] + notti + \
                 [det["medie"].get(a, 0.0) if a else 0.0, "sì" if a_media else "no"] + stati + \
                 ["sì" if indisp else "no", punteggio, come,
                  "sì" if a in in_campo and a and not doppio else "no",
                  ordine.get(a, "") if a and x["posto"].startswith("P") and not x.get("ceduto") else "", nota.strip()]
        fondo = SF_FADD if (a and a in (esce, entra)) else (SF_PANCA if x["posto"].startswith("P") else SF_BIANCO)
        self.nuova(valori, sfondo=fondo, colore=BLU)
        for i in (self.iPUN, self.iCOME):
            self.tx[-1][i] = NERO
        self.pe[-1][self.iPUN] = "bold"
        for i in list(range(self.iN0, self.iN0 + self.nd)) + [self.iMED, self.iPUN]:
            self.fo[-1][i] = "0.00"

    def squadra(self, t: str, s: dict) -> tuple[int, int]:
        """Le righe dei giocatori di una squadra; restituisce prima e ultima riga."""
        squadra = self.c["squadre"][t]
        in_campo = {x.get("atleta") for x in s["titolari"]}
        # l'ordine dei supplementari: solo per le righe della panchina (un titolare che è anche in
        # panchina ha lo stesso atleta: la sua riga da titolare non deve prendere il numero)
        ordine = {x.get("atleta"): i for i, x in enumerate(s["panchina"], 1) if x.get("atleta")}
        prima = len(self.righe) + 1
        tit_atleti = {y["atleta"] for y in squadra["quintetto"] if y["atleta"]}
        for x in squadra["quintetto"] + squadra["panchina"]:
            self.giocatore(t, config.nome(t), x, s, tit_atleti, in_campo, ordine)
        return prima, len(self.righe)

    def conti(self, casa: str, tr: str, blocchi: tuple, BON: str, SCA: str, NP: int) -> tuple[int, int, int, int]:
        """Totali, regolamentari, supplementari panchinaro per panchinaro e risultato, tutto in formule."""
        (c1, c2), (t1, t2) = blocchi
        P, Q, O = self.L["PUN"], self.L["CAMPO"], self.L["ORD"]
        self.nuova()
        r_tot = self.nuova(["", "", "", "Totale in campo", casa, f'=SUMIFS({P}{c1}:{P}{c2},{Q}{c1}:{Q}{c2},"sì")', "", tr,
                            f'=SUMIFS({P}{t1}:{P}{t2},{Q}{t1}:{Q}{t2},"sì")'], sfondo=SF_TOT, peso="bold", formato="0.00")
        r_reg = self.nuova(["", "", "", "Regolamentari (bonus casa alla squadra di casa)", "", f"=F{r_tot}+{BON}", "", "",
                            f"=I{r_tot}", "Scarto", f"=F{len(self.righe) + 1}-I{len(self.righe) + 1}"], sfondo=SF_TOT, peso="bold",
                           formato="0.00")
        self.nuova(["", "", "", "Supplementari: un panchinaro a testa alla volta, in ordine"], peso="bold")
        self.nuova(["", "", "", "Suppl.", f"+ {casa}", f"Tot. {casa}", "", f"+ {tr}", f"Tot. {tr}", "Scarto", "Decide?"],
                   peso="bold")
        prima_s = len(self.righe) + 1
        for k2 in range(1, NP + 1):
            rr_ = len(self.righe) + 1
            gia = f"ABS($K${r_reg})>={SCA}" if k2 == 1 else f'OR(ABS($K${r_reg})>={SCA},COUNTIF(K{prima_s}:K{rr_ - 1},"sì")>0)'
            self.nuova(["", "", "", k2, f"=SUMIFS({P}{c1}:{P}{c2},{O}{c1}:{O}{c2},{k2})",
                        (f"=F{r_reg}+E{rr_}" if k2 == 1 else f"=F{rr_ - 1}+E{rr_}"), "",
                        f"=SUMIFS({P}{t1}:{P}{t2},{O}{t1}:{O}{t2},{k2})",
                        (f"=I{r_reg}+H{rr_}" if k2 == 1 else f"=I{rr_ - 1}+H{rr_}"),
                        f"=F{rr_}-I{rr_}", f'=IF({gia},"",IF(ABS(J{rr_})>={SCA},"sì",""))'], formato="0.00")
        ultima_s = len(self.righe)
        r_es = len(self.righe) + 1
        self.nuova(["", "", "", "Risultato", "Vince",
                    f'=IF(ABS(K{r_reg})>={SCA},IF(K{r_reg}>0,"{casa}","{tr}"),IFERROR(IF(INDEX(J{prima_s}:J{ultima_s},'
                    f'MATCH("sì",K{prima_s}:K{ultima_s},0))>0,"{casa}","{tr}"),"{tr}"))', "", "Suppl.",
                    f'=IF(ABS(K{r_reg})>={SCA},0,IFERROR(MATCH("sì",K{prima_s}:K{ultima_s},0),{NP}))',
                    "pari anche dopo tutta la panchina: vince la squadra in trasferta"], sfondo=SF_TOT, peso="bold")
        self.nuova()
        return r_reg, r_es, prima_s, ultima_s

    def riquadro(self, k: int, rr: int, casa: str, tr: str, r_reg: int, r_es: int, prima_s: int, ultima_s: int) -> None:
        """La riga della partita nel riquadro dei risultati in cima."""
        i_r = rr - 1
        self.righe[i_r][:9] = [k, casa, f"=F{r_reg}", tr, f"=I{r_reg}", f"=I{r_es}",
                               f'=IF(F{rr}=0,"",INDEX(F{prima_s}:F{ultima_s},F{rr})-C{rr})',
                               f'=IF(F{rr}=0,"",INDEX(I{prima_s}:I{ultima_s},F{rr})-E{rr})', f"=F{r_es}"]
        for i in (2, 4, 6, 7):
            self.fo[i_r][i] = "0.00"
        for i in (2, 4, 5, 6, 7, 8):
            self.tx[i_r][i] = VERDE


def griglia(c: dict) -> dict:
    """{righe, sfondi, testi, pesi, formati, congela}: matrici della stessa forma per il gas. Niente
    righe né colonne bloccate (congela a 0: sblocca anche i tab scritti dalle versioni prima).
    (v9.4.20: costruita da _Griglia, stesso risultato.)"""
    G = _Griglia(c)
    BON, SCA = G.intestazione()
    NP = regole.giocatori_panchina()           # supplementari: uno per panchinaro
    G.nuova()
    G.nuova(["Partita", "Casa", "Punti casa", "Trasferta", "Punti trasferta", "Suppl.", "Punti suppl. casa",
             "Punti suppl. trasferta", "Vince"], sfondo=SF_TESTA, colore="#ffffff", peso="bold")
    righe_ris = [G.nuova() for _ in range(len(c["risultati"]))]
    G.nuova()
    G.nuova(G.COL, sfondo=SF_TESTA, colore="#ffffff", peso="bold")
    for k, (r, rr) in enumerate(zip(c["risultati"], righe_ris), 1):
        casa, tr = config.nome(r["casa"]), config.nome(r["trasferta"])
        G.nuova([f"Partita {k}: {casa} (casa) – {tr}"], sfondo=SF_PART, peso="bold")
        blocchi = (G.squadra(r["casa"], r["sc"]), G.squadra(r["trasferta"], r["st"]))
        G.riquadro(k, rr, casa, tr, *G.conti(casa, tr, blocchi, BON, SCA, NP))
    return {"righe": G.righe, "sfondi": G.sf, "testi": G.tx, "pesi": G.pe, "formati": G.fo,
            "congela": {"righe": 0, "colonne": 0}, "nome": nome_tab(c["giornata"], c.get("stagione")),
            "colonne": {"punteggio": G.iPUN}}


def payload_foglio(gr: dict) -> dict:
    """Il payload per il gas: i formati numerici diventano intervalli (colonne contigue con lo
    stesso formato, riga per riga accorpate per colonna)."""
    formati = []
    fo = gr["formati"]
    for j in range(len(fo[0])):
        i = 0
        while i < len(fo):
            if fo[i][j]:
                k = i
                while k + 1 < len(fo) and fo[k + 1][j] == fo[i][j]:
                    k += 1
                formati.append({"range": f"{_col(j)}{i + 1}:{_col(j)}{k + 1}", "formato": fo[i][j]})
                i = k + 1
            else:
                i += 1
    return {"action": "calcolo", "nome": gr["nome"], "righe": gr["righe"], "sfondi": gr["sfondi"], "testi": gr["testi"],
            "pesi": gr["pesi"], "formati": formati, "congela": gr["congela"]}


async def scrivi_foglio(c: dict, manda=None) -> str:
    """Scrive il tab "Calcolo GN"; restituisce una riga di esito."""
    import foglio
    if not manda and not foglio.configurato():
        return "foglio di calcolo non configurato (GAS_ROUTER_URL)"
    try:
        r = await foglio.manda_gas("calcolo", payload_foglio(griglia(c)), manda)
    except Exception as err:
        logger.warning("Foglio di calcolo: %s", err)
        return f"⚠️ tab {nome_tab(c['giornata'], c.get('stagione'))} non scritto ({type(err).__name__}: {str(err)[:150]})"
    if r.get("error"):
        return f"⚠️ tab {nome_tab(c['giornata'], c.get('stagione'))} non scritto: {str(r['error'])[:200]}"
    esito = f"tab «{r.get('tab')}» scritto ({r.get('righe')} righe)"
    if r.get("errori"):
        esito = f"⚠️ {esito}, ma {r['errori']} formule danno #ERROR! (sintassi provata: {r.get('sintassi')})"
    return esito


# ── stato del calcolo e convalida ──────────────────────────────────────────────

def risultati_json(c: dict) -> list[dict]:
    return [{k: r[k] for k in ("casa", "trasferta", "punti_casa", "punti_trasferta", "supp_casa", "supp_trasferta",
                               "supplementari", "vince")} for r in c["risultati"]]


def salva_calcolo(c: dict) -> int:
    """La proposta da convalidare (sostituisce la precedente). Restituisce la versione."""
    g = c["giornata"]
    cup = c.get("cup")                                   # v7.9.0: le partite della Quasi Cup della settimana (cup.py)
    r = db.q("""INSERT INTO lega_calcoli (stagione, giornata, risultati, avvisi, cup) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (stagione, giornata) DO UPDATE SET risultati = EXCLUDED.risultati, avvisi = EXCLUDED.avvisi,
                  cup = EXCLUDED.cup,
                  versione = lega_calcoli.versione + 1, calcolato = NOW(), stato = 'da_convalidare', messaggio = NULL
                RETURNING versione, calcolato""", (c["stagione"], g["numero"], json.dumps(risultati_json(c)), json.dumps(c["avvisi"]),
                                                 json.dumps(cup, default=str) if cup else None),
             one=True)
    db.q("""INSERT INTO lega_calcoli_storico (stagione, giornata, versione, calcolato, risultati, avvisi) VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (stagione, giornata, versione) DO UPDATE SET calcolato = EXCLUDED.calcolato, risultati = EXCLUDED.risultati,
              avvisi = EXCLUDED.avvisi, convalidato = NULL, convalidato_da = NULL""",
         (c["stagione"], g["numero"], r["versione"], r["calcolato"], json.dumps(risultati_json(c)), json.dumps(c["avvisi"])))
    return r["versione"]


def storico(stagione: str, n: int) -> list[dict]:
    """Le versioni calcolate della giornata, dalla prima (v6.9.0)."""
    righe = db.q("SELECT * FROM lega_calcoli_storico WHERE stagione = %s AND giornata = %s ORDER BY versione",
                 (stagione, n), many=True) or []
    for r in righe:
        if isinstance(r["risultati"], str):
            r["risultati"] = json.loads(r["risultati"])
    return righe


def testo_storico(stagione: str, n: int) -> str:
    """/storico_calcolo N: ogni versione con quando, se è stata convalidata e cosa cambia rispetto alla precedente."""
    from zoneinfo import ZoneInfo
    roma = ZoneInfo("Europe/Rome")
    vs = storico(stagione, n)
    if not vs:
        return f"Nessun calcolo salvato per la giornata {n}."
    righe = [f"🗂 <b>Storico del calcolo · giornata {n}</b> ({len(vs)} {'versione' if len(vs) == 1 else 'versioni'})"]
    prima = None
    for v in vs:
        righe.append("")
        conv = (f" · ✅ convalidata il {v['convalidato'].astimezone(roma):%d/%m alle %H:%M}" if v["convalidato"] else "")
        righe.append(f"<b>v{v['versione']}</b> · calcolata il {v['calcolato'].astimezone(roma):%d/%m alle %H:%M}{conv}")
        if prima is None:
            righe.append("prima versione" if v["versione"] == 1 else "la più vecchia salvata (lo storico c'è dalla v6.9.0)")
        else:
            diff = confronta({r["casa"]: r for r in prima}, v["risultati"], nuova="partita nuova")
            righe += diff or ["stessi risultati della versione prima"]
        prima = v["risultati"]
    return "\n".join(righe)


def convalida(stagione: str, n: int, da: int) -> list[dict]:
    """Scrive lega_risultati dalla proposta e la segna convalidata. Restituisce i risultati."""
    lc = db.q("SELECT * FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (stagione, n), one=True)
    ris = lc["risultati"] if isinstance(lc["risultati"], list) else json.loads(lc["risultati"])
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM lega_risultati WHERE stagione = %s AND giornata = %s", (stagione, n))
            for r in ris:
                cur.execute("""INSERT INTO lega_risultati (stagione, giornata, casa, trasferta, punti_casa, punti_trasferta,
                                 supp_casa, supp_trasferta, vince, convalidato) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())""",
                            (stagione, n, r["casa"], r["trasferta"], r["punti_casa"], r["punti_trasferta"],
                             r["supp_casa"], r["supp_trasferta"], r["vince"]))
            import cup as _cup                          # v7.9.0: la Quasi Cup della settimana, con la stessa convalida
            _c = lc.get("cup")
            _cup.scrivi(cur, stagione, n, json.loads(_c) if isinstance(_c, str) else _c)
            cur.execute("UPDATE lega_calcoli SET stato = 'convalidata', convalidato = NOW(), convalidato_da = %s "
                        "WHERE stagione = %s AND giornata = %s", (da, stagione, n))
            cur.execute("UPDATE lega_calcoli_storico SET convalidato = NOW(), convalidato_da = %s "
                        "WHERE stagione = %s AND giornata = %s AND versione = %s", (da, stagione, n, lc["versione"]))
    return ris
