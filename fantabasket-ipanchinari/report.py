"""
/report_formazioni [N] (admin, v21): quintetti e panchine di tutte le squadre per una giornata, in un
file Markdown, coi problemi in evidenza. Senza N: la prossima giornata (quella delle panchine), o
quella in corso se non ce n'è una aperta. Prima della scadenza i quintetti sono quelli di adesso
(ipa_quintetto); a giornata chiusa le formazioni congelate (ipa_formazioni).

Per ogni giocatore: squadra NBA, partite nella giornata, stato degli infortunati (ultimo snapshot di
ESPN) e le note che contano per il calcolo: non più in squadra, ruolo cambiato, titolare anche in
panchina, senza id ESPN (0 punti), squadra NBA senza partite (a media), Out/Doubtful. In cima il
riepilogo: chi non ha mandato la panchina, chi non ha confermato il quintetto, quanti titolari
hanno problemi. Solo lettura.
"""
import asyncio
import io
import logging

from telegram import Update
from telegram.ext import CommandHandler, ContextTypes

import config
import db
from comune import GIORNI, ROMA, adesso, giornata_in_corso, ora, partite_squadre_nba, prossima_giornata, segno_stato
from shared import regole

logger = logging.getLogger(__name__)
RUOLI = ("PG", "SG", "SF", "PF", "C")
GRAVI = {"out", "suspension", "doubtful"}
DUBBI = {"questionable", "day-to-day"}


def _md(x) -> str:
    return str(x if x is not None else "").replace("|", "\\|").replace("\n", " ")


def _accoppiamenti(s: str, n: int) -> dict[str, tuple[str, bool]]:
    """{squadra: (avversaria, in casa)} dal calendario di loucabot, se c'è."""
    if not db.q("SELECT to_regclass('lega_partite') AS t", one=True)["t"]:
        return {}
    out = {}
    for p in db.q("SELECT casa, trasferta FROM lega_partite WHERE stagione = %s AND giornata = %s", (s, n), many=True) or []:
        out[p["casa"]] = (p["trasferta"], True)
        out[p["trasferta"]] = (p["casa"], False)
    return out


def scegli_giornata(n: int | None) -> dict | None:
    s = config.stagione()
    if n:
        return db.giornata(s, n)
    import comune
    return comune.panchine_bloccate(s) or prossima_giornata(s) or giornata_in_corso(s)   # in corso fino alle 6


class _Dati:
    """I dati comuni del report: partite NBA, nomi, squadre NBA, stati ESPN e id ESPN dei giocatori schierati."""

    def __init__(self, g: dict, tutti: set):
        self.partite = partite_squadre_nba(g)
        self.media = set(g.get("media") or [])
        self.nomi = db.nomi_giocatori(list(tutti))
        self.nba = db.squadre_nba_giocatori(list(tutti))
        self.st, self.quando = db.stati_espn(list(tutti))
        self.espn = {r["id"]: r["espn_id"] for r in db.q("SELECT id, espn_id FROM giocatori WHERE id = ANY(%s)", (list(tutti),),
                                                          many=True) or []} if tutti else {}

    def info(self, gid: int, rosa: dict) -> tuple[str, str, str, list[str], bool]:
        """(squadra NBA, partite, stato, note, grave)"""
        note, grave = [], False
        sq = self.nba.get(gid)
        mie = self.partite.get(sq, []) if sq else []
        giocabili = [x for x in mie if x["stato"] not in ("STATUS_POSTPONED", "STATUS_CANCELED")]
        if mie:
            part = ", ".join(f"{GIORNI[x['data_et'].weekday()]} {x['data_et'].day} {'vs' if x['in_casa'] else '@'} {x['avversario']}"
                             + (" (rinviata)" if x not in giocabili else "") for x in mie)
        else:
            part = "—"
            if sq:
                note.append("nessuna partita: media" if sq in self.media or not self.media else "nessuna partita")
        stato = (self.st.get(gid) or {}).get("stato") or ""
        if stato.strip().lower() in GRAVI:
            grave = True
        elif stato.strip().lower() in DUBBI:
            note.append("da seguire")
        if not self.espn.get(gid):
            grave = True
            note.append("senza id ESPN: 0 punti")
        if gid not in rosa:
            grave = True
            note.append("non più in squadra")
        return sq or "?", part, (segno_stato(stato).strip() if stato else "—"), note, grave


