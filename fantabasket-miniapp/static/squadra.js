// Mini app «Quasi Fanta» · squadra.js — Squadra per ruoli, My Team (nomi e palette), la scheda di una pick, la scheda di un giocatore.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Squadra: per ruoli, con foto e logo (v9.4.0) ─────────────────────────────────────────────────────────────────
const ORDINE_RUOLI = { PG: 0, SG: 1, SF: 2, PF: 3, C: 4 };
const GRUPPO = (r) => ({ PG: "Guardie", SG: "Guardie", SF: "Ali", PF: "Ali", C: "Centri" })[r] || "Senza ruolo";
async function schermataSquadra() {
  const c = $("#corpo");
  caricando();
  let a, cap;
  try { [a, cap] = await Promise.all([az("main", "squadra.asset", { team_id: S.team }), az("main", "lega.cap_roster").catch(() => null), contesto()]); } catch (e) { return errore(e); }
  const r = cap ? cap.squadre.find((x) => x.id === S.team) : null, st = cap ? cap.stagione : null;
  const sq = S.squadre.find((x) => x.id === S.team) || {};
  const gg = [...a.giocatori].sort((x, y) => (ORDINE_RUOLI[x.ruolo] ?? 9) - (ORDINE_RUOLI[y.ruolo] ?? 9) || (y.fm || 0) - (x.fm || 0));
  const gruppi = {}; gg.forEach((g) => (gruppi[GRUPPO(g.ruolo)] = gruppi[GRUPPO(g.ruolo)] || []).push(g));
  const riga = (g) => `<div class="riga" data-g="${g.giocatore_id}">${foto(g)}<span style="flex:1"><b>${E(g.nome)}</b>${statoTag(g.stato)}${g.tipo === "rookie" ? ' <span class="tag b">rookie</span>' : ""}${g.tipo === "10day" ? ' <span class="tag b">10-day</span>' : ""}${g.rfa ? ' <span class="tag b">RFA</span>' : ""}<br>
      <span class="g">${E(g.ruolo || "—")}${g.posizioni && g.posizioni !== g.ruolo ? ` (${E(g.posizioni)})` : ""} · ${E(g.nba || "—")}${g.fm ? ` · ${a.fm_label} ${virgola(g.fm)}` : ""}</span></span><span class="n">${g.importo}M × ${Math.max(0, g.anni_residui)}</span></div>`;
  c.innerHTML = `${sceltaSquadra("squadra", (v) => { passo(); S.team = v; schermataSquadra(); }, true)}
    <div class="card"><div style="display:flex;gap:12px;align-items:center">${logo(S.team, a.nome, "logo l")}<div style="flex:1"><b style="font-size:17px">${E(a.nome)}</b><br><span class="g">GM ${E(sq.gm_nome || "")}</span></div>
      ${S.io.squadra_id === S.team || admin() ? `<a id="my-team" class="matita" title="${S.io.squadra_id === S.team ? "My Team: nomi e palette" : "Nomi della squadra"}">✏️</a>` : ""}</div>
      ${r ? `<div class="metriche">
          <div class="${r.tetto - r.cap[st] < 0 ? "ko" : ""}"><small>Cap libero</small><b>${r.tetto - r.cap[st]}M</b><span>${r.cap[st]} / ${r.tetto}M</span></div>
          <div class="${r.slot >= r.slot_max ? "ko" : ""}"><small>Slot liberi</small><b>${r.slot_max - r.slot}</b><span>${r.slot} / ${r.slot_max}</span></div>
          <div><small>G · A · C</small><b>${r.ruoli.G}·${r.ruoli.F}·${r.ruoli.C}</b><span>stagione ${String(st).slice(2)}-${String(+st + 1).slice(2)}</span></div></div>
        <div class="barra"><i style="width:${Math.min(100, r.cap[st] / r.tetto * 100).toFixed(0)}%"></i></div>` : ""}
      <div class="chips" style="margin-top:10px">${[["Roster", `/roster ${S.team}`], ["Assets", `/assets ${S.team}`], ["Pick", `/pick ${a.nome}`], ["Penalità", `/penalita ${a.nome}`],
        ...(S.io.squadra_id === S.team ? [["Registro", "/registro"], ["Rinnovi", "/prospetto_rinnovi"]] : []), ["Variazioni", `/team_diff ${S.team}`]].map(([n, cmd]) => chip(n, "main", cmd)).join("")}
</div></div>
    ${["Guardie", "Ali", "Centri", "Senza ruolo"].filter((k) => gruppi[k]).map((k) => `<div class="sez">${k} · ${gruppi[k].length}</div><div class="card">${gruppi[k].map(riga).join("")}</div>`).join("")}
    ${a.diritti.length ? `<div class="sez">Diritti · ${a.diritti.length}</div><div class="card">${a.diritti.map((d) => `<div class="riga" data-d="${d.giocatore_id}">${foto(d)}<span style="flex:1"><b>${E(d.nome)}</b><br><span class="g">${d.anno_draft ? "draft " + d.anno_draft : ""}</span></span></div>`).join("")}</div>` : ""}
    <div class="sez">Pick · ${a.pick.length}</div><div class="card">${a.pick.map((p) => `<div class="riga" data-pk="${p.pick_id}">${logo(p.orig, p.orig_nome, "logo s")}<span style="flex:1">${p.anno} · ${p.round === 1 ? "1°" : "2°"} giro</span><span class="g">${p.orig === S.team ? "propria" : "da " + E(p.orig_nome)}${p.protezioni ? " · protetta" : ""} ›</span></div>`).join("") || '<span class="g">—</span>'}</div>`;
  collegaChip(c);
  const mt = $("#my-team"); if (mt) mt.onclick = () => schermataMyTeam(S.team);
  c.querySelectorAll("[data-g]").forEach((el) => el.onclick = () => { const g = a.giocatori.find((x) => x.giocatore_id === +el.dataset.g);
    schedaGiocatore({ id: g.giocatore_id, nome: g.nome, espn_id: g.espn_id, nba: g.nba, ruolo: g.ruolo, media: g.fm, stato: g.stato, team_id: a.team_id,
                      contratto: `${g.importo}M × ${Math.max(0, g.anni_residui)}`, scambiabile: g.scambiabile }); });
  c.querySelectorAll("[data-pk]").forEach((el) => el.onclick = () => schedaPick(a.pick.find((x) => x.pick_id === +el.dataset.pk), a.team_id));
  c.querySelectorAll("[data-d]").forEach((el) => el.onclick = () => { const d = a.diritti.find((x) => x.giocatore_id === +el.dataset.d);
    schedaGiocatore({ id: d.giocatore_id, nome: d.nome, espn_id: d.espn_id, nba: d.nba, team_id: a.team_id, diritti: true }); });
}

