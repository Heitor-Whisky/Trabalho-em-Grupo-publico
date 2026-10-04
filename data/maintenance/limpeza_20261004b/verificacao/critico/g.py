"""Read-only regex grep over the repo text files, including gitignored data/.
usage: python g.py REGEX [exclude_prefixes_csv] [include_prefixes_csv]"""
import os, re, sys
from pathlib import Path

ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
TEXT_EXT = {".py", ".sh", ".json", ".md", ".txt", ".yaml", ".yml", ".toml", ".cmd", ".ps1", ".bat",
            ".mjs", ".js", ".cfg", ".ini", ".log", ".csv", ".r", ".ipynb", ".html", ""}
SKIP_DIRS = {".git", "node_modules", "round11_env", "round11_installed_pkg", "__pycache__",
             "partitions", "integration_partitions", "individual", "basic", "current", "legacy"}
rx = re.compile(sys.argv[1], re.I)
exc = tuple(x for x in (sys.argv[2].split(",") if len(sys.argv) > 2 else []) if x)
inc = tuple(x for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else []) if x)
for dp, dns, fns in os.walk(ROOT, followlinks=False):
    p = Path(dp)
    dns[:] = [d for d in dns if d not in SKIP_DIRS and not os.path.isjunction(p / d)]
    for f in fns:
        fp = p / f
        rel = str(fp.relative_to(ROOT)).replace("\\", "/")
        if exc and rel.startswith(exc):
            continue
        if inc and not rel.startswith(inc):
            continue
        if fp.suffix.lower() not in TEXT_EXT:
            continue
        try:
            if fp.stat().st_size > 30 * 1024 * 1024:
                continue
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                print(f"{rel}:{i}: {line[:240]}")
