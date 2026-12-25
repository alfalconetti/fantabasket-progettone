import json
import csv
import os
import unicodedata
import difflib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

GLOBALS_PATH = os.environ.get("GLOBALS_PATH", "/config/globals.json")
FA_CSV_PATH  = os.environ.get("FA_CSV_PATH",  "/config/fa_players.csv")

ROME = ZoneInfo("Europe/Rome")


def load_globals() -> dict:
    with open(GLOBALS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_admin_ids() -> list[int]:
    return load_globals()["admin_ids"]


def get_channel_id() -> int:
    return load_globals()["channel_id"]


def get_admin_group_id() -> int | None:
    return load_globals().get("admin_group_id")


def get_log_channel_id() -> int | None:
    return load_globals().get("log_channel_id")


def get_stagione_corrente() -> str:
    return load_globals().get("stagione_corrente", "2026")


def is_mercato_aperto() -> bool:
    return load_globals().get("mercato_aperto", True)


# ── normalizzazione diacritici ────────────────────────────────────────────────

_SOSIA = str.maketrans({"а": "a", "е": "e", "ё": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "к": "k", "м": "m", "т": "t", "в": "b", "н": "h",
     "А": "a", "Е": "e", "Ё": "e", "О": "o", "Р": "p", "С": "c", "У": "y", "Х": "x", "І": "i", "Ј": "j", "К": "k", "М": "m", "Т": "t", "В": "b", "Н": "h"})   # v9.4.29: le cirilliche uguali alle latine (come shared/lettura.SOSIA)


def normalizza(s: str) -> str:
    return unicodedata.normalize("NFD", s.translate(_SOSIA)).encode("ascii", "ignore").decode().lower().strip()


def get_fa_rows() -> list[dict]:
    """
    Restituisce la lista FA.
    In beta: da PostgreSQL (giocatori senza contratto attivo).
    Fallback: CSV (modalità isolata PG non disponibile).
    """
    import pg_client
    if pg_client.pg_disponibile():
        return pg_client.get_fa_rows_pg()
    # Fallback CSV
    rows = []
    with open(FA_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({
                "nome":       row["nome"].strip(),
                "fantamedia": row.get("fantamedia", "").strip(),
                "firmato":    row.get("firmato", "0").strip(),
            })
    return rows


def get_fa_players() -> list[str]:
    return [r["nome"] for r in get_fa_rows() if r["firmato"] == "0"]


def segna_giocatore_firmato(nome: str):
    """
    In beta: no-op — la firma è gestita dalla transazione PG.
    Fallback CSV in modalità isolata.
    """
    import pg_client
    if pg_client.pg_disponibile():
        return  # il giocatore sparisce dalla FA list automaticamente via PG
    # Fallback CSV
    import shutil
    rows_csv = []
    with open(FA_CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows_csv = list(reader)
    tmp = FA_CSV_PATH + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["nome", "fantamedia", "firmato"])
        writer.writeheader()
        for r in rows_csv:
            if normalizza(r["nome"].strip()) == normalizza(nome):
                r["firmato"] = "1"
            writer.writerow(r)
    shutil.move(tmp, FA_CSV_PATH)


_SUFFISSI_COGNOME = {"jr", "sr", "ii", "iii", "iv"}


def _cognome(nome: str) -> str:
    """Ultimo token del nome ignorando i suffissi (Jr., Sr., II, III, IV)."""
    tokens = nome.split()
    while len(tokens) > 1 and tokens[-1].lower().rstrip(".") in _SUFFISSI_COGNOME:
        tokens.pop()
    return tokens[-1] if tokens else nome


def trova_giocatore_fa(input_nome: str) -> tuple[str | None, str | None, list[str]]:
    players = get_fa_players()
    norm_input = normalizza(input_nome)
    norm_map = {normalizza(p): p for p in players}

    if norm_input in norm_map:
        return norm_map[norm_input], None, []
    # le stesse parole in un altro ordine («Clowney Noah»; Luca, 31/10)
    from shared.parole_nome import stesse_parole, ordinata
    invertiti = [p for p in players if stesse_parole(input_nome, p)]
    if len(invertiti) == 1:
        return invertiti[0], None, []

    cognome_input = _cognome(norm_input)
    per_cognome = [p for norm_p, p in norm_map.items()
                   if _cognome(norm_p) == cognome_input]
    if len(per_cognome) == 1:
        return per_cognome[0], None, []
    if len(per_cognome) > 1:
        return None, None, per_cognome

    # fuzzy sul cognome — prima suggerisce il cognome, poi eventualmente mostra omonimi
    cognomi_unici = list({_cognome(normalizza(p)) for p in players})
    matches_cog = difflib.get_close_matches(cognome_input, cognomi_unici, n=1, cutoff=0.75)
    if matches_cog:
        cognome_trovato = matches_cog[0]
        per_cognome_fuzzy = [p for norm_p, p in norm_map.items()
                             if _cognome(norm_p) == cognome_trovato]
        if len(per_cognome_fuzzy) == 1:
            return None, per_cognome_fuzzy[0], []
        if len(per_cognome_fuzzy) > 1:
            # Omonimi: suggerisce il cognome originale come conferma, con lista per dopo
            cognome_originale = _cognome(per_cognome_fuzzy[0])
            return None, f"__cognome__{cognome_originale}", per_cognome_fuzzy

    # fuzzy sul nome completo, anche in un altro ordine
    matches = difflib.get_close_matches(norm_input, norm_map.keys(), n=1, cutoff=0.7)
    if matches:
        return None, norm_map[matches[0]], []
    per_ordine = {ordinata(p): p for p in players}
    matches = difflib.get_close_matches(ordinata(input_nome), per_ordine.keys(), n=1, cutoff=0.7)
    if matches:
        return None, per_ordine[matches[0]], []

    return None, None, []


def trova_giocatore_generico(input_nome: str, lista: list[str]) -> tuple[str | None, str | None]:
    norm_input = normalizza(input_nome)
    norm_map = {normalizza(p): p for p in lista}
    if norm_input in norm_map:
        return norm_map[norm_input], None
    from shared.parole_nome import stesse_parole, ordinata    # anche in un altro ordine (Luca, 31/10)
    invertiti = [p for p in lista if stesse_parole(input_nome, p)]
    if len(invertiti) == 1:
        return invertiti[0], None
    matches = difflib.get_close_matches(norm_input, norm_map.keys(), n=1, cutoff=0.7)
    if matches:
        return None, norm_map[matches[0]]
    per_ordine = {ordinata(p): p for p in lista}
    matches = difflib.get_close_matches(ordinata(input_nome), per_ordine.keys(), n=1, cutoff=0.7)
    if matches:
        return None, per_ordine[matches[0]]
    return None, None


# ── date/time ─────────────────────────────────────────────────────────────────

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_iso(s: str) -> datetime:
    return datetime.fromisoformat(s)


def format_dt(s: str) -> str:
    dt = parse_iso(s).astimezone(ROME)
    return dt.strftime("%d/%m/%Y %H:%M")


def format_dt_short(s: str) -> str:
    """Solo giorno/mese ora:minuti — per storico offerte."""
    dt = parse_iso(s).astimezone(ROME)
    return dt.strftime("%d/%m %H:%M")


# ── formattazione messaggio canale ────────────────────────────────────────────

def _footer_chiusa(asta: dict, offerte: list, teams_map: dict, corrente: str) -> str:
    is_rfa = asta["tipo"] == "RFA"
    ore = 12 if is_rfa else 48
    ultima = f"\n🕐 Ultima offerta: {format_dt(offerte[-1]['timestamp'])}" if offerte else ""
    if asta["offerente_team_id"]:
        team_nome = teams_map.get(asta["offerente_team_id"], asta["offerente_team_id"])
        return (
            f"{corrente}{ultima}\n\n"
            f"🔒 <b>ASTA CHIUSA</b>\n"
            f"⏳ <b>{team_nome}</b> ha {ore}h per scegliere gli anni del contratto\n"
            f"<i>(dalla chiusura: {format_dt(asta['conclusa_at'])})</i>"
        )
    else:
        prop_nome = teams_map.get(asta["squadra_proprietaria"], "") if asta["squadra_proprietaria"] else ""
        return (
            f"{corrente}\n\n"
            f"🔒 <b>ASTA CHIUSA — nessuna offerta</b>\n"
            f"⏳ {prop_nome} può firmare o lasciare andare il giocatore"
        )


def _footer_pareggio(asta: dict, teams_map: dict, corrente: str) -> str:
    anni = int(asta["anni_offerti"]) if asta["anni_offerti"] else None
    anni_label = str(anni) if anni else "?"
    prop_nome = teams_map.get(asta["squadra_proprietaria"], "") if asta["squadra_proprietaria"] else ""
    auto = ("\n⏰ <i>Tempo scaduto: il vincitore non ha scelto gli anni, minimi per fascia d'ufficio</i>"
            if "anni_automatici" in asta.keys() and asta["anni_automatici"] else "")
    return (
        f"{corrente} × {anni_label} ann{'o' if anni == 1 else 'i'}{auto}\n\n"
        f"⚖️ <b>IN ATTESA DI PAREGGIO</b>\n"
        f"⏳ <b>{prop_nome}</b> ha 24h per decidere se pareggiare\n"
        f"<i>(dalla chiusura: {format_dt(asta['conclusa_at'])})</i>"
    )


def _footer_conclusa(asta: dict, offerte: list, teams_map: dict) -> str:
    """Chi ha firmato davvero (col pareggio il proprietario) e a quanto; aste vecchie: il vincitore."""
    k = asta.keys()
    # chi ha firmato davvero (col pareggio il proprietario) e a quanto; aste vecchie: il vincitore
    chi_firma = (asta["team_firma"] if "team_firma" in k and asta["team_firma"] else asta["offerente_team_id"])
    importo_f = (asta["importo_firma"] if "importo_firma" in k and asta["importo_firma"] else asta["offerta_corrente"])
    team_firma = teams_map.get(chi_firma, chi_firma) if chi_firma else "?"
    pareggio = (" (pareggio)" if asta["tipo"] == "RFA" and asta["offerente_team_id"] and chi_firma
                and chi_firma == asta["squadra_proprietaria"] and chi_firma != asta["offerente_team_id"] else "")
    anni_c = asta["anni_contratto"] if asta["anni_contratto"] else "?"
    firmato = f"\n✍️ Firmato: {format_dt(asta['firmato_at'])}" if asta["firmato_at"] else ""
    ultima = f"\n🕐 Ultima offerta: {format_dt(offerte[-1]['timestamp'])}" if offerte else ""
    note = (asta["note_tempo"] or "").splitlines() if "note_tempo" in k else []
    tempo = "".join(f"\n⏰ <i>Tempo scaduto: {x}</i>" for x in note)
    return (
        f"💰 <b>{importo_f}M × {anni_c} ann{'o' if anni_c == 1 else 'i'} — {team_firma}{pareggio}</b>"
        f"{tempo}{ultima}{firmato}\n\n✅ <b>CONTRATTO FIRMATO</b>"
    )


def build_canale_message(asta: dict, offerte: list, teams_map: dict, aperta_da: str = None) -> str:
    tipo_label = "🔴 RFA" if asta["tipo"] == "RFA" else "🟢 FREE AGENCY"

    if asta["tipo"] == "RFA" and asta["squadra_proprietaria"]:
        prop_nome = teams_map.get(asta["squadra_proprietaria"], asta["squadra_proprietaria"])
        vec_comp = asta["vecchio_compenso"]
        vec_str = f" · vecchio contratto: {vec_comp}M" if vec_comp else ""
        header = f"{tipo_label} — <b>{asta['giocatore']}</b> <i>(diritti: {prop_nome}{vec_str})</i>"
    else:
        header = f"{tipo_label} — <b>{asta['giocatore']}</b>"

    if aperta_da:
        header += f"\n<i>Aperta da {aperta_da}</i>"

    if offerte:
        righe = []
        for i, o in enumerate(offerte, 1):
            team_nome = teams_map.get(o["team_id"], o["team_id"])
            ts = format_dt_short(o["timestamp"])
            righe.append(f"{i}. {team_nome} — {o['importo']}M <i>({ts})</i>")
        # v9.4.29 (Luca 25/12: «se sai fare la cosa di compattare i testi si può fare finalmente anche sulle aste»): lo
        # storico in un blocco espandibile di Telegram, le prime righe e «mostra tutto» (l'offerta attuale è sotto)
        storico = f"<i>Storico offerte ({len(offerte)}):</i>\n<blockquote expandable>" + "\n".join(righe) + "</blockquote>"
    else:
        storico = "<i>Nessuna offerta ancora.</i>"

    if asta["offerta_corrente"] > 0 and asta["offerente_team_id"]:
        team_nome = teams_map.get(asta["offerente_team_id"], asta["offerente_team_id"])
        corrente = f"💰 <b>Offerta attuale: {asta['offerta_corrente']}M — {team_nome}</b>"
    else:
        corrente = "💰 <b>Nessuna offerta</b>"

    stato = asta["stato"]
    if stato == "APERTA":
        ultima = f"\n🕐 Ultima offerta: {format_dt_short(offerte[-1]['timestamp'])}" if offerte else ""
        footer = f"{corrente}{ultima}\n⏰ Scade: {format_dt(asta['scade_at'])}"
    elif stato == "CHIUSA":
        footer = _footer_chiusa(asta, offerte, teams_map, corrente)
    elif stato == "PAREGGIO":
        footer = _footer_pareggio(asta, teams_map, corrente)
    elif stato == "ANNULLATA":
        footer = f"{corrente}\n\n❌ <b>ASTA ANNULLATA</b>"
    else:  # CONCLUSA
        footer = _footer_conclusa(asta, offerte, teams_map)

    sep = "━━━━━━━━━━━━━━━━━━"
    return f"{header}\n{sep}\n\n{storico}\n\n{sep}\n{footer}"


# ── helper cap/slot per display (PG-first) ────────────────────────────────────

def cap_slot_display(team: dict, stagione: str) -> tuple[int, int]:
    """
    Restituisce (cap_totale, slot_totali) per la visualizzazione.
    PG-first, fallback JSON in modalità isolata.
    """
    import pg_client
    import settings as _settings
    cap_pen = _settings.penalita_cap(team)  # 0 in offseason: tetto 165 per tutti
    if pg_client.pg_disponibile():
        return (
            pg_client.get_cap_totale(team["id"], stagione, cap_pen),
            pg_client.get_slot_totale(team["id"], stagione=stagione),
        )
    return team["cap_disponibile"], team["slot_disponibili"]


def cap_impegnato_display(team: dict, stagione: str) -> int:
    """Cap occupato da contratti (con DPE) + impatto tagli della stagione.
    Prima /me, /team_detail e /listteams lo ricavavano come 165 - cap disponibile:
    in regular season veniva gonfiato di 15M (e della penalità)."""
    import pg_client
    if pg_client.pg_disponibile():
        return pg_client.get_cap_contratti(team["id"], stagione) + pg_client.get_impatto_taglio(team["id"], stagione)
    import settings as _settings
    return _settings.cap_limite() - team.get("cap_disponibile", 0)


def etichetta_cap() -> str:
    """'(offseason, tetto 165M)' oppure '(regular season)' per le righe del cap disponibile."""
    import settings as _settings
    if load_globals().get("fase", "").startswith("offseason"):
        return f"(offseason, tetto {_settings.cap_limite()}M)"
    return "(regular season)"

