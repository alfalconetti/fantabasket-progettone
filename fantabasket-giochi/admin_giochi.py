"""
Comandi admin di Fantaschedine e Totofantabasket (v8.22.0, Luca 12/12: «funzioni admin per giocare per gli altri e
per sapere le schedine e colonne giocate»). Solo admin e dev, solo in privato.

- `/admin_giocate [SQUADRA] [giornata:N]`: chi ha giocato cosa nella giornata (di default quella su cui si gioca, se
  no l'ultima con giocate): senza squadra il riassunto per persona e un file .md con tutte le schedine (eventi,
  quote, stato) e le colonne; con la squadra il dettaglio dei suoi GM.
- `/admin_gioca_per SQUADRA [NOME]` (o il nome di un ospite): per 30 minuti le Fantaschedine e il Totofantabasket
  dell'admin, in privato, agiscono per quella persona (saldo, schedine, colonne sono i suoi). In cima a ogni schermata
  «🛂 Stai giocando per …»; ogni schedina o colonna giocata così va sul canale log e la persona lo sa in privato.
  `/admin_gioca_per stop` per smettere.
- `/admin_annulla schedina ID` / `/admin_annulla colonna ID`: annulla e rimborsa, anche dopo i 5 minuti, ma solo
  finché la giornata non è iniziata (dopo, i risultati si sanno). Sul canale log e alla persona.

v8.26.0 (Luca 14/12: «le vorrei vedere anche come immagini, migliora la UI»; mockup approvato): `/admin_giocate` è
un'immagine (admin.typ, «riepilogo»: totali, una riga per persona, i più giocati) con un bottone per persona e le
giornate vicine; il bottone apre nello stesso messaggio l'immagine della persona («persona»: schedine come biglietti,
colonne affiancate, esiti e vincite a giornata decisa) con ❌ per annullare (con conferma, finché la giornata non è
iniziata) e 🛂 per giocare per lei. Le giocate fatte da un admin restano segnate (`da_admin`) e hanno 🛂. Il file .md
resta (📄). Se l'immagine non viene, il testo di prima.

v8.28.0 (Luca 15/12): `/dev_fantasoldi SQUADRA [NOME] IMPORTO [motivo]` o `/dev_fantasoldi tutti IMPORTO [motivo]`,
solo il Dev: aggiunge (o toglie, se negativo) fantasoldi come una ricarica (nel saldo, non nel guadagno delle
classifiche); la persona lo sa in privato, il canale log anche.
"""
import html
import io
import logging
from datetime import datetime, timedelta, timezone

import config
import db
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)
e = lambda x: html.escape(str(x), quote=False)
DURATA = timedelta(minutes=30)


