"""
Le risposte di un bot catturate invece che mandate (v9.0.0, per la dashboard di Luca, 23/12: «ci vuole veramente
una corrispondenza 1 a 1 di tutte le funzioni»).

La dashboard non rifà i comandi: manda al bot un aggiornamento come quello di Telegram (un comando, un testo, un
bottone premuto) e il bot lo passa ai suoi handler, con gli stessi controlli. Mentre l'aggiornamento gira, ogni
chiamata all'API di Telegram verso la chat privata di chi agisce non parte: diventa una «uscita» (messaggio, foto,
documento, modifica, avviso di un bottone) che torna alla dashboard. Le chiamate verso altre chat (gruppi, canale
log, messaggi ad altri GM) partono davvero, come se il comando l'avesse scritto su Telegram.

Il punto di aggancio è la richiesta HTTP del bot (`RichiestaCatturabile`, usata da rete_telegram.richiesta()):
passa da lì sia `message.reply_text` sia `context.bot.send_message`. La cattura vale solo dentro il task che la
attiva (contextvars): i job e gli altri aggiornamenti, che girano in altri task, non ne risentono.

v9.3.2 (Luca 23/12: «e se si scrive in entrambe?»): la chat della coda è una chat sua, `chat_coda(uid)` =
2^52 + uid, fuori dagli id di Telegram (al massimo 52 bit). Così le conversazioni a più passi (ConversationHandler,
che tiene lo stato per chat e utente) di Telegram e della dashboard/mini app non si mescolano. Restano in comune le
cose della persona (user_data, squadra, ruolo). Le chiamate verso la chat della coda fuori da una cattura (un job,
un promemoria programmato da lì) vanno alla chat vera della persona: `RichiestaCatturabile` riscrive l'id.
"""
import base64
import contextvars
import itertools
import time

from telegram.request import HTTPXRequest

_attiva: contextvars.ContextVar = contextvars.ContextVar("cattura_dashboard", default=None)
_ids = itertools.count(int(time.time()) % 10**6 * 1000)
BASE_CODA = 2 ** 52                    # gli id di Telegram stanno sotto: la chat della coda non è mai una vera


def chat_coda(uid: int) -> int:
    """La chat privata «della coda» di una persona (v9.3.2)."""
    return BASE_CODA + int(uid)


def uid_reale(chat_id) -> int:
    """L'id vero dietro una chat della coda (o l'id stesso, se è una chat vera)."""
    try:
        c = int(chat_id)
    except (TypeError, ValueError):
        return chat_id
    return c - BASE_CODA if c >= BASE_CODA else c

SILENZIOSI = {"sendChatAction", "setMessageReaction"}                    # niente uscita, solo «fatto»
MODIFICHE = {"editMessageText", "editMessageCaption", "editMessageReplyMarkup", "editMessageMedia"}
FILE = {"sendPhoto": "foto", "sendDocument": "documento", "sendAnimation": "foto", "sendVideo": "documento",
        "sendAudio": "documento", "sendVoice": "documento", "sendSticker": "foto"}


def nuovo_id() -> int:
    return next(_ids)


