"""
Calcolo dei punteggi secondo il regolamento (capitolo PARTITA), dai tabellini di ESPN.

Giocatore in una giornata (punteggio_giocatori):
- ha giocato una o più partite della giornata → media matematica dei fantapunti delle partite giocate
  (uno 0 con 0 minuti non conta, uno 0 con dei minuti sì; lo stesso per la media della stagione);
- non ha giocato e la sua squadra NBA nella giornata non ha partite (squadre a media), oppure ha
  solo partite rinviate → la sua media della stagione, ma 0 se è fuori (Out o squalificato: per tutti
  i giorni della giornata con uno snapshot degli infortunati); Day-To-Day, Questionable e Doubtful
  prendono la media (v8.25.0, Luca 14/12: «indisponibili» nel regolamento vuol dire Out);
- non ha giocato e la sua squadra ha giocato → 0.

Squadra (punteggio_squadra): somma dei 5 titolari; FADD: un panchinaro dello stesso ruolo prende il
posto di un titolare che non ha giocato nessuna partita e ha avuto il tag (O, INJ, GTD: per ESPN
qualunque stato diverso da Probable) in tutti i giorni in cui la sua squadra ha giocato, o in tutti
i giorni della giornata se la sua squadra non ha giocato (a media). Una sola sostituzione per
giornata, il primo panchinaro in ordine che può entrare; la panchina scala e resta di 4: al quinto
supplementare chi ha avuto la FADD aggiunge 0.

Partita (esito): vince chi ha 5 o più punti di scarto, bonus casa compreso (3, nei playoff 5);
altrimenti si aggiungono i panchinari uno alla volta, in ordine (supplementari); pari anche dopo
l'ultimo → vince la squadra in trasferta.

I numeri (bonus casa, scarto, giocatori in panchina) sono in config/settings.json (shared/regole.py).

Restano agli admin: i 72 ore di attesa per le partite rinviate, le penalità.
"""
from datetime import timedelta

import db
from numeri import esatto, ottavi
from shared import regole

STATI_DISPONIBILE = {"probable", "active", "available"}


# v8.25.0 (Luca, 14/12): senza media solo Out e squalificati; per la FADD resta qualunque stato diverso da Probable
STATI_FUORI = {"out", "suspension"}


def indisponibile(stato: str | None) -> bool:
    """Per la FADD: qualunque stato diverso da Probable."""
    return bool(stato) and stato.strip().lower() not in STATI_DISPONIBILE


def fuori(stato: str | None) -> bool:
    """Per la media: solo Out e squalificati (Suspension)."""
    return bool(stato) and stato.strip().lower() in STATI_FUORI


from shared.lettura import conta  # noqa: E402,F401  — v7.3.0: in comune col bot principale (/player)


def _giorni(dal, al) -> list:
    return [dal + timedelta(days=i) for i in range((al - dal).days + 1)]


def _media(valori: list[float]) -> float:
    return ottavi(sum(valori) / len(valori)) if valori else 0.0


def _bref(m: dict | None) -> str:
    return " Basketball-Reference" if m and m.get("fonte") == "bref" else ""


def _giocano(partite_nba: list) -> dict:
    """Squadra NBA → partite della giornata (giocate, rinviate)."""
    giocano = {}
    for p in partite_nba:
        for sq in (p["casa"], p["trasferta"]):
            x = giocano.setdefault(sq, {"giocate": [], "rinviate": []})
            (x["rinviate"] if p["stato"] in ("STATUS_POSTPONED", "STATUS_CANCELED") else x["giocate"]).append(p)
    return giocano


