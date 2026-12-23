// Mini app «Quasi Fanta» · giochi.js — QF Games: la scheda Giochi (v9.4.5, Luca 23/12: «giochi deve essere proprio una
// cosa a parte»), coi costruttori della colonna del Totofantabasket e della schedina. Le giocate passano dai bottoni
// del bot (tt:…, fs:…), come da Telegram: il bot controlla tutto e scrive sul suo canale.

const GI = { vista: "home", toto: null, colonna: [], sch: null, eventi: [], puntata: 10, sez: "partite", filtro: "" };
const fs2 = (x) => Number(x || 0).toLocaleString("it-IT", { maximumFractionDigits: 2 });

async function schermataGiochi(vista) {
  if (vista) GI.vista = vista;
  const c = $("#corpo");
  const seg = `<div class="seg">${[["home", "🎲 Giochi"], ["toto", "🎰 Toto"], ["schedina", "🎟 Schedina"]]
    .map(([k, n]) => `<a data-gv="${k}" class="${GI.vista === k ? "on" : ""}">${n}</a>`).join("")}</div>`;
  caricando();
  const fatto = { home: giochiHome, toto: giochiToto, schedina: giochiSchedina }[GI.vista];
  try { await fatto(c, seg); } catch (e) { return errore(e); }
  c.querySelectorAll("[data-gv]").forEach((a) => a.onclick = () => schermataGiochi(a.dataset.gv));
  collegaChip(c);
}

async function giochiHome(c, seg) {
  const r = await az("giochi", "giochi.riassunto");
  if (!r.dentro) { c.innerHTML = seg + `<div class="card g">I giochi sono per i GM della lega e gli ospiti.</div>`; return; }
  const sc = r.schedine, tt = r.toto;
  c.innerHTML = seg + `<div class="card"><div class="cdt"><b style="font-size:16px">💰 ${fs2(r.saldo)} fantasoldi</b>${chip("Le mie stats", "giochi", "/stats_giochi")}</div></div>
    <div class="griglia2">
      <a class="az2" data-c="/hol" data-bot="giochi">⬆️⬇️ Higher or lower<small>sfida o da solo</small></a>
      <a class="az2" data-c="/indovina" data-bot="giochi">🕵️ Indovina il giocatore<small>facile → impossibile</small></a>
      <a class="az2 ${tt.aperto && !tt.colonne ? "urg" : ""}" data-gv="toto">🎰 Totofantabasket<small>${tt.aperto ? `G${tt.giornata} · ${tt.colonne ? tt.colonne + " colonne giocate" : "da giocare"} · chiude ${ora(tt.chiude)}` : "chiuso"}</small></a>
      <a class="az2 ${sc.aperto && sc.bozza ? "urg" : ""}" data-gv="schedina">🎟 Fantaschedine<small>${sc.aperto ? (sc.bozza ? `${sc.bozza} eventi in bozza` : "aperte") + (sc.chiude ? ` · fino a ${ora(sc.chiude)}` : "") : E(sc.motivo)}</small></a>
    </div>
    ${sc.aperte.length ? `<div class="sez">Le tue schedine in gioco</div><div class="card">${sc.aperte.map((s) => `<div class="riga" style="cursor:default"><span>#${s.id} · ${s.eventi} eventi</span><span class="n">${fs2(s.puntata)} × ${fs2(s.quota)}</span></div>`).join("")}${chip("Le mie schedine", "giochi", "/fantaschedine")}</div>` : ""}
    <div class="sez">Classifiche</div><div class="chips">${[["Giochi e sfide", "/classifica_giochi"], ["Schedine", "/classifica_schedine"], ["Schedine storica", "/classifica_schedine storica"],
      ["HoL stagione", "/classifica_hol_anno"], ["Il banco", "/banco_schedine"]].map(([n, cmd]) => chip(n, "giochi", cmd)).join("")}</div>
    <div class="sez">Regole e promemoria</div><div class="chips">${[["Come si gioca", "/guida"], ["Schedine", "/guida_schedine"], ["Toto", "/guida_toto"], ["Promemoria", "/promemoria"]].map(([n, cmd]) => chip(n, "giochi", cmd)).join("")}</div>`;
}

