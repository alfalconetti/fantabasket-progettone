"""
Comandi Telegram (menu "/" del client) filtrati per fase.

Le voci GM legate a una fase compaiono solo quando la fase le permette, con le
stesse costanti usate dai comandi e dal /menu: così il menu dei comandi di
Telegram non mostra azioni che il bot rifiuterebbe. Si registrano all'avvio e a
ogni cambio di fase (admin_panel._esegui_cambio_fase).
"""
import logging

from telegram import (BotCommand, BotCommandScopeAllPrivateChats, BotCommandScopeAllGroupChats, BotCommandScopeAllChatAdministrators,
                      BotCommandScopeChat, BotCommandScopeDefault)

import settings
from settings import FASI_TRADE_APERTE
from shared.errori import ingoiato  # v9.4.17: gli except che lasciano andare, con una riga nel log

logger = logging.getLogger(__name__)


def _fasi_comando() -> dict:
    """comando → fasi in cui è disponibile (i comandi non elencati sono sempre visibili)."""
    from handlers.dpe import FASI_DPE
    return {
        "build_trade":         FASI_TRADE_APERTE,
        "import_trade":        FASI_TRADE_APERTE,
        "taglia":              FASI_TRADE_APERTE,
        "attiva_diritti":      FASI_TRADE_APERTE,
        "dpe":                 set(FASI_DPE),
        "dichiarazione_ruoli": {"offseason-ruoli"},
        "cambio_ruolo":        settings.FASI_RUOLI_RS,
        "firma_10day":         {"regular-season-fa"},
        "firma_10day_admin":   {"regular-season-fa"},
        "rinnovo":             {"offseason-rinnovi"},
        "rinnovo_rookie":      {"offseason-rinnovi"},
        "dichiara_rfa":        {"offseason-rinnovi", "offseason-draft"},
        # v7.27.0: il draft
        "scelgo":              {"offseason-draft"},
        **{c: {"offseason-draft"} for c in ("lottery_quando", "lottery_stato", "draft_ordine", "draft_avvia", "draft_pausa", "draft_riprendi", "draft_scegli",
                                            "draft_nome", "draft_da", "draft_correggi", "draft_controllo")},
    }


ORDINE_GM = [
    "menu", "guida",
    "roster", "assets", "my_team", "penalita", "registro",                                  # la tua squadra
    "build_trade", "bozze_trade", "my_trades", "edit_trade", "import_trade", "annulla_trade", "trova_trade",
    "taglia", "firma_10day", "dpe", "decadimento", "attiva_diritti",                         # trade e mercato
    "dichiarazione_ruoli", "cambio_ruolo", "rinnovo", "rinnovo_rookie", "dichiara_rfa", "scelgo",       # ruoli, rinnovi, draft (per fase)
    "player", "prestazione", "giocatori", "giocatori_build", "status", "status_player", "top_quintetto", "rendimento", "rendimento_carriera", "confronto", "confronto_carriera",
    "carriera", "calendario", "quasi_cup", "genealogia_gm",                                   # giocatori, lega
    "pick", "pick_lega", "draft", "prospetto_rinnovi", "team_diff", "pdf_roster", "pdf_assets",                    # lega
    "watch", "unwatch", "watchlist", "watch_soglia",                                          # watchlist
    "palette", "annulla",
]


# v7.21.0 (Luca, 21/11): le viste che fa anche loucabot (fantabasket-loucabot/vista.py, stesso codice): qui solo in
# privato, nei gruppi (gruppo admin compreso) risponde loucabot. È il codice legacy: le viste nuove (draft, rinnovi…)
# si scrivono in shared/, non qui
VISTE = {"roster", "assets", "pdf_roster", "pdf_assets", "pick", "pick_lega", "carriera", "team_diff", "trova_trade",
         "penalita", "draft"}


