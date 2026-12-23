"""
Validazione trade prima della proposta.
Restituisce (ok: bool, errori: list[str]).
Tutti gli errori vengono raccolti prima di restituire il risultato.
"""
from __future__ import annotations
import database as db
import settings
import teams as tm


def _cap_post_team(team_id: str, items: list, stagione: str) -> tuple[int, int]:
    """(cap attuale, cap post-trade) di una squadra. La DPE segue il giocatore
    (`_scrivi_trade` sposta anche la riga dpe): conta all'importo ridotto sia per chi
    lo cede sia per chi lo riceve."""
    def _importo(giocatore_id):
        # DPE ridotta; x0 non dichiarato = 0; RFA dichiarato = importo (v3.11.0)
        return db.peso_cap_giocatore(giocatore_id, stagione)
    perde_rfa = settings.rfa_perso_in_trade()

    def _importo_dopo(giocatore_id):
        # prima delle aste RFA un RFA scambiato perde la dichiarazione: per chi lo riceve è
        # un x0 qualsiasi, non pesa (v3.13.1)
        if perde_rfa and db.rfa_dichiarato(giocatore_id, stagione):
            return 0
        # v7.29.3: Cam Thomas exception, per chi l'aveva fatto decadere pesa almeno il contratto di allora
        return db.peso_cap_in(giocatore_id, stagione, team_id)
    cap_attuale = db.cap_occupato_team(team_id, stagione)
    cap_out = sum(_importo(i["giocatore_id"]) for i in items
                  if i["team_id_da"] == team_id and i["tipo"] == "giocatore")
    cap_in  = sum(_importo_dopo(i["giocatore_id"]) for i in items
                  if i["team_id_a"] == team_id and i["tipo"] == "giocatore")
    return cap_attuale, cap_attuale - cap_out + cap_in


def rfa_che_decadono(items: list, stagione: str) -> list[dict]:
    """Giocatori della trade che sono RFA dichiarati e la perdono (prima delle aste RFA)."""
    if not settings.rfa_perso_in_trade():
        return []
    return [i for i in items if i["tipo"] == "giocatore" and db.rfa_dichiarato(i["giocatore_id"], stagione)]


def avvisi_cam_thomas(items: list, stagione: str) -> list[str]:
    """v7.29.3 (Luca, 26/11): chi riottiene via trade un giocatore che aveva fatto decadere con la Cam Thomas
    exception nell'ultimo anno se lo ritrova al contratto di allora (il massimo tra i due); già nei conti del cap."""
    out = []
    for i in items:
        if i["tipo"] != "giocatore" or not i.get("team_id_a"):
            continue
        ct = db.minimo_cam_thomas(i["giocatore_id"], i["team_id_a"])
        from shared import cap as _cap
        peso = _cap.peso_proprio(db._q, i["giocatore_id"], stagione)
        if ct and peso and ct > peso:
            a = tm.get_team_by_id(i["team_id_a"])
            out.append(f"⚠️ Cam Thomas exception: {i.get('nome_common') or i['giocatore_id']} torna da "
                       f"{a['nome'] if a else i['team_id_a']}, che l'aveva fatto decadere: lì vale {ct}M (non {peso}M), "
                       "già nel cap post-trade")
    return out


def avvisi_trade(trade_id: int) -> list[str]:
    """Avvisi NON bloccanti. In offseason: squadre che dopo la trade superano i 150M
    (permesso fino a 165M, ma va riportato in regola entro l'inizio della regular season)."""
    trade = db.get_trade(trade_id)
    if not trade:
        return []
    return avvisi_items(trade, db.get_items_trade(trade_id), [s["team_id"] for s in db.get_squadre_trade(trade_id)])


