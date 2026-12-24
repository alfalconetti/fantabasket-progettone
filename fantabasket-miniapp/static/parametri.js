// Mini app «Quasi Fanta» · parametri.js — gli argomenti dei comandi che li accettano (v9.4.17).
// Luca 24/12: «top quintetto e top giocatori accettano anche argomenti, li hai messi in lega in un posto dove si
// applicano solo a me… i comandi con degli argomenti di squadra comunque da qualche parte devono prenderli».
// Un comando di questo elenco lanciato senza argomenti (una voce, un chip) apre prima un foglio dove si sceglie
// (la squadra, la giornata, quanti…); con gli argomenti già scritti parte subito. Le tre barre hanno anche il campo libero.
//
// Ogni voce: [chiave, tipo, etichetta, opzioni]. Tipi: squadra (la mia o un'altra; «tutte» se il comando senza
// squadra vuol dire tutta la lega), giornata, numero, scelta (pill fisse), data (GG/MM), anno, giro, firmati.
// L'ordine delle voci è l'ordine degli argomenti del comando.

const PARAMETRI = {
  "louca /top": [["quali", "scelta", "Quali", { valori: [["", "1–20"], ["50", "1–50"], ["21 40", "21–40"], ["51 100", "51–100"]] }], ["firmati", "firmati", "Solo i firmati nella lega"]],
  "louca /top_quintetto": [["squadra", "squadra", "Squadra"]],
  "louca /top_storica": [["anno", "anno", "Stagione", { obbligatorio: true }], ["quali", "scelta", "Quali", { valori: [["", "1–20"], ["50", "1–50"], ["21 40", "21–40"]] }]],
  "louca /calendario": [["giornata", "giornata", "Giornata"], ["squadra", "squadra", "Squadra"]],
  "main /calendario": [["giornata", "giornata", "Giornata"], ["squadra", "squadra", "Squadra"]],
  "louca /notte": [["squadra", "squadra", "Squadra"], ["data", "data", "Notte (GG/MM, vuoto = quella in corso)"]],
  "louca /partita": [["squadra", "squadra", "Squadra"], ["giornata", "giornata", "Giornata", { prefisso: "G" }]],
  "louca /xpartita": [["squadra", "squadra", "Squadra"]],
  "louca /giornata": [["giornata", "giornata", "Giornata"]],
  "louca /live": [["giornata", "giornata", "Giornata"]],
  "main /genealogia_gm": [["squadra", "squadra", "Franchigia", { tutte: true }]],
  "main /pick": [["squadra", "squadra", "Squadra"], ["anno", "anno", "Anno", { futuro: true }], ["giro", "giro", "Giro"]],
  "main /pick_lega": [["anno", "anno", "Anno", { futuro: true }], ["giro", "giro", "Giro"]],
  "main /draft": [["anno", "anno", "Anno", { futuro: true }], ["giro", "giro", "Giro"]],
  "giochi /stats_giochi": [["squadra", "squadra", "Di chi"]],
  "ipa /stato": [["giornata", "giornata", "Giornata"]],
};

// il comando senza argomenti è nell'elenco? → le sue voci, se no null
function parametriDi(bot, testo) {
  const t = String(testo || "").trim();
  if (/\s/.test(t)) return null;                               // argomenti già scritti: parte subito
  return PARAMETRI[`${bot} ${t}`] || null;
}

const _P = { val: {} };
function _annoCorrente() { const g = S.ctx && S.ctx.stagione; return parseInt(g, 10) || new Date().getFullYear(); }

