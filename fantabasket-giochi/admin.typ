// QF Games · le giocate per gli admin (v8.26.0, Luca 14/12: «le vorrei vedere anche come immagini, migliora la UI»;
// mockup approvato). Dati da admin_giochi.dati_riepilogo («riepilogo»: la giornata, una riga per persona, i più
// giocati) e admin_giochi.dati_persona («persona»: le sue schedine come biglietti e le sue colonne affiancate).
#let dati = json(bytes(sys.inputs.dati))
#let rosso = rgb("#D7182A")
#let rosso_scuro = rgb("#8E0E1B")
#let rosa = rgb("#FBEEF0")
#let verde = rgb("#1E9E57")
#let grigio = luma(120)
#set page(width: 150mm, height: auto, margin: 5mm, fill: luma(246))
#set text(font: ("Liberation Sans", "Noto Color Emoji"), size: 9.5pt)
#set block(spacing: 0pt)
#set par(spacing: 0.4em)

#let sezione(t) = pad(x: 10pt, top: 8pt, bottom: 3pt, text(fill: rosso_scuro, weight: "bold", size: 8pt, tracking: 0.4pt)[#upper(t)])
#let riga = line(length: 100%, stroke: 0.4pt + luma(228))
#let nota(t) = pad(x: 10pt, top: 4pt, bottom: 8pt, text(fill: grigio, size: 8pt)[#t])
#let timbri = (aperta: (luma(110), "APERTA"), vinta: (verde, "VINTA"), persa: (rosso, "PERSA"),
  rimborsata: (luma(110), "RIMBORSATA"), annullata: (luma(110), "ANNULLATA"))
#let timbro(stato) = {
  let (c, t) = timbri.at(stato, default: (luma(110), upper(stato)))
  rotate(-5deg, box(stroke: 1pt + c, radius: 2pt, inset: (x: 3pt, y: 1.5pt), text(fill: c, weight: "bold", size: 6.5pt)[#t]))
}
#let segno(e) = {
  if e == "vinto" { text(fill: verde, weight: "bold")[✓] } else if e == "perso" { text(fill: rosso, weight: "bold")[✗] } else if e == "rimborso" {
    text(fill: grigio, weight: "bold")[↺] } else { [] }
}

#let testata = block(width: 100%, fill: rosso, inset: (x: 10pt, y: 8pt))[
  #text(fill: white, weight: "bold", size: 14pt)[#dati.titolo] \
  #text(fill: white.darken(6%), size: 8pt)[#dati.sotto]
]

