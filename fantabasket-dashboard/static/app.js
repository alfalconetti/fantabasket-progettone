// Dashboard di Luca (v9.0.0): strumenti = comandi dei bot, eseguiti dai bot stessi tramite la coda.
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const E = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const S = { stato: null, strumenti: [], pagina: "strumenti", tool: null, conv: [], attesa: null, aperti: {}, sel: null, dati: {} };

async function api(path, opts = {}) {
  const r = await fetch(path, { credentials: "same-origin", headers: { "Content-Type": "application/json" }, ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined });
  if (r.status === 401 && path !== "/api/accedi") { mostraAccesso(); throw new Error("accesso"); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail || d.errore || r.statusText);
  return d;
}

// ── accesso ──────────────────────────────────────────────────────────────────────────────────────────────────────
function mostraAccesso() { $("#app").hidden = true; $("#accesso").hidden = false; $("#password").focus(); }
$("#form-accesso").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try { await api("/api/accedi", { method: "POST", body: { password: $("#password").value } }); $("#password").value = ""; avvia(); }
  catch (e) { $("#errore-accesso").textContent = e.message; }
});
$("#esci").onclick = async () => { await api("/api/esci", { method: "POST" }).catch(() => {}); mostraAccesso(); };

// ── testata, banner, stato dei bot ───────────────────────────────────────────────────────────────────────────────
async function caricaStato() {
  S.stato = await api("/api/stato");
  const a = S.stato.agisce;
  $("#chi").textContent = a.id === S.stato.io.id ? "👤 Luca · Dev" : `👤 ${a.nome} (impersonato)`;
  $("#bot-stato").innerHTML = S.stato.bot.map((b) =>
    `<span title="${E(b.nome)} ${E(b.versione || "")}"><i class="pallino ${b.vivo ? "" : "giu"}"></i>${E(b.bot)}</span>`).join(" ");
  const imp = a.id !== S.stato.io.id;
  $("#banner").hidden = !imp;
  document.body.classList.toggle("con-banner", imp);
  if (imp) {
    const fino = new Date(S.stato.impersona_fino * 1000).toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" });
    $("#banner").innerHTML = `<span>👤 <b>Stai impersonando ${E(a.nome)}</b> (${E(a.squadra || a.ruolo)}) · vedi e puoi fare solo quello che può lui · ` +
      `sul canale log e nel registro: «${E(a.nome_richiesta)}» · scade alle ${fino}</span><button id="torna">Torna a Luca</button>`;
    $("#torna").onclick = () => impersona(null);
  }
}

async function impersona(id) {
  await api("/api/impersona", { method: "POST", body: { id } });
  S.tool = null; S.conv = []; S.sel = null;
  await caricaStato(); await caricaStrumenti(); vai("strumenti");
}

document.querySelectorAll(".mast a[data-pagina]").forEach((a) => a.onclick = () => vai(a.dataset.pagina));
// pagine larghe (Lega, Giornata, costruttori): senza la colonna della cronologia, che resta in Strumenti
window.largo = (si) => document.body.classList.toggle("largo", !!si);
function vai(p) {
  S.pagina = p;
  window.largo(p === "lega" || p === "giornata" || p === "accessi");
  document.querySelectorAll(".mast a[data-pagina]").forEach((a) => a.classList.toggle("on", a.dataset.pagina === p));
  ({ strumenti: paginaStrumenti, dati: paginaDati, utenti: paginaUtenti, telegram: paginaTelegram,
     lega: () => window.paginaLega(), giornata: () => window.paginaGiornata(), accessi: () => window.paginaAccessi() })[p]();
}

// ── strumenti (pannello a sinistra) ──────────────────────────────────────────────────────────────────────────────
async function caricaStrumenti() { S.strumenti = (await api("/api/strumenti")).bot; }

