import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.4.14: le richieste della mini app portano la firma Ed25519 di Telegram di chi le fa, e il bot la ricontrolla
(shared/firma_telegram.py, ponte_dashboard.firma_ok). Una chiave di prova al posto di quella di Telegram."""
import base64, json, os, time
from urllib.parse import urlencode
import psycopg2
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from shared import firma_telegram as FT, ponte_dashboard as P

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
priv = Ed25519PrivateKey.generate()
FT.CHIAVE_TELEGRAM = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
BOT = 7342037359


def init_data(uid, bot=BOT, quando=None, cambia=None):
    campi = {"auth_date": str(int(quando or time.time())), "query_id": "AAH", "user": json.dumps({"id": uid, "first_name": "Marco"}, separators=(",", ":"))}
    testo = f"{bot}:WebAppData\n" + "\n".join(f"{k}={campi[k]}" for k in sorted(campi))
    campi["signature"] = base64.urlsafe_b64encode(priv.sign(testo.encode())).decode().rstrip("=")
    campi["hash"] = "x" * 64
    if cambia:
        campi.update(cambia)
    return urlencode(campi)


ok(FT.verifica(init_data(101), BOT)["id"] == 101, "firma di Telegram giusta: l'utente")
for nome, dati, bot in (("di un altro bot", init_data(101, bot=111), BOT), ("utente cambiato", init_data(101, cambia={"user": '{"id":900}'}), BOT),
                        ("vecchia di 2 giorni", init_data(101, quando=time.time() - 48 * 3600), BOT), ("senza firma", "auth_date=1&user=%7B%7D", BOT),
                        ("vuota", "", BOT)):
    try:
        FT.verifica(dati, bot); ok(False, f"accettata: {nome}")
    except ValueError as e:
        ok(True, f"rifiutata: {nome} ({e})")

c = psycopg2.connect(os.environ["PG_URL"]); c.autocommit = True
cur = c.cursor()
cur.execute(open(os.path.join(ROOT, "fantabasket-dashboard", "coda.sql")).read())
cur.execute("DELETE FROM dashboard_config"); P._bot_mini.update(t=0.0, id=None)
r = {"origine": "miniapp", "utente": {"id": 101}, "firma": init_data(101)}
ok("miniapp_bot_id" in (P.firma_ok(c, r) or ""), "senza l'id del bot della mini app: rifiutata (lo scrive il deploy)")
cur.execute("INSERT INTO dashboard_config (chiave, valore) VALUES ('miniapp_bot_id', %s)", (str(BOT),)); P._bot_mini.update(t=0.0, id=None)
ok(P.firma_ok(c, r) is None, "mini app con la firma di chi la fa: passa")
ok("altra persona" in (P.firma_ok(c, {**r, "utente": {"id": 900}}) or ""), "la firma di un GM su una richiesta a nome del Dev: rifiutata")
ok(P.firma_ok(c, {**r, "firma": None}) and P.firma_ok(c, {**r, "firma": init_data(101, bot=111)}), "senza firma o firmata per un altro bot: rifiutata")
ok(P.firma_ok(c, {"origine": "dashboard", "utente": {"id": 900}}) is None, "la dashboard di Luca (LAN e tailnet) resta com'è")
src = open(os.path.join(ROOT, "shared", "ponte_dashboard.py")).read()
ok("motivo = await asyncio.to_thread(firma_ok, c, richiesta)" in src and src.index("firma_ok, c, richiesta") < src.index("richiesta.get(\"tipo\") == \"inoltra\""),
   "il ponte controlla la firma prima di eseguire (anche gli inoltri)")
ok("firma" in open(os.path.join(ROOT, "fantabasket-miniapp", "app.py")).read().split("def _accoda")[1][:900], "la mini app mette la firma nella richiesta")
ok(all("cryptography" in open(os.path.join(ROOT, f"fantabasket-{b}", "requirements.txt")).read() for b in ("main", "aste-beta", "loucabot", "ipanchinari", "giochi", "klra")),
   "tutti i bot hanno cryptography")
ok("miniapp_bot_id" in open(os.path.join(ROOT, "deploy.sh")).read(), "il deploy scrive l'id del bot della mini app")
ok(FT.CHIAVE_TELEGRAM != "e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d"
   and "e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d" in open(os.path.join(ROOT, "shared", "firma_telegram.py")).read(),
   "nel codice la chiave pubblica di produzione di Telegram")