def avvisi_items(trade: dict, items: list, squadre: list) -> list[str]:
    """Gli avvisi di avvisi_trade su una trade non salvata (v9.1.0: l'anteprima della dashboard)."""
    avvisi = avvisi_cam_thomas(items, trade["stagione"])        # v7.29.3: in ogni fase
    if not settings.fase().startswith("offseason"):
        return avvisi
    # prima delle aste RFA: chi perde la dichiarazione (v3.13.1)
    for i in rfa_che_decadono(items, trade["stagione"]):
        da = tm.get_team_by_id(i["team_id_da"])
        avvisi.append(f"ℹ️ {i.get('nome_common') or i['giocatore_id']} è l'RFA dichiarato di "
                      f"{da['nome'] if da else i['team_id_da']}: con la trade perde la dichiarazione "
                      f"(chi lo cede può dichiararne un altro, chi lo riceve lo ha come x0 qualsiasi)")
    for team_id in squadre:
        _, cap_post = _cap_post_team(team_id, items, trade["stagione"])
        team = tm.get_team_by_id(team_id)
        cap_rs = settings.cap_massimo() - int((team or {}).get("cap_penalizzato") or 0)
        if cap_rs < cap_post <= settings.luxury_cap():
            avvisi.append(f"⚠️ {team['nome'] if team else team_id}: cap post-trade {cap_post}M, sopra i "
                          f"{cap_rs}M della regular season (va riportato in regola prima dell'inizio)")
    return avvisi


def _nome_asset(i: dict) -> str:
    if i["tipo"] == "pick":
        rnd = "1st" if i.get("pick_round") == 1 else "2nd"
        orig = tm.get_team_by_id(i.get("pick_orig") or "")
        return f"{rnd} {i.get('pick_anno', '?')} di {orig['nome'] if orig else i.get('pick_orig', '?')}"
    nome = i.get("nome_common") or f"#{i.get('giocatore_id')}"
    return f"diritti di {nome}" if i["tipo"] == "diritti" else nome


def _errori_struttura(trade: dict, items: list, squadre: list) -> list[str]:
    """Controlli di forma, soprattutto per le trade a 3-4 squadre: ogni asset deve
    avere un destinatario tra le squadre della trade (mai '?': in esecuzione il
    giocatore finirebbe a una squadra inesistente), ogni squadra deve partecipare."""
    errori = []
    nomi = {t: (tm.get_team_by_id(t) or {}).get("nome", t) for t in squadre}
    if len(squadre) != trade["n_squadre"]:
        errori.append(f"❌ Squadre selezionate {len(squadre)} su {trade['n_squadre']}")
    if not items:
        errori.append("❌ La trade non contiene asset")
    for i in items:
        if i["team_id_da"] not in squadre:
            errori.append(f"❌ {_nome_asset(i)}: ceduto da una squadra fuori dalla trade")
        elif i["team_id_a"] == "?":
            errori.append(f"❌ {_nome_asset(i)} ({nomi[i['team_id_da']]}): manca la squadra che lo riceve")
        elif i["team_id_a"] not in squadre:
            errori.append(f"❌ {_nome_asset(i)}: destinatario fuori dalla trade")
        elif i["team_id_a"] == i["team_id_da"]:
            errori.append(f"❌ {_nome_asset(i)}: ceduto e ricevuto dalla stessa squadra")
    chiavi = [(i["tipo"], i.get("giocatore_id"), i.get("pick_id")) for i in items]
    if len(chiavi) != len(set(chiavi)):
        errori.append("❌ Lo stesso asset compare più volte")
    if items:
        for t in squadre:
            if not any(t in (i["team_id_da"], i["team_id_a"]) for i in items):
                errori.append(f"❌ {nomi[t]}: non cede e non riceve niente")
    # pick e diritti: posseduti oggi da chi li cede (i giocatori sono controllati sotto)
    for i in items:
        if i["tipo"] == "pick" and i.get("pick_id"):
            p = db.get_pick(i["pick_id"])
            if not p or p["proprietario_att"] != i["team_id_da"]:
                errori.append(f"❌ {nomi.get(i['team_id_da'], i['team_id_da'])}: la pick {_nome_asset(i)} non è sua")
        elif i["tipo"] == "diritti":
            r = db._q("SELECT team_id FROM rookie WHERE giocatore_id = %s AND firmato = FALSE "
                      "AND diritti_scaduti = FALSE ORDER BY anno_draft DESC LIMIT 1",
                      (i["giocatore_id"],), one=True)
            if not r or r["team_id"] != i["team_id_da"]:
                errori.append(f"❌ {nomi.get(i['team_id_da'], i['team_id_da'])}: {_nome_asset(i)} non attivi nella squadra")
    return errori