def liste_comandi(fase: str) -> dict:
    """Le liste per scope, già filtrate sulla fase."""
    # v7.21.0 (Luca, 21/11): nei gruppi le viste (roster, assets, pick…) le dà loucabot: qui niente menu dei gruppi
    cmd_group = []
    cmd_viste = [
        BotCommand("roster",  "Roster squadra [team_id] [DD-MM-YY]"),
        BotCommand("assets",  "Asset completi squadra [team_id] [DD-MM-YY]"),
        BotCommand("team_diff", "Variazioni roster [team_id] [da] [a]"),
        BotCommand("carriera", "Carriera di un giocatore: fantabasket e NBA [nome]"),
        BotCommand("genealogia_gm", "I GM di ogni franchigia, dal primo a oggi [squadra]"),
        BotCommand("trova_trade", "Una trade ufficiale: per numero o per giocatore"),
        BotCommand("pick", "Le pick in mano a una squadra [SQUADRA] [ANNO] [1|2]; con giro e anno la storia (aiuto)"),
        BotCommand("pick_lega", "Tutte le pick della lega in un'immagine [ANNO] [1|2]: con l'anno tutto un draft"),
        BotCommand("pdf_roster", "I roster di tutte le squadre in un PDF [DATA]"),
        BotCommand("pdf_assets", "Gli asset di tutte le squadre in un PDF [DATA]"),
        BotCommand("draft", "Il tabellone del draft: il primo giro, con 2 il secondo [ANNO] [1|2]"),
        BotCommand("prospetto_rinnovi", "I rinnovi della prossima offseason, stimati [SQUADRA]"),
    ]
    # v7.3.0: in comune con loucabot, solo in privato (nei gruppi sono di loucabot: lì non si suggeriscono)
    cmd_lega = [
        BotCommand("player",     "Un giocatore: NBA, fantabasket, contratto, statistiche [nome]"),
        BotCommand("prestazione", "La notte di un giocatore: tabellino e fantapunti [nome] [data]"),
        BotCommand("status",     "Injury status dei giocatori di una squadra [SQUADRA]"),
        BotCommand("status_player", "Injury status di un giocatore, ultimi 7 giorni [GIOCATORE]"),
        BotCommand("top_quintetto", "I 5 migliori di una squadra per fantamedia, uno per ruolo [SQUADRA]"),
        BotCommand("calendario", "La giornata tua o di una squadra [N] [SQUADRA]"),
        BotCommand("rendimento", "La stagione di un giocatore partita per partita [nome]"),
        BotCommand("rendimento_carriera", "La fantamedia stagione per stagione, anche dei giocatori storici [nome]"),
        BotCommand("confronto", "Due giocatori a confronto nella stagione: A vs B"),
        BotCommand("confronto_carriera", "Due carriere a confronto, anche storiche: A vs B"),
        BotCommand("giocatori",  "Cerca tra i giocatori: ruolo, squadra, FA, top per media… [filtri] (aiuto)"),
        BotCommand("giocatori_build", "La ricerca di /giocatori costruita coi bottoni, passo passo"),
        BotCommand("quasi_cup",  "La Quasi NBA Cup: qualificazione e tabellone (immagine)"),
        BotCommand("watch",      "Segui un giocatore: avvisi e report della notte (watchlist)"),
        BotCommand("unwatch",    "Smetti di seguire un giocatore"),
        BotCommand("watchlist",  "I giocatori che segui [filtri di /giocatori]"),
        BotCommand("watch_soglia", "La soglia della grande prestazione: +20, 45, default"),
    ]
    cmd_base = cmd_viste + cmd_lega + [
        BotCommand("menu",           "Menu principale"),
        BotCommand("penalita",       "Penalità della tua squadra, o di SQUADRA"),
        BotCommand("registro",       "Registro delle azioni sulla tua squadra (.md)"),
    ]
    cmd_gm = cmd_base + [
        BotCommand("build_trade",    "Costruisci una trade"),
        BotCommand("import_trade",   "Importa trade da testo"),
        BotCommand("bozze_trade",    "Le tue bozze di trade"),
        BotCommand("my_trades",      "Tutte le tue trade e che fine hanno fatto"),
        BotCommand("edit_trade",     "Modifica una bozza [numero]"),
        BotCommand("taglia",         "Taglia un giocatore"),
        BotCommand("dpe",            "Richiedi Disabled Player Exception"),
        BotCommand("attiva_diritti", "Attiva diritti 2nd pick"),
        BotCommand("dichiarazione_ruoli", "Dichiara i ruoli (fase dichiarazione ruoli)"),
        BotCommand("cambio_ruolo", "Cambio ruolo (regular season e playoff)"),
        BotCommand("firma_10day",  "Chiedi un 10-day contract [nome]"),
        BotCommand("rinnovo",        "Rinnovi da ¼ e da ½ (fase rinnovi)"),
        BotCommand("rinnovo_rookie", "Rinnova i rookie a fine II anno (fase rinnovi)"),
        BotCommand("dichiara_rfa",   "Dichiara o cambia il tuo RFA (fino alle aste RFA)"),
        BotCommand("scelgo",         "Draft: il giocatore che scegli, quando tocca a te [nome]"),
        BotCommand("decadimento",    "Segnala contratto decaduto (ritiro, altra lega)"),
        BotCommand("my_team",        "Info e impostazioni del tuo team"),
        BotCommand("palette",        "Personalizza colori roster/assets"),
        BotCommand("annulla_trade",  "Annulla la trade in corso"),
        BotCommand("annulla",        "Esci da qualsiasi conversazione bloccata"),
        BotCommand("guida",          "Guida completa per i GM"),
    ]
    cmd_admin = cmd_gm + [
        BotCommand("admin_menu",          "Pannello admin"),
        BotCommand("penalita_admin",      "Penalità: assegna e revoca [SQUADRA]"),
        BotCommand("list",                "Squadre: nome, id e GM"),
        BotCommand("edit_team",           "Nome squadra e nome GM di una squadra [SQUADRA]"),
        BotCommand("set_fase",            "Cambia fase della stagione"),
        BotCommand("annulla_trade_admin", "Annulla una trade approvata"),
        BotCommand("registra_firma",      "Registra firma manuale [team] [giocatore] [importo] [anni]"),
        BotCommand("correggi_firma",      "Correggi una firma registrata: ID IMPORTO ANNI"),
        BotCommand("firma_10day_admin",   "Firma un 10-day per una squadra [nome]"),
        BotCommand("ritiro_fa",           "Free agent ritirato: toglie le spalmature dei tagli passati"),
        BotCommand("report_spalmature",   "Free agent con spalmature attive (possibili ritirati)"),
        BotCommand("set_cap_penalizzato", "Penalità cap di una squadra [team_id] [valore]"),
        BotCommand("gruppo_audit",   "Imposta il gruppo di audit (scritto lì) [LINK]; in privato com'è"),
        BotCommand("riassegna",           "Riassegna una squadra a un nuovo GM [team_id] [user_id] [nome]"),
        BotCommand("annulla_admin",       "Esci da operazione admin bloccata"),
        BotCommand("guida_admin",         "Guida completa per gli admin"),
        BotCommand("settings",            "Impostazioni e numeri del regolamento"),
        BotCommand("report_ruoli",        "Report dei ruoli di tutte le squadre (.md)"),
        BotCommand("report_dati",         "Controllo dei dati: cosa può rompere calcolo e controlli (.md)"),
        BotCommand("import_posizioni_eleggibili", "Importa posizioni eleggibili Yahoo (CSV)"),
        BotCommand("set_posizioni_eleggibili",    "Correggi posizioni di un giocatore [nome] [PG,SG]"),
        BotCommand("posizioni_mancanti",          "Giocatori sotto contratto senza posizioni eleggibili"),
        BotCommand("deadline_ruoli",              "Deadline dichiarazione ruoli [AAAA-MM-GG] [HH:MM]"),
        BotCommand("trade_deadline",              "Trade deadline della stagione [AAAA-MM-GG]"),
        BotCommand("deadline_nba",                "Trade deadline NBA reale, per la Cam Thomas [GG/MM/AAAA]"),
        BotCommand("data_erminio",                "Data aggiunta posizione su Yahoo [nome] [AAAA-MM-GG]"),
        BotCommand("set_nascita",                 "Data di nascita [nome] [GG-MM-AAAA], anche più righe"),
        BotCommand("nascite_mancanti",            "Giocatori sotto contratto senza data di nascita"),
        BotCommand("lottery_quando", "Lottery: fissa l'estrazione [GG/MM] [HH:MM]"),
        BotCommand("lottery_stato",  "Lottery: a che punto è l'estrazione"),
        BotCommand("draft_ordine",   "Draft: correggi l'ordine di un giro, 24 righe [GIRO]"),
        BotCommand("draft_avvia",    "Draft: fallo partire"),
        BotCommand("draft_scegli",   "Draft: scegli per la squadra che tocca [nome]"),
        BotCommand("draft_nome",     "Draft: correggi il nome proposto [nome]"),
        BotCommand("draft_da",       "Draft: da dove viene, e la scelta è fatta [college]"),
        BotCommand("draft_correggi", "Draft: correggi una scelta fatta [numero] [nome]"),
        BotCommand("draft_pausa",    "Draft: in pausa"),
        BotCommand("draft_riprendi", "Draft: riprende"),
        BotCommand("draft_controllo", "Draft: chi sforerebbe cap o slot con le sue 1st"),
    ]
    cmd_dev = cmd_admin + [
        BotCommand("dev",          "Lista comandi dev"),
        BotCommand("guida_dev",    "Guida tecnica del bot"),
        BotCommand("dev_version",  "Versione bot"),
        BotCommand("dev_log",      "Ultime N righe log [N]"),
        BotCommand("dev_trade",    "Ultime N trade approvate [N]"),
        BotCommand("dev_pg",       "Stato connessione PostgreSQL"),
        BotCommand("dev_roster",   "Dump roster raw [team_id]"),
        BotCommand("dev_ospiti",   "Ospiti di QF Games e loucabot"),
        BotCommand("dev_genealogia_importa", "Carica la genealogia dei GM (SQUADRA: GM1 → GM2)"),
        BotCommand("dev_ospite_aggiungi", "Aggiungi ospite: ID Nome [giochi] [loucabot]"),
        BotCommand("dev_ospite_togli", "Togli ospite: ID"),
        BotCommand("dev_admin",    "Admin della lega"),
        BotCommand("dev_admin_aggiungi", "Nuovo admin: id, squadra o GM"),
        BotCommand("dev_admin_togli", "Togli admin: id, squadra o GM"),
        BotCommand("dev_player",   "Anagrafica giocatore [nome]"),
        BotCommand("dev_coerenza", "Controllo contratti/registro"),
        BotCommand("dev_salute", "Salute del database: tutti i controlli [ripristino]"),
        BotCommand("dev_stagione", "Anteprima cambio di stagione [rifai]"),
        BotCommand("nuovo_giocatore", "Crea giocatore [nome] | [nome_bref] [data]"),
        BotCommand("job_status",   "Job attivi nella JobQueue"),
        BotCommand("broadcast",    "Messaggio a tutti i GM (o «squadre: A, B» nella prima riga)"),
        BotCommand("sync_sheets",  "Sync manuale roster su Google Sheets"),
        BotCommand("backup",       "Backup manuale al canale log"),
        BotCommand("reboot",       "Riavvia il bot"),
    ]


    # v7.19.0 (Luca, 21/11): un ordine sensato invece di quello in cui sono stati aggiunti
    # v7.20.0 (Luca, 21/11): per gli admin i comandi GM prima e poi quelli admin, come negli altri bot
    from shared.ordine_comandi import ordina
    gm_ord = ordina(cmd_gm, ORDINE_GM)
    cmd_admin = gm_ord + [b for b in cmd_admin if b.command not in {x.command for x in cmd_gm}]
    cmd_dev = cmd_admin + [b for b in cmd_dev if b.command not in {x.command for x in cmd_admin}]
    cmd_base, cmd_gm = ordina(cmd_base, ORDINE_GM), gm_ord
    fasi = _fasi_comando()
    def _filtra(cmds):
        return [c for c in cmds if c.command not in fasi or fase in fasi[c.command]]
    return {"group": cmd_group, "base": cmd_base, "gm": _filtra(cmd_gm),
            "admin": _filtra(cmd_admin), "dev": _filtra(cmd_dev)}


