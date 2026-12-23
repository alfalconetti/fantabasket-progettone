// Mini app «Quasi Fanta» · altro.js — Altro: tutti i comandi (l'1 a 1 coi bot) e la cronologia.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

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