function pannelloStrumenti(filtro = "") {
  const tot = S.strumenti.reduce((n, b) => n + b.comandi.length, 0);
  const f = filtro.toLowerCase().replace(/^\//, "");
  let h = `<div class="ph">Strumenti <span>${tot}</span></div><input class="cerca" id="cerca" placeholder="🔍 Cerca tra ${tot} comandi…" value="${E(filtro)}">`;
  for (const b of S.strumenti) {
    const cc = b.comandi.filter((c) => !f || c.nome.includes(f) || (c.descrizione || "").toLowerCase().includes(f));
    if (f && !cc.length) continue;
    const aperto = f || S.aperti[b.bot];
    h += `<div class="sez" data-bot="${b.bot}">${aperto ? "▾" : "▸"} ${E(b.nome)}${b.vivo ? "" : ' <i class="pallino giu" title="spento"></i>'}<span>${cc.length}</span></div>`;
    if (aperto) for (const c of cc) {
      const on = S.tool && S.tool.bot === b.bot && S.tool.nome === c.nome ? " on" : "";
      const lv = c.livello !== "gm" ? `<i class="lv ${c.livello}">${c.livello}</i>` : "";
      h += `<a class="tool${on}" data-bot="${b.bot}" data-nome="${E(c.nome)}"><b>${E(c.nome)}</b>${lv}<small>${E(c.descrizione)}</small></a>`;
    }
  }
  const sx = $("#sinistra"); const scroll = sx.scrollTop;
  sx.innerHTML = h; sx.scrollTop = scroll;
  const cerca = $("#cerca");
  cerca.oninput = () => { pannelloStrumenti(cerca.value); const c = $("#cerca"); c.focus(); c.setSelectionRange(c.value.length, c.value.length); };
  sx.querySelectorAll(".sez").forEach((el) => el.onclick = () => { S.aperti[el.dataset.bot] = !S.aperti[el.dataset.bot]; pannelloStrumenti(cerca.value); });
  sx.querySelectorAll(".tool").forEach((el) => el.onclick = () => {
    const b = S.strumenti.find((x) => x.bot === el.dataset.bot);
    S.tool = { ...b.comandi.find((c) => c.nome === el.dataset.nome), bot: b.bot, nomeBot: b.nome };
    S.conv = []; S.sel = null; pannelloStrumenti(cerca.value);
    const costruttore = window.costruttoreDi && window.costruttoreDi(S.tool);
    costruttore ? costruttore() : formStrumento();
  });
}

function paginaStrumenti() { pannelloStrumenti(); S.tool ? formStrumento() : benvenuto(); cronologia(); }

function benvenuto() {
  const a = S.stato.agisce;
  const tot = S.strumenti.reduce((n, b) => n + b.comandi.length, 0);
  $("#centro").innerHTML = `<div class="titolo"><h2>Strumenti</h2><small>ogni comando dei bot è uno strumento</small></div>
    <div class="aiuto" style="border:0"><p>${tot} strumenti visibili a <b>${E(a.nome)}</b> (${E(a.ruolo)}). Scegline uno a sinistra:
    lo esegue il bot stesso, con le stesse regole e gli stessi controlli di Telegram. Le risposte (testo, immagini, PDF, bottoni)
    arrivano qui; i messaggi verso gruppi e canali partono davvero.</p>
    <p class="grigio">Le richieste passano da una coda: se un bot è spento, aspettano un minuto e poi scadono (mai eseguite dopo).</p></div>`;
}

function suggerimento(descr) { const m = (descr || "").match(/\[[^\]]+\]|[A-Z]{2,}(?:\s[A-Z]{2,})*/g); return m ? m.join(" ") : ""; }

function formStrumento() {
  window.largo(false);
  const t = S.tool;
  const fasi = t.fasi ? `<p class="grigio">Fasi: ${E(t.fasi.join(", "))}</p>` : "";
  $("#centro").innerHTML = `<div class="titolo"><h2>${E(t.nome)}</h2><small>${E(t.descrizione)}</small>
      <span class="ver">${E(t.nomeBot)} · ${E(t.livello)}</span></div>
    <form id="form-tool"><div class="par"><label>Argomenti</label>
      <input class="campo" id="argomenti" placeholder="${E(suggerimento(t.descrizione)) || "(nessuno: il bot chiede con i bottoni)"}" autocomplete="off">
      <small>Come su Telegram, dopo /${E(t.nome)}. Vuoto: come scrivere solo il comando.</small></div>
      <button class="btn" id="esegui">▶ Esegui</button> <span class="grigio" id="stato-tool"></span></form>
    <div class="uscite" id="uscite"></div>
    <div class="aiuto"><h3>Cosa fa</h3><p>Lo stesso di <code>/${E(t.nome)}</code> nel ${E(t.nomeBot)}: ${E(t.descrizione)}.
      Lo esegue il bot, come se l'avesse scritto ${E(S.stato.agisce.nome)} in privato.</p>${fasi}</div>`;
  $("#form-tool").onsubmit = (ev) => { ev.preventDefault(); S.conv = []; invia({ tipo: "comando", testo: `/${t.nome} ${$("#argomenti").value}`.trim() }); };
  $("#argomenti").focus();
  disegnaConv();
}

