# Varredura independente (verificador E02): em cada janela included_main da v9, dias em que o
# numero de distribuicao (COTAHIST) do papel muda; retorno bruto do dia vs retorno do ajustado do Yahoo.
# Sinaliza queda bruta grande nao neutralizada pelo Yahoo (candidato a distribuicao ignorada) e
# ajuste grande do Yahoo (candidato a evento tratado por fator). Rodar da raiz do projeto.
import polars as pl, glob, sys
OUT = sys.argv[1]
B = "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
base = (pl.scan_parquet(B).filter(pl.col("included_main"))
        .select("company_id", "formation_date", "ticker", "isin", "provider_symbol", "entry_date", "exit_date", "return_future_pct", "price_source")
        .collect()
        .with_columns(pl.col("entry_date").dt.date(), pl.col("exit_date").dt.date(), pl.col("formation_date").dt.date()))
tick = base["ticker"].unique().to_list()
cot = pl.concat([pl.scan_parquet(f).filter(pl.col("ticker").is_in(tick))
                 .select("date", "ticker", "isin", "close_per_unit", "dist_number", "volume").collect()
                 for f in sorted(glob.glob("data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_*.parquet"))])
cot = cot.with_columns(pl.col("date").str.to_date()).sort("ticker", "date")
cot = cot.with_columns(
    (pl.col("close_per_unit") / pl.col("close_per_unit").shift(1).over("ticker") - 1).alias("r_bruto"),
    (pl.col("dist_number") - pl.col("dist_number").shift(1).over("ticker")).alias("d_dist"),
    pl.col("date").shift(1).over("ticker").alias("date_prev"))
ev = cot.filter(pl.col("d_dist").fill_null(0) != 0)
syms = base["provider_symbol"].unique().to_list()
ya = []
for p in ["data/research/precos_yahoo_20261003/precos.parquet", "data/research/precos_yahoo_20261002/precos.parquet"]:
    ya.append(pl.scan_parquet(p).filter(pl.col("provider_symbol").is_in(syms)).select("provider_symbol", "date", "adjusted_close").collect().with_columns(pl.lit(p).alias("src")))
ya = pl.concat(ya).unique(["provider_symbol", "date"], keep="first").sort("provider_symbol", "date")
ya = ya.with_columns((pl.col("adjusted_close") / pl.col("adjusted_close").shift(1).over("provider_symbol") - 1).alias("r_yahoo"),
                     pl.col("date").shift(1).over("provider_symbol").alias("ydate_prev"))
# eventos dentro da janela: data em (entry, exit]
j = base.join(ev, on="ticker", how="inner").filter((pl.col("date") > pl.col("entry_date")) & (pl.col("date") <= pl.col("exit_date")))
j = j.join(ya.select("provider_symbol", "date", "r_yahoo", "ydate_prev"), on=["provider_symbol", "date"], how="left")
j = j.with_columns(((1 + pl.col("r_yahoo")) / (1 + pl.col("r_bruto"))).alias("fator_yahoo_dia"))
print("janelas incluidas:", base.height, "| dias com mudanca de distribuicao em janelas:", j.height)
cand_ign = j.filter((pl.col("r_bruto") <= -0.08) & ((pl.col("fator_yahoo_dia") - 1).abs() < 0.02))
cand_fat = j.filter((pl.col("fator_yahoo_dia") - 1).abs() >= 0.10)
sem_yahoo = j.filter(pl.col("r_yahoo").is_null() & (pl.col("r_bruto") <= -0.08))
for nome, d in [("queda_bruta_nao_ajustada", cand_ign), ("ajuste_yahoo_grande", cand_fat), ("sem_yahoo_queda", sem_yahoo)]:
    d = d.sort("r_bruto")
    print(nome, d.height, "janelas:", d.select("company_id", "formation_date").unique().height)
    with pl.Config(tbl_rows=200, tbl_width_chars=250, tbl_cols=20):
        print(d.select("ticker", "formation_date", "date", "r_bruto", "r_yahoo", "fator_yahoo_dia", "d_dist", "return_future_pct", "volume"))
    d.write_csv(f"{OUT}/varredura_indep_{nome}.csv")
j.write_csv(f"{OUT}/varredura_indep_todos_dias_evento.csv")
# cobertura: janelas sem serie COTAHIST para o ticker na entrada ou saida
cov = base.join(cot.select("ticker", "date", "close_per_unit"), left_on=["ticker", "exit_date"], right_on=["ticker", "date"], how="left")
print("janelas sem COTAHIST do ticker na saida:", cov.filter(pl.col("close_per_unit").is_null()).height)
cov2 = base.join(cot.select("ticker", "date", "close_per_unit"), left_on=["ticker", "entry_date"], right_on=["ticker", "date"], how="left")
print("janelas sem COTAHIST do ticker na entrada:", cov2.filter(pl.col("close_per_unit").is_null()).height)
cov2.filter(pl.col("close_per_unit").is_null()).select("ticker", "formation_date", "entry_date", "exit_date", "return_future_pct").write_csv(f"{OUT}/varredura_indep_sem_cotahist_entrada.csv")
