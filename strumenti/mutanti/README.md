# Mutation testing

`mutanti.py` misura quanto valgono davvero le prove sui file dove un errore fa più danni. Non cerca bug nel codice: cerca i punti che nessuna prova controlla.

Per ogni file introduce un piccolo errore alla volta (un mutante):
- `<` che diventa `<=`;
- `+` che diventa `-`;
- `and` che diventa `or`;
- un numero spostato di uno;
- `True` scambiato con `False`;
- una condizione negata;
- un `return` che restituisce None.

Poi lancia solo le prove di quel file. Se falliscono, il mutante è **ucciso**: le prove se ne accorgono. Se passano, è **sopravvissuto**: lì manca una prova, oppure il mutante è equivalente e non cambia davvero il risultato.

**Non fa parte delle prove di ogni rilascio**: non è in `tests/run.sh`. Si lancia a parte, solo quando serve.

## Come è stato eseguito (12/12/2026)

L'ho eseguito in un ambiente di prova separato, mai sul server: le prove svuotano le tabelle, e comunque `tests/guardia.py` le blocca sul server. L'ambiente aveva una copia del repo e un PostgreSQL locale.

1. **Suite completa.** Prima `bash tests/run.sh` fino a «Tutte le prove passate.». Così il database di prova (`fbt`) ha tutto lo schema, viste comprese.
2. **Copia per ogni lavoratore.** Ogni lavoratore ha la sua copia del repo (senza `config/` e `secrets/` della radice) e il suo database, creato come copia di `fbt` (`MUTANTI_MODELLO`).
3. **Comando:**
   ```
   MUTANTI_RADICE=/percorso/del/repo MUTANTI_MODELLO=fbt PGURL_BASE=postgresql://fb:fb@localhost/fbt \
       python3 strumenti/mutanti/mutanti.py --area cap
   MUTANTI_RADICE=/percorso/del/repo MUTANTI_MODELLO=fbt PGURL_BASE=postgresql://fb:fb@localhost/fbt \
       python3 strumenti/mutanti/mutanti.py --area calcolo
   ```
4. **Quando una prova è passata.** Il mutante sopravvive se la prova esce con codice 0, scrive «Tutte le prove passate» e non contiene «❌ FAIL». Non basta l'assenza di un ❌ qualunque, perché alcune prove lo mostrano legittimamente nei testi.
5. **Il rapporto.** Il risultato è `strumenti/mutanti/risultati/mutanti_AREA_DATA.md` (cartella fuori dagli zip). Contiene il punteggio, cioè uccisi su uccisi + sopravvissuti, e la tabella dei sopravvissuti con riga, codice e mutazione.
6. **Le correzioni.** Per ogni sopravvissuto, o una prova nuova, o la conferma che è equivalente. Per controllarlo ho applicato il mutante a mano, lanciato la prova (deve fallire) e rimesso il file com'era.

### Opzioni

- `--area`: `calcolo`, `quote`, `schedine`, `toto`, `cap`, `playoff`, `lottery` o `tutto`. In alternativa `--file PERCORSO --prove prova1,prova2`.
- `--lavoratori N`: quanti mutanti insieme. Di default i core meno uno.
- `--max N`: al massimo N mutanti per file, per una prova veloce.
- `--elenco`: dice solo quanti mutanti ci sono.

## Cosa ha trovato

Nessun bug nei bot: c'erano parti di codice che nessuna prova controllava. Le prove nuove sono arrivate con la v8.24.0: `cap_funzioni` e `louca_calcolo_regole`.

**Cap (`shared/cap.py`):** dal 53% al 91% di mutanti uccisi. I 4 rimasti sono equivalenti: `if r else 0` alle righe 80, 87 e 99, e `or 0` → `or 1` alla 128.

**Calcolo (`fantabasket-loucabot/calcolo.py`):** dal 55% al 97%, su 159 mutanti. Dei 5 rimasti:
- `c > t` → `>=` nell'esito è equivalente;
- gli altri 4, nell'abbinamento dei nomi ESPN, li uccidono le prove di `abbina_auto` aggiunte dopo.

**Ancora da fare** (numero di mutanti, ore di calcolo per area):
- `quote` circa 300;
- `schedine` circa 650;
- `toto` circa 350;
- `playoff` circa 660;
- `lottery` circa 470.
