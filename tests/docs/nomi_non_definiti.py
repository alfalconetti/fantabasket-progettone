"""v8.34.0 (Luca 17/12: /partita Henry Brownie → NameError("name 'x' is not defined")): nessun nome usato senza essere
definito nel codice dei bot (pyflakes, solo «undefined name»: lì una riga che non gira mai nelle prove fa cadere il
comando). Senza pyflakes installato la prova lo dice e passa."""
import os
import subprocess
import sys

ok = lambda c, m: print(("✅" if c else "❌ FAIL"), m)
radice = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import pyflakes  # noqa: F401
except ImportError:
    print("⚠️ pyflakes non installato (pip install pyflakes): controllo saltato")
    print("Tutte le prove passate.")
    sys.exit(0)
file = []
for base, dirs, nomi in os.walk(radice):
    dirs[:] = [d for d in dirs if d not in (".git", "tests", "node_modules", "__pycache__", "config", "secrets")]
    file += [os.path.join(base, n) for n in nomi if n.endswith(".py")]
r = subprocess.run([sys.executable, "-m", "pyflakes", *file], capture_output=True, text=True)
errori = [x.replace(radice + os.sep, "") for x in (r.stdout + r.stderr).splitlines() if "undefined name" in x]
ok(len(file) > 50 and not errori, f"nessun nome non definito in {len(file)} file" + ("".join("\n   " + x for x in errori)))
