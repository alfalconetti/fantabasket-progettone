"""
🎰 Totofantabasket (v8.16.0, Luca 11/12; mockup approvato): il Totocalcio delle 12 partite di una giornata del fanta.

- **Colonna secca**: 1 o 2 per ognuna delle 12 partite, anche la propria (niente probabilità di /xpartita, niente
  «tutte favorite», Luca). Più colonne per giornata (`toto.max_colonne`), ognuna costa `toto.costo` fantasoldi dal
  saldo delle Fantaschedine (giochi_fs_movimenti, tipo «toto»). Si gioca fino alla prima palla a due della giornata.
- **Montepremi comune**, niente banco: la raccolta della giornata va per `toto.parte_12` a chi fa 12, `toto.parte_11`
  a chi fa 11, `toto.parte_10` a chi fa 10 (come il Totocalcio classico, che dava metà al 13 e metà al 12, con una
  fascia in più perché le colonne sono poche), diviso in parti uguali tra le colonne della fascia. Una fascia senza
  vincitori passa alla stessa fascia della giornata dopo (il jackpot).
- **Pagamento** alla convalida di tutte e 12 le partite (lega_risultati). `paga` rifà ogni volta i conti della
  stagione in ordine di giornata (jackpot compresi): se una giornata viene ricalcolata, le differenze vanno nel saldo
  (tipo «toto_correzione»), anche sotto zero.
- **Nel gruppo**: la mattina del primo giorno della giornata (orari.quote_gruppo) montepremi e jackpot; alla
  convalida la colonna giusta, chi ha fatto 12, 11 e 10 e quanto prende.
- **Promemoria in privato** la stessa mattina a chi non ha ancora una colonna; si spegne con /promemoria (tabella
  giochi_promemoria, generica: varrà anche per il gioco giornaliero).
"""
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup
from telegram.ext import CallbackQueryHandler, CommandHandler

import config
import db
import schedine as SC
from shared import schedine_regole as SR

logger = logging.getLogger(__name__)
ROMA = ZoneInfo("Europe/Rome")
FASCE = (12, 11, 10)
PROMEMORIA = {"totofantabasket": "🎰 Totofantabasket (la mattina del primo giorno di giornata)"}
ALIAS = {"toto": "totofantabasket", "totobasket": "totofantabasket", "totofantabasket": "totofantabasket"}
SI, NO = ("sì", "si", "on", "1", "attivo"), ("no", "off", "0", "spento")
e = SC.e
_fs, _q = SC._fs, SC._q


def _ora() -> datetime:
    return datetime.now(timezone.utc)


def migra() -> None:
    db.q("""CREATE TABLE IF NOT EXISTS giochi_toto_colonne (
            id          BIGSERIAL PRIMARY KEY,
            stagione    TEXT NOT NULL,
            giornata    INT NOT NULL,
            uid         BIGINT NOT NULL,
            team_id     TEXT,
            scelte      TEXT NOT NULL,                  -- «121121…», nell'ordine delle partite (lega_partite.id)
            costo       NUMERIC(10, 2) NOT NULL,
            creata      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            giuste      INT,
            vincita     NUMERIC(10, 2) NOT NULL DEFAULT 0)""")
    db.q("CREATE INDEX IF NOT EXISTS giochi_toto_colonne_g ON giochi_toto_colonne (stagione, giornata)")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_toto_bozze (
            uid         BIGINT PRIMARY KEY,
            stagione    TEXT NOT NULL,
            giornata    INT NOT NULL,
            scelte      TEXT NOT NULL,                  -- 12 caratteri: 1, 2 o «.»
            aggiornata  TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_toto_giornate (
            stagione    TEXT NOT NULL,
            giornata    INT NOT NULL,
            giusta      TEXT,
            raccolta    NUMERIC(10, 2),
            premi       JSONB,                          -- {fascia: {colonne, totale, a_testa, riporto}}
            decisa      TIMESTAMPTZ,
            PRIMARY KEY (stagione, giornata))""")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_promemoria (
            uid         BIGINT NOT NULL,
            chiave      TEXT NOT NULL,
            attivo      BOOLEAN NOT NULL,
            PRIMARY KEY (uid, chiave))""")
    db.q("""CREATE TABLE IF NOT EXISTS giochi_toto_inviati (
            stagione    TEXT NOT NULL,
            giornata    INT NOT NULL,
            uid         BIGINT NOT NULL,
            PRIMARY KEY (stagione, giornata, uid))""")


# ── giornate e partite ──────────────────────────────────────────────────────────

def partite(s: str, g: int) -> list[dict]:
    return db.q("SELECT * FROM lega_partite WHERE stagione = %s AND giornata = %s ORDER BY id", (s, g), many=True) or []


def chiusura(s: str, g: int):
    """La prima palla a due della giornata (le partite NBA tra dal e al), o None."""
    r = db.q("""SELECT MIN(p.inizio) AS i FROM nba_partite p JOIN lega_giornate g ON p.data_et BETWEEN g.dal AND g.al
                WHERE g.stagione = %s AND g.numero = %s""", (s, g), one=True)
    return r["i"] if r else None


