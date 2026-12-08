import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
"""v8.7.0: il bot principale e le aste in Postgres. Il backup (db/aste.db ricreato da Postgres), i controlli di
/salute (aste scadute, firme senza movimento) e il 10-day (asta in corso) leggono da Postgres quando le aste ci sono,
dal vecchio file quando il bot aste non è ancora passato (deploy a metà: tabelle vuote e file pieno = vale il file)."""
import io, os, sqlite3, tempfile, zipfile
from datetime import datetime, timedelta, timezone
import database as db
import scheduler as SC
from handlers import salute as SA
from handlers import dieci_giorni as T
from shared import aste_sqlite as AS
db.init_db(); db.migrate_db()
ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
voci = lambda f: [x["liv"] + " " + x["testo"] for x in f()]

def drop():
    db._q("DROP TABLE IF EXISTS aste_watch, aste_contratti, aste_offerte, aste CASCADE")

def fonte(p):
    with db.get_conn() as c:
        with c.cursor() as cur:
            return AS.fonte(cur, p)

d = tempfile.mkdtemp(); file_ = os.path.join(d, "aste.db"); manca = os.path.join(d, "non_esiste.db")
con = sqlite3.connect(file_); con.executescript(AS.SCHEMA_SQLITE)
ora = datetime.now(timezone.utc)
con.execute("INSERT INTO aste (tipo, giocatore, stato, creata_at, scade_at) VALUES ('FA', 'Nel File', 'APERTA', ?, ?)",
            (ora.isoformat(), (ora - timedelta(hours=2)).isoformat()))
con.commit(); con.close()

drop()
ok(fonte(file_) == "file" and fonte(manca) is None, "prima del bot aste nuovo: le aste dal file (o nessuna)")
with db.get_conn() as c:
    with c.cursor() as cur:
        AS.crea_pg(cur)
ok(fonte(file_) == "file", "tabelle create ma ancora vuote e file pieno (import non ancora fatto): vale il file")
ok(fonte(manca) == "pg", "tabelle vuote e niente file: Postgres")
gid = db._qval("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES ('Asta Pg', 'Asta Pg', 'asta pg') RETURNING id")
db._q("INSERT INTO aste (tipo, giocatore, stato, creata_at, scade_at) VALUES ('FA', 'Asta Ferma Pg', 'APERTA', %s, %s)",
      (ora.isoformat(), (ora - timedelta(hours=2)).isoformat()))
db._q("INSERT INTO aste (tipo, giocatore, giocatore_id, stato, creata_at, scade_at) VALUES ('FA', 'Asta Pg', %s, 'APERTA', %s, %s)",
      (gid, ora.isoformat(), (ora + timedelta(hours=5)).isoformat()))
db._q("INSERT INTO aste_offerte (asta_id, team_id, importo, timestamp) SELECT id, 'team01', 5, %s FROM aste WHERE giocatore = 'Asta Pg'", (ora.isoformat(),))
ok(fonte(file_) == "pg", "con le aste in Postgres: Postgres, anche col vecchio file ancora nel volume")

os.environ["ASTE_DB_PATH"] = file_
b, da = SC.aste_db()
r = AS.righe_sqlite(b)
ok(da == "ricreato da PostgreSQL" and [x[2] for x in r["aste"]] == ["Asta Ferma Pg", "Asta Pg"] and len(r["offerte"]) == 1,
   "backup: db/aste.db ricreato da Postgres, non il vecchio file")
SC._pg_dump = lambda *a: b"-- dump finto"
SC.info_secrets_cifrati = lambda: None
os.environ["CONFIG_DIR"] = d
z = zipfile.ZipFile(io.BytesIO(SC._crea_backup_zip()))
ok("db/aste.db" in z.namelist() and AS.righe_sqlite(z.read("db/aste.db")) == r, "nel backup c'è db/aste.db con le aste di Postgres")
ok(any("Asta Ferma Pg" in x for x in voci(SA._c_aste)) and not any("Nel File" in x for x in voci(SA._c_aste)),
   "/salute: l'asta scaduta e ancora aperta la vede in Postgres, non nel vecchio file")
