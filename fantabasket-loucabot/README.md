# loucabot

Il bot del campionato: il **calendario** (giornate e partite della lega, sincronizzate con il
calendario NBA) e il **calcolo dei fantapunti** dai tabellini di ESPN. Poi classifica, calendario
dei playoff dalla classifica e risultati automatici, usando i quintetti e le panchine di IPanchinari (`ipa_formazioni`, `ipa_panchine`).

Fa parte del progettone: stesso PostgreSQL e stessa `config/` del bot principale e del bot aste (in sola lettura),
moduli condivisi in `../shared/`. Dalla v136 fa anche le **viste del bot principale** (roster, assets, pick, carriera,
team_diff, trova_trade, penalità, PDF): il codice del principale è montato in sola lettura nel container, cartella `main` (`vista.py`); nei
gruppi rispondono qui, il principale li tiene in privato. Legge le tabelle degli altri bot, scrive solo le sue
(`lega_giornate`, `lega_partite`, `lega_calendario_csv`, `lega_risultati`, `nba_partite`, `nba_tabellini`, `nba_infortuni`, `nba_atleti`), più id e nome ESPN nell'anagrafica
(`giocatori.espn_id`, `nome_espn`).

Sviluppato con [Claude](https://claude.ai) (Anthropic).

## Messa in funzione (una volta)

1. Su Telegram, da @BotFather crea un bot nuovo (comando newbot), con nome e username a piacere, e copia il token.
2. Sul server, dalla cartella del progettone:
   ```bash
   printf '%s' 'IL_TOKEN' > secrets/bot_token_loucabot.txt && chmod 600 secrets/bot_token_loucabot.txt
   bash scripts/cifra_secrets.sh          # così il token finisce nel backup cifrato
   ```
   Il token va creato **prima** del deploy della v4.0.0: `deploy.sh` controlla che ci siano tutti
   i file di `secrets/` richiesti dal `docker-compose.yml` e si ferma se ne manca uno.
3. Canali, in `config/globals.json` (si rilegge a ogni messaggio, non serve riavviare):
   - aggiungi loucabot al **gruppo admin** (`admin_group_id`): lì arrivano solo i cambi di
     scadenze e squadre a media;
   - crea un **canale log** per loucabot, aggiungi il bot come amministratore che può pubblicare e
     metti l'id in `"log_channel_id_louca"`. Lì vanno avvio, errori, import del calendario, ogni
     `/nba_sync` e la sincronizzazione delle 8:30. Finché la chiave non c'è, usa il canale log del
     bot principale (`log_channel_id_main`).
4. Dopo il deploy, a un admin:
   - manda il CSV del calendario con didascalia `/importa_calendario`;
   - `/nba_sync` scarica da ESPN le partite NBA della stagione (qualche minuto);
   - `/calendario_check` mostra scadenze e squadre a media e le confronta con il calendario.

## Il calendario

**Il file** è il CSV pubblicato dagli admin: una riga `Week N gg/mm - gg/mm (media XXX,YYY)` per
giornata e sotto le partite `Casa,,V,,Trasferta`. Le squadre si riconoscono per nome esatto (senza
maiuscole e accenti) come in `teams.json`; se un nome non c'è il bot propone il più simile e
non importa niente. Controlli: giornate da 1 in ordine e senza sovrapposizioni, ogni squadra una
volta per giornata. Un nuovo import sostituisce il calendario di regular season della stagione.

**Le partite NBA** vengono da ESPN (`site.api.espn.com`, pubblico, senza chiave): giorno (ora
della costa est, come nei calendari NBA), ora d'inizio, squadre, stato. Una risposta contiene
anche l'elenco dei giorni con partite della stagione, quindi `/nba_sync` sa cosa scaricare. Ogni
mattina alle 8:30 il bot riscarica i giorni vicini (da 3 giorni fa a 2 settimane avanti). NBA.com
dal server risponde 403; Basketball-Reference ha le stesse informazioni in HTML ed è la riserva.

**Per ogni giornata** il bot calcola:
- la **scadenza della formazione**: l'ora della prima partita NBA della giornata;
- le **squadre a media**: quelle senza partite nella giornata (regolamento: prendono la media);
  le partite rinviate non contano. Contano solo le 30 squadre NBA: le partite della NBA Cup con
  le squadre ancora da decidere ("TBD" su ESPN) valgono per la scadenza ma TBD non è una squadra.

Se il calendario e il calcolo non coincidono vale il calcolo, che è quello che vedono i GM.

Se in una giornata non ancora finita cambia la prima partita o cambiano le squadre a media, il
gruppo admin riceve un avviso. `/calendario_check` confronta le squadre a media calcolate con
quelle scritte nel calendario.

## Il foglio Calendario

Il calendario sta anche sul foglio Google **Calendario** (stesso file e stessa web app del
Roster), che ha una formattazione sua. All'import loucabot conserva il CSV tale e quale
(`lega_calendario_csv`). A ogni aggiornamento **ricarica tutta la pagina, colonne A:E**
(`foglio.griglia` → gas-router `/gas/calendario` → `gas/calendario.gs`): lo script svuota i
valori di A:E (formattazione e celle unite restano, le altre colonne non si toccano) e scrive
il calendario: intestazioni "Week N …" con le squadre a media calcolate, partite, e i punteggi
in B e D da `lega_risultati` (regolamentari nella riga delle squadre, supplementari sotto).
Quando: all'import, quando cambiano le squadre a media, con `/calendario_foglio` e dopo ogni
giornata convalidata. Le formule della classifica sul foglio leggono da lì.

## Il calcolo

**Tabellini.** A partita finita (sincronizzazione delle 8:30, o `/tabellini`) il bot scarica da ESPN
il tabellino (`summary?event=ID`) e salva per ogni giocatore statistiche e fantapunti. Ogni
partita si scarica una volta sola. Formula del regolamento: punto +0,5, assist +2, rimbalzo
offensivo +2, difensivo +1,25, tripla +1,5, tiro dal campo tentato −0,5 e segnato +1, libero
tentato −0,75 e segnato +1, recupero +2, stoppata +2, palla persa −2. Verificata il 12/10/2026
sul vecchio foglio: tutte le 141 righe del 17/01/2026 uguali al centesimo.

**Infortunati.** ESPN dà solo lo stato di adesso, quindi il bot ne salva uno snapshot (dai ruoli dell'offseason ai playoff) ogni 4 ore, anche di notte (0:30, 4:30, 8:30, 12:30, 16:30, 20:30), più uno 30 minuti prima della prima partita NBA del giorno (il report subito prima delle partite) e, la prima sera di ogni giornata, uno ogni mezz'ora dalle 19 alla prima partita (`orari.injury_fitti`): IPanchinari avvisa i GM di ogni cambio di stato dei loro giocatori. Per il calcolo conta, di ogni giorno, **l'ultimo snapshot prima della partita della squadra del giocatore** (v68, Luca 31/10: così un Out dell'ultimo minuto, arrivato dopo la prima partita della notte, conta per la FADD); nei giorni in cui la sua squadra non gioca, quello subito prima della prima partita NBA. Il più recente è lo stato che IPanchinari mostra accanto ai giocatori. Si tengono tutti gli snapshot dell'ultima settimana; per i giorni più vecchi restano quelli che contano (quello del giorno e l'ultimo prima di ogni partita).

