"""
Tema scuro della dashboard (v9.4.10, Luca 23/12: «serve un tema scuro per la Dashboard, è troppo chiara»): legge
fantabasket-dashboard/static/stile.css e riscrive, tra i due segni TEMA SCURO in fondo al file, le regole `.scuro …`
con i colori girati: gli sfondi chiari diventano scuri (stessa tinta), i testi scuri chiari, i bordi grigi scuri; gli
sfondi già scuri (barra in alto, bottoni) restano. Da rilanciare quando si cambiano i colori del foglio:

    python3 strumenti/tema_scuro_dashboard.py
"""
import colorsys
import os
import re

QUI = os.path.dirname(os.path.abspath(__file__))
CSS = os.path.join(QUI, "..", "fantabasket-dashboard", "static", "stile.css")
INIZIO, FINE = "/* ── TEMA SCURO (generato da strumenti/tema_scuro_dashboard.py: non toccare a mano) ── */", "/* ── FINE TEMA SCURO ── */"
HEX = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def esa(r, g, b) -> str:
    return "#" + "".join(f"{round(max(0, min(1, x)) * 255):02x}" for x in (r, g, b))


def gira(h: str, tipo: str) -> str | None:
    """Il colore per il tema scuro, o None se resta com'è."""
    r, g, b = rgb(h)
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    if tipo == "sfondo":
        if ll < 0.45:
            return None                                   # già scuro (barra, bottoni): resta
        nuovo_l = 0.10 + (1 - ll) * 0.55                  # bianco → 0.10, grigino → un po' più chiaro
        return esa(*colorsys.hls_to_rgb(hh, min(nuovo_l, 0.24), min(ss, 0.45)))
    if tipo == "bordo":
        return esa(*colorsys.hls_to_rgb(hh, 0.22 + (1 - ll) * 0.25, min(ss, 0.3)))
    # testo
    if ll > 0.6:
        return None                                       # già chiaro (sulla barra, sui bottoni): resta
    return esa(*colorsys.hls_to_rgb(hh, 0.93 - ll * 0.45, min(ss, 0.6)))


def tipo_di(prop: str) -> str | None:
    prop = prop.strip()
    if prop.startswith("background"):
        return "sfondo"
    if "border" in prop or prop.startswith("outline") or prop == "box-shadow":
        return "bordo"
    if prop in ("color", "fill", "caret-color", "text-decoration-color"):
        return "testo"
    return None


def regole(css: str):
    """(selettori, dichiarazioni) delle regole fuori dalle @media."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    i = 0
    while i < len(css):
        if css.startswith("@media", i):                  # le @media le salto (lì solo misure)
            j, livello = css.index("{", i) + 1, 1
            while livello:
                livello += {"{": 1, "}": -1}.get(css[j], 0)
                j += 1
            i = j
            continue
        a = css.find("{", i)
        if a < 0:
            break
        b = css.index("}", a)
        yield css[i:a].strip(), css[a + 1:b]
        i = b + 1


def genera(css: str) -> str:
    prima, _, resto = css.partition(INIZIO)
    dopo = resto.partition(FINE)[2] if resto else ""     # quello aggiunto dopo il tema resta (e conta)
    base = (prima.rstrip() + "\n" + dopo.strip() + "\n").replace("\n\n", "\n")
    fuori = ["html.scuro{color-scheme:dark}", "html.scuro body{background:#14161c;color:#dde2ea}",
             "html.scuro img{opacity:.96}", "html.scuro input,html.scuro textarea,html.scuro select{background:#1e222b;color:#dde2ea;border-color:#3a404c}"]
    for sel, corpo in regole(base):
        if not sel or sel.startswith("@"):
            continue
        nuove = []
        for d in corpo.split(";"):
            if ":" not in d:
                continue
            prop, val = d.split(":", 1)
            t = tipo_di(prop)
            if not t or not HEX.search(val):
                continue
            v2 = HEX.sub(lambda m: gira(m.group(0), t) or m.group(0), val)
            if v2 != val:
                nuove.append(f"{prop.strip()}:{v2.strip()}")
        if nuove:
            sel2 = ",".join("html.scuro " + s.strip() for s in sel.split(","))
            fuori.append(f"{sel2}{{{';'.join(nuove)}}}")
    return base + "\n" + INIZIO + "\n" + "\n".join(fuori) + "\n" + FINE + "\n"


if __name__ == "__main__":
    s = open(CSS, encoding="utf-8").read()
    n = genera(s)
    open(CSS, "w", encoding="utf-8").write(n)
    print(f"{n.split(INIZIO)[1].count(chr(10)) - 1} righe del tema scuro in {os.path.relpath(CSS)}")
