// Mini app «Quasi Fanta» · gestione.js — Gestione (admin) e Dev: pannello, quintetti, calcolo, riassegna, broadcast.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Gestione (admin) e Dev ───────────────────────────────────────────────────────────────────────────────────────
const G = { vista: "home" };
async function schermataGestione() {
  const c = $("#corpo");
  const viste = [["home", "Home"], ["trade", "Trade"], ["pannello", "Pannello"], ["quintetti", "Quintetti"], ["yahoo", "Yahoo"], ["calcolo", "Calcolo"], ...(veste() === "dev" ? [["dev", "Dev"]] : [])];
  const testa = `<div class="seg seg-scorre">${viste.map(([k, n]) => `<a data-v="${k}" class="${G.vista === k ? "on" : ""}">${n}</a>`).join("")}</div>
    ${G.vista === "quintetti" || G.vista === "calcolo" ? `<div class="chips" style="margin-bottom:10px">${chip("🔄 Aggiorna punteggi", "louca", "/update")}${chip("📋 Stato", "ipa", "/stato")}${chip("📥 Tabellini", "louca", "/tabellini")}</div>` : ""}`;
  const collega = () => { c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => { if (a.dataset.v !== G.vista) passo(); G.vista = a.dataset.v; schermataGestione(); }); collegaChip(c); };
  if (G.vista === "home") return gestioneHome(c, testa, collega);
  if (G.vista === "trade") return tradeAdmin(c, testa, collega);
  if (G.vista === "dev") return schermataDev(testa, collega);
  if (G.vista === "yahoo") return schermataYahoo(testa, collega);
  if (G.vista === "pannello") {
    // v9.4.0: le voci del pannello admin le dà il bot (quelle di /admin_menu per la fase): ognuna apre il suo flusso
    c.innerHTML = testa + `<p class="g">Chiedo al bot…</p>`; collega();
    let d; try { d = await az("main", "pannello.admin"); } catch (e) { return errore(e); }
    c.innerHTML = testa + `<div class="g" style="margin:0 2px 6px">${telegramHtml(d.titolo).replace(/\n/g, " · ")}</div>
      <div class="griglia2">${d.voci.map((v, i) => `<a class="az2" data-p="${i}">${E(v.testo)}</a>`).join("")}</div>
      <div class="sez">Giornata</div><div class="griglia2">
        <a class="az2" data-vv="yahoo">🔍 Controllo Yahoo</a><a class="az2" data-vv="quintetti">🏀 Quintetti e panchine</a><a class="az2" data-vv="calcolo">🧮 Calcolo e convalida</a>
        ${[["📋 Stato della giornata", "ipa", "/stato"], ["🔄 Aggiorna punteggi", "louca", "/update"], ["📥 Tabellini", "louca", "/tabellini"]]
          .map(([n, b, cmd]) => `<a class="az2" data-bot="${b}" data-c="${cmd}">${n}</a>`).join("")}</div>
      <p class="g" style="margin:8px 4px">Ogni voce apre il flusso del bot qui, coi suoi bottoni e le sue conferme.</p>`;
    collega();
    c.querySelectorAll("[data-vv]").forEach((a) => a.onclick = () => { passo(); G.vista = a.dataset.vv; schermataGestione(); });
    c.querySelectorAll("[data-p]").forEach((a) => a.onclick = async () => { const v = d.voci[+a.dataset.p];
      apriRisposta(v.testo, "main"); await sequenza("main", [{ tipo: "comando", testo: "/admin_menu" }, { tipo: "bottone", data: v.data }]); });
    return;
  }
  c.innerHTML = testa + `<p class="g">Chiedo al bot…</p>`; collega();
  if (G.vista === "quintetti") {
    let d; try { d = await az("ipa", "giornata.quintetti"); } catch (e) { return errore(e); }
    if (!d.giornata) { c.innerHTML = testa + `<div class="card">Nessuna giornata.</div>`; return collega(); }
    const n = d.giornata.numero, sq = d.squadre;
    c.innerHTML = testa + `<div class="card"><h3>G${n} · ${d.chiusa ? "chiusa" : "scadenza " + ora(d.giornata.prima_partita)}</h3>
      <span class="g">Quintetti confermati ${sq.filter((t) => t.quintetto === "confermato").length}/${sq.length} · panchine ${sq.filter((t) => t.panchina).length}/${sq.length}${d.chiusa ? ` · controllate ${sq.filter((t) => t.controllo).length}/${sq.length}` : ""}</span></div>
      <div class="card">${sq.map((t) => `<div class="riga" data-t="${t.id}"><span><b>${E(t.nome)}</b>${t.solo_bot ? " 🤖" : ""}<br><span class="g">${t.problemi.length ? `<span class="ko">${E(t.problemi.join("; "))}</span>` : ""}</span></span>
        <span style="text-align:right">${{ confermato: '<span class="st v">✅</span>', modificato: '<span class="st d">✏️</span>', niente: '<span class="st x">—</span>' }[t.quintetto]}
        ${t.panchina ? '<span class="st v">🪑</span>' : '<span class="st x">❌</span>'}${d.chiusa ? (t.controllo ? (t.controllo.solo_bot ? ' <span class="st b">🤖</span>' : ' <span class="st v">☑️</span>') : ' <span class="st d">⬜</span>') : ""}</span></div>`).join("")}</div>
      <span class="g">✅ confermato · ✏️ modificato · 🪑 panchina · ☑️ controllata su Yahoo</span>`;
    collega();
    c.querySelectorAll("[data-t]").forEach((el) => el.onclick = () => {
      const t = sq.find((x) => x.id === el.dataset.t);
      const voci = [["🏀 Quintetto e panchina", () => { chiudiFoglio(); S.team = t.id; Q.team = t.id; Q.forza = true; Q.daGestione = true; vai("giornata"); }],   // v9.4.23: da Gestione la correzione è voluta
        ...(d.chiusa && !(t.controllo && t.controllo.solo_bot) ? [[t.controllo ? "⬜ Togli il controllo" : "☑️ Segna controllata", async () => { apriRisposta(t.nome, "ipa"); await sequenza("ipa", [{ tipo: "comando", testo: `/controlli ${n}` }, { tipo: "bottone", data: `ck:${n}:${t.id}` }]); }]] : []),
        ...(!d.chiusa ? [["🔔 Avvisa il GM (promemoria della giornata)", () => lancia("ipa", `/avvisa_squadra ${t.nome}`, "Avviso")]] : []),
        ...(veste() === "dev" ? [["👁 Anteprima del promemoria (a te)", () => lancia("ipa", `/dev_promemoria ${t.nome}`, "Promemoria")]] : []),
        ["⚔️ La sua partita", () => lancia("louca", `/partita ${t.nome}`, "Partita")]];
      apriFoglio(t.nome, `<div class="card">${voci.map(([x], i) => `<div class="az" data-i="${i}"><span>${x}</span></div>`).join("")}</div>`);
      $("#foglio-corpo").querySelectorAll(".az").forEach((a) => a.onclick = () => voci[+a.dataset.i][1]());
    });
    return;
  }
  let d; try { d = await az("louca", "giornata.calcolo", G.n ? { numero: G.n } : {}); } catch (e) { return errore(e); }
  if (!d.giornata) { c.innerHTML = testa + `<div class="card">Nessuna giornata iniziata.</div>`; return collega(); }
  const n = d.giornata.numero, cal = d.calcolo;
  c.innerHTML = testa + `<div class="chips" style="margin-bottom:8px"><a data-g="${n - 1}">◀ G${n - 1}</a><a class="on">G${n}</a><a data-g="${n + 1}">G${n + 1} ▶</a></div>
    <div class="notti">${d.notti.map((x) => { const dd = ggmm(x.data);
      return `<div><b>${dd}</b> <span class="g">${x.partite} partite</span><br>${x.futura ? '<span class="g">da giocare</span>' : x.in_corso ? "🔴 in corso" : x.congelata ? "🧊 congelata" : "🔄 aperta"}${x.senza_tabellino ? `<br><span class="wa">⚠️ ${x.senza_tabellino} senza tabellino</span>` : ""}
        <div class="chips" style="margin-top:6px">${x.futura || x.in_corso ? "" : x.congelata ? chip("Scongela", "louca", `/scongela_notte ${dd}`) : chip("Ricontrolla", "louca", `/ricontrolla ${dd}`) + chip("Congela", "louca", `/congela_notte ${dd}`)}</div></div>`; }).join("")}</div>
    <div class="card"><h3>Giornata ${n}</h3><span class="g">${cal ? `calcolo v${cal.versione} del ${ora(cal.calcolato)} · ${cal.convalidato ? "✅ convalidata " + ora(cal.convalidato) : "⏳ da convalidare"}` : "non ancora calcolata"}</span>
      <div class="chips" style="margin-top:8px">${chip("Calcola", "louca", `/calcola ${n}`)}${chip("Ricalcola", "louca", `/ricalcola ${n}`)}${chip("Storico", "louca", `/storico_calcolo ${n}`)}${chip("Live", "louca", `/live_results ${n}`)}</div>
      ${cal && cal.stato === "da_convalidare" ? `<button class="btn" id="convalida">✅ Convalida v${cal.versione}</button>` : ""}
      ${cal && cal.avvisi.length ? `<div style="margin-top:8px">${cal.avvisi.map((a) => `<div class="wa" style="font-size:12.5px">⚠️ ${E(typeof a === "string" ? a : JSON.stringify(a))}</div>`).join("")}</div>` : ""}</div>
    ${cal ? `<div class="card">${cal.risultati.map((r) => `<div class="riga" style="cursor:default"><span>${E(r.casa_nome)}<br>${E(r.trasferta_nome)}</span><span class="n" style="text-align:right">${virgola(r.punti_casa, 2)}<br>${virgola(r.punti_trasferta, 2)}</span></div>`).join("")}</div>` : ""}`;
  collega();
  c.querySelectorAll("[data-g]").forEach((a) => a.onclick = () => { G.n = +a.dataset.g; schermataGestione(); });
  const cv = $("#convalida");
  if (cv) cv.onclick = async () => {
    if (!cv.dataset.sicuro) { cv.dataset.sicuro = "1"; cv.textContent = `Sicuro? Convalida G${n} v${cal.versione}`; return; }
    apriRisposta(`Convalida G${n}`, "louca");
    S.conv = [{ tipo: "messaggio", id: 1, testo: `Proposta G${n} v${cal.versione}`, tastiera: [[{ testo: "✅ Convalida", data: `rc:ok:${n}:${cal.versione}` }]] }];
    await sequenza("louca", [{ tipo: "bottone", data: `rc:ok:${n}:${cal.versione}` }]);
  };
}

