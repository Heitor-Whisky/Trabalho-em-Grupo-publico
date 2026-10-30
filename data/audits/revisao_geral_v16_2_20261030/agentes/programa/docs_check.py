"""Read-only check of docs: commands that don't exist, paths that don't exist, versions cited."""
import re, subprocess
from pathlib import Path
ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
cli = (ROOT / "marketdata/cli.py").read_text(encoding="utf8")
cmds = set(re.findall(r"add_parser\(\s*['\"]([a-z0-9-]+)['\"]", cli))
print("CLI commands:", sorted(cmds))
tracked = set(subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf8").stdout.splitlines())
tracked_dirs = {str(Path(t).parent).replace("\\", "/") for t in tracked}
for t in list(tracked_dirs):
    p = Path(t)
    tracked_dirs.update(str(x).replace("\\", "/") for x in p.parents)
docs = ["README.md", "COMECE_AQUI.md", "docs/README.md", "docs/EXTRACTOR_GUIDE.md", "docs/GIT_VERSIONAMENTO.md", "scripts/README.md", "examples/README.md",
        "docs/operacao/DEPENDENCIAS_P314.md", "docs/operacao/ORGANIZACAO.md", "docs/operacao/RETENCAO.md", "docs/DOCUMENTED_DELIVERY.md", "ENTREGA_FINAL/INDICE.md", "ENTREGA_FINAL/ATUAL/LEIA_ME.md"]
for d in docs:
    p = ROOT / d
    if not p.exists():
        print("MISSING DOC", d); continue
    text = p.read_text(encoding="utf8", errors="replace")
    print(f"\n=== {d} ({len(text.splitlines())} l)")
    for m in sorted(set(re.findall(r"(?:python -m marketdata|marketdata)\s+([a-z][a-z0-9-]+)", text))):
        if m not in cmds:
            print("  cmd?", m)
    for pat in [r"`([^`\n]+)`", r"\]\(([^)\s#]+)"]:
        for m in sorted(set(re.findall(pat, text))):
            t = m.strip().strip("/")
            if t.startswith("http") or " " in t or "*" in t or "<" in t or "{" in t or "=" in t:
                continue
            if not re.search(r"[/\\]|\.(py|md|json|yaml|toml|parquet|xlsx|csv|cmd|lock)$", t):
                continue
            cands = [ROOT / t, p.parent / t]
            if not any(c.exists() for c in cands):
                print("  path missing:", t)
    vers = Counter = {}
    for v in re.findall(r"\bv1[0-9](?:[_.]\d)?\b|\bv[0-9]\b", text):
        vers[v] = vers.get(v, 0) + 1
    print("  versions:", dict(sorted(vers.items(), key=lambda x: -x[1])[:10]))
    for m in re.finditer(r"[^\n]*\b(\d{1,3}(?:[.,]\d{3})+|\d{3,})\s*(?:empresas|companhias|observa|linhas|testes)[^\n]*", text):
        print("  num:", m.group(0).strip()[:130])
print("\nexamples release:", [t for t in tracked if t.startswith("examples/") and "release" in t])
