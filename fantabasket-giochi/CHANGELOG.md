# QF Games — changelog

## v1 (2026-12-06, progettone v8.0.0)

- Primo rilascio

## v2 (2026-12-06, progettone v8.1.0)

- **1 contro 1** (Luca, 06/12), solo nel gruppo: dalla scheda del gioco «⚔️ 1 contro 1» accanto alla modalità (niente comando a parte: vale per ogni gioco). Sfida aperta, il primo GM che accetta gioca (10 minuti, poi scade; chi l'ha lanciata la può ritirare). Una card sola nel gruppo, stessi giocatori per tutti e due: 60 secondi a round col conto alla rovescia ogni 10 nella didascalia, si va avanti quando hanno risposto tutti e due (chi non risponde sbaglia), la risposta dell'altro non si vede prima. Uno solo giusto: vince lui; tutti e due sbagliati: pari. La serie conta per il record. Vinte-perse-pari in `/classifica_giochi`. Al riavvio del bot le sfide aperte si annullano.

## v3 (2026-12-06, progettone v8.1.1)

- **Telegram che frena nel gruppo** (errore RetryAfter, 06/12): nei gruppi Telegram accetta circa 20 modifiche al minuto; giocando veloce la card non si aggiornava, la risposta era già salvata e la partita restava ferma («hai già risposto»). Ora: **cooldown di 4 secondi per gruppo** (Luca, 06/12) tra un aggiornamento e l'altro della card; nella partita da solo il tocco di troppo non conta e non salva niente («⏳ riprova tra N»), nelle sfide gli aggiornamenti automatici aspettano il turno in ordine e il conto alla rovescia salta un giro se il gruppo è occupato; in privato nessun limite. Se Telegram frena lo stesso il bot avvisa, aspetta e riprova.