// ── Dev (v9.4.0): stato dei bot, riassegna una squadra, broadcast ai GM, i comandi dev più usati ─────────────────
async function schermataDev(testa, collega) {
  const c = $("#corpo");
  c.innerHTML = testa + `<div class="card"><h3>Bot</h3>${S.bot.map((b) => `<div class="riga" style="cursor:default"><span>${b.vivo ? "🟢" : "🔴"} ${E(b.nome)}</span><span class="g">${b.comandi.length} comandi</span></div>`).join("")}
      <div class="chips" style="margin-top:8px">${[["Versioni", "/dev_version"], ["Salute", "/dev_salute"], ["Job", "/job_status"], ["Log", "/dev_log"], ["Backup", "/backup"], ["Coerenza", "/dev_coerenza"]].map(([n, cmd]) => chip(n, "main", cmd)).join("")}</div></div>
    <div class="card"><h3>👤 Riassegna una squadra</h3>
      <select class="campo" id="ri-t">${S.squadre.map((t) => `<option value="${t.id}">${E(t.nome)} · ${E(t.gm_nome || "")}</option>`).join("")}</select>
      <div class="nums"><label class="nm">Id Telegram del nuovo GM<input id="ri-id" inputmode="numeric" placeholder="123456789"></label><label class="nm">Nome<input id="ri-nome" maxlength="40" placeholder="Giulio"></label></div>
      <span class="g" id="ri-anteprima"></span>
      <button class="btn s" id="ri-vai">Prepara (il bot chiede conferma)</button>
      <span class="g">L'id lo trovi col bot @userinfobot, o in /registro se ha già scritto ai bot.</span></div>
    <div class="card"><h3>📢 Broadcast ai GM</h3>
      <div class="sez0">A chi <span class="g">(nessuna scelta = tutti)</span></div>
      <div id="bc-sq">${S.squadre.map((t) => `<a class="pill" data-bsq="${t.id}">${E(t.nome)}</a>`).join("")}</div>
      <div class="chips" style="margin-bottom:6px">${[["<b>", "</b>", "Grassetto"], ["<i>", "</i>", "Corsivo"], ["<u>", "</u>", "Sottolineato"], ['<a href="https://">', "</a>", "Link"]].map(([a, b, n], i) => `<a data-fmt="${i}">${n}</a>`).join("")}</div>
      <textarea class="campo" id="bc-testo" rows="5" placeholder="Il messaggio per i GM (HTML di Telegram)"></textarea>
      <div class="sez0">Anteprima, com'è su Telegram</div><div class="msg" id="bc-ante"><span class="g">—</span></div>
      <button class="btn" id="bc-vai">Manda a tutti i GM</button></div>`;
  collega();
  const FMT = [["<b>", "</b>"], ["<i>", "</i>"], ["<u>", "</u>"], ['<a href="https://">', "</a>"]];
  const ta = $("#bc-testo"), ante = () => { $("#bc-ante").innerHTML = ta.value.trim() ? telegramHtml(ta.value) : '<span class="g">—</span>'; };
  ta.oninput = ante;
  c.querySelectorAll("[data-fmt]").forEach((a) => a.onclick = () => { const [x, y] = FMT[+a.dataset.fmt], i = ta.selectionStart, j = ta.selectionEnd;
    ta.value = ta.value.slice(0, i) + x + ta.value.slice(i, j) + y + ta.value.slice(j); ta.focus(); ante(); });
  const scelte = new Set();
  const nGm = () => new Set(S.squadre.filter((t) => !scelte.size || scelte.has(t.id)).flatMap((t) => t.gm_ids || [])).size;
  const bv = $("#bc-vai"), etichetta = () => { bv.dataset.sicuro = ""; bv.textContent = `Manda a ${nGm()} GM${scelte.size ? ` di ${scelte.size} squadre` : ""}`; };
  etichetta();
  c.querySelectorAll("[data-bsq]").forEach((a) => a.onclick = () => { scelte.has(a.dataset.bsq) ? scelte.delete(a.dataset.bsq) : scelte.add(a.dataset.bsq); a.classList.toggle("on"); etichetta(); });
  bv.onclick = async () => {
    const t = ta.value.trim(); if (!t) return;
    if (!bv.dataset.sicuro) { bv.dataset.sicuro = "1"; bv.textContent = `Sicuro? Parte subito a ${nGm()} GM`; return; }
    const testa = scelte.size ? `squadre: ${S.squadre.filter((x) => scelte.has(x.id)).map((x) => x.nome).join(", ")}\n` : "";
    apriRisposta("Broadcast", "main"); await invia({ tipo: "comando", testo: `/broadcast ${testa}${t}` }); etichetta();
  };
  const prev = () => { const t = S.squadre.find((x) => x.id === $("#ri-t").value) || {}; const n = $("#ri-nome").value.trim();
    $("#ri-anteprima").textContent = n ? `${t.nome}: ${t.gm_nome || "?"} → ${n}` : ""; };
  $("#ri-t").onchange = prev; $("#ri-nome").oninput = prev;
  $("#ri-vai").onclick = async () => { const t = $("#ri-t").value, id = $("#ri-id").value.trim(), n = $("#ri-nome").value.trim();
    if (!/^-?\d{4,}$/.test(id) || !n) { if (tg && tg.showAlert) tg.showAlert("Servono l'id Telegram (un numero) e il nome."); return; }
    apriRisposta("Riassegna", "main"); await invia({ tipo: "comando", testo: `/riassegna ${t} ${id} ${n}` }); };
}

