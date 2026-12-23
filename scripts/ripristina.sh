#!/usr/bin/env bash
# Ripristino completo del progettone da uno zip di backup (v8.12.0). Gemello: scripts/ripristina.ps1 (Windows).
#
#   bash scripts/ripristina.sh backup_progettone_AAAAMMGG_HHMM.zip              # tutto, coi bot veri
#   bash scripts/ripristina.sh backup_progettone_AAAAMMGG_HHMM.zip --minimo     # solo l'indispensabile
#   bash scripts/ripristina.sh backup_progettone_AAAAMMGG_HHMM.zip --emergenza  # senza passphrase: bot nuovi
#
# Da lanciare nella cartella del repo (git clone). Serve Docker; i secrets si decifrano con gpg se c'è, se no in un
# container. Ogni passo stampa la sezione di docs/RECOVERY.md da seguire a mano se lo script si ferma lì.
#
# Variabili per le prove (tests/docs/ripristino.py): DOCKER (comando docker), TG_API (indirizzo dell'API di
# Telegram), RIPRISTINO_ATTESA (secondi della prova dei token), RIPRISTINO_SI=1 (risponde sì alle conferme),
# RIPRISTINO_PASSPHRASE (la passphrase dei secrets, senza chiederla).
set -euo pipefail
cd "$(dirname "$0")/.."

DOCKER=${DOCKER:-docker}
TG_API=${TG_API:-https://api.telegram.org}
ATTESA=${RIPRISTINO_ATTESA:-25}
PGU=fantabasket

ZIP="" MINIMO=0 EMERGENZA=0
for a in "$@"; do
    case "$a" in
        --minimo) MINIMO=1 ;;
        --emergenza) EMERGENZA=1; MINIMO=1 ;;
        -h|--help) sed -n 2,12p "$0"; exit 0 ;;
        -*) echo "❌ Opzione sconosciuta: $a"; exit 1 ;;
        *) ZIP=$a ;;
    esac
done

passo() { echo; echo "━━ [$1/7] $2   (a mano: docs/RECOVERY.md, $3)"; }
errore() { echo "❌ $*"; exit 1; }
avviso() { echo "⚠️  $*"; }
dc() { $DOCKER compose "$@"; }
chiedi() {   # chiedi "domanda" → 0 se sì
    if [ "${RIPRISTINO_SI:-0}" = 1 ]; then echo "$1 [s/N] s"; return 0; fi
    local r; read -rp "$1 [s/N] " r; [[ "$r" =~ ^[sSyY] ]]
}
casuale() { od -An -N24 -tx1 /dev/urandom | tr -d ' \n'; }
scrivi_secret() { ( umask 077; printf '%s' "$2" > "secrets/$1" ); }

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
passo 1 "Controlli" "sezione 3"
[ -f docker-compose.yml ] && [ -d fantabasket-main ] || errore "Non sono nella cartella del repo (manca docker-compose.yml)"
[ -n "$ZIP" ] || errore "Manca lo zip: bash scripts/ripristina.sh backup_progettone_AAAAMMGG_HHMM.zip"
[ -f "$ZIP" ] || errore "Zip non trovato: $ZIP"
dc version >/dev/null 2>&1 || errore "Docker non risponde: avvia Docker (Docker Desktop su Windows e Mac) e riprova"
echo "✅ Repo, zip e Docker ok"

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
passo 2 "Backup" "3.1"
NOME=$(basename "$ZIP" .zip)
R=".ripristino/$NOME"
rm -rf "$R"; mkdir -p "$R"
if command -v unzip >/dev/null; then unzip -q "$ZIP" -d "$R"
elif command -v python3 >/dev/null; then python3 -m zipfile -e "$ZIP" "$R"
else errore "Per aprire lo zip serve unzip (sudo apt install unzip)"; fi
DUMP=$(ls "$R"/db/fantabasket*.sql 2>/dev/null | head -1 || true)
[ -n "$DUMP" ] || errore "Nello zip non c'è db/fantabasket.sql: è un backup del bot principale?"
[ -f "$R/MANIFEST.txt" ] && head -2 "$R/MANIFEST.txt" | sed 's/^/   /'
[ -f "$R/config/globals.json" ] || errore "Nello zip non c'è config/globals.json"
echo "✅ Backup aperto in $R (la config la rimetto dopo il controllo dei token)"

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
passo 3 "Secrets" "3.2 (senza passphrase: sezione 4)"
mkdir -p secrets/cifrati
TOKEN_VERI=(bot_token_main.txt bot_token_loucabot.txt bot_token_ipanchinari.txt bot_token_aste_beta.txt)
mancano_token() { local f; for f in "${TOKEN_VERI[@]}"; do [ -s "secrets/$f" ] || return 0; done; return 1; }

