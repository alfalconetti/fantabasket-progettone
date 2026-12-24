"""
Lo storico delle partite per gli admin (v8.6.0, Luca 07/12: «un comando admin per recuperare le partite vecchie, uno
storico delle mani giocate per ogni partita, dando un id a ogni partita»): /admin_partite.

- Più partite: un PDF (filtri giorni:N, squadra:NOME, gioco:hol|indovina, sfide); una partita sola (il suo ID, H-12,
  I-5, SH-3, SI-2, codici.py): un'immagine più grande.
- Le mani dall'archivio delle mosse (mosse.py, dal 07/12/2026). Higher or lower: il primo giocatore e i due valori ci
  sono dalla v8.6.0 (prima solo il secondo e la risposta: il primo è il secondo della mossa prima). Le partite di
  prima dell'archivio hanno solo il riepilogo.
- Solo lettura.
"""
import html
import json
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import codici
import config
import db
from shared.numeri import testo as tp
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

TPL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "storico.typ")
ROMA = ZoneInfo("Europe/Rome")
# v8.8.1 (Luca, 08/12: «MA COME TROPPE», 590 partite in una settimana): niente più tetto basso. Fino a PER_PDF
# partite in un PDF (600 partite: 4 secondi, 9 MB), oltre più PDF di fila; MASSIMO solo contro richieste assurde.
PER_PDF = 1000
MASSIMO = 20000
GIORNI = 7                          # di partenza
NOMI_GIOCO = {"hol": "Higher or lower", "player": "Indovina il /player"}
PAROLE_GIOCO = {"hol": "hol", "higher": "hol", "indovina": "player", "player": "player"}


class Errore(Exception):
    pass


def aiuto() -> str:
    """L'aiuto di /admin_partite, con una squadra vera della lega come esempio (presa da teams.json, non scritta qui)."""
    t = (config.squadre() or [{"nome": "Squadra"}])[0]
    es, pz = _h(t["nome"]), _h(t["nome"].split()[0].lower()[:3])
    return (
        "🗂️ <b>/admin_partite</b> · lo storico delle partite (solo admin)\n\n"
        "<code>/admin_partite</code> → PDF degli ultimi 7 giorni\n"
        "<code>/admin_partite H-148</code> → una partita sola, in immagine (H Higher or lower, I Indovina, SH e SI le sfide)\n\n"
        "<b>Filtri</b>, anche insieme:\n"
        "• <code>giorni:30</code> quanti giorni indietro\n"
        f"• una squadra o un GM, come in /roster (nome, GM, alias, anche a metà; anche gli ospiti): <code>{es}</code>, "
        f"<code>{pz}</code>\n"
        "• <code>gioco:hol</code> o <code>gioco:indovina</code>\n"
        "• <code>sfide</code> solo le sfide 1 contro 1\n"
        "• <code>giocatore:Maxey</code> solo le partite in cui è uscito quel giocatore NBA\n"
        f"• un <code>-</code> davanti esclude: <code>-{es}</code>, <code>-gioco:hol</code>, <code>-giocatore:Maxey</code>, "
        "<code>-sfide</code>\n\n"
        f"Es.: <code>/admin_partite giorni:30 {es} gioco:indovina</code> · <code>/admin_partite -{pz} -sfide</code>")


PAROLE_AIUTO = {"aiuto", "help", "?", "-h", "--help"}


def _h(x) -> str:
    return html.escape(str(x), quote=False)


def _delta(d: dict) -> str:
    """Quanto il secondo ha più (o meno) del primo (v8.8.0, Luca 08/12)."""
    if d.get("va") is None or d.get("vb") is None:
        return "—"
    x = float(d["vb"]) - float(d["va"])
    return "0" if abs(x) < 1e-9 else (f"+{tp(x)}" if x > 0 else f"−{tp(-x)}")


def _ora(t, data: bool = True) -> str:
    if not t:
        return "—"
    t = t.astimezone(ROMA)
    return t.strftime("%d/%m %H:%M") if data else t.strftime("%H:%M:%S")


def _dove(chat_id) -> str:
    return "nel gruppo" if chat_id and int(chat_id) < 0 else "in privato"


def _modo(gioco: str, modo: str) -> str:
    if gioco == "hol":
        return {"attuale": "Attuale", "picco": "Storica · picco", "media": "Storica · media"}.get(modo, modo)
    return modo.capitalize()


def _chi(uid, team_id) -> str:
    import persone                                  # v8.9.0: «Squadra (Nome)» se la squadra ha più GM
    return persone.nome(uid, team_id)


