"""Plano de remoção: por pasta, quanto sai e quanto fica (manter.txt + pastas preservadas).

Executar da raiz: python data/maintenance/limpeza_20261001/plano_remocao.py
Nada é apagado aqui. Saídas: plano_remocao.csv e plano_remocao.json.
"""
import csv
import json
import os
from pathlib import Path

ROOT = Path.cwd().resolve()
OUT = Path(__file__).resolve().parent
KEEP = {(ROOT / line).resolve() for line in (OUT / "manter.txt").read_text(encoding="utf-8").splitlines() if line}
CURRENT_GENERATION = json.loads((ROOT / "data/current.json").read_text(encoding="utf-8")).get("generation", "")


def kept(path):
    return path in KEEP or any(k in path.parents for k in KEEP if k.is_dir())


def units():
    """Coarse units the user decides on (folder-level)."""
    for area in ["data/audits", "data/exports", "data/research", "data/generations", "data/work", "data/analysis"]:
        for child in sorted((ROOT / area).iterdir()):
            yield area, child
    yield "raiz", ROOT / ".test_runs"
    for name in sorted(os.listdir(ROOT)):
        if name.startswith("PAINEL_FUNDAMENTOS_MESTRADO") or name in {"logs", "backups", "debug.log"}:
            yield "raiz", ROOT / name


def measure(path):
    remove, stay, files = 0, 0, 0
    items = [path] if path.is_file() else (Path(dirpath) / f for dirpath, _, names in os.walk(path) for f in names)
    for f in items:
        try:
            size = f.stat().st_size
        except OSError:
            continue
        files += 1
        if kept(f.resolve()):
            stay += size
        else:
            remove += size
    return remove, stay, files


def main():
    rows = []
    for area, path in units():
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        if area == "data/generations" and path.name in CURRENT_GENERATION:
            continue
        if rel in {".test_runs/round11_env"}:
            continue
        remove, stay, files = measure(path)
        rows.append({"unidade": rel, "area": area, "remover_mb": round(remove / 2**20, 1), "manter_mb": round(stay / 2**20, 1), "arquivos": files})
        print(rel, rows[-1]["remover_mb"], rows[-1]["manter_mb"], flush=True)
    with (OUT / "plano_remocao.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    total = sum(r["remover_mb"] for r in rows)
    (OUT / "plano_remocao.json").write_text(json.dumps({"remover_gb": round(total / 1024, 1), "unidades": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOTAL_GB", round(total / 1024, 1))


if __name__ == "__main__":
    main()