if [ "$EMERGENZA" = 1 ]; then
    echo "🆘 Emergenza: servono i token dei bot NUOVI (@BotFather → /newbot). Invio vuoto = bot che resta spento."
    for coppia in "bot_token_main.txt:bot principale (obbligatorio)" "bot_token_loucabot.txt:loucabot" \
                  "bot_token_ipanchinari.txt:IPanchinari" "bot_token_aste_beta.txt:bot aste (solo con aste aperte)"; do
        f=${coppia%%:*}; nome=${coppia#*:}
        while :; do
            read -rp "   Token $nome: " t
            t=$(printf '%s' "$t" | tr -d ' \r\n')
            if [ -z "$t" ]; then
                [ "$f" = bot_token_main.txt ] && { echo "   Il bot principale serve per forza"; continue; }
                break
            fi
            [[ "$t" =~ ^[0-9]{6,}:[A-Za-z0-9_-]{30,}$ ]] && { scrivi_secret "$f" "$t"; break; }
            echo "   Non sembra un token (numero:lettere). Riprova."
        done
    done
    read -rp "   Il tuo ID Telegram (per /backup; @userinfobot te lo dice): " NUOVO_DEV
    NUOVO_DEV=$(printf '%s' "$NUOVO_DEV" | tr -d ' \r\n')
elif mancano_token; then
    [ -f "$R/secrets.tar.gpg" ] || errore "Mancano i token in secrets/ e il backup non ha i secrets cifrati: usa --emergenza (bot nuovi)"
    echo "🔐 Decifro i secrets del backup: serve la passphrase (password manager del dev)"
    if [ -n "${RIPRISTINO_PASSPHRASE:-}" ] && command -v gpg >/dev/null; then     # senza domande (prove, script)
        gpg --batch --pinentry-mode loopback --passphrase-fd 3 -d "$R/secrets.tar.gpg" 3<<<"$RIPRISTINO_PASSPHRASE" \
            2>/dev/null | tar -xz -C secrets/ || errore "Secrets non decifrati (passphrase sbagliata?)"
    elif command -v gpg >/dev/null; then
        gpg --pinentry-mode loopback -d "$R/secrets.tar.gpg" | tar -xz -C secrets/ \
            || errore "Secrets non decifrati (passphrase sbagliata?). Senza passphrase: --emergenza"
    else
        $DOCKER run --rm -it -v "$PWD:/w" -w /w alpine sh -c \
            "apk add -q --no-cache gnupg >/dev/null && gpg --pinentry-mode loopback -d '$R/secrets.tar.gpg' | tar -xz -C secrets/" \
            || errore "Secrets non decifrati (passphrase sbagliata?). Senza passphrase: --emergenza"
    fi
    echo "✅ Secrets decifrati"
else
    echo "✅ I token ci sono già in secrets/: li tengo"
fi
# quelli che si possono inventare, se mancano
for f in pg_password.txt gas_router_token pg_password_klra.txt pg_password_giochi.txt; do
    [ -s "secrets/$f" ] || { scrivi_secret "$f" "$(casuale)"; echo "🔑 Creato secrets/$f"; }
done
GAS_SPENTO=0
for f in gas_token gas_roster_url gas_scelte_url; do
    [ -s "secrets/$f" ] || { scrivi_secret "$f" ""; GAS_SPENTO=1; }
done
[ -e secrets/bot_main.env ] || scrivi_secret bot_main.env ""
for f in bot_token_klra.txt bot_token_giochi.txt bot_token_loucabot.txt bot_token_ipanchinari.txt bot_token_aste_beta.txt; do
    [ -e "secrets/$f" ] || scrivi_secret "$f" ""
done
[ -s secrets/bot_token_main.txt ] || errore "Manca secrets/bot_token_main.txt"
[ "$GAS_SPENTO" = 1 ] && avviso "Senza URL e token di Apps Script i fogli Google non si aggiornano (i bot funzionano lo stesso)"

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
passo 4 "Nessun altro bot acceso con questi token" "sezione 4, «mai due istanze»"
# Un bot acceso altrove rifà getUpdates ogni pochi secondi: Telegram non ne permette due insieme, quindi entro
# l'attesa la nostra riceve 409 Conflict. Senza offset non si consuma nessun messaggio.
command -v curl >/dev/null || errore "Serve curl (sudo apt install curl)"
PROVE="$R/prove_token"; mkdir -p "$PROVE"
for f in "${TOKEN_VERI[@]}" bot_token_klra.txt bot_token_giochi.txt; do
    t=$(tr -d ' \r\n' < "secrets/$f")
    [ -n "$t" ] || continue
    ( curl -s -m $((ATTESA + 10)) -o "$PROVE/$f.json" -w '%{http_code}' \
          "$TG_API/bot$t/getUpdates?timeout=$ATTESA&limit=1" > "$PROVE/$f.code" 2>/dev/null || echo 000 > "$PROVE/$f.code" ) &
done
echo "⏳ Controllo i token su Telegram (${ATTESA}s)…"
wait
VIVI=() SENZA_RETE=0 NON_VALIDI=()
for c in "$PROVE"/*.code; do
    [ -e "$c" ] || continue
    f=$(basename "$c" .code); code=$(cat "$c")
    case "$code" in
        200) ;;
        409) VIVI+=("${f#bot_token_}") ;;
        401|404) NON_VALIDI+=("${f#bot_token_}") ;;
        *) SENZA_RETE=1 ;;
    esac
done
if [ ${#VIVI[@]} -gt 0 ]; then
    errore "Questi bot sono ACCESI da un'altra parte: ${VIVI[*]%.txt}. Spegni il server vecchio (docker compose down) o staccagli la rete, poi rilancia. Config, database e container non sono stati toccati."
fi
[ ${#NON_VALIDI[@]} -gt 0 ] && errore "Token rifiutati da Telegram: ${NON_VALIDI[*]%.txt} (revocati? copiati male?)"
if [ "$SENZA_RETE" = 1 ]; then
    avviso "Telegram non risponde: non posso controllare"
    chiedi "Il server vecchio è sicuramente spento (o senza rete)?" || errore "Fermato: niente è stato toccato"
else
    echo "✅ Nessun'altra copia dei bot è accesa"
fi
[ "$EMERGENZA" = 1 ] && avviso "Coi bot nuovi il controllo non vede il server vecchio: se si riaccende, i dati si dividono in due"

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
passo 5 "Config e database" "3.1, 3.3–3.4"
if [ -d config ] && [ -n "$(ls -A config 2>/dev/null)" ]; then
    PRIMA="config.prima_$(date +%Y%m%d_%H%M%S)"
    mv config "$PRIMA"
    echo "📁 La config di prima è in $PRIMA"
    [ -d "$PRIMA/foto" ] && mv "$PRIMA/foto" "$R/config/foto" 2>/dev/null || true   # le foto non sono nel backup
fi
cp -r "$R/config" config
mkdir -p config/foto config/giochi
if [ "$EMERGENZA" = 1 ]; then
    if [[ "${NUOVO_DEV:-}" =~ ^[0-9]+$ ]] && grep -q '"dev_id"' config/globals.json; then
        sed -i.bak -E "s/(\"dev_id\"[[:space:]]*:[[:space:]]*)[0-9]+/\1$NUOVO_DEV/" config/globals.json && rm -f config/globals.json.bak
        echo "🆔 dev_id = $NUOVO_DEV"
    else
        avviso "dev_id non cambiato: mettilo a mano in config/globals.json"
    fi
fi
echo "✅ Config ripristinata"
dc stop >/dev/null 2>&1 || true
dc up -d postgres
for i in $(seq 1 45); do
    dc exec -T postgres pg_isready -U $PGU >/dev/null 2>&1 && break
    [ "$i" = 45 ] && errore "PostgreSQL non parte: docker compose logs postgres"
    sleep 2
done
psql_su() { dc exec -T postgres psql -U "${2:-$PGU}" -d "$1" -v ON_ERROR_STOP=1 -q; }
copia_ed_esegui() {   # copia_ed_esegui FILE DATABASE [UTENTE] → errori in $R/errori_<nome>.txt
    local nome; nome=$(basename "$1")
    dc cp "$1" "postgres:/tmp/$nome" >/dev/null
    dc exec -T postgres psql -q -U "${3:-$PGU}" -d "$2" -f "/tmp/$nome" > /dev/null 2> "$R/errori_$nome.txt" || true
    dc exec -T postgres rm -f "/tmp/$nome" >/dev/null 2>&1 || true
    grep -E 'ERROR|FATAL' "$R/errori_$nome.txt" | grep -vE 'transaction_timeout|role "(lettore|nocodb)" does not exist' || true
}
esegui_setup() {   # esegui_setup fantabasket-klra/setup_db.sql secrets/pg_password_klra.txt
    local tmp="$R/setup_$(basename "$(dirname "$1")").sql"
    ( umask 077; { printf "\\set pw '%s'\n" "$(tr -d "\n\r'" < "$2")"; cat "$1"; } > "$tmp" )
    dc cp "$tmp" postgres:/tmp/setup.sql >/dev/null
    local ok=0
    dc exec -T postgres psql -U $PGU -d fantabasket -v ON_ERROR_STOP=1 -q -f /tmp/setup.sql >/dev/null || ok=1
    dc exec -T postgres rm -f /tmp/setup.sql >/dev/null 2>&1 || true
    rm -f "$tmp"
    return $ok
}
printf '%s\n' "SET client_min_messages = warning;" "DROP DATABASE IF EXISTS fantabasket WITH (FORCE);" "CREATE DATABASE fantabasket OWNER $PGU;" | psql_su postgres
echo "📥 Carico il database (qualche minuto)…"
ERR=$(copia_ed_esegui "$DUMP" fantabasket)
if [ -n "$ERR" ]; then
    echo "$ERR" | head -5 | sed 's/^/   /'
    avviso "$(echo "$ERR" | wc -l) errori nel caricamento (tutti in $R/errori_$(basename "$DUMP").txt)"
    chiedi "Vado avanti lo stesso?" || errore "Fermato dopo il caricamento del database"
fi
N=$(dc exec -T postgres psql -U $PGU -d fantabasket -Atc "SELECT count(*) FROM contratti WHERE attivo" 2>/dev/null | tr -d '\r' || true)
[ "${N:-0}" -gt 0 ] || errore "Database caricato ma senza contratti attivi: il dump è vuoto o rotto"
echo "✅ Database principale: $N contratti attivi"

KLRA=0; [ -s secrets/bot_token_klra.txt ] && [ "$MINIMO" = 0 ] && KLRA=1
if [ "$KLRA" = 1 ] || [ -f "$R/db/klra.sql" ]; then
    printf '%s\n' "SET client_min_messages = warning;" "DROP DATABASE IF EXISTS klra WITH (FORCE);" | psql_su postgres
    esegui_setup fantabasket-klra/setup_db.sql secrets/pg_password_klra.txt || errore "Utente di klra non creato"
    if [ -f "$R/db/klra.sql" ]; then
        ERR=$(copia_ed_esegui "$R/db/klra.sql" klra klra)
        [ -z "$ERR" ] || avviso "Errori nel database klra (non indispensabile): $R/errori_klra.sql.txt"
    fi
    echo "✅ klra: utente e database"
fi
esegui_setup fantabasket-giochi/setup_db.sql secrets/pg_password_giochi.txt || errore "Utente di QF Games non creato"
echo "✅ QF Games: utente"

ASTE_VECCHIE=0
if ! grep -q 'CREATE TABLE public.aste ' "$DUMP" && [ -f "$R/db/aste.db" ]; then
    # backup di prima della v8.7.0: il file nel volume, il bot aste lo importa da solo al primo avvio
    ASTE_VECCHIE=1
    dc create --build bot-aste-beta >/dev/null
    dc run --rm --no-deps --entrypoint sh bot-aste-beta -c "rm -f /data/aste.db /data/aste.db-wal /data/aste.db-shm"
    dc cp "$R/db/aste.db" bot-aste-beta:/data/aste.db
    echo "✅ Aste: backup vecchio, le importa il bot aste all'avvio"
else
    echo "✅ Aste: già nel database"
fi

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
passo 6 "Avvio" "3.5 / 6"
SERVIZI=(postgres gas-router bot-main)
[ -s secrets/bot_token_loucabot.txt ] && SERVIZI+=(loucabot)
[ -s secrets/bot_token_ipanchinari.txt ] && SERVIZI+=(ipanchinari)
if [ -s secrets/bot_token_aste_beta.txt ]; then
    APERTE=$(dc exec -T postgres psql -U $PGU -d fantabasket -Atc \
        "SELECT count(*) FROM aste WHERE stato IN ('APERTA','CHIUSA','PAREGGIO')" 2>/dev/null | tr -d '\r' || echo 0)
    if [ "$MINIMO" = 0 ] || [ "$ASTE_VECCHIE" = 1 ] || [ "${APERTE:-0}" -gt 0 ]; then SERVIZI+=(bot-aste-beta); fi
fi
if [ "$MINIMO" = 0 ]; then
    [ -s secrets/bot_token_giochi.txt ] && SERVIZI+=(giochi)
    [ "$KLRA" = 1 ] && SERVIZI+=(klra)
fi
echo "🚀 Avvio: ${SERVIZI[*]}"
dc up -d --build "${SERVIZI[@]}"

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
passo 7 "Verifica" "3.5"
for i in $(seq 1 30); do
    SU=$(dc ps --status running --services 2>/dev/null | tr -d '\r')
    MANCA=()
    for s in "${SERVIZI[@]}"; do grep -qx "$s" <<<"$SU" || MANCA+=("$s"); done
    [ ${#MANCA[@]} -eq 0 ] && break
    sleep 4
done
if [ ${#MANCA[@]} -gt 0 ]; then
    avviso "Non partiti: ${MANCA[*]} → docker compose logs ${MANCA[*]}"
else
    echo "✅ Tutti accesi: ${SERVIZI[*]}"
fi
echo
echo "Ultime prove, su Telegram:"
echo "  • canale log: il messaggio di avvio di ogni bot"
echo "  • bot principale: /menu, poi /dev_salute"
grep -qx loucabot <<<"$(printf '%s\n' "${SERVIZI[@]}")" && echo "  • loucabot: /classifica; le notti saltate si calcolano alla prima convalida"
grep -qx ipanchinari <<<"$(printf '%s\n' "${SERVIZI[@]}")" && echo "  • IPanchinari: la formazione della prossima giornata si apre"
grep -qx bot-aste-beta <<<"$(printf '%s\n' "${SERVIZI[@]}")" && echo "  • bot aste: /offri mostra le aste aperte (le scadute si chiudono da sole)"
if [ "$EMERGENZA" = 1 ]; then
    echo
    echo "🆘 Da fare a mano coi bot nuovi:"
    echo "  • ogni bot amministratore del canale principale, del gruppo admin e del canale log (IPanchinari anche del canale Panchinari, il bot aste del canale aste)"
    echo "  • canali o gruppi ricreati? Cambia gli ID in config/globals.json e: docker compose restart"
    echo "  • avvisa i GM del cambio di bot"
    echo "  • quando torna il dev: /backup e giragli lo zip"
fi
[ "$MINIMO" = 1 ] && echo && echo "Gli altri bot quando c'è tempo: docker compose up -d --build loucabot ipanchinari giochi klra bot-aste-beta (il ripristino non va rifatto; dashboard, mini app e quasifanta solo con Luca)"
rm -rf "$PROVE"
echo
echo "Fatto. I file del backup restano in $R (cancellali quando hai finito)."