function _campoParametro([k, tipo, etichetta, o = {}]) {
  const v = _P.val[k];
  const pill = (val, testo) => `<a data-pk="${k}" data-pv="${E(val)}" class="${String(v ?? "") === String(val) ? "on" : ""}">${testo}</a>`;
  const lab = `<div class="sez0">${E(etichetta)}</div>`;
  if (tipo === "squadra") {
    const mia = S.io.squadra_id;
    const prima = o.tutte ? pill("", "Tutte") : mia ? pill("", "La mia") : "";
    return lab + `<div class="pills">${prima}${S.squadre.filter((t) => o.tutte || t.id !== mia).map((t) => pill(t.nome, E(t.nome))).join("")}</div>`;
  }
  if (tipo === "scelta") return lab + `<div class="pills">${o.valori.map(([val, testo]) => pill(val, E(testo))).join("")}</div>`;
  if (tipo === "firmati") return `<label class="riga" style="cursor:pointer"><span>${E(etichetta)}</span><input type="checkbox" data-pk="${k}" ${v ? "checked" : ""}></label>`;
  if (tipo === "giro") return lab + `<div class="pills">${pill("", "Entrambi")}${pill("1", "1° giro")}${pill("2", "2° giro")}</div>`;
  if (tipo === "anno") {
    const a = _annoCorrente(), anni = o.futuro ? [a, a + 1, a + 2, a + 3] : Array.from({ length: 12 }, (_, i) => a - 1 - i);
    return lab + `<div class="pills">${o.obbligatorio ? "" : pill("", "Attuale")}${anni.map((x) => pill(String(x), o.futuro ? String(x) : `${x}-${String(x + 1).slice(2)}`)).join("")}</div>`;
  }
  if (tipo === "giornata") return lab + `<input class="campo" inputmode="numeric" data-pk="${k}" placeholder="vuoto = quella in corso" value="${E(v ?? "")}">`;
  if (tipo === "data") return lab + `<input class="campo" data-pk="${k}" placeholder="es. 21/12" value="${E(v ?? "")}">`;
  return lab + `<input class="campo" data-pk="${k}" value="${E(v ?? "")}">`;
}

function _testoComando(cmd, voci) {
  const parti = [cmd];
  for (const [k, tipo, , o = {}] of voci) {
    let v = _P.val[k];
    if (tipo === "firmati") { if (v) parti.push("firmati"); continue; }
    v = String(v ?? "").trim();
    if (!v) continue;
    if (tipo === "giornata" && o.prefisso && /^\d+$/.test(v)) v = o.prefisso + v;
    parti.push(v);
  }
  return parti.join(" ");
}

// il foglio: sceglie e lancia (titolo = la voce toccata)
function chiediParametri(bot, cmd, titolo, descrizione) {
  const voci = PARAMETRI[`${bot} ${cmd}`];
  _P.val = {}; _P.mano = "";
  const disegnaP = () => {
    const testo = _testoComando(cmd, voci);
    const manca = voci.some(([k, , , o = {}]) => o.obbligatorio && !String(_P.val[k] ?? "").trim());
    apriFoglio(titolo || cmd, `<div class="card">${descrizione ? `<p class="g" style="margin:0 0 6px">${E(descrizione)}</p>` : ""}
      ${voci.map(_campoParametro).join("")}
      <div class="sez0">O scrivili tu</div><input class="campo" id="p-mano" placeholder="${E(cmd)} …" value="${E(_P.mano || "")}">
      <button class="btn" id="p-vai" ${manca && !_P.mano ? "disabled" : ""}>▶ ${E(_P.mano ? `${cmd} ${_P.mano}` : testo)}</button></div>`);
    const f = $("#foglio-corpo");
    f.querySelectorAll("a[data-pk]").forEach((a) => a.onclick = () => { _P.val[a.dataset.pk] = a.dataset.pv; disegnaP(); });
    f.querySelectorAll("input[data-pk]").forEach((i) => {
      i.oninput = () => { _P.val[i.dataset.pk] = i.type === "checkbox" ? i.checked : i.value; $("#p-vai").textContent = "▶ " + _testoComando(cmd, voci); };
      if (i.type === "checkbox") i.onchange = i.oninput;
    });
    const mano = $("#p-mano");
    mano.oninput = () => { _P.mano = mano.value.trim(); const b = $("#p-vai"); b.disabled = false;
      b.textContent = "▶ " + (_P.mano ? `${cmd} ${_P.mano}` : _testoComando(cmd, voci)); };
    $("#p-vai").onclick = () => lancia(bot, _P.mano ? `${cmd} ${_P.mano}` : _testoComando(cmd, voci), titolo);
  };
  disegnaP();
}

// la descrizione del comando dal bot (la stessa del menu «/»)
function descrizioneComando(bot, cmd) {
  const b = S.bot.find((x) => x.bot === bot);
  const x = b && b.comandi.find((y) => `/${y.nome}` === cmd);
  return x ? String(x.descrizione || "").replace(/[:\s]*\[.*$/, "") : "";      // senza la parte [ARGOMENTI]
}
