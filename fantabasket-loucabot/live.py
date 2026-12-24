"""
Punteggi live (v18, deciso con Luca il 13-14/10): un messaggio sul canale principale per giornata,
pubblicato alla palla a due della prima partita e modificato ogni 5 minuti fino alle 2, poi ogni 10
(v6.15.0: frequenza(), /dev_live_frequenza), col calcolo intero
come quello definitivo (risultati.calcola: medie, media della stagione, FADD, bonus casa,
supplementari) sui tabellini live di ESPN. Sotto: risultati provvisori, da valutare e convalidare
da un admin, e l'ora dell'ultimo aggiornamento.

Quando: per ogni notte della giornata dalla prima partita della notte alle 8:00 (Roma) del mattino
dopo, alla frequenza di frequenza(); poi alle 11:05 (orari.primo_controllo) il primo controllo della notte, che la riscarica
(ESPN a volte riassegna le statistiche). Il job gira ogni minuto e decide lui (così il messaggio
esce al tipoff, non fino a 10 minuti dopo).

Cosa scarica a ogni aggiornamento: il tabellone ESPN della notte (una richiesta) e i tabellini
delle partite in corso, una alla volta con una pausa. Le partite finite si scaricano una volta
sola. I tabellini parziali si salvano senza segnare la partita come "con tabellino"
(db.salva_tabellino(..., finale=False)): a partita finita il tabellino definitivo si riscarica
comunque (qui, alle 7:45 o alle 8:30). Se ESPN risponde con un errore si salta il giro e si
riprova dopo 20 minuti, con una riga sul canale log (al massimo una all'ora).

Tabella lega_live: un messaggio per giornata (chat, id, ultimo aggiornamento, prossimo tentativo).
"""
import html
import logging
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import config
import db
import nba
import risultati as R
from numeri import testo as tp

logger = logging.getLogger(__name__)
ROMA = ZoneInfo("Europe/Rome")
OGNI = timedelta(minutes=10)
from shared import regole as _rg       # orari in settings.json («orari»), letti all'avvio
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log
FINE_NOTTE = _rg.orario("fine_live_notte")      # fine degli aggiornamenti della notte (mattino dopo, Roma)
# 5 minuti dopo il controllo dei tabellini (handlers_risultati.job_controllo)
ORA_CONTROLLO = _rg.orario("primo_controllo")     # 11:05: primo controllo della notte (v60; era 10:05)
DOPO_ERRORE = timedelta(minutes=10)      # v57: era 20
FINITE = ("STATUS_FINAL", "STATUS_POSTPONED", "STATUS_CANCELED")
NON_INIZIATE = ("STATUS_SCHEDULED", "STATUS_POSTPONED", "STATUS_CANCELED")


def e(x) -> str:
    return html.escape(str(x), quote=False)


def migra() -> None:
    db.q("""CREATE TABLE IF NOT EXISTS lega_live (
              stagione    TEXT NOT NULL,
              giornata    INT  NOT NULL,
              chat_id     BIGINT,
              message_id  BIGINT,
              aggiornato  TIMESTAMPTZ,
              prossimo    TIMESTAMPTZ,                   -- dopo un errore di ESPN: non prima di
              errore_log  TIMESTAMPTZ,                   -- ultimo errore scritto sul canale log
              PRIMARY KEY (stagione, giornata))""")
    # v37 (Luca, 23/10): alla convalida il live si chiude (niente più aggiornamenti; dalla v7.9.3 non si cancella: diventa il
    # tabellone convalidato) e sul
    # canale esce il messaggio dei risultati definitivi (definitivo_id: a una nuova convalida si modifica)
    db.q("ALTER TABLE lega_live ADD COLUMN IF NOT EXISTS chiuso TIMESTAMPTZ")
    db.q("ALTER TABLE lega_live ADD COLUMN IF NOT EXISTS definitivo_id BIGINT")
    # esiti al momento della pubblicazione: a una nuova convalida (ricalcolo dopo il controllo delle 10)
    # si confrontano e, se cambia chi vince, esce un messaggio in più (Luca, 23/10)
    db.q("ALTER TABLE lega_live ADD COLUMN IF NOT EXISTS esiti JSONB")
    # v6.15.0: frequenza del live, cambiata dal dev con /dev_live_frequenza (config/ è in sola lettura per loucabot)
    db.q("""CREATE TABLE IF NOT EXISTS louca_impostazioni (
              chiave     TEXT PRIMARY KEY,
              valore     TEXT NOT NULL,
              da         TEXT,
              aggiornato TIMESTAMPTZ NOT NULL DEFAULT NOW())""")


# ── frequenza del live (v6.15.0, Luca 31/10) ────────────────────────────────────
# Ogni 5 minuti finché qualcuno è sveglio, ogni 10 dalle 2 italiane al mattino (per non stressare ESPN).
# Si cambia dal bot col comando dev /dev_live_frequenza, senza riavvio; senza righe valgono questi default.
FREQUENZA = {"minuti": 5, "minuti_tardi": 10, "tardi_dalle": "02:00"}


def frequenza() -> dict:
    out = dict(FREQUENZA)
    try:
        for r in db.q("SELECT chiave, valore FROM louca_impostazioni WHERE chiave LIKE 'live_%%'", many=True) or []:
            k = r["chiave"][5:]
            if k in out:
                out[k] = int(r["valore"]) if k.startswith("minuti") else r["valore"]
    except Exception as err:                       # tabella non ancora creata o valore storto: i default
        logger.warning("Frequenza del live: %s", err)
    return out


def _ora(hhmm: str) -> time:
    h, m = str(hhmm).split(":")
    return time(int(h), int(m))


def intervallo(ora: datetime, f: dict | None = None) -> timedelta:
    """Ogni quanto aggiornare adesso: `minuti` fino a `tardi_dalle` (ora di Roma), poi `minuti_tardi` fino a
    mezzogiorno (il live della notte finisce al mattino)."""
    f = f or frequenza()
    t = ora.astimezone(ROMA).time()
    try:
        tardi = _ora(f["tardi_dalle"])
    except (ValueError, KeyError):
        tardi = _ora(FREQUENZA["tardi_dalle"])
    mezzogiorno = time(12, 0)
    se_tardi = (tardi <= t < mezzogiorno) if tardi < mezzogiorno else (t >= tardi or t < mezzogiorno)
    return timedelta(minutes=int(f["minuti_tardi"] if se_tardi else f["minuti"]))


def imposta_frequenza(minuti: int, minuti_tardi: int, tardi_dalle: str, chi: str) -> None:
    for k, v in (("minuti", minuti), ("minuti_tardi", minuti_tardi), ("tardi_dalle", tardi_dalle)):
        db.q("""INSERT INTO louca_impostazioni (chiave, valore, da) VALUES (%s, %s, %s)
                ON CONFLICT (chiave) DO UPDATE SET valore = EXCLUDED.valore, da = EXCLUDED.da, aggiornato = NOW()""",
             (f"live_{k}", str(v), chi))


MINUTI_MIN, MINUTI_MAX = 2, 30


