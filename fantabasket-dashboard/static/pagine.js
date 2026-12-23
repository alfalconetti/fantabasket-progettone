// Dashboard di Luca, v9.1.0: le pagine grafiche (Lega, Giornata) e i costruttori (trade, panchina e quintetto).
// I numeri li calcolano i bot (azioni nella coda); quello che cambia qualcosa passa dagli stessi comandi e bottoni del
// bot (window.sequenza), così il risultato è quello di Telegram.
"use strict";
(() => {
const $ = (s, el = document) => el.querySelector(s);
const E = window.E;
const az = async (bot, nome, dati = {}) => (await window.api("/api/azione", { method: "POST", body: { bot, nome, dati } })).dati;
const virgola = (x, d = 2) => x === null || x === undefined ? "—" : Number(x).toFixed(d).replace(".", ",");
const oraIt = (iso) => iso ? new Date(iso).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";
const ggmm = (iso) => { const [a, m, g] = iso.slice(0, 10).split("-"); return `${g}/${m}`; };
const GIORNI = ["dom", "lun", "mar", "mer", "gio", "ven", "sab"];
const P = { sotto: { lega: "cap", giornata: "quintetti" }, cap: { stagione: 0, ordina: "cap", disc: true } };

function sinistra(titolo, voci, on, click) {
  const sx = $("#sinistra");
  sx.innerHTML = `<div class="ph">${E(titolo)}</div>` + voci.map(([k, n, d]) =>
    `<a class="tool${k === on ? " on" : ""}" data-k="${k}"><b>${E(n)}</b><small>${E(d)}</small></a>`).join("");
  sx.querySelectorAll(".tool").forEach((el) => el.onclick = () => click(el.dataset.k));
}

function risposte(titolo = "Risposta del bot") {
  return `<div class="box-risposte"><h3>${E(titolo)} <span class="grigio" id="stato-tool"></span></h3><div class="uscite" id="uscite"></div></div>`;
}

// un comando del bot dalla pagina: la risposta (anche coi suoi bottoni) nel riquadro della pagina
async function lancia(bot, testo, passiDopo = []) {
  window.S.tool = { bot, nome: testo.split(/\s+/)[0].replace("/", ""), descrizione: "", livello: "admin", nomeBot: bot };
  window.S.conv = [];
  window.disegnaConv();
  // v9.4.15 (Luca 24/12: «i comandi rapidi non fanno nulla»): la risposta arriva nel riquadro in fondo alla pagina, che
  // sotto la tabella delle 24 squadre non si vedeva; ci si porta lì e accanto ai Rapidi si dice a che punto è
  const box = document.querySelector(".box-risposte"); if (box) box.scrollIntoView({ behavior: "smooth", block: "start" });
  const rs = document.getElementById("rap-stato"); if (rs) rs.textContent = `⏳ ${testo.split(/\s+/)[0]} in corso…`;
  const r = await window.sequenza(bot, [{ tipo: "comando", testo }, ...passiDopo]);
  if (rs) rs.innerHTML = r && r.stato === "fatta" ? `✅ ${E(testo.split(/\s+/)[0])}: risposta <a href="#" id="rap-vai">qui sotto ↓</a>` : `⚠️ ${E(testo.split(/\s+/)[0])}: guarda la risposta qui sotto`;
  const v = document.getElementById("rap-vai"); if (v) v.onclick = (e) => { e.preventDefault(); if (box) box.scrollIntoView({ behavior: "smooth", block: "start" }); };
  return r;
}
const errore = (box, e) => { box.innerHTML = `<p class="errore">❌ ${E(e.message || e)}</p>`; };

// ── Lega ────────────────────────────────────────────────────────────────────────────────────────────────────────
window.paginaLega = function () {
  window.cronologia();
  sinistra("Lega", [["cap", "Cap e roster", "le squadre, cap, slot e ruoli"]], P.sotto.lega, (k) => { P.sotto.lega = k; window.paginaLega(); });
  paginaCap();
};

async function paginaCap() {
  const c = $("#centro");
  c.innerHTML = `<div class="titolo"><h2>Cap e roster</h2><small>calcolati dal bot principale (le funzioni di /roster)</small><span class="ver" id="cap-quando"></span></div><div id="cap-corpo"><p class="grigio">Chiedo i numeri al bot…</p></div>${risposte()}`;
  let d, cl;
  try { [d, cl] = await Promise.all([az("main", "lega.cap_roster"), az("louca", "lega.classifica").catch(() => null)]); }
  catch (e) { return errore($("#cap-corpo"), e); }
  P.cap.d = d; P.cap.cl = cl ? Object.fromEntries(cl.squadre.map((r) => [r.id, r])) : {};
  $("#cap-quando").textContent = `stagione ${d.stagione}-${String(+d.stagione + 1).slice(2)} · fase ${d.fase}`;
  disegnaCap();
}

function disegnaCap() {
  const { d, cl } = P.cap, st = d.stagioni[P.cap.stagione];
  const val = (r) => ({ nome: r.nome, cap: r.cap[st], liberi: r.tetto - r.cap[st], slot: r.slot, media: (cl[r.id] || {}).media ?? -1,
                        w: (cl[r.id] || {}).w ?? -1, ultimo: r.ultimo_anno })[P.cap.ordina];
  const righe = [...d.squadre].sort((a, b) => { const x = val(a), y = val(b); return (x > y ? 1 : x < y ? -1 : 0) * (P.cap.disc ? -1 : 1); });
  const vicini = d.squadre.filter((r) => r.tetto - r.cap[st] < 4).length, pieni = d.squadre.filter((r) => r.slot >= r.slot_max).length;
  const th = (k, n) => `<th data-k="${k}">${n}${P.cap.ordina === k ? (P.cap.disc ? " ▼" : " ▲") : ""}</th>`;
  $("#cap-corpo").innerHTML = `
   <div class="kpi"><div><b>${d.squadre.length}</b><small>squadre</small></div><div><b class="${vicini ? "wa" : ""}">${vicini}</b><small>a meno di 4M dal tetto (${st}-${String(+st + 1).slice(2)})</small></div>
     <div><b class="${pieni ? "wa" : ""}">${pieni}</b><small>roster pieni</small></div><div><b>${d.squadre.reduce((n, r) => n + r.ultimo_anno, 0)}</b><small>contratti all'ultimo anno</small></div></div>
   <div class="fil">${d.stagioni.map((s, i) => `<span data-s="${i}" class="${i === P.cap.stagione ? "on" : ""}">${s}-${String(+s + 1).slice(2)}</span>`).join("")}</div>
   <table class="larga"><thead><tr>${th("nome", "Squadra")}${th("cap", "Cap")}${th("liberi", "Liberi")}${th("slot", "Slot")}<th>G·A·C</th><th>Penalità e tagli</th><th>10-day</th>${th("ultimo", "Ultimo anno")}${th("media", "Media fanta")}${th("w", "V–S")}<th>Azioni</th></tr></thead><tbody>
   ${righe.map((r) => {
     const cap = r.cap[st], lib = r.tetto - cap, perc = Math.min(100, cap / r.tetto * 100), k = cl[r.id];
     const ruoli = `${r.ruoli.G}·${r.ruoli.F}·${r.ruoli.C}${r.ruoli.senza ? ` <span class="grigio">+${r.ruoli.senza}?</span>` : ""}`;
     return `<tr class="${lib < 4 || r.slot >= r.slot_max ? "warn" : ""}"><td><b>${E(r.nome)}</b> <span class="grigio">${E(r.gm_nome || "")}</span></td>
       <td><span class="capb"><i class="${lib < 4 ? "al" : ""}" style="width:${perc.toFixed(0)}%"></i></span>${cap}M <span class="grigio">/ ${r.tetto}</span></td>
       <td class="${lib < 0 ? "ko" : ""}">${lib}M</td><td class="${r.slot >= r.slot_max ? "wa" : ""}">${r.slot}/${r.slot_max}</td>
       <td class="${r.deficit_ruoli > 0 && d.fase.startsWith("regular") ? "ko" : ""}">${ruoli}</td>
       <td>${r.cap_penalizzato ? `−${r.cap_penalizzato}M al tetto` : ""}${r.tagli[st] ? ` ${r.tagli[st]}M di tagli` : ""}${!r.cap_penalizzato && !r.tagli[st] ? "—" : ""}</td>
       <td>${r.dieci_giorni || "—"}</td><td>${r.ultimo_anno}</td><td>${k && k.g ? virgola(k.media) : "—"}</td><td>${k && k.g ? `${k.w}–${k.l}` : "—"}</td>
       <td><button class="ab" data-a="roster" data-t="${r.id}">Roster</button><button class="ab" data-a="assets" data-t="${r.id}">Assets</button><button class="ab" data-a="trade" data-t="${r.id}">Trade con…</button><button class="ab" data-a="penalita" data-t="${r.id}">Penalità</button></td></tr>`;
   }).join("")}</tbody></table>
   <p class="grigio" style="font-size:12px">G·A·C: guardie, ali e centri col ruolo ufficiale (i 10-day non contano; «?» senza ruolo). Media fanta e V–S dalla classifica di loucabot.</p>`;
  $("#cap-corpo").querySelectorAll(".fil span").forEach((el) => el.onclick = () => { P.cap.stagione = +el.dataset.s; disegnaCap(); });
  $("#cap-corpo").querySelectorAll("th[data-k]").forEach((el) => el.onclick = () => {
    P.cap.disc = P.cap.ordina === el.dataset.k ? !P.cap.disc : el.dataset.k !== "nome"; P.cap.ordina = el.dataset.k; disegnaCap(); });
  $("#cap-corpo").querySelectorAll("button[data-a]").forEach((b) => b.onclick = () => {
    const t = b.dataset.t, a = b.dataset.a;
    if (a === "trade") return apriTrade([t]);
    lancia("main", `/${a} ${t}`);
  });
}

// ── Giornata ────────────────────────────────────────────────────────────────────────────────────────────────────
window.paginaGiornata = function () {
  window.cronologia();
  sinistra("Giornata", [["quintetti", "Quintetti e panchine", "conferme, panchine, controlli"], ["calcolo", "Calcolo della giornata", "notti, tabellini, convalida"]],
           P.sotto.giornata, (k) => { P.sotto.giornata = k; window.paginaGiornata(); });
  (P.sotto.giornata === "calcolo" ? paginaCalcolo : paginaQuintetti)();
};

function barraRapida(n) {
  return `<div class="rapidi"><b>Rapidi</b> <span class="grigio" id="rap-stato"></span>
    <button class="ab" data-r="update">🔄 Aggiorna punteggi</button><button class="ab" data-r="live">📺 Live in testo</button>
    <button class="ab" data-r="stato">📋 Stato (IPanchinari)</button><button class="ab" data-r="tabellini">📥 Tabellini mancanti</button>
    <span class="rap-form"><input class="campo" id="rap-gioc" placeholder="Giocatore"><input class="campo" id="rap-val" placeholder="Fantapunti" style="width:90px"><input class="campo" id="rap-notte" placeholder="GG/MM" style="width:70px">
    <button class="ab" data-r="correggi">✏️ Correggi tabellino</button><button class="ab" data-r="status">🩺 Status valido</button></span></div>`;
}
function collegaRapidi(n, dopo) {
  $("#centro").querySelectorAll("button[data-r]").forEach((b) => b.onclick = async () => {
    const g = $("#rap-gioc") ? $("#rap-gioc").value.trim() : "", v = $("#rap-val") ? $("#rap-val").value.trim() : "", nt = $("#rap-notte") ? $("#rap-notte").value.trim() : "";
    const r = b.dataset.r;
    if (r === "update") await lancia("louca", "/update");
    else if (r === "live") await lancia("louca", `/live_results ${n || ""}`.trim());
    else if (r === "stato") await lancia("ipa", `/stato ${n || ""}`.trim());
    else if (r === "tabellini") await lancia("louca", "/tabellini");
    else if (r === "correggi") { if (!g || !v) return alertino("Giocatore e fantapunti, poi Correggi"); await lancia("louca", `/correggi_tabellino ${g} G${n} ${v}${nt ? " " + nt : ""}`); }
    else if (r === "status") { if (!g) return alertino("Scrivi il giocatore"); await lancia("louca", `/set_valid_status ${g} ${n}`); }
    if (dopo) dopo();
  });
}
function alertino(t) { const s = $("#stato-tool"); if (s) s.textContent = "⚠️ " + t; }

async function paginaQuintetti() {
  const c = $("#centro");
  c.innerHTML = `<div class="titolo"><h2>Quintetti e panchine</h2><small id="q-sotto">chiedo a IPanchinari…</small><span class="ver">IPanchinari</span></div><div id="q-corpo"></div>${risposte()}`;
  let d;
  try { d = await az("ipa", "giornata.quintetti"); } catch (e) { return errore($("#q-corpo"), e); }
  if (!d.giornata) { $("#q-corpo").innerHTML = `<p class="grigio">Nessuna giornata.</p>`; return; }
  const g = d.giornata, n = g.numero;
  $("#q-sotto").textContent = `G${n} · ${ggmm(g.dal)}–${ggmm(g.al)} · ${d.chiusa ? "chiusa: formazioni congelate" : `scadenza ${oraIt(g.prima_partita)}`}`;
  const sq = d.squadre;
  const conf = sq.filter((t) => t.quintetto === "confermato").length, pan = sq.filter((t) => t.panchina).length;
  const ctrl = sq.filter((t) => t.controllo).length, solo = sq.filter((t) => t.solo_bot || (t.controllo && t.controllo.solo_bot)).length;
  P.qfil = P.qfil || "tutte";
  const filtri = { tutte: () => true, quintetto: (t) => t.quintetto !== "confermato", panchina: (t) => !t.panchina,
                   controllo: (t) => d.chiusa && !t.controllo, problemi: (t) => t.problemi.length };
  $("#q-corpo").innerHTML = `
    <div class="kpi"><div><b>${conf}/${sq.length}</b><small>quintetti confermati dai GM</small></div><div><b class="${pan < sq.length ? "ko" : ""}">${pan}/${sq.length}</b><small>panchine mandate</small></div>
      ${d.chiusa ? `<div><b class="${ctrl < sq.length ? "wa" : ""}">${ctrl}/${sq.length}</b><small>formazioni controllate su Yahoo</small></div>` : ""}<div><b>${solo}</b><small>squadre «solo bot»</small></div></div>
    ${barraRapida(n)}
    <div class="fil">${[["tutte", "Tutte"], ["quintetto", "Quintetto non confermato"], ["panchina", "Senza panchina"], ...(d.chiusa ? [["controllo", "Da controllare"]] : []), ["problemi", "Con problemi"]]
      .map(([k, t]) => `<span data-f="${k}" class="${P.qfil === k ? "on" : ""}">${t} (${sq.filter(filtri[k]).length})</span>`).join("")}</div>
    <table class="larga"><thead><tr><th>Squadra</th><th>Quintetto</th><th>Panchina</th>${d.chiusa ? "<th>Controllo su Yahoo</th>" : ""}<th>Problemi</th><th>Azioni</th></tr></thead><tbody>
    ${sq.filter(filtri[P.qfil] || filtri.tutte).map((t) => {
      const qx = { confermato: '<span class="st v">✅ confermato</span>', modificato: '<span class="st d">✏️ modificato</span>', niente: '<span class="st x">— niente</span>' }[t.quintetto];
      const p = t.panchina ? `<span class="st ${t.panchina.in_ritardo ? "d" : "v"}">${t.panchina.in_ritardo ? "⏰ in ritardo" : "🪑 mandata"}</span> <span class="grigio">${oraIt(t.panchina.inviata)}${t.panchina.fonte === "admin" ? " · admin" : ""}</span>` : '<span class="st x">❌ manca</span>';
      const k = !d.chiusa ? "" : `<td>${t.controllo ? (t.controllo.solo_bot ? '<span class="st b">🤖 solo bot</span>' : `<span class="st v">☑️ ${E(t.controllo.da_nome || "")}</span> <span class="grigio">${oraIt(t.controllo.quando)}</span>`) : '<span class="st d">⬜ da controllare</span>'}</td>`;
      return `<tr class="${!t.panchina ? "err" : t.problemi.length ? "warn" : ""}"><td><b>${E(t.nome)}</b> <span class="grigio">${E(t.gm_nome || "")}</span>${t.solo_bot ? " 🤖" : ""}</td><td>${qx}</td><td>${p}</td>${k}
        <td class="${t.problemi.length ? "ko" : "grigio"}">${t.problemi.length ? E(t.problemi.join("; ")) : "—"}</td>
        <td><button class="ab" data-a="q" data-t="${t.id}">Quintetto e panchina</button>${d.chiusa && !(t.controllo && t.controllo.solo_bot) ? `<button class="ab" data-a="ck" data-t="${t.id}">${t.controllo ? "Togli controllo" : "Segna controllata"}</button>` : ""}<button class="ab" data-a="pv" data-t="${t.id}">Promemoria</button></td></tr>`;
    }).join("")}</tbody></table>`;
  $("#q-corpo").querySelectorAll(".fil span").forEach((el) => el.onclick = () => { P.qfil = el.dataset.f; paginaQuintetti(); });
  $("#q-corpo").querySelectorAll("button[data-a]").forEach((b) => b.onclick = async () => {
    const t = b.dataset.t, nome = (sq.find((x) => x.id === t) || {}).nome || t;
    if (b.dataset.a === "q") return apriPanchina(t);
    if (b.dataset.a === "ck") { await lancia("ipa", `/controlli ${n}`, [{ tipo: "bottone", data: `ck:${n}:${t}` }]); return paginaQuintetti(); }
    if (b.dataset.a === "pv") return lancia("ipa", `/dev_promemoria ${nome}`);
  });
  collegaRapidi(n, null);
}

async function paginaCalcolo() {
  const c = $("#centro");
  c.innerHTML = `<div class="titolo"><h2>Calcolo della giornata</h2><small id="c-sotto">chiedo a loucabot…</small><span class="ver">Loucabot</span></div><div id="c-corpo"></div>${risposte()}`;
  let d;
  try { d = await az("louca", "giornata.calcolo", P.calcoloN ? { numero: P.calcoloN } : {}); } catch (e) { return errore($("#c-corpo"), e); }
  if (!d.giornata) { $("#c-corpo").innerHTML = `<p class="grigio">Nessuna giornata iniziata.</p>`; return; }
  const g = d.giornata, n = g.numero, cal = d.calcolo;
  $("#c-sotto").textContent = `G${n} · ${ggmm(g.dal)}–${ggmm(g.al)} · ${d.stato || ""}${d.a_mano ? " (a mano)" : ""}`;
  const notte = (x) => {
    const dt = new Date(x.data + "T12:00:00"), et = `${GIORNI[dt.getDay()]} ${ggmm(x.data)}`;
    const cls = x.futura ? "nt fut" : x.in_corso ? "nt run" : x.congelata ? "nt ok" : "nt aperta";
    const tab = x.futura || x.in_corso ? `${x.partite} partite` : x.senza_tabellino ? `⚠️ ${x.partite - x.senza_tabellino}/${x.partite} tabellini` : `✅ ${x.partite}/${x.partite} tabellini`;
    const st = x.futura ? "da giocare" : x.in_corso ? "🔴 in corso" : x.congelata ? "🧊 congelata" : `🔄 aperta fino al ${oraIt(x.fine_controllo)}`;
    const dd = ggmm(x.data);
    const btn = x.futura || x.in_corso ? "" : x.congelata
      ? `<button class="ab" data-c="/scongela_notte ${dd}">Scongela</button><button class="ab" data-c="/controllo_notte ${dd}">Controllo finale</button>`
      : `<button class="ab" data-c="/ricontrolla ${dd}">Ricontrolla</button><button class="ab" data-c="/congela_notte ${dd}">Congela</button>`;
    return `<div class="${cls}"><b>${et}</b><div>${tab}</div><div>${st}</div><div class="bt">${btn}</div></div>`;
  };
  const conv = cal && cal.stato === "da_convalidare";
  $("#c-corpo").innerHTML = `
    <div class="fil" style="margin-top:10px"><span data-g="${n - 1}">◀ G${n - 1}</span><span class="on">G${n}</span><span data-g="${n + 1}">G${n + 1} ▶</span></div>
    <div class="notti">${d.notti.map(notte).join("")}
      <div class="nt giornata"><b>Giornata ${n}</b>
        <div>Calcolo: ${cal ? `versione ${cal.versione} del ${oraIt(cal.calcolato)}` : "non ancora"}</div>
        <div>${cal ? (cal.convalidato ? `✅ convalidata il ${oraIt(cal.convalidato)}` : "⏳ da convalidare") : ""}</div>
        <div class="bt"><button class="ab" data-c="/calcola ${n}">Calcola</button><button class="ab" data-c="/ricalcola ${n}">Ricalcola</button><button class="ab" data-c="/storico_calcolo ${n}">Storico</button>
        ${conv ? `<button class="ab primario" id="convalida">✅ Convalida v${cal.versione}</button>` : ""}</div></div></div>
    ${barraRapida(n)}
    ${cal && cal.avvisi.length ? `<div class="nota"><b>Da guardare</b><ul>${cal.avvisi.map((a) => `<li>${E(typeof a === "string" ? a : JSON.stringify(a))}</li>`).join("")}</ul></div>` : ""}
    <table class="larga"><thead><tr><th>Casa</th><th style="text-align:right">Punti</th><th></th><th>Punti</th><th>Trasferta</th><th>Esito</th><th></th></tr></thead><tbody>
    ${(cal ? cal.risultati : d.partite).map((r) => `<tr><td>${E(r.casa_nome)}</td><td style="text-align:right"><b>${cal ? virgola(r.punti_casa) : ""}</b></td><td style="text-align:center">–</td>
      <td><b>${cal ? virgola(r.punti_trasferta) : ""}</b></td><td>${E(r.trasferta_nome)}</td>
      <td>${cal ? (r.supplementari ? '<span class="st d">supplementari</span> ' : "") + `vince ${E(r.vince === "casa" ? r.casa_nome : r.trasferta_nome)}` : '<span class="grigio">da calcolare</span>'}</td>
      <td><button class="ab" data-c="/partita ${E(r.casa_nome)} ${E(r.trasferta_nome)}">Dettaglio</button></td></tr>`).join("")}</tbody></table>`;
  $("#c-corpo").querySelectorAll(".fil span[data-g]").forEach((el) => el.onclick = () => { P.calcoloN = +el.dataset.g; paginaCalcolo(); });
  $("#c-corpo").querySelectorAll("button[data-c]").forEach((b) => b.onclick = async () => { await lancia("louca", b.dataset.c); });
  const cv = $("#convalida");
  if (cv) cv.onclick = async () => {
    if (!cv.dataset.sicuro) { cv.dataset.sicuro = "1"; cv.textContent = `Sicuro? Convalida G${n} v${cal.versione}`; return; }
    window.S.tool = { bot: "louca", nome: "convalida", descrizione: "", livello: "admin", nomeBot: "loucabot" };
    window.S.conv = [{ tipo: "messaggio", id: 1, testo: `Proposta G${n} v${cal.versione}`, tastiera: [[{ testo: "✅ Convalida", data: `rc:ok:${n}:${cal.versione}` }]] }];
    await window.sequenza("louca", [{ tipo: "bottone", data: `rc:ok:${n}:${cal.versione}` }]);
    paginaCalcolo();
  };
  collegaRapidi(n, null);
}

// ── costruttori ─────────────────────────────────────────────────────────────────────────────────────────────────
window.costruttoreDi = function (tool) {
  if (tool.bot === "main" && tool.nome === "build_trade") return () => apriTrade([]);
  if (tool.bot === "ipa" && ["build_panchina", "panchina_admin", "quintetto", "quintetto_admin", "edit"].includes(tool.nome)) return () => apriPanchina(null);
  return null;
};

function vaiStrumenti() {
  window.S.pagina = "strumenti";
  window.largo(true);
  document.querySelectorAll(".mast a[data-pagina]").forEach((a) => a.classList.toggle("on", a.dataset.pagina === "strumenti"));
  window.pannelloStrumenti(); window.cronologia();
}
const rigaComando = (bot, nome) => `<a class="link-riga" id="a-riga" data-bot="${bot}" data-nome="${nome}">usa la riga di comando</a>`;
function collegaRiga() {
  const a = $("#a-riga"); if (!a) return;
  a.onclick = () => { window.S.conv = []; window.formStrumento(); };
}

// Trade
const T = { squadre: [], asset: [], dati: {}, anteprima: null, timer: null, tutte: [] };
async function apriTrade(squadre) {
  vaiStrumenti();
  const b = window.S.strumenti.find((x) => x.bot === "main");
  window.S.tool = { ...(b && b.comandi.find((c) => c.nome === "build_trade") || { nome: "build_trade", descrizione: "Costruisci una trade", livello: "gm" }), bot: "main", nomeBot: "Bot principale" };
  window.S.conv = [];
  if (!T.tutte.length) T.tutte = await az("main", "lega.squadre");
  const io = window.S.stato.agisce;
  const mia = T.tutte.find((t) => (t.gm_ids || []).includes(io.id));
  T.squadre = [...new Set([...(mia ? [mia.id] : []), ...squadre])]; T.asset = []; T.anteprima = null;
  await Promise.all(T.squadre.map(carica));
  disegnaTrade(); anteprima();
}
async function carica(t) { if (!T.dati[t]) T.dati[t] = await az("main", "squadra.asset", { team_id: t }); }

function disegnaTrade() {
  const c = $("#centro");
  const nome = (t) => (T.tutte.find((x) => x.id === t) || {}).nome || t;
  const scelto = (tipo, id, da) => T.asset.find((a) => a.tipo === tipo && (a.giocatore_id || a.pick_id) === id && a.da === da);
  const dest = (a) => T.squadre.length > 2 ? `<select class="dest" data-k="${a.tipo}:${a.giocatore_id || a.pick_id}:${a.da}">${T.squadre.filter((x) => x !== a.da).map((x) => `<option value="${x}" ${a.a === x ? "selected" : ""}>→ ${E(nome(x))}</option>`).join("")}</select>` : `<span class="grigio">→ ${E(nome(T.squadre.find((x) => x !== a.da) || "?"))}</span>`;
  const an = T.anteprima, per = an ? Object.fromEntries(an.squadre.map((s) => [s.team_id, s])) : {};
  const col = (t) => {
    const d = T.dati[t], s = per[t];
    if (!d) return `<div class="col"><div class="th">${E(nome(t))}…</div></div>`;
    const riga = (tipo, id, testo, extra, ok = true) => { const a = scelto(tipo, id, t);
      return `<div class="r${a ? " sel" : ""}${ok ? "" : " no"}" data-tipo="${tipo}" data-id="${id}" data-da="${t}"><span class="cb"></span><span>${testo}</span><span>${extra || ""}</span><span>${a ? dest(a) : ""}</span></div>`; };
    const testa = s ? `<div class="cap">Cap: <b>${s.cap_prima}M</b> → <b class="${s.cap_dopo > s.tetto ? "ko" : s.cap_dopo !== s.cap_prima ? "ok" : ""}">${s.cap_dopo}M</b> / ${s.tetto}M · Slot: ${s.slot_prima} → <b class="${s.slot_dopo > s.slot_max ? "ko" : s.slot_dopo === s.slot_max ? "wa" : ""}">${s.slot_dopo}/${s.slot_max}</b> · Ruoli minimi: ${s.deficit_dopo > 0 ? (s.deficit_dopo > s.deficit_prima ? '<b class="ko">peggiorano</b>' : '<span class="wa">mancano già</span>') : '<span class="ok">ok</span>'}</div>
      <div class="bar"><i style="width:${Math.min(100, s.cap_dopo / s.tetto * 100).toFixed(1)}%"></i></div>` : "";
    return `<div class="col"><div class="th"><b>${E(d.nome)}</b> <a class="togli" data-t="${t}">✕</a>${testa}</div>
      <div class="sub">Giocatori</div>${d.giocatori.map((g) => riga("giocatore", g.giocatore_id, `<b>${E(g.nome)}</b> <span class="grigio">${E(g.ruolo || "")}${g.tipo === "10day" ? " · 10-day" : ""}${g.x0 ? " · x0" : ""}${g.rfa ? " · RFA" : ""}</span>`, `${g.importo}M × ${Math.max(0, g.anni_residui)} <span class="grigio">${g.fm ? "FM " + virgola(g.fm, 1) : ""}</span>`, g.scambiabile)).join("")}
      <div class="sub">Pick</div>${d.pick.map((p) => riga("pick", p.pick_id, `${p.anno} · ${p.round === 1 ? "1°" : "2°"} giro <span class="grigio">${p.orig === t ? "propria" : "da " + E(p.orig_nome)}${p.protezioni ? " · protetta" : ""}</span>`)).join("") || '<div class="r grigio">—</div>'}
      ${d.diritti.length ? `<div class="sub">Diritti</div>${d.diritti.map((x) => riga("diritti", x.giocatore_id, `Diritti di ${E(x.nome)}`)).join("")}` : ""}</div>`;
  };
  const libere = T.tutte.filter((x) => !T.squadre.includes(x.id));
  c.innerHTML = `<div class="titolo"><h2>build_trade</h2><small>la trade si costruisce qui; i conti li fa il bot mentre la componi, all'invio la controlla e la conferma lui</small><span class="ver">Bot principale · ${rigaComando("main", "build_trade")}</span></div>
    <div class="barra">${T.squadre.map((t) => `<span class="chip">${E(nome(t))}</span>`).join("")}
      ${T.squadre.length < 4 ? `<select class="campo" id="agg-sq" style="max-width:230px"><option value="">＋ aggiungi squadra…</option>${libere.map((x) => `<option value="${x.id}">${E(x.nome)}</option>`).join("")}</select>` : ""}
      ${an && !an.trade_aperte ? `<span class="ko">Trade chiuse in questa fase (${E(an.fase)})</span>` : ""}</div>
    <div class="sq" style="grid-template-columns:repeat(${Math.max(1, T.squadre.length)},1fr)">${T.squadre.map(col).join("") || '<p class="grigio">Aggiungi le squadre.</p>'}</div>
    <div class="riep"><div class="box"><h3>La trade</h3><div id="t-riep">${riepilogoTrade(nome)}</div>
      <div style="margin-top:12px"><button class="btn" id="t-manda" ${an && an.testo && an.trade_aperte ? "" : "disabled"}>▶ Manda al bot${an && an.testo && !an.ok ? " lo stesso (la salva come bozza coi problemi)" : ""}</button> <button class="btn s" id="t-copia" ${an && an.testo ? "" : "disabled"}>Copia come testo</button></div></div>
      ${risposte()}</div>`;
  c.querySelectorAll(".r[data-tipo]").forEach((el) => el.onclick = (ev) => {
    if (ev.target.tagName === "SELECT" || el.classList.contains("no")) return;
    const tipo = el.dataset.tipo, id = +el.dataset.id, da = el.dataset.da;
    const i = T.asset.findIndex((a) => a.tipo === tipo && (a.giocatore_id || a.pick_id) === id && a.da === da);
    if (i >= 0) T.asset.splice(i, 1);
    else T.asset.push({ tipo, da, a: T.squadre.find((x) => x !== da), ...(tipo === "pick" ? { pick_id: id } : { giocatore_id: id }) });
    disegnaTrade(); anteprima();
  });
  c.querySelectorAll("select.dest").forEach((s) => s.onchange = () => {
    const [tipo, id, da] = s.dataset.k.split(":"); const a = T.asset.find((x) => x.tipo === tipo && String(x.giocatore_id || x.pick_id) === id && x.da === da);
    if (a) a.a = s.value; anteprima();
  });
  c.querySelectorAll("a.togli").forEach((a) => a.onclick = () => { const t = a.dataset.t; T.squadre = T.squadre.filter((x) => x !== t); T.asset = T.asset.filter((x) => x.da !== t && x.a !== t); disegnaTrade(); anteprima(); });
  const agg = $("#agg-sq"); if (agg) agg.onchange = async () => { if (!agg.value) return; T.squadre.push(agg.value); await carica(agg.value); disegnaTrade(); anteprima(); };
  $("#t-copia").onclick = () => navigator.clipboard && navigator.clipboard.writeText(T.anteprima.testo);
  $("#t-manda").onclick = mandaTrade;
  collegaRiga(); window.disegnaConv();
}

function riepilogoTrade(nome) {
  const an = T.anteprima;
  if (!T.asset.length) return '<p class="grigio">Tocca giocatori, pick e diritti da scambiare.</p>';
  const per = T.squadre.map((t) => { const out = T.asset.filter((a) => a.da === t); if (!out.length) return "";
    return `<div><b>${E(nome(t))}</b> manda: ${out.map((a) => { const d = T.dati[t]; const x = a.tipo === "pick" ? d.pick.find((p) => p.pick_id === a.pick_id) : (a.tipo === "giocatore" ? d.giocatori : d.diritti).find((g) => g.giocatore_id === a.giocatore_id);
      return E(a.tipo === "pick" ? `${x.anno} ${x.round === 1 ? "1°" : "2°"} giro${x.orig !== t ? " (da " + x.orig_nome + ")" : ""}` : a.tipo === "diritti" ? `diritti di ${x.nome}` : `${x.nome} (${x.importo}M)`) + ` → ${E(nome(a.a))}`; }).join(", ")}</div>`; }).join("");
  if (!an) return per + '<p class="grigio">⏳ il bot fa i conti…</p>';
  return per + `<div class="chk">${an.errori.map((x) => `<div class="ko">${E(x)}</div>`).join("")}${an.avvisi.map((x) => `<div class="wa">${E(x)}</div>`).join("")}
    ${an.ok ? '<div class="ok">✅ Per il bot la trade è valida: cap, roster, ruoli, Stepien</div>' : ""}</div>`;
}

function anteprima() {
  clearTimeout(T.timer);
  const r = $("#t-riep"); if (r && T.asset.length) r.innerHTML = riepilogoTrade((t) => (T.tutte.find((x) => x.id === t) || {}).nome || t).replace(/<div class="chk">[\s\S]*$/, "") + '<p class="grigio">⏳ il bot fa i conti…</p>';
  T.timer = setTimeout(async () => {
    const chiesta = JSON.stringify([T.squadre, T.asset]);
    try {
      const an = await az("main", "trade.anteprima", { squadre: T.squadre, asset: T.asset });
      if (chiesta !== JSON.stringify([T.squadre, T.asset])) return;           // nel frattempo è cambiata
      T.anteprima = an; disegnaTrade();
    } catch (e) { const x = $("#t-riep"); if (x) x.innerHTML += `<p class="errore">❌ ${E(e.message)}</p>`; }
  }, 350);
}

async function mandaTrade() {
  const io = window.S.stato.agisce, testo = T.anteprima.testo;
  const gm = T.tutte.find((t) => T.squadre.includes(t.id) && (t.gm_ids || []).includes(io.id));
  window.S.conv = []; window.disegnaConv();
  if (gm) await window.sequenza("main", [{ tipo: "comando", testo: "/import_trade" }, { tipo: "testo", testo }]);
  else await window.sequenza("main", [{ tipo: "comando", testo: "/admin_menu" }, { tipo: "bottone", data: "adm:trade" },
                                      { tipo: "bottone", data: "adm:trade_import" }, { tipo: "testo", testo }]);
}

// Panchina e quintetto
const Q = {};
async function apriPanchina(team) {
  vaiStrumenti();
  const io = window.S.stato.agisce;
  if (!T.tutte.length) T.tutte = await az("main", "lega.squadre").catch(() => []);
  const mia = T.tutte.find((t) => (t.gm_ids || []).includes(io.id));
  Q.team = team || (mia && mia.id) || Q.team || (T.tutte[0] || {}).id;
  Q.admin = !(mia && mia.id === Q.team);
  window.S.tool = { nome: Q.admin ? "panchina_admin" : "build_panchina", descrizione: "", livello: Q.admin ? "admin" : "gm", bot: "ipa", nomeBot: "IPanchinari" };
  window.S.conv = [];
  $("#centro").innerHTML = `<p class="grigio">Chiedo a IPanchinari…</p>`;
  try { Q.d = await az("ipa", "squadra.panchina", { team_id: Q.team }); } catch (e) { return errore($("#centro"), e); }
  const d = Q.d;
  Q.q = { ...d.quintetto };
  const nomeDi = Object.fromEntries(d.giocatori.map((g) => [g.id, g.nome]));
  Q.p = d.panchina ? d.panchina.righe.map((r) => ({ id: r.giocatore_id, testo: r.testo })) : [];
  Q.p.forEach((x) => { if (!x.testo) x.testo = nomeDi[x.id] || ""; });
  disegnaPanchina();
}

function disegnaPanchina() {
  const d = Q.d, gi = Object.fromEntries(d.giocatori.map((g) => [g.id, g]));
  const inQ = new Set(Object.values(Q.q).filter(Boolean)), inP = new Set(Q.p.map((x) => x.id));
  const partite = (g) => g.partite.length ? g.partite.map((p) => `<i>${ggmm(p.data)} ${p.casa ? "vs" : "@"} ${E(p.avversario)}${p.rinviata ? " (rinv.)" : ""}</i>`).join("") : '<span class="grigio">nessuna partita</span>';
  const stato = (s) => !s ? "" : `<span class="tag ${/out|susp/i.test(s) ? "out" : "dtd"}">${E(s)}</span>`;
  const n = d.giornata ? d.giornata.numero : null;
  const squadre = T.tutte.length && window.S.stato.agisce.ruolo !== "gm" ? `<select class="campo" id="pq-team" style="max-width:240px">${T.tutte.map((t) => `<option value="${t.id}" ${t.id === Q.team ? "selected" : ""}>${E(t.nome)}</option>`).join("")}</select>` : "";
  const max = d.giocatori_panchina || 5;
  $("#centro").innerHTML = `<div class="titolo"><h2>Panchina e quintetto${n ? ` · G${n}` : ""}</h2><small>${d.giornata ? `${ggmm(d.giornata.dal)}–${ggmm(d.giornata.al)} · ${d.aperta ? "scadenza " + oraIt(d.giornata.prima_partita) : "giornata chiusa"}` : "nessuna giornata"}</small><span class="ver">IPanchinari · ${Q.admin ? "da admin" : "GM"} · ${rigaComando("ipa", "")}</span></div>
    <div class="barra">${squadre}${d.stati_quando ? `<span class="grigio">🩺 stati ESPN del ${oraIt(d.stati_quando)}</span>` : ""}</div>
    <div class="lay"><div class="box"><div class="bh">Roster di ${E(d.nome)} <span>«＋ Quintetto» va nel ruolo del giocatore · «＋ Panchina» in fondo</span></div>
      ${d.giocatori.map((g) => `<div class="rr${inQ.has(g.id) || inP.has(g.id) ? " usato" : ""}"><span><b>${E(g.nome)}</b> <span class="grigio">${E(g.ruolo || "senza ruolo")} · ${E(g.nba || "?")}</span>${stato(g.stato)}</span>
        <span class="ng">${partite(g)}</span><span class="grigio">${g.media !== null ? virgola(g.media, 1) : ""}</span>
        <span class="az">${inQ.has(g.id) ? '<span class="grigio">in quintetto</span>' : inP.has(g.id) ? `<span class="grigio">panchina ${Q.p.findIndex((x) => x.id === g.id) + 1}</span>`
          : `${g.ruolo ? `<button class="ab" data-q="${g.id}">＋ Quintetto</button>` : ""}<button class="ab" data-p="${g.id}" ${Q.p.length >= max ? "disabled" : ""}>＋ Panchina</button>`}</span></div>`).join("")}</div>
     <div><div class="box"><div class="bh">Quintetto <span>${Q.admin ? "da admin: vale anche per la giornata in corso" : "si conferma per la giornata"}</span></div>
       ${d.ruoli.map((r) => { const g = gi[Q.q[r]]; return `<div class="slot${g && /out|susp/i.test(g.stato || "") ? " av" : ""}"><b class="ru">${r}</b><span>${g ? `${E(g.nome)} ${stato(g.stato)} <span class="grigio">${g.partite.length} partite</span>` : '<span class="grigio">vuoto</span>'}</span>${g ? `<a class="x" data-xq="${r}">✕</a>` : ""}</div>`; }).join("")}
       <div style="padding:8px 12px"><button class="btn" id="pq-quintetto" ${JSON.stringify(Q.q) === JSON.stringify(d.quintetto) && !d.aperta ? "disabled" : ""}>Salva${d.aperta && n ? " e conferma per la G" + n : ""}</button></div></div>
      <div class="box" style="margin-top:12px"><div class="bh">Panchina <span>trascina o usa ▲▼ · soprannome: scrivilo o scegli tra i salvati</span></div>
       ${Q.p.map((x, i) => { const g = gi[x.id] || { nome: "?", partite: [] }; const sop = d.soprannomi[String(x.id)] || [];
         return `<div class="pan" draggable="true" data-i="${i}"><span class="mani">⋮⋮</span><b>${i + 1}</b><span>${E(g.nome)} ${stato(g.stato)}</span>
           <input list="sop-${x.id}" value="${E(x.testo)}" data-i="${i}"><datalist id="sop-${x.id}">${[g.nome, ...sop].map((s) => `<option value="${E(s)}">`).join("")}</datalist>
           <span class="frecce"><a data-su="${i}">▲</a><a data-giu="${i}">▼</a><a data-via="${i}">✕</a></span></div>`; }).join("") || '<p class="grigio" style="padding:8px 12px">Vuota: «＋ Panchina» dal roster.</p>'}
       ${avvisiPanchina(gi)}
       <pre id="pq-testo">${E(Q.p.map((x) => x.testo).join("\n"))}</pre>
       <div style="padding:8px 12px"><button class="btn" id="pq-panchina" ${Q.p.length ? "" : "disabled"}>▶ Manda la panchina</button></div></div>
      ${risposte()}</div></div>`;
  const c = $("#centro");
  c.querySelectorAll("button[data-q]").forEach((b) => b.onclick = () => { const g = gi[+b.dataset.q]; Q.q[g.ruolo] = g.id; disegnaPanchina(); });
  c.querySelectorAll("button[data-p]").forEach((b) => b.onclick = () => { const g = gi[+b.dataset.p]; const sop = (d.soprannomi[String(g.id)] || [])[0]; Q.p.push({ id: g.id, testo: sop || g.nome }); disegnaPanchina(); });
  c.querySelectorAll("a[data-xq]").forEach((a) => a.onclick = () => { Q.q[a.dataset.xq] = null; disegnaPanchina(); });
  c.querySelectorAll("a[data-su]").forEach((a) => a.onclick = () => { const i = +a.dataset.su; if (i > 0) [Q.p[i - 1], Q.p[i]] = [Q.p[i], Q.p[i - 1]]; disegnaPanchina(); });
  c.querySelectorAll("a[data-giu]").forEach((a) => a.onclick = () => { const i = +a.dataset.giu; if (i < Q.p.length - 1) [Q.p[i + 1], Q.p[i]] = [Q.p[i], Q.p[i + 1]]; disegnaPanchina(); });
  c.querySelectorAll("a[data-via]").forEach((a) => a.onclick = () => { Q.p.splice(+a.dataset.via, 1); disegnaPanchina(); });
  c.querySelectorAll(".pan input").forEach((inp) => inp.oninput = () => { Q.p[+inp.dataset.i].testo = inp.value; $("#pq-testo").textContent = Q.p.map((x) => x.testo).join("\n"); });
  let da = null;
  c.querySelectorAll(".pan[draggable]").forEach((el) => {
    el.ondragstart = () => { da = +el.dataset.i; el.classList.add("drag"); };
    el.ondragover = (ev) => ev.preventDefault();
    el.ondrop = (ev) => { ev.preventDefault(); const a = +el.dataset.i; if (da === null || da === a) return; const [x] = Q.p.splice(da, 1); Q.p.splice(a, 0, x); da = null; disegnaPanchina(); };
  });
  const sel = $("#pq-team"); if (sel) sel.onchange = () => apriPanchina(sel.value);
  $("#pq-panchina").onclick = mandaPanchina;
  $("#pq-quintetto").onclick = salvaQuintetto;
  collegaRiga(); window.disegnaConv();
}

function avvisiPanchina(gi) {
  const av = Q.p.map((x, i) => ({ g: gi[x.id], i })).filter((x) => x.g && /out|susp/i.test(x.g.stato || "") && x.i < Q.p.length - 1)
    .map((x) => `${x.g.nome} è ${x.g.stato} al ${x.i + 1}° posto`);
  const senza = Q.p.map((x) => gi[x.id]).filter((g) => g && !g.partite.length).map((g) => `${g.nome} non gioca in questa giornata`);
  const tutti = [...av, ...senza];
  return tutti.length ? `<div class="nota" style="margin:8px 12px">${tutti.map((t) => `<div class="wa">⚠️ ${E(t)}</div>`).join("")}</div>` : "";
}

async function mandaPanchina() {
  const righe = Q.p.map((x) => x.testo.trim()).filter(Boolean).join("\n");
  window.S.conv = []; window.disegnaConv();
  if (Q.admin) await window.sequenza("ipa", [{ tipo: "comando", testo: `/panchina_admin ${Q.d.nome}\n${righe}` }]);
  else await window.sequenza("ipa", [{ tipo: "testo", testo: righe }]);
}

async function salvaQuintetto() {
  const d = Q.d, t = Q.team, n = d.giornata && d.giornata.numero;
  const passi = [{ tipo: "comando", testo: Q.admin ? `/quintetto_admin ${d.nome}` : "/quintetto" }];
  for (const r of d.ruoli) if ((Q.q[r] || null) !== (d.quintetto[r] || null)) passi.push({ tipo: "bottone", data: `q:s:${t}:${r}:${Q.q[r] || 0}` });
  if (d.aperta && n) passi.push({ tipo: "bottone", data: `q:ok:${t}:${n}` });
  window.S.conv = []; window.disegnaConv();
  const r = await window.sequenza("ipa", passi);
  if (r && r.stato === "fatta") { Q.d = await az("ipa", "squadra.panchina", { team_id: t }); Q.q = { ...Q.d.quintetto }; disegnaPanchina(); }
}
})();

