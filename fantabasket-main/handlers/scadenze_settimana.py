"""
Scadenze a una settimana (v7.43.0, Luca 29/11): niente proposte o richieste che restano aperte per sempre.

  - proposta di trade in voto da 5 giorni → promemoria coi bottoni ai GM che non hanno ancora votato (v7.43.1, una volta);
  - proposta di trade che i GM non hanno finito di votare da 7 giorni → «scaduta»: lo sa ogni GM della trade;
  - trade che aspetta gli admin da 7 giorni → un promemoria nel gruppo admin coi bottoni (una volta sola: non scade);
  - richiesta al gruppo admin (Saedro, DPE, 10-day, decadimento) aperta da 7 giorni → «scaduta»: lo sa il GM, e il
    gruppo admin riceve l'elenco. I bottoni del vecchio messaggio dicono «già gestita» (db.chiudi_richiesta).

job_scadenze_settimana ogni ora. Il controllo di salute (handlers/salute.py) avvisa già al quinto giorno.
"""
import html
import logging

import database as db
import settings
import teams as tm

logger = logging.getLogger(__name__)

GIORNI = 7
GIORNI_PROMEMORIA = 5                 # v7.43.1 (Luca, 29/11): ai GM che non hanno votato, 2 giorni prima della scadenza
NOMI_RICHIESTE = {"saedro": "Saedro", "dpe": "DPE", "10day": "10-day", "decadimento": "decadimento"}


def e(x) -> str:
    return html.escape(str(x), quote=False)


def _nome(team_id: str) -> str:
    return (tm.get_team_by_id(team_id) or {}).get("nome", team_id)


def proposte_vecchie() -> list[dict]:
    return db._q(f"""SELECT * FROM trade WHERE stato = 'proposta' AND aggiornato < NOW() - INTERVAL '{GIORNI} days'
                     ORDER BY id""", many=True) or []


def voti_da_ricordare() -> list[dict]:
    """Le proposte in voto da 5 giorni (non ancora da 7) senza il promemoria ai GM."""
    return db._q(f"""SELECT t.* FROM trade t WHERE t.stato = 'proposta'
                       AND t.aggiornato < NOW() - INTERVAL '{GIORNI_PROMEMORIA} days'
                       AND t.aggiornato >= NOW() - INTERVAL '{GIORNI} days'
                       AND NOT EXISTS (SELECT 1 FROM avvisi_inviati a
                                       WHERE a.chiave = 'trade_voto:' || t.id || ':' || FLOOR(EXTRACT(EPOCH FROM t.aggiornato))::bigint)
                     ORDER BY t.id""", many=True) or []


def approvazioni_vecchie() -> list[dict]:
    """Le trade che aspettano gli admin da 7 giorni e non hanno ancora avuto il promemoria."""
    return db._q(f"""SELECT t.* FROM trade t WHERE t.stato = 'in_approvazione'
                       AND t.aggiornato < NOW() - INTERVAL '{GIORNI} days'
                       AND NOT EXISTS (SELECT 1 FROM avvisi_inviati a WHERE a.chiave = 'trade_admin:' || t.id || ':' || FLOOR(EXTRACT(EPOCH FROM t.aggiornato))::bigint)
                     ORDER BY t.id""", many=True) or []


def richieste_vecchie() -> list[dict]:
    return db._q(f"""SELECT r.*, g.nome_common FROM richieste_admin r LEFT JOIN giocatori g ON g.id = r.chiave
                     WHERE r.stato = 'aperta' AND r.creato < NOW() - INTERVAL '{GIORNI} days' ORDER BY r.id""",
                 many=True) or []


async def _ai_gm(bot, team_id: str, testo: str) -> None:
    for gm in (tm.get_team_by_id(team_id) or {}).get("gm_ids", []):
        try:
            await bot.send_message(chat_id=gm, text=testo, parse_mode="HTML")
        except Exception as err:
            logger.warning("Scadenza, avviso al GM %s: %s", gm, err)


async def _al_gruppo(bot, testo: str) -> None:
    gid = settings.admin_group_id()
    if gid:
        try:
            await bot.send_message(chat_id=gid, text=testo, parse_mode="HTML")
        except Exception as err:
            logger.warning("Scadenza, gruppo admin: %s", err)