ok(T.asta_aperta(gid), "10-day: l'asta in corso su di lui, da Postgres")
db._q("UPDATE aste SET stato = 'CONCLUSA' WHERE giocatore_id = %s", (gid,))
ok(not T.asta_aperta(gid), "10-day: asta finita, si può")

# ── v8.8.4 (Luca, 08/12): i controlli del database sulle aste, incrociate coi contratti ──
db._q("DELETE FROM aste_offerte"); db._q("DELETE FROM aste")
import teams as tm
t1, t2 = tm.get_all_teams()[0]["id"], tm.get_all_teams()[1]["id"]
g1 = db._qval("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES ('Sotto Contratto', 'Sotto Contratto', 'sotto contratto') RETURNING id")
g2 = db._qval("INSERT INTO giocatori (nome_bref, nome_common, nome_norm) VALUES ('Firmato Male', 'Firmato Male', 'firmato male') RETURNING id")
db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo) VALUES (%s, %s, 10, 2, '2026', 'normale')", (g1, t1))
db._q("INSERT INTO contratti (giocatore_id, team_id, importo, anni_originali, stagione_firma, tipo) VALUES (%s, %s, 9, 2, '2026', 'normale')", (g2, t2))
fra = (ora + timedelta(hours=5)).isoformat()
def asta(**k):
    c = {"tipo": "FA", "giocatore": "X", "stato": "APERTA", "creata_at": ora.isoformat(), "scade_at": fra, **k}
    return db._qval(f"INSERT INTO aste ({', '.join(c)}) VALUES ({', '.join(['%s'] * len(c))}) RETURNING id", tuple(c.values()))
a1 = asta(giocatore="Sotto Contratto", giocatore_id=g1)                                   # FA su chi ha un contratto
a2 = asta(giocatore="Doppio"); a3 = asta(giocatore="doppio")                              # due aste sullo stesso
a4 = asta(giocatore="Testa Sbagliata", offerta_corrente=12, offerente_team_id=t1)         # in testa ≠ ultima offerta
db._q("INSERT INTO aste_offerte (asta_id, team_id, importo, timestamp) VALUES (%s, %s, 15, 'a'), (%s, %s, 11, 'b')", (a4, t2, a4, t2))
a5 = asta(giocatore="Firmato Male", giocatore_id=g2, stato="CONCLUSA", offerta_corrente=10, offerente_team_id=t2,
          anni_contratto=2, firmato_at=ora.isoformat())                                    # firma 10 ≠ contratto 9
db._q("INSERT INTO aste_contratti (asta_id, giocatore, team_id, importo, anni, firmato_at) VALUES (%s, 'Firmato Male', %s, 10, 3, 'x')", (a5, t2))
a6 = asta(giocatore="Squadra Strana", offerta_corrente=3, offerente_team_id="team_inesistente")
db._q("INSERT INTO aste_offerte (asta_id, team_id, importo, timestamp) VALUES (%s, 'team_inesistente', 3, 'c')", (a6,))
a5b = asta(giocatore="Rfa Pareggiata", tipo="RFA", stato="CONCLUSA", squadra_proprietaria=t1, offerta_corrente=41,
           offerente_team_id=t2, anni_contratto=3, firmato_at=ora.isoformat())             # v8.8.5: firma la proprietaria
db._q("INSERT INTO aste_contratti (asta_id, giocatore, team_id, importo, anni, firmato_at) VALUES (%s, 'Rfa Pareggiata', %s, 41, 3, 'x')", (a5b, t1))
a5c = asta(giocatore="Rfa Strana", tipo="RFA", stato="CONCLUSA", squadra_proprietaria=t1, offerta_corrente=8,
           offerente_team_id=t2, anni_contratto=2, firmato_at=ora.isoformat())
