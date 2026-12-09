"""
L'annuncio del rilascio sul canale log del main (v8.10.0, Luca 08/12: «dalla prossima il changelog e messaggio ai GM
lo mandi sul canale log del main al deploy»).

Al primo avvio dopo il deploy (post_init) il bot legge il suo CHANGELOG.md e manda sul canale log del main
(`log_channel_id_main`), per ogni versione non ancora annunciata (`rilasci_annunciati`):
1. «🚀 Installata la vX.Y.Z» con la voce del CHANGELOG;
2. se la voce ha il messaggio per i GM, quello da solo, pronto da inoltrare.
Le versioni dopo l'ultima annunciata, tutte (uno zip che ne porta più d'una le annuncia tutte); se non ne è stata
annunciata nessuna (la prima volta) solo l'ultima. Un riavvio senza deploy non manda niente. Se l'invio non riesce,
la versione non si segna e si riprova al prossimo avvio.

Nel CHANGELOG il messaggio per i GM sta in fondo alla voce, così:

    📣 Per i GM:
    > 🎮 QF Games: …
    > (anche su più righe)
"""
import html
import logging
import os
import re

import database as db

logger = logging.getLogger(__name__)
PERCORSO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CHANGELOG.md")
TITOLO = re.compile(r"^## v(\d+\.\d+\.\d+[a-z]?)\b")
SEGNO_GM = "📣 Per i GM:"
LIMITE = 3900


def voci(testo: str) -> list[tuple[str, str]]:
    """[(versione, corpo)] nell'ordine del file (la più nuova in fondo)."""
    out, cur, righe = [], None, []
    for r in testo.splitlines():
        m = TITOLO.match(r)
        if m:
            if cur:
                out.append((cur, "\n".join(righe).strip()))
            cur, righe = m[1], []
        elif cur:
            righe.append(r)
    if cur:
        out.append((cur, "\n".join(righe).strip()))
    return out


def dividi(corpo: str) -> tuple[str, str | None]:
    """(il changelog, il messaggio per i GM o None)."""
    righe = corpo.splitlines()
    if SEGNO_GM not in [r.strip() for r in righe]:
        return corpo.strip(), None
    i = [r.strip() for r in righe].index(SEGNO_GM)
    gm = [r.strip()[1:].lstrip() if r.strip().startswith(">") else r.strip() for r in righe[i + 1:]]
    gm = "\n".join(gm).strip()
    return "\n".join(righe[:i]).strip(), gm or None


def in_html(md: str) -> str:
    """Il markdown del CHANGELOG in HTML di Telegram: grassetto, codice, elenchi."""
    t = html.escape(md, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", t)
    t = re.sub(r"(?m)^- ", "• ", t)
    return t


def pezzi(t: str, limite: int = LIMITE) -> list[str]:
    out, cur = [], ""
    for r in t.split("\n"):
        while len(r) > limite:                         # una riga sola troppo lunga
            if cur:
                out.append(cur)
                cur = ""
            out.append(r[:limite])
            r = r[limite:]
        cand = r if not cur else cur + "\n" + r
        if len(cand) > limite:
            out.append(cur)
            cand = r
        cur = cand
    if cur:
        out.append(cur)
    return out


def da_annunciare(vv: list[tuple[str, str]], fatte: set[str]) -> list[tuple[str, str]]:
    if not vv:
        return []
    ultima = max((i for i, (v, _c) in enumerate(vv) if v in fatte), default=None)
    if ultima is None:
        return vv[-1:]
    return vv[ultima + 1:]


def fatte() -> set[str]:
    return {r["versione"] for r in db._q("SELECT versione FROM rilasci_annunciati", many=True) or []}


async def annuncia(bot, chat_id, percorso: str = PERCORSO) -> list[str]:
    """Manda le versioni non ancora annunciate. → quelle annunciate."""
    if not chat_id or not os.path.exists(percorso):
        return []
    with open(percorso, encoding="utf-8") as f:
        vv = voci(f.read())
    mandate = []
    for versione, corpo in da_annunciare(vv, fatte()):
        log, gm = dividi(corpo)
        testa = f"🚀 <b>Installata la v{html.escape(versione)}</b>"
        if gm:
            testa += "\n<i>Il messaggio per i GM è qui sotto, da inoltrare.</i>"
        try:
            for t in pezzi(testa + "\n\n" + in_html(log)):
                await bot.send_message(chat_id=chat_id, text=t, parse_mode="HTML", disable_web_page_preview=True)
            if gm:
                for t in pezzi(in_html(gm)):
                    await bot.send_message(chat_id=chat_id, text=t, parse_mode="HTML", disable_web_page_preview=True)
        except Exception as err:
            logger.warning("Annuncio della v%s non mandato: %s", versione, err)
            break
        db._q("INSERT INTO rilasci_annunciati (versione) VALUES (%s) ON CONFLICT DO NOTHING", (versione,))
        mandate.append(versione)
    return mandate