async def esegui(bot) -> dict:
    """Un giro: chiude e avvisa. Restituisce quante (per le prove)."""
    from handlers.trade_comune import _trade_label, segna_trade
    from handlers.registro import segna_sync
    n = {"trade": 0, "promemoria": 0, "richieste": 0, "voti": 0}

    for t in voti_da_ricordare():
        from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        scade = (t["aggiornato"] + timedelta(days=GIORNI)).astimezone(ZoneInfo("Europe/Rome"))
        for v in db.get_voti_trade(t["id"]) or []:
            if v["voto"] != "pending":
                continue
            kb = InlineKeyboardMarkup([[B("✅ Accetto", callback_data=f"trade_voto:si:{t['id']}:{v['team_id']}"),
                                        B("❌ Rifiuto", callback_data=f"trade_voto:no:{t['id']}:{v['team_id']}")]])
            for gm in (tm.get_team_by_id(v["team_id"]) or {}).get("gm_ids", []):
                try:
                    await bot.send_message(chat_id=gm, parse_mode="HTML", reply_markup=kb,
                                           text=f"⏰ La proposta di trade <b>{e(_trade_label(t))}</b> aspetta ancora il tuo voto: "
                                                f"<b>scade il {scade:%d/%m alle %H:%M}</b>. Se non votano tutti, si chiude da sola.")
                except Exception as err:
                    logger.warning("Promemoria voto trade %s al GM %s: %s", t["id"], gm, err)
            n["voti"] += 1
        db._q("INSERT INTO avvisi_inviati (chiave) VALUES (%s) ON CONFLICT DO NOTHING",
              (f"trade_voto:{t['id']}:{int(t['aggiornato'].timestamp())}",))

    for t in proposte_vecchie():
        if not db.cambia_stato_trade(t["id"], ("proposta",), "scaduta",
                                     note=f"Scaduta: i GM non l'hanno votata tutta in {GIORNI} giorni"):
            continue
        n["trade"] += 1
        mancano = [v["team_id"] for v in db.get_voti_trade(t["id"]) or [] if v["voto"] == "pending"]
        testo = (f"⌛ La proposta di trade <b>{e(_trade_label(t))}</b> è <b>scaduta</b>: in {GIORNI} giorni non l'hanno "
                 f"votata tutti" + (f" (mancava {e(', '.join(_nome(x) for x in mancano))})" if mancano else "") + ".")
        for sq in db.get_squadre_trade(t["id"]) or []:
            await _ai_gm(bot, sq["team_id"], testo)
        await segna_trade(bot, None, "sistema", "trade scaduta", t["id"], dopo="scaduta",
                          nota=f"nessuna risposta in {GIORNI} giorni" + (f": {', '.join(mancano)}" if mancano else ""))

    for t in approvazioni_vecchie():
        from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
        from handlers.trade_comune import _testo_riepilogo
        giorni = db._qval("SELECT EXTRACT(DAY FROM NOW() - %s)::int", (t["aggiornato"],)) or GIORNI
        gid = settings.admin_group_id()
        if gid:                                       # di nuovo coi bottoni: quelli del messaggio vecchio valgono uguale
            try:
                await bot.send_message(
                    chat_id=gid, parse_mode="HTML",
                    text=f"⏰ <b>Promemoria</b>: la trade <b>{e(_trade_label(t))}</b> aspetta l'approvazione degli admin "
                         f"da {giorni} giorni.\n\n{_testo_riepilogo(t['id'])}",
                    reply_markup=InlineKeyboardMarkup([[B("✅ Approva", callback_data=f"trade_admin:ok:{t['id']}"),
                                                        B("❌ Rifiuta", callback_data=f"trade_admin:no:{t['id']}")]]))
            except Exception as err:
                logger.warning("Promemoria trade %s: %s", t["id"], err)
        db._q("INSERT INTO avvisi_inviati (chiave) VALUES (%s) ON CONFLICT DO NOTHING",
              (f"trade_admin:{t['id']}:{int(t['aggiornato'].timestamp())}",))
        n["promemoria"] += 1

    scadute = []
    for r in richieste_vecchie():
        ok = db._q("UPDATE richieste_admin SET stato = 'scaduta', chiuso = NOW(), da = 'scadenza' "
                   "WHERE id = %s AND stato = 'aperta' RETURNING id", (r["id"],), one=True)
        if not ok:
            continue
        n["richieste"] += 1
        cosa = NOMI_RICHIESTE.get(r["tipo"], r["tipo"])
        chi = r.get("nome_common") or str(r["chiave"])
        scadute.append(f"• {e(cosa)} di <b>{e(chi)}</b> ({e(_nome(r['team_id']))})")
        await _ai_gm(bot, r["team_id"], f"⌛ La richiesta di <b>{e(cosa)}</b> per <b>{e(chi)}</b> è <b>scaduta</b>: gli admin "
                                        f"non l'hanno decisa in {GIORNI} giorni. Se serve ancora, rifalla.")
        segna_sync(None, "sistema", "richiesta scaduta", squadre=r["team_id"], giocatore_id=r["chiave"], oggetto=chi,
                   prima="aperta", dopo="scaduta", nota=f"{cosa}: nessuna decisione in {GIORNI} giorni")
    if scadute:
        await _al_gruppo(bot, f"⌛ <b>Richieste scadute</b> dopo {GIORNI} giorni senza decisione (i GM lo sanno; "
                              f"i bottoni dei vecchi messaggi non fanno più niente):\n" + "\n".join(scadute))
    return n


async def job_scadenze_settimana(context) -> None:
    try:
        n = await esegui(context.bot)
        if any(n.values()):
            logger.info("Scadenze a una settimana: %s", n)
    except Exception as err:
        from handlers.helpers import log_job_error
        await log_job_error(context, "job_scadenze_settimana", err)