def comandi_pubblici() -> set[str]:
    """I comandi che passano nei gruppi diversi dal gruppo admin (shared/solo_gruppo_admin, Luca 31/10): quelli dei
    menu dei gruppi e dei GM in qualsiasi fase, più gli alias e i passi delle conversazioni dei GM."""
    fasi = set().union(*_fasi_comando().values()) | {""}
    out = set()
    for f in fasi:
        c = liste_comandi(f)
        out |= {x.command for k in ("group", "base", "gm") for x in c[k]}
    return out | {"mie_trade", "salta"}


# comandi che funzionano solo in privato (@solo_privato): fuori dal menu del gruppo admin (Luca, 30/10).
# Li trova bot.post_init dagli handler registrati (trova_solo_privato), così non vanno fuori sincrono.
SOLO_PRIVATO: set[str] = set()


def trova_solo_privato(app) -> set[str]:
    from telegram.ext import CommandHandler, ConversationHandler
    out = set()

    def guarda(h):
        if isinstance(h, ConversationHandler):
            for x in list(h.entry_points) + [y for v in h.states.values() for y in v] + list(h.fallbacks):
                guarda(x)
        elif isinstance(h, CommandHandler) and getattr(h.callback, "_solo_privato", False):
            out.update(h.commands)
    for lista in app.handlers.values():
        for h in lista:
            guarda(h)
    return out


