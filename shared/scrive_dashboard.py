"""
Cosa cambia qualcosa, bot per bot (v9.4.0, Luca 23/12: le azioni dalla dashboard e dalla mini app sul canale log,
«solo quelle che cambiano qualcosa», «specificatamente in ogni bot»).

Il ponte (shared/ponte_dashboard.py) scrive la riga sul canale log del bot quando una richiesta della dashboard o della
mini app lascia una riga nel registro delle azioni a nome di chi agisce, oppure è un comando o un bottone di questo
elenco: quelli che scrivono senza passare dal registro. Una prova (tests/dashboard/dashboard_tutti.py) esegue tutti i
comandi sul database delle prove e fallisce se uno scrive (fuori dalle tabelle di servizio qui sotto) senza registro
e senza essere qui: un comando nuovo che scrive non può restare senza riga sul canale.
"""

# tabelle di servizio: cache, stato delle conversazioni, messaggi da aggiornare, contatori. Scriverci non è «cambiare
# qualcosa» per la lega
SERVIZIO = {
}

SCRIVE = {
    "main": {"comandi": set(), "bottoni": ()},
    "louca": {"comandi": {"calendario_check"}, "bottoni": ()},      # scadenze della lega rilette dal calendario
    "aste": {"comandi": set(), "bottoni": ()},
    "ipa": {"comandi": set(), "bottoni": ("q:ok:", "ck:")},          # quintetto confermato, squadra controllata
    "giochi": {"comandi": set(), "bottoni": ()},
    "klra": {"comandi": set(), "bottoni": ()},
}
