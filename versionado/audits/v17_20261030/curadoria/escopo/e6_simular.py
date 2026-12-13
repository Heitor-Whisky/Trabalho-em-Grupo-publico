"""Casos 1 a 3: simula as entradas candidatas, companhia a companhia, e compara o valor-base da simulação com o painel entregue. Saída: sim_<caso>.json."""
from sim import *
from casos import CASOS

names = sys.argv[1:] or list(CASOS)
for name in names:
    s = CASOS[name]
    c = s["c"]
    rows, docs = load(c)
    by_id = {d["document_id"]: d for d in docs}
    ents = []
    for ref in s["refs"]:
        o = observation(docs, ref)
        ents.append(entry(c, o["document_key"], flow_windows(rows, o["document_key"].split("|")[-1], "ÚLTIMO"), s["ev"]))
    for doc in s["pen"]:
        d = by_id[doc]
        ents.append(entry(c, d["document_key"], flow_windows(rows, doc, "PENÚLTIMO"), d["filing_date"]))
    print("=====", name, c)
    for e in ents:
        print("  ", e["document_key"], e["evidence_available_date"], [(w["start_date"], w["end_date"], w["statements"]) for w in e["restricted_windows"]])
    a, b = compare(rows, docs, ents, s["olhar"])
    long = (pl.scan_parquet(LONG).filter((pl.col("company_id") == c) & pl.col("reference_date").is_in(s["olhar"]) & pl.col("variable").is_in(["cfo_ttm", "revenue_ttm", "net_income_total_ttm"]))
            .select("reference_date", "variable", "value", "calculation_route").collect().sort("reference_date", "variable"))
    print(long.to_pandas().to_string(max_colwidth=40))
    (OUT / f"sim_{name}.json").write_text(json.dumps({"entradas": ents, "antes": a, "depois": b}, ensure_ascii=False, indent=1, default=str), encoding="utf8")
