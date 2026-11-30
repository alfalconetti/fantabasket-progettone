// /fortuna_calendario (v7.45.0, Luca 30/11; fortuna.py): stile di scenari.typ
#let d = json(bytes(sys.inputs.at("dati")))
#let grigio = rgb("#6B7280")
#let bordo = rgb("#E5E7EB")
#let verde = rgb("#047857")
#let rosso = rgb("#B91C1C")
#let viola = rgb("#3B0A8C")
#let (c1, c2) = (viola, rgb("#6A11CB"))
#set page(width: 810pt, height: auto, margin: 0pt, fill: white)
#set block(spacing: 0pt)
#set text(font: "Liberation Sans", size: 8pt, fill: rgb("#111827"))
#let virgola(x) = {
  let t = str(calc.round(x, digits: 1))
  (if t.contains(".") { t } else { t + ".0" }).replace(".", ",")
}
#let segnato(x) = if x > 0.04 { "+" + virgola(x) } else if x < -0.04 { "−" + virgola(calc.abs(x)) } else { "0,0" }

#block(width: 100%, fill: gradient.linear(c1, c2, angle: 0deg), inset: (x: 18pt, y: 14pt))[
  #grid(columns: (1fr, auto), align: (left + horizon, right + horizon), column-gutter: 10pt,
    stack(spacing: 5pt, text(16pt, weight: "bold", fill: white)[Fortuna del calendario],
      text(8pt, fill: white.transparentize(20%))[#d.sotto]),
    box(fill: white.transparentize(85%), radius: 5pt, inset: (x: 9pt, y: 6pt),
      stack(spacing: 2pt, text(6.5pt, weight: "bold", fill: white.transparentize(25%), tracking: 0.6pt)[CALENDARI],
        text(15pt, weight: "bold", fill: white)[#d.calendari])))
]
#let intest(t) = text(6.3pt, weight: "bold", fill: grigio, tracking: 0.5pt)[#upper(t)]
#let barra(p, c) = box(width: 40pt, height: 6pt, fill: bordo, radius: 3pt,
  place(left, box(width: p / 100 * 40pt, height: 6pt, fill: c, radius: 3pt)))
// la fortuna: barra divergente attorno allo zero, ±3,5 vittorie a fondo scala
#let MAXF = 3.5
#let fortuna(f) = {
  let w = 56pt
  let l = calc.min(calc.abs(f), MAXF) / MAXF * (w / 2)
  box(width: w, height: 9pt, {
    place(left + horizon, box(width: w, height: 1pt, fill: bordo))
    place(center + horizon, box(width: 1pt, height: 9pt, fill: grigio.transparentize(40%)))
    if f > 0 { place(left + horizon, dx: w / 2, box(width: l, height: 7pt, fill: verde, radius: (right: 2pt))) }
    else if f < 0 { place(left + horizon, dx: w / 2 - l, box(width: l, height: 7pt, fill: rosso, radius: (left: 2pt))) }
  })
}
// la media con l'intervallo 10–90% su una scala da 0 a giornate, e il punto delle vere
#let scala(r) = {
  let w = 92pt
  let x(v) = v / d.n * w
  box(width: w, height: 10pt, {
    place(left + horizon, box(width: w, height: 1pt, fill: bordo))
    place(left + horizon, dx: x(r.p10), box(width: x(r.p90) - x(r.p10), height: 5pt, fill: viola.transparentize(78%), radius: 2pt))
    place(left + horizon, dx: x(r.media) - 0.75pt, box(width: 1.5pt, height: 9pt, fill: viola))
    place(left + horizon, dx: x(r.vere) - 3pt, circle(radius: 3pt, fill: if r.fortuna >= 0 { verde } else { rosso }, stroke: 0.8pt + white))
  })
}
// v7.45.0 (Luca, 30/11): in quanti calendari avrebbe vinto meno (verde: il vero l'ha aiutata), uguale, di più (rosso)
#let calendari(r) = {
  let w = 50pt
  box(width: w, height: 7pt, radius: 3pt, clip: true, stack(dir: ltr,
    box(width: r.meno / 100 * w, height: 7pt, fill: verde),
    box(width: r.uguale / 100 * w, height: 7pt, fill: bordo),
    box(width: r.piu / 100 * w, height: 7pt, fill: rosso)))
}
#let colonne = (16pt, 1fr, 30pt, 98pt, 30pt, 92pt, 104pt, 72pt, 72pt, 50pt)

