"""
Mutation testing mirato (eseguito il 12/12, salvato nella v8.25.0): quanto valgono davvero le prove sui file dove un errore fa più danni.

Per ogni file di un'area introduce un piccolo errore alla volta (un mutante: `<` → `<=`, `+` → `-`, `and` → `or`,
un numero spostato di uno, `True` ↔ `False`, una condizione negata, un `return` che restituisce None) e lancia solo
le prove di quel file. Se le prove falliscono il mutante è «ucciso»; se passano è «sopravvissuto»: quel pezzo di
codice è eseguito ma non controllato davvero. Alla fine un .md con i sopravvissuti (riga, codice, mutazione).

Si lancia in un ambiente di prova separato, mai sul server (le prove svuotano le tabelle: tests/guardia.py le blocca
comunque), con più lavoratori in parallelo: ognuno ha la sua copia del repo e il suo database (PGURL_BASE + _N).
Come è stato eseguito e cosa ha trovato: README.md qui accanto.

    python3 strumenti/mutanti/mutanti.py --area calcolo --lavoratori 6
    python3 strumenti/mutanti/mutanti.py --file shared/cap.py --prove cap_condiviso,dieci_giorni
    python3 strumenti/mutanti/mutanti.py --elenco
"""
import argparse
import ast
import copy
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime

RADICE = os.environ.get("MUTANTI_RADICE") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AREE = {
    "calcolo": [("fantabasket-loucabot/calcolo.py", ["louca_calcolo_regole", "louca_calcolo", "louca_risultati", "louca_archivio_calcolo", "louca_media_bref",
                                                     "louca_fortuna_calendario"])],
    "quote": [("fantabasket-loucabot/quote.py", ["louca_quote", "louca_controlli_mensili"])],
    "schedine": [("fantabasket-giochi/schedine.py", ["giochi_schedine", "giochi_admin"])],
    "toto": [("fantabasket-giochi/toto.py", ["giochi_toto", "giochi_admin"])],
    "cap": [("shared/cap.py", ["cap_condiviso", "dieci_giorni", "penalita_cap", "cap_funzioni"])],
    "playoff": [("fantabasket-loucabot/playoff.py", ["louca_playoff", "louca_prova_playoff", "louca_scenari"])],
    "lottery": [("shared/lottery.py", ["lottery", "louca_sorteggio"]), ("fantabasket-main/handlers/lottery.py", ["lottery"])],
}
AREE["tutto"] = [x for k in ("calcolo", "quote", "schedine", "toto", "cap", "playoff", "lottery") for x in AREE[k]]

CONFRONTI = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
             ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
OPERAZIONI = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Div,
              ast.Mod: ast.FloorDiv, ast.Pow: ast.Mult}
SIMBOLI = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!=", ast.In: "in",
           ast.NotIn: "not in", ast.Is: "is", ast.IsNot: "is not", ast.Add: "+", ast.Sub: "-", ast.Mult: "*",
           ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**"}


# ── i mutanti ───────────────────────────────────────────────────────────────────

def _da_saltare(nodo, genitori) -> bool:
    """Niente mutanti nei messaggi di log, nelle f-string, nelle docstring, nelle annotazioni di tipo."""
    for g in genitori:
        if isinstance(g, ast.JoinedStr):
            return True
        if isinstance(g, ast.Call) and isinstance(g.func, ast.Attribute) and isinstance(g.func.value, ast.Name) \
                and g.func.value.id in ("logger", "logging", "log"):
            return True
        if isinstance(g, (ast.arg, ast.AnnAssign)) and getattr(g, "annotation", None) is not None:
            if nodo is g.annotation or _dentro(nodo, g.annotation):
                return True
    return False


def _dentro(nodo, radice) -> bool:
    return any(n is nodo for n in ast.walk(radice))


