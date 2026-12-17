import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
# v7.5.0 (Luca, 10/11): /giocatori, la ricerca coi filtri (shared/elenco_giocatori.py), in loucabot e nel bot principale.
# Gira dopo le prove di loucabot (le tabelle nba_*): giocatori «Elenco *», atleti «eg*».
import asyncio, types
from datetime import datetime, timedelta, timezone
import database as db
import settings
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
from shared import elenco_giocatori as EG
import handlers.lega as LG
import comandi

S = settings.stagione_corrente()
SB = str(int(S) + 1)


def pulizia():
    db._q("DELETE FROM nba_infortuni WHERE atleta LIKE 'eg%%'"); db._q("DELETE FROM nba_tabellini WHERE atleta LIKE 'eg%%'")
    db._q("DELETE FROM nba_partite WHERE espn_id LIKE 'eg%%'"); db._q("DELETE FROM nba_atleti WHERE atleta LIKE 'eg%%'")
    db._q("DELETE FROM bref_stats WHERE nome_bref LIKE 'Elenco %%'")
    for r in db._q("SELECT id FROM giocatori WHERE nome_common LIKE 'Elenco %%'", many=True) or []:
        for t in ("cambi_ruolo", "posizioni_eleggibili", "rookie", "transazioni", "contratti"):
            db._q(f"DELETE FROM {t} WHERE giocatore_id = %s", (r["id"],))
        db._q("DELETE FROM giocatori WHERE id = %s", (r["id"],))


pulizia()
# tutti gli altri giocatori delle prove non devono disturbare: si filtra sempre per nome «Elenco»
gid = {}
for nome, espn, nba in (("Elenco Centro Firmato", "eg1", "DEN"), ("Elenco Guardia Fa", "eg2", "LAL"),
                        ("Elenco Ala Diritti", "eg3", "BOS"), ("Elenco Fa Panchina", "eg4", None),
                        ("Elenco Fa Mai Giocato", "eg5", "LAL"), ("Elenco Senza Espn", None, None),
                        ("Elenco Jokić Accento", "eg7", "DEN")):
    gid[nome] = db._qval("INSERT INTO giocatori (nome_bref, nome_common, nome_norm, espn_id) VALUES (%s, %s, %s, %s) RETURNING id",
                         (nome, nome, nome.lower(), espn))
    if nba:
        db._q("INSERT INTO nba_atleti (atleta, nome, squadra) VALUES (%s, %s, %s)", (espn, nome, nba))
for nome, pos in (("Elenco Centro Firmato", "C,PF"), ("Elenco Guardia Fa", "PG,SG"), ("Elenco Ala Diritti", "SF"),
                  ("Elenco Fa Panchina", "C"), ("Elenco Jokić Accento", "C")):
    db._q("INSERT INTO posizioni_eleggibili (giocatore_id, posizioni, fonte) VALUES (%s, %s, 'prova')", (gid[nome], pos))
db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) VALUES (%s, 'team01', 30, 3, %s, 'normale', TRUE)",
      (gid["Elenco Centro Firmato"], S))
db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo, attivo) VALUES (%s, 'team02', 4, 1, %s, 'rookie', TRUE)",
      (gid["Elenco Jokić Accento"], S))
db._q("INSERT INTO cambi_ruolo (giocatore_id, team_id, ruolo_da, ruolo_a, stagione, tipo) VALUES (%s, 'team01', NULL, 'C', %s, 'iniziale')",
      (gid["Elenco Centro Firmato"], S))
db._q("INSERT INTO rookie (giocatore_id, team_id, round, pick_numero, anno_draft) VALUES (%s, 'team03', 1, 5, %s)", (gid["Elenco Ala Diritti"], S))

# tabellini della stagione: firmato 7 partite (le ultime 5 più alte), guardia FA 3, ala 2, panchina 1 (e uno 0 con 0 minuti, che non conta)
ora = datetime.now(timezone.utc)
for i in range(7):
    db._q("INSERT INTO nba_partite (espn_id, stagione, tipo, data_et, inizio, casa, trasferta, stato) VALUES (%s, %s, 2, %s, %s, 'DEN', 'LAL', 'STATUS_FINAL')",
          (f"eg_p{i}", S, (ora - timedelta(days=10 - i)).date(), ora - timedelta(days=10 - i)))
fp = {"eg1": [20, 20, 40, 40, 40, 40, 40], "eg2": [30, 31, 32], "eg3": [10, 12], "eg4": [5, 0], "eg7": [25, 25, 25]}
for a, punti in fp.items():
    for i, p in enumerate(punti):
        db._q("INSERT INTO nba_tabellini (partita, atleta, nome, squadra, giocato, minuti, pts, fp) VALUES (%s, %s, %s, 'DEN', TRUE, %s, 10, %s)",
              (f"eg_p{i}", a, a, 0 if (a == "eg4" and i == 1) else 32 if a == "eg2" else 20, p))
db._q("INSERT INTO nba_infortuni (giorno, atleta, nome, squadra, stato, dettaglio, preso) VALUES (%s, 'eg2', 'x', 'LAL', 'Out', 'Caviglia', %s)",
      (ora.date(), ora + timedelta(days=3650)))
# Basketball-Reference: chi non è su ESPN (stagione in corso) e una stagione passata
z = ", fga, fgm, ftm, fta, fg3m, orb, drb, ast, stl, blk, tov"
db._q(f"INSERT INTO bref_stats (stagione, nome_bref, team, g, pts{z}) VALUES (%s, 'Elenco Senza Espn', 'MIA', 12, 36, 0,0,0,0,0,0,0,0,0,0,0)", (SB,))
db._q(f"INSERT INTO bref_stats (stagione, nome_bref, team, g, pts{z}) VALUES ('2025', 'Elenco Centro Firmato', 'DEN', 70, 60, 0,0,0,0,0,0,0,0,0,0,0)")
db._q(f"INSERT INTO bref_stats (stagione, nome_bref, team, g, pts{z}) VALUES ('2025', 'Elenco Fa Panchina', 'DEN', 10, 8, 0,0,0,0,0,0,0,0,0,0,0)")
# la stessa stagione scaricata due volte: vale l'ultima
db._q(f"INSERT INTO bref_stats (timestamp, stagione, nome_bref, team, g, pts{z}) VALUES (NOW() - INTERVAL '1 day', '2025', 'Elenco Guardia Fa', 'LAL', 30, 20, 0,0,0,0,0,0,0,0,0,0,0)")
db._q(f"INSERT INTO bref_stats (stagione, nome_bref, team, g, pts{z}) VALUES ('2025', 'Elenco Guardia Fa', 'LAL', 60, 50, 0,0,0,0,0,0,0,0,0,0,0)")


