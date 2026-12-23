// Mini app «Quasi Fanta» · lega.js — Lega (v9.4.9, Luca 23/12): classifica toccabile, playoff, draft, pick, Cup,
// le altre classifiche, tutti i comandi e la cronologia. Prende il posto di «Giocatori» in basso (la ricerca dei
// giocatori è la 🔎 in alto) e di quello che stava nel pannello delle tre barre.
// (script classico, caricato da index.html dopo core.js: condivide le variabili globali)

const LG = { vista: "classifica" };
function vistePossibiliLega() {
  if (S.io.ruolo === "ospite") return [["classifica", "Classifica"]];
  return [["classifica", "Classifica"], ["playoff", "Playoff"], ["draft", "Draft"], ["pick", "Pick"], ["cup", "Cup"], ["strumenti", "Altro"]];
}
function testaLega() {
  return `<div class="seg seg-scorre">${vistePossibiliLega().map(([k, n]) => `<a data-lv="${k}" class="${LG.vista === k ? "on" : ""}">${n}</a>`).join("")}</div>`;
}
function collegaTestaLega(c) { c.querySelectorAll("[data-lv]").forEach((a) => a.onclick = () => { if (a.dataset.lv !== LG.vista) passo(); schermataLega(a.dataset.lv); }); }

async function schermataLega(vista) {
  if (vista) LG.vista = vista;
  if (!vistePossibiliLega().some(([k]) => k === LG.vista)) LG.vista = "classifica";
  if (["playoff", "draft", "pick", "cup"].includes(LG.vista)) return schermataStagione(LG.vista);
  const c = $("#corpo");
  if (LG.vista === "strumenti") return schermataStrumenti(c);
  c.innerHTML = testaLega() + `<p class="g">Chiedo la classifica al bot…</p>`; collegaTestaLega(c);
  let d; try { d = await az("louca", "lega.classifica"); } catch (e) { return errore(e); }
  if (S.tab !== "lega" || LG.vista !== "classifica") return;
  const tocca = S.io.ruolo !== "ospite";
  c.innerHTML = testaLega() + `<div class="card" style="padding:6px 0">
      <div class="clas testa"><span>#</span><span>Squadra</span><span>V-P</span><span>Media</span></div>
      ${d.squadre.map((r) => `<div class="clas ${r.id === S.io.squadra_id ? "mia" : ""} ${tocca ? "tocca" : ""}" data-t="${r.id}">
        <span class="g">${r.pos}</span><span class="mini">${logo(r.id, nomeTeam(r.id), "logo s")}<b>${E(nomeTeam(r.id))}</b></span>
        <span>${r.w}-${r.l}</span><span>${virgola(r.media)}${tocca ? ' <i class="frec">›</i>' : ""}</span></div>`).join("")}</div>
    <p class="g" style="margin:2px 4px 10px">${d.giornate ? `Dopo ${d.giornate} giornate. ` : ""}${tocca ? "Tocca una squadra: si apre in Squadra." : ""}</p>
    <div class="chips">${chip("🏆 Conference", "louca", "/classifica_conference")}${chip("🖼 Classifica in immagine", "louca", "/classifica")}${tocca ? chip("📈 Scenari", "louca", "/scenari") : ""}</div>`;
  collegaTestaLega(c); collegaChip(c);
  if (tocca) c.querySelectorAll(".clas[data-t]").forEach((el) => el.onclick = () => { passo(); S.team = el.dataset.t; vai("squadra", true); });
}

// le altre classifiche e gli strumenti; poi tutti i comandi (l'1 a 1 coi bot) e la cronologia, che erano nelle tre barre
function schermataStrumenti(c) {
  const voci = [["⭐ Top giocatori", "louca", "/top"], ["🏅 Top quintetto", "louca", "/top_quintetto"], ["🍀 Fortuna del calendario", "louca", "/fortuna_calendario"],
    ["📅 Calendario", "main", "/calendario"], ["🧬 Genealogia dei GM", "main", "/genealogia_gm"], ["📊 Top di sempre", "louca", "/top_storica"]];
  c.innerHTML = testaLega() + `<div class="sez">Classifiche e strumenti</div>
    <div class="griglia2">${voci.map(([n, b, cmd]) => `<a class="az2" data-bot="${b}" data-c="${cmd}">${n}</a>`).join("")}</div>
    <div class="sez">Tutto il resto</div>
    <div class="griglia2"><a class="az2" id="lg-comandi">⌨️ Tutti i comandi</a><a class="az2" id="lg-crono">🕘 Cronologia</a></div>
    <p class="g" style="margin:8px 4px">Ogni voce la fa il bot e risponde qui; con 📲 la mandi nella tua chat.</p>`;
  collegaTestaLega(c); collegaChip(c);
  $("#lg-comandi").onclick = () => { A.vista = "comandi"; apriCassetto(true); };
  $("#lg-crono").onclick = () => { A.vista = "cronologia"; apriCassetto(true); };
}

