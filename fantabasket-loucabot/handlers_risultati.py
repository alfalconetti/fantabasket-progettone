"""
Calcolo definitivo delle giornate, convalida e controllo dei tabellini.

Job 7:45 (Roma): per ogni giornata finita (l'ultima notte è passata), chiusa su IPanchinari e non
ancora calcolata: partite NBA e tabellini aggiornati, calcolo (risultati.calcola), tab "Calcolo GN"
sul foglio di controllo, proposta al gruppo admin coi bottoni ✅ Convalida / 🔄 Ricalcola.
Job 10:00: riscarica i tabellini delle giornate calcolate da poco o da convalidare e, se ESPN ne ha
cambiato qualcuno dei giocatori schierati, avvisa il gruppo admin col bottone 🔄 Ricalcola.
/ricalcola N (admin): riscarica i tabellini della giornata, ricalcola, riscrive il tab, nuova
proposta (anche dopo la convalida: alla nuova convalida si riscrive il Calendario).

Callback: rc:ok:<N>:<versione> convalida (v7.43.0: prima i quintetti controllati; rc:ok:<N>:<versione>:forza
convalida lo stesso, sconsigliato) · rc:re:<N> ricalcola.
"""
from numeri import testo as testo_punti
import html
import logging
from datetime import datetime, timedelta, timezone

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K, Update
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

import config
import db
import nba
import risultati as R
from zoneinfo import ZoneInfo as _ZI
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log
ROMA = _ZI("Europe/Rome")

logger = logging.getLogger(__name__)
e = html.escape
STATI_CHIUSI = ("STATUS_FINAL", "STATUS_POSTPONED", "STATUS_CANCELED")


def _tasti(n: int, versione: int) -> K:
    return K([[B("✅ Convalida", callback_data=f"rc:ok:{n}:{versione}"), B("🔄 Ricalcola", callback_data=f"rc:re:{n}")]])


def controlli_mancanti(stagione: str, n: int) -> list[str]:
    """v7.43.0 (Luca, 29/11): le squadre della giornata n con la formazione non ancora controllata da un admin
    (IPanchinari: /controlli e /controllo_quintetto, tabella ipa_controlli), escluse le «solo bot». Vuota se le tabelle
    di IPanchinari non ci sono."""
    try:
        g = db.giornata(stagione, n)
        squadre = {t for r in db.q("SELECT casa, trasferta FROM lega_partite WHERE stagione = %s AND giornata = %s",
                                   (stagione, n), many=True) or [] for t in (r["casa"], r["trasferta"])}
        fatte = {r["team_id"] for r in db.q("SELECT team_id FROM ipa_controlli WHERE stagione = %s AND giornata = %s",
                                            (stagione, n), many=True) or []}
        bot = {r["team_id"] for r in db.q("SELECT team_id FROM ipa_solo_bot WHERE dal::date <= %s AND (al IS NULL OR al::date >= %s)",
                                          (g["al"], g["dal"]), many=True) or []} if g else set()
    except Exception as err:
        logger.warning("Controlli dei quintetti G%s: %s", n, err)
        return []
    return sorted(squadre - fatte - bot, key=lambda t: config.nome(t).lower())


def testo_mancanti(stagione: str, n: int, manca: list[str] | None = None) -> str:
    manca = controlli_mancanti(stagione, n) if manca is None else manca
    if not manca:
        return ""
    return (f"\n\n⚠️ <b>Quintetti non ancora controllati</b> ({len(manca)}): " + ", ".join(e(config.nome(t)) for t in manca)
            + "\n<i>Controllali su IPanchinari prima di convalidare.</i>")


def _giorni(g) -> list:
    return [g["dal"] + timedelta(days=i) for i in range((g["al"] - g["dal"]).days + 1)]


def pronta(stagione: str, g: dict) -> str | None:
    """None se la giornata si può calcolare, altrimenti il motivo."""
    if not R.giornata_chiusa(stagione, g["numero"]):
        return "quintetti non ancora congelati su IPanchinari"
    partite = db.partite_nba(g["dal"], g["al"])
    aperte = [p for p in partite if p["stato"] not in STATI_CHIUSI]
    if aperte:
        return f"{len(aperte)} partite NBA non ancora finite"
    senza = [p for p in partite if p["stato"] == "STATUS_FINAL" and not p.get("tabellino")]
    if senza:
        return f"{len(senza)} tabellini non ancora scaricati"
    return None


async def _riscarica(g: dict) -> dict:
    """Riscarica i tabellini delle partite finite della giornata, tranne le notti congelate (v58: in pratica
    l'ultima notte, fino alle 20 del giorno dopo). {(partita, atleta): (riga prima, riga dopo)} dei cambi."""
    import congelamento as CG
    ids = [p["espn_id"] for p in db.partite_nba(g["dal"], g["al"]) if p["stato"] == "STATUS_FINAL"]
    if not ids:
        return {}
    prima = CG.righe(ids)
    await nba.scarica_tabellini(ids)
    return CG.cambi(prima, CG.righe(ids))


def testo_correzioni(stagione: str | None = None, n: int | None = None, ids: list[str] | None = None,
                     titolo: str = "Correzioni a mano") -> str:
    """Le correzioni a mano dei tabellini (della giornata n o delle partite ids), per la proposta agli admin, il
    ricalcolo e il controllo delle 20 (v7.17.0): valore dell'admin, valore di ESPN quando si è corretto e, se è
    cambiato, quello che ESPN dà adesso (se coincide con la correzione, la si può togliere)."""
    if ids is None:
        g = db.giornata(stagione, n)
        if not g:
            return ""
        ids = [p["espn_id"] for p in db.partite_nba(g["dal"], g["al"])]
    corr = db.correzioni(ids)
    if not corr:
        return ""
    righe = db.q("""SELECT t.partita, t.atleta, t.nome, p.data_et FROM nba_tabellini t JOIN nba_partite p ON p.espn_id = t.partita
                    WHERE t.partita = ANY(%s)""", (list({k[0] for k in corr}),), many=True) or []
    info = {(r["partita"], r["atleta"]): r for r in righe}
    out = []
    for k, c in sorted(corr.items(), key=lambda x: (info.get(x[0]) or {}).get("nome", "")):
        r = info.get(k)
        if r:
            ult = c.get("espn_ultimo")
            nota = ""
            if ult is not None and c.get("espn") is not None and float(ult) != float(c["espn"]):
                nota = (f", ESPN ora {testo_punti(ult)}" + (": uguale alla correzione, si può togliere" if float(ult) == float(c["fp"]) else ""))
            out.append(f"• {e(r['nome'])} ({r['data_et']:%d/%m}) <b>{testo_punti(c['fp'])}</b>"
                       + (f" (ESPN {testo_punti(c['espn'])}{nota})" if c.get("espn") is not None else "") + (f", {e(c['chi'])}" if c.get("chi") else ""))
    return (f"\n\n✏️ <b>{titolo}</b> (valgono al posto di ESPN):\n" + "\n".join(out)) if out else ""


