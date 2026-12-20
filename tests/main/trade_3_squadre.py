import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))); import guardia  # noqa: E402,F401  — blocca le prove sul server (TRUNCATE)
import asyncio, json, types, os, sys
import database as db, settings
db.init_db(); db.migrate_db()
sent=[]
class Bot:
    async def send_message(self, **k): sent.append((k.get("chat_id"), k.get("text","").replace("\n"," | ")))
class Msg:
    def __init__(s): s.text_html="msg"; s.reply_markup=None
    async def reply_text(s,t,**k): sent.append(("reply", t))
class Q:
    def __init__(s,data,uid): s.data=data; s.from_user=types.SimpleNamespace(id=uid,first_name=f"U{uid}",username=None); s.message=Msg(); s.ans=None; s.t=None; s.kb=None
    async def answer(s,*a,**k):
        if s.ans is not None: raise RuntimeError("doppio answer")
        s.ans=(a,k)
    async def edit_message_text(s,t=None,**k): s.t=t; s.kb=k.get("reply_markup")
    async def edit_message_reply_markup(s,**k): s.kb=k.get("reply_markup")
ud={}
async def go(cb, data, uid):
    q=Q(data,uid); upd=types.SimpleNamespace(callback_query=q, effective_user=q.from_user, effective_message=q.message)
    r=await cb(upd, types.SimpleNamespace(bot=Bot(), user_data=ud, args=[])); q.ret=r; return q
def kbt(q): return [b.callback_data for r in (q.kb.inline_keyboard if q.kb else []) for b in r]

# seed
db._q("DELETE FROM registro_azioni")
db._q("TRUNCATE giocatori, contratti, pick, rookie, trade, trade_items, trade_squadre, trade_voti, transazioni RESTART IDENTITY CASCADE")
G={}
for t in ["team01","team02","team03","team04"]:
    for k in range(10):
        n=f"{t}_p{k}"
        gid=db._qval("INSERT INTO giocatori (nome_bref,nome_common,nome_norm) VALUES (%s,%s,%s) RETURNING id",(n,n,n))
        db._q("INSERT INTO contratti (giocatore_id,team_id,importo,anni_originali,stagione_firma,tipo) VALUES (%s,%s,10,2,'2026','normale')",(gid,t))
        G[n]=gid
    for anno in range(2027,2033):
        for rnd in (1,2):
            db._q("INSERT INTO pick (proprietario_orig,proprietario_att,anno,round) VALUES (%s,%s,%s,%s)",(t,t,str(anno),rnd))
rk=db._qval("INSERT INTO giocatori (nome_bref,nome_common,nome_norm) VALUES ('rook','Rook','rook') RETURNING id")
db._q("INSERT INTO rookie (giocatore_id,team_id,round,pick_numero,anno_draft) VALUES (%s,'team03',2,40,'2026')",(rk,))
rk2=db._qval("INSERT INTO giocatori (nome_bref,nome_common,nome_norm) VALUES ('rook2','Rook2','rook2') RETURNING id")
db._q("INSERT INTO rookie (giocatore_id,team_id,round,pick_numero,anno_draft) VALUES (%s,'team03',2,41,'2026')",(rk2,))
def pick(t,anno,rnd): return db._qval("SELECT id FROM pick WHERE proprietario_orig=%s AND anno=%s AND round=%s",(t,str(anno),rnd))

