// Mini app «Quasi Fanta» · core.js — Il nucleo: stato, chiamate alla mini app, foto e loghi, contesto (cosa si può fare adesso), avvio e schede, esecuzione dei comandi e risposte del bot, i fogli.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// Mini app Quasi Fanta (v9.2.0, schermate dei mockup dalla v9.3.0): si apre dal bot su Telegram. Ogni chiamata porta
// initData (la firma di Telegram); i comandi li eseguono i bot a nome di chi è entrato e le risposte (testo, immagini,
// PDF, bottoni) tornano qui. I numeri delle schermate li calcolano i bot (azioni); quello che cambia qualcosa passa dagli
// stessi comandi e bottoni di Telegram (sequenza), come nella dashboard.
"use strict";
const tg = window.Telegram && window.Telegram.WebApp;
const $ = (s, el = document) => el.querySelector(s);
const E = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const virgola = (x, d = 1) => x === null || x === undefined ? "—" : Number(x).toFixed(d).replace(".", ",");
const ggmm = (iso) => { const [, m, g] = iso.slice(0, 10).split("-"); return `${g}/${m}`; };
const ora = (iso) => iso ? new Date(iso).toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";
const S = { io: null, bot: [], tab: "home", conv: [], bot_conv: null, team: null, squadre: [], img: "", ctx: null, ctx_t: 0 };
// v9.4.4 (Luca 23/12): la veste da cui agisci, in alto a destra. Cambia quello che la mini app ti mostra (le schede di
// Gestione e Dev, la squadra di partenza); i bot ti riconoscono sempre dal tuo id, coi permessi che hai
const VESTI = { gm: "GM", admin: "Admin", dev: "Dev" };
const veste = () => S.veste || S.io.ruolo;
const admin = () => ["admin", "dev"].includes(veste());
function vestiPossibili() {
  const v = [];
  if (S.io.squadra_id) v.push("gm");
  if (["admin", "dev"].includes(S.io.ruolo)) v.push("admin");
  if (S.io.ruolo === "dev") v.push("dev");
  return v;
}
// v9.4.4: il colore principale della mini app, tra alcuni (si ricorda su questo telefono)
const TEMI = { viola: ["#6D28D9", "#fff"], blu: ["#1D4ED8", "#fff"], verde: ["#047857", "#fff"], rosso: ["#B91C1C", "#fff"],
               arancio: ["#C2410C", "#fff"], grafite: ["#1F2937", "#fff"], telegram: [null, null] };
