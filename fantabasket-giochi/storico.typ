// QF Games · lo storico delle partite (v8.6.0, Luca 07/12): /admin_partite. Dati da storico.py.
// Più partite: un PDF A4; una partita sola (dati.singola): un'immagine più grande, alta quanto serve.
// I colori di QF Games (rosso, non il viola degli altri bot). Celle «✓»/«✗» colorate.
#let dati = json(bytes(sys.inputs.dati))
#let rosso = rgb("#D7182A")
#let rosso_scuro = rgb("#8E0E1B")
#let verde = rgb("#1E9E57")
#let singola = dati.at("singola", default: false)
#set page(
  ..if singola { (width: 190mm, height: auto, margin: 8mm) } else { (paper: "a4", margin: (x: 12mm, y: 12mm)) },
  fill: white,
  footer: if singola { none } else {
    context align(center, text(7.5pt, fill: gray)[QF Games · storico delle partite · pagina #counter(page).display() di #counter(page).final().first()])
  })
#set text(font: ("Liberation Sans", "Noto Color Emoji"), size: if singola { 10pt } else { 8.5pt })

#let cella(t) = if t == "✓" { text(fill: verde, weight: "bold")[✓] } else if t == "✗" { text(fill: rosso, weight: "bold")[✗] } else if t.starts-with("⏸") or t.starts-with("▶") or t.starts-with("⌛") { text(fill: gray, style: "italic")[#t] } else [#t]

#if not singola {
  align(center, text(15pt, weight: "bold", fill: rosso_scuro)[QF Games · storico delle partite])
  align(center, text(8.5pt, fill: gray)[#dati.sotto])
  v(4pt)
}

#for p in dati.partite {
  block(width: 100%, breakable: false, above: 8pt, below: 3pt, fill: rosso, inset: 7pt, radius: 4pt)[
    // v8.10.0 (Luca, 08/12): la durata (tempo effettivo, come /stats_giochi) in alto a destra
    #grid(columns: (1fr, auto), column-gutter: 8pt,
      text(fill: white, weight: "bold", size: if singola { 13pt } else { 10.5pt })[#p.id · #p.titolo],
      if p.at("durata", default: none) != none { text(fill: white, weight: "bold", size: if singola { 11pt } else { 9pt })[⏱️ #p.durata] })
    #text(fill: white.darken(8%), size: if singola { 9.5pt } else { 8pt })[#p.sotto]]
  if p.righe.len() == 0 {
    text(fill: gray, style: "italic")[#p.at("nota", default: "nessuna mossa")]
  } else {
    table(columns: p.larghezze.map(x => if x == "1fr" { 1fr } else { auto }), stroke: 0.4pt + luma(205), inset: 4pt,
      fill: (x, y) => if y == 0 { luma(236) },
      ..p.colonne.map(t => text(weight: "bold")[#t]),
      ..p.righe.flatten().map(cella))
    if p.at("nota", default: none) != none { text(7.5pt, fill: gray, style: "italic")[#p.nota] }
  }
}
#if dati.partite.len() == 0 { align(center, text(fill: gray)[Nessuna partita con questi filtri.]) }