async def esegui(bot, stagione: str, n: int, chi: str = "job delle 7:45", user=None) -> str:
    """Calcola (o ricalcola) la giornata n, scrive il tab, manda la proposta. Restituisce l'esito."""
    from handlers import log
    c = R.calcola(stagione, n)
    import cup as _cup                                   # v7.9.0: Quasi Cup (Q1/Q2) con le formazioni di questa giornata
    c["cup"] = _cup.esiti(stagione, n, c["risultati"])
    vecchio = db.q("SELECT messaggio FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (stagione, n), one=True)
    versione = R.salva_calcolo(c)
    foglio = await R.scrivi_foglio(c)
    # giornata già convalidata (ricalcolo): cosa cambia rispetto ai risultati convalidati (Luca, 26/10)
    testo = (R.testo(c, versione) + _cup.testo_admin(c["cup"]) + R.testo_differenze(R.differenze(stagione, n, c["risultati"]))
             + testo_correzioni(stagione, n) + f"\n\n<i>{e(foglio)}</i>")
    mancanti = testo_mancanti(stagione, n)                  # v7.43.0: i quintetti ancora da controllare
    gruppo = config.gruppo_admin()
    audit = config.gruppo_audit()
    if gruppo and audit and audit != gruppo:
        # v7.29.0 (Luca, 25/11): tutti i punteggi nel gruppo di audit, nel principale la proposta in breve coi bottoni
        from shared.messaggi import manda_lungo
        try:
            await manda_lungo(bot, audit, testo, f"calcolo-G{n}")
        except Exception as err:
            logger.warning("Dettaglio del calcolo al gruppo di audit: %s", err)
        testo = R.testo_breve(c, versione, config.link_audit()) + R.testo_differenze(R.differenze(stagione, n, c["risultati"]))
    testo += mancanti
    if gruppo:
        if vecchio and vecchio["messaggio"]:
            try:
                await bot.edit_message_reply_markup(chat_id=gruppo, message_id=vecchio["messaggio"], reply_markup=None)
                await bot.send_message(chat_id=gruppo, reply_to_message_id=vecchio["messaggio"], allow_sending_without_reply=True,
                                       text="⏪ Superata dal ricalcolo qui sotto.")
            except Exception as err:
                logger.info("Proposta vecchia: %s", err)
        m = await bot.send_message(chat_id=gruppo, text=testo, parse_mode="HTML", reply_markup=_tasti(n, versione))
        db.q("UPDATE lega_calcoli SET messaggio = %s WHERE stagione = %s AND giornata = %s", (m.message_id, stagione, n))
    from registro import segna_sync
    segna_sync(user, "admin" if user else "sistema", "giornata ricalcolata" if versione > 1 else "giornata calcolata",
               oggetto=f"giornata {n}", dopo=f"versione {versione}, da convalidare",
               nota="; ".join(f"{config.nome(r['casa'])} {testo_punti(r['punti_casa'])}–{testo_punti(r['punti_trasferta'])} "
                              f"{config.nome(r['trasferta'])}" for r in c["risultati"])[:800])
    await log(bot, f"📊 Giornata {n} calcolata (versione {versione}, {chi}): "
                   + ", ".join(f"{e(config.nome(r['casa']))} {testo_punti(r['punti_casa'])}–{testo_punti(r['punti_trasferta'])} {e(config.nome(r['trasferta']))}"
                               for r in c["risultati"]) + f"; {e(foglio)}")
    return foglio


async def job_calcolo(context: ContextTypes.DEFAULT_TYPE):
    """7:45: le giornate finite da calcolare, coi tabellini dell'ultima notte riscaricati (le altre sono congelate)."""
    from handlers import log
    import handlers_calcolo as hc
    s = config.stagione()
    oggi = nba.oggi_et()
    fatte = {r["giornata"] for r in db.q("SELECT giornata FROM lega_calcoli WHERE stagione = %s", (s,), many=True) or []}
    da_fare = [g for g in db.giornate(s) if g["al"] < oggi and g["al"] >= oggi - timedelta(days=7) and g["numero"] not in fatte]
    for g in da_fare:
        try:
            await nba.sincronizza(_giorni(g))
            await hc.aggiorna_tabellini()
            # riscarica i tabellini già presi nella notte (correzioni di ESPN dopo il live, Luca 24/10); le notti
            # congelate restano come sono (v58: in pratica solo l'ultima notte)
            cambi = await _riscarica(g)
            if cambi:
                import congelamento as CG
                sch = CG.schierati(s, g["numero"])
                contano = {k: v for k, v in cambi.items() if k[1] in sch}
                await log(context.bot, f"🔁 Giornata {g['numero']}, 7:45: {len(cambi)} righe di tabellino corrette da ESPN "
                                       f"dopo la notte, il calcolo usa quelle nuove"
                                       + (":\n" + "\n".join(CG.riga_cambio(a, b) for a, b in contano.values()) if contano else
                                          " (nessuna di giocatori schierati)"))
            motivo = pronta(s, g)
            if motivo:
                await log(context.bot, f"⏳ Giornata {g['numero']} non calcolata alle 7:45: {e(motivo)}. "
                                       f"Quando è pronta: /ricalcola {g['numero']}")
                continue
            await esegui(context.bot, s, g["numero"])
            import tanking                              # secondo giro del tanking: i titolari Out alle 21 rimasti fuori
            await tanking.manda_fine(context.bot, s, g)
        except Exception as err:
            logger.exception("Calcolo giornata %s", g["numero"])
            await log(context.bot, f"⚠️ Calcolo della giornata {g['numero']} fallito: {e(repr(err))[:300]}")


def _json_righe(d: dict) -> list:
    from db import _COLONNE_TAB
    return [{k: (float(v[k]) if k == "fp" else v[k]) for k in _COLONNE_TAB} if v else None for v in d]


async def _cambi_agli_admin(bot, d, g, s: str, contano: dict, chi: str, gn: str, nota_err: str, corr_txt: str) -> None:
    """ESPN ha cambiato tabellini di giocatori schierati: la segnalazione nel gruppo di audit coi bottoni, e il log."""
    from handlers import log
    import json
    import congelamento as CG
    CG.migra()
    cid = db.q("""INSERT INTO lega_controlli_notte (data_et, giornata, prima, dopo, chi) VALUES (%s, %s, %s, %s, %s) RETURNING id""",
               (d, g["numero"] if g else None, json.dumps({f"{k[0]}|{k[1]}": v for k, v in zip(contano, _json_righe([x[0] for x in contano.values()]))}),
                json.dumps({f"{k[0]}|{k[1]}": v for k, v in zip(contano, _json_righe([x[1] for x in contano.values()]))}), chi),
               one=True)["id"]
    testo = (f"🔎 <b>Controllo finale, notte del {d:%d/%m}</b>{gn}: ESPN ha cambiato {len(contano)} "
             f"{'tabellino' if len(contano) == 1 else 'tabellini'} di giocatori schierati. "
             f"<b>Verificate che su Yahoo sia uguale:</b>\n"
             + "\n".join(CG.riga_cambio(a, b) for a, b in sorted(contano.values(), key=lambda x: (x[1] or x[0])["nome"]))
             + "\n\nI valori nuovi sono già nel database. Se su Yahoo non corrispondono, ❌ rimette quelli di prima."
             + (" Poi 🔄 Ricalcola per aggiornare risultati e foglio." if g and _calcolata(s, g["numero"]) else "") + nota_err
             + corr_txt)
    tasti = [[B("✅ Uguale su Yahoo", callback_data=f"cn:ok:{cid}"), B("❌ Non corrisponde", callback_data=f"cn:no:{cid}")]]
    if g and _calcolata(s, g["numero"]):
        tasti.append([B("🔄 Ricalcola", callback_data=f"rc:re:{g['numero']}")])
    if config.gruppo_audit():
        m = await bot.send_message(chat_id=config.gruppo_audit(), text=testo, parse_mode="HTML", reply_markup=K(tasti))
        db.q("UPDATE lega_controlli_notte SET messaggio = %s WHERE id = %s", (m.message_id, cid))
    await log(bot, f"🔎 Controllo finale, notte del {d:%d/%m}{gn}: {len(contano)} tabellini cambiati tra gli schierati, "
                   f"agli admin da verificare su Yahoo")


async def _altra_notte(bot, d2, g, s: str, sch: set, chi: str, gn: str) -> None:
    """Un'altra notte della stessa giornata, solo per informazione e SENZA salvare (Luca, 30/10): se ESPN oggi la dà
    diversa per qualche schierato, agli admin coi bottoni (se su Yahoo è già così si aggiorna, se no resta com'era)."""
    from handlers import log
    import json
    import congelamento as CG
    ids2 = [p["espn_id"] for p in db.partite_nba(d2, d2) if p["stato"] == "STATUS_FINAL"]
    if not ids2:
        return
    try:
        r2 = await nba.scarica_tabellini(ids2, forza=True, salva=False)
    except Exception as err:
        await log(bot, f"ℹ️ Notte del {d2:%d/%m} (solo informazione): non letta ({e(str(err))[:120]})")
        return
    letti = {(pid, x["atleta"]): x for pid, tab in (r2.get("letti") or {}).items() for x in tab}
    salvati = {k: v for k, v in CG.righe(list((r2.get("letti") or {}).keys())).items()}
    corr = db.correzioni(list((r2.get("letti") or {}).keys()))   # v7.17.0: le correzioni a mano non si segnalano
    diff = {k: v for k, v in CG.cambi(salvati, letti).items() if k[1] in sch and k not in corr}
    if not diff:
        await log(bot, f"ℹ️ Notte del {d2:%d/%m}{gn}: ESPN la dà uguale")
        return
    # agli admin coi bottoni (Luca, 30/10): se su Yahoo è già così si aggiorna, se no resta com'era
    CG.migra()
    dopo2 = {f"{k[0]}|{k[1]}": v for k, v in zip(diff, _json_righe([x[1] for x in diff.values()]))}
    # la stessa differenza già mandata (in attesa o lasciata com'era): non si ripete ogni sera
    gia = [r for r in (db.q("SELECT id, stato, dopo, quando FROM lega_controlli_notte WHERE data_et = %s "
                            "AND stato IN ('da applicare', 'lasciato')", (d2,), many=True) or [])
           if (r["dopo"] if isinstance(r["dopo"], dict) else json.loads(r["dopo"])) == json.loads(json.dumps(dopo2))]
    if gia:
        await log(bot, f"ℹ️ Notte del {d2:%d/%m}{gn}: ESPN la dà ancora diversa per {len(diff)} schierati, come già "
                       f"segnalato il {gia[0]['quando'].astimezone(ROMA):%d/%m} ({'in attesa' if gia[0]['stato'] == 'da applicare' else 'lasciata com era'})")
        return
    # una segnalazione ancora in attesa ma con valori diversi da quelli di oggi: superata da questa
    db.q("UPDATE lega_controlli_notte SET stato = 'superato' WHERE data_et = %s AND stato = 'da applicare'", (d2,))
    cid2 = db.q("""INSERT INTO lega_controlli_notte (data_et, giornata, prima, dopo, chi, stato) VALUES (%s, %s, %s, %s, %s, 'da applicare')
                   RETURNING id""",
                (d2, g["numero"], json.dumps({f"{k[0]}|{k[1]}": v for k, v in zip(diff, _json_righe([x[0] for x in diff.values()]))}),
                 json.dumps({f"{k[0]}|{k[1]}": v for k, v in zip(diff, _json_righe([x[1] for x in diff.values()]))}), chi),
                one=True)["id"]
    t2 = (f"ℹ️ <b>Notte del {d2:%d/%m}{gn}, {'già congelata' if CG.notte_congelata(d2, s) else 'non ancora congelata'}</b>: ESPN oggi la dà diversa per {len(diff)} "
          f"{'schierato' if len(diff) == 1 else 'schierati'}. <b>Niente è stato salvato.</b> Guardate su Yahoo:\n"
          + "\n".join(CG.riga_cambio(a, b) for a, b in sorted(diff.values(), key=lambda x: (x[1] or x[0])["nome"]))
          + "\n\n✅ se su Yahoo è già così, salva i valori nuovi; ❌ lascia quelli di adesso.")
    await log(bot, f"ℹ️ Notte del {d2:%d/%m}{gn}: ESPN oggi la darebbe diversa per {len(diff)} schierati, "
                   f"agli admin da verificare su Yahoo")
    if config.gruppo_audit():
        m2 = await bot.send_message(chat_id=config.gruppo_audit(), text=t2, parse_mode="HTML",
                                    reply_markup=K([[B("✅ Su Yahoo è così: aggiorna", callback_data=f"cn:ag:{cid2}"),
                                                     B("❌ Lascia com'è", callback_data=f"cn:la:{cid2}")]]))
        db.q("UPDATE lega_controlli_notte SET messaggio = %s WHERE id = %s", (m2.message_id, cid2))


async def controllo_notte(bot, d, chi: str = "controllo delle 20", user=None) -> str:
    """Controllo finale della notte d (v58, Luca 30/10, come Yahoo): riscarica i tabellini (anche se la notte è
    già congelata: è l'ultimo controllo), e se ESPN ha cambiato giocatori schierati chiede agli admin di verificare
    su Yahoo (✅ uguale · ❌ non corrisponde: tornano i valori di prima). Poi, solo per informazione e senza salvare
    niente, le altre notti della stessa giornata, sul canale log. Restituisce l'esito in breve."""
    from handlers import log
    import congelamento as CG
    s = config.stagione()
    g = CG.giornata_di(s, d)
    ids = [p["espn_id"] for p in db.partite_nba(d, d) if p["stato"] == "STATUS_FINAL"]
    if not ids:
        return "nessuna partita"                    # notte senza partite: niente sul log (v6.17.0, Luca 01/11)
    prima = CG.righe(ids)
    r = await nba.scarica_tabellini(ids, forza=True)
    cambi = CG.cambi(prima, CG.righe(ids))
    sch = CG.schierati(s, g["numero"]) if g else set()
    contano = {k: v for k, v in cambi.items() if k[1] in sch}
    errori = r.get("errori") or []
    nota_err = (f"\n⚠️ {len(errori)} partite non scaricate ({e('; '.join(errori))[:150]}): /controllo_notte {d:%d/%m} per riprovare"
                if errori else "")
    gn = f" (G{g['numero']})" if g else ""
    corr_txt = testo_correzioni(ids=ids, titolo=f"Corrette a mano nella notte del {d:%d/%m}")   # v7.17.0
    if contano:
        await _cambi_agli_admin(bot, d, g, s, contano, chi, gn, nota_err, corr_txt)
        esito = f"{len(contano)} cambi agli admin"
    else:
        await log(bot, f"🔎 Controllo finale, notte del {d:%d/%m}{gn}: nessun tabellino cambiato tra gli schierati"
                       + (f" ({len(cambi)} cambi di altri)" if cambi else "") + "; notte congelata" + nota_err + corr_txt)
        esito = "nessun cambio"
    # le altre notti della giornata: solo informazione personale, sul log, SENZA salvare (Luca, 30/10)
    if g:
        for d2 in [x for x in CG.notti(g) if x < d]:
            await _altra_notte(bot, d2, g, s, sch, chi, gn)
    return esito


def _calcolata(s: str, n: int) -> bool:
    return bool(db.q("SELECT 1 AS x FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (s, n), one=True))


async def primo_controllo(bot, d, titolo: str | None = None) -> str:
    """Primo controllo della notte d alle 11:05 quando il live non c'è più (giornata convalidata): riscarica, cambi
    degli schierati col dettaglio sul log e, se la giornata è calcolata, al gruppo admin con Ricalcola (v60, Luca
    30/10: «avevamo detto di tenerlo»). Col live ancora aperto lo fa il live stesso (live.cosa_fare → «controllo»)."""
    from handlers import log
    import congelamento as CG
    s = config.stagione()
    g = CG.giornata_di(s, d)
    ids = [p["espn_id"] for p in db.partite_nba(d, d) if p["stato"] == "STATUS_FINAL"]
    if not g or not ids:
        return "niente da controllare"
    prima = CG.righe(ids)
    await nba.scarica_tabellini(ids)
    cambi = CG.cambi(prima, CG.righe(ids))
    sch = CG.schierati(s, g["numero"])
    contano = {k: v for k, v in cambi.items() if k[1] in sch}
    from shared import regole as _r
    titolo = (f"{titolo}, notte del {d:%d/%m} (G{g['numero']})" if titolo
              else f"🔎 Primo controllo ({_r.orario('primo_controllo'):%H:%M}), notte del {d:%d/%m} (G{g['numero']})")
    if not contano:
        await log(bot, f"{titolo}: nessun tabellino cambiato tra gli schierati" + (f" ({len(cambi)} cambi di altri)" if cambi else ""))
        return "nessun cambio"
    righe = "\n".join(CG.riga_cambio(a, b) for a, b in sorted(contano.values(), key=lambda x: (x[1] or x[0])["nome"]))
    await log(bot, f"{titolo}: ESPN ha cambiato {len(contano)} tabellini di giocatori schierati:\n{righe}")
    if _calcolata(s, g["numero"]) and config.gruppo_audit():
        await bot.send_message(chat_id=config.gruppo_audit(), parse_mode="HTML",
                               text=f"<b>{titolo}</b>: ESPN ha cambiato {len(contano)} "
                                    f"{'tabellino' if len(contano) == 1 else 'tabellini'} di giocatori schierati:\n{righe}\n\n"
                                    f"I valori nuovi sono già nel database: ricalcola per aggiornare risultati e foglio. "
                                    f"Il controllo finale (con la verifica su Yahoo) è alle {_r.orario('controllo_notte'):%H:%M}.",
                               reply_markup=K([[B("🔄 Ricalcola", callback_data=f"rc:re:{g['numero']}")]]))
    return f"{len(contano)} cambi"


async def job_primo_controllo(context: ContextTypes.DEFAULT_TYPE):
    """11:06: il primo controllo dell'ultima notte per le giornate senza live aperto (il live lo fa alle 11:05)."""
    from handlers import log
    from zoneinfo import ZoneInfo
    import congelamento as CG
    import live
    if not config.snapshot_attivi():                  # fuori stagione non gira (v6.17.0, Luca 01/11)
        return
    d = datetime.now(ZoneInfo("Europe/Rome")).date() - timedelta(days=1)
    s = config.stagione()
    g = CG.giornata_di(s, d)
    if not g:
        return
    st = live.stato(s, g["numero"]) or {}
    if st.get("message_id") and not st.get("chiuso"):
        return                                          # live aperto: ci ha pensato lui alle 11:05
    try:
        await primo_controllo(context.bot, d)
    except Exception as err:
        logger.exception("Primo controllo %s", d)
        await log(context.bot, f"⚠️ Primo controllo della notte del {d:%d/%m} non riuscito ({e(str(err))[:200]})")


async def job_controllo_finale(context: ContextTypes.DEFAULT_TYPE):
    """20:00 (orari.controllo_notte): controllo finale della notte appena passata, poi è congelata (v58). Fuori
    stagione (fase senza snapshot, config.FASI_SNAPSHOT) non gira (v6.17.0)."""
    from handlers import log
    from zoneinfo import ZoneInfo
    if not config.snapshot_attivi():
        return
    d = datetime.now(ZoneInfo("Europe/Rome")).date() - timedelta(days=1)
    try:
        await controllo_notte(context.bot, d)
    except Exception as err:
        logger.exception("Controllo finale %s", d)
        await log(context.bot, f"⚠️ Controllo finale della notte del {d:%d/%m} non riuscito ({e(str(err))[:200]}): "
                               f"/controllo_notte {d:%d/%m} per rifarlo")


async def cb_controllo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """cn:ok:<id> (uguale su Yahoo) · cn:no:<id> (non corrisponde: tornano i valori di prima).
    Notti prima della stessa giornata, già congelate (niente salvato): cn:ag:<id> (su Yahoo è così: si salvano i valori
    di ESPN) · cn:la:<id> (si lascia com'è)."""
    from handlers import _chi, log
    import json
    import congelamento as CG
    from db import _COLONNE_TAB
    q = update.callback_query
    if not config.is_admin(update.effective_user.id):
        await q.answer("Solo admin.", show_alert=True)
        return
    _, azione, cid = q.data.split(":")
    c = db.q("SELECT * FROM lega_controlli_notte WHERE id = %s", (int(cid),), one=True)
    if not c or c["stato"] != ("da applicare" if azione in ("ag", "la") else "da verificare"):
        await q.answer("Già deciso." if not c or c["stato"] != "superato" else "Superata da una segnalazione più recente.",
                       show_alert=True)
        return
    ora = datetime.now(timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo("Europe/Rome"))
    prima = c["prima"] if isinstance(c["prima"], dict) else json.loads(c["prima"])
    dopo = c["dopo"] if isinstance(c["dopo"], dict) else json.loads(c["dopo"])
    from registro import segna_sync

    def scrivi(righe: dict):
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                for chiave, riga in righe.items():
                    pid, atleta = chiave.split("|", 1)
                    cur.execute("DELETE FROM nba_tabellini WHERE partita = %s AND atleta = %s", (pid, atleta))
                    if riga:
                        cur.execute(f"INSERT INTO nba_tabellini ({', '.join(_COLONNE_TAB)}) VALUES "
                                    f"({', '.join('%(' + k + ')s' for k in _COLONNE_TAB)})", riga)
                db.applica_correzioni(cur, list({k.split("|", 1)[0] for k in righe}))
    if azione == "ag":
        scrivi(dopo)
        db.q("UPDATE lega_controlli_notte SET stato = 'aggiornato' WHERE id = %s", (c["id"],))
        segna_sync(update.effective_user, "admin", "notte congelata aggiornata come Yahoo", oggetto=f"notte del {c['data_et']:%d/%m}",
                   dopo=f"{len(dopo)} tabellini come ESPN")
        await log(context.bot, f"✅ Notte del {c['data_et']:%d/%m} (congelata): su Yahoo è come ESPN, {_chi(update)} ha salvato "
                               f"i valori nuovi ({len(dopo)} tabellini)")
        nota = (f"\n\n✅ <i>Su Yahoo è così: valori nuovi salvati da {e(_chi_nome(update))} alle {ora:%H:%M}</i>"
                + ("\n<i>Ricalcola per aggiornare risultati e foglio.</i>" if c["giornata"] and _calcolata(config.stagione(), c["giornata"]) else ""))
    elif azione == "la":
        db.q("UPDATE lega_controlli_notte SET stato = 'lasciato' WHERE id = %s", (c["id"],))
        segna_sync(update.effective_user, "admin", "notte congelata lasciata com'era", oggetto=f"notte del {c['data_et']:%d/%m}")
        nota = f"\n\n❌ <i>Lasciata com'era da {e(_chi_nome(update))} alle {ora:%H:%M}</i>"
    elif azione == "ok":
        db.q("UPDATE lega_controlli_notte SET stato = 'uguale' WHERE id = %s", (c["id"],))
        segna_sync(update.effective_user, "admin", "controllo notte: uguale su Yahoo", oggetto=f"notte del {c['data_et']:%d/%m}",
                   dopo=f"{len(prima)} tabellini come ESPN")
        nota = f"\n\n✅ <i>Verificato uguale su Yahoo da {e(_chi_nome(update))} alle {ora:%H:%M}</i>"
    else:
        scrivi(prima)
        db.q("UPDATE lega_controlli_notte SET stato = 'tenuti_prima' WHERE id = %s", (c["id"],))
        segna_sync(update.effective_user, "admin", "controllo notte: non corrisponde a Yahoo", oggetto=f"notte del {c['data_et']:%d/%m}",
                   dopo=f"tornati i valori di prima per {len(prima)} tabellini")
        await log(context.bot, f"❌ Notte del {c['data_et']:%d/%m}: su Yahoo i cambi di ESPN non corrispondono, "
                               f"{_chi(update)} ha rimesso i valori di prima ({len(prima)} tabellini)")
        nota = (f"\n\n❌ <i>Non corrisponde a Yahoo: rimessi i valori di prima da {e(_chi_nome(update))} alle {ora:%H:%M}</i>"
                + ("\n<i>Ricalcola per aggiornare risultati e foglio.</i>" if c["giornata"] and _calcolata(config.stagione(), c["giornata"]) else ""))
    await q.answer("Fatto")
    tasti = None
    if azione != "la" and c["giornata"] and _calcolata(config.stagione(), c["giornata"]):
        tasti = K([[B("🔄 Ricalcola", callback_data=f"rc:re:{c['giornata']}")]])
    try:
        await q.edit_message_text(q.message.text_html + nota, parse_mode="HTML", reply_markup=tasti)
    except Exception as err:
        logger.info("Controllo notte, messaggio: %s", err)


async def cmd_controllo_notte(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/controllo_notte GG/MM (admin): rifà il controllo finale di una notte (riscarica anche se congelata)."""
    import congelamento as CG
    msg = update.effective_message
    if not config.is_admin(update.effective_user.id):
        await msg.reply_text("⛔ Solo admin.")
        return
    d = CG.leggi_data((context.args or [""])[0])
    if not d or d >= CG.oggi_et():
        await msg.reply_text("Uso: /controllo_notte GG/MM (una notte NBA già finita, es. /controllo_notte 29/10)")
        return
    await msg.reply_text(f"⏳ Controllo della notte del {d:%d/%m}…")
    from registro import segna_sync
    segna_sync(update.effective_user, "admin", "controllo notte rifatto", oggetto=f"notte del {d:%d/%m}")
    esito = await controllo_notte(context.bot, d, chi=f"/controllo_notte di {_chi_nome(update)}", user=update.effective_user)
    await msg.reply_text(f"✅ Notte del {d:%d/%m}: {esito}.")


async def _ricalcola(bot, s: str, n: int, chi: str, rispondi, user=None):
    g = db.giornata(s, n)
    if not g:
        await rispondi(f"Giornata {n} non trovata.")
        return
    motivo = None
    try:
        await nba.sincronizza(_giorni(g))
        import handlers_calcolo as hc
        await hc.aggiorna_tabellini()
        import congelamento
        fermo = congelamento.congelata(s, n)
        gia_calcolata = _calcolata(s, n)
        await _riscarica(g)                             # le notti congelate restano come sono (v58)
        motivo = pronta(s, g)
        if motivo:
            await rispondi(f"❌ Giornata {n} non ancora calcolabile: {motivo}. Quando è pronta: /ricalcola {n}")
            return
        esito = await esegui(bot, s, n, chi, user=user)
        if not gia_calcolata:                           # calcolata a mano prima delle 7:45: anche il secondo giro del tanking
            import tanking
            await tanking.manda_fine(bot, s, g)
        await rispondi(f"✅ Giornata {n} ricalcolata: proposta nuova nel gruppo admin ({esito})."
                       + (" Giornata congelata: coi tabellini che c'erano, niente riscaricato da ESPN." if fermo else ""))
    except Exception as err:
        logger.exception("Ricalcolo %s", n)
        await rispondi(f"⚠️ Ricalcolo della giornata {n} fallito: {err}. Riprova con /ricalcola {n}")


async def cmd_ricalcola(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/ricalcola N (admin)."""
    if not config.is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Solo admin.")
        return
    from shared import codici_giornata as CG          # v7.9.5: anche G12, P3
    n = CG.numero(context.args[0]) if context.args else None
    if n is None:
        await update.effective_message.reply_text("Uso: /ricalcola N (riscarica i tabellini della giornata N e ricalcola)")
        return
    from handlers import _chi
    msg = update.effective_message
    await msg.reply_text(f"⏳ Ricalcolo la giornata {n}: riscarico i tabellini (un secondo a partita)…")

    async def rispondi(t):
        await msg.reply_text(t)
    await _avvia(context, _ricalcola(context.bot, config.stagione(), n, f"/ricalcola di {_chi(update)}", rispondi,
                                     user=update.effective_user))


async def cmd_calcola(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/calcola [N] (admin, Luca 31/10): calcola subito, senza aspettare le 7:45, ma solo se tutte le partite NBA della
    giornata sono finite (pronta). Senza N l'ultima giornata iniziata e non ancora calcolata."""
    if not config.is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Solo admin.")
        return
    from handlers import _chi
    s = config.stagione()
    from shared import codici_giornata as CG
    _n = CG.numero((context.args or [""])[0])
    if _n is not None:
        n = _n
    else:
        da_fare = [g for g in db.giornate(s) if g["dal"] <= nba.oggi_et() and not _calcolata(s, g["numero"])]
        if not da_fare:
            await update.effective_message.reply_text("Nessuna giornata iniziata da calcolare. Per rifarne una: /ricalcola N")
            return
        n = da_fare[-1]["numero"]
    msg = update.effective_message
    await msg.reply_text(f"⏳ Giornata {n}: controllo che le partite NBA siano tutte finite, riscarico i tabellini e calcolo…")

    async def rispondi(t):
        await msg.reply_text(t)
    await _avvia(context, _ricalcola(context.bot, s, n, f"/calcola di {_chi(update)}", rispondi, user=update.effective_user))


async def cmd_ricontrolla(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/ricontrolla [GG/MM] (admin, Luca 31/10): ricontrolla subito i tabellini di una notte ancora aperta (fino al
    controllo finale delle 20), come il primo controllo delle 11:05. Senza data la notte appena passata."""
    import congelamento as CG
    import notte
    msg = update.effective_message
    if not config.is_admin(update.effective_user.id):
        await msg.reply_text("⛔ Solo admin.")
        return
    d = CG.leggi_data(context.args[0]) if context.args else notte.notte_di_default()
    if not d:
        await msg.reply_text("Uso: /ricontrolla [GG/MM] (senza data la notte appena passata)")
        return
    if CG.notte_congelata(d):
        await msg.reply_text(f"🧊 La notte del {d:%d/%m} è già chiusa dal controllo finale. Per ricontrollarla lo stesso, "
                             f"con la verifica su Yahoo: /controllo_notte {d:%d/%m}")
        return
    partite = db.partite_nba(d, d)
    aperte = [p for p in partite if p["stato"] not in STATI_CHIUSI]
    if not partite:
        await msg.reply_text(f"Nessuna partita NBA la notte del {d:%d/%m}.")
        return
    from handlers import _chi
    from registro import segna_sync
    segna_sync(update.effective_user, "admin", "notte ricontrollata a mano", oggetto=f"notte del {d:%d/%m}")
    await msg.reply_text(f"⏳ Ricontrollo la notte del {d:%d/%m}…"
                         + (f" ({len(aperte)} partite non ancora finite: controllo solo quelle finite)" if aperte else ""))
    esito = await primo_controllo(context.bot, d, titolo=f"🔎 Ricontrollo a mano di {_chi_nome(update)}")
    await msg.reply_text(f"✅ Notte del {d:%d/%m}: {esito}."
                         + (" I cambi degli schierati sono sul canale log e, se la giornata è calcolata, nel gruppo admin "
                            "col bottone Ricalcola." if esito.endswith("cambi") else ""))


async def _avvia(context, coro):
    app = getattr(context, "application", None)
    if app:
        app.create_task(coro)          # i tabellini si riscaricano in un minuto: il bot non si blocca
    else:
        await coro


def _chi_nome(update) -> str:
    u = update.effective_user
    return (u.full_name or u.first_name or str(u.id)) if u else "un admin"


async def cb_risultati(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not config.is_admin(update.effective_user.id):
        await q.answer("Solo admin.", show_alert=True)
        return
    from handlers import _chi, log
    parti = q.data.split(":")
    azione, n = parti[1], int(parti[2])
    s = config.stagione()
    lc = db.q("SELECT * FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (s, n), one=True)
    if azione == "ok":
        if not lc or lc["versione"] != int(parti[3]) or lc["stato"] != "da_convalidare":
            await q.answer("Questa proposta non è più valida (ricalcolata o già convalidata).", show_alert=True)
            return
        # v7.43.0 (Luca, 29/11): prima i quintetti controllati da un admin; se no l'elenco qui nel gruppo e, per
        # l'emergenza, «Convalida lo stesso» (sconsigliato)
        forza = len(parti) > 4 and parti[4] == "forza"
        manca = controlli_mancanti(s, n)
        if manca and not forza:
            await q.answer("Ci sono quintetti non controllati: vedi il messaggio qui sotto.")
            await context.bot.send_message(
                chat_id=q.message.chat_id, reply_to_message_id=q.message.message_id, allow_sending_without_reply=True,
                parse_mode="HTML",
                text=(f"⛔ <b>Giornata {n} non convalidata</b>: i quintetti di {len(manca)} squadre non sono ancora stati "
                      f"controllati da un admin:\n" + "\n".join(f"• {e(config.nome(t))}" for t in manca)
                      + "\n\nControllali su IPanchinari (/controllo_quintetto), poi premi di nuovo ✅ Convalida sulla proposta."
                      "\n\n<i>Convalidare senza controlli <b>non è consigliato</b>: le formazioni sbagliate restano nei "
                      "risultati ufficiali. Il bottone sotto è solo per l'emergenza.</i>"),
                reply_markup=K([[B("⚠️ Convalida lo stesso (sconsigliato)", callback_data=f"rc:ok:{n}:{lc['versione']}:forza")]]))
            return
        _rp = lc["risultati"] if isinstance(lc["risultati"], list) else __import__("json").loads(lc["risultati"])
        diff = R.differenze(s, n, _rp)                  # prima di sovrascrivere i risultati convalidati
        live_esiti_prima = None
        try:
            import live as _lv
            live_esiti_prima = _lv._esiti(s, n) or None    # chi vinceva nella convalida di prima, per l'avviso sul canale
        except Exception:
            ingoiato(dato=True)
        R.convalida(s, n, update.effective_user.id)
        from registro import segna_sync
        _nota_cup = None                                 # v7.13.0: la Quasi Cup della settimana nella nota
        try:
            _c = lc.get("cup")
            _c = __import__("json").loads(_c) if isinstance(_c, str) else _c
            if _c:
                _nota_cup = "Quasi Cup: " + "; ".join(
                    f"Q{r['turno']} {config.nome(r['casa'])} {testo_punti(r['punti_casa'])} – {testo_punti(r['punti_trasferta'])} "
                    f"{config.nome(r['trasferta'])}, vince {config.nome(r['casa'] if r['vince'] == 'casa' else r['trasferta'])}"
                    for r in _c)
        except Exception as err:
            logger.info("Nota della Quasi Cup nel registro G%s: %s", n, err)
        _senza = (f"convalidata SENZA i controlli dei quintetti di: {', '.join(config.nome(t) for t in manca)}" if manca else None)
        segna_sync(update.effective_user, "admin", "giornata convalidata", oggetto=f"giornata {n}",
                   prima=f"versione {lc['versione']} da convalidare", dopo="convalidata: risultati salvati",
                   nota="; ".join(x for x in (_senza, _nota_cup) if x) or None)
        await q.answer("Convalidata")
        import foglio
        esito = await foglio.aggiorna(s)
        try:                                             # canale: risultati definitivi, via il live (Luca, 23/10)
            import live
            esito += "; " + await live.pubblica_definitivo(context.bot, s, n, _chi_nome(update), prima=live_esiti_prima)
        except Exception as err:
            logger.warning("Risultati definitivi sul canale G%s: %s", n, err)
            esito += f"; ⚠️ risultati definitivi non pubblicati sul canale ({str(err)[:120]})"
        try:                                             # v7.10.0: fine della regular season → avviso agli admin
            import playoff as _po
            _ep = await _po.fine_regular_season(context.bot, s, n)
            _ep = "; ".join(x for x in (_ep, await _po.dopo_convalida(context.bot, s, n, prima=live_esiti_prima)) if x)
            if _ep:
                esito += "; " + _ep
        except Exception as err:
            logger.warning("Playoff alla convalida G%s: %s", n, err)
            esito += f"; ⚠️ playoff non aggiornati ({str(err)[:120]})"
        try:                                             # v7.9.0: Quasi Cup, il messaggio del turno diventa definitivo
            import cup as _cup
            _ec = await _cup.dopo_convalida(context.bot, s, n)
            if _ec:
                esito += "; " + _ec
        except Exception as err:
            logger.warning("Quasi Cup alla convalida G%s: %s", n, err)
            esito += f"; ⚠️ Quasi Cup non aggiornata sul canale ({str(err)[:120]})"
        try:                                             # v7.37.0: scenari di fine regular season sul canale (ultime 5)
            import scenari as _sc
            _es = await _sc.dopo_convalida(context.bot, s, n)
            if _es:
                esito += "; " + _es
        except Exception as err:
            logger.warning("Scenari alla convalida G%s: %s", n, err)
            esito += f"; ⚠️ scenari non pubblicati sul canale ({str(err)[:120]})"
        try:                                             # tanking parte 2, a consuntivo, al gruppo admin (v6.25.0)
            import tanking
            await tanking.manda_consuntivo(context.bot, s, n)
        except Exception as err:
            logger.warning("Tanking a consuntivo G%s: %s", n, err)
        ora = datetime.now(timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo("Europe/Rome"))
        try:
            await q.edit_message_reply_markup(reply_markup=None)
            await context.bot.send_message(chat_id=q.message.chat_id, reply_to_message_id=q.message.message_id,
                                           text=f"✅ Giornata {n} convalidata da {_chi(update)} alle {ora:%H:%M}: risultati salvati, {e(esito)}."
                                                + R.testo_differenze(diff),
                                           parse_mode="HTML")
        except Exception as err:
            logger.info("Messaggio di convalida: %s", err)
        await log(context.bot, f"✅ Giornata {n} convalidata da {_chi(update)} (versione {lc['versione']}); {e(esito)}"
                               + (f" ⚠️ {e(_senza)}" if manca else ""))
        return
    if azione == "re":
        await q.answer("Ricalcolo in corso…")
        # bottoni a risposta unica (Luca, 24 e 30/10): premuto Ricalcola, su qualsiasi messaggio (proposta compresa)
        # i bottoni spariscono subito e sotto resta chi l'ha avviato; la proposta nuova arriva a ricalcolo finito
        ora = datetime.now(timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo("Europe/Rome"))
        try:
            await q.edit_message_text(q.message.text_html + f"\n\n🔄 <i>Ricalcolo avviato da {e(_chi_nome(update))} alle {ora:%H:%M}</i>",
                                      parse_mode="HTML", reply_markup=None)
        except Exception as err:
            logger.info("Bottone Ricalcola: %s", err)

        async def rispondi(t):
            await context.bot.send_message(chat_id=q.message.chat_id, text=t)
        await _avvia(context, _ricalcola(context.bot, s, n, f"🔄 di {_chi(update)}", rispondi, user=update.effective_user))


async def cmd_dev_prova_calcolo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/dev_prova_calcolo GG/MM/AAAA GG/MM/AAAA (solo dev): prova del calcolo prima che si giochi.
    Gli accoppiamenti della prossima giornata, i quintetti di adesso e le panchine già mandate,
    sulle partite NBA vere dei giorni indicati (es. di marzo della stagione scorsa): tab «Calcolo G0»
    sul foglio e la proposta solo al dev, senza bottoni. Non salva niente nei risultati."""
    if not (config.dev_id() and update.effective_user.id == config.dev_id()):
        return
    import calendario as cal
    import handlers_calcolo as hc
    msg = update.effective_message
    try:
        from shared.date_comandi import leggi_data
        dal, al = [leggi_data(x) for x in (context.args or [])[:2]]
        if not dal or not al:
            raise ValueError("data")
        assert dal <= al <= dal + timedelta(days=4)
    except Exception:
        await msg.reply_text("Uso: /dev_prova_calcolo GG/MM/AAAA GG/MM/AAAA (da 1 a 5 giorni NBA già giocati, es. 01/03/2026 03/03/2026)")
        return
    s = config.stagione()
    vera = cal.corrente(s)
    if not vera:
        await msg.reply_text("Nessuna giornata nel calendario da cui prendere gli accoppiamenti.")
        return
    await msg.reply_text(f"⏳ Prova: accoppiamenti della giornata {vera['numero']}, notti NBA {dal:%d/%m}–{al:%d/%m}. "
                         "Scarico partite e tabellini (un secondo a partita)…")

    async def lavoro():
        try:
            await nba.sincronizza([dal + timedelta(days=i) for i in range((al - dal).days + 1)])
            await hc.aggiorna_tabellini(dal, al)
            stagione_nba = next((p["stagione"] for p in db.partite_nba(dal, al)), s)
            finta = {**vera, "numero": 0, "dal": dal, "al": al, "media": None, "media_file": [], "tipo": "regular"}
            c = R.calcola(s, 0, g=finta, sch=R.schieramenti_attuali(s, vera["numero"]), stagione_nba=stagione_nba,
                          partite=db.partite_giornata(s, vera["numero"]))
            foglio = await R.scrivi_foglio(c)
            await context.bot.send_message(chat_id=update.effective_chat.id, parse_mode="HTML",
                                           text="🧪 <b>PROVA</b> (niente è stato salvato)\n\n" + R.testo(c) + f"\n\n<i>{e(foglio)}</i>")
            import live
            await live.manda_anteprima(context.bot, update.effective_chat.id, c, datetime.now(timezone.utc))
        except Exception as err:
            logger.exception("Prova del calcolo")
            await context.bot.send_message(chat_id=update.effective_chat.id, text=f"⚠️ Prova fallita: {err}")
    await _avvia(context, lavoro())


async def cmd_live(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/update (admin; fino alla v6.19 era /live): il messaggio live della giornata in corso adesso, senza aspettare il giro.
    Se la giornata non è ancora iniziata, l'anteprima solo a chi lo chiede."""
    import live
    if not config.is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Solo admin.")
        return
    s = config.stagione()
    ora = datetime.now(timezone.utc)
    attive = live.giornate_attive(s, ora)
    msg = update.effective_message
    if not attive:
        import calendario as cal
        g = cal.corrente(s)
        if not g:
            await msg.reply_text("Nessuna giornata.")
            return
        c = live.calcolo(s, g["numero"])
        await live.manda_anteprima(context.bot, update.effective_chat.id, c, ora)
        return

    async def lavoro():
        for g in attive:
            g = {**g, "stagione": s}
            notte = next((d for d, inizio, fine in live.notti(g) if inizio <= ora < fine), None)
            try:
                esito = await live.aggiorna(context.bot, g, notte, ora)
                await context.bot.send_message(chat_id=update.effective_chat.id, text=f"🔴 Live G{g['numero']} aggiornato: {esito}")
            except Exception as err:
                await context.bot.send_message(chat_id=update.effective_chat.id, text=f"⚠️ Live G{g['numero']}: {err}")
    await _avvia(context, lavoro())


async def cmd_storico_calcolo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/storico_calcolo N (admin, v6.9.0): ogni versione calcolata della giornata e cosa cambia tra una e l'altra."""
    if not config.is_admin(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Solo admin.")
        return
    from shared import codici_giornata as CG
    n = CG.numero(context.args[0]) if context.args else None
    if n is None:
        await update.effective_message.reply_text("Uso: /storico_calcolo N (le versioni calcolate della giornata N)")
        return
    import live
    t = R.testo_storico(config.stagione(), n)
    for pezzo in live._pezzi(t):
        await update.effective_message.reply_text(pezzo, parse_mode="HTML")


def get_handlers() -> list:
    return [CommandHandler("ricalcola", cmd_ricalcola), CommandHandler("storico_calcolo", cmd_storico_calcolo),
            CommandHandler("calcola", cmd_calcola), CommandHandler("ricontrolla", cmd_ricontrolla), CommandHandler("dev_prova_calcolo", cmd_dev_prova_calcolo),
            CommandHandler("update", cmd_live), CommandHandler("controllo_notte", cmd_controllo_notte),
            CallbackQueryHandler(cb_controllo, pattern=r"^cn:(ok|no|ag|la):\d+$"),
            CallbackQueryHandler(cb_risultati, pattern=r"^rc:")]
