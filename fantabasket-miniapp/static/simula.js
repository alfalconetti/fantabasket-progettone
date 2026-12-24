// Mini app «Quasi Fanta» · simula.js — il simulatore della partita (v9.4.17).
// Idea di Luca del 27/10 (MIGRATION), mockup approvato il 24/12: dal live un bottone «🎛️ Simula» apre una schermata
// sua; un cursore (0–100, Luca 24/12: «fai che arriva a 100») per ogni partita NBA che un giocatore deve ancora finire,
// e il risultato che si ricalcola mentre li muovi. Con due cursori in tutto, il grafico a due assi «vince A / vince B».
//
// I dati sono quelli del live (louca live.partita, gli stessi di /partita) e il conto è quello di calcolo.py:
//   * giocatore: media delle partite giocate nella giornata (quelle finite più quelle simulate); senza partite resta il
//     punteggio di adesso (la media se la sua squadra NBA non gioca, 0 se è fuori o non ha giocato);
//   * squadra: i 5 titolari (la FADD resta com'è adesso nel live: esce/entra), più il bonus casa;
//   * esito: vince chi ha lo scarto minimo; se no i panchinari in ordine, uno a giro (supplementari); pari alla fine →
//     vince la trasferta.
// È una simulazione: rettifiche, decisioni degli admin e status non si vedono.

const SIM = { team: null, d: null, v: {}, lato: null, vista: "cursori" };
const numIt = (t) => { const x = parseFloat(String(t ?? "").replace(/\./g, "").replace(",", ".")); return Number.isFinite(x) ? x : null; };
const ottavi = (x) => Math.round(x * 8) / 8;
const tp2 = (x) => virgola(x, 2);

function apriSimula(team) { SIM.team = team; SIM.v = {}; SIM.lato = null; SIM.d = null; vai("simula"); }

// le partite ancora da finire di una riga: [{chiave, i, etichetta, def}]
function cursoriRiga(sq, r, ri) {
  if (r.tag === "ceduto" || r.tag === "doppio" || !r.gid) return [];
  const out = [];
  r.celle.forEach((c, i) => {
    if (c.k !== "prossima" && c.k !== "live") return;
    const adesso = c.k === "live" ? numIt(c.t) : null;
    out.push({ chiave: `${sq.id}|${ri}|${i}`, i, live: c.k === "live", def: adesso ?? numIt(r.media) ?? 0,
      etichetta: `${SIM.d.notti[i] || ""} ${c.k === "live" ? (c.vs || "") + (c.q ? ` · ${c.q}` : "") + " · in campo" : (c.t || "") + (c.o ? ` · ${c.o}` : "")}`.trim() });
  });
  return out;
}

function punteggioRiga(sq, r, ri) {
  if (r.tag === "doppio") return 0;
  const giocate = r.celle.filter((c) => c.k === "fp").map((c) => numIt(c.t)).filter((x) => x !== null);
  const sim = cursoriRiga(sq, r, ri).map((k) => SIM.v[k.chiave] ?? k.def);
  const tutte = [...giocate, ...sim];
  return tutte.length ? ottavi(tutte.reduce((a, b) => a + b, 0) / tutte.length) : (r.fp || 0);
}

function contaSimula() {
  const d = SIM.d, reg = d.regole || { scarto: 5, panchina: 5 };
  const sqs = {};
  for (const sq of d.squadre) {
    const righe = sq.righe.map((r, ri) => ({ r, ri, p: punteggioRiga(sq, r, ri) }));
    const tit = righe.filter(({ r }) => (r.titolare && r.tag !== "esce") || r.tag === "entra");
    const pan = righe.filter(({ r }) => !r.titolare && r.tag !== "entra" && r.tag !== "ceduto");
    const bonus = sq.lato === "casa" ? (numIt(sq.bonus) ?? numIt(d.bonus) ?? 0) : 0;
    sqs[sq.lato] = { sq, righe, tot: tit.reduce((a, x) => a + x.p, 0), bonus, pan: pan.map((x) => x.p) };
  }
  const C = sqs.casa, T = sqs.trasferta;
  let c = C.tot + C.bonus, t = T.tot, supp = 0;
  const pc = [...C.pan, ...Array(reg.panchina).fill(0)], pt = [...T.pan, ...Array(reg.panchina).fill(0)];
  while (Math.abs(c - t) < reg.scarto && supp < reg.panchina) { c += pc[supp]; t += pt[supp]; supp++; }
  const vince = Math.abs(c - t) >= reg.scarto ? (c > t ? "casa" : "trasferta") : "trasferta";
  return { C, T, c, t, supp, vince, reg };
}