def mutanti(sorgente: str) -> list[dict]:
    """Ogni mutante: {riga, descr, albero} (l'albero già mutato, da ast.unparse)."""
    albero = ast.parse(sorgente)
    genitori = {}
    for g in ast.walk(albero):
        for f in ast.iter_child_nodes(g):
            genitori[f] = g

    def catena(n):
        out = []
        while n in genitori:
            n = genitori[n]
            out.append(n)
        return out

    trovati = []
    for i, n in enumerate(ast.walk(albero)):
        if not hasattr(n, "lineno") or _da_saltare(n, catena(n)):
            continue
        cambi = []
        if isinstance(n, ast.Compare):
            for k, op in enumerate(n.ops):
                if type(op) in CONFRONTI:
                    cambi.append((f"{SIMBOLI[type(op)]} → {SIMBOLI[CONFRONTI[type(op)]]}", ("ops", k, CONFRONTI[type(op)]())))
        elif isinstance(n, ast.BinOp) and type(n.op) in OPERAZIONI:
            cambi.append((f"{SIMBOLI[type(n.op)]} → {SIMBOLI[OPERAZIONI[type(n.op)]]}", ("op", None, OPERAZIONI[type(n.op)]())))
        elif isinstance(n, ast.BoolOp):
            nuovo = ast.Or() if isinstance(n.op, ast.And) else ast.And()
            cambi.append(("and → or" if isinstance(n.op, ast.And) else "or → and", ("op", None, nuovo)))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            cambi.append(("not tolto", ("not", None, None)))
        elif isinstance(n, ast.Constant) and type(n.value) in (int, float) and not isinstance(n.value, bool):
            if not isinstance(genitori.get(n), ast.Expr):
                cambi.append((f"{n.value!r} → {n.value + 1!r}", ("valore", None, n.value + 1)))
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool):
            cambi.append((f"{n.value} → {not n.value}", ("valore", None, not n.value)))
        elif isinstance(n, ast.If) and not isinstance(n.test, ast.UnaryOp):
            cambi.append(("condizione negata", ("if", None, None)))
        elif isinstance(n, ast.Return) and n.value is not None and not (isinstance(n.value, ast.Constant) and n.value.value is None):
            cambi.append(("return → return None", ("return", None, None)))
        for descr, (tipo, k, val) in cambi:
            trovati.append({"indice": i, "riga": n.lineno, "descr": descr, "tipo": tipo, "k": k, "val": val})
    return trovati


def applica(sorgente: str, m: dict) -> str:
    albero = ast.parse(sorgente)
    for i, n in enumerate(ast.walk(albero)):
        if i != m["indice"]:
            continue
        t = m["tipo"]
        if t == "ops":
            n.ops[m["k"]] = copy.deepcopy(m["val"])
        elif t == "op":
            n.op = copy.deepcopy(m["val"])
        elif t == "not":
            sost = n.operand
            g = _genitore(albero, n)
            _sostituisci(g, n, sost)
        elif t == "valore":
            n.value = m["val"]
        elif t == "if":
            n.test = ast.UnaryOp(op=ast.Not(), operand=n.test)
        elif t == "return":
            n.value = ast.Constant(value=None)
        break
    ast.fix_missing_locations(albero)
    return ast.unparse(albero)


def _genitore(albero, figlio):
    for g in ast.walk(albero):
        for campo, valore in ast.iter_fields(g):
            if valore is figlio or (isinstance(valore, list) and any(v is figlio for v in valore)):
                return g
    return None


def _sostituisci(g, vecchio, nuovo):
    for campo, valore in ast.iter_fields(g):
        if valore is vecchio:
            setattr(g, campo, nuovo)
            return
        if isinstance(valore, list):
            for k, v in enumerate(valore):
                if v is vecchio:
                    valore[k] = nuovo
                    return


# ── le prove ────────────────────────────────────────────────────────────────────

