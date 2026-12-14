"""E9d, passo 2: as contas da 003190 (Rede Energia) nas versões originais (ITR 3T12 v1, 23412, de 2012-12-21; DFP 2012 v2, 26437, de 2013-04-30;
trechos do RAD) e nas versões que sobreviveram nos dados abertos (42818 e 42814, ambas de 2014-11-21), pelos insumos do próprio motor
(basic_candidate_accounts_v17), e o resumo das células do PIT que dependem da hipótese operand_surviving_version_filed_after_cutoff.
Uso: python e9d_2_versoes.py <trilha> <saida>"""
import sys
from pathlib import Path
import polars as pl
c = pl.col
trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
b = pl.scan_parquet(trilha / "insumos" / "basic_candidate_accounts_v17.parquet").filter(
    c("company_id") == "BR_CVM_003190", c("document_id").is_in(["23412", "42818", "26437", "42814"])).select(
    "document_id", "filing_version", "filing_date", "statement_type", "consolidated", "account_code", "account_name", "exercise_order", "end_date",
    "analytic_value").collect()
K = ["statement_type", "consolidated", "account_code", "exercise_order", "end_date"]
partes = []
for v1, v2 in (("23412", "42818"), ("26437", "42814")):
    a = b.filter(c("document_id") == v1)
    z = b.filter(c("document_id") == v2).select(*K, c("analytic_value").alias("valor_versao_2014"), c("document_id").alias("documento_2014"))
    partes.append(a.join(z, on=K, how="left").with_columns((c("analytic_value") == c("valor_versao_2014")).alias("igual")))
o = pl.concat(partes).rename({"analytic_value": "valor_original", "document_id": "documento_original"}).sort("documento_original", *K)
o.write_csv(saida / "e9d_versoes_original_e_2014.csv")
print(o.group_by("documento_original", "igual").len().sort("documento_original").rows())
print("contas da versão de 2014 sem par na original:", b.filter(c("document_id").is_in(["42818", "42814"])).join(
    b.filter(c("document_id").is_in(["23412", "26437"])), on=K, how="anti").height)
t = pl.read_parquet(saida / "e9d_003190_celulas.parquet")
r = t.group_by("reference_date", "knowledge_date", c("component_documents").fill_null("").eq("").alias("component_documents_vazio")).len().sort("reference_date")
r.write_csv(saida / "e9d_resumo_celulas.csv")
print(r.rows())
