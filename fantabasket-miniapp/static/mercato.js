// Mini app «Quasi Fanta» · mercato.js — Mercato: la trade a due squadre.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Mercato: trade a due squadre ─────────────────────────────────────────────────────────────────────────────────
const T = { squadre: [], asset: [], dati: {}, an: null, vista: 0, timer: null };
async function schermataMercato() {
  const c = $("#corpo");
  if (!T.squadre.length) T.squadre = [S.io.squadra_id || S.team].filter(Boolean);
  const altre = S.squadre.filter((x) => !T.squadre.includes(x.id));
  if (T.squadre.length < 2) {
    c.innerHTML = `<div class="card"><h3>Nuova trade</h3>${!S.io.squadra_id ? `<span class="g">Prima squadra</span><select class="campo" id="t-a">${S.squadre.map((x) => `<option value="${x.id}" ${x.id === T.squadre[0] ? "selected" : ""}>${E(x.nome)}</option>`).join("")}</select>` : `<b>${E(nomeTeam(T.squadre[0]))}</b>`}
      <span class="g">Con chi?</span><select class="campo" id="t-b"><option value="">scegli…</option>${altre.map((x) => `<option value="${x.id}">${E(x.nome)}</option>`).join("")}</select>
      <span class="g">Per le trade a tre o più squadre: la dashboard o /build_trade.</span></div>
      <div class="griglia">${[["📋 Le mie trade", "/my_trades"], ["📝 Bozze", "/bozze_trade"], ["🔎 Trova una trade", "/trova_trade"], ["💰 Aste FA", "/lista_fa"]].map(([n, cmd]) => `<a data-bot="${cmd === "/lista_fa" ? "aste" : "main"}" data-c="${cmd}">${n}</a>`).join("")}</div>`;
    collegaChip(c);
    const a = $("#t-a"); if (a) a.onchange = () => { T.squadre[0] = a.value; };
    $("#t-b").onchange = async (ev) => { if (!ev.target.value) return; T.squadre = [T.squadre[0] || $("#t-a").value, ev.target.value]; schermataMercato(); };
    return;
  }
  caricando();
  try { for (const t of T.squadre) if (!T.dati[t]) T.dati[t] = await az("main", "squadra.asset", { team_id: t }); } catch (e) { return errore(e); }
  disegnaMercato(); anteprima();
}
function disegnaMercato() {
  const c = $("#corpo"), t = T.squadre[T.vista], d = T.dati[t], altra = T.squadre[1 - T.vista];
  const sel = (tipo, id) => T.asset.some((a) => a.tipo === tipo && (a.giocatore_id || a.pick_id) === id && a.da === t);
  const n = (x) => T.asset.filter((a) => a.da === x).length;
  const per = T.an ? Object.fromEntries(T.an.squadre.map((s) => [s.team_id, s])) : {};
  const riga = (tipo, id, testo, extra, ok = true) => `<div class="riga" data-tipo="${tipo}" data-id="${id}" style="${ok ? "" : "opacity:.45"}"><span style="display:flex;gap:10px;align-items:center"><span class="cb" style="width:20px;height:20px;border-radius:6px;border:2px solid #C4B5FD;${sel(tipo, id) ? "background:var(--acc);border-color:var(--acc)" : ""}"></span><span>${testo}</span></span><span class="n">${extra || ""}</span></div>`;
  const capRiga = (x) => { const s = per[x]; return s ? `${E(nomeTeam(x))} <b>${s.cap_prima} → <span class="${s.cap_dopo > s.tetto ? "ko" : ""}">${s.cap_dopo}M</span></b> · ${s.slot_dopo}/${s.slot_max}` : E(nomeTeam(x)); };
  c.innerHTML = `<div class="seg">${T.squadre.map((x, i) => `<a data-v="${i}" class="${i === T.vista ? "on" : ""}">${E(nomeTeam(x))} · ${n(x)}</a>`).join("")}</div>
    <div class="card"><h3>${E(d.nome)} cede a ${E(nomeTeam(altra))}</h3>
      ${d.giocatori.map((g) => riga("giocatore", g.giocatore_id, `<b>${E(g.nome)}</b> <span class="g">${E(g.ruolo || "")}${g.fm ? " · FM " + virgola(g.fm) : ""}</span>`, `${g.importo}M × ${Math.max(0, g.anni_residui)}`, g.scambiabile)).join("")}
      ${d.pick.map((p) => riga("pick", p.pick_id, `${p.anno} · ${p.round === 1 ? "1°" : "2°"} giro <span class="g">${p.orig === t ? "propria" : "da " + E(p.orig_nome)}</span>`)).join("")}
      ${d.diritti.map((x) => riga("diritti", x.giocatore_id, `Diritti di ${E(x.nome)}`)).join("")}</div>
    <div class="sticky"><div class="g" style="display:flex;justify-content:space-between;gap:8px"><span>${capRiga(T.squadre[0])}</span><span>${capRiga(T.squadre[1])}</span></div>
      ${T.an ? `<div style="font-size:12.5px;margin-top:4px">${T.an.ok ? '<span class="ok">✅ valida per il bot</span>' : T.asset.length ? `<span class="ko">❌ ${T.an.errori.length} problemi</span>` : '<span class="g">Tocca gli asset da scambiare</span>'}</div>` : ""}
      <button class="btn" id="t-rivedi" ${T.an && T.an.testo ? "" : "disabled"}>Rivedi e manda (${T.asset.length} asset)</button>
      <a class="g" id="t-nuova" style="display:block;text-align:center;margin-top:6px;cursor:pointer">Ricomincia</a></div>`;
  c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => { T.vista = +a.dataset.v; disegnaMercato(); });
  c.querySelectorAll("[data-tipo]").forEach((el) => el.onclick = () => {
    const tipo = el.dataset.tipo, id = +el.dataset.id;
    if (el.style.opacity) return;
    const i = T.asset.findIndex((a) => a.tipo === tipo && (a.giocatore_id || a.pick_id) === id && a.da === t);
    if (i >= 0) T.asset.splice(i, 1); else T.asset.push({ tipo, da: t, a: altra, ...(tipo === "pick" ? { pick_id: id } : { giocatore_id: id }) });
    disegnaMercato(); anteprima();
  });
  $("#t-rivedi").onclick = rivediTrade;
  $("#t-nuova").onclick = () => { T.squadre = []; T.asset = []; T.an = null; T.vista = 0; schermataMercato(); };
}
function anteprima() {
  clearTimeout(T.timer);
  T.asset.forEach((a) => { a.a = T.squadre.find((x) => x !== a.da); });
  T.timer = setTimeout(async () => {
    const k = JSON.stringify(T.asset);
    try { const an = await az("main", "trade.anteprima", { squadre: T.squadre, asset: T.asset }); if (k === JSON.stringify(T.asset) && S.tab === "mercato") { T.an = an; disegnaMercato(); } } catch (e) { /* si riprova al tocco dopo */ }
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
    const gm = S.io.squadra_id && T.squadre.includes(S.io.squadra_id);
    await sequenza("main", gm ? [{ tipo: "comando", testo: "/import_trade" }, { tipo: "testo", testo: an.testo }]
      : [{ tipo: "comando", testo: "/admin_menu" }, { tipo: "bottone", data: "adm:trade" }, { tipo: "bottone", data: "adm:trade_import" }, { tipo: "testo", testo: an.testo }]);
  };
}