const ricorda = (k, v) => { try { v === undefined ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) { /* niente memoria */ } };
const ricordato = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
function tema(nome) {
  const [a, t] = TEMI[nome] || TEMI.viola, r = document.documentElement.style;
  if (a) { r.setProperty("--acc", a); r.setProperty("--acc-t", t); r.setProperty("--link", a); }
  else ["--acc", "--acc-t", "--link"].forEach((x) => r.removeProperty(x));
}
function intestazione() {
  const v = veste();
  $("#chi").innerHTML = `${E(S.io.nome_telegram)} · <b>${E(v === "gm" ? S.io.squadra || "GM" : VESTI[v] || "ospite")}</b> ▾`;
}
function sceltaVeste() {
  const vv = vestiPossibili(), t = ricordato("fb_tema") || "viola";
  apriFoglio("Tu e l'aspetto", `${vv.length > 1 ? `<div class="card"><h3>Agisci come</h3>${vv.map((v) => `<div class="riga" data-v="${v}"><span>${v === "gm" ? `👕 GM di ${E(S.io.squadra)}` : v === "admin" ? "🛠 Admin" : "⚙️ Dev"}</span><span>${veste() === v ? "✓" : ""}</span></div>`).join("")}
      <span class="g">Cambia quello che vedi qui; i bot ti riconoscono sempre coi tuoi permessi.</span></div>` : ""}
    <div class="card"><h3>Colore</h3><div class="temi">${Object.keys(TEMI).map((k) => `<a data-tema="${k}" class="${k === t ? "on" : ""}" style="--c:${TEMI[k][0] || "var(--tg-theme-button-color,#2AABEE)"}"><i></i>${k === "telegram" ? "come Telegram" : k}</a>`).join("")}</div></div>`);
  $("#foglio-corpo").querySelectorAll("[data-v]").forEach((x) => x.onclick = () => cambiaVeste(x.dataset.v));
  $("#foglio-corpo").querySelectorAll("[data-tema]").forEach((x) => x.onclick = () => { ricorda("fb_tema", x.dataset.tema); tema(x.dataset.tema); sceltaVeste(); });
}
// v9.4.5 (Luca 23/12): cambiare veste ricarica la mini app da zero, così non resta niente aperto della veste di prima
// (correzioni da admin, form a metà, dati già presi). La sessione passa al ricaricamento in sessionStorage (solo questa
// finestra, sparisce chiudendola; mai nell'indirizzo), così si rientra anche dopo le 2 ore della firma di Telegram.
function cambiaVeste(v) {
  if (v === veste()) return chiudiFoglio();
  ricorda("fb_veste", v);
  try { if (S.sessione) sessionStorage.setItem("fb_sessione", S.sessione); } catch (e) { /* senza: rientra con la firma */ }
  caricando(); location.reload();
}
function schede() {
  intestazione();
  const v = veste();
  // v9.4.5 (Luca 23/12): Giochi in basso; «Altro» è il pannello che si apre da sinistra (☰ in alto)
  // v9.4.9 (Luca 23/12): «Lega» al posto di «Giocatori» (la ricerca è la 🔎 in alto)
  const lista = S.io.ruolo === "ospite" ? [["home", "🏠", "Home"], ["lega", "🏆", "Lega"], ["giochi", "🎲", "Giochi"]]
    : [["home", "🏠", "Home"], ["squadra", "👕", "Squadra"], ["giornata", "🏀", "Giornata"], ["lega", "🏆", "Lega"], ["mercato", "🔁", "Mercato"],
       ["giochi", "🎲", "Giochi"], ...(admin() ? [["gestione", v === "dev" ? "⚙️" : "🛠", v === "dev" ? "Dev" : "Gestione"]] : [])];
  $("#tab").innerHTML = lista.map(([k, i, n]) => `<a data-t="${k}"><span>${i}</span>${n}</a>`).join("");
  document.querySelectorAll(".tab a").forEach((a) => a.onclick = () => vai(a.dataset.t));   // v9.4.22: la squadra resta (lo switch)
  if (v === "gm" && S.io.squadra_id) S.team = S.io.squadra_id;
  S.ctx = null; G.vista = "home"; Q.forza = false;      // v9.4.5: cambiando veste la correzione da admin si chiude
  vai(lista.some(([k]) => k === S.tab) ? S.tab : "home");
}
const puo = (bot, nome) => S.azioni && S.azioni.has(`${bot}:${nome}`);

// v9.4.0: foto dei giocatori e loghi (gettone di /api/io nell'indirizzo); senza immagine, le iniziali
const iniziali = (n) => String(n || "?").split(/\s+/).filter(Boolean).map((x) => x[0]).slice(0, 2).join("").toUpperCase();
// v9.4.17: niente onerror="…" nel markup (la CSP blocca i gestori inline): un'immagine che non arriva si toglie
// qui, per tutte, e resta l'iniziale sotto
// v9.4.29 (Luca 25/12: «da pc, Linux almeno, non mi carica loghi e foto ma i placeholder»): Telegram Desktop non tiene
// il cookie delle immagini (fb_img), così /img risponde 401. Alla prima immagine che non arriva si riprova col gettone
// nell'indirizzo (?t=, come prima della v9.4.4) e da lì in poi si usa sempre quello; se non arriva neanche così, via
document.addEventListener("error", (ev) => {
  const t = ev.target;
  if (!t || t.tagName !== "IMG" || !t.hasAttribute("data-via")) return;
  if (S.img && !t.src.includes("?t=")) { S.imgT = true; t.src = t.src + "?t=" + encodeURIComponent(S.img); return; }
  t.remove();
}, true);
const conGettone = (url) => url && S.imgT && S.img ? `${url}?t=${encodeURIComponent(S.img)}` : url;
const avatar = (url, nome, cls = "av") => `<span class="${cls}">${url ? `<img src="${conGettone(url)}" alt="" loading="lazy" data-via>` : ""}<i>${E(iniziali(nome))}</i></span>`;
// v9.4.4: indirizzi fissi (il gettone va in un cookie, /api/io e /api/rinnova): il telefono le tiene in cache una settimana
const fotoUrl = (espn) => espn && /^\d+$/.test(String(espn)) ? `/img/giocatore/${espn}` : "";
const logoUrl = (team) => team ? `/img/squadra/${encodeURIComponent(team)}` : "";
const foto = (g, cls) => avatar(fotoUrl(g.espn_id), g.nome, cls);
const logo = (team, nome, cls = "logo") => avatar(logoUrl(team), nome || nomeTeam(team), cls);

// v9.4.0: cosa si può fare adesso (dai bot: fase e comandi chiusi; panchina e quintetto aperti), tenuto un minuto
async function contesto(forza) {
  if (!forza && S.ctx && Date.now() - S.ctx_t < 60000) return S.ctx;
  const t = S.io.squadra_id || S.team;
  const [lega, giornata] = await Promise.all([
    puo("main", "contesto.lega") ? az("main", "contesto.lega", { team_id: t }).catch(() => null) : null,
    puo("ipa", "contesto.giornata") ? az("ipa", "contesto.giornata", { team_id: t }).catch(() => null) : null]);
  S.ctx = { lega, giornata }; S.ctx_t = Date.now();
  return S.ctx;
}
// un comando chiuso in questa fase: il motivo, se no null
const FASI = { "offseason-fa": "free agency", "offseason-ruoli": "ruoli", "offseason-rinnovi": "rinnovi", "offseason-draft": "draft",
               "regular-season-fa": "regular season", "regular-season": "regular season", playoff: "playoff" };
function chiuso(cmd) {
  const l = S.ctx && S.ctx.lega; if (!l || !l.chiusi[cmd]) return null;
  return `Non in questa fase (${l.fase_nome}): si apre in ${[...new Set(l.chiusi[cmd].map((f) => FASI[f] || f))].join(", ")}`;
}
const quando = (iso) => { if (!iso) return ""; const d = new Date(iso), ms = d - Date.now(), h = Math.floor(ms / 3600000), m = Math.floor(ms % 3600000 / 60000);
  return ms > 0 && ms < 86400000 ? (h ? `${h} h ${m}'` : `${m}'`) : ora(iso); };

async function api(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Init-Data": tg ? tg.initData : "",
                                                           ...(S.sessione ? { "X-Sessione": S.sessione } : {}) },
                                body: JSON.stringify(body || {}) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 || r.status === 403) {
    if (path === "/api/io" || r.status === 401) fuori(d.detail || "Apri la mini app dal bot su Telegram.");
    throw new Error(d.detail || "non disponibile");
  }
  if (!r.ok) throw new Error(d.detail || d.errore || r.statusText);
  return d;
}
const az = async (bot, nome, dati = {}) => (await api("/api/azione", { bot, nome, dati })).dati;
function fuori(t) { $("#app").hidden = true; $("#fuori").hidden = false; $("#fuori-testo").textContent = t; }
const caricando = () => { $("#corpo").innerHTML = `<p class="g">Chiedo al bot…</p>`; };
const errore = (e) => { $("#corpo").innerHTML = `<div class="card">❌ ${E(e.message || e)}</div>`; };

