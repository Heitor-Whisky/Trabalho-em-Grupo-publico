import polars as pl
pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(20)
f = pl.read_parquet("data/audits/formacao_v11_20261004/resultado/painel_formacao.parquet",
                    columns=["company_id", "formation_date", "ticker", "candidate_ticker", "selection_reason", "presence", "return_status_3m", "return_yahoo_adj_3m"])
b = pl.read_parquet("data/exports/mestrado_didatico_v11_20261004/base_principal.parquet", columns=["company_id", "formation_date"])
W = {"BR_CVM_002461": ("2011-09-30", "2013-12-31"), "BR_CVM_013986": ("2017-06-30", "2018-12-31"), "BR_CVM_017892": ("2016-03-31", "2017-09-30"),
     "BR_CVM_018970": ("2015-06-30", "2017-03-31"), "BR_CVM_002100": ("2019-06-30", "2020-12-31"), "BR_CVM_008575": ("2010-12-31", "2012-06-30"),
     "BR_CVM_014826": ("2010-12-31", "2012-06-30")}
for c, (a, z) in W.items():
    x = f.filter((pl.col("company_id") == c) & (pl.col("formation_date").cast(pl.String).is_between(pl.lit(a), pl.lit(z)))).drop("company_id")
    inb = set(b.filter(pl.col("company_id") == c)["formation_date"].cast(pl.String).to_list())
    print(c)
    print(x.with_columns(pl.col("formation_date").cast(pl.String).is_in(sorted(inb)).alias("in_base")))