def prova(cartella: str, prove: list[str], pgurl: str, limite: float) -> tuple[bool, float, str]:
    """(passate, secondi, coda dell'output)."""
    t0 = time.time()
    try:
        r = subprocess.run(["bash", "tests/run.sh", *prove], cwd=cartella, capture_output=True, text=True, timeout=limite,
                           env={**os.environ, "PGURL": pgurl, "PYTHONDONTWRITEBYTECODE": "1"})
        out = r.stdout + r.stderr
        passate = r.returncode == 0 and "❌ FAIL" not in out and "Tutte le prove passate" in out
        if not passate:
            with open(os.path.join(tempfile.gettempdir(), "mutanti_ultimo_fallimento.log"), "w") as h:
                h.write(out)
        return passate, time.time() - t0, out[-600:]
    except subprocess.TimeoutExpired:
        return False, time.time() - t0, "tempo scaduto"


def prepara_db(url: str) -> None:
    """Il database del lavoratore da zero, come in tests/README.md: schema.sql e bref_schema.sql."""
    import psycopg2
    from urllib.parse import urlparse
    u = urlparse(url)
    nome = u.path.lstrip("/")
    if u.hostname not in ("localhost", "127.0.0.1") or nome == "fantabasket":
        sys.exit(f"⛔ {url}: solo un PostgreSQL di prova in locale.")
    c = psycopg2.connect(url.replace(f"/{nome}", "/postgres"))
    c.autocommit = True
    c.cursor().execute(f'DROP DATABASE IF EXISTS "{nome}"')
    modello = os.environ.get("MUTANTI_MODELLO")          # un database di prova già pronto (es. fbt dopo la suite)
    if modello:
        c.cursor().execute(f'CREATE DATABASE "{nome}" TEMPLATE "{modello}"')
        c.close()
        return
    c.cursor().execute(f'CREATE DATABASE "{nome}"')
    c.close()
    c = psycopg2.connect(url)
    c.autocommit = True
    for f in ("schema.sql", "bref_schema.sql"):
        c.cursor().execute(open(os.path.join(RADICE, "fantabasket-main", f)).read())
    c.close()


