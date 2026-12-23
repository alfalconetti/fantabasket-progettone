// Mini app «Quasi Fanta» · altro.js — Altro: tutti i comandi (l'1 a 1 coi bot) e la cronologia.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Altro: tutti i comandi (l'1 a 1 coi bot) e la cronologia ─────────────────────────────────────────────────────
const A = { vista: "comandi", filtro: "", completo: false };
// v9.4.9 (Luca 23/12): nelle tre barre solo My Team e «Tu e l'aspetto» (l'aiuto è il ? in alto); Playoff, Draft, Pick, Cup sono in Lega, e
// da Lega → Altro si aprono qui tutti i comandi e la cronologia (A.completo)
function schermataAltro() {
  const c = $("#cassetto-corpo");
  const vai2 = (f) => () => { chiudiCassetto(); f(); };
  const voci = [...(S.io.squadra_id && S.io.ruolo !== "ospite" ? [["✏️ My Team", "La tua squadra: nomi e palette", () => schermataMyTeam(S.io.squadra_id)]] : []),
    ["🎨 Tu e l'aspetto", "Veste da cui agisci e colore della mini app", sceltaVeste]];
  const azioniSc = voci.map((v) => v[2]);
  const menu = `<div class="card">${voci.map(([n, sotto], i) => `<div class="riga" data-sc="${i}"><span><b>${n}</b><br><span class="g">${sotto}</span></span><span class="g">›</span></div>`).join("")}</div>`;
  if (!A.completo) {
    c.innerHTML = menu + (S.io.ruolo === "ospite" ? "" : `<p class="g" style="margin:8px 4px">Playoff, draft, pick, Cup, classifiche, tutti i comandi e la cronologia sono in 🏆 Lega.</p>`);
    c.querySelectorAll("[data-sc]").forEach((a) => a.onclick = vai2(azioniSc[+a.dataset.sc]));
    return;
  }
  const testa = `<div class="seg"><a data-v="comandi" class="${A.vista === "comandi" ? "on" : ""}">Tutti i comandi</a><a data-v="cronologia" class="${A.vista === "cronologia" ? "on" : ""}">Cronologia</a></div>`;
  if (A.vista === "cronologia") return schermataCronologia(testa, azioniSc);
  const tot = S.bot.reduce((n, b) => n + b.comandi.length, 0), f = A.filtro.toLowerCase().replace(/^\//, "");
  c.innerHTML = testa + `<input class="cerca" id="cerca" placeholder="🔍 Cerca tra ${tot} comandi…" value="${E(A.filtro)}">` + S.bot.map((b) => {
    const cc = b.comandi.filter((x) => !f || x.nome.includes(f) || (x.descrizione || "").toLowerCase().includes(f));
    if (!cc.length) return "";
    return `<div class="sez">${E(b.nome)} <span class="g">${cc.length}${b.vivo ? "" : " · spento"}</span></div><div class="card">${cc.map((x) =>
      `<div class="riga" data-b="${b.bot}" data-n="${E(x.nome)}"><span><b>/${E(x.nome)}</b>${x.livello !== "gm" ? `<span class="lv ${x.livello}">${x.livello}</span>` : ""}<br><span class="g">${E(x.descrizione)}</span></span></div>`).join("")}</div>`;
  }).join("");
  c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => { A.vista = a.dataset.v; schermataAltro(); });
  c.querySelectorAll("[data-sc]").forEach((a) => a.onclick = vai2(azioniSc[+a.dataset.sc]));
  const cerca = $("#cerca");
  cerca.oninput = () => { A.filtro = cerca.value; schermataAltro(); const x = $("#cerca"); x.focus(); x.setSelectionRange(x.value.length, x.value.length); };
  c.querySelectorAll("[data-n]").forEach((el) => el.onclick = () => {
    const b = S.bot.find((x) => x.bot === el.dataset.b), x = b.comandi.find((y) => y.nome === el.dataset.n);
    chiudiCassetto();
    apriFoglio(`/${x.nome}`, `<div class="card"><span class="g">${E(b.nome)} · ${E(x.descrizione)}</span>
      <input class="campo" id="argomenti" style="margin-top:10px" placeholder="Argomenti (facoltativi)"><button class="btn" id="vai">▶ Esegui</button></div>`);
    $("#vai").onclick = () => lancia(b.bot, `/${x.nome} ${$("#argomenti").value}`.trim());
  });
}
async function schermataCronologia(testa, azioniSc) {
  const c = $("#cassetto-corpo");
  const rr = await api("/api/cronologia").catch(() => []);
  const nomi = Object.fromEntries(S.bot.map((b) => [b.bot, b.nome]));
  c.innerHTML = testa + `<div class="card">${rr.map((r) => `<div class="riga" data-id="${r.id}"><span><b>${E(r.tipo === "bottone" ? "bottone" : r.testo)}</b><br>
    <span class="g">${E(nomi[r.bot] || r.bot)} · ${{ attesa: "in coda", in_corso: "in corso", fatta: "fatto", errore: "errore", scaduta: "scaduta" }[r.stato]} · ${ora(r.creata)}</span></span></div>`).join("") || '<span class="g">Ancora niente.</span>'}</div>`;
  c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => { A.vista = a.dataset.v; schermataAltro(); });
  c.querySelectorAll("[data-sc]").forEach((a) => a.onclick = () => { chiudiCassetto(); azioniSc[+a.dataset.sc](); });
  c.querySelectorAll("[data-id]").forEach((el) => el.onclick = async () => {
    chiudiCassetto();
    const r = await api(`/api/richiesta/${el.dataset.id}`);
    S.conv = []; S.bot_conv = r.bot; applica(r.uscite || [], r.id); if (r.errore) S.conv.push({ tipo: "erroremsg", testo: r.errore });
    apriFoglio(r.testo || "Risposta", `<div id="uscite"></div>`); disegna();
  });
}
