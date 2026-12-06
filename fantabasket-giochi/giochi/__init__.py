"""
I giochi di QF Games (v8.0.0, Luca 06/12: «questo è solo uno dei giochi e nel bot sia chiaro fin da subito»).
Ogni gioco è un modulo in questa cartella con NOME, EMOJI, DESCRIZIONE, MODI ({id: etichetta}) e le sue funzioni;
il menu (/giochi), le schede e le classifiche li prendono da qui. Un gioco nuovo = un modulo e una riga in GIOCHI.
"""
from giochi import hol

GIOCHI = {hol.GIOCO: hol}


def gioco(gid: str):
    return GIOCHI.get(gid)
