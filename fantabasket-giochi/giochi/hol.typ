// QF Games · higher or lower (v8.0.0): la card della domanda e della risposta. Dati da giochi/hol.py.
// Grafica sua, non quella degli altri bot (Luca, 06/12: niente viola, il rosso; «sempre la stessa grafica»):
// fondo scuro, due pannelli affiancati come in TV, il primo rosso pieno, il secondo coperto finché non rispondi.
#let dati = json(bytes(sys.inputs.dati))
#let nero = rgb("#17100F")
#let nero2 = rgb("#2A1C1E")
#let rosso = rgb("#D7182A")
#let rosso_scuro = rgb("#8E0E1B")
#let rosa = rgb("#FFB3BC")
#let crema = rgb("#F6EEE6")
#let grigio = rgb("#A8999B")
#let verde = rgb("#1E9E57")
#set page(width: 560pt, height: auto, margin: 0pt, fill: nero)
#set block(spacing: 0pt)
#set text(font: ("Liberation Sans", "Noto Color Emoji"), size: 9pt, fill: crema)

#let esito = dati.at("esito", default: none)
// 1 contro 1 (v8.1.0): i due GM sulla stessa card, in tempo reale; si va avanti quando hanno risposto tutti e due
#let sfida = dati.at("sfida", default: none)
// v8.1.2: nella partita da solo chi sta giocando (la squadra), da vedere subito nel gruppo
#let pillola(t, pieno) = box(fill: if pieno { rosso } else { none }, stroke: if pieno { none } else { 1pt + grigio },
  radius: 20pt, inset: (x: 8pt, y: 4pt), text(8pt, weight: "bold", fill: if pieno { white } else { grigio }, tracking: 0.8pt)[#t])

// la riga in alto: marchio, gioco e modalità; a destra serie e record
#block(width: 100%, inset: (x: 18pt, top: 14pt, bottom: 12pt))[
  #grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
    [#text(8pt, weight: "bold", fill: rosso, tracking: 2pt)[QF GAMES]#h(8pt)#text(13pt, weight: "bold", fill: white)[#upper(dati.gioco)] \
     #v(2pt) #text(8.5pt, fill: grigio)[#dati.modo]],
    if sfida == none {
      let pillole = [#pillola("SERIE " + str(dati.serie), true) #h(4pt) #pillola("RECORD " + str(dati.record), false)]
      if dati.at("chi", default: none) == none { pillole } else {
        // chi gioca (v8.1.2, più grande dalla v8.1.3): riga sua sopra serie e record, così un nome lungo non schiaccia il titolo
        stack(dir: ttb, spacing: 6pt,
          align(right, box(fill: crema, radius: 20pt, inset: (x: 12pt, y: 6pt),
            text(15pt, weight: "bold", fill: nero, tracking: 0.5pt)[🎮 #upper(dati.chi)])),
          align(right, pillole))
      }
    }
    else [#pillola("SFIDA 1 VS 1", true) #h(4pt) #pillola("ROUND " + str(sfida.round), false)])
]

#let foto(g, anello) = box(width: 84pt, height: 84pt, radius: 50%, clip: true, fill: white.transparentize(85%), stroke: 3pt + anello,
  if g.at("foto", default: none) != none { align(center + bottom, image(g.foto, width: 116pt)) }
  else { align(center + horizon, text(26pt, weight: "bold", fill: white)[#g.iniziali]) })

// un pannello: colore di fondo, foto, nome, chi è, il valore (o «?») e da dove viene
#let pannello(g, fondo, coperto) = block(width: 100%, height: 250pt, fill: fondo, inset: (x: 14pt, y: 16pt))[
  #align(center)[
    #foto(g, white) \
    #v(10pt)
    #text(13pt, weight: "bold", fill: white)[#upper(g.nome)] \
    #v(2pt) #text(8pt, fill: white.transparentize(25%))[#g.sotto]
    #v(16pt)
    #let numero = if coperto { text(46pt, weight: "bold", fill: rosso, top-edge: "bounds", bottom-edge: "bounds")[?] } else { text(46pt, weight: "bold", fill: white, top-edge: "bounds", bottom-edge: "bounds")[#g.valore] }
    #let d = if coperto { g.at("dettaglio_coperto", default: "") } else { g.dettaglio }
    #block(numero) #v(8pt) #text(8pt, fill: white.transparentize(20%))[#d]
  ]
]

// v8.4.0: niente più «Avanti» dopo una risposta giusta: la card passa subito alla domanda dopo, con la fascia verde
// della risposta di prima (dati.prima: «✅ GIUSTO · Nome era 31,50 · più alta»)
#let prima = dati.at("prima", default: none)
#if prima != none {
  block(width: 100%, fill: verde, inset: (x: 18pt, y: 8pt), align(center, text(11pt, weight: "bold", fill: white)[#prima]))
}
#let fondo_b = if esito == "giusto" { verde } else if esito == "sbagliato" { nero2 } else { nero2 }
#block(width: 100%)[
  #grid(columns: (1fr, 1fr), column-gutter: 0pt,
    pannello(dati.a, rosso, false),
    pannello(dati.b, fondo_b, esito == none))
  // il «VS» a cavallo dei due pannelli
  #place(center + horizon, circle(radius: 17pt, fill: nero, stroke: 3pt + crema,
    align(center + horizon, text(11pt, weight: "bold", fill: crema)[VS])))
]

#block(width: 100%, inset: (x: 18pt, y: 12pt))[
  #if esito == none {
    align(center, text(12pt, weight: "bold", fill: white)[#dati.domanda])
  } else if esito == "giusto" {
    align(center, text(12pt, weight: "bold", fill: verde)[✅ #dati.risposta])
  } else {
    align(center, text(12pt, weight: "bold", fill: rosa)[❌ #dati.risposta])
  }
  #if sfida != none {
    let chip(g) = {
      let (fondo, bordo, segno, t) = if g.stato == "attesa" { (none, grigio, "⏳", "deve rispondere") }
        else if g.stato == "risposto" { (nero2, crema, "✔️", "ha risposto") }
        else if g.stato == "giusto" { (verde, verde, "✅", g.at("testo", default: "giusto")) }
        else { (rosso_scuro, rosa, "❌", g.at("testo", default: "sbagliato")) }
      box(width: 100%, fill: fondo, stroke: 1.2pt + bordo, radius: 6pt, inset: (x: 10pt, y: 7pt),
        grid(columns: (auto, 1fr, auto), column-gutter: 6pt, align: horizon,
          text(11pt)[#segno], text(10pt, weight: "bold", fill: white)[#upper(g.nome)],
          text(8.5pt, fill: if g.stato == "attesa" { grigio } else { crema })[#t]))
    }
    v(10pt)
    grid(columns: (1fr, 1fr), column-gutter: 10pt, ..sfida.giocatori.map(chip))
    if sfida.at("verdetto", default: none) != none {
      v(10pt)
      align(center, box(fill: rosso, radius: 6pt, inset: (x: 14pt, y: 7pt), text(12pt, weight: "bold", fill: white)[🏆 #sfida.verdetto]))
    }
  }
  #v(8pt)
  #text(6.5pt, fill: grigio)[#dati.fonte]
]
