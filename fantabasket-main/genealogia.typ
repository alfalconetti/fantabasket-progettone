// /genealogia_gm (handlers/genealogia.py, v8.11.0): chi ha guidato ogni franchigia, dal primo GM a quello di oggi.
// Stile delle card del bot principale (/carriera). Dati in sys.inputs.dati (JSON).
#let d = json(bytes(sys.inputs.at("dati")))
#let blu = rgb("#1D4ED8")
#let blu_scuro = rgb("#0B2A6B")
#let lilla = rgb("#E6EEFB")
#let bordo = rgb("#C9D7F2")
#let grigio = rgb("#5E6B82")
#let testo = rgb("#111C33")
#set page(width: 760pt, height: auto, margin: 0pt, fill: white)
#set block(spacing: 0pt)
#set text(font: "Liberation Sans", size: 9pt, fill: testo)
#let logo(sq, dd) = if sq.at("logo", default: "") != "" {
  box(width: dd, height: dd, radius: 50%, clip: true, fill: white, stroke: 1pt + rgb(sq.colore),
    align(center + horizon, image(sq.logo, width: dd, height: dd, fit: "contain")))
} else {
  box(width: dd, height: dd, radius: 50%, fill: rgb(sq.colore), stroke: 1pt + white,
    align(center + horizon, text(dd * 0.36, weight: "bold", fill: white)[#sq.sigla]))
}
#let tag(t, c) = box(fill: c, radius: 3pt, inset: (x: 4pt, y: 2pt), text(6pt, weight: "bold", fill: white, tracking: 0.4pt)[#upper(t)])
#let quando(g) = {
  let p = ()
  if g.dal != "" { p.push("dal " + g.dal) }
  if g.al != "" { p.push("al " + g.al) }
  if p.len() > 0 { text(6.5pt, fill: grigio)[ #h(2pt) #p.join(" · ")] }
}

#block(width: 100%, fill: gradient.linear(blu_scuro, blu, angle: 0deg), inset: (x: 18pt, y: 14pt))[
  #text(17pt, weight: "bold", fill: white)[🌳 Genealogia dei GM]
  #v(5pt)
  #text(8.5pt, fill: white.transparentize(20%))[Chi ha guidato ogni franchigia, dal primo GM a quello di oggi · #d.stat]
]

#let scheda(sq) = block(width: 100%, radius: 6pt, stroke: 0.8pt + bordo, fill: white, clip: true, {
  block(width: 100%, fill: lilla, inset: (x: 8pt, y: 6pt),
    grid(columns: (auto, 1fr, auto), column-gutter: 6pt, align: horizon,
      logo(sq, 20pt), text(9.5pt, weight: "bold")[#sq.nome],
      if sq.gm.len() == 1 { tag("fondatore", rgb("#1B8A4B")) } else { text(7pt, fill: grigio)[#sq.gm.len() GM] }))
  block(width: 100%, inset: (x: 10pt, top: 7pt, bottom: 8pt), {
    for (i, g) in sq.gm.enumerate() {
      let ultimo = i == sq.gm.len() - 1
      grid(columns: (10pt, 1fr), column-gutter: 6pt, align: (center + top, left + top),
        stack(spacing: 0pt,
          box(width: if ultimo { 8pt } else { 6pt }, height: if ultimo { 8pt } else { 6pt }, radius: 50%,
              fill: if ultimo { blu } else { white }, stroke: 1.2pt + if ultimo { blu } else { rgb("#9AA9C4") }),
          if not ultimo { box(width: 1.2pt, height: 9pt, fill: rgb("#C9D3E6")) }),
        if ultimo { [#text(9.5pt, weight: "bold", fill: blu_scuro)[#g.gm] #h(3pt) #tag("oggi", blu) #quando(g)] }
        else { [#text(8.5pt, fill: grigio)[#g.gm]#quando(g)] })
    }
  })
})

#block(inset: (x: 14pt, y: 14pt),
  grid(columns: (1fr, 1fr, 1fr), column-gutter: 9pt, row-gutter: 9pt, ..d.squadre.map(scheda)))
#block(width: 100%, inset: (x: 18pt, bottom: 12pt), text(7.5pt, fill: grigio)[Senza data: dall'archivio importato, prima del bot (può essere incompleto) · con la data: registrato dal bot a ogni /riassegna · «+» GM in coppia · /genealogia_gm SQUADRA])
