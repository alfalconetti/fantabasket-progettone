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
const admin = () => ["admin", "dev"].includes(S.io.ruolo);
const puo = (bot, nome) => S.azioni && S.azioni.has(`${bot}:${nome}`);

// v9.4.0: foto dei giocatori e loghi (gettone di /api/io nell'indirizzo); senza immagine, le iniziali
const iniziali = (n) => String(n || "?").split(/\s+/).filter(Boolean).map((x) => x[0]).slice(0, 2).join("").toUpperCase();
const avatar = (url, nome, cls = "av") => `<span class="${cls}">${url ? `<img src="${url}" alt="" loading="lazy" onerror="this.remove()">` : ""}<i>${E(iniziali(nome))}</i></span>`;
const fotoUrl = (espn) => espn && /^\d+$/.test(String(espn)) ? `/img/giocatore/${espn}?t=${S.img}` : "";
const logoUrl = (team) => team ? `/img/squadra/${encodeURIComponent(team)}?t=${S.img}` : "";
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
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Init-Data": tg ? tg.initData : "" },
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
  try { const d = await api("/api/io"); S.io = d.io; S.bot = d.bot; S.azioni = new Set(d.azioni); S.img = d.img || ""; } catch (e) { return; }
  $("#fuori").hidden = true; $("#app").hidden = false;
  $("#chi").textContent = `${S.io.nome_telegram} · ${{ gm: S.io.squadra || "GM", admin: "admin", dev: "Dev", ospite: "ospite" }[S.io.ruolo]}`;
  const schede = S.io.ruolo === "ospite" ? [["home", "🏠", "Home"], ["altro", "☰", "Comandi"]]
    : [["home", "🏠", "Home"], ["squadra", "👕", "Squadra"], ["giornata", "🏀", "Giornata"], ["giocatori", "🔎", "Giocatori"], ["mercato", "🔁", "Mercato"],
       ...(admin() ? [["gestione", S.io.ruolo === "dev" ? "⚙️" : "🛠", S.io.ruolo === "dev" ? "Dev" : "Gestione"]] : []), ["altro", "☰", "Altro"]];
  $("#tab").innerHTML = schede.map(([k, i, n]) => `<a data-t="${k}"><span>${i}</span>${n}</a>`).join("");
  document.querySelectorAll(".tab a").forEach((a) => a.onclick = () => vai(a.dataset.t));
  $("#foglio-chiudi").onclick = chiudiFoglio;
  if (tg.BackButton) tg.BackButton.onClick(chiudiFoglio);
  if (S.io.ruolo !== "ospite") S.squadre = await az("main", "lega.squadre").catch(() => []);
  S.team = S.io.squadra_id || (S.squadre[0] || {}).id;
  vai("home");
}

function vai(t) {
  S.tab = t;
  document.querySelectorAll(".tab a").forEach((a) => a.classList.toggle("on", a.dataset.t === t));
  window.scrollTo(0, 0);
  ({ home: schermataHome, squadra: schermataSquadra, giornata: schermataGiornata, giocatori: schermataGiocatori, mercato: schermataMercato,
     gestione: schermataGestione, altro: schermataAltro })[t]();
}
const nomeTeam = (id) => (S.squadre.find((t) => t.id === id) || {}).nome || id;
function sceltaSquadra(id, cambia) {
  if (S.io.ruolo === "gm" && S.io.squadra_id) return "";
  setTimeout(() => { const s = $(`#${id}`); if (s) s.onchange = () => cambia(s.value); });
  return `<select class="campo" id="${id}">${S.squadre.map((t) => `<option value="${t.id}" ${t.id === S.team ? "selected" : ""}>${E(t.nome)}</option>`).join("")}</select>`;
}
const chip = (n, bot, cmd) => `<a data-bot="${bot}" data-c="${E(cmd)}">${n}</a>`;
function collegaChip(el) { el.querySelectorAll("[data-c]").forEach((x) => x.onclick = () => lancia(x.dataset.bot || "main", x.dataset.c, x.textContent)); }

