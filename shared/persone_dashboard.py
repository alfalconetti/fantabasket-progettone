"""
Chi usa i bot e quali comandi vede (v9.2.0): in comune tra la dashboard di Luca e la mini app (prima nella dashboard).

`utenti(globals, teams)`: il Dev, gli admin, i GM con la squadra, gli ospiti coi loro bot (globals.json, teams.json), col
ruolo più alto di ognuno. `strumenti_per(righe, persona)`: per ogni bot, i comandi che la persona vede, dalle righe di
dashboard_bot (i menu dei bot); gli ospiti solo i loro bot. Nessuna dipendenza: dati in, dati out.
"""
BOT = {"main": "Bot principale", "louca": "Loucabot", "aste": "Bot aste", "ipa": "IPanchinari",
       "giochi": "QF Games", "klra": "klra"}
OSPITI_BOT = {"giochi": "giochi", "loucabot": "louca"}          # i bot degli ospiti in globals.json → nomi di dashboard_bot


def utenti(g: dict, t) -> list[dict]:
    """Chi usa i bot: il Dev, gli admin, i GM (con la squadra), gli ospiti. Ruolo più alto per ognuno."""
    g = g or {}
    squadre = t.get("teams", t) if isinstance(t, dict) else t
    persone: dict = {}

    def metti(uid, nome, ruolo, **altro):
        uid = int(uid)
        p = persone.setdefault(uid, {"id": uid, "nome": nome, "ruolo": ruolo, "squadra": None, "bot": None})
        if nome and (not p["nome"] or p["nome"] == str(uid)):
            p["nome"] = nome
        ordine = ["ospite", "gm", "admin", "dev"]
        if ordine.index(ruolo) > ordine.index(p["ruolo"]):
            p["ruolo"] = ruolo
        for k, v in altro.items():
            if v:
                p[k] = v

    for s in squadre or []:
        for uid in s.get("gm_ids") or []:
            metti(uid, s.get("gm_nome") or str(uid), "gm", squadra=s.get("nome"), squadra_id=s.get("id"))
    for uid in g.get("admin_ids") or []:
        metti(uid, str(uid), "admin")
    for o in g.get("ospiti") or []:
        metti(o.get("id"), o.get("nome") or str(o.get("id")), "ospite",
              bot=[OSPITI_BOT.get(b, b) for b in o.get("bot") or []])
    if g.get("dev_id"):
        metti(g["dev_id"], "Luca", "dev")
    return sorted(persone.values(), key=lambda p: (["dev", "admin", "gm", "ospite"].index(p["ruolo"]),
                                                   (p.get("squadra") or ""), p["nome"].lower()))


RUOLI_VISTI = {"dev": ("base", "gruppi", "gm", "admin", "dev"), "admin": ("base", "gruppi", "gm", "admin"),
               "gm": ("base", "gruppi", "gm"), "ospite": ("base", "gruppi", "gm")}


def strumenti_per(righe: list[dict], persona: dict) -> list[dict]:
    """Per ogni bot, i suoi comandi visibili a questa persona: ogni comando una volta, col ruolo più basso che lo
    vede (gm, admin o dev). Gli ospiti vedono solo i bot elencati per loro."""
    visti = RUOLI_VISTI[persona["ruolo"]]
    out = []
    for r in righe:
        if persona["ruolo"] == "ospite" and r["bot"] not in (persona.get("bot") or []):
            continue
        ruoli = (r["comandi"] or {}).get("ruoli") or {}
        comandi: dict = {}
        for livello in ("base", "gruppi", "gm", "admin", "dev"):
            if livello not in visti:
                continue
            for nome, descr in ruoli.get(livello) or []:
                if nome not in comandi:
                    comandi[nome] = {"nome": nome, "descrizione": descr,
                                     "livello": {"base": "gm", "gruppi": "gm"}.get(livello, livello)}
        fasi = (r["comandi"] or {}).get("fasi") or {}
        for c in comandi.values():
            if c["nome"] in fasi:
                c["fasi"] = fasi[c["nome"]]
        ordine = ["gm", "admin", "dev"]
        out.append({"bot": r["bot"], "nome": BOT.get(r["bot"], r["bot"]), "vivo": r["vivo"],
                    "comandi": sorted(comandi.values(), key=lambda c: (ordine.index(c["livello"]), c["nome"]))})
    ordine_bot = list(BOT)
    return sorted(out, key=lambda b: ordine_bot.index(b["bot"]) if b["bot"] in ordine_bot else 99)


