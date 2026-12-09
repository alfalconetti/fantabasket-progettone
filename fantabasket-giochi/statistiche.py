"""
/stats_giochi (v8.8.0, Luca 08/12: «le statistiche per utente, proprie di default, con anche il tempo giocato»), in
privato e nei gruppi. Senza argomenti le proprie; con una squadra, un GM o un ospite (la ricerca di /roster) quelle
di un altro. Per persona (v8.9.0): una squadra con più GM dà le statistiche di ognuno; col nome Telegram di uno dei
GM (persone.cerca) solo le sue.

- Higher or lower, per modalità: partite, record, serie media; risposte giuste (dall'archivio delle mosse, 07/12).
- Indovina il /player, per livello: partite, record, media dei punti; giocatori indovinati su quelli visti e lo step
  medio in cui li indovina (dall'archivio).
- 1 contro 1, per gioco: sfide, vinte-perse-pari, punti (3-1-0) e posto in classifica.
- Tempo giocato: la somma degli intervalli tra una mossa e l'altra, ognuno al massimo giochi.tempo_max_mossa, senza le
  pause (v8.8.7; prima dell'archivio delle mosse da inizio a fine, chiusa senza finire fino all'ultima mossa); le
  sfide da quando sono accettate (prima della v8.8.0 dalla prima mossa, o da quando sono aperte).
Solo lettura.
"""
import html

import db
import impostazioni as IMP
import sfide
from giochi import hol
from giochi import player as PL
e = lambda x: html.escape(str(x), quote=False)


def _n1(x: float) -> str:
    """Un decimale, senza «,0»: 4,2 · 5."""
    t = f"{x:.1f}".replace(".", ",")
    return t[:-2] if t.endswith(",0") else t


def durata(secondi: float) -> str:
    s = int(round(max(0, secondi)))
    if s < 60:
        return f"{s} s"
    m = s // 60
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h {m % 60:02d} min"


def _durata_partita(p: dict, mm: list[dict]) -> float:
    """v8.8.7 (Luca, 08/12: «non è normale che finiscano quelle 10 ore»): una partita chiusa senza finire (ne inizia
    un'altra, ferma nel gruppo, pausa scaduta) conta fino all'ultima mossa, non fino a quando si chiude. Con l'archivio
    delle mosse (dal 07/12) il tempo è la somma degli intervalli tra una mossa e l'altra, ognuno al massimo
    `giochi.tempo_max_mossa` secondi (fermo su una domanda senza pausa: non è tempo di gioco), senza le pause."""
    if not p["creata"]:
        return 0.0
    if not mm:                                      # prima dell'archivio: da inizio a fine (o all'ultima mossa)
        fine = p["finita"] if p["stato"] == "finita" else p["aggiornata"]
        return max(0.0, (fine - p["creata"]).total_seconds()) if fine else 0.0
    tetto = float(IMP.get("giochi.tempo_max_mossa"))
    tot, prima, ferma = 0.0, p["creata"], False
    for m in mm:
        if not ferma:
            tot += min(max(0.0, (m["quando"] - prima).total_seconds()), tetto)
        if m["esito"] == "pausa":
            ferma = True
        elif m["esito"] in ("ripresa", "pausa scaduta"):
            ferma = False
        prima = m["quando"]
    if p["stato"] == "finita" and p["finita"] and not ferma:
        tot += min(max(0.0, (p["finita"] - prima).total_seconds()), tetto)
    return tot


def _durata_sfida(s: dict, prima_mossa) -> float:
    inizio = s.get("iniziata") or prima_mossa or s["creata"]
    fine = s["finita"] or s["aggiornata"]
    return max(0.0, (fine - inizio).total_seconds()) if fine and inizio else 0.0


