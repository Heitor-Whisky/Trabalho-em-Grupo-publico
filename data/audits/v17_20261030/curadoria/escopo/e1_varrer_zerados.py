"""Caso 4: zero_consolidated_windows sobre as candidatas da v16, em lotes por companhia.
Saídas: zerados_detector.parquet (um bloco por linha) e zerados_linhas.parquet (rule_rows)."""
from comum import *
sys.path.insert(0, str(ROOT))
from marketdata.services.accounting_controls import zero_consolidated_windows, SELECTORS

catalog = json.loads(CATALOG.read_text("utf8"))
ruled = {r["match"].get("canonical_id") for r in catalog["rules"]} - {None}
companies = all_companies()
BATCH = 20
blocks, rule_rows = [], []
for i in range(0, len(companies), BATCH):
    batch = companies[i:i + BATCH]
    frame = company_rows(batch)
    for (company,), g in frame.group_by("company_id"):
        rows = g.to_dicts()
        for w in zero_consolidated_windows(rows, ruled=ruled):
            rr = w.pop("rule_rows")
            w["n_rule_rows"], w["n_already_ruled"] = len(rr), len(w.pop("already_ruled"))
            w["live_statements"] = ",".join(w["live_statements"])
            blocks.append(w)
            rule_rows += [{k: r.get(k) for k in [*SELECTORS, "canonical_id", "document_key", "account_name", "pit"]} for r in rr]
    print(i, len(blocks), len(rule_rows), flush=True)
pl.DataFrame(blocks, infer_schema_length=None).write_parquet(OUT / "zerados_detector.parquet")
pl.DataFrame(rule_rows, infer_schema_length=None).write_parquet(OUT / "zerados_linhas.parquet")