def aperta(ora: datetime | None = None) -> dict | None:
    """La giornata su cui si gioca adesso: la prima di regular season con la prima partita NBA ancora da iniziare.
    → {stagione, numero, dal, al, chiude} o None."""
    ora = ora or _ora()
    if not SC.attivo():
        return None
    s = config.stagione()
    for g in db.q("""SELECT * FROM lega_giornate WHERE stagione = %s AND COALESCE(tipo, 'regular') = 'regular'
                     ORDER BY numero""", (s,), many=True) or []:
        ch = chiusura(s, g["numero"])
        if ch and ch > ora and len(partite(s, g["numero"])) >= 1:
            return {"stagione": s, "numero": g["numero"], "dal": g["dal"], "al": g["al"], "chiude": ch}
    return None


def parti() -> dict[int, float]:
    return {12: float(SR.valore("toto.parte_12")), 11: float(SR.valore("toto.parte_11")), 10: float(SR.valore("toto.parte_10"))}


def fisso() -> float:
    """v8.19.1 (Luca 11/12: «nel montepremi totale, altrimenti si rischia di dividersi 20 crediti»): i fantasoldi che il
    bot aggiunge ogni giornata al montepremi, divisi tra le fasce come il resto."""
    return float(SR.valore("toto.jackpot_fisso"))


def premio_12(s: str, g: int) -> float:
    """Il premio del 12 di adesso: riporto + la sua parte del montepremi (giocato finora + fisso)."""
    return jackpot(s, g)[12] + (raccolta(s, g) + fisso()) * parti()[12]


def fasce_per(n: int) -> tuple[int, ...]:
    """Le fasce con n partite: 12, 11, 10 (con meno partite, il massimo e i due sotto)."""
    return (n, n - 1, n - 2) if n != 12 else FASCE


# ── bozza e colonne ─────────────────────────────────────────────────────────────

def bozza(uid: int, g: dict) -> str:
    n = len(partite(g["stagione"], g["numero"]))
    r = db.q("SELECT * FROM giochi_toto_bozze WHERE uid = %s", (uid,), one=True)
    if not r or r["stagione"] != g["stagione"] or r["giornata"] != g["numero"] or len(r["scelte"]) != n:
        return "." * n
    return r["scelte"]


def _salva(uid: int, g: dict, scelte: str) -> None:
    db.q("""INSERT INTO giochi_toto_bozze (uid, stagione, giornata, scelte, aggiornata) VALUES (%s, %s, %s, %s, NOW())
            ON CONFLICT (uid) DO UPDATE SET stagione = EXCLUDED.stagione, giornata = EXCLUDED.giornata,
            scelte = EXCLUDED.scelte, aggiornata = NOW()""", (uid, g["stagione"], g["numero"], scelte))


def scegli(uid: int, i: int, segno: str, ora: datetime | None = None) -> str | None:
    """Tocco su 1 o 2 della partita i: la mette, la cambia o (se era già quella) la toglie. → motivo o None."""
    g = aperta(ora)
    if not g:
        return "il Totofantabasket è chiuso: si riapre con la prossima giornata"
    b = list(bozza(uid, g))
    if not 0 <= i < len(b) or segno not in "12":
        return "scelta non valida"
    b[i] = "." if b[i] == segno else segno
    _salva(uid, g, "".join(b))
    return None


def svuota(uid: int) -> None:
    db.q("DELETE FROM giochi_toto_bozze WHERE uid = %s", (uid,))


def colonne(uid: int, s: str, g: int) -> list[dict]:
    return db.q("SELECT * FROM giochi_toto_colonne WHERE uid = %s AND stagione = %s AND giornata = %s ORDER BY id",
                (uid, s, g), many=True) or []


def gioca(uid: int, ora: datetime | None = None) -> dict:
    """→ {ok, motivo} o {ok: True, id, n}: la colonna dalla bozza, pagata, e la bozza svuotata."""
    io = SC.chi(uid)
    if not io:
        return {"ok": False, "motivo": "il Totofantabasket è per i GM della lega e gli ospiti"}
    g = aperta(ora)
    if not g:
        return {"ok": False, "motivo": "il Totofantabasket è chiuso: si riapre con la prossima giornata"}
    b = bozza(uid, g)
    if "." in b:
        return {"ok": False, "motivo": f"mancano {b.count('.')} partite"}
    mx = int(SR.valore("toto.max_colonne"))
    gia = colonne(uid, g["stagione"], g["numero"])
    if len(gia) >= mx:
        return {"ok": False, "motivo": f"al massimo {mx} colonne per giornata"}
    costo = int(SR.valore("toto.costo"))
    SC.ricarica(uid)
    if SC.saldo(uid) < costo:
        return {"ok": False, "motivo": f"saldo insufficiente ({_fs(SC.saldo(uid))} fantasoldi)"}
    cid = db.q("""INSERT INTO giochi_toto_colonne (stagione, giornata, uid, team_id, scelte, costo) VALUES (%s, %s, %s, %s, %s, %s)
                  RETURNING id""", (g["stagione"], g["numero"], uid, io["team_id"], b, costo), one=True)["id"]
    SC._movimento(uid, "toto", -costo, nota=f"toto:{g['numero']}:{cid}", s=g["stagione"])
    svuota(uid)
    return {"ok": True, "id": cid, "n": len(gia) + 1, "scelte": b}