def risp(testo):
    return EG.risposta("nome:^Elenco " + testo)


def righe(testo):
    r = risp(testo)
    return [x for p in r.get("pagine", []) for x in p["righe"]]


def nomi(testo):
    return [x["nome"] for x in righe(testo)]


def riga(testo, nome):
    return next(x for x in righe(testo) if x["nome"] == nome)


# la foto ESPN di uno (le scarica loucabot): nell'immagine il percorso, gli altri le iniziali
import tempfile
from PIL import Image
_os.environ["FOTO_DIR"] = tempfile.mkdtemp()
Image.new("RGBA", (350, 254), (120, 80, 200, 255)).save(_os.path.join(_os.environ["FOTO_DIR"], "eg1.png"))

# tutti: firmati e diritti sempre, i FA solo se hanno giocato; ordine per media
n = nomi("")
ok(n == ["Elenco Centro Firmato", "Elenco Guardia Fa", "Elenco Jokić Accento", "Elenco Senza Espn", "Elenco Ala Diritti", "Elenco Fa Panchina"],
   "tutti, per media; il FA che non ha mai giocato no: " + str(n))
c = riga("", "Elenco Centro Firmato")
ok(c["nba"] == "DEN" and c["media"] == "34,29" and c["sotto_media"] == "7 G · 20,0 min" and c["sotto_media2"] == "ult. 5: 40,00"
   and c["pos"] == "PF,C", "media ESPN, partite, minuti (v7.52.0), ultime 5 sotto, posizioni " + str(c))
ok(c["stato"] == "firmati" and c["squadra"] == "Alfa" and c["contratto"] == "30M × 3 anni · ruolo C" and c["colore"].startswith("#"),
   "firmato: squadra col suo colore, contratto e ruolo")
ok(c["foto"] and c["foto"].endswith("eg1.png") and riga("", "Elenco Guardia Fa")["foto"] is None
   and riga("", "Elenco Guardia Fa")["iniziali"] == "EG", "la foto ESPN, se no le iniziali")
ok(riga("", "Elenco Jokić Accento")["contratto"] == "4M × 1 anno (rookie)", "contratto rookie")
d = riga("", "Elenco Ala Diritti")
ok(d["stato"] == "diritti" and d["squadra"] == "diritti · Gamma", "diritti")
fa = riga("", "Elenco Fa Panchina")
ok(fa["stato"] == "fa" and fa["squadra"] == "FA" and fa["nba"] == "—" and fa["media"] == "5,00" and fa["sotto_media"] == "1 G · 20,0 min",
   "FA; uno 0 con 0 minuti non conta; senza squadra NBA il trattino")
ok(riga("", "Elenco Senza Espn")["media"] == "18,00", "chi non è su ESPN: la media di Basketball-Reference")
ok(riga("", "Elenco Guardia Fa")["inf"] == "Out", "l'infortunio dell'ultimo snapshot")

# i filtri
ok(nomi("fa") == ["Elenco Guardia Fa", "Elenco Senza Espn", "Elenco Fa Panchina"], "fa")
ok(nomi("stato:firmati") == ["Elenco Centro Firmato", "Elenco Jokić Accento"], "stato:firmati")
ok(nomi("diritti") == ["Elenco Ala Diritti"], "diritti")
ok(nomi("C") == ["Elenco Centro Firmato", "Elenco Jokić Accento", "Elenco Fa Panchina"], "un ruolo scritto da solo")
ok(nomi("g sf") == ["Elenco Guardia Fa", "Elenco Ala Diritti"], "G = PG o SG, più ruoli insieme")
ok(nomi("ruolo:PF") == ["Elenco Centro Firmato"], "ruolo:")
ok(nomi("nba:lal") == ["Elenco Guardia Fa"], "nba:")
ok(nomi("nba:no") == ["Elenco Senza Espn", "Elenco Fa Panchina"], "nba:no")
ok(nomi("squadra:Gamma") == ["Elenco Ala Diritti"], "squadra: anche i diritti")
ok(nomi("squadra:gamm") == ["Elenco Ala Diritti"], "squadra: anche scritta a metà")
ok(nomi("ruolo_squadra:C") == ["Elenco Centro Firmato"], "ruolo_squadra:")
ok(nomi("top:2") == ["Elenco Centro Firmato", "Elenco Guardia Fa"], "top:")
ok(nomi("min_g:3") == ["Elenco Centro Firmato", "Elenco Guardia Fa", "Elenco Jokić Accento", "Elenco Senza Espn"], "min_g:")
ok(nomi("costo:>10") == ["Elenco Centro Firmato"] and nomi("costo:1-5") == ["Elenco Jokić Accento"], "costo: confronto e fascia")
ok(nomi("anni:1") == ["Elenco Jokić Accento"], "anni:")
_dsc = lambda t: EG.descrizione(EG.leggi(t, int(S)), int(S))
ok(_dsc("anni:4") == "4 anni di contratto" and _dsc("anni:1") == "1 anno di contratto" and _dsc("anni:>=2") == "anni di contratto ≥ 2"
   and _dsc("costo:<=10") == "costo ≤ 10M" and _dsc("costo:5-10") == "costo 5-10M" and _dsc("costo:30") == "costo 30M",
   "v7.42.1a: costo e anni detti nell'intestazione (prima «filtrati»)")