// ── Home: ti guida (v9.4.0, Luca 23/12: «l'app deve guidarti a cosa fare, a partita in corso deve metterti in
//    evidenza il tuo live e il live generico»). Prima della scadenza le cose da fare; a giornata in corso il live ──────
async function schermataHome() {
  const c = $("#corpo");
  if (S.io.ruolo === "ospite") {
    c.innerHTML = `<div class="card"><h3>Ciao ${E(S.io.nome_telegram)}</h3><span class="g">Da ospite: i giochi e le viste della lega.</span></div>
      <div id="live"></div>
      <div class="griglia">${[["🎲 Giochi", "giochi", "/giochi"], ["🎟 Fantaschedine", "giochi", "/fantaschedine"], ["🎰 Toto", "giochi", "/totofantabasket"],
        ["🏆 Classifica giochi", "giochi", "/classifica_giochi"], ["📅 Giornata", "louca", "/giornata"], ["📊 Classifica", "louca", "/classifica"]]
        .map(([n, b, cmd]) => `<a data-bot="${b}" data-c="${cmd}">${n}</a>`).join("")}</div>`;
    collegaChip(c); return liveHome(null);
  }
  caricando();
  const [ctx, live] = await Promise.all([contesto(true), puo("louca", "live.giornata") ? az("louca", "live.giornata").catch(() => null) : null]);
  const g = ctx.giornata, l = ctx.lega, mio = S.io.squadra_id, arg = mio ? "" : ` ${nomeTeam(S.team)}`;
  const inCorso = live && live.in_corso;
  let h = `<div class="g" style="margin:0 2px 6px">${l ? E(l.fase_nome) : ""}${g && g.in_corso ? ` · giornata ${g.in_corso.numero} in corso` : g && g.prossima ? ` · prossima: giornata ${g.prossima.numero}` : ""}</div>`;
  if (inCorso) h += `<div id="live"></div>`;
  // le cose da fare
  const fare = [];
  if (g && mio) {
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
  if (l && l.trade_da_votare.length) fare.push(...l.trade_da_votare.map((t) => `<div class="cd urg"><div class="cdt"><b>🔁 Trade #${t.id}</b><span class="st b">aspetta te</span></div>
      <span class="g">${E(t.nomi.join(" · "))}</span><button class="btn" data-c="/my_trades" data-bot="main">Rivedi e vota</button></div>`));
  if (l && l.bozze) fare.push(`<div class="cd"><div class="cdt"><b>📝 Bozze di trade</b><span class="st b">${l.bozze}</span></div><button class="btn s" data-c="/bozze_trade" data-bot="main">Le tue bozze</button></div>`);
  if (fare.length) h += `<div class="sez">${inCorso ? "Intanto" : "Da fare adesso"}</div>${fare.join("")}`;
  if (admin()) h += `<div id="home-admin"></div>`;
  if (!inCorso && mio) h += `<div class="cd"><div class="cdt"><b>⚔️ La tua partita</b>${g && g.prossima ? `<span class="g">giornata ${g.prossima.numero}</span>` : ""}</div>
      <div class="chips">${chip("Partita attesa", "louca", "/xpartita")}${chip("Calendario", "louca", "/calendario")}${chip("Ultima partita", "louca", "/partita")}</div></div>`;
  h += `<div class="sez">La lega</div><div class="griglia">
      ${[["⚔️ La partita", "louca", `/partita${arg}`, "punteggi e dettaglio"], ["🔮 Partita attesa", "louca", `/xpartita${arg}`, "xFP e probabilità"],
         ["🔴 Live", "louca", "/live", "la giornata in corso"], ["📊 Classifica", "louca", "/classifica", ""],
         ["📅 Calendario", "louca", `/calendario${arg}`, "le tue giornate"], ["🌙 La notte", "louca", "/notte", "le prestazioni"],
         ["🎲 Giochi", "giochi", "/giochi", "QF Games"]]
        .map(([n, b, cmd, d]) => `<a data-bot="${b}" data-c="${E(cmd)}">${n}<small>${d}</small></a>`).join("")}
      ${[["playoff", "🏆 Playoff", "tabellone e scenari"], ["draft", "🎯 Draft", l && l.fase === "offseason-draft" ? "in corso: scegli da qui" : "tabellone e lottery"],
         ["pick", "🗂 Pick", "di tutta la lega"], ["cup", "🥇 Quasi Cup", "qualificazione e tabellone"]].map(([v, n, d]) => `<a data-st="${v}">${n}<small>${d}</small></a>`).join("")}</div>`;
  c.innerHTML = h;
  collegaChip(c);
  c.querySelectorAll("[data-vai]").forEach((x) => x.onclick = () => vai(x.dataset.vai));
  c.querySelectorAll("[data-st]").forEach((x) => x.onclick = () => schermataStagione(x.dataset.st));
  if (inCorso) liveHome(live);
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
  box.querySelectorAll("[data-vai]").forEach((x) => x.onclick = () => vai(x.dataset.vai));
  box.querySelectorAll("[data-calcolo]").forEach((x) => x.onclick = () => { G.vista = "calcolo"; vai("gestione"); });
}

// il live: la tua partita in grande, poi tutte, poi la notte NBA
async function liveHome(live) {
  const box = $("#live"); if (!box) return;
  if (!live) { try { live = await az("louca", "live.giornata"); } catch (e) { return; } }
  if (!live || !live.in_corso) { box.innerHTML = ""; return; }
  const mio = S.io.squadra_id, la = live.partite.find((p) => mio && (p.casa.id === mio || p.tras.id === mio));
  const lato = (x) => `<div class="lt">${logo(x.id, x.nome)}<b>${E(x.nome)}</b><div class="pt">${E(x.punti)}</div>
    <span class="g">${x.finito ? "finito" : [x.campo && `${x.campo} in campo`, x.giocare && `${x.giocare} da giocare`, x.rigiocare && `${x.rigiocare} ancora`].filter(Boolean).join(" · ")}${x.media ? ` · ${x.media} a media` : ""}</span></div>`;
  let h = "";
  if (la) h += `<div class="cd live"><div class="cdt"><b>🔴 Il tuo live · G${live.numero}</b><span class="g">agg. ${E(live.ora)}</span></div>
      <div class="vs">${lato(la.casa)}<div class="vsm">${la.avanti ? `<span class="${la.avanti === nomeTeam(mio) ? "ok" : "ko"}">${la.avanti === nomeTeam(mio) ? "avanti" : "dietro"}</span>` : ""}</div>${lato(la.tras)}</div>
      ${la.nota ? `<div class="wa" style="font-size:12px;margin-top:4px">${E(la.nota)}</div>` : ""}
      <div class="chips" style="margin-top:8px">${chip("Live completo", "louca", "/live")}${chip("La mia partita", "louca", "/partita")}</div></div>`;
  h += `<div class="cd"><div class="cdt"><b>Live della giornata ${live.numero}</b><span class="g">${E(live.notte || "")}</span></div>
      ${righeLive(live.partite.filter((p) => p !== la))}
      ${chip("Tutte nell'immagine", "louca", "/live")}</div>`;
  if ((live.nba || []).length) h += `<div class="cd"><div class="cdt"><b>🏀 Stanotte in NBA</b><span class="g">${E(live.nba_notte || "")}</span></div>
      <div class="nba">${live.nba.map((b) => `<span class="${b.stato === "live" ? "on" : ""}"><b>${E(b.casa.sigla)}</b> ${E(b.pc)}${b.pc || b.pt ? "–" : " "}${E(b.pt)} <b>${E(b.tras.sigla)}</b><br><small>${E(b.testo)}</small></span>`).join("")}</div></div>`;
  box.innerHTML = h;
  collegaChip(box);
}
// v9.4.0 (Luca 23/12: «vedere comodamente le partite degli altri, con il live intero»): ogni partita si tocca e si
// apre la sua /partita, col dettaglio di tutti i giocatori, aggiornata
function righeLive(partite) {
  return partite.map((p) => `<div class="riga" data-c="/partita ${E(p.casa.nome)}" data-bot="louca"><span class="mini">${logo(p.casa.id, p.casa.nome, "logo s")}${E(p.casa.nome)}</span>
    <span class="n" style="text-align:center">${E(p.casa.punti)} – ${E(p.tras.punti)}<br><span class="g" style="font-weight:400">${p.casa.finito && p.tras.finito ? "finita" : `${(p.casa.campo || 0) + (p.tras.campo || 0)} in campo`}</span></span>
    <span class="mini dx">${E(p.tras.nome)}${logo(p.tras.id, p.tras.nome, "logo s")}</span></div>`).join("");
}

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
  c.innerHTML = `${sceltaSquadra("squadra", (v) => { S.team = v; schermataSquadra(); })}
    <div class="card"><div style="display:flex;gap:12px;align-items:center">${logo(S.team, a.nome, "logo l")}<div><b style="font-size:17px">${E(a.nome)}</b><br><span class="g">GM ${E(sq.gm_nome || "")}</span></div></div>
      ${r ? `<div class="barra"><i style="width:${Math.min(100, r.cap[st] / r.tetto * 100).toFixed(0)}%"></i></div>
      <span class="g">Cap ${st}-${String(+st + 1).slice(2)}: <b>${r.cap[st]}M</b> / ${r.tetto}M · liberi ${r.tetto - r.cap[st]}M · slot ${r.slot}/${r.slot_max} · G·A·C ${r.ruoli.G}·${r.ruoli.F}·${r.ruoli.C}</span>` : ""}
      <div class="chips" style="margin-top:10px">${[["Roster", `/roster ${S.team}`], ["Assets", `/assets ${S.team}`], ["Pick", "/pick"], ["Penalità", "/penalita"],
        ["Registro", "/registro"], ["Rinnovi", "/prospetto_rinnovi"], ["Variazioni", `/team_diff ${S.team}`]].map(([n, cmd]) => chip(n, "main", cmd)).join("")}
        ${S.io.squadra_id === S.team || admin() ? `<a id="my-team">⚙️ ${S.io.squadra_id === S.team ? "My Team" : "Nomi della squadra"}</a>` : ""}</div></div>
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
    if (cmd === "trade") { chiudiFoglio(); T.squadre = [...new Set([S.io.squadra_id || S.team, team])].filter(Boolean); T.asset = [{ tipo: "pick", pick_id: p.pick_id, da: team }]; T.dati = {}; return vai("mercato"); }
    lancia(b, cmd, n); });
}

// ── Stagione: playoff, draft, pick, Quasi Cup (v9.4.1, Luca 23/12: «pannello playoff e draft»). L'immagine del bot
//    direttamente nella pagina, sotto le cose da fare in quel momento ─────────────────────────────────────────────
const ST = { vista: "playoff" };
async function schermataStagione(vista) {
  if (vista) ST.vista = vista;
  const c = $("#corpo"), l = (await contesto().catch(() => null) || {}).lega || {}, draft = l.fase === "offseason-draft";
  const viste = [["playoff", "🏆 Playoff"], ["draft", "🎯 Draft"], ["pick", "🗂 Pick"], ["cup", "🥇 Cup"]];
  const anno = new Date().getMonth() >= 6 ? new Date().getFullYear() + 1 : new Date().getFullYear();
  const pezzi = {
    playoff: { cmd: ["louca", "/playoff"], chips: [["Scenari", "louca", "/scenari"], ["Conference", "louca", "/classifica_conference"], ["Classifica", "louca", "/classifica"],
               ...(admin() ? [["Calendario playoff", "louca", "/calendario_playoff"]] : [])], nota: "Prima dei playoff: il tabellone se la stagione finisse oggi." },
    draft: { cmd: ["main", "/draft"], chips: [["2° giro", "main", `/draft ${anno} 2`], ["Tutte le pick", "main", `/pick_lega ${anno}`], ["Le mie pick", "main", "/pick"],
             ...(admin() ? [["Lottery", "main", "/lottery_stato"], ["Controllo cap", "main", "/draft_controllo"]] : [])],
             nota: draft ? "Draft in corso: quando tocca a te, scegli da qui." : `Il tabellone del draft ${anno}.` },
    pick: { cmd: ["main", "/pick_lega"], chips: [["1° giro " + anno, "main", `/pick_lega ${anno} 1`], ["2° giro " + anno, "main", `/pick_lega ${anno} 2`], ["Le mie", "main", "/pick"]], nota: "" },
    cup: { cmd: ["main", "/quasi_cup"], chips: [["Giornata Q1", "louca", "/giornata Q1"], ["Giornata Q2", "louca", "/giornata Q2"]], nota: "" },
  }[ST.vista];
  c.innerHTML = `<a class="g" id="st-home" style="cursor:pointer;display:block;margin:0 2px 6px">← Home</a><div class="seg">${viste.map(([k, n]) => `<a data-v="${k}" class="${ST.vista === k ? "on" : ""}">${n}</a>`).join("")}</div>
    ${ST.vista === "draft" && draft && S.io.squadra_id ? `<div class="cd urg"><div class="cdt"><b>🎯 Il draft è in corso</b></div><span class="g">Quando tocca a te scegli il giocatore: lo manda il bot con /scelgo.</span>
      <button class="btn" id="scelgo">Scegli il tuo giocatore</button></div>` : ""}
    ${pezzi.nota ? `<p class="g" style="margin:0 2px 6px">${E(pezzi.nota)}</p>` : ""}
    <div class="chips" style="margin-bottom:8px">${pezzi.chips.map(([n, b, cmd]) => chip(n, b, cmd)).join("")}</div>
    <div id="st-img"><p class="g">Chiedo l'immagine al bot…</p></div>`;
  c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => schermataStagione(a.dataset.v));
  $("#st-home").onclick = () => vai("home");
  collegaChip(c);
  const sc = $("#scelgo"); if (sc) sc.onclick = () => scegliGiocatore("Chi scegli al draft?", (h) => lancia("main", `/scelgo ${h.nome}`, "Draft"));
  incorpora($("#st-img"), ...pezzi.cmd);
}

