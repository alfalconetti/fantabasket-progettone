// Mini app «Quasi Fanta» · aste.js — le aste live, FA e RFA (v9.4.17).
// Luca 24/12: «in mercato molto importante una sezione delle aste live, bella in evidenza e che apre proprio una
// schermata diversa dedicata… e che sia pronta anche per le aste RFA».
// I dati li dà il bot principale (aste.live, solo lettura). Offrire, seguire e pareggiare passano dal bot aste con i
// suoi comandi e bottoni: /start offri_ID (la stessa offerta del bottone sul canale), /watch ID, pareggio:ID:si|no.

const AS = { d: null, vista: "FA", timer: null, preso: 0 };

async function caricaAste(forza) {
  if (!forza && AS.d && Date.now() - AS.preso < 15000) return AS.d;
  AS.d = await az("main", "aste.live"); AS.preso = Date.now();
  return AS.d;
}

// quanto manca, da un ISO: «1h 05m», «12m», «finita»
function mancaA(iso) {
  if (!iso) return { t: "—", urg: false };
  const s = Math.floor((new Date(iso) - Date.now()) / 1000);
  if (s <= 0) return { t: "in chiusura", urg: true };
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return { t: h ? `${h}h ${String(m).padStart(2, "0")}m` : `${m}m ${String(s % 60).padStart(2, "0")}s`, urg: s < 3600 };
}
const soldi = (a) => a.offerta != null ? `${a.offerta}M${a.anni ? ` × ${a.anni}` : ""}` : "—";
const TUO = { vinci: "stai vincendo", superato: "superato", pareggio: "tocca a te pareggiare" };

// la carta in cima a Mercato
async function asteInEvidenza() {
  const box = $("#aste-evid");
  if (!box || S.io.ruolo === "ospite") return;
  let d;
  try { d = await caricaAste(); } catch (e) { return; }
  const aste = d.aste || [];
  const nFA = aste.filter((a) => a.tipo === "FA").length, nRFA = aste.length - nFA;
  if (!$("#aste-evid")) return;
  box.innerHTML = `<div class="evid" id="aste-apri"><div class="cdt"><b style="font-size:17px">🔨 Aste live</b><span class="g">${aste.length ? `${nFA} FA · ${nRFA} RFA` : "nessuna in corso"}</span></div>
    ${aste.slice(0, 3).map((a) => { const m = mancaA(a.fine); return `<div class="riga" style="cursor:inherit"><span>${a.tipo === "RFA" ? "⚖️ " : ""}${E(a.giocatore)} <span class="g">· ${E(a.tuo === "vinci" ? "tu" : a.guida_nome || (a.tipo === "RFA" ? `RFA di ${a.proprietario_nome || "?"}` : "base"))}</span></span>
      <span class="n">${soldi(a)} · ${m.t}</span></div>`; }).join("")}
    <a class="btn" style="margin-top:10px">${aste.length ? "Apri le aste live ›" : "Guarda le aste ›"}</a></div>`;
  $("#aste-apri").onclick = () => vai("aste");
}

// la schermata
async function schermataAste() {
  const c = $("#corpo");
  if (!AS.d) c.innerHTML = '<p class="g">Chiedo le aste al bot…</p>';
  try { await caricaAste(true); } catch (e) { c.innerHTML = `<p class="g">${E(e.message)}</p>`; return; }
  disegnaAste();
  clearInterval(AS.timer);
  let giri = 0;
  AS.timer = setInterval(async () => {                         // il conto alla rovescia ogni secondo, i dati ogni 20
    if (S.tab !== "aste") { clearInterval(AS.timer); return; }
    if (++giri % 20 === 0) { try { await caricaAste(true); } catch (e) { /* resta quello di prima */ } disegnaAste(); return; }
    document.querySelectorAll("[data-fine]").forEach((x) => { const m = mancaA(x.dataset.fine); x.textContent = m.t; x.classList.toggle("urg", m.urg); });
  }, 1000);
}