// ── esecuzione e risposte ────────────────────────────────────────────────────────────────────────────────────────
async function invia(richiesta, bot) {
  const t = S.tool;
  const btn = $("#esegui"); if (btn) btn.disabled = true;
  try {
    const { id } = await api("/api/esegui", { method: "POST", body: { bot: bot || t.bot, ...richiesta } });
    S.sel = id; cronologia();
    return await segui(id);
  } catch (e) { statoTool(`❌ ${e.message}`); if (btn) btn.disabled = false; }
}

// una sequenza di passi (comando, bottone, testo) uno dopo l'altro, come li farebbe una persona su Telegram: per i
// costruttori grafici, che finiscono negli stessi comandi e bottoni del bot. Un bottone si preme sul messaggio che lo
// ha (l'ultimo, se nessuno lo ha). Si ferma al primo errore.
async function sequenza(bot, passi) {
  for (const p of passi) {
    let r;
    if (p.tipo === "bottone") {
      const m = [...S.conv].reverse().find((x) => (x.tastiera || []).flat().some((b) => b.data === p.data))
             || [...S.conv].reverse().find((x) => x.id);
      r = await invia({ tipo: "bottone", data: p.data, messaggio: m ? { id: m.id, testo: m.testo || "", tastiera: m.tastiera } : null }, bot);
    } else r = await invia(p, bot);
    if (!r || r.stato !== "fatta") return r;
  }
  return { stato: "fatta" };
}
window.sequenza = sequenza; window.invia = invia; window.disegnaConv = disegnaConv; window.api = api; window.S = S;
window.E = E; window.cronologia = cronologia; window.pannelloStrumenti = pannelloStrumenti; window.formStrumento = formStrumento;

function statoTool(t) { const el = $("#stato-tool"); if (el) el.textContent = t; }

async function segui(id) {
  S.attesa = id;
  const inizio = Date.now();
  while (S.attesa === id) {  // eslint-disable-line no-unmodified-loop-condition
    const r = await api(`/api/richiesta/${id}`).catch(() => null);
    if (r) {
      statoTool({ attesa: "⏳ in coda…", in_corso: "⚙️ il bot sta lavorando…", fatta: "✅ fatto", errore: "❌ errore", scaduta: "⌛ scaduta" }[r.stato]);
      if (["fatta", "errore", "scaduta"].includes(r.stato)) {
        applica(r.uscite || [], id);
        if (r.errore) S.conv.push({ tipo: "erroremsg", testo: r.errore });
        disegnaConv(); cronologia();
        const btn = $("#esegui"); if (btn) btn.disabled = false;
        S.attesa = null; return r;
      }
    }
    if (Date.now() - inizio > 240000) { statoTool("⌛ nessuna risposta in 4 minuti"); S.attesa = null; return null; }
    await new Promise((ok) => setTimeout(ok, 700));
  }
}

// rid e indice di ogni uscita (v9.4.1): per mandarla su Telegram (/api/inoltra) serve sapere da quale risposta viene
function applica(uscite, rid) {
  uscite.forEach((u, i) => {
    const dove = rid ? { _rid: rid, _i: i } : {};
    if (u.tipo === "modifica") {
      const m = S.conv.find((x) => x.id === u.id);
      if (m) { if ("testo" in u) { m.testo = u.testo; m.html = u.html; } if (u.dati) { m.dati = u.dati; m.mime = u.mime; Object.assign(m, dove); }
               m.tastiera = u.tastiera; m.modificato = true; }
      else S.conv.push({ ...u, ...dove, tipo: u.dati ? "foto" : "messaggio", modificato: true });
    } else if (u.tipo === "cancella") {
      S.conv = S.conv.filter((x) => x.id !== u.id);
    } else S.conv.push({ ...u, ...dove });
  });
}

function telegramHtml(testo) {
  const doc = new DOMParser().parseFromString(`<div>${testo}</div>`, "text/html");
  const ok = new Set(["B", "STRONG", "I", "EM", "U", "INS", "S", "STRIKE", "DEL", "A", "CODE", "PRE", "BLOCKQUOTE", "SPAN", "TG-SPOILER", "BR"]);
  const pulisci = (n) => {
    for (const c of [...n.childNodes]) {
      if (c.nodeType === 1) {
        if (!ok.has(c.tagName)) { c.replaceWith(...c.childNodes); continue; }
        for (const a of [...c.attributes]) if (!(c.tagName === "A" && a.name === "href" && /^https?:|^tg:/.test(a.value))) c.removeAttribute(a.name);
        if (c.tagName === "A") { c.target = "_blank"; c.rel = "noopener"; }
        pulisci(c);
      }
    }
  };
  pulisci(doc.body.firstChild);
  return doc.body.firstChild.innerHTML;
}