db._q("INSERT INTO aste_contratti (asta_id, giocatore, team_id, importo, anni, firmato_at) VALUES (%s, 'Rfa Strana', 'team03', 8, 2, 'x')", (a5c,))
a7 = asta(giocatore="Ferma", stato="CHIUSA", conclusa_at=(ora - timedelta(hours=30)).isoformat())
a8 = asta(giocatore="Pareggio Lungo", stato="PAREGGIO", tipo="RFA", conclusa_at=(ora - timedelta(days=3)).isoformat())
a9 = asta(giocatore="Troppo Caro", offerta_corrente=999, offerente_team_id=t1)
db._q("INSERT INTO aste_offerte (asta_id, team_id, importo, timestamp) VALUES (%s, %s, 999, 'd')", (a9, t1))
db._q("INSERT INTO aste_watch (asta_id, gm_id) VALUES (%s, 123456789)", (a9,))
vv = voci(SA._c_aste)
def c_(pezzo, liv="🔴"):
    return any(x.startswith(liv) and pezzo in x for x in vv)
ok(c_(f"asta FA #{a1} di Sotto Contratto in corso, ma ha già un contratto"), "🔴 asta FA su chi ha già un contratto")
ok(c_(f"due aste in corso su") and c_(f"#{a2}, #{a3}"), "🔴 due aste in corso sullo stesso giocatore")
ok(c_(f"asta #{a4} di Testa Sbagliata: in testa") and c_(f"asta #{a4} di Testa Sbagliata: 1 offerte più basse"),
   "🔴 l'offerta in testa diversa dall'ultima, e un'offerta più bassa di quella prima")
ok(c_(f"asta #{a5} di Firmato Male firmata") and c_(f"asta #{a5} di Firmato Male: la firma del bot aste"),
   "🔴 la firma dell'asta diversa dal contratto, e dalla firma registrata dal bot aste")
ok(c_("squadre che non esistono team_inesistente"), "🔴 squadre che non esistono")
ok(not any("Rfa Pareggiata" in x for x in vv) and c_(f"asta #{a5c} di Rfa Strana: la firma del bot aste"),
   "v8.8.5: RFA pareggiata, firma la proprietaria: va bene; una terza squadra no")
ok(c_(f"asta #{a7} di Ferma chiusa da più di 24 ore", "🟡") and c_(f"asta #{a8} di Pareggio Lungo in pareggio da più di 2 giorni", "🟡"),
   "🟡 chiusa senza anni da più di 24 ore, pareggio da più di 2 giorni")
ok(c_(f"asta #{a2} di Doppio: giocatore non riconosciuto", "🟡"), "🟡 giocatore non riconosciuto")
ok(c_("in testa a 2 aste per 1011M", "🟡") and c_("di cap libero", "🟡"), "🟡 in testa ad aste oltre il cap libero")
ok(c_("«segui» di 1 utenti che non sono più nella lega: 123456789", "🟡"), "🟡 «segui» di chi non è più nella lega")
ok(not any(f"#{a6} di Squadra Strana: in testa" in x for x in vv), "un'asta a posto non dà voci")
db._q("SELECT setval(pg_get_serial_sequence('aste', 'id'), 1, false)")
ok(any("aste: il contatore degli id" in x for x in voci(SA._c_tecnico)), "🔴 Tecnico: il contatore degli id delle aste indietro")
db._q("SELECT setval(pg_get_serial_sequence('aste', 'id'), (SELECT MAX(id) FROM aste))")
ok(not any("contatore degli id" in x for x in voci(SA._c_tecnico)), "contatore a posto: niente")
db._q("DELETE FROM contratti WHERE giocatore_id IN (%s, %s)", (g1, g2)); db._q("DELETE FROM giocatori WHERE id IN (%s, %s)", (g1, g2))
drop()
ok(fonte(file_) == "file" and SC.aste_db()[1].startswith("copia verificata") and any("Nel File" in x for x in voci(SA._c_aste)),
   "senza le tabelle in Postgres (bot aste vecchio): tutto come prima, dal file")
os.environ["ASTE_DB_PATH"] = manca
ok(SC.aste_db() is None and voci(SA._c_aste) == [] and not T.asta_aperta(gid), "niente aste da nessuna parte: niente")
db._q("DELETE FROM giocatori WHERE id = %s", (gid,))