def raccolta(s: str, g: int) -> float:
    r = db.q("SELECT COALESCE(SUM(costo), 0) AS t, COUNT(*) AS n FROM giochi_toto_colonne WHERE stagione = %s AND giornata = %s",
             (s, g), one=True)
    return float(r["t"])


def jackpot(s: str, g: int) -> dict[int, float]:
    """I riporti che entrano nella giornata g, dalle giornate decise prima (rifatti dai conti salvati)."""
    prec = db.q("""SELECT premi FROM giochi_toto_giornate WHERE stagione = %s AND giornata < %s AND premi IS NOT NULL
                   ORDER BY giornata DESC LIMIT 1""", (s, g), one=True)
    if not prec:
        return {f: 0.0 for f in FASCE}
    return {int(f): float(v.get("riporto", 0)) for f, v in prec["premi"].items()}


# ── pagamenti ───────────────────────────────────────────────────────────────────

def giusta(s: str, g: int) -> str | None:
    """La colonna giusta, se tutte le partite della giornata sono convalidate."""
    pp = partite(s, g)
    if not pp:
        return None
    ris = {(r["casa"], r["trasferta"]): r for r in (db.q(
        "SELECT casa, trasferta, vince, convalidato FROM lega_risultati WHERE stagione = %s AND giornata = %s",
        (s, g), many=True) or [])}
    out = ""
    for p in pp:
        r = ris.get((p["casa"], p["trasferta"]))
        if not r or not r["convalidato"] or r["vince"] not in ("casa", "trasferta"):
            return None
        out += "1" if r["vince"] == "casa" else "2"
    return out


def paga(s: str | None = None) -> list[dict]:
    """Rifà i conti della stagione giornata per giornata (con i riporti) e paga le differenze. → [{giornata, nuova}]
    per le giornate decise adesso per la prima volta (il messaggio nel gruppo)."""
    s = s or config.stagione()
    gg = [r["giornata"] for r in (db.q("SELECT DISTINCT giornata FROM giochi_toto_colonne WHERE stagione = %s ORDER BY giornata",
                                       (s,), many=True) or [])]
    riporto = {f: 0.0 for f in FASCE}
    p = parti()
    nuove = []
    for g in gg:
        cc = db.q("SELECT * FROM giochi_toto_colonne WHERE stagione = %s AND giornata = %s ORDER BY id", (s, g), many=True) or []
        gs = giusta(s, g)
        if gs is None:
            # non ancora decisa: i riporti delle precedenti aspettano (vanno alla prima decisa dopo)
            continue
        n = len(gs)
        rac = sum(float(c["costo"]) for c in cc)
        premi, vinc = {}, {}
        for k, f in enumerate(fasce_per(n)):
            quota_f = list(p.values())[k]
            tot = round((rac + fisso()) * quota_f + riporto.get(FASCE[k], 0.0), 2)
            chi = [c for c in cc if sum(a == b for a, b in zip(c["scelte"], gs)) == f]
            if chi:
                a_testa = round(tot / len(chi), 2)
                for c in chi:
                    vinc[c["id"]] = a_testa
                premi[str(FASCE[k])] = {"fascia": f, "colonne": len(chi), "totale": tot, "a_testa": a_testa, "riporto": 0.0}
                riporto[FASCE[k]] = 0.0
            else:
                premi[str(FASCE[k])] = {"fascia": f, "colonne": 0, "totale": tot, "a_testa": 0.0, "riporto": tot}
                riporto[FASCE[k]] = tot
        for c in cc:
            giu = sum(a == b for a, b in zip(c["scelte"], gs))
            nuova = vinc.get(c["id"], 0.0)
            diff = round(nuova - float(c["vincita"]), 2)
            if diff:
                tipo = "toto_vincita" if c["giuste"] is None else "toto_correzione"
                SC._movimento(c["uid"], tipo, diff, nota=f"toto:{g}:{c['id']}", s=s)
            if diff or c["giuste"] != giu:
                db.q("UPDATE giochi_toto_colonne SET giuste = %s, vincita = %s WHERE id = %s", (giu, nuova, c["id"]))
        prima = db.q("SELECT decisa, giusta FROM giochi_toto_giornate WHERE stagione = %s AND giornata = %s", (s, g), one=True)
        import json
        db.q("""INSERT INTO giochi_toto_giornate (stagione, giornata, giusta, raccolta, premi, decisa) VALUES (%s, %s, %s, %s, %s, NOW())
                ON CONFLICT (stagione, giornata) DO UPDATE SET giusta = EXCLUDED.giusta, raccolta = EXCLUDED.raccolta,
                premi = EXCLUDED.premi""", (s, g, gs, rac, json.dumps(premi)))
        if not prima or not prima["decisa"]:
            nuove.append({"giornata": g, "giusta": gs})
    return nuove


