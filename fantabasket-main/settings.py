import json
import os
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

SETTINGS_PATH = os.environ.get("SETTINGS_PATH", "/config/settings.json")
GLOBALS_PATH  = os.environ.get("GLOBALS_PATH",  "/config/globals.json")


def get() -> dict:
    with open(SETTINGS_PATH, encoding="utf-8") as f:
        return json.load(f)

def load_globals() -> dict:
    with open(GLOBALS_PATH, encoding="utf-8") as f:
        return json.load(f)

def save_globals(data: dict):
    """v9.4.17: atomica (shared/file_json): un riavvio a metà non lascia più globals.json troncato."""
    from shared import file_json
    file_json.scrivi(GLOBALS_PATH, data)


def aggiorna_globals(funzione):
    """v9.4.17: leggi-cambia-scrivi di globals.json sotto lock; funzione(g) cambia il dict sul posto."""
    from shared import file_json
    return file_json.aggiorna(GLOBALS_PATH, funzione)

# ── cap ────────────────────────────────────────────────────────────────────────

def cap_massimo() -> int:
    """Cap regular season (150M). Alias per compatibilità."""
    return get()["cap_regular"]

def luxury_cap() -> int:
    """Cap dinamico: offseason=165M, regular=150M."""
    f = fase()
    if f.startswith("offseason"):
        return get()["cap_offseason"]
    return get()["cap_regular"]

def cap_limite() -> int:
    """Alias di luxury_cap() — nome più chiaro."""
    return luxury_cap()

def cap_limite_team(team: dict | None) -> int:
    """Tetto di una squadra adesso: in offseason 165M per tutti, in regular season
    150M meno l'eventuale cap penalizzato della squadra (stessa regola delle trade)."""
    if fase().startswith("offseason"):
        return get()["cap_offseason"]
    return get()["cap_regular"] - int((team or {}).get("cap_penalizzato") or 0)

def salary_floor() -> int:
    return get()["salary_floor"]

# ── roster ─────────────────────────────────────────────────────────────────────

def max_roster() -> int:
    return get()["roster_max"]

def min_roster() -> int:
    return get()["roster_min_regular"]

# minimi per ruolo, ore per dichiarare il ruolo e gli altri numeri del regolamento: shared/regole.py
# (stesso settings.json, con i default se la chiave manca)
def min_guardie() -> int:
    from shared import regole
    return regole.minimi_ruolo()["G"]

def min_ali() -> int:
    from shared import regole
    return regole.minimi_ruolo()["F"]

def min_centri() -> int:
    from shared import regole
    return regole.minimi_ruolo()["C"]

def slot_massimo() -> int:
    """Alias di max_roster()."""
    return max_roster()

# ── contratti ──────────────────────────────────────────────────────────────────

def max_rinnovi_standard() -> int:
    return get()["max_rinnovi_standard"]

def stepien_anni() -> int:
    return get()["stepien_anni"]

def soglia_anni_2() -> int:
    return get()["soglia_anni_2"]

def soglia_anni_3() -> int:
    return get()["soglia_anni_3"]

def ore_comunicazione_ruolo() -> int:
    from shared import regole
    return regole.ore_dichiarazione_ruolo()

def doncic_soglia_1() -> int:
    return get()["doncic_soglia_1"]

def doncic_soglia_2() -> int:
    return get()["doncic_soglia_2"]

# ── globals ────────────────────────────────────────────────────────────────────

def fase() -> str:
    return load_globals()["fase"]

def stagione_corrente() -> str:
    return load_globals()["stagione_corrente"]

def admin_ids() -> list:
    return load_globals().get("admin_ids", [])

def is_admin(user_id: int) -> bool:
    return int(user_id) in [int(a) for a in admin_ids()]

def dev_id() -> int | None:
    return load_globals().get("dev_id")

def admin_group_id() -> int | None:
    return load_globals().get("admin_group_id")

def audit_group_id() -> int | None:
    """v7.29.0: il gruppo di audit (anti-tanking, job periodici, dettagli); se non c'è, il gruppo admin."""
    g = load_globals()
    return g.get("audit_group_id") or g.get("admin_group_id")

