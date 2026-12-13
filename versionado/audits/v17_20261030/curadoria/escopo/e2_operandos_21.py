"""Caso 1: para cada linha da base com FCO nulo por scope_transition_blocked, o operando que falta (gap_diagnostics, nomes de accumulated_operand_naming).
Saída: operandos_21.csv."""
from comum import *
sys.path.insert(0, str(ROOT))
from marketdata.services import gap_diagnostics as gd

src = ROOT / "data/audits/revisao_geral_v16_2_20261030/a2_fora_do_ampliado_causas.csv"
t = pl.read_csv(src, infer_schema_length=0).filter(pl.col("causa_cfo") == "scope_transition_blocked")
print(t.height)
documents_index = gd._document_index(A16 / "documents_v16.parquet")
out = []
for (company,), g in t.group_by("company_id", maintain_order=True):
    refs = g["reference_date"].to_list()
    cells = (pl.scan_parquet(LONG).filter((pl.col("company_id") == company) & pl.col("reference_date").is_in(refs) & pl.col("variable").is_in(["cfo_ttm"]))
             .select("company_id", "reference_date", "knowledge_date", "variable", "value", "reasons", "calculation_json", "consolidated", "observation_document", "filing_version").collect())
    for c in cells.to_dicts():
        causes, operand, ops = gd.classify(c, c["calculation_json"], documents_index, True)
        f = g.filter(pl.col("reference_date") == c["reference_date"])["f"][0]
        name = g["name"][0]
        for o in ops or [{}]:
            out.append({"company_id": company, "name": name, "f": f, "reference_date": c["reference_date"], "obs_doc": c["observation_document"], "causes": ";".join(causes), "primary": operand,
                        "reasons": ";".join(c["reasons"] or [])[:120], **{k: o.get(k) for k in ("role", "window_start", "window_end", "location", "document_key", "document_filing_date")}})
pl.DataFrame(out, infer_schema_length=None).write_csv(OUT / "operandos_21.csv")
print(pl.DataFrame(out, infer_schema_length=None).drop("reasons", "obs_doc", "name").to_pandas().to_string(max_colwidth=46))