// ── avvio e schede ───────────────────────────────────────────────────────────────────────────────────────────────
async function avvia() {
  if (!tg || !tg.initData) return fuori("Apri Quasi Fanta dal bot su Telegram: da un browser non si entra.");
  tg.ready(); tg.expand();
  try { S.sessione = sessionStorage.getItem("fb_sessione") || ""; sessionStorage.removeItem("fb_sessione"); } catch (e) { S.sessione = ""; }
  try { const d = await api("/api/io"); S.io = d.io; S.bot = d.bot; S.azioni = new Set(d.azioni); S.img = d.img || ""; S.sessione = d.sessione || ""; } catch (e) { return; }
  // v9.4.4: la sessione (2 ore) si rinnova da sola ogni mezz'ora finché la mini app è aperta
  setInterval(async () => { try { const n = await api("/api/rinnova"); S.sessione = n.sessione; S.img = n.img; } catch (e) { /* fuori: lo dice api() */ } }, 30 * 60 * 1000);
  $("#fuori").hidden = true; $("#app").hidden = false;
  const vr = ricordato("fb_veste"); if (vr && vestiPossibili().includes(vr)) S.veste = vr;
  tema(ricordato("fb_tema") || "viola");
  $("#chi").onclick = sceltaVeste; $("#chi").style.cursor = "pointer";
  $("#menu").onclick = () => apriCassetto(); $("#cerca-top").onclick = () => vai("giocatori"); $("#aiuto-top").onclick = () => apriAiuto(S.tab); $("#cassetto-chiudi").onclick = chiudiCassetto;
  $("#cassetto").onclick = (ev) => { if (ev.target.id === "cassetto") chiudiCassetto(); };
  $("#foglio-chiudi").onclick = chiudiFoglio;
  if (tg.BackButton) tg.BackButton.onClick(indietro);           // v9.4.10: lente, foglio, pannello, poi la schermata prima
  $("#indietro").onclick = indietro; window.lenteChiusa = aggiornaIndietro;
  if (S.io.ruolo !== "ospite") S.squadre = await az("main", "lega.squadre").catch(() => []);
  S.team = S.io.squadra_id || (S.squadre[0] || {}).id;
  S.tab = "home"; schede();
}