def _nomi_anagrafica() -> dict[str, str]:
    from giochi import player as PL
    return {str(g["id"]): g["nome"] for g in PL._anagrafica()}


def _val(v) -> str:
    return "—" if v is None else tp(float(v))


def _verso(modo: str, r: str | None) -> str:
    if not r:
        return "— tempo"
    from giochi import hol
    alto, basso = ("più alta", "più bassa") if hol.femminile(modo) else ("più alto", "più basso")
    return alto if r == "su" else basso


def _spunta(g) -> str:
    return "✓" if g else "✗" if g is not None else ""


# ── le partite ────────────────────────────────────────────────────────────────────────────────────────────────

def _squadra(parole: list[str]) -> str:
    from shared.squadre import cerca_squadra
    t = cerca_squadra(" ".join(parole), config.squadre_e_ospiti())
    if not t:
        raise Errore(f"Nessuna squadra o GM con «{_h(' '.join(parole))}».")
    return t["id"]


def _giocatore_nba(parole: list[str]) -> dict:
    from giochi import player as PL
    trovati = PL.riconosci(" ".join(parole))
    if not trovati:
        raise Errore(f"Nessun giocatore NBA con «{_h(' '.join(parole))}».")
    if len(trovati) > 1:
        raise Errore(f"Più giocatori con «{_h(' '.join(parole))}»: " + ", ".join(_h(g["nome"]) for g in trovati[:8])
                     + ". Scrivi anche il nome.")
    return trovati[0]


def leggi_filtri(args: list[str]) -> dict:
    """I filtri di /admin_partite. Un «-» (o «!») davanti esclude (v8.8.1, Luca 08/12): -SQUADRA, -gioco:hol,
    -giocatore:Maxey, -sfide. Le parole senza «chiave:» continuano il filtro di prima (squadra o giocatore)."""
    f = {"giorni": GIORNI, "squadra": None, "gioco": None, "solo_sfide": False, "codice": None, "giocatore": None,
         "no_squadre": [], "no_giochi": [], "no_sfide": False, "no_giocatori": []}
    if any(a.lower() in PAROLE_AIUTO for a in args):
        raise Errore(aiuto())
    if len(args) == 1 and codici.leggi(args[0]):
        f["codice"] = codici.leggi(args[0])
        return f
    gruppi: list[list] = []                      # [tipo («squadra», «giocatore»), escluso, parole]
    corrente = None
    for a in args:
        neg = a[:1] in ("-", "!") and len(a) > 1
        x = a[1:] if neg else a
        k, _, v = x.partition(":")
        k = k.lower()
        if k == "giorni" and v.isdigit() and not neg:
            f["giorni"], corrente = max(1, int(v)), None
        elif k == "gioco" and v.lower() in PAROLE_GIOCO:
            if neg:
                f["no_giochi"].append(PAROLE_GIOCO[v.lower()])
            else:
                f["gioco"] = PAROLE_GIOCO[v.lower()]
            corrente = None
        elif k in ("squadra", "giocatore") and v:
            corrente = [k, neg, [v]]
            gruppi.append(corrente)
        elif x.lower() == "sfide":
            f["no_sfide" if neg else "solo_sfide"], corrente = True, None
        elif ":" not in x:
            if neg or corrente is None:          # «-NOME»: una squadra da escludere; una parola sola: una squadra
                corrente = ["squadra", neg, [x]]
                gruppi.append(corrente)
            else:
                corrente[2].append(x)
        else:
            raise Errore(f"Non capisco «{_h(a)}».\n\n{aiuto()}")
    for tipo, neg, parole in gruppi:
        if tipo == "squadra":
            t = _squadra(parole)
            if neg:
                f["no_squadre"].append(t)
            elif f["squadra"]:
                raise Errore("Una squadra sola (per toglierne una: -NOME).")
            else:
                f["squadra"] = [t]
        else:
            g = _giocatore_nba(parole)
            if neg:
                f["no_giocatori"].append(g)
            elif f["giocatore"]:
                raise Errore("Un giocatore NBA solo (per toglierne uno: -giocatore:NOME).")
            else:
                f["giocatore"] = g
    if f["solo_sfide"] and f["no_sfide"]:
        raise Errore("«sfide» e «-sfide» insieme non danno niente.")
    return f