ok(nomi("infortunati:no") == ["Elenco Centro Firmato", "Elenco Jokić Accento", "Elenco Senza Espn", "Elenco Ala Diritti", "Elenco Fa Panchina"],
   "infortunati:no")
ok(nomi("ordina:costo")[:2] == ["Elenco Centro Firmato", "Elenco Jokić Accento"], "ordina:costo")
ok(nomi("ordina:ultime5")[0] == "Elenco Centro Firmato", "ordina:ultime5 (chi non ne ha 5: la media)")
# v8.30.0 (Luca, 15/12): ultime:N (le partite giocate, le assenze non pesano), media_ultime:, ordina:ultime; N al massimo
# le partite di chi ne ha giocate di più (qui 7)
ok(riga("ultime:6", "Elenco Centro Firmato")["sotto_media2"] == "ult. 6: 36,67" and riga("ultime:2", "Elenco Guardia Fa")["sotto_media2"] == "ult. 2: 31,50"
   and riga("ultime:3", "Elenco Guardia Fa")["sotto_media2"] == "", "ultime:N: la media delle ultime N; chi ne ha N o meno no")
_r20 = EG.risposta("ultime:20")
ok(all(x["sotto_media2"] == "" for p in _r20["pagine"] for x in p["righe"]) and "ultime 7 (il massimo di partite finora)" in _r20["didascalia"]
   and "| Ult. 7 |" in _r20["md"], "ultime:20 con al massimo 7 partite giocate: si usa 7, e lo dice")
ok(nomi("ultime:5 media_ultime:35+") == ["Elenco Centro Firmato"] and nomi("ultime:2 mu:31+") == ["Elenco Centro Firmato", "Elenco Guardia Fa"],
   "media_ultime: sulla media delle ultime N")
ok(nomi("ultime:5 media_ultime:31-31") == ["Elenco Guardia Fa"], "media_ultime: chi non ha N partite usa la media (Guardia, 3 partite: 31)")
ok(nomi("ultime:2 ordina:ultime")[:2] == ["Elenco Centro Firmato", "Elenco Guardia Fa"] and nomi("ordina:ultime+")[-1] == "Elenco Centro Firmato",
   "ordina:ultime, anche crescente")
ok("ultime 6" in _dsc("ultime:6") and "media ult. ≥ 30" in _dsc("ultime:6 media_ultime:30+") and "per ultime 6" in _dsc("ultime:6 ordina:ultime")
   and "ignorato" in EG.descrizione(EG.leggi("ultime:6 anno:2025", int(S)), int(S)), "nell'intestazione; con anno: ignorato")
for _t in ("ultime:0", "ultime:x", "media_ultime:abc"):
    try:
        EG.leggi(_t, int(S)); ok(False, f"{_t}: errore")
    except EG.Errore:
        ok(True, f"{_t}: errore")
ok("| Ult. 5 |" in EG.risposta("")["md"] and riga("", "Elenco Centro Firmato")["sotto_media2"] == "ult. 5: 40,00", "senza ultime: le ultime 5 come prima")
_n = lambda t: [x["nome"] for p in EG.risposta(t).get("pagine", []) for x in p["righe"]]
ok(_n("nome:jokic") == ["Elenco Jokić Accento"], "regex: accenti indifferenti")
ok(_n("nome:^ELENCO.*panchina$") == ["Elenco Fa Panchina"], "regex: maiuscole indifferenti")
ok(nomi("guardia") == ["Elenco Guardia Fa"], "le parole da sole cercano nel nome")
ok(nomi("C fa top:1") == ["Elenco Fa Panchina"], "i filtri si combinano")
# v7.5.2: più valori dello stesso filtro in «o», filtri diversi in «e»
ok(nomi("fa diritti") == ["Elenco Guardia Fa", "Elenco Senza Espn", "Elenco Ala Diritti", "Elenco Fa Panchina"], "fa diritti: l'uno o l'altro")
ok(nomi("stato:firmati,diritti") == ["Elenco Centro Firmato", "Elenco Jokić Accento", "Elenco Ala Diritti"], "stato:firmati,diritti")
ok(nomi("firmati tutti") == nomi(""), "tutti = nessun filtro sullo stato")
ok(nomi("nba:lal nba:bos") == ["Elenco Guardia Fa", "Elenco Ala Diritti"] and nomi("nba:lal,bos") == nomi("nba:lal nba:bos"), "nba: più squadre")
ok(nomi("nba:no,bos") == ["Elenco Senza Espn", "Elenco Ala Diritti", "Elenco Fa Panchina"], "nba:no con una squadra")
ok(nomi("squadra:Alfa,Gamma") == ["Elenco Centro Firmato", "Elenco Ala Diritti"] and nomi('squadra:Alfa squadra:Gamma') == nomi("squadra:Alfa,Gamma"),
   "squadra: più squadre")
ok(nomi("fa firmati C") == ["Elenco Centro Firmato", "Elenco Jokić Accento", "Elenco Fa Panchina"], "o nello stesso filtro, e tra filtri diversi")
ok(" o " in risp("fa firmati")["pagine"][0]["filtri"], "intestazione: «firmati o FA»")
# v7.8.0 (Luca, 14/11): negazioni con «-» e gruppi in «o» con «|» (o «oppure»); il nome «Elenco» in ogni gruppo
_ng = lambda t: nomi(t.replace(" | ", " | nome:^Elenco ").replace(" oppure ", " oppure nome:^Elenco "))
ok(nomi("-C") == ["Elenco Guardia Fa", "Elenco Senza Espn", "Elenco Ala Diritti"], "-C: chi non è centro")
ok(nomi("-fa -diritti") == ["Elenco Centro Firmato", "Elenco Jokić Accento"], "più negazioni insieme")
ok(nomi("-nba:LAL fa") == ["Elenco Senza Espn", "Elenco Fa Panchina"], "negazione e filtro insieme")
ok(_ng("C firmati | diritti") == ["Elenco Centro Firmato", "Elenco Jokić Accento", "Elenco Ala Diritti"], "| : due gruppi in «o»")
ok(_ng("C firmati oppure diritti") == _ng("C firmati | diritti"), "«oppure» come «|»")
_x = _ng("C -firmati | SF")
ok(_x == ["Elenco Ala Diritti", "Elenco Fa Panchina"], f"negazione dentro un gruppo, poi un altro gruppo {_x}")
ok(_ng("fa | diritti top:2") == ["Elenco Guardia Fa", "Elenco Senza Espn"], "top vale per tutti i gruppi")
_rf = risp("C -firmati | nome:^Elenco SF")["pagine"][0]["filtri"]
ok(_rf == "C · nome ~ ^Elenco · non firmati | SF · nome ~ ^Elenco", f"intestazione dei gruppi e delle negazioni {_rf!r}")
ok("va tra due gruppi" in EG.risposta("C |")["testo"] and "si nega un filtro" in EG.risposta("- C -top:3")["testo"],
   "| senza un gruppo dopo, negazione di un'opzione: errore")

