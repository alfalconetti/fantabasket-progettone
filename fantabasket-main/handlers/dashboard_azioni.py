"""
Le azioni della dashboard sul bot principale (v9.1.0, shared/ponte_dashboard.py): dati calcolati dal bot con le sue
funzioni, per le pagine grafiche (Luca, 23/12: «builder grafici interattivi più comodi», con i controlli «calcolati
live»). Niente qui cambia il database: le azioni che scrivono passano sempre dai comandi del bot.

  lega.squadre        le squadre (id, nome, GM)
  lega.cap_roster     cap e slot di tutte le squadre, nella stagione in corso e nelle due dopo (Cap e roster)
  squadra.asset       roster, pick e diritti di una squadra (il costruttore della trade)
  trade.anteprima     una trade non salvata: cap e slot prima e dopo, ruoli, errori e avvisi (validators.trade, gli
                      stessi di /build_trade), e il testo per /import_trade

Una trade si manda poi al bot col testo di `trade.anteprima` (/import_trade, o l'import del pannello admin): stessa
validazione, stessa conferma.
"""
import database as db
import settings
import teams as tm
from shared import cap as _cap
from shared.ruoli_core import CATEGORIA
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log


def _nome_team(team_id: str) -> str:
    t = tm.get_team_by_id(team_id) or {}
    return t.get("nome") or team_id


def squadre(dati: dict, utente: dict) -> list[dict]:
    return [{"id": t["id"], "nome": t.get("nome"), "gm_nome": t.get("gm_nome"), "gm_ids": t.get("gm_ids") or []}
            for t in tm.get_all_teams()]


def _ruoli_contati(team_id: str, stagione: str, roster: list) -> dict:
    """Guardie, ali e centri del roster (i 10-day non contano, come per i minimi), col ruolo ufficiale."""
    from handlers.roster import _ruoli_e_posizioni
    ruoli, _ = _ruoli_e_posizioni(team_id, stagione)
    out = {"G": 0, "F": 0, "C": 0, "senza": 0}
    for r in roster:
        if r.get("tipo_contratto") == "10day" or r.get("x0"):
            continue
        cat = CATEGORIA.get(ruoli.get(r["giocatore_id"]) or "")
        out[cat or "senza"] += 1
    return out


def cap_roster(dati: dict, utente: dict) -> dict:
    """Per ogni squadra: cap occupato (stagione in corso e due dopo), tetto, slot, ruoli, minimi, penalità, 10-day,
    contratti all'ultimo anno. Le stesse funzioni di /roster e delle trade (shared/cap.py)."""
    from validators.ruoli import deficit_team
    s = settings.stagione_corrente()
    stagioni = [str(int(s) + i) for i in range(3)]
    righe = []
    for t in tm.get_all_teams():
        roster = db.get_roster_team(t["id"])
        pen = int(t.get("cap_penalizzato") or 0)
        righe.append({
            "id": t["id"], "nome": t.get("nome"), "gm_nome": t.get("gm_nome"),
            "cap": {x: db.cap_occupato_team(t["id"], x) for x in stagioni},
            "tagli": {x: _cap.impatto_taglio(db._q, t["id"], x) for x in stagioni},
            "tetto": settings.cap_massimo() - pen, "cap_penalizzato": pen,
            "slot": db.slot_occupati(roster), "slot_max": settings.max_roster(),
            "ruoli": _ruoli_contati(t["id"], s, roster),
            "deficit_ruoli": deficit_team(t["id"], s),
            "dieci_giorni": sum(1 for r in roster if r.get("tipo_contratto") == "10day"),
            "ultimo_anno": sum(1 for r in roster if r.get("tipo_contratto") != "10day" and r.get("anni_residui") == 1),
        })
    return {"stagione": s, "stagioni": stagioni, "fase": settings.fase(), "luxury": settings.luxury_cap(),
            "squadre": righe}