// ── Aiuto (v9.4.9, Luca 23/12: «un ? che fa da help in alto a destra, a sinistra del nome»): una pagina per scheda,
//    corta; il ? apre subito quella della scheda dove sei, poi «Tutto l'aiuto» ─────────────────────────────────────────
const AIUTO_TAB = { home: "🏠 Home", squadra: "👕 Squadra", giornata: "🏀 Giornata", lega: "🏆 Lega", mercato: "🔁 Mercato", giochi: "🎲 Giochi",
  giocatori: "🔎 Cerca", gestione: "🛠 Gestione" };
const AIUTO = [
  ["🏠 Home", "La Home ti dice cosa fare adesso: il quintetto e la panchina da mandare prima della scadenza, il draft quando tocca a te, il tuo live durante la giornata (giocatore per giocatore) e il live di tutti. Le carte cambiano col momento della stagione."],
  ["👕 Squadra", "Il roster per ruolo con foto, cap libero e slot liberi in grande. Dal menu in alto guardi anche le altre squadre (registro e rinnovi solo della tua). Tocca un giocatore per la scheda: status degli ultimi 7 giorni, rendimento, carriera, confronti, e le azioni (trade, taglio, 10-day…). ✏️ accanto al nome: My Team, nomi e palette."],
  ["🏀 Giornata", "Quintetto e panchina della giornata: scegli i titolari e l'ordine dei panchinari, poi manda. Quando la giornata è iniziata sono solo da vedere (le correzioni le fanno gli admin). Sotto il live e le partite degli altri."],
  ["🏆 Lega", "La classifica di tutta la lega: tocca una squadra e si apre in Squadra. Poi Playoff, Draft, Pick, Quasi Cup, le altre classifiche (top, fortuna del calendario…), tutti i comandi dei bot e la cronologia delle tue richieste."],
  ["🔁 Mercato", "La trade fino a 4 squadre: scegli le squadre, poi per ogni pezzo «→ a chi». Cap, slot e problemi di tutte si aggiornano mentre la costruisci; alla fine la manda il bot, con le sue conferme. 🔎 per cercare un giocatore."],
  ["🎲 Giochi", "Il saldo di QF Games, Higher or lower e Indovina, le classifiche; il Totofantabasket (1 o 2 per ogni partita) e la schedina (tocchi le quote, il bot controlla quota e vincita). Si gioca prima che inizi la giornata."],
  ["🔎 Cerca", "La lente in alto cerca tra tutti i giocatori coi filtri di /giocatori: ruolo, free agent o firmati, media, minuti, partite, squadra NBA e del fantabasket…"],
  ["🖼 Immagini", "Tocca un'immagine per aprirla a tutto schermo: due dita o doppio tocco per ingrandire, un dito per spostarti. 📲 la manda nella tua chat col bot."],
  ["🎨 Veste e colore", "In alto a destra (o nelle tre barre, «Tu e l'aspetto»): chi è admin o Dev sceglie da quale veste agire, e tutti il colore della mini app. Cambiare veste ricarica la pagina. I bot ti riconoscono sempre coi tuoi permessi veri."],
];
const AIUTO_ADMIN = [["🛠 Gestione", "Pannello admin (le voci di /admin_menu), Quintetti e panchine di tutte le squadre, Calcolo e convalida. «Correggi da admin» in Giornata cambia quintetto o panchina della giornata in corso; ✖ per chiuderla senza mandare niente."],
  ["🔍 Controllo Yahoo", "Gestione → Yahoo: una squadra alla volta, «✅ Uguale a Yahoo» la segna e passa alla prossima subito; «✏️ Correggi» per cambiare un ruolo. È /controllo_quintetto, con registro, canale log e avviso al GM."]];
function apriAiuto(tab) {
  const voci = [...AIUTO, ...(admin() ? AIUTO_ADMIN : [])].filter(([n]) => S.io.ruolo !== "ospite" || /Home|Giochi|Lega|Immagini/.test(n));
  const qui = voci.find(([n]) => n === AIUTO_TAB[tab]);
  if (qui) return apriVoceAiuto(qui);
  apriFoglio("Aiuto", `<div class="card">${voci.map(([n], i) => `<div class="riga" data-a="${i}"><span><b>${n}</b></span><span class="g">›</span></div>`).join("")}</div>
    <p class="g" style="margin:6px 4px">Le guide complete sono nei bot: /guida.</p>`);
  $("#foglio-corpo").querySelectorAll("[data-a]").forEach((el) => el.onclick = () => apriVoceAiuto(voci[+el.dataset.a]));
}
function apriVoceAiuto([n, t]) {
  apriFoglio(n, `<div class="card" style="line-height:1.5">${E(t)}</div><button class="btn s" id="aiuto-su">Tutto l'aiuto</button>`);
  $("#aiuto-su").onclick = () => apriAiuto();
}
