// Mini app «Quasi Fanta» · home.js — Home: ti guida secondo il momento (da fare, il live, la lega; per gli admin la giornata della lega).
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Home: ti guida (v9.4.0, Luca 23/12: «l'app deve guidarti a cosa fare, a partita in corso deve metterti in
//    evidenza il tuo live e il live generico»). Prima della scadenza le cose da fare; a giornata in corso il live ──────
async function schermataHome() {
  const c = $("#corpo");
  if (veste() === "ospite") {
    c.innerHTML = `<div class="card"><h3>Ciao ${E(S.io.nome_telegram)}</h3><span class="g">Da ospite: i giochi e le viste della lega.</span></div>
      <div id="live"></div>
      <div class="griglia">${[["🎲 Giochi", "giochi", "/giochi"], ["🎟 Fantaschedine", "giochi", "/fantaschedine"], ["🎰 Toto", "giochi", "/totofantabasket"],
        ["🏆 Classifica giochi", "giochi", "/classifica_giochi"], ["📅 Giornata", "louca", "/giornata"], ["📊 Classifica", "louca", "/classifica"]]
        .map(([n, b, cmd]) => `<a data-bot="${b}" data-c="${cmd}">${n}</a>`).join("")}</div>`;
    collegaChip(c); return liveHome(null);
  }
  caricando();
  // v9.4.22 (Luca 24/12: la scelta della squadra in alto su tutto): la Home segue la squadra dello switch (chi); le cose
  // da fare, i trade e il draft solo sulla propria
  const chi = S.team || S.io.squadra_id, propria = !!chi && chi === S.io.squadra_id;
  const [ctx, live] = await Promise.all([contesto(true), puo("louca", "live.giornata") ? az("louca", "live.giornata", { team_id: chi }).catch(() => null) : null]);
  const g = ctx.giornata, l = propria || !S.io.squadra_id ? ctx.lega : null, mio = chi, arg = propria ? "" : ` ${nomeTeam(chi)}`;
  const inCorso = live && live.in_corso;
  let h = `<div class="g" style="margin:0 2px 6px">${ctx.lega ? E(ctx.lega.fase_nome) : ""}${g && g.in_corso ? ` · giornata ${g.in_corso.numero} in corso` : g && g.prossima ? ` · prossima: giornata ${g.prossima.numero}` : ""}</div>`;
  if (inCorso) h += `<div id="live"></div>`;
  // le cose da fare
  const fare = [];
  if (g && mio && propria) {
    const sq = g.squadra || {};
    if (g.panchina.aperta) {
      const fatta = sq.panchina && sq.panchina.inviata;
      fare.push(`<div class="cd ${fatta ? "" : "urg"}"><div class="cdt"><b>🪑 Panchina</b>${fatta ? '<span class="st v">mandata</span>' : `<span class="st d">entro ${quando(g.panchina.scadenza)}</span>`}</div>
        <span class="g">${fatta ? `mandata ${ora(sq.panchina.inviata)} · si può ancora cambiare` : `non ancora mandata · scade ${ora(g.panchina.scadenza)}`}</span>
        <button class="btn ${fatta ? "s" : ""}" data-vai="giornata">${fatta ? "Rivedi la panchina" : "Prepara la panchina"}</button></div>`);
      fare.push(`<div class="cd"><div class="cdt"><b>🏀 Quintetto</b>${{ confermato: '<span class="st v">confermato</span>', modificato: '<span class="st v">fatto</span>', niente: '<span class="st d">da confermare</span>' }[sq.quintetto || "niente"]}</div>
        ${(sq.problemi || []).length ? `<span class="ko" style="font-size:12.5px">${E(sq.problemi.join("; "))}</span>` : '<span class="g">nessun problema</span>'}
        <button class="btn s" data-vai="giornata">Quintetto</button></div>`);
    } else if (g.panchina.riapre) {
      fare.push(`<div class="cd chiuso"><div class="cdt"><b>🪑 Panchina e quintetto</b><span class="st x">chiusi</span></div>
        <span class="g">Giornata ${g.in_corso ? g.in_corso.numero : ""} in corso · riaprono ${ora(g.panchina.riapre)}. Per correggere scrivi a un admin.</span></div>`);
    }
  }
  // v9.4.5: al draft, quando tocca a te
  if (l && l.draft && l.draft.tocca_a_te) fare.unshift(`<div class="cd urg"><div class="cdt"><b>🎯 Tocca a te al draft</b><span class="st d">${E(l.draft.scelta)}</span></div>
      <span class="g">${l.draft.stato === "proposta" ? `Hai proposto «${E(l.draft.proposto)}»: aspetta gli admin.` : "Scrivi il nome: lo approvano gli admin."}</span>
      <button class="btn" data-st="draft">${l.draft.stato === "proposta" ? "Vedi il draft" : "Scegli il giocatore"}</button></div>`);
  else if (l && l.draft) fare.push(`<div class="cd"><div class="cdt"><b>🎯 Draft ${E(l.draft.anno)} in corso</b><span class="g">${E(l.draft.scelta)}</span></div>
      <span class="g">Sceglie ${E(l.draft.nome_chi)}</span><button class="btn s" data-st="draft">Il tabellone</button></div>`);
  // v9.4.26 (Luca 25/12: «così come anche in home dei GM richieste di trade arrivate»): cosa prevede e il voto qui
  // (trade_voto:si/no, lo stesso bottone del bot, che controlla lui che sia la tua squadra e che si possa ancora votare)
  if (l && l.trade_da_votare.length) fare.push(...l.trade_da_votare.map((t, i) => `<div class="cd urg"><div class="cdt"><b>🔁 ${E(t.label || "Trade #" + t.id)}</b><span class="st b">aspetta te</span></div>
      <span class="g">${E(t.nomi.join(" · "))}</span>${t.cosa ? `<div style="font-size:13px;margin:4px 0">${E(t.cosa)}</div>` : ""}
      <div class="chips" style="margin-top:6px"><a data-vt="si:${i}">✅ Accetto</a><a data-vt="no:${i}">❌ Rifiuto</a><a data-c="/my_trades" data-bot="main">Rivedi</a></div></div>`));
  if (l && l.bozze) fare.push(`<div class="cd"><div class="cdt"><b>📝 Bozze di trade</b><span class="st b">${l.bozze}</span></div><button class="btn s" data-c="/bozze_trade" data-bot="main">Le tue bozze</button></div>`);
  if (fare.length) h += `<div class="sez">${inCorso ? "Intanto" : "Da fare adesso"}</div>${fare.join("")}`;
  if (admin()) h += `<div id="home-admin"></div>`;
  // v9.4.20 (Luca 24/12: «l'ultima partita calcolata deve restare nella home… anche senza cliccare»): sotto le scorciatoie
  // il tabellone e la partita per notte dell'ultima giornata calcolata
  if (!inCorso && mio && puo("louca", "home.giornate")) h += `<div id="giornate-home"></div>`;
  else if (!inCorso && mio) h += `<div class="cd"><div class="cdt"><b>⚔️ ${propria ? "La tua partita" : E(nomeTeam(chi))}</b>${g && g.prossima ? `<span class="g">giornata ${g.prossima.numero}</span>` : ""}</div>
      <div class="chips">${chipDiretto("Partita attesa", "louca", "/xpartita")}${chipDiretto("Calendario", "louca", "/calendario")}${chipDiretto("Ultima partita", "louca", "/partita")}</div>
      ${puo("louca", "partita.ultima") ? '<div id="ultima-tab" style="margin-top:10px"></div><div id="ultima"></div>' : ""}</div>`;
  h += `<div class="sez">La lega</div><div class="griglia">
      ${[["⚔️ La partita", "louca", `/partita${arg}`, "punteggi e dettaglio"], ["🔮 Partita attesa", "louca", `/xpartita${arg}`, "xFP e probabilità"],
         ["🔴 Live", "louca", "/live", "la giornata in corso"], ["📊 Classifica", "louca", "/classifica", ""],
         ["📅 Calendario", "louca", `/calendario${arg}`, "le tue giornate"], ["🌙 La notte", "louca", "/notte", "le prestazioni"],
         ["🎲 Giochi", "giochi", "/giochi", "QF Games"]]
        .map(([n, b, cmd, d]) => `<a data-bot="${b}" data-c="${E(cmd)}" data-diretto="1">${n}<small>${d}</small></a>`).join("")}
      ${[["playoff", "🏆 Playoff", "tabellone e scenari"], ["draft", "🎯 Draft", ctx.lega && ctx.lega.fase === "offseason-draft" ? "in corso: scegli da qui" : "tabellone e lottery"],
         ["pick", "🗂 Pick", "di tutta la lega"], ["cup", "🥇 Quasi Cup", "qualificazione e tabellone"]].map(([v, n, d]) => `<a data-st="${v}">${n}<small>${d}</small></a>`).join("")}</div>`;
  c.innerHTML = h;
  collegaChip(c);
  c.querySelectorAll("[data-vai]").forEach((x) => x.onclick = () => vaiAllaMia(x.dataset.vai));
  c.querySelectorAll("[data-vt]").forEach((x) => x.onclick = () => {    // v9.4.26: il voto della trade, dopo la conferma
    const [esito, i] = x.dataset.vt.split(":"), t = l.trade_da_votare[+i], si = esito === "si";
    apriFoglio(si ? "✅ Accetti la trade?" : "❌ Rifiuti la trade?", `<div class="card"><b>${E(t.label || "Trade #" + t.id)}</b><br><span class="g">${E(t.nomi.join(" · "))}</span>${t.cosa ? `<p>${E(t.cosa)}</p>` : ""}
      <p class="g">${si ? "Quando l'accettano tutte le squadre va agli admin." : "Poi il bot ti chiede se rifiutare secco o con una nota."}</p>
      <button class="btn" id="vt-si">${si ? "Accetto" : "Rifiuto"}</button><button class="btn s" id="vt-no">Annulla</button></div>`);
    $("#vt-no").onclick = chiudiFoglio;
    $("#vt-si").onclick = async () => { apriRisposta(t.label || "Trade", "main"); await sequenza("main", [{ tipo: "bottone", data: `trade_voto:${esito}:${t.id}:${S.io.squadra_id}` }]); };
  });
  c.querySelectorAll("[data-st]").forEach((x) => x.onclick = () => { LG.vista = x.dataset.st; vai("lega"); });   // v9.4.9: dentro Lega
  if (inCorso) liveHome(live);
  else if (mio && puo("louca", "home.giornate")) giornateHome();
  else if (mio && puo("louca", "partita.ultima")) ultimaPartita();
  if (admin()) homeAdmin();
}

// per admin e Dev: come sta la giornata della lega (quintetti, panchine, controlli) e il calcolo da convalidare
async function homeAdmin() {
  const [q, k] = await Promise.all([az("ipa", "giornata.quintetti").catch(() => null), az("louca", "giornata.calcolo").catch(() => null)]);
  const box = $("#home-admin"); if (!box) return;
  let h = "";
  if (q && q.giornata) {
    const sq = q.squadre, senzaP = sq.filter((t) => !t.panchina), senzaQ = sq.filter((t) => t.quintetto === "niente"), probl = sq.filter((t) => t.problemi.length);
    const daCtrl = q.chiusa ? sq.filter((t) => !t.controllo) : [];
    h += `<div class="cd ${senzaP.length || probl.length || daCtrl.length ? "urg" : ""}"><div class="cdt"><b>🛠 Giornata ${q.giornata.numero} della lega</b><span class="g">${q.chiusa ? "chiusa" : "scadenza " + ora(q.giornata.prima_partita)}</span></div>
      <span class="g">Panchine ${sq.length - senzaP.length}/${sq.length} · quintetti ${sq.length - senzaQ.length}/${sq.length}${q.chiusa ? ` · controllate ${sq.length - daCtrl.length}/${sq.length}` : ""}</span>
      ${senzaP.length && !q.chiusa ? `<div class="g" style="margin-top:3px">Senza panchina: ${E(senzaP.map((t) => t.nome).join(", "))}</div>` : ""}
      ${probl.length ? `<div class="ko" style="font-size:12.5px;margin-top:3px">Con problemi: ${E(probl.map((t) => t.nome).join(", "))}</div>` : ""}
      <button class="btn s" data-vai="gestione">Apri Gestione</button></div>`;
  }
  if (k && k.giornata && k.calcolo && k.calcolo.stato === "da_convalidare")
    h += `<div class="cd urg"><div class="cdt"><b>✅ Giornata ${k.giornata.numero} da convalidare</b><span class="g">calcolo v${k.calcolo.versione}</span></div>
      <span class="g">${k.calcolo.avvisi.length ? `${k.calcolo.avvisi.length} avvisi da guardare` : "nessun avviso"}</span><button class="btn s" data-calcolo="1">Vai al calcolo</button></div>`;
  box.innerHTML = h ? `<div class="sez">Per gli admin</div>${h}` : "";
  box.querySelectorAll("[data-vai]").forEach((x) => x.onclick = () => vaiAllaMia(x.dataset.vai));
  box.querySelectorAll("[data-calcolo]").forEach((x) => x.onclick = () => { G.vista = "calcolo"; vai("gestione"); });
}

// v9.4.20: l'ultima partita calcolata della tua squadra, quando non c'è il live (tabellone, poi la partita per notte)
const UP = { lato: null, panca: false, d: null };
async function ultimaPartita() {
  try { UP.d = await az("louca", "partita.ultima", { team_id: S.team || S.io.squadra_id }); } catch (e) { return; }
  const tab = $("#ultima-tab"), box = $("#ultima");
  if (!tab || !box || !UP.d || !UP.d.calcolata) return;
  UP.lato = UP.d.mia;
  tabellonePartita(tab, UP.d);
  vistaPartita(box, UP);
}

// v9.4.21 (Luca 24/12): senza live, le giornate come /partita senza argomenti. Dalla convalida all'ora della giornata
// nuova (regole: partita_nuova, di solito le 16 del suo primo giorno): la partita convalidata, la giornata convalidata
// (apribile), la prossima partita, la prossima giornata (apribile); da lì solo la prossima. Prima della convalida, se è
// già calcolata: quella
const GH = { d: null, aperte: {}, st: {} };
async function giornateHome() {
  try { GH.d = await az("louca", "home.giornate", { team_id: S.team || S.io.squadra_id }); } catch (e) { return; }
  const box = $("#giornate-home"); if (!box || !GH.d || GH.d.live) return;
  const { fatta: f, prossima: p } = GH.d;
  let h = "";
  if (f) h += htmlVista(f, "ghf", f.convalidata ? (p ? `convalidata · resta qui fino al ${giorno(p.dal)} alle ${E(GH.d.ora_nuova)}` : "convalidata") : "calcolata · da convalidare");
  if (p) h += htmlVista(p, "ghp", "", "🔜 Prossima partita");
  box.innerHTML = h;
  collegaVista(box, f, "ghf"); collegaVista(box, p, "ghp");
}
const giorno = (iso) => { const [, m, g] = iso.split("-"); return `${g}/${m}`; };
// v9.4.21: una giornata (azioni home.giornate e giornata.vista): la tua partita (tabellone e notti se è giocata, se no le
// due squadre col record), poi la giornata apribile. La usano la Home e Giornata (le giornate vecchie e future)
function htmlVista(v, id, etichetta, titolo, piena, titoloLista) {
  const t = `${titolo || (S.team && S.team !== S.io.squadra_id ? `⚔️ ${E(nomeTeam(S.team))}` : "⚔️ La tua partita")} · G${v.numero}`;
  const et = etichetta || { da_giocare: `da giocare · dal ${giorno(v.dal)}`, in_corso: "in corso", calcolata: "calcolata · da convalidare", convalidata: "convalidata" }[v.stato];
  let h;
  if (v.stato === "da_giocare" && !(piena && v.partita && v.partita.calcolata)) {
    const pp = v.prossima;
    const lato = (x) => `<div class="lt">${logo(x.id, x.nome)}<b class="lp-sq" data-sq="${E(x.id)}">${E(x.nome)} ›</b><span class="g">${E(x.record || "")}</span></div>`;
    h = `<div class="cd"><div class="cdt"><b>${t}</b><span class="g">${et}</span></div>
      ${pp ? `<div class="vs">${lato(pp.casa)}<div class="vsm">vs</div>${lato(pp.tras)}</div>` : '<span class="g">Non gioca in questa giornata.</span>'}
      ${pp ? `<div class="chips" style="margin-top:8px">${chipDiretto("Partita attesa", "louca", `/xpartita ${pp.casa.nome}`)}${chipDiretto("Calendario", "louca", `/calendario ${nomeTeam(S.team || S.io.squadra_id)}`)}</div>` : ""}</div>`;
  } else {
    h = `<div class="cd"><div class="cdt"><b>${t}</b></div><span class="g">${et}</span>
      ${v.partita && v.partita.calcolata ? `<div id="${id}-tab" style="margin-top:6px"></div><div id="${id}-par"></div>` : '<span class="g">Non gioca in questa giornata.</span>'}</div>`;
  }
  return h + (titoloLista === null ? "" : giornataApribile(v.numero, v.partite, v.stato === "calcolata" || v.stato === "convalidata", titoloLista));
}
function collegaVista(box, v, id) {
  if (!box || !v) return;
  collegaChip(box);
  box.querySelectorAll(".vs [data-sq]").forEach((a) => a.onclick = () => apriSquadra(a.dataset.sq));
  box.querySelectorAll("[data-apri-g]").forEach((a) => a.onclick = () => { GH.aperte[a.dataset.apriG] = !GH.aperte[a.dataset.apriG]; giornateHomeDisegna(); });
  collegaGiornate(box);
  if (v.partita && v.partita.calcolata) {
    const st = GH.st[id] = GH.st[id] && GH.st[id].d && GH.st[id].d.numero === v.numero ? GH.st[id] : { lato: v.partita.mia, panca: false, d: null };
    st.d = v.partita;
    tabellonePartita($(`#${id}-tab`), v.partita);
    vistaPartita($(`#${id}-par`), st);
  }
}
function giornateHomeDisegna() {                         // aprire o chiudere una giornata: solo le liste, senza richiedere i dati
  document.querySelectorAll("[data-lista-g]").forEach((l) => { l.hidden = !GH.aperte[l.dataset.listaG]; });
  document.querySelectorAll("[data-apri-g]").forEach((a) => { a.querySelector(".frg").textContent = GH.aperte[a.dataset.apriG] ? "▴" : "▾"; });
}
function giornataApribile(n, partite, punti, titolo) {
  const mio = S.team || S.io.squadra_id;
  const righe = partite.map((x) => {
    const mia = x.casa.id === mio || x.tras.id === mio;
    const pt = punti && x.casa.punti != null ? `${virgola(x.casa.punti)} – ${virgola(x.tras.punti)}` : "vs";
    const v = punti && x.vince ? (x.vince === "casa" ? x.casa : x.tras) : null;
    return `<div class="riga" data-partita-g="${E(x.casa.id)}" data-num="${n}" data-titolo="${E(x.casa.nome)} – ${E(x.tras.nome)} · G${n}">
      <span class="mini">${logo(x.casa.id, x.casa.nome, "logo s")}${mia ? `<b>${E(x.casa.nome)}</b>` : E(x.casa.nome)}</span>
      <span class="n" style="text-align:center">${pt}${v ? `<br><span class="g" style="font-weight:400">${v.id === mio ? '<span class="ok">vinta</span>' : mia ? '<span class="ko">persa</span>' : "vince " + E(v.nome)}</span>` : ""}</span>
      <span class="mini dx">${mia ? `<b>${E(x.tras.nome)}</b>` : E(x.tras.nome)}${logo(x.tras.id, x.tras.nome, "logo s")}</span></div>`; }).join("");
  return `<div class="cd"><a class="cdt" data-apri-g="${n}" style="cursor:pointer"><b>${titolo || `📅 Giornata ${n}`}</b><span class="g">${partite.length} partite <span class="frg">${GH.aperte[n] ? "▴" : "▾"}</span></span></a>
    <div data-lista-g="${n}" ${GH.aperte[n] ? "" : "hidden"} style="margin-top:6px">${righe}<span class="g">Tocca una partita per il dettaglio.</span></div></div>`;
}
function collegaGiornate(box) {
  box.querySelectorAll("[data-partita-g]").forEach((a) => a.onclick = () => (puo("louca", "live.partita")
    ? apriPartita(a.dataset.partitaG, a.dataset.titolo, a.dataset.num)
    : lancia("louca", `/partita ${nomeTeam(a.dataset.partitaG)} G${a.dataset.num}`, a.dataset.titolo)));
}

// il live: la tua partita in grande, poi tutte, poi la notte NBA
async function liveHome(live) {
  const box = $("#live"); if (!box) return;
  if (!live) { try { live = await az("louca", "live.giornata", { team_id: S.io.squadra_id }); } catch (e) { return; } }
  if (!live || !live.in_corso) { box.innerHTML = ""; return; }
  const mio = S.team || S.io.squadra_id, la = live.partite.find((p) => mio && (p.casa.id === mio || p.tras.id === mio));
  const lato = (x) => `<div class="lt">${logo(x.id, x.nome)}<b class="lp-sq" data-sq="${x.id}">${E(x.nome)}</b><div class="pt">${E(x.punti)}</div>
    <span class="g">${x.finito ? "finito" : [x.campo && `${x.campo} in campo`, x.giocare && `${x.giocare} da giocare`, x.rigiocare && `${x.rigiocare} ancora`].filter(Boolean).join(" · ")}${x.media ? ` · ${x.media} a media` : ""}</span></div>`;
  let h = "";
  if (la) h += `<div class="cd live"><div class="cdt"><b>🔴 ${mio === S.io.squadra_id ? "Il tuo live" : `Il live di ${E(nomeTeam(mio))}`} · G${live.numero}</b><span class="g">agg. ${E(live.ora)}</span></div>
      <div class="vs">${lato(la.casa)}<div class="vsm">${la.avanti ? `<span class="${la.avanti === nomeTeam(mio) ? "ok" : "ko"}">${la.avanti === nomeTeam(mio) ? "avanti" : "dietro"}</span>` : ""}</div>${lato(la.tras)}</div>
      ${la.nota ? `<div class="wa" style="font-size:12px;margin-top:4px">${E(la.nota)}</div>` : ""}
      ${puo("louca", "live.partita") ? `<div id="lp"><p class="g" style="margin:8px 0 0">Chiedo il dettaglio delle notti…</p></div>`
        : (live.miei || []).length ? `<div style="margin-top:8px">${live.miei.map((x) => `<div class="riga" style="cursor:default;padding:5px 0">${avatar(fotoUrl(x.atleta), x.nome, "av")}<span style="flex:1"><b>${E(x.nome)}</b><br><span class="g">${E(x.ruolo || "")}${x.nba ? " · " + E(x.nba) : ""} · <span class="${x.stato === "in campo" ? "ok" : ""}">${E(x.stato)}</span></span></span><span class="n">${virgola(x.punti)}</span></div>`).join("")}</div>` : ""}
      <div class="chips" style="margin-top:8px">${puo("louca", "live.partita") && !(la.casa.finito && la.tras.finito) ? `<a class="on" data-simula="${E(mio)}">🎛️ Simula</a>` : ""}${chip("Live completo", "louca", "/live")}${chipDiretto("La mia partita", "louca", "/partita")}</div></div>`;
  h += `<div class="cd"><div class="cdt"><b>Live della giornata ${live.numero}</b><span class="g">${E(live.notte || "")}</span></div>
      ${righeLive(live.partite.filter((p) => p !== la))}
      ${chip("Tutte nell'immagine", "louca", "/live")}</div>`;
  if ((live.nba || []).length) h += `<div class="cd"><div class="cdt"><b>🏀 Stanotte in NBA</b><span class="g">${E(live.nba_notte || "")}</span></div>
      <div class="nba">${live.nba.map((b) => `<span class="${b.stato === "live" ? "on" : ""}"><b>${E(b.casa.sigla)}</b> ${E(b.pc)}${b.pc || b.pt ? "–" : " "}${E(b.pt)} <b>${E(b.tras.sigla)}</b><br><small>${E(b.testo)}</small></span>`).join("")}</div></div>`;
  box.innerHTML = h;
  collegaChip(box);
  box.querySelectorAll(".lt [data-sq]").forEach((a) => a.onclick = () => apriSquadra(a.dataset.sq));
  // v9.4.17: il simulatore (simula.js), dal tuo live e da ogni altra partita non finita
  collegaPartite(box);
  if (la && puo("louca", "live.partita")) livePartita();
}

// v9.4.13 (Luca 23/12: «il tuo live deve avere il dettaglio nelle notti che compongono la giornata, analogo a partita»):
// i dati di /partita; due bottoni (la tua squadra, l'avversario), una colonna per notte e i punti effettivi; la
// panchina si apre da sotto. Tocco su un punteggio: /prestazione di quella notte; sul giocatore: la sua scheda.
const LP = { lato: null, panca: false, d: null };
async function livePartita() {
  const box = $("#lp"); if (!box) return;
  try { LP.d = await az("louca", "live.partita", { team_id: S.team || S.io.squadra_id }); } catch (e) { box.innerHTML = `<p class="g">${E(e.message)}</p>`; return; }
  LP.lato = LP.d.mia;                                  // di default la tua squadra (Luca 23/12)
  vistaPartita(box, LP);
}
function disegnaLivePartita() { const b = $("#lp"); if (b) vistaPartita(b, LP); }

// v9.4.13: una partita come /partita, in qualsiasi riquadro (la tua nella Home, le altre nel foglio). Due bottoni con
// le squadre, quella in casa sempre a sinistra (Luca 23/12); una colonna per notte e i punti effettivi; la panchina
// si apre da sotto. Tocco su un punteggio: /prestazione di quella notte; sul giocatore la sua scheda; sul nome della
// squadra la squadra (in Squadra).
function vistaPartita(box, st) {
  const d = st.d; if (!box || !d || !(d.in_corso || d.calcolata)) { if (box) box.innerHTML = '<p class="g">Questa partita non è in corso.</p>'; return; }
  const [casa, fuori] = d.squadre[0].lato === "casa" ? [d.squadre[0], d.squadre[1]] : [d.squadre[1], d.squadre[0]];
  if (!st.lato) st.lato = casa.id;
  const sq = d.squadre.find((x) => x.id === st.lato) || casa, n = d.notti.length;
  const cols = `26px minmax(0,1fr) repeat(${n}, minmax(36px, 46px)) 58px`;
  const cella = (c, r, i) => {
    const cls = { live: "lv", dnp: "dnp", prossima: "pros", rinviata: "dnp", vuota: "vu", fp: "fp" }[c.k] || "";
    const tocca = (c.k === "fp" || c.k === "live") && r.nome && r.nome !== "—" ? ` data-pr="${E(r.nome)}|${E(d.notti_data[i])}"` : "";
    const sotto = c.k === "live" ? `<small>${E(c.q || "")}</small>` : c.k === "prossima" ? `<small>${E(c.o || "")}</small>` : "";
    return `<span class="lpc ${cls}"${tocca}>${c.k === "vuota" ? "—" : E(c.t)}${sotto}</span>`;
  };
  const eff = (r) => `<span class="lpe ${r.tag ? "t-" + r.tag.replace(/\W/g, "") : ""}">${E(r.conta || "")}${r.tag && !["media", "vuoto"].includes(r.tag) ? `<small>${E({ esce: "esce", entra: "entra", doppio: "doppio", ceduto: "ceduto" }[r.tag] || r.tag)}</small>` : r.tag === "media" ? "<small>media</small>" : ""}</span>`;
  const riga = (r) => `<div class="lpr ${r.titolare ? "" : "panca"}" style="grid-template-columns:${cols}"><span class="g">${E(r.posto)}</span>
      <span class="lpn" ${r.gid ? `data-g="${r.gid}"` : ""}>${E(r.nome)}${!r.titolare && r.ruolo ? ` <span class="g">(${E(r.ruolo)})</span>` : ""}${r.inf ? ` <span class="inf ${E(r.inf_k)}">${E(r.inf)}</span>` : ""}</span>
      ${r.celle.map((c, i) => cella(c, r, i)).join("")}${eff(r)}</div>`;
  const tit = sq.righe.filter((r) => r.titolare), pan = sq.righe.filter((r) => !r.titolare);
  const contano = pan.filter((r) => r.conta).length;
  const bott = (x) => `<a data-lato="${x.id}" class="${st.lato === x.id ? "on" : ""}">${E(x.nome)}${x.id === S.io.squadra_id ? " (tu)" : ""} · ${E(x.punti || x.totale)}</a>`;
  box.innerHTML = `<div class="seg" style="margin:10px 0 6px">${bott(casa)}${bott(fuori)}</div>
    <div class="lpr testa" style="grid-template-columns:${cols}"><span></span><a class="lp-sq" data-sq="${sq.id}">${E(sq.nome)} ›</a>${d.notti.map((x) => `<span class="lpc">${E(x)}</span>`).join("")}<span class="lpe">Punti effettivi</span></div>
    ${tit.map(riga).join("")}
    <a class="lp-panca" data-panca="1">${st.panca ? "▴" : "▾"} Panchina · ${pan.length}${contano ? ` · ${contano} ${contano === 1 ? "conta" : "contano"}` : ""}</a>
    ${st.panca ? pan.map(riga).join("") : ""}
    ${sq.bonus ? `<p class="g" style="margin:6px 2px 0">Bonus casa ${E(sq.bonus)}</p>` : ""}
    ${(d.note || []).length ? `<p class="g" style="margin:6px 2px 0;font-size:11.5px">${d.note.map(E).join("<br>")}</p>` : ""}
    <p class="g" style="margin:6px 2px 0;font-size:11px">rosso: in campo · tocca un punteggio per la sua notte, un giocatore per la scheda, il nome della squadra per la squadra · agg. ${E(d.aggiornato)}</p>`;
  box.querySelectorAll("[data-lato]").forEach((a) => a.onclick = () => { st.lato = a.dataset.lato; vistaPartita(box, st); });
  box.querySelector("[data-panca]").onclick = () => { st.panca = !st.panca; vistaPartita(box, st); };
  box.querySelectorAll("[data-sq]").forEach((a) => a.onclick = () => apriSquadra(a.dataset.sq));
  box.querySelectorAll("[data-pr]").forEach((x) => x.onclick = () => { const [nome, dt] = x.dataset.pr.split("|"); lancia("louca", `/prestazione ${nome} ${dt}`, `Prestazione · ${nome}`); });
  box.querySelectorAll("[data-g]").forEach((x) => x.onclick = () => {
    const r = sq.righe.find((y) => String(y.gid) === x.dataset.g);
    schedaGiocatore({ id: r.gid, nome: r.nome, espn_id: r.espn, nba: r.nba, team_id: sq.id, media: r.media ? parseFloat(String(r.media).replace(",", ".")) : null });
  });
}
function apriSquadra(id) {                              // il nome di una squadra: la squadra, in Squadra
  if (S.io.ruolo === "ospite") return;
  chiudiFoglio(); passo(); S.team = id; vai("squadra", true);
}
// le altre partite dalla Home e da Giornata: nel foglio, allo stesso modo (di default la squadra in casa).
// v9.4.19 (Luca 24/12): in cima il tabellone, come quello del tuo live, coi nomi delle squadre che aprono la squadra; il
// bottone Simula sta fuori dal riquadro che si ridisegna (prima spariva cambiando squadra o aprendo la panchina)
async function apriPartita(team, titolo, numero) {        // v9.4.21: numero per una giornata non in corso (dalla Home)
  apriFoglio(titolo, `<div id="lp-tab"></div><div id="lp-sim"></div><div id="lp-f"><p class="g">Chiedo la partita al bot…</p></div>`);
  const st = { lato: null, panca: false, d: null };
  try { st.d = await az("louca", "live.partita", numero ? { team_id: team, numero: +numero } : { team_id: team }); } catch (e) { const b = $("#lp-f"); if (b) b.innerHTML = `<p class="g">${E(e.message)}</p>`; return; }
  const b = $("#lp-f"); if (!b) return;
  if (numero && !st.d.calcolata) { b.innerHTML = '<p class="g">Il bot non ha questa partita.</p>'; return; }
  tabellonePartita($("#lp-tab"), st.d);
  vistaPartita(b, st);
  const sim = $("#lp-sim");
  if (sim && st.d && st.d.in_corso) {                           // v9.4.17: il simulatore anche da qui
    sim.innerHTML = '<a class="btn s" style="margin-top:8px">🎛️ Simula questa partita</a>';
    sim.firstChild.onclick = () => { chiudiFoglio(); apriSimula(team); };
  }
}

// il tabellone di una partita (dati di live.partita): logo, nome che apre la squadra, punti, record; in mezzo chi è avanti
function tabellonePartita(box, d) {
  if (!box || !d || !(d.in_corso || d.calcolata)) return;
  const [casa, fuori] = d.squadre[0].lato === "casa" ? [d.squadre[0], d.squadre[1]] : [d.squadre[1], d.squadre[0]];
  const lato = (x) => `<div class="lt">${logo(x.id, x.nome)}<b class="lp-sq" data-sq="${E(x.id)}">${E(x.nome)} ›</b>
    <div class="pt">${E(x.punti || x.totale || "0")}</div><span class="g">${x.supp ? `supp. ${E(x.supp)} · ` : ""}${E(x.record || "")}${x.bonus ? ` · bonus ${E(x.bonus)}` : ""}</span></div>`;
  const avanti = /da giocare/i.test(d.stato || "") ? null : casa.vince ? casa : fuori.vince ? fuori : null;   // v9.4.22: da giocare niente «avanti»
  box.innerHTML = `<div class="cd live" style="margin:0"><div class="cdt"><b>${E(d.titolo || "")}</b><span class="g">${E(d.stato || "")}</span></div>
    <div class="vs">${lato(casa)}<div class="vsm">${avanti ? `<span class="${avanti.id === S.io.squadra_id ? "ok" : ""}">avanti</span><br><span class="g">${E(avanti.nome)}</span>` : "vs"}</div>${lato(fuori)}</div>
    <div class="chips" style="margin-top:8px">${chipDiretto("🖼 Immagine /partita", "louca", `/partita ${casa.nome}${d.in_corso || !d.numero ? "" : ` G${d.numero}`}`)}</div></div>`;
  box.querySelectorAll("[data-sq]").forEach((a) => a.onclick = () => apriSquadra(a.dataset.sq));
  collegaChip(box);                                              // v9.4.20: l'immagine di /partita, come nel resto del bot
}

// v9.4.0 (Luca 23/12: «vedere comodamente le partite degli altri, con il live intero»): ogni partita si tocca e si
// apre la sua /partita, col dettaglio di tutti i giocatori, aggiornata
// le righe di righeLive: toccata una partita il live intero (o /partita), 🎛️ il simulatore. Le usano Home e Giornata
// (v9.4.18: in Giornata le righe c'erano ma non si collegavano, Luca 24/12)
function collegaPartite(box) {
  box.querySelectorAll("[data-simula]").forEach((a) => a.onclick = (ev) => { ev.stopPropagation(); apriSimula(a.dataset.simula); });
  box.querySelectorAll("[data-partita]").forEach((a) => a.onclick = () => (puo("louca", "live.partita")
    ? apriPartita(a.dataset.partita, a.dataset.titolo) : lancia("louca", `/partita ${nomeTeam(a.dataset.partita)}`, a.dataset.titolo)));
}
function righeLive(partite) {
  return partite.map((p) => `<div class="riga" data-partita="${E(p.casa.id)}" data-titolo="${E(p.casa.nome)} – ${E(p.tras.nome)}"><span class="mini">${logo(p.casa.id, p.casa.nome, "logo s")}${E(p.casa.nome)}</span>
    <span class="n" style="text-align:center">${E(p.casa.punti)} – ${E(p.tras.punti)}<br><span class="g" style="font-weight:400">${p.casa.finito && p.tras.finito ? "finita" : `${(p.casa.campo || 0) + (p.tras.campo || 0)} in campo`}</span></span>
    <span class="mini dx">${E(p.tras.nome)}${logo(p.tras.id, p.tras.nome, "logo s")}${puo("louca", "live.partita") && !(p.casa.finito && p.tras.finito) ? `<a data-simula="${E(p.casa.id)}" title="Simula" style="margin-left:6px">🎛️</a>` : ""}</span></div>`).join("");
}
