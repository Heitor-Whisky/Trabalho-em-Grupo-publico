import polars as pl, json, os
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(220); pl.Config.set_fmt_str_lengths(40)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
S=R+r"\research\serie_b3_v15_20261024\serie_b3_20261002"
Y=R+r"\research\precos_yahoo_v12_20261017\precos.parquet"
ev=pl.scan_parquet(S+r"\eventos_vinculados.parquet")
print(ev.collect_schema().names())
for sym,a,b in [("GSHP3",(2019,3,20),(2019,4,2)),("CTSA3",(2020,6,29),(2020,7,8))]:
    print(ev.filter(pl.col("provider_symbol")==sym+".B3").filter(pl.col("com_date").is_between(pl.date(a[0],1,1),pl.date(a[0],12,31))).collect())
    print(pl.scan_parquet(S+r"\series_b3.parquet").filter((pl.col("provider_symbol")==sym+".B3")&pl.col("date").is_between(pl.date(*a),pl.date(*b))).select("date","close_raw","close","volume","adjusted_close","share_ratio","cash_per_share","events","ex_marks","break_reason","adjustment_segment").collect())
    print(pl.scan_parquet(Y).filter((pl.col("provider_symbol")==sym+".SA")&pl.col("date").is_between(pl.date(*a),pl.date(*b))).select("date","close","adjusted_close","volume").collect())
