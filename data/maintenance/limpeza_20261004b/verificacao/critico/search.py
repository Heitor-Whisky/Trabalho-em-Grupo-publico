"""Read-only text search across the repo (including gitignored data/).
Writes hits to hits.jsonl in this folder."""
import json, os, re, sys
from pathlib import Path

ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
OUT = Path(__file__).with_name("hits.jsonl")
TEXT_EXT = {".py", ".sh", ".json", ".md", ".txt", ".yaml", ".yml", ".toml", ".cmd", ".ps1", ".bat",
            ".mjs", ".js", ".cfg", ".ini", ".log", ".csv", ".r", ".rprofile", ".ipynb", ".html", ".gitignore", ""}
SKIP_DIRS = {".git", "node_modules", "round11_env", "round11_installed_pkg", "__pycache__",
             "partitions", "integration_partitions", "individual", "basic", "current", "legacy"}
MAXSIZE = 30 * 1024 * 1024
PATTERNS = {
    "completo2": r"completo2",
    "analytical_long": r"analytical_long",
    "integration_partitions": r"integration_partitions",
    "reintegrado": r"reintegrado",
    "v10f_dir": r"v10f_20261002",
    "test_runs": r"test_runs",
    "round11": r"round11",
    "export_dir": r"_export[/\\\"']|_export\b",
    "tables_json": r"tables\.json",
    "documented_mjs": r"documented\.mjs",
    "saida_": r"saida_(formacao_)?v\d",
    "cotahist_anos": r"anos[/\\]|[\"']anos[\"']|/ ?\"anos\"|\banos\b\)",
    "pycache": r"__pycache__",
    "worktrees": r"worktrees?",
    "scratchpad": r"scratchpad|Temp[/\\]+claude",
    "motor_exec": r"motor_execucoes",
}
CRE = {k: re.compile(v, re.I) for k, v in PATTERNS.items()}

def walk(root):
    for dp, dns, fns in os.walk(root, followlinks=False):
        p = Path(dp)
        keep = []
        for d in dns:
            full = p / d
            try:
                if d in SKIP_DIRS or full.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(full)):
                    continue
            except OSError:
                continue
            keep.append(d)
        dns[:] = keep
        for f in fns:
            yield p / f

n = 0
with OUT.open("w", encoding="utf-8") as out:
    for f in walk(ROOT):
        ext = f.suffix.lower()
        if ext not in TEXT_EXT:
            continue
        try:
            st = f.stat()
        except OSError:
            continue
        if st.st_size > MAXSIZE:
            out.write(json.dumps({"skipped_big": str(f.relative_to(ROOT)), "size": st.st_size}, ensure_ascii=False) + "\n")
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            out.write(json.dumps({"err": str(f), "e": str(e)}, ensure_ascii=False) + "\n")
            continue
        n += 1
        for i, line in enumerate(text.splitlines(), 1):
            hit = [k for k, c in CRE.items() if c.search(line)]
            if hit:
                out.write(json.dumps({"f": str(f.relative_to(ROOT)).replace("\\", "/"), "l": i, "k": hit, "t": line[:300]}, ensure_ascii=False) + "\n")
print("files scanned", n)
