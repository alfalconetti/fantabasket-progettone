"""
Bot «Quasi Fanta» (v9.4.12, Luca 23/12: «quel bot solo per me diventa un modo di fare piccola manutenzione, come anche
monitorare accessi»): il bot da cui si apre la mini app è anche il bot di manutenzione del Dev. Risponde solo al Dev
(dev_id di globals.json); agli altri, solo il bottone della mini app.

  /reboot        riavvia la mini app: una richiesta in miniapp_manutenzione, la mini app la vede al battito (10 s),
                 si chiude da sola e Docker la riaccende; il bot dice quando è ripartita (o che non riparte)
  /stato         viva o no, da quando, l'ultimo battito, chi è dentro, coda e accessi dell'ultima ora, bloccati
  /accessi [N]   gli accessi delle ultime 24 ore e degli ultimi N giorni (7): aperture, persone, rifiuti, indirizzi
  /dentro        chi ha usato la mini app negli ultimi 10 minuti
  /blocca IP [nota] · /sblocca IP · /bloccati   gli indirizzi che la mini app rifiuta (esito «bloccato»)

Ogni 10 minuti: gli avvisi degli accessi (troppi rifiuti in un'ora) e alle 9 il riassunto di ieri, prima nel bot
principale (shared/ponte_dashboard.controlla_accessi, le stesse funzioni); se la mini app smette di battere per 3
minuti lo dice, e quando riparte. Niente rete con la mini app: tutto passa dal database (utente quasifanta,
fantabasket-quasifanta/setup_db.sql). Il bot non comanda Docker: per farlo servirebbe il socket, cioè root sul server.
"""
import asyncio
import html
import ipaddress
import json
import logging
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from telegram import BotCommand, BotCommandScopeChat, BotCommandScopeDefault, Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from shared import ponte_dashboard as PD

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("quasifanta")
ROMA = ZoneInfo("Europe/Rome")
FERMA_DOPO = 180                 # secondi senza battito: la mini app è ferma
ATTESA_REBOOT = 90               # secondi entro cui deve ripartire
ESITI = {"ok": "entrati", "firma": "senza firma di Telegram", "fuori": "fuori dalla lega", "limite": "oltre i limiti",
         "bloccato": "bloccati", "tester": "non tester (mini app in prova)"}
_c = {"conn": None}
_ferma = {"avvisata": False}


def e(x) -> str:
    return html.escape(str(x), quote=False)


def versione() -> str:
    try:
        import re
        return re.findall(r"^## (v\d+)", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "CHANGELOG.md"),
                                               encoding="utf-8").read(), re.M)[-1]
    except Exception:
        return "?"


def dev_id() -> int | None:
    try:
        d = json.load(open(os.environ.get("GLOBALS_PATH", "/config/globals.json"), encoding="utf-8")).get("dev_id")
        return int(d) if d else None
    except Exception:
        return None


def conn():
    if _c["conn"] is None or _c["conn"].closed:
        _c["conn"] = PD._connetti()
    return _c["conn"]


def q(sql: str, params=None, one=False):
    try:
        with conn().cursor() as cur:
            cur.execute(sql, params)
            if cur.description is None:
                return None
            cols = [d[0] for d in cur.description]
            righe = [dict(zip(cols, r)) for r in cur.fetchall()]
            return (righe[0] if righe else None) if one else righe
    except Exception:
        try:
            _c["conn"].close()
        except Exception:
            pass
        _c["conn"] = None
        raise


def ora(t) -> str:
    return t.astimezone(ROMA).strftime("%d/%m %H:%M:%S") if t else "—"


def fa(t) -> str:
    if not t:
        return "mai"
    s = int((datetime.now(timezone.utc) - t).total_seconds())
    return f"{s} s fa" if s < 120 else f"{s // 60} min fa" if s < 7200 else f"{s // 3600} ore fa"


def stato_mini() -> dict:
    return q("SELECT avviata, visto, dentro FROM miniapp_stato WHERE id = 1", one=True) or {}


def viva(s: dict) -> bool:
    return bool(s.get("visto")) and (datetime.now(timezone.utc) - s["visto"]).total_seconds() < FERMA_DOPO