def _partite(f: dict) -> tuple[list[dict], list[dict]]:
    if f["codice"]:
        gioco, tipo, n = f["codice"]
        t = "giochi_partite" if tipo == "partita" else "giochi_sfide"
        r = db.q(f"SELECT * FROM {t} WHERE gioco = %s AND numero = %s", (gioco, n), one=True)
        if not r:
            raise Errore(f"La partita {codici.codice(gioco, tipo, n)} non c'è.")
        return ([r], []) if tipo == "partita" else ([], [r])
    dal = datetime.now(timezone.utc) - timedelta(days=f["giorni"])
    cond, par = ["creata >= %s"], [dal]
    if f["gioco"]:
        cond.append("gioco = %s"); par.append(f["gioco"])
    if f.get("no_giochi"):
        cond.append("gioco <> ALL(%s)"); par.append(f["no_giochi"])
    cp, pp_par = list(cond), list(par)
    cs, ss_par = list(cond) + ["uid2 IS NOT NULL"], list(par)
    if f["squadra"]:
        cp.append("team_id = ANY(%s)"); pp_par.append(f["squadra"])
        cs.append("(team1 = ANY(%s) OR team2 = ANY(%s))"); ss_par += [f["squadra"], f["squadra"]]
    if f.get("no_squadre"):
        cp.append("team_id <> ALL(%s)"); pp_par.append(f["no_squadre"])
        cs.append("NOT (team1 = ANY(%s) OR COALESCE(team2, '') = ANY(%s))"); ss_par += [f["no_squadre"], f["no_squadre"]]
    pp = [] if f["solo_sfide"] else (db.q(f"SELECT * FROM giochi_partite WHERE {' AND '.join(cp)} ORDER BY creata",
                                          tuple(pp_par), many=True) or [])
    ss = [] if f.get("no_sfide") else (db.q(f"SELECT * FROM giochi_sfide WHERE {' AND '.join(cs)} ORDER BY creata",
                                            tuple(ss_par), many=True) or [])
    return pp, ss


def durata(secondi: float) -> str:
    """La durata di una partita (v8.10.0): «45 s», «3 min 12 s», «1 h 05 min»."""
    s = int(round(max(0.0, secondi or 0.0)))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min {s % 60:02d} s"
    return f"{s // 3600} h {s % 3600 // 60:02d} min"