// ── azioni sulle uscite (v9.3.2, Luca 23/12: «download di immagini e pdf con un tasto, migliorabile») ─────────────
// Un elenco: ogni voce dice quando compare (quando) e cosa fa (fa). Per aggiungerne una basta una riga qui (anche da
// un'altra pagina: window.AZIONI_USCITA.push({...})); i bottoni compaiono sotto ogni uscita che la ammette.
const ESTENSIONI = { "image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp", "application/pdf": "pdf",
                     "text/csv": "csv", "application/json": "json", "text/plain": "txt" };
function blobDi(m) {
  const b = atob(m.dati), a = new Uint8Array(b.length);
  for (let i = 0; i < b.length; i++) a[i] = b.charCodeAt(i);
  return new Blob([a], { type: m.mime || "application/octet-stream" });
}
function nomeFile(m) {
  if (m.nome) return m.nome;
  const d = new Date(), z = (n) => String(n).padStart(2, "0");
  const quando = `${d.getFullYear()}${z(d.getMonth() + 1)}${z(d.getDate())}-${z(d.getHours())}${z(d.getMinutes())}`;
  const cmd = String((S.tool && S.tool.nome) || "bot").replace(/[^\w-]+/g, "_");
  return `${cmd}-${quando}.${ESTENSIONI[m.mime] || (m.tipo === "foto" ? "png" : "bin")}`;
}
function scarica(m) {
  const u = URL.createObjectURL(blobDi(m)), a = document.createElement("a");
  a.href = u; a.download = nomeFile(m); document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(u), 10000);
}
function avvisa(t) {
  const n = document.createElement("div"); n.className = "toast"; n.textContent = t; document.body.appendChild(n);
  setTimeout(() => n.remove(), 1800);
}
const conFile = (m) => (m.tipo === "foto" || m.tipo === "documento") && m.dati && !m.rimosso;
// v9.4.1: il file nella tua chat col bot che l'ha prodotto, come se l'avessi chiesto su Telegram (anche impersonando)
async function suTelegram(m) {
  try {
    const { id } = await api("/api/inoltra", { method: "POST", body: { rid: m._rid, indice: m._i } });
    for (let k = 0; k < 60; k++) {
      const r = await api(`/api/richiesta/${id}`);
      if (["fatta", "errore", "scaduta"].includes(r.stato)) { avvisa(r.stato === "fatta" ? "📲 Mandata nella tua chat" : "❌ " + (r.errore || r.stato)); return; }
      await new Promise((ok) => setTimeout(ok, 700));
    }
    avvisa("⌛ il bot non ha risposto");
  } catch (e) { avvisa("❌ " + e.message); }
}
window.AZIONI_USCITA = [
  { id: "telegram", etichetta: "📲 Su Telegram", quando: (m) => conFile(m) && !!m._rid, fa: suTelegram },
  { id: "scarica", etichetta: "⬇ Scarica", quando: conFile, fa: scarica },
  { id: "apri", etichetta: "↗ Apri", quando: (m) => conFile(m) && /^image\/|pdf$/.test(m.mime || (m.tipo === "foto" ? "image/png" : "")),
    fa: (m) => { const u = URL.createObjectURL(blobDi(m)); window.open(u, "_blank", "noopener"); setTimeout(() => URL.revokeObjectURL(u), 60000); } },
  { id: "copia-img", etichetta: "📋 Copia immagine", quando: (m) => conFile(m) && m.tipo === "foto" && (m.mime || "image/png") === "image/png" && window.ClipboardItem && navigator.clipboard,
    fa: async (m) => { try { await navigator.clipboard.write([new ClipboardItem({ "image/png": blobDi(m) })]); avvisa("Immagine copiata"); } catch (e) { avvisa("Copia non riuscita: " + e.message); } } },
  { id: "copia-testo", etichetta: "📋 Copia testo", quando: (m) => !!m.testo && navigator.clipboard,
    fa: async (m) => { const d = document.createElement("div"); d.innerHTML = m.html ? telegramHtml(m.testo) : E(m.testo);
      try { await navigator.clipboard.writeText(d.textContent); avvisa("Testo copiato"); } catch (e) { avvisa("Copia non riuscita: " + e.message); } } },
];
// in cima alla conversazione, quando ci sono due o più file: tutti in una volta
window.AZIONI_CONV = [
  { id: "scarica-tutti", etichetta: (n) => `⬇ Scarica tutti (${n})`, quando: (ms) => ms.filter(conFile).length > 1,
    fa: (ms) => ms.filter(conFile).forEach((m, i) => setTimeout(() => scarica(m), i * 300)), conta: (ms) => ms.filter(conFile).length },
];
function barraUscita(m, i) {
  const az = window.AZIONI_USCITA.filter((a) => { try { return a.quando(m); } catch (e) { return false; } });
  return az.length ? `<div class="azioni-uscita">${az.map((a) => `<button type="button" data-i="${i}" data-az="${E(a.id)}">${E(a.etichetta)}</button>`).join("")}</div>` : "";
}

