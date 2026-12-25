// Mini app «Quasi Fanta» · mercato.js — Mercato: la trade a due squadre.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Mercato: trade fino a 4 squadre (v9.4.5, Luca 23/12: «il builder trade completo»; 4 come /build_trade) ─────
const T = { squadre: [], asset: [], dati: {}, an: null, vista: 0, timer: null, pronta: false };
const MAX_SQUADRE_TRADE = 4;
async function schermataMercato(cg, testa, collega) {
  const c = $("#corpo");
  // v9.4.26: dalla Gestione (Trade) il builder è da admin; dal Mercato torna quello del GM
  if (!cg && T.admin) { T.admin = false; T.squadre = []; T.asset = []; T.an = null; T.vista = 0; T.pronta = false; }
  if (T.admin) T.testa = testa, T.collega = collega;
  if (!T.squadre.length && !T.admin) T.squadre = [S.io.squadra_id || S.team].filter(Boolean);
  const altre = S.squadre.filter((x) => !T.squadre.includes(x.id));
  if (T.admin && (T.squadre.length < 2 || !T.pronta)) return sceltaTradeAdmin(c);
  if (T.squadre.length < 2 || !T.pronta) {
    // v9.4.9 (Luca 23/12): la ricerca dei giocatori anche qui
    // v9.4.12 (Luca 23/12: «attivazione diritti va messa in mercato»): le altre mosse di mercato della tua squadra
    const mosse = S.io.squadra_id ? [["📜 Attiva diritti", "/attiva_diritti"], ["✂️ Taglia", "/taglia"], ["📝 10-day", "/firma_10day"], ["🏥 DPE", "/dpe"]] : [];   // le mie trade e le bozze sono già sotto
    c.innerHTML = `<a class="cerca" id="m-cerca" style="display:block;cursor:pointer;color:var(--grigio)">🔍 Cerca un giocatore (FA, firmati, filtri)…</a>
      <div id="aste-evid"></div>
      ${S.io.squadra_id ? `<div class="cd aste"><div class="cdt"><b>💰 Apri un'asta</b></div><p class="g" style="margin:2px 0 6px">Nome o cognome, anche senza accenti</p>
        <div style="position:relative"><input class="campo" id="asta-nome" placeholder="Nome del free agent" autocomplete="off" style="margin:0"><div id="asta-tendina" class="tendina" hidden></div></div>
        <button class="btn" id="asta-apri" disabled>💰 Apri l'asta</button>
        <div class="chips" style="margin-top:8px">${chip("⚖️ Aste aperte · offri", "aste", "/offri")}${chip("📋 Free agent", "aste", "/lista_fa")}${chip("👁 Che seguo", "aste", "/watched")}${chip("💼 Il mio cap", "aste", "/me")}</div></div>` : ""}
      ${mosse.length ? `<div class="griglia2" style="margin-bottom:10px">${mosse.map(([n, cmd]) => { const m = chiuso(cmd.slice(1));
        return `<a class="az2 ${m ? "chiuso" : ""}" data-mossa="${cmd}" data-n="${E(n)}">${n}${m ? `<small>${E(m)}</small>` : ""}</a>`; }).join("")}</div>` : ""}<div class="card"><h3>Nuova trade · fino a ${MAX_SQUADRE_TRADE} squadre</h3>
      ${T.squadre.map((x, i) => `<div class="riga" style="cursor:default"><span class="mini">${logo(x, nomeTeam(x), "logo s")}<b>${E(nomeTeam(x))}</b></span>${i === 0 && S.io.squadra_id && veste() === "gm" ? '<span class="g">tu</span>' : `<a data-togli="${i}" class="g">✕</a>`}</div>`).join("")}
      ${T.squadre.length < MAX_SQUADRE_TRADE ? `<select class="campo" id="t-b"><option value="">＋ ${T.squadre.length ? "aggiungi una squadra" : "prima squadra"}…</option>${altre.map((x) => `<option value="${x.id}">${E(x.nome)}</option>`).join("")}</select>` : ""}
      <button class="btn" id="t-via" ${T.squadre.length >= 2 ? "" : "disabled"}>${T.squadre.length >= 2 ? `Scegli gli asset (${T.squadre.length} squadre)` : "Servono almeno 2 squadre"}</button></div>
      <div class="griglia">${[["📋 Le mie trade", "/my_trades"], ["📝 Bozze", "/bozze_trade"], ["🔎 Trova una trade", "/trova_trade"]].map(([n, cmd]) => `<a data-bot="${cmd === "/lista_fa" ? "aste" : "main"}" data-c="${cmd}">${n}</a>`).join("")}</div>`;
    collegaChip(c);
    const b = $("#t-b"); if (b) b.onchange = (ev) => { if (ev.target.value) { T.squadre.push(ev.target.value); schermataMercato(); } };
    c.querySelectorAll("[data-togli]").forEach((x) => x.onclick = () => { const t = T.squadre.splice(+x.dataset.togli, 1)[0]; T.asset = T.asset.filter((a) => a.da !== t && a.a !== t); schermataMercato(); });
    $("#t-via").onclick = () => { if (T.squadre.length >= 2) { T.pronta = true; schermataMercato(); } };
    $("#m-cerca").onclick = () => vai("giocatori");
    // v9.4.15 (Luca 23/12: «apri asta deve diventare più evidente in mercato»): /nuova_fa del bot aste, col nome scritto
    // v9.4.17 (Luca 24/12): i free agent mentre scrivi, senza accenti e anche dal cognome (completaFA, sotto)
    if ($("#asta-nome")) completaFA();
    asteInEvidenza();
    collegaChip(c);
    c.querySelectorAll("[data-mossa]").forEach((a) => a.onclick = () => {
      const m = chiuso(a.dataset.mossa.slice(1)); if (m) { try { tg.showAlert(m); } catch (e) { /* fuori da Telegram */ } return; }
      lancia("main", a.dataset.mossa, a.dataset.n);
    });
    return;
  }
  caricando();
  try { for (const t of T.squadre) if (!T.dati[t]) T.dati[t] = await az("main", "squadra.asset", { team_id: t }); } catch (e) { return errore(e); }
  disegnaMercato(); anteprima();
}
function disegnaMercato() {
  const c = $("#corpo"), t = T.squadre[T.vista], d = T.dati[t], altre = T.squadre.filter((x) => x !== t), altra = altre[0], molte = T.squadre.length > 2;
  const sel = (tipo, id) => T.asset.some((a) => a.tipo === tipo && (a.giocatore_id || a.pick_id) === id && a.da === t);
  const n = (x) => T.asset.filter((a) => a.da === x).length;
  const per = T.an ? Object.fromEntries(T.an.squadre.map((s) => [s.team_id, s])) : {};
  // con 3 o 4 squadre ogni asset scelto ha il suo «→ a chi» (si tocca per cambiarlo)
  const dest = (tipo, id) => { const a = T.asset.find((x) => x.tipo === tipo && (x.giocatore_id || x.pick_id) === id && x.da === t); return a ? a.a : null; };
  const riga = (tipo, id, testo, extra, ok = true) => `<div class="riga" data-tipo="${tipo}" data-id="${id}" style="${ok ? "" : "opacity:.45"}"><span style="display:flex;gap:10px;align-items:center"><span class="cb" style="width:20px;height:20px;border-radius:6px;border:2px solid #C4B5FD;${sel(tipo, id) ? "background:var(--acc);border-color:var(--acc)" : ""}"></span><span>${testo}${molte && sel(tipo, id) ? `<br><a class="pill on" data-dest="${tipo}:${id}" style="font-size:11.5px;padding:2px 8px">→ ${E(nomeTeam(dest(tipo, id)))} ▾</a>` : ""}</span></span><span class="n">${extra || ""}</span></div>`;
  const capRiga = (x) => { const s = per[x]; return s ? `${E(nomeTeam(x))} <b>${s.cap_prima} → <span class="${s.cap_dopo > s.tetto ? "ko" : ""}">${s.cap_dopo}M</span></b> · ${s.slot_dopo}/${s.slot_max}` : E(nomeTeam(x)); };
  c.innerHTML = `${T.admin ? (T.testa || "") + '<div class="g" style="margin:0 2px 6px">🛠 Trade da admin · si manda come admin, poi «✅ Ufficializza ora»</div>' : ""}<div class="seg" id="t-seg">${T.squadre.map((x, i) => `<a data-v="${i}" class="${i === T.vista ? "on" : ""}">${E(nomeTeam(x))} · ${n(x)}</a>`).join("")}</div>
    <div class="card"><h3>${E(d.nome)} ${molte ? "cede (tocca → per scegliere a chi)" : "cede a " + E(nomeTeam(altra))}</h3>
      ${d.giocatori.map((g) => riga("giocatore", g.giocatore_id, `<b>${E(g.nome)}</b> <span class="g">${E(g.ruolo || "")}${g.fm ? " · FM " + virgola(g.fm) : ""}</span>`, `${g.importo}M × ${Math.max(0, g.anni_residui)}`, g.scambiabile)).join("")}
      ${d.pick.map((p) => riga("pick", p.pick_id, `${p.anno} · ${p.round === 1 ? "1°" : "2°"} giro <span class="g">${p.orig === t ? "propria" : "da " + E(p.orig_nome)}</span>`)).join("")}
      ${d.diritti.map((x) => riga("diritti", x.giocatore_id, `Diritti di ${E(x.nome)}`)).join("")}</div>
    <div class="sticky"><div class="g" style="display:grid;grid-template-columns:1fr 1fr;gap:2px 8px">${T.squadre.map((x) => `<span>${capRiga(x)}</span>`).join("")}</div>
      ${T.an && T.asset.length && !T.an.ok ? `<div class="ko" style="font-size:12px;margin-top:3px">${E(T.an.errori.slice(0, 2).join(" · "))}${T.an.errori.length > 2 ? " …" : ""}</div>` : ""}
      ${T.an ? `<div style="font-size:12.5px;margin-top:4px">${T.an.ok ? '<span class="ok">✅ valida per il bot</span>' : T.asset.length ? `<span class="ko">❌ ${T.an.errori.length} problemi</span>` : '<span class="g">Tocca gli asset da scambiare</span>'}</div>` : ""}
      <button class="btn" id="t-rivedi" ${T.an && T.an.testo ? "" : "disabled"}>Rivedi e manda (${T.asset.length} asset)</button>
      <div style="display:flex;justify-content:center;gap:18px;margin-top:6px">${T.squadre.length < MAX_SQUADRE_TRADE ? '<a class="g" id="t-squadre" style="cursor:pointer">＋ Squadre</a>' : ""}<a class="g" id="t-nuova" style="cursor:pointer">Ricomincia</a></div></div>`;
  if (T.admin && T.collega) T.collega();               // le schede di Gestione in cima (prima: poi le squadre della trade)
  c.querySelectorAll("#t-seg a").forEach((a) => a.onclick = () => { T.vista = +a.dataset.v; disegnaMercato(); });
  c.querySelectorAll("[data-dest]").forEach((el) => el.onclick = (ev) => {
    ev.stopPropagation();
    const [tipo, id] = el.dataset.dest.split(":"), a = T.asset.find((x) => x.tipo === tipo && (x.giocatore_id || x.pick_id) === +id && x.da === t);
    if (a) { a.a = altre[(altre.indexOf(a.a) + 1) % altre.length]; disegnaMercato(); anteprima(); }
  });
  c.querySelectorAll("[data-tipo]").forEach((el) => el.onclick = () => {
    const tipo = el.dataset.tipo, id = +el.dataset.id;
    if (el.style.opacity) return;
    const i = T.asset.findIndex((a) => a.tipo === tipo && (a.giocatore_id || a.pick_id) === id && a.da === t);
    if (i >= 0) T.asset.splice(i, 1); else T.asset.push({ tipo, da: t, a: altra, ...(tipo === "pick" ? { pick_id: id } : { giocatore_id: id }) });
    disegnaMercato(); anteprima();
  });
  $("#t-rivedi").onclick = rivediTrade;
  const ridisegna = () => (T.admin ? schermataMercato($("#corpo"), T.testa, T.collega) : schermataMercato());
  $("#t-nuova").onclick = () => { T.squadre = []; T.asset = []; T.an = null; T.vista = 0; T.pronta = false; ridisegna(); };
  const ts = $("#t-squadre"); if (ts) ts.onclick = () => { T.pronta = false; ridisegna(); };
}
// la prima pagina del builder da admin: le squadre (tutte), oppure il testo di una trade da incollare
function sceltaTradeAdmin(c) {
  const altre = S.squadre.filter((x) => !T.squadre.includes(x.id));
  c.innerHTML = (T.testa || "") + `<div class="cd urg"><b>🛠 Trade da admin</b><br><span class="g">Tra squadre qualsiasi, anche non tue: la bozza torna dal bot con «✅ Ufficializza ora» (o «Manda per voto GM»). Con le trade chiuse il bot chiede se forzarla.</span></div>
    <div class="card"><h3>Le squadre · fino a ${MAX_SQUADRE_TRADE}</h3>
      ${T.squadre.map((x, i) => `<div class="riga" style="cursor:default"><span class="mini">${logo(x, nomeTeam(x), "logo s")}<b>${E(nomeTeam(x))}</b></span><a class="g" data-togli="${i}" style="cursor:pointer">✕</a></div>`).join("")}
      ${T.squadre.length < MAX_SQUADRE_TRADE ? `<select class="campo" id="t-b"><option value="">＋ ${T.squadre.length ? "aggiungi una squadra" : "prima squadra"}…</option>${altre.map((x) => `<option value="${x.id}">${E(x.nome)}</option>`).join("")}</select>` : ""}
      <button class="btn" id="t-via" ${T.squadre.length >= 2 ? "" : "disabled"}>${T.squadre.length >= 2 ? `Scegli gli asset (${T.squadre.length} squadre)` : "Servono almeno 2 squadre"}</button></div>
    <div class="card"><h3>📥 Oppure incolla la trade</h3><span class="g">Il testo come lo scrivono i GM (lo stesso di /import_trade): il bot lo legge e ti dà la bozza.</span>
      <textarea class="campo" id="t-testo" rows="6" placeholder="Squadra A riceve: …&#10;Squadra B riceve: …" style="margin-top:6px"></textarea>
      <button class="btn s" id="t-incolla">Manda il testo al bot</button></div>`;
  if (T.collega) T.collega();
  const b = $("#t-b"); if (b) b.onchange = (ev) => { if (ev.target.value) { T.squadre.push(ev.target.value); sceltaTradeAdmin(c); } };
  c.querySelectorAll("[data-togli]").forEach((x) => x.onclick = () => { const t = T.squadre.splice(+x.dataset.togli, 1)[0]; T.asset = T.asset.filter((a) => a.da !== t && a.a !== t); sceltaTradeAdmin(c); });
  $("#t-via").onclick = () => { if (T.squadre.length >= 2) { T.pronta = true; schermataMercato(c, T.testa, T.collega); } };
  $("#t-incolla").onclick = async () => {
    const testo = $("#t-testo").value.trim(); if (!testo) return;
    apriRisposta("Trade da admin", "main");
    await sequenza("main", [{ tipo: "comando", testo: "/admin_menu" }, { tipo: "bottone", data: "adm:trade" }, { tipo: "bottone", data: "adm:trade_import" }, { tipo: "testo", testo }]);
  };
}
function anteprima() {
  clearTimeout(T.timer);
  if (T.squadre.length === 2) T.asset.forEach((a) => { a.a = T.squadre.find((x) => x !== a.da); });
  T.asset.forEach((a) => { if (!T.squadre.includes(a.a) || a.a === a.da) a.a = T.squadre.find((x) => x !== a.da); });
  T.timer = setTimeout(async () => {
    const k = JSON.stringify(T.asset);
    try { const an = await az("main", "trade.anteprima", { squadre: T.squadre, asset: T.asset }); if (k === JSON.stringify(T.asset) && (S.tab === "mercato" || (T.admin && S.tab === "gestione"))) { T.an = an; disegnaMercato(); } } catch (e) { /* si riprova al tocco dopo */ }
  }, 350);
}
function rivediTrade() {
  const an = T.an;
  apriFoglio("La trade", `<div class="card"><pre style="white-space:pre-wrap;margin:0;font-size:13px">${E(an.testo)}</pre></div>
    ${an.squadre.map((s) => `<div class="card"><b>${E(s.nome)}</b><br><span class="g">Cap ${s.cap_prima} → ${s.cap_dopo}M / ${s.tetto}M · slot ${s.slot_prima} → ${s.slot_dopo}/${s.slot_max} · ruoli minimi ${s.deficit_dopo > 0 ? (s.deficit_dopo > s.deficit_prima ? '<span class="ko">peggiorano</span>' : '<span class="wa">mancano già</span>') : '<span class="ok">ok</span>'}</span></div>`).join("")}
    ${an.errori.length || an.avvisi.length ? `<div class="card">${an.errori.map((x) => `<div class="ko">${E(x)}</div>`).join("")}${an.avvisi.map((x) => `<div class="wa">${E(x)}</div>`).join("")}</div>` : ""}
    <button class="btn" id="t-manda" ${an.trade_aperte ? "" : "disabled"}>${an.ok ? "Manda al bot" : "Manda lo stesso (la salva come bozza coi problemi)"}</button>
    <div id="uscite"></div>`);
  $("#t-manda").onclick = async () => {
    S.conv = []; S.bot_conv = "main";
    const gm = !T.admin && S.io.squadra_id && T.squadre.includes(S.io.squadra_id);   // v9.4.26: da Gestione sempre da admin
    await sequenza("main", gm ? [{ tipo: "comando", testo: "/import_trade" }, { tipo: "testo", testo: an.testo }]
      : [{ tipo: "comando", testo: "/admin_menu" }, { tipo: "bottone", data: "adm:trade" }, { tipo: "bottone", data: "adm:trade_import" }, { tipo: "testo", testo: an.testo }]);
  };
}