#let biglietto(b) = block(width: 100%, stroke: 0.6pt + rgb("#E3C4C8"), radius: 4pt, clip: true, breakable: false, stack(dir: ttb,
  block(width: 100%, fill: rosa, inset: (x: 6pt, y: 4pt), grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
    text(weight: "bold")[\##b.id#if b.admin [ 🛂]], timbro(b.stato))),
  ..b.eventi.map(ev => stack(dir: ttb, riga,
    block(width: 100%, inset: (x: 6pt, y: 3pt), grid(columns: (13pt, 1fr, auto, 10pt), column-gutter: 4pt,
      align: (center + horizon, left + horizon, right + horizon, center + horizon),
      circle(radius: 6pt, fill: rgb("#FBD5DA"), stroke: none, align(center + horizon, text(fill: rosso_scuro, weight: "bold", size: 7pt)[#ev.lettera])),
      [#text(size: 8pt)[#ev.evento] \ #text(fill: grigio, size: 7pt)[#ev.scelta]],
      text(weight: "bold", size: 8pt)[#ev.quota], segno(ev.esito))))),
  line(length: 100%, stroke: (paint: luma(200), thickness: 0.6pt, dash: "dashed")),
  block(width: 100%, inset: (x: 6pt, y: 4pt), grid(columns: (1fr, auto), text(size: 8pt)[#b.puntata a #b.quota],
    text(fill: if b.stato == "persa" { grigio } else { verde }, weight: "bold", size: 8pt)[#b.etichetta #b.vincita]))))

#block(width: 100%, fill: white, radius: 6pt, clip: true, stroke: 0.6pt + luma(215))[
  #testata
  #if dati.tipo == "riepilogo" {
    pad(x: 10pt, top: 8pt, grid(columns: (1fr,) * dati.kpi.len(), column-gutter: 5pt,
      ..dati.kpi.map(k => block(width: 100%, fill: rosa, radius: 4pt, inset: (x: 6pt, y: 5pt))[
        #text(fill: rosso_scuro, weight: "bold", size: 7pt)[#upper(k.nome)] \ #text(weight: "bold", size: 13pt)[#k.valore]])))
    sezione("Per persona")
    if dati.persone.len() == 0 {
      nota[Ancora nessuna giocata.]
    } else {
      pad(x: 10pt, table(columns: (1fr, auto, auto, auto, auto, auto), stroke: none, inset: (x: 5pt, y: 4.5pt),
        align: (left + horizon, right + horizon, right + horizon, right + horizon, right + horizon, right + horizon),
        table.hline(stroke: 0.4pt + luma(228)),
        ..dati.colonne_tabella.map(t => text(fill: grigio, size: 7.5pt, weight: "bold")[#t]),
        ..dati.persone.map(p => (
          table.hline(stroke: 0.4pt + luma(228)),
          [#text(weight: "bold")[#p.nome]#if p.admin [ 🛂]], [#p.schedine], [#p.puntato], [#p.vincite], [#p.colonne], [#p.toto])).flatten()))
    }
    if dati.piu.len() > 0 {
      sezione("Più giocati")
      pad(x: 10pt, table(columns: (1fr, auto, auto, auto), stroke: none, inset: (x: 5pt, y: 4pt),
        align: (left + horizon, center + horizon, right + horizon, right + horizon),
        ..dati.piu.map(x => (table.hline(stroke: 0.4pt + luma(228)), [#x.evento], text(fill: rosso, weight: "bold")[#x.segno],
          text(fill: grigio)[#x.quante], text(weight: "bold")[#x.quota])).flatten()))
    }
    nota(dati.nota)
  } else {
    if dati.biglietti.len() > 0 {
      sezione("Schedine")
      pad(x: 10pt, grid(columns: (1fr, 1fr), column-gutter: 7pt, row-gutter: 7pt, ..dati.biglietti.map(biglietto)))
    }
    if dati.colonne.len() > 0 {
      sezione("Colonne Totofantabasket")
      let n = dati.colonne.len()
      pad(x: 10pt, table(columns: (1fr,) + (auto,) * n + (if dati.giusta { (auto,) } else { () }), stroke: none, inset: (x: 5pt, y: 3pt),
        align: (x, y) => if x == 0 { left + horizon } else { center + horizon },
        [], ..dati.colonne.map(c => text(fill: grigio, size: 7.5pt, weight: "bold")[\##c.id#if c.admin [ 🛂]]),
        ..(if dati.giusta { (text(fill: grigio, size: 7.5pt, weight: "bold")[giusta],) } else { () }),
        ..dati.partite.enumerate().map(((i, p)) => (
          table.hline(stroke: 0.4pt + luma(232)),
          text(size: 8pt)[#p.casa #text(fill: luma(170))[–] #p.trasferta],
          ..dati.colonne.map(c => {
            let s = c.scelte.at(i)
            let col = if not dati.giusta { rosso_scuro } else if s == p.giusta { verde } else { rosso }
            text(fill: col, weight: "bold")[#s]
          }),
          ..(if dati.giusta { (text(weight: "bold")[#p.giusta],) } else { () }))).flatten(),
        table.hline(stroke: 0.6pt + luma(200)),
        text(size: 8pt, fill: grigio)[#dati.piede_colonne],
        ..dati.colonne.map(c => text(size: 7.5pt, weight: "bold", fill: if c.vinta { verde } else { luma(60) })[#c.esito]),
        ..(if dati.giusta { ([],) } else { () })))
    }
    if dati.biglietti.len() == 0 and dati.colonne.len() == 0 { nota[Niente in questa giornata.] }
    nota(dati.nota)
  }
]