function disegnaConv() {
  const box = $("#uscite"); if (!box) return;
  if (window.dopoConv) window.dopoConv();
  let h = "";
  const azc = window.AZIONI_CONV.filter((a) => { try { return a.quando(S.conv); } catch (e) { return false; } });
  if (azc.length) h += `<div class="azioni-conv">${azc.map((a) => `<button type="button" class="btn s p" data-azc="${E(a.id)}">${E(typeof a.etichetta === "function" ? a.etichetta(a.conta ? a.conta(S.conv) : 0) : a.etichetta)}</button>`).join("")}</div>`;
  S.conv.forEach((m, i) => {
    const testo = m.testo ? (m.html ? telegramHtml(m.testo) : E(m.testo)) : "";
    let corpo = "";
    if (m.tipo === "foto" && m.dati) corpo = `<img src="data:${m.mime || "image/png"};base64,${m.dati}" alt="">`;
    else if ((m.tipo === "foto" || m.tipo === "documento") && m.rimosso) corpo = `<span class="grigio">(${m.tipo === "foto" ? "immagine" : "file"} tolto dalla pulizia: riesegui il comando)</span><br>`;
    else if (m.tipo === "documento" && m.dati) corpo = `<a class="file" download="${E(m.nome || "file")}" href="data:${m.mime};base64,${m.dati}">📄 ${E(m.nome || "file")}</a><br>`;
    else if (m.tipo === "altro") corpo = `<span class="grigio">(${E(m.metodo)})</span>`;
    if (m.nota) corpo += `<span class="grigio">${E(m.nota)}</span><br>`;
    let tast = "";
    if (m.tastiera) tast = `<div class="tast">${m.tastiera.map((riga) => `<div>${riga.map((b, j) =>
      b.url ? `<a href="${E(b.url)}" target="_blank" rel="noopener">${E(b.testo)} ↗</a>`
            : `<button data-i="${i}" data-data="${E(b.data || "")}">${E(b.testo)}</button>`).join("")}</div>`).join("")}</div>`;
    const cls = m.tipo === "avviso" ? " avviso" : m.tipo === "erroremsg" ? " erroremsg" : "";
    h += `<div class="msg${cls}${m.modificato ? " modificato" : ""}">${m.tipo === "avviso" ? "🔔 " : m.tipo === "erroremsg" ? "❌ " : ""}${corpo}${testo}${tast}${barraUscita(m, i)}</div>`;
  });
  if (S.conv.length) h += `<form class="rispondi" id="rispondi"><input class="campo" id="testo-libero" placeholder="Rispondi al bot con un messaggio (quando lo chiede)"><button class="btn s">Invia</button></form>`;
  box.innerHTML = h;
  box.querySelectorAll(".tast button").forEach((b) => b.onclick = () => {
    const m = S.conv[+b.dataset.i];
    invia({ tipo: "bottone", data: b.dataset.data, messaggio: { id: m.id, testo: m.testo || "", tastiera: m.tastiera } });
  });
  box.querySelectorAll(".azioni-uscita button").forEach((b) => b.onclick = () => {
    const a = window.AZIONI_USCITA.find((x) => x.id === b.dataset.az); if (a) a.fa(S.conv[+b.dataset.i]);
  });
  box.querySelectorAll("[data-azc]").forEach((b) => b.onclick = () => {
    const a = window.AZIONI_CONV.find((x) => x.id === b.dataset.azc); if (a) a.fa(S.conv);
  });
  const r = $("#rispondi");
  if (r) r.onsubmit = (ev) => { ev.preventDefault(); const v = $("#testo-libero").value.trim(); if (v) invia({ tipo: "testo", testo: v }); };
}