#for c in d.conf {
  block(width: 100%, fill: viola.transparentize(93%), inset: (x: 18pt, y: 7pt), stroke: (bottom: 1pt + bordo),
    text(10pt, weight: "bold", fill: viola)[#c.nome])
  block(width: 100%, inset: (x: 18pt, top: 7pt, bottom: 5pt), stroke: (bottom: 1pt + bordo),
    grid(columns: colonne, column-gutter: 6pt, align: (center, left, center, left, center, center, left, left, left, center),
      intest("#"), intest("Squadra"), intest("Vere"), intest("Media · 10–90%"), intest(""), intest("Fortuna"),
      intest("Vinto meno / più"), intest("Playoff"), intest("Bye (1-2)"), intest("Posto")))
  for (i, r) in c.righe.enumerate() {
    block(width: 100%, inset: (x: 18pt, y: 4.5pt), stroke: (bottom: 0.5pt + bordo),
      fill: if calc.rem(i, 2) == 1 { rgb("#FAFAFB") } else { white },
      grid(columns: colonne, column-gutter: 6pt,
        align: (center + horizon, left + horizon, center + horizon, left + horizon, left + horizon, center + horizon, left + horizon, left + horizon, left + horizon, center + horizon),
        text(9pt, weight: "bold", fill: grigio)[#(i + 1)],
        text(9.5pt, weight: "bold")[#r.nome],
        text(10pt, weight: "bold")[#r.vere],
        scala(r),
        text(8pt, fill: grigio)[#virgola(r.media)],
        box[#fortuna(r.fortuna)#h(4pt)#text(8pt, weight: "bold", fill: if r.fortuna > 0.04 { verde } else if r.fortuna < -0.04 { rosso } else { grigio })[#segnato(r.fortuna)]],
        box[#calendari(r)#h(4pt)#text(7.5pt, weight: "bold", fill: verde)[#r.meno%]#text(7.5pt, fill: grigio)[ #sym.slash ]#text(7.5pt, weight: "bold", fill: rosso)[#r.piu%]],
        [#barra(r.po, verde) #h(3pt) #text(7.5pt, weight: "bold")[#r.po%]],
        [#barra(r.bye, viola) #h(3pt) #text(7.5pt, weight: "bold")[#r.bye%]],
        [#text(8.5pt, weight: "bold")[#virgola(r.posto)] #text(7pt, fill: grigio)[(#r.vero°)]]))
  }
}
#block(width: 100%, inset: (x: 18pt, top: 7pt, bottom: 10pt), stack(spacing: 3.5pt,
  text(6.5pt, fill: grigio)[Le giornate convalidate rigiocate con #d.calendari calendari estratti con lo schema del sorteggio (conference vere), con i punteggi e le panchine vere di ogni squadra: bonus casa, scarto e supplementari come il calcolo (in media #d.supp_t partite su #d.totale ai supplementari), classifica come il bot.],
  text(6.5pt, fill: grigio)[*Vere*: vittorie col calendario vero (il pallino). *Media*: sui calendari estratti (la tacca), la fascia va dal 10° al 90° percentile. *Fortuna* = vere − media: verde se il calendario vero l'ha aiutata. *Vinto meno / più*: in quanti calendari estratti avrebbe vinto meno (verde: il calendario vero l'ha aiutata), uguale (grigio) o di più (rosso). *Playoff* e *bye*: quante volte nelle prime 6 e nelle prime 2 della conference. *Posto*: medio in conference, tra parentesi quello vero.]))
