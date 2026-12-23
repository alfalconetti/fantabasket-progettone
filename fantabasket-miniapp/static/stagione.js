// Mini app «Quasi Fanta» · stagione.js — Stagione: playoff, draft, pick, Quasi Cup, con l'immagine del bot nella pagina.
// (v9.4.4: app.js diviso in file per schermata; script classici, caricati in ordine da index.html, che
// condividono le variabili globali: core.js per primo, avvio.js per ultimo)

// ── Stagione: playoff, draft, pick, Quasi Cup (v9.4.1, Luca 23/12: «pannello playoff e draft»). L'immagine del bot
//    direttamente nella pagina, sotto le cose da fare in quel momento ─────────────────────────────────────────────
const ST = { vista: "playoff" };
async function schermataStagione(vista) {
  if (vista) ST.vista = vista;
  const c = $("#corpo"), l = (await contesto(true).catch(() => null) || {}).lega || {};
  const viste = [["playoff", "🏆 Playoff"], ["draft", "🎯 Draft"], ["pick", "🗂 Pick"], ["cup", "🥇 Cup"]];
  const anno = new Date().getMonth() >= 6 ? new Date().getFullYear() + 1 : new Date().getFullYear();
  const pezzi = {
    playoff: { cmd: ["louca", "/playoff"], chips: [["Scenari", "louca", "/scenari"], ["Conference", "louca", "/classifica_conference"], ["Classifica", "louca", "/classifica"],
               ...(admin() ? [["Calendario playoff", "louca", "/calendario_playoff"]] : [])], nota: "Prima dei playoff: il tabellone se la stagione finisse oggi." },
    draft: { cmd: ["main", "/draft"], chips: [["2° giro", "main", `/draft ${anno} 2`], ["Tutte le pick", "main", `/pick_lega ${anno}`], ["Le mie pick", "main", "/pick"],
             ...(admin() ? [["Lottery", "main", "/lottery_stato"], ["Controllo cap", "main", "/draft_controllo"]] : [])],
             nota: l.draft ? "" : `Il tabellone del draft ${anno}.` },
    pick: { cmd: ["main", "/pick_lega"], chips: [["1° giro " + anno, "main", `/pick_lega ${anno} 1`], ["2° giro " + anno, "main", `/pick_lega ${anno} 2`], ["Le mie", "main", "/pick"]], nota: "" },
    cup: { cmd: ["main", "/quasi_cup"], chips: [["Giornata Q1", "louca", "/giornata Q1"], ["Giornata Q2", "louca", "/giornata Q2"]], nota: "" },
  }[ST.vista];
  c.innerHTML = `<a class="g" id="st-home" style="cursor:pointer;display:block;margin:0 2px 6px">← Home</a><div class="seg">${viste.map(([k, n]) => `<a data-v="${k}" class="${ST.vista === k ? "on" : ""}">${n}</a>`).join("")}</div>
    ${ST.vista === "draft" && l.draft ? `<div class="cd ${l.draft.tocca_a_te ? "urg" : ""}"><div class="cdt"><b>🎯 ${l.draft.tocca_a_te ? "Tocca a te" : "Sceglie " + E(l.draft.nome_chi)}</b><span class="g">${E(l.draft.scelta)}</span></div>
      ${l.draft.tocca_a_te ? (l.draft.stato === "proposta" ? `<span class="g">Hai proposto «${E(l.draft.proposto)}»: aspetta gli admin.</span>`
        : `<span class="g">Il nome com'è, anche se non è ancora nel database: lo approvano gli admin (/scelgo).</span>
           <input class="campo" id="sc-nome" placeholder="Nome e cognome"><button class="btn" id="scelgo">Manda la scelta</button>`) : ""}</div>` : ""}
    ${pezzi.nota ? `<p class="g" style="margin:0 2px 6px">${E(pezzi.nota)}</p>` : ""}
    <div class="chips" style="margin-bottom:8px">${pezzi.chips.map(([n, b, cmd]) => chip(n, b, cmd)).join("")}</div>
    <div id="st-img"><p class="g">Chiedo l'immagine al bot…</p></div>`;
  c.querySelectorAll(".seg a").forEach((a) => a.onclick = () => schermataStagione(a.dataset.v));
  $("#st-home").onclick = () => vai("home");
  collegaChip(c);
  const sc = $("#scelgo"); if (sc) sc.onclick = () => { const n = $("#sc-nome").value.trim(); if (n) lancia("main", `/scelgo ${n}`, "Draft"); };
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
