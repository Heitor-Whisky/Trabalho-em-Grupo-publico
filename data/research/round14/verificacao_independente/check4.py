import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import polars as pl
from common import ROOT, R14, selection

pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(60)
pl.Config.set_tbl_formatting("ASCII_MARKDOWN"); pl.Config.set_tbl_hide_column_data_types(True)
s335 = pl.read_parquet(R14 / "selecao_335.parquet")
e277 = pl.read_parquet(ROOT / "data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet")
print("schemas equal:", s335.schema == e277.schema, s335.height, e277.height)
print(e277.columns)
old = s335.filter(pl.col("company_id").is_in(e277["company_id"].implode()))
print("277 present:", old.height, "frame equal:", old.sort("company_id").equals(e277.sort("company_id")))
new = s335.filter(~pl.col("company_id").is_in(e277["company_id"].implode()))
print("new rows:", new.height, "unique ids:", s335["company_id"].is_unique().all())
rep = pl.read_csv(R14 / "reavaliacao_60.csv")
recov = set(rep.filter(pl.col("decisao") != "manter_excluida")["company_id"])
print("new == recovered:", set(new["company_id"]) == recov, "excluded present?", {"BR_CVM_021725", "BR_CVM_015423"} & set(s335["company_id"]))
ref = pl.read_parquet(ROOT / "data/research/round5/companies_reference.parquet")
print("reference cols:", [c for c in ref.columns if "setor" in c or "financ" in c.lower() or "categ" in c.lower() or "situa" in c.lower()])
sec = ref.filter(pl.col("internal_company_id").is_not_null()).select(pl.col("internal_company_id").alias("company_id"), "setor_atividade_cvm")
print("dup ids in reference:", sec["company_id"].is_duplicated().sum())
ns = new.join(sec, on="company_id", how="left")
print(ns.group_by("setor_atividade_cvm").len().sort("len", descending=True))
os_ = e277.join(sec, on="company_id", how="left")
fin_words = ["banc", "financ", "segur", "intermed", "arrend", "crédito", "credito", "holding", "previd", "bolsa", "securit"]
allsec = sorted(set(ns["setor_atividade_cvm"].drop_nulls()) | set(os_["setor_atividade_cvm"].drop_nulls()))
print("sectors matching financial words (new):", [s for s in set(ns["setor_atividade_cvm"].drop_nulls()) if any(w in s.lower() for w in fin_words)])
print("sectors matching financial words (277):", [s for s in set(os_["setor_atividade_cvm"].drop_nulls()) if any(w in s.lower() for w in fin_words)])
print("null sector new:", ns["setor_atividade_cvm"].null_count())
print(ns.filter(pl.col("setor_atividade_cvm").str.to_lowercase().str.contains("emp. adm. part|holding|financ|banc|segur|arrend")).select("company_id", "name", "setor_atividade_cvm"))
# history
for col in ["itr_years", "dfp_years"]:
    print(col, "min len new:", new[col].list.len().min(), "min distinct new:", new[col].list.unique().list.len().min())
print("minimum_history_met all:", new["minimum_history_met"].all(), "included all:", new["included"].all())
print("reasons of new rows:", new["reasons"].list.join("|").value_counts())
print("columns with period info:", [c for c in s335.columns if "reliable" in c or "periodo" in c or "start" in c])
# verify years against canonical directly for the new rows
docs = []
for p in sorted((ROOT / "data/research/round5/canonical").glob("*.parquet")):
    docs.append(pl.scan_parquet(p).select("company_id", "document_type", "reference_date").filter(pl.col("company_id").is_in(list(recov))).unique().collect())
d = pl.concat(docs).with_columns(pl.col("reference_date").str.slice(0, 4).alias("y"))
h = d.group_by("company_id").agg(pl.col("y").filter(pl.col("document_type").str.to_uppercase() == "ITR").n_unique().alias("itr_y"),
                                 pl.col("y").filter(pl.col("document_type").str.to_uppercase() == "DFP").n_unique().alias("dfp_y"))
print("doc types:", d["document_type"].unique().to_list())
print("canonical: companies with < 5 ITR or DFP years:", h.filter((pl.col("itr_y") < 5) | (pl.col("dfp_y") < 5)), "covered:", h.height)
# PRIO: years inside the reliable period
pr = d.filter(pl.col("company_id") == "BR_CVM_027740").group_by("document_type").agg(pl.col("reference_date").unique().sort())
print(pr.to_dicts())
u = pl.read_parquet(R14 / "universo_v9.parquet")
print("universo_v9:", u.height, u["included"].sum(), u["recovered"].sum(), u.filter(pl.col("reliable_start").is_not_null()).select("company_id", "reliable_start", "reliable_end").to_dicts())
