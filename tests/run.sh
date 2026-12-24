#!/usr/bin/env bash
# Prove dei bot su un PostgreSQL 16 locale e configurazione finta (tests/config).
# Uso: tests/run.sh            → tutte le prove
#      tests/run.sh trade_3_squadre cap_asta_chiusa   → solo quelle
# Prerequisiti e dettagli: tests/README.md
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PGURL=${PGURL:-postgresql://fb:fb@localhost/fbt}
# niente prove sul server: le prove fanno TRUNCATE (stessi controlli di tests/guardia.py)
DATABASE_URL=$PGURL PG_URL=$PGURL python3 "$ROOT/tests/guardia.py" || exit 1
MAIN=(file_json errori trade_3_squadre salute sentinella scadenze_settimana annulla_azioni carriera registro_azioni ruoli_trade date_comandi backup_foto menu_palette admin_poteri regole_config impostazioni report_ruoli report_dati bref_abbina penalita dieci_giorni revisione_regolamento dpe_trade_tagli team_diff report_spalmature penalita_cap cap_funzioni sync_fogli registro_unico taglio_admin stagione stagione_ui cap_condiviso regolamento_numeri riassegna erminio_avviso pick protezioni draft lottery cam_thomas rinnovi prospetto_rinnovi transizioni transizioni_contratti event_sourcing annulla_altre trade_chiuse aste_pg_main ospiti amministratori annuncio_rilascio genealogia)
ASTE_PG=(migrazione_pg pg_rfa_30giorni_dpe lista_fa_stagione registro_aste firma_per_conto rfa_lascio_andare menu_e_listteams autoslot giocatore_id rfa_dichiarati tempo_scaduto annulla_firma_asta)
ASTE_ISOLATO=(apri_asta_admin apertura_gm cap_asta_chiusa rfa_proprietario team_ricerca regolamento_numeri_aste)
LOUCA=(louca_calendario louca_vista louca_calcolo louca_calcolo_regole louca_foglio louca_risultati louca_classifica louca_status louca_status_player louca_rendimento louca_media_bref louca_cup louca_playoff_cal louca_playoff louca_rendimento_team louca_giocate louca_avvio louca_situazione louca_sorteggio louca_prestazione louca_prova_playoff louca_archivio_calcolo louca_scenari louca_verifica_scenari louca_top_quintetto louca_fortuna_calendario louca_top_quintetto_cmd louca_modello_xfp louca_sinergie louca_correzione_assenze louca_spareggi louca_quote_giocatori louca_quote_recenti louca_quote louca_controlli_mensili)
IPA=(ipa_panchine ipa_controllo_quintetto ipa_errori ipa_injury ipa_playoff)
KLRA=(klra_motore)
CONDIVISI=(lega_comandi lega_giocatori bref_vigilia watchlist quasi_cup quale_pagine)     # codice di loucabot (shared/) nel bot principale: dopo le prove di loucabot, che creano le tabelle
GIOCHI=(giochi_hol giochi_sfide giochi_player giochi_utente_pg giochi_schedine giochi_toto giochi_salute giochi_admin giochi_rete)                                                  # QF Games (v8.0.0): dopo loucabot e il principale (le loro tabelle)
DASHBOARD=(dashboard_cattura dashboard_app dashboard_azioni miniapp quasifanta firma_miniapp pool_pg dashboard_tutti)                                                                 # v9.0.0: la dashboard di Luca (coda e cattura)
DOCS=(ripristino migrazioni_vuoto esempi_squadre controllo_bot ordine_comandi guide_e_menu letture_transazioni nomi_importati router_health gas_node solo_gruppo_admin solo_lega nomi_non_definiti)
scelti=("$@"); [ ${#scelti[@]} -eq 0 ] && scelti=("${MAIN[@]}" "${ASTE_PG[@]}" "${ASTE_ISOLATO[@]}" "${LOUCA[@]}" "${IPA[@]}" "${KLRA[@]}" "${CONDIVISI[@]}" "${GIOCHI[@]}" "${DASHBOARD[@]}" "${DOCS[@]}")
in_lista() { local x=$1; shift; for y in "$@"; do [ "$x" = "$y" ] && return 0; done; return 1; }
falliti=0
for t in "${scelti[@]}"; do
  W=$(mktemp -d); cp "$ROOT"/tests/config/* "$W"/      # config pulita per ogni prova (alcune cambiano la fase)
  export SETTINGS_PATH=$W/settings.json GLOBALS_PATH=$W/globals.json TEAMS_PATH=$W/teams.json \
         FA_CSV_PATH=$W/fa_players.csv DB_PATH=$W/aste.db DATABASE_URL=$PGURL PG_PASSWORD_FILE=/nonesiste
  if in_lista "$t" "${MAIN[@]}"; then dir=fantabasket-main; file=tests/main/$t.py; export PG_URL=$PGURL
  elif in_lista "$t" "${ASTE_PG[@]}"; then dir=fantabasket-aste-beta; file=tests/aste/$t.py; export PG_URL=$PGURL
  elif in_lista "$t" "${ASTE_ISOLATO[@]}"; then dir=fantabasket-aste-beta; file=tests/aste/$t.py; export PG_URL=
  elif in_lista "$t" "${LOUCA[@]}"; then dir=fantabasket-loucabot; file=tests/louca/$t.py; export PG_URL=$PGURL
  elif in_lista "$t" "${IPA[@]}"; then dir=fantabasket-ipanchinari; file=tests/ipa/$t.py; export PG_URL=$PGURL
  elif in_lista "$t" "${KLRA[@]}"; then dir=fantabasket-klra; file=tests/klra/$t.py; export PG_URL=$PGURL
  elif in_lista "$t" "${CONDIVISI[@]}"; then dir=fantabasket-main; file=tests/main/$t.py; export PG_URL=$PGURL
  elif in_lista "$t" "${GIOCHI[@]}"; then dir=fantabasket-giochi; file=tests/giochi/$t.py; export PG_URL=$PGURL
    export GIOCHI_CONFIG_PATH="$(mktemp -d)/giochi/giochi.json"           # v8.3.0: le impostazioni, mai in config/
  elif in_lista "$t" "${DASHBOARD[@]}"; then dir=fantabasket-main; file=tests/dashboard/$t.py; export PG_URL=$PGURL
  elif in_lista "$t" "${DOCS[@]}"; then dir=.; file=tests/docs/$t.py
  else echo "?? prova sconosciuta: $t"; continue; fi
  echo "═══ $t"
  # v8.7.0: le aste stanno in Postgres (prima un file nuovo per ogni prova, $W/aste.db): ogni prova parte senza
  PGURL=$PGURL python3 -c "import os, psycopg2; c = psycopg2.connect(os.environ['PGURL']); c.autocommit = True; c.cursor().execute('DROP TABLE IF EXISTS aste_watch, aste_contratti, aste_offerte, aste CASCADE')"
  out=$(cd "$ROOT/$dir" && PYTHONPATH=.:.. python3 "$ROOT/$file" 2>&1 | grep -v "^INFO\|WARNING")
  echo "$out"
  if echo "$out" | grep -q "FAIL\|Traceback\|AssertionError"; then falliti=$((falliti+1)); fi
  rm -rf "$W"
done
echo; [ $falliti -eq 0 ] && echo "Tutte le prove passate." || { echo "$falliti prove con errori."; exit 1; }