# ── testi ───────────────────────────────────────────────────────────────────────

def _quando(t) -> str:
    t = t.astimezone(ROMA)
    return f"{SC.GIORNI[t.weekday()]} {t:%d/%m} alle {t:%H:%M}"


def testo(uid: int, avviso: str | None = None) -> tuple[str, InlineKeyboardMarkup]:
    io = SC.chi(uid)
    if not io:
        return "Il Totofantabasket è per i GM della lega e gli ospiti.", InlineKeyboardMarkup([])
    nuovi = SC.ricarica(uid)
    g = aperta()
    indietro = [B("🧾 Le mie colonne", callback_data="tt:mie"), B("🏆 Classifica", callback_data="tt:cla")]
    if not g:
        t = ["🎰 <b>Totofantabasket</b>", "<i>Chiuso: si riapre con la prossima giornata di regular season.</i>"]
        return "\n".join(t), InlineKeyboardMarkup([indietro])
    s, n = g["stagione"], g["numero"]
    pp = partite(s, n)
    b = bozza(uid, g)
    mie = colonne(uid, s, n)
    jp = jackpot(s, n)
    fatte = len(b) - b.count(".")
    t = [f"🎰 <b>Totofantabasket · giornata {n}</b>", f"Chiude {_quando(g['chiude'])} (prima palla a due)",
         f"Montepremi <b>{_fs(raccolta(s, n) + fisso())}</b> (con i {_fs(fisso())} del bot) · premio del 12: <b>{_fs(premio_12(s, n))}</b>"]
    if avviso:
        t.append(f"<i>{e(avviso)}</i>")
    t += [f"\nColonna {len(mie) + 1} · <b>{fatte} su {len(b)}</b> · tocca 1 o 2 per ogni partita",
          f"Saldo {_fs(SC.saldo(uid))}" + (f" (+{_fs(nuovi)} di ricarica)" if nuovi else "")
          + f" · una colonna costa {int(SR.valore('toto.costo'))} · le tue: {len(mie)}"]
    kb = []
    for i, p in enumerate(pp):
        c, tr = config.nome(p["casa"]), config.nome(p["trasferta"])
        kb.append([B(("✅ " if b[i] == "1" else "") + f"1 {c[:20]}", callback_data=f"tt:s:{i}:1"),
                   B(("✅ " if b[i] == "2" else "") + f"2 {tr[:20]}", callback_data=f"tt:s:{i}:2")])
    costo = int(SR.valore("toto.costo"))
    gioca_t = f"🎰 Gioca la colonna ({costo})" + (f" · mancano {b.count('.')}" if "." in b else "")
    kb.append([B(gioca_t, callback_data="tt:gioca"), B("🧹 Svuota", callback_data="tt:svu")])
    kb.append(indietro)
    return "\n".join(t), InlineKeyboardMarkup(kb)


def testo_mie(uid: int) -> tuple[str, InlineKeyboardMarkup]:
    s = config.stagione()
    righe = db.q("""SELECT * FROM giochi_toto_colonne WHERE uid = %s AND stagione = %s ORDER BY giornata DESC, id LIMIT 30""",
                 (uid, s), many=True) or []
    t = ["🧾 <b>Le tue colonne</b>"]
    if not righe:
        t.append("Nessuna ancora.")
    per = {}
    for c in righe:
        per.setdefault(c["giornata"], []).append(c)
    for g, cc in list(per.items())[:3]:
        gs = (db.q("SELECT giusta FROM giochi_toto_giornate WHERE stagione = %s AND giornata = %s", (s, g), one=True) or {}).get("giusta")
        t.append(f"\n<b>Giornata {g}</b>")
        for k, c in enumerate(cc, 1):
            riga = f"<code>#{k}  {' '.join(c['scelte'])}</code>"
            if c["giuste"] is not None:
                riga += f"\n      {c['giuste']} su {len(c['scelte'])}" + (f" · ✅ +{_fs(c['vincita'])}" if float(c["vincita"]) else "")
            t.append(riga)
        if gs:
            t.append(f"Giusta: <code>{' '.join(gs)}</code>")
            spesi = sum(float(c["costo"]) for c in cc)
            presi = sum(float(c["vincita"]) for c in cc)
            t.append(f"<i>Hai giocato {_fs(spesi)}, preso {_fs(presi)}</i>")
    img = [B(f"🖼 G{c['giornata']} #{k}", callback_data=f"tt:img:{c['id']}")
           for g_, cc in list(per.items())[:1] for k, c in enumerate(cc, 1)][:10]
    kb = [img[j:j + 5] for j in range(0, len(img), 5)] + [[B("🎰 Totofantabasket", callback_data="tt:home")]]
    return "\n".join(t), InlineKeyboardMarkup(kb)