// un comando del bot direttamente nella pagina (immagini e testo), col bottone per mandarlo nella chat di Telegram
async function incorpora(box, bot, cmd) {
  const vista = ST.vista;
  try {
    const { id } = await api("/api/esegui", { bot, tipo: "comando", testo: cmd });
    for (let k = 0; k < 200; k++) {
      const r = await api(`/api/richiesta/${id}`);
      if (["fatta", "errore", "scaduta"].includes(r.stato)) {
        if (!box.isConnected || vista !== ST.vista) return;
        const salva = S.conv; S.conv = []; applica(r.uscite || [], id); const uscite = S.conv; S.conv = salva;
        box.innerHTML = uscite.map((m, i) => `<div class="msg">${m.tipo === "foto" && m.dati ? `<img src="data:${m.mime || "image/png"};base64,${m.dati}" alt="">` : ""}${m.testo ? (m.html ? telegramHtml(m.testo) : E(m.testo)) : ""}
          ${(m.tipo === "foto" || m.tipo === "documento") && m.dati ? `<button class="tg-in" data-in="${i}">📲 Manda nella mia chat di Telegram</button>` : ""}</div>`).join("")
          + (r.errore ? `<div class="msg erroremsg">${E(r.errore)}</div>` : "") || '<p class="g">Niente da mostrare.</p>';
        box.querySelectorAll("[data-in]").forEach((b) => b.onclick = () => suTelegram(uscite[+b.dataset.in], b));
        return;
      }
      await new Promise((ok) => setTimeout(ok, 600));
    }
  } catch (e) { box.innerHTML = `<div class="msg erroremsg">${E(e.message)}</div>`; }
}