**Giocatore nella giornata** (`calcolo.punteggio_giocatori`):
- ha giocato → media matematica delle partite giocate nella giornata (uno 0 con 0 minuti non
  conta, uno 0 con dei minuti sì; lo stesso per la media della stagione);
- non ha giocato, la sua squadra NBA non ha partite (squadre a media) o ha solo partite rinviate →
  media della stagione, ma 0 se era fuori (Out o squalificato nello snapshot che conta di ogni
  giorno della giornata; Day-To-Day, Questionable e Doubtful prendono la media, dalla v8.25.0);
  senza snapshot prende la media, con un avviso;
- non ha giocato e la sua squadra sì → 0.

**Squadra** (`calcolo.punteggio_squadra`): somma dei 5 titolari, con la FADD: il primo panchinaro
dello stesso ruolo prende il posto di un titolare che non ha giocato e aveva il tag in tutti i
giorni in cui la sua squadra ha giocato (o in tutta la giornata, se la sua squadra non ha giocato);
una sola sostituzione, la panchina scala e resta di 4 (al quinto supplementare quella squadra
aggiunge 0). Se manca uno snapshot, decide un admin. **Partita** (`calcolo.esito`): vince chi ha almeno 5 punti di scarto, bonus
casa compreso (3, playoff 5); altrimenti supplementari con i panchinari in ordine; pari fino al
decimo uomo → vince la trasferta. Restano agli admin le 72 ore delle partite rinviate e le penalità.

