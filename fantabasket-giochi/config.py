"""Configurazione di QF Games, in sola lettura: stagione, admin, dev e canali li decide il bot principale
(globals.json), le squadre e i loro GM stanno in teams.json. Chiavi di QF Games in globals.json:
log_channel_id_giochi (log tecnico; senza, quello del bot principale). Le soglie dei giochi non stanno qui ma nel
database (impostazioni.py), così il dev le cambia dal bot."""
import json
import os
import re

GLOBALS_PATH = os.environ.get("GLOBALS_PATH", "/config/globals.json")
TEAMS_PATH = os.environ.get("TEAMS_PATH", "/config/teams.json")


def globali() -> dict:
    with open(GLOBALS_PATH, encoding="utf-8") as f:
        return json.load(f)


def stagione() -> str:
    return str(globali().get("stagione_corrente", "2026"))


def admin_ids() -> list[int]:
    return [int(x) for x in globali().get("admin_ids", [])]


def dev_id() -> int | None:
    d = globali().get("dev_id")
    return int(d) if d else None


def is_dev(uid) -> bool:
    return uid is not None and dev_id() is not None and int(uid) == dev_id()


def gruppo_admin():
    return globali().get("admin_group_id")


def canale_log():
    g = globali()
    return g.get("log_channel_id_giochi") or g.get("log_channel_id_main")


def squadre() -> list[dict]:
    with open(TEAMS_PATH, encoding="utf-8") as f:
        return json.load(f)["teams"]


OSPITE = "ospite:"          # v8.8.0: la «squadra» di un ospite, ospite:ID, al posto del team_id nelle tabelle dei giochi


def ospiti_come_squadre() -> list[dict]:
    """Gli ospiti dei giochi (globals.json, shared/solo_lega) come squadre: {id: ospite:ID, nome, gm_nome, ospite}."""
    from shared import solo_lega
    return [{"id": f"{OSPITE}{o['id']}", "nome": o["nome"], "gm_nome": o["nome"], "ospite": True, "gm_ids": [o["id"]]}
            for o in solo_lega.ospiti() if "giochi" in o["bot"]]


def squadre_e_ospiti() -> list[dict]:
    return squadre() + ospiti_come_squadre()


def squadra_del_gm(uid) -> dict | None:
    """La squadra di cui uid è GM, o None: i giochi sono per i 24 GM (Luca, 04/12) e, dalla v8.8.0, per gli ospiti
    (una squadra finta ospite:ID col loro nome: stessa classifica, Luca 08/12)."""
    if uid is None:
        return None
    return next((t for t in squadre_e_ospiti() if int(uid) in [int(x) for x in t.get("gm_ids", [])]), None)


def nome(team_id: str | None) -> str:
    t = next((t for t in squadre_e_ospiti() if t["id"] == team_id), None)
    if t:
        return t["nome"]
    if team_id and team_id.startswith(OSPITE):
        return "Ospite"                  # tolto da globals.json: le sue partite restano
    return team_id or "—"


def versione() -> str:
    """L'ultima versione del CHANGELOG di QF Games."""
    try:
        t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "CHANGELOG.md"), encoding="utf-8").read()
        v = re.findall(r"^## (v[0-9][0-9A-Za-z.\-]*)", t, re.M)
        return v[-1] if v else "sconosciuta"
    except Exception:
        return "sconosciuta"
