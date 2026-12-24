"""O cache da etapa current por estado, como update._dictionary_rows: as linhas liberadas que o dicionário do estado lê e o da v17 (v10d) não lia."""
from comum import *
import polars as pl
from marketdata.live import ingest, update
old = json.loads(localizar(WT / update.CURRENT_DICTIONARY, WT).read_text("utf8"))
fs, rec = liberadas(), {}
for e in sys.argv[1:]:
    new = dicionario(e); (OUT / f"dic_{e}.json").write_text(json.dumps(new, ensure_ascii=False, indent=1), "utf8")
    ch, li = ingest.changed_components(old, new), ingest.changed_projection(old, new)
    docs = ingest.reading_documents(fs, new) if li else None; print(e, {k: len(x) for k, x in (docs or {}).items()}, flush=True)
    rows = ingest.component_rows(fs, ch, li, docs)
    for v, s in SUF.items():
        src = localizar(WT / f"data/audits/v17_20261030/current_candidate_accounts_v17{s}.parquet", WT)
        added = ingest.rows_for(pl.read_parquet(src), rows)
        full = ingest.append(src, added, e)
        full.write_parquet(OUT / f"current_{e}{s}.parquet")
        rec[f"{e}_{v}"] = dict(componentes=sorted(ch), linhas=[p for _, p in li], anteriores=full.height - added.height, anexadas=added.height)
        print(e, v, rec[f"{e}_{v}"], flush=True); del full, added
    del rows
p = OUT / "caches.json"; old_ = json.loads(p.read_text()) if p.exists() else {}
p.write_text(json.dumps(old_ | rec, ensure_ascii=False, indent=1))
