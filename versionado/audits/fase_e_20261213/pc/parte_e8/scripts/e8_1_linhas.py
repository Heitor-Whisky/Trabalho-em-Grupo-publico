"""E8, passo 1: as linhas de cada caso (3 meses antes e depois) nas duas tabelas, classe a classe, com o erro provado do master.
Uso: python e8_1_linhas.py <saida>. Saída: linhas_e8.csv."""
import sys
from pathlib import Path
import polars as pl
c = pl.col
S = Path(sys.argv[1])
TAB = {"v15_3": "C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet",
       "v2_24_bruta": "C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet"}
CASOS = {"BR_CVM_004693": ("2020-10", "2021-04"), "BR_CVM_003549": ("2016-11", "2017-05"), "BR_CVM_005983": ("2016-10", "2017-04"),
         "BR_CVM_019569": ("2025-03", "2025-12"), "BR_CVM_024961": ("2025-07", "2026-01"), "BR_CVM_008605": ("2014-10", "2016-03"),
         "BR_CVM_021440": ("2022-12", "2023-06")}
ep = pl.read_csv("versionado/live/capitalizacao/erro_provado.csv", infer_schema_length=0).select("company_id", "ano_mes", c("depois").alias("erro_provado_depois"), "camada")
out = []
for t, cam in TAB.items():
    sch = pl.read_parquet_schema(cam)
    cl = sorted({k[2:] for k in sch if k.startswith("q_") and k != "q_PN_total"})
    cols = ["company_id", "ano_mes", "finalidade", "me_documental", "preco_mais_liquida"] + [f"{p}_{k}" for k in cl for p in ("q", "p", "me", "doc", "tipo_doc", "pub")]
    d = pl.read_parquet(cam, columns=[x for x in cols if x in sch])
    for cid, (a, b) in CASOS.items():
        x = d.filter((c("company_id") == cid) & c("ano_mes").is_between(pl.lit(a), pl.lit(b)) & (c("finalidade") == "mensal"))
        keep = [k for k in x.columns if x[k].null_count() < x.height]
        out.append(x.select(keep).with_columns(pl.lit(t).alias("tabela")).with_columns(pl.all().cast(pl.String)))
r = pl.concat(out, how="diagonal").join(ep, on=["company_id", "ano_mes"], how="left").sort("company_id", "ano_mes", "tabela")
r.write_csv(S / "linhas_e8.csv")
with pl.Config(tbl_rows=-1, tbl_cols=-1, tbl_width_chars=400, fmt_str_lengths=14):
    for cid in CASOS:
        y = r.filter(c("company_id") == cid)
        print(y.select([k for k in y.columns if y[k].null_count() < y.height and k not in ("company_id", "finalidade")]))
