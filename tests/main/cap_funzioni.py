import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.24.0 (dal mutation testing di shared/cap.py, Luca 12/12): le funzioni di cap.py una per una, con un `q` finto
che registra le domande e dà le risposte decise qui: anni residui (anche finiti e negativi), la tabella dei RFA
che manca o c'è (e una volta trovata non si richiede), il peso sul cap (pesa, non pesa, nessun contratto), la Cam
Thomas exception (con e senza, chiesta come riga sola), il peso in un'altra squadra per le trade (massimo tra il suo
e la Cam Thomas, 0 se non pesa) e il peso proprio."""
from shared import cap
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)


TUTTI = []                      # tenuti vivi: tabella_rfa ricorda per id(q), e un id liberato si riusa


class Q:
    """Un q finto: risponde con la prima risposta il cui pezzo di SQL compare nella domanda."""
    def __init__(self, risposte):
        self.risposte, self.domande = risposte, []
        TUTTI.append(self)

    def __call__(self, sql, params=None, one=False):
        self.domande.append((sql, params, one))
        for pezzo, r in self.risposte:
            if pezzo in sql:
                return r if one else ([r] if r else [])
        return None if one else []


# anni residui
c = {"anni_originali": 3, "stagione_firma": 2025}
ok([cap.anni_residui(c, s) for s in (2025, 2026, 2027, 2028, 2029)] == [3, 2, 1, 0, -1],
   "anni residui: 3, 2, 1, poi 0 (x0) e sotto zero")
ok(cap.anni_residui({"anni_originali": "2", "stagione_firma": "2026"}, "2027") == 1, "anche coi numeri scritti come testo")

# la tabella dei RFA
q = Q([("to_regclass", {"c": False})])
ok(cap.tabella_rfa(q) is False and cap.tabella_rfa(q) is False and len(q.domande) == 2, "rfa_dichiarati che manca: False, e si richiede")
ok(cap.sql_rfa(q) == cap._SQL_RFA_ASSENTE, "senza la tabella nessun x0 è RFA")
q = Q([("to_regclass", None)])
ok(cap.tabella_rfa(q) is False, "nessuna risposta: come se mancasse")
q = Q([("to_regclass", {"c": True})])
ok(cap.tabella_rfa(q) is True and cap.tabella_rfa(q) is True and len(q.domande) == 1, "rfa_dichiarati che c'è: True, chiesto una volta sola")
ok(cap.sql_rfa(q) == cap.SQL_RFA, "con la tabella la condizione vera")

# peso sul cap
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 37, "pesa": True})])
ok(cap.peso_cap(q, 5, 2026) == 37, "contratto che pesa: il suo importo")
ok(q.domande[-1][2] is True and q.domande[-1][1][-1] == 5, "chiesto come riga sola, per quel giocatore")
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 37, "pesa": False})])
ok(cap.peso_cap(q, 5, 2026) == 0, "contratto che non pesa (10-day, x0 non RFA): 0")
q = Q([("to_regclass", {"c": True})])
ok(cap.peso_cap(q, 5, 2026) == 0, "nessun contratto: 0")

# Cam Thomas exception
q = Q([("Cam Thomas", {"importo": 21})])
ok(cap.minimo_cam_thomas(q, 5, "team02") == 21 and q.domande[-1][2] is True, "Cam Thomas: il contratto fatto decadere, riga sola")
ok(q.domande[-1][1] == (5, "team02", None, None), "per quel giocatore e quella squadra, adesso")
q = Q([])
ok(cap.minimo_cam_thomas(q, 5, "team02") is None, "senza Cam Thomas: None")

# peso in un'altra squadra (trade) e peso proprio
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 15, "pesa": True}), ("Cam Thomas", {"importo": 21})])
ok(cap.peso_cap_in(q, 5, 2026, "team02") == 21, "nella squadra che gli ha fatto la Cam Thomas: il massimo (21 contro 15)")
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 30, "pesa": True}), ("Cam Thomas", {"importo": 21})])
ok(cap.peso_cap_in(q, 5, 2026, "team02") == 30, "se il suo è più alto, il suo")
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 30, "pesa": True})])
ok(cap.peso_cap_in(q, 5, 2026, "team02") == 30, "senza Cam Thomas: il suo")
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 30, "pesa": False}), ("Cam Thomas", {"importo": 21})])
ok(cap.peso_cap_in(q, 5, 2026, "team02") == 0, "se non pesa, 0 anche con la Cam Thomas")
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 0, "pesa": True}), ("Cam Thomas", {"importo": 21})])
ok(cap.peso_cap_in(q, 5, 2026, "team02") == 0, "peso proprio 0: 0")
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 12, "pesa": True})])
ok(cap.peso_proprio(q, 5, 2026) == 12 and q.domande[-1][2] is True, "peso proprio: il contratto suo, riga sola")
q = Q([("to_regclass", {"c": True}), ("AS imp", {"imp": 12, "pesa": False})])
ok(cap.peso_proprio(q, 5, 2026) == 0, "peso proprio che non pesa: 0")
