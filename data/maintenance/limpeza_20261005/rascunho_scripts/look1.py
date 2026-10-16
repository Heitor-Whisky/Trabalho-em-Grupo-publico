import polars as pl
F="data/audits/formacao_v11_20261004/"
alv=pl.read_csv("data/audits/revisao_v11_20261004/alertas/janelas_novas_divergentes_v11.csv").with_columns(pl.col("formation_date").str.to_date())
K=["company_id","formation_date"]
for d in ["resultado_sem_correcoes","resultado"]:
    r=pl.read_parquet(F+d+"/retornos_formacao.parquet")
    x=alv.select(K+["provider_symbol"]).join(r,on=K,how="left")
    print(d)
    for row in x.select(K+["provider_symbol","provider_symbol_right","entry","exit","entry_adjusted","exit_adjusted","entry_close","exit_close","return_yahoo_adj","return_status","entry_price_source","technical_available","entry_traded","exit_traded"]).iter_rows():
        print(row)
p=pl.read_parquet(F+"resultado/painel_formacao.parquet")
print(p.columns)