// ── la colonna del Totofantabasket: 1 o 2 per ogni partita, poi «Gioca» (tt:svu, tt:s:i:segno…, tt:gioca) ─────────
async function giochiToto(c, seg) {
  const t = GI.toto = await az("giochi", "toto.stato");
  if (!t.aperto) { c.innerHTML = seg + `<div class="cd chiuso"><b>🎰 Totofantabasket chiuso</b><br><span class="g">${E(t.motivo)}</span></div>`; return; }
  if (GI.colonna.length !== t.partite.length) GI.colonna = t.bozza.split("").map((x) => (x === "." ? "" : x));
  disegnaToto(c, seg);
}
function disegnaToto(c, seg) {
  const t = GI.toto, mancano = GI.colonna.filter((x) => !x).length, piene = t.colonne.length >= t.max;
  c.innerHTML = seg + `<div class="card"><div class="cdt"><b>Giornata ${t.giornata}</b><span class="g">chiude ${ora(t.chiude)}</span></div>
      <span class="g">1 vince chi gioca in casa, 2 chi è in trasferta · colonna ${t.costo} fantasoldi · 12 su 12: ${fs2(t.premio_12)}</span></div>
    <div class="card">${t.partite.map((p, i) => `<div class="riga" style="cursor:default"><span class="mini" style="font-size:12.5px">${logo(p.casa, p.nome_casa, "logo s")}${E(p.nome_casa)} – ${E(p.nome_trasferta)}</span>
      <span>${["1", "2"].map((s) => `<a class="pill ${GI.colonna[i] === s ? "on" : ""}" data-tt="${i}:${s}">${s}</a>`).join("")}</span></div>`).join("")}</div>
    <div class="chips"><a id="tt-caso">🎲 A caso le mancanti</a><a id="tt-vuota">Svuota</a></div>
    <button class="btn" id="tt-gioca" ${mancano || piene ? "disabled" : ""}>${piene ? `Hai già ${t.max} colonne` : mancano ? `Mancano ${mancano} partite` : `Gioca la colonna · ${t.costo} fantasoldi`}</button>
    <span class="g">Saldo ${fs2(t.saldo)} · colonne giocate ${t.colonne.length}/${t.max}</span>
    ${t.colonne.length ? `<div class="sez">Le tue colonne</div><div class="card">${t.colonne.map((x, i) => `<div class="riga" style="cursor:default"><span>Colonna ${i + 1}</span><code>${E(x.split("").join(" "))}</code></div>`).join("")}</div>` : ""}`;
  c.querySelectorAll("[data-gv]").forEach((a) => a.onclick = () => schermataGiochi(a.dataset.gv));
  c.querySelectorAll("[data-tt]").forEach((a) => a.onclick = () => { const [i, s] = a.dataset.tt.split(":"); GI.colonna[+i] = GI.colonna[+i] === s ? "" : s; disegnaToto(c, seg); });
  $("#tt-caso").onclick = () => { GI.colonna = GI.colonna.map((x) => x || (Math.random() < 0.5 ? "1" : "2")); disegnaToto(c, seg); };
  $("#tt-vuota").onclick = () => { GI.colonna = GI.colonna.map(() => ""); disegnaToto(c, seg); };
  $("#tt-gioca").onclick = async () => {
    apriRisposta("Totofantabasket", "giochi");
    const passi = [{ tipo: "comando", testo: "/totofantabasket" }, { tipo: "bottone", data: "tt:svu" },
      ...GI.colonna.map((s, i) => ({ tipo: "bottone", data: `tt:s:${i}:${s}` })), { tipo: "bottone", data: "tt:gioca" }];
    const r = await sequenza("giochi", passi);
    if (r && r.stato === "fatta") { GI.colonna = []; GI.toto = null; }
  };
}