// ── cronologia (a destra) ────────────────────────────────────────────────────────────────────────────────────────
const NOME_BOT = { main: "principale", louca: "loucabot", aste: "aste", ipa: "IPanchinari", giochi: "QF Games", klra: "klra" };
async function cronologia() {
  const righe = await api("/api/cronologia").catch(() => []);
  const a = S.stato.agisce, imp = a.id !== S.stato.io.id;
  let h = `<div class="ph">Cronologia <span>${E(imp ? a.nome : "Luca")}</span></div>`;
  if (!righe.length) h += `<p class="grigio" style="padding:10px 12px">Ancora niente.</p>`;
  for (const r of righe) {
    const ora = new Date(r.creata).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
    const cosa = r.tipo === "bottone" ? `bottone ${r.data}` : r.testo;
    const per = r.utente && r.utente.nome && r.utente.nome !== "Luca" ? ` · ${E(r.utente.nome)}` : "";
    const stato = { attesa: "in coda", in_corso: "in corso…", fatta: "fatto", errore: r.errore || "errore", scaduta: "scaduta" }[r.stato];
    h += `<div class="h ${r.stato}${S.sel === r.id ? " sel" : ""}" data-id="${r.id}"><b>${r.id}: ${E(cosa)}</b>
      <small>${E(NOME_BOT[r.bot] || r.bot)} · ${E(stato)}${r.file ? ` · ${r.file} file` : ""}${r.file_tolti ? " (file tolti)" : ""}${per} · ${ora}</small></div>`;
  }
  $("#destra").innerHTML = h;
  $("#destra").querySelectorAll(".h").forEach((el) => el.onclick = () => riapri(+el.dataset.id));
}

