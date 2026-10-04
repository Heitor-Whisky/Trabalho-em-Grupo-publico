"""Window total return straight from raw COTAHIST closes and raw B3 event records (read-only), two cash conventions:
distinct records (as the B3 series) and all records (installment reading). Run from repo root."""
import polars as pl

QT = ["data/research/cotahist_b3_20261002/cotacoes.parquet", "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]
EV = ["data/research/eventos_b3_20261002", "data/research/eventos_b3_recuperadas_20261003"]
# ticker, code, share type, isin prefix, entry, exit
W = [("ELET3", "ELET", "ON", "2012-04-02", "2012-07-02"), ("ELET3", "ELET", "ON", "2019-01-02", "2019-04-01"), ("BRAP3", "BRAP", "ON", "2020-10-01", "2021-01-04"),
     ("CASH3", "CASH", "ON", "2024-07-01", "2024-09-30"), ("CLSC4", "CLSC", "PN", "2013-10-01", "2014-01-02"), ("CPFE3", "CPFE", "ON", "2025-04-01", "2025-06-30"),
     ("DXCO3", "DXCO", "ON", "2021-10-01", "2022-01-03"), ("GRND3", "GRND", "ON", "2025-10-01", "2026-01-02"), ("MDNE3", "MDNE", "ON", "2025-10-01", "2026-01-02"),
     ("OFSA3", "OFSA", "ON", "2024-10-01", "2025-01-02"), ("TAEE11", "TAEE", "UNT", "2014-07-01", "2014-09-30"), ("VLID3", "VLID", "ON", "2025-10-01", "2026-01-02"),
     ("JFEN3", "JFEN", "ON", "2026-07-01", "2026-09-30")]
q = pl.concat([pl.read_parquet(p, columns=["ticker", "date", "bdi_code", "close_raw", "quote_factor", "isin", "share_spec", "quantity"]) for p in QT]).with_columns(pl.col("date").str.to_date()).unique(["ticker", "date", "bdi_code"])
cash = pl.concat([pl.read_parquet(e + "/eventos_dinheiro.parquet") for e in EV]).unique()  # rows identical across the two collections count once
cash_all = pl.concat([pl.read_parquet(e + "/eventos_dinheiro.parquet").with_columns(pl.lit(e).alias("_src")) for e in EV])
stock = pl.concat([pl.read_parquet(e + "/eventos_acoes.parquet") for e in EV]).unique()
num = lambda c: pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
for tk, code, st, a, b in W:
    a, b = pl.lit(a).str.to_date(), pl.lit(b).str.to_date()
    bars = q.filter((pl.col("ticker") == tk) & pl.col("bdi_code").is_in(["02", "05", "06", "07", "08", "58"])).filter(pl.col("date").is_between(a, b)).sort("date")
    if bars.select("date").is_duplicated().any():
        print(tk, "duplicate bars", bars.filter(pl.col("date").is_duplicated()))
    bars = bars.with_columns((pl.col("close_raw") / pl.col("quote_factor")).alias("p"))
    src = cash_all.filter(pl.col("_src") == (EV[1] if tk == "JFEN3" else EV[0]))
    c = src.filter((pl.col("code") == code) & (pl.col("typeStock") == st)).with_columns(pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com"),
                                                                                         (num("valueCash") / num("quotedPerShares")).alias("v"))
    c_dist = c.unique(["corporateAction", "com", "v", "dateApproval"])
    isin = bars["isin"][0]
    s = stock.filter(pl.col("isinCode") == isin).with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y").alias("com"), num("factor").alias("f"))
    out = {}
    for name, cc in [("distinct", c_dist), ("all_records", c)]:
        g = 1.0
        rows = bars.to_dicts()
        for k in range(1, len(rows)):
            d0, d1 = rows[k - 1]["date"], rows[k]["date"]
            D = cc.filter((pl.col("com") >= d0) & (pl.col("com") < d1))["v"].sum()
            ss = s.filter((pl.col("com") >= d0) & (pl.col("com") < d1))
            r = 1.0
            for e in ss.iter_rows(named=True):
                r *= (1 + e["f"] / 100) if e["label"] in ("DESDOBRAMENTO", "BONIFICACAO") else e["f"] if e["label"] == "GRUPAMENTO" else float("nan")
            g *= rows[k]["p"] * r / (rows[k - 1]["p"] - D)
        out[name] = g - 1
    print(f"{tk:7s} entry bar {bars['date'][0]} exit bar {bars['date'][-1]} n={bars.height} | raw-COTAHIST total return: distinct {out['distinct']:+.6f}  all records {out['all_records']:+.6f}")
