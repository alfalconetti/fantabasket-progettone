import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401
"""v9.0.0 (Luca 23/12: «ci vuole veramente una corrispondenza 1 a 1 di tutte le funzioni»): TUTTI i comandi dei sei
bot, eseguiti dalla dashboard come Dev, sul database delle prove e senza Telegram né internet (tutti_un_bot.py).

Ogni comando deve rispondere qualcosa nella chat di chi agisce e senza errori. Le eccezioni, dette qui:
  * MUTI: comandi che rispondono solo dentro una conversazione a più passi (/annulla…): fuori, anche su Telegram, tacciono;
  * RETE: un errore di rete è giusto (le prove non hanno internet: il comando deve dirlo, non rompersi);
  * SALTA: /reboot (spegne il processo) e /espn_giocatori (30 richieste a ESPN con le riprove: minuti senza internet).
Un comando nuovo è provato da solo: basta che sia nel menu (comandi.py), come quello che vede la dashboard."""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
BOT = [("main", "fantabasket-main"), ("louca", "fantabasket-loucabot"), ("aste", "fantabasket-aste-beta"),
       ("ipa", "fantabasket-ipanchinari"), ("giochi", "fantabasket-giochi"), ("klra", "fantabasket-klra")]
MUTI = {"main": {"annulla_admin", "annulla_trade"}, "aste": {"annulla"}}
SALTA = {"louca": ["espn_giocatori"]}
RETE = ("rete finta", "Name or service not known", "ConnectError", "niente internet")
totale = 0
for nome, cartella in BOT:
    w = tempfile.mkdtemp()
    for f in os.listdir(os.path.join(ROOT, "tests", "config")):
        shutil.copy(os.path.join(ROOT, "tests", "config", f), w)
    open(os.path.join(w, "tok"), "w").write("123:ABC")
    pg = os.environ["PG_URL"]
    env = {**os.environ, "SETTINGS_PATH": f"{w}/settings.json", "GLOBALS_PATH": f"{w}/globals.json", "TEAMS_PATH": f"{w}/teams.json",
           "FA_CSV_PATH": f"{w}/fa_players.csv", "DB_PATH": f"{w}/aste.db", "DATABASE_URL": pg, "PG_URL": pg, "KLRA_DATABASE_URL": pg,
           "PG_PASSWORD_FILE": "/nonesiste", "BOT_TOKEN_FILE": f"{w}/tok", "MAIN_BOT_TOKEN_FILE": f"{w}/tok", "CONFIG_DIR": w,
           "GIOCHI_CONFIG_PATH": f"{w}/giochi/giochi.json", "MAIN_DIR": os.path.join(ROOT, "fantabasket-main"),
           "SALTA_COMANDI": ",".join(SALTA.get(nome, [])),
           "PYTHONPATH": ".:.." + (":" + os.path.join(ROOT, "fantabasket-loucabot") if nome == "klra" else "")}
    p = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "dashboard", "tutti_un_bot.py"), nome],
                       cwd=os.path.join(ROOT, cartella), env=env, capture_output=True, text=True, timeout=1500)
    shutil.rmtree(w, ignore_errors=True)
    if "RISULTATO " not in p.stdout:
        ok(False, f"{nome}: il bot non è partito senza Telegram\n{(p.stdout + p.stderr)[-1500:]}")
        continue
    r = json.loads(p.stdout.split("RISULTATO ", 1)[1])
    totale += len(r)
    male = {}
    for c, v in r.items():
        if c in MUTI.get(nome, ()):
            if v["uscite"] or v["errore"]:
                male[c] = f"doveva tacere fuori da una conversazione: {v}"
            continue
        if v["errore"] and not any(x in v["errore"] for x in RETE):
            male[c] = v["errore"]
        elif not v["uscite"]:
            male[c] = "nessuna risposta"
    # v9.4.0: chi scrive nel database lascia una riga nel registro o è nell'elenco del ponte (riga sul canale log)
    sys.path.insert(0, ROOT)
    from shared import scrive_dashboard as SD
    senza = {c: v["scrive"] for c, v in r.items()
             if [t for t in v.get("scrive") or [] if t not in SD.SERVIZIO] and not v.get("registro")
             and c not in SD.SCRIVE[nome]["comandi"]}
    ok(not senza, f"{nome}: chi scrive nel database ha la sua riga sul canale log (registro o elenco del ponte)"
                  + (f" — NO: {json.dumps(senza, ensure_ascii=False)[:2500]}" if senza else ""))
    ok(not male, f"{nome}: {len(r)} comandi eseguiti dalla dashboard, tutti rispondono senza errori"
                 + (f" — NO: {json.dumps(male, ensure_ascii=False)[:1500]}" if male else ""))
ok(totale >= 300, f"in tutto {totale} comandi provati (più quelli saltati)")