def dati(uid: int, team_id: str | None = None) -> dict:
    """Le statistiche di una persona (v8.9.0: per persona, i GM della stessa squadra ognuno le sue)."""
    pp = db.q("SELECT * FROM giochi_partite WHERE uid = %s ORDER BY id", (int(uid),), many=True) or []
    mm: dict[int, list[dict]] = {}
    if pp:
        for m in db.q("""SELECT * FROM giochi_mosse WHERE tipo = 'partita' AND ident = ANY(%s) ORDER BY id""",
                      ([int(p["id"]) for p in pp],), many=True) or []:
            mm.setdefault(int(m["ident"]), []).append(m)
    out = {"uid": int(uid), "team_id": team_id, "giochi": {}, "sfide": {}, "tempo": 0.0, "partite": 0}
    for p in pp:
        g = out["giochi"].setdefault(p["gioco"], {"tempo": 0.0, "modi": {}})
        modo = hol.base(p["modo"]) if p["gioco"] == "hol" else p["modo"]     # v8.10.0: «anno:2016» sotto «anno»
        x = g["modi"].setdefault(modo, {"partite": 0, "record": 0, "somma": 0, "giuste": 0, "risposte": 0,
                                        "indovinati": 0, "visti": 0, "step": 0})
        t = _durata_partita(p, mm.get(int(p["id"]), []))
        g["tempo"] += t
        out["tempo"] += t
        out["partite"] += 1
        x["partite"] += 1
        x["record"] = max(x["record"], int(p["serie"] or 0))
        x["somma"] += int(p["serie"] or 0)
        for m in mm.get(int(p["id"]), []):
            if p["gioco"] == "hol" and m["giusto"] is not None and not m["esito"]:
                x["risposte"] += 1
                x["giuste"] += bool(m["giusto"])
            if p["gioco"] == "player" and m["esito"] and not m["risposta"]:       # la fine di una card
                x["visti"] += 1
                if m["esito"] == "giusto":
                    x["indovinati"] += 1
            if p["gioco"] == "player" and m["risposta"] and m["giusto"]:
                x["step"] += int(m["indizio"] or 0)
    ss = db.q("""SELECT * FROM giochi_sfide WHERE (uid1 = %s OR uid2 = %s) AND uid2 IS NOT NULL ORDER BY id""",
              (int(uid), int(uid)), many=True) or []
    prime = {}
    if ss:
        for r in db.q("""SELECT ident, MIN(quando) AS q FROM giochi_mosse WHERE tipo = 'sfida' AND ident = ANY(%s)
                         GROUP BY ident""", ([int(s["id"]) for s in ss],), many=True) or []:
            prime[int(r["ident"])] = r["q"]
    for s in ss:
        if s["fase"] not in ("finita",):
            continue
        g = out["sfide"].setdefault(s["gioco"], {"sfide": 0, "v": 0, "p": 0, "n": 0, "tempo": 0.0})
        io = "1" if int(s["uid1"]) == int(uid) else "2"
        g["sfide"] += 1
        g["n" if s["esito"] == "pari" else "v" if s["esito"] == io else "p"] += 1
        t = _durata_sfida(s, prime.get(int(s["id"])))
        g["tempo"] += t
        out["tempo"] += t
    for gioco, g in out["sfide"].items():
        g["punti"] = 3 * g["v"] + g["n"]
        try:
            cl = sfide.bilancio(gioco)
            g["posto"] = next((i + 1 for i, r in enumerate(cl) if int(r["uid"]) == int(uid)), None)
        except Exception:
            g["posto"] = None
    return out


_NOMI_MODO_HOL = {"attuale": "Attuale", "picco": "Storica · picco", "media": "Storica · media", "prime": "Storica · prime",
                  "anno": "Storica · media di un anno"}


def testo(uid: int, team_id: str | None = None) -> str:
    import persone
    d = dati(uid, team_id)
    nome = persone.nome(uid, team_id)
    if not d["partite"] and not d["sfide"]:
        return f"📊 <b>Statistiche giochi · {e(nome)}</b>\nNessuna partita, per ora. /giochi per iniziare."
    n_sfide = sum(g["sfide"] for g in d["sfide"].values())
    r = [f"📊 <b>Statistiche giochi · {e(nome)}</b>",
         f"⏱️ Tempo giocato: <b>{durata(d['tempo'])}</b> · {d['partite']} partite" + (f" · {n_sfide} sfide" if n_sfide else "")]
    if "hol" in d["giochi"]:
        g = d["giochi"]["hol"]
        r.append(f"\n{hol.EMOJI} <b>{hol.NOME}</b> · {durata(g['tempo'])}")
        for modo in [m for m in hol.MODI if m in g["modi"]]:
            x = g["modi"][modo]
            riga = (f"• {_NOMI_MODO_HOL.get(modo, modo)}: {x['partite']} partite · record {x['record']} · "
                    f"serie media {_n1(x['somma'] / x['partite'])}")
            if x["risposte"]:
                riga += f" · giuste {round(100 * x['giuste'] / x['risposte'])}%"
            r.append(riga)
    if "player" in d["giochi"]:
        g = d["giochi"]["player"]
        r.append(f"\n{PL.EMOJI} <b>{PL.NOME}</b> · {durata(g['tempo'])}")
        for modo in [m for m in PL.MODI if m in g["modi"]]:
            x = g["modi"][modo]
            riga = (f"• {modo.capitalize()}: {x['partite']} partite · record {x['record']} · media "
                    f"{_n1(x['somma'] / x['partite'])} punti")
            if x["visti"]:
                riga += f" · indovinati {x['indovinati']} su {x['visti']} ({round(100 * x['indovinati'] / x['visti'])}%)"
                if x["indovinati"]:
                    riga += f", in media al {_n1(x['step'] / x['indovinati'])}° step"
            r.append(riga)
    if d["sfide"]:
        tempo = sum(g["tempo"] for g in d["sfide"].values())
        r.append(f"\n⚔️ <b>1 contro 1</b> · {durata(tempo)}")
        for gioco, g in d["sfide"].items():
            nome_g = hol.NOME if gioco == "hol" else PL.NOME
            posto = f" ({g['posto']}° in classifica)" if g.get("posto") else ""
            r.append(f"• {nome_g}: {g['sfide']} sfide · {g['v']}-{g['p']}-{g['n']} · {g['punti']} punti{posto}")
    if d["partite"]:
        r.append("\n<i>Risposte giuste e giocatori indovinati: dall'archivio delle mosse (dal 07/12/2026).</i>")
    return "\n".join(r)
