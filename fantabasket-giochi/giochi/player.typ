// Indovina il /player (QF Games, v8.2.0, Luca 06/12; mockup approvato): la scheda di /player (una copia di
// shared/giocatore.typ, stessi colori e posti, così i GM la riconoscono: se cambia quella, va cambiata anche questa)
// con nome e foto coperti e gli indizi che si scoprono uno alla volta (dati.svelati: le chiavi degli indizi usciti;
// dati.nuovi: i campi dello step appena uscito, bordati di verde, v8.5.0); sopra la striscia di QF Games con chi gioca, indizio, punti e tentativi;
// a partita finita (dati.fine) la fascia verde o rossa e la scheda tutta scoperta.
#let d = json(bytes(sys.inputs.at("dati")))
#let viola = rgb("#5F01D1")
#let viola_scuro = rgb("#39007D")
#let viola_medio = rgb("#7B3FE4")
#let lilla = rgb("#EFE7FD")
#let lilla2 = rgb("#F7F3FE")
#let bordo = rgb("#E4DAF7")
#let grigio = rgb("#6B6480")
#let testo = rgb("#1D1630")
#let oro = rgb("#E0A21B")
#set page(width: 520pt, height: auto, margin: 0pt, fill: white)
#set block(spacing: 0pt)
#set text(font: ("Liberation Sans", "Noto Color Emoji"), size: 9pt, fill: testo)
// klra (v7.41.0): filigrana «NON UFFICIALE» e striscia rossa in cima, solo se nei dati (come confronto.typ)
#let _filigrana = d.at("filigrana", default: "")
#set page(foreground: if _filigrana != "" {
  layout(sz => {
    let n = calc.max(1, calc.floor(sz.height / 450pt))
    for i in range(n) { place(center + horizon, dy: sz.height * ((i + 0.5) / n - 0.5),
      rotate(-22deg, text(50pt, weight: "bold", fill: rgb("#C0392B").transparentize(84%))[#_filigrana])) }
  })
})
#if d.at("striscia", default: "") != "" {
  block(width: 100%, fill: rgb("#C0392B"), inset: (x: 14pt, y: 6pt), align(center, text(9pt, weight: "bold", fill: white)[#d.striscia]))
}

// ── QF Games: cosa è scoperto ──
#let sv = d.at("svelati", default: ())
#let fine = d.at("fine", default: none)
#let su(k) = fine != none or k in sv
// le caselle dell'indizio appena uscito: bordo verde (Luca, 06/12: «altrimenti ci si perde»); outset, così non cambiano misura
#let verde = rgb("#22C55E")
#let nuovo(k) = fine == none and k in d.at("nuovi", default: ())     // v8.5.0: uno step scopre più campi
#let evid(k, corpo, r: 6pt) = if nuovo(k) { box(stroke: 2.4pt + verde, radius: r + 1pt, outset: 2pt, corpo) } else { corpo }
#let rosso = rgb("#D7182A")
#let nero = rgb("#17100F")
#let lucchetto(w: 100%, h: 20pt, chiaro: true) = box(width: w, height: h, radius: 4pt,
  fill: if chiaro { white.transparentize(82%) } else { lilla2 }, stroke: (paint: if chiaro { white.transparentize(55%) } else { bordo }, dash: "dashed", thickness: 0.7pt),
  align(center + horizon, text(9pt, fill: if chiaro { white.transparentize(30%) } else { grigio })[🔒]))
#block(width: 100%, fill: nero, inset: (x: 16pt, y: 9pt))[
  #grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
    [#text(8pt, weight: "bold", fill: rosso, tracking: 1.6pt)[QF GAMES] #h(6pt) #text(12pt, weight: "bold", fill: white)[INDOVINA IL /PLAYER]
     #if d.at("chi", default: none) != none { h(8pt); box(fill: rgb("#F6EEE6"), radius: 20pt, inset: (x: 9pt, y: 4pt), text(10pt, weight: "bold", fill: nero)[🎮 #upper(d.chi)]) }],
    [#box(fill: rosso, radius: 20pt, inset: (x: 8pt, y: 4pt), text(8pt, weight: "bold", fill: white, tracking: 0.6pt)[INDIZIO #d.indizio / #d.indizi])
     #h(4pt) #box(stroke: 1pt + rgb("#A8999B"), radius: 20pt, inset: (x: 8pt, y: 4pt), text(8pt, weight: "bold", fill: rgb("#F6EEE6"), tracking: 0.6pt)[VALE #d.punti PUNTI])
     #if d.at("tentativi", default: none) != none { h(4pt); text(9pt)[#d.tentativi] }])
  // v8.3.0: la partita da solo a più card (giocatore N di M, totale) o la sfida (punteggio, al meglio di, tentativi)
  #let sf = d.at("sfida", default: none)
  #if sf != none {
    v(7pt)
    grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
      box(fill: rgb("#F6EEE6"), radius: 20pt, inset: (x: 11pt, y: 5pt), text(13pt, weight: "bold", fill: nero)[⚔️ #upper(sf.punteggio)]),
      [#box(fill: rosso, radius: 20pt, inset: (x: 8pt, y: 4pt), text(8pt, weight: "bold", fill: white, tracking: 0.6pt)[#sf.card])
       #h(4pt) #box(stroke: 1pt + rgb("#A8999B"), radius: 20pt, inset: (x: 8pt, y: 4pt), text(8pt, weight: "bold", fill: rgb("#F6EEE6"), tracking: 0.6pt)[#sf.meglio_di])])
    v(5pt)
    align(right, text(9pt, fill: rgb("#F6EEE6"))[#sf.tentativi])
  } else if d.at("card", default: none) != none {
    v(6pt)
    grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
      text(9pt, weight: "bold", fill: rgb("#F6EEE6"), tracking: 0.8pt)[GIOCATORE #d.card],
      text(9pt, weight: "bold", fill: rgb("#F6EEE6"), tracking: 0.8pt)[TOTALE #d.totale PUNTI])
  }
]
#if fine != none {
  block(width: 100%, fill: if fine.giusto { rgb("#1E9E57") } else { rosso }, inset: (x: 16pt, y: 7pt),
    align(center, text(10.5pt, weight: "bold", fill: white)[#fine.testo]))
}
#if d.at("sfida", default: none) != none and d.sfida.at("verdetto", default: none) != none {
  block(width: 100%, fill: nero, inset: (x: 16pt, y: 8pt), align(center, text(13pt, weight: "bold", fill: rgb("#F6EEE6"))[#d.sfida.verdetto]))
}

#let etichetta(t) = text(7pt, weight: "bold", fill: grigio, tracking: 0.7pt)[#upper(t)]

// ── testata ──
#block(width: 100%, fill: gradient.linear(viola_scuro, viola, angle: 0deg), inset: (x: 16pt, top: 14pt, bottom: 12pt))[
  #grid(columns: (auto, 1fr), column-gutter: 14pt, align: horizon,
    box(width: 74pt, height: 74pt, radius: 50%, clip: true, fill: lilla, stroke: 2.5pt + white.transparentize(40%),
      // stesse proporzioni di /carriera: foto 520×380 alta 1,2 volte il tondo, centrata, un filo più su
      if not su("nome") { align(center + horizon, text(34pt, weight: "bold", fill: viola_scuro)[?]) }
      else if d.foto != "" { place(top + left, dx: -24pt, dy: -3.5pt, image(d.foto, height: 89pt, width: 122pt)) }
      else { align(center + horizon, text(24pt, weight: "bold", fill: viola_scuro)[#d.iniziali]) }),
    stack(spacing: 5pt,
      if su("nome") { text(18pt, weight: "bold", fill: white)[#d.nome] } else { text(18pt, weight: "bold", fill: white.transparentize(30%))[? ? ?] },
      if not su("eta") { lucchetto(w: 150pt, h: 13pt) } else if d.nascita != "" { evid("eta", r: 3pt, box(inset: (x: 3pt, y: 2pt), text(8.5pt, fill: white.transparentize(20%))[#d.nascita])) },
      if not su("nba") { lucchetto(w: 110pt, h: 15pt) } else if d.espn { evid("nba", r: 3pt, box(inset: (x: 2pt, y: 2pt),
        [#box(fill: white, radius: 3pt, inset: (x: 5pt, y: 2.5pt), text(8.5pt, weight: "bold", fill: viola_scuro)[#d.nba])
         #if d.status != "" {
           let c = if d.status_k == "out" { rgb("#FF8A7A") } else { rgb("#FFC46B") }
           [#h(4pt) #box(fill: c.transparentize(80%), stroke: 0.6pt + c, radius: 3pt, inset: (x: 4pt, y: 2pt), text(7pt, weight: "bold", fill: c)[#d.status])
            #h(3pt) #text(7.5pt, fill: white.transparentize(15%))[#d.status_det]]
         }]))
      } else { text(8pt, style: "italic", fill: white.transparentize(20%))[NBA: non abbinato a ESPN (niente statistiche)] },
      if su("nba") and d.prossima != "" { evid("nba", r: 3pt, box(inset: (x: 2pt, y: 2pt), text(8pt, fill: white.transparentize(15%))[📅 Prossima: #d.prossima])) }))
  #v(12pt)
  // il primo riquadro (la fantamedia) acceso: giallo-arancio su viola
  #let riquadro(r, acceso, chiaro: false) = box(fill: if acceso { gradient.linear(rgb("#FFD23F"), rgb("#FF9F1C"), angle: 0deg) } else if chiaro { white.transparentize(72%) } else { white.transparentize(88%) },
    radius: 6pt, inset: (x: 9pt, y: 6pt), width: 100%,
    stack(spacing: 3pt, text(6.5pt, weight: "bold", fill: if acceso { viola_scuro.transparentize(20%) } else { white.transparentize(30%) }, tracking: 0.6pt)[#upper(r.t)],
      text(15pt, weight: "bold", fill: if acceso { viola_scuro } else { white })[#r.v],
      text(6.5pt, fill: if acceso { viola_scuro.transparentize(25%) } else { white.transparentize(30%) })[#r.s]))
  #grid(columns: (1fr,) * calc.max(d.riquadri.len(), 4), column-gutter: 6pt,
    ..d.riquadri.enumerate().map(((i, r)) => {
      let k = if i == 0 { "fm" } else if i == 1 { "min" } else if i == 2 { "u5" } else { "mp" }   // v8.5.0: ultime 5 e migliore/peggiore separati
      if su(k) { evid(k, riquadro(r, i == 0)) } else { box(width: 100%, height: 41pt, radius: 6pt, fill: white.transparentize(88%),
        stroke: (paint: white.transparentize(60%), dash: "dashed", thickness: 0.7pt), inset: (x: 9pt, y: 6pt),
        stack(spacing: 8pt, text(6.5pt, weight: "bold", fill: white.transparentize(30%), tracking: 0.6pt)[#upper(r.t)], align(center, text(11pt)[🔒]))) }
    }))
  // v7.18.0 (Luca, 18/11; mockup approvato): lo storico, un rigo con la scritta e sotto stagione passata e carriera,
  // larghi il doppio e più chiari
  #if d.at("storico", default: ()).len() > 0 {
    v(8pt)
    grid(columns: (auto, 1fr), column-gutter: 6pt, align: horizon,
      text(6.5pt, weight: "bold", fill: white.transparentize(35%), tracking: 0.8pt)[STORICO],
      line(length: 100%, stroke: 0.6pt + white.transparentize(65%)))
    v(6pt)
    grid(columns: (1fr,) * d.storico.len(), column-gutter: 6pt, ..d.storico.map(r => if su("storico") { evid("storico", riquadro(r, false, chiaro: true)) } else {
      box(width: 100%, height: 41pt, radius: 6pt, fill: white.transparentize(82%), stroke: (paint: white.transparentize(55%), dash: "dashed", thickness: 0.7pt),
        inset: (x: 9pt, y: 6pt), stack(spacing: 8pt, text(6.5pt, weight: "bold", fill: white.transparentize(30%), tracking: 0.6pt)[#upper(r.t)], align(center, text(11pt)[🔒]))) }))
  }
]

// ── fantabasket ──
#let f = d.fanta
#let cf = if su("fanta") { rgb(f.colore) } else { rgb("#C9C2D9") }
#block(width: 100%, inset: (x: 16pt, top: 12pt, bottom: 4pt))[
  #etichetta("Fantabasket")
  #v(5pt)
  #block(width: 100%, radius: 6pt, stroke: 0.8pt + if f.tipo == "diritti" and su("fanta") { cf } else { bordo }, clip: true,
    fill: if f.tipo == "fa" and su("fanta") { rgb("#EEF8F2") } else { white })[
    #block(inset: (x: 10pt, y: 7pt), width: 100%, stroke: (left: 5pt + cf))[
      #grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
        stack(spacing: 4pt,
          if su("fanta") { evid("fanta", r: 3pt, box(inset: (x: 3pt, y: 2pt), text(11pt, weight: "bold", fill: cf)[#f.squadra])) } else { lucchetto(w: 130pt, h: 15pt, chiaro: false) },
          // v7.16.0 (Luca, 16/11; mockup approvato): il contratto in evidenza, come nel roster (importo e anni in una
          // bolla del colore della squadra), il resto accanto; diritti e free agent restano in testo
          if not su("contratto") { lucchetto(w: 170pt, h: 24pt, chiaro: false) } else if f.at("importo", default: "") != "" { evid("contratto", r: 5pt,
            grid(columns: (auto, 1fr), column-gutter: 7pt, align: horizon,
              box(fill: cf.lighten(72%), stroke: 0.8pt + cf.lighten(30%), radius: 5pt, inset: (x: 8pt, y: 4pt),
                grid(columns: (auto, auto), column-gutter: 8pt, align: horizon,
                  text(14pt, weight: "bold", fill: rgb("#1a1a1a"))[#f.importo],
                  text(12pt, fill: rgb("#1a1a1a"))[#f.anni])),
              text(7.5pt, fill: grigio)[#f.contratto_sotto]))
          } else { evid("contratto", r: 3pt, box(inset: 2pt, text(8pt)[#f.contratto])) },
          // il draft dei rookie, firmati e diritti (v7.9.2, Luca 14/11)
          ..(if su("contratto") and f.at("draft", default: "") != "" { (box(fill: lilla, radius: 3pt, inset: (x: 5pt, y: 2.5pt),
            text(7.5pt, fill: viola_scuro)[#f.draft]),) } else { () })),
        stack(spacing: 4pt,
          if f.tipo == "firmato" and su("contratto") {
            align(right)[#text(7pt, fill: grigio)[ruolo] #if f.ruolo != "" {
              evid("contratto", r: 3pt, box(fill: viola, radius: 3pt, inset: (x: 5pt, y: 2pt), text(8pt, weight: "bold", fill: white)[#f.ruolo]))
            } else { text(7.5pt, style: "italic", fill: grigio)[#f.ruolo_txt] }]
          },
          align(right)[#text(7pt, fill: grigio)[eleggibile] #if not su("eta") { lucchetto(w: 90pt, h: 12pt, chiaro: false) } else if d.pos.len() == 0 { text(7.5pt, style: "italic", fill: grigio)[non registrate] } else { evid("eta", r: 3pt, box(inset: 1.5pt, {
            for p in ("PG", "SG", "SF", "PF", "C") {
              let si = p in d.pos
              box(fill: if si { lilla } else { white }, stroke: 0.5pt + if si { viola_medio } else { bordo }, radius: 2pt, inset: (x: 3pt, y: 1.5pt),
                text(7pt, weight: "bold", fill: if si { viola } else { rgb("#C9C2D9") })[#p])
              h(1.5pt)
            }
          })) }]))
      #if f.nota != "" and su("contratto") { v(5pt); text(6.8pt, style: "italic", fill: grigio)[#f.nota] }
    ]
  ]
]

// ── le 9 categorie ──
#if d.medie.len() > 0 {
  block(width: 100%, inset: (x: 16pt, top: 10pt, bottom: 4pt))[
    #etichetta("Stagione " + d.stagione + " · le 9 categorie, a partita")
    #v(5pt)
    #grid(columns: (1fr,) * d.medie.len(), column-gutter: 3.5pt,
      ..d.medie.map(m => {
        let k = if m.t in ("pts", "reb", "ast") { m.t } else { "resto" }
        evid(k, r: 4pt, box(fill: if nuovo(k) { rgb("#DCFCE7") } else { lilla2 }, radius: 4pt, inset: (y: 5pt), width: 100%, align(center, stack(spacing: 3pt,
          if su(k) { text(12pt, weight: "bold")[#m.v] } else { text(12pt)[🔒] }, text(6.5pt, fill: grigio)[#m.t]))))
      }))
    #v(5pt)
    #if su("resto") { evid("resto", r: 3pt, box(inset: 2pt, text(7.5pt, fill: grigio)[#d.sotto_medie])) }
  ]
} else if d.nota_stagione != "" {
  block(width: 100%, inset: (x: 16pt, top: 10pt, bottom: 4pt))[
    #etichetta("Stagione " + d.stagione) #v(5pt) #text(8pt, style: "italic", fill: grigio)[#d.nota_stagione]]
}

// ── ultime partite ──
#if d.ultime.len() > 0 and not su("ultime") {
  block(width: 100%, inset: (x: 16pt, top: 10pt, bottom: 6pt))[#etichetta("Ultime partite") #v(4pt) #lucchetto(h: 60pt, chiaro: false)]
} else if d.ultime.len() > 0 {
  block(width: 100%, inset: (x: 16pt, top: 10pt, bottom: 6pt))[
    #etichetta("Ultime partite")
    #v(4pt)
    #let fps = d.ultime.filter(u => u.fp != none).map(u => u.fp)
    #let mx = if fps.len() > 0 { calc.max(..fps, 1) } else { 1 }
    #evid("ultime", r: 3pt, box(width: 100%, table(columns: (34pt, 50pt, 1fr, 96pt), stroke: (x, y) => (bottom: 0.5pt + bordo), inset: (x: 4pt, y: 5pt),
      align: horizon,
      ..d.ultime.map(u => (
        // v7.20.1 (Luca, 21/11, mockup approvato): sotto la data la giornata del fantabasket, sotto l'avversario dov'era
        stack(spacing: 2.5pt, text(8pt, fill: grigio)[#u.data],
          if u.at("giornata", default: none) != none { text(6.3pt, weight: "bold", fill: grigio)[G#u.giornata] }),
        stack(spacing: 2.5pt, text(8pt, weight: "bold")[#u.avv],
          if u.at("dove", default: none) != none {
            let col = (quintetto: rgb("#16A34A"), panca: rgb("#D97706"), tribuna: rgb("#6B7280"), fa: rgb("#0EA5E9")).at(u.dove)
            let lab = (quintetto: "QUINTETTO", panca: "PANCA", tribuna: "TRIBUNA", fa: "FREE AG.").at(u.dove)
            box(fill: col, radius: 2pt, inset: (x: 2.5pt, y: 1.5pt), text(5pt, weight: "bold", fill: white, tracking: 0.2pt)[#lab])
          }),
        if u.fp == none { text(8pt, style: "italic", fill: grigio)[#u.riga] } else { text(7.5pt)[#u.riga] },
        if u.fp == none { [] } else {
          box(grid(columns: (auto, auto), column-gutter: 4pt, align: horizon,
            box(width: calc.max(58pt * u.fp / mx, 1pt), height: 7pt, radius: 2pt, fill: if u.fp == mx { oro } else { viola_medio }),
            text(8.5pt, weight: "bold")[#u.fpt]))
        })).flatten())))
  ]
}
#block(inset: (x: 16pt, top: 4pt, bottom: 12pt), text(6.5pt, fill: grigio)[Dati NBA: tabellini, roster e infortunati di ESPN · stagione passata: Basketball-Reference])