// ── Controllo Yahoo veloce (v9.4.7, Luca 23/12: «il controllo del quintetto rispetto a quello di Yahoo, una cosa fast») ──
// Una squadra alla volta, grande: «✅ Uguale a Yahoo» la segna e passa subito alla prossima da fare, mentre il bottone
// del bot (cq:ok, lo stesso di /controllo_quintetto) parte dietro, in fila. «✏️ Correggi»: tocchi un ruolo, scegli il
// giocatore (o vuoto, 0 punti) → cq:s; poi «✅ Fatto» → cq:fine. Le pastiglie in alto: tutte le squadre, ☑️ fatte, tocchi
// per saltare lì. Finita la fila, ricarica dal bot e avvisa se qualcosa non è stato segnato.
const Y = { d: null, i: 0, modifica: false, fila: Promise.resolve(), in_fila: 0, mie: new Set() };
function inviaMuto(bot, richiesta) {           // una richiesta alla coda senza aprire la conversazione; in fila
  Y.in_fila++; aggiornaFila();
  const p = Y.fila.then(async () => {
    try {
      const { id } = await api("/api/esegui", { bot, ...richiesta });
      const t0 = Date.now();
      while (Date.now() - t0 < 120000) {
        const r = await api(`/api/richiesta/${id}`);
        if (["fatta", "errore", "scaduta"].includes(r.stato)) return r;
        await new Promise((ok) => setTimeout(ok, 400));
      }
      return { stato: "scaduta" };
    } catch (e) { return { stato: "errore", errore: e.message }; }
    finally { Y.in_fila--; aggiornaFila(); if (!Y.in_fila) riconcilia(); }
  });
  Y.fila = p.catch(() => {});
  return p;
}
function aggiornaFila() { const f = $("#y-fila"); if (f) f.textContent = Y.in_fila ? `⏳ ${Y.in_fila} in invio al bot…` : "✓ tutto mandato"; }
async function riconcilia() {
  if (!Y.d || G.vista !== "yahoo") return;
  let d; try { d = await az("ipa", "controllo.yahoo", { numero: Y.d.giornata }); } catch (e) { return; }
  const mancano = [...Y.mie].filter((id) => !(d.squadre.find((t) => t.id === id) || {}).controllata);
  Y.mie.clear(); const cur = (Y.d.squadre[Y.i] || {}).id;
  Y.d = d; Y.i = Math.max(0, d.squadre.findIndex((t) => t.id === cur));
  if (mancano.length && tg && tg.showAlert) tg.showAlert("Il bot non ha segnato: " + mancano.map((id) => nomeTeam(id)).join(", ") + ". Riprova.");
  disegnaYahoo();
}
async function schermataYahoo(testa, collega) {
  const c = $("#corpo"); c.innerHTML = testa + `<p class="g">Chiedo al bot…</p>`; collega();
  try { Y.d = await az("ipa", "controllo.yahoo"); } catch (e) { return errore(e); }
  Y.testa = testa; Y.collega = collega; Y.modifica = false;
  const prima = Y.d.squadre ? Y.d.squadre.findIndex((t) => !t.controllata) : -1; Y.i = prima < 0 ? 0 : prima;
  disegnaYahoo();
}
function prossimaYahoo(dopo) {
  const sq = Y.d.squadre, n = sq.length;
  for (let k = 1; k <= n; k++) { const j = (dopo + k) % n; if (!sq[j].controllata) return j; }
  return -1;
}
function disegnaYahoo() {
  const c = $("#corpo"), d = Y.d;
  if (!d.squadre || !d.squadre.length) { c.innerHTML = Y.testa + `<div class="card">${E(d.motivo || "Niente da controllare.")}</div>`; return Y.collega(); }
  const sq = d.squadre, fatte = sq.filter((t) => t.controllata).length, t = sq[Y.i];
  if (fatte === sq.length && !Y.modifica) {
    c.innerHTML = Y.testa + `<div class="card" style="text-align:center"><div style="font-size:40px">🎉</div><h3>G${d.giornata}: tutte controllate</h3>
      <span class="g">${sq.length} squadre · <span id="y-fila"></span></span><div class="chips" style="justify-content:center;margin-top:10px"><a data-vv="calcolo">🧮 Calcolo e convalida</a>${chip("☑️ /controlli", "ipa", `/controlli ${d.giornata}`)}</div></div>`;
    Y.collega(); aggiornaFila();
    c.querySelectorAll("[data-vv]").forEach((a) => a.onclick = () => { passo(); G.vista = a.dataset.vv; schermataGestione(); });
    return;
  }
  const gm = { confermato: "✅ confermato dal GM", modificato: "✏️ modificato dal GM", niente: "— il GM non ha confermato" }[t.gm];
  c.innerHTML = Y.testa + `<div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center"><b>🔍 G${d.giornata} · ${fatte}/${sq.length} controllate</b><span class="g" id="y-fila"></span></div>
      <div class="barra"><i style="width:${(fatte / sq.length * 100).toFixed(0)}%"></i></div>
      <div class="ypast">${sq.map((x, j) => `<a data-j="${j}" class="${j === Y.i ? "on" : ""} ${x.controllata ? "ok" : ""}">${x.controllata ? "☑️" : "⬜"} ${E(x.nome)}</a>`).join("")}</div></div>
    <div class="card"><div style="display:flex;gap:10px;align-items:center">${logo(t.id, t.nome, "logo")}<div style="flex:1"><b style="font-size:17px">${E(t.nome)}</b><br><span class="g">${gm}${t.controllata ? ` · ☑️ ${E(t.controllata.da_nome || "")}` : ""}</span></div></div>
      <div class="yform">${d.ruoli.map((r) => { const g = t.formazione[r];
        return `<a class="yslot ${Y.modifica ? "mod" : ""}" data-r="${r}"><small>${r}</small>${g ? foto(g, "av") : `<span class="av vuoto">0</span>`}<span>${g ? E(g.nome) : "vuoto"}</span></a>`; }).join("")}</div>
      ${Y.modifica ? `<p class="g" style="margin:8px 2px 0">Tocca il ruolo da cambiare, come su Yahoo. Il GM lo sa e va sul canale log.</p>
        <button class="btn" id="y-fatto" style="margin-top:10px">✅ Fatto, controllata</button><button class="btn s" id="y-annulla" style="margin-top:6px">Indietro</button>`
      : `<button class="btn" id="y-ok" style="margin-top:12px;font-size:17px;padding:14px">✅ Uguale a Yahoo</button>
        <div class="due" style="margin-top:6px"><button class="btn s" id="y-mod">✏️ Correggi</button><button class="btn s" id="y-salta">⏭ Salta</button></div>`}
    </div>`;
  Y.collega(); aggiornaFila();
  const n = d.giornata, haptic = () => { try { tg.HapticFeedback.impactOccurred("light"); } catch (e) { /* fuori da Telegram */ } };
  c.querySelectorAll(".ypast a").forEach((a) => a.onclick = () => { Y.i = +a.dataset.j; Y.modifica = false; disegnaYahoo(); });
  const avanti = () => { const j = prossimaYahoo(Y.i); if (j >= 0) Y.i = j; Y.modifica = false; disegnaYahoo(); };
  const segna = (cb) => { t.controllata = { da_nome: S.io.nome_telegram }; Y.mie.add(t.id); haptic(); inviaMuto("ipa", { tipo: "bottone", data: `${cb}:${n}:${t.id}`, messaggio: null }); avanti(); };
  const ok = $("#y-ok"); if (ok) ok.onclick = () => segna("cq:ok");
  const fa = $("#y-fatto"); if (fa) fa.onclick = () => segna("cq:fine");
  const mo = $("#y-mod"); if (mo) mo.onclick = () => { Y.modifica = true; disegnaYahoo(); };
  const an = $("#y-annulla"); if (an) an.onclick = () => { Y.modifica = false; disegnaYahoo(); };
  const sa = $("#y-salta"); if (sa) sa.onclick = () => { const j = prossimaYahoo(Y.i); Y.i = j >= 0 && j !== Y.i ? j : (Y.i + 1) % sq.length; disegnaYahoo(); };
  if (Y.modifica) c.querySelectorAll(".yslot").forEach((a) => a.onclick = () => {
    const r = a.dataset.r, voci = [...(t.roster[r] || []), { id: 0, nome: "🚫 Vuoto (0 punti)" }];
    apriFoglio(`${t.nome} · ${r}`, `<div class="card">${voci.map((g, k) => `<div class="riga" data-k="${k}"><span style="display:flex;gap:8px;align-items:center">${g.id ? foto(g, "av") : ""}${E(g.nome)}</span><span>${(t.formazione[r] || {}).id === g.id || (!t.formazione[r] && !g.id) ? "✓" : ""}</span></div>`).join("")}</div>`);
    $("#foglio-corpo").querySelectorAll("[data-k]").forEach((el) => el.onclick = () => {
      const g = voci[+el.dataset.k]; chiudiFoglio();
      t.formazione[r] = g.id ? { id: g.id, nome: g.nome, espn_id: g.espn_id } : null; haptic();
      inviaMuto("ipa", { tipo: "bottone", data: `cq:s:${n}:${t.id}:${r}:${g.id}`, messaggio: null });
      disegnaYahoo();
    });
  });
}