// ── Indietro (v9.4.10, Luca 23/12: «pochi indietro, e l'indietro del telefono non sempre fa quello che dovrebbe») ──
// Ogni passo tra schermate (scheda in basso, schede di Lega e Gestione, squadra aperta) finisce in S.storia; il tasto
// Indietro di Telegram (anche quello del telefono) e la ‹ in alto chiudono prima lente, foglio e pannello, poi tornano
// alla schermata di prima. Il tasto di Telegram si vede solo quando c'è dove tornare: se no il telefono chiude la mini app.
S.storia = [];
const fotografia = () => ({ tab: S.tab, team: S.team, lega: typeof LG !== "undefined" ? LG.vista : null, gest: typeof G !== "undefined" ? G.vista : null });
function passo() {
  const f = fotografia(), u = S.storia[S.storia.length - 1];
  if (!u || JSON.stringify(u) !== JSON.stringify(f)) S.storia.push(f);
  if (S.storia.length > 30) S.storia.shift();
  aggiornaIndietro();
}
function aggiornaIndietro() {
  const sopra = (window.lenteAperta && lenteAperta()) || !$("#foglio").hidden || !$("#cassetto").hidden;
  const c = sopra || S.storia.length > 0;
  try { if (tg && tg.BackButton) c ? tg.BackButton.show() : tg.BackButton.hide(); } catch (e) { /* fuori da Telegram */ }
  const b = $("#indietro"); if (b) b.hidden = !S.storia.length;
}
function indietro() {
  if (window.lenteAperta && lenteAperta()) return chiudiLente();
  if (!$("#foglio").hidden) return chiudiFoglio();
  if (!$("#cassetto").hidden) return chiudiCassetto();
  const f = S.storia.pop();
  if (!f) return aggiornaIndietro();
  S.team = f.team; if (f.lega && typeof LG !== "undefined") LG.vista = f.lega; if (f.gest && typeof G !== "undefined") G.vista = f.gest;
  vai(f.tab, true);
}
// v9.4.20 (Luca 24/12): guardando la squadra di un altro, un tocco su Home, Squadra o Giornata (in basso o dalla Home)
// riporta alla propria. Il tasto indietro riporta invece dov'eri (la storia tiene anche la squadra)
// v9.4.22 (Luca 24/12: «la scelta della squadra dovrebbe restare in alto su tutto il bot… un bello switch»; «la
// prima»): la squadra che guardi si sceglie in un posto solo, la barra sotto l'intestazione, e resta finché non tocchi
// «↩ la mia» (prima toccare Home, Squadra o Giornata in basso riportava alla tua). Si vede nelle schermate che cambiano
// per squadra; con un'altra squadra la barra è colorata. Quello che un GM non può vedere delle altre lo toglie ogni
// schermata (e il server lo rifiuta comunque: «propria» nelle AZIONI di app.py)
const PER_SQUADRA = new Set(["home", "squadra", "giornata"]);
const conSwitch = (t) => S.io && S.io.ruolo !== "ospite" && (PER_SQUADRA.has(t) || (t === "lega" && typeof LG !== "undefined" && LG.vista === "calendario"));
function disegnaSwitch() {
  const box = $("#switch-sq"); if (!box) return;
  if (!conSwitch(S.tab) || !S.squadre || !S.squadre.length) { box.hidden = true; box.innerHTML = ""; return; }
  const mia = S.io.squadra_id, t = S.team || mia, altra = !!mia && t !== mia;
  box.hidden = false; box.className = altra ? "altra" : "";
  box.innerHTML = `<span aria-hidden="true">👁</span><select id="sw-sel" aria-label="La squadra che guardi">${S.squadre.map((x) =>
      `<option value="${x.id}" ${x.id === t ? "selected" : ""}>${E(x.nome)}${x.id === mia ? " (la tua)" : ""}</option>`).join("")}</select>
    ${altra ? '<a id="sw-mia">↩ la mia</a>' : ""}`;
  $("#sw-sel").onchange = (ev) => cambiaSquadra(ev.target.value);
  const m = $("#sw-mia"); if (m) m.onclick = () => cambiaSquadra(mia);
}
function cambiaSquadra(id) {
  if (!id || id === S.team) return;
  passo(); S.team = id; vai(S.tab, true);
}
function vaiAllaMia(t) {
  const mia = S.io && S.io.squadra_id;
  if (!mia || S.team === mia) return vai(t);
  passo(); S.team = mia; vai(t, true);           // prima la fotografia con la squadra dell'altro, per l'indietro
}
function vai(t, senzaStoria) {
  if (!senzaStoria && S.tab && t !== S.tab) passo();
  // v9.4.23: entrando in Giornata da un'altra scheda la correzione da admin è chiusa (resta solo se si arriva da Gestione)
  if (t === "giornata" && S.tab !== "giornata" && typeof Q !== "undefined" && !Q.daGestione) Q.forza = false;
  S.tab = t; aggiornaIndietro(); disegnaSwitch();
  // v9.4.17: aste (aste.js) e simulatore (simula.js) sono schermate sotto Mercato e Home
  const sotto = { aste: "mercato", simula: "home" }[t] || t;
  document.querySelectorAll(".tab a").forEach((a) => a.classList.toggle("on", a.dataset.t === sotto));
  window.scrollTo(0, 0);
  ({ home: schermataHome, squadra: schermataSquadra, giornata: schermataGiornata, giocatori: schermataGiocatori, lega: () => schermataLega(), mercato: schermataMercato,
     gestione: schermataGestione, giochi: () => schermataGiochi(), altro: apriCassetto, aste: schermataAste, simula: schermataSimula })[t]();
}
const nomeTeam = (id) => (S.squadre.find((t) => t.id === id) || {}).nome || id;
// v9.4.22: la scelta della squadra è lo switch in alto (disegnaSwitch); le schermate non hanno più la loro tendina
function sceltaSquadra() { return ""; }
const chip = (n, bot, cmd) => `<a data-bot="${bot}" data-c="${E(cmd)}">${n}</a>`;
// v9.4.17: un chip che parte subito anche senza argomenti (le scorciatoie «la tua partita», «il tuo calendario»)
const chipDiretto = (n, bot, cmd) => `<a data-bot="${bot}" data-c="${E(cmd)}" data-diretto="1">${n}</a>`;
// v9.4.17: un comando che accetta argomenti (parametri.js) e arriva senza apre prima la scelta (squadra, giornata…)
function lanciaOChiedi(bot, cmd, titolo) {
  if (typeof parametriDi === "function" && parametriDi(bot, cmd)) return chiediParametri(bot, cmd, titolo, descrizioneComando(bot, cmd));
  return lancia(bot, cmd, titolo);
}
function collegaChip(el) {
  el.querySelectorAll("[data-c]").forEach((x) => x.onclick = () => (x.dataset.diretto ? lancia : lanciaOChiedi)(x.dataset.bot || "main", x.dataset.c, x.textContent));
}


