import polars as pl, json, sys
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_str_lengths(30)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
B=R+r"\exports\mestrado_didatico_v16_2_20261030\base_principal.parquet"
cols=["company_id","formation_date","ticker","provider_symbol","share_class","selection_status","selection_tier","occurrence_start","occurrence_end","entry_3m","target_3m","exit_3m","return_yahoo_adj_3m","return_status_3m","return_correction_type_3m","benchmark_available_3m","benchmark_return_3m","excess_return_3m","excess_rf_return_3m","risk_free_return_3m","entry_roll_sessions_3m","exit_roll_sessions_3m","entry_traded_b3_3m","exit_traded_b3_3m","entry_price_source_3m","mom_12_1","mom_start_date","mom_end_date","mom_adjustment","beta_capm","beta_months","beta_months_replaced","beta_months_excluded","beta_months_predecessor","beta_months_previous_selection","market_value","market_value_date","ret_ff3_3m","factor_status_3m","knowledge_date","reference_date","presence","mean_daily_volume"]
f=pl.scan_parquet(F).select(cols).collect()
f.write_parquet(r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao\f.parquet")
sel=f.filter(pl.col("provider_symbol").is_not_null())
print(sel.height)
print(pl.scan_parquet(B).collect_schema().names())
print("bench missing by date", sel.filter(~pl.col("benchmark_available_3m").fill_null(False)).group_by("formation_date").len().sort("formation_date"))
print(f.group_by("formation_date").agg(pl.col("entry_3m").min().alias("e"),pl.col("exit_3m").max().alias("x"),pl.col("entry_3m").n_unique().alias("ne"),pl.col("exit_3m").n_unique().alias("nx")).sort("formation_date").tail(8))
print(sel.group_by("return_status_3m").agg(pl.len(),pl.col("factor_status_3m").value_counts().alias("fs"))) 
print(sel.group_by("mom_adjustment").len())
print("mom null with 12m listed", sel.select(pl.col("mom_12_1").is_null().sum()))
print(sel.select(pl.col("entry_roll_sessions_3m").gt(0).sum(),pl.col("exit_roll_sessions_3m").gt(0).sum(),pl.col("entry_traded_b3_3m").sum(),pl.col("exit_traded_b3_3m").sum()))
print(sel.select(((pl.col("formation_date")-pl.col("market_value_date")).dt.total_days()).alias("lag")).describe())
print(sel.with_columns((pl.col("formation_date")-pl.col("market_value_date")).dt.total_days().alias("lag")).filter(pl.col("lag")>7).select("ticker","formation_date","market_value_date","lag","market_value","return_status_3m").sort("lag",descending=True).head(15))
print("selected no market value",sel.filter(pl.col("market_value").is_null()).height, sel.filter(pl.col("market_value").is_null()&(pl.col("return_status_3m")=="observed")).group_by("formation_date").len().sort("len",descending=True).head(5))
