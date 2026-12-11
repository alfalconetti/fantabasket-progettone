<#
Ripristino completo del progettone da uno zip di backup (v8.12.0), per Windows. Gemello di scripts/ripristina.sh:
stessi passi, stesse opzioni, stessi messaggi. Funziona con Windows PowerShell 5.1 (quello di serie) e PowerShell 7.

  scripts\ripristina.cmd backup_progettone_AAAAMMGG_HHMM.zip              tutto, coi bot veri
  scripts\ripristina.cmd backup_progettone_AAAAMMGG_HHMM.zip --minimo     solo l'indispensabile
  scripts\ripristina.cmd backup_progettone_AAAAMMGG_HHMM.zip --emergenza  senza passphrase: bot nuovi

Da lanciare nella cartella del repo. Serve solo Docker Desktop: i secrets si decifrano dentro un container (niente
Gpg4win). Ogni passo stampa la sezione di docs/RECOVERY.md da seguire a mano se lo script si ferma lì.
Variabili come nel gemello: DOCKER, TG_API, RIPRISTINO_ATTESA, RIPRISTINO_SI, RIPRISTINO_PASSPHRASE.
#>
$ErrorActionPreference = 'Continue'      # i comandi esterni si controllano con $LASTEXITCODE (in 5.1 'Stop' li rompe)
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
Set-Location (Split-Path -Parent $PSScriptRoot)

$DOCKER = if ($env:DOCKER) { $env:DOCKER } else { 'docker' }
$TG_API = if ($env:TG_API) { $env:TG_API } else { 'https://api.telegram.org' }
$ATTESA = if ($env:RIPRISTINO_ATTESA) { [int]$env:RIPRISTINO_ATTESA } else { 25 }
$PGU = 'fantabasket'
$UTF8 = New-Object Text.UTF8Encoding($false)          # senza BOM: i secrets devono restare puliti

$Zip = $null; $Minimo = $false; $Emergenza = $false
foreach ($a in $args) {
    switch -Regex ($a) {
        '^-{1,2}minimo$'    { $Minimo = $true; continue }
        '^-{1,2}emergenza$' { $Emergenza = $true; $Minimo = $true; continue }
        '^-'                { Write-Host "❌ Opzione sconosciuta: $a"; exit 1 }
        default             { $Zip = $a }
    }
}