// ── esecuzione e risposte ────────────────────────────────────────────────────────────────────────────────────────
function apriRisposta(titolo, bot) { S.conv = []; S.bot_conv = bot; apriFoglio(titolo, `<p class="stato" id="stato">⏳ in coda…</p><div id="uscite"></div>`); }
async function lancia(bot, testo, titolo) { apriRisposta(titolo || testo.split(/\s+/)[0], bot); await invia({ tipo: "comando", testo }); }

// una sequenza di passi come li farebbe una persona su Telegram (comando, bottoni, testo); un bottone si preme sul
// messaggio che lo ha (o sull'ultimo); si ferma al primo errore
async function sequenza(bot, passi) {
  S.bot_conv = bot;
  for (const p of passi) {
    let r;
    if (p.tipo === "bottone") {
      const m = [...S.conv].reverse().find((x) => (x.tastiera || []).flat().some((b) => b.data === p.data)) || [...S.conv].reverse().find((x) => x.id);
      r = await invia({ tipo: "bottone", data: p.data, messaggio: m ? { id: m.id, testo: m.testo || "", tastiera: m.tastiera } : null });
    } else r = await invia(p);
    if (!r || r.stato !== "fatta") return r;
  }
  return { stato: "fatta" };
}

async function invia(richiesta) {
  const st = $("#stato"); if (st) st.textContent = "⏳ in coda…";
  try {
    const { id } = await api("/api/esegui", { bot: S.bot_conv, ...richiesta });
    const inizio = Date.now();
    while (Date.now() - inizio < 240000) {
      const r = await api(`/api/richiesta/${id}`);
      const s = $("#stato");
      if (s) s.textContent = { attesa: "⏳ in coda…", in_corso: "⚙️ il bot sta lavorando…", fatta: "", errore: "", scaduta: "⌛ il bot non ha risposto" }[r.stato];
      if (["fatta", "errore", "scaduta"].includes(r.stato)) {
        applica(r.uscite || [], id); if (r.errore) S.conv.push({ tipo: "erroremsg", testo: "Errore: " + r.errore });
        disegna(); if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred(r.stato === "fatta" ? "success" : "error");
        return r;
      }
      await new Promise((ok) => setTimeout(ok, 600));
    }
  } catch (e) { S.conv.push({ tipo: "erroremsg", testo: e.message }); disegna(); }
  return null;
}