// ── Completamento dei free agent (v9.4.17, Luca 24/12: «mentre cerco in quella finestra vada già in completamento con
//    menù a tendina… con normalizzazione dei diacritici e potendo scrivere anche il cognome») ─────────────────────────
// La lista la dà il bot principale (fa.elenco) una volta per apertura; il filtro gira qui, a ogni lettera. Un nome vale
// se ogni parola scritta è l'inizio di una parola del nome (o un pezzo del nome intero): «saric», «vucev», «bogdan».
const FA = { righe: null, scelto: null };
const senzaAccenti = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "d").replace(/[łŁ]/g, "l")
  .replace(/ø/g, "o").replace(/ß/g, "ss").toLowerCase();
function cercaFA(testo, righe, n = 8) {
  const q = senzaAccenti(testo).replace(/[^a-z0-9 ]/g, " ").trim();
  if (!q) return [];
  const pezzi = q.split(/\s+/);
  const punti = (x) => {
    const nome = senzaAccenti(x.nome).replace(/[^a-z0-9 ]/g, " "), parole = nome.split(/\s+/);
    if (pezzi.every((p) => parole.some((w) => w.startsWith(p)))) return parole.slice(1).some((w) => w.startsWith(pezzi[0])) ? 2 : 1;
    return nome.replace(/ /g, "").includes(q.replace(/ /g, "")) ? 0.5 : 0;
  };
  return righe.map((x) => [punti(x), x]).filter(([p]) => p > 0).sort((a, b) => b[0] - a[0] || (b[1].media ?? -1) - (a[1].media ?? -1)).slice(0, n).map(([, x]) => x);
}
// il nome col pezzo trovato evidenziato (carattere per carattere, così «saric» accende «Šarić»)
function evidenziaFA(nome, testo) {
  const q = senzaAccenti(testo).replace(/[^a-z0-9 ]/g, " ").trim().split(/\s+/).filter(Boolean);
  return nome.split(" ").map((w) => {
    const ch = [...w], piatti = ch.map(senzaAccenti), p = q.find((x) => piatti.join("").startsWith(x));
    if (!p) return E(w);
    let len = 0, k = 0;
    while (k < p.length && len < ch.length) { k += piatti[len].length; len++; }
    return `<mark>${E(ch.slice(0, len).join(""))}</mark>${E(ch.slice(len).join(""))}`;
  }).join(" ");
}
async function completaFA() {
  const inp = $("#asta-nome"), tend = $("#asta-tendina"), btn = $("#asta-apri");
  const apri = () => { const n = FA.scelto ? FA.scelto.nome : inp.value.trim(); if (n) lancia("aste", `/nuova_fa ${n}`, `Asta · ${n}`); };
  const bottone = () => { const n = FA.scelto ? FA.scelto.nome : inp.value.trim(); btn.disabled = !n; btn.textContent = n ? `💰 Apri l'asta per ${n}` : "💰 Apri l'asta"; };
  const mostra = () => {
    const t = inp.value;
    if (!FA.righe || !t.trim()) { tend.hidden = true; return; }
    const trovati = cercaFA(t, FA.righe);
    tend.innerHTML = trovati.length ? trovati.map((x, i) => `<div class="riga" data-i="${i}"><span>${evidenziaFA(x.nome, t)} ${(x.pos || []).length || x.nba ? `<span class="g">· ${E([(x.pos || []).join("/"), x.nba].filter(Boolean).join(" · "))}</span>` : ""}</span><span class="n">${x.media != null ? virgola(x.media) : "—"}</span></div>`).join("")
      : `<div class="riga" style="cursor:default"><span class="g">Nessun free agent con «${E(t.trim())}»: l'asta si può aprire lo stesso col nome scritto</span></div>`;
    tend.hidden = false;
    tend.querySelectorAll("[data-i]").forEach((r) => r.onclick = () => { FA.scelto = trovati[+r.dataset.i]; inp.value = FA.scelto.nome; tend.hidden = true; bottone(); });
  };
  inp.oninput = () => { FA.scelto = null; bottone(); mostra(); };
  inp.onfocus = async () => { if (!FA.righe) { try { FA.righe = (await az("main", "fa.elenco")).righe || []; } catch (e) { FA.righe = []; } } mostra(); };
  inp.onkeydown = (e) => { if (e.key === "Enter") { const t = cercaFA(inp.value, FA.righe || [], 1)[0]; if (t && !FA.scelto) { FA.scelto = t; inp.value = t.nome; } tend.hidden = true; bottone(); } };
  btn.onclick = apri; bottone();
}