// ── la scheda di un giocatore: tutti i suoi comandi (v9.4.0); quelli da admin stanno in Gestione ──────────────────
function schedaGiocatore(g) {
  const mio = S.io.squadra_id && S.io.squadra_id === g.team_id, fa = !g.team_id;
  const voce = (icona, n, bot, cmd, motivo) => ({ icona, n, bot, cmd, motivo });
  const stat = [voce("🪪", "Scheda", "main", `/player ${g.nome}`), voce("🌙", "Prestazione", "main", `/prestazione ${g.nome}`),
    voce("📈", "Rendimento", "main", `/rendimento ${g.nome}`), voce("📊", "In carriera", "main", `/rendimento_carriera ${g.nome}`),
    voce("🪑", "Per situazione", "louca", `/rendimento_situazione ${g.nome}`), voce("🗂", "Carriera", "main", `/carriera ${g.nome}`),
    voce("↔️", "Confronto", "main", "confronto"), voce("⚖️", "Confr. carriera", "main", "confronto_carriera")];
  const altro = [voce("🔁", "In una trade", "", "trade", g.team_id && !g.diritti && g.scambiabile !== false ? chiuso("build_trade") : "Solo i giocatori sotto contratto"),
    voce("🔎", "Sue trade", "main", `/trova_trade ${g.nome}`), voce("👁", "Segui", "main", `/watch ${g.nome}`), voce("🙈", "Non seguire", "main", `/unwatch ${g.nome}`)];
  if (mio && !g.diritti) altro.push(voce("✂️", "Taglia", "main", `/taglia ${g.id}`, chiuso("taglia")));
  if (mio && g.diritti) altro.push(voce("📜", "Attiva i diritti", "main", "/attiva_diritti", chiuso("attiva_diritti")));
  if (fa && S.io.squadra_id) altro.push(voce("📝", "10-day", "main", `/firma_10day ${g.nome}`, chiuso("firma_10day")));
  if (fa && S.io.squadra_id && !chiuso("scelgo")) altro.push(voce("🎯", "Scelgo al draft", "main", `/scelgo ${g.nome}`));
  const tutte = [...stat, ...altro];
  const bott = (v) => `<a class="az2 ${v.motivo ? "chiuso" : ""}" data-i="${tutte.indexOf(v)}">${v.icona} ${E(v.n)}${v.motivo ? `<small>${E(v.motivo)}</small>` : ""}</a>`;
  apriFoglio(g.nome, `<div class="card"><div style="display:flex;gap:12px;align-items:center">${foto(g, "av l")}<div><b style="font-size:16px">${E(g.nome)}</b>${statoTag(g.stato)}<br>
      <span class="g">${E(g.ruolo || (g.pos || []).join("/") || "")} · ${E(g.nba || "—")} · ${g.team_id ? E(nomeTeam(g.team_id)) : "free agent"}</span><br>
      <span class="g">${E(g.contratto || g.situazione || "")}${g.media ? ` · FM ${virgola(g.media)}` : ""}</span></div></div></div>
    <div class="sez">Statistiche</div><div class="griglia2">${stat.map(bott).join("")}</div>
    <div class="sez">Mercato e altro</div><div class="griglia2">${altro.map(bott).join("")}</div>
    <p class="g" style="margin:8px 4px">Ogni azione la fa il bot, con le sue regole e conferme.</p>`);
  $("#foglio-corpo").querySelectorAll(".az2").forEach((el) => el.onclick = () => {
    const v = tutte[+el.dataset.i];
    if (v.motivo) { if (tg && tg.showAlert) tg.showAlert(v.motivo); return; }
    if (v.cmd === "trade") { chiudiFoglio(); T.squadre = [...new Set([S.io.squadra_id || S.team, g.team_id])].filter(Boolean); T.asset = [{ tipo: "giocatore", giocatore_id: g.id, da: g.team_id }]; T.dati = {}; return vai("mercato"); }
    if (v.cmd.startsWith("confronto")) return scegliGiocatore(`${v.n}: ${g.nome} con…`, (h) => lancia("main", `/${v.cmd} ${g.nome} vs ${h.nome}`, v.n));
    lancia(v.bot, v.cmd, `${v.n} · ${g.nome}`);
  });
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

// ── Giocatori: la ricerca con tutti i filtri di /giocatori (v9.4.0) ─────────────────────────────────────────────────
const R = { ruoli: new Set(), sit: new Set(["fa"]), num: { media: "", minuti: "", min_g: "", costo: "", anni: "", top: "", ultime: "" },
            nba: "", squadra: "", nome: "", ordina: "media", sani: false, anno: "", libero: null, d: null };
const NBA = "ATL BOS BKN CHA CHI CLE DAL DEN DET GS HOU IND LAC LAL MEM MIA MIL MIN NO NY OKC ORL PHI PHX POR SAC SA TOR UTAH WSH".split(" ");
function filtriRicerca() {
  if (R.libero !== null) return R.libero;
  const f = [...R.ruoli, ...R.sit];
  const n = R.num;
  if (n.media) f.push(`media:${n.media}+`); if (n.minuti) f.push(`minuti:${n.minuti}+`); if (n.min_g) f.push(`min_g:${n.min_g}`);
  if (n.costo) f.push(`costo:<=${n.costo}`); if (n.anni) f.push(`anni:${n.anni}`); if (n.top) f.push(`top:${n.top}`); if (n.ultime) f.push(`ultime:${n.ultime}`);
  if (R.nba) f.push(`nba:${R.nba}`); if (R.squadra) f.push(/\s/.test(R.squadra) ? `squadra:"${R.squadra}"` : `squadra:${R.squadra}`); if (R.sani) f.push("infortunati:no");
  if (R.anno) f.push(`anno:${R.anno}`);
  if (R.nome.trim()) f.push(`nome:${R.nome.trim().replace(/\s+/g, ".*")}`);
  if (R.ordina && R.ordina !== "media") f.push(`ordina:${R.ordina}`);
  return f.join(" ");
}
async function schermataGiocatori() {
  const c = $("#corpo");
  const pill = (gruppo, v, testo) => `<a class="pill ${(gruppo === "ruoli" ? R.ruoli : R.sit).has(v) ? "on" : ""}" data-pg="${gruppo}" data-v="${v}">${testo}</a>`;
  const num = (k, testo, ph) => `<label class="nm">${testo}<input inputmode="numeric" data-n="${k}" value="${E(R.num[k])}" placeholder="${ph}"></label>`;
  const anno = new Date().getMonth() >= 8 ? new Date().getFullYear() : new Date().getFullYear() - 1;
  c.innerHTML = `<input class="cerca" id="r-nome" placeholder="🔍 Nome…" value="${E(R.nome)}">
    <div class="card"><div class="sez0">Ruolo</div>${["PG", "SG", "SF", "PF", "C"].map((r) => pill("ruoli", r, r)).join("")}
      <div class="sez0">Situazione</div>${[["fa", "FA"], ["firmati", "Firmati"], ["diritti", "Diritti"], ["rookie", "Rookie"], ["watch", "👁 Seguiti"]].map(([v, t]) => pill("sit", v, t)).join("")}
      <details ${R.aperti ? "open" : ""} id="r-piu"><summary class="sez0" style="cursor:pointer">Altri filtri ▾ <span class="g">${Object.values(R.num).filter(Boolean).length + [R.nba, R.squadra, R.anno, R.sani].filter(Boolean).length || ""}</span></summary>
      <div class="sez0">Numeri</div><div class="nums">${num("media", "Media ≥", "20")}${num("minuti", "Minuti ≥", "20")}${num("min_g", "Partite ≥", "5")}${num("ultime", "Ultime N", "5")}${num("costo", "Costo ≤", "10")}${num("anni", "Anni", "1")}${num("top", "Primi", "20")}</div>
      <div class="sez0">Squadre e stagione</div><div class="nums">
        <select class="campo" id="r-nba"><option value="">NBA: tutte</option>${NBA.map((x) => `<option ${R.nba === x ? "selected" : ""}>${x}</option>`).join("")}</select>
        <select class="campo" id="r-sq"><option value="">Lega: tutte</option>${S.squadre.map((t) => `<option value="${E(t.nome)}" ${R.squadra === t.nome ? "selected" : ""}>${E(t.nome)}</option>`).join("")}</select>
        <select class="campo" id="r-anno"><option value="">Stagione in corso</option>${[1, 2, 3, 4, 5].map((k) => `<option value="${anno - k}" ${R.anno === String(anno - k) ? "selected" : ""}>${anno - k}-${String(anno - k + 1).slice(2)}</option>`).join("")}</select></div>
      <label class="g"><input type="checkbox" id="r-sani" ${R.sani ? "checked" : ""}> senza infortunati</label>
      <div class="sez0">Ordina per</div>${[["media", "Media"], ["ultime", "Ultime"], ["minuti", "Minuti"], ["partite", "Partite"], ["costo", "Costo"], ["costo+", "Costo ↑"], ["nome", "Nome"]].map(([v, t]) => `<a class="pill ${R.ordina === v ? "on" : ""}" data-o="${v}">${t}</a>`).join("")}
      <div class="sez0">Come in /giocatori <span class="g">(si può anche scrivere)</span></div><input class="campo" id="r-libero" value="${E(filtriRicerca())}"></details>
    </div><div id="r-ris"><p class="g">Cerco…</p></div>`;
  const rif = () => { R.libero = null; const l = $("#r-libero"); if (l) l.value = filtriRicerca(); cerca(); };
  c.querySelectorAll("[data-pg]").forEach((a) => a.onclick = () => { const s = a.dataset.pg === "ruoli" ? R.ruoli : R.sit; s.has(a.dataset.v) ? s.delete(a.dataset.v) : s.add(a.dataset.v); a.classList.toggle("on"); rif(); });
  c.querySelectorAll("[data-o]").forEach((a) => a.onclick = () => { R.ordina = a.dataset.o; c.querySelectorAll("[data-o]").forEach((x) => x.classList.toggle("on", x === a)); rif(); });
  c.querySelectorAll("[data-n]").forEach((i) => i.oninput = () => { R.num[i.dataset.n] = i.value.replace(/[^\d.,]/g, "").replace(",", "."); rif(); });
  $("#r-nba").onchange = (e) => { R.nba = e.target.value; rif(); }; $("#r-sq").onchange = (e) => { R.squadra = e.target.value; rif(); };
  $("#r-anno").onchange = (e) => { R.anno = e.target.value; rif(); }; $("#r-sani").onchange = (e) => { R.sani = e.target.checked; rif(); };
  $("#r-nome").oninput = (e) => { R.nome = e.target.value; rif(); };
  $("#r-libero").onchange = (e) => { R.libero = e.target.value; cerca(); };
  $("#r-piu").ontoggle = (e) => { R.aperti = e.target.open; };
  contesto().catch(() => null);
  cerca();
}
let _cercaTimer;
function cerca() {
  clearTimeout(_cercaTimer);
  _cercaTimer = setTimeout(async () => {
    const f = filtriRicerca(), box = $("#r-ris"); if (!box) return;
    let d; try { d = await az("main", "giocatori.cerca", { filtri: f, limite: 80 }); } catch (e) { box.innerHTML = `<div class="card ko">${E(e.message)}</div>`; return; }
    if (f !== filtriRicerca() || !$("#r-ris")) return;
    if (d.errore) { box.innerHTML = `<div class="card ko">⚠️ ${E(d.errore)}</div>`; return; }
    R.d = d;
    box.innerHTML = `<div class="sez">${d.totale} giocatori <span class="g">${E(d.anno)}${d.descrizione ? " · " + E(d.descrizione) : ""}</span></div>
      <div class="card">${d.righe.map((x, i) => `<div class="riga" data-i="${i}">${foto(x)}<span style="flex:1"><b>${E(x.nome)}</b>${statoTag(x.stato)}${x.seguito ? " 👁" : ""}<br>
        <span class="g">${E((x.pos || []).join("/"))} · ${E(x.nba || "—")} · ${E(x.situazione)}${x.contratto ? " · " + E(x.contratto) : ""}${x.minuti ? ` · ${virgola(x.minuti)}'` : ""}</span></span>
        <span class="n" style="text-align:right">${virgola(x.media)}<br><span class="g">${x.partite} p.</span></span></div>`).join("") || '<span class="g">Nessuno con questi filtri.</span>'}
      ${d.totale > d.righe.length ? `<span class="g">I primi ${d.righe.length}: ${chip("tutti in /giocatori", "main", d.comando)}</span>` : ""}</div>`;
    collegaChip(box);
    box.querySelectorAll("[data-i]").forEach((el) => el.onclick = () => { const x = d.righe[+el.dataset.i];
      schedaGiocatore({ id: x.id, nome: x.nome, espn_id: x.espn_id, nba: x.nba, pos: x.pos, media: x.media, stato: x.stato, team_id: x.team_id, contratto: x.contratto, situazione: x.situazione }); });
  }, 350);
}

// ── Giornata: quintetto e panchina ──────────────────────────────────────────────────────────────────────────────
const Q = {};
async function schermataGiornata() {
  caricando();
  try { [Q.d] = await Promise.all([az("ipa", "squadra.panchina", { team_id: S.team }), contesto()]); } catch (e) { return errore(e); }
  if (Q.team !== S.team) Q.forza = false;
  Q.team = S.team; Q.q = { ...Q.d.quintetto }; Q.ctx = S.ctx && S.ctx.giornata;
  const nomi = Object.fromEntries(Q.d.giocatori.map((g) => [g.id, g.nome]));
  Q.p = Q.d.panchina ? Q.d.panchina.righe.map((r) => ({ id: r.giocatore_id, testo: r.testo || nomi[r.giocatore_id] || "" })) : [];
  disegnaGiornata();
}
const statoTag = (s) => !s ? "" : `<span class="tag ${/out|susp/i.test(s) ? "out" : "dtd"}">${E(s)}</span>`;
function disegnaGiornata() {
  const d = Q.d, gi = Object.fromEntries(d.giocatori.map((g) => [g.id, g])), g = d.giornata;
  const c = $("#corpo"), max = d.giocatori_panchina || 5;
  // v9.4.0: a giornata in corso niente panchina né quintetto (regole di IPanchinari); un admin corregge solo da Gestione
  const pc = Q.ctx && Q.ctx.panchina, chiusa = pc && !pc.aperta && !Q.forza;
  const banda = chiusa ? `<div class="cd chiuso"><div class="cdt"><b>⏳ Panchina e quintetto chiusi</b><span class="st x">${pc.riapre ? "riaprono " + ora(pc.riapre) : "chiusi"}</span></div>
      <span class="g">${E(pc.motivo || "")}</span>${admin() ? `<button class="btn s" id="forza">🛠 Correggi da admin</button>` : ""}</div>`
    : Q.forza ? `<div class="cd urg"><b>🛠 Correzione da admin</b><br><span class="g">Vale per la giornata in corso, a nome tuo: il bot avvisa il GM e lo segna sul canale log.</span></div>` : "";
  c.innerHTML = `${sceltaSquadra("sq-g", (v) => { S.team = v; schermataGiornata(); })}${Q.ctx && Q.ctx.in_corso ? `<div id="g-live"></div>` : ""}${banda}
    <div class="card"><h3>${g ? `Giornata ${g.numero} · ${ggmm(g.dal)}–${ggmm(g.al)}` : "Nessuna giornata"}</h3><span class="g">${g ? (d.aperta ? `scadenza ${ora(g.prima_partita)}` : "formazioni chiuse") : ""}${d.stati_quando ? ` · stati ESPN ${ora(d.stati_quando)}` : ""}</span></div>
    <div class="card"><h3>Quintetto</h3><div class="q5">${d.ruoli.map((r) => { const x = gi[Q.q[r]];
      return `<a data-r="${r}" class="${x && /out|susp/i.test(x.stato || "") ? "av" : ""}"><b>${r}</b>${x ? E(x.nome) : "—"}${x ? `<br><span class="g">${x.partite.length} p.</span>` : ""}</a>`; }).join("")}</div>
      <span class="g">Tocca un ruolo per scegliere chi gioca.</span>
      ${chiusa ? "" : `<button class="btn" id="salva-q">Salva${d.aperta && g ? ` e conferma per la G${g.numero}` : ""}</button>`}</div>
    <div class="card"><h3>Panchina · ${Q.p.length}/${max}</h3>
      ${Q.p.map((x, i) => { const y = gi[x.id] || { nome: "?", partite: [] }; const sop = d.soprannomi[String(x.id)] || [];
        return `<div class="pp"><b class="num">${i + 1}</b><div style="flex:1"><b>${E(y.nome)}</b>${statoTag(y.stato)} <span class="g">${y.partite.length} p.</span>
          <input class="campo" list="s${x.id}" value="${E(x.testo)}" data-i="${i}"><datalist id="s${x.id}">${[y.nome, ...sop].map((s) => `<option value="${E(s)}">`).join("")}</datalist></div>
          <span class="fr"><a data-su="${i}">▲</a><a data-giu="${i}">▼</a><a data-via="${i}">✕</a></span></div>`; }).join("")}
      ${Q.p.length < max ? `<button class="btn s" id="agg-p">＋ Aggiungi in panchina</button>` : ""}
      ${avvisiP(gi)}
      ${chiusa ? "" : `<button class="btn" id="manda-p" ${Q.p.length ? "" : "disabled"}>Manda la panchina</button>`}</div>`;
  c.querySelectorAll(".q5 a[data-r]").forEach((a) => a.onclick = () => chiusa ? (tg && tg.showAlert ? tg.showAlert(pc.motivo || "Chiuso") : null) : scegliRuolo(a.dataset.r));
  const fz = $("#forza"); if (fz) fz.onclick = () => { Q.forza = true; disegnaGiornata(); };
  if ($("#g-live") && puo("louca", "live.giornata")) az("louca", "live.giornata").then((live) => {
    const box = $("#g-live"); if (!box || !live || !live.in_corso) return;
    box.innerHTML = `<div class="cd live"><div class="cdt"><b>🔴 Le partite della giornata ${live.numero}</b><span class="g">agg. ${E(live.ora)}</span></div>
      ${righeLive(live.partite)}<span class="g">Tocca una partita per il live intero, giocatore per giocatore.</span>
      <div class="chips" style="margin-top:6px">${chip("Tutte nell'immagine", "louca", "/live")}${chip("Partita attesa", "louca", "/xpartita")}</div></div>`;
    collegaChip(box);
  }).catch(() => null);
  c.querySelectorAll("[data-su]").forEach((a) => a.onclick = () => { const i = +a.dataset.su; if (i) [Q.p[i - 1], Q.p[i]] = [Q.p[i], Q.p[i - 1]]; disegnaGiornata(); });
  c.querySelectorAll("[data-giu]").forEach((a) => a.onclick = () => { const i = +a.dataset.giu; if (i < Q.p.length - 1) [Q.p[i + 1], Q.p[i]] = [Q.p[i], Q.p[i + 1]]; disegnaGiornata(); });
  c.querySelectorAll("[data-via]").forEach((a) => a.onclick = () => { Q.p.splice(+a.dataset.via, 1); disegnaGiornata(); });
  c.querySelectorAll(".pp input").forEach((inp) => inp.oninput = () => { Q.p[+inp.dataset.i].testo = inp.value; });
  const agg = $("#agg-p"); if (agg) agg.onclick = aggiungiPanchina;
  const mp = $("#manda-p"); if (mp) mp.onclick = mandaPanchina;
  const sv = $("#salva-q"); if (sv) sv.onclick = salvaQuintetto;
}
function avvisiP(gi) {
  const av = [...Q.p.map((x, i) => ({ y: gi[x.id], i })).filter((x) => x.y && /out|susp/i.test(x.y.stato || "") && x.i < Q.p.length - 1).map((x) => `${x.y.nome} è ${x.y.stato} al ${x.i + 1}° posto`),
    ...Q.p.map((x) => gi[x.id]).filter((y) => y && !y.partite.length).map((y) => `${y.nome} non gioca in questa giornata`)];
  return av.length ? `<div style="margin-top:6px">${av.map((t) => `<div class="wa" style="font-size:12.5px">⚠️ ${E(t)}</div>`).join("")}</div>` : "";
}
function listaGiocatori(titolo, giocatori, scegli) {
  apriFoglio(titolo, `<div class="card">${giocatori.map((g) => `<div class="riga" data-id="${g.id}"><span><b>${E(g.nome)}</b> ${statoTag(g.stato)}<br><span class="g">${E(g.ruolo || "")} · ${E(g.nba || "?")} · ${g.partite.length} partite${g.media !== null ? " · media " + virgola(g.media) : ""}</span></span></div>`).join("") || '<span class="g">Nessuno.</span>'}</div>`);
  $("#foglio-corpo").querySelectorAll("[data-id]").forEach((el) => el.onclick = () => { chiudiFoglio(); scegli(+el.dataset.id); });
}
function scegliRuolo(r) {
  const usati = new Set(Q.p.map((x) => x.id));
  listaGiocatori(`Chi gioca da ${r}?`, Q.d.giocatori.filter((g) => g.ruolo === r && !usati.has(g.id)), (id) => { Q.q[r] = id; disegnaGiornata(); });
}
function aggiungiPanchina() {
  const usati = new Set([...Q.p.map((x) => x.id), ...Object.values(Q.q).filter(Boolean)]);
  listaGiocatori("In panchina", Q.d.giocatori.filter((g) => !usati.has(g.id)), (id) => {
    const g = Q.d.giocatori.find((y) => y.id === id); Q.p.push({ id, testo: (Q.d.soprannomi[String(id)] || [])[0] || g.nome }); disegnaGiornata(); });
}
const mioTeam = () => S.io.squadra_id && S.io.squadra_id === Q.team;
async function mandaPanchina() {
  const righe = Q.p.map((x) => x.testo.trim()).filter(Boolean).join("\n");
  apriRisposta("Panchina", "ipa");
  await sequenza("ipa", mioTeam() && !Q.forza ? [{ tipo: "testo", testo: righe }] : [{ tipo: "comando", testo: `/panchina_admin ${Q.d.nome}\n${righe}` }]);
}
async function salvaQuintetto() {
  const d = Q.d, t = Q.team, n = d.giornata && d.giornata.numero;
  const passi = [{ tipo: "comando", testo: mioTeam() && !Q.forza ? "/quintetto" : `/quintetto_admin ${d.nome}` }];
  for (const r of d.ruoli) if ((Q.q[r] || null) !== (d.quintetto[r] || null)) passi.push({ tipo: "bottone", data: `q:s:${t}:${r}:${Q.q[r] || 0}` });
  if (d.aperta && n) passi.push({ tipo: "bottone", data: `q:ok:${t}:${n}` });
  apriRisposta("Quintetto", "ipa");
  await sequenza("ipa", passi);
}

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

// ── Gestione (admin) e Dev ───────────────────────────────────────────────────────────────────────────────────────
const G = { vista: "pannello" };
async function schermataGestione() {
  const c = $("#corpo");
  const viste = [["pannello", "Pannello"], ["quintetti", "Quintetti"], ["calcolo", "Calcolo"], ...(S.io.ruolo === "dev" ? [["dev", "Dev"]] : [])];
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
        ["🔔 Anteprima del promemoria", () => lancia("ipa", `/dev_promemoria ${t.nome}`, "Promemoria")],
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
    <div class="card"><h3>📢 Broadcast a tutti i GM</h3>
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
  const nGm = new Set(S.squadre.flatMap((t) => t.gm_ids || [])).size;
  const bv = $("#bc-vai"); bv.textContent = `Manda a ${nGm} GM`;
  bv.onclick = async () => {
    const t = ta.value.trim(); if (!t) return;
    if (!bv.dataset.sicuro) { bv.dataset.sicuro = "1"; bv.textContent = `Sicuro? Parte subito a ${nGm} GM`; return; }
    apriRisposta("Broadcast", "main"); await invia({ tipo: "comando", testo: `/broadcast ${t}` }); bv.dataset.sicuro = ""; bv.textContent = `Manda a ${nGm} GM`;
  };
  const prev = () => { const t = S.squadre.find((x) => x.id === $("#ri-t").value) || {}; const n = $("#ri-nome").value.trim();
    $("#ri-anteprima").textContent = n ? `${t.nome}: ${t.gm_nome || "?"} → ${n}` : ""; };
  $("#ri-t").onchange = prev; $("#ri-nome").oninput = prev;
  $("#ri-vai").onclick = async () => { const t = $("#ri-t").value, id = $("#ri-id").value.trim(), n = $("#ri-nome").value.trim();
    if (!/^-?\d{4,}$/.test(id) || !n) { if (tg && tg.showAlert) tg.showAlert("Servono l'id Telegram (un numero) e il nome."); return; }
    apriRisposta("Riassegna", "main"); await invia({ tipo: "comando", testo: `/riassegna ${t} ${id} ${n}` }); };
}

// ── Altro: tutti i comandi (l'1 a 1 coi bot) e la cronologia ─────────────────────────────────────────────────────
const A = { vista: "comandi", filtro: "" };
function schermataAltro() {
  const c = $("#corpo");
  const testa = `<div class="seg"><a data-v="comandi" class="${A.vista === "comandi" ? "on" : ""}">Tutti i comandi</a><a data-v="cronologia" class="${A.vista === "cronologia" ? "on" : ""}">Cronologia</a></div>`;
  if (A.vista === "cronologia") return schermataCronologia(testa);
  const tot = S.bot.reduce((n, b) => n + b.comandi.length, 0), f = A.filtro.toLowerCase().replace(/^\//, "");
  c.innerHTML = testa + `<input class="cerca" id="cerca" placeholder="🔍 Cerca tra ${tot} comandi…" value="${E(A.filtro)}">` + S.bot.map((b) => {
    const cc = b.comandi.filter((x) => !f || x.nome.includes(f) || (x.descrizione || "").toLowerCase().includes(f));
    if (!cc.length) return "";
    return `<div class="sez">${E(b.nome)} <span class="g">${cc.length}${b.vivo ? "" : " · spento"}</span></div><div class="card">${cc.map((x) =>
      `<div class="riga" data-b="${b.bot}" data-n="${E(x.nome)}"><span><b>/${E(x.nome)}</b>${x.livello !== "gm" ? `<span class="lv ${x.livello}">${x.livello}</span>` : ""}<br><span class="g">${E(x.descrizione)}</span></span></div>`).join("")}</div>`;
  }).join("");
  c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => { A.vista = a.dataset.v; schermataAltro(); });
  const cerca = $("#cerca");
  cerca.oninput = () => { A.filtro = cerca.value; schermataAltro(); const x = $("#cerca"); x.focus(); x.setSelectionRange(x.value.length, x.value.length); };
  c.querySelectorAll("[data-n]").forEach((el) => el.onclick = () => {
    const b = S.bot.find((x) => x.bot === el.dataset.b), x = b.comandi.find((y) => y.nome === el.dataset.n);
    apriFoglio(`/${x.nome}`, `<div class="card"><span class="g">${E(b.nome)} · ${E(x.descrizione)}</span>
      <input class="campo" id="argomenti" style="margin-top:10px" placeholder="Argomenti (facoltativi)"><button class="btn" id="vai">▶ Esegui</button></div>`);
    $("#vai").onclick = () => lancia(b.bot, `/${x.nome} ${$("#argomenti").value}`.trim());
  });
}
async function schermataCronologia(testa) {
  const c = $("#corpo");
  const rr = await api("/api/cronologia").catch(() => []);
  const nomi = Object.fromEntries(S.bot.map((b) => [b.bot, b.nome]));
  c.innerHTML = testa + `<div class="card">${rr.map((r) => `<div class="riga" data-id="${r.id}"><span><b>${E(r.tipo === "bottone" ? "bottone" : r.testo)}</b><br>
    <span class="g">${E(nomi[r.bot] || r.bot)} · ${{ attesa: "in coda", in_corso: "in corso", fatta: "fatto", errore: "errore", scaduta: "scaduta" }[r.stato]} · ${ora(r.creata)}</span></span></div>`).join("") || '<span class="g">Ancora niente.</span>'}</div>`;
  c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => { A.vista = a.dataset.v; schermataAltro(); });
  c.querySelectorAll("[data-id]").forEach((el) => el.onclick = async () => {
    const r = await api(`/api/richiesta/${el.dataset.id}`);
    S.conv = []; S.bot_conv = r.bot; applica(r.uscite || [], r.id); if (r.errore) S.conv.push({ tipo: "erroremsg", testo: r.errore });
    apriFoglio(r.testo || "Risposta", `<div id="uscite"></div>`); disegna();
  });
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

function apriFoglio(titolo, html) {
  $("#foglio-titolo").textContent = titolo; $("#foglio-corpo").innerHTML = html; $("#foglio").hidden = false;
  if (tg && tg.BackButton) tg.BackButton.show();
}
function chiudiFoglio() { $("#foglio").hidden = true; if (tg && tg.BackButton) tg.BackButton.hide(); }

avvia();
