// v9.4.13 (Luca 23/12: «nella Dashboard mettici un reader builtin per i .md»): i file .md (e .txt) che mandano i bot
// (per esempio le liste troppo lunghe per un messaggio) si leggono qui: «📖 Leggi» sotto il file apre il testo
// impaginato. Lo impagina marked (marked.umd.js, v15, MIT) e lo ripulisce DOMPurify (purify.min.js, v3), copiati qui
// in static/ (niente CDN: la dashboard va anche senza internet); così nessun HTML del file arriva alla pagina.
(function () {
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  if (window.DOMPurify) {                  // i link si aprono fuori dalla dashboard
    window.DOMPurify.addHook("afterSanitizeAttributes", (n) => { if (n.tagName === "A") { n.setAttribute("target", "_blank"); n.setAttribute("rel", "noopener"); } });
  }
  window.markdownInHtml = (testo) => window.DOMPurify.sanitize(window.marked.parse(testo, { gfm: true, breaks: true }));
  const testoDi = (m) => new TextDecoder("utf-8").decode(Uint8Array.from(atob(m.dati), (c) => c.charCodeAt(0)));
  const leggibile = (m) => (m.tipo === "documento") && m.dati && !m.rimosso && (/\.(md|markdown|txt)$/i.test(m.nome || "") || /^text\//.test(m.mime || ""));
  function apri(m) {
    let el = document.getElementById("lettore");
    if (!el) {
      el = document.createElement("div"); el.id = "lettore"; el.className = "lettore";
      el.innerHTML = `<div class="lettore-dentro"><div class="lettore-testa"><b id="lettore-titolo"></b><span><button type="button" class="btn s" id="lettore-scarica">⬇ Scarica</button> <button type="button" class="btn s" id="lettore-chiudi">✕ Chiudi</button></span></div><div class="md" id="lettore-corpo"></div></div>`;
      document.body.appendChild(el);
      el.addEventListener("click", (e) => { if (e.target === el) el.hidden = true; });
      document.getElementById("lettore-chiudi").onclick = () => { el.hidden = true; };
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") el.hidden = true; });
    }
    const t = testoDi(m);
    document.getElementById("lettore-titolo").textContent = m.nome || "file";
    document.getElementById("lettore-corpo").innerHTML = /\.txt$/i.test(m.nome || "") ? `<pre>${esc(t)}</pre>` : window.markdownInHtml(t);
    document.getElementById("lettore-scarica").onclick = () => { if (window.scarica) window.scarica(m); };
    el.hidden = false; document.getElementById("lettore-corpo").scrollTop = 0;
  }
  window.leggiFile = apri;
  if (window.AZIONI_USCITA) window.AZIONI_USCITA.unshift({ id: "leggi", etichetta: "📖 Leggi", quando: leggibile, fa: apri });
})();