**Abbinamento con l'anagrafica.** Il calcolo lavora con l'id ESPN dei giocatori, in anagrafica
(`giocatori.espn_id` e `nome_espn`):
niente errori da nomi simili. `/espn_giocatori` scarica i roster delle 30 squadre e abbina da
solo i nomi uguali (senza accenti, punteggiatura e Jr./III) quando il nome è di un solo
giocatore; ogni giorno lo stesso con i giocatori nuovi dei tabellini. Gli altri: `/espn_mancanti`
(con i nomi ESPN più simili) e `/espn_abbina ID_GIOCATORE ID_ESPN`.

## Calcolo della giornata

Alla **scadenza**, quando IPanchinari congela la giornata, il tab «Calcolo GN» mostra già gli
schierati (quintetti e panchine, senza punteggi), aggiornati entro 5 minuti se un admin li corregge.
Nei giorni in mezzo, alle **10**, il tab si riscrive col calcolo fino alla notte appena finita
(PROVVISORIO nel titolo).
Alle **7:45** del giorno dopo l'ultima notte il bot calcola la giornata coi tabellini definitivi (l'ultima notte riscaricata in quel momento, le altre già congelate), dai
quintetti congelati e dalle panchine di IPanchinari; scrive il tab «Calcolo GN» del foglio di
controllo (una riga per giocatore, formule che rifanno i conti del bot) e manda la proposta al
gruppo admin con ✅ Convalida / 🔄 Ricalcola. Le correzioni si fanno dal bot
(`/set_valid_status`, `/quintetto_admin SQUADRA GN`, `/panchina_admin SQUADRA GN`), poi Ricalcola.
Alla convalida i risultati vanno in `lega_risultati` e sul foglio Calendario.

**Controlli dei tabellini** (come Yahoo: ogni notte vale fino alle 20 del giorno dopo):
- **11:05** primo controllo dell'ultima notte, anche a giornata convalidata: la riscarica, i cambi degli
  schierati (col dettaglio delle statistiche) sul canale log e, se la giornata è calcolata, al gruppo admin
  con 🔄 Ricalcola;
- **20:00** controllo finale: la riscarica un'ultima volta, gli admin verificano su Yahoo
  (✅ uguale · ❌ non corrisponde: tornano i valori di prima), poi la notte è **congelata** e non
  si riscarica più; le notti prima della stessa giornata solo lette e confrontate: se ESPN le
  dà diverse, agli admin coi bottoni ✅ aggiorna come Yahoo · ❌ lascia com'è.

## Comandi