def _squadre_prima(atleti: list, giorni: list, al) -> dict:
    # squadra NBA di chi non ha giocato nella giornata: quella dei roster ESPN di adesso (cambi di
    # squadra d'estate e trade), se no quella dell'ultimo tabellino
    # per una giornata finita da più di una settimana (ricalcolo o /partita mesi dopo) i roster ESPN di
    # adesso non dicono più dov'era: vale l'ultimo tabellino prima della fine della giornata.
    # Chi non ha nessun tabellino (fuori da inizio stagione) prende la squadra dagli snapshot infortuni di quei
    # giorni (v7.1.0: prima restava «squadra sconosciuta» e nel ricalcolo perdeva la FADD avuta alla convalida);
    # se lì non è scritta, dai roster a ritroso coi movimenti, poi dal primo tabellino dopo (v7.47.7)
    # v7.47.7 (Luca, 02/12: «non voglio sorprese con ricalcoli»): gli snapshot vecchi non hanno la squadra scritta;
    # per chi resterebbe senza squadra, quella che aveva quel giorno (roster di adesso a ritroso coi movimenti) e
    # come ultima risorsa quella del primo tabellino dopo. Chi una squadra la trova già non cambia
    recente = al >= oggi_et() - timedelta(days=7)
    squadre_prima = {**db.squadra_snapshot(atleti, giorni), **db.ultima_squadra(atleti, al + timedelta(days=1)),
                     **(db.squadre_roster(atleti) if recente else {})}
    senza = [a for a in atleti if a not in squadre_prima]
    if senza:
        squadre_prima = {**db.prima_squadra_dopo(senza, al), **db.squadra_alla_data(senza, al), **squadre_prima}
    return squadre_prima


def _media_decisa(a: str, squadra: str, deciso: str, medie: dict) -> dict:
    """Squadra senza partite (o solo rinviate) e status deciso da un admin."""
    if fuori(deciso):
        return {"fp": 0.0, "come": "zero", "partite": [], "squadra": squadra, "fuori": deciso,
                "nota": f"{deciso} (deciso da un admin): niente media"}
    m = medie.get(a)
    return {"fp": m["media"] if m else 0.0, "come": "media", "partite": [], "squadra": squadra,
            "nota": (f"media{_bref(m)} su {m['partite']} partite" if m else "nessuna partita giocata, media 0")
                    + " (disponibile, deciso da un admin)"}


def _media_o_zero(a: str, squadra: str, giorni: list, con_snap, stati: dict, medie: dict, solo_rinviate: bool) -> dict:
    """Squadra senza partite (o solo rinviate): 0 se in tutti gli snapshot è fuori, se no la media."""
    snap = sorted(d for d in giorni if d in con_snap)
    ko = [stati.get((a, d)) for d in snap]
    if snap and all(fuori(s) for s in ko):
        return {"fp": 0.0, "come": "zero", "partite": [], "squadra": squadra, "fuori": ko[-1],
                "nota": f"{ko[-1]}: niente media"}
    m = medie.get(a)
    perche = "partita rinviata" if solo_rinviate else "squadra senza partite"
    out = {"fp": m["media"] if m else 0.0, "come": "media", "partite": [], "squadra": squadra,
           "nota": f"{perche}: media{_bref(m)} su {m['partite']} partite" if m else f"{perche}: nessuna partita giocata, media 0"}
    if not snap:
        out["nota"] += " (nessuno snapshot infortunati: disponibilità non verificata)"
    return out


def punteggio_giocatori(stagione: str, g: dict, atleti: list[str]) -> dict[str, dict]:
    """{atleta: {fp, come, partite, squadra, nota}}; come ∈ partite / media / zero.
    (v9.4.20: divisa in funzioni più piccole, stesso risultato.)"""
    atleti = [a for a in dict.fromkeys(atleti) if a]
    if not atleti:
        return {}
    dal, al = g["dal"], g["al"]
    giorni = _giorni(dal, al)
    tab = db.tabellini_atleti(atleti, dal, al)
    giocano = _giocano(db.partite_nba(dal, al))
    media_giornata = set(g.get("media") if g.get("media") is not None else (g.get("media_file") or []))
    squadre_prima = _squadre_prima(atleti, giorni, al)
    medie = db.medie_assenti(atleti, stagione, g)       # Basketball-Reference dalle giornate nuove (Luca, 11/11)
    stati = db.infortuni(atleti, giorni)
    decisi = db.status_validi(stagione, g["numero"], atleti) if g.get("numero") else {}
    con_snap = db.giorni_con_snapshot(giorni)
    out = {}
    for a in atleti:
        righe = [r for r in tab if r["atleta"] == a]
        giocate = [float(r["fp"]) for r in righe if conta(r)]
        squadra = righe[-1]["squadra"] if righe else squadre_prima.get(a)
        if giocate:
            out[a] = {"fp": _media(giocate), "come": "partite", "partite": giocate, "squadra": squadra,
                      "nota": f"{len(giocate)} partite" if len(giocate) > 1 else ""}
            continue
        sq = giocano.get(squadra, {"giocate": [], "rinviate": []})
        senza_partite = squadra in media_giornata or (squadra and not sq["giocate"] and not sq["rinviate"])
        solo_rinviate = bool(sq["rinviate"]) and not sq["giocate"]
        if squadra and (senza_partite or solo_rinviate):
            out[a] = (_media_decisa(a, squadra, decisi[a], medie) if a in decisi
                      else _media_o_zero(a, squadra, giorni, con_snap, stati, medie, solo_rinviate))
            continue
        out[a] = {"fp": 0.0, "come": "zero", "partite": [], "squadra": squadra,
                  "nota": "non ha giocato" if squadra else "nessun tabellino: squadra NBA sconosciuta"}
    return out


