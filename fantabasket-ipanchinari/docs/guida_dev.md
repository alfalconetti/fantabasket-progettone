# Guida dev — IPanchinari

Promemoria tecnico di IPanchinari. Panoramica e messa in funzione nel `README.md` della cartella, storia nel `CHANGELOG.md`. Da Telegram: `/guida_dev` (solo dev).

---

## 1. Dove sta

Servizio `ipanchinari` del `docker-compose.yml`, cartella `fantabasket-ipanchinari/`. Ambiente: `BOT_TOKEN_FILE` (`secrets/bot_token_ipanchinari.txt`), `DATABASE_URL` + `PG_PASSWORD_FILE`, `GLOBALS_PATH`, `TEAMS_PATH`; `config/` in sola lettura, `shared/` in `/app/shared` (`shared.squadre`, `shared.messaggi.manda_lungo`). Chiavi di `globals.json`: `canale_panchinari_id`, `log_channel_id_ipa`, più quelle comuni (`stagione_corrente`, `admin_ids`, `dev_id`, `admin_group_id`).

Moduli: `abbina.py` (testo → righe → giocatori), `panchine.py` (flusso della panchina), `quintetti.py` (quintetti, job), `soprannomi.py` (`/soprannomi`), `cessioni.py` (avvisi di trade e tagli), `comune.py`, `handlers.py`, `comandi.py`, `db.py`, `config.py`.

## 2. Database

Legge: `contratti`, `giocatori` (anche `espn_id`), `ruolo_attuale` (bot principale); `lega_giornate` (scadenza = `prima_partita`, squadre a media), `nba_partite`, `nba_tabellini`, `nba_atleti` (loucabot). Scrive solo `ipa_*`:

| Tabella | Chiave | Cosa |
|---|---|---|
| `ipa_quintetto` | team_id, ruolo | il quintetto attuale, `fonte` gm/admin/import |
| `ipa_formazioni` | stagione, giornata, team_id, ruolo | il quintetto congelato alla scadenza: **è quello che usa il calcolo** |
| `ipa_panchine` | stagione, giornata, team_id | titolo, `righe` JSON `[{giocatore_id, testo}]` in ordine, chi, fonte, messaggio sul canale |
| `ipa_alias` | team_id, alias (+ `id` per i bottoni) | riga normalizzata → giocatore (si impara alla pubblicazione, tranne il nome vero). `team_id` = chi l'ha scritto: l'abbinamento usa i soprannomi dei giocatori della rosa di oggi chiunque li abbia scritti (seguono il giocatore), a parità vincono quelli della squadra |
| (`ipa_panchine`) | | in più `canale_id` (il canale del messaggio: si modifica solo se è quello di oggi, perché gli id dei messaggi sono per canale), `da_nome`, `versioni` |
| `ipa_cessioni` | team_id, giocatore_id, dove | avvisi di cessione già mandati (`quintetto`, `panchina GN`, `formazione GN`); si cancellano se il giocatore torna |
| `ipa_bozze` | id | panchine in attesa di conferma (sopravvivono ai riavvii; i bottoni portano l'id) |
| `ipa_conferme` | stagione, giornata, team_id | confermato / modificato (anche dall'admin, `da` = chi) |
| `ipa_controlli` | stagione, giornata, team_id | formazione congelata controllata su Yahoo da un admin: `da`, `da_nome`, `quando` (v18) |
| `ipa_stato_giornata` | stagione, giornata | quando sono partiti promemoria, riepilogo e chiusura (una volta sola) |

## 3. Abbinamento (`abbina.py`)

`leggi_messaggio`: blocchi separati da righe vuote; l'ultimo è la panchina (massimo 5 righe: se di più, le prime sono titolo), quelli prima sono il titolo; numerazione (`1.`, `2)`, `-`, `•`) tolta. `parole`: minuscole senza accenti (anche Đ, ø, ł), senza apostrofi e punti. Punteggio di un giocatore per una riga: parole del nome separate da spazi (un nome col trattino è una parola sola, riconosciuta da uno dei suoi pezzi), cognome peso 2, somiglianza per parola 1 uguale, 0,85 difflib ≥ 0,8, 0,7 prefisso di almeno 3 lettere, 0,4 iniziale; iniziali di tutto il nome (SGA) → 0,9; si prova su `nome_common`, `nome_bref`, `nome_yahoo`, `nome_espn`. Certo se ≥ `SOGLIA` (0,55) e stacca il secondo di `STACCO` (0,15); senza candidati, il solo nome di battesimo di un giocatore, anche scritto male o accorciato (somiglianza ≥ 0,7: "Herbet", "Herb"). Un alias (`db.alias(team, ids rosa)`) vince su tutto. `abbina_panchina` toglie dai candidati delle righe dubbie i giocatori già presi. Righe ripetute nella stessa panchina (`abbina.ripetute`, confronto sulle righe normalizzate): `crea_bozza` rifiuta il messaggio ("Righe duplicate"), `problemi` blocca la pubblicazione (soprannomi uguali in CAI mode); per sicurezza non usano e non creano alias.

## 4. Flussi

**Panchina** (`panchine.py`): messaggio privato di testo di un GM con almeno 2 righe → `crea_bozza` (meno di 5 righe: rifiutata, la panchina è sempre di `giocatori_panchina` = 5, in `config/settings.json`) (giornata = `comune.prossima_giornata`: la prima con `prima_partita` futura) → anteprima con bottoni `pb:*` → `pubblica`: ricontrolla scadenza e `problemi` (bloccano: righe diverse da 5, non a roster, doppioni); `avvisi` (titolare nel quintetto del bot: fa fede Yahoo) non bloccano, vanno al GM e al log; scrive sul canale (`testo_canale`: righe del GM e in fondo "✍️ GM" o "✍️ admin Nome" con data e ora, "inserita" o "🔁 ultima modifica"; `_scrivi_canale`: se la squadra ha già la panchina della giornata modifica quel messaggio, `messaggio_canale`; uno nuovo solo se il vecchio non si può modificare), salva panchina e alias, chiude la bozza, riga sul log.

**Correzione a giornata chiusa** (`/panchina_admin SQUADRA GN`): `crea_bozza`/`apri_builder` con `numero` (`_giornata_correzione`: la giornata deve essere chiusa), `dati.correzione` = True: `pubblica` salta il controllo della scadenza e dopo il salvataggio `db.congela_ruoli_panchine` per quella squadra; riga sul log con l'invito a `/ricalcola N` su loucabot. Alla chiusura (`job_giornate`) `db.congela_ruoli_panchine` scrive in ogni riga delle panchine della giornata il `ruolo` di `ruolo_attuale` di quel momento (lo usa la FADD del calcolo).

**Builder** (`/build_panchina`, `panchine.builder`): bozza con `righe` vuote e `builder: True`; `pb:b` aggiunge (solo roster meno titolari meno già scelti; i titolari, ⭐, solo se non ne restano abbastanza per arrivare a 5), `pb:u` toglie l'ultimo, al quinto si passa all'anteprima normale (non c'è un'anteprima prima: `pb:bv` resta solo per i bottoni vecchi); il testo di ogni riga è il nome del giocatore. **CAI mode** (`pb:cai`, dall'anteprima del builder): `dati.cai_passo` 0 = titolo, i = soprannome della riga i; le risposte arrivano come messaggi (`msg_panchina` → `risposta_cai` se `db.bozza_cai` trova una bozza in CAI mode delle ultime 6 ore e il messaggio ha meno di 3 righe; altrimenti la chiude ed è una panchina nuova); `pb:cs` salta, `pb:cf` finisce. I soprannomi diventano alias alla pubblicazione.

**Editor** (`/edit`, `panchine.cmd_edit` / `editor` / `cb_editor`, v26): bozza con le righe della panchina salvata (`edit: True`, titolo compreso); `pb:e` mostra l'editor, `pb:su`/`pb:gi` spostano, `pb:sw` elenca gli altri panchinari (🔁) e chi non è in panchina (➕), `pb:sp:<bozza>:<i>:<gid>` scambia le due righe (il testo segue il giocatore) o mette gid al posto della riga i col nome vero. Soprannome: `pb:n` mette `cai_passo = i + 1` e `cai_singolo = True`, così la risposta passa da `risposta_cai` e torna all'editor; `pb:cn` nome vero, `pb:cs` indietro. Anche dall'anteprima (🛠, `pb:e`) quando tutte le righe sono scelte. Bloccato come le panchine nuove (`comune.panchine_bloccate`).

**Quintetto coi bottoni** (`/quintetto`, `/quintetto_admin SQUADRA` senza righe): callback con la squadra `q:<azione>:<team>:…`; il GM agisce sulla sua, un admin su tutte (fonte admin, e se c'è una giornata in corso già chiusa aggiorna anche la sua formazione). `/panchina_admin SQUADRA` senza righe → `apri_builder` con `fonte = admin`.

**Quintetto** (`quintetti.py`): `leggi_quintetto` (admin e import: righe con o senza ruolo, ruolo = quello di roster; con `vuoti=True`, solo `/quintetto_admin`, «PF vuoto»/«PF -» = id None, v7.47.3), `/quintetto` con bottoni `q:*` (solo giocatori del ruolo; per gli admin anche `q:s:<team>:<ruolo>:0` = vuoto; v7.47.3a: se tocca la formazione controllata della giornata in corso, avviso e `q:sf:…` per forzare; v7.47.3b: nella formazione in corso salva solo quel ruolo, e `_testo_editor` admin mostra la formazione se diversa dal quintetto). `/quintetto_admin` a righe: `gia_controllata` → avviso con `qa:<GN o 0>:<team>:<id-id-id-id-id>` (0 = vuoto; `cb_quintetto_admin` ricontrolla il roster e chiama `applica_admin`) o `qa:x`, conferma `q:ok:N` valida fino alla scadenza della giornata N. `incompatibilita`: ruoli vuoti, titolari non a roster o in altro ruolo, titolari nella panchina della prossima giornata. `/quintetto_admin` anche a giornata in corso: aggiorna il quintetto e la formazione della `comune.giornata_in_corso` (se già chiusa); con `GN` solo `db.salva_formazione` della giornata N (deve essere chiusa). Le correzioni a giornata chiusa segnano la formazione controllata (`db.segna_controllo`). `/controlli [N]` (`testo_controlli`, callback `ck:<N>:<team>` e `ck:<N>:-`; giornata di default `giornata_da_controllare`: quella in corso se chiusa, se no l'ultima chiusa); nell'editor admin `q:ok` (conferma per conto del GM) e `q:ck:<team>:<N>`. **`/controllo_quintetto [N]`** (v7.43.0, `controllo_quintetto.py`): carosello sulle squadre in gioco tranne le «solo bot» (`da_controllare`), la prossima da fare dopo quella corrente (`prossima`, ricominciando dall'inizio); giornata di default `giornata_default` (l'ultima chiusa senza risultati convalidati in `lega_risultati`). Callback `cq:v|ok|sk|m|fine:<N>:<team>`, `cq:r:<N>:<team>:<ruolo>`, `cq:s:<N>:<team>:<ruolo>:<gid>` (`db.salva_formazione` solo di quel ruolo, registro, canale log, avviso al GM; gid 0 = ruolo vuoto, v7.47.3), `cq:x`. loucabot (`handlers_risultati.controlli_mancanti`) legge le stesse tabelle prima della convalida.

**`/avvisa_squadra SQUADRA`** (`quintetti.cmd_avvisa_squadra`, admin): `promemoria(t, g)` della prossima giornata ai `gm_ids` della squadra, una riga nel registro («promemoria mandato») e sul canale log.

**`/ripubblica_panchine [N]`** (`panchine.ripubblica`, in un task per non bloccare il bot): manda di nuovo tutte le panchine salvate della giornata sul canale di oggi (`testo_da_salvata`: chi, quando, "🔁 ultima modifica" se `versioni` > 1), una ogni `PAUSA_CANALE` secondi (RetryAfter: aspetta e riprova), e segna `messaggio_canale`/`canale_id` (`db.segna_messaggio`).

**`/quintetti [N]`** (`quintetti.testo_quintetti`): una riga per squadra da `ipa_quintetto`, o con N da `ipa_formazioni` (solo giornate chiuse); ⚠️ se il giocatore non è più a roster.

**Soprannomi** (`soprannomi.py`): `/soprannomi` (la propria squadra) o `/soprannomi SQUADRA` (GM: solo testo, `schermata(modifica=False)`; admin: coi bottoni), elenco per giocatore della rosa con chi li ha scritti, bottoni `so:d:<team>:<id>:<pagina>` per cancellare (10 per pagina, `so:p`), riga sul log.

**Cessioni** (`cessioni.py`, `job_cessioni` ogni 5 minuti): per ogni squadra confronta con la rosa il quintetto, la panchina della prossima giornata e formazione e panchina della giornata in corso (se chiusa); per ogni giocatore uscito avviso ai GM (con la squadra nuova, `db.squadra_attuale`) e riga sul log, una volta sola (`ipa_cessioni`).

**Avvisi dell'injury report** (`infortuni.py`, `job_injury` ogni 2 minuti): l'ultimo snapshot di `nba_infortuni` confrontato con l'ultimo già visto (`ipa_injury_visto`, una riga; se è stato cancellato, col penultimo), così più snapshot presi nel frattempo non fanno perdere cambi; la prima volta solo il punto di partenza. `cambi`: ogni cambio di stato (assente dalla lista = disponibile). Per ogni squadra i giocatori della rosa (`db.roster`, via `espn_id`) con un cambio: un messaggio ai GM (`config.gm_ids`) tranne chi li ha spenti (`ipa_injury_spenti`), con dettaglio ESPN e il ruolo se è nel quintetto del bot; in fondo `PIEDE` con `/toggle_injures`. GM che non ha avviato il bot: si salta. Snapshot con meno della metà dei giocatori del precedente (`SOGLIA_INCOMPLETO`): nessun avviso, riga sul log. `/toggle_injures` (solo in privato, solo GM) accende e spegne.

**Stato ESPN** (`comune.stati`, `db.stati_espn`): dall'ultimo snapshot di `nba_infortuni` di loucabot (ogni 4 ore e prima delle partite) via `giocatori.espn_id`; bottoni del builder e di `pb:r`/`pb:t`, anteprima, scelta del ruolo nel quintetto, `testo_quintetto` (promemoria). Senza snapshot non mostra niente.

Il testo "non è obbligatorio, fa fede Yahoo, è un favore agli admin" sta in `comune.FAVORE`: va in ogni messaggio che invita ad aggiornare il quintetto.

**Job** `job_giornate` ogni 5 minuti, per ogni giornata con scadenza: scaduta e non chiusa → `congela_quintetti` + avviso al gruppo admin; altrimenti promemoria a `comune.ora_promemoria` (le 8:00 Roma dell'ultimo giorno prima della scadenza) e riepilogo 2 ore prima, ognuno una volta sola (`ipa_stato_giornata`).

**Giornata in corso** (v27, `quintetti.giornata_comandi`, `comune.fine_blocco`): dalla scadenza alle 6:00 (`orari.fine_blocco_panchine`) del giorno dopo l'ultima notte i comandi non lavorano per la giornata dopo: niente panchine dai GM, `/quintetto` senza bottoni, `/stato` e i report sulla giornata in corso; l'admin con `/edit SQUADRA`, `/panchina_admin SQUADRA` (anche senza GN) e `/quintetto_admin` corregge la giornata in corso (`panchine._correzione_in_corso`).

**Medie nei builder** (v28): `db.medie_fp(gids, stagione)` (media dei fantapunti dai tabellini di loucabot, stagione regolare e play-in, chi è entrato in campo), `comune.medie(gids)` → `{gid: " · 32,5"}` (0 senza partite) accanto ai nomi in `builder`, `editor`, lista di 🔄, scelta della riga e scelta del quintetto.

## 4b. Comandi dev

Solo per `dev_id`, nel menu `/` del dev.

| Comando | Cosa fa |
|---|---|
| `/dev` | l'elenco dei comandi dev |
| `/guida_dev` | questa guida, come file |
| `/dev_version` | versione (ultima voce del CHANGELOG) |
| `/job_status` | job programmati (giornate e cessioni, ogni 5 minuti) |
| `/dev_promemoria [SQUADRA]` | il promemoria della prossima giornata mandato solo a te, con quando partirà davvero e a quanti GM; i bottoni funzionano (per provarlo prima del giorno vero) |
| `/dev_log [N]` | ultime N righe di log in memoria (30, massimo 100) |
| `/dev_pg` | connessione a PostgreSQL (versione) |
| `/reboot` | riavvia il bot (il processo esce, Docker lo fa ripartire) |

`/dev_log`, `/dev_pg` e `/reboot` sono in `shared/dev_comune.py`, uguali in loucabot.

**Comandi nei gruppi** (v6.12.5): `shared/solo_gruppo_admin.py`, installato in `bot.py` prima di tutti gli handler, lascia passare negli altri gruppi e nei canali solo i comandi di `comandi.comandi_pubblici()` (più `start`, `help` e `annulla`, sempre permessi: `SEMPRE`); ma `/start` senza `@nomebot` fuori dal privato non passa mai (v8.0.1: sennò rispondono tutti i bot del gruppo); in privato e nel gruppo admin tutto come prima. Un comando nuovo per i GM che deve funzionare nei gruppi va nel menu dei GM.

**Errori non gestiti** (`dev_comune.error_handler`): log del container, poi canale log e dev col tipo di errore, chi e quale bottone o comando. "Message is not modified" (un bottone premuto due volte, stesso testo) non si segnala; gli errori di rete vanno solo sul canale log, per accorgersi se il bot non raggiunge Telegram.

**Avvio senza Telegram (v7.19.0, v40).** Prima di `run_polling` `shared.attesa_telegram.attendi`: se Telegram non risponde a `getMe` (come il 17/11) il bot aspetta invece di andare in crash, e il messaggio di avvio nel canale log dice quanto. **Telegram giù col bot acceso (v7.49.0):** `shared/sentinella.py` (come `avvio.py` di loucabot): ogni 5 minuti `Sentinella.job` chiede getMe, riprova prima di dire giù, da giù ogni 20 secondi; al ritorno scrive sul canale di log dalle–alle (sotto 2 minuti senza job da rifare solo nel log del container). Qui niente job giornalieri da recuperare (girano ogni pochi minuti), quindi niente `job_eseguiti`. **`/controlli` (v40):** `testo_controlli` ritorna anche gli «altri messaggi»: se tutto supera `LIMITE_CONTROLLI` (3900) le formazioni vanno in messaggi a parte (`_manda_altri`); nel callback si rimandano solo se il messaggio non le aveva già sotto (marcatore `SOTTO`) o con 🔄. **Ordine dei comandi (v40):** `build_panchina` per primo (`shared.ordine_comandi`).

**Avviso dei controlli (v8.35.0, Luca 19/12).** `quintetti.da_verificare(s, g, ora)`: dalle `avviso_controlli` (22:00, `shared/regole.py`) del giorno `al` (ora di Roma) per `FINESTRA_AVVISO` (14 ore), giornata iniziata e chiusa, avviso non ancora mandato (`ipa_stato_giornata.avviso_controlli`) → le squadre `in_gioco` senza riga in `db.controlli` (le «solo bot» ci sono già); `job_avviso_controlli` ogni 5 minuti (l'ora da `_ora_avviso`, per le prove) segna lo stato e scrive al gruppo admin solo se ne manca qualcuna.

**Squadre «solo bot» (v41, Luca 21/11).** Tabella `ipa_solo_bot` (un periodo per riga: `dal`, `al`, chi l'ha acceso e spento). `db.controlli(s, n)` aggiunge le squadre il cui periodo tocca la giornata (`solo_bot_in(dal, al)`) come controllate con `solo_bot: True`: così `/controlli`, `/stato`, l'editor admin e il conto delle fatte le vedono già a posto senza righe in `ipa_controlli`; i tocchi su di loro non cambiano niente. Testi per il GM: `comune.favore(team_id)` (FAVORE o SOLO_BOT) nei promemoria, `/quintetto`, avvisi di panchina e cessioni. Comando `quintetti.cmd_solo_bot`. v7.28.3: alla chiusura `db.segna_mancanti` scrive in `ipa_stato_giornata.mancanti` le squadre senza panchina; il bot principale (`handlers/penalita.job_panchine_mancanti`) propone la penalità agli admin. v44 (Luca, 24/11): `panchine.solo_bot(b)` (la squadra è «solo bot» nella giornata della bozza): `builder` toglie sempre i titolari (niente ripiego con la rosa corta) e li elenca; `problemi` blocca un titolare in panchina, `avvisi` per loro tace.

## 5. Prove

`tests/run.sh ipa_panchine` (mai sul server). Crea le tabelle di loucabot col suo `db.py`, giocatori e contratti di prova (puliti alla fine), Telegram finto. Copre messaggio coi soprannomi, canale senza nomi veri, alias, panchina di 5 obbligatoria, `/soprannomi` e cancellazione, soprannomi che seguono il giocatore, avvisi di cessione, aggiornamento, controlli, quintetti (admin, import, bottoni, conferma), promemoria, riepilogo, chiusura, scadenza durante la conferma.

## 6. Da fare

Import più comodo dei quintetti nel formato di `/quintetti_import`. Il calcolo dei risultati da `ipa_formazioni` e `ipa_panchine` lo fa loucabot (fatto).

**Menu dei comandi** (`comandi.py`, v33): privato (GM), admin e dev in privato, gruppi e amministratori dei gruppi senza i comandi solo privati (`SOLO_PRIVATO`: /panchina, /build_panchina, /edit, /toggle_injures), gruppo admin col menu admin senza quelli.

**Avvisi ai GM** (v37): `avvisi_gm.avvisa(bot, team, utente, cosa, dettaglio)` a tutti i `gm_ids` della squadra, nessuno se chi modifica ne è GM (`destinatari`); chiamato da `quintetti.py` (conferma e cambio coi bottoni da admin, `/quintetto_admin` con righe e con G, `/quintetti_import` tramite `_IMPORTATI`) e da `panchine.py` (pubblicazione con fonte admin). Errori di invio solo nel log.