def asset(dati: dict, utente: dict) -> dict:
    """Roster (con fantamedia e ruolo), pick e diritti di una squadra."""
    from handlers.roster import _ruoli_e_posizioni, _fantamedie_roster
    team_id = dati["team_id"]
    s = settings.stagione_corrente()
    roster = db.get_roster_team(team_id)
    ruoli, posizioni = _ruoli_e_posizioni(team_id, s)
    fm, _, fm_label, _ = _fantamedie_roster(roster, s)
    giocatori = [{"giocatore_id": r["giocatore_id"], "nome": r["nome_common"], "importo": r["importo"],
                  "importo_originale": r["importo_originale"], "anni_originali": r["anni_originali"],
                  "anni_residui": r["anni_residui"], "tipo": r["tipo_contratto"], "x0": r["x0"], "rfa": bool(r.get("rfa")),
                  "ruolo": ruoli.get(r["giocatore_id"]), "posizioni": posizioni.get(r["giocatore_id"]),
                  "fm": fm.get(r["giocatore_id"]), "scambiabile": r["tipo_contratto"] != "10day"}
                 for r in sorted(roster, key=lambda r: -(r["importo"] or 0))]
    pick = [{"pick_id": p["id"], "anno": p["anno"], "round": p["round"], "orig": p["proprietario_orig"],
             "orig_nome": _nome_team(p["proprietario_orig"]), "protezioni": p.get("protezioni")}
            for p in db.get_pick_team(team_id) or []]
    diritti = [{"giocatore_id": r["giocatore_id"], "nome": r["nome_common"], "anno_draft": r.get("anno_draft")}
               for r in db.get_diritti_2nd_team(team_id) or []]
    extra = _extra_giocatori([g["giocatore_id"] for g in giocatori] + [d["giocatore_id"] for d in diritti])
    for g in giocatori + diritti:
        g.update(extra.get(g["giocatore_id"]) or {})
    return {"team_id": team_id, "nome": _nome_team(team_id), "fm_label": fm_label,
            "giocatori": giocatori, "pick": pick, "diritti": diritti}


def _extra_giocatori(ids: list[int]) -> dict:
    """v9.4.0: id ESPN (per la foto), squadra NBA e stato ESPN di oggi, per le schede della mini app."""
    if not ids:
        return {}
    righe = db._q("""SELECT g.id, g.espn_id,
                            (SELECT a.squadra FROM nba_atleti a WHERE a.atleta = g.espn_id) AS nba,
                            (SELECT i.stato FROM nba_infortuni i WHERE i.atleta = g.espn_id
                              AND i.preso = (SELECT MAX(preso) FROM nba_infortuni) LIMIT 1) AS stato
                       FROM giocatori g WHERE g.id = ANY(%s)""", (list(ids),), many=True) or []
    return {r["id"]: {"espn_id": r["espn_id"], "nba": r["nba"], "stato": r["stato"]} for r in righe}


# ── v9.4.0: cosa si può fare adesso, e la ricerca dei giocatori ─────────────────────────────────────────────────────
NOMI_FASE = {"offseason-fa": "Offseason · free agency", "offseason-ruoli": "Offseason · ruoli", "offseason-rinnovi": "Offseason · rinnovi",
             "offseason-draft": "Offseason · draft", "regular-season-fa": "Regular season", "regular-season": "Regular season",
             "playoff": "Playoff"}


def contesto(dati: dict, utente: dict) -> dict:
    """La fase, i comandi chiusi in questa fase (con le fasi in cui si aprono: le stesse regole del menu dei comandi di
    Telegram, comandi._fasi_comando) e, per una squadra, le trade che aspettano il suo voto e le sue bozze."""
    import comandi
    f = settings.fase()
    chiusi = {c: sorted(v) for c, v in comandi._fasi_comando().items() if f not in v}
    out = {"fase": f, "fase_nome": NOMI_FASE.get(f, f), "chiusi": chiusi,
           "trade_aperte": f in settings.FASI_TRADE_APERTE, "trade_da_votare": [], "bozze": 0}
    team_id = dati.get("team_id")
    if team_id:
        for t in db.get_trade_in_votazione(team_id) or []:
            sq = [r["team_id"] for r in db._q("SELECT team_id FROM trade_squadre WHERE trade_id = %s ORDER BY ordine",
                                             (t["id"],), many=True) or []]
            from handlers import trade_comune as TC     # v9.4.26: cosa prevede, per votarla dalla Home della mini app
            out["trade_da_votare"].append({"id": t["id"], "squadre": sq, "nomi": [_nome_team(x) for x in sq],
                                           "proposta_da": t.get("proposta_da"), "quando": str(t.get("timestamp") or ""),
                                           "label": TC._trade_label(t), "cosa": TC.descrivi_trade(t["id"])})
        out["bozze"] = len(db.get_bozze_team(team_id) or [])
    out["draft"] = _draft(team_id)
    return out