async def registra_comandi(bot) -> None:
    g              = settings.load_globals()
    admin_ids      = g.get("admin_ids", [])
    dev_id         = g.get("dev_id")
    admin_group_id = g.get("admin_group_id")
    c = liste_comandi(settings.fase())
    try:
        # anche per chi è amministratore di un gruppo Telegram: stessi comandi degli altri (Luca, 30/10: diventato
        # admin del gruppo della lega non vedeva più /roster e gli altri); il gruppo admin ha il suo menu qui sotto.
        # v7.22.4: senza menu dei gruppi (dalla v7.21.0 nei gruppi le viste sono di loucabot) Telegram ricade sul menu
        # Default: quindi via anche quello (in privato vale AllPrivateChats, qui sotto), se no nei gruppi si vedevano
        # tutti i comandi del bot principale (Luca, 22/11)
        if c["group"]:
            for scope in (BotCommandScopeAllGroupChats(), BotCommandScopeAllChatAdministrators()):
                await bot.set_my_commands(c["group"], scope=scope)
            await bot.set_my_commands(c["base"], scope=BotCommandScopeDefault())
        else:
            for scope in (BotCommandScopeAllGroupChats(), BotCommandScopeAllChatAdministrators(), BotCommandScopeDefault()):
                await bot.delete_my_commands(scope=scope)
        await bot.set_my_commands(c["gm"],    scope=BotCommandScopeAllPrivateChats())
        if admin_group_id:
            await bot.set_my_commands([x for x in c["admin"] if x.command not in SOLO_PRIVATO | VISTE],
                                      scope=BotCommandScopeChat(chat_id=admin_group_id))
        for aid in admin_ids:
            if dev_id and int(aid) == int(dev_id):
                continue
            try:
                await bot.set_my_commands(c["admin"], scope=BotCommandScopeChat(chat_id=aid))
            except Exception:
                ingoiato()
        if dev_id:
            try:
                await bot.set_my_commands(c["dev"], scope=BotCommandScopeChat(chat_id=dev_id))
            except Exception:
                ingoiato()
        logger.info("Comandi registrati per la fase %s.", settings.fase())
    except Exception as e:
        logger.warning("Registrazione comandi fallita: %s", e)
