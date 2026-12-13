"""Orientation: schema of the capitalization, cases with classe_pn_fora_do_conjunto, base columns."""
import polars as pl
pl.Config.set_tbl_cols(40); pl.Config.set_tbl_rows(100); pl.Config.set_fmt_str_lengths(40); pl.Config.set_tbl_width_chars(250)
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP)
print(c.shape); print(c.columns)
print(c["finalidade"].value_counts())
print(c.schema["classe_pn_fora_do_conjunto"])
x=c.filter(pl.col("classe_pn_fora_do_conjunto").is_not_null())
print(x.group_by("company_id","finalidade").agg(pl.len(),pl.col("ano_mes").min().alias("de"),pl.col("ano_mes").max().alias("ate"),pl.col("classe_pn_fora_do_conjunto").n_unique().alias("nu"), pl.col("classe_pn_fora_do_conjunto").min().alias("mn"), pl.col("classe_pn_fora_do_conjunto").max().alias("mx")).sort("company_id"))
b=pl.read_parquet(BASE)
print(b.shape); print(b.columns)
