import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""📶 La rete verso Telegram (v8.29.0, shared/rete_telegram.py): il trasporto riprova gli errori di connessione,
tempi più larghi, `con_riprova` (connessione e RetryAfter sì, timeout di lettura ed errori nostri no), e le
immagini di QF Games (grafiche.foto e modifica) che non si perdono più per un httpx.ConnectError."""
import asyncio, types
from telegram.error import BadRequest, NetworkError, RetryAfter, TimedOut
from shared import rete_telegram as RT
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)

r = RT.richiesta()
tr = r._client_kwargs["transport"]
ok(tr._pool._retries == RT.TENTATIVI_CONNESSIONE == 3 and r._client_kwargs["timeout"].connect == 10 and r._client_kwargs["timeout"].read == 20
   and r._media_write_timeout == 60, "trasporto con 3 tentativi sugli errori di connessione, tempi più larghi")
app = RT.costruttore("123456:ABCDEF").build()
ok(app.bot.request._client_kwargs["transport"]._pool._retries == 3
   and app.bot._request[0]._client_kwargs["transport"]._pool._retries == 3, "l'applicazione usa la richiesta nuova, anche per getUpdates")

ok(RT.di_connessione(NetworkError("httpx.ConnectError: ")) and RT.di_connessione(TimedOut("Pool timeout: All connections in the connection pool are occupied."))
   and not RT.di_connessione(NetworkError("httpx.ReadError: ")) and not RT.di_connessione(TimedOut("Timed out"))
   and not RT.di_connessione(BadRequest("Message is too long")) and not RT.di_connessione(ValueError("x")),
   "si riprova solo quando la richiesta non è partita")

attese = []
async def _dorme(s): attese.append(s)
setattr(RT.asyncio, "sleep", _dorme)
def fallisce(errori, valore="fatto"):
    stato = {"n": 0}
    async def fare():
        stato["n"] += 1
        if errori:
            raise errori.pop(0)
        return valore
    return fare, stato
f, st = fallisce([NetworkError("httpx.ConnectError: "), NetworkError("httpx.ConnectError: ")])
ok(asyncio.run(RT.con_riprova(f)) == "fatto" and st["n"] == 3 and attese == [2.0, 4.0], f"due errori di connessione, poi riesce {attese}")
attese.clear()
f, st = fallisce([RetryAfter(3)])
ok(asyncio.run(RT.con_riprova(f)) == "fatto" and attese == [3.5], "RetryAfter: aspetta quanto dice Telegram")
def solleva(errori, cosa):
    f, st = fallisce(errori)
    try:
        asyncio.run(RT.con_riprova(f))
        return False, st["n"]
    except cosa:
        return True, st["n"]
attese.clear()
ok(solleva([RetryAfter(300)], RetryAfter) == (True, 1) and not attese, "RetryAfter troppo lungo: errore subito")
ok(solleva([NetworkError("httpx.ReadError: ")], NetworkError) == (True, 1), "dopo l'invio (ReadError): niente secondo tentativo, niente doppioni")
ok(solleva([TimedOut("Timed out")], TimedOut) == (True, 1), "timeout di lettura: niente secondo tentativo")
ok(solleva([BadRequest("Message is too long")], BadRequest) == (True, 1), "errore nostro: subito")
ok(solleva([NetworkError("httpx.ConnectError: ")] * 3, NetworkError) == (True, 3), "tre errori di connessione: alla fine l'errore passa")

import grafiche
class Bot:
    def __init__(s, errori): s.errori, s.letti = list(errori), []
    async def send_photo(s, chat_id, photo, **k):
        s.letti.append(len(photo.read()))
        if s.errori:
            raise s.errori.pop(0)
        return types.SimpleNamespace(message_id=5)
    async def edit_message_media(s, chat_id, message_id, media, **k):
        s.letti.append(len(media.media.input_file_content))
        if s.errori:
            raise s.errori.pop(0)
setattr(grafiche, "compila", lambda tpl, dati, ppi=200: b"\x89PNG finto")
b = Bot([NetworkError("httpx.ConnectError: ")])
m = asyncio.run(grafiche.foto(b, 1, "admin.typ", {"x": 1}, "x.png"))
ok(m and m.message_id == 5 and b.letti == [10, 10], f"foto: dopo un ConnectError riprova col file intero {b.letti}")
b = Bot([NetworkError("httpx.ReadError: ")])
ok(asyncio.run(grafiche.foto(b, 1, "admin.typ", {"x": 1}, "x.png")) is None and len(b.letti) == 1, "foto: errore dopo l'invio, niente doppione: testo")
b = Bot([NetworkError("httpx.ConnectError: ")])
ok(asyncio.run(grafiche.modifica(b, 1, 2, "admin.typ", {"x": 1}, "x.png")) is True and len(b.letti) == 2, "modifica: riprova anche lei")
