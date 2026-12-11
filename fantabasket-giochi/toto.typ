// QF Games · le grafiche del Totofantabasket (v8.17.0, Luca 11/12: «qualche grafica typst pure qui, tipo dei
// montepremi, delle colonne»). Dati da toto.dati_*: dati.tipo = colonna (in privato, appena giocata e da Le mie),
// apertura (nel gruppo, la mattina: montepremi e jackpot), esito (nel gruppo, alla convalida).
#let dati = json(bytes(sys.inputs.dati))
#let rosso = rgb("#D7182A")
#let rosso_scuro = rgb("#8E0E1B")
#let oro = rgb("#C8930A")
#let verde = rgb("#1E9E57")
#let grigio = luma(120)
#set page(width: 130mm, height: auto, margin: 5mm, fill: luma(246))
#set text(font: ("Liberation Sans", "Noto Color Emoji"), size: 10pt)

#let testata(titolo, sotto, destra: none) = block(width: 100%, fill: rosso, inset: (x: 10pt, y: 8pt))[
  #grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
    [#text(fill: white, weight: "bold", size: 14pt)[#titolo] \ #text(fill: white.darken(6%), size: 8.5pt)[#sotto]],
    if destra != none { destra })
]
#let segno(s, stato) = {
  let c = if stato == "giusta" { verde } else if stato == "sbagliata" { rosso } else { rosso_scuro }
  box(width: 17pt, height: 17pt, radius: 3pt, fill: c, align(center + horizon, text(fill: white, weight: "bold", size: 10pt)[#s]))
}
#let vuoto = box(width: 17pt, height: 17pt, radius: 3pt, stroke: 0.6pt + luma(210))
#let carta(corpo) = block(width: 100%, fill: white, radius: 6pt, clip: true, stroke: 0.6pt + luma(215), corpo)
#let piede = align(center, text(fill: grigio, size: 7pt)[QF Games · Totofantabasket · fantasoldi, niente soldi veri])

// le 12 partite: casa · [1] [2] · trasferta, la scelta piena (verde/rosso dopo la convalida)
#let righe(pp) = pad(x: 8pt, y: 4pt)[
  #set block(spacing: 0pt)
  #for (i, p) in pp.enumerate() {
    if i > 0 { line(length: 100%, stroke: 0.3pt + luma(230)) }
    grid(columns: (14pt, 1fr, 17pt, 17pt, 1fr), column-gutter: 5pt, inset: (y: 3.5pt),
      align: (right + horizon, right + horizon, center + horizon, center + horizon, left + horizon),
      text(fill: grigio, size: 8pt)[#(i + 1)],
      text(size: 9pt, weight: if p.scelta == "1" { "bold" } else { "regular" })[#p.casa],
      if p.scelta == "1" { segno("1", p.stato) } else if p.giusta == "1" { box(width: 17pt, height: 17pt, radius: 3pt, stroke: 1.2pt + verde, align(center + horizon, text(fill: verde, size: 9pt)[1])) } else { vuoto },
      if p.scelta == "2" { segno("2", p.stato) } else if p.giusta == "2" { box(width: 17pt, height: 17pt, radius: 3pt, stroke: 1.2pt + verde, align(center + horizon, text(fill: verde, size: 9pt)[2])) } else { vuoto },
      text(size: 9pt, weight: if p.scelta == "2" { "bold" } else { "regular" })[#p.trasferta])
  }
]

#let fascia(f, importo, nota, evidenza: false) = box(width: 100%, inset: 7pt, radius: 5pt,
  fill: if evidenza { oro.lighten(80%) } else { luma(244) }, stroke: if evidenza { 1pt + oro } else { none })[
  #align(center)[#text(fill: grigio, size: 8pt)[chi fa] \ #text(weight: "bold", size: 16pt, fill: if evidenza { oro.darken(25%) } else { black })[#f] \
    #text(weight: "bold", size: 13pt)[#importo] \ #text(fill: grigio, size: 7.5pt)[#nota]]]

#if dati.tipo == "colonna" {
  carta[
    #testata(dati.titolo, dati.sotto, destra: if dati.at("giuste", default: none) != none {
      box(fill: white, radius: 4pt, inset: (x: 7pt, y: 4pt), text(weight: "bold", size: 15pt, fill: if dati.giuste >= 10 { verde } else { rosso_scuro })[#dati.giuste/#dati.partite.len()])
    } else { box(fill: white, radius: 4pt, inset: (x: 7pt, y: 4pt), text(fill: grigio, weight: "bold", size: 10pt)[IN GIOCO]) })
    #righe(dati.partite)
    #line(length: 100%, stroke: (paint: luma(190), thickness: 0.8pt, dash: "dashed"))
    #pad(x: 10pt, y: 7pt)[#grid(columns: (1fr, 1fr, 1fr), align: center,
      [#text(fill: grigio, size: 8pt)[colonna] \ #text(weight: "bold", size: 13pt)[#dati.numero]],
      [#text(fill: grigio, size: 8pt)[costo] \ #text(weight: "bold", size: 13pt)[#dati.costo]],
      [#text(fill: grigio, size: 8pt)[#dati.etichetta] \ #text(weight: "bold", size: 13pt, fill: if dati.at("vinta", default: false) { verde } else { black })[#dati.premio]])]
  ]
} else if dati.tipo == "apertura" {
  carta[
    #testata(dati.titolo, dati.sotto)
    #pad(10pt)[
      #align(center)[#text(fill: grigio, size: 9pt)[premio del 12 di partenza] \ #text(weight: "bold", size: 34pt, fill: oro.darken(20%))[#dati.jackpot] \
        #text(fill: grigio, size: 8.5pt)[fantasoldi, più metà di quello che si gioca (il bot ne aggiunge 50 al montepremi)]]
      #v(6pt)
      #grid(columns: (1fr, 1fr, 1fr), column-gutter: 6pt,
        ..dati.fasce.map(x => fascia(x.fascia, x.importo, x.nota, evidenza: x.fascia == 12)))
      #v(6pt)
      #align(center, text(size: 9.5pt)[Colonna da *#dati.costo* fantasoldi, fino a #dati.max per testa · chiude *#dati.chiude*])
    ]
  ]
} else {
  carta[
    #testata(dati.titolo, dati.sotto)
    #pad(x: 10pt, top: 8pt)[
      #align(center)[#text(fill: grigio, size: 8.5pt)[la colonna giusta] \ #v(2pt)
        #for s in dati.giusta { box(inset: 1pt, segno(s, "")) }]
    ]
    #pad(10pt)[
      #grid(columns: (1fr, 1fr, 1fr), column-gutter: 6pt,
        ..dati.fasce.map(x => fascia(x.fascia, x.importo, x.nota, evidenza: x.fascia == 12)))
      #v(6pt)
      #for x in dati.vincitori [
        #grid(columns: (26pt, 1fr, auto), column-gutter: 6pt, inset: (y: 3pt), align: (center + horizon, left + horizon, right + horizon),
          box(fill: if x.fascia == 12 { oro } else { rosso.lighten(30%) }, radius: 3pt, inset: (x: 4pt, y: 2pt), text(fill: white, weight: "bold", size: 9pt)[#x.fascia]),
          text(size: 9.5pt)[#x.nome], text(weight: "bold", size: 9.5pt)[+#x.importo])
      ]
      #if dati.vincitori.len() == 0 { align(center, text(fill: grigio, style: "italic")[nessuno a 10 o più: tutto passa alla prossima]) }
    ]
  ]
}
#piede