function applica(uscite, rid) {
  uscite.forEach((u, i) => {
    const dove = rid ? { _rid: rid, _i: i } : {};          // v9.4.1: per mandarla nella chat di Telegram
    if (u.tipo === "modifica") {
      const m = S.conv.find((x) => x.id === u.id);
      if (m) { if ("testo" in u) { m.testo = u.testo; m.html = u.html; } if (u.dati) { m.dati = u.dati; m.mime = u.mime; Object.assign(m, dove); } m.tastiera = u.tastiera; }
      else S.conv.push({ ...u, ...dove, tipo: u.dati ? "foto" : "messaggio" });
    } else if (u.tipo === "cancella") S.conv = S.conv.filter((x) => x.id !== u.id);
    else if (u.tipo !== "altro") S.conv.push({ ...u, ...dove });
  });
}
// v9.4.1 (Luca 23/12: «poterla inoltrare su Telegram nella propria chat, tipo una /player»): il bot che l'ha fatta la
// manda nella tua chat con lui; da lì la inoltri dove vuoi
async function suTelegram(m, bottone) {
  bottone.disabled = true; bottone.textContent = "⏳ La mando…";
  try {
    const { id } = await api("/api/inoltra", { rid: m._rid, indice: m._i });
    for (let k = 0; k < 60; k++) {
      const r = await api(`/api/richiesta/${id}`);
      if (["fatta", "errore", "scaduta"].includes(r.stato)) {
        bottone.textContent = r.stato === "fatta" ? "✅ Nella tua chat col bot" : "❌ " + (r.errore || r.stato);
        if (tg && tg.HapticFeedback) tg.HapticFeedback.notificationOccurred(r.stato === "fatta" ? "success" : "error");
        if (r.stato !== "fatta") bottone.disabled = false;
        return;
      }
      await new Promise((ok) => setTimeout(ok, 600));
    }
    bottone.textContent = "⌛ il bot non ha risposto"; bottone.disabled = false;
  } catch (e) { bottone.textContent = "❌ " + e.message; bottone.disabled = false; }
}