def solo_dev(f):
    async def g(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not update.effective_user or update.effective_user.id != dev_id():
            if update.effective_chat and update.effective_chat.type == "private":
                await update.effective_message.reply_text("📱 Apri Quasi Fanta col bottone qui sotto, accanto al campo del messaggio.")
            return
        try:
            await f(update, context)
        except Exception as err:
            logger.exception("Comando %s", f.__name__)
            await update.effective_message.reply_text(f"❌ {e(err)}", parse_mode="HTML")
    g.__name__ = f.__name__
    return g


# ── comandi ──────────────────────────────────────────────────────────────────────────────────────────────────────
AIUTO = ("🛠 <b>Quasi Fanta · manutenzione</b>\n"
         "/stato — viva o no, chi è dentro, coda e accessi dell'ultima ora\n"
         "/reboot — riavvia la mini app\n"
         "/accessi [giorni] — accessi di 24 ore e dei giorni (7)\n"
         "/dentro — chi l'ha usata negli ultimi 10 minuti\n"
         "/blocca IP [nota] · /sblocca IP · /bloccati — indirizzi rifiutati\n"
         "/tester — chi può usare la mini app (solo tester o tutti)\n"
         "/tempi [ore] — quanto aspettano e quanto durano le richieste nella coda, per bot\n\n"
         "<i>Gli avvisi degli accessi strani e il riassunto delle 9 arrivano qui da soli; anche se la mini app si ferma.</i>")


@solo_dev
async def cmd_start(update, context):
    await update.effective_message.reply_text(AIUTO, parse_mode="HTML")


@solo_dev
async def cmd_stato(update, context):
    s = await asyncio.to_thread(stato_mini)
    c = await asyncio.to_thread(q, """SELECT COUNT(*) FILTER (WHERE stato IN ('attesa', 'in_corso')) AS in_coda,
                                             COUNT(*) FILTER (WHERE stato = 'errore') AS errori, COUNT(*) AS tutte
                                      FROM dashboard_coda WHERE origine = 'miniapp' AND creata > NOW() - INTERVAL '1 hour'""", None, True)
    a = await asyncio.to_thread(q, """SELECT esito, COUNT(*) AS n, COUNT(DISTINCT uid) AS u, COUNT(DISTINCT ip) AS ip
                                      FROM miniapp_accessi WHERE quando > NOW() - INTERVAL '1 hour' GROUP BY esito""")
    b = await asyncio.to_thread(q, "SELECT COUNT(*) AS n FROM miniapp_bloccati", None, True)
    v = await asyncio.to_thread(q, "SELECT versione FROM dashboard_bot WHERE bot = 'main'", None, True)
    righe = [("🟢 <b>Mini app viva</b>" if viva(s) else "🔴 <b>Mini app ferma</b> (nessun battito da " + fa(s.get("visto")) + ")"),
             f"Avviata {ora(s.get('avviata'))} · ultimo battito {fa(s.get('visto'))}" + (f" · progettone {e(v['versione'])}" if v and v.get("versione") else ""),
             f"👥 Dentro adesso: {len(s.get('dentro') or [])}",
             f"📨 Ultima ora: {c['tutte']} richieste, {c['in_coda']} in coda, {c['errori']} errori",
             # v2 (Luca 23/12): quanti e da quanti utenti diversi (i rifiutati: da quanti indirizzi)
             "🚪 Accessi ultima ora: " + (", ".join(f"{r['n']} {ESITI.get(r['esito'], r['esito'])} (da {r['u']} {'persona' if r['u'] == 1 else 'persone'})"
                                                     if r["esito"] == "ok" else f"{r['n']} {ESITI.get(r['esito'], r['esito'])} (da {r['ip']} {'indirizzo' if r['ip'] == 1 else 'indirizzi'})"
                                                     for r in a) or "nessuno"),
             f"⛔ Indirizzi bloccati: {b['n']}"]
    await update.effective_message.reply_text("\n".join(righe), parse_mode="HTML")


# v4 (review del 24/12): quanto aspettano le richieste della mini app e della dashboard prima che il bot le prenda
# (i bot fanno un aggiornamento alla volta) e quanto dura eseguirle; se le attese sono lunghe si passa agli
# aggiornamenti in parallelo (MIGRATION, «Da fare»)
@solo_dev
async def cmd_tempi(update, context):
    ore = int(context.args[0]) if context.args and context.args[0].isdigit() else 24
    ore = max(1, min(ore, 24 * 30))
    righe = await asyncio.to_thread(q, """SELECT bot, COUNT(*) AS n,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM iniziata - creata)) AS attesa,
            percentile_cont(0.95) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM iniziata - creata)) AS attesa95,
            MAX(EXTRACT(EPOCH FROM iniziata - creata)) AS attesa_max,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM finita - iniziata)) AS durata,
            MAX(EXTRACT(EPOCH FROM finita - iniziata)) AS durata_max
        FROM dashboard_coda WHERE creata > NOW() - make_interval(hours => %s) AND iniziata IS NOT NULL AND finita IS NOT NULL
        GROUP BY bot ORDER BY bot""", (ore,))
    if not righe:
        await update.effective_message.reply_text(f"Nessuna richiesta nelle ultime {ore} ore.")
        return
    sec = lambda x: "—" if x is None else (f"{x:.1f} s" if x < 60 else f"{x / 60:.1f} min").replace(".", ",")
    testo = [f"⏱ <b>Tempi della coda</b> · ultime {ore} ore", "<i>attesa: dal tocco a quando il bot la prende; durata: esecuzione</i>", ""]
    for r in righe:
        testo.append(f"<b>{e(r['bot'])}</b> · {r['n']} richieste\n  attesa {sec(r['attesa'])} (95%: {sec(r['attesa95'])}, peggiore {sec(r['attesa_max'])})"
                     f"\n  durata {sec(r['durata'])} (peggiore {sec(r['durata_max'])})")
    await update.effective_message.reply_text("\n".join(testo), parse_mode="HTML")


@solo_dev
async def cmd_reboot(update, context):
    r = await asyncio.to_thread(q, "INSERT INTO miniapp_manutenzione (tipo, da) VALUES ('reboot', %s) RETURNING id, chiesta",
                                (update.effective_user.full_name,), True)
    m = await update.effective_message.reply_text("🔄 Riavvio chiesto: la mini app lo vede entro 10 secondi…")
    context.job_queue.run_repeating(_segui_reboot, interval=5, first=5,
                                    data={"id": r["id"], "chiesta": r["chiesta"], "chat": m.chat_id, "msg": m.message_id, "giri": 0})


async def _segui_reboot(context: ContextTypes.DEFAULT_TYPE):
    d = context.job.data
    d["giri"] += 1
    try:
        m = await asyncio.to_thread(q, "SELECT fatta FROM miniapp_manutenzione WHERE id = %s", (d["id"],), True)
        s = await asyncio.to_thread(stato_mini)
    except Exception as err:
        logger.warning("Reboot: %s", err)
        return
    testo = None
    if m and m["fatta"] and s.get("avviata") and s["avviata"] > m["fatta"]:
        testo = f"✅ Mini app ripartita alle {s['avviata'].astimezone(ROMA):%H:%M:%S} ({int((s['avviata'] - d['chiesta']).total_seconds())} s)"
    elif d["giri"] * 5 >= ATTESA_REBOOT:
        testo = ("⚠️ La mini app non ha preso la richiesta: è ferma? /stato" if not (m and m["fatta"])
                 else "⚠️ Si è chiusa ma non è ancora ripartita. Sul server:\n<code>cd ~/bots/fantabasket-progettone && docker compose logs --tail 50 miniapp</code>")
    if testo:
        context.job.schedule_removal()
        try:
            await context.bot.edit_message_text(testo, chat_id=d["chat"], message_id=d["msg"], parse_mode="HTML")
        except Exception:
            await context.bot.send_message(d["chat"], testo, parse_mode="HTML")


@solo_dev
async def cmd_accessi(update, context):
    giorni = int(context.args[0]) if context.args and context.args[0].isdigit() else 7
    giorni = max(1, min(giorni, 90))
    righe = []
    for etichetta, intervallo in (("Ultime 24 ore", "1 day"), (f"Ultimi {giorni} giorni", f"{giorni} days")):
        a = await asyncio.to_thread(q, f"""SELECT esito, COUNT(*) AS n, COUNT(DISTINCT ip) AS ip, COUNT(DISTINCT uid) AS u
                                           FROM miniapp_accessi WHERE quando > NOW() - INTERVAL '{intervallo}' GROUP BY esito""")
        es = {r["esito"]: r for r in a}
        ok_ = es.get("ok", {"n": 0, "u": 0})
        righe.append(f"📱 <b>{etichetta}</b>: {ok_['u']} persone, {ok_['n']} aperture")
        righe += [f"   ⚠️ {ESITI.get(k, k)}: {r['n']} da {r['ip']} indirizzi" for k, r in es.items() if k != "ok"]
    chi = await asyncio.to_thread(q, f"""SELECT nome, COUNT(*) AS n FROM miniapp_accessi WHERE esito = 'ok'
                                         AND quando > NOW() - INTERVAL '{giorni} days' GROUP BY nome ORDER BY 2 DESC LIMIT 25""")
    if chi:
        righe += ["", "👥 " + ", ".join(f"{e(r['nome'] or '?')} ({r['n']})" for r in chi)]
    ip = await asyncio.to_thread(q, f"""SELECT ip, COUNT(*) AS n, MAX(quando) AS ultima, string_agg(DISTINCT esito, ',') AS esiti
                                        FROM miniapp_accessi WHERE esito <> 'ok' AND quando > NOW() - INTERVAL '{giorni} days'
                                        GROUP BY ip ORDER BY 2 DESC LIMIT 8""")
    if ip:
        righe += ["", "🚫 <b>Indirizzi rifiutati</b>"] + [f"<code>{e(r['ip'])}</code> {r['n']}× ({e(r['esiti'])}), l'ultima {ora(r['ultima'])}" for r in ip]
        righe.append("<i>/blocca IP per rifiutarlo subito</i>")
    await update.effective_message.reply_text("\n".join(righe), parse_mode="HTML")


@solo_dev
async def cmd_dentro(update, context):
    s = await asyncio.to_thread(stato_mini)
    d = s.get("dentro") or []
    if not viva(s):
        await update.effective_message.reply_text("🔴 La mini app è ferma: /stato")
        return
    testo = "👥 <b>Negli ultimi 10 minuti</b>\n" + "\n".join(f"• {e(x.get('nome') or x['id'])} — {x['fa'] // 60} min fa" if x["fa"] >= 60 else
                                                           f"• {e(x.get('nome') or x['id'])} — adesso" for x in d) if d else "Nessuno negli ultimi 10 minuti."
    await update.effective_message.reply_text(testo, parse_mode="HTML")


def _ip(t: str) -> str | None:
    try:
        return str(ipaddress.ip_address(t.strip()))
    except ValueError:
        return None


@solo_dev
async def cmd_blocca(update, context):
    ip = _ip(context.args[0]) if context.args else None
    if not ip:
        await update.effective_message.reply_text("Uso: /blocca IP [nota] (es. /blocca 203.0.113.7 tentativi senza firma)")
        return
    nota = " ".join(context.args[1:]) or None
    await asyncio.to_thread(q, """INSERT INTO miniapp_bloccati (ip, nota) VALUES (%s, %s)
                                  ON CONFLICT (ip) DO UPDATE SET nota = EXCLUDED.nota, quando = NOW()""", (ip, nota))
    await update.effective_message.reply_text(f"⛔ <code>{e(ip)}</code> bloccato: la mini app lo rifiuta entro 10 secondi. /sblocca {e(ip)} per togliere.",
                                              parse_mode="HTML")


@solo_dev
async def cmd_sblocca(update, context):
    ip = _ip(context.args[0]) if context.args else None
    if not ip:
        await update.effective_message.reply_text("Uso: /sblocca IP")
        return
    await asyncio.to_thread(q, "DELETE FROM miniapp_bloccati WHERE ip = %s", (ip,))
    await update.effective_message.reply_text(f"✅ <code>{e(ip)}</code> sbloccato.", parse_mode="HTML")


@solo_dev
async def cmd_bloccati(update, context):
    r = await asyncio.to_thread(q, "SELECT ip, quando, nota FROM miniapp_bloccati ORDER BY quando DESC")
    testo = "⛔ <b>Indirizzi bloccati</b>\n" + "\n".join(f"<code>{e(x['ip'])}</code> dal {ora(x['quando'])}" + (f" — {e(x['nota'])}" if x["nota"] else "")
                                                      for x in r) if r else "Nessun indirizzo bloccato."
    await update.effective_message.reply_text(testo, parse_mode="HTML")


# ── tester (v3, Luca 24/12: «al momento non voglio che la usino tutti ma solo dei tester che dico io») ────────────────
def persone() -> list[dict]:
    r = q("SELECT persone FROM dashboard_bot WHERE bot = 'main'", None, True)
    return (r or {}).get("persone") or []


def trova_persona(t: str) -> tuple[dict | None, list[dict]]:
    """Per id o per nome (anche un pezzo): (la persona, gli altri candidati se il nome non basta)."""
    t = t.strip()
    pp = persone()
    if t.isdigit():
        p = next((x for x in pp if int(x["id"]) == int(t)), None)
        return (p or {"id": int(t), "nome": None}), []
    n = t.lower()
    esatti = [x for x in pp if (x.get("nome") or "").lower() == n or (x.get("squadra") or "").lower() == n]
    trovati = esatti or [x for x in pp if n in (x.get("nome") or "").lower() or n in (x.get("squadra") or "").lower()]
    return (trovati[0], []) if len(trovati) == 1 else (None, trovati)


def chi(p: dict) -> str:
    return f"{e(p.get('nome') or p['id'])}" + (f" ({e(p['squadra'])})" if p.get("squadra") else "") + f" · <code>{p['id']}</code>"


@solo_dev
async def cmd_tester(update, context):
    solo = await asyncio.to_thread(q, "SELECT valore FROM miniapp_regole WHERE chiave = 'solo_tester'", None, True)
    t = await asyncio.to_thread(q, "SELECT uid, nome, quando FROM miniapp_tester ORDER BY quando")
    on = bool(solo and solo["valore"] == "1")
    righe = [("🧪 <b>Mini app solo per i tester</b> (e per te)" if on else "🌍 <b>Mini app aperta a tutta la lega</b>"),
             f"Tester: {len(t)}"] + [f"• {e(x['nome'] or x['uid'])} · <code>{x['uid']}</code>" for x in t]
    righe += ["", "/tester_aggiungi NOME o ID · /tester_togli NOME o ID", "/tester_tutti apre a tutti · /tester_solo torna solo ai tester"]
    await update.effective_message.reply_text("\n".join(righe), parse_mode="HTML")


@solo_dev
async def cmd_tester_aggiungi(update, context):
    t = " ".join(context.args or [])
    if not t:
        await update.effective_message.reply_text("Uso: /tester_aggiungi NOME, SQUADRA o ID (es. /tester_aggiungi Marco)")
        return
    p, altri = await asyncio.to_thread(trova_persona, t)
    if not p:
        await update.effective_message.reply_text(("Più persone: " + ", ".join(chi(x) for x in altri[:10]) + ". Scrivi l'id.") if altri
                                                  else f"Nessuno nella lega si chiama «{e(t)}». Con l'id di Telegram va anche se non è nella lega (non entrerà comunque).",
                                                  parse_mode="HTML")
        return
    await asyncio.to_thread(q, """INSERT INTO miniapp_tester (uid, nome) VALUES (%s, %s)
                                  ON CONFLICT (uid) DO UPDATE SET nome = EXCLUDED.nome""", (int(p["id"]), p.get("nome")))
    await update.effective_message.reply_text(f"🧪 Tester: {chi(p)}. Entra entro 10 secondi (se la mini app è «solo tester»). /tester", parse_mode="HTML")


@solo_dev
async def cmd_tester_togli(update, context):
    t = " ".join(context.args or [])
    if not t:
        await update.effective_message.reply_text("Uso: /tester_togli NOME o ID")
        return
    if t.strip().isdigit():
        uid = int(t)
    else:
        r = await asyncio.to_thread(q, "SELECT uid FROM miniapp_tester WHERE LOWER(nome) LIKE %s", (f"%{t.strip().lower()}%",))
        if len(r) != 1:
            await update.effective_message.reply_text("Nessun tester con quel nome: /tester" if not r else "Più tester con quel nome: scrivi l'id (/tester).")
            return
        uid = r[0]["uid"]
    await asyncio.to_thread(q, "DELETE FROM miniapp_tester WHERE uid = %s", (uid,))
    await update.effective_message.reply_text(f"✅ Tolto <code>{uid}</code> dai tester. /tester", parse_mode="HTML")


async def _modo(update, valore: str, testo: str):
    await asyncio.to_thread(q, """INSERT INTO miniapp_regole (chiave, valore) VALUES ('solo_tester', %s)
                                  ON CONFLICT (chiave) DO UPDATE SET valore = EXCLUDED.valore""", (valore,))
    await update.effective_message.reply_text(testo)


@solo_dev
async def cmd_tester_tutti(update, context):
    await _modo(update, "0", "🌍 Mini app aperta a tutta la lega (entro 10 secondi). /tester_solo per tornare ai tester.")


@solo_dev
async def cmd_tester_solo(update, context):
    await _modo(update, "1", "🧪 Mini app solo per i tester e per te (entro 10 secondi). /tester per l'elenco.")


@solo_dev
async def cmd_altro(update, context):
    await update.effective_message.reply_text(AIUTO, parse_mode="HTML")


# ── lavori ───────────────────────────────────────────────────────────────────────────────────────────────────────
async def job_accessi(context: ContextTypes.DEFAULT_TYPE):
    """Gli avvisi e il riassunto degli accessi (le funzioni di prima del bot principale)."""
    try:
        await PD.controlla_accessi(context.application, conn(), dev_id)
    except Exception as err:
        logger.info("Accessi: %s", err)
        _c["conn"] = None


async def job_battito(context: ContextTypes.DEFAULT_TYPE):
    """Se la mini app non batte da 3 minuti lo dice al Dev, una volta; e quando riparte."""
    d = dev_id()
    if not d:
        return
    try:
        s = await asyncio.to_thread(stato_mini)
    except Exception as err:
        logger.info("Battito: %s", err)
        return
    if not s.get("visto"):
        return
    if not viva(s) and not _ferma["avvisata"]:
        _ferma["avvisata"] = True
        await context.bot.send_message(d, f"🔴 <b>La mini app non batte</b> da {fa(s['visto'])}. /stato · sul server:\n"
                                          "<code>cd ~/bots/fantabasket-progettone && docker compose ps miniapp</code>", parse_mode="HTML")
    elif viva(s) and _ferma["avvisata"]:
        _ferma["avvisata"] = False
        await context.bot.send_message(d, f"🟢 La mini app è di nuovo viva (avviata {ora(s.get('avviata'))}).")


async def all_avvio(app: Application):
    await app.bot.set_my_commands([], scope=BotCommandScopeDefault())       # agli altri nessun comando, solo il bottone
    d = dev_id()
    if d:
        try:
            await app.bot.set_my_commands([BotCommand("stato", "Viva o no, chi è dentro, coda, accessi"), BotCommand("reboot", "Riavvia la mini app"),
                                           BotCommand("accessi", "Accessi di 24 ore e dei giorni [N]"), BotCommand("dentro", "Chi l'ha usata negli ultimi 10 minuti"),
                                           BotCommand("blocca", "Blocca un indirizzo [IP nota]"), BotCommand("sblocca", "Sblocca un indirizzo [IP]"),
                                           BotCommand("bloccati", "Gli indirizzi bloccati"), BotCommand("tester", "Chi può usare la mini app"),
                                           BotCommand("tester_aggiungi", "Nuovo tester [NOME o ID]"), BotCommand("tester_togli", "Togli un tester [NOME o ID]"),
                                           BotCommand("tester_tutti", "Mini app aperta a tutti"), BotCommand("tester_solo", "Mini app solo per i tester"),
                                           BotCommand("tempi", "Attese e durate della coda [ORE]")],
                                          scope=BotCommandScopeChat(d))
        except Exception as err:
            logger.warning("Comandi del Dev: %s (ha premuto Avvia col bot?)", err)
    logger.info("Quasi Fanta %s avviato", versione())


def main():
    token = open(os.environ.get("BOT_TOKEN_FILE", "/run/secrets/bot_token_miniapp"), encoding="utf-8").read().strip()
    app = Application.builder().token(token).post_init(all_avvio).build()
    for nome, f in (("start", cmd_start), ("stato", cmd_stato), ("reboot", cmd_reboot), ("accessi", cmd_accessi), ("dentro", cmd_dentro),
                    ("blocca", cmd_blocca), ("sblocca", cmd_sblocca), ("bloccati", cmd_bloccati), ("aiuto", cmd_altro), ("help", cmd_altro),
                    ("tester", cmd_tester), ("tester_aggiungi", cmd_tester_aggiungi), ("tester_togli", cmd_tester_togli),
                    ("tester_tutti", cmd_tester_tutti), ("tester_solo", cmd_tester_solo), ("tempi", cmd_tempi)):
        app.add_handler(CommandHandler(nome, f))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE, cmd_altro))
    app.job_queue.run_repeating(job_accessi, interval=600, first=60)
    app.job_queue.run_repeating(job_battito, interval=60, first=90)
    app.run_polling(allowed_updates=["message"], drop_pending_updates=True)


if __name__ == "__main__":
    main()
