import json
from pathlib import Path
ROOT = Path.cwd()
def flat(v):
    return v if isinstance(v, list) else [v]
missing = []; n = 0
for label in ["v5", "v6", "v7", "v8"]:
    folder = ROOT / f"data/audits/formacao_{label}_20261002"
    cfg = json.loads((folder / "formacao.json").read_text("utf8"))
    for k, v in cfg["inputs"].items():
        for p in flat(v):
            n += 1; q = (folder / p).resolve()
            if not q.exists(): missing.append((f"formacao_{label}", k, str(q)))
    res = list((folder / "resultado").glob("*.parquet"))
    print(f"formacao_{label}: official parquet={len(res)}")
for label, config, export in [("v4", "examples/prepare_didactic_panel_v4_on_v10d.json", "data/exports/mestrado_didatico_v4_sobre_v10d_20261002"),
         ("v5", "examples/prepare_didactic_panel_v5_common_dates.json", "data/exports/mestrado_didatico_v5_datas_comuns_20261002"),
         ("v6", "examples/prepare_didactic_panel_v6_share_class.json", "data/exports/mestrado_didatico_v6_classe_on_20261002"),
         ("v7", "examples/prepare_didactic_panel_v7.json", "data/exports/mestrado_didatico_v7_20261002"),
         ("v8", "examples/prepare_didactic_panel_v8.json", "data/exports/mestrado_didatico_v8_20261002")]:
    cfg = json.loads((ROOT / config).read_text("utf8"))
    for k, v in cfg["inputs"].items():
        for p in flat(v):
            n += 1; q = (ROOT / "examples" / p).resolve()
            if not q.exists(): missing.append((label, k, str(q)))
    print(f"base {label}: official parquet={len(list((ROOT/export).glob('*.parquet')))}")
print("inputs checked:", n, "missing:", len(missing))
for m in missing: print("MISSING", m)