function Passo($n, $titolo, $sezione) { Write-Host ""; Write-Host "━━ [$n/7] $titolo   (a mano: docs/RECOVERY.md, $sezione)" }
function Errore($m) { Write-Host "❌ $m"; exit 1 }
function Avviso($m) { Write-Host "⚠️  $m" }
function Dc { & $DOCKER compose @args }
function Chiedi($domanda) {
    if ($env:RIPRISTINO_SI -eq '1') { Write-Host "$domanda [s/N] s"; return $true }
    $r = Read-Host "$domanda [s/N]"
    return ($r -match '^[sSyY]')
}
function Casuale {
    $b = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return (($b | ForEach-Object { $_.ToString('x2') }) -join '')
}
function ScriviSecret($nome, $valore) { [IO.File]::WriteAllText((Join-Path $PWD "secrets\$nome"), $valore, $UTF8) }
function LeggiSecret($nome) {
    $p = Join-Path $PWD "secrets\$nome"
    if (Test-Path $p) { return ([IO.File]::ReadAllText($p)).Trim() } else { return '' }
}
function HaSecret($nome) { return ((LeggiSecret $nome) -ne '') }

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
Passo 1 "Controlli" "sezione 3"
if (-not (Test-Path docker-compose.yml) -or -not (Test-Path fantabasket-main)) { Errore "Non sono nella cartella del repo (manca docker-compose.yml)" }
if (-not $Zip) { Errore "Manca lo zip: scripts\ripristina.cmd backup_progettone_AAAAMMGG_HHMM.zip" }
if (-not (Test-Path $Zip)) { Errore "Zip non trovato: $Zip" }
$Zip = (Resolve-Path $Zip).Path
Dc version *> $null
if ($LASTEXITCODE -ne 0) { Errore "Docker non risponde: avvia Docker Desktop e riprova" }
Write-Host "✅ Repo, zip e Docker ok"

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
Passo 2 "Backup" "3.1"
$NOME = [IO.Path]::GetFileNameWithoutExtension($Zip)
$R = ".ripristino/$NOME"                                # con le barre dritte: lo usano anche i container
if (Test-Path $R) { Remove-Item -Recurse -Force $R }
New-Item -ItemType Directory -Force $R | Out-Null
try { Expand-Archive -Path $Zip -DestinationPath $R -Force } catch { Errore "Zip non leggibile: $($_.Exception.Message)" }
$DUMP = Get-ChildItem "$R/db" -Filter 'fantabasket*.sql' -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $DUMP) { Errore "Nello zip non c'è db/fantabasket.sql: è un backup del bot principale?" }
if (Test-Path "$R/MANIFEST.txt") { Get-Content "$R/MANIFEST.txt" -TotalCount 2 -Encoding UTF8 | ForEach-Object { Write-Host "   $_" } }
if (-not (Test-Path "$R/config/globals.json")) { Errore "Nello zip non c'è config/globals.json" }
Write-Host "✅ Backup aperto in $R (la config la rimetto dopo il controllo dei token)"

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
Passo 3 "Secrets" "3.2 (senza passphrase: sezione 4)"
New-Item -ItemType Directory -Force secrets/cifrati | Out-Null
$TOKEN_VERI = @('bot_token_main.txt', 'bot_token_loucabot.txt', 'bot_token_ipanchinari.txt', 'bot_token_aste_beta.txt')
$NUOVO_DEV = ''
if ($Emergenza) {
    Write-Host "🆘 Emergenza: servono i token dei bot NUOVI (@BotFather → /newbot). Invio vuoto = bot che resta spento."
    $chiesti = @(@('bot_token_main.txt', 'bot principale (obbligatorio)'), @('bot_token_loucabot.txt', 'loucabot'),
                 @('bot_token_ipanchinari.txt', 'IPanchinari'), @('bot_token_aste_beta.txt', 'bot aste (solo con aste aperte)'))
    foreach ($c in $chiesti) {
        while ($true) {
            $t = (Read-Host "   Token $($c[1])") -replace '\s', ''
            if ($t -eq '') {
                if ($c[0] -eq 'bot_token_main.txt') { Write-Host "   Il bot principale serve per forza"; continue }
                break
            }
            if ($t -match '^[0-9]{6,}:[A-Za-z0-9_-]{30,}$') { ScriviSecret $c[0] $t; break }
            Write-Host "   Non sembra un token (numero:lettere). Riprova."
        }
    }
    $NUOVO_DEV = (Read-Host "   Il tuo ID Telegram (per /backup; @userinfobot te lo dice)") -replace '\s', ''
} elseif (@($TOKEN_VERI | Where-Object { -not (HaSecret $_) }).Count -gt 0) {
    if (-not (Test-Path "$R/secrets.tar.gpg")) { Errore "Mancano i token in secrets\ e il backup non ha i secrets cifrati: usa --emergenza (bot nuovi)" }
    Write-Host "🔐 Decifro i secrets del backup: serve la passphrase (password manager del dev)"
    $dentro = "apk add -q --no-cache gnupg >/dev/null && "
    if ($env:RIPRISTINO_PASSPHRASE) {
        $dentro += "printf '%s' `"`$P`" | gpg --batch --pinentry-mode loopback --passphrase-fd 0 -d '$R/secrets.tar.gpg' 2>/dev/null | tar -xz -C secrets/"
        & $DOCKER run --rm -e "P=$($env:RIPRISTINO_PASSPHRASE)" -v "${PWD}:/w" -w /w alpine sh -c $dentro
    } else {
        $dentro += "gpg --pinentry-mode loopback -d '$R/secrets.tar.gpg' | tar -xz -C secrets/"
        & $DOCKER run --rm -it -v "${PWD}:/w" -w /w alpine sh -c $dentro
    }
    if ($LASTEXITCODE -ne 0 -or -not (HaSecret 'bot_token_main.txt')) { Errore "Secrets non decifrati (passphrase sbagliata?). Senza passphrase: --emergenza" }
    Write-Host "✅ Secrets decifrati"
} else {
    Write-Host "✅ I token ci sono già in secrets\: li tengo"
}
foreach ($f in @('pg_password.txt', 'gas_router_token', 'pg_password_klra.txt', 'pg_password_giochi.txt')) {
    if (-not (HaSecret $f)) { ScriviSecret $f (Casuale); Write-Host "🔑 Creato secrets\$f" }
}
$GAS_SPENTO = $false
foreach ($f in @('gas_token', 'gas_roster_url', 'gas_scelte_url')) {
    if (-not (HaSecret $f)) { ScriviSecret $f ''; $GAS_SPENTO = $true }
}
if (-not (Test-Path secrets/bot_main.env)) { ScriviSecret 'bot_main.env' '' }
foreach ($f in @('bot_token_klra.txt', 'bot_token_giochi.txt', 'bot_token_loucabot.txt', 'bot_token_ipanchinari.txt', 'bot_token_aste_beta.txt')) {
    if (-not (Test-Path "secrets/$f")) { ScriviSecret $f '' }
}
if (-not (HaSecret 'bot_token_main.txt')) { Errore "Manca secrets\bot_token_main.txt" }
if ($GAS_SPENTO) { Avviso "Senza URL e token di Apps Script i fogli Google non si aggiornano (i bot funzionano lo stesso)" }

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
Passo 4 "Nessun altro bot acceso con questi token" "sezione 4, «mai due istanze»"
# Un bot acceso altrove rifà getUpdates ogni pochi secondi: Telegram non ne permette due insieme, quindi entro
# l'attesa la nostra riceve 409 Conflict. Senza offset non si consuma nessun messaggio.
Add-Type -AssemblyName System.Net.Http
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}
$http = New-Object System.Net.Http.HttpClient
$http.Timeout = [TimeSpan]::FromSeconds($ATTESA + 10)
$prove = @{}
foreach ($f in ($TOKEN_VERI + @('bot_token_klra.txt', 'bot_token_giochi.txt'))) {
    $t = LeggiSecret $f
    if ($t) { $prove[$f] = $http.GetAsync("$TG_API/bot$t/getUpdates?timeout=$ATTESA&limit=1") }
}
Write-Host "⏳ Controllo i token su Telegram (${ATTESA}s)…"
try { [void][Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($prove.Values), ($ATTESA + 15) * 1000) } catch {}
$VIVI = @(); $NON_VALIDI = @(); $SENZA_RETE = $false
foreach ($f in $prove.Keys) {
    $task = $prove[$f]; $nome = ($f -replace '^bot_token_', '') -replace '\.txt$', ''
    if ($task.Status -ne 'RanToCompletion') { $SENZA_RETE = $true; continue }
    switch ([int]$task.Result.StatusCode) {
        200 { }
        409 { $VIVI += $nome }
        401 { $NON_VALIDI += $nome }
        404 { $NON_VALIDI += $nome }
        default { $SENZA_RETE = $true }
    }
}
$http.Dispose()
if ($VIVI.Count -gt 0) {
    Errore "Questi bot sono ACCESI da un'altra parte: $($VIVI -join ' '). Spegni il server vecchio (docker compose down) o staccagli la rete, poi rilancia. Config, database e container non sono stati toccati."
}
if ($NON_VALIDI.Count -gt 0) { Errore "Token rifiutati da Telegram: $($NON_VALIDI -join ' ') (revocati? copiati male?)" }
if ($SENZA_RETE) {
    Avviso "Telegram non risponde: non posso controllare"
    if (-not (Chiedi "Il server vecchio è sicuramente spento (o senza rete)?")) { Errore "Fermato: niente è stato toccato" }
} else {
    Write-Host "✅ Nessun'altra copia dei bot è accesa"
}
if ($Emergenza) { Avviso "Coi bot nuovi il controllo non vede il server vecchio: se si riaccende, i dati si dividono in due" }

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
Passo 5 "Config e database" "3.1, 3.3–3.4"
if ((Test-Path config) -and (Get-ChildItem config -Force | Select-Object -First 1)) {
    $PRIMA = "config.prima_" + (Get-Date -Format 'yyyyMMdd_HHmmss')
    Move-Item config $PRIMA
    Write-Host "📁 La config di prima è in $PRIMA"
    if (Test-Path "$PRIMA/foto") { Move-Item "$PRIMA/foto" "$R/config/foto" -ErrorAction SilentlyContinue }   # le foto non sono nel backup
}
Copy-Item -Recurse "$R/config" config
New-Item -ItemType Directory -Force config/foto, config/giochi | Out-Null
if ($Emergenza) {
    $g = Join-Path $PWD 'config\globals.json'
    $testo = [IO.File]::ReadAllText($g)
    if ($NUOVO_DEV -match '^[0-9]+$' -and $testo -match '"dev_id"\s*:\s*[0-9]+') {
        $testo = [regex]::Replace($testo, '("dev_id"\s*:\s*)[0-9]+', "`${1}$NUOVO_DEV")
        [IO.File]::WriteAllText($g, $testo, $UTF8)
        Write-Host "🆔 dev_id = $NUOVO_DEV"
    } else {
        Avviso "dev_id non cambiato: mettilo a mano in config\globals.json"
    }
}
Write-Host "✅ Config ripristinata"