def _draft(team_id: str | None) -> dict | None:
    """v9.4.5: il draft in corso (handlers/draft, shared/draft_vista): la pick di adesso, chi sceglie, se tocca a te."""
    try:
        from handlers import draft as D
        from shared import draft_vista as DV
        a = D.anno()
        if D.stato(a) != "in_corso":
            return None
        r = DV.corrente(a)
        if not r:
            return None
        chi, via, _prot = DV.chi_sceglie(r)
        return {"anno": a, "numero": r["numero"], "scelta": DV.scelta_testo(r["numero"]), "chi": chi, "nome_chi": _nome_team(chi),
                "tocca_a_te": bool(team_id) and chi == team_id, "stato": r.get("stato"), "proposto": r.get("nome_proposto")}
    except Exception:
        return None


def giocatori_cerca(dati: dict, utente: dict) -> dict:
    """I filtri di /giocatori (shared/elenco_giocatori: stessa lettura, stessi dati, stesso ordine), come dati."""
    from shared import elenco_giocatori as EG, lettura as L
    testo = str(dati.get("filtri") or "").strip()
    oggi = int(L.stagione())
    try:
        f = EG.leggi(testo, oggi)
    except EG.Errore as err:
        return {"errore": str(err), "righe": []}
    seguiti = set()
    if utente.get("id"):
        try:
            from shared import watchlist as W
            seguiti = W.seguiti(int(utente["id"]))
        except Exception:
            ingoiato(dato=True)
    if EG.usa_watch(f) and not utente.get("id"):
        return {"errore": "la watchlist è solo tua", "righe": []}
    tutti = EG.dati(f["anno"], oggi)
    if f["ultime"] and f["anno"] == oggi:
        f["ultime_n"] = EG.con_ultime(tutti, f["ultime"])
    righe = EG.filtra(tutti, f, oggi, seguiti)
    limite = min(int(dati.get("limite") or 60), 200)
    out = []
    for x in righe[:limite]:
        c = x.get("contratto") or {}
        out.append({"id": x["id"], "nome": x["nome"], "espn_id": x.get("atleta"), "nba": x.get("nba"), "pos": x.get("pos") or [],
                    "stato": x.get("inf"), "team_id": c.get("team_id") or (x.get("diritti") or None),
                    "situazione": EG.situazione(x), "contratto": EG.contratto_breve(x) if c else "",
                    "media": round(x["media"], 1) if x.get("media") is not None else None, "partite": x.get("g") or 0,
                    "ultime": round(x["ult"], 1) if x.get("ult") is not None else None, "minuti": x.get("minuti"),
                    "seguito": x["id"] in seguiti})
    return {"descrizione": EG.descrizione(f, oggi), "anno": EG.lbl(f["anno"]), "totale": len(righe), "righe": out,
            "comando": "/giocatori " + testo if testo else "/giocatori"}


def _items(asset_scelti: list) -> list[dict]:
    """Gli asset della dashboard ({tipo, giocatore_id|pick_id, da, a}) come le righe di db.get_items_trade."""
    out = []
    for a in asset_scelti:
        i = {"tipo": a["tipo"], "team_id_da": a["da"], "team_id_a": a.get("a") or "?",
             "giocatore_id": a.get("giocatore_id"), "pick_id": a.get("pick_id")}
        if a["tipo"] in ("giocatore", "diritti"):
            r = db._q("""SELECT g.nome_common, g.nome_norm, c.importo AS giocatore_importo,
                                c.anni_originali AS giocatore_anni, c.stagione_firma AS giocatore_stagione_firma,
                                c.tipo AS giocatore_tipo_contratto
                         FROM giocatori g LEFT JOIN contratti c ON c.giocatore_id = g.id AND c.attivo = TRUE
                         WHERE g.id = %s""", (a["giocatore_id"],), one=True) or {}
            i.update(r)
        elif a["tipo"] == "pick":
            p = db.get_pick(a["pick_id"]) or {}
            i.update({"pick_anno": p.get("anno"), "pick_round": p.get("round"), "pick_orig": p.get("proprietario_orig"),
                      "protezioni": p.get("protezioni")})
        out.append(i)
    return out


