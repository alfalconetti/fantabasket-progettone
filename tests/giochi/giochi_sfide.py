import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
# v8.1.0 (Luca, 06/12): 1 contro 1 di QF Games (sfide.py e handlers.py), coi tempi accorciati: 3 secondi a round,
# didascalia ogni secondo, 1 secondo per accettare, niente pausa. Giocatori «Gioco *», atleti «gq*», squadra «GQA».
import asyncio, json, types
from datetime import datetime, timedelta, timezone
import config
import db
db.init_db()
from shared import lettura as L
L.usa(lambda sql, params=None, one=False, many=False: db.q(sql, params, one=one, many=many))
from giochi import hol
import sfide
import handlers as H

ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
S = config.stagione()
GM, GM2, GM3, GRUPPO = 101, 102, 103, -500
sfide.SECONDI, sfide.OGNI, sfide.LOBBY, sfide.PAUSA = 3, 1, 1, 0
H.COOLDOWN = 0.2                                  # il ritmo del gruppo, accorciato: gli aggiornamenti aspettano il turno


def pulizia():
    db.q("DELETE FROM giochi_mosse"); db.q("DELETE FROM giochi_sfide"); db.q("DELETE FROM giochi_record WHERE uid IN (101, 102, 103, 900)")
    db.q("DELETE FROM nba_tabellini WHERE atleta LIKE 'gq%%'"); db.q("DELETE FROM nba_partite WHERE espn_id LIKE 'gq%%'")
    db.q("DELETE FROM nba_atleti WHERE atleta LIKE 'gq%%'"); db.q("DELETE FROM giocatori WHERE nome_common LIKE 'Gioco %%'")
    hol.svuota()


pulizia()
ora = datetime.now(timezone.utc)
for i in range(10):
    db.q("""INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato)
            VALUES (%s, %s, 2, %s, %s, 'GQA', 'GQB', 'STATUS_FINAL')""", (f"gq_p{i}", S, (ora - timedelta(days=20 - i)).date(), ora - timedelta(days=20 - i)))
for nome, atl, fp in (("Gioco Uno", "gq1", 40), ("Gioco Due", "gq2", 30), ("Gioco Tre", "gq3", 30)):
    db.q("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s)", (nome, nome, nome.lower(), atl))
    db.q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES (%s, %s, 'GQA')", (atl, nome))
    for i in range(10):
        db.q("""INSERT INTO nba_tabellini (partita, atleta, nome, squadra, giocato, minuti, pts, fp)
                VALUES (%s, %s, %s, 'GQA', TRUE, 30, 10, %s)""", (f"gq_p{i}", atl, nome, fp))
hol.svuota()


class Bot:
    def __init__(s): s.log, s.n = [], 100
    async def send_message(s, chat_id, text, parse_mode=None, reply_markup=None):
        s.n += 1; s.log.append(("msg", chat_id, text, reply_markup)); return types.SimpleNamespace(message_id=s.n)
    async def send_photo(s, chat_id, photo, caption=None, reply_markup=None):
        s.n += 1; s.log.append(("foto", chat_id, caption, reply_markup)); return types.SimpleNamespace(message_id=s.n)
    async def edit_message_media(s, chat_id, message_id, media, reply_markup=None):
        s.log.append(("media", message_id, media.caption, reply_markup))
    async def edit_message_caption(s, chat_id, message_id, caption, reply_markup=None):
        s.log.append(("didascalia", message_id, caption, reply_markup))
    async def edit_message_text(s, text, chat_id=None, message_id=None, parse_mode=None, reply_markup=None):
        s.log.append(("testo", message_id, text, reply_markup))


class Q:
    def __init__(s, data, uid, tipo="supergroup", chat=GRUPPO):
        s.data, s.from_user, s.risposte, s.testi = data, types.SimpleNamespace(id=uid), [], []
        s.message = types.SimpleNamespace(chat_id=chat, chat=types.SimpleNamespace(type=tipo, id=chat), photo=None)
    async def answer(s, t=None, show_alert=False): s.risposte.append((t, show_alert))
    async def edit_message_text(s, t, parse_mode=None, reply_markup=None): s.testi.append(t)