def _righe_titolari(D: _Dati, q: dict, righe_p: list, rosa: dict) -> tuple[list[str], int]:
    tab, prob = [], 0
    for ruolo in RUOLI:
        gid = q.get(ruolo)
        if not gid:
            prob += 1
            tab.append(f"| Q-{ruolo} | — | {ruolo} | | | | **posto vuoto: 0 punti** |")
            continue
        sq, part, stato, note, grave = D.info(gid, rosa)
        r_att = (rosa.get(gid) or {}).get("ruolo")
        if r_att and r_att != ruolo:
            note.append(f"ora è {r_att}")
            grave = True
        if any(r.get("giocatore_id") == gid for r in righe_p):
            note.append("anche in panchina (lì quella posizione vale 0, gli altri non scalano)")
        prob += grave or bool(note)
        tab.append(f"| Q-{ruolo} | {_md(D.nomi.get(gid, gid))} | {ruolo} | {sq} | {_md(part)} | {_md(stato)} | "
                   f"{_md('; '.join(note))} |")
    return tab, prob


def _righe_panchina(D: _Dati, p, righe_p: list, rosa: dict, titolari: set) -> tuple[list[str], int]:
    if not p:
        return ["| P | — | | | | | **panchina non mandata: niente supplementari** |"], 0
    tab, prob = [], 0
    for i, r in enumerate(righe_p, 1):
        gid = r.get("giocatore_id")
        if not gid:
            prob += 1
            tab.append(f"| P{i} | {_md(r.get('testo') or '?')} | | | | | **non abbinato** |")
            continue
        sq, part, stato, note, grave = D.info(gid, rosa)
        if gid in titolari:
            note.append("è anche titolare: tolto dalla panchina")
        prob += grave or bool(note)
        tab.append(f"| P{i} | {_md(D.nomi.get(gid, gid))} | {_md(r.get('ruolo') or (rosa.get(gid) or {}).get('ruolo') or '')} | "
                   f"{sq} | {_md(part)} | {_md(stato)} | {_md('; '.join(note))} |")
    if len(righe_p) != regole.giocatori_panchina():
        prob += 1
        tab.append(f"| | | | | | | **{len(righe_p)} panchinari invece di {regole.giocatori_panchina()}** |")
    return tab, prob


def _squadra(D: _Dati, t: dict, dati_t: tuple, c, av) -> tuple[str, list[str]]:
    """La riga del riepilogo e la sezione di una squadra."""
    q, p, righe_p, rosa = dati_t
    stato_q = "✅ confermato" if c and c["stato"] == "confermato" else ("✏️ modificato" if c else "— da controllare")
    avv = (f"{'vs' if av[1] else '@'} {config.nome(av[0])}") if av else "—"
    tit, prob_t = _righe_titolari(D, q, righe_p, rosa)
    pan, prob_p = _righe_panchina(D, p, righe_p, rosa, {v for v in q.values() if v})
    tab = ["| Posto | Giocatore | Ruolo | Squadra NBA | Partite | Stato | Note |", "|---|---|---|---|---|---|---|"] + tit + pan
    panca = ("❌ non mandata" if not p else ("⏰ in ritardo" if p.get("in_ritardo") else "🪑 mandata")
             + (f" ({ora(p.get('inviata'))})" if p and p.get("inviata") else ""))
    riga = f"| {_md(t['nome'])} | {_md(avv)} | {stato_q} | {panca} | {prob_t or ''} | {prob_p or ''} |"
    titolo = f"## {_md(t['nome'])}" + (f" ({_md(avv)})" if av else "")
    sezione = ["", titolo, "", f"Quintetto {stato_q} · panchina {panca}"
               + (f" · titolo «{_md(p['titolo'])}»" if p and p.get("titolo") else ""), ""] + tab
    return riga, sezione