def testo_import(squadre_: list[str], items: list[dict]) -> str:
    """Il testo della trade per /import_trade (handlers/trade_parser.py): «SQUADRA cede:» con giocatori NxM, pick e
    diritti; con 3 o più squadre anche «SQUADRA riceve:», perché il destinatario non si deduce."""
    def riga(i):
        if i["tipo"] == "giocatore":
            return f"{i.get('nome_common')} {i.get('giocatore_importo')}x{i.get('giocatore_anni')}"
        if i["tipo"] == "diritti":
            return f"Diritti di {i.get('nome_common')}"
        rnd = "1st" if i.get("pick_round") == 1 else "2nd"
        return f"{rnd} round pick {i.get('pick_anno')} by {_nome_team(i.get('pick_orig'))}"
    righe = ["TRADE", ""]
    for t in squadre_:
        righe.append(f"{_nome_team(t)} cede:")
        righe += [riga(i) for i in items if i["team_id_da"] == t]
        righe.append("")
    if len(squadre_) > 2:
        for t in squadre_:
            righe.append(f"{_nome_team(t)} riceve:")
            righe += [riga(i) for i in items if i["team_id_a"] == t]
            righe.append("")
    return "\n".join(righe).strip() + "\n"


def trade_anteprima(dati: dict, utente: dict) -> dict:
    """Una trade non ancora salvata: per ogni squadra cap e slot prima e dopo (le funzioni di validators.trade),
    errori ed avvisi della validazione vera, e il testo da mandare al bot."""
    from validators import trade as V
    from validators.ruoli import deficit_team
    squadre_ = list(dict.fromkeys(dati.get("squadre") or []))
    items = _items(dati.get("asset") or [])
    s = settings.stagione_corrente()
    trade = {"stagione": s, "n_squadre": len(squadre_), "id": None}
    ok, errori = V.valida_items(trade, items, squadre_) if items else (False, [])
    per = []
    for t in squadre_:
        cap_prima, cap_dopo = V._cap_post_team(t, items, s)
        roster = db.get_roster_team(t)
        slot = db.slot_occupati(roster)
        fuori = [i for i in items if i["team_id_da"] == t and i["tipo"] == "giocatore"]
        dentro = [i for i in items if i["team_id_a"] == t and i["tipo"] == "giocatore"]
        slot_dopo = slot - sum(1 for i in fuori if db.occupa_slot(i["giocatore_id"], s)) \
            + sum(1 for i in dentro if db.occupa_slot(i["giocatore_id"], s))
        team = tm.get_team_by_id(t) or {}
        per.append({"team_id": t, "nome": team.get("nome"), "cap_prima": cap_prima, "cap_dopo": cap_dopo,
                    "tetto": settings.cap_massimo() - int(team.get("cap_penalizzato") or 0),
                    "slot_prima": slot, "slot_dopo": slot_dopo, "slot_max": settings.max_roster(),
                    "deficit_prima": deficit_team(t, s),
                    "deficit_dopo": deficit_team(t, s, togli=[i["giocatore_id"] for i in fuori],
                                                 aggiungi=[i["giocatore_id"] for i in dentro])})
    return {"ok": ok and bool(items), "errori": errori, "avvisi": V.avvisi_items(trade, items, squadre_) if items else [],
            "squadre": per, "testo": testo_import(squadre_, items) if items else "",
            "fase": settings.fase(), "trade_aperte": settings.fase() in settings.FASI_TRADE_APERTE}


def squadra_info(dati: dict, utente: dict) -> dict:
    """v9.4.0 (My Team della mini app): nomi della squadra e del GM, i colori di /palette (scelti o automatici, come
    li disegna il bot: roster.colori_effettivi) con l'etichetta del bot per ognuno."""
    from handlers.palette import CAMPI_COLORE, _EFFETTIVO
    from handlers.roster import colori_effettivi
    t = tm.get_team_by_id(dati["team_id"]) or {}
    eff = colori_effettivi(t)
    return {"team_id": t.get("id"), "nome": t.get("nome"), "gm_nome": t.get("gm_nome"),
            "colori": [{"campo": c, "etichetta": e, "scelto": t.get(c) or None, "effettivo": eff[_EFFETTIVO[c]]}
                       for c, e in CAMPI_COLORE.items()],
            "effettivi": eff}


def pannello_admin(dati: dict, utente: dict) -> dict:
    """v9.4.0: le voci del pannello admin della fase (le stesse di /admin_menu: admin_panel._kb_admin_home), per la
    scheda Gestione della mini app. Ogni voce è il bottone del bot: la mini app manda /admin_menu e lo preme."""
    from handlers.admin_panel import _kb_admin_home, _testo_admin_home
    kb = _kb_admin_home()
    voci = [{"testo": b.text, "data": b.callback_data} for riga in kb.inline_keyboard for b in riga
            if b.callback_data and not b.callback_data.startswith("nav:")]
    return {"titolo": _testo_admin_home(), "voci": voci, "fase": settings.fase()}


