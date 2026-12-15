"""
Grafiche in Typst delle Fantaschedine e del Totofantabasket (v8.17.0, Luca 11/12: «un po' di grafica in generale»):
classifiche col podio, le quote delle partite nel gruppo, il banco (grafiche.typ); la colonna, l'apertura e l'esito
del Totofantabasket (toto.typ); il biglietto della schedina resta in schedina.typ (v8.15.0).

Si compila in un thread (`foto`, `modifica`); se qualcosa va storto chi chiama manda il testo di prima, così un
problema della grafica non ferma mai il gioco.
"""
import asyncio
import io
import json
import logging
import os

import config

logger = logging.getLogger(__name__)
QUI = os.path.dirname(os.path.abspath(__file__))


def compila(tpl: str, dati: dict, ppi: int = 200) -> bytes:
    import typst
    fonts = [x for x in ("/usr/share/fonts",) if os.path.isdir(x)]
    return typst.compile(os.path.join(QUI, tpl), root="/", font_paths=fonts, format="png", ppi=ppi,
                         sys_inputs={"dati": json.dumps(dati, ensure_ascii=False, default=str)})


def _file(png: bytes, nome: str):
    f = io.BytesIO(png)
    f.name = nome
    return f


async def foto(bot, chat_id, tpl: str, dati: dict | None, nome: str, caption: str | None = None, reply_markup=None):
    """Manda la grafica. → il messaggio, o None se non è venuta (chi chiama manda il testo)."""
    if not dati:
        return None
    try:
        png = await asyncio.to_thread(compila, tpl, dati)
        from shared import rete_telegram                  # v8.29.0: dopo un errore di connessione o un RetryAfter riprova
        return await rete_telegram.con_riprova(lambda: bot.send_photo(
            chat_id=chat_id, photo=_file(png, nome), caption=caption, parse_mode="HTML" if caption else None,
            reply_markup=reply_markup), nome=nome)
    except Exception as err:
        logger.warning("Grafica %s: %s", nome, err)
        return None


async def modifica(bot, chat_id, msg_id, tpl: str, dati: dict, nome: str, caption: str | None = None, reply_markup=None) -> bool:
    """Sostituisce la foto di un messaggio già mandato (editMessageMedia): le quote nel gruppo si aggiornano lì."""
    from telegram import InputMediaPhoto
    try:
        png = await asyncio.to_thread(compila, tpl, dati)
        from shared import rete_telegram
        await rete_telegram.con_riprova(lambda: bot.edit_message_media(
            chat_id=chat_id, message_id=msg_id, media=InputMediaPhoto(_file(png, nome), caption=caption,
                                                                      parse_mode="HTML" if caption else None),
            reply_markup=reply_markup), nome=nome)
        return True
    except Exception as err:
        if "not modified" in str(err):
            return True
        logger.info("Grafica %s, modifica: %s", nome, err)
        return False


def _n(x) -> str:
    x = float(x)
    return (f"{x:.0f}" if x == int(x) else f"{x:.2f}").replace(".", ",")


def _segnato(x) -> str:
    x = float(x)
    return ("+" if x > 0 else "") + _n(x)


# ── Fantaschedine ───────────────────────────────────────────────────────────────

def classifica_schedine(storica: bool = False) -> dict:
    import db
    import schedine as SC
    r = SC.classifica(None if storica else config.stagione())
    righe = []
    for x in r[:20]:
        tid = (db.q("SELECT team_id FROM giochi_fs_schedine WHERE uid = %s ORDER BY id DESC LIMIT 1", (x["uid"],), one=True)
               or {}).get("team_id")
        righe.append({"nome": SC.nome(x["uid"], tid), "valore": _segnato(x["guadagno"]), "segno": x["guadagno"],
                      "dettaglio": f"vinte {x['vinte']}/{x['giocate']}"})
    return {"tipo": "classifica", "gioco": "Fantaschedine", "titolo": "🏆 Fantaschedine · " + ("di sempre" if storica else f"stagione {config.stagione()}"),
            "sotto": "guadagno = vinto − puntato (le ricariche non contano)", "righe": righe}


def quote_partite() -> dict | None:
    import schedine as SC
    pp = SC.partite()
    if not pp:
        return None
    agg = max(p["aggiornato"] for p in pp).astimezone(SC.ROMA)
    out = []
    for p in pp:
        q1, q2 = float(p["q_casa"]), float(p["q_trasferta"])
        out.append({"casa": config.nome(p["casa"]), "trasferta": config.nome(p["trasferta"]), "q1": SC._q(q1), "q2": SC._q(q2),
                    "fav": "1" if q1 < q2 else "2"})
    return {"tipo": "quote", "titolo": f"🎟 Fantaschedine · giornata {pp[0]['giornata']}",
            "sotto": f"quote delle partite · aggiornate alle {agg:%H:%M} del {agg:%d/%m}" + _chiude(), "partite": out,
            "nota": "1 vince la squadra di casa, 2 quella in trasferta; in rosso la favorita. Cambiano con gli infortuni e quando un "
                    "GM cambia il quintetto, fino alla prima palla a due della giornata: poi si chiude. Over/under dei giocatori nel file."}


