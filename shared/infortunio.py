"""
Il testo di una voce degli infortunati ESPN (v9.4.27, Luca 25/12: «questi report così fanno ridere… sembra il nome: Knee
Sorber, Groin Strain Peterson»). ESPN dà tre pezzi: il tipo («Knee»), il dettaglio («Strain», a volte «Not Specified») e
il commento, che di solito comincia col cognome. Prima si incollavano con uno spazio e il tipo sembrava il nome; e i
report tagliavano a un numero fisso di caratteri, a metà parola.

componi: quello che si salva in nba_infortuni.dettaglio, «Groin Strain — Peterson is expected…» («Not Specified» via).
etichetta: solo il tipo, per le righe corte. html_voce: tipo in grassetto e commento intero in un blocco espandibile di
Telegram (v9.4.28, Luca 25/12: «perché tagli il testo? quella classica cosa che si fa con testo da compattare»), che
mostra le prime righe con «mostra tutto»; con n, il commento tagliato a una frase o a una parola con «…» (solo quando
il messaggio intero non starebbe nei 4096 caratteri di Telegram). normale: per confrontare un testo vecchio (incollato) con uno nuovo, così il cambio di formato non
sembra un aggiornamento di ESPN.
"""
import html
import re

SEP = " — "


def componi(tipo, dettaglio, commento) -> str:
    voce = " ".join(str(x).strip() for x in (tipo, dettaglio) if x and str(x).strip() and str(x).strip() != "Not Specified")
    commento = str(commento or "").strip()
    return (f"{voce}{SEP}{commento}" if voce and commento else voce or commento)[:400]


def breve(testo: str, n: int) -> str:
    """Al massimo n caratteri: alla fine di una frase se ce n'è una oltre metà, se no a una parola, con «…»."""
    testo = (testo or "").strip()
    if len(testo) <= n:
        return testo
    pezzo = testo[:n]
    fine = max(pezzo.rfind(". "), pezzo.rfind("; "))
    if fine >= n // 2:
        return pezzo[:fine + 1]
    spazio = pezzo.rfind(" ")
    return (pezzo[:spazio] if spazio > n // 3 else pezzo).rstrip(" ,;:—-") + "…"


def parti(testo: str, nome: str | None = None) -> tuple[str, str]:
    """(tipo, commento). Un testo salvato prima della v9.4.27 («Achilles Surgery DiVincenzo (Achilles) is…»), col nome
    del giocatore: il commento comincia dal cognome, quindi il tipo è quello che c'è prima (v9.4.31); senza, tutto
    commento."""
    testo = (testo or "").strip()
    if SEP in testo:
        a, b = testo.split(SEP, 1)
        return a.strip(), b.strip()
    if nome:
        parole = [p for p in re.split(r"\s+", nome.strip())[1:] if len(p) > 2 and p.rstrip(".").lower() not in ("jr", "sr", "ii", "iii", "iv")]
        posti = [i for i in (testo.find(" " + p + " ") for p in parole) if 0 < i <= 40]
        if posti:
            i = min(posti)
            tipo = testo[:i].replace("Not Specified", "").strip()
            if 0 < len(tipo.split()) <= 4:                   # un tipo è corto («Lower Leg Strain»); se no il commento
                return tipo, testo[i + 1:].strip()          # cominciava altrove («Head coach … said DiVincenzo …»)
    return "", testo


def etichetta(testo: str, n: int = 60, nome: str | None = None) -> str:
    tipo, commento = parti(testo, nome)
    return tipo or breve(commento, n)


def html_voce(testo: str, n: int | None = None, nome: str | None = None) -> str:
    tipo, commento = parti(testo, nome)
    if not tipo and not commento:
        return ""
    e = lambda x: html.escape(x, quote=False)
    corpo = (f"<b>{e(tipo)}</b>" if tipo else "") + (" · " if tipo and commento else "") + (e(breve(commento, n) if n else commento))
    return f"<blockquote expandable>{corpo}</blockquote>"


LIMITE = 3900          # un messaggio Telegram è di 4096 caratteri: un margine per le entità


def entro(costruisci) -> str:
    """costruisci(n) dà il testo coi commenti interi (n=None) o tagliati a n caratteri: il primo che sta in un messaggio."""
    for n in (None, 220, 150, 100, 60):
        t = costruisci(n)
        if len(t) <= LIMITE:
            return t
    return t


def normale(testo: str) -> str:
    return re.sub(r"\s+", " ", (testo or "").replace(SEP, " ").replace("Not Specified", "")).strip()
