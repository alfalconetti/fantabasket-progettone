// v9.4.7 (Luca 23/12, «è possibile rendere le immagini zoomabili?»): tocchi un'immagine delle risposte e si apre a tutto
// schermo; due dita per ingrandire (fino a 6×), doppio tocco 2,5× o di nuovo 1×, un dito per spostarsi, rotella e
// doppio clic col mouse; ✕ o Esc per chiudere (Indietro di Telegram: core.js chiude prima la lente). Stesso file nella mini app e nella dashboard.
(function () {
  let el, img, s = 1, x = 0, y = 0, punti = new Map(), inizio = null, ultimoTocco = 0, ultimoTipo = "", aperta = 0;
  const tg = window.Telegram && window.Telegram.WebApp;
  const limita = () => {
    s = Math.min(6, Math.max(1, s));
    if (s === 1) { x = 0; y = 0; return; }
    const w = img.offsetWidth, h = img.offsetHeight;      // misure a 1× (v9.4.11: non quelle già trasformate)
    const mx = Math.max(0, (w * s - innerWidth) / 2), my = Math.max(0, (h * s - innerHeight) / 2);
    x = Math.min(mx, Math.max(-mx, x)); y = Math.min(my, Math.max(-my, y));
  };
  const applica = () => { limita(); img.style.transform = `translate(${x}px,${y}px) scale(${s})`; };
  const zoomSu = (fattore, cx, cy) => {            // ingrandisce tenendo fermo il punto (cx, cy)
    const prima = s; s = Math.min(6, Math.max(1, s * fattore)); const k = s / prima;
    x = (x - (cx - innerWidth / 2)) * k + (cx - innerWidth / 2);
    y = (y - (cy - innerHeight / 2)) * k + (cy - innerHeight / 2);
    applica();
  };
  function crea() {
    el = document.createElement("div"); el.className = "lente"; el.hidden = true;
    el.innerHTML = `<img alt=""><button class="lente-x" aria-label="Chiudi">✕</button><span class="lente-aiuto">due dita o doppio tocco per ingrandire</span>`;
    document.body.appendChild(el); img = el.querySelector("img");
    el.querySelector(".lente-x").onclick = chiudi;
    el.addEventListener("pointerdown", (e) => {
      if (e.target.closest(".lente-x")) return;
      el.setPointerCapture(e.pointerId); punti.set(e.pointerId, [e.clientX, e.clientY]); ultimoTipo = e.pointerType;
      const ora = Date.now();
      if (ora - aperta < 400) { ultimoTocco = 0; inizio = { s, x, y, p: [...punti.values()].map((q) => [...q]) }; return; }   // il 2° tocco del doppio tocco che l'ha aperta
      if (punti.size === 1 && e.pointerType !== "mouse" && ora - ultimoTocco < 300) {
        if (s > 1) { s = 1; applica(); } else zoomSu(2.5, e.clientX, e.clientY);
        ultimoTocco = 0;
      } else ultimoTocco = ora;
      inizio = { s, x, y, p: [...punti.values()].map((q) => [...q]) };
    });
    el.addEventListener("pointermove", (e) => {
      if (!punti.has(e.pointerId) || !inizio) return;
      punti.set(e.pointerId, [e.clientX, e.clientY]);
      const p = [...punti.values()];
      if (p.length >= 2 && inizio.p.length >= 2) {
        const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
        const c = [(p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2], c0 = [(inizio.p[0][0] + inizio.p[1][0]) / 2, (inizio.p[0][1] + inizio.p[1][1]) / 2];
        s = inizio.s; x = inizio.x + c[0] - c0[0]; y = inizio.y + c[1] - c0[1];
        zoomSu(d(p[0], p[1]) / Math.max(1, d(inizio.p[0], inizio.p[1])), c[0], c[1]);
      } else if (p.length === 1 && s > 1) {
        x = inizio.x + p[0][0] - inizio.p[0][0]; y = inizio.y + p[0][1] - inizio.p[0][1]; applica();
      }
    });
    const su = (e) => { punti.delete(e.pointerId); inizio = punti.size ? { s, x, y, p: [...punti.values()].map((q) => [...q]) } : null; };
    el.addEventListener("pointerup", su); el.addEventListener("pointercancel", su);
    el.addEventListener("wheel", (e) => { e.preventDefault(); zoomSu(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX, e.clientY); }, { passive: false });
    // v9.4.11 (Luca 23/12: «doppio tap sulle immagini la bugga»): sul telefono il browser manda anche un dblclick dopo
    // il doppio tocco, che rifaceva lo zoom al contrario; il dblclick vale solo col mouse
    el.addEventListener("dblclick", (e) => { e.preventDefault(); if (ultimoTipo !== "mouse") return; if (s > 1) { s = 1; applica(); } else zoomSu(2.5, e.clientX, e.clientY); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !el.hidden) chiudi(); });
  }
  function chiudi() {
    el.hidden = true; img.removeAttribute("src");
    if (tg) { try { tg.enableVerticalSwipes && tg.enableVerticalSwipes(); } catch (e) { /* vecchio Telegram */ } }
    if (window.lenteChiusa) window.lenteChiusa();
  }
  window.apriLente = function (src) {
    if (!el) crea();
    s = 1; x = 0; y = 0; punti.clear(); inizio = null;
    img.src = src; img.style.transform = ""; el.hidden = false; aperta = Date.now(); ultimoTocco = 0;
    // in Telegram: lo scorrimento verso il basso non chiude la mini app mentre si sposta l'immagine; Indietro chiude la lente
    if (tg) { try { tg.disableVerticalSwipes && tg.disableVerticalSwipes(); tg.BackButton.show(); } catch (e) { /* vecchio Telegram */ } }
  };
  window.lenteAperta = () => !!el && !el.hidden;
  window.chiudiLente = () => { if (el && !el.hidden) chiudi(); };
  // ogni immagine delle risposte (dentro .msg) si apre nella lente
  document.addEventListener("click", (e) => {
    const i = e.target.closest(".msg img");
    if (i && i.src) { e.preventDefault(); window.apriLente(i.src); }
  });
})();