// ── la schedina: tocchi le quote (partite e giocatori), il bot dice subito se va (schedine.controlla), poi la giochi
//    con i suoi bottoni (fs:svu, fs:add:…, fs:pun:N, fs:gioca) ────────────────────────────────────────────────────
async function giochiSchedina(c, seg) {
  const m = GI.sch = await az("giochi", "schedine.mercati");
  if (!GI.eventi.length && m.bozza.eventi.length) { GI.eventi = m.bozza.eventi.map((x) => ({ tipo: x.tipo, rif: x.rif, scelta: x.scelta, quota: +x.quota })); GI.puntata = m.bozza.puntata; }
  if (!m.aperto) { c.innerHTML = seg + `<div class="cd chiuso"><b>🎟 Fantaschedine chiuse</b><br><span class="g">${E(m.motivo)}</span></div>${chip("Le mie schedine", "giochi", "/fantaschedine")}`; return; }
  disegnaSchedina(c, seg);
}
const SIGLA = { casa: "c", trasferta: "t", over: "o", under: "u" };
function disegnaSchedina(c, seg) {
  const m = GI.sch, f = GI.filtro.toLowerCase();
  const dentro = (tipo, rif, scelta) => GI.eventi.some((e) => e.tipo === tipo && e.rif === rif && e.scelta === scelta);
  const q = (tipo, rif, scelta, quota, testo) => `<a class="pill ${dentro(tipo, rif, scelta) ? "on" : ""}" data-q="${tipo}|${rif}|${scelta}|${quota}">${testo} <b>${String(quota).replace(".", ",")}</b></a>`;
  const qt = GI.eventi.reduce((x, e) => x * e.quota, 1), mx = m.max_puntata;
  const lista = GI.sez === "partite"
    ? m.partite.map((p) => `<div class="riga" style="cursor:default;flex-wrap:wrap"><span class="mini" style="font-size:12.5px;flex-basis:100%">${E(p.nome_casa)} – ${E(p.nome_trasferta)}</span>
        <span>${q("partita", p.id, "casa", p.q_casa, E(p.nome_casa.split(" ")[0]))}${q("partita", p.id, "trasferta", p.q_trasferta, E(p.nome_trasferta.split(" ")[0]))}</span></div>`).join("")
    : m.giocatori.filter((g) => !f || g.nome.toLowerCase().includes(f) || g.squadra.toLowerCase().includes(f)).slice(0, 60).map((g) => `<div class="riga" style="cursor:default;flex-wrap:wrap">
        <span style="flex-basis:100%"><b>${E(g.nome)}</b> <span class="g">${E(g.squadra)} · notte ${E(g.notte.slice(8, 10))}/${E(g.notte.slice(5, 7))} · linea ${String(g.linea).replace(".", ",")}</span></span>
        <span>${q("giocatore", g.id, "over", g.q_over, "Over")}${q("giocatore", g.id, "under", g.q_under, "Under")}</span></div>`).join("");
  c.innerHTML = seg + `<div class="card"><div class="cdt"><b>🎟 La tua schedina · ${GI.eventi.length}/${m.max_eventi}</b><span class="g">saldo ${fs2(m.saldo)}</span></div>
      ${GI.eventi.length ? GI.eventi.map((e, i) => `<div class="riga" style="cursor:default"><span style="font-size:12.5px">${E(descrEvento(e))}</span><span class="n">${String(e.quota).replace(".", ",")} <a data-via="${i}" class="g">✕</a></span></div>`).join("")
        : '<span class="g">Tocca le quote qui sotto per aggiungere eventi.</span>'}
      ${GI.eventi.length ? `<div class="nums" style="margin-top:8px"><label class="nm">Puntata (max ${mx})<input id="fs-pun" inputmode="numeric" value="${GI.puntata}"></label>
        <div class="nm">Quota totale<b style="display:block;font-size:17px;color:var(--testo)">${qt.toFixed(2).replace(".", ",")}</b></div>
        <div class="nm">Se vinci<b style="display:block;font-size:17px;color:var(--testo)">${fs2(GI.puntata * qt)}</b></div></div>
        <button class="btn" id="fs-gioca">Gioca la schedina · ${GI.puntata}</button>` : ""}
      ${m.chiude ? `<span class="g">Si gioca fino a ${ora(m.chiude)}</span>` : ""}</div>
    <div class="seg"><a data-sz="partite" class="${GI.sez === "partite" ? "on" : ""}">Partite · ${m.partite.length}</a><a data-sz="giocatori" class="${GI.sez === "giocatori" ? "on" : ""}">Giocatori · ${m.giocatori.length}</a></div>
    ${GI.sez === "giocatori" ? `<input class="cerca" id="fs-cerca" placeholder="🔍 Giocatore o squadra…" value="${E(GI.filtro)}">` : ""}
    <div class="card">${lista || '<span class="g">Niente in gioco adesso.</span>'}</div>`;
  c.querySelectorAll("[data-gv]").forEach((a) => a.onclick = () => schermataGiochi(a.dataset.gv));
  c.querySelectorAll("[data-sz]").forEach((a) => a.onclick = () => { GI.sez = a.dataset.sz; disegnaSchedina(c, seg); });
  const fc = $("#fs-cerca"); if (fc) fc.oninput = () => { GI.filtro = fc.value; disegnaSchedina(c, seg); const x = $("#fs-cerca"); x.focus(); x.setSelectionRange(x.value.length, x.value.length); };
  c.querySelectorAll("[data-via]").forEach((a) => a.onclick = () => { GI.eventi.splice(+a.dataset.via, 1); disegnaSchedina(c, seg); });
  const pn = $("#fs-pun"); if (pn) pn.onchange = () => { GI.puntata = Math.max(1, Math.min(mx, parseInt(pn.value, 10) || 1)); disegnaSchedina(c, seg); };
  c.querySelectorAll("[data-q]").forEach((a) => a.onclick = async () => {
    const [tipo, rif, scelta, quota] = a.dataset.q.split("|"), r = +rif;
    const prima = GI.eventi.slice();
    if (dentro(tipo, r, scelta)) GI.eventi = GI.eventi.filter((e) => !(e.tipo === tipo && e.rif === r));
    else GI.eventi = [...GI.eventi.filter((e) => !(e.tipo === tipo && e.rif === r)), { tipo, rif: r, scelta, quota: +quota }];
    const k = await az("giochi", "schedine.controlla", { eventi: GI.eventi }).catch(() => ({ motivo: null }));
    if (k.motivo) { GI.eventi = prima; if (tg && tg.showAlert) tg.showAlert("🔒 " + k.motivo); return; }
    disegnaSchedina(c, seg);
  });
  const gb = $("#fs-gioca"); if (gb) gb.onclick = async () => {
    apriRisposta("Fantaschedine", "giochi");
    const passi = [{ tipo: "comando", testo: "/fantaschedine" }, { tipo: "bottone", data: "fs:svu" },
      ...GI.eventi.map((e) => ({ tipo: "bottone", data: `fs:add:${e.tipo === "partita" ? "p" : "g"}:${e.rif}:${SIGLA[e.scelta]}` })),
      { tipo: "bottone", data: `fs:pun:${GI.puntata}` }, { tipo: "bottone", data: "fs:gioca" }];
    const r = await sequenza("giochi", passi);
    if (r && r.stato === "fatta") { GI.eventi = []; GI.sch = null; }
  };
}
function descrEvento(e) {
  const m = GI.sch;
  if (e.tipo === "partita") { const p = m.partite.find((x) => x.id === e.rif); return p ? `vince ${e.scelta === "casa" ? p.nome_casa : p.nome_trasferta} (${p.nome_casa} – ${p.nome_trasferta})` : "partita"; }
  const g = m.giocatori.find((x) => x.id === e.rif);
  return g ? `${g.nome} ${e.scelta} ${String(g.linea).replace(".", ",")}` : "giocatore";
}
