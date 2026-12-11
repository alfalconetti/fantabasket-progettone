// QF Games · la grafica di una Fantaschedina (v8.15.0, Luca 11/12: «delle grafiche per le schedine», mockup approvato).
// Dati da schedine.dati_grafica: in privato appena giocata e da Le mie, nel gruppo per le vincenti.
// Colori di QF Games (rosso); un biglietto: testata col timbro, un evento per riga con la lettera, in fondo quota,
// puntata e vincita.
#let dati = json(bytes(sys.inputs.dati))
#let rosso = rgb("#D7182A")
#let rosso_scuro = rgb("#8E0E1B")
#let verde = rgb("#1E9E57")
#let grigio = luma(120)
#set page(width: 120mm, height: auto, margin: 5mm, fill: luma(246))
#set text(font: ("Liberation Sans", "Noto Color Emoji"), size: 10pt)

#let timbri = (
  aperta: (luma(110), "APERTA"), vinta: (verde, "VINTA"), persa: (rosso, "PERSA"),
  rimborsata: (luma(110), "RIMBORSATA"), annullata: (luma(110), "ANNULLATA"))
#let timbro(stato) = {
  let (c, t) = timbri.at(stato, default: (luma(110), upper(stato)))
  rotate(-6deg, box(stroke: 1.6pt + c, radius: 3pt, inset: (x: 6pt, y: 3pt), text(fill: c, weight: "bold", size: 11pt)[#t]))
}
#let segno(e) = {
  if e == "vinto" { text(fill: verde, weight: "bold", size: 14pt)[✓] } else if e == "perso" {
    text(fill: rosso, weight: "bold", size: 14pt)[✗] } else if e == "rimborso" {
    text(fill: grigio, weight: "bold", size: 12pt)[↺] } else { text(fill: grigio, size: 11pt)[⏳] }
}
#let tratteggio = line(length: 100%, stroke: (paint: luma(190), thickness: 0.8pt, dash: "dashed"))

#block(width: 100%, fill: white, radius: 6pt, clip: true, stroke: 0.6pt + luma(215))[
  #block(width: 100%, fill: rosso, inset: (x: 10pt, y: 8pt))[
    #grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
      [#text(fill: white, weight: "bold", size: 14pt)[#dati.titolo] \
       #text(fill: white.darken(6%), size: 8.5pt)[#dati.sotto]],
      box(fill: white, radius: 4pt, inset: 3pt, timbro(dati.stato)))
  ]
  #pad(x: 10pt, y: 2pt)[
    #for (i, ev) in dati.eventi.enumerate() {
      if i > 0 { line(length: 100%, stroke: 0.4pt + luma(225)) }
      grid(columns: (20pt, 1fr, auto, 18pt), column-gutter: 7pt, align: (center + horizon, left + horizon, right + horizon, center + horizon),
        inset: (y: 6pt),
        circle(radius: 8.5pt, fill: rosso.lighten(85%), stroke: none, align(center + horizon, text(fill: rosso_scuro, weight: "bold", size: 9.5pt)[#ev.lettera])),
        [#text(weight: "bold")[#ev.evento] \ #text(fill: grigio, size: 8.5pt)[#ev.scelta#if ev.at("dettaglio", default: none) != none [ · #ev.dettaglio]]],
        text(weight: "bold", size: 11pt)[#ev.quota],
        [#segno(ev.esito)#if ev.at("provvisorio", default: false) { super(text(fill: grigio, size: 6pt)[prov.]) }])
    }
  ]
  #tratteggio
  #pad(x: 10pt, y: 7pt)[
    #grid(columns: (1fr, 1fr, 1fr), align: center,
      [#text(fill: grigio, size: 8pt)[quota] \ #text(weight: "bold", size: 14pt)[#dati.quota]],
      [#text(fill: grigio, size: 8pt)[puntata] \ #text(weight: "bold", size: 14pt)[#dati.puntata]],
      [#text(fill: grigio, size: 8pt)[#dati.etichetta_vincita] \ #text(weight: "bold", size: 14pt, fill: if dati.stato == "vinta" { verde } else { black })[#dati.vincita]])
  ]
]
#align(center, text(fill: grigio, size: 7pt)[QF Games · Fantaschedine · fantasoldi, niente soldi veri])
