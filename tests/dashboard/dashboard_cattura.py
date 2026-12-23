import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.0.0: la dashboard esegue i comandi come da Telegram (shared/cattura_telegram.py, shared/ponte_dashboard.py).

Con un'Application vera di python-telegram-bot e la rete finta (HTTPXRequest.do_request): un comando, un bottone e un
testo arrivano agli handler come da Telegram; le risposte nella chat di chi agisce (testo, HTML, tastiera, foto, PDF,
modifiche, avvisi dei bottoni, cancellazioni) tornano come uscite e non partono; i messaggi ad altre chat partono
davvero; fuori dalla cattura tutto parte come sempre; un errore dell'handler finisce nell'uscita. Poi la coda in
PostgreSQL: presa una volta sola, scadenza, chiusura, richieste rimaste a metà, elenco dei comandi, pulizia."""
import asyncio, io, json, os, sys, time
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)

import psycopg2
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, User
from telegram.ext import CallbackQueryHandler, CommandHandler, MessageHandler, filters
from telegram.request import HTTPXRequest

from shared import rete_telegram, ponte_dashboard as P
from shared.cattura_telegram import Cattura, RichiestaCatturabile

partite = []                                   # le chiamate che sono arrivate «a Telegram»


async def finta_do_request(self, url, method, request_data=None, *a, **k):
    metodo = url.rsplit("/", 1)[-1]
    par = request_data.parameters if request_data else {}
    partite.append((metodo, par.get("chat_id"), par.get("text")))
    if metodo.startswith("send"):
        r = {"message_id": 99, "date": int(time.time()), "chat": {"id": int(par.get("chat_id") or 0), "type": "group"}}
    else:
        r = True
    return 200, json.dumps({"ok": True, "result": r}).encode()


mock.patch.object(HTTPXRequest, "do_request", finta_do_request).start()

app = rete_telegram.costruttore("123:ABC").build()
ok(isinstance(app.bot.request, RichiestaCatturabile) if hasattr(app.bot, "request") else isinstance(app.bot._request[1], RichiestaCatturabile),
   "i bot usano la richiesta catturabile (rete_telegram.richiesta)")
BOT_USER = User(id=123, is_bot=True, first_name="Prova", username="prova_bot")


async def finto_get_me(self, *a, **k):
    self._bot_user = BOT_USER
    return BOT_USER


mock.patch.object(type(app.bot), "get_me", finto_get_me).start()
GRUPPO = -1001
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000")


async def cmd_ciao(update, context):
    u = update.effective_user
    await update.message.reply_text(f"<b>Ciao</b> {u.first_name} ({u.id}) {' '.join(context.args)}", parse_mode="HTML",
                                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Avanti", callback_data="avanti:1"),
                                                                        InlineKeyboardButton("Sito", url="https://example.org")]]))
    await context.bot.send_message(chat_id=GRUPPO, text=f"{u.first_name} ha detto ciao")    # va davvero nel gruppo


async def cb_avanti(update, context):
    q = update.callback_query
    await q.answer("Fatto!", show_alert=True)
    await q.edit_message_text(f"Premuto {q.data} da {q.from_user.id}")
    await context.bot.send_photo(chat_id=update.effective_chat.id, photo=io.BytesIO(PNG), caption="la foto")
    await context.bot.send_document(chat_id=update.effective_chat.id, document=io.BytesIO(b"%PDF-1.4 prova"), filename="roster.pdf")
    await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=777)


async def testo(update, context):
    await update.message.reply_text(f"hai scritto: {update.message.text}")


async def cmd_rotto(update, context):
    await update.message.reply_text("prima dell'errore")
    raise ValueError("rotto apposta")


app.add_handler(CommandHandler("ciao", cmd_ciao))
app.add_handler(CommandHandler("rotto", cmd_rotto))
app.add_handler(CallbackQueryHandler(cb_avanti, pattern=r"^avanti:"))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, testo))


async def errori(update, context):
    pass                                      # l'error handler del bot (qui muto)


app.add_error_handler(errori)
app.add_error_handler(P._errore_in_cattura)
LUCA = {"id": 900, "nome": "Luca"}


async def prove():
    await app.initialize()                     # come prima di run_polling (get_me finto)
    r = await P.esegui(app, {"utente": LUCA, "tipo": "comando", "testo": "/ciao a b"})
    u = r["uscite"]
    ok(r["errore"] is None and len(u) == 1 and u[0]["tipo"] == "messaggio" and u[0]["html"]
       and u[0]["testo"] == "<b>Ciao</b> Luca (900) a b", f"comando: la risposta torna come uscita, con chi agisce e gli argomenti {u}")
    ok(u[0]["tastiera"] == [[{"testo": "Avanti", "data": "avanti:1"}, {"testo": "Sito", "url": "https://example.org"}]],
       "la tastiera: bottoni con callback_data e link")
    ok(partite == [("sendMessage", GRUPPO, "Luca ha detto ciao")], f"il messaggio al gruppo parte davvero, la risposta in privato no {partite}")

    partite.clear()
    m = u[0]
    r = await P.esegui(app, {"utente": LUCA, "tipo": "bottone", "data": "avanti:1",
                             "messaggio": {"id": m["id"], "testo": m["testo"], "tastiera": m["tastiera"]}})
    u = r["uscite"]
    tipi = [x["tipo"] for x in u]
    ok(tipi == ["avviso", "modifica", "foto", "documento", "cancella"], f"bottone: avviso, modifica, foto, documento, cancellazione {tipi}")
    ok(u[0] == {"tipo": "avviso", "testo": "Fatto!", "alert": True}, "l'avviso del bottone (answerCallbackQuery)")
    ok(u[1]["id"] == m["id"] and u[1]["testo"] == "Premuto avanti:1 da 900", "la modifica è del messaggio col bottone")
    import base64
    ok(base64.b64decode(u[2]["dati"]) == PNG and u[2]["testo"] == "la foto" and u[2]["mime"], "la foto: contenuto e didascalia")
    ok(base64.b64decode(u[3]["dati"]).startswith(b"%PDF") and u[3]["nome"] == "roster.pdf", "il PDF col suo nome")
    ok(u[4] == {"tipo": "cancella", "id": 777}, "la cancellazione")
    ok(partite == [], f"niente di tutto questo è partito {partite}")

    r = await P.esegui(app, {"utente": {"id": 104, "nome": "Luca per GD"}, "tipo": "testo", "testo": "ciao bot"})
    ok([x["testo"] for x in r["uscite"]] == ["hai scritto: ciao bot"], "un testo libero (risposta a una domanda del bot)")

    r = await P.esegui(app, {"utente": {"id": 104, "nome": "Luca per GD"}, "tipo": "comando", "testo": "ciao"})
    ok(r["uscite"][0]["testo"].startswith("<b>Ciao</b> Luca per GD (104)"), "impersonando: id e nome di chi è impersonato («Luca per …»)")
    ok(partite[-1] == ("sendMessage", GRUPPO, "Luca per GD ha detto ciao"), "e nel gruppo compare «Luca per GD»")

    r = await P.esegui(app, {"utente": LUCA, "tipo": "comando", "testo": "/rotto"})
    ok(r["errore"] == "ValueError: rotto apposta" and r["uscite"][0]["testo"] == "prima dell'errore",
       f"un errore dell'handler: le uscite fino a lì e l'errore {r['errore']}")

    partite.clear()
    await app.bot.send_message(chat_id=900, text="fuori dalla dashboard")
    ok(partite == [("sendMessage", 900, "fuori dalla dashboard")], "fuori dalla cattura, anche alla chat di Luca, parte tutto come sempre")

    # la cattura vale solo nel suo task: un messaggio di un job che gira intanto parte davvero
    partite.clear()
    async def job():
        await asyncio.sleep(0.05)
        await app.bot.send_message(chat_id=900, text="dal job")
    async def cmd_lento(update, context):
        await asyncio.sleep(0.2)
        await update.message.reply_text("lento")
    app.add_handler(CommandHandler("lento", cmd_lento))
    t = asyncio.get_running_loop().create_task(job())         # creato fuori dalla cattura
    r = await P.esegui(app, {"utente": LUCA, "tipo": "comando", "testo": "/lento"})
    await t
    ok([x["testo"] for x in r["uscite"]] == ["lento"] and partite == [("sendMessage", 900, "dal job")],
       f"un job che scrive a Luca mentre la dashboard esegue: parte davvero, non finisce tra le uscite {partite}")

    # v9.3.2: le conversazioni della coda e di Telegram non si mescolano (stessa persona, chat diverse)
    from telegram import Update
    from telegram.ext import ConversationHandler
    from shared.cattura_telegram import chat_coda, uid_reale
    ASPETTA = 1
    async def conv_inizio(update, context):
        await update.message.reply_text("dimmi il testo")
        return ASPETTA
    async def conv_passo(update, context):
        await update.message.reply_text(f"passo 2: {update.message.text}")
        return ConversationHandler.END
    app.add_handler(ConversationHandler(entry_points=[CommandHandler("conv", conv_inizio)],
                                        states={ASPETTA: [MessageHandler(filters.TEXT & ~filters.COMMAND, conv_passo)]},
                                        fallbacks=[]), group=-1)
    r = await P.esegui(app, {"utente": LUCA, "tipo": "comando", "testo": "/conv"})
    ok([x["testo"] for x in r["uscite"]] == ["dimmi il testo"], "una conversazione iniziata dalla coda")
    partite.clear()
    vero = Update.de_json({"update_id": 5000, "message": {"message_id": 5000, "date": int(time.time()),
                           "chat": {"id": 900, "type": "private", "first_name": "Luca"},
                           "from": {"id": 900, "is_bot": False, "first_name": "Luca"}, "text": "messaggio su Telegram"}}, app.bot)
    await app.process_update(vero)
    ok(partite == [("sendMessage", 900, "hai scritto: messaggio su Telegram")],
       f"intanto un messaggio su Telegram non entra nella conversazione della coda {partite}")
    r = await P.esegui(app, {"utente": LUCA, "tipo": "testo", "testo": "dalla dashboard"})
    ok(r["uscite"][0]["testo"] == "passo 2: dalla dashboard", f"e la coda la finisce col suo testo {r['uscite'][:1]}")   # (il gruppo 0 della prova risponde anche lui)
    ok(chat_coda(900) == 2 ** 52 + 900 and uid_reale(chat_coda(900)) == 900 and uid_reale(-100123) == -100123,
       "la chat della coda: 2^52 + id, fuori dagli id di Telegram")
    partite.clear()
    await app.bot.send_message(chat_id=chat_coda(900), text="promemoria programmato dalla coda")
    ok(partite == [("sendMessage", 900, "promemoria programmato dalla coda")],
       f"fuori dalla cattura, verso la chat della coda: arriva alla chat vera {partite}")

    # v9.4.0: sul canale log del bot quello che cambia qualcosa (registro a nome di chi agisce, o elenco del ponte)
    P._canali["prova"] = lambda: -100777
    P._scrive["prova"] = {"comandi": {"cambia"}, "bottoni": ("ok:",)}
    LUCA_M = {**LUCA, "nome": "Luca"}
    riga = {"chi_id": LUCA["id"], "veste": "gm", "azione": "quintetto cambiato", "squadre": ["team01"],
            "oggetto": "quintetto, SG", "prima": "Tre Jones", "dopo": "Stephon Castle"}
    partite.clear()
    await P.scrivi_log(app, "prova", {"tipo": "comando", "testo": "/roster", "utente": LUCA_M, "origine": "miniapp"},
                       {"errore": None}, [])
    ok(partite == [], "una consultazione (niente registro, non in elenco): niente sul canale")
    await P.scrivi_log(app, "prova", {"tipo": "comando", "testo": "/roster", "utente": LUCA_M, "origine": "miniapp"},
                       {"errore": None}, [{**riga, "chi_id": 4242}])
    ok(partite == [], "una riga del registro di un altro (intanto): niente")
    await P.scrivi_log(app, "prova", {"tipo": "bottone", "data": "q:s:team01:SG:213", "utente": LUCA_M, "origine": "miniapp",
                                      "messaggio": {"tastiera": [[{"testo": "Stephon Castle", "data": "q:s:team01:SG:213"}]]}},
                       {"errore": None}, [riga])
    ok(len(partite) == 1 and partite[0][1] == -100777 and "📱 <b>Mini app</b>" in partite[0][2] and "«Stephon Castle»" in partite[0][2]
       and "quintetto cambiato — team01 · quintetto, SG: Tre Jones → Stephon Castle" in partite[0][2],
       f"col registro a nome suo: la riga sul canale del bot, con mini app, bottone e cosa è cambiato {partite[-1:]}")
    partite.clear()
    await P.scrivi_log(app, "prova", {"tipo": "comando", "testo": "/cambia tutto", "utente": LUCA_M, "origine": "dashboard"},
                       {"errore": "ValueError: no"}, [])
    ok(len(partite) == 1 and "🧭 <b>Dashboard</b>" in partite[0][2] and "❌ ValueError: no" in partite[0][2],
       "un comando dell'elenco: riga anche senza registro, con l'errore")
    partite.clear()
    await P.scrivi_log(app, "prova", {"tipo": "bottone", "data": "ok:5", "utente": LUCA_M, "origine": "miniapp"}, {"errore": None}, [])
    ok(len(partite) == 1, "un bottone dell'elenco (prefisso): riga")
    from shared import scrive_dashboard as SD
    ok(set(SD.SCRIVE) == {"main", "louca", "aste", "ipa", "giochi", "klra"}, "l'elenco del ponte ha tutti e sei i bot")


asyncio.run(prove())

# ── la coda in PostgreSQL ────────────────────────────────────────────────────────────────────────────────────────
c = psycopg2.connect(os.environ["PG_URL"]); c.autocommit = True
cur = c.cursor()
cur.execute("DROP TABLE IF EXISTS dashboard_coda, dashboard_bot")
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
ok(True, "coda.sql si rilancia senza errori")
ins = lambda bot="main", testo="/ciao", fa=0: cur.execute(
    "INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, creata) VALUES (%s, 900, %s, 'comando', %s, NOW() - make_interval(secs => %s)) RETURNING id",
    (bot, json.dumps(LUCA), testo, fa)) or cur.fetchone()[0]
a = ins(); b = ins(); vecchia = ins(fa=600); altro = ins(bot="louca")
os.environ["PG_PASSWORD_FILE"] = "/nonesiste"
os.environ["DATABASE_URL"] = os.environ["PG_URL"]
c1, c2 = P._connetti(), P._connetti()
r1 = P.scadi_e_prendi(c1, "main")
r2 = P.scadi_e_prendi(c2, "main")
r3 = P.scadi_e_prendi(c1, "main")
ok(r1["id"] == a and r2["id"] == b and r3 is None, f"ogni richiesta presa una volta sola, in ordine, solo del suo bot ({r1['id']}, {r2 and r2['id']}, {r3})")
cur.execute("SELECT stato, errore FROM dashboard_coda WHERE id = %s", (vecchia,))
st = cur.fetchone()
ok(st[0] == "scaduta" and "in tempo" in st[1], f"una richiesta vecchia di 10 minuti scade, mai eseguita {st}")
cur.execute("SELECT stato FROM dashboard_coda WHERE id = %s", (altro,))
ok(cur.fetchone()[0] == "attesa", "quella di un altro bot resta in attesa")
P.chiudi(c1, a, {"uscite": [{"tipo": "messaggio", "testo": "ok"}], "errore": None})
P.chiudi(c1, b, {"uscite": [], "errore": "ValueError: x"})
cur.execute("SELECT id, stato, uscite, finita IS NOT NULL FROM dashboard_coda WHERE id IN (%s, %s) ORDER BY id", (a, b))
rr = cur.fetchall()
ok(rr[0][1] == "fatta" and rr[0][2] == [{"tipo": "messaggio", "testo": "ok"}] and rr[0][3] and rr[1][1] == "errore",
   f"chiusura: fatta con le uscite, o errore {rr}")
d = ins()
P.scadi_e_prendi(c1, "main")                                   # presa, poi il bot «cade»
P.elenco_comandi = lambda nome: {"ruoli": {"gm": [["roster", "Roster squadra"]]}}
P.all_avvio(c2, "main", "v9.9.9")
cur.execute("SELECT stato, errore FROM dashboard_coda WHERE id = %s", (d,))
st = cur.fetchone()
ok(st[0] == "errore" and "riavviato" in st[1], f"all'avvio, una richiesta rimasta a metà: errore («controlla se è andata») {st}")
cur.execute("SELECT versione, comandi, visto IS NOT NULL FROM dashboard_bot WHERE bot = 'main'")
v = cur.fetchone()
ok(v[0] == "v9.9.9" and v[1]["ruoli"]["gm"] == [["roster", "Roster squadra"]] and v[2], f"all'avvio i comandi del bot in dashboard_bot {v}")

# pulizia: file tolti dopo N giorni (resta il testo), righe cancellate dopo M, tetto in MB
foto = {"tipo": "foto", "id": 1, "testo": "didascalia", "dati": "QUJD" * 1000, "mime": "image/png"}
cur.execute("""INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, stato, uscite, creata) VALUES
               ('main', 900, '{}', 'comando', '/a', 'fatta', %s, NOW() - INTERVAL '8 days'),
               ('main', 900, '{}', 'comando', '/b', 'fatta', %s, NOW() - INTERVAL '2 days'),
               ('main', 900, '{}', 'comando', '/c', 'fatta', %s, NOW() - INTERVAL '91 days') RETURNING id""",
            (json.dumps([foto, {"tipo": "messaggio", "testo": "resta"}]), json.dumps([foto]), json.dumps([foto])))
f8, f2, f91 = [x[0] for x in cur.fetchall()]
r = P.pulisci(c1)
cur.execute("SELECT id, uscite, file_tolti FROM dashboard_coda WHERE id IN (%s, %s, %s) ORDER BY id", (f8, f2, f91))
rr = {x[0]: x for x in cur.fetchall()}
ok(f91 not in rr, "le righe di più di 90 giorni si cancellano")
ok(rr[f8][2] and "dati" not in rr[f8][1][0] and rr[f8][1][0]["rimosso"] and rr[f8][1][0]["testo"] == "didascalia"
   and rr[f8][1][1] == {"tipo": "messaggio", "testo": "resta"}, f"dopo 7 giorni il file si toglie, restano didascalia e testo {r}")
ok(not rr[f2][2] and "dati" in rr[f2][1][0], "quelle di 2 giorni tengono il file")
os.environ["SETTINGS_PATH"] = os.path.join(os.path.dirname(os.environ.get("GLOBALS_PATH", "/tmp/x")), "settings.json")
s = json.load(open(os.environ["SETTINGS_PATH"]))
s["dashboard_mb_massimi"] = 0
json.dump(s, open(os.environ["SETTINGS_PATH"], "w"))
from shared import regole
regole.SETTINGS_PATH = os.environ["SETTINGS_PATH"]; regole._cache["mtime"] = None
P.pulisci(c1)
cur.execute("SELECT file_tolti FROM dashboard_coda WHERE id = %s", (f2,))
ok(cur.fetchone()[0], "oltre il tetto in MB i file si tolgono anche prima dei 7 giorni")
# v9.4.1: un'immagine di una risposta, mandata nella chat vera di chi la chiede (inoltra)
import base64
cur.execute("""INSERT INTO dashboard_coda (bot, da_id, utente, tipo, testo, stato, uscite, origine)
               VALUES ('main', 101, '{"id": 101}', 'comando', '/player x', 'fatta', %s, 'miniapp') RETURNING id""",
            (json.dumps([{"tipo": "messaggio", "testo": "ciao"}, {"tipo": "foto", "dati": base64.b64encode(PNG).decode(), "mime": "image/png",
                          "testo": "<b>la scheda</b>", "html": True}]),))
rid = cur.fetchone()[0]
partite.clear()
r = asyncio.run(P.inoltra(app, c1, {"utente": {"id": 101}, "origine": "miniapp", "messaggio": {"rid": rid, "indice": 1}}))
ok(r["errore"] is None and partite and partite[-1][0] == "sendPhoto" and partite[-1][1] == 101,
   f"inoltra: la foto della sua risposta nella sua chat col bot {r} {partite}")
r = asyncio.run(P.inoltra(app, c1, {"utente": {"id": 102}, "origine": "miniapp", "messaggio": {"rid": rid, "indice": 1}}))
ok(r["errore"] == "risposta non trovata", "la risposta di un altro (dalla mini app): no")
r = asyncio.run(P.inoltra(app, c1, {"utente": {"id": 101}, "origine": "miniapp", "messaggio": {"rid": rid, "indice": 0}}))
ok(r["errore"] and "immagine" in r["errore"], "un'uscita senza file: no")
partite.clear()
r = asyncio.run(P.inoltra(app, c1, {"utente": {"id": 900}, "origine": "dashboard", "messaggio": {"rid": rid, "indice": 1}}))
ok(r["errore"] is None and partite[-1][1] == 900, "dalla dashboard: a Luca, anche se la risposta era di un altro")
cur.execute("DROP TABLE dashboard_coda, dashboard_bot")