def _chiude() -> str:
    import schedine as SC
    ch = SC.chiusura()
    if not ch:
        return ""
    t = ch.astimezone(SC.ROMA)
    return f" · si gioca fino a {SC.GIORNI[t.weekday()]} {t:%d/%m} alle {t:%H:%M}"


def banco() -> dict:
    import schedine as SC
    blocchi = []
    for titolo, s in ((f"Stagione {config.stagione()}", config.stagione()), ("Di sempre", None)):
        b = SC.banco(s)
        mercati, tp, tv = [], 0.0, 0.0
        mx = max([x["puntato"] for x in b.values()] + [x["pagato"] for x in b.values()] + [1])
        for nome_m in ("singole partite", "singoli giocatori", "multiple"):
            x = b.get(nome_m)
            if not x:
                continue
            tp += x["puntato"]
            tv += x["pagato"]
            mercati.append({"nome": nome_m, "schedine": f"{x['schedine']} {'schedina' if x['schedine'] == 1 else 'schedine'}", "puntato": _n(x["puntato"]), "pagato": _n(x["pagato"]),
                            "banco": _segnato(x["banco"]), "segno": x["banco"], "pct": f"{x['banco'] / x['puntato']:+.1%}".replace(".", ","),
                            "lp": x["puntato"] / mx, "lv": min(x["pagato"] / mx, 1)})
        bl = {"titolo": titolo, "mercati": mercati}
        if tp:
            bl.update(totale=f"{_segnato(tp - tv)} ({(tp - tv) / tp:+.1%})".replace(".", ","), segno=tp - tv)
        blocchi.append(bl)
    return {"tipo": "banco", "titolo": "🏦 Il banco delle Fantaschedine", "sotto": "puntato e pagato sulle schedine decise",
            "blocchi": blocchi, "nota": "il banco guadagna in media il margine; se perde, qualcuno ha capito qualcosa o il modello sbaglia"}


def riepilogo_schedine(s: str, g: int) -> dict:
    """v8.18.0 (Luca 11/12): le schedine decise della giornata g (quelle il cui ultimo evento è di g)."""
    import schedine as SC
    righe = SC.schedine_giornata(s, g)
    decise = [x for x in righe if x["stato"] in ("vinta", "persa", "rimborsata")]
    vinc = sorted([x for x in decise if x["stato"] == "vinta" and x["eventi"] >= 2], key=lambda x: -float(x["vincita"]))
    top = []
    if vinc:
        v = vinc[0]
        top.append({"etichetta": "la vincita più grossa", "valore": "+" + _n(v["vincita"]), "nome": SC.nome(v["uid"], v["team_id"])})
        q = max(vinc, key=lambda x: float(x["quota"]))
        top.append({"etichetta": "la quota più alta presa", "valore": SC._q(q["quota"]), "nome": SC.nome(q["uid"], q["team_id"])})
    banco_g = sum(float(x["puntata"]) - float(x["vincita"]) for x in decise)
    return {"tipo": "riepilogo", "titolo": f"🎉 Fantaschedine · giornata {g}", "sotto": "le schedine vincenti da 2 o più eventi",
            "top": top, "vincenti": [{"id": x["id"], "nome": SC.nome(x["uid"], x["team_id"]), "eventi": x["eventi"],
                                      "quota": SC._q(x["quota"]), "puntata": _n(x["puntata"]), "vincita": _n(x["vincita"])} for x in vinc],
            "giocate": str(len(decise)), "vinte": str(sum(1 for x in decise if x["stato"] == "vinta")),
            "banco": _segnato(banco_g), "segno": banco_g}


# ── Totofantabasket ─────────────────────────────────────────────────────────────

def classifica_toto() -> dict:
    import toto as T
    import schedine as SC
    righe = [{"nome": SC.nome(x["uid"], x["team_id"]), "valore": _segnato(x["guadagno"]), "segno": float(x["guadagno"]),
              "dettaglio": f"{x['giuste']} indovinati · migliore {x['migliore']}"} for x in T.classifica(config.stagione())[:20]]
    return {"tipo": "classifica", "gioco": "Totofantabasket", "titolo": f"🏆 Totofantabasket · stagione {config.stagione()}",
            "sotto": "guadagno = vinto − giocato; poi i risultati indovinati", "righe": righe}