# stagione passata: solo chi ha giocato, dalla riga più recente di bref; il contratto è quello di oggi
r = risp("anno:2024")
g = riga("anno:2024", "Elenco Guardia Fa")
ok(nomi("anno:2024") == ["Elenco Centro Firmato", "Elenco Guardia Fa", "Elenco Fa Panchina"] and r["pagine"][0]["stagione"] == "2024-25"
   and g["media"] == "25,00" and g["sotto_media"] == "60 G" and riga("anno:2024", "Elenco Centro Firmato")["squadra"] == "Alfa"
   and "Basketball-Reference" in r["pagine"][0]["fonte"], "anno:2024: Basketball-Reference, la riga più recente, contratto di oggi")

# errori e aiuto: testo
ok(EG.risposta("pippo:1")["testo"].startswith("⚠️ Filtro sconosciuto"), "filtro sconosciuto")
ok("non valida" in EG.risposta("nome:(")["testo"], "regex non valida")
ok("PG, SG, SF, PF, C" in EG.risposta("ruolo:X")["testo"], "ruolo sbagliato")
ok("dal 1979" in EG.risposta("anno:1900")["testo"], "anno fuori dai limiti")
ok("costo:&lt;10" in EG.risposta("aiuto")["testo"], "aiuto")
ok("Nessun giocatore" in EG.risposta("nome:^Nessunoconquestonome$")["testo"], "nessun risultato")
ok(EG.leggi('squadra:"Alfa" nome:"^Elenco C"', int(S))["squadra"][0]["id"] == "team01", "valori tra virgolette")
# v7.27.0 (Luca, 23/11): il filtro sulla fantamedia
_fm = lambda t, v: all(fn(v) for fn, _ in EG.leggi(t, int(S))["media"])
ok(_fm("media:30+", 30) and not _fm("media:30+", 29.9) and _fm("media:20-", 20) and not _fm("media:20-", 20.5)
   and _fm("media:20+ and media:30-", 25) and not _fm("media:20+ and media:30-", 31) and _fm("media:>=10", 12) and _fm("media:20-30", 21),
   "media:30+ (almeno), media:20- (al massimo), «and» per stare in mezzo, e le forme di costo")
ok(EG.descrizione(EG.leggi("media:20+ and media:30-", int(S)), int(S)) == "media ≥ 20 e media ≤ 30", "intestazione del filtro sulla media")
_x = {"id": 1, "nome": "X", "pos": [], "nba": "LAL", "contratto": None, "diritti": None, "g": 5, "inf": None, "anni": None, "media": 25.0}
ok(EG._passa(_x, EG.leggi("media:20+ and media:30-", int(S)), set()) and not EG._passa({**_x, "media": None}, EG.leggi("media:20+", int(S)), set()),
   "il filtro sui giocatori (senza media: fuori)")
# v7.41.0 (Luca, 28/11): il filtro sul minutaggio (minuti a partita), come la media; ordina:minuti
ok(nomi("minuti:30+") == ["Elenco Guardia Fa"] and "Elenco Guardia Fa" not in nomi("minuti:25-")
   and nomi("ordina:minuti")[0] == "Elenco Guardia Fa", f"minuti:30+, minuti:25-, ordina:minuti ({nomi('minuti:30+')})")
ok(EG.descrizione(EG.leggi("minuti:20-30", int(S)), int(S)) == "min 20-30" and "minuti:25+" in EG.risposta("aiuto")["testo"],
   "intestazione e aiuto del filtro sui minuti")

# l'immagine, la didascalia e il file .md con tutti
r = risp("")
p0 = r["pagine"][0]
ok(len(r["pagine"]) == 1 and p0["da"] == 1 and p0["a"] == 6 and p0["tot"] == 6 and p0["pagine"] == 1
   and r["didascalia"].startswith("🏀 Giocatori · ") and r["didascalia"].endswith(" · 6"), "una pagina, didascalia " + r["didascalia"])
png = EG.immagine(p0)
ok(png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 20000, "l'immagine (Typst)")
ok(r["nome"].endswith(".md") and "| # | Giocatore | NBA | Pos. | Media | G | Min | Ult. 5 | Fantabasket | Draft | Status |" in r["md"]
   and "| Elenco Fa Panchina | — | C | 5,00 | 1 | 20,0 | — | FA | — |" in r["md"] and "| Alfa · 30M × 3 anni · ruolo C |" in r["md"]
   and "diritti di Gamma" in r["md"], "il file markdown\n" + r["md"][:500])
# più di 25: un album; oltre le 10 immagini solo nel file
_pi, _mi = EG.PER_IMMAGINE, EG.MAX_IMMAGINI
EG.PER_IMMAGINE, EG.MAX_IMMAGINI = 2, 2
r = risp("")
EG.PER_IMMAGINE, EG.MAX_IMMAGINI = _pi, _mi
ok(len(r["pagine"]) == 2 and [p["da"] for p in r["pagine"]] == [1, 3] and r["pagine"][1]["a"] == 4 and r["pagine"][1]["pagine"] == 2
   and r["pagine"][1]["righe"][0]["n"] == 3 and "nelle immagini i primi 4" in r["didascalia"] and r["md"].count("| Elenco") == 6,
   "album: le immagini a gruppi, oltre il limite solo nel file")