function disegnaAste() {
  const c = $("#corpo"), aste = AS.d.aste || [];
  const gruppi = { FA: aste.filter((a) => a.tipo === "FA"), RFA: aste.filter((a) => a.tipo === "RFA"), seguite: aste.filter((a) => a.seguita || a.tuo) };
  const lista = gruppi[AS.vista] || [];
  const carta = (a) => {
    const m = mancaA(a.fine), rfa = a.tipo === "RFA", par = a.stato === "PAREGGIO";
    const stato = a.tuo ? `<span class="sa ${a.tuo}">${TUO[a.tuo]}</span>` : rfa ? '<span class="sa rfa">RFA</span>' : a.offerte ? "" : '<span class="sa">nessuna offerta</span>';
    const chi = a.guida_nome ? `${E(a.guida_nome)}${a.tuo === "vinci" ? " (tu)" : ""} · ${a.offerte} ${a.offerte === 1 ? "offerta" : "offerte"}` : "base d'asta";
    const quando = par ? `per pareggiare (${AS.d.ore_pareggio}h)` : rfa ? `poi ${AS.d.ore_pareggio}h per pareggiare` : `chiude ${AS.d.ore_asta}h dopo l'ultimo rilancio`;
    const bott = par
      ? (a.tuo === "pareggio" ? `<div class="due-b" style="grid-template-columns:1fr 1fr"><a class="btn" data-par="${a.id}:si" data-n="${E(a.giocatore)}">✋ Pareggia</a><a class="btn s" data-par="${a.id}:no" data-n="${E(a.giocatore)}">Lascialo andare</a></div>`
        : `<p class="g" style="margin:8px 0 0">Asta finita: decide ${E(a.proprietario_nome || "il proprietario")}</p>`)
      : `<div class="due-b"><a class="btn ${a.tuo === "vinci" ? "s" : ""}" data-offri="${a.id}" data-n="${E(a.giocatore)}">💰 ${a.offerte ? "Rilancia" : "Offri"}</a>
         <a class="btn s" data-segui="${a.id}" data-n="${E(a.giocatore)}">👀 ${a.seguita ? "Seguita" : "Segui"}</a></div>`;
    return `<div class="asta ${rfa ? "rfa" : ""}"><div class="t">${a.espn_id ? foto({ espn_id: a.espn_id, nome: a.giocatore }, "av") : `<span class="av"><i>${E(iniziali(a.giocatore))}</i></span>`}
        <div style="flex:1"><b>${E(a.giocatore)}</b>${rfa && a.proprietario_nome ? `<br><span class="g">⚖️ diritto di pareggio: ${E(a.proprietario_nome)}${a.vecchio ? ` · era ${a.vecchio}M` : ""}</span>` : ""}</div>${stato}</div>
      <div style="display:flex;justify-content:space-between;align-items:end;margin-top:8px;gap:8px"><div><span class="big">${soldi(a)}</span><br><span class="g">${chi}</span></div>
        <div style="text-align:right"><span class="tempo ${m.urg ? "urg" : ""}" data-fine="${E(a.fine || "")}">${m.t}</span><br><span class="g">${quando}</span></div></div>${bott}</div>`;
  };
  c.innerHTML = `<div class="seg">${[["FA", "Free agency"], ["RFA", "RFA"], ["seguite", "Le mie"]].map(([k, n]) => `<a data-av="${k}" class="${AS.vista === k ? "on" : ""}">${n} · ${gruppi[k].length}</a>`).join("")}</div>
    ${lista.map(carta).join("") || `<div class="card"><span class="g">${AS.vista === "RFA" ? "Nessuna asta RFA in corso: si aprono da sole per i giocatori dichiarati, nella fase RFA." : AS.vista === "seguite" ? "Nessuna asta che segui o dove hai offerto." : "Nessuna asta di free agency in corso."}</span></div>`}
    <div class="chips" style="margin:4px 0 10px">${chip("📋 Free agent", "aste", "/lista_fa")}${chip("💼 Il mio cap", "aste", "/me")}${chip("🗂 Tutte (testo)", "aste", "/offri")}</div>
    <p class="g" style="margin:0 4px">Offerte, rilanci e pareggi li fa il bot aste, con le sue conferme (cap, slot, anni). Si aggiorna da sola.</p>`;
  c.querySelectorAll("[data-av]").forEach((a) => a.onclick = () => { AS.vista = a.dataset.av; disegnaAste(); });
  c.querySelectorAll("[data-offri]").forEach((b) => b.onclick = () => lancia("aste", `/start offri_${b.dataset.offri}`, `Offerta · ${b.dataset.n}`));
  c.querySelectorAll("[data-segui]").forEach((b) => b.onclick = () => lancia("aste", `/watch ${b.dataset.segui}`, `Segui · ${b.dataset.n}`));
  c.querySelectorAll("[data-par]").forEach((b) => b.onclick = async () => {
    apriRisposta(`Pareggio · ${b.dataset.n}`, "aste");
    await sequenza("aste", [{ tipo: "bottone", data: `pareggio:${b.dataset.par}` }]);
  });
  collegaChip(c);
}