def giocatore_status(dati: dict, utente: dict) -> dict:
    """v9.4.7: la cronologia dell'injury status degli ultimi 7 giorni (shared/status_giocatore, la stessa di /status_player)."""
    from shared import status_giocatore as SGI
    return SGI.azione(dati)


def fa_elenco(dati: dict, utente: dict) -> dict:
    """v9.4.17 (Luca 24/12: completamento in Mercato «con normalizzazione dei diacritici e potendo scrivere anche il
    cognome»): i free agent di oggi in NBA (con un id ESPN o almeno una partita), compatti, per filtrarli nella mini
    app mentre si scrive; i più forti prima."""
    from shared import elenco_giocatori as EG, lettura as L
    oggi = int(L.stagione())
    righe = [x for x in EG.dati(oggi, oggi) if EG.stato(x) == "fa" and (x.get("atleta") or x.get("g"))]
    righe.sort(key=lambda x: (-(x.get("media") or -1), x["nome"]))
    return {"righe": [{"id": x["id"], "nome": x["nome"], "pos": x.get("pos") or [], "nba": x.get("nba"),
                       "media": round(x["media"], 1) if x.get("media") is not None else None} for x in righe]}


def _iso(t):
    """I tempi delle aste sono testo ISO (lo schema viene da SQLite): datetime con fuso, o None."""
    from datetime import datetime, timezone
    if not t:
        return None
    try:
        d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def aste_live(dati: dict, utente: dict) -> dict:
    """v9.4.17 (Luca 24/12: «in Mercato una sezione delle aste live, bella in evidenza… pronta anche per le aste RFA»):
    le aste aperte (FA e RFA) e le RFA che aspettano il pareggio, con chi guida, quando chiudono, quante offerte, se le
    segui e com'è messa la tua squadra. Solo lettura: offrire, seguire e pareggiare passano dal bot aste."""
    from datetime import timedelta
    from shared import lettura as L
    io = tm.get_team_by_gm(int(utente["id"])) if utente.get("id") else None
    mio = io["id"] if io else None
    cfg = settings.get() or {}
    ore_par, ore_asta = int(cfg.get("timeout_pareggio_ore") or 24), int(cfg.get("durata_asta_ore") or 18)
    righe = db._q("""SELECT a.*, (SELECT COUNT(*) FROM aste_offerte o WHERE o.asta_id = a.id) AS offerte,
                            EXISTS (SELECT 1 FROM aste_watch w WHERE w.asta_id = a.id AND w.gm_id = %s) AS seguita
                     FROM aste a WHERE a.stato IN ('APERTA', 'PAREGGIO') ORDER BY a.scade_at, a.id""",
                  (int(utente.get("id") or 0),), many=True) or []
    gid = [r["giocatore_id"] for r in righe if r.get("giocatore_id")]
    extra = {}
    if gid:
        for g in db._q("SELECT id, espn_id FROM giocatori WHERE id = ANY(%s)", (gid,), many=True) or []:
            extra[g["id"]] = {"espn_id": g["espn_id"]}
    out = []
    for r in righe:
        rfa = (r.get("tipo") or "").upper() == "RFA"
        if r["stato"] == "PAREGGIO":
            fine = _iso(r.get("conclusa_at"))
            fine = fine + timedelta(hours=ore_par) if fine else None
        else:
            fine = _iso(r.get("scade_at"))
        guida = r.get("offerente_team_id")
        tuo = None
        if mio:
            tuo = ("pareggio" if r["stato"] == "PAREGGIO" and r.get("squadra_proprietaria") == mio else
                   "vinci" if guida == mio else
                   "superato" if db._q("SELECT 1 FROM aste_offerte WHERE asta_id = %s AND team_id = %s LIMIT 1",
                                       (r["id"], mio), one=True) else None)
        out.append({"id": r["id"], "tipo": "RFA" if rfa else "FA", "stato": r["stato"], "giocatore": r["giocatore"],
                    "giocatore_id": r.get("giocatore_id"), **extra.get(r.get("giocatore_id"), {}),
                    "offerta": r.get("offerta_corrente"), "anni": r.get("anni_offerti"),
                    "guida": guida, "guida_nome": L.nome(guida) if guida else None,
                    "proprietario": r.get("squadra_proprietaria"),
                    "proprietario_nome": L.nome(r["squadra_proprietaria"]) if r.get("squadra_proprietaria") else None,
                    "vecchio": r.get("vecchio_compenso"), "offerte": r.get("offerte") or 0, "seguita": bool(r.get("seguita")),
                    "fine": fine.isoformat() if fine else None, "tuo": tuo})
    return {"aste": out, "mia_squadra": mio, "ore_asta": ore_asta, "ore_pareggio": ore_par}