# il comando: immagine (o album) e sotto il file; errori in testo
out = []
class M:
    text = "/giocatori nome:^Elenco fa"
    async def reply_text(s, t, **k): out.append(("t", t))
    async def reply_photo(s, photo=None, caption=None, **k): out.append(("f", caption))
    async def reply_media_group(s, media, **k): out.append(("a", len(media)))
    async def reply_document(s, document=None, filename=None, **k): out.append(("d", filename))
asyncio.run(EG.cmd_giocatori(types.SimpleNamespace(effective_message=M()), types.SimpleNamespace(args=[])))
ok([k for k, _ in out] == ["f", "d"] and "FA" in out[0][1] and out[1][1].endswith(".md"), "/giocatori: l'immagine e il file " + str(out))
out.clear()
EG.PER_IMMAGINE = 2
asyncio.run(EG.cmd_giocatori(types.SimpleNamespace(effective_message=M()), types.SimpleNamespace(args=[])))
EG.PER_IMMAGINE = _pi
ok([k for k, _ in out] == ["a", "d"] and out[0][1] == 2, "/giocatori: l'album e il file " + str(out))
out.clear()
M.text = "/giocatori pippo:1"
asyncio.run(EG.cmd_giocatori(types.SimpleNamespace(effective_message=M()), types.SimpleNamespace(args=[])))
ok([k for k, _ in out] == ["t"], "/giocatori: gli errori in testo")

# nel bot principale solo in privato, nel menu in privato e non nei gruppi
hs = {next(iter(h.commands)): h for h in LG.get_handlers() if hasattr(h, "commands")}
ok("giocatori" in hs and "PRIVATE" in str(hs["giocatori"].filters).upper(), "bot principale: /giocatori solo in privato")
# v7.9.6 (Luca, 15/11): i FA con la regola della lista FA: anche chi ha giocato la stagione prima (fino allo switch del
# 70%), nessuno che non gioca da più di una stagione
from shared import lista_fa as LF
_prima = str(int(S))                                   # bref: la stagione prima di quella in corso (SB = S + 1)
ok("Elenco Fa Mai Giocato" not in nomi("fa"), "FA senza partite nelle ultime due stagioni: fuori")
db._q(f"INSERT INTO bref_stats (stagione, nome_bref, team, g, pts{z}) VALUES (%s, 'Elenco Fa Mai Giocato', 'LAL', 40, 30, 0,0,0,0,0,0,0,0,0,0,0)", (_prima,))
_sw = LF.switch_fatto(db._q, S)
ok(("Elenco Fa Mai Giocato" in nomi("fa")) == (not _sw),
   f"FA che ha giocato la stagione prima: dentro prima dello switch (switch fatto: {_sw})")
db._q("DELETE FROM bref_stats WHERE nome_bref = 'Elenco Fa Mai Giocato'")
ok("Elenco Fa Mai Giocato" not in nomi("fa"), "e di nuovo fuori senza la riga")

# v7.9.2 (Luca, 14/11): filtro rookie (solo i firmati col contratto rookie) e il draft in /player
ok(nomi("rookie") == ["Elenco Jokić Accento"] and nomi("firmati -rookie") == ["Elenco Centro Firmato"]
   and "Elenco Ala Diritti" not in nomi("rookie"), "rookie: solo i firmati col contratto rookie; -rookie gli altri")
from shared import giocatore as GG
db._q("DELETE FROM pick WHERE anno = %s AND numero_scelta IN (5, 7)", (S,))
db._q("INSERT INTO rookie (giocatore_id, team_id, round, pick_numero, anno_draft, anno_firma, firmato) VALUES (%s, 'team02', 1, 7, %s, %s, TRUE)",
      (gid["Elenco Jokić Accento"], str(int(S) - 1), str(int(S) - 1)))
db._q("INSERT INTO pick (proprietario_orig, proprietario_att, anno, round, scattata, numero_scelta) VALUES ('team04', 'team02', %s, 1, TRUE, 7)",
      (str(int(S) - 1),))
dr = GG.draft(gid["Elenco Jokić Accento"], S, True)
ok(dr == f"Draft {int(S) - 1} · 1° giro, pick 7 · scelto da Beta con la pick di Delta · scala: II anno su IV", f"draft del rookie firmato: {dr}")
dd = GG.draft(gid["Elenco Ala Diritti"], S, False)
ok(dd == f"Draft {S} · 1° giro, pick 5", f"draft dei diritti, senza la pick nella tabella: niente «scelto da» ({dd})")
ok(GG.draft(gid["Elenco Centro Firmato"], S, True) == "", "chi non è nella tabella rookie: niente")
# v7.52.0 (Luca, 06/12): pick: e draft: (rookie, diritti e chi ha già il contratto normale), il draft nell'immagine e nel .md
db._q("INSERT INTO rookie (giocatore_id, team_id, round, pick_numero, anno_draft, anno_firma, firmato) VALUES (%s, 'team01', 2, 30, %s, %s, TRUE)",
      (gid["Elenco Centro Firmato"], str(int(S) - 3), str(int(S) - 3)))
ok(nomi("pick:1-10") == ["Elenco Jokić Accento", "Elenco Ala Diritti"] and nomi("pick:20+") == ["Elenco Centro Firmato"]
   and nomi("pick:6-") == ["Elenco Ala Diritti"], f"pick: intervallo, almeno, al massimo, anche il contratto normale dopo il rookie ({nomi('pick:1-10')})")
ok(nomi(f"draft:{S}") == ["Elenco Ala Diritti"] and nomi(f"draft:{int(S) - 1}+") == ["Elenco Jokić Accento", "Elenco Ala Diritti"]
   and nomi(f"draft:{int(S) - 2}-") == ["Elenco Centro Firmato"] and "Elenco Centro Firmato" not in nomi("rookie"),
   "draft: l'anno, + e -; chi ha il contratto normale non rientra in rookie")