def righe_stato_live(ora: datetime, f: dict | None = None) -> list[str]:
    """Per /dev_live_frequenza: per ogni live aperto l'ultimo aggiornamento, quanto è passato e il prossimo giro."""
    righe = db.q("SELECT giornata, aggiornato, prossimo FROM lega_live WHERE chiuso IS NULL ORDER BY giornata",
                 many=True) or []
    if not righe:
        return ["Nessun live aperto."]
    out = []
    for r in righe:
        if not r["aggiornato"]:
            out.append(f"G{r['giornata']}: mai aggiornato")
            continue
        passati = int((ora - r["aggiornato"]).total_seconds() // 60)
        prossimo = r["aggiornato"] + intervallo(ora, f)
        if r["prossimo"] and r["prossimo"] > prossimo:
            prossimo = r["prossimo"]                # dopo un errore di ESPN si aspetta di più
        riga = (f"G{r['giornata']}: ultimo aggiornamento alle {r['aggiornato'].astimezone(ROMA):%H:%M} del "
                f"{r['aggiornato'].astimezone(ROMA):%d/%m} ({passati} min fa)")
        if r["prossimo"] and r["prossimo"] > ora:
            riga += f", dopo un errore di ESPN riprova alle {r['prossimo'].astimezone(ROMA):%H:%M}"
        elif prossimo > ora:
            riga += f", prossimo giro verso le {prossimo.astimezone(ROMA):%H:%M} (se c'è una notte in corso)"
        out.append(riga)
    return out


async def cmd_dev_live_frequenza(update, context):
    """/dev_live_frequenza [MINUTI MINUTI_TARDI HH:MM] (dev): senza argomenti la frequenza di adesso; con tre
    argomenti la cambia (es. /dev_live_frequenza 5 10 02:00). Vale dal giro dopo, senza riavvio."""
    from handlers import _is_dev, log
    msg = update.effective_message
    if not _is_dev(update.effective_user.id):
        return
    f = frequenza()
    adesso = (f"ogni <b>{f['minuti']} minuti</b>, dalle {f['tardi_dalle']} (ora italiana) al mattino "
              f"ogni <b>{f['minuti_tardi']} minuti</b>")
    args = context.args or []
    if not args:
        await msg.reply_text(f"🔴 Live: {adesso}.\n" + "\n".join(righe_stato_live(datetime.now(timezone.utc), f))
                             + "\n\nPer cambiarla: /dev_live_frequenza MINUTI MINUTI_TARDI HH:MM "
                             f"(es. /dev_live_frequenza 5 10 02:00; minuti da {MINUTI_MIN} a {MINUTI_MAX})", parse_mode="HTML")
        return
    try:
        m, mt, hh = int(args[0]), int(args[1]), args[2]
        _ora(hh)
        if not (MINUTI_MIN <= m <= MINUTI_MAX and MINUTI_MIN <= mt <= MINUTI_MAX):
            raise ValueError
    except (ValueError, IndexError):
        await msg.reply_text(f"Uso: /dev_live_frequenza MINUTI MINUTI_TARDI HH:MM (es. 5 10 02:00; minuti da {MINUTI_MIN} "
                             f"a {MINUTI_MAX}). Senza argomenti la frequenza di adesso.")
        return
    hh = f"{_ora(hh):%H:%M}"
    chi = update.effective_user.full_name or str(update.effective_user.id)
    imposta_frequenza(m, mt, hh, chi)
    nuova = f"ogni {m} minuti, dalle {hh} ogni {mt}"
    await msg.reply_text(f"✅ Live: {nuova}. Vale dal prossimo giro.")
    await log(context.bot, f"🔴 Frequenza del live cambiata da {e(chi)}: {nuova}")


def stato(s: str, n: int) -> dict | None:
    return db.q("SELECT * FROM lega_live WHERE stagione = %s AND giornata = %s", (s, n), one=True)


def _salva(s: str, n: int, **campi) -> None:
    db.q("INSERT INTO lega_live (stagione, giornata) VALUES (%s, %s) ON CONFLICT DO NOTHING", (s, n))
    for k, v in campi.items():
        db.q(f"UPDATE lega_live SET {k} = %s WHERE stagione = %s AND giornata = %s", (v, s, n))


# ── quando ─────────────────────────────────────────────────────────────────────

def notti(g: dict) -> list[tuple[date, datetime, datetime]]:
    """[(giorno ET, prima partita della notte, fine degli aggiornamenti: 8:00 del mattino dopo)]."""
    out = {}
    for p in db.partite_nba(g["dal"], g["al"]):
        if p["stato"] in ("STATUS_POSTPONED", "STATUS_CANCELED") or not p["inizio"]:
            continue
        d = p["data_et"]
        out[d] = min(out.get(d, p["inizio"]), p["inizio"])
    return [(d, inizio, datetime.combine(d + timedelta(days=1), FINE_NOTTE, ROMA)) for d, inizio in sorted(out.items())]


def cosa_fare(g: dict, ora: datetime, st: dict | None) -> tuple[str | None, date | None]:
    """("live" | "controllo" | None, notte): se e quale aggiornamento fare adesso."""
    if st and st.get("prossimo") and ora < st["prossimo"]:
        return None, None
    ultimo = st.get("aggiornato") if st else None
    for d, inizio, fine in notti(g):
        if inizio <= ora < fine:
            if not st or not st.get("message_id") or not ultimo or ora - ultimo >= intervallo(ora) - timedelta(seconds=30):
                return "live", d
            return None, None
        controllo = datetime.combine(d + timedelta(days=1), ORA_CONTROLLO, ROMA)
        if controllo <= ora < controllo + OGNI and st and st.get("message_id") and (not ultimo or ultimo < controllo):
            return "controllo", d
    # v6.17.0 (Luca, 02/11): a giornata in corso, quando /notte passa alla notte dopo (mezzogiorno a New York) un
    # giro solo per la banda NBA, con le partite della notte che arriva e i loro orari (niente tabellini)
    if st and st.get("message_id"):
        for d, inizio, _f in notti(g):
            cambio = cambio_notte(d)
            if cambio <= ora < inizio and (not ultimo or ultimo < cambio):
                return "banda", None
    return None, None


def cambio_notte(d: date) -> datetime:
    """Da quando la notte d è «la notte» per /notte e per la banda del live: mezzogiorno del giorno d a New York
    (notte.notte_di_default; di solito le 18 italiane)."""
    return datetime.combine(d, time(12, 0), ZoneInfo("America/New_York"))


def notte_banda(g: dict, ora: datetime) -> date | None:
    """La notte da mostrare nella banda: quella di /notte (dal mezzogiorno di New York la notte che arriva), se è una
    notte della giornata; se no l'ultima iniziata (dopo l'ultima notte restano i suoi risultati)."""
    import notte
    giorni = notti(g)
    d = notte.notte_di_default(ora)
    if d in {x[0] for x in giorni}:
        return d
    iniziate = [x[0] for x in giorni if x[1] <= ora]
    return max(iniziate) if iniziate else None


def giornate_attive(s: str, ora: datetime) -> list[dict]:
    """Giornate iniziate e non finite da più di un giorno (dove può servire un aggiornamento), non
    convalidate: una giornata convalidata ha il messaggio dei definitivi e il live non c'è più (v54: /live
    ripubblicava il live della giornata appena convalidata)."""
    oggi = ora.astimezone(ZoneInfo("America/New_York")).date()
    chiuse = {r["giornata"] for r in db.q("SELECT giornata FROM lega_live WHERE stagione = %s AND chiuso IS NOT NULL",
                                          (s,), many=True) or []}
    return [g for g in db.giornate(s)
            if g.get("prima_partita") and g["prima_partita"] <= ora and g["al"] >= oggi - timedelta(days=2)
            and g["numero"] not in chiuse]


# ── dati ───────────────────────────────────────────────────────────────────────

async def scarica(g: dict, d: date, controllo: bool = False) -> dict:
    """Tabellone della notte d e tabellini: in corso (parziali), finite senza tabellino; con
    `controllo` riscarica le finite della notte (se la giornata non è già nel calcolo definitivo:
    lì ci pensa il controllo delle 10)."""
    r = await nba.sincronizza([d])
    if r["errori"]:
        raise RuntimeError("; ".join(r["errori"]))
    partite = [p for p in db.partite_nba(d, d) if p["espn_id"] in {x["espn_id"] for x in db.partite_nba(g["dal"], g["al"])}]
    in_corso = [p["espn_id"] for p in partite if p["stato"] not in FINITE and p["stato"] not in NON_INIZIATE]
    finite = [p["espn_id"] for p in partite if p["stato"] == "STATUS_FINAL" and (controllo or not p.get("tabellino"))]
    # primo controllo (11:05): la notte si riscarica sempre, anche a giornata calcolata
    errori = []
    import congelamento as CG
    prima = CG.righe(finite) if controllo else {}
    if in_corso:
        errori += (await nba.scarica_tabellini(in_corso, finale=False))["errori"]
    if finite:
        errori += (await nba.scarica_tabellini(finite))["errori"]
    # v57: una partita che non risponde non blocca il giro (le altre si aggiornano, quella al giro dopo)
    cambi = {}
    if controllo:
        cambi = CG.cambi(prima, CG.righe(finite))
    return {"in_corso": len(in_corso), "finite": len(finite), "cambi": cambi, "errori": errori}


def _righe(partite: list[str]) -> dict:
    """{(partita, atleta): (fantapunti, minuti, nome)} dei tabellini salvati."""
    if not partite:
        return {}
    return {(r["partita"], r["atleta"]): (float(r["fp"]), r["minuti"], r["nome"]) for r in db.q(
        "SELECT partita, atleta, fp, minuti, nome FROM nba_tabellini WHERE partita = ANY(%s)", (partite,), many=True) or []}


def testo_cambi(n: int, d: date, cambi: dict, c: dict) -> str | None:
    """Tabellini di giocatori schierati cambiati da ESPN dopo la notte, col dettaglio delle statistiche (v58)."""
    import congelamento as CG
    schierati = {x["atleta"] for sq in c["squadre"].values() for x in sq["quintetto"] + sq["panchina"] if x.get("atleta")}
    contano = {k: v for k, v in cambi.items() if k[1] in schierati}
    if not contano:
        return None
    righe = [CG.riga_cambio(a, b) for a, b in sorted(contano.values(), key=lambda x: (x[1] or x[0])["nome"])]
    from shared import regole as _r
    return (f"🔎 Live G{n}, primo controllo ({_r.orario('primo_controllo'):%H:%M}) sulla notte del {d:%d/%m}: ESPN ha cambiato {len(contano)} "
            f"{'tabellino' if len(contano) == 1 else 'tabellini'} di giocatori schierati (il messaggio live è già aggiornato):\n"
            + "\n".join(righe))


def calcolo(s: str, n: int) -> dict:
    """Il calcolo della giornata come quello definitivo: formazioni congelate (o i quintetti di
    adesso se IPanchinari non ha ancora chiuso la giornata) e panchine."""
    sch = None if R.giornata_chiusa(s, n) else R.schieramenti_attuali(s, n)
    return R.calcola(s, n, sch=sch)


def _da_giocare(c: dict, giocatori: list[dict]) -> tuple[int, int]:
    """(in campo adesso, ancora da giocare) tra i giocatori indicati: la loro squadra NBA sta
    giocando, o ha ancora una partita della giornata non iniziata (stanotte o nelle notti dopo)."""
    partite = db.partite_nba(c["giornata"]["dal"], c["giornata"]["al"])
    adesso = {sq for p in partite if p["stato"] not in FINITE and p["stato"] not in NON_INIZIATE for sq in (p["casa"], p["trasferta"])}
    dopo = {sq for p in partite if p["stato"] == "STATUS_SCHEDULED" for sq in (p["casa"], p["trasferta"])}
    live = poi = 0
    for x in giocatori:
        p = c["punti"].get(x.get("atleta")) or {}
        sq = p.get("squadra")
        if sq in adesso:
            live += 1
        elif sq in dopo:
            poi += 1
    return live, poi


def ancora_in_ballo(c: dict, giocatori: list[dict]) -> tuple[int, int, float]:
    """(devono giocare, devono rigiocare, punti fatti finora da chi deve rigiocare) tra i titolari
    indicati (Luca, 23/10): chi ha ancora una partita della giornata (in corso o da iniziare) e non ne
    ha ancora finita nessuna; chi ne ha già finita almeno una e ne ha un'altra, coi fantapunti che ha
    già fatto nella giornata (quelli in ballo: possono cambiare con la partita che gli resta)."""
    partite = db.partite_nba(c["giornata"]["dal"], c["giornata"]["al"])
    det = c.get("dettaglio") or {}
    notti, medie = det.get("notti") or {}, det.get("medie") or {}
    giocare = rigiocare = 0
    in_ballo = 0.0
    for x in giocatori:
        a = x.get("atleta")
        sq = (c["punti"].get(a) or {}).get("squadra")
        if not a or not sq:
            continue
        sue = [p for p in partite if sq in (p["casa"], p["trasferta"])]
        restano = [p for p in sue if p["stato"] not in FINITE]
        if not restano:
            continue
        finite = {p["data_et"] for p in sue if p["stato"] in FINITE}
        fatte = {d: fp for d, fp in (notti.get(a) or {}).items() if d in finite}
        if fatte:
            rigiocare += 1
            in_ballo += sum(float(fp or 0) for fp in fatte.values())
        else:
            giocare += 1
    _ = medie
    return giocare, rigiocare, round(in_ballo, 2)


def avvisi_brevi(c: dict) -> list[str]:
    """Gli avvisi del calcolo, una riga per squadra (per l'anteprima agli admin)."""
    import re
    per: dict[str, list[str]] = {}
    altri = []
    for a in c.get("avvisi") or []:
        nome, sep, resto = a.partition(": ")
        if not sep:
            altri.append(a)
            continue
        m = re.match(r"quintetto incompleto \(([^)]*)\)", resto)
        if m:
            posti = [x.strip() for x in m.group(1).split(",")]
            breve = "quintetto vuoto" if len(posti) == 5 else "manca " + ", ".join(x.replace("Q-", "") for x in posti)
        elif resto.startswith("panchina non mandata"):
            breve = "senza panchina"
        elif resto.startswith("senza id ESPN"):
            breve = resto.split(" (")[0]
        else:
            breve = resto
        per.setdefault(nome, []).append(breve)
    if not per and not altri:
        return ["", "✅ Nessun avviso: quintetti completi e panchine mandate."]
    out = ["", f"⚠️ <b>Avvisi del calcolo</b> ({len(per)} squadre)"]
    out += [f"• {e(n)}: {e('; '.join(v))}" for n, v in sorted(per.items())]
    out += [f"• {e(a)}" for a in altri]
    return out


MAX_DA_GIOCARE = 4      # con più di 4 dei 10 in campo ancora da giocare (o in campo) niente esito (Luca, 14/10)


LIMITE = 3900          # Telegram: 4096 caratteri per messaggio


async def manda_anteprima(bot, chat_id, c: dict, ora: datetime) -> None:
    """L'anteprima del messaggio live con gli avvisi del calcolo. Se insieme non ci stanno in un
    messaggio, gli avvisi vanno in un file .md sul canale log."""
    t = testo(c, ora, prova=True)
    av = avvisi_brevi(c)
    insieme = t + "\n" + "\n".join(av)
    if len(insieme) <= LIMITE:
        await bot.send_message(chat_id=chat_id, text=insieme, parse_mode="HTML")
        return
    import io
    import re
    canale = config.canale_log()
    nota = "\n\n⚠️ Gli avvisi del calcolo sono troppi per un messaggio: " + ("file sul canale log." if canale else "canale log non configurato.")
    await bot.send_message(chat_id=chat_id, text=t[:LIMITE - len(nota)] + nota, parse_mode="HTML")
    if canale:
        md = "\n".join(["# Avvisi del calcolo, giornata " + str(c["giornata"]["numero"]), ""]
                       + [html.unescape(re.sub(r"</?b>", "**", x)) for x in av if x])
        await bot.send_document(chat_id=canale, document=io.BytesIO(md.encode("utf-8")),
                                filename=f"avvisi-G{c['giornata']['numero']}.md",
                                caption=f"⚠️ Avvisi del calcolo, giornata {c['giornata']['numero']} (anteprima del live)")


def esito_live(r: dict, casa: str, tr: str) -> str:
    """L'esito del calcolo, "al momento": chi vince, coi supplementari se servono."""
    chi = e(casa if r["vince"] == "casa" else tr)
    if r["supplementari"] and not r["sc"]["panchina"] and not r["st"]["panchina"]:
        return f"al momento vince {chi} (nessuna delle due ha la panchina: niente supplementari)"
    if r["supplementari"]:
        return (f"al momento vince {chi} ai supplementari ({r['supplementari']}): "
                f"{tp(r['esito']['casa'])} – {tp(r['esito']['trasferta'])}")
    return f"al momento vince {chi}"


def testo(c: dict, ora: datetime, prova: bool = False, quale: str = "live") -> str:
    """quale: "live" (in corso) o "calcolata" (dopo il calcolo delle 7:45, in attesa della convalida)."""
    g = c["giornata"]
    righe = [f"🔴 <b>Giornata {g['numero']} · punteggi live</b> (provvisori)" if quale == "live" else
             f"⏳ <b>Giornata {g['numero']} · risultati calcolati, in attesa della convalida di un admin</b>", ""]
    for i, r in enumerate(c["risultati"]):
        if i:
            righe.append("")                       # una riga vuota tra una partita e l'altra (Luca, 20/10)
        casa, tr = config.nome(r["casa"]), config.nome(r["trasferta"])
        righe.append(f"<b>{e(casa)}</b> {tp(r['punti_casa'])} – {tp(r['punti_trasferta'])} <b>{e(tr)}</b>")
        lc, pc = _da_giocare(c, r["sc"]["titolari"])
        lt, pt = _da_giocare(c, r["st"]["titolari"])
        stato_g = []
        if lc or lt:
            stato_g.append(f"🏀 in campo {lc}–{lt}")
        mc, mt = a_media(c, r["sc"]["titolari"]), a_media(c, r["st"]["titolari"])
        if mc or mt:                               # chi prende la media (Luca, 23/10)
            stato_g.append(f"📈 prendono media {mc}–{mt}")
        # «⏳ da giocare» per squadra, per esteso, nelle righe sotto (Luca, 23/10)
        vuoti = [n for n, sq in ((casa, r["sc"]), (tr, r["st"])) if not any(x.get("atleta") for x in sq["titolari"])]
        if vuoti:                                  # senza giocatori non c'è niente da stimare
            pezzi = [f"⚠️ quintetto vuoto: {e(', '.join(vuoti))}"] + stato_g
        else:
            pezzi = ([] if lc + lt + pc + pt > MAX_DA_GIOCARE else [f"▶ {esito_live(r, casa, tr)}"]) + stato_g
        if pezzi:
            righe.append("   " + " · ".join(pezzi))
        # chi manca, per squadra e per esteso (Luca, 23/10): quanti devono ancora giocare, quanti
        # rigiocano (hanno già una partita finita) e quanti punti hanno fatto finora (quelli in ballo)
        for nome, sq in ((casa, r["sc"]), (tr, r["st"])):
            dg, dr, finora = ancora_in_ballo(c, sq["titolari"])
            if dg or dr:
                righe.append(f"   {e(nome)}: devono giocare {dg} · devono rigiocare {dr}"
                             + (f" (finora {tp(finora)})" if dr else ""))
    if quale == "calcolata":
        righe += ["", f"<i>Calcolati coi tabellini di ESPN e le regole del calcolo (bonus casa +{c['bonus']:g}, FADD, "
                      f"supplementari): diventano ufficiali quando un admin li convalida.</i>"]
    else:
        righe += ["", f"<i>Risultati provvisori, stimati sui tabellini live di ESPN con le regole del calcolo (bonus casa "
                      f"+{c['bonus']:g}, FADD, supplementari): li valuta e convalida un admin.\n"
                      f"Ultimo aggiornamento: {ora.astimezone(ROMA):%d/%m alle %H:%M}</i>"]
    if prova:
        righe.insert(0, "🧪 <b>PROVA</b> (non pubblicato sul canale)\n")
    return "\n".join(righe)


def a_media(c: dict, giocatori: list[dict]) -> int:
    """Quanti dei titolari indicati prendono la media (la loro squadra NBA non gioca nella giornata)."""
    return sum(1 for x in giocatori if x.get("atleta") and (c["punti"].get(x["atleta"]) or {}).get("come") == "media")


def stato_titolari(c: dict, giocatori: list[dict], partite: list[dict]) -> dict:
    """Per il tabellone: in campo adesso, da giocare (nessuna partita finita), da rigiocare (una finita e
    un'altra ancora) coi punti già fatti, a media; finito = nessuno ha più partite."""
    det = c.get("dettaglio") or {}
    notti_fp = det.get("notti") or {}
    campo = giocare = rigiocare = media = 0
    finora = 0.0
    for x in giocatori:
        a = x.get("atleta")
        p = (c["punti"].get(a) or {}) if a else {}
        if p.get("come") == "media":
            media += 1
            continue
        sq = p.get("squadra")
        if not a or not sq:
            continue
        sue = [q for q in partite if sq in (q["casa"], q["trasferta"])]
        if any(q["stato"] not in FINITE and q["stato"] not in NON_INIZIATE for q in sue):
            campo += 1
            continue
        if not any(q["stato"] not in FINITE for q in sue):
            continue
        finite = {q["data_et"] for q in sue if q["stato"] in FINITE}
        fatte = [float(fp or 0) for dd, fp in (notti_fp.get(a) or {}).items() if dd in finite]
        if fatte:
            rigiocare += 1
            finora += sum(fatte)
        else:
            giocare += 1
    return {"campo": campo, "giocare": giocare, "rigiocare": rigiocare, "media": media, "finora": tp(round(finora, 2)),
            "finito": campo + giocare + rigiocare == 0}


TEMPLATE = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "live.typ")


