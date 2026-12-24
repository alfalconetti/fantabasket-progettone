// Mini app «Quasi Fanta» · lega.js — Lega (v9.4.9, Luca 23/12): classifica toccabile, playoff, draft, pick, Cup,
// le altre classifiche, tutti i comandi e la cronologia. Prende il posto di «Giocatori» in basso (la ricerca dei
// giocatori è la 🔎 in alto) e di quello che stava nel pannello delle tre barre.
// (script classico, caricato da index.html dopo core.js: condivide le variabili globali)

const LG = { vista: "classifica" };
function vistePossibiliLega() {
  if (S.io.ruolo === "ospite") return [["classifica", "Classifica"], ["conference", "Conference"]];
  return [["classifica", "Classifica"], ["conference", "Conference"], ["calendario", "Calendario"], ["playoff", "Playoff"], ["draft", "Draft"], ["pick", "Pick"], ["cup", "Cup"], ["strumenti", "Altro"]];
}
function testaLega() {
  return `<div class="seg seg-scorre">${vistePossibiliLega().map(([k, n]) => `<a data-lv="${k}" class="${LG.vista === k ? "on" : ""}">${n}</a>`).join("")}</div>`;
}
function collegaTestaLega(c) { c.querySelectorAll("[data-lv]").forEach((a) => a.onclick = () => { if (a.dataset.lv !== LG.vista) passo(); schermataLega(a.dataset.lv); }); }

async function schermataLega(vista) {
  if (vista) LG.vista = vista;
  if (!vistePossibiliLega().some(([k]) => k === LG.vista)) LG.vista = "classifica";
  disegnaSwitch();                                      // v9.4.22: lo switch della squadra c'è solo nel Calendario
  if (["playoff", "draft", "pick", "cup"].includes(LG.vista)) return schermataStagione(LG.vista);   // classifica e conference qui sotto
  const c = $("#corpo");
  if (LG.vista === "calendario") return schermataCalendario(c);
  if (LG.vista === "strumenti") return schermataStrumenti(c);
  const quale = LG.vista;
  c.innerHTML = testaLega() + `<p class="g">Chiedo la classifica al bot…</p>`; collegaTestaLega(c);
  let d; try { d = await az("louca", "lega.classifica"); } catch (e) { return errore(e); }
  if (S.tab !== "lega" || LG.vista !== quale) return;
  const tocca = S.io.ruolo !== "ospite";
  const tabella = (righe, conGen) => `<div class="card" style="padding:6px 0">
      <div class="clas testa"><span>#</span><span>Squadra</span><span>V-P</span><span>${conGen ? "Gen." : "Media"}</span></div>
      ${righe.map((r, i) => `<div class="clas ${r.id === S.io.squadra_id ? "mia" : ""} ${tocca ? "tocca" : ""}" data-t="${r.id}">
        <span class="g">${conGen ? i + 1 : r.pos}</span><span class="mini">${logo(r.id, nomeTeam(r.id), "logo s")}<b>${E(nomeTeam(r.id))}</b></span>
        <span>${r.w}-${r.l}</span><span>${conGen ? `${r.pos}ª` : virgola(r.media)}${tocca ? ' <i class="frec">›</i>' : ""}</span></div>`).join("")}</div>`;
  // v9.4.15 (Luca 23/12: «la classifica conference tra le opzioni in alto, sempre cliccabile»): la generale divisa per
  // conference (gli ex aequo come nella generale, come /classifica_conference); «Gen.» = posizione nella generale
  const conf = d.conference || {}, nomi = [...new Set(Object.values(conf))];
  const corpo = quale === "conference"
    ? (nomi.length ? nomi.map((n) => `<div class="sez">${E(n)}</div>${tabella(d.squadre.filter((r) => conf[r.id] === n), true)}`).join("")
      : `<div class="card">Le conference non sono configurate (config/divisions.json).</div>`)
    : tabella(d.squadre, false);
  c.innerHTML = testaLega() + corpo + `
    <p class="g" style="margin:2px 4px 10px">${d.giornate ? `Dopo ${d.giornate} giornate. ` : ""}${tocca ? "Tocca una squadra: si apre in Squadra." : ""}</p>
    <div class="chips">${chip("🖼 In immagine", "louca", quale === "conference" ? "/classifica_conference" : "/classifica")}${tocca ? chip("📈 Scenari", "louca", "/scenari") : ""}</div>`;
  collegaTestaLega(c); collegaChip(c);
  if (tocca) c.querySelectorAll(".clas[data-t]").forEach((el) => el.onclick = () => { passo(); S.team = el.dataset.t; vai("squadra", true); });
}