ok(EG.descrizione(EG.leggi(f"pick:1-15 draft:{S}+", int(S)), int(S)) == f"pick 1-15 · draft ≥ {S}"
   and "pick:1-15" in EG.risposta("aiuto")["testo"] and "draft:2025" in EG.risposta("aiuto")["testo"], "intestazione e aiuto di pick: e draft:")
ok(riga("", "Elenco Centro Firmato")["draft"] == f"draft {int(S) - 3} · pick 30 (2° giro)"
   and riga("", "Elenco Ala Diritti")["draft"] == f"draft {S} · pick 5 (1° giro)" and riga("", "Elenco Guardia Fa")["draft"] == "",
   "il draft sotto il contratto: contratto normale, diritti; chi non è stato scelto niente")
_rm = EG.risposta("pick:1-40")
ok(f"| draft {int(S) - 3} · pick 30 (2° giro)".replace("draft ", "") in _rm["md"] and "| Draft |" in _rm["md"], "il draft nel file .md")
_w = EG.dati(int(S), int(S))
_x = next(x for x in _w if x["nome"] == "Elenco Guardia Fa")
ok(EG.riga_immagine(1, _x, {_x["id"]})["nome"] == "👁 Elenco Guardia Fa" and EG.riga_immagine(1, _x)["nome"] == "Elenco Guardia Fa",
   "👁 accanto a chi è nella watchlist di chi chiede, se no niente")
_ib = EG.immagine(EG.pagine_immagini(EG.filtra(_w, EG.leggi("pick:1-40", int(S)), int(S)), EG.leggi("pick:1-40", int(S)), int(S), {_x["id"]})[0])
ok(_ib[:4] == b"\x89PNG", "l'immagine coi minuti, le ultime 5 sotto e il draft")
if _os_g := __import__("os").environ.get("GIOCATORI_PNG"): open(_os_g, "wb").write(_ib)
from shared import giocatori_build as GB
_sd = GB.nuovo(1)
for d in ("gb:n:pick:15-", "gb:n:pick:5+", "gb:c:draft", f"gb:n:draft:{int(S)}+"):
    GB.premi(_sd, d)
ok(GB.testo(_sd) == f"pick:15- pick:5+ draft:{int(S)}+" and EG.leggi(GB.testo(_sd), int(S))["pick"],
   f"builder: pick e anno del draft ({GB.testo(_sd)!r})")
_dj = GG.dati_scheda(gid["Elenco Jokić Accento"])
_da = GG.dati_scheda(gid["Elenco Ala Diritti"])
ok(_dj["fanta"]["importo"] == "4M" and _dj["fanta"]["anni"] == "×1" and "fino al" in _dj["fanta"]["contratto_sotto"]
   and "rookie" in _dj["fanta"]["contratto_sotto"] and "importo" not in _da["fanta"],
   f"v7.16.0: in /player la bolla del contratto (importo e anni) e il resto accanto; i diritti in testo ({_dj['fanta']})")
ok(_dj["fanta"]["draft"] == dr and _da["fanta"]["draft"] == dd and dr in GG.scheda(gid["Elenco Jokić Accento"])
   and GG.immagine_scheda(_dj)[:4] == b"\x89PNG", "/player: il draft nell'immagine e nel testo")
if _os.environ.get("PLAYER_PNG"):
    open(_os.environ["PLAYER_PNG"], "wb").write(GG.immagine_scheda(_dj)); open(_os.environ["PLAYER_PNG"] + "2.png", "wb").write(GG.immagine_scheda(_da))
db._q("DELETE FROM pick WHERE anno = %s AND numero_scelta = 7 AND proprietario_orig = 'team04'", (str(int(S) - 1),))

# v7.42.0 (Luca, 28/11): ordina con + (crescente) e - (decrescente, il default); la ricerca da ricopiare
_dec, _cre = nomi("ordina:media"), nomi("ordina:media+")
ok(_dec == nomi("ordina:media-") == nomi("") and _cre == list(reversed(_dec)), f"ordina:media+ al contrario ({_cre})")
_x = [{"nome": "A", "media": None}, {"nome": "B", "media": 10.0}, {"nome": "C", "media": 20.0}]
ok([x["nome"] for x in EG._ordina(list(_x), EG.leggi("ordina:media+", int(S)))] == ["B", "C", "A"]
   and [x["nome"] for x in EG._ordina(list(_x), EG.leggi("ordina:media", int(S)))] == ["C", "B", "A"], "chi non ha il valore resta in fondo, nei due versi")
ok(nomi("ordina:costo+")[:2] == ["Elenco Jokić Accento", "Elenco Centro Firmato"] and nomi("ordina:nome") == sorted(nomi("ordina:nome"))
   and nomi("ordina:nome-") == sorted(nomi("ordina:nome"), reverse=True), "ordina:costo+ dal più basso, nome A-Z, nome- Z-A")
ok("ordina:costo+" in EG.risposta("aiuto")["testo"] and "con + (crescente)" in EG.risposta("ordina:media*")["testo"]
   and EG.descrizione(EG.leggi("top:5 ordina:minuti+", int(S)), int(S)) == "top 5 per minuti crescente"
   and EG.descrizione(EG.leggi("ordina:nome-", int(S)), int(S)) == "per nome Z-A", "aiuto, errore e intestazione dell'ordine")

ok(EG.query('nome:^Elenco squadra:"Los Tizi"  fa|C') == '/giocatori nome:^Elenco squadra:"Los Tizi" fa|C'
   and EG.riga_query("costo:<10") == "🔁 <code>/giocatori costo:&lt;10</code>"
   and "🔁 <code>/giocatori nome:^Nessuno</code>" in EG.risposta("nome:^Nessuno")["testo"], "la ricerca riscritta, anche senza risultati")
ok(EG.leggi(EG.query('nome:^Elenco squadra:"Alfa Beta" -C')[len("/giocatori "):], int(S))["neg"][0]["ruoli"] == {"C"},
   "la ricerca riscritta si rilegge uguale")