async function schermataSimula() {
  const c = $("#corpo");
  if (!SIM.team) return vai("home", true);
  if (!SIM.d) {
    c.innerHTML = '<p class="g">Chiedo la partita al bot…</p>';
    try { SIM.d = await az("louca", "live.partita", { team_id: SIM.team }); } catch (e) { c.innerHTML = `<p class="g">${E(e.message)}</p>`; return; }
  }
  if (!SIM.d.in_corso) { c.innerHTML = '<div class="card"><span class="g">Questa partita non è in corso: niente da simulare.</span></div>'; return; }
  if (!SIM.lato) SIM.lato = SIM.team;
  disegnaSimula();
}

function tuttiICursori() {
  return SIM.d.squadre.flatMap((sq) => sq.righe.flatMap((r, ri) => cursoriRiga(sq, r, ri).map((k) => ({ ...k, sq, r }))));
}

function disegnaSimula() {
  const c = $("#corpo"), d = SIM.d;
  const casa = d.squadre.find((x) => x.lato === "casa"), tras = d.squadre.find((x) => x.lato === "trasferta");
  const sq = d.squadre.find((x) => x.id === SIM.lato) || casa;
  const tutti = tuttiICursori(), due = tutti.length === 2;
  if (!due && SIM.vista === "grafico") SIM.vista = "cursori";
  const quanti = (x) => tutti.filter((k) => k.sq.id === x.id).length;
  const bott = (x) => `<a data-lato="${x.id}" class="${SIM.lato === x.id ? "on" : ""}">${E(x.nome)} · ${quanti(x)} da giocare</a>`;
  const corpo = SIM.vista === "grafico" ? `<div id="sim-graf"></div>` : (() => {
    const mie = sq.righe.map((r, ri) => ({ r, ri, k: cursoriRiga(sq, r, ri) }));
    const con = mie.filter((x) => x.k.length), senza = mie.filter((x) => !x.k.length && x.r.gid && x.r.tag !== "ceduto");
    return `${con.map(({ r, ri, k }) => k.map((x) => `<div class="riga sim" style="display:block;cursor:default"><div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px">
        <span><b>${E(r.nome)}</b> <span class="g">${E(r.titolare ? r.posto : `panchina ${r.posto}`)}${r.tag === "entra" ? " · entra (FADD)" : r.tag === "esce" ? " · esce (FADD)" : ""}</span><br><span class="g">${E(x.etichetta)}</span></span>
        <span class="sim-val" data-val="${E(x.chiave)}">${tp2(SIM.v[x.chiave] ?? x.def)}</span></div>
        <input type="range" min="0" max="100" step="0.5" value="${SIM.v[x.chiave] ?? x.def}" data-k="${E(x.chiave)}">
        <div class="sim-tick"><span>0</span><span>${x.live ? "adesso" : "media"} ${tp2(x.def)}</span><span>100</span></div></div>`).join("")).join("")
      || `<p class="g">${E(sq.nome)} non ha più partite da giocare.</p>`}
      ${senza.length ? `<div class="sez0">Già giocato o senza partite</div>${senza.map(({ r, ri }) => `<div class="riga" style="cursor:default;padding:5px 0"><span class="g">${E(r.titolare ? r.posto : `P${r.posto}`)} ${E(r.nome)}${r.tag === "esce" ? " (esce)" : ""}</span><span class="n g">${tp2(punteggioRiga(sq, r, ri))}</span></div>`).join("")}` : ""}
      <div class="chips" style="margin-top:10px"><a id="sim-media">↺ Tutti alla media</a><a id="sim-zero">Tutti a 0</a></div>`;
  })();
  c.innerHTML = `<div class="card"><div class="sim-vs"><div><b>${E(casa.nome)}</b><div class="p" id="sim-c">—</div><span class="g" id="sim-cb"></span></div><span class="g">simulato</span>
      <div><b>${E(tras.nome)}</b><div class="p" id="sim-t">—</div></div></div>
    <div class="esito" id="sim-esito"></div>
    ${due ? `<div class="seg"><a data-vista="cursori" class="${SIM.vista === "cursori" ? "on" : ""}">Cursori</a><a data-vista="grafico" class="${SIM.vista === "grafico" ? "on" : ""}">Grafico · 2 da giocare</a></div>` : ""}
    ${SIM.vista === "cursori" ? `<div class="seg">${bott(casa)}${bott(tras)}</div>` : ""}
    ${corpo}</div>
    <p class="g" style="margin:0 4px">Si muovono solo le partite ancora da finire; chi ha già giocato resta com'è. Panchina e FADD come adesso nel live; nei supplementari entrano i panchinari in ordine. Rettifiche e decisioni degli admin non si vedono.</p>`;
  c.querySelectorAll("[data-lato]").forEach((a) => a.onclick = () => { SIM.lato = a.dataset.lato; disegnaSimula(); });
  c.querySelectorAll("[data-vista]").forEach((a) => a.onclick = () => { SIM.vista = a.dataset.vista; disegnaSimula(); });
  c.querySelectorAll("input[data-k]").forEach((i) => i.oninput = () => {
    SIM.v[i.dataset.k] = parseFloat(i.value);
    const v = c.querySelector(`[data-val="${CSS.escape(i.dataset.k)}"]`); if (v) v.textContent = tp2(SIM.v[i.dataset.k]);
    aggiornaSimula();
  });
  const m = $("#sim-media"); if (m) m.onclick = () => { tutti.filter((k) => k.sq.id === sq.id).forEach((k) => delete SIM.v[k.chiave]); disegnaSimula(); };
  const z = $("#sim-zero"); if (z) z.onclick = () => { tutti.filter((k) => k.sq.id === sq.id).forEach((k) => { SIM.v[k.chiave] = 0; }); disegnaSimula(); };
  if (SIM.vista === "grafico") graficoSimula(tutti);
  aggiornaSimula();
}

