// QF Games · grafiche delle Fantaschedine e del Totofantabasket (v8.17.0, Luca 11/12: «fai anche le classifiche, le
// quote e il banco»). Dati da grafiche.py: dati.tipo = classifica | quote | banco. Stile del biglietto (schedina.typ).
#let dati = json(bytes(sys.inputs.dati))
#let rosso = rgb("#D7182A")
#let rosso_scuro = rgb("#8E0E1B")
#let oro = rgb("#C8930A")
#let argento = rgb("#8A9299")
#let bronzo = rgb("#A8642F")
#let verde = rgb("#1E9E57")
#let grigio = luma(120)
#set page(width: 130mm, height: auto, margin: 5mm, fill: luma(246))
#set text(font: ("Liberation Sans", "Noto Color Emoji"), size: 10pt)

#let testata(titolo, sotto) = block(width: 100%, fill: rosso, inset: (x: 10pt, y: 8pt))[
  #text(fill: white, weight: "bold", size: 14pt)[#titolo] \ #text(fill: white.darken(6%), size: 8.5pt)[#sotto]]
#let carta(corpo) = block(width: 100%, fill: white, radius: 6pt, clip: true, stroke: 0.6pt + luma(215), corpo)
#let piede(t) = align(center, text(fill: grigio, size: 7pt)[QF Games · #t · fantasoldi, niente soldi veri])

#if dati.tipo == "classifica" {
  carta[
    #testata(dati.titolo, dati.sotto)
    #if dati.righe.len() == 0 { pad(12pt, align(center, text(fill: grigio, style: "italic")[nessuno ancora])) } else {
      // il podio: 2 · 1 · 3
      let pod = dati.righe.slice(0, calc.min(3, dati.righe.len()))
      let colori = (oro, argento, bronzo)
      let alte = (52pt, 38pt, 28pt)
      let ordine = if pod.len() == 3 { (1, 0, 2) } else if pod.len() == 2 { (1, 0) } else { (0,) }
      pad(x: 10pt, top: 10pt, bottom: 4pt, grid(columns: ordine.map(_ => 1fr), column-gutter: 6pt, align: center + bottom,
        ..ordine.map(i => {
          let r = pod.at(i)
          stack(spacing: 3pt,
            text(weight: "bold", size: 9pt)[#r.nome],
            text(weight: "bold", size: 12pt, fill: colori.at(i).darken(20%))[#r.valore],
            block(width: 100%, height: alte.at(i), fill: colori.at(i), radius: (top: 4pt),
              align(center + horizon, text(fill: white, weight: "bold", size: 18pt)[#(i + 1)])))
        })))
      pad(x: 10pt, bottom: 6pt)[
        #set block(spacing: 0pt)
        #for (i, r) in dati.righe.enumerate() {
          line(length: 100%, stroke: 0.3pt + luma(225))
          grid(columns: (18pt, 1fr, auto), column-gutter: 6pt, inset: (y: 4pt), align: (right + horizon, left + horizon, right + horizon),
            text(fill: grigio, weight: "bold", size: 9pt)[#(i + 1).],
            [#text(weight: if i < 3 { "bold" } else { "regular" })[#r.nome] #h(4pt) #text(fill: grigio, size: 8pt)[#r.dettaglio]],
            text(weight: "bold", fill: if r.at("segno", default: 0) > 0 { verde } else if r.at("segno", default: 0) < 0 { rosso } else { black })[#r.valore])
        }
      ]
    }
  ]
  piede(dati.at("gioco", default: "classifica"))
} else if dati.tipo == "quote" {
  carta[
    #testata(dati.titolo, dati.sotto)
    #pad(x: 8pt, y: 5pt)[
      #set block(spacing: 0pt)
      #grid(columns: (1fr, 34pt, 34pt, 1fr), column-gutter: 5pt, inset: (y: 3pt), align: (right, center, center, left),
        text(fill: grigio, size: 8pt)[casa], text(fill: grigio, size: 8pt)[1], text(fill: grigio, size: 8pt)[2], text(fill: grigio, size: 8pt)[trasferta])
      #for p in dati.partite {
        line(length: 100%, stroke: 0.3pt + luma(228))
        let cella(q, fav) = box(width: 34pt, height: 18pt, radius: 3pt, fill: if fav { rosso } else { luma(240) },
          align(center + horizon, text(weight: "bold", size: 10pt, fill: if fav { white } else { black })[#q]))
        grid(columns: (1fr, 34pt, 34pt, 1fr), column-gutter: 5pt, inset: (y: 3.5pt), align: (right + horizon, center + horizon, center + horizon, left + horizon),
          text(size: 9pt, weight: if p.fav == "1" { "bold" } else { "regular" })[#p.casa],
          cella(p.q1, p.fav == "1"), cella(p.q2, p.fav == "2"),
          text(size: 9pt, weight: if p.fav == "2" { "bold" } else { "regular" })[#p.trasferta])
      }
    ]
    #if dati.at("nota", default: none) != none { pad(x: 10pt, bottom: 8pt, text(fill: grigio, size: 8pt)[#dati.nota]) }
  ]
  piede("Fantaschedine")
} else if dati.tipo == "banco" {
  carta[
    #testata(dati.titolo, dati.sotto)
    #for blocco in dati.blocchi [
      #pad(x: 10pt, top: 8pt, bottom: 4pt)[
        #set block(spacing: 3pt)
        #set par(spacing: 3pt)
        #text(weight: "bold", size: 11pt)[#blocco.titolo] #h(1fr) #if blocco.at("totale", default: none) != none [
          #text(fill: grigio, size: 8.5pt)[banco] #text(weight: "bold", fill: if blocco.segno >= 0 { verde } else { rosso })[#blocco.totale]]
        #v(4pt)
        #if blocco.mercati.len() == 0 { text(fill: grigio, style: "italic", size: 9pt)[niente ancora] }
        #for m in blocco.mercati [
          #grid(columns: (1fr, auto), text(size: 9pt)[#m.nome #text(fill: grigio, size: 8pt)[· #m.schedine]],
            text(size: 9pt, weight: "bold", fill: if m.segno >= 0 { verde } else { rosso })[#m.banco (#m.pct)])
          #v(2pt)
          #box(width: 100%, height: 7pt, radius: 2pt, fill: luma(232), place(left, box(width: m.lp * 100%, height: 7pt, radius: 2pt, fill: rosso_scuro)))
          #v(1pt)
          #box(width: 100%, height: 7pt, radius: 2pt, fill: luma(232), place(left, box(width: m.lv * 100%, height: 7pt, radius: 2pt, fill: oro)))
          #text(fill: grigio, size: 7.5pt)[puntati #m.puntato · pagati #m.pagato]
          #v(5pt)
        ]
      ]
    ]
    #pad(x: 10pt, bottom: 8pt, text(fill: grigio, size: 7.5pt)[#box(width: 8pt, height: 6pt, fill: rosso_scuro) puntato #h(8pt) #box(width: 8pt, height: 6pt, fill: oro) pagato · #dati.nota])
  ]
  piede("Fantaschedine")
}
