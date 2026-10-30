"""Revisão geral (só leitura): reprodução independente dos achados de maior peso, sem o módulo de estimação.
1. Fama-MacBeth do conjunto mercado com bm em nível, ln(bm) e sem ln_assets;
2. ln_me e ln_assets: within de dois sentidos contra média expansiva só do passado;
3. FCO TTM x ponte do mesmo documento (Magazine Luiza e Casas Bahia, e contagem geral).
"""
import numpy as np
import polars as pl

pl.Config.set_tbl_cols(12)
pl.Config.set_tbl_width_chars(190)
pl.Config.set_tbl_rows(30)
pl.Config.set_fmt_str_lengths(40)
b = pl.read_parquet("data/exports/mestrado_didatico_v17_20261030/base_principal.parquet").filter(pl.col("formation_date").dt.year() >= 2012)
y = "return_future_pct_winsor"
m = b.filter(pl.col("complete_mercado"))
print("mercado", m.height, "colunas candidatas", [c for c in ("roa_pct_winsor", "cfo_assets_pct_winsor", "equity_assets_pct_winsor", "ln_assets", "ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor") if c in m.columns])


def fm(df, xs, lags=3):
    """Fama-MacBeth com erro de Newey-West (Bartlett) nas médias por data."""
    gam = []
    for _, g in df.sort("formation_date").group_by("formation_date", maintain_order=True):
        if g.height <= len(xs) + 2:
            continue
        X = np.column_stack([np.ones(g.height)] + [g[c].to_numpy().astype(float) for c in xs])
        gam.append(np.linalg.lstsq(X, g[y].to_numpy().astype(float), rcond=None)[0][1:])
    G = np.array(gam)
    T = len(G)
    d = G - G.mean(0)
    s = (d * d).sum(0) / T
    for L in range(1, lags + 1):
        s = s + 2 * (1 - L / (lags + 1)) * (d[L:] * d[:-L]).sum(0) / T
    return {x: (round(float(c), 3), round(float(t), 2)) for x, c, t in zip(xs, G.mean(0), G.mean(0) / np.sqrt(s / T))}, T


con = ["roa_pct_winsor", "cfo_assets_pct_winsor", "equity_assets_pct_winsor", "mom_pct_winsor", "beta_capm_winsor"]
con = [c for c in con if c in m.columns]
base_x = con + ["ln_assets", "ln_me"]
m2 = m.filter(pl.all_horizontal([pl.col(c).is_not_null() for c in base_x + ["bm_winsor"]])).with_columns(pl.col("bm_winsor").log().alias("ln_bm"))
print("linhas", m2.height, "bm min", m2["bm_winsor"].min(), "bm mediana", m2["bm_winsor"].median(), "bm máx", m2["bm_winsor"].max(), "nulos ln_bm", m2["ln_bm"].null_count(), "inf", m2["ln_bm"].is_infinite().sum())
for nome, xs in (("bm nível", base_x + ["bm_winsor"]), ("ln(bm)", base_x + ["ln_bm"]), ("ln(bm) sem ln_assets", con + ["ln_me", "ln_bm"]), ("bm nível sem ln_assets", con + ["ln_me", "bm_winsor"])):
    r, T = fm(m2.filter(pl.col("ln_bm").is_finite()), xs)
    print(nome, "T", T, {k: v for k, v in r.items() if k in ("bm_winsor", "ln_bm", "ln_assets", "ln_me", "mom_pct_winsor", "roa_pct_winsor")})


def within_data(df, xs):
    """MQO com efeito de data por demeaning na data; t por companhia."""
    v = df.select(xs + [y, "company_id", "formation_date"]).drop_nulls()
    v = v.with_columns([(pl.col(c) - pl.col(c).mean().over("formation_date")).alias(c) for c in xs + [y]])
    X, Y = v.select(xs).to_numpy().astype(float), v[y].to_numpy().astype(float)
    XX = np.linalg.inv(X.T @ X)
    be = XX @ X.T @ Y
    e = Y - X @ be
    ids = v["company_id"].to_numpy()
    meat = np.zeros((len(xs), len(xs)))
    for c in np.unique(ids):
        s = (X[ids == c] * e[ids == c, None]).sum(0)
        meat += np.outer(s, s)
    V = XX @ meat @ XX
    return {x: (round(float(c), 3), round(float(t), 2)) for x, c, t in zip(xs, be, be / np.sqrt(np.diag(V)))}, v.height


def twoway(df, xs):
    v = df.select(xs + [y, "company_id", "formation_date"]).drop_nulls()
    for _ in range(200):
        v = v.with_columns([(pl.col(c) - pl.col(c).mean().over("company_id")).alias(c) for c in xs + [y]])
        v = v.with_columns([(pl.col(c) - pl.col(c).mean().over("formation_date")).alias(c) for c in xs + [y]])
    X, Y = v.select(xs).to_numpy().astype(float), v[y].to_numpy().astype(float)
    XX = np.linalg.inv(X.T @ X)
    be = XX @ X.T @ Y
    e = Y - X @ be
    ids = v["company_id"].to_numpy()
    meat = np.zeros((len(xs), len(xs)))
    for c in np.unique(ids):
        s = (X[ids == c] * e[ids == c, None]).sum(0)
        meat += np.outer(s, s)
    V = XX @ meat @ XX
    return {x: (round(float(c), 3), round(float(t), 2)) for x, c, t in zip(xs, be, be / np.sqrt(np.diag(V)))}


def past(df, xs, minimo=8):
    d = df.sort("company_id", "formation_date").with_columns([(pl.col(c) - pl.col(c).shift(1).cum_sum().over("company_id") / pl.col(c).shift(1).cum_count().over("company_id")).alias(c + "_p") for c in xs]).with_columns(pl.col("formation_date").cum_count().over("company_id").alias("_n"))
    return d.filter(pl.col("_n") > minimo)


xs = ["roa_pct_winsor", "bm_winsor", "mom_pct_winsor", "ln_me"]
print("efeitos fixos (dois sentidos), mercado", twoway(m2, xs))
p = past(m2, xs)
print("mesmas linhas, dois sentidos", twoway(p, xs))
print("média só do passado + efeito de data", within_data(p, [c + "_p" for c in xs]))
xb = ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets"]
bb = b.filter(pl.all_horizontal([pl.col(c).is_not_null() for c in xb]))
print("efeitos fixos, básico", twoway(bb, xb))
pb = past(bb, xb)
print("mesmas linhas", twoway(pb, xb), pb.height)
print("média só do passado", within_data(pb, [c + "_p" for c in xb]))

c = b.filter(pl.col("name").str.contains("(?i)magaz|casas bahia|via varejo|via s\\.a")).with_columns(pl.col("formation_date").dt.strftime("%Y-%m-%d").alias("f")).filter(pl.col("f") >= "2024-09-30")
print(c.select("name", "f", "reference_date", "cfo_ttm", "cfo_assets_pct", "cfo_assets_pct_winsor", "complete_mercado").sort("name", "f"))
print("colunas do FCO", [k for k in b.columns if k.startswith("cfo")][:16])