# v7.42.0: /giocatori_build, la ricerca coi bottoni (shared/giocatori_build.py), in tutti i bot di /giocatori
from shared import giocatori_build as GB
st = GB.nuovo(7)
for d in ("gb:a:C", "gb:a:fa", "gb:neg", "gb:a:nba:LAL", "gb:n:media:20+", "gb:n:media:30-", "gb:n:media:25+", "gb:or", "gb:a:SF",
          "gb:n:costo:10-", "gb:n:anni:2", "gb:n:anni:1", "gb:a:infortunati:si", "gb:a:infortunati:no", "gb:o:costo", "gb:v:costo:+",
          "gb:t:10", "gb:y:2024"):
    GB.premi(st, d)
ok(GB.testo(st) == "C fa -nba:LAL media:30- media:25+ | SF costo:<=10 anni:1 infortunati:no ordina:costo+ top:10 anno:2024",
   f"builder: i filtri, la negazione, i gruppi, le soglie (la stessa direzione si sostituisce), l'ordine {GB.testo(st)!r}")
ok(EG.leggi(GB.testo(st), int(S))["gruppi"][1]["anni"] is not None, "builder: la ricerca si legge con /giocatori")
GB.premi(st, "gb:v:costo:-"); GB.premi(st, "gb:t:0"); GB.premi(st, "gb:y:" + str(int(S)))
ok(GB.testo(st).endswith("infortunati:no ordina:costo"), "builder: decrescente senza segno, «Tutti» e la stagione in corso tolgono l'opzione")
GB.premi(st, "gb:v:media:-")
ok("ordina" not in GB.testo(st), "builder: media decrescente è il default")
for _ in range(4):
    GB.premi(st, "gb:del")
ok(GB.testo(st) == "C fa -nba:LAL media:30- media:25+", f"builder: togli l'ultimo, anche il gruppo vuoto {GB.testo(st)!r}")
ok(GB.premi(GB.nuovo(1), "gb:or")[2] and GB.premi(st, "gb:x")[0] == "" and GB.premi(st, "gb:go")[0] == "go", "builder: oppure a vuoto no; le etichette; cerca")
_t, _kb = GB.schermata(st)
ok("<code>/giocatori C fa -nba:LAL media:30- media:25+</code>" in _t and _kb.inline_keyboard[-1][0].callback_data == "gb:go"
   and all(len(b.callback_data) <= 64 for v, a in (("home", ""), ("pos", ""), ("sit", ""), ("nba", ""), ("sq", ""), ("num", "media"),
           ("num", "anni"), ("inf", ""), ("ord", ""), ("verso", "nome"), ("top", ""), ("anno", ""))
           for r in GB.schermata(st, v, a)[1].inline_keyboard for b in r), "builder: le schermate, i bottoni nei 64 byte")
# v8.31.0 (Luca, 16/12): «🔥 Forma» nel builder: quante partite (ultime:N, per tutta la ricerca), la media in quelle
# (media_ultime:, nel gruppo), «Ultime N» in Ordina
_sf = GB.nuovo(1)
ok(GB.premi(_sf, "gb:forma")[0] == "forma" and "ultime <b>5</b>" in GB.schermata(_sf, "forma")[0], "Forma: parte da 5")
for d in ("gb:u:10", "gb:us:5", "gb:us:-1"):
    GB.premi(_sf, d)
_tf, _kf = GB.schermata(_sf, "forma")
ok(_sf["ultime"] == 14 and "ultime <b>14</b>" in _tf and any(b.text == "📈 Filtra la media nelle ultime 14" for r in _kf.inline_keyboard for b in r),
   "Forma: le già pronte e le frecce")
for d in ("gb:num:forma", "gb:n:forma:25+", "gb:a:C", "gb:o:ultime", "gb:v:ultime:-"):
    GB.premi(_sf, d)
ok(GB.testo(_sf) == "media_ultime:25+ C ordina:ultime ultime:14" and "Media nelle ultime 14 partite" in GB.schermata(_sf, "num", "forma")[0]
   and EG.leggi(GB.testo(_sf), int(S))["ultime"] == 14 and EG.leggi(GB.testo(_sf), int(S))["media_ultime"],
   f"Forma: la ricerca si legge con /giocatori {GB.testo(_sf)!r}")
ok(any(b.text == "Ultime 14" for r in GB.schermata(_sf, "ord")[1].inline_keyboard for b in r) and "Ultime 14" in GB.schermata(_sf, "verso", "ultime")[0]
   and any(b.text == "🔥 Forma · ultime 14" for r in GB.schermata(_sf)[1].inline_keyboard for b in r), "Ordina: «Ultime N» con l'N scelto")
_s0 = GB.nuovo(1); GB.premi(_s0, "gb:uk"); _s1 = GB.nuovo(1); GB.premi(_s1, "gb:num:forma")
ok(GB.testo(_s0) == "ultime:5" and _s1["ultime"] == 5 and GB.premi(GB.nuovo(1), "gb:us:-9")[0] == "forma", "solo la colonna; la media senza N: 5")
_s9 = GB.nuovo(1); GB.premi(_s9, "gb:us:-9")
ok(_s9["ultime"] == 1, "mai sotto 1")
for _ in range(3):
    GB.premi(_sf, "gb:del")
ok(GB.testo(_sf) == "ordina:ultime", f"togli l'ultimo: i filtri, poi ultime per prima tra le opzioni {GB.testo(_sf)!r}")
ok(all(len(b.callback_data) <= 64 for v, a_ in (("forma", ""), ("num", "forma"), ("numc", "forma"), ("verso", "ultime"))
       for r in GB.schermata(_sf, v, a_)[1].inline_keyboard for b in r), "Forma: bottoni nei 64 byte")
# v7.42.2 (Luca, 28/11): «Altro valore» parte da 10 e si cambia con le frecce; gli anni sono 1, 2, 3
_s3 = GB.nuovo(1)
for d in ("gb:s:media:5", "gb:s:media:5", "gb:s:media:-1", "gb:n:media:19+", "gb:s:costo:-5", "gb:s:costo:-5", "gb:s:costo:-5",
          "gb:n:costo:5+", "gb:n:costo:20-", "gb:n:partite:10+", "gb:n:anni:>=2"):
    _v = GB.premi(_s3, d)