def log_channel_id() -> int | None:
    return load_globals().get("log_channel_id")

# ── business logic ─────────────────────────────────────────────────────────────

def anni_minimi_contratto(importo: int) -> int:
    """Anni minimi obbligatori per importo (20M→2, 35M→3)."""
    if importo >= soglia_anni_3():
        return 3
    if importo >= soglia_anni_2():
        return 2
    return 1

def minimo_contratto_per_media(fantamedia: float) -> int:
    """Compenso minimo per rinnovi/firme in base alla fantamedia."""
    # v7.32.0: la fascia più alta con «da» ≤ fantamedia, così una media tra due fasce (10,995) non torna a 1
    minimo = 1
    for fascia in sorted(get()["tabella_minimo_contratto"], key=lambda f: f["da"]):
        if fascia["da"] <= fantamedia:
            minimo = fascia["minimo"]
    return minimo


# ── decorators ─────────────────────────────────────────────────────────────────

def solo_privato(func):
    """Decorator: ignora silenziosamente il comando se non siamo in chat privata."""
    import functools
    from telegram import Update
    from telegram.ext import ContextTypes

    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        if update.effective_chat and update.effective_chat.type != "private":
            # nel gruppo admin una riga che rimanda al privato (Luca, 30/10: prima silenzio, sembrava rotto);
            # negli altri gruppi resta il silenzio, per non fare rumore davanti ai GM
            if update.effective_chat.id == admin_group_id() and update.effective_message:
                try:
                    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
                    cmd = ((update.effective_message.text or "").split() or ["/"])[0].split("@")[0]
                    nome = context.bot.username
                    await update.effective_message.reply_text(
                        f"↪️ {cmd} funziona solo in privato: scrivimelo lì.",
                        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Apri la chat", url=f"https://t.me/{nome}")]])
                        if nome else None)
                except Exception:
                    ingoiato(dato=True)
            return
        return await func(update, context, *args, **kwargs)
    wrapper._solo_privato = True
    return wrapper


FASI_TRADE_APERTE = {
    "regular-season-fa",
    "offseason-rinnovi",
    "offseason-draft",
    "offseason-rfa",
    "offseason-fa",
    "offseason-ruoli",
}

FASI_FA_APERTA = {
    "regular-season-fa",
    "offseason-fa",
    "offseason-ruoli",
}

# Fasi con ruoli "attivi": dichiarazioni post-trade/firma e cambi ruolo
# (definite nel modulo condiviso col bot aste)
from shared.ruoli_core import FASI_RUOLI_RS  # noqa: E402

FASI_MERCATO_APERTO = {
    "regular-season-fa",
    "offseason-fa",
    "offseason-ruoli",
}


# RFA dichiarati e trade (Luca, 12/10/2026). Prima che partano le aste RFA un RFA scambiato
# perde la dichiarazione: chi lo cede può dichiararne un altro, chi lo riceve ha un x0 qualsiasi.
# Con le aste aperte (dalla fase RFA) la dichiarazione segue il giocatore e dopo la trade ogni
# squadra può averne al massimo uno.
FASI_RFA_PRIMA_DELLE_ASTE = {"offseason-rinnovi", "offseason-draft"}


def rfa_perso_in_trade() -> bool:
    """Un RFA dichiarato scambiato adesso perde la dichiarazione."""
    return fase() in FASI_RFA_PRIMA_DELLE_ASTE


def trade_aperte() -> bool:
    return fase() in FASI_TRADE_APERTE

def fa_aperta() -> bool:
    return fase() in FASI_FA_APERTA


def richiede_fase(*fasi_ok: str, msg: str | None = None):
    """
    Decorator: blocca il comando se la fase corrente non è tra quelle consentite.
    """
    import functools
    from telegram import Update
    from telegram.ext import ContextTypes

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
            f = fase()
            if f not in fasi_ok:
                testo = msg or f"❌ Comando non disponibile nella fase corrente (<b>{f}</b>)."
                if update.effective_message:
                    await update.effective_message.reply_text(testo, parse_mode="HTML")
                return
            return await func(update, context, *args, **kwargs)
        return wrapper
    return decorator
