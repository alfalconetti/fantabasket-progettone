/* v9.4.10: tema scuro prima di disegnare (niente lampo bianco); di default quello del telefono o del computer.
   v9.4.17: in un file suo e non più dentro index.html, perché la Content-Security-Policy non lascia girare script inline. */
try { var t = localStorage.getItem("fb_dash_tema"); if (t === "scuro" || (!t && matchMedia("(prefers-color-scheme: dark)").matches)) document.documentElement.classList.add("scuro"); } catch (e) {}