import handlers.trade as T
import handlers.trade_crea as TC   # v3.13.0: trade.py spezzato
from validators.trade import valida_trade
async def main():
    ok=lambda c,m: print(("✅" if c else "❌ FAIL"), m)
    # builder 3 team by GM 101
    q=await go(T.cb_n_squadre,"trade_n:3",101); tid=ud["trade_id"]
    q=await go(T.cb_seleziona_squadra,"trade_sq:team02",101)
    q=await go(T.cb_seleziona_squadra,"trade_sq:team02",101); ok(q.ret==T.TRADE_SELEZIONA_SQUADRE and ud["trade_squadre_ordine"]==["team01","team02"],"doppio tap squadra ignorato")
    q=await go(T.cb_seleziona_squadra,"trade_sq:team03",101); ok(q.ret==T.TRADE_ASSET_MENU,"3 squadre → asset")
    await go(T.cb_toggle_giocatore,f"trade_gi:{tid}:team01:{G['team01_p0']}",101)
    await go(TC.cb_squadra_confermata.__wrapped__ if hasattr(TC.cb_squadra_confermata,'__wrapped__') else T.cb_asset_menu, f"trade_am:ok:{tid}:team01",101)
    await go(T.cb_toggle_pick,f"trade_pi:{tid}:team02:{pick('team02',2028,2)}",101)
    await go(T.cb_asset_menu,f"trade_am:ok:{tid}:team02",101)
    rid=db._qval("SELECT id FROM rookie WHERE giocatore_id=%s",(rk,)); rid2=db._qval("SELECT id FROM rookie WHERE giocatore_id=%s",(rk2,))
    q=await go(T.cb_toggle_diritti,f"trade_di:{tid}:team03:{rid}",101); ok(q.ret==T.TRADE_ASSET_DIRITTI,"diritti: resta nello stato diritti")
    q=await go(T.cb_toggle_diritti,f"trade_di:{tid}:team03:{rid2}",101); ok(len([i for i in db.get_items_trade(tid) if i['tipo']=='diritti'])==2,"secondo diritto aggiunto")
    q=await go(T.cb_toggle_diritti,f"trade_di:{tid}:team03:{rid2}",101)
    q=await go(T.cb_asset_menu,f"trade_am:ok:{tid}:team03",101); ok(q.ret==T.TRADE_ASSEGNA_DEST,"chiede destinatari")
    # assign: items order team01 player, team02 pick, team03 diritti
    for _ in range(3):
        it=ud["trade_item_da_assegnare"]; i=db.get_item_trade(it)
        dest={"team01":"team02","team02":"team03","team03":"team01"}[i["team_id_da"]]
        q=await go(T.cb_assegna_dest,f"trade_dest:{it}:{i['team_id_da']}",101) # invalid self
        ok(q.ret==T.TRADE_ASSEGNA_DEST and db.get_item_trade(it)["team_id_a"]=="?","dest = se stessa rifiutato")
        q=await go(T.cb_assegna_dest,f"trade_dest:{it}:{dest}",101)
    ok(q.ret==T.TRADE_RIEPILOGO and "Validazione OK" in q.t, "riepilogo 3 squadre valido")
    # editor: add asset → '?' → done chiede destinatario
    q=await go(T.cb_edit_back,f"edit_back:{tid}",101)
    q=await go(T.cb_edit_tipo,f"edit_tipo:g:{tid}:team02",101)
    gadd=G['team02_p1']; ok(any(f":?:{gadd}" in c for c in kbt(q)),"editor 3 squadre: destinatario '?'")
    q=await go(T.cb_edit_item,f"edit_item:g:{tid}:team02:?:{gadd}",101)
    ok(valida_trade(tid)[0] is False and any("manca la squadra" in e for e in valida_trade(tid)[1]),"validatore blocca '?'")
    q=await go(T.cb_edit_done,f"edit_done:{tid}",101); ok(q.ret==T.TRADE_ASSEGNA_DEST,"Fatto → assegna destinatario")
    it=ud["trade_item_da_assegnare"]; q=await go(T.cb_assegna_dest,f"trade_dest:{it}:team01",101)
    ok(q.ret==T.TRADE_RIEPILOGO and "Validazione OK" in q.t,"dopo assegnazione valida")
    # altro GM non può eliminare/modificare
    q=await go(T.cb_trade_del,f"trade_del:{tid}",102); ok(db.get_trade(tid) is not None,"altro GM non elimina la bozza")
    q=await go(T.cb_send_trade,f"trade_send:gm:{tid}",102); ok(db.get_trade(tid)["stato"]=="bozza","altro GM non invia la bozza")
    # proponi
    sent.clear()
    q=await go(T.cb_send_trade,f"trade_send:gm:{tid}",101); ok(db.get_trade(tid)["stato"]=="proposta","proposta ai GM")
    ok({c for c,_ in sent}=={102,103},"voto chiesto a Beta e Gamma")
    q=await go(T.cb_trade_del,f"trade_del:{tid}",101); ok(db.get_trade(tid) is not None,"vecchio 'Elimina' non cancella trade in voto")
    q=await go(T.cb_edit_rm,f"edit_rm:{tid}:{it}",101); ok(db.get_item_trade(it) is not None,"vecchio 'modifica' non tocca trade in voto")
    q=await go(T.cb_voto_gm,f"trade_voto:si:{tid}:team04",104); ok("non deve votare" in (q.t or ""),"squadra estranea non vota")
    sent.clear(); q=await go(T.cb_voto_gm,f"trade_voto:si:{tid}:team02",102)
    ok(any(c==101 and "Beta</b> ha accettato" in t for c,t in sent),"proponente avvisato del voto di Beta")
    sent.clear()
    import handlers.trade as TT
    q=await go(T.cb_rifiuta_conf,f"trade_rifiuta_conf:{tid}:team03:no",103)
    ok(db.get_trade(tid)["stato"]=="rifiutata_gm" and {c for c,_ in sent}>={101,102} and 103 not in {c for c,_ in sent},"rifiuto Gamma avvisato a Alfa e Beta")
    # clone and admin path
    q=await go(T.cb_my_trades,f"mt:c:{tid}",101); nuovo=db._qval("SELECT max(id) FROM trade")
    q=await go(T.cb_send_trade,f"trade_send:admin:{nuovo}",101); ok(db.get_trade(nuovo)["stato"]=="in_approvazione","clone mandato agli admin")
    sent.clear(); q=await go(T.cb_admin_trade,f"trade_admin:ok:{nuovo}",900)
    ok(db.get_trade(nuovo)["stato"]=="approvata","approvata ed eseguita")
    ok(db.get_contratto_attivo(G['team01_p0'])["team_id"]=="team02" and db.get_contratto_attivo(gadd)["team_id"]=="team01","giocatori spostati")
    ok(db.get_pick(pick('team02',2028,2))["proprietario_att"]=="team03","pick spostata")
    ok(db._qval("SELECT team_id FROM rookie WHERE giocatore_id=%s",(rk,))=="team01","diritti spostati")
    ok({c for c,_ in sent}>={101,102,103,-1},"tutti avvisati + canale")
    _can=[t for c,t in sent if c==-1]
    ok(_can and "Diritti di" in _can[-1] and "FP" not in _can[-1], f"v7.22.3: sul canale i diritti senza FP {_can[-1:]}")
    ref=db.get_trade(nuovo)["trade_ref"]
    # secondo Approva (doppio tocco o un altro admin): dice che è già fatta, senza ripetere la bozza
    q=await go(T.cb_admin_trade,f"trade_admin:ok:{nuovo}",900)
    ok(q.t and q.t.startswith(f"✅ <b>Trade {ref} già approvata ed eseguita</b> da U900") and "Non approvabile" not in q.t and not q.kb,
       f"Approva su una trade già approvata: messaggio chiaro {q.t}")
    q=await go(T.cb_admin_trade,f"trade_admin:no:{nuovo}",900)
    ok(q.t and "già approvata ed eseguita" in q.t and db.get_trade(nuovo)["stato"]=="approvata", "Rifiuta su una trade già approvata: idem, niente cambia")
    # annulla_trade_admin
    sent.clear(); msg=Msg(); upd=types.SimpleNamespace(effective_user=types.SimpleNamespace(id=900,first_name="Adm"),effective_message=msg,effective_chat=types.SimpleNamespace(type="private"),message=msg)
    await T.cmd_annulla_trade_admin(upd, types.SimpleNamespace(bot=Bot(),args=[ref],user_data={}))
    ok(db.get_trade(nuovo)["stato"]=="annullata" and db.get_contratto_attivo(G['team01_p0'])["team_id"]=="team01","rollback ok")
    ok({c for c,_ in sent if c!="reply"}>={101,102,103},"annullamento avvisato a tutte le squadre (niente crash)")
    # registro delle azioni (v6.0.0)
    reg = db._q("SELECT veste, azione, chi_id, squadre, prima, dopo, dettagli FROM registro_azioni WHERE bot='main' ORDER BY id", many=True)
    az = [(r["veste"], r["azione"], r["chi_id"]) for r in reg]
    ok(("gm", "trade inviata al voto dei GM", 101) in az and ("gm", "voto sulla trade", 102) in az
       and ("gm", "voto sulla trade", 103) in az and ("gm", "trade inviata agli admin", 101) in az, f"registro: invio e voti dei GM {az}")
    ese = [r for r in reg if r["azione"] == "trade approvata ed eseguita"]
    ok(len(ese) == 1 and ese[0]["veste"] == "admin" and ese[0]["chi_id"] == 900 and set(ese[0]["squadre"]) == {"team01","team02","team03"}
       and ese[0]["dopo"] == ref and ese[0]["dettagli"]["trade_id"] == nuovo, "registro: trade eseguita, admin, conta per le tre squadre")
    ok(any(r["azione"] == "trade annullata" and r["veste"] == "admin" and r["prima"] == ref for r in reg), "registro: trade annullata")
    rif = next((r for r in reg if r["azione"] == "voto sulla trade" and r["chi_id"] == 103), None)
    ok(rif and rif["dopo"] == "Gamma: rifiutata", "registro: il rifiuto dice chi e come")
    # /trova_trade (Luca, 31/10): la trade ufficiale per numero o per giocatore, cap e roster di allora, percorso vero
    import handlers.trova_trade as TT2
    num = ref.split("-")[-1]
    ok(TT2.per_numero(num)["id"] == nuovo and TT2.per_numero(ref)["id"] == nuovo and TT2.per_numero("999") is None,
       f"/trova_trade: per numero ({num}, {ref}); un numero che non c'è no")
    _nome0 = db.get_giocatore(G['team01_p0'])["nome_common"]
    _g, _tr = TT2.per_giocatore(" ".join(reversed(_nome0.split())))
    ok([x["id"] for x in _tr] == [nuovo], f"/trova_trade: per giocatore (anche col nome invertito) solo le trade ufficiali {[x['id'] for x in _tr]}")
    _d = TT2.dati(nuovo)
    _per = {s_["id"]: s_ for s_ in _d["squadre"]}
    ok(_d["numero"] == ref and _d["stato"] == "annullata" and len(_d["squadre"]) == 3
       and any(a_["nome"] == _nome0 for a_ in _per["team01"]["cede"]) and all(a_["altra"]["id"] == "team02" for a_ in _per["team01"]["cede"] if a_["nome"] == _nome0)
       and any(a_["nome"] == _nome0 and a_["altra"]["id"] == "team01" for a_ in _per["team02"]["riceve"])
       and any(a_["tipo"] == "pick" for a_ in _per["team03"]["riceve"]) and any(a_["tipo"] == "diritti" for a_ in _per["team01"]["riceve"]),
       "/trova_trade: per ogni squadra riceve e cede, con da chi / a chi (giocatore, pick, diritti)")
    _c1 = _per["team01"]["cap"]
    ok(_c1["prima"] != _c1["dopo"] or _per["team02"]["cap"]["prima"] != _per["team02"]["cap"]["dopo"],
       f"/trova_trade: cap prima e dopo la trade, al momento della trade (non quello di oggi, dopo l'annullamento) {[(k, v['cap']) for k, v in _per.items()]}")
    # v8.37.0: i movimenti un attimo prima dell'approvazione (come sul server): roster e cap cambiano lo stesso
    db._q("UPDATE trade SET approvata_at = (SELECT MAX(timestamp) FROM transazioni WHERE trade_id = %s) + INTERVAL '300 milliseconds' "
          "WHERE id = %s", (nuovo, nuovo))
    _per2 = {s_["id"]: s_ for s_ in TT2.dati(nuovo)["squadre"]}
    ok(any(v["roster"]["prima"] != v["roster"]["dopo"] or v["cap"]["prima"] != v["cap"]["dopo"] for v in _per2.values())
       and [v["cap"] for v in _per2.values()] == [v["cap"] for v in _per.values()],
       f"/trova_trade: movimenti scritti prima di approvata_at, prima e dopo restano diversi {[(k, v['cap'], v['roster']) for k, v in _per2.items()]}")
    _pt = [x["testo"] for x in _d["percorso"]]
    ok(_pt[0].startswith("Proposta da") and any(x.startswith("Mandata agli admin da") and "senza le accettazioni di" in x for x in _pt)
       and any(x.startswith("Approvata") for x in _pt) and _pt[-1].startswith("Annullata"),
       f"/trova_trade: percorso vero (mandata agli admin senza tutte le accettazioni, approvata, annullata) {_pt}")
    # v7.1.0: FP della stagione di riferimento della trade (in corso, o in off-season quella dopo) per giocatori e diritti
    _rif = TT2._stagione_al(db.get_trade(nuovo).get("approvata_at") or db.get_trade(nuovo)["timestamp"])
    db._q("DELETE FROM bref_stats WHERE nome_bref = %s", (db.get_giocatore(G['team01_p0'])["nome_bref"],))
    db._q("""INSERT INTO bref_stats (stagione, nome_bref, pts, ast, orb, drb, fg3m, fga, fgm, fta, ftm, stl, blk, tov)
             VALUES (%s, %s, 30, 6, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0)""", (str(_rif + 1), db.get_giocatore(G['team01_p0'])["nome_bref"]))
    _d = TT2.dati(nuovo)
    _per = {s_["id"]: s_ for s_ in _d["squadre"]}
    _a0 = next(a_ for a_ in _per["team01"]["cede"] if a_["nome"] == _nome0)
    ok(_a0.get("fp") == "FP 32.0" and _d["fp_stagione"] == f"{_rif}-{str(_rif + 1)[-2:]}"
       and all(a_.get("fp", "").startswith("FP") for x_ in _d["squadre"] for a_ in x_["riceve"] if a_["tipo"] in ("giocatore", "diritti"))
       and not any("fp" in a_ for x_ in _d["squadre"] for a_ in x_["riceve"] if a_["tipo"] == "pick"),
       f"/trova_trade: FP della stagione della trade per giocatori e diritti (FP — se manca), non per le pick {_a0}")
    from datetime import datetime, timezone
    ok(TT2._stagione_al(datetime(2026, 8, 1, tzinfo=timezone.utc)) == 2026 and TT2._stagione_al(datetime(2027, 2, 1, tzinfo=timezone.utc)) == 2026,
       "stagione di riferimento: in off-season quella che comincia, durante la stagione quella in corso")
    try:
        import typst as _ty
        # coi soli font del container (Liberation Sans e Noto Color Emoji), a tre e a due squadre (Luca, 31/10)
        _png = _ty.compile(TT2.TEMPLATE, root="/", format="png", ppi=100, sys_inputs={"dati": json.dumps(_d, ensure_ascii=False, default=str)},
                           font_paths=["/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/noto"], ignore_system_fonts=True)
        _d2 = {**_d, "squadre": _d["squadre"][:2]}
        _png2 = _ty.compile(TT2.TEMPLATE, root="/", format="png", ppi=100, sys_inputs={"dati": json.dumps(_d2, ensure_ascii=False, default=str)},
                            font_paths=["/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/noto"], ignore_system_fonts=True)
        ok(_png[:4] == b"\x89PNG" and _png2[:4] == b"\x89PNG", "/trova_trade: l'immagine si disegna coi soli font del container, a tre e a due squadre")
        if os.environ.get("TT_IMMAGINE"):
            open(os.environ["TT_IMMAGINE"], "wb").write(_ty.compile(TT2.TEMPLATE, root="/", format="png", ppi=200,
                                                                    sys_inputs={"dati": json.dumps(_d, ensure_ascii=False, default=str)}))
    except ImportError:
        pass
    _df = open(os.path.join(os.path.dirname(os.path.abspath(TT2.TEMPLATE)), "Dockerfile")).read()
    _req = open(os.path.join(os.path.dirname(os.path.abspath(TT2.TEMPLATE)), "requirements.txt")).read()
    import typst_compila as _TC
    ok("fonts-noto-color-emoji" in _df and "typst==" in _req and "typst-x86_64" not in _df and _TC.FONT == ["/usr/share/fonts"],
       "Typst con la libreria (v6.24.0): nelle dipendenze, niente programma nel Dockerfile, font indicati esplicitamente")
    # il comando costruito come per il programma, eseguito con la libreria: PNG e PDF veri
    import tempfile as _tf2
    for _est in ("png", "pdf"):
        _o = _tf2.NamedTemporaryFile(suffix=f".{_est}", delete=False); _o.close()
        _TC.esegui(["typst", "compile", "--root", "/", "--ppi", "72", "--input", "dati=" + json.dumps(_d, ensure_ascii=False, default=str),
                    os.path.abspath(TT2.TEMPLATE), _o.name])
        _b = open(_o.name, "rb").read()
        ok(_b[:4] == (b"\x89PNG" if _est == "png" else b"%PDF"), f"typst_compila: /trova_trade in {_est.upper()} con la libreria")
        os.unlink(_o.name)
    ok(_TC.leggi(["typst", "compile", "--input", "a=b=c", "--ppi", "200", "t.typ", "o.png"]) == ("t.typ", "o.png", {"a": "b=c"}, 200.0, "/"),
       "typst_compila: lettura del comando (un = dentro il valore resta)")
    try:
        _TC.esegui(["typst", "compile", "/nonesiste.typ", "/tmp/x.png"])
        ok(False, "typst_compila: errore → RuntimeError")
    except RuntimeError as _err:
        ok(str(_err).startswith("Errore Typst"), "typst_compila: errore → RuntimeError «Errore Typst: …»")
    # scrivi_trade with '?' in old bozza
    t2=db.crea_trade_bozza("team01",3,"2026")
    for o,t in enumerate(["team01","team02","team03"],1): db.aggiungi_squadra_trade(t2,t,o)
    db.aggiungi_item_trade(t2,"giocatore","team01","?",giocatore_id=G['team01_p5'])
    db._q("UPDATE trade SET stato='in_approvazione', validazione_ok=TRUE WHERE id=%s",(t2,))
    q=await go(T.cb_admin_trade,f"trade_admin:ok:{t2}",900)
    ok(db.get_trade(t2)["stato"]=="in_approvazione" and db.get_contratto_attivo(G['team01_p5'])["team_id"]=="team01","'?' bloccato in esecuzione")
    v=valida_trade(t2)[1]; ok(any("non cede e non riceve" in e for e in v),"squadra senza asset segnalata")
    # parser
    from handlers.trade_parser import parsa_trade
    import teams as tm
    txt="TRADE\n\nAlfa cede:\nteam01_p7 10x2\n\nBeta cede:\nteam02_p7 10x2\n\nGamma cede:\nteam03_p7 10x2\n\nAlfa riceve:\nteam02_p7 10x2\n\nBeta riceve:\nteam03_p7 10x2\n"
    sq,err=parsa_trade(txt,"2026",tm.get_all_teams()); ok(any("nessuna squadra lo riceve" in e for e in err),"parser: ceduto senza riceve")
    txt2=txt+"Gamma riceve:\nteam01_p7 10x2\nteam04_p1 10x2\n"
    sq,err=parsa_trade(txt2,"2026",tm.get_all_teams()); ok(any("nessuna squadra lo cede" in e for e in err) and not any("nessuna squadra lo riceve" in e for e in err),"parser: ricevuto senza cede")
    txt3=txt+"Gamma riceve:\nteam01_p7 10x2\n"
    sq,err=parsa_trade(txt3,"2026",tm.get_all_teams()); ok(not err,f"parser: 3 squadre corretta {err}")
asyncio.run(main())