def classifica(s: str) -> list[dict]:
    r = db.q("""SELECT uid, MAX(team_id) AS team_id, SUM(vincita - costo) AS guadagno, SUM(COALESCE(giuste, 0)) AS giuste,
                       COUNT(*) AS colonne, MAX(giuste) AS migliore
                FROM giochi_toto_colonne WHERE stagione = %s AND giuste IS NOT NULL GROUP BY uid""", (s,), many=True) or []
    return sorted(r, key=lambda x: (-float(x["guadagno"]), -int(x["giuste"])))


def testo_classifica() -> tuple[str, InlineKeyboardMarkup]:
    s = config.stagione()
    r = classifica(s)
    t = [f"🏆 <b>Totofantabasket · stagione {s}</b>", "<i>Guadagno = vinto − giocato; poi i risultati indovinati</i>"]
    if not r:
        t.append("Nessuno ancora.")
    for i, x in enumerate(r[:30], 1):
        gu = f"{float(x['guadagno']):+.2f}".replace(".", ",")
        t.append(f"{i}. {e(SC.nome(x['uid'], x['team_id']))} · <b>{gu}</b> · {x['giuste']} indovinati in {x['colonne']} colonne "
                 f"(migliore {x['migliore']})")
    return "\n".join(t), InlineKeyboardMarkup([[B("🖼 Immagine", callback_data="tt:gcl"), B("🎰 Totofantabasket", callback_data="tt:home")]])


def testo_apertura(g: dict) -> str:
    s, n = g["stagione"], g["numero"]
    jp = jackpot(s, n)
    return (f"🎰 <b>Totofantabasket · giornata {n}</b>\nIndovina le {len(partite(s, n))} partite: colonna da "
            f"{int(SR.valore('toto.costo'))} fantasoldi, chiude {_quando(g['chiude'])}.\n"
            f"Premio del 12 di partenza: <b>{_fs(jp[12] + fisso() * parti()[12])}</b> · dell'11: "
            f"{_fs(jp[11] + fisso() * parti()[11])} · del 10: {_fs(jp[10] + fisso() * parti()[10])}" + "\n<i>Si gioca in privato con QF Games → 🎰 Totofantabasket</i>")


def testo_esito(s: str, g: int) -> str | None:
    r = db.q("SELECT * FROM giochi_toto_giornate WHERE stagione = %s AND giornata = %s", (s, g), one=True)
    if not r or not r["giusta"]:
        return None
    n_col = db.q("SELECT COUNT(*) AS n FROM giochi_toto_colonne WHERE stagione = %s AND giornata = %s", (s, g), one=True)["n"]
    t = [f"🎰 <b>Totofantabasket · giornata {g}</b>", f"Giusta: <code>{' '.join(r['giusta'])}</code>",
         f"{n_col} colonne · montepremi {_fs(float(r['raccolta']) + fisso())} (con i {_fs(fisso())} del bot)", ""]
    for k in FASCE:
        x = (r["premi"] or {}).get(str(k))
        if not x:
            continue
        f = x["fascia"]
        if not x["colonne"]:
            t.append(f"<b>{f}</b> · nessuno → {'il jackpot sale a' if k == 12 else 'passano alla prossima'} <b>{_fs(x['riporto'])}</b>")
            continue
        chi = db.q("""SELECT uid, MAX(team_id) AS team_id, COUNT(*) AS n FROM giochi_toto_colonne WHERE stagione = %s AND giornata = %s
                      AND giuste = %s GROUP BY uid ORDER BY COUNT(*) DESC""", (s, g, f), many=True) or []
        nomi = ", ".join(e(SC.nome(c["uid"], c["team_id"])) + (f" ×{c['n']}" if c["n"] > 1 else "") for c in chi)
        t.append(f"<b>{f}</b> · {nomi} · <b>{_fs(x['a_testa'])}</b>" + (" a colonna" if x["colonne"] > 1 else ""))
    t.append(f"\n<i>Prossima giornata: si gioca in privato con QF Games → 🎰 Totofantabasket</i>")
    return "\n".join(t)


GUIDA = (
    "🎰 <b>Totofantabasket</b>\n"
    "Il Totocalcio delle partite di una giornata: per ognuna scegli <b>1</b> (vince la squadra di casa) o <b>2</b> "
    "(vince quella in trasferta), anche per la tua.\n\n"
    "<b>Colonne</b>: 5 fantasoldi l'una, dal saldo delle Fantaschedine; più colonne per giornata (fino a 10). Si gioca "
    "fino alla prima palla a due della giornata.\n"
    "<b>Premi</b>: tutto quello che si gioca va ai vincitori: 50% a chi fa 12, 30% a chi fa 11, 20% a chi fa 10, diviso "
    "tra le colonne della fascia; ogni giornata il bot aggiunge 50 fantasoldi al montepremi. Se nessuno prende "
    "una fascia, passa alla stessa fascia della giornata dopo (il jackpot).\n"
    "<b>Quando si paga</b>: alla convalida della giornata; se viene ricalcolata, il saldo si corregge.\n"
    "<b>Promemoria</b>: la mattina del primo giorno di giornata, se non hai ancora giocato. /promemoria per spegnerlo.")


# ── promemoria ──────────────────────────────────────────────────────────────────

