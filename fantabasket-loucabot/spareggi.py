"""
Il dump degli spareggi di fine regular season (v8.11.0, Luca 10/12: «io volevo una cosa del genere», la sua
«Risoluzione tie-break 25/26»). Alla conferma dei seed (playoff.conferma) va nel gruppo admin e sul canale principale,
come rich message (shared/rich: titoli veri), più il file .md nel gruppo admin.

Per ogni record con più squadre a pari (tutta la lega, non solo i seed: serve anche alla lottery) gli scontri diretti
coppia per coppia; con tre o più squadre la classifica avulsa; poi, se non bastano, media punti fatti e differenza; la
vincitrice della Quasi Cup davanti a tutte (v7.9.4). In fondo chi va avanti e le posizioni finali. Stesso ordine di
classifica.ordina: il testo spiega quell'ordine, non lo rifà.
"""
import io
import logging

import classifica as C
import config

logger = logging.getLogger(__name__)


def _n(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _vs(a: str, b: str, per: dict) -> tuple[int, int]:
    pa = [x for x in per.get(a, []) if x["avv"] == b]
    return sum(x["vinta"] for x in pa), sum(not x["vinta"] for x in pa)


def titolo(s: str) -> str:
    s = int(s)
    return f"Risoluzione tie-break {str(s)[-2:]}/{str(s + 1)[-2:]}"


def gruppi(righe: list[dict]) -> list[list[dict]]:
    out, cur = [], []
    for r in righe:
        if cur and (r["w"], r["l"]) != (cur[0]["w"], cur[0]["l"]):
            if len(cur) > 1:
                out.append(cur)
            cur = []
        cur.append(r)
    if len(cur) > 1:
        out.append(cur)
    return out


def _perche(a: dict, b: dict, h: dict) -> str:
    """Perché a sta davanti a b (stesso livello dell'avulsa o no)."""
    if h and h.get(a["team"]) and h.get(b["team"]):
        pa = h[a["team"]][0] / h[a["team"]][1] if h[a["team"]][1] else 0.5
        pb = h[b["team"]][0] / h[b["team"]][1] if h[b["team"]][1] else 0.5
        if pa != pb:
            return "scontri diretti"
    if round(a["media"], 6) != round(b["media"], 6):
        return "media punti fatti"
    if a["diff"] != b["diff"]:
        return "differenza punti"
    return "ordine alfabetico"


def blocco(g: list[dict], per: dict, nome) -> list[str]:
    r = [f"## {g[0]['w']}W", "", f"_{g[0]['w']}-{g[0]['l']}: " + ", ".join(nome(x["team"]) for x in g) + "_", ""]
    cup = [x for x in g if x.get("cup_tb")]
    resto = [x for x in g if not x.get("cup_tb")]
    for i, a in enumerate(g):
        for b in g[i + 1:]:
            wa, wb = _vs(a["team"], b["team"], per)
            if wa or wb:
                r.append(f"- {nome(a['team'])} {wa}-{wb} {nome(b['team'])}")
            else:
                r.append(f"- {nome(a['team'])} e {nome(b['team'])}: nessuno scontro diretto")
    if cup:
        r += ["", f"🏆 **{nome(cup[0]['team'])}** davanti: vincitrice della Quasi Cup"]
    h = C._h2h([x["team"] for x in resto], per) if len(resto) > 1 else {}
    if len(resto) > 2 and any(v for _, v in h.values()):
        r += ["", "Classifica avulsa (scontri diretti tra loro): " +
              " · ".join(f"{nome(x['team'])} {h[x['team']][0]}-{h[x['team']][1] - h[x['team']][0]}" for x in resto)]
    serve_media = any(_perche(a, b, h) != "scontri diretti" for a, b in zip(resto, resto[1:]))
    if serve_media:
        r += ["", "Media punti fatti: " + " · ".join(f"{nome(x['team'])} {_n(x['media'])}" for x in resto)]
        if any(_perche(a, b, h) == "differenza punti" for a, b in zip(resto, resto[1:])):
            r.append("Differenza punti: " + " · ".join(f"{nome(x['team'])} {_n(x['diff'], 1)}" for x in resto))
    r.append("")
    for a, b in zip(resto, resto[1:]):
        r.append(f"**{nome(a['team'])} avanti** su {nome(b['team'])} ({_perche(a, b, h)})")
    r += ["", "Posizioni: " + ", ".join(f"{x['pos']}ª {nome(x['team'])}" for x in g), ""]
    return r


def testo(s: str) -> str:
    righe, _ = C.calcola(s)
    per = {r["team"]: r["partite"] for r in righe}
    out = [f"# {titolo(s)}", ""]
    gg = gruppi(righe)
    if not gg:
        out.append("Nessuna squadra a pari record: nessuno spareggio.")
    for g in gg:
        out += blocco(g, per, config.nome)
    out.append("_Ordine degli spareggi: vincitrice della Quasi Cup, scontri diretti (classifica avulsa), media punti "
               "fatti, differenza._")
    return "\n".join(out).rstrip() + "\n"


async def manda(bot, s: str) -> str:
    """Al gruppo admin (rich message e file .md) e sul canale principale (rich message)."""
    from shared import rich
    md = testo(s)
    fatto = []
    gruppo, canale = config.gruppo_admin(), config.globali().get("main_channel_id")
    for chat, dove in ((gruppo, "gruppo admin"), (canale, "canale")):
        if not chat:
            continue
        try:
            await rich.manda(bot, chat, md)
            fatto.append(dove)
        except Exception as err:
            logger.warning("Spareggi a %s: %s", dove, err)
    if gruppo:
        try:
            f = io.BytesIO(md.encode("utf-8"))
            f.name = f"spareggi_{s}.md"
            await bot.send_document(chat_id=gruppo, document=f, filename=f.name, caption="📄 Gli spareggi in markdown")
        except Exception as err:
            logger.warning("Spareggi, file .md: %s", err)
    return "spareggi " + (" e ".join(fatto) if fatto else "non mandati")