def gestione_richieste(dati: dict, utente: dict) -> dict:
    """v9.4.26 (Luca 25/12: «sulla home devono essere presenti le richieste pending fatte al gruppo admin»): quello che
    aspetta una decisione degli admin. Le trade in approvazione (si approvano anche dalla mini app: trade_admin:ok/no,
    lo stesso bottone del gruppo, che controlla lui se è ancora da fare), le richieste aperte (DPE, cambio ruolo,
    decadimento, 10-day: si decidono nel gruppo admin, dove il bottone porta i dati della richiesta) e le richieste di
    accesso al bot. Con da quanti giorni aspettano (a 7 le richieste scadono)."""
    from datetime import datetime, timezone
    from handlers import trade_comune as TC
    from handlers import accesso
    adesso = datetime.now(timezone.utc)
    giorni = lambda t: (adesso - t).days if t else None
    nome = lambda t: (tm.get_team_by_id(t) or {}).get("nome", t)
    trade = []
    for t in db._q("SELECT * FROM trade WHERE stato = 'in_approvazione' ORDER BY id", many=True) or []:
        sq = [nome(x["team_id"]) for x in db.get_squadre_trade(t["id"]) or []]
        trade.append({"id": t["id"], "label": TC._trade_label(t), "squadre": sq, "cosa": TC.descrivi_trade(t["id"]),
                      "giorni": giorni(t.get("aggiornato"))})
    ETICHETTE = {"dpe": "🏥 DPE", "saedro": "🔁 Cambio ruolo", "decadimento": "🏁 Decadimento", "10day": "📝 10-day"}
    richieste = [{"tipo": r["tipo"], "etichetta": ETICHETTE.get(r["tipo"], r["tipo"]), "squadra": nome(r["team_id"]),
                  "giocatore": r.get("nome_common") or str(r["chiave"]), "giorni": giorni(r["creato"])}
                 for r in db._q("""SELECT r.*, g.nome_common FROM richieste_admin r LEFT JOIN giocatori g ON g.id = r.chiave
                                   WHERE r.stato = 'aperta' AND r.creato > NOW() - INTERVAL '7 days' ORDER BY r.creato""", many=True) or []]
    accessi = [{"nome": a["nome"], "username": a.get("username"), "giorni": giorni(a["quando"])} for a in accesso.in_attesa()]
    return {"trade": trade, "richieste": richieste, "accessi": accessi}


_controlli_cache: dict = {}


def gestione_controlli(dati: dict, utente: dict) -> dict:
    """v9.4.24 (Luca 24/12: «una home di gestione che ti suggerisce le prossime cose da fare in base al momento… date di
    nascita, controllo ruoli»): i controlli di /report_dati (report_dati.controlli), per la Home di Gestione della mini
    app: quelli con qualcosa da sistemare (al massimo 40 righe l'uno, col totale), quelli informativi a parte, e i titoli
    di quelli a posto. Con la fase. Tenuto 2 minuti (sono le query di tutto il report)."""
    import time
    from handlers import report_dati as RD
    from handlers.admin_panel import FASI_LABEL
    if _controlli_cache.get("t") and time.monotonic() - _controlli_cache["t"] < 120:
        return _controlli_cache["d"]
    da, info, ok = [], [], []
    for c in RD.controlli():
        titolo, colonne, righe, nota = c[:4]
        if not righe:
            ok.append(titolo)
            continue
        voce = {"titolo": titolo, "colonne": colonne, "righe": [[str(x) for x in r] for r in righe[:40]], "n": len(righe), "nota": nota}
        (info if len(c) > 4 and c[4] == "info" else da).append(voce)
    d = {"fase": settings.fase(), "fase_nome": FASI_LABEL.get(settings.fase(), settings.fase()), "da_sistemare": da, "info": info, "a_posto": ok}
    _controlli_cache.update(t=time.monotonic(), d=d)
    return d


AZIONI = {"squadra.info": squadra_info, "giocatore.status": giocatore_status, "pannello.admin": pannello_admin,
          "lega.squadre": squadre, "lega.cap_roster": cap_roster, "squadra.asset": asset,
          "trade.anteprima": trade_anteprima, "contesto.lega": contesto, "giocatori.cerca": giocatori_cerca,
          "fa.elenco": fa_elenco, "aste.live": aste_live, "gestione.controlli": gestione_controlli,
          "gestione.richieste": gestione_richieste}
