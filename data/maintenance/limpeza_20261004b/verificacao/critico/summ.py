import json, sys, collections
from pathlib import Path
H = Path(__file__).with_name("hits.jsonl")
key = sys.argv[1]
exclude_prefix = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 and sys.argv[2] else ()
only_ext = tuple(sys.argv[3].split(",")) if len(sys.argv) > 3 and sys.argv[3] else ()
mode = sys.argv[4] if len(sys.argv) > 4 else "lines"
cnt = collections.Counter()
rows = []
for line in H.open(encoding="utf-8"):
    d = json.loads(line)
    if "f" not in d:
        if key == "_meta":
            print(d)
        continue
    if key not in d["k"]:
        continue
    if exclude_prefix and d["f"].startswith(exclude_prefix):
        continue
    if only_ext and not d["f"].lower().endswith(only_ext):
        continue
    cnt[d["f"]] += 1
    rows.append(d)
if mode == "files":
    for f, c in sorted(cnt.items()):
        print(c, f)
else:
    for d in rows:
        print(f'{d["f"]}:{d["l"]}: {d["t"][:220]}')