// v9.4.24 (Luca 24/12: «una home di gestione che ti suggerisce le prossime cose da fare in base al momento, che siano
// controllo quintetto, calcolo, date di nascita, controllo ruoli… va bene anche l'elenco ma accanto una home»): le cose
// da fare adesso, in ordine (calcolo da convalidare, panchine e quintetti prima della scadenza, controllo a giornata
// chiusa, voci della fase in offseason, dati da sistemare), poi quello che è a posto. Tutto dai bot, niente di stimato
async function gestioneHome(c, testa, collega) {
  c.innerHTML = testa + `<p class="g">Chiedo ai bot cosa c'è da fare…</p>`; collega();
  const [q, k, ctl, pan, y, ric] = await Promise.all([az("ipa", "giornata.quintetti").catch(() => null), az("louca", "giornata.calcolo").catch(() => null),
    az("main", "gestione.controlli").catch(() => null), az("main", "pannello.admin").catch(() => null), az("ipa", "controllo.yahoo", {}).catch(() => null),
    az("main", "gestione.richieste").catch(() => null)]);
  if (S.tab !== "gestione" || G.vista !== "home") return;
  const card = (liv, titolo, quando, testo, bottoni) => `<div class="cd ${liv === "ora" ? "rosso" : liv === "presto" ? "urg" : ""}"><div class="cdt"><b>${titolo}</b>${quando ? `<span class="st ${liv === "ora" ? "d" : "b"}">${quando}</span>` : ""}</div>
    ${testo ? `<span class="g">${testo}</span>` : ""}${bottoni ? `<div class="chips" style="margin-top:8px">${bottoni}</div>` : ""}</div>`;
  const fare = [], aPosto = [];
  // 0. v9.4.26 (Luca 25/12: «sulla home devono essere presenti le richieste pending fatte al gruppo admin»): le trade in
  // approvazione (Approva / Rifiuta qui, con la conferma: lo stesso bottone del gruppo), le altre richieste (si decidono
  // nel gruppo admin, dove il messaggio ha i dati) e gli accessi al bot
  const gg = (n) => n == null ? "" : n === 0 ? "da oggi" : n === 1 ? "da ieri" : `da ${n} giorni`;
  if (ric && ric.trade.length)
    fare.push(card("ora", `🔄 Trade da approvare (${ric.trade.length})`, "adesso", "",
      "") .replace(/<\/div>$/, ric.trade.map((t, i) => `<div class="riga" style="display:block;cursor:default"><b>${E(t.label)}</b> <span class="g">${E(t.squadre.join(" · "))} · ${gg(t.giorni)}</span>
        <div class="g" style="margin:2px 0 6px">${E(t.cosa)}</div><div class="chips"><a data-tr="ok:${i}">✅ Approva</a><a data-tr="no:${i}">❌ Rifiuta</a></div></div>`).join("") + "</div>"));
  else if (ric) aPosto.push("nessuna trade da approvare");
  const altreR = ric ? [...ric.richieste.map((r) => ({ t: `${r.etichetta} · ${r.squadra} · ${r.giocatore}`, g: r.giorni })),
    ...ric.accessi.map((a) => ({ t: `🔑 Accesso al bot · ${a.nome}${a.username ? " @" + a.username : ""}`, g: a.giorni }))] : [];
  if (altreR.length)
    fare.push(card(altreR.some((r) => r.g >= 5) ? "ora" : "presto", `📨 Richieste agli admin (${altreR.length})`, "nel gruppo admin",
      altreR.map((r) => `${E(r.t)} <span class="${r.g >= 5 ? "ko" : "g"}">· ${gg(r.g)}</span>`).join("<br>") + '<br><span class="g">Si decidono dal messaggio nel gruppo admin (a 7 giorni scadono).</span>', ""));
  else if (ric) aPosto.push("nessuna richiesta agli admin");
  // 1. il calcolo da convalidare
  if (k && k.giornata && k.calcolo && k.calcolo.stato === "da_convalidare")
    fare.push(card("ora", `🧮 Convalida il calcolo della G${k.giornata.numero}`, "adesso",
      `calcolo v${k.calcolo.versione} · ${k.calcolo.avvisi.length ? `${k.calcolo.avvisi.length} avvisi da guardare` : "nessun avviso"}`, '<a data-gv="calcolo">Vai al calcolo</a>'));
  else if (k && k.giornata) aPosto.push(`calcolo della G${k.giornata.numero} ${k.calcolo ? "convalidato" : "non ancora da fare"}`);
  // 2. la giornata: prima della scadenza panchine e quintetti, a giornata chiusa il controllo
  if (q && q.giornata) {
    const sq = q.squadre, n = q.giornata.numero;
    if (!q.chiusa) {
      const senzaP = sq.filter((t) => !t.panchina), senzaQ = sq.filter((t) => t.quintetto === "niente"), probl = sq.filter((t) => t.problemi.length);
      if (senzaP.length || senzaQ.length || probl.length) {
        GH_MANCANO = [...new Set([...senzaP, ...senzaQ].map((t) => t.nome))];
        fare.push(card("presto", `🏀 Panchine e quintetti della G${n}`, `entro ${ora(q.giornata.prima_partita)}`,
          `Panchine ${sq.length - senzaP.length}/${sq.length} · quintetti ${sq.length - senzaQ.length}/${sq.length}` +
          (senzaP.length ? `<br>Senza panchina: ${E(senzaP.map((t) => t.nome).join(", "))}` : "") +
          (probl.length ? `<br><span class="ko">Con problemi: ${E(probl.map((t) => t.nome).join(", "))}</span>` : ""),
          `<a data-gv="quintetti">Apri Quintetti</a>${GH_MANCANO.length ? `<a data-avvisa="1">🔔 Avvisa chi manca (${GH_MANCANO.length})</a>` : ""}`));
      } else aPosto.push(`panchine e quintetti della G${n} tutti a posto`);
    }
  }
  // il controllo su Yahoo (Luca 24/12: «se abbiamo fatto le 24 squadre è fatto»): la giornata chiusa da controllare
  // (controllo.yahoo, la stessa di /controllo_quintetto), le squadre segnate controllate sul totale (le «solo bot» no)
  if (y && y.giornata && !y.motivo && (y.squadre || []).length) {
    const manca = y.squadre.filter((t) => !t.controllata), tot = y.squadre.length;
    if (manca.length) fare.push(card("presto", `🔍 Controllo Yahoo della G${y.giornata}`, `${tot - manca.length}/${tot} fatte`,
      `Mancano: ${E(manca.map((t) => t.nome).join(", "))}`, '<a data-gv="yahoo">Apri Yahoo</a><a data-gv="quintetti">Quintetti</a>'));
    else aPosto.push(`controllo Yahoo della G${y.giornata}: ${tot}/${tot} squadre`);
  }
  // 4. i dati da sistemare (i controlli di /report_dati). v9.4.25 (Luca 24/12: «va fatto un modo di chiudere questi avvisi,
  // altrimenti restano per sempre»): ✕ nasconde un controllo finché le sue righe restano quelle; se cambiano, torna
  const visti = (l) => l.map((x, i) => ({ ...x, i })).filter((x) => !nascosto(x));
  const ds = ctl ? visti(ctl.da_sistemare) : [], inf = ctl ? visti(ctl.info) : [];
  const nNasc = ctl ? ctl.da_sistemare.length + ctl.info.length - ds.length - inf.length : 0;
  const rigaCtl = (x, tipo) => `<div class="riga"><span style="flex:1;cursor:pointer" data-${tipo}="${x.i}">${E(x.titolo)}</span><span class="n" style="cursor:pointer" data-${tipo}="${x.i}">${x.n} ›</span><a class="via-ctl" data-nascondi="${tipo}:${x.i}" title="Nascondi finché non cambia" aria-label="Nascondi">✕</a></div>`;
  if (ds.length)
    fare.push(`<div class="cd urg"><div class="cdt"><b>🩺 Dati da sistemare</b><span class="st b">${ds.length === 1 ? "1 controllo" : ds.length + " controlli"}</span></div>
      ${ds.map((x) => rigaCtl(x, "ctl")).join("")}
      <div class="chips" style="margin-top:6px">${chip("📄 /report_dati", "main", "/report_dati")}</div></div>`);
  if (ctl) aPosto.push(...ctl.a_posto.map((t) => t.toLowerCase()));
  let h = testa + `<div class="g" style="margin:0 2px 8px">${ctl ? E(ctl.fase_nome) : pan ? telegramHtml(pan.titolo).replace(/\n/g, " · ") : ""}${q && q.giornata ? ` · G${q.giornata.numero} ${q.chiusa ? "chiusa" : "· scadenza " + ora(q.giornata.prima_partita)}` : ""}</div>`;
  h += fare.length ? fare.join("") : '<div class="card">Niente da fare adesso 🎉</div>';
  if (inf.length) h += `<div class="sez">Da sapere</div><div class="card">${inf.map((x) => rigaCtl(x, "info")).join("")}</div>`;
  if (nNasc) h += `<p class="g" style="margin:0 4px 10px">${nNasc === 1 ? "1 controllo nascosto" : nNasc + " controlli nascosti"} (tornano se cambiano) · <a id="mostra-ctl" style="cursor:pointer;color:var(--acc)">mostrali</a></p>`;
  if (aPosto.length) h += `<div class="sez">A posto</div><p class="g" style="margin:0 4px 10px">${E(aPosto.join(" · "))}</p>`;
  h += `<p class="g" style="margin:4px">Le voci della fase e tutto il resto sono nel <a data-gv="pannello" style="cursor:pointer;color:var(--acc)">Pannello</a>.</p>`;
  c.innerHTML = h; collega();
  c.querySelectorAll("[data-gv]").forEach((a) => a.onclick = () => { passo(); G.vista = a.dataset.gv; schermataGestione(); });
  const tabella = (x) => apriFoglio(x.titolo, `<div class="card"><span class="g">${E(x.nota || "")}</span>
    <div class="scroll"><table class="hot"><thead><tr>${x.colonne.map((t) => `<th>${E(t)}</th>`).join("")}</tr></thead>
    <tbody>${x.righe.map((r) => `<tr>${r.map((v) => `<td>${E(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
    ${x.n > x.righe.length ? `<span class="g">… e altre ${x.n - x.righe.length}: tutte in /report_dati.</span>` : ""}</div>`);
  c.querySelectorAll("[data-ctl]").forEach((a) => a.onclick = () => tabella(ctl.da_sistemare[+a.dataset.ctl]));
  c.querySelectorAll("[data-tr]").forEach((a) => a.onclick = () => {      // prima la conferma, poi il bottone del gruppo
    const [esito, i] = a.dataset.tr.split(":"), t = ric.trade[+i], ok = esito === "ok";
    apriFoglio(ok ? "✅ Approva la trade" : "❌ Rifiuta la trade", `<div class="card"><b>${E(t.label)}</b><br><span class="g">${E(t.squadre.join(" · "))}</span><p>${E(t.cosa)}</p>
      <p class="g">${ok ? "Si esegue subito e va sul canale, a nome tuo." : "Le squadre ricevono l'avviso del rifiuto."}</p>
      <button class="btn" id="tr-si">${ok ? "Approva ed esegui" : "Rifiuta"}</button><button class="btn s" id="tr-no">Annulla</button></div>`);
    $("#tr-no").onclick = chiudiFoglio;
    $("#tr-si").onclick = async () => { apriRisposta(t.label, "main"); await sequenza("main", [{ tipo: "bottone", data: `trade_admin:${esito}:${t.id}` }]); };
  });
  c.querySelectorAll("[data-nascondi]").forEach((a) => a.onclick = () => { const [t, i] = a.dataset.nascondi.split(":");
    nascondi((t === "ctl" ? ctl.da_sistemare : ctl.info)[+i]); gestioneHome(c, testa, collega); });
  const mo = c.querySelector("#mostra-ctl"); if (mo) mo.onclick = () => { salvaNascosti({}); gestioneHome(c, testa, collega); };
  c.querySelectorAll("[data-info]").forEach((a) => a.onclick = () => tabella(ctl.info[+a.dataset.info]));
  const av = c.querySelector("[data-avvisa]");
  if (av) av.onclick = () => {                                   // prima la conferma: è un messaggio a ogni GM
    apriFoglio("🔔 Avvisa chi manca", `<div class="card"><p>Il promemoria della giornata (<code>/avvisa_squadra</code>) a: <b>${E(GH_MANCANO.join(", "))}</b>.</p>
      <button class="btn" id="av-si">Manda ${GH_MANCANO.length} avvisi</button><button class="btn s" id="av-no">Annulla</button></div>`);
    $("#av-no").onclick = chiudiFoglio;
    $("#av-si").onclick = async () => { const chi = [...GH_MANCANO]; apriRisposta("Avvisi", "ipa");
      await sequenza("ipa", chi.map((n) => ({ tipo: "comando", testo: `/avvisa_squadra ${n}` }))); };
  };
}
let GH_MANCANO = [];
// i controlli nascosti: in questo telefono (localStorage, che in qualche app può non esserci: allora non si nascondono),
// per titolo con la «firma» delle righe; se le righe cambiano la firma non torna e il controllo si rivede
const firmaCtl = (x) => `${x.n}|${x.righe.map((r) => r.join("\u0001")).join("\u0002")}`.slice(0, 4000);
function leggiNascosti() { try { return JSON.parse(localStorage.getItem("gestione.nascosti") || "{}"); } catch (e) { return {}; } }
function salvaNascosti(m) { try { localStorage.setItem("gestione.nascosti", JSON.stringify(m)); } catch (e) { /* niente localStorage */ } }
const nascosto = (x) => leggiNascosti()[x.titolo] === firmaCtl(x);
function nascondi(x) { const m = leggiNascosti(); m[x.titolo] = firmaCtl(x); salvaNascosti(m); }

// v9.4.26 (Luca 25/12: «in gestione manca un ufficializza trade importante, con un builder fatto bene per gli admin per
// ufficializzare trade altrui»): il builder del Mercato in modo admin (T.admin): si parte senza squadre, fino a 4
// squadre qualsiasi, e si manda sempre come admin (pannello › Trade › Import: la bozza torna con «✅ Ufficializza ora»).
// Oppure si incolla il testo di una trade (dal gruppo, da un GM)
function tradeAdmin(c, testa, collega) {
  if (!T.admin) { T.admin = true; T.squadre = []; T.asset = []; T.an = null; T.vista = 0; T.pronta = false; }
  return schermataMercato(c, testa, collega);
}