def _squadra_img(t: str) -> dict:
    import re
    from partita import _logo
    nome = config.nome(t)
    col = (config.squadra(t) or {}).get("colore_header") or ""
    return {"nome": nome, "iniziale": (nome[:1] or "?").upper(), "logo": _logo(t),
            "colore": col if re.fullmatch(r"#[0-9A-Fa-f]{6}", col) else "#5F01D1"}


def _quarto(periodo: int | None) -> str:
    p = int(periodo or 0)
    if p <= 4:
        return f"{max(p, 1)}° Q"
    return "OT" if p == 5 else f"{p - 4}° OT"


def stato_nba(p: dict) -> tuple[str, str]:
    """(stato, testo) di una partita NBA per la banda: stato «live», «finale» o «dopo» (non iniziata, rinviata)."""
    st, per = p.get("stato") or "", p.get("periodo")
    if st == "STATUS_FINAL":
        extra = "" if int(per or 4) <= 4 else (" · OT" if int(per) == 5 else f" · {int(per) - 4}OT")
        return "finale", "FINALE" + extra
    if st == "STATUS_POSTPONED":
        return "dopo", "RINVIATA"
    if st in ("STATUS_CANCELED", "STATUS_SUSPENDED"):
        return "dopo", "ANNULLATA" if st == "STATUS_CANCELED" else "SOSPESA"
    if st == "STATUS_SCHEDULED":
        return "dopo", f"{p['inizio'].astimezone(ROMA):%H:%M}"
    if st == "STATUS_HALFTIME":
        return "live", "INTERVALLO"
    if st == "STATUS_END_PERIOD":
        return "live", f"FINE {_quarto(per)}"
    orologio = p.get("orologio") or ""
    return "live", _quarto(per) + (f" · {orologio}" if orologio else "")