def migra() -> None:
    db.q("""CREATE TABLE IF NOT EXISTS giochi_gioca_per (
            admin_uid  BIGINT PRIMARY KEY,
            uid        BIGINT NOT NULL,
            team_id    TEXT,
            fino       TIMESTAMPTZ NOT NULL)""")
    for t in ("giochi_fs_schedine", "giochi_toto_colonne"):          # v8.26.0: chi l'ha giocata per la persona
        db.q(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS da_admin BIGINT")


def admin(uid) -> bool:
    return uid is not None and (config.is_dev(uid) or int(uid) in config.admin_ids())


def per_chi(admin_uid: int) -> dict | None:
    """{uid, team_id, fino} se l'admin sta giocando per qualcuno (e non è scaduto)."""
    r = db.q("SELECT * FROM giochi_gioca_per WHERE admin_uid = %s", (int(admin_uid),), one=True)
    if not r:
        return None
    if r["fino"] <= datetime.now(timezone.utc) or not admin(admin_uid):
        db.q("DELETE FROM giochi_gioca_per WHERE admin_uid = %s", (int(admin_uid),))
        return None
    return r


def efficace(uid: int) -> int:
    """L'uid per cui si gioca: quello della persona se l'admin sta giocando per lei, se no il suo."""
    r = per_chi(uid) if admin(uid) else None
    return int(r["uid"]) if r else int(uid)


def banner(admin_uid: int) -> str:
    r = per_chi(admin_uid) if admin(admin_uid) else None
    if not r:
        return ""
    import persone
    resta = max(1, int((r["fino"] - datetime.now(timezone.utc)).total_seconds() // 60))
    return f"🛂 <b>Stai giocando per {e(persone.nome(r['uid'], r['team_id']))}</b> (ancora {resta} min · /admin_gioca_per stop)\n\n"


def con_banner(admin_uid: int, t: str) -> str:
    return banner(admin_uid) + t


def candidati(testo: str) -> list[dict]:
    """GM e ospiti che corrispondono a «SQUADRA [NOME]» o a un nome: [{uid, team_id, nome}]."""
    import persone
    testo = testo.strip().lower()
    out = []
    for t in config.squadre_e_ospiti():
        for u in t.get("gm_ids", []):
            nome = persone.nome(int(u), t.get("id"))
            chiavi = [str(t.get("id", "")).lower(), str(t.get("nome", "")).lower(), nome.lower(),
                      str(t.get("sigla", "")).lower()]
            if any(testo == k for k in chiavi if k) or any(testo and testo in k for k in chiavi if k):
                out.append({"uid": int(u), "team_id": t.get("id"), "nome": nome})
    return out


def una_persona(testo: str) -> tuple[dict | None, str]:
    """La persona di «SQUADRA [NOME]» o di un nome: ({uid, team_id, nome}, "") o (None, il motivo)."""
    cc = candidati(testo)
    if not cc:
        return None, f"Nessun GM o ospite trovato per «{testo}»."
    if len(cc) > 1:
        esatti = [c for c in cc if c["nome"].lower() == testo.strip().lower()]
        if len(esatti) != 1:
            return None, "Più persone: scrivi anche il nome. " + ", ".join(c["nome"] for c in cc)
        cc = esatti
    return cc[0], ""


def inizia(admin_uid: int, testo: str) -> tuple[bool, str]:
    c, err = una_persona(testo)
    if not c:
        return False, err
    return per_persona(admin_uid, c["uid"], c["team_id"])


def per_persona(admin_uid: int, uid: int, team_id) -> tuple[bool, str]:
    """Gioca per (uid, team_id) per 30 minuti (v8.26.0: anche dal bottone 🛂 dell'immagine della persona)."""
    import persone
    c = {"uid": int(uid), "team_id": team_id, "nome": persone.nome(int(uid), team_id)}
    if c["uid"] == int(admin_uid):
        fine(admin_uid)
        return False, "Sei tu: giochi già per te."
    db.q("""INSERT INTO giochi_gioca_per (admin_uid, uid, team_id, fino) VALUES (%s, %s, %s, %s)
            ON CONFLICT (admin_uid) DO UPDATE SET uid = EXCLUDED.uid, team_id = EXCLUDED.team_id, fino = EXCLUDED.fino""",
         (int(admin_uid), c["uid"], c["team_id"], datetime.now(timezone.utc) + DURATA))
    return True, c["nome"]


def fine(admin_uid: int) -> None:
    db.q("DELETE FROM giochi_gioca_per WHERE admin_uid = %s", (int(admin_uid),))


async def avvisa(bot, admin_uid: int, cosa: str, segna: tuple[str, int] | None = None) -> None:
    """Una giocata fatta per qualcuno: sul canale log e alla persona; segna = ("schedina"|"colonna", id) la segna
    come giocata da un admin (v8.26.0)."""
    r = per_chi(admin_uid)
    if not r:
        return
    if segna:
        t = "giochi_fs_schedine" if segna[0] == "schedina" else "giochi_toto_colonne"
        try:
            db.q(f"UPDATE {t} SET da_admin = %s WHERE id = %s", (int(admin_uid), int(segna[1])))
        except Exception as err:
            logger.info("Gioca per, segna %s: %s", segna, err)
    import persone
    chi_admin = persone.nome(admin_uid, (config.squadra_del_gm(admin_uid) or {}).get("id"))
    chi = persone.nome(r["uid"], r["team_id"])
    canale = config.canale_log()
    try:
        if canale:
            await bot.send_message(chat_id=canale, parse_mode="HTML",
                                   text=f"🛂 <b>{e(chi_admin)}</b> ha giocato per <b>{e(chi)}</b>: {e(cosa)}")
    except Exception as err:
        logger.info("Gioca per, canale log: %s", err)
    try:
        await bot.send_message(chat_id=int(r["uid"]), text=f"🛂 Un admin ({chi_admin}) ha giocato per te: {cosa}.")
    except Exception as err:
        logger.info("Gioca per, avviso a %s: %s", r["uid"], err)


# ── le giocate ──────────────────────────────────────────────────────────────────

def giornata_di_riferimento(n: int | None = None) -> tuple[str, int | None]:
    s = config.stagione()
    if n:
        return s, n
    import toto as T
    g = T.aperta()
    if g:
        return s, g["numero"]
    r = db.q("""SELECT MAX(g) AS g FROM (SELECT MAX(giornata) AS g FROM giochi_toto_colonne WHERE stagione = %s
                UNION ALL SELECT MAX(COALESCE(q.giornata, gq.giornata)) FROM giochi_fs_eventi ev
                JOIN giochi_fs_schedine sc ON sc.id = ev.schedina_id AND sc.stagione = %s
                LEFT JOIN lega_quote q ON ev.tipo = 'partita' AND q.id = ev.rif
                LEFT JOIN lega_quote_giocatori gq ON ev.tipo = 'giocatore' AND gq.id = ev.rif) x""", (s, s), one=True)
    return s, (r or {}).get("g")


def giocate(s: str, g: int, uids: set[int] | None = None) -> dict:
    """{uid: {team_id, schedine: [...], colonne: [...]}} della giornata g."""
    import schedine as SC
    out = {}
    for sc in SC.schedine_giornata(s, g):
        if uids and int(sc["uid"]) not in uids:
            continue
        evs = db.q("SELECT * FROM giochi_fs_eventi WHERE schedina_id = %s ORDER BY id", (sc["id"],), many=True) or []
        x = out.setdefault(int(sc["uid"]), {"team_id": sc["team_id"], "schedine": [], "colonne": []})
        x["schedine"].append({**sc, "eventi_d": evs})
    for c in db.q("SELECT * FROM giochi_toto_colonne WHERE stagione = %s AND giornata = %s ORDER BY id", (s, g), many=True) or []:
        if uids and int(c["uid"]) not in uids:
            continue
        out.setdefault(int(c["uid"]), {"team_id": c["team_id"], "schedine": [], "colonne": []})["colonne"].append(c)
    return out


def _riga_schedina(sc: dict) -> list[str]:
    import schedine as SC
    stato = {"aperta": "in gioco", "vinta": f"vinta +{SC._fs(sc['vincita'])}", "persa": "persa",
             "rimborsata": "rimborsata", "annullata": "annullata"}.get(sc["stato"], sc["stato"])
    righe = [f"#{sc['id']} · {SC._fs(sc['puntata'])} a {SC._q(sc['quota'])} · {stato} · {sc['creata'].astimezone(SC.ROMA):%d/%m %H:%M}"]
    for k, ev in enumerate(sc["eventi_d"]):
        es = {"vinto": "✓", "perso": "✗", "rimborso": "↺"}.get(ev["esito"], "·")
        righe.append(f"   {SC.LETTERE[k]} {es} {ev['descr']} · {SC._q(ev['quota'])}")
    return righe


def testo_giocate(s: str, g: int, squadra: str | None = None) -> tuple[str, str]:
    """(testo per Telegram, .md completo)."""
    import persone
    import schedine as SC
    uids = None
    if squadra:
        uids = {c["uid"] for c in candidati(squadra)}
        if not uids:
            return f"Nessun GM o ospite trovato per «{e(squadra)}».", ""
    gg = giocate(s, g, uids)
    t = [f"🧾 <b>Giocate · giornata {g}</b>" + (f" · {e(squadra)}" if squadra else "")]
    md = [f"# Fantaschedine e Totofantabasket · giornata {g}", ""]
    if not gg:
        t.append("Niente ancora.")
    for uid, x in sorted(gg.items(), key=lambda kv: persone.nome(kv[0], kv[1]["team_id"]).lower()):
        nome = persone.nome(uid, x["team_id"])
        sch = [y for y in x["schedine"] if y["stato"] != "annullata"]
        punt = sum(float(y["puntata"]) for y in sch)
        t.append(f"• <b>{e(nome)}</b>: {len(sch)} schedine ({SC._fs(punt)}), {len(x['colonne'])} colonne")
        md += [f"## {nome}", ""]
        for y in x["schedine"]:
            r = _riga_schedina(y)
            md += r
            if squadra:
                t += [e(z) for z in r]
        for k, c in enumerate(x["colonne"], 1):
            riga = f"colonna {k} (#{c['id']}): {' '.join(c['scelte'])}" + (f" · {c['giuste']} giuste, +{SC._fs(c['vincita'])}" if c["giuste"] is not None else "")
            md.append(riga)
            if squadra:
                t.append(e(riga))
        md.append("")
    if not squadra and gg:
        t.append("\n<i>Il dettaglio di ogni schedina e colonna nel file.</i>")
    return "\n".join(t), "\n".join(md)


# ── le immagini (v8.26.0, admin.typ) ────────────────────────────────────────────

def _valore(sc: dict) -> float:
    """Quello che la schedina paga: la vincita vera se decisa, quella possibile se aperta."""
    if sc["stato"] == "aperta":
        return round(float(sc["puntata"]) * float(sc["quota"]), 2)
    return float(sc.get("vincita") or 0)


def annullabile(s: str, g: int) -> bool:
    """La giornata g è quella su cui si gioca adesso (prima della prima palla a due): si annulla e si gioca per altri."""
    import toto as T
    ap = T.aperta()
    return bool(ap and ap["stagione"] == s and ap["numero"] == g)


def _stato_giornata(s: str, g: int) -> str:
    import schedine as SC
    import toto as T
    ap = T.aperta()
    if ap and ap["stagione"] == s and ap["numero"] == g:
        ch = ap["chiude"].astimezone(SC.ROMA)
        return f"aperta fino a {SC.GIORNI[ch.weekday()]} {ch:%d/%m %H:%M}"
    return "decisa" if T.giusta(s, g) else "iniziata: niente più giocate"


def _piu_giocati(schedine: list[dict], quanti: int = 5) -> list[dict]:
    import schedine as SC
    conta, quota = {}, {}
    for sc in schedine:
        for ev in sc["eventi_d"]:
            k = (ev["tipo"], ev["rif"], ev["scelta"])
            conta[k] = conta.get(k, 0) + 1
            quota[k] = ev["quota"]
    out = []
    for k, n in sorted(conta.items(), key=lambda kv: -kv[1]):
        if n < 2 or len(out) >= quanti:
            continue
        m = SC.mercato(k[0], k[1])
        if not m:
            continue
        if k[0] == "partita":
            ev, segno = f"{config.nome(m['casa'])} – {config.nome(m['trasferta'])}", "1" if k[2] == "casa" else "2"
        else:
            ev, segno = f"{m['nome']} · linea {SC._linea(m)}", "O" if k[2] == "over" else "U"
        out.append({"evento": ev, "segno": segno, "quante": f"{n} schedine", "quota": SC._q(quota[k])})
    return out


def dati_riepilogo(s: str, g: int) -> dict:
    import persone
    import schedine as SC
    import toto as T
    gg = giocate(s, g)
    tutte = [y for x in gg.values() for y in x["schedine"]]
    aperte = any(y["stato"] == "aperta" for y in tutte)
    n_col = sum(len(x["colonne"]) for x in gg.values())
    racc, fisso, rip = T.raccolta(s, g), T.fisso(), sum(T.jackpot(s, g).values())
    monte = racc + fisso + rip
    persone_ = []
    for uid, x in sorted(gg.items(), key=lambda kv: persone.nome(kv[0], kv[1]["team_id"]).lower()):
        sch, col = x["schedine"], x["colonne"]
        persone_.append({"nome": persone.nome(uid, x["team_id"]), "schedine": str(len(sch)),
                         "puntato": SC._fs(sum(float(y["puntata"]) for y in sch)) if sch else "–",
                         "vincite": SC._fs(sum(_valore(y) for y in sch)) if sch else "–",
                         "colonne": str(len(col)), "toto": SC._fs(sum(float(c["costo"]) for c in col)) if col else "–",
                         "admin": any(y.get("da_admin") for y in sch + col)})
    ora = datetime.now(timezone.utc).astimezone(SC.ROMA)
    nota = (f"Montepremi del toto: {SC._fs(racc)} giocati + {SC._fs(fisso)} fissi"
            + (f" + {SC._fs(rip)} di riporti" if rip else "") + f" = {SC._fs(monte)}.")
    if any(p["admin"] for p in persone_):
        nota += " 🛂 = qualcosa giocato da un admin per lui."
    return {"tipo": "riepilogo", "titolo": f"🛂 Giocate · giornata {g}",
            "sotto": f"{_stato_giornata(s, g)} · aggiornato alle {ora:%H:%M}",
            "kpi": [{"nome": "Schedine", "valore": str(len(tutte))},
                    {"nome": "Puntato", "valore": SC._fs(sum(float(y["puntata"]) for y in tutte))},
                    {"nome": "Vincita max" if aperte else "Pagato", "valore": SC._fs(sum(_valore(y) for y in tutte))},
                    {"nome": "Colonne toto", "valore": str(n_col)}, {"nome": "Montepremi", "valore": SC._fs(monte)}],
            "colonne_tabella": ["", "schedine", "puntato", "vincita max" if aperte else "vinto", "colonne", "toto"],
            "persone": persone_, "piu": _piu_giocati(tutte), "nota": nota}


def dati_persona(s: str, g: int, uid: int) -> dict:
    import persone
    import schedine as SC
    import toto as T
    x = giocate(s, g, {int(uid)}).get(int(uid)) or {"team_id": None, "schedine": [], "colonne": []}
    tid = x["team_id"] or (config.squadra_del_gm(int(uid)) or {}).get("id")
    bb = []
    for y in x["schedine"]:
        d = SC.dati_grafica(y["id"]) or {"eventi": [], "quota": SC._q(y["quota"]), "puntata": SC._fs(y["puntata"])}
        bb.append({"id": y["id"], "stato": y["stato"], "admin": bool(y.get("da_admin")), "quota": d["quota"], "puntata": d["puntata"],
                   "etichetta": {"vinta": "vinti", "persa": "persa", "rimborsata": "rimborsati"}.get(y["stato"], "→"),
                   "vincita": SC._fs(_valore(y)) if y["stato"] != "persa" else "",
                   "eventi": [{k: ev.get(k) for k in ("lettera", "evento", "scelta", "quota", "esito")} for ev in d["eventi"]]})
    gs = T.giusta(s, g) if x["colonne"] else None
    cc = []
    for c in x["colonne"]:
        if c["giuste"] is not None:
            es, vinta = (f"{c['giuste']} · +{SC._fs(c['vincita'])}" if float(c["vincita"] or 0) > 0 else str(c["giuste"])), float(c["vincita"] or 0) > 0
        else:
            es, vinta = SC._fs(c["costo"]), False
        cc.append({"id": c["id"], "scelte": list(c["scelte"]), "admin": bool(c.get("da_admin")), "esito": es, "vinta": vinta})
    pp = [{"casa": config.nome(p["casa"]), "trasferta": config.nome(p["trasferta"]), "giusta": gs[i] if gs else ""}
          for i, p in enumerate(T.partite(s, g))] if cc else []
    punt = sum(float(y["puntata"]) for y in x["schedine"])
    costo = sum(float(c["costo"]) for c in x["colonne"])
    sotto = [f"giornata {g}", f"saldo {SC._fs(SC.saldo(int(uid), s))}"]
    if bb:
        sotto.append(f"{len(bb)} " + ("schedina" if len(bb) == 1 else "schedine") + f" ({SC._fs(punt)})")
    if cc:
        sotto.append(f"{len(cc)} " + ("colonna" if len(cc) == 1 else "colonne") + f" ({SC._fs(costo)})")
    nota = ("Con ❌ qui sotto si annulla e si rimborsa, finché la giornata non inizia." if annullabile(s, g)
            else "La giornata è iniziata: non si annulla più.")
    if any(b["admin"] for b in bb) or any(c["admin"] for c in cc):
        nota = "🛂 = giocata da un admin per lui. " + nota
    return {"tipo": "persona", "titolo": persone.nome(int(uid), tid), "sotto": " · ".join(sotto), "biglietti": bb,
            "colonne": cc, "partite": pp, "giusta": bool(gs), "piede_colonne": "giuste · vinto" if gs else "costo", "nota": nota}


def _corto(t: str, n: int = 18) -> str:
    return t if len(t) <= n else t[:n - 1] + "…"


def tastiera_riepilogo(s: str, g: int):
    import persone
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
    gg = giocate(s, g)
    bb = []
    for uid, x in sorted(gg.items(), key=lambda kv: persone.nome(kv[0], kv[1]["team_id"]).lower()):
        pezzi = ([f"🎟{len(x['schedine'])}"] if x["schedine"] else []) + ([f"🎰{len(x['colonne'])}"] if x["colonne"] else [])
        bb.append(B(f"{_corto(persone.nome(uid, x['team_id']))} · {' '.join(pezzi)}", callback_data=f"ag:p:{g}:{uid}"))
    righe = [bb[i:i + 2] for i in range(0, len(bb), 2)]
    fondo = []
    if g > 1:
        fondo.append(B(f"◀ giornata {g - 1}", callback_data=f"ag:r:{g - 1}"))
    if gg:
        fondo.append(B("📄 File", callback_data=f"ag:f:{g}"))
    _s, rif = giornata_di_riferimento()
    if rif and g < rif:
        fondo.append(B(f"giornata {g + 1} ▶", callback_data=f"ag:r:{g + 1}"))
    return InlineKeyboardMarkup(righe + ([fondo] if fondo else []))


def tastiera_persona(s: str, g: int, uid: int):
    from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
    x = giocate(s, g, {int(uid)}).get(int(uid)) or {"team_id": None, "schedine": [], "colonne": []}
    bb = []
    if annullabile(s, g):
        bb += [B(f"❌ #{y['id']}", callback_data=f"ag:x:s:{y['id']}:{g}:{uid}") for y in x["schedine"] if y["stato"] == "aperta"]
        bb += [B(f"❌ col. #{c['id']}", callback_data=f"ag:x:c:{c['id']}:{g}:{uid}") for c in x["colonne"] if c["giuste"] is None]
        tid = x["team_id"] or (config.squadra_del_gm(int(uid)) or {}).get("id") or ""
        bb.append(B("🛂 Gioca per lui", callback_data=f"ag:g:{uid}:{tid}"))
    righe = [bb[i:i + 3] for i in range(0, len(bb), 3)]
    return InlineKeyboardMarkup(righe + [[B("◀ Tutti", callback_data=f"ag:r:{g}")]])


def annulla(tipo: str, ident: int, ora: datetime | None = None) -> tuple[str | None, dict | None]:
    """→ (motivo se non si può, la riga annullata)."""
    import schedine as SC
    import toto as T
    ora = ora or datetime.now(timezone.utc)
    if tipo == "schedina":
        sc = db.q("SELECT * FROM giochi_fs_schedine WHERE id = %s", (ident,), one=True)
        if not sc or sc["stato"] != "aperta":
            return "schedina che non c'è o già decisa", None
        if not SC.aperto(ora)[0]:
            return "la giornata è iniziata: i risultati si sanno, non si annulla più", None
        db.q("UPDATE giochi_fs_schedine SET stato = 'annullata', decisa = NOW() WHERE id = %s", (ident,))
        SC._movimento(sc["uid"], "annullo", sc["puntata"], ident, s=sc["stagione"], nota="admin")
        return None, sc
    c = db.q("SELECT * FROM giochi_toto_colonne WHERE id = %s", (ident,), one=True)
    if not c or c["giuste"] is not None:
        return "colonna che non c'è o già decisa", None
    g = T.aperta(ora)
    if not g or g["numero"] != c["giornata"]:
        return "la giornata è iniziata: non si annulla più", None
    db.q("DELETE FROM giochi_toto_colonne WHERE id = %s", (ident,))
    SC._movimento(c["uid"], "toto", float(c["costo"]), nota=f"toto:{c['giornata']}:{ident}:annullata", s=c["stagione"])
    return None, c


# ── Telegram ────────────────────────────────────────────────────────────────────

async def _solo_admin(update) -> bool:
    if update.effective_chat.type != "private" or not admin(update.effective_user.id):
        return False
    return True


async def cmd_giocate(update, context):
    if not await _solo_admin(update):
        return
    a = list(context.args or [])
    n = None
    for x in list(a):
        if x.lower().startswith("giornata:") and x.split(":", 1)[1].isdigit():
            n = int(x.split(":", 1)[1])
            a.remove(x)
    s, g = giornata_di_riferimento(n)
    if not g:
        await update.effective_message.reply_text("Nessuna giornata con giocate.")
        return
    import grafiche
    chat = update.effective_chat.id
    squadra = " ".join(a) or None
    if squadra:                                    # v8.26.0: dritto all'immagine della persona (una per GM della squadra)
        cc = candidati(squadra)
        fatte = 0
        for c in cc:
            if await grafiche.foto(context.bot, chat, "admin.typ", dati_persona(s, g, c["uid"]), f"giocate_{g}_{c['uid']}.png",
                                   reply_markup=tastiera_persona(s, g, c["uid"])):
                fatte += 1
        if cc and fatte == len(cc):
            return
    elif await grafiche.foto(context.bot, chat, "admin.typ", dati_riepilogo(s, g), f"giocate_{g}.png",
                             reply_markup=tastiera_riepilogo(s, g)):
        return
    t, md = testo_giocate(s, g, squadra)               # la grafica non è venuta: il testo di prima
    import handlers
    for pezzo in handlers.pezzi(t):
        await update.effective_message.reply_text(pezzo, parse_mode="HTML")
    if md and not a:
        await _manda_file(update.effective_message, g, md)


async def _manda_file(msg, g: int, md: str) -> None:
    f = io.BytesIO(md.encode())
    f.name = f"giocate_giornata_{g}.md"
    await msg.reply_document(document=f)


async def cb_admin(update, context):
    """I bottoni delle immagini (v8.26.0): ag:r:G riepilogo, ag:p:G:UID persona, ag:f:G file, ag:x:T:ID:G:UID chiede
    conferma dell'annullo, ag:y:T:ID:G:UID annulla, ag:g:UID:TEAM gioca per lui."""
    q = update.callback_query
    if not admin(q.from_user.id) or getattr(getattr(q.message, "chat", None), "type", "private") != "private":
        await q.answer()
        return
    import grafiche
    p = q.data.split(":")
    s = config.stagione()
    chat, mid = q.message.chat_id, q.message.message_id
    if p[1] == "f":
        await q.answer()
        _t, md = testo_giocate(s, int(p[2]))
        if md:
            await _manda_file(q.message, int(p[2]), md)
        return
    if p[1] == "g":
        ok, msg = per_persona(q.from_user.id, int(p[2]), p[3] or None)
        await q.answer()
        await context.bot.send_message(chat_id=chat, parse_mode="HTML", text=(
            f"🛂 Per 30 minuti Fantaschedine e Totofantabasket qui giocano per <b>{e(msg)}</b>: saldo, schedine e colonne "
            "sono i suoi. Ogni giocata va sul canale log e la persona lo sa. /fantaschedine o /totofantabasket per giocare, "
            "/admin_gioca_per stop per smettere.") if ok else msg)
        return
    if p[1] == "x":
        tipo, ident, g, uid = ("schedina" if p[2] == "s" else "colonna"), int(p[3]), int(p[4]), int(p[5])
        if tipo == "schedina":
            r = db.q("SELECT * FROM giochi_fs_schedine WHERE id = %s", (ident,), one=True)
            n = r and db.q("SELECT COUNT(*) AS n FROM giochi_fs_eventi WHERE schedina_id = %s", (ident,), one=True)["n"]
            cosa = r and (f"{n} " + ("evento" if n == 1 else "eventi") + f", quota {float(r['quota']):.2f}".replace(".", ",")
                          + f", puntata <b>{float(r['puntata']):g}</b>".replace(".", ","))
            rimb = r and f"{float(r['puntata']):g}".replace(".", ",")
        else:
            r = db.q("SELECT * FROM giochi_toto_colonne WHERE id = %s", (ident,), one=True)
            cosa = r and f"costo <b>{float(r['costo']):g}</b>".replace(".", ",")
            rimb = r and f"{float(r['costo']):g}".replace(".", ",")
        if not r:
            await q.answer("Non c'è più.", show_alert=True)
            return
        import persone
        from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
        await q.answer()
        await q.edit_message_caption(caption=(
            f"❌ Annullare la <b>{tipo} #{ident}</b> di <b>{e(persone.nome(r['uid'], r['team_id']))}</b>?\n{cosa}: gli tornano "
            f"{rimb} fantasoldi e gli arriva un messaggio; va anche sul canale log."), parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[B("✅ Sì, annulla", callback_data=f"ag:y:{p[2]}:{ident}:{g}:{uid}"),
                                                B("◀ No", callback_data=f"ag:p:{g}:{uid}")]]))
        return
    if p[1] == "y":
        tipo, ident, g, uid = ("schedina" if p[2] == "s" else "colonna"), int(p[3]), int(p[4]), int(p[5])
        err, riga = annulla(tipo, ident)
        if err:
            await q.answer(f"❌ {err}", show_alert=True)
        else:
            await q.answer(await dopo_annullo(context.bot, q.from_user.id, tipo, ident, riga), show_alert=True)
        p = ["ag", "p", str(g), str(uid)]
    if p[1] == "r":
        g = int(p[2])
        ok = await grafiche.modifica(context.bot, chat, mid, "admin.typ", dati_riepilogo(s, g), f"giocate_{g}.png",
                                     reply_markup=tastiera_riepilogo(s, g))
    else:
        g, uid = int(p[2]), int(p[3])
        ok = await grafiche.modifica(context.bot, chat, mid, "admin.typ", dati_persona(s, g, uid), f"giocate_{g}_{uid}.png",
                                     reply_markup=tastiera_persona(s, g, uid))
    try:
        await q.answer(None if ok else "La grafica non è venuta: prova /admin_giocate")
    except Exception:
        ingoiato()                                       # già risposto (annullo)


async def cmd_gioca_per(update, context):
    if not await _solo_admin(update):
        return
    uid = update.effective_user.id
    testo = " ".join(context.args or []).strip()
    if not testo:
        r = per_chi(uid)
        import persone
        await update.effective_message.reply_text(
            (f"🛂 Stai giocando per {persone.nome(r['uid'], r['team_id'])}. " if r else "")
            + "Uso: /admin_gioca_per SQUADRA [NOME] (o il nome di un ospite), per 30 minuti; /admin_gioca_per stop per smettere.")
        return
    if testo.lower() in ("stop", "fine", "basta"):
        fine(uid)
        await update.effective_message.reply_text("🛂 Fatto: giochi di nuovo per te.")
        return
    ok, msg = inizia(uid, testo)
    if not ok:
        await update.effective_message.reply_text(msg)
        return
    await update.effective_message.reply_text(
        f"🛂 Per 30 minuti Fantaschedine e Totofantabasket qui giocano per <b>{e(msg)}</b>: saldo, schedine e colonne "
        "sono i suoi. Ogni giocata va sul canale log e la persona lo sa. /fantaschedine o /totofantabasket per giocare, "
        "/admin_gioca_per stop per smettere.", parse_mode="HTML")


async def cmd_annulla(update, context):
    if not await _solo_admin(update):
        return
    a = [x.lower() for x in (context.args or [])]
    if len(a) != 2 or a[0] not in ("schedina", "colonna") or not a[1].lstrip("#").isdigit():
        await update.effective_message.reply_text("Uso: /admin_annulla schedina ID o /admin_annulla colonna ID (gli ID da /admin_giocate).")
        return
    err, riga = annulla(a[0], int(a[1].lstrip("#")))
    if err:
        await update.effective_message.reply_text(f"❌ {err}")
        return
    await update.effective_message.reply_text(await dopo_annullo(context.bot, update.effective_user.id, a[0], int(a[1].lstrip("#")), riga))


async def dopo_annullo(bot, admin_uid: int, tipo: str, ident: int, riga: dict) -> str:
    """Canale log e persona avvisati; → la conferma per l'admin."""
    import persone
    import schedine as SC
    chi = persone.nome(riga["uid"], riga["team_id"])
    rimborso = SC._fs(riga["puntata"] if tipo == "schedina" else riga["costo"])
    chi_admin = persone.nome(admin_uid, (config.squadra_del_gm(admin_uid) or {}).get("id"))
    try:
        if config.canale_log():
            await bot.send_message(chat_id=config.canale_log(), parse_mode="HTML",
                                   text=f"🛂 <b>{e(chi_admin)}</b> ha annullato la {tipo} #{ident} di <b>{e(chi)}</b> (rimborsati {rimborso})")
        await bot.send_message(chat_id=int(riga["uid"]),
                               text=f"🛂 Un admin ({chi_admin}) ha annullato la tua {tipo} #{ident}: rimborsati {rimborso} fantasoldi.")
    except Exception as err:
        logger.info("Annullo admin, avvisi: %s", err)
    return f"✅ {tipo.capitalize()} #{ident} di {chi} annullata, rimborsati {rimborso}."


# ── fantasoldi dal Dev (v8.28.0) ────────────────────────────────────────────────

USO_FANTASOLDI = ("Uso: /dev_fantasoldi SQUADRA [NOME] IMPORTO [motivo] o /dev_fantasoldi tutti IMPORTO [motivo] "
                  "(negativo per togliere). Es.: /dev_fantasoldi Ohio Raptors 100 premio di Natale")


def _importo(x: str) -> float | None:
    try:
        v = round(float(x.replace(",", ".")), 2)
    except ValueError:
        return None
    return v if v and abs(v) <= 100000 else None


def leggi_fantasoldi(args: list[str]) -> tuple[list[dict] | None, float, str, str]:
    """→ (persone, importo, motivo, errore): «tutti IMPORTO [motivo]» o «SQUADRA [NOME] IMPORTO [motivo]» (l'importo è
    il primo numero dopo il nome)."""
    import persone
    k = next((i for i, x in enumerate(args) if i > 0 and _importo(x) is not None), None)
    if k is None:
        return None, 0, "", USO_FANTASOLDI
    chi, v, motivo = " ".join(args[:k]).strip(), _importo(args[k]), " ".join(args[k + 1:]).strip()
    if chi.lower() == "tutti":
        pp = [{"uid": int(u), "team_id": t.get("id"), "nome": persone.nome(int(u), t.get("id"))}
              for t in config.squadre_e_ospiti() for u in t.get("gm_ids", [])]
        return pp, v, motivo, ""
    c, err = una_persona(chi)
    return ([c] if c else None), v, motivo, err


def dai_fantasoldi(pp: list[dict], v: float, motivo: str) -> None:
    import schedine as SC
    for c in pp:
        SC._movimento(c["uid"], "ricarica", v, nota=("dal Dev" + (f": {motivo}" if motivo else ""))[:200])


async def cmd_fantasoldi(update, context):
    if update.effective_chat.type != "private" or not config.is_dev(update.effective_user.id):
        return
    import schedine as SC
    pp, v, motivo, err = leggi_fantasoldi(list(context.args or []))
    if not pp:
        await update.effective_message.reply_text(err)
        return
    dai_fantasoldi(pp, v, motivo)
    verbo = "dato" if v > 0 else "tolto"
    quanto = SC._fs(abs(v))
    perche = f" ({motivo})" if motivo else ""
    if len(pp) == 1:
        c = pp[0]
        nuovo = SC._fs(SC.saldo(c["uid"]))
        await update.effective_message.reply_text(f"💰 Fatto: {verbo} {quanto} fantasoldi a {c['nome']}{perche}. Saldo {nuovo}.")
        log = f"💰 <b>Dev</b> ha {verbo} {quanto} fantasoldi a <b>{e(c['nome'])}</b>{e(perche)}: saldo {nuovo}"
    else:
        await update.effective_message.reply_text(f"💰 Fatto: {verbo} {quanto} fantasoldi a tutti ({len(pp)} persone){perche}.")
        log = f"💰 <b>Dev</b> ha {verbo} {quanto} fantasoldi a tutti ({len(pp)} persone){e(perche)}"
    try:
        if config.canale_log():
            await context.bot.send_message(chat_id=config.canale_log(), parse_mode="HTML", text=log)
    except Exception as err:
        logger.info("Fantasoldi dal Dev, canale log: %s", err)
    for c in pp:                                    # chi non ha mai avviato il bot non lo riceve: il saldo c'è comunque
        try:
            await context.bot.send_message(chat_id=c["uid"], text=(
                f"💰 Il Dev ti ha {verbo} {quanto} fantasoldi{perche}. Saldo: {SC._fs(SC.saldo(c['uid']))}."))
        except Exception as err:
            logger.info("Fantasoldi dal Dev, avviso a %s: %s", c["uid"], err)


def get_handlers() -> list:
    from telegram.ext import CallbackQueryHandler, CommandHandler
    return [CommandHandler("admin_giocate", cmd_giocate), CommandHandler("admin_gioca_per", cmd_gioca_per),
            CommandHandler("admin_annulla", cmd_annulla), CallbackQueryHandler(cb_admin, pattern=r"^ag:"),
            CommandHandler("dev_fantasoldi", cmd_fantasoldi)]