Dc stop *> $null
Dc up -d postgres
for ($i = 1; $i -le 45; $i++) {
    Dc exec -T postgres pg_isready -U $PGU *> $null
    if ($LASTEXITCODE -eq 0) { break }
    if ($i -eq 45) { Errore "PostgreSQL non parte: docker compose logs postgres" }
    Start-Sleep -Seconds 2
}
function Sql($db, $sql) {   # una query, risultato senza intestazioni
    $r = Dc exec -T postgres psql -U $PGU -d $db -Atc $sql
    return (($r | Out-String).Trim())
}
function CaricaFile($file, $db, $utente) {   # copia ed esegue un .sql nel container; restituisce gli errori seri
    if (-not $utente) { $utente = $PGU }
    $nome = Split-Path $file -Leaf
    Dc cp $file "postgres:/tmp/$nome" | Out-Null
    # lo stderr di psql resta nel container (in 5.1 redirigerlo qui fa danni): poi lo si legge
    Dc exec -T postgres sh -c "psql -q -U $utente -d $db -f /tmp/$nome >/dev/null 2>/tmp/errori.txt; true"
    $err = Dc exec -T postgres cat /tmp/errori.txt
    Dc exec -T postgres rm -f "/tmp/$nome" /tmp/errori.txt | Out-Null
    [IO.File]::WriteAllLines((Join-Path $PWD "$R/errori_$nome.txt"), [string[]]@($err), $UTF8)
    return @($err | Where-Object { $_ -match 'ERROR|FATAL' -and $_ -notmatch 'transaction_timeout|role "(lettore|nocodb)" does not exist' })
}
function EseguiSetup($script, $secret) {   # utente PostgreSQL di klra o di QF Games (setup_db.sql, rilanciabile)
    $pw = (LeggiSecret $secret) -replace "'", ''
    $tmp = Join-Path $PWD "$R/setup.sql"
    [IO.File]::WriteAllText($tmp, "\set pw '$pw'`n" + [IO.File]::ReadAllText((Join-Path $PWD $script)), $UTF8)
    Dc cp $tmp postgres:/tmp/setup.sql | Out-Null
    Dc exec -T postgres psql -U $PGU -d fantabasket -v ON_ERROR_STOP=1 -q -f /tmp/setup.sql | Out-Null
    $ok = ($LASTEXITCODE -eq 0)
    Dc exec -T postgres rm -f /tmp/setup.sql | Out-Null
    Remove-Item $tmp -Force
    return $ok
}
# due -c separati: DROP e CREATE DATABASE non possono stare nella stessa transazione
Dc exec -T postgres psql -U $PGU -d postgres -v ON_ERROR_STOP=1 -q -c "SET client_min_messages = warning" `
    -c "DROP DATABASE IF EXISTS fantabasket WITH (FORCE)" -c "CREATE DATABASE fantabasket OWNER $PGU"
if ($LASTEXITCODE -ne 0) { Errore "Database non ricreato" }
Write-Host "📥 Carico il database (qualche minuto)…"
$ERR = CaricaFile $DUMP.FullName fantabasket
if ($ERR.Count -gt 0) {
    $ERR | Select-Object -First 5 | ForEach-Object { Write-Host "   $_" }
    Avviso "$($ERR.Count) errori nel caricamento (tutti in $R/errori_$($DUMP.Name).txt)"
    if (-not (Chiedi "Vado avanti lo stesso?")) { Errore "Fermato dopo il caricamento del database" }
}
$N = 0; [void][int]::TryParse((Sql fantabasket "SELECT count(*) FROM contratti WHERE attivo"), [ref]$N)
if ($N -le 0) { Errore "Database caricato ma senza contratti attivi: il dump è vuoto o rotto" }
Write-Host "✅ Database principale: $N contratti attivi"

$KLRA = (HaSecret 'bot_token_klra.txt') -and -not $Minimo
if ($KLRA -or (Test-Path "$R/db/klra.sql")) {
    Dc exec -T postgres psql -U $PGU -d postgres -q -c "SET client_min_messages = warning" -c "DROP DATABASE IF EXISTS klra WITH (FORCE)"
    if (-not (EseguiSetup 'fantabasket-klra/setup_db.sql' 'pg_password_klra.txt')) { Errore "Utente di klra non creato" }
    if (Test-Path "$R/db/klra.sql") {
        $e = CaricaFile (Join-Path $PWD "$R/db/klra.sql") klra klra
        if ($e.Count -gt 0) { Avviso "Errori nel database klra (non indispensabile): $R/errori_klra.sql.txt" }
    }
    Write-Host "✅ klra: utente e database"
}
if (-not (EseguiSetup 'fantabasket-giochi/setup_db.sql' 'pg_password_giochi.txt')) { Errore "Utente di QF Games non creato" }
Write-Host "✅ QF Games: utente"

$ASTE_VECCHIE = $false
if (-not (Select-String -Path $DUMP.FullName -Pattern 'CREATE TABLE public.aste ' -SimpleMatch -Quiet) -and (Test-Path "$R/db/aste.db")) {
    # backup di prima della v8.7.0: il file nel volume, il bot aste lo importa da solo al primo avvio
    $ASTE_VECCHIE = $true
    Dc create --build bot-aste-beta | Out-Null
    Dc run --rm --no-deps --entrypoint sh bot-aste-beta -c "rm -f /data/aste.db /data/aste.db-wal /data/aste.db-shm"
    Dc cp "$R/db/aste.db" bot-aste-beta:/data/aste.db
    Write-Host "✅ Aste: backup vecchio, le importa il bot aste all'avvio"
} else {
    Write-Host "✅ Aste: già nel database"
}

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
Passo 6 "Avvio" "3.5 / 6"
$SERVIZI = @('postgres', 'gas-router', 'bot-main')
if (HaSecret 'bot_token_loucabot.txt') { $SERVIZI += 'loucabot' }
if (HaSecret 'bot_token_ipanchinari.txt') { $SERVIZI += 'ipanchinari' }
if (HaSecret 'bot_token_aste_beta.txt') {
    $APERTE = 0; [void][int]::TryParse((Sql fantabasket "SELECT count(*) FROM aste WHERE stato IN ('APERTA','CHIUSA','PAREGGIO')"), [ref]$APERTE)
    if (-not $Minimo -or $ASTE_VECCHIE -or $APERTE -gt 0) { $SERVIZI += 'bot-aste-beta' }
}
if (-not $Minimo) {
    if (HaSecret 'bot_token_giochi.txt') { $SERVIZI += 'giochi' }
    if ($KLRA) { $SERVIZI += 'klra' }
}
Write-Host "🚀 Avvio: $($SERVIZI -join ' ')"
Dc up -d --build @SERVIZI

# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
Passo 7 "Verifica" "3.5"
$MANCA = @()
for ($i = 1; $i -le 30; $i++) {
    $su = @(Dc ps --status running --services | ForEach-Object { $_.Trim() })
    $MANCA = @($SERVIZI | Where-Object { $su -notcontains $_ })
    if ($MANCA.Count -eq 0) { break }
    Start-Sleep -Seconds 4
}
if ($MANCA.Count -gt 0) { Avviso "Non partiti: $($MANCA -join ' ') → docker compose logs $($MANCA -join ' ')" }
else { Write-Host "✅ Tutti accesi: $($SERVIZI -join ' ')" }
Write-Host ""
Write-Host "Ultime prove, su Telegram:"
Write-Host "  • canale log: il messaggio di avvio di ogni bot"
Write-Host "  • bot principale: /menu, poi /dev_salute"
if ($SERVIZI -contains 'loucabot') { Write-Host "  • loucabot: /classifica; le notti saltate si calcolano alla prima convalida" }
if ($SERVIZI -contains 'ipanchinari') { Write-Host "  • IPanchinari: la formazione della prossima giornata si apre" }
if ($SERVIZI -contains 'bot-aste-beta') { Write-Host "  • bot aste: /offri mostra le aste aperte (le scadute si chiudono da sole)" }
if ($Emergenza) {
    Write-Host ""
    Write-Host "🆘 Da fare a mano coi bot nuovi:"
    Write-Host "  • ogni bot amministratore del canale principale, del gruppo admin e del canale log (IPanchinari anche del canale Panchinari, il bot aste del canale aste)"
    Write-Host "  • canali o gruppi ricreati? Cambia gli ID in config\globals.json e: docker compose restart"
    Write-Host "  • avvisa i GM del cambio di bot"
    Write-Host "  • quando torna il dev: /backup e giragli lo zip"
}
if ($Minimo) { Write-Host ""; Write-Host "Gli altri servizi quando c'è tempo: docker compose up -d --build (il ripristino non va rifatto)" }
Write-Host ""
Write-Host "Fatto. I file del backup restano in $R (cancellali quando hai finito)."
