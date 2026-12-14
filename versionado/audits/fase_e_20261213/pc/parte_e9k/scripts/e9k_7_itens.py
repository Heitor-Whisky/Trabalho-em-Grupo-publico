"""E9k, passo 7: os itens K1 a K4 da 2ª conferência do revisor, célula a célula, com valores de A, B (E9j) e C (E9k).
K1: as células que na E9j ficavam NA documented_window_not_reported em C vindas da etapa current (43 PIT, 567 reapresentada) e o EBITDA da 027650.
K2: 020540, fluxos de 2010 (PIT: *_prior_year_at_current_cutoff de 2011-12; reapresentada: TTM de 2010-12) e lease_outside/capex_intangible_ttm de 2010-12.
K3: 003190, as 17 células PIT de 2014-06-30 com valor em A e NA em B e C na E9j. K4: as NA "outras" da E9j (7 PIT, 31 reapresentada).
Uso: python e9k_7_itens.py <parte_e9j> <estados E9j> <integracao E9j> <estados E9k> <integracao E9k> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
pj, estj, intj, estk, intk, saida = (Path(a) for a in sys.argv[1:7])
K = ["company_id", "reference_date", "variable"]
def celulas(est, integ, e, v):
    r = est / f"{e}_{v}/regeneracao/analytical_long.parquet"
    f = r if r.exists() else sorted((integ / f"{e}_{v}/integration_partitions").glob("*.parquet"))
    return pl.scan_parquet(f, missing_columns="insert").select(*K, c("value").alias(f"valor_{e}"), c("reasons").list.sort().list.join(",").alias(f"motivos_{e}"))
def tabela(v, chaves):
    t = chaves.lazy()
    for e, est, integ in (("A", estj, intj), ("B", estj, intj), ("C", estk, intk)):
        t = t.join(celulas(est, integ, e, v), on=K, how="left")
    t = t.collect()
    return t.with_columns((c("valor_C") - c("valor_A")).alias("C_menos_A"), c("valor_C").is_not_null().alias("tem_valor_em_C"))
res = {}
for v in ("pit", "restated"):
    na = pl.read_csv(pj / f"na_em_C_{v}.csv", infer_schema_length=0)
    k1 = tabela(v, na.filter(c("integration_source") == "current").select(K))
    k1.write_csv(saida / f"k1_{v}.csv")
    res[f"K1_{v}"] = {"celulas": k1.height, "com_valor_em_C": int(k1["tem_valor_em_C"].sum()), "iguais_a_A": int((k1["C_menos_A"] == 0).sum()),
                      "valor_diferente_de_A": int(((k1["C_menos_A"] != 0) & k1["valor_A"].is_not_null()).sum()), "A_era_NA": int(k1["valor_A"].is_null().sum()),
                      "ainda_NA": k1.filter(~c("tem_valor_em_C")).select(K).rows()[:40]}
    k4 = tabela(v, na.with_columns(pl.when(c("variable").str.contains("same_doc")).then(pl.lit("same_doc")).when(c("company_id") == "BR_CVM_020540").then(pl.lit("020540")).otherwise(pl.lit("outra")).alias("g"))
                .filter((c("g") == "outra") & (c("integration_source") == "round7")).select(K))
    k4.write_csv(saida / f"k4_{v}.csv")
    res[f"K4_{v}"] = {"celulas": k4.height, "com_valor_em_C": int(k4["tem_valor_em_C"].sum()), "ainda_NA": k4.filter(~c("tem_valor_em_C")).select(K).rows()}
e = pl.DataFrame({"company_id": ["BR_CVM_027650"] * 4, "reference_date": ["2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30"]})
ebitda = tabela("restated", e.join(pl.DataFrame({"variable": ["ebitda", "ebitda_ttm", "ebitda_margin", "net_debt_ebitda_with_leases"]}), how="cross"))
ebitda.write_csv(saida / "k1_027650_ebitda.csv"); res["K1_027650"] = ebitda.select(*K, "valor_A", "valor_B", "valor_C").rows()
fl = ["revenue", "ebit", "net_income_total", "net_income_owners", "cfo"]
k2p = tabela("pit", pl.DataFrame({"company_id": "BR_CVM_020540", "reference_date": "2011-12-31", "variable": [f"{x}_ttm_prior_year_at_current_cutoff" for x in fl] + [f"{x}_ttm_yoy" for x in ("revenue", "ebit", "net_income_total", "cfo")]}))
k2r = tabela("restated", pl.DataFrame({"company_id": "BR_CVM_020540", "reference_date": "2010-12-31", "variable": [f"{x}_ttm" for x in fl] + ["lease_outside", "capex_intangible_ttm"]}))
pl.concat([k2p.with_columns(pl.lit("pit").alias("visao")), k2r.with_columns(pl.lit("restated").alias("visao"))], how="diagonal").write_csv(saida / "k2_020540.csv")
res["K2_pit"] = k2p.select("variable", "valor_A", "valor_B", "valor_C").rows(); res["K2_restated"] = k2r.select("variable", "valor_A", "valor_B", "valor_C").rows()
c9 = pl.read_csv(pj / "celulas_pit_A_para_B.csv", infer_schema_length=0).filter((c("company_id") == "BR_CVM_003190") & (c("reference_date") == "2014-06-30") & c("value").is_not_null() & c("value_b").is_null())
k3 = tabela("pit", c9.select(K)); k3.write_csv(saida / "k3_003190.csv")
res["K3"] = {"celulas": k3.height, "com_valor_em_C": int(k3["tem_valor_em_C"].sum()), "iguais_a_A": int((k3["C_menos_A"] == 0).sum()),
             "linhas": k3.select("variable", "valor_A", "valor_C", "C_menos_A").rows()}
(saida / "itens_k.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), "utf8")
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
