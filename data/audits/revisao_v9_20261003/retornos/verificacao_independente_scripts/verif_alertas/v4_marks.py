"""Ex marks without a recorded factor inside windows, recomputed from raw COTAHIST share_spec and raw B3 events."""
import os
import polars as pl

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
os.chdir(ROOT)
OUT = os.path.dirname(os.path.abspath(__file__))
KEY = ["company_id", "formation_date"]
w = pl.read_parquet(os.path.join(OUT, "w.parquet"))
bars = pl.read_parquet(os.path.join(OUT, "bars.parquet"))
alerts = pl.read_parquet("data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet")
Q = ["data/research/cotahist_b3_20261002/cotacoes.parquet", "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]
EV = ["data/research/eventos_b3_20261002", "data/research/eventos_b3_recuperadas_20261003"]
CAND = ["data/audits/formacao_v6_20261002/candidatos/candidatos.csv", "data/audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv"]
q = pl.concat([pl.read_parquet(p, columns=["ticker", "date", "share_spec", "dist_number", "isin", "close_raw", "quote_factor", "bdi_code"]) for p in Q]).with_columns(
    pl.col("date").str.to_date()).unique()
# raw rows that are bars of the symbols (same ticker and date as the series bar)
b = bars.select("provider_symbol", "date", "source_ticker", "build", "company_id", "share_type", "break_reason", "events").join(
    q.rename({"ticker": "source_ticker"}), on=["source_ticker", "date"], how="left").sort("provider_symbol", "date")
print("bars without raw row:", b.filter(pl.col("share_spec").is_null()).height)
b = b.with_columns(pl.col("date").shift(1).over("provider_symbol").alias("prev_date"),
                   ((pl.col("source_ticker") == pl.col("source_ticker").shift(1).over("provider_symbol"))
                    & (pl.col("dist_number") != pl.col("dist_number").shift(1).over("provider_symbol"))).fill_null(False).alias("dchg"),
                   pl.col("share_spec").str.split(" ").list.eval(pl.element().filter(pl.element().str.contains(r"^\*?E[DJRBGSCX]+$")).str.replace(r"^\*", "").str.slice(1)).list.join("").alias("marks"))
# raw stock events with a ratio (same ISIN), raw cash by company/share type
stock = pl.concat([pl.read_parquet(e + "/eventos_acoes.parquet") for e in EV]).unique()
ratio = stock.filter(pl.col("label").is_in(["DESDOBRAMENTO", "BONIFICACAO", "GRUPAMENTO"]) & ((pl.col("assetIssued").fill_null("") == "") | (pl.col("assetIssued") == pl.col("isinCode")))).select(
    pl.col("isinCode").alias("isin"), pl.col("lastDatePrior").str.to_date("%d/%m/%Y").alias("com"), "label", "factor").unique()
anystock = stock.select(pl.col("isinCode").alias("isin"), pl.col("lastDatePrior").str.to_date("%d/%m/%Y").alias("com"), "label").unique()


def codes(i):
    c = pl.read_csv(CAND[i], infer_schema_length=0)
    return pl.concat([c.select("company_id", pl.col("ticker").alias("t")),
                      c.filter(pl.col("predecessor_ticker").is_not_null()).select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                     ).select("company_id", pl.col("t").str.slice(0, 4).alias("code")).unique().with_columns(pl.lit(i).alias("build"))


cash = pl.concat([pl.read_parquet(e + "/eventos_dinheiro.parquet").join(codes(i), on="code") for i, e in enumerate(EV)], how="diagonal_relaxed").select(
    "build", "company_id", pl.col("typeStock").alias("share_type"), pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com")).unique()
d = b.filter(pl.col("dchg"))
rr = d.join(ratio, on="isin").filter((pl.col("com") >= pl.col("prev_date")) & (pl.col("com") < pl.col("date"))).select("provider_symbol", "date").unique().with_columns(pl.lit(True).alias("has_ratio"))
ra = d.join(anystock, on="isin").filter((pl.col("com") >= pl.col("prev_date")) & (pl.col("com") < pl.col("date"))).group_by("provider_symbol", "date").agg(pl.col("label").unique().sort().str.join("+").alias("stock_labels"))
rc = d.join(cash, on=["build", "company_id", "share_type"]).filter((pl.col("com") >= pl.col("prev_date")) & (pl.col("com") < pl.col("date"))).select("provider_symbol", "date").unique().with_columns(pl.lit(True).alias("has_cash"))
d = d.join(rr, on=["provider_symbol", "date"], how="left").join(rc, on=["provider_symbol", "date"], how="left").join(ra, on=["provider_symbol", "date"], how="left").with_columns(
    pl.col("has_ratio").fill_null(False), pl.col("has_cash").fill_null(False))
# window membership (entry, exit]
wd = w.select(KEY + ["b3_symbol", "entry", "exit"]).join(d.rename({"provider_symbol": "b3_symbol"}), on="b3_symbol").filter(pl.col("date") > pl.col("entry"), pl.col("date") <= pl.col("exit"))
x = wd.filter(pl.col("marks").str.contains("X") & ~pl.col("has_ratio"))
mine = alerts.filter(pl.col("marca_x_sem_fator_na_janela")).select(KEY)
xw = x.select(KEY).unique()
print("X w/o ratio in windows (raw):", xw.height, "alerts:", mine.height)
print("missing in alerts:", xw.join(mine, on=KEY, how="anti").to_dicts())
print("extra in alerts:", mine.join(xw, on=KEY, how="anti").to_dicts())
with pl.Config(tbl_rows=40, tbl_width_chars=250, fmt_str_lengths=40):
    print(x.select(KEY + ["b3_symbol", "date", "prev_date", "share_spec", "marks", "dist_number", "has_cash", "stock_labels", "break_reason", "events"]).sort(KEY))
    # all distribution changes in windows by mark pattern and whether explained
    print(wd.with_columns(pl.when(pl.col("marks") == "").then(pl.lit("(none)")).otherwise(pl.col("marks")).alias("m")).group_by(
        "m", "has_ratio", "has_cash", pl.col("break_reason").is_not_null().alias("broke")).len().sort("len", descending=True))
    nomark = wd.filter((pl.col("marks") == "") & ~pl.col("has_ratio") & ~pl.col("has_cash") & pl.col("break_reason").is_null())
    print("dist change, no mark, no event, no break, in windows:", nomark.height, "windows", nomark.select(KEY).n_unique())
    print(nomark.select(KEY + ["b3_symbol", "date", "share_spec", "dist_number", "stock_labels"]).head(15))
# the 2014-01-02 cluster: raw rows around
cl = q.filter(pl.col("ticker").is_in(["CLSC4", "BRFS3", "VIVT3", "SAPR4", "RENT3", "CREM3", "PETR4", "VALE3"]) & pl.col("date").is_between(pl.date(2013, 12, 20), pl.date(2014, 1, 6))).sort("ticker", "date")
with pl.Config(tbl_rows=60, tbl_width_chars=200):
    print(cl.select("ticker", "date", "share_spec", "dist_number", "close_raw", "bdi_code"))
d.write_parquet(os.path.join(OUT, "distchg.parquet"))