function telegramHtml(testo) {
  const doc = new DOMParser().parseFromString(`<div>${testo}</div>`, "text/html");
  const ok = new Set(["B", "STRONG", "I", "EM", "U", "INS", "S", "STRIKE", "DEL", "A", "CODE", "PRE", "BLOCKQUOTE", "SPAN", "TG-SPOILER", "BR"]);
  const pulisci = (n) => { for (const c of [...n.childNodes]) if (c.nodeType === 1) {
    if (!ok.has(c.tagName)) { c.replaceWith(...c.childNodes); continue; }
    for (const a of [...c.attributes]) if (!(c.tagName === "A" && a.name === "href" && /^https?:|^tg:/.test(a.value))) c.removeAttribute(a.name);
    pulisci(c); } };
  pulisci(doc.body.firstChild);
  return doc.body.firstChild.innerHTML;
}

function disegna() {
  const box = $("#uscite"); if (!box) return;
  box.innerHTML = S.conv.map((m, i) => {
    let corpo = "";
    if (m.tipo === "foto" && m.dati) corpo = `<img src="data:${m.mime || "image/png"};base64,${m.dati}" alt="">`;
    else if (m.rimosso) corpo = `<span class="g">(file tolto dalla pulizia: rilancia il comando)</span><br>`;
    else if (m.tipo === "documento" && m.dati) corpo = `<a class="file" download="${E(m.nome || "file")}" href="data:${m.mime};base64,${m.dati}">📄 ${E(m.nome || "file")}</a><br>`;
    const testo = m.testo ? (m.html ? telegramHtml(m.testo) : E(m.testo)) : "";
    const tast = m.tastiera ? `<div class="tast">${m.tastiera.map((r) => `<div>${r.map((b) => b.url
      ? `<a href="${E(b.url)}" target="_blank" rel="noopener">${E(b.testo)} ↗</a>` : `<button data-i="${i}" data-d="${E(b.data || "")}">${E(b.testo)}</button>`).join("")}</div>`).join("")}</div>` : "";
    const inoltra = (m.tipo === "foto" || m.tipo === "documento") && m.dati && m._rid ? `<button class="tg-in" data-in="${i}">📲 Manda nella mia chat di Telegram</button>` : "";
    return `<div class="msg ${m.tipo === "avviso" ? "avviso" : m.tipo === "erroremsg" ? "erroremsg" : ""}">${m.tipo === "avviso" ? "🔔 " : ""}${corpo}${testo}${tast}${inoltra}</div>`;
  }).join("") + (S.conv.length ? `<input class="campo" id="risposta" placeholder="Rispondi al bot (quando lo chiede)">
    <div class="due"><button class="btn s" id="manda">Invia</button><button class="btn s" id="chiudi-r">Chiudi</button></div>` : "");
  box.querySelectorAll(".tast button").forEach((b) => b.onclick = () => {
    const m = S.conv[+b.dataset.i];
    invia({ tipo: "bottone", data: b.dataset.d, messaggio: { id: m.id, testo: m.testo || "", tastiera: m.tastiera } });
  });
  box.querySelectorAll("[data-in]").forEach((b) => b.onclick = () => suTelegram(S.conv[+b.dataset.in], b));
  const cr = $("#chiudi-r"); if (cr) cr.onclick = chiudiFoglio;     // v9.4.2 (Luca 23/12): Chiudi accanto a Invia
  const manda = $("#manda");
  if (manda) manda.onclick = () => { const v = $("#risposta").value.trim(); if (v) invia({ tipo: "testo", testo: v }); };
}

// il pannello da sinistra (v9.4.5): scorciatoie, tutti i comandi e la cronologia
function apriCassetto() { $("#cassetto").hidden = false; schermataAltro(); aggiornaIndietro(); }
function chiudiCassetto() { $("#cassetto").hidden = true; aggiornaIndietro(); }

function apriFoglio(titolo, html) {
  $("#foglio-titolo").textContent = titolo; $("#foglio-corpo").innerHTML = html; $("#foglio").hidden = false;
  aggiornaIndietro();
}
function chiudiFoglio() { $("#foglio").hidden = true; aggiornaIndietro(); }
