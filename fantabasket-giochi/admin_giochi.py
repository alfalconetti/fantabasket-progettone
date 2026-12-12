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
"""
import html
import io
import logging
from datetime import datetime, timedelta, timezone

import config
import db

logger = logging.getLogger(__name__)
e = lambda x: html.escape(str(x), quote=False)
DURATA = timedelta(minutes=30)


def migra() -> None:
    db.q("""CREATE TABLE IF NOT EXISTS giochi_gioca_per (
            admin_uid  BIGINT PRIMARY KEY,
            uid        BIGINT NOT NULL,
            team_id    TEXT,
            fino       TIMESTAMPTZ NOT NULL)""")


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


def inizia(admin_uid: int, testo: str) -> tuple[bool, str]:
    cc = candidati(testo)
    if not cc:
        return False, f"Nessun GM o ospite trovato per «{testo}»."
    if len(cc) > 1:
        esatti = [c for c in cc if c["nome"].lower() == testo.strip().lower()]
        if len(esatti) == 1:
            cc = esatti
        else:
            return False, "Più persone: scrivi anche il nome. " + ", ".join(c["nome"] for c in cc)
    c = cc[0]
    if c["uid"] == int(admin_uid):
        fine(admin_uid)
        return False, "Sei tu: giochi già per te."
    db.q("""INSERT INTO giochi_gioca_per (admin_uid, uid, team_id, fino) VALUES (%s, %s, %s, %s)
            ON CONFLICT (admin_uid) DO UPDATE SET uid = EXCLUDED.uid, team_id = EXCLUDED.team_id, fino = EXCLUDED.fino""",
         (int(admin_uid), c["uid"], c["team_id"], datetime.now(timezone.utc) + DURATA))
    return True, c["nome"]


def fine(admin_uid: int) -> None:
    db.q("DELETE FROM giochi_gioca_per WHERE admin_uid = %s", (int(admin_uid),))


async def avvisa(bot, admin_uid: int, cosa: str) -> None:
    """Una giocata fatta per qualcuno: sul canale log e alla persona."""
    r = per_chi(admin_uid)
    if not r:
        return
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
    t, md = testo_giocate(s, g, " ".join(a) or None)
    import handlers
    for pezzo in handlers.pezzi(t):
        await update.effective_message.reply_text(pezzo, parse_mode="HTML")
    if md and not a:
        f = io.BytesIO(md.encode())
        f.name = f"giocate_giornata_{g}.md"
        await update.effective_message.reply_document(document=f)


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
    import persone
    import schedine as SC
    chi = persone.nome(riga["uid"], riga["team_id"])
    rimborso = SC._fs(riga["puntata"] if a[0] == "schedina" else riga["costo"])
    await update.effective_message.reply_text(f"✅ {a[0].capitalize()} #{a[1].lstrip('#')} di {chi} annullata, rimborsati {rimborso}.")
    chi_admin = persone.nome(update.effective_user.id, (config.squadra_del_gm(update.effective_user.id) or {}).get("id"))
    try:
        if config.canale_log():
            await context.bot.send_message(chat_id=config.canale_log(), parse_mode="HTML",
                                           text=f"🛂 <b>{e(chi_admin)}</b> ha annullato la {a[0]} #{a[1].lstrip('#')} di <b>{e(chi)}</b> (rimborsati {rimborso})")
        await context.bot.send_message(chat_id=int(riga["uid"]),
                                       text=f"🛂 Un admin ({chi_admin}) ha annullato la tua {a[0]} #{a[1].lstrip('#')}: rimborsati {rimborso} fantasoldi.")
    except Exception as err:
        logger.info("Annullo admin, avvisi: %s", err)


def get_handlers() -> list:
    from telegram.ext import CommandHandler
    return [CommandHandler("admin_giocate", cmd_giocate), CommandHandler("admin_gioca_per", cmd_gioca_per),
            CommandHandler("admin_annulla", cmd_annulla)]
