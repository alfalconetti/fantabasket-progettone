// Mini app «Quasi Fanta» · giornata.js — Giornata: quintetto e panchina (chiusi a giornata in corso, la correzione da admin).
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Giornata: quintetto e panchina ──────────────────────────────────────────────────────────────────────────────
const Q = {};
async function schermataGiornata() {
  if (veste() === "gm" && S.io.squadra_id) S.team = S.io.squadra_id;      // da GM solo la propria
  if (!admin()) Q.forza = false;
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
  const pc = Q.ctx && Q.ctx.panchina, forza = Q.forza && admin(), chiusa = pc && !pc.aperta && !forza;
  const banda = chiusa ? `<div class="cd chiuso"><div class="cdt"><b>⏳ Panchina e quintetto chiusi</b><span class="st x">${pc.riapre ? "riaprono " + ora(pc.riapre) : "chiusi"}</span></div>
      <span class="g">${E(pc.motivo || "")}</span>${admin() ? `<button class="btn s" id="forza">🛠 Correggi da admin</button>` : ""}</div>`
    : forza ? `<div class="cd urg"><b>🛠 Correzione da admin</b><br><span class="g">Vale per la giornata in corso, a nome tuo: il bot avvisa il GM e lo segna sul canale log.</span>
      <button class="btn s" id="chiudi-forza" style="margin-top:8px">✖ Chiudi la correzione</button></div>` : "";
  c.innerHTML = `${sceltaSquadra("sq-g", (v) => { S.team = v; schermataGiornata(); })}${Q.ctx && Q.ctx.in_corso ? `<div id="g-live"></div>` : ""}${banda}
    <div class="card"><h3>${g ? `Giornata ${g.numero} · ${ggmm(g.dal)}–${ggmm(g.al)}` : "Nessuna giornata"}</h3><span class="g">${g ? (d.aperta ? `scadenza ${ora(g.prima_partita)}` : "formazioni chiuse") : ""}${d.stati_quando ? ` · stati ESPN ${ora(d.stati_quando)}` : ""}</span></div>
    <div class="card"><h3>Quintetto</h3><div class="q5">${d.ruoli.map((r) => { const x = gi[Q.q[r]];
      return `<a data-r="${r}" class="${x && /out|susp/i.test(x.stato || "") ? "av" : ""}"><b>${r}</b>${x ? foto(x, "av faccia") + E(x.nome) : "—"}${x ? `<br><span class="g">${x.partite.length} p.</span>` : ""}</a>`; }).join("")}</div>
      <span class="g">${chiusa ? "Com'è adesso: si cambia quando riapre." : "Tocca un ruolo per scegliere chi gioca."}</span>
      ${chiusa ? "" : `<button class="btn" id="salva-q">Salva${d.aperta && g ? ` e conferma per la G${g.numero}` : ""}</button>`}</div>
    <div class="card"><h3>Panchina · ${Q.p.length}/${max}</h3>
      ${Q.p.map((x, i) => { const y = gi[x.id] || { nome: "?", partite: [] }; const sop = d.soprannomi[String(x.id)] || [];
        if (chiusa) return `<div class="pp"><b class="num">${i + 1}</b>${foto(y, "av")}<div style="flex:1"><b>${E(y.nome)}</b>${statoTag(y.stato)} <span class="g">${y.partite.length} p.</span></div></div>`;
        return `<div class="pp"><b class="num">${i + 1}</b>${foto(y, "av")}<div style="flex:1"><b>${E(y.nome)}</b>${statoTag(y.stato)} <span class="g">${y.partite.length} p.</span>
          <input class="campo" list="s${x.id}" value="${E(x.testo)}" data-i="${i}"><datalist id="s${x.id}">${[y.nome, ...sop].map((s) => `<option value="${E(s)}">`).join("")}</datalist></div>
          <span class="fr"><a data-su="${i}">▲</a><a data-giu="${i}">▼</a><a data-via="${i}">✕</a></span></div>`; }).join("") || (chiusa ? '<span class="g">Nessuna panchina mandata.</span>' : "")}
      ${Q.p.length < max && !chiusa ? `<button class="btn s" id="agg-p">＋ Aggiungi in panchina</button>` : ""}
      ${chiusa ? "" : avvisiP(gi)}
      ${chiusa ? "" : `<button class="btn" id="manda-p" ${Q.p.length ? "" : "disabled"}>Manda la panchina</button>`}</div>`;
  c.querySelectorAll(".q5 a[data-r]").forEach((a) => a.onclick = () => chiusa ? (tg && tg.showAlert ? tg.showAlert(pc.motivo || "Chiuso") : null) : scegliRuolo(a.dataset.r));
  const fz = $("#forza"); if (fz) fz.onclick = () => { Q.forza = true; disegnaGiornata(); };
  // v9.4.7 (Luca 23/12): ci si ripensa: si chiude senza mandare niente e si ricarica com'era (le modifiche a metà si perdono)
  const cf = $("#chiudi-forza"); if (cf) cf.onclick = () => { Q.forza = false; schermataGiornata(); };
  if ($("#g-live") && puo("louca", "live.giornata")) az("louca", "live.giornata").then((live) => {
    const box = $("#g-live"); if (!box || !live || !live.in_corso) return;
    box.innerHTML = `<div class="cd live"><div class="cdt"><b>🔴 Le partite della giornata ${live.numero}</b><span class="g">agg. ${E(live.ora)}</span></div>
      ${righeLive(live.partite)}<span class="g">Tocca una partita per il live intero, giocatore per giocatore.</span>
      <div class="chips" style="margin-top:6px">${chip("Tutte nell'immagine", "louca", "/live")}${chip("Partita attesa", "louca", "/xpartita")}</div></div>`;
    collegaChip(box);
    collegaPartite(box);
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
  apriFoglio(titolo, `<div class="card">${giocatori.map((g) => `<div class="riga" data-id="${g.id}"><span class="mini">${foto(g, "av")}<span><b>${E(g.nome)}</b> ${statoTag(g.stato)}<br><span class="g">${E(g.ruolo || "")} · ${E(g.nba || "?")} · ${g.partite.length} partite${g.media !== null ? " · media " + virgola(g.media) : ""}</span></span></span></div>`).join("") || '<span class="g">Nessuno.</span>'}</div>`);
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
  await sequenza("ipa", mioTeam() && !(Q.forza && admin()) ? [{ tipo: "testo", testo: righe }] : [{ tipo: "comando", testo: `/panchina_admin ${Q.d.nome}\n${righe}` }]);
}
async function salvaQuintetto() {
  const d = Q.d, t = Q.team, n = d.giornata && d.giornata.numero;
  const passi = [{ tipo: "comando", testo: mioTeam() && !(Q.forza && admin()) ? "/quintetto" : `/quintetto_admin ${d.nome}` }];
  for (const r of d.ruoli) if ((Q.q[r] || null) !== (d.quintetto[r] || null)) passi.push({ tipo: "bottone", data: `q:s:${t}:${r}:${Q.q[r] || 0}` });
  if (d.aperta && n) passi.push({ tipo: "bottone", data: `q:ok:${t}:${n}` });
  apriRisposta("Quintetto", "ipa");
  await sequenza("ipa", passi);
}
