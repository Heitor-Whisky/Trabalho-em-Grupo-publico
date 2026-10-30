import polars as pl, json
pl.Config.set_tbl_rows(50); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(30)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null())
ref=pl.read_parquet(T+r"\ref.parquet")
m=f.filter(pl.col("mom_12_1").is_not_null()&pl.col("provider_symbol").str.ends_with(".SA")).with_columns(pl.col("provider_symbol").str.replace(r"\.SA$",".B3").alias("b3"))
b=ref.select("provider_symbol","date","adjusted_close","adjustment_segment")
q=m.join(b.rename({"provider_symbol":"b3","date":"mom_start_date","adjusted_close":"ps","adjustment_segment":"ss"}),on=["b3","mom_start_date"]).join(b.rename({"provider_symbol":"b3","date":"mom_end_date","adjusted_close":"pe","adjustment_segment":"se"}),on=["b3","mom_end_date"])
print(m.height,q.height, q.filter(pl.col("ss")!=pl.col("se")).height)
same=q.filter(pl.col("ss")==pl.col("se")).with_columns((pl.col("pe")/pl.col("ps")-1).alias("mb3")).with_columns(((1+pl.col("mb3")).log()-(1+pl.col("mom_12_1")).log()).alias("dl"))
print(same.select((pl.col("dl").abs()>0.02).sum().alias("g2"),(pl.col("dl").abs()>0.05).sum().alias("g5"),(pl.col("dl").abs()>0.10).sum().alias("g10"),(pl.col("dl").abs()>0.2).sum().alias("g20")))
print(same.filter(pl.col("dl").abs()>0.10).group_by("mom_adjustment").len())
print(same.filter(pl.col("dl").abs()>0.08).sort(pl.col("dl").abs(),descending=True).select("ticker","formation_date","mom_start_date","mom_end_date","mom_12_1","mb3","dl","mom_adjustment").head(45))
# momentum on different segments in B3 but non-null here (a break inside B3 not visible in Yahoo)
dif=q.filter(pl.col("ss")!=pl.col("se"))
print(dif.group_by("mom_adjustment").len())
print(dif.select("ticker","formation_date","mom_start_date","mom_end_date","mom_12_1","mom_adjustment","ss","se").head(25))