def _errori_rfa(items: list, squadre: list, stagione: str) -> list[str]:
    """RFA dichiarati (Luca, 12/10/2026). Prima delle aste RFA nessun limite: chi riceve un RFA
    lo riceve senza dichiarazione (vedi settings.rfa_perso_in_trade). Con le aste aperte un RFA si
    scambia solo se ogni squadra, dopo la trade, ha al massimo un RFA: RFA contro RFA, oppure
    RFA a una squadra che non ne ha dichiarati (anche insieme ad altri asset). Il cap lo
    controlla già _cap_post_team (l'RFA pesa all'importo pieno)."""
    if settings.rfa_perso_in_trade():
        return []
    rfa = {i["giocatore_id"]: db.rfa_dichiarato(i["giocatore_id"], stagione)
           for i in items if i["tipo"] == "giocatore"}
    rfa = {g: r for g, r in rfa.items() if r}
    if not rfa:
        return []
    errori = []
    for team_id in squadre:
        attuale = db.rfa_squadra(team_id, stagione)
        n = 1 if attuale else 0
        n -= sum(1 for i in items if i["tipo"] == "giocatore" and i["giocatore_id"] in rfa and i["team_id_da"] == team_id)
        n += sum(1 for i in items if i["tipo"] == "giocatore" and i["giocatore_id"] in rfa and i["team_id_a"] == team_id)
        if n > 1:
            team = tm.get_team_by_id(team_id)
            errori.append(f"❌ {team['nome'] if team else team_id}: dopo la trade avrebbe {n} RFA dichiarati "
                          f"(massimo 1: un RFA si scambia solo con un altro RFA o verso chi non ne ha)")
    return errori


def valida_trade(trade_id: int) -> tuple[bool, list[str]]:
    """
    Valida una trade completa:
    1. Cap post-trade per ogni squadra
    2. Roster size post-trade per ogni squadra
    3. Stepien Rule per ogni squadra
    Returns (ok, lista_errori).
    """
    trade = db.get_trade(trade_id)
    if not trade:
        return False, ["Trade non trovata."]
    return valida_items(trade, db.get_items_trade(trade_id), [s["team_id"] for s in db.get_squadre_trade(trade_id)])


