"""Read-only structure stats of the largest modules and per-version script similarity."""
import ast, difflib, re, subprocess
from pathlib import Path
ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
for f in ["marketdata/services/estimation_preparation.py", "marketdata/services/formation_panel.py", "marketdata/services/panel_release.py"]:
    src = (ROOT / f).read_text(encoding="utf8")
    t = ast.parse(src)
    defs = [(n.end_lineno - n.lineno + 1, n.name) for n in t.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    lines = src.splitlines()
    print(f, "bytes", len(src.encode()), "lines", len(lines), "avg", sum(map(len, lines)) // len(lines), "over160", sum(len(x) > 160 for x in lines), "over300", sum(len(x) > 300 for x in lines), "toplevel defs", len(defs))
    print("  longest:", sorted(defs, reverse=True)[:8])
files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf8").stdout.splitlines()
for v in ["v15_5", "v16", "v16_1", "v16_2"]:
    s = [f for f in files if f.endswith((".py", ".sh")) and re.search(rf"data/audits/[a-z_]*{v}_2026", f)]
    print(v, "scripts", len(s), "lines", sum(len((ROOT / f).read_text(encoding="utf8", errors="replace").splitlines()) for f in s))
def norm(t, v, d):
    return t.replace(v, "VX").replace(v.replace("_", "."), "VX").replace(d, "DATE")
a = [f for f in files if f.endswith((".py", ".sh")) and re.search(r"data/audits/[a-z_]*v16_1_20261029", f)]
b = [f for f in files if f.endswith((".py", ".sh")) and re.search(r"data/audits/[a-z_]*v16_2_20261030", f)]
pairs = []
for f in b:
    g = f.replace("v16_2", "v16_1").replace("20261030", "20261029")
    if g in a:
        x = norm((ROOT / g).read_text(encoding="utf8", errors="replace"), "v16_1", "20261029").splitlines()
        y = norm((ROOT / f).read_text(encoding="utf8", errors="replace"), "v16_2", "20261030").splitlines()
        r = difflib.SequenceMatcher(None, x, y, autojunk=False).ratio()
        pairs.append((round(r, 2), f.split("/")[-1], len(y)))
pairs.sort()
print("v16_2 vs v16_1 same-name scripts:", len(pairs), "of", len(b), "mean ratio", round(sum(p[0] for p in pairs) / max(1, len(pairs)), 2))
print(" least similar", pairs[:6])
print(" >=0.9:", sum(p[0] >= .9 for p in pairs))