class Cattura:
    """Le uscite di un'esecuzione, nella chat privata `chat_id` (chi agisce, o chi viene impersonato)."""

    def __init__(self, chat_id: int, utente: dict | None = None):
        self.chat_id = int(chat_id)                     # la persona (id vero)
        self.chat = chat_coda(self.chat_id)             # la chat dell'aggiornamento (v9.3.2)
        self.utente = utente or {"id": self.chat_id, "is_bot": False, "first_name": str(chat_id)}
        self.uscite: list[dict] = []
        self.errore: str | None = None

    def attiva(self):
        return _attiva.set(self)

    @staticmethod
    def disattiva(gettone) -> None:
        _attiva.reset(gettone)

    # ── cosa restituire al bot, come farebbe Telegram ────────────────────────────────────────────────────────────
    def messaggio(self, mid: int, **altro) -> dict:
        return {"message_id": mid, "date": int(time.time()), "chat": {"id": self.chat, "type": "private"},
                "from": {"id": 0, "is_bot": True, "first_name": "bot"}, **altro}

    def intercetta(self, metodo: str, parametri: dict, file: dict):
        """Il risultato da dare al bot, o None se la chiamata non riguarda questa chat (e allora parte davvero)."""
        chat = parametri.get("chat_id")
        if metodo == "answerCallbackQuery":
            if parametri.get("text"):
                self.uscite.append({"tipo": "avviso", "testo": parametri["text"], "alert": bool(parametri.get("show_alert"))})
            return True
        if chat is None or str(chat) not in (str(self.chat_id), str(self.chat)):   # la chat della coda o la vera
            return None
        if metodo in SILENZIOSI:
            return True
        tastiera = _tastiera(parametri.get("reply_markup"))
        if metodo == "sendMessage":
            mid = nuovo_id()
            self.uscite.append({"tipo": "messaggio", "id": mid, "testo": parametri.get("text", ""),
                                "html": parametri.get("parse_mode") == "HTML", "tastiera": tastiera})
            return self.messaggio(mid, text=parametri.get("text", ""))
        if metodo in MODIFICHE:
            mid = int(parametri.get("message_id") or 0)
            u = {"tipo": "modifica", "id": mid, "tastiera": tastiera}
            if "text" in parametri or "caption" in parametri:
                u["testo"] = parametri.get("text", parametri.get("caption"))
                u["html"] = parametri.get("parse_mode") == "HTML"
            if metodo == "editMessageMedia":
                media = parametri.get("media") or {}
                u.update(_file(media.get("media"), file, "foto" if media.get("type") == "photo" else "documento"))
                if media.get("caption") is not None:
                    u["testo"], u["html"] = media["caption"], media.get("parse_mode") == "HTML"
            self.uscite.append(u)
            return self.messaggio(mid, text=u.get("testo") or "")
        if metodo == "deleteMessage":
            self.uscite.append({"tipo": "cancella", "id": int(parametri.get("message_id") or 0)})
            return True
        if metodo in FILE:
            chiave = {"sendPhoto": "photo", "sendDocument": "document", "sendAnimation": "animation",
                      "sendVideo": "video", "sendAudio": "audio", "sendVoice": "voice", "sendSticker": "sticker"}[metodo]
            return self._file(FILE[metodo], parametri.get(chiave), parametri, file, tastiera)
        if metodo == "sendMediaGroup":
            risposta = []
            for m in parametri.get("media") or []:
                tipo = "foto" if m.get("type") == "photo" else "documento"
                risposta.append(self._file(tipo, m.get("media"), m, file, None))
            return risposta
        # tutto il resto verso questa chat (pin, sondaggi…): si segna e si dice «fatto»
        self.uscite.append({"tipo": "altro", "metodo": metodo})
        return True

    def _file(self, tipo, valore, parametri, file, tastiera) -> dict:
        mid = nuovo_id()
        u = {"tipo": tipo, "id": mid, "testo": parametri.get("caption") or "",
             "html": parametri.get("parse_mode") == "HTML", "tastiera": tastiera, **_file(valore, file, tipo)}
        self.uscite.append(u)
        if tipo == "foto":
            return self.messaggio(mid, photo=[{"file_id": f"dashboard-{mid}", "file_unique_id": f"d{mid}",
                                               "width": 1, "height": 1}])
        return self.messaggio(mid, document={"file_id": f"dashboard-{mid}", "file_unique_id": f"d{mid}",
                                             "file_name": u.get("nome") or "file"})


def _tastiera(rm) -> list | None:
    if not isinstance(rm, dict) or "inline_keyboard" not in rm:
        return None
    return [[{"testo": b.get("text", ""), **({"data": b["callback_data"]} if "callback_data" in b else {}),
              **({"url": b["url"]} if "url" in b else {})} for b in riga] for riga in rm["inline_keyboard"]]


def _file(valore, file: dict, tipo: str) -> dict:
    """Il contenuto di un file mandato: caricato (attach://nome o il parametro stesso) o un file_id già su Telegram."""
    if isinstance(valore, str) and valore.startswith("attach://"):
        valore = file.get(valore[len("attach://"):])
    if isinstance(valore, tuple):                                    # (nome, contenuto, mime) dal multipart
        nome, contenuto, mime = valore
        if hasattr(contenuto, "read"):
            contenuto = contenuto.read()
        return {"nome": nome, "mime": mime or ("image/png" if tipo == "foto" else "application/octet-stream"),
                "dati": base64.b64encode(contenuto).decode()}
    if isinstance(valore, str):
        return {"file_id": valore}
    return {}


class RichiestaCatturabile(HTTPXRequest):
    """HTTPXRequest che, durante una cattura, risponde lei alle chiamate verso la chat di chi agisce."""

    async def post(self, url, request_data=None, *args, **kwargs):
        c = _attiva.get()
        if c is not None and request_data is not None:
            file = {}
            for p in request_data._parameters:                     # i file caricati, per nome di campo
                for f in p.input_files or []:
                    file[f.attach_name or p.name] = f.field_tuple
            parametri = dict(request_data.parameters)
            for nome, t in file.items():
                parametri.setdefault(nome, t)
            r = c.intercetta(url.rsplit("/", 1)[-1], parametri, file)
            if r is not None:
                return r
        if request_data is not None:
            _a_chat_vera(request_data)
        return await super().post(url, request_data, *args, **kwargs)


def _a_chat_vera(request_data) -> None:
    """Una chiamata che esce davvero verso una chat della coda (un job programmato da lì): alla chat vera."""
    import dataclasses
    for i, p in enumerate(request_data._parameters):
        if p.name in ("chat_id", "from_chat_id") and isinstance(p.value, int) and p.value >= BASE_CODA:
            request_data._parameters[i] = dataclasses.replace(p, value=p.value - BASE_CODA)