def banda_nba(d: date | None) -> list[dict]:
    """Le partite NBA vere della notte d per la banda in alto nel live (v6.13.0, Luca 31/10): tutte, anche quelle
    senza giocatori schierati, con punteggio, quarto e cronometro di ESPN; quelle in corso evidenziate."""
    if d is None:
        return []
    from shared import squadre_nba as SN
    out = []
    for p in db.partite_nba(d, d):
        stato, t = stato_nba(p)
        lati = {}
        for k in ("casa", "trasferta"):
            sq = SN.squadra(p[k]) or {"sigla": p[k], "colore": SN.GRIGIO, "logo": ""}
            lati[k] = {"sigla": sq["sigla"], "colore": sq["colore"], "logo": sq["logo"]}
        pc, pt = p.get("punti_casa"), p.get("punti_trasferta")
        out.append({"casa": lati["casa"], "tras": lati["trasferta"], "stato": stato, "testo": t,
                    "pc": "" if pc is None or stato == "dopo" else str(pc),
                    "pt": "" if pt is None or stato == "dopo" else str(pt)})
    return out


def colonne_banda(n: int) -> int:
    """Al massimo due righe da 8: 15 partite → 8 colonne, 10 → 5; mai meno di 5 (schede troppo larghe)."""
    return max(5, min(8, -(-n // 2) if n > 8 else n))


def dati_immagine(c: dict, ora: datetime) -> dict:
    """Il JSON per live.typ: una scheda per partita (Luca, 23/10)."""
    g = c["giornata"]
    partite = db.partite_nba(g["dal"], g["al"])
    iniziate = [dd for dd, inizio, _f in notti(g) if inizio <= ora]
    out = []
    for k, r in enumerate(c["risultati"], 1):
        casa, tr = config.nome(r["casa"]), config.nome(r["trasferta"])
        lc, pc = _da_giocare(c, r["sc"]["titolari"])
        lt, pt = _da_giocare(c, r["st"]["titolari"])
        vuoti = [n for n, sq in ((casa, r["sc"]), (tr, r["st"])) if not any(x.get("atleta") for x in sq["titolari"])]
        avanti, nota = "", ""
        if vuoti:
            nota = "QUINTETTO VUOTO: " + ", ".join(vuoti).upper()
        elif lc + lt + pc + pt > MAX_DA_GIOCARE:
            nota = f"HANNO GIOCATO IN MENO DI {10 - MAX_DA_GIOCARE}"
        else:
            avanti = r["vince"]
            if r["supplementari"] and not r["sc"]["panchina"] and not r["st"]["panchina"]:
                nota = "PARI · SENZA PANCHINE NIENTE SUPPL."
            elif r["supplementari"]:
                nota = f"SI VA AI SUPPL. · {tp(r['esito']['casa'])} – {tp(r['esito']['trasferta'])}"
        lati = []
        for t, sq, punti in ((r["casa"], r["sc"], r["punti_casa"]), (r["trasferta"], r["st"], r["punti_trasferta"])):
            lati.append({**_squadra_img(t), **stato_titolari(c, sq["titolari"], partite), "punti": tp(punti)})
        out.append({"k": k, "casa": lati[0], "tras": lati[1], "avanti": avanti, "nota": nota})
    nb = notte_banda(g, ora)
    banda = banda_nba(nb)
    d = {"n": g["numero"], "date": f"{g['dal']:%d/%m} – {g['al']:%d/%m}", "media_nba": media_nba(g),
         "nba": banda, "nba_colonne": colonne_banda(len(banda)), "nba_notte": f"{nb:%d/%m}" if nb else "",
         "notte": f"del {max(iniziate):%d/%m}" if iniziate else "",
         "ora": f"{ora.astimezone(ROMA):%H:%M}", "partite": out, "soglia": 10 - MAX_DA_GIOCARE,
         "bonus": f"{c['bonus']:g}"}
    if g.get("tipo") == "playoff":                     # v7.11.0: «P3 · Giornata 41», sopra ogni partita la serie
        try:
            import playoff as PO
            PO.titoli_live(g, d, c["risultati"])
        except Exception as err:
            logger.info("Titoli dei playoff nel live G%s: %s", g["numero"], err)
    return d


def dati_tabellone(s: str, g: dict, ora: datetime | None = None, turno: int | None = None) -> dict | None:
    """Il tabellone di /giornata e della prima pagina di /pdf_giornata (v6.23.0, Luca 04/11): come il live (stesso
    template), ma a giornata calcolata o convalidata in «modo finale» coi risultati (convalidati: quelli salvati in
    lega_risultati); a giornata in corso e non calcolata, il live. None se la giornata non è iniziata.
    Con `turno` (v7.9.1) le partite della Quasi NBA Cup della giornata (/giornata Q1): risultati da lega_cup."""
    d = _dati_tabellone(s, g, ora, turno)
    if d is not None and turno:
        from shared import quasi_cup as QC
        d.update({"titolo": f"Q{turno} · Giornata {g['numero']}", "cup": QC.TURNI[turno]})
        for p in d["partite"]:
            p["titolo"] = "FINALE" if turno == 2 else f"SEMIFINALE {p['k']}"
    return d


def _dati_tabellone(s: str, g: dict, ora: datetime | None, turno: int | None) -> dict | None:
    ora = ora or datetime.now(timezone.utc)
    n = g["numero"]
    r = db.q("SELECT stato, calcolato FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (s, n), one=True)
    if turno:
        import cup
        st_c = cup.stato_turno(s, turno, n)
        r = {"stato": st_c, "calcolato": (r or {}).get("calcolato")} if st_c else None
    if not r and not (g.get("prima_partita") and g["prima_partita"] <= ora):
        return None
    c = calcolo(s, n)
    if turno:
        c = {**c, "risultati": cup.completi(s, n, c["risultati"], anche_provvisori=True)}
    if not r:
        if turno:
            from shared import quasi_cup as QC
            st = QC.live(s, turno) or {}
        else:
            st = stato(s, n) or {}
        return dati_immagine(c, st.get("aggiornato") or ora)
    convalidata = r["stato"] == "convalidata"
    if turno:
        salvati = cup.salvati(s, turno) if convalidata else {}
    else:
        salvati = {x["casa"]: x for x in (db.q("""SELECT * FROM lega_risultati WHERE stagione = %s AND giornata = %s
                                                   AND convalidato IS NOT NULL""", (s, n), many=True) or [])} if convalidata else {}
    out = []
    for k, x in enumerate(c["risultati"], 1):
        sv = salvati.get(x["casa"])
        pc, pt = (sv["punti_casa"], sv["punti_trasferta"]) if sv else (x["punti_casa"], x["punti_trasferta"])
        vince = sv["vince"] if sv else x["vince"]
        if sv and sv.get("supp_casa") is not None:
            supp = (sv["supp_casa"], sv["supp_trasferta"])
        elif not sv and x.get("supplementari"):
            supp = tuple(x["esito"].get("punti_supplementari") or (None, None))
        else:
            supp = None
        nota = f"SUPPLEMENTARI · {tp(supp[0])} – {tp(supp[1])}" if supp and supp[0] is not None else ""
        lati = [{**_squadra_img(t), "punti": tp(p), "finito": True, "campo": 0, "giocare": 0, "rigiocare": 0, "finora": "",
                 "media": 0} for t, p in ((x["casa"], pc), (x["trasferta"], pt))]
        out.append({"k": k, "casa": lati[0], "tras": lati[1], "avanti": vince, "nota": nota})
    quando = r["calcolato"].astimezone(ROMA) if r.get("calcolato") else None
    return {"n": n, "date": f"{g['dal']:%d/%m} – {g['al']:%d/%m}", "media_nba": media_nba(g), "nba": [], "nba_colonne": 5, "nba_notte": "", "notte": "",
            "modo": "finale", "etichetta": "CONVALIDATA" if convalidata else "CALCOLATA · DA CONVALIDARE",
            "colore_stato": "#1B8A4B" if convalidata else "#B26A00",
            "ora_label": "CALCOLATA" if quando else "", "ora": f"{quando:%d/%m}" if quando else "",
            "partite": out, "soglia": 10 - MAX_DA_GIOCARE, "bonus": f"{c['bonus']:g}",
            "nota_finale": ("Risultati convalidati da un admin" if convalidata else
                            "Risultati calcolati, in attesa della convalida di un admin: possono ancora cambiare")
                           + f" · bonus casa +{c['bonus']:g} · in grassetto chi ha vinto · il dettaglio di ogni sfida con /partita"}


def media_nba(g: dict) -> str:
    """Le squadre NBA che prendono la media nella giornata (senza partite), come la fascia di /partita (v7.4.2)."""
    m = g.get("media") if g.get("media") is not None else (g.get("media_file") or [])
    return ", ".join(m) if m else ""


_AVVISO_FONT = {"fatto": False}


def font_emoji() -> bool:
    """C'è il font delle emoji a colori (fonts-noto-color-emoji nel Dockerfile)? Senza, nel tabellone quadratini."""
    import glob
    return bool(glob.glob("/usr/share/fonts/**/NotoColorEmoji*.ttf", recursive=True))


def immagine(d: dict) -> bytes:
    import json
    import typst
    return typst.compile(TEMPLATE, root="/", format="png", ppi=170, sys_inputs={"dati": json.dumps(d, ensure_ascii=False)})


# tempi larghi per mandare la foto (circa mezzo MB): coi default di python-telegram-bot, a volte, timeout
TEMPI = {"read_timeout": 60, "write_timeout": 60, "connect_timeout": 30}
# errori di Telegram per cui la foto non si può mettere al posto del messaggio di prima: solo allora se ne fa uno nuovo
DA_RIFARE = ("there is no media", "message to edit not found", "message can't be edited", "message_id_invalid",
             "wrong type of the web page content")


def _messaggio_da_rifare(err) -> bool:
    t = str(err).lower()
    return "not modified" not in t and any(x in t for x in DA_RIFARE)


def didascalia(c: dict, ora: datetime) -> str:
    return (f"🔴 <b>Giornata {c['giornata']['numero']} · live</b> · aggiornato alle {ora.astimezone(ROMA):%H:%M}\n"
            f"<i>Provvisori, li convalida un admin. Il testo completo: /live_results nel bot</i>")


# ── pubblicazione ──────────────────────────────────────────────────────────────

async def aggiorna(bot, g: dict, d: date | None, ora: datetime, controllo: bool = False, scarica_fn=None) -> str:
    """Scarica, calcola e pubblica (o modifica) il messaggio della giornata. L'esito in breve."""
    s, n = g["stagione"], g["numero"]
    canale = config.globali().get("main_channel_id")
    if not canale:
        return "canale principale non configurato (main_channel_id)"
    esito_scarico = None
    if d is not None:
        esito_scarico = await (scarica_fn or scarica)(g, d, controllo)
    if esito_scarico and esito_scarico.get("errori"):
        from handlers import log
        await log(bot, f"⚠️ Live G{n}: {len(esito_scarico['errori'])} tabellini non scaricati da ESPN "
                       f"({e('; '.join(esito_scarico['errori']))[:200]}): aggiornato con le altre partite, quelle al giro dopo")
    c = calcolo(s, n)
    if controllo and esito_scarico and esito_scarico.get("cambi"):
        riga = testo_cambi(n, d, esito_scarico["cambi"], c)
        if riga:
            from handlers import log
            await log(bot, riga)
            # giornata già calcolata (la notte era l'ultima): anche agli admin, col bottone Ricalcola (v58)
            if db.q("SELECT 1 AS x FROM lega_calcoli WHERE stagione = %s AND giornata = %s", (s, n), one=True) and config.gruppo_audit():
                from telegram import InlineKeyboardButton as _B, InlineKeyboardMarkup as _K
                await bot.send_message(chat_id=config.gruppo_audit(), text=riga.replace("🔎 Live", "🔎 <b>Live") .replace(":\n", "</b>:\n", 1)
                                       + "\n\nGiornata già calcolata: ricalcola per aggiornare risultati e foglio. "
                                         "Il controllo finale è alle 20.", parse_mode="HTML",
                                       reply_markup=_K([[_B("🔄 Ricalcola", callback_data=f"rc:re:{n}")]]))
    # sul canale un'immagine (live.typ) che si sostituisce a ogni aggiornamento (Luca, 23/10); il testo con /live_results
    import asyncio
    png = await asyncio.to_thread(immagine, dati_immagine(c, ora))
    if not _AVVISO_FONT["fatto"] and not font_emoji():      # una volta per avvio: il deploy non ha installato il font
        _AVVISO_FONT["fatto"] = True
        from handlers import log
        await log(bot, "⚠️ Live: manca il font delle emoji (fonts-noto-color-emoji), nel tabellone escono quadratini. "
                       "Ricostruire loucabot: docker compose up --build -d --force-recreate loucabot")
    cap = didascalia(c, ora)
    st = stato(s, n)
    nuovo = not (st and st.get("message_id"))
    if not nuovo:
        from telegram import InputMediaPhoto
        from telegram.error import NetworkError, TimedOut
        try:
            await bot.edit_message_media(chat_id=st["chat_id"], message_id=st["message_id"],
                                         media=InputMediaPhoto(png, caption=cap, parse_mode="HTML"), **TEMPI)
        except (TimedOut, NetworkError) as err:
            if "not modified" in str(err).lower():
                pass
            elif isinstance(err, TimedOut) or not _messaggio_da_rifare(err):
                # rete lenta o Telegram che non risponde: la foto può essere stata sostituita lo stesso, quindi
                # il messaggio NON si cancella; si salta il giro (v54: col timeout delle 2:15 del 26/10 cancellava
                # il live e ne mandava uno nuovo, rimasto orfano perché anche l'invio era andato in timeout)
                raise
            else:
                nuovo = True
        except Exception as err:
            if "not modified" not in str(err).lower():
                if not _messaggio_da_rifare(err):
                    raise
                nuovo = True
        if nuovo:
            # il messaggio di prima era di testo (live di prima della v53) o non c'è più: se ne manda uno nuovo
            logger.info("Live G%s: foto non sostituibile, ne mando una nuova", n)
            try:
                await bot.delete_message(chat_id=st["chat_id"], message_id=st["message_id"])
            except Exception:
                ingoiato()
    if nuovo:
        m = await bot.send_photo(chat_id=canale, photo=png, caption=cap, parse_mode="HTML", **TEMPI)
        _salva(s, n, chat_id=canale, message_id=m.message_id)
    _salva(s, n, aggiornato=ora, prossimo=None)
    try:                                                 # v7.9.0: la Quasi Cup, nello stesso giro (messaggio a parte)
        import cup as _cup
        c["cup"] = _cup.esiti(s, n, c["risultati"])
        await _cup.aggiorna_live(bot, s, n, c, ora)
    except Exception as err:                             # mai far saltare il live della giornata
        logger.warning("Quasi Cup live G%s: %s", n, err)
    return " · ".join(f"{config.nome(r['casa'])} {tp(r['punti_casa'])}–{tp(r['punti_trasferta'])} {config.nome(r['trasferta'])}"
                      for r in c["risultati"])


def _esiti(s: str, n: int) -> dict[str, dict]:
    """{casa: {vince, trasferta, punti}} dei risultati convalidati."""
    righe = db.q("""SELECT casa, trasferta, vince, punti_casa, punti_trasferta FROM lega_risultati
                    WHERE stagione = %s AND giornata = %s AND convalidato IS NOT NULL""", (s, n), many=True) or []
    return {r["casa"]: {"vince": r["vince"], "trasferta": r["trasferta"],
                        "punti": [float(r["punti_casa"] or 0), float(r["punti_trasferta"] or 0)]} for r in righe}


def statistiche_giornata(s: str, g: dict, c: dict | None = None) -> list[str]:
    """In fondo ai risultati definitivi (Luca, 25/10): miglior e peggior punteggio; ⭐ i punti che hanno contato
    più alti (chi gioca più partite conta per la media: quel valore); 💥 la miglior singola partita tra chi ha
    contato, se è un altro (l'exploit annacquato dalla media); 👀 il migliore tra tutti quelli a roster (stessa
    regola), se non è ⭐. Chi prende la media non conta; sempre con la squadra del fanta."""
    import calcolo as CA
    n = g["numero"]
    ris = db.q("""SELECT casa, trasferta, punti_casa, punti_trasferta FROM lega_risultati
                  WHERE stagione = %s AND giornata = %s AND convalidato IS NOT NULL""", (s, n), many=True) or []
    if not ris:
        return []
    punti = [(r["casa"], float(r["punti_casa"] or 0)) for r in ris] + [(r["trasferta"], float(r["punti_trasferta"] or 0)) for r in ris]
    alto, basso = max(punti, key=lambda x: x[1]), min(punti, key=lambda x: x[1])
    out = ["", "📊 <b>In questa giornata</b>",
           f"🔝 Miglior punteggio: <b>{e(config.nome(alto[0]))}</b> {tp(alto[1])} · 🔻 peggiore: {e(config.nome(basso[0]))} {tp(basso[1])}"]
    c = c or R.calcola(s, n)
    notti = (c.get("dettaglio") or {}).get("notti") or {}
    contati = {}                                  # atleta → (valore contato, squadra, nome)
    for r in c["risultati"]:
        for t, sq in ((r["casa"], r["sc"]), (r["trasferta"], r["st"])):
            usati = list(sq["titolari"]) + (list(sq["panchina"][:r["supplementari"]]) if r["supplementari"] else [])
            for x in usati:
                a = x.get("atleta")
                if a and x.get("come") != "media" and x.get("fp") is not None:
                    if a not in contati or float(x["fp"]) > contati[a][0]:
                        contati[a] = (float(x["fp"]), t, x.get("nome") or a)
    if contati:
        a1, (v1, t1, n1) = max(contati.items(), key=lambda kv: kv[1][0])
        out.append(f"⭐ {e(n1)} ({e(config.nome(t1))}) <b>{tp(v1)}</b>")
        singole = [(float(fp), a, d) for a in contati for d, fp in (notti.get(a) or {}).items() if fp is not None]
        if singole:
            fp2, a2, d2 = max(singole)
            if a2 != a1 and fp2 > contati[a2][0] + 0.001:
                altre = [tp(float(v)) for d, v in sorted((notti.get(a2) or {}).items()) if d != d2]
                out.append(f"💥 {e(contati[a2][2])} ({e(config.nome(contati[a2][1]))}) <b>{tp(fp2)}</b> in una partita"
                           + (f", poi {', '.join(altre)}" if altre else "") + f": contati {tp(contati[a2][0])}")
        # il migliore tra tutti quelli a roster, con la stessa regola (media delle sue partite nella giornata)
        righe = db.q("""SELECT t.atleta, t.nome, t.fp, t.minuti, t.giocato, c.team_id FROM nba_tabellini t
                        JOIN nba_partite p ON p.espn_id = t.partita
                        JOIN giocatori gi ON gi.espn_id = t.atleta
                        JOIN contratti c ON c.giocatore_id = gi.id AND c.attivo
                        WHERE p.data_et BETWEEN %s AND %s AND p.tipo = ANY(%s)""",
                     (g["dal"], g["al"], [2, 3, 5]), many=True) or []
        per = {}
        for r in righe:
            if CA.conta(r):
                per.setdefault(r["atleta"], [r["nome"], r["team_id"], []])[2].append(float(r["fp"]))
        if per:
            a3, (n3, t3, fps) = max(per.items(), key=lambda kv: sum(kv[1][2]) / len(kv[1][2]))
            m3 = sum(fps) / len(fps)
            if a3 != a1 and m3 > v1 + 0.001:
                out.append(f"👀 {e(n3)} ({e(config.nome(t3))}) <b>{tp(CA.ottavi(m3))}</b>"
                           + (f" ({len(fps)} partite)" if len(fps) > 1 else "") + (", non ha contato" if a3 not in contati else ""))
    return out


def testo_definitivo(s: str, g: dict, chi: str, quando: datetime, aggiornato: bool = False) -> str:
    """Il messaggio sul canale principale coi risultati convalidati (Luca, 23/10)."""
    from handlers import riga_partita
    righe = [f"🏁 <b>Giornata {g['numero']} · risultati definitivi</b> · notti {g['dal']:%d/%m}–{g['al']:%d/%m}", ""]
    for i, p in enumerate(db.partite_giornata(s, g["numero"])):
        if i:
            righe.append("")
        righe.append(riga_partita(s, g["numero"], p))
    try:
        righe += statistiche_giornata(s, g)
    except Exception as err:                      # le statistiche non devono mai fermare i risultati
        logger.warning("Statistiche della giornata %s: %s", g["numero"], err)
    righe += ["", f"<i>{'🔄 Aggiornati dopo il ricontrollo dei tabellini' if aggiornato else 'Convalidati'} da {e(chi)} "
                  f"il {quando.astimezone(ROMA):%d/%m alle %H:%M}. Dettagli: /giornata {g['numero']}</i>"]
    return "\n".join(righe)


async def pubblica_definitivo(bot, s: str, n: int, chi: str, quando: datetime | None = None,
                              prima: dict | None = None) -> str:
    """Alla convalida: messaggio dei risultati definitivi sul canale principale (a una nuova convalida
    si modifica lo stesso) e il messaggio live che diventa il tabellone convalidato (v7.9.3: non si cancella più);
    da lì il live non si aggiorna più.
    Restituisce una riga di esito."""
    quando = quando or datetime.now(timezone.utc)
    migra()                                              # colonne nuove anche se il bot non è ripartito
    canale = config.globali().get("main_channel_id")
    g = db.giornata(s, n)
    st = stato(s, n) or {}
    esito = []
    nuovi = _esiti(s, n)
    vecchi = st.get("esiti") or {}
    if isinstance(vecchi, str):
        import json
        vecchi = json.loads(vecchi)
    if not vecchi and prima:                             # convalida di prima senza esiti salvati: quelli letti prima della convalida
        vecchi = prima
    if canale and g:
        t = testo_definitivo(s, g, chi, quando, aggiornato=bool(st.get("definitivo_id")))
        fatto = False
        if st.get("definitivo_id"):
            try:
                await bot.edit_message_text(chat_id=canale, message_id=st["definitivo_id"], text=t, parse_mode="HTML")
                fatto = True
            except Exception as err:
                fatto = "not modified" in str(err).lower()
        if not fatto:
            m = await bot.send_message(chat_id=canale, text=t, parse_mode="HTML")
            _salva(s, n, definitivo_id=m.message_id)
        esito.append("risultati definitivi sul canale" + (" (aggiornati)" if fatto else ""))
        # nuova convalida: se cambia chi vince una partita, un messaggio in più (il resto solo modificato)
        cambiati = [(c, v, nuovi[c]) for c, v in vecchi.items() if c in nuovi and v.get("vince") != nuovi[c]["vince"]]
        if cambiati:
            righe = [f"⚠️ <b>Giornata {n}: cambia un risultato</b> dopo il ricontrollo dei tabellini ESPN", ""]
            for c, _v, nv in cambiati:
                vince = c if nv["vince"] == "casa" else nv["trasferta"]
                perde = nv["trasferta"] if nv["vince"] == "casa" else c
                righe.append(f"• Ora vince <b>{e(config.nome(vince))}</b> su {e(config.nome(perde))} "
                             f"({tp(nv['punti'][0])} – {tp(nv['punti'][1])})")
            righe += ["", "<i>Il messaggio dei risultati definitivi qui sopra è aggiornato.</i>"]
            try:
                await bot.send_message(chat_id=canale, text="\n".join(righe), parse_mode="HTML",
                                       reply_to_message_id=st.get("definitivo_id") or None)
            except Exception as err:
                logger.warning("Avviso esito cambiato G%s: %s", n, err)
            esito.append(f"{len(cambiati)} esiti cambiati: avviso sul canale")
    # v7.9.3 (Luca, 14/11): il live non si cancella più; resta sul canale e diventa il tabellone della giornata
    # convalidata (lo stesso di /giornata), con la convalida nella didascalia. A ogni nuova convalida si rifà.
    if st.get("message_id") and g:
        try:
            import asyncio
            from telegram import InputMediaPhoto
            tab = await asyncio.to_thread(dati_tabellone, s, {**g, "stagione": s}, quando)
            png = await asyncio.to_thread(immagine, tab)
            cap = (f"✅ <b>Giornata {n} · convalidata</b> da {e(chi)} il {quando.astimezone(ROMA):%d/%m alle %H:%M}\n"
                   f"<i>Risultati definitivi. Il dettaglio di ogni sfida: /partita</i>")
            await bot.edit_message_media(chat_id=st["chat_id"], message_id=st["message_id"],
                                         media=InputMediaPhoto(png, caption=cap, parse_mode="HTML"), **TEMPI)
            esito.append("live segnato come convalidato")
        except Exception as err:
            if "not modified" in str(err).lower():
                esito.append("live segnato come convalidato")
            else:
                logger.info("Live G%s: non segnato come convalidato (%s)", n, err)
                esito.append(f"live non aggiornato ({str(err)[:80]})")
    import json
    _salva(s, n, chiuso=quando, esiti=json.dumps(nuovi))
    return ", ".join(esito) or "niente da pubblicare (manca main_channel_id)"


async def tick(bot, ora: datetime | None = None, scarica_fn=None) -> list[str]:
    """Un giro del job: per ogni giornata attiva l'aggiornamento che serve adesso."""
    from handlers import log
    ora = ora or datetime.now(timezone.utc)
    s = config.stagione()
    fatti = []
    for g in giornate_attive(s, ora):
        g = {**g, "stagione": s}
        st = stato(s, g["numero"])
        if st and st.get("chiuso"):                        # giornata convalidata: il live non c'è più
            continue
        quale, d = cosa_fare(g, ora, st)
        if not quale:
            continue
        try:
            fatti.append(await aggiorna(bot, g, d, ora, controllo=quale == "controllo", scarica_fn=scarica_fn))
            if quale != "banda" and (quale == "controllo" or not st or not st.get("message_id")):
                await log(bot, f"🔴 Live G{g['numero']}: " + ("pubblicato sul canale" if quale == "live" else
                                                              "aggiornamento delle 10 dopo il controllo dei tabellini"))
        except Exception as err:
            logger.warning("Live G%s: %s", g["numero"], err)
            _salva(s, g["numero"], prossimo=ora + DOPO_ERRORE, errore_log=ora)
            # v57: a ogni giro saltato (prima una riga all'ora: i salti dopo la prima non si vedevano)
            await log(bot, f"⚠️ Live G{g['numero']}: aggiornamento saltato ({e(str(err))[:200]}), "
                           f"riprovo fra {int(DOPO_ERRORE.total_seconds() // 60)} minuti")
    return fatti


async def job_live(context):
    try:
        await tick(context.bot)
    except Exception as err:
        logger.exception("job_live: %s", err)


# ── /live_results ──────────────────────────────────────────────────────────────

def _pezzi(t: str, limite: int = LIMITE) -> list[str]:
    """Il testo in più messaggi, tagliando tra una partita e l'altra (riga vuota)."""
    out, cur = [], ""
    for blocco in t.split("\n\n"):
        if cur and len(cur) + 2 + len(blocco) > limite:
            out.append(cur)
            cur = blocco
        else:
            cur = f"{cur}\n\n{blocco}" if cur else blocco
    if cur:
        out.append(cur)
    return [x[:4096] for x in out]


def giornata_live(s: str, n: int | None = None) -> dict | None:
    """La giornata del live: quella chiesta, o quella col live aperto più recente, o la giornata in corso."""
    if n:
        return db.giornata(s, n)
    r = db.q("SELECT giornata FROM lega_live WHERE stagione = %s AND message_id IS NOT NULL AND chiuso IS NULL "
             "ORDER BY giornata DESC LIMIT 1", (s,), one=True)
    if r:
        return db.giornata(s, r["giornata"])
    import calendario
    return calendario.da_mostrare(s)


async def cmd_live_img(update, context):
    """/live [N] (per tutti, v6.20.0, Luca 04/11): l'immagine del live a chi la chiede, coi dati già scaricati (non
    riscarica niente); la giornata con le stesse regole di /live_results."""
    import asyncio
    msg = update.effective_message
    s = config.stagione()
    import cup
    turno, _resto = cup.leggi_turno(context.args)
    if turno:                                         # v7.9.1: /live Q1, Q2: l'immagine della Quasi NBA Cup
        from shared import quasi_cup as QC
        await QC.cmd_quasi_cup(update, context)
        return
    from shared import codici_giornata as CG
    n = next((CG.numero(x) for x in (context.args or []) if CG.numero(x) is not None), None)
    g = giornata_live(s, n)
    if not g:
        await msg.reply_text("Nessuna giornata da mostrare." if not n else f"La giornata {n} non c'è.")
        return
    st = stato(s, g["numero"]) or {}
    if st.get("chiuso"):
        await msg.reply_text(f"La giornata {g['numero']} è già convalidata: i risultati definitivi con /giornata {g['numero']}.")
        return
    if g["dal"] > datetime.now(nba.ET).date() and not st.get("message_id"):
        await msg.reply_text(f"La giornata {g['numero']} non è ancora iniziata.")
        return
    ora = st.get("aggiornato") or datetime.now(timezone.utc)
    c = await asyncio.to_thread(calcolo, s, g["numero"])
    png = await asyncio.to_thread(immagine, dati_immagine(c, ora))
    await msg.reply_photo(png, caption=didascalia(c, ora), parse_mode="HTML", **TEMPI)


async def cmd_live_results(update, context):
    """/live_results [N]: il testo completo del live (anche lungo, in più messaggi), dai tabellini già scaricati."""
    import asyncio
    msg = update.effective_message
    s = config.stagione()
    from shared import codici_giornata as CG
    n = next((CG.numero(x) for x in (context.args or []) if CG.numero(x) is not None), None)
    g = giornata_live(s, n)
    if not g:
        await msg.reply_text("Nessuna giornata da mostrare." if not n else f"La giornata {n} non c'è.")
        return
    st = stato(s, g["numero"]) or {}
    if st.get("chiuso"):
        await msg.reply_text(f"La giornata {g['numero']} è già convalidata: i risultati definitivi con /giornata {g['numero']}.")
        return
    if g["dal"] > datetime.now(nba.ET).date() and not st.get("message_id"):
        await msg.reply_text(f"La giornata {g['numero']} non è ancora iniziata.")
        return
    c = await asyncio.to_thread(calcolo, s, g["numero"])
    ora = st.get("aggiornato") or datetime.now(timezone.utc)
    for pezzo in _pezzi(testo(c, ora)):
        await msg.reply_text(pezzo, parse_mode="HTML")