async function riapri(id) {
  const r = await api(`/api/richiesta/${id}`);
  const b = S.strumenti.find((x) => x.bot === r.bot);
  const nome = (r.tipo === "comando" ? (r.testo || "").split(/\s+/)[0].replace(/^\//, "") : null);
  const c = b && nome ? b.comandi.find((x) => x.nome === nome) : null;
  S.tool = { ...(c || { nome: nome || r.tipo, descrizione: "", livello: "gm" }), bot: r.bot, nomeBot: b ? b.nome : r.bot };
  S.conv = []; S.sel = id;
  if (S.pagina !== "strumenti") { S.pagina = "strumenti"; document.querySelectorAll(".mast a[data-pagina]").forEach((a) => a.classList.toggle("on", a.dataset.pagina === "strumenti")); }
  pannelloStrumenti(); formStrumento();
  if (r.tipo === "comando") $("#argomenti").value = (r.testo || "").split(/\s+/).slice(1).join(" ");
  applica(r.uscite || [], id); if (r.errore) S.conv.push({ tipo: "erroremsg", testo: r.errore });
  disegnaConv(); cronologia();
  if (["attesa", "in_corso"].includes(r.stato)) segui(id);
}

// ── utenti e impersonazione ──────────────────────────────────────────────────────────────────────────────────────
async function paginaUtenti() {
  pannelloStrumenti(); cronologia();
  const uu = await api("/api/utenti");
  const io = S.stato.io.id;
  $("#centro").innerHTML = `<div class="titolo"><h2>Utenti</h2><small>chi usa i bot</small><span class="ver">${uu.length} persone</span></div>
    <input class="cerca" style="margin:10px 0;width:100%" id="cerca-utenti" placeholder="🔍 Cerca per nome, squadra o id…">
    <table><thead><tr><th>Persona</th><th>Squadra</th><th>Ruolo</th><th>Ultima azione</th><th></th></tr></thead><tbody id="righe-utenti"></tbody></table>
    <div class="aiuto"><h3>Impersonare</h3><p>Come in Galaxy: vedi gli strumenti, la cronologia e le risposte esattamente come lui, e
    le richieste partono col suo id (i bot gli applicano i suoi permessi). Nel registro e sul canale log compare «Luca per …».
    Si esce dalla striscia gialla; dopo 30 minuti si esce da soli. Attenzione: se lui è a metà di un comando a più passi su
    Telegram, la conversazione è la stessa.</p></div>`;
  const disegna = (f = "") => {
    f = f.toLowerCase();
    $("#righe-utenti").innerHTML = uu.filter((u) => !f || `${u.nome} ${u.squadra || ""} ${u.id}`.toLowerCase().includes(f)).map((u) => `<tr>
      <td><b>${E(u.nome)}</b> <span class="grigio">${u.id}</span></td><td>${E(u.squadra || (u.bot ? u.bot.join(", ") : "—"))}</td>
      <td><span class="ruolo ${u.ruolo}">${u.ruolo}</span></td>
      <td>${u.ultima_azione ? new Date(u.ultima_azione).toLocaleString("it-IT") : "—"}</td>
      <td>${u.id === io ? "—" : `<button class="btn s p" data-id="${u.id}">Impersona</button>`}</td></tr>`).join("");
    $("#righe-utenti").querySelectorAll("button").forEach((b) => b.onclick = () => impersona(+b.dataset.id));
  };
  disegna(); $("#cerca-utenti").oninput = (ev) => disegna(ev.target.value);
}

// ── da Telegram (registro azioni) ────────────────────────────────────────────────────────────────────────────────
async function paginaTelegram() {
  pannelloStrumenti(); cronologia();
  const rr = await api("/api/registro");
  $("#centro").innerHTML = `<div class="titolo"><h2>Da Telegram</h2><small>le ultime azioni nei bot (registro azioni)</small></div>
    <table><thead><tr><th>Quando</th><th>Bot</th><th>Chi</th><th>Veste</th><th>Azione</th><th>Squadre</th><th>Cosa</th></tr></thead><tbody>
    ${rr.map((r) => `<tr><td>${new Date(r.quando).toLocaleString("it-IT")}</td><td>${E(r.bot)}</td><td>${E(r.chi_nome || r.chi_id || "")}</td>
      <td><span class="ruolo ${r.veste === "dev" ? "dev" : r.veste === "gm" ? "gm" : ""}">${E(r.veste)}</span></td><td>${E(r.azione)}</td>
      <td>${E((r.squadre || []).join(", "))}</td><td title="${E([r.prima, r.dopo, r.nota].filter(Boolean).join(" → "))}">${E(r.oggetto || "")}</td></tr>`).join("")}
    </tbody></table>`;
}

// ── Dati (sola lettura) ──────────────────────────────────────────────────────────────────────────────────────────
async function paginaDati() {
  cronologia();
  if (!S.dati.tabelle) S.dati.tabelle = await api("/api/dati/tabelle");
  const pannello = (f = "") => {
    f = f.toLowerCase();
    const tt = S.dati.tabelle.filter((t) => !f || t.nome.includes(f));
    let h = `<div class="ph">Tabelle <span>${S.dati.tabelle.length}</span></div><input class="cerca" id="cerca-tab" placeholder="🔍 Cerca una tabella…" value="${E(f)}">`;
    let schema = "";
    for (const t of tt) {
      if (t.schema !== schema) { schema = t.schema; h += `<div class="sez">${E(schema)}</div>`; }
      const on = S.dati.tab && S.dati.tab.nome === t.nome && S.dati.tab.schema === t.schema ? " on" : "";
      h += `<a class="tool${on}" data-s="${E(t.schema)}" data-n="${E(t.nome)}"><b>${E(t.nome)}</b>${t.vista ? '<i class="lv">vista</i>' : ""}<small>${t.vista || !t.righe ? "" : `~${t.righe} righe`}</small></a>`;
    }
    $("#sinistra").innerHTML = h;
    const c = $("#cerca-tab"); c.oninput = () => { pannello(c.value); const x = $("#cerca-tab"); x.focus(); x.setSelectionRange(x.value.length, x.value.length); };
    $("#sinistra").querySelectorAll(".tool").forEach((el) => el.onclick = () => {
      S.dati.tab = { schema: el.dataset.s, nome: el.dataset.n, pagina: 0, ordina: null, disc: false, filtro: "" };
      pannello(c.value); tabella();
    });
  };
  pannello();
  S.dati.tab ? tabella() : queryLibera();
}

function griglia(colonne, righe, ordinabile) {
  const cella = (v) => v === null ? '<span class="grigio">NULL</span>' : E(typeof v === "object" ? JSON.stringify(v) : v);
  return `<div class="tabdati"><table><thead><tr>${colonne.map((c) => `<th data-c="${E(c.nome)}">${E(c.nome)}${ordinabile && S.dati.tab.ordina === c.nome ? (S.dati.tab.disc ? " ▼" : " ▲") : ""}</th>`).join("")}</tr></thead>
    <tbody>${righe.map((r) => `<tr>${colonne.map((c) => `<td>${cella(r[c.nome])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

async function tabella() {
  const t = S.dati.tab;
  const p = new URLSearchParams({ schema: t.schema, nome: t.nome, pagina: t.pagina, discendente: t.disc });
  if (t.ordina) p.set("ordina", t.ordina); if (t.filtro) p.set("filtro", t.filtro);
  let d;
  try { d = await api(`/api/dati/tabella?${p}`); } catch (e) { $("#centro").innerHTML = `<p class="errore">${E(e.message)}</p>`; return; }
  const pagine = Math.max(1, Math.ceil(d.totale / d.per_pagina));
  $("#centro").innerHTML = `<div class="titolo"><h2>${E(t.nome)}</h2><small>${E(t.schema)} · sola lettura</small><span class="ver">${d.totale} righe</span></div>
    <div class="barra"><input class="campo" style="max-width:320px" id="filtro" placeholder="Filtra (testo in qualsiasi colonna)" value="${E(t.filtro)}">
      <span class="pagine"><button class="btn s p" id="prima" title="Prima pagina" ${t.pagina ? "" : "disabled"}>⏮</button><button class="btn s p" id="prec" title="Pagina prima" ${t.pagina ? "" : "disabled"}>◀</button>
      pagina <input class="campo num-pag" id="vai-pag" type="number" min="1" max="${pagine}" value="${t.pagina + 1}" title="Scrivi il numero e premi Invio"> di ${pagine}
      <button class="btn s p" id="succ" title="Pagina dopo" ${t.pagina + 1 < pagine ? "" : "disabled"}>▶</button><button class="btn s p" id="ultima" title="Ultima pagina" ${t.pagina + 1 < pagine ? "" : "disabled"}>⏭</button></span>
      <button class="btn s p" id="a-query">Query su questa tabella</button></div>
    ${griglia(d.colonne, d.righe, true)}`;
  $("#filtro").onchange = (ev) => { t.filtro = ev.target.value; t.pagina = 0; tabella(); };
  // v9.4.30 (Luca 25/12: «un navigatore migliore delle pagine, potendo inserire un numero, nelle tabelle che si
  // allungano»): prima e ultima, e il numero della pagina da scrivere (Invio o uscendo dal campo)
  const vaiA = (n) => { const k = Math.min(Math.max(1, Math.round(+n) || 1), pagine) - 1; if (k !== t.pagina) { t.pagina = k; tabella(); } };
  $("#prec").onclick = () => vaiA(t.pagina);
  $("#succ").onclick = () => vaiA(t.pagina + 2);
  $("#prima").onclick = () => vaiA(1);
  $("#ultima").onclick = () => vaiA(pagine);
  const vp = $("#vai-pag");
  vp.onkeydown = (ev) => { if (ev.key === "Enter") vaiA(vp.value); };
  vp.onchange = () => vaiA(vp.value);
  $("#a-query").onclick = () => queryLibera(`SELECT * FROM ${t.schema === "public" ? "" : t.schema + "."}${t.nome} LIMIT 100`);
  $("#centro").querySelectorAll("th").forEach((th) => th.onclick = () => {
    t.disc = t.ordina === th.dataset.c ? !t.disc : false; t.ordina = th.dataset.c; tabella(); });
}

function queryLibera(testo) {
  $("#centro").innerHTML = `<div class="titolo"><h2>Query</h2><small>sola lettura · 15 secondi al massimo · fino a 1000 righe</small></div>
    <div class="par"><textarea class="campo" id="sql" spellcheck="false" placeholder="SELECT …">${E(testo || S.dati.sql || "")}</textarea></div>
    <button class="btn" id="lancia">▶ Esegui</button> <span class="grigio" id="info-query">Ctrl+Invio per eseguire</span><div id="risultato"></div>`;
  const lancia = async () => {
    S.dati.sql = $("#sql").value;
    $("#info-query").textContent = "…";
    try {
      const d = await api("/api/dati/query", { method: "POST", body: { sql: S.dati.sql } });
      $("#info-query").textContent = `${d.righe.length}${d.troncata ? "+ (troncata)" : ""} righe · ${d.ms} ms`;
      $("#risultato").innerHTML = griglia(d.colonne, d.righe, false);
    } catch (e) { $("#info-query").textContent = ""; $("#risultato").innerHTML = `<p class="errore">${E(e.message)}</p>`; }
  };
  $("#lancia").onclick = lancia;
  $("#sql").onkeydown = (ev) => { if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); lancia(); } };
}

// ── avvio ────────────────────────────────────────────────────────────────────────────────────────────────────────
async function avvia() {
  try { await caricaStato(); } catch (e) { return; }
  $("#accesso").hidden = true; $("#app").hidden = false;
  await caricaStrumenti();
  vai(S.pagina);
  setInterval(() => caricaStato().catch(() => {}), 30000);
}
avvia();
// v9.3.0: installabile come app (serve HTTPS: tailscale serve)
if ("serviceWorker" in navigator && window.isSecureContext) navigator.serviceWorker.register("/sw.js").catch(() => {});

// v9.4.10 (Luca 23/12: «serve un tema scuro, è troppo chiara»): 🌙/☀️ nella barra; la scelta resta nel browser
(function () {
  const b = document.getElementById("tema"), h = document.documentElement;
  const segna = () => { b.textContent = h.classList.contains("scuro") ? "☀️" : "🌙"; };
  b.onclick = () => { const s = !h.classList.contains("scuro"); h.classList.toggle("scuro", s); try { localStorage.setItem("fb_dash_tema", s ? "scuro" : "chiaro"); } catch (e) { /* niente */ } segna(); };
  segna();
})();