function aggiornaSimula() {
  const r = contaSimula();
  $("#sim-c").textContent = tp2(r.c); $("#sim-t").textContent = tp2(r.t);
  $("#sim-cb").textContent = r.C.bonus ? `+${virgola(r.C.bonus, 0)} casa${r.supp ? ` · ${r.supp} supp.` : ""}` : "";
  const chi = r.vince === "casa" ? r.C.sq.nome : r.T.sq.nome, scarto = Math.abs(r.c - r.t);
  const es = $("#sim-esito");
  const vinceMio = (r.vince === "casa" ? r.C.sq.id : r.T.sq.id) === SIM.team;     // verde se vince la squadra da cui sei partito
  es.className = "esito " + (vinceMio ? "vince" : "perde") + (r.supp ? " supp" : "");
  es.textContent = Math.abs(r.c - r.t) >= r.reg.scarto
    ? `Vince ${chi} di ${tp2(scarto)}${r.supp ? ` dopo ${r.supp} ${r.supp === 1 ? "supplementare" : "supplementari"}` : " · nessun supplementare"}`
    : `Pari dopo tutti i supplementari: vince ${chi} (in trasferta)`;
}

// due cursori: il piano «vince A / vince B», calcolato su una griglia; il punto si trascina
function graficoSimula(tutti) {
  const box = $("#sim-graf"), [kx, ky] = tutti, W = 320, H = 300, L = 34, B = 30, N = 50;
  const vx = () => SIM.v[kx.chiave] ?? kx.def, vy = () => SIM.v[ky.chiave] ?? ky.def;
  const mio = SIM.team, prima = { x: SIM.v[kx.chiave], y: SIM.v[ky.chiave] };
  let celle = "";
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
    SIM.v[kx.chiave] = (i + 0.5) * 100 / N; SIM.v[ky.chiave] = (j + 0.5) * 100 / N;
    const r = contaSimula(), vince = (r.vince === "casa" ? r.C.sq.id : r.T.sq.id) === mio;
    celle += `<rect x="${L + i * (W - L) / N}" y="${H - B - (j + 1) * (H - B) / N}" width="${(W - L) / N + 0.4}" height="${(H - B) / N + 0.4}" fill="${vince ? "#DCFCE7" : "#FEE2E2"}"/>`;
  }
  if (prima.x === undefined) delete SIM.v[kx.chiave]; else SIM.v[kx.chiave] = prima.x;
  if (prima.y === undefined) delete SIM.v[ky.chiave]; else SIM.v[ky.chiave] = prima.y;
  const px = (v) => L + v / 100 * (W - L), py = (v) => H - B - v / 100 * (H - B);
  const nomeMio = SIM.d.squadre.find((x) => x.id === mio).nome, nomeAltro = SIM.d.squadre.find((x) => x.id !== mio).nome;
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;display:block;touch-action:none;border-radius:12px;background:var(--card)" id="sim-svg">${celle}
    <line x1="${L}" y1="${H - B}" x2="${W}" y2="${H - B}" stroke="#9CA3AF"/><line x1="${L}" y1="0" x2="${L}" y2="${H - B}" stroke="#9CA3AF"/>
    <text x="${L + 2}" y="${H - 8}" font-size="10" fill="#6B7280">0</text><text x="${W - 22}" y="${H - 8}" font-size="10" fill="#6B7280">100</text>
    <text x="${L - 26}" y="10" font-size="10" fill="#6B7280">100</text>
    <circle id="sim-pt" cx="${px(vx())}" cy="${py(vy())}" r="8" fill="var(--acc)" stroke="#fff" stroke-width="2"/></svg>
    <div class="riga" style="cursor:default"><span>→ ${E(kx.r.nome)} <span class="g">(${E(kx.sq.nome)}) ${E(kx.etichetta)}</span></span><b class="sim-val" id="sim-x">${tp2(vx())}</b></div>
    <div class="riga" style="cursor:default"><span>↑ ${E(ky.r.nome)} <span class="g">(${E(ky.sq.nome)}) ${E(ky.etichetta)}</span></span><b class="sim-val" id="sim-y">${tp2(vy())}</b></div>
    <p class="g" style="margin:6px 2px 0">Verde: vince ${E(nomeMio)}; rosso: vince ${E(nomeAltro)}. Tocca o trascina il punto.</p>`;
  const svg = $("#sim-svg");
  const muovi = (ev) => {
    const b = svg.getBoundingClientRect(), x = (ev.clientX - b.left) / b.width * W, y = (ev.clientY - b.top) / b.height * H;
    SIM.v[kx.chiave] = Math.round(Math.max(0, Math.min(100, (x - L) / (W - L) * 100)) * 2) / 2;
    SIM.v[ky.chiave] = Math.round(Math.max(0, Math.min(100, (H - B - y) / (H - B) * 100)) * 2) / 2;
    const p = $("#sim-pt"); p.setAttribute("cx", px(vx())); p.setAttribute("cy", py(vy()));
    $("#sim-x").textContent = tp2(vx()); $("#sim-y").textContent = tp2(vy()); aggiornaSimula();
  };
  svg.onpointerdown = (ev) => { svg.setPointerCapture(ev.pointerId); muovi(ev); svg.onpointermove = muovi; };
  svg.onpointerup = () => { svg.onpointermove = null; };
}
