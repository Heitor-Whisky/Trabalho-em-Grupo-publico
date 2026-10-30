import polars as pl, json
pl.Config.set_tbl_rows(50); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(30)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
cfg=json.load(open(R+r"\audits\formacao_v16_2_20261030\formacao_v16_2.json"))
import os
base=R+r"\audits\formacao_v16_2_20261030"
paths=[os.path.normpath(os.path.join(base,p)) for p in cfg["inputs"]["signal_reference_series"]]
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null())
syms=[s.replace(".SA",".B3") for s in f["provider_symbol"].unique().to_list() if s.endswith(".SA")]
fr=[]
for p in paths:
    fr.append(pl.scan_parquet(p).select("provider_symbol","date","adjusted_close","volume","adjustment_segment",pl.col("cash_per_share") if "cash_per_share" in pl.scan_parquet(p).collect_schema().names() else pl.lit(None,pl.Float64).alias("cash_per_share")).filter(pl.col("provider_symbol").is_in(syms)).with_columns(pl.col("volume").cast(pl.Float64),pl.col("adjustment_segment").cast(pl.Int64)).collect())
ref=pl.concat(fr); print(ref.height, ref["provider_symbol"].n_unique(), len(syms))
ref.write_parquet(T+r"\ref.parquet")
# quarterly
y=f.filter((pl.col("entry_price_source_3m")=="yahoo_chart_adjusted_close")&(pl.col("return_status_3m")=="observed")).with_columns(pl.col("provider_symbol").str.replace(r"\.SA$",".B3").alias("b3"))
b=ref.select("provider_symbol","date","adjusted_close","adjustment_segment")
q=y.join(b.rename({"provider_symbol":"b3","date":"entry_3m","adjusted_close":"pe","adjustment_segment":"se"}),on=["b3","entry_3m"]).join(b.rename({"provider_symbol":"b3","date":"exit_3m","adjusted_close":"px","adjustment_segment":"sx"}),on=["b3","exit_3m"])
q=q.filter(pl.col("se")==pl.col("sx")).with_columns((pl.col("px")/pl.col("pe")-1).alias("rb3")).with_columns((pl.col("rb3")-pl.col("return_yahoo_adj_3m")).alias("d"), ((1+pl.col("rb3")).log()-(1+pl.col("return_yahoo_adj_3m")).log()).alias("dl"))
print(y.height,q.height)
print(q.select(pl.col("d").mean().alias("md"),pl.col("d").median().alias("medd"),pl.col("d").abs().median().alias("mad"),(pl.col("d").abs()>0.02).mean().alias("gt2pp"),(pl.col("d").abs()>0.05).mean().alias("gt5pp"),(pl.col("d").abs()>0.05).sum().alias("n5")))
print(q.with_columns(pl.col("formation_date").dt.year().alias("y")).group_by("y").agg(pl.len(),pl.col("d").mean().alias("mean_d"),pl.col("d").median().alias("med"),(pl.col("d").abs()>0.05).sum().alias("n5")).sort("y"))
print(q.group_by("share_class").agg(pl.len(),pl.col("d").mean().alias("md"),pl.col("d").median().alias("medd")))
print(q.filter(pl.col("d").abs()>0.05).sort(pl.col("d").abs(),descending=True).select("ticker","formation_date","entry_3m","exit_3m","return_yahoo_adj_3m","rb3","d","return_correction_type_3m").head(30))
q.select("company_id","formation_date","ticker","d","rb3","return_yahoo_adj_3m").write_parquet(T+r"\q.parquet")