def report(g: dict) -> str:
    """Il report delle formazioni della giornata, in Markdown. (v9.4.20: divisa in funzioni più piccole.)"""
    s, n = config.stagione(), g["numero"]
    chiusa = bool(db.stato_giornata(s, n)["chiusa"])
    conf, panche, acc = db.conferme(s, n), db.panchine(s, n), _accoppiamenti(s, n)
    from comune import in_gioco                   # v7.10.0: nelle giornate P solo chi gioca
    squadre = in_gioco(s, g)
    dati, tutti = {}, set()
    for t in squadre:
        q = db.formazione(s, n, t["id"]) if chiusa else db.quintetto(t["id"])
        p = panche.get(t["id"])
        righe_p = (p["righe"] if isinstance(p["righe"], list) else []) if p else []
        rosa = {x["id"]: x for x in db.roster(t["id"], s)}
        dati[t["id"]] = (q, p, righe_p, rosa)
        tutti |= {v for v in q.values() if v} | {r.get("giocatore_id") for r in righe_p if r.get("giocatore_id")}
    D = _Dati(g, tutti)
    righe = [f"# Formazioni della giornata {n} — stagione {s}", "",
             f"Scadenza: {ora(g.get('prima_partita'))} · giorni NBA {g['dal']:%d/%m}–{g['al']:%d/%m} · "
             f"{'**chiusa**: formazioni congelate (quelle del calcolo)' if chiusa else 'aperta: quintetti di adesso, possono ancora cambiare'}  ",
             f"Infortunati: ultimo snapshot ESPN {ora(D.quando) if D.quando else '— (nessuno)'} · prendono la media: "
             f"{', '.join(sorted(D.media)) or 'nessuna'}  ",
             f"Report del {adesso().astimezone(ROMA):%d/%m/%Y %H:%M} (ora italiana). Su Yahoo fa fede il quintetto vero: "
             "qui quello che sa il bot.", ""]
    _solo = db.solo_bot_in(g["dal"], g["al"])                      # v41: per loro fa fede il bot
    if _solo:
        righe[-1:-1] = [f"Squadre «solo bot» (fa fede il quintetto nel bot, non Yahoo): "
                        f"{', '.join(config.nome(t) for t in _solo)}  "]
    senza_p = [t["nome"] for t in squadre if not dati[t["id"]][1]]
    senza_c = [t["nome"] for t in squadre if t["id"] not in conf]
    riep = ["## Riepilogo", "",
            "| Squadra | Avversaria | Quintetto | Panchina | Titolari con problemi | Panchinari con problemi |",
            "|---|---|---|---|---|---|"]
    sezioni = []
    for t in squadre:
        riga, sezione = _squadra(D, t, dati[t["id"]], conf.get(t["id"]), acc.get(t["id"]))
        riep.append(riga)
        sezioni += sezione
    righe += [f"Panchine mancanti: **{len(senza_p)}**" + (f" — {_md(', '.join(senza_p))}" if senza_p else "") + "  ",
              f"Quintetti non confermati: **{len(senza_c)}**" + (f" — {_md(', '.join(senza_c))}" if senza_c else ""), ""]
    return "\n".join(righe + riep + sezioni) + "\n"


async def cmd_report_formazioni(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    if not config.is_admin(u.id):
        return
    msg = update.effective_message
    n = int(context.args[0].lstrip("Gg")) if context.args and context.args[0].lstrip("Gg").isdigit() else None
    g = scegli_giornata(n)
    if not g:
        await msg.reply_text("Nessuna giornata da mostrare (calendario non caricato?). Uso: /report_formazioni [N]")
        return
    testo = await asyncio.to_thread(report, g)     # tante query: in un thread, il bot resta libero
    nome = f"formazioni-G{g['numero']}-{adesso().astimezone(ROMA):%Y%m%d-%H%M}.md"
    await context.bot.send_document(chat_id=update.effective_chat.id, document=io.BytesIO(testo.encode("utf-8")),
                                    filename=nome, caption=f"🏀 Formazioni della giornata {g['numero']}: quintetti e panchine di tutte le squadre")


def get_handlers() -> list:
    return [CommandHandler("report_formazioni", cmd_report_formazioni)]