def promemoria_attivo(uid: int, chiave: str) -> bool:
    r = db.q("SELECT attivo FROM giochi_promemoria WHERE uid = %s AND chiave = %s", (uid, chiave), one=True)
    return True if r is None else bool(r["attivo"])


def imposta_promemoria(uid: int, chiave: str, attivo: bool) -> None:
    db.q("""INSERT INTO giochi_promemoria (uid, chiave, attivo) VALUES (%s, %s, %s)
            ON CONFLICT (uid, chiave) DO UPDATE SET attivo = EXCLUDED.attivo""", (uid, chiave, attivo))


def testo_promemoria(uid: int) -> str:
    t = ["🔔 <b>I tuoi promemoria</b>"]
    for k, d in PROMEMORIA.items():
        t.append(f"{d}: <b>{'sì' if promemoria_attivo(uid, k) else 'no'}</b>")
    t.append("\n<i>Per cambiarli: /promemoria totofantabasket no · /promemoria totofantabasket sì. "
             "Arriveranno qui anche quelli dei prossimi giochi.</i>")
    return "\n".join(t)


def destinatari(g: dict) -> list[int]:
    """GM e ospiti senza colonne per la giornata, col promemoria acceso e non ancora avvisati."""
    s, n = g["stagione"], g["numero"]
    uids = {int(u) for t in config.squadre_e_ospiti() for u in t.get("gm_ids", [])}
    giocato = {r["uid"] for r in (db.q("SELECT DISTINCT uid FROM giochi_toto_colonne WHERE stagione = %s AND giornata = %s",
                                       (s, n), many=True) or [])}
    avvisati = {r["uid"] for r in (db.q("SELECT uid FROM giochi_toto_inviati WHERE stagione = %s AND giornata = %s",
                                        (s, n), many=True) or [])}
    return sorted(u for u in uids if u not in giocato and u not in avvisati and promemoria_attivo(u, "totofantabasket"))


def testo_promemoria_giornata(g: dict) -> str:
    s, n = g["stagione"], g["numero"]
    return (f"🎰 <b>Oggi inizia la giornata {n}</b>\nIl Totofantabasket chiude {_quando(g['chiude'])}.\n"
            f"Montepremi {_fs(raccolta(s, n) + fisso())} finora · premio del 12: <b>{_fs(premio_12(s, n))}</b>\n"
            "Alla stessa ora chiudono anche le 🎟 Fantaschedine.\n"
            "<i>Per non riceverlo più: /promemoria totofantabasket no</i>")


# ── grafiche (v8.17.0, toto.typ; mockup approvato) ──────────────────────────────

def _n(x) -> str:
    import grafiche
    return grafiche._n(x)


def dati_colonna(cid: int) -> dict | None:
    c = db.q("SELECT * FROM giochi_toto_colonne WHERE id = %s", (cid,), one=True)
    if not c:
        return None
    s, g = c["stagione"], c["giornata"]
    gs = (db.q("SELECT giusta FROM giochi_toto_giornate WHERE stagione = %s AND giornata = %s", (s, g), one=True) or {}).get("giusta")
    k = [x["id"] for x in colonne(c["uid"], s, g)].index(cid) + 1
    pp = []
    for i, p in enumerate(partite(s, g)):
        sc = c["scelte"][i]
        pp.append({"casa": config.nome(p["casa"]), "trasferta": config.nome(p["trasferta"]), "scelta": sc,
                   "giusta": gs[i] if gs else "", "stato": ("giusta" if gs[i] == sc else "sbagliata") if gs else ""})
    d = {"tipo": "colonna", "titolo": f"🎰 Totofantabasket · giornata {g}",
         "sotto": f"{SC.nome(c['uid'], c['team_id'])} · colonna {k} · {c['creata'].astimezone(ROMA):%d/%m %H:%M}",
         "partite": pp, "numero": str(k), "costo": _n(c["costo"])}
    if gs and c["giuste"] is not None:
        d.update(giuste=c["giuste"], etichetta="ha preso", premio=_n(c["vincita"]), vinta=float(c["vincita"]) > 0)
    else:
        d.update(etichetta="premio del 12", premio=_n(premio_12(s, g)))
    return d


def dati_apertura(g: dict) -> dict:
    s, n = g["stagione"], g["numero"]
    jp = jackpot(s, n)
    pa = parti()
    base = {f: jp[f] + fisso() * pa[f] for f in FASCE}
    fasce = [{"fascia": f, "importo": (f"{_n(base[f])} + " if base[f] else "") + f"{pa[f]:.0%}", "nota": "di quello che si gioca"}
             for f in FASCE]
    return {"tipo": "apertura", "titolo": f"🎰 Totofantabasket · giornata {n}", "sotto": "si gioca in privato con QF Games → 🎰",
            "jackpot": _n(jp[12] + fisso() * pa[12]), "costo": str(int(SR.valore("toto.costo"))), "max": str(int(SR.valore("toto.max_colonne"))),
            "chiude": _quando(g["chiude"]), "fasce": fasce}


