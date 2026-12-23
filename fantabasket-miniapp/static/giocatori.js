// Mini app «Quasi Fanta» · giocatori.js — Giocatori: la ricerca con tutti i filtri di /giocatori.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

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
