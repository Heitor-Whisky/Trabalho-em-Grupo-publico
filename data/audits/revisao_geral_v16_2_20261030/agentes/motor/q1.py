import polars as pl, json
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_fmt_str_lengths(70); pl.Config.set_tbl_width_chars(220)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
p=R+r"\data\exports\v16_2_20261030\lacunas_internas.parquet"
print(pl.read_parquet_schema(p))
s=pl.scan_parquet(p).filter(pl.col('company_id')=='BR_CVM_022691').collect()
print(s.height)
print(s)