def dati_esito(s: str, g: int) -> dict | None:
    r = db.q("SELECT * FROM giochi_toto_giornate WHERE stagione = %s AND giornata = %s", (s, g), one=True)
    if not r or not r["giusta"]:
        return None
    n_col = db.q("SELECT COUNT(*) AS n FROM giochi_toto_colonne WHERE stagione = %s AND giornata = %s", (s, g), one=True)["n"]
    fasce, vincitori = [], []
    for k in FASCE:
        x = (r["premi"] or {}).get(str(k))
        if not x:
            continue
        f = x["fascia"]
        if not x["colonne"]:
            fasce.append({"fascia": f, "importo": _n(x["riporto"]), "nota": "nessuno: jackpot" if k == 12 else "nessuno: alla prossima"})
            continue
        fasce.append({"fascia": f, "importo": _n(x["a_testa"]), "nota": f"{x['colonne']} {'colonna' if x['colonne'] == 1 else 'colonne'}"})
        for c in db.q("""SELECT uid, MAX(team_id) AS team_id, COUNT(*) AS n FROM giochi_toto_colonne WHERE stagione = %s
                         AND giornata = %s AND giuste = %s GROUP BY uid ORDER BY COUNT(*) DESC""", (s, g, f), many=True) or []:
            vincitori.append({"fascia": f, "nome": SC.nome(c["uid"], c["team_id"]) + (f" ×{c['n']}" if c["n"] > 1 else ""),
                              "importo": _n(float(x["a_testa"]) * c["n"])})
    return {"tipo": "esito", "titolo": f"🎰 Totofantabasket · giornata {g}",
            "sotto": f"{n_col} colonne · montepremi {_n(float(r['raccolta']) + fisso())} (con i {_n(fisso())} del bot)", "giusta": list(r["giusta"]), "fasce": fasce,
            "vincitori": vincitori}


# ── job ─────────────────────────────────────────────────────────────────────────

async def job_paga(context) -> None:
    import asyncio
    try:
        nuove = await asyncio.to_thread(paga)
    except Exception as err:
        logger.warning("Totofantabasket, pagamenti: %s", err)
        return
    gruppo = config.globali().get("gruppo_lega_id")
    s = config.stagione()
    for x in nuove:
        chiave = f"toto_esito:{s}:{x['giornata']}"
        if not gruppo or db.q("SELECT 1 AS x FROM giochi_fs_messaggi WHERE chiave = %s", (chiave,), one=True):
            continue
        try:
            import grafiche
            r = await grafiche.foto(context.bot, gruppo, "toto.typ", dati_esito(s, x["giornata"]), f"toto_{x['giornata']}.png",
                                    caption=f"🎰 <b>Totofantabasket · giornata {x['giornata']}</b>: la colonna giusta e chi ha vinto")
            if not r:
                r = await context.bot.send_message(chat_id=gruppo, text=testo_esito(s, x["giornata"]), parse_mode="HTML")
            db.q("INSERT INTO giochi_fs_messaggi (chiave, chat_id, msg_id, valore) VALUES (%s, %s, %s, %s)",
                 (chiave, int(gruppo), r.message_id, x["giusta"]))
        except Exception as err:
            logger.warning("Totofantabasket, esito nel gruppo: %s", err)


