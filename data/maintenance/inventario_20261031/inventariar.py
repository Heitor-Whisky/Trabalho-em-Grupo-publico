"""Inventário de data/: tamanho por pasta, arquivos fora do git e classe de cada pasta, para decidir o que precisa de cópia fora do OneDrive.

Executar da raiz: python data/maintenance/inventario_20261031/inventariar.py [--hash]
Só lê. Não segue junções nem links. Classes:
- insubstituivel: fonte externa que pode mudar ou sumir, ou curadoria feita à mão: ZIPs e documentos baixados, PDFs, evidências e decisões;
- reconstruivel: sai de insubstituível mais código, com custo (rodadas, painéis, resultados);
- descartavel: resto de tentativa, cache ou pasta temporária.
Com --hash, grava também o sha256 dos arquivos insubstituíveis fora do git.
Saídas nesta pasta: inventario_pastas.csv, resumo_inventario.json e, com --hash, hashes_insubstituiveis.csv.
"""
import csv
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
DATA = ROOT / "data"
RAW = {".zip", ".pdf", ".xlsx", ".xls", ".html", ".htm", ".xml", ".txt"}
THROWAWAY = ("__pycache__", ".pytest_cache", "/jobs/", "/work/", "/tmp/", "_tentativa")
DENIED = []
SOURCE_PARTS = ("/raw/", "/fontes/", "/evidencias/", "/documentos/", "/downloads/", "/rad_", "/pdf", "/textos/")


def walk(top):
    """(path, size) of the files under ``top``, not following junctions or links."""
    stack = [str(top)]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                listed = list(entries)
        except PermissionError:
            DENIED.append(Path(current).relative_to(ROOT).as_posix())
            continue
        for e in listed:
            if e.is_symlink() or os.path.isjunction(e.path):
                continue
            if e.is_dir(follow_symlinks=False):
                stack.append(e.path)
            elif e.is_file(follow_symlinks=False):
                yield e.path, e.stat(follow_symlinks=False).st_size


def classify(rel, suffix, tracked):
    text = "/" + rel.lower().replace("\\", "/")
    if any(k in text for k in THROWAWAY):
        return "descartavel"
    if any(k in text for k in SOURCE_PARTS) or suffix in RAW or (text.startswith("/data/raw") or text.startswith("/data/bronze")):
        return "insubstituivel"
    if tracked:
        return "versionado"
    return "reconstruivel"


def main():
    tracked = set(subprocess.run(["git", "ls-files", "data"], capture_output=True, text=True, encoding="utf8", check=True).stdout.splitlines())
    by_folder, by_class, by_suffix = defaultdict(lambda: [0, 0]), Counter(), Counter()
    sources = []
    for path, size in walk(DATA):
        rel = Path(path).relative_to(ROOT).as_posix()
        kind = classify(rel, Path(path).suffix.lower(), rel in tracked)
        folder = "/".join(rel.split("/")[:3])
        by_folder[(folder, kind)][0] += 1
        by_folder[(folder, kind)][1] += size
        by_class[kind] += size
        if kind == "insubstituivel":
            by_suffix[Path(path).suffix.lower()] += size
            if rel not in tracked:
                sources.append((rel, size))
    with (O / "inventario_pastas.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["pasta", "classe", "arquivos", "bytes"])
        for (folder, kind), (n, size) in sorted(by_folder.items(), key=lambda x: -x[1][1]):
            w.writerow([folder, kind, n, size])
    summary = {"pastas_sem_acesso": DENIED, "gb_por_classe": {k: round(v / 1e9, 2) for k, v in by_class.most_common()}, "insubstituivel_fora_do_git": {"arquivos": len(sources), "gb": round(sum(s for _, s in sources) / 1e9, 2)},
               "insubstituivel_por_extensao_gb": {k: round(v / 1e9, 2) for k, v in by_suffix.most_common(10)}}
    (O / "resumo_inventario.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))
    if "--hash" in sys.argv:
        with (O / "hashes_insubstituiveis.csv").open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(["arquivo", "bytes", "sha256"])
            for rel, size in sorted(sources):
                h = hashlib.sha256()
                with (ROOT / rel).open("rb") as handle:
                    for block in iter(lambda: handle.read(1 << 20), b""):
                        h.update(block)
                w.writerow([rel, size, h.hexdigest()])


if __name__ == "__main__":
    main()
