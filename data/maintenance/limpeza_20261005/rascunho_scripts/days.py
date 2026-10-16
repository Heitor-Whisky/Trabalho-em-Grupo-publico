import sys, polars as pl
pl.Config(tbl_rows=80, tbl_cols=30, tbl_width_chars=300, fmt_str_lengths=30, float_precision=5)
P="data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/tmp/"
d=pl.read_parquet(P+"dias.parquet")
t=pl.read_parquet(P+"janelas.parquet")
tk, fd = sys.argv[1], sys.argv[2]
w=t.filter((pl.col("ticker")==tk)&(pl.col("formation_date").cast(pl.String)==fd)).row(0,named=True)
x=d.filter((pl.col("company_id")==w["company_id"])&(pl.col("formation_date").cast(pl.String)==fd))
only = len(sys.argv)>3
x=x.with_columns((pl.col("close")/pl.col("y_close")).alias("k"))
if only: x=x.filter((pl.col("gap").abs()>1e-4)|pl.col("events").is_not_null()|(pl.col("ex_marks").fill_null("")!=""))
print(w["entry"], w["exit"], w["yahoo_entry_close"], w["yahoo_exit_close"], w["b3_entry_adjusted"], w["b3_exit_adjusted"])
print(x.select("date","source_ticker","close_raw","close","volume","observed_bar","y_close","y_adjusted","y_volume","k","events","ex_marks","dist_number","cash_per_share","share_ratio","g_split","g_cash","gap","bdi_code"))
