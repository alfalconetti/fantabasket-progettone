// Mini app «Quasi Fanta» · giornata.js — Giornata: quintetto e panchina (chiusi a giornata in corso, la correzione da admin).
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Giornata: quintetto e panchina ──────────────────────────────────────────────────────────────────────────────
const Q = {};
// v9.4.22: la squadra è quella dello switch in alto. Quintetto e panchina solo della propria (admin e Dev tutte): di
// un'altra squadra da GM le giornate come in Home (partita, risultati, accoppiamenti), senza formazione né avvisi
const puoFormazione = () => admin() || (!!S.io.squadra_id && (S.team || S.io.squadra_id) === S.io.squadra_id);
async function schermataGiornata() {
  if (!S.team) S.team = S.io.squadra_id;
  Q.num = null;                                         // v9.4.21: si apre sempre sulla giornata di quintetto e panchina
  if (!admin()) Q.forza = false;
  caricando();
  if (!puoFormazione()) return giornataAltra();
  try { [Q.d] = await Promise.all([az("ipa", "squadra.panchina", { team_id: S.team }), contesto()]); } catch (e) { return errore(e); }
  if (Q.team !== S.team) Q.forza = false;
  Q.daGestione = false;
  Q.team = S.team; Q.q = { ...Q.d.quintetto }; Q.ctx = S.ctx && S.ctx.giornata;
  const nomi = Object.fromEntries(Q.d.giocatori.map((g) => [g.id, g.nome]));
  // v9.4.20 (Luca 24/12: «il nome di default deve essere sempre quello normale, non un soprannome»)
  Q.p = Q.d.panchina ? Q.d.panchina.righe.map((r) => ({ id: r.giocatore_id, testo: nomi[r.giocatore_id] || r.testo || "" })) : [];
  Q.modP = false;                                      // la panchina mandata si apre sempre in sola lettura
  disegnaGiornata();
  if (Q.vaiA) { const n = Q.vaiA; Q.vaiA = null; if (n !== numeroQ()) vaiGiornata(n); }   // v9.4.22: dal Calendario
}
const statoTag = (s) => !s ? "" : `<span class="tag ${/out|susp/i.test(s) ? "out" : "dtd"}">${E(s)}</span>`;
function disegnaGiornata() {
  const d = Q.d, gi = Object.fromEntries(d.giocatori.map((g) => [g.id, g])), g = d.giornata;
  const c = $("#corpo"), max = d.giocatori_panchina || 5;
  // v9.4.0: a giornata in corso niente panchina né quintetto (regole di IPanchinari); un admin corregge solo da Gestione
  // v9.4.23 (Luca 24/12: «un admin che agisce da GM non deve poter fare queste cose per sbaglio»): la squadra di un altro,
  // da admin, è in sola lettura finché non si tocca «🛠 Correggi da admin» (come a giornata chiusa)
  const pc = Q.ctx && Q.ctx.panchina, forza = Q.forza && admin(), chiusaG = pc && !pc.aperta && !forza;
  const altra = admin() && !mioTeam() && !forza, chiusa = chiusaG || altra;
  Q.chiusa = chiusa;
  const banda = !chiusaG && altra ? `<div class="cd chiuso"><div class="cdt"><b>👁 ${E(d.nome)}: sola lettura</b><span class="st x">non è la tua</span></div>
      <span class="g">Stai guardando un'altra squadra. Per cambiare quintetto o panchina da admin tocca qui sotto: il bot lo registra a nome tuo.</span>
      <button class="btn s" id="forza">🛠 Correggi da admin</button></div>`
    : chiusa ? `<div class="cd chiuso"><div class="cdt"><b>⏳ Panchina e quintetto chiusi</b><span class="st x">${pc.riapre ? "riaprono " + ora(pc.riapre) : "chiusi"}</span></div>
      <span class="g">${E(pc.motivo || "")}</span>${admin() ? `<button class="btn s" id="forza">🛠 Correggi da admin</button>` : ""}</div>`
    : forza ? `<div class="cd urg"><b>🛠 Correzione da admin · ${E(d.nome)}</b><br><span class="g">${pc && !pc.aperta ? "Vale per la giornata in corso" : `Vale per la G${g ? g.numero : ""}`}, a nome tuo: il bot avvisa il GM e lo segna sul canale log.</span>
      <button class="btn s" id="chiudi-forza" style="margin-top:8px">✖ Chiudi la correzione</button></div>` : "";
  c.innerHTML = `${sceltaSquadra("sq-g", (v) => { S.team = v; schermataGiornata(); })}<div id="g-nav"></div>${Q.ctx && Q.ctx.in_corso ? `<div id="g-live"></div>` : ""}${banda}
    <div class="card"><h3>${g ? `Giornata ${g.numero} · ${ggmm(g.dal)}–${ggmm(g.al)}` : "Nessuna giornata"}</h3><span class="g">${g ? (d.aperta ? `scadenza ${ora(g.prima_partita)}` : "formazioni chiuse") : ""}${d.stati_quando ? ` · stati ESPN ${ora(d.stati_quando)}` : ""}</span></div>
    ${avvisiFormazione(d, Q.q, !chiusa && !(d.panchina && d.panchina.inviata) ? "Panchina non ancora mandata" : "")}
    <div class="card"><h3>Quintetto</h3><div class="q5">${d.ruoli.map((r) => { const x = gi[Q.q[r]];
      return `<a data-r="${r}" class="${x && /out|susp/i.test(x.stato || "") ? "av" : ""}"><b>${r}</b>${x ? foto(x, "av faccia") + E(x.nome) : "—"}${x ? `<br><span class="g">${x.partite.length} p.</span>` : ""}</a>`; }).join("")}</div>
      <span class="g">${chiusa ? "Com'è adesso: si cambia quando riapre." : "Tocca un ruolo per scegliere chi gioca."}</span>
      ${chiusa ? "" : `<button class="btn" id="salva-q">Salva${d.aperta && g ? ` e conferma per la G${g.numero}` : ""}</button>`}</div>
    ${cardPanchina(gi, max, chiusa)}<div id="g-mia"></div>`;
  c.querySelectorAll(".q5 a[data-r]").forEach((a) => a.onclick = () => chiusa ? (tg && tg.showAlert ? tg.showAlert(altra && !chiusaG ? "Sola lettura: tocca «🛠 Correggi da admin»." : (pc && pc.motivo) || "Chiuso") : null) : scegliRuolo(a.dataset.r));
  navGiornate();
  miaEAltre();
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
  c.querySelectorAll("[data-togli]").forEach((a) => a.onclick = () => { Q.p.splice(+a.dataset.togli, 1); disegnaGiornata(); });
  const lp = $("#lista-p"); if (lp) trascinabile(lp);
  const mo = $("#modifica-p"); if (mo) mo.onclick = () => { Q.modP = true; disegnaGiornata(); };
  const an = $("#annulla-p"); if (an) an.onclick = () => { Q.modP = false; schermataGiornata(); };   // si ricarica la panchina mandata
  c.querySelectorAll(".pp input").forEach((inp) => inp.oninput = () => { Q.p[+inp.dataset.i].testo = inp.value; });
  const agg = $("#agg-p"); if (agg) agg.onclick = aggiungiPanchina;
  const mp = $("#manda-p"); if (mp) mp.onclick = mandaPanchina;
  const sv = $("#salva-q"); if (sv) sv.onclick = salvaQuintetto;
}
// v9.4.20 (Luca 24/12): mandata la panchina, si vede com'è con «✏️ Modifica» (niente cambi per sbaglio); per riordinare si
// trascina la maniglia ⠿, la ✕ a parte toglie
function cardPanchina(gi, max, chiusa) {
  const mandata = Q.d.panchina && Q.d.panchina.inviata;
  const fissa = chiusa || (mandata && !Q.modP);
  const sola = (x, i) => { const y = gi[x.id] || { nome: x.testo || "?", partite: [] };
    return `<div class="pp"><b class="num">${i + 1}</b>${foto(y, "av")}<div style="flex:1"><b>${E(y.nome)}</b>${statoTag(y.stato)} <span class="g">${y.partite.length} p.</span>${titolare(x.id) ? ' <span class="tag dtd">titolare</span>' : ""}</div></div>`; };
  const riga = (x, i) => { const y = gi[x.id] || { nome: "?", partite: [] }; const sop = Q.d.soprannomi[String(x.id)] || [];
    return `<div class="pp" data-k="${i}"><span class="mani" title="Trascina per riordinare">⠿</span><b class="num">${i + 1}</b>${foto(y, "av")}<div style="flex:1;min-width:0"><b>${E(y.nome)}</b>${statoTag(y.stato)} <span class="g">${y.partite.length} p.</span>${titolare(x.id) ? ' <span class="tag dtd">titolare</span>' : ""}
      <input class="campo" list="s${x.id}" value="${E(x.testo)}" data-i="${i}"><datalist id="s${x.id}">${[y.nome, ...sop].map((s) => `<option value="${E(s)}">`).join("")}</datalist></div>
      <a class="via" data-togli="${i}" title="Togli">✕</a></div>`; };
  if (fissa) return `<div class="card"><h3>Panchina · ${Q.p.length}/${max}</h3>
      ${Q.p.map(sola).join("") || '<span class="g">Nessuna panchina mandata.</span>'}
      ${!chiusa && mandata ? `<span class="g">Mandata ${ora(Q.d.panchina.inviata)}.</span><button class="btn s" id="modifica-p">✏️ Modifica la panchina</button>` : ""}</div>`;
  return `<div class="card"><h3>Panchina · ${Q.p.length}/${max}</h3>
      ${Q.p.length > 1 ? '<span class="g">Trascina ⠿ per cambiare l\'ordine dei supplementari.</span>' : ""}
      <div id="lista-p">${Q.p.map(riga).join("")}</div>
      ${Q.p.length < max ? `<button class="btn s" id="agg-p">＋ Aggiungi in panchina</button>` : ""}
      ${avvisiP(gi)}
      <button class="btn" id="manda-p" ${Q.p.length ? "" : "disabled"}>${mandata ? "Rimanda la panchina" : "Manda la panchina"}</button>
      ${mandata ? '<button class="btn s" id="annulla-p">Lascia com\'era</button>' : ""}</div>`;
}
const titolare = (id) => Object.values(Q.q).includes(id);
// riordinare trascinando la maniglia (mouse e dita): la riga segue il dito, le altre si spostano; al rilascio il nuovo ordine
function trascinabile(lista) {
  lista.querySelectorAll(".mani").forEach((m) => m.onpointerdown = (ev) => {
    ev.preventDefault();
    // i movimenti si seguono sulla pagina: spostare la riga nel DOM toglie la «cattura» del puntatore alla maniglia
    const riga = m.closest(".pp");
    riga.classList.add("presa");
    try { tg && tg.disableVerticalSwipes && tg.disableVerticalSwipes(); } catch (e) { /* vecchio Telegram */ }   // il dito non chiude la mini app
    const muovi = (e) => {
      const altre = [...lista.querySelectorAll(".pp:not(.presa)")];
      const dopo = altre.find((r) => { const b = r.getBoundingClientRect(); return e.clientY < b.top + b.height / 2; });
      if (dopo) lista.insertBefore(riga, dopo); else lista.appendChild(riga);
    };
    const lascia = () => {
      document.removeEventListener("pointermove", muovi); document.removeEventListener("pointerup", lascia);
      document.removeEventListener("pointercancel", lascia);
      try { tg && tg.enableVerticalSwipes && tg.enableVerticalSwipes(); } catch (e) { /* vecchio Telegram */ }
      riga.classList.remove("presa");
      const ordine = [...lista.querySelectorAll(".pp")].map((r) => +r.dataset.k);
      Q.p = ordine.map((i) => Q.p[i]);
      disegnaGiornata();
    };
    document.addEventListener("pointermove", muovi); document.addEventListener("pointerup", lascia);
    document.addEventListener("pointercancel", lascia);
  });
}
function avvisiP(gi) {
  const av = [...Q.p.map((x, i) => ({ y: gi[x.id], i })).filter((x) => x.y && /out|susp/i.test(x.y.stato || "") && x.i < Q.p.length - 1).map((x) => `${x.y.nome} è ${x.y.stato} al ${x.i + 1}° posto`),
    ...Q.p.map((x) => gi[x.id]).filter((y) => y && !y.partite.length).map((y) => `${y.nome} non gioca in questa giornata`),
    ...Q.p.filter((x) => titolare(x.id)).map((x) => `${(gi[x.id] || {}).nome || "?"} è anche titolare: in panchina quel posto vale 0 (sistemalo qui o nel quintetto)`)];
  return av.length ? `<div style="margin-top:6px">${av.map((t) => `<div class="wa" style="font-size:12.5px">⚠️ ${E(t)}</div>`).join("")}</div>` : "";
}
function listaGiocatori(titolo, giocatori, scegli) {
  apriFoglio(titolo, `<div class="card">${giocatori.map((g) => `<div class="riga" data-id="${g.id}"><span class="mini">${foto(g, "av")}<span><b>${E(g.nome)}</b> ${statoTag(g.stato)}${g.nota ? ` <span class="tag dtd">${E(g.nota)}</span>` : ""}<br><span class="g">${E(g.ruolo || "")} · ${E(g.nba || "?")} · ${g.partite.length} partite${g.media !== null ? " · media " + virgola(g.media) : ""}</span></span></span></div>`).join("") || '<span class="g">Nessuno.</span>'}</div>`);
  $("#foglio-corpo").querySelectorAll("[data-id]").forEach((el) => el.onclick = () => { chiudiFoglio(); scegli(+el.dataset.id); });
}
// v9.4.20 (Luca 24/12: «nella selezione quintetto devono uscire quelli in panchina, così come anche viceversa, nel bot è
// così. Solo nelle squadre solo bot non vale»): come /quintetto e /panchina. Per le «solo bot» fa fede il quintetto nel
// bot, quindi un titolare non può stare in panchina: lì i panchinari non si scelgono nel quintetto e viceversa
function scegliRuolo(r) {
  if (Q.chiusa) return;                                 // v9.4.23: chiuso o squadra di un altro senza «Correggi da admin»
  const panca = new Set(Q.p.map((x) => x.id));
  const tutti = Q.d.giocatori.filter((g) => g.ruolo === r && !(Q.d.solo_bot && panca.has(g.id)));
  listaGiocatori(`Chi gioca da ${r}?`, tutti.map((g) => ({ ...g, nota: panca.has(g.id) ? "in panchina" : "" })), (id) => { Q.q[r] = id; disegnaGiornata(); });
}
function aggiungiPanchina() {
  if (Q.chiusa) return;
  const titolari = new Set(Object.values(Q.q).filter(Boolean)), gia = new Set(Q.p.map((x) => x.id));
  const tutti = Q.d.giocatori.filter((g) => !gia.has(g.id) && !(Q.d.solo_bot && titolari.has(g.id)));
  listaGiocatori("In panchina", tutti.map((g) => ({ ...g, nota: titolari.has(g.id) ? "titolare" : "" })), (id) => {
    const g = Q.d.giocatori.find((y) => y.id === id); Q.p.push({ id, testo: g.nome }); disegnaGiornata(); });
}
const mioTeam = () => S.io.squadra_id && S.io.squadra_id === Q.team;
async function mandaPanchina() {
  Q.modP = false;                                       // mandata: si torna alla vista in sola lettura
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

// v9.4.21 (Luca 24/12: «in giornata voglio poterle scorrere per recuperarle tutte con una cosa in alto per scorrere con
// bottoni destra e sinistra… le giornate vecchie con la stessa visualizzazione della home»): ◀ Giornata N ▶ in cima, e
// toccando «Giornata N» il menù di tutte (quella di quintetto e panchina in grassetto). La giornata di quintetto e
// panchina resta la schermata di sempre, con sotto la tua partita e «Le altre partite»; le passate come in Home; le
// future con la formazione di adesso, gli avvisi e un avviso prima di cambiare il quintetto (è uno solo: vale già per
// la prossima giornata)
const numeroQ = () => (Q.d && Q.d.giornata && Q.d.giornata.numero) || null;
const STATI_G = { convalidata: "convalidata", calcolata: "calcolata", in_corso: "in corso", da_giocare: "da giocare" };
async function navGiornate() {
  const box = $("#g-nav"); if (!box || !puo("louca", "giornata.vista")) return;
  if (!Q.giornate) { try { const r = await az("louca", "giornata.vista", {}); Q.giornate = r.giornate || []; Q.corrente = r.corrente; } catch (e) { return; } }
  const b = $("#g-nav"); if (!b || !Q.giornate.length) return;
  const nn = Q.giornate.map((g) => g.numero);
  const n = Q.num || numeroQ() || Q.corrente || nn[nn.length - 1], i = nn.indexOf(n);
  const prima = i > 0 ? nn[i - 1] : null, dopo = i >= 0 && i < nn.length - 1 ? nn[i + 1] : null;
  b.innerHTML = `<div class="navg"><button class="btn s" data-g="${prima || ""}" ${prima ? "" : "disabled"} aria-label="Giornata prima">◀</button>
    <button class="btn s menu-g" id="menu-g" aria-label="Scegli la giornata">Giornata ${n} ▾</button>
    <button class="btn s" data-g="${dopo || ""}" ${dopo ? "" : "disabled"} aria-label="Giornata dopo">▶</button></div>
    ${numeroQ() && n !== numeroQ() ? `<a class="torna-g" data-g="${numeroQ()}">↩ torna alla giornata ${numeroQ()} (quintetto e panchina)</a>` : ""}`;
  b.querySelectorAll("[data-g]").forEach((x) => x.onclick = () => { if (x.dataset.g) vaiGiornata(+x.dataset.g); });
  $("#menu-g").onclick = () => menuGiornate(n);
}
function menuGiornate(vista) {
  apriFoglio("Scegli la giornata", `<div class="card">${Q.giornate.map((g) => `<div class="riga ${g.numero === vista ? "su" : ""}" data-n="${g.numero}">
      <span class="mini">${g.numero === (numeroQ() || Q.corrente) ? `<b>Giornata ${g.numero} · adesso</b>` : `Giornata ${g.numero}`}</span>
      <span class="g">${ggmm(g.dal)}–${ggmm(g.al)} · ${STATI_G[g.stato] || ""}</span></div>`).join("")}</div>`);
  const fc = $("#foglio-corpo");
  fc.querySelectorAll("[data-n]").forEach((el) => el.onclick = () => { chiudiFoglio(); vaiGiornata(+el.dataset.n); });
  const su = fc.querySelector(".su"); if (su) su.scrollIntoView({ block: "center" });
}
// gli avvisi sulla formazione: ruoli vuoti, titolari che non giocano o sono Out, più una riga in più (la panchina)
function avvisiFormazione(d, q, extra) {
  const gi = Object.fromEntries(d.giocatori.map((g) => [g.id, g]));
  const vuoti = d.ruoli.filter((r) => !q[r]);
  const av = [...(vuoti.length ? [`Quintetto incompleto: manca ${vuoti.join(", ")}`] : []),
    ...d.ruoli.filter((r) => q[r] && gi[q[r]] && !gi[q[r]].partite.length).map((r) => `${gi[q[r]].nome} (${r}) non gioca in questa giornata`),
    ...d.ruoli.filter((r) => q[r] && gi[q[r]] && /out|susp/i.test(gi[q[r]].stato || "")).map((r) => `${gi[q[r]].nome} (${r}) è ${gi[q[r]].stato}`),
    ...(extra ? [extra] : [])];
  return av.length ? `<div class="cd urg"><div class="cdt"><b>⚠️ Da sistemare</b><span class="g">${av.length}</span></div>${av.map((t) => `<div class="wa" style="font-size:12.5px">${E(t)}</div>`).join("")}</div>` : "";
}
// sotto quintetto e panchina: la tua partita (come /partita, con la formazione di adesso) e le altre partite, chiuse
async function miaEAltre() {
  const n = numeroQ(); if (!n || !puo("louca", "giornata.vista") || Q.forza) return;
  let r; try { r = await az("louca", "giornata.vista", { numero: n, team_id: S.team }); } catch (e) { return; }
  const box = $("#g-mia"); if (!box || Q.num || numeroQ() !== n) return;
  const v = r.vista;
  if (Q.ctx && Q.ctx.in_corso) v.partite = [];                          // col live le partite sono già sopra
  else v.partite = v.partite.filter((x) => x.casa.id !== S.team && x.tras.id !== S.team);   // «le altre»: senza la tua
  box.innerHTML = htmlVista(v, "gm", "", "⚔️ La tua partita", true, v.partite.length ? "Le altre partite" : null);
  collegaVista(box, v, "gm");
}
async function giornataAltra() {                       // un'altra squadra da GM: la giornata di /partita, poi si scorre
  Q.d = null;
  try { const r = await az("louca", "giornata.vista", {}); Q.giornate = r.giornate || []; Q.corrente = r.corrente; } catch (e) { return errore(e); }
  if (!Q.corrente) { $("#corpo").innerHTML = '<div class="card">Nessuna giornata.</div>'; return; }
  const n = Q.vaiA || Q.corrente; Q.vaiA = null;
  vaiGiornata(n, true);
}
async function vaiGiornata(n, forzata) {
  if (n === numeroQ() && !forzata) { Q.num = null; return disegnaGiornata(); }
  Q.num = n;
  const c = $("#corpo");
  c.innerHTML = `${sceltaSquadra("sq-g", (v) => { S.team = v; vaiGiornata(n); })}<div id="g-nav"></div><div id="g-vista"><p class="g">Chiedo la giornata ${n} al bot…</p></div>`;
  navGiornate();
  let r, fq = null;
  try {
    r = await az("louca", "giornata.vista", { numero: n, team_id: S.team });
    if (r.vista.stato === "da_giocare" && puoFormazione()) fq = await az("ipa", "squadra.panchina", { team_id: S.team, numero: n }).catch(() => null);
  } catch (e) { const b = $("#g-vista"); if (b) b.innerHTML = `<p class="g">${E(e.message)}</p>`; return; }
  const box = $("#g-vista"); if (!box || Q.num !== n) return;
  GH.aperte[n] = GH.aperte[n] === undefined ? true : GH.aperte[n];       // in Giornata la lista delle partite si apre già
  let h = "";
  if (fq) h += cardFutura(fq, n);
  box.innerHTML = h + htmlVista(r.vista, "gv", r.vista.stato === "da_giocare" ? "formazione di adesso · può ancora cambiare" : "", "", true);
  collegaVista(box, r.vista, "gv");
  box.querySelectorAll("[data-rf]").forEach((a) => a.onclick = () => avvisoFutura(n, a.dataset.rf));
}
// una giornata futura: gli avvisi, il quintetto di adesso (toccare un ruolo chiede prima conferma), la panchina che non si
// manda ancora
function cardFutura(fq, n) {
  const gi = Object.fromEntries(fq.giocatori.map((g) => [g.id, g])), q = fq.quintetto || {};
  const pan = fq.panchina && fq.panchina.inviata ? `mandata ${ora(fq.panchina.inviata)}` : `La panchina della G${n} si manda quando si apre${fq.giornata && fq.giornata.prima_partita ? "" : ""}.`;
  return `${avvisiFormazione(fq, q, "")}
    <div class="card"><h3>Quintetto per la G${n}</h3><div class="q5">${fq.ruoli.map((r) => { const x = gi[q[r]];
      return `<a data-rf="${r}" class="${x && /out|susp/i.test(x.stato || "") ? "av" : ""}"><b>${r}</b>${x ? foto(x, "av faccia") + E(x.nome) : "—"}${x ? `<br><span class="g">${x.partite.length} p.</span>` : ""}</a>`; }).join("")}</div>
      <span class="g">Il quintetto è uno solo: quello di adesso, che vale dalla prossima giornata.</span></div>
    <div class="card"><h3>Panchina</h3><span class="g">${E(pan)}</span></div>`;
}
function avvisoFutura(n, r) {
  const attuale = numeroQ();
  const pc = Q.ctx && Q.ctx.panchina, chiuso = pc && !pc.aperta && !(Q.forza && admin());
  const daAdmin = admin() && !mioTeam();
  apriFoglio("⚠️ Giornata futura", `<div class="card"><p>Stai guardando la <b>G${n}</b>. Il quintetto è uno solo: ${attuale ? `lo cambi già per la <b>G${attuale}</b>` : "lo cambi per la prossima giornata"} e resta anche per la G${n} e le successive.</p>
    ${chiuso ? `<p class="ko">Adesso è chiuso (giornata in corso): ${pc.riapre ? "riapre " + ora(pc.riapre) : "riapre più tardi"}.</p><button class="btn s" id="af-no">Ok</button>`
      : `${daAdmin ? `<p class="wa">Non è la tua squadra: lo cambi da admin, a nome tuo (il bot avvisa il GM).</p>` : ""}
        <button class="btn" id="af-si">${daAdmin ? "🛠 Correggi da admin" : "Sì, cambio il quintetto"} (${E(r)})</button><button class="btn s" id="af-no">Annulla</button>`}</div>`);
  $("#af-no").onclick = chiudiFoglio;
  const si = $("#af-si"); if (si) si.onclick = () => { chiudiFoglio(); Q.num = null; if (daAdmin) Q.forza = true; disegnaGiornata(); scegliRuolo(r); };
}