// le altre classifiche e gli strumenti (tutti i comandi e la cronologia sono nelle tre barre, sotto My Team e l'aspetto)
function schermataStrumenti(c) {
  const voci = [["⭐ Top giocatori", "louca", "/top"], ["🏅 Top quintetto", "louca", "/top_quintetto"], ["🍀 Fortuna del calendario", "louca", "/fortuna_calendario"],
    ["📅 Calendario", "main", "/calendario"], ["🧬 Genealogia dei GM", "main", "/genealogia_gm"], ["📊 Top di sempre", "louca", "/top_storica"]];
  c.innerHTML = testaLega() + `<div class="sez">Classifiche e strumenti</div>
    <div class="griglia2">${voci.map(([n, b, cmd]) => `<a class="az2" data-bot="${b}" data-c="${cmd}">${n}</a>`).join("")}</div>
    <p class="g" style="margin:8px 4px">Ogni voce la fa il bot e risponde qui; con 📲 la mandi nella tua chat.</p>`;
  collegaTestaLega(c); collegaChip(c);
}

// ── Aiuto (v9.4.9, Luca 23/12: «un ? che fa da help in alto a destra, a sinistra del nome»): una pagina per scheda,
//    corta; il ? apre subito quella della scheda dove sei, poi «Tutto l'aiuto» ─────────────────────────────────────────
const AIUTO_TAB = { home: "🏠 Home", squadra: "👕 Squadra", giornata: "🏀 Giornata", lega: "🏆 Lega", mercato: "🔁 Mercato", giochi: "🎲 Giochi",
  giocatori: "🔎 Cerca", gestione: "🛠 Gestione" };
