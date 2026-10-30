"""Read-only map: import graph, dead modules, tests per module, tests without assertions, unused top-level functions."""
import ast, json, re, subprocess, sys
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
files = subprocess.run(["git", "ls-files", "*.py"], cwd=ROOT, capture_output=True, text=True, encoding="utf8").stdout.splitlines()
pkg = {}
for f in files:
    if f.startswith(("marketdata/", "ui/")):
        m = f[:-3].replace("/", ".")
        m = m.removesuffix(".__init__")
        pkg[m] = f


def imports_of(path, modname=None):
    try:
        tree = ast.parse((ROOT / path).read_text(encoding="utf8", errors="replace"))
    except SyntaxError as e:
        print("SYNTAX", path, e)
        return set(), None
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            if n.level and modname:
                parts = modname.split(".")
                base = ".".join(parts[: -n.level] + ([n.module] if n.module else []))
            out.add(base)
            out.update(f"{base}.{a.name}" for a in n.names)
    # strings with module paths (importlib, -m)
    src = (ROOT / path).read_text(encoding="utf8", errors="replace")
    out.update(re.findall(r"marketdata(?:\.[a-z_0-9]+)+", src))
    return out, tree


importers = defaultdict(set)
trees = {}
for f in files:
    mod = f[:-3].replace("/", ".")
    imps, tree = imports_of(f, mod)
    trees[f] = tree
    for i in imps:
        cand = i
        while cand:
            if cand in pkg:
                importers[cand].add(f)
                break
            cand = cand.rpartition(".")[0]

ui_pages = {f for f in pkg.values() if f.startswith("ui/app_pages")}
print("== modules without any importer in tracked .py (prod=marketdata+ui+scripts; test; data)")
rows = []
for m, f in sorted(pkg.items()):
    imp = importers[m] - {f}
    prod = [x for x in imp if x.startswith(("marketdata/", "ui/", "scripts/"))]
    tests = [x for x in imp if x.startswith("tests/")]
    data = [x for x in imp if x.startswith("data/")]
    size = (ROOT / f).stat().st_size
    rows.append((m, f, size, len(prod), len(tests), len(data)))
    if not prod and f not in ui_pages and not f.endswith("__init__.py"):
        print(f"  {m}: {size//1024} KB prod=0 tests={len(tests)} data={len(data)}")
print("== large modules by tests importing directly")
for m, f, size, p, t, d in sorted(rows, key=lambda r: -r[2])[:45]:
    print(f"  {size//1024:4d} KB tests={t:3d} prod={p:3d} data={d:3d} {m}")
print("== modules with zero direct tests")
for m, f, size, p, t, d in sorted(rows, key=lambda r: -r[2]):
    if t == 0 and not f.endswith("__init__.py"):
        print(f"  {size//1024:4d} KB prod={p} {m}")

# tests without assertions
print("== test functions without assert/raises/fail")
weak = []
total = 0
for f in files:
    if not f.startswith("tests/") or trees.get(f) is None:
        continue
    for n in ast.walk(trees[f]):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_"):
            total += 1
            has = False
            for x in ast.walk(n):
                if isinstance(x, ast.Assert):
                    has = True
                if isinstance(x, ast.Call):
                    name = ast.unparse(x.func)
                    if any(k in name for k in ("raises", "fail(", "check", "assert", "verify", "expect", "warns")) or name.split(".")[-1].startswith(("assert", "check", "expect", "verify")):
                        has = True
            if not has:
                weak.append((f, n.name, n.lineno))
print("total tests", total, "weak", len(weak))
for w in weak[:40]:
    print("  ", w)

# weak assertion style: only 'assert x' on truthy/len>0/ is not None
print("== tests whose only asserts are trivial (is not None / len>0 / isinstance / bare name)")
triv = []
for f in files:
    if not f.startswith("tests/") or trees.get(f) is None:
        continue
    for n in ast.walk(trees[f]):
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
            a = [x for x in ast.walk(n) if isinstance(x, ast.Assert)]
            if not a:
                continue
            def trivial(t):
                s = ast.unparse(t)
                return bool(re.fullmatch(r"(not )?[\w\.\[\]'\"]+", s)) or " is not None" in s or re.search(r"(len\(.*\)|\.height|\.shape\[0\]) *(>|>=|!=) *[01]$", s) or s.startswith("isinstance(")
            if all(trivial(x.test) for x in a):
                triv.append((f, n.name, n.lineno, len(a)))
print(len(triv))
for t in triv[:40]:
    print("  ", t)

# tests skip / depending on data/
print("== tests that reference data/ or skip when missing")
c = Counter()
for f in files:
    if not f.startswith("tests/"):
        continue
    s = (ROOT / f).read_text(encoding="utf8", errors="replace")
    hits = re.findall(r"data/(?:audits|exports|research|raw|silver|gold|generations)[\w/\.\-]*", s)
    sk = len(re.findall(r"pytest\.skip|skipif|importorskip", s))
    if hits or sk:
        print(f"  {f}: data_refs={len(hits)} skips={sk} ex={sorted(set(hits))[:3]}")

# unused top-level functions in production modules
print("== top-level defs never referenced by name anywhere else (prod, tests, data scripts counted separately)")
allsrc = {f: (ROOT / f).read_text(encoding="utf8", errors="replace") for f in files}
for m, f in sorted(pkg.items()):
    tree = trees.get(f)
    if tree is None:
        continue
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not n.name.startswith("__"):
            pat = re.compile(r"\b" + re.escape(n.name) + r"\b")
            count_self = len(pat.findall(allsrc[f]))
            others = [g for g in files if g != f and pat.search(allsrc[g])]
            prod = [g for g in others if g.startswith(("marketdata/", "ui/", "scripts/"))]
            if count_self <= 1 and not prod:
                lines = (n.end_lineno - n.lineno + 1)
                if lines >= 8 or not others:
                    print(f"  {f}:{n.lineno} {n.name} ({lines} l) tests={sum(g.startswith('tests/') for g in others)} data={sum(g.startswith('data/') for g in others)}")

# duplicated function names in several prod modules
print("== duplicated top-level function bodies")
bodies = defaultdict(list)
for m, f in pkg.items():
    tree = trees.get(f)
    if tree is None:
        continue
    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            body = n.body[1:] if ast.get_docstring(n) and len(n.body) > 1 else n.body
            text = "\n".join(ast.dump(b) for b in body)
            if (n.end_lineno - n.lineno) >= 3:
                bodies[text].append(f"{f}:{n.lineno} {n.name}")
for k, v in bodies.items():
    if len(v) > 1:
        print("  ", v)
names = defaultdict(list)
for m, f in pkg.items():
    tree = trees.get(f)
    if tree is None:
        continue
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and not n.name.startswith("__") and n.name not in ("main", "render", "run"):
            names[n.name].append(f"{f}:{n.lineno}")
print("== same name in 3+ prod modules")
for k, v in sorted(names.items(), key=lambda x: -len(x[1])):
    if len(v) >= 3:
        print("  ", k, v[:6])
