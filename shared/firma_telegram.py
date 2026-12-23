"""
La firma di Telegram delle richieste della mini app, ricontrollata dai bot (v9.4.14, Luca 23/12).

Prima i bot si fidavano dell'id scritto nella richiesta dalla mini app: chi avesse preso il container della mini app
(l'unica cosa su internet) avrebbe potuto scrivere richieste a nome di chiunque, anche di un admin. Ora ogni richiesta
della mini app porta i dati di avvio che Telegram dà alla pagina (initData) e il bot li verifica con la **firma Ed25519
di Telegram** («Validating data for Third-Party Use»): basta la chiave pubblica di Telegram e l'id del bot della mini
app, niente token. La mini app non ha la chiave privata di Telegram, quindi non può inventare la firma di qualcuno: può
solo ripetere quella di chi l'ha aperta nelle ultime ORE_VALIDE ore.

Il testo firmato: «<bot_id>:WebAppData», a capo, poi tutti i campi tranne hash e signature, in ordine alfabetico,
«chiave=valore» uno per riga; signature in base64url.
"""
import base64
import json
import time
from urllib.parse import parse_qsl

CHIAVE_TELEGRAM = "e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d"   # produzione (core.telegram.org/bots/webapps)
ORE_VALIDE = 24          # Telegram firma di nuovo a ogni apertura; oltre, si riapre la mini app


def verifica(init_data: str, bot_id: int | str, chiave_hex: str | None = None, adesso: float | None = None,
             ore: float = ORE_VALIDE) -> dict:
    """L'utente (dict di Telegram) se la firma è di Telegram, per quel bot e abbastanza recente; se no ValueError."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if not init_data or not bot_id:
        raise ValueError("senza firma di Telegram")
    campi = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    firma = campi.pop("signature", None)
    campi.pop("hash", None)
    if not firma:
        raise ValueError("senza firma Ed25519 di Telegram")
    testo = f"{int(bot_id)}:WebAppData\n" + "\n".join(f"{k}={campi[k]}" for k in sorted(campi))
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(chiave_hex or CHIAVE_TELEGRAM)).verify(
            base64.urlsafe_b64decode(firma + "=" * (-len(firma) % 4)), testo.encode())
    except (InvalidSignature, ValueError, TypeError) as e:
        raise ValueError("firma di Telegram non valida") from e
    try:
        quando = int(campi.get("auth_date", "0"))
    except ValueError:
        raise ValueError("data della firma non valida")
    if (adesso or time.time()) - quando > ore * 3600:
        raise ValueError("firma di Telegram scaduta: riapri la mini app")
    try:
        u = json.loads(campi.get("user") or "{}")
    except ValueError:
        raise ValueError("utente della firma non leggibile")
    if not u.get("id"):
        raise ValueError("firma senza utente")
    return u