// ── Accessi alla mini app (v9.4.0, solo per il Dev) ─────────────────────────────────────────────────────────────────
window.paginaAccessi = async function () {
  const E = window.E, c = document.getElementById("centro");
  c.innerHTML = `<p class="grigio" style="padding:12px">Carico gli accessi…</p>`;
  let d;
  try { d = await api("/api/accessi?giorni=14"); } catch (e) { c.innerHTML = `<p class="errore">${E(e.message)}</p>`; return; }
  const ora = (x) => new Date(x).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const ESITO = { ok: "✅ entrato", firma: "⛔ senza firma", fuori: "🚫 fuori lega", limite: "⏱ oltre i limiti", bloccato: "🧱 bloccato", tester: "🧪 non tester" };
  const rif = d.giorni.reduce((n, g) => n + g.firma + g.fuori + g.limite, 0);
  c.innerHTML = `<div class="ph">Accessi alla mini app <span>ultimi 14 giorni · ${rif} respinti</span></div>
    <div class="larga" style="padding:0 12px 12px">
    <table class="tab"><thead><tr><th>Giorno</th><th>Aperture</th><th>Persone</th><th>Senza firma</th><th>Fuori lega</th><th>Oltre i limiti</th><th>Indirizzi</th></tr></thead><tbody>
      ${d.giorni.map((g) => `<tr><td>${E(String(g.giorno))}</td><td>${g.ok}</td><td>${g.persone}</td><td>${g.firma || ""}</td><td>${g.fuori || ""}</td><td>${g.limite || ""}</td><td>${g.indirizzi}</td></tr>`).join("") || `<tr><td colspan="7" class="grigio">Nessun accesso.</td></tr>`}
    </tbody></table>
    <h3 style="margin:16px 0 6px">Indirizzi respinti</h3>
    <table class="tab"><thead><tr><th>Indirizzo</th><th>Volte</th><th>Perché</th><th>L'ultima</th><th>Programma</th></tr></thead><tbody>
      ${d.respinti.map((r) => `<tr><td><code>${E(r.ip)}</code></td><td>${r.volte}</td><td>${(r.esiti || []).map((x) => ESITO[x] || x).join(", ")}</td><td>${ora(r.ultima)}</td><td class="grigio">${E((r.agente || "").slice(0, 70))}</td></tr>`).join("") || `<tr><td colspan="5" class="grigio">Nessuno: bene.</td></tr>`}
    </tbody></table>
    <h3 style="margin:16px 0 6px">Ultimi 100</h3>
    <table class="tab"><thead><tr><th>Quando</th><th>Esito</th><th>Chi</th><th>Indirizzo</th><th>Dove</th></tr></thead><tbody>
      ${d.ultimi.map((r) => `<tr><td>${ora(r.quando)}</td><td>${ESITO[r.esito] || E(r.esito)}</td><td>${E(r.nome || "")}${r.uid ? ` <span class="grigio">${r.uid}</span>` : ""}</td><td><code>${E(r.ip || "")}</code></td><td class="grigio">${E(r.percorso || "")}</td></tr>`).join("")}
    </tbody></table>
    <p class="grigio" style="margin-top:10px">Gli avvisi (oltre 30 rifiuti in un'ora) e il riassunto di ogni mattina arrivano a te in privato dal bot principale. Per spegnere la mini app: <code>sudo tailscale funnel --https=443 off</code></p></div>`;
};