const AIUTO = [
  ["🏠 Home", "La Home ti dice cosa fare adesso: il quintetto e la panchina da mandare prima della scadenza, il draft quando tocca a te, il tuo live durante la giornata (giocatore per giocatore) e il live di tutti. Le carte cambiano col momento della stagione."],
  ["👕 Squadra", "Il roster per ruolo con foto, cap libero e slot liberi in grande. Dal menu in alto guardi anche le altre squadre (registro e rinnovi solo della tua). Tocca un giocatore per la scheda: status degli ultimi 7 giorni, rendimento, carriera, confronti, e le azioni (trade, taglio, 10-day…). ✏️ accanto al nome: My Team, nomi e palette."],
  ["🏀 Giornata", "Quintetto e panchina della giornata: scegli i titolari e l'ordine dei panchinari, poi manda. Quando la giornata è iniziata sono solo da vedere (le correzioni le fanno gli admin). Sotto il live e le partite degli altri."],
  ["🏆 Lega", "La classifica di tutta la lega: tocca una squadra e si apre in Squadra. Poi Playoff, Draft, Pick, Quasi Cup e le altre classifiche (top, fortuna del calendario…). Tutti i comandi dei bot e la cronologia sono nelle tre barre in alto a sinistra."],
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

// v9.4.22 (Luca 24/12: «manca una sezione calendario in lega. Proprio calendario mette tutte le proprie partite, invece
// calendario in generale mette giornata per giornata»): «La squadra» (quella dello switch in alto) una riga per giornata,
// che apre la giornata in Giornata; «Tutta la lega» giornata per giornata, apribili, con le partite che aprono il foglio
LG.cal = "squadra";
async function schermataCalendario(c) {
  c.innerHTML = testaLega() + `<p class="g">Chiedo il calendario al bot…</p>`; collegaTestaLega(c);
  let d; try { d = await az("louca", "lega.calendario"); } catch (e) { return errore(e); }
  if (S.tab !== "lega" || LG.vista !== "calendario") return;
  const team = S.team || S.io.squadra_id;
  const seg = `<div class="seg" style="margin-bottom:8px"><a data-cal="squadra" class="${LG.cal === "squadra" ? "on" : ""}">La squadra</a><a data-cal="lega" class="${LG.cal === "lega" ? "on" : ""}">Tutta la lega</a></div>`;
  const STATO = { convalidata: "convalidata", calcolata: "calcolata", in_corso: "in corso", da_giocare: "da giocare" };
  let corpo;
  if (LG.cal === "squadra") {
    let v = 0, p = 0;
    const righe = d.giornate.map((g) => {
      const x = g.partite.find((y) => y.casa.id === team || y.tras.id === team);
      if (!x) return "";
      const casa = x.casa.id === team, avv = casa ? x.tras : x.casa, io = casa ? x.casa : x.tras;
      const fatta = (g.stato === "convalidata" || g.stato === "calcolata") && io.punti != null;
      const vinta = fatta && x.vince && (x.vince === "casa") === casa;
      if (fatta && g.stato === "convalidata") vinta ? v++ : p++;
      const esito = fatta ? `<span class="${vinta ? "ok" : "ko"}">${vinta ? "V" : "S"} ${virgola(io.punti)}–${virgola(avv.punti)}</span>`
        : g.numero === d.corrente ? "adesso · " + STATO[g.stato] : g.stato === "da_giocare" ? `dal ${ggmm(g.dal)}` : STATO[g.stato];
      return `<div class="riga cal ${g.numero === d.corrente ? "cur" : ""}" data-gn="${g.numero}"><b class="num">G${g.numero}</b>
        <span class="mini" style="flex:1">${casa ? "vs" : "@"} ${logo(avv.id, avv.nome, "logo s")}${E(avv.nome)}</span><span class="g">${esito} ›</span></div>`; }).join("");
    corpo = `<div class="card"><div class="cdt"><b>${logo(team, nomeTeam(team), "logo s")} ${E(nomeTeam(team))}</b><span class="g">${v}-${p} nelle convalidate</span></div>
      ${righe || '<span class="g">Nessuna partita in calendario.</span>'}<span class="g">Tocca una giornata: si apre in Giornata.</span></div>`;
  } else {
    if (d.corrente && GH.aperte[d.corrente] === undefined) GH.aperte[d.corrente] = true;   // quella di adesso già aperta
    corpo = d.giornate.map((g) => giornataApribile(g.numero, g.partite, g.stato === "convalidata" || g.stato === "calcolata",
      `${g.numero === d.corrente ? "<b>" : ""}G${g.numero} · ${ggmm(g.dal)}–${ggmm(g.al)}${g.numero === d.corrente ? "</b>" : ""} <span class="g" style="font-weight:400">${STATO[g.stato]}</span>`)).join("");
  }
  c.innerHTML = testaLega() + seg + corpo;
  collegaTestaLega(c);
  c.querySelectorAll("[data-cal]").forEach((a) => a.onclick = () => { LG.cal = a.dataset.cal; schermataCalendario(c); });
  c.querySelectorAll("[data-gn]").forEach((a) => a.onclick = () => { Q.vaiA = +a.dataset.gn; vai("giornata"); });
  c.querySelectorAll("[data-apri-g]").forEach((a) => a.onclick = () => { GH.aperte[a.dataset.apriG] = !GH.aperte[a.dataset.apriG]; giornateHomeDisegna(); });
  collegaGiornate(c);
  const cur = c.querySelector(".riga.cal.cur, [data-lista-g='" + d.corrente + "']");
  if (cur) cur.scrollIntoView({ block: "center" });
}