bot = Bot()
ctx = types.SimpleNamespace(bot=bot)
tocca = lambda data, uid, **k: (lambda q: (asyncio.get_running_loop(), q))(Q(data, uid, **k))


async def premi(data, uid, cb, **k):
    q = Q(data, uid, **k)
    await cb(types.SimpleNamespace(callback_query=q), ctx)
    return q


async def aspetta(cond, secondi=8.0):
    for _ in range(int(secondi * 20)):
        if cond():
            return True
        await asyncio.sleep(0.05)
    return False


def forza(sid, a, b):
    db.q("UPDATE giochi_sfide SET stato_gioco = %s WHERE id = %s", (json.dumps({"a": a, "b": b, "visti": [a]}), sid))


async def prova():
    # la scheda: «⚔️ 1 contro 1» solo nel gruppo
    t, kb = H.scheda("hol", GM, True)
    ok([r[1].callback_data for r in kb.inline_keyboard[:3]] == ["qf:s:hol:attuale", "qf:s:hol:picco", "qf:s:hol:media"]
       and "sfida aperta" in t, "scheda nel gruppo: ⚔️ 1 contro 1 accanto a ogni modalità")
    t, kb = H.scheda("hol", GM, False)
    ok(all(len(r) == 1 for r in kb.inline_keyboard[:3]) and "dal gruppo" in t, "scheda in privato: niente sfida, si dice che è nel gruppo")
    q = await premi("qf:s:hol:attuale", GM, H.cb_menu, tipo="private", chat=GM)
    ok(q.risposte[0][1] and "gruppo" in q.risposte[0][0] and not bot.log, "in privato la sfida non parte")
    q = await premi("qf:s:hol:attuale", 555, H.cb_menu)
    ok(q.risposte[0][1] and "GM" in q.risposte[0][0], "chi non è GM non lancia sfide")

    # la sfida aperta
    await premi("qf:s:hol:attuale", GM, H.cb_menu)
    s = db.q("SELECT * FROM giochi_sfide WHERE uid1 = %s", (GM,), one=True)
    ok(s and s["fase"] == "attesa" and bot.log[-1][0] == "msg" and "Alfa" in bot.log[-1][2] and s["lobby_id"] == bot.n,
       "sfida aperta nel gruppo: il messaggio con Accetto e Ritira")
    sid = s["id"]
    ok(hol.sfida_inizio("attuale", s["seme"]) == s["stato_gioco"], "stessi giocatori di una partita da solo con lo stesso seme")
    q = await premi("qf:s:hol:picco", GM, H.cb_menu)
    ok(q.risposte[0][1] and "già una sfida" in q.risposte[0][0], "una sfida alla volta")
    for uid, m in ((GM, "Non puoi accettare la tua"), (555, "GM")):
        q = await premi(f"sf:ok:{sid}", uid, H.cb_sfida)
        ok(q.risposte[0][1] and m in q.risposte[0][0], f"accettare: {q.risposte[0][0]}")
    q = await premi(f"sf:no:{sid}", GM2, H.cb_sfida)
    ok(q.risposte[0][1] and "Solo chi l'ha lanciata" in q.risposte[0][0], "ritirare: solo chi l'ha lanciata")
    q = await premi(f"sf:ok:{sid}", GM2, H.cb_sfida)
    s = sfide.sfida(sid)
    ok(s["fase"] == "domanda" and s["uid2"] == GM2 and s["round"] == 1 and q.testi and "Alfa</b> contro <b>Beta" in q.testi[0]
       and bot.log[-1][0] == "foto" and "round 1" in bot.log[-1][2] and s["card_id"] == bot.n, "il primo che accetta gioca: la card nel gruppo")
    q = await premi(f"sf:ok:{sid}", GM3, H.cb_sfida)
    ok(q.risposte[0][1] and "già partita" in q.risposte[0][0], "chi arriva dopo: già partita")

    # round 1: tutti e due giusti
    forza(sid, "gq1", "gq2")                      # 40 contro 30: più bassa
    q = await premi(f"sf:r:{sid}:1:giu", GM3, H.cb_sfida)
    ok(q.risposte[0][1] and "È la sfida tra Alfa e Beta" in q.risposte[0][0], "chi non è nella sfida non risponde")
    q = await premi(f"sf:r:{sid}:1:giu", GM, H.cb_sfida)
    s = sfide.sfida(sid)
    ok(q.risposte[0] == ("Hai risposto ⬇️ Più bassa: aspetta Beta", False) and s["r1"] == "giu" and s["fase"] == "domanda"
       and bot.log[-1][0] == "media", "risposta registrata, l'altro non la vede (avviso solo a chi tocca), la card cambia")
    d = sfide.carta(s)
    ok([c["stato"] for c in d["sfida"]["giocatori"]] == ["risposto", "attesa"] and "domanda" in d, "card: ✔️ ha risposto, ⏳ deve rispondere")
    q = await premi(f"sf:r:{sid}:1:su", GM, H.cb_sfida)
    ok(q.risposte[0][1] and "già risposto" in q.risposte[0][0], "non si cambia risposta")
    q = await premi(f"sf:r:{sid}:1:giu", GM2, H.cb_sfida)
    ok(await aspetta(lambda: (sfide.sfida(sid) or {}).get("round") == 2), "tutti e due giusti: round 2")
    s = sfide.sfida(sid)
    ok(s["punti1"] == 1 and s["punti2"] == 1 and s["stato_gioco"]["a"] == "gq2" and s["r1"] is None and s["fase"] == "domanda",
       "punti 1 a 1, il secondo giocatore diventa il primo, risposte azzerate")
    ok(any(x[0] == "media" and x[2] and "round 2 tra un attimo" in x[2] for x in bot.log), "la risposta in vista prima del round dopo")

    # round 2: Beta non risponde, il tempo scade
    forza(sid, "gq2", "gq1")                      # 30 contro 40: più alta
    await premi(f"sf:r:{sid}:2:su", GM, H.cb_sfida)
    ok(await aspetta(lambda: sfide.sfida(sid)["fase"] == "finita"), "il tempo finisce: il round si chiude da solo")
    s = sfide.sfida(sid)
    ok(s["esito"] == "1" and (s["punti1"], s["punti2"]) == (2, 1) and s["g2"] is False, "chi non risponde sbaglia: vince Alfa 2 a 1")
    ok(any(x[0] == "didascalia" and "⏱" in (x[2] or "") for x in bot.log), "il conto alla rovescia nella didascalia")
    await aspetta(lambda: any(x[0] == "media" and "Vince" in (x[2] or "") for x in bot.log))
    fine = [x for x in bot.log if x[0] == "media" and "Vince" in (x[2] or "")][-1:] or [("", "", "", None)]
    fine = fine[0]
    ok("Vince Alfa contro Beta, 2 a 1" in fine[2] and fine[3].inline_keyboard[0][0].callback_data == "qf:s:hol:attuale",
       "fine: il verdetto e la rivincita")
    d = sfide.carta(s)
    ok(d["sfida"]["verdetto"] == f"Vince Alfa · 2 a 1 · sfida SH-{s['numero']}" and d["sfida"]["giocatori"][1]["testo"] == "tempo scaduto · 1", "card finale")
    ok(hol.immagine(d)[:4] == b"\x89PNG", "l'immagine della card della sfida")
    ok(hol.record(GM, "attuale") == 2 and hol.record(GM2, "attuale") == 1, "la serie della sfida conta per il record")

    # pari: tutti e due sbagliati
    await premi("qf:s:hol:attuale", GM2, H.cb_menu)
    sid2 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM2,), one=True)["id"]
    await premi(f"sf:ok:{sid2}", GM, H.cb_sfida)
    forza(sid2, "gq1", "gq2")
    await premi(f"sf:r:{sid2}:1:su", GM2, H.cb_sfida)
    await premi(f"sf:r:{sid2}:1:su", GM, H.cb_sfida)
    s = sfide.sfida(sid2)
    ok(s["fase"] == "finita" and s["esito"] == "pari" and (s["punti1"], s["punti2"]) == (0, 0), "tutti e due sbagliati: ci si ferma, pari")
    # a pari valore giusto tutti e due
    await premi("qf:s:hol:attuale", GM, H.cb_menu)
    sid3 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM,), one=True)["id"]
    await premi(f"sf:ok:{sid3}", GM3, H.cb_sfida)
    forza(sid3, "gq2", "gq3")
    await premi(f"sf:r:{sid3}:1:su", GM, H.cb_sfida)
    await premi(f"sf:r:{sid3}:1:giu", GM3, H.cb_sfida)
    ok(await aspetta(lambda: sfide.sfida(sid3)["round"] == 2), "a pari valore vanno bene tutte e due")
    await aspetta(lambda: sfide.sfida(sid3)["fase"] == "finita")
    ok(sfide.sfida(sid3)["esito"] == "pari", "nessuno risponde al round 2: pari")

    # la classifica delle sfide
    b = {r["team_id"]: (r["v"], r["p"], r["n"]) for r in sfide.bilancio("hol")}
    ok(b == {"team01": (1, 0, 2), "team02": (0, 1, 1), "team03": (0, 0, 1)}, f"vinte-perse-pari per GM ({b})")
    t = H.testo_classifiche()
    ok("1 contro 1" in t and "Alfa · <b>5 pt</b> · 1-0-2" in t and "3 la vittoria, 1 il pari" in t, "le sfide in /classifica_giochi (v8.6.0: a punti)")

    # nessuno accetta: scade
    await premi("qf:s:hol:media", GM, H.cb_menu)
    sid4 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM,), one=True)["id"]
    ok(await aspetta(lambda: sfide.sfida(sid4)["fase"] == "scaduta", 5), "nessuno accetta: scaduta")
    ok(await aspetta(lambda: any(x[0] == "testo" and "scaduta" in x[2] for x in bot.log)), "il messaggio della sfida dice che è scaduta")
    # ritirata
    await premi("qf:s:hol:attuale", GM, H.cb_menu)
    sid5 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM,), one=True)["id"]
    q = await premi(f"sf:no:{sid5}", GM, H.cb_sfida)
    ok(sfide.sfida(sid5)["fase"] == "ritirata" and "ritirato" in q.testi[0], "chi l'ha lanciata la ritira")
    # riavvio (v8.1.3): le sfide riprendono; il round in corso si allunga del tempo da spento
    sfide.LOBBY, sfide.SECONDI, sfide.OGNI = 600, 30, 10
    await premi("qf:s:hol:attuale", GM, H.cb_menu)
    sid6 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM,), one=True)["id"]
    await premi("qf:s:hol:attuale", GM2, H.cb_menu, chat=-501)      # un altro gruppo: nel gruppo una alla volta (v8.3.8)
    sid8 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM2,), one=True)["id"]
    await premi(f"sf:ok:{sid8}", GM3, H.cb_sfida)
    for t in list(H._TASK):                       # il processo di prima muore: niente più tempo che gira
        t.cancel()
    await asyncio.sleep(0.05)
    # spento da 20 secondi, quando al round mancavano 15 secondi
    db.q("UPDATE giochi_sfide SET battito = NOW() - INTERVAL '20 seconds', scadenza = NOW() - INTERVAL '5 seconds' WHERE id = %s", (sid8,))
    db.q("UPDATE giochi_sfide SET r1 = 'giu' WHERE id = %s", (sid8,))
    H._PROSSIMO.clear()
    await H.al_avvio(bot)
    s6, s8 = sfide.sfida(sid6), sfide.sfida(sid8)
    ok(s6["fase"] == "attesa" and len(H._TASK) >= 2, "al riavvio la sfida da accettare resta aperta, col suo tempo")
    r8 = H._rimasti(s8)
    ok(s8["fase"] == "domanda" and s8["r1"] == "giu" and 14 <= r8 <= 16, f"il round riprende coi secondi che mancavano ({r8} s), la risposta data resta")
    ok(any(x[0] == "didascalia" and "Si riprende" in (x[2] or "") for x in bot.log), "la card dice che si riprende")
    for t in list(H._TASK):
        t.cancel()
    await asyncio.sleep(0.05)
    db.q("UPDATE giochi_sfide SET battito = NOW() - INTERVAL '20 seconds', scadenza = NOW() - INTERVAL '18 seconds' WHERE id = %s", (sid8,))
    await H.al_avvio(bot)
    ok(9 <= H._rimasti(sfide.sfida(sid8)) <= 10, "mancavano 2 secondi: si riparte da almeno 10")
    for t in list(H._TASK):
        t.cancel()
    await asyncio.sleep(0.05)
    db.q("UPDATE giochi_sfide SET battito = NOW() - INTERVAL '2 hours', scadenza = NOW() - INTERVAL '2 hours' + INTERVAL '25 seconds' WHERE id = %s", (sid8,))
    await H.al_avvio(bot)
    ok(25 <= H._rimasti(sfide.sfida(sid8)) <= 30, "spento a lungo: al massimo un round intero da adesso")
    forza(sid8, "gq1", "gq2")
    await premi(f"sf:r:{sid8}:1:giu", GM3, H.cb_sfida)
    ok(await aspetta(lambda: sfide.sfida(sid8)["round"] == 2), "dopo il riavvio la sfida va avanti")
    # chiusa a metà: avevano risposto tutti e due, o il round era già rivelato
    for t in list(H._TASK):
        t.cancel()
    await asyncio.sleep(0.05)
    db.q("UPDATE giochi_sfide SET fase = 'rivelata' WHERE id = %s", (sid8,))
    sfide.PAUSA = 0
    await H.al_avvio(bot)
    ok(await aspetta(lambda: sfide.sfida(sid8)["round"] == 3 and sfide.sfida(sid8)["fase"] == "domanda"), "round già rivelato: si passa al round dopo")
    for t in list(H._TASK):
        t.cancel()
    await asyncio.sleep(0.05)
    db.q("UPDATE giochi_sfide SET fase = 'finita' WHERE id IN (%s, %s)", (sid6, sid8))
    sfide.SECONDI, sfide.OGNI = 2, 1
    # v8.1.1: col gruppo occupato gli aggiornamenti automatici aspettano il turno, in ordine, e la sfida arriva in fondo
    H.COOLDOWN = 1.0; H._PROSSIMO.clear(); sfide.SECONDI = 4
    await premi("qf:s:hol:attuale", GM2, H.cb_menu)
    sid7 = db.q("SELECT id FROM giochi_sfide WHERE uid1 = %s AND fase = 'attesa'", (GM2,), one=True)["id"]
    await premi(f"sf:ok:{sid7}", GM3, H.cb_sfida)
    forza(sid7, "gq1", "gq2")
    t0 = asyncio.get_running_loop().time()
    await premi(f"sf:r:{sid7}:1:giu", GM2, H.cb_sfida)
    await premi(f"sf:r:{sid7}:1:giu", GM3, H.cb_sfida)
    ok(asyncio.get_running_loop().time() - t0 >= 0.9 and sfide.sfida(sid7)["round"] >= 1, "le risposte si salvano sempre; la card aspetta il turno")
    ok(await aspetta(lambda: sfide.sfida(sid7)["fase"] == "finita", 15), "col cooldown la sfida non si blocca: arriva in fondo")
    for t in list(H._TASK):
        t.cancel()

asyncio.run(prova())
pulizia()