| Comando | Chi | Cosa |
|---|---|---|
| `/calendario [N] [SQUADRA]` | tutti | la giornata tua o di una squadra (avversario, casa o trasferta, scadenza, squadre che prendono la media) e le prossime |
| `/calendario_full [SQUADRA]` | tutti | tutto il calendario di una squadra, coi risultati delle giornate convalidate |
| `/giornata [N]` | tutti | il tabellone della giornata come immagine (come il live; a giornata calcolata o convalidata coi risultati); non ancora iniziata: le partite in testo |
| `/risultati [N]` | tutti | le partite di una giornata, coi risultati convalidati; iniziata e non convalidata, i punteggi live o calcolati in attesa della convalida (senza numero: la giornata finita resta fino alle 16 del primo giorno della nuova) |
| `/partita [SQUADRA] [GN]` · `/partita SQUADRA - SQUADRA` | tutti | una sfida come immagine: tabellone col record W-L sotto i loghi, quintetti e panchine notte per notte, quello che conta, FADD, medie, supplementari |
| `/notte [SQUADRA] [DATA]` | tutti | gli schierati di una squadra in una notte NBA: partite, orari, fantapunti, infortuni |
| `/classifica` · `/classifica_conference` · `/classifica_full` | tutti | classifica (immagine; il migliore di ogni colonna in verde, il peggiore in rosso) · divisa per conference · con tutte le statistiche (file) |
| `/top_storica ANNO [N] o [DA A]` | tutti | i migliori per fantamedia di una stagione passata, dalle medie di Basketball-Reference (dal 1979-80; 2014 = 2014-15) (v90) |
| `/confronto A vs B` | tutti | due giocatori nello stesso grafico della stagione, con la tabella a confronto (v92) |
| `/confronto_carriera A vs B` | tutti | due carriere stagione per stagione, allineate per stagione di carriera, anche storiche (v92) |
| `/giocatori [filtri]` | tutti | cerca tra i giocatori: ruolo, stato (FA, firmati, diritti), squadra NBA o del fantabasket, nome (regex), stagione, top per media, costo, anni, infortunati; un'immagine (un album oltre i 25) e il file `.md` con tutti (v96, immagine dalla v97) |
| `/rendimento NOME` | tutti | la stagione partita per partita in un grafico: fantapunti col colore della squadra del fantabasket, media delle ultime 5 e dall'inizio, fasce delle squadre, play-in e playoff in fondo (v89) |
| `/rendimento_situazione NOME [periodo]` | tutti | la fantamedia per quintetto, panchina, tribuna e free agent, e per squadra in una tabella se è stato in più squadre; periodo: data, due date o ultime N (> 5) (v130) |
| `/rendimento_carriera NOME` | tutti | la fantamedia stagione per stagione (Basketball-Reference dal 1979-80, la stagione in corso dai tabellini), anche dei giocatori mai stati nella lega (v89); sotto le squadre del fantabasket il contratto di quella stagione (v127) |
| `/player NOME` | tutti | un'immagine (v104) con squadra NBA, posizioni eleggibili, squadra del fantabasket con ruolo e stato del contratto, data di nascita, prossima partita NBA, media dei fantapunti e statistiche della stagione (e media di quella prima) (partite su quelle della squadra), media delle ultime 5 giocate, ultime 5 partite con le saltate di fila in una riga; dalla v127 lo storico (stagione passata e carriera) e le statistiche in sigle inglesi, con tutte le 9 categorie nelle ultime partite |
| `/start` | tutti | i comandi in breve |
| `/guida` | tutti | la guida GM (file) |
| `/guida_admin` | admin | la guida admin (file) |
| `/dev`, `/guida_dev`, `/dev_version`, `/job_status` | dev | comandi dev, guida tecnica, versione, job |
| `/importa_calendario` | admin | con il CSV allegato, o in risposta al messaggio con il CSV |
| `/calendario_check` | admin | scadenze, squadre a media, confronto con il calendario |
| `/nba_sync` | admin | riscarica tutte le partite NBA della stagione |
| `/calendario_foglio` | admin | ricarica il foglio Calendario (A:E: calendario, squadre a media, punteggi) |
| `/calcola [N]` | admin | calcola subito una giornata finita, senza aspettare le 7:45 (solo a partite NBA tutte finite) |
| `/ricontrolla [GG/MM]` | admin | ricontrolla i tabellini di una notte ancora aperta (fino alle 20) |
| `/ricalcola N` | admin | riscarica i tabellini, ricalcola la giornata e la ripropone da convalidare |
| `/tanking [N]` | admin | controllo del tanking: indizi nelle formazioni della giornata (in automatico al gruppo admin alle 11 dopo la prima notte) |
| `/storico_calcolo N` | admin | le versioni calcolate della giornata e cosa cambia tra una e l'altra |
| `/live [N]` | tutti | l'immagine del live della giornata (quella del canale), a chi la chiede |
| `/update` | admin | aggiorna subito i punteggi live sul canale principale (o l'anteprima) |
| `/live_results [N]` | tutti | il live della giornata in testo, completo (sul canale c'è l'immagine) |
| `/fantapunti [N]` | admin | fantapunti della giornata dei giocatori a roster, per squadra |
| `/set_valid_status GIOCATORE N` | admin | lo status che vale per il calcolo della giornata, scelto tra quelli degli snapshot |
| `/tabellini` | admin | scarica i tabellini delle partite finite che mancano e fa uno snapshot degli infortunati |
| `/espn_giocatori` | admin | roster NBA da ESPN e abbinamento automatico con l'anagrafica |
| `/espn_mancanti` | admin | giocatori a roster senza id ESPN, con i nomi più simili |
| `/espn_abbina ID_GIOCATORE ID_ESPN` | admin | abbinamento a mano |

## File

| File | Contenuto |
|---|---|
| `bot.py` | avvio, job (8:30; infortunati anche 12:30, 16:30, 20:30, 23:30), errori al canale log e al dev |
| `comandi.py` | menu `/` per scope: gruppi, privato, admin (privato e gruppo admin), dev |
| `handlers.py` | i comandi del calendario, il canale log, la sincronizzazione delle 8:30 |
| `handlers_calcolo.py` | i comandi del calcolo e lo snapshot degli infortunati |
| `foglio.py` | il calendario sul foglio Google (tutta la pagina A:E, invio al gas-router) |
| `calcolo.py` | punteggio del giocatore, della squadra (FADD), esito con supplementari, abbinamento ESPN |
| `calendario.py` | lettura del CSV, controlli, import, scadenze e squadre a media |
| `nba.py` | ESPN: partite, tabellini e fantapunti, infortunati, roster |
| `db.py` | PostgreSQL: tabelle di loucabot e query |
| `config.py` | `globals.json` e `teams.json` in sola lettura, versione dal CHANGELOG |
| `docs/` | `guida_gm.md`, `guida_admin.md`, `guida_dev.md` (anche da Telegram: `/guida`, `/guida_admin`, `/guida_dev`) |

Prove: `tests/run.sh louca_calendario louca_calcolo louca_foglio` (calendario; tabellino vero ridotto di
NYK-SAS del 1/3/2026, formula, infortunati, partite/media/zero, FADD, supplementari, abbinamento).

## Fonti dei dati

- **ESPN** (`site.api.espn.com`, pubblico): calendario e risultati NBA, tabellini (live e finali) da cui si calcolano i fantapunti, infortunati, roster delle 30 squadre, foto dei giocatori.
- **Basketball-Reference**: le statistiche della stagione le legge il bot principale (fantamedie); qui è la riserva per i tabellini.
- **IPanchinari** (stesso database): quintetti e panchine di ogni giornata.

## Da fare

Nella roadmap di `MIGRATION.md` (nella root del repo): tabellone e calendario dei playoff (con il congelamento della regular season e i controlli per notte), lottery (c'è già il codice di un admin da portare qui), controllo del tanking.