ok(GB.testo(_s3) == "media:19+ costo:5-20 min_g:10 anni:>=2" and _s3["val"] == {"media": 19, "costo": 0},
   f"builder: le frecce (mai sotto 0), almeno e al massimo del costo fanno un intervallo {GB.testo(_s3)!r} {_s3['val']}")
ok(GB.premi(_s3, "gb:s:minuti:1")[:2] == ("numc", "minuti") and GB.premi(_s3, "gb:c:media")[:2] == ("numc", "media"),
   "builder: «Altro valore» e le frecce restano sulla schermata del numero")
# v7.42.3 (Luca, 28/11): le soglie già pronte e accanto «🎚 Altro valore» con le frecce
_km = GB.schermata(GB.nuovo(1), "num", "media")[1]
_bm = [b.callback_data for r in _km.inline_keyboard for b in r]
_tc, _kc = GB.schermata(GB.nuovo(1), "numc", "media")
_ta = [b.text for r in GB.schermata(GB.nuovo(1), "num", "anni")[1].inline_keyboard for b in r]
_tp = [b.text for r in GB.schermata(GB.nuovo(1), "num", "partite")[1].inline_keyboard for b in r]
ok("gb:n:media:20+" in _bm and "gb:n:media:30-" in _bm and "gb:c:media" in _bm
   and "<b>10</b>" in _tc and [b.callback_data for b in _kc.inline_keyboard[0]] == ["gb:s:media:-5", "gb:s:media:-1", "gb:s:media:1", "gb:s:media:5"]
   and [b.text for b in _kc.inline_keyboard[1]] == ["≥ almeno 10", "≤ al massimo 10"] and _kc.inline_keyboard[2][0].callback_data == "gb:num:media"
   and _ta[:3] == ["1", "2", "3"] and "4" not in _ta and "🎚 Altro valore" not in _ta and not any(t.startswith("≤") for t in _tp),
   "builder: soglie e «Altro valore» con le frecce; gli anni fino a 3; le partite solo «almeno»")
_sq = sorted(__import__("shared.lettura", fromlist=["x"]).squadre(), key=lambda t: t["nome"].lower())
_s2 = GB.nuovo(1); GB.premi(_s2, "gb:sq:" + str([t["id"] for t in _sq].index("team01")))
ok(GB.testo(_s2) == "squadra:Alfa" and GB.premi(_s2, "gb:sq:999")[2], "builder: la squadra del fantabasket")
# i gestori: il comando apre il messaggio, i bottoni lo aggiornano, cerca manda la risposta di /giocatori
fatti = []
class MB:
    message_id = 55
    chat = types.SimpleNamespace(type="private")
    async def reply_text(s, t, **k): fatti.append(("t", t, k.get("reply_markup"))); return s
    async def reply_photo(s, photo=None, caption=None, **k): fatti.append(("f", caption, None))
    async def reply_media_group(s, media, **k): fatti.append(("a", len(media), None))
    async def reply_document(s, document=None, filename=None, caption=None, **k): fatti.append(("d", caption, None))
_gh = [h for h in LG.get_handlers() if "giocatori_build" in getattr(h, "commands", ()) or getattr(getattr(h, "pattern", None), "pattern", "") == "^gb:"]
_ctx = types.SimpleNamespace(user_data={}, args=[])
_u = types.SimpleNamespace(effective_message=MB(), effective_user=types.SimpleNamespace(id=7), effective_chat=MB.chat)
asyncio.run(_gh[0].callback(_u, _ctx))
ok(fatti[-1][0] == "t" and "Costruisci la ricerca" in fatti[-1][1] and _ctx.user_data["gb"]["msg"] == 55
   and "PRIVATE" in str(_gh[0].filters).upper() and getattr(_gh[0].callback, "_solo_privato", False), "builder: il comando (solo in privato nel principale)")
class Q:
    def __init__(s, data, mid=55): s.data, s.message, s.from_user, s.risposte = data, MB(), types.SimpleNamespace(id=7), []; s.message.message_id = mid
    async def answer(s, t=None, **k): s.risposte.append(t)
    async def edit_message_text(s, t, **k): fatti.append(("e", t, k.get("reply_markup")))
for d in ("gb:a:nome:^Elenco", "gb:a:fa"):
    asyncio.run(_gh[1].callback(types.SimpleNamespace(callback_query=Q(d)), _ctx))
ok(fatti[-1][0] == "e" and "nome:^Elenco fa" in fatti[-1][1], "builder: i bottoni aggiornano il messaggio")
_q = Q("gb:a:C", mid=99)
asyncio.run(_gh[1].callback(types.SimpleNamespace(callback_query=_q), _ctx))
ok("scaduta" in (_q.risposte[-1] or "") and "C" not in GB.testo(_ctx.user_data["gb"]).split(), "builder: un messaggio vecchio (o di un altro) non tocca la ricerca")
fatti.clear()
asyncio.run(_gh[1].callback(types.SimpleNamespace(callback_query=Q("gb:go")), _ctx))
ok([k for k, *_ in fatti] == ["f", "d"] and fatti[1][1] == "🔁 <code>/giocatori nome:^Elenco fa</code>", f"builder: cerca, la risposta di /giocatori e la ricerca {fatti}")
_hl = {c for h in LG.get_handlers() for c in getattr(h, "commands", ())}
ok("giocatori_build" in _hl and any(getattr(h, "pattern", None) is not None and h.pattern.pattern == "^gb:" for h in LG.get_handlers()),
   "bot principale: /giocatori_build e i suoi bottoni")

li = comandi.liste_comandi(settings.fase())
ok({"giocatori", "giocatori_build"} <= {c.command for c in li["gm"]} and not {"giocatori", "giocatori_build"} & {c.command for c in li["group"]},
   "menu: in privato sì, nei gruppi no")

pulizia()
db._q("DELETE FROM nba_partite WHERE espn_id LIKE 'eg_%%'")