def _mosse(tipo: str, ids: list[int]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    if ids:
        for m in db.q("SELECT * FROM giochi_mosse WHERE tipo = %s AND ident = ANY(%s) ORDER BY id", (tipo, ids), many=True) or []:
            out.setdefault(int(m["ident"]), []).append(m)
    return out


def _stato(p: dict) -> str:
    return {"aperta": " · in corso", "in_pausa": " · in pausa", "abbandonata": " · chiusa senza finire"}.get(p["stato"], "")


def _hol(p: dict, mm: list[dict]) -> dict:
    from giochi import hol
    pool = {}
    try:
        pool = hol.giocatori(p["modo"])
    except Exception:
        ingoiato(dato=True)
    nome = lambda k: (pool.get(k) or {}).get("nome") or (k or "—")
    righe, prima, n = [], None, 0
    for m in mm:
        if m["esito"] in ("pausa", "ripresa", "pausa scaduta"):
            t = {"pausa": "⏸️ pausa", "ripresa": "▶️ ripresa", "pausa scaduta": "⌛ pausa scaduta, chiusa"}[m["esito"]]
            righe.append(["", "", "", "", "", t, "", _ora(m["quando"], False)])
            continue
        d = m["dettaglio"] or {}
        n += 1
        a = f"{d['na']} {_val(d.get('va'))}" if d.get("na") else (prima or "—")
        b = f"{d['nb']} {_val(d.get('vb'))}" if d.get("nb") else nome(m["bersaglio"])
        righe.append([str(n), a, "vs", b, _delta(d), _verso(p["modo"], m["risposta"]), _spunta(m["giusto"]), _ora(m["quando"], False)])
        prima = b
    return {"titolo": f"{NOMI_GIOCO['hol']} · {_modo('hol', p['modo'])}",
            "sotto": f"{_chi(p['uid'], p['team_id'])} · {_dove(p['chat_id'])} · {_ora(p['creata'])} → "
                     f"{_ora(p['finita'] or p['aggiornata'])} · serie {p['serie']}{_stato(p)}",
            "colonne": ["#", "Primo", "", "Secondo (coperto)", "Δ", "Risposta", "", "Ora"],
            "larghezze": ["auto", "1fr", "auto", "1fr", "auto", "auto", "auto", "auto"], "righe": righe}


_FINE_CARD = {"giusto": "indovinato", "tempo": "tempo finito", "tentativi": "tentativi finiti", "passo": "🏳️ passo",
              "nessuno": "nessuno", "resa": "🏳️ resa"}


def _player(p: dict, mm: list[dict], nomi: dict) -> dict:
    st = p.get("stato_gioco") or {}
    gg, punti = st.get("giocatori", []), st.get("punti", [])
    righe = []
    for m in mm:
        c = int(m["card"] or 0)
        target = nomi.get(str(m["bersaglio"]), str(m["bersaglio"] or "—"))
        if m["risposta"]:
            righe.append([str(c), target, str(m["indizio"] or ""), f"«{m['testo'] or ''}» → {m['risposta']}",
                          _spunta(m["giusto"]), ""])
        elif m["esito"]:
            pt = punti[c - 1] if 0 < c <= len(punti) else ""
            righe.append([str(c), target, "", _FINE_CARD.get(m["esito"], m["esito"]), "", str(pt)])
    return {"titolo": f"{NOMI_GIOCO['player']} · {_modo('player', p['modo'])}",
            "sotto": f"{_chi(p['uid'], p['team_id'])} · {_dove(p['chat_id'])} · {_ora(p['creata'])} → "
                     f"{_ora(p['finita'] or p['aggiornata'])} · {len(gg) or '?'} giocatori · {p['serie']} punti{_stato(p)}",
            "colonne": ["Card", "Da indovinare", "Step", "Scritto → riconosciuto", "", "Punti"],
            "larghezze": ["auto", "1fr", "auto", "1fr", "auto", "auto"], "righe": righe}


def _esito_sfida(s: dict, n1: str, n2: str) -> str:
    if s["fase"] != "finita":
        return {"annullata": "annullata", "ritirata": "ritirata", "scaduta": "scaduta"}.get(s["fase"], "in corso")
    if s["esito"] == "pari":
        return f"pari {s['punti1']} a {s['punti2']}"
    v = n1 if s["esito"] == "1" else n2
    return f"vince {v} {max(s['punti1'], s['punti2'])} a {min(s['punti1'], s['punti2'])}"


def _sfida(s: dict, mm: list[dict], nomi: dict) -> dict:
    n1, n2 = _chi(s["uid1"], s["team1"]), _chi(s["uid2"], s["team2"])
    sotto = (f"{n1} contro {n2} · {_dove(s['chat_id'])} · {_ora(s['creata'])} → {_ora(s['finita'] or s['aggiornata'])} · "
             f"{_esito_sfida(s, n1, n2)}")
    righe = []
    if s["gioco"] == "hol":
        per: dict[int, dict] = {}
        for m in mm:
            per.setdefault(int(m["card"] or 0), {})[str(m["uid"])] = m
        for rnd in sorted(per):
            x = per[rnd]
            m1, m2 = x.get(str(s["uid1"])), x.get(str(s["uid2"]))
            d = ((m1 or m2) or {}).get("dettaglio") or {}
            dom = (f"{d['na']} {_val(d.get('va'))} vs {d['nb']} {_val(d.get('vb'))}" if d.get("na")
                   else f"coperto: {((m1 or m2) or {}).get('bersaglio') or '—'}")
            righe.append([str(rnd), dom, _delta(d), _verso(s["modo"], m1 and m1["risposta"]), _spunta(m1 and m1["giusto"]),
                          _verso(s["modo"], m2 and m2["risposta"]), _spunta(m2 and m2["giusto"])])
        return {"titolo": f"1 contro 1 · {NOMI_GIOCO['hol']} · {_modo('hol', s['modo'])}", "sotto": sotto,
                "colonne": ["Round", "Domanda", "Δ", n1, "", n2, ""],
                "larghezze": ["auto", "1fr", "auto", "auto", "auto", "auto", "auto"], "righe": righe}
    for m in mm:
        target = nomi.get(str(m["bersaglio"]), str(m["bersaglio"] or "—"))
        if m["risposta"]:
            chi = n1 if str(m["uid"]) == str(s["uid1"]) else n2
            righe.append([str(m["card"] or ""), target, str(m["indizio"] or ""), chi,
                          f"«{m['testo'] or ''}» → {m['risposta']}", _spunta(m["giusto"])])
        elif m["esito"]:
            e = m["esito"]
            fine = f"vince {n1}" if e == "1" else f"vince {n2}" if e == "2" else _FINE_CARD.get(e, e)
            righe.append([str(m["card"] or ""), target, "", "", fine, ""])
    return {"titolo": f"1 contro 1 · {NOMI_GIOCO['player']} · {_modo('player', s['modo'])}", "sotto": sotto,
            "colonne": ["Card", "Da indovinare", "Step", "Chi", "Scritto → riconosciuto", ""],
            "larghezze": ["auto", "1fr", "auto", "auto", "1fr", "auto"], "righe": righe}


def dati(f: dict) -> dict:
    pp, ss = _partite(f)
    if len(pp) + len(ss) > MASSIMO:
        raise Errore(f"Sono {len(pp) + len(ss)} partite, troppe anche a pezzi (al massimo {MASSIMO}). Restringi con "
                     "giorni:N, una squadra o gioco:hol|indovina.")
    mp, ms = _mosse("partita", [int(p["id"]) for p in pp]), _mosse("sfida", [int(s["id"]) for s in ss])
    nomi = _nomi_anagrafica() if any(x["gioco"] == "player" for x in pp + ss) else {}
    voci = []
    import statistiche as ST                     # v8.10.0 (Luca, 08/12): la durata in alto a destra, come /stats_giochi
    for p in pp:
        mm = mp.get(int(p["id"]), [])
        v = _hol(p, mm) if p["gioco"] == "hol" else _player(p, mm, nomi)
        voci.append((p["creata"], {"id": codici.di_partita(p), **v, "durata": durata(ST._durata_partita(p, mm))}))
    for s in ss:
        m_ = ms.get(int(s["id"]), [])
        voci.append((s["creata"], {"id": codici.di_sfida(s), **_sfida(s, m_, nomi),
                                   "durata": durata(ST._durata_sfida(s, m_[0]["quando"] if m_ else None))}))
    voci.sort(key=lambda x: x[0])
    partite = [v for _, v in voci]
    def con(v, n):
        return any(isinstance(c, str) and (c == n or c.startswith(n + " ") or f" {n} " in f" {c} " or f"→ {n}" in c)
                   for r in v["righe"] for c in r)
    if f.get("giocatore"):                       # v8.8.0: solo le partite in cui è uscito quel giocatore NBA
        partite = [v for v in partite if con(v, f["giocatore"]["nome"])]
    for g in f.get("no_giocatori") or []:        # v8.8.1: e senza quelli esclusi
        partite = [v for v in partite if not con(v, g["nome"])]
    for v in partite:
        if not v["righe"]:
            v["nota"] = "mosse non archiviate (l'archivio parte dal 07/12/2026)"
    chi = "tutte le squadre" if not f["squadra"] else ", ".join(config.nome(t) for t in f["squadra"])
    if f.get("giocatore"):
        chi += f" · con {f['giocatore']['nome']}"
    if f.get("no_squadre"):
        chi += " · senza " + ", ".join(config.nome(t) for t in f["no_squadre"])
    if f.get("no_giochi"):
        chi += " · senza " + ", ".join(NOMI_GIOCO[g] for g in f["no_giochi"])
    if f.get("no_giocatori"):
        chi += " · senza partite con " + ", ".join(g["nome"] for g in f["no_giocatori"])
    if f.get("no_sfide"):
        chi += " · senza sfide"
    sotto = (f"ultimi {f['giorni']} giorni · {chi}"
             + (f" · {NOMI_GIOCO[f['gioco']]}" if f["gioco"] else "") + (" · solo sfide" if f["solo_sfide"] else "")
             + f" · {len(partite)} partite · creato il {datetime.now(ROMA):%d/%m/%Y %H:%M}")
    return {"sotto": sotto, "partite": partite, "singola": bool(f["codice"])}


def pezzi(d: dict) -> list[dict]:
    """Più partite: un PDF ogni PER_PDF partite (con «parte 1 di 2» nel sottotitolo)."""
    pp = d["partite"]
    if d.get("singola") or len(pp) <= PER_PDF:
        return [d]
    n = (len(pp) + PER_PDF - 1) // PER_PDF
    return [{**d, "partite": pp[i * PER_PDF:(i + 1) * PER_PDF], "sotto": f"{d['sotto']} · parte {i + 1} di {n}"} for i in range(n)]


def crea(d: dict) -> bytes:
    """PDF per più partite, PNG per una sola (d["singola"])."""
    import typst
    fonts = [x for x in ("/usr/share/fonts",) if os.path.isdir(x)]
    kw = {"format": "png", "ppi": 200} if d.get("singola") else {}
    return typst.compile(TPL, root="/", font_paths=fonts, sys_inputs={"dati": json.dumps(d, ensure_ascii=False, default=str)}, **kw)
