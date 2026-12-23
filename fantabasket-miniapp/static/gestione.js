// Mini app «Quasi Fanta» · gestione.js — Gestione (admin) e Dev: pannello, quintetti, calcolo, riassegna, broadcast.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Gestione (admin) e Dev ───────────────────────────────────────────────────────────────────────────────────────
const G = { vista: "pannello" };
async function schermataGestione() {
  const c = $("#corpo");
  const viste = [["pannello", "Pannello"], ["quintetti", "Quintetti"], ["calcolo", "Calcolo"], ...(veste() === "dev" ? [["dev", "Dev"]] : [])];
  const testa = `<div class="seg">${viste.map(([k, n]) => `<a data-v="${k}" class="${G.vista === k ? "on" : ""}">${n}</a>`).join("")}</div>
    ${G.vista === "quintetti" || G.vista === "calcolo" ? `<div class="chips" style="margin-bottom:10px">${chip("🔄 Aggiorna punteggi", "louca", "/update")}${chip("📋 Stato", "ipa", "/stato")}${chip("📥 Tabellini", "louca", "/tabellini")}</div>` : ""}`;
  const collega = () => { c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => { G.vista = a.dataset.v; schermataGestione(); }); collegaChip(c); };
  if (G.vista === "dev") return schermataDev(testa, collega);
  if (G.vista === "pannello") {
    // v9.4.0: le voci del pannello admin le dà il bot (quelle di /admin_menu per la fase): ognuna apre il suo flusso
    c.innerHTML = testa + `<p class="g">Chiedo al bot…</p>`; collega();
    let d; try { d = await az("main", "pannello.admin"); } catch (e) { return errore(e); }
    c.innerHTML = testa + `<div class="g" style="margin:0 2px 6px">${telegramHtml(d.titolo).replace(/\n/g, " · ")}</div>
      <div class="griglia2">${d.voci.map((v, i) => `<a class="az2" data-p="${i}">${E(v.testo)}</a>`).join("")}</div>
      <div class="sez">Giornata</div><div class="griglia2">
        <a class="az2" data-vv="quintetti">🏀 Quintetti e panchine</a><a class="az2" data-vv="calcolo">🧮 Calcolo e convalida</a>
        ${[["📋 Stato della giornata", "ipa", "/stato"], ["🔄 Aggiorna punteggi", "louca", "/update"], ["📥 Tabellini", "louca", "/tabellini"]]
          .map(([n, b, cmd]) => `<a class="az2" data-bot="${b}" data-c="${cmd}">${n}</a>`).join("")}</div>
      <p class="g" style="margin:8px 4px">Ogni voce apre il flusso del bot qui, coi suoi bottoni e le sue conferme.</p>`;
    collega();
    c.querySelectorAll("[data-vv]").forEach((a) => a.onclick = () => { G.vista = a.dataset.vv; schermataGestione(); });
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
      const voci = [["🏀 Quintetto e panchina", () => { chiudiFoglio(); S.team = t.id; Q.team = t.id; Q.forza = !!d.chiusa || !(S.ctx && S.ctx.giornata && S.ctx.giornata.panchina.aperta); vai("giornata"); }],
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
