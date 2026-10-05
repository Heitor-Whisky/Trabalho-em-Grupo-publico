"""Inventário só de leitura: tamanho por pasta até a profundidade 4, sem seguir junções nem links."""
import json
import os
import sys
from pathlib import Path

ROOT = Path.cwd()
OUT = Path(sys.argv[1])


def walk(path, depth, rows, denied, junctions):
    total = files = 0
    try:
        with os.scandir(path) as it:
            entries = list(it)
    except OSError:
        denied.append(str(Path(path).relative_to(ROOT)))
        return 0, 0
    for e in entries:
        full = os.path.join(path, e.name)
        if e.is_symlink() or os.path.isjunction(full):
            junctions.append(str(Path(full).relative_to(ROOT)))
            continue
        if e.is_dir(follow_symlinks=False):
            t, f = walk(full, depth + 1, rows, denied, junctions)
            total += t
            files += f
        else:
            try:
                total += e.stat(follow_symlinks=False).st_size
                files += 1
            except OSError:
                pass
    if depth <= 4:
        rows.append({"path": str(Path(path).relative_to(ROOT)).replace("\\", "/"), "depth": depth, "bytes": total, "files": files})
    return total, files


rows, denied, junctions = [], [], []
walk(str(ROOT), 0, rows, denied, junctions)
OUT.write_text(json.dumps({"rows": rows, "denied": denied, "junctions": junctions}, ensure_ascii=False), encoding="utf8")
rows.sort(key=lambda r: -r["bytes"])
for r in [r for r in rows if r["depth"] in (1, 2)][:45]:
    print(f"{r['bytes']/1e9:8.2f} GB {r['files']:7d}  {r['path']}")
print("negadas:", len(denied), "junções:", junctions)
