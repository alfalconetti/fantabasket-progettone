// /top_quintetto (v7.48.0, Luca 03/12; mockup approvato senza la colonna «nel quintetto di adesso»): top_quintetto.py
#let d = json(bytes(sys.inputs.at("dati")))
#let grigio = rgb("#6B7280")
#let bordo = rgb("#E5E7EB")
#let verde = rgb("#047857")
#let ambra = rgb("#B45309")
#let viola = rgb("#3B0A8C")
#let (c1, c2) = (viola, rgb("#6A11CB"))
#set page(width: 560pt, height: auto, margin: 0pt, fill: white)
#set block(spacing: 0pt)
#set text(font: "Liberation Sans", size: 8pt, fill: rgb("#111827"))

#block(width: 100%, fill: gradient.linear(c1, c2, angle: 0deg), inset: (x: 18pt, y: 14pt))[
  #grid(columns: (1fr, auto), align: (left + horizon, right + horizon), column-gutter: 10pt,
    stack(spacing: 5pt, text(16pt, weight: "bold", fill: white)[Top quintetto · #d.squadra],
      text(8pt, fill: white.transparentize(20%))[#d.sotto]),
    box(fill: white.transparentize(85%), radius: 5pt, inset: (x: 9pt, y: 6pt),
      stack(spacing: 2pt, text(6.5pt, weight: "bold", fill: white.transparentize(25%), tracking: 0.6pt)[SOMMA DELLE MEDIE],
        text(15pt, weight: "bold", fill: white)[#d.somma])))
]
#let intest(t) = text(6.3pt, weight: "bold", fill: grigio, tracking: 0.5pt)[#upper(t)]
#let pill(r) = box(fill: viola, radius: 3pt, inset: (x: 5pt, y: 3pt), text(7.5pt, weight: "bold", fill: white)[#r])
#let quota(p) = box(width: 60pt, height: 5pt, fill: bordo, radius: 2.5pt,
  place(left, box(width: p / 100 * 60pt, height: 5pt, fill: if p >= 50 { verde } else { ambra }, radius: 2.5pt)))
#let colonne = (34pt, 1fr, 70pt, 130pt)

#block(inset: (x: 18pt, top: 12pt, bottom: 6pt), grid(columns: colonne, column-gutter: 12pt, align: (center, left, right, left),
  intest[Ruolo], intest[Giocatore], intest[Fantamedia], intest[Partite giocate]))
#for (i, r) in d.righe.enumerate() {
  block(width: 100%, fill: if calc.odd(i) { rgb("#F9FAFB") } else { white }, inset: (x: 18pt, y: 8pt),
    grid(columns: colonne, column-gutter: 12pt, align: (center + horizon, left + horizon, right + horizon, left + horizon),
      pill(r.ruolo),
      if r.nome == "" { text(10pt, fill: grigio, style: "italic")[nessuno con abbastanza partite] }
      else { stack(spacing: 3pt, text(10pt, weight: "bold")[#r.nome], text(7pt, fill: grigio)[#r.nba]) },
      text(13pt, weight: "bold", fill: viola)[#r.media],
      if r.nome == "" [] else { stack(spacing: 3pt, quota(r.perc), text(7pt, fill: grigio)[#r.gp su #r.tot (#r.perc%)]) }))
}
#if d.esclusi.len() > 0 {
  block(inset: (x: 18pt, top: 10pt, bottom: 4pt), text(7.5pt, weight: "bold", fill: grigio)[ESCLUSI: MENO DEL #d.soglia% DELLE PARTITE DELLA SUA SQUADRA])
  block(inset: (x: 18pt, bottom: 8pt), text(8pt)[#d.esclusi.map(x => [#text(weight: "bold")[#x.nome] #text(fill: grigio)[#x.ruolo · #x.media · #x.gp su #x.tot (#x.perc%)]]).join([  ·  ])])
} else { v(8pt) }
#block(width: 100%, fill: rgb("#F3F4F6"), inset: (x: 18pt, y: 9pt), text(7pt, fill: grigio)[#d.nota])
