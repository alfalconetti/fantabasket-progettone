"""
Rich messages di Telegram (Bot API 10.1, giugno 2026: titoli, elenchi, tabelle, blocchi; v8.11.0). La libreria
(python-telegram-bot 22.8) arriva alla Bot API 10.0: il metodo `sendRichMessage` si chiama direttamente con
`bot.do_api_request`. Se Telegram lo rifiuta (o la libreria non lo sa mandare) si manda il testo normale in HTML:
i titoli «#» diventano grassetti. Quando la libreria li supporterà, si cambia solo `manda`.
"""
import html
import logging
import re

logger = logging.getLogger(__name__)
LIMITE = 32000


def in_html(md: str) -> str:
    """Il markdown semplice (titoli, **grassetto**, elenchi «- ») in HTML di Telegram, per il ripiego."""
    out = []
    for r in md.splitlines():
        t = html.escape(r, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"(?<![*\w])_(.+?)_(?!\w)", r"<i>\1</i>", t)
        m = re.match(r"^(#{1,6})\s+(.*)$", t)
        if m:
            t = f"<b>{m[2]}</b>" if len(m[1]) > 1 else f"<b>{m[2].upper()}</b>"
        t = re.sub(r"^- ", "• ", t)
        out.append(t)
    return "\n".join(out)


def pezzi(t: str, limite: int = 3900) -> list[str]:
    out, cur = [], ""
    for r in t.split("\n"):
        cand = r if not cur else cur + "\n" + r
        if len(cand) > limite and cur:
            out.append(cur)
            cand = r
        cur = cand
    if cur:
        out.append(cur)
    return out


async def manda(bot, chat_id, markdown: str) -> str:
    """Manda `markdown` come rich message; se non si può, in HTML (a pezzi). → «rich» o «html»."""
    if len(markdown) <= LIMITE:
        try:
            await bot.do_api_request("sendRichMessage", api_kwargs={"chat_id": chat_id, "markdown": markdown})
            return "rich"
        except Exception as err:
            logger.warning("Rich message non mandato a %s (%s): lo mando in HTML", chat_id, err)
    for t in pezzi(in_html(markdown)):
        await bot.send_message(chat_id=chat_id, text=t, parse_mode="HTML", disable_web_page_preview=True)
    return "html"