def valida_items(trade: dict, items: list, squadre: list) -> tuple[bool, list[str]]:
    """La validazione di valida_trade su una trade non salvata (v9.1.0: l'anteprima della dashboard, che si aggiorna
    mentre la si compone): `trade` con stagione e n_squadre, `items` come db.get_items_trade, `squadre` gli id.
    Una sola implementazione: valida_trade chiama questa."""
    errori = []
    stagione = trade["stagione"]
    trade_id = trade.get("id")

    errori += _errori_struttura(trade, items, squadre)
    errori += _errori_rfa(items, squadre, stagione)

    for team_id in squadre:
        # Asset che escono da questo team
        out_g = [i for i in items if i["team_id_da"] == team_id and i["tipo"] == "giocatore"]
        out_p = [i for i in items if i["team_id_da"] == team_id and i["tipo"] == "pick"]
        # Asset che entrano in questo team
        in_g  = [i for i in items if i["team_id_a"]  == team_id and i["tipo"] == "giocatore"]
        in_p  = [i for i in items if i["team_id_a"]  == team_id and i["tipo"] == "pick"]

        team = tm.get_team_by_id(team_id)
        nome = team["nome"] if team else team_id

        # ── 0. Ownership e corrispondenza contratto ──────────────────────
        for i in out_g:
            contratto = db.get_contratto_attivo(i["giocatore_id"])
            nome_g = i.get("nome_common") or str(i["giocatore_id"])
            if not contratto:
                errori.append(f"❌ {nome}: {nome_g} non ha un contratto attivo")
                continue
            if contratto.get("tipo") == "10day":
                errori.append(f"❌ {nome}: {nome_g} ha un 10-day, non si può scambiare")
                continue
            if contratto["team_id"] != team_id:
                team_reale = tm.get_team_by_id(contratto["team_id"])
                nome_reale = team_reale["nome"] if team_reale else contratto["team_id"]
                errori.append(
                    f"❌ {nome}: {nome_g} non è nel roster (appartiene a {nome_reale})"
                )
                continue
            # Verifica che importo e anni nella trade corrispondano al DB
            imp_db   = contratto.get("importo")
            anni_db  = contratto.get("anni_originali")
            imp_item = i.get("giocatore_importo")
            anni_item = i.get("giocatore_anni")
            if imp_item is not None and imp_db is not None and int(imp_item) != int(imp_db):
                errori.append(
                    f"⚠️ {nome}: {nome_g} — importo trade {imp_item}M ≠ DB {imp_db}M"
                )
            if anni_item is not None and anni_db is not None and int(anni_item) != int(anni_db):
                errori.append(
                    f"⚠️ {nome}: {nome_g} — anni trade {anni_item} ≠ DB {anni_db}"
                )
        cap_attuale, cap_post = _cap_post_team(team_id, items, stagione)

        # Tetto: in offseason 165M per tutti; in regular season 150M meno
        # l'eventuale penalità della squadra.
        offseason = settings.fase().startswith("offseason")
        cap_pen   = 0 if offseason else int((team or {}).get("cap_penalizzato") or 0)
        limite    = settings.luxury_cap() if offseason else settings.cap_massimo() - cap_pen
        if cap_post > limite:
            tipo = "luxury" if offseason else "cap"
            nota = f" (penalità {cap_pen}M)" if cap_pen else ""
            errori.append(
                f"❌ {nome}: cap post-trade {cap_post}M supera il limite {tipo} di {limite}M{nota}"
            )

        # Salary floor: in stagione una trade non può portare (o lasciare
        # scendere ulteriormente) una squadra sotto il floor.
        floor = settings.salary_floor()
        if not offseason and cap_post < floor and cap_post < cap_attuale:
            errori.append(
                f"❌ {nome}: cap post-trade {cap_post}M sotto il salary floor di {floor}M"
            )

        # ── 1b. Vincoli di ruolo (solo regular season) ────────────────────
        # Deve esistere un'assegnazione dei ruoli eleggibili ai nuovi arrivati che
        # rispetti 4 G / 4 F / 2 C; se la squadra è già fuori regola, la trade non
        # deve peggiorare la situazione.
        if settings.fase() in settings.FASI_RUOLI_RS:
            from validators.ruoli import deficit_team
            prima = deficit_team(team_id, stagione)
            dopo  = deficit_team(team_id, stagione,
                                 togli=[i["giocatore_id"] for i in out_g],
                                 aggiungi=[i["giocatore_id"] for i in in_g])
            if dopo > 0 and dopo > prima:
                errori.append(
                    f"❌ {nome}: dopo la trade il roster non può rispettare i ruoli minimi "
                    f"(4 G, 4 F, 2 C) con le posizioni eleggibili dei giocatori"
                )

        # ── 2. Roster size ────────────────────────────────────────────────
        roster = db.get_roster_team(team_id)
        fase = settings.fase()
        roster_count = db.slot_occupati(roster)
        # stessa regola per chi entra ed esce (shared/cap.py): un x0 (anche RFA) non occupa
        # slot; chi ha una DPE approvata prima della deadline nemmeno, e la DPE lo segue
        def _slot(lista):
            return sum(1 for i in lista if db.occupa_slot(i["giocatore_id"], stagione))
        roster_post = roster_count - _slot(out_g) + _slot(in_g)
        if roster_post > settings.max_roster():
            errori.append(
                f"❌ {nome}: roster post-trade {roster_post} supera il massimo {settings.max_roster()}"
            )
        if "regular" in fase and roster_post < settings.min_roster():
            errori.append(
                f"❌ {nome}: roster post-trade {roster_post} sotto il minimo {settings.min_roster()} (regular season)"
            )

        # ── 3. Stepien Rule ───────────────────────────────────────────────
        errore_stepien = _valida_stepien(team_id, trade_id, out_p, in_p, stagione)
        if errore_stepien:
            errori.append(f"❌ {nome}: {errore_stepien}")

    ok = len(errori) == 0
    return ok, errori