def copia_repo(dest: str) -> None:
    # niente secrets/ né config/ della radice (tests/config serve: si toglie solo quella in cima)
    def via(cartella, nomi):
        fuori = {n for n in nomi if n in (".git", "__pycache__", "risultati", "node_modules", ".ripristino") or n.endswith(".db")}
        if os.path.abspath(cartella) == RADICE:
            fuori |= {n for n in nomi if n in ("secrets", "config")}
        return fuori
    shutil.copytree(RADICE, dest, ignore=via)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--area", choices=sorted(AREE))
    ap.add_argument("--file")
    ap.add_argument("--prove", help="nomi delle prove, separati da virgole (con --file)")
    ap.add_argument("--lavoratori", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--pgurl-base", default=os.environ.get("PGURL_BASE", "postgresql://fb:fb@localhost/fbt"))
    ap.add_argument("--max", type=int, default=0, help="al massimo tanti mutanti per file (per una prova veloce)")
    ap.add_argument("--elenco", action="store_true", help="solo quanti mutanti per file, senza lanciare niente")
    ap.add_argument("--uscita", default=os.path.join(RADICE, "strumenti", "mutanti", "risultati"))
    a = ap.parse_args()
    if a.file:
        lavori = [(a.file, [x for x in (a.prove or "").split(",") if x])]
        if not lavori[0][1]:
            sys.exit("Con --file serve anche --prove.")
    elif a.area:
        lavori = AREE[a.area]
    else:
        lavori = AREE["tutto"] if a.elenco else sys.exit("Scegli --area o --file (o --elenco).")
    if a.elenco:
        for f, pp in lavori:
            print(f"{f}: {len(mutanti(open(os.path.join(RADICE, f)).read()))} mutanti · prove {', '.join(pp)}")
        return
    os.makedirs(a.uscita, exist_ok=True)
    base = tempfile.mkdtemp(prefix="mutanti_")
    copie = []
    for k in range(a.lavoratori):
        d = os.path.join(base, f"l{k + 1}")
        copia_repo(d)
        prepara_db(f"{a.pgurl_base}_{k + 1}")
        copie.append((d, f"{a.pgurl_base}_{k + 1}"))
    righe_md = [f"# Mutation testing · {a.area or a.file} · {datetime.now():%d/%m/%Y %H:%M}", ""]
    totali = {"uccisi": 0, "sopravvissuti": 0, "errori": 0}
    for f, pp in lavori:
        sorgente = open(os.path.join(RADICE, f)).read()
        mm = mutanti(sorgente)
        if a.max:
            mm = mm[:: max(1, len(mm) // a.max)][: a.max]
        ok, durata, coda = prova(copie[0][0], pp, copie[0][1], 3600)
        if not ok:
            print(f"⛔ {f}: le prove non passano nemmeno senza mutanti, salto.\n{coda}")
            righe_md += [f"## {f}", "", "⛔ Le prove non passano senza mutanti: saltato.", "", "```", coda, "```", ""]
            continue
        limite = max(60.0, durata * 3)
        print(f"▶ {f}: {len(mm)} mutanti, prove {', '.join(pp)} ({durata:.0f} s l'una), {a.lavoratori} lavoratori")
        coda_lavori = queue.Queue()
        for m in mm:
            coda_lavori.put(m)
        esiti, blocco = [], threading.Lock()
        linee = sorgente.splitlines()

        def lavora(cartella, pgurl):
            dest = os.path.join(cartella, f)
            while True:
                try:
                    m = coda_lavori.get_nowait()
                except queue.Empty:
                    return
                try:
                    with open(dest, "w") as h:
                        h.write(applica(sorgente, m))
                    passate, sec, _ = prova(cartella, pp, pgurl, limite)
                    stato = "sopravvissuto" if passate else "ucciso"
                except Exception as err:                       # mutante che non compila o non si applica
                    stato, sec = "errore", 0
                    m["errore"] = str(err)
                finally:
                    with open(dest, "w") as h:
                        h.write(sorgente)
                with blocco:
                    esiti.append({**m, "stato": stato})
                    fatti = len(esiti)
                    print(f"  {fatti}/{len(mm)} riga {m['riga']}: {m['descr']} → {stato}", flush=True)

        fili = [threading.Thread(target=lavora, args=c) for c in copie]
        for t in fili:
            t.start()
        for t in fili:
            t.join()
        vivi = sorted((x for x in esiti if x["stato"] == "sopravvissuto"), key=lambda x: x["riga"])
        uccisi = sum(1 for x in esiti if x["stato"] == "ucciso")
        err = sum(1 for x in esiti if x["stato"] == "errore")
        totali["uccisi"] += uccisi
        totali["sopravvissuti"] += len(vivi)
        totali["errori"] += err
        punteggio = uccisi / max(1, uccisi + len(vivi))
        righe_md += [f"## {f}", "", f"Prove: {', '.join(pp)} · mutanti {len(esiti)} · uccisi {uccisi} · sopravvissuti {len(vivi)}"
                     f" · non applicabili {err} · **punteggio {punteggio:.0%}**", ""]
        if vivi:
            righe_md += ["| Riga | Codice | Mutazione |", "|---|---|---|"]
            for x in vivi:
                codice = linee[x["riga"] - 1].strip().replace("|", "\\|")[:110] if x["riga"] <= len(linee) else ""
                righe_md.append(f"| {x['riga']} | `{codice}` | {x['descr']} |")
            righe_md.append("")
    righe_md.insert(2, f"Totale: uccisi {totali['uccisi']}, sopravvissuti {totali['sopravvissuti']}, non applicabili "
                       f"{totali['errori']}. Un sopravvissuto = le prove passano anche col codice sbagliato: o manca una "
                       "prova, o il mutante è equivalente (non cambia niente davvero).\n")
    nome = os.path.join(a.uscita, f"mutanti_{a.area or os.path.basename(a.file).replace('.py', '')}_{datetime.now():%Y%m%d_%H%M}.md")
    with open(nome, "w") as h:
        h.write("\n".join(righe_md) + "\n")
    shutil.rmtree(base, ignore_errors=True)
    print(f"\n✅ Fatto: {nome}")


if __name__ == "__main__":
    main()