// ── My Team: nomi e palette (v9.4.0). I nomi da /my_team (o /edit_team da admin), i colori da /palette: le stesse
//    conversazioni del bot, coi suoi controlli; la palette solo per la propria squadra (come /palette) ──────────────
const P = { team: null, d: null, colori: {} };
async function schermataMyTeam(team) {
  const c = $("#corpo"); caricando();
  try { P.d = await az("main", "squadra.info", { team_id: team }); } catch (e) { return errore(e); }
  P.team = team; P.colori = Object.fromEntries(P.d.colori.map((x) => [x.campo, x.scelto || ""]));
  disegnaMyTeam();
}
function coloreTesto(hex) { const n = parseInt(hex.slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255; return (r * 299 + g * 587 + b * 114) / 1000 > 150 ? "#1F2937" : "#FFFFFF"; }
function disegnaMyTeam() {
  const d = P.d, c = $("#corpo"), mia = S.io.squadra_id === P.team;
  // gli automatici li ricava dall'intestazione come il bot (roster.colori_effettivi, _mescola)
  const mescola = (hex, verso, q) => "#" + [1, 3, 5].map((i) => { const v = parseInt(hex.slice(i, i + 2), 16), t = verso === "bianco" ? 255 : 0;
    return Math.round(v + (t - v) * q).toString(16).padStart(2, "0"); }).join("").toUpperCase();
  const AUTO = { colore_riga1: ["bianco", 0.75], colore_sezione: ["bianco", 0.85], colore_pick: ["bianco", 0.90], colore_diritti: ["bianco", 0.95] };
  const testa = P.colori.colore_header || d.effettivi.header;
  const eff = (campo) => P.colori[campo] || (campo === "colore_header" ? testa : campo === "colore_riga2" ? "#FFFFFF" : mescola(testa, ...AUTO[campo]));
  const cambiati = d.colori.filter((x) => (P.colori[x.campo] || "") !== (x.scelto || ""));
  const prova = (bg, t) => `<div style="background:${bg};color:${coloreTesto(bg)};padding:5px 10px;font-size:12.5px">${t}</div>`;
  c.innerHTML = `<a class="g" id="mt-indietro" style="cursor:pointer">← Squadra</a>
    <div class="card" style="margin-top:6px"><div style="display:flex;gap:12px;align-items:center">${logo(P.team, d.nome, "logo l")}<div><b style="font-size:17px">${E(d.nome)}</b><br><span class="g">GM ${E(d.gm_nome || "")}</span></div></div></div>
    <div class="card"><h3>Nomi</h3><label class="nm">Nome della squadra<input id="mt-nome" maxlength="40" value="${E(d.nome || "")}"></label>
      <label class="nm" style="margin-top:6px;display:block">Nome del GM<input id="mt-gm" maxlength="40" value="${E(d.gm_nome || "")}"></label>
      <button class="btn s" id="mt-salva-nomi">Salva i nomi</button></div>
    ${mia ? `<div class="card"><h3>Palette di roster e assets</h3>
      ${d.colori.map((x) => `<div class="riga" style="cursor:default"><label style="display:flex;align-items:center;gap:10px;flex:1"><input type="color" data-c="${x.campo}" value="${eff(x.campo)}" style="width:38px;height:30px;border:0;background:none">
        <span>${E(x.etichetta)}<br><span class="g">${P.colori[x.campo] ? E(P.colori[x.campo].toUpperCase()) : "automatico · " + E(eff(x.campo))}</span></span></label>
        ${x.campo !== "colore_header" && P.colori[x.campo] ? `<a class="g" data-auto="${x.campo}" style="cursor:pointer">♻️ auto</a>` : ""}</div>`).join("")}
      <div class="sez0">Anteprima (come la disegna il bot, a grandi linee)</div>
      <div style="border-radius:10px;overflow:hidden;border:1px solid #0001">${prova(eff("colore_header"), `<b>${E((d.nome || "").toUpperCase())}</b> · roster`)}
        ${prova(eff("colore_riga1"), "PG Darius Garland · 19M × 2")}${prova(eff("colore_riga2"), "SG Stephon Castle · 14M × 3")}${prova(eff("colore_riga1"), "PF Anthony Davis · 28M × 2")}
        ${prova(eff("colore_sezione"), "Cap 115M / 150M · slot 10/15")}${prova(eff("colore_pick"), "Pick 2027 · 1° giro")}${prova(eff("colore_diritti"), "Diritti · Ryan Kalkbrenner")}</div>
      <button class="btn s" id="mt-vera" ${cambiati.length ? "" : "disabled"}>Anteprima vera dal bot (${cambiati.length})</button>
      <button class="btn" id="mt-salva" ${cambiati.length ? "" : "disabled"}>Salva la palette (${cambiati.length})</button></div>` : `<p class="g">La palette la sceglie il GM dalla sua mini app (come /palette).</p>`}`;
  $("#mt-indietro").onclick = () => schermataSquadra();
  c.querySelectorAll("input[type=color]").forEach((i) => i.oninput = () => { P.colori[i.dataset.c] = i.value.toUpperCase(); clearTimeout(P.t); P.t = setTimeout(disegnaMyTeam, 250); });
  c.querySelectorAll("[data-auto]").forEach((a) => a.onclick = () => { P.colori[a.dataset.auto] = ""; disegnaMyTeam(); });
  $("#mt-salva-nomi").onclick = async () => {
    const nome = $("#mt-nome").value.trim(), gm = $("#mt-gm").value.trim();
    const passi = [{ tipo: "comando", testo: mia ? "/my_team" : `/edit_team ${P.team}` }];
    if (nome && nome !== d.nome) passi.push({ tipo: "bottone", data: "myt:nome" }, { tipo: "testo", testo: nome });
    if (gm && gm !== d.gm_nome) passi.push({ tipo: "bottone", data: "myt:gm_nome" }, { tipo: "testo", testo: gm });
    if (passi.length === 1) return;
    apriRisposta("Nomi", "main"); await sequenza("main", passi); S.squadre = await az("main", "lega.squadre").catch(() => S.squadre);
  };
  const passiPalette = () => { const p = [{ tipo: "comando", testo: "/palette" }];
    for (const x of cambiati) p.push(...(P.colori[x.campo] ? [{ tipo: "bottone", data: `pal_campo:${x.campo}` }, { tipo: "testo", testo: P.colori[x.campo] }, { tipo: "bottone", data: `pal_ok:${x.campo}` }]
                                                    : [{ tipo: "bottone", data: `pal_campo:${x.campo}` }, { tipo: "bottone", data: `pal_auto:${x.campo}` }]));
    return p; };
  const v = $("#mt-vera"); if (v) v.onclick = async () => { apriRisposta("Anteprima della palette", "main"); await sequenza("main", [...passiPalette(), { tipo: "bottone", data: "pal_anteprima" }]); };
  const sv = $("#mt-salva"); if (sv) sv.onclick = async () => { apriRisposta("Palette", "main"); const r = await sequenza("main", [...passiPalette(), { tipo: "bottone", data: "pal_salva" }]);
    if (r && r.stato === "fatta") { P.d = await az("main", "squadra.info", { team_id: P.team }).catch(() => P.d); P.colori = Object.fromEntries(P.d.colori.map((x) => [x.campo, x.scelto || ""])); } };
}

// ── la scheda di una pick (v9.4.1, Luca 23/12: «pick cliccabili») ────────────────────────────────────────────────
function schedaPick(p, team) {
  const giro = p.round === 1 ? "1°" : "2°", orig = p.orig_nome || nomeTeam(p.orig);
  const voci = [["📜", "La sua storia", "main", `/pick ${orig} ${p.anno} ${p.round}`, null],
    ["🔁", "In una trade", "", "trade", chiuso("build_trade")],
    ["🗂", `Tutte le ${giro} giro ${p.anno}`, "main", `/pick_lega ${p.anno} ${p.round}`, null],
    ["🎯", `Tabellone del draft ${p.anno}`, "main", `/draft ${p.anno} ${p.round}`, null],
    ["👕", `Le pick di ${nomeTeam(team)}`, "main", `/pick ${nomeTeam(team)}`, null]];
  apriFoglio(`Pick ${p.anno} · ${giro} giro`, `<div class="card"><div style="display:flex;gap:12px;align-items:center">${logo(p.orig, orig, "logo l")}<div>
      <b style="font-size:16px">${p.anno} · ${giro} giro</b><br><span class="g">originaria di ${E(orig)} · ora di ${E(nomeTeam(team))}</span>
      ${p.protezioni ? `<br><span class="wa" style="font-size:12.5px">🛡 ${E(typeof p.protezioni === "string" ? p.protezioni : JSON.stringify(p.protezioni))}</span>` : ""}</div></div></div>
    <div class="griglia2">${voci.map(([i, n, , , m], k) => `<a class="az2 ${m ? "chiuso" : ""}" data-k="${k}">${i} ${E(n)}${m ? `<small>${E(m)}</small>` : ""}</a>`).join("")}</div>`);
  $("#foglio-corpo").querySelectorAll("[data-k]").forEach((el) => el.onclick = () => { const [, n, b, cmd, m] = voci[+el.dataset.k];
    if (m) { if (tg && tg.showAlert) tg.showAlert(m); return; }
    if (cmd === "trade") { chiudiFoglio(); T.squadre = [...new Set([S.io.squadra_id || S.team, team])].filter(Boolean); T.asset = [{ tipo: "pick", pick_id: p.pick_id, da: team }]; T.dati = {}; T.pronta = T.squadre.length >= 2; return vai("mercato"); }
    lancia(b, cmd, n); });
}


// ── la scheda di un giocatore: tutti i suoi comandi (v9.4.0); quelli da admin stanno in Gestione ──────────────────
function schedaGiocatore(g) {
  const mio = S.io.squadra_id && S.io.squadra_id === g.team_id, fa = !g.team_id;
  const voce = (icona, n, bot, cmd, motivo) => ({ icona, n, bot, cmd, motivo });
  const stat = [voce("🪪", "Scheda", "main", `/player ${g.nome}`), voce("🌙", "Prestazione", "main", `/prestazione ${g.nome}`),
    voce("📈", "Rendimento", "main", `/rendimento ${g.nome}`), voce("📊", "In carriera", "main", `/rendimento_carriera ${g.nome}`),
    voce("🪑", "Per situazione", "louca", `/rendimento_situazione ${g.nome}`), voce("🗂", "Carriera", "main", `/carriera ${g.nome}`), voce("🩹", "Status 7 giorni", "main", `/status_player ${g.nome}`),
    voce("↔️", "Confronto", "main", "confronto"), voce("⚖️", "Confr. carriera", "main", "confronto_carriera")];
  const altro = [voce("🔁", "In una trade", "", "trade", g.team_id && !g.diritti && g.scambiabile !== false ? chiuso("build_trade") : "Solo i giocatori sotto contratto"),
    voce("🔎", "Sue trade", "main", `/trova_trade ${g.nome}`), voce("👁", "Segui", "main", `/watch ${g.nome}`), voce("🙈", "Non seguire", "main", `/unwatch ${g.nome}`)];
  if (mio && !g.diritti) altro.push(voce("✂️", "Taglia", "main", `/taglia ${g.id}`, chiuso("taglia")));
  if (mio && g.diritti) altro.push(voce("📜", "Attiva i diritti", "main", "/attiva_diritti", chiuso("attiva_diritti")));
  if (fa && S.io.squadra_id && !g.diritti) altro.unshift(voce("💰", "Apri l'asta", "aste", `/nuova_fa ${g.nome}`));   // v9.4.15
  if (fa && S.io.squadra_id) altro.push(voce("📝", "10-day", "main", `/firma_10day ${g.nome}`, chiuso("firma_10day")));
  if (fa && S.io.squadra_id && !chiuso("scelgo")) altro.push(voce("🎯", "Scelgo al draft", "main", `/scelgo ${g.nome}`));
  const tutte = [...stat, ...altro];
  const bott = (v) => `<a class="az2 ${v.motivo ? "chiuso" : ""}" data-i="${tutte.indexOf(v)}">${v.icona} ${E(v.n)}${v.motivo ? `<small>${E(v.motivo)}</small>` : ""}</a>`;
  apriFoglio(g.nome, `<div class="card"><div style="display:flex;gap:12px;align-items:center">${foto(g, "av l")}<div><b style="font-size:16px">${E(g.nome)}</b>${statoTag(g.stato)}<br>
      <span class="g">${E(g.ruolo || (g.pos || []).join("/") || "")} · ${E(g.nba || "—")} · ${g.team_id ? E(nomeTeam(g.team_id)) : "free agent"}</span><br>
      <span class="g">${E(g.contratto || g.situazione || "")}${g.media ? ` · FM ${virgola(g.media)}` : ""}</span></div></div></div>
    <div class="card" id="st-g"><b>Status</b> <span class="g">· chiedo al bot…</span></div>
    <div class="sez">Statistiche</div><div class="griglia2">${stat.map(bott).join("")}</div>
    <div class="sez">Mercato e altro</div><div class="griglia2">${altro.map(bott).join("")}</div>
    <p class="g" style="margin:8px 4px">Ogni azione la fa il bot, con le sue regole e conferme.</p>`);
  statoGiocatore(g);
  $("#foglio-corpo").querySelectorAll(".az2").forEach((el) => el.onclick = () => {
    const v = tutte[+el.dataset.i];
    if (v.motivo) { if (tg && tg.showAlert) tg.showAlert(v.motivo); return; }
    if (v.cmd === "trade") { chiudiFoglio(); T.squadre = [...new Set([S.io.squadra_id || S.team, g.team_id])].filter(Boolean); T.asset = [{ tipo: "giocatore", giocatore_id: g.id, da: g.team_id }]; T.dati = {}; T.pronta = T.squadre.length >= 2; return vai("mercato"); }
    if (v.cmd.startsWith("confronto")) return scegliGiocatore(`${v.n}: ${g.nome} con…`, (h) => lancia("main", `/${v.cmd} ${g.nome} vs ${h.nome}`, v.n));
    lancia(v.bot, v.cmd, `${v.n} · ${g.nome}`);
  });
}

// v9.4.7 (Luca 23/12): nella scheda gli injury status degli ultimi 7 giorni, come /status_player
const COL_ST = { rosso: "var(--rosso,#B91C1C)", giallo: "#B45309", verde: "#15803D" };
async function statoGiocatore(g) {
  const box = $("#st-g"); if (!box) return;
  if (!puo("main", "giocatore.status")) { box.remove(); return; }
  let d; try { d = await az("main", "giocatore.status", { giocatore_id: g.id }); } catch (e) { box.innerHTML = `<b>Status</b> <span class="g">· ${E(e.message)}</span>`; return; }
  if (!$("#st-g")) return;                                     // scheda già chiusa
  const o = d.ora;
  const pill = !d.espn ? `<span class="stpill">sconosciuto</span>` : o
    ? `<span class="stpill" style="color:${COL_ST[o.colore]}">${E(o.stato)}${o.rientro ? ` · rientro ${o.rientro}` : ` dal ${o.dal}`}</span>`
    : `<span class="stpill" style="color:${COL_ST.verde}">Disponibile</span>`;
  // v9.4.31 (Luca 25/12: «qui non l'hai sistemato»): il tipo di infortunio in grassetto e il commento di ESPN intero
  // (prima il testo incollato, «Achilles Surgery DiVincenzo…», tagliato a 160 caratteri); senza aggiornamenti nella
  // settimana, il commento di adesso
  const voceInf = (c) => c.infortunio || c.commento ? `<br><span class="g">${c.infortunio ? `<b>${E(c.infortunio)}</b>${c.commento ? " · " : ""}` : ""}${E(c.commento || "")}</span>`
    : c.dettaglio ? `<br><span class="g">${E(c.dettaglio)}</span>` : "";
  const cosa = (c) => c.tipo === "esce" ? `<b style="color:${COL_ST.verde}">Disponibile</b> · esce dalla lista`
    : `<b style="color:${COL_ST[c.colore]}">${E(c.a)}</b>${c.tipo === "entra" ? " · entra nella lista" : c.tipo === "nota" ? " · aggiornato" : ` · era ${E(c.da)}`}${c.rientro ? ` · rientro ${c.rientro}` : ""}`
      + voceInf(c);
  box.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><b>Status</b>${pill}</div>
    ${d.cambi.length ? `<div class="crono">${d.cambi.slice(0, 12).map((c) => `<span class="g">${E(c.quando)}</span><span>${cosa(c)}</span>`).join("")}</div>`
      : `<p class="g" style="margin:6px 0 0">${d.espn ? (o ? "Nessun aggiornamento" : "Disponibile, nessuna voce") + ` negli ultimi ${d.giorni} giorni.` : "Non abbinato a ESPN."}${o ? voceInf(o) : ""}</p>`}
    ${d.cambi.length > 12 ? `<p class="g" style="margin:6px 0 0">… e altri ${d.cambi.length - 12}: /status_player</p>` : ""}`;
}

// un giocatore da scegliere (per i confronti): cerca per nome tra tutti
function scegliGiocatore(titolo, poi) {
  apriFoglio(titolo, `<input class="cerca" id="sg-nome" placeholder="🔍 Scrivi un nome…" autofocus><div id="sg-ris"></div>`);
  let timer;
  $("#sg-nome").oninput = (ev) => { clearTimeout(timer); const v = ev.target.value.trim(); if (v.length < 3) return;
    timer = setTimeout(async () => {
      const d = await az("main", "giocatori.cerca", { filtri: `tutti nome:${v.replace(/\s+/g, ".*")}`, limite: 20 }).catch(() => null);
      const box = $("#sg-ris"); if (!box || !d) return;
      box.innerHTML = `<div class="card">${d.righe.map((x, i) => `<div class="riga" data-i="${i}">${foto(x)}<span style="flex:1"><b>${E(x.nome)}</b><br><span class="g">${E(x.situazione)} · ${E(x.nba || "—")}</span></span><span class="n">${virgola(x.media)}</span></div>`).join("") || '<span class="g">Nessuno.</span>'}</div>`;
      box.querySelectorAll("[data-i]").forEach((el) => el.onclick = () => poi(d.righe[+el.dataset.i]));
    }, 300); };
}