def oggi_et():
    """Il giorno NBA di adesso (costa est); le prove lo sostituiscono."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("America/New_York")).date()


def _fadd_possibile(a: str, p: dict, g: dict) -> tuple[bool, str]:
    """Il titolare `a` (con punteggio p) può essere sostituito? (sì/no, motivo)"""
    if p["come"] != "zero" or not p.get("squadra"):
        return False, ""
    sue = [x for x in db.partite_nba(g["dal"], g["al"]) if p["squadra"] in (x["casa"], x["trasferta"])]
    if any(x["stato"] not in ("STATUS_FINAL", "STATUS_POSTPONED", "STATUS_CANCELED") for x in sue):
        return False, ""    # deve ancora giocare (live, giornata in corso): la FADD si decide dopo
    giorni = sorted({x["data_et"] for x in sue if x["stato"] == "STATUS_FINAL"})
    if not giorni:          # la sua squadra non ha giocato (a media, rinviate): conta tutta la giornata
        giorni = _giorni(g["dal"], g["al"])
    if g.get("numero") and g.get("stagione"):
        deciso = db.status_validi(g["stagione"], g["numero"], [a])
        if a in deciso:                                       # deciso da un admin: vince sugli snapshot
            return (True, f"{deciso[a]}, deciso da un admin") if indisponibile(deciso[a]) else (False, "")
    con_snap = db.giorni_con_snapshot(giorni)
    if set(giorni) - con_snap:
        if max(set(giorni) - con_snap) >= oggi_et():
            return False, ""    # giornata non ancora finita (live): gli snapshot di oggi e dei prossimi giorni arriveranno
        return False, "manca lo snapshot degli infortunati di qualche giorno: decide un admin"
    # lo snapshot che conta è l'ultimo prima della SUA partita (Luca, 31/10: Kawhi Out alle 23:24, dopo la prima
    # partita della notte ma prima di quella dei Clippers); nei giorni senza la sua partita quello del giorno
    stati = db.infortuni_alla_partita({a: p["squadra"]}, giorni)
    if all(indisponibile(stati.get((a, d))) for d in giorni):
        return True, "/".join(sorted({stati[(a, d)] for d in giorni}))
    return False, ""


def punteggio_squadra(g: dict, quintetto: list[dict], panchina: list[dict], punteggi: dict[str, dict]) -> dict:
    """quintetto, panchina: [{atleta, ruolo, nome}] (panchina in ordine). punteggi: punteggio_giocatori.
    → {totale, titolari: [...], panchina: [...], fadd, avvisi}"""
    zero = {"fp": 0.0, "come": "zero", "nota": "senza id ESPN"}
    tit = [{**x, **punteggi.get(x.get("atleta"), zero)} for x in quintetto]
    pan = [{**x, **punteggi.get(x.get("atleta"), zero)} for x in panchina]
    # un titolare messo anche in panchina (es. quintetto corretto dall'admin copiando Yahoo): in panchina
    # quella posizione vale 0 e gli altri NON scalano (Luca, 23/10; prima usciva e gli altri scalavano):
    # niente FADD con lui, e nei supplementari a quel giro la squadra prende 0
    titolari = {t.get("atleta") for t in tit if t.get("atleta")}
    pan = [{**b, "fp": 0.0, "come": "zero", "doppio": True,
            "nota": "titolare e anche in panchina: in panchina quella posizione vale 0"}
           if b.get("atleta") in titolari else b for b in pan]
    # ceduto prima della scadenza (risultati.calcola, dal registro dei movimenti): fuori, gli altri scalano
    pan = [b for b in pan if not b.get("ceduto")]
    fadd, avvisi = None, []
    candidati = []
    for i, t in enumerate(tit):
        si, motivo = _fadd_possibile(t.get("atleta"), t, g) if t.get("atleta") else (False, "")
        if si:
            candidati.append((i, motivo))
        elif motivo:
            avvisi.append(f"{t.get('nome', t.get('atleta'))}: {motivo}")
    for j, b in enumerate(pan):
        if b.get("doppio"):                                  # il titolare messo anche in panchina non entra
            continue
        i = next((i for i, _ in candidati if tit[i].get("ruolo") and tit[i].get("ruolo") == b.get("ruolo")), None)
        if i is not None:
            motivo = dict(candidati)[i]
            fadd = {"esce": tit[i], "entra": b, "motivo": motivo}
            tit[i] = {**b, "fadd": True}
            pan = pan[:j] + pan[j + 1:]
            break
    if candidati and not fadd:
        avvisi.append("titolare sostituibile (FADD) ma nessun panchinaro del suo ruolo")
    for i, motivo in candidati:                          # v7.29.0: indisponibile ma senza panchinaro del ruolo
        if not tit[i].get("fadd"):
            tit[i] = {**tit[i], "fadd_senza_panchinaro": motivo}
    return {"totale": esatto(sum(t["fp"] for t in tit)), "titolari": tit, "panchina": pan,
            "fadd": fadd, "avvisi": avvisi}


def esito(casa: dict, trasferta: dict, bonus: float | None = None) -> dict:
    """casa, trasferta: risultati di punteggio_squadra. → {vince: casa/trasferta, casa, trasferta, supplementari}"""
    bonus = regole.bonus_casa() if bonus is None else bonus
    SCARTO, N = regole.scarto_minimo(), regole.giocatori_panchina()
    c, t = casa["totale"] + bonus, trasferta["totale"]
    pc = [x["fp"] for x in casa["panchina"]] + [0.0] * N
    pt = [x["fp"] for x in trasferta["panchina"]] + [0.0] * N
    supp = 0
    c, t = esatto(c), esatto(t)
    while abs(c - t) < SCARTO and supp < N:
        c, t = esatto(c + pc[supp]), esatto(t + pt[supp])
        supp += 1
    if abs(c - t) >= SCARTO:
        vince = "casa" if c > t else "trasferta"
    else:
        vince = "trasferta"
    reg_c, reg_t = casa["totale"] + bonus, trasferta["totale"]
    # v7.47.4 (Luca, 02/12): i totali esatti, non all'ottavo (le medie di Basketball-Reference non sono in ottavi)
    return {"vince": vince, "casa": esatto(c), "trasferta": esatto(t), "supplementari": supp,
            "regolamentari": (esatto(reg_c), esatto(reg_t)),
            # i soli punti dei supplementari (sul foglio Calendario, sotto i regolamentari)
            "punti_supplementari": (esatto(c - reg_c), esatto(t - reg_t)) if supp else None}


# ── abbinamento giocatori ↔ ESPN ───────────────────────────────────────────────

from shared.lettura import _LETTERE, _SUFFISSI, norm  # noqa: E402,F401  — v7.3.0: in comune col bot principale


def abbina_auto(atleti: dict[str, str]) -> dict:
    """Abbina all'anagrafica i giocatori ESPN {atleta: nome} non ancora abbinati, solo se il nome
    (senza accenti, punteggiatura e Jr./III) corrisponde a uno e un solo giocatore e viceversa."""
    indice, nomi_g = {}, {}
    for g in db.giocatori_anagrafica():
        nomi_g[g["id"]] = g["nome_common"]
        for n in {norm(g["nome_common"]), norm(g["nome_bref"]), norm(g.get("nome_yahoo") or "")} - {""}:
            indice.setdefault(n, set()).add(g["id"])
    gia = db.abbinamenti()
    gia_atleti = set(gia.values())
    per_nome = {}
    for a, nome in atleti.items():
        per_nome.setdefault(norm(nome), []).append(a)
    nuovi, ambigui, coppie = 0, [], []
    for a, nome in atleti.items():
        if a in gia_atleti:
            continue
        ids = indice.get(norm(nome), set())
        if len(ids) == 1 and len(per_nome[norm(nome)]) == 1:
            gid = next(iter(ids))
            if gid not in gia:
                db.abbina(gid, a, nome, "auto")
                gia[gid] = a
                nuovi += 1
                coppie.append((nomi_g.get(gid, str(gid)), nome))
        elif len(ids) > 1 or len(per_nome[norm(nome)]) > 1:
            ambigui.append(nome)
    return {"nuovi": nuovi, "ambigui": sorted(set(ambigui)), "coppie": coppie}