# ── Stepien Rule (logica unica: trade, foglio scelte, /assets) ───────────────

# Il DB ha pick solo dal 2027 in poi: gli anni <= 2026 sono considerati coperti.
STEPIEN_ANNO_STORICO_LIMITE = 2026


def anni_coperti_stepien(team_id: str, out_ids=(), in_ids=()) -> set:
    """Anni in cui la squadra ha una PROPRIA 1st pick:
    - draft già svolti (scattata): usata dalla squadra stessa;
    - draft futuri: posseduta oggi, applicando eventuali pick in uscita/entrata
      (le pick protette cedute contano come cedute)."""
    out_ids, in_ids = set(out_ids), set(in_ids)
    coperti = set()
    for p in db.get_proprie_1st_pick_storico(team_id):
        if p["scattata"]:
            if p["proprietario_att"] == team_id:
                coperti.add(int(p["anno"]))
            continue
        detentore = p["proprietario_att"]
        if p["id"] in out_ids:
            detentore = None
        if p["id"] in in_ids:
            detentore = team_id
        if detentore == team_id:
            coperti.add(int(p["anno"]))
    return coperti


def finestra_scoperta(coperti: set) -> tuple[int, int] | None:
    """Prima finestra di N anni contigui senza alcun anno coperto, o None."""
    n = settings.stepien_anni()
    max_pick_anno = db.get_max_pick_anno()
    for anno_start in range(STEPIEN_ANNO_STORICO_LIMITE + 1, max_pick_anno - n + 2):
        if not any(a in coperti for a in range(anno_start, anno_start + n)):
            return anno_start, anno_start + n - 1
    return None


def anni_1st_bloccate_stepien(team_id: str) -> set:
    """Anni delle proprie 1st (possedute, non scattate) che NON si possono cedere
    senza violare la Stepien Rule → tag [STEPIEN] su foglio e /assets."""
    coperti = anni_coperti_stepien(team_id)
    bloccate = set()
    for p in db.get_proprie_1st_pick_storico(team_id):
        if p["scattata"] or p["proprietario_att"] != team_id:
            continue
        anno = int(p["anno"])
        if finestra_scoperta(coperti - {anno}):
            bloccate.add(anno)
    return bloccate


def _valida_stepien(team_id: str, trade_id: int, out_picks: list, in_picks: list,
                     stagione: str) -> str | None:
    """Stepien Rule: in ogni finestra di N anni contigui (settings.stepien_anni)
    la squadra deve avere almeno una delle PROPRIE 1st pick (vedi anni_coperti_stepien)."""
    out_ids = {i["pick_id"] for i in out_picks if i.get("pick_id") is not None}
    in_ids  = {i["pick_id"] for i in in_picks if i.get("pick_id") is not None}
    finestra = finestra_scoperta(anni_coperti_stepien(team_id, out_ids, in_ids))
    if finestra:
        return (f"viola la Stepien Rule: nessuna propria 1st pick "
                f"nella finestra {finestra[0]}–{finestra[1]}")
    return None