async def mattina(bot, ora: datetime | None = None) -> dict:
    """Il primo giorno della giornata (la mattina della prima notte, ora di Roma): il messaggio nel gruppo e i
    promemoria. → {gruppo, promemoria} quanti mandati."""
    ora = ora or _ora()
    g = aperta(ora)
    out = {"gruppo": 0, "promemoria": 0}
    if not g or g["chiude"] - ora > timedelta(hours=20):      # la mattina del primo giorno: si chiude entro 20 ore
        return out
    s, n = g["stagione"], g["numero"]
    gruppo = config.globali().get("gruppo_lega_id")
    chiave = f"toto_apertura:{s}:{n}"
    if gruppo and not db.q("SELECT 1 AS x FROM giochi_fs_messaggi WHERE chiave = %s", (chiave,), one=True):
        try:
            import grafiche
            r = await grafiche.foto(bot, gruppo, "toto.typ", dati_apertura(g), f"toto_apertura_{n}.png", caption=testo_apertura(g))
            if not r:
                r = await bot.send_message(chat_id=gruppo, text=testo_apertura(g), parse_mode="HTML")
            db.q("INSERT INTO giochi_fs_messaggi (chiave, chat_id, msg_id, valore) VALUES (%s, %s, %s, %s)",
                 (chiave, int(gruppo), r.message_id, str(n)))
            out["gruppo"] = 1
        except Exception as err:
            logger.warning("Totofantabasket, apertura nel gruppo: %s", err)
    kb = InlineKeyboardMarkup([[B("🎰 Gioca la colonna", callback_data="tt:home")]])
    for uid in destinatari(g):
        db.q("INSERT INTO giochi_toto_inviati (stagione, giornata, uid) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (s, n, uid))
        try:
            await bot.send_message(chat_id=uid, text=testo_promemoria_giornata(g), parse_mode="HTML", reply_markup=kb)
            out["promemoria"] += 1
        except Exception as err:                       # mai avviato il bot in privato: Telegram non lascia scrivere
            logger.info("Totofantabasket, promemoria a %s: %s", uid, err)
            import salute
            salute.conta("promemoria non consegnato (bot mai aperto in privato)")
    return out


async def job_mattina(context) -> None:
    try:
        await mattina(context.bot)
    except Exception as err:
        logger.warning("Totofantabasket, mattina: %s", err)


# ── Telegram ────────────────────────────────────────────────────────────────────

async def cmd_toto(update, context):
    if not SC._privato(update):
        await update.effective_message.reply_text("🎰 Il Totofantabasket si gioca in privato con il bot.")
        return
    import admin_giochi as AG
    t, kb = testo(AG.efficace(update.effective_user.id))
    await update.effective_message.reply_text(AG.con_banner(update.effective_user.id, t), parse_mode="HTML", reply_markup=kb)


async def cmd_guida(update, context):
    await update.effective_message.reply_text(GUIDA, parse_mode="HTML")


async def cmd_promemoria(update, context):
    uid = update.effective_user.id
    a = [x.lower() for x in (context.args or [])]
    if len(a) >= 2 and ALIAS.get(a[0]) and (a[1] in SI or a[1] in NO):
        imposta_promemoria(uid, ALIAS[a[0]], a[1] in SI)
    elif a:
        await update.effective_message.reply_text("Uso: /promemoria totofantabasket sì|no")
        return
    await update.effective_message.reply_text(testo_promemoria(uid), parse_mode="HTML")


async def cb_toto(update, context):
    q = update.callback_query
    import admin_giochi as AG
    dest = q.from_user.id
    uid = AG.efficace(dest)
    chat = getattr(getattr(q, "message", None), "chat", None)
    if getattr(chat, "type", "private") in ("group", "supergroup"):
        try:
            await q.answer(url=f"https://t.me/{context.bot.username}?start=tt")
        except Exception:
            await q.answer("🎰 Il Totofantabasket si gioca in privato: scrivimi /totofantabasket", show_alert=True)
        return
    p = q.data.split(":")
    avviso, giocata = None, None
    if p[1] in ("img", "gcl"):                         # v8.17.0: le grafiche
        import grafiche
        if p[1] == "img":
            mia = db.q("SELECT 1 AS x FROM giochi_toto_colonne WHERE id = %s AND uid = %s", (int(p[2]), uid), one=True)
            await q.answer(None if mia else "Non è una tua colonna", show_alert=not mia)
            ok = mia and await grafiche.foto(context.bot, dest, "toto.typ", dati_colonna(int(p[2])), f"colonna_{p[2]}.png")
        else:
            await q.answer()
            ok = await grafiche.foto(context.bot, dest, "grafiche.typ", grafiche.classifica_toto(), "classifica_toto.png")
        if not ok and (p[1] == "gcl" or mia):
            await context.bot.send_message(chat_id=dest, text="La grafica non è venuta: riprova tra poco.")
        return
    if p[1] == "home":
        t, kb = testo(uid)
    elif p[1] == "s":
        err = scegli(uid, int(p[2]), p[3])
        if err:
            await q.answer("🔒 " + err, show_alert=True)
            return
        t, kb = testo(uid)
    elif p[1] == "svu":
        svuota(uid)
        t, kb = testo(uid)
    elif p[1] == "gioca":
        r = gioca(uid)
        if not r["ok"]:
            await q.answer("❌ " + r["motivo"], show_alert=True)
            return
        avviso, giocata = f"🎰 colonna {r['n']} giocata", r["id"]
        t, kb = testo(uid, f"Colonna {r['n']} giocata: {' '.join(r['scelte'])}. Puoi farne un'altra.")
    elif p[1] == "mie":
        t, kb = testo_mie(uid)
    elif p[1] == "cla":
        t, kb = testo_classifica()
    else:
        await q.answer()
        return
    await q.answer(avviso)
    try:
        await q.edit_message_text(AG.con_banner(dest, t), parse_mode="HTML", reply_markup=kb)
    except Exception as err:
        if "not modified" not in str(err):
            logger.warning("Totofantabasket, modifica: %s", err)
    if giocata:                                        # v8.17.0: la grafica della colonna appena giocata
        import grafiche
        await grafiche.foto(context.bot, dest, "toto.typ", dati_colonna(giocata), f"colonna_{giocata}.png")
        if dest != uid:
            await AG.avvisa(context.bot, dest, f"la colonna #{giocata}", segna=("colonna", giocata))


def get_handlers() -> list:
    return [CommandHandler(["totofantabasket", "toto"], cmd_toto), CommandHandler("guida_toto", cmd_guida),
            CommandHandler("promemoria", cmd_promemoria), CallbackQueryHandler(cb_toto, pattern=r"^tt:")]


def installa(app) -> None:
    from shared import regole
    app.job_queue.run_repeating(job_paga, interval=timedelta(minutes=5), first=300)
    app.job_queue.run_daily(job_mattina, time=regole.orario("quote_gruppo").replace(tzinfo=ROMA))
