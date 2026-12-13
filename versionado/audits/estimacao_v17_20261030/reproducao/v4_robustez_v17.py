"""Revisão geral (só leitura): reprodução de R3, R4 e R5 sem o módulo de estimação.
Cluster duplo: V = V_companhia + V_data - V_companhia×data, sem correção de amostra pequena, com efeito de data por demeaning na data.
Controle: com a dependente winsorizada, o t tem de bater com t_duplo de analises/tabela_principal.csv.
"""
import numpy as np
import polars as pl

T = pl.read_csv("data/audits/estimacao_v17_20261030/v17/analises/tabela_principal.csv", infer_schema_length=2000)
p = T["p_principal_student"].to_numpy()
n = len(p)
o = np.argsort(p)
holm = np.maximum.accumulate((n - np.arange(n)) * p[o])
bh = np.minimum.accumulate(((n / np.arange(1, n + 1)) * p[o])[::-1])[::-1]
print("testes", n, "p<5%", int((p < .05).sum()), "BH", int((bh < .05).sum()), "Holm", int((holm < .05).sum()))
nomes = (T["conjunto"] + "|" + T["modelo"] + "|" + T["variavel"]).to_numpy()[o]
print("Holm:", nomes[holm < .05].tolist())
print("BH:", nomes[bh < .05].tolist())

b = pl.read_parquet("data/exports/mestrado_didatico_v17_20261030/base_principal.parquet").filter(pl.col("formation_date").dt.year() >= 2012)


def meat(X, e, g):
    m = np.zeros((X.shape[1], X.shape[1]))
    _, idx = np.unique(g, return_inverse=True)
    s = np.zeros((idx.max() + 1, X.shape[1]))
    np.add.at(s, idx, X * e[:, None])
    return s.T @ s


def duplo(df, y, xs):
    v = df.select(xs + [y, "company_id", "formation_date"]).drop_nulls()
    v = v.with_columns([(pl.col(c) - pl.col(c).mean().over("formation_date")).alias(c) for c in xs + [y]])
    X, Y = v.select(xs).to_numpy().astype(float), v[y].to_numpy().astype(float)
    XX = np.linalg.inv(X.T @ X)
    be = XX @ X.T @ Y
    e = Y - X @ be
    c = v["company_id"].to_numpy()
    t = v["formation_date"].cast(pl.String).to_numpy()
    V = XX @ (meat(X, e, c) + meat(X, e, t) - meat(X, e, np.char.add(c.astype(str), t.astype(str)))) @ XX
    return {x: (round(float(a), 4), round(float(k), 2)) for x, a, k in zip(xs, be, be / np.sqrt(np.diag(V)))}, v.height


def spec(conjunto):
    return T.filter((pl.col("conjunto") == conjunto) & (pl.col("modelo") == "mqo_efeito_data"))["variavel"].to_list()


for conjunto, flag in (("ampliado", "complete_ampliado"), ("mercado", "complete_mercado")):
    xs = spec(conjunto)
    d = b.filter(pl.col(flag))
    r1, n1 = duplo(d, "return_future_pct_winsor", xs)
    r2, n2 = duplo(d, "return_future_pct", xs)
    tp = T.filter((pl.col("conjunto") == conjunto) & (pl.col("modelo") == "mqo_efeito_data")).select("variavel", "t_duplo").rows()
    print(conjunto, n1, "controle t_duplo publicado", {k: round(v, 2) for k, v in tp})
    print(" winsorizado", r1)
    print(" bruto      ", r2)
xs = spec("mercado")
d = b.filter(pl.col("complete_mercado"))
w = [c for c in xs + ["return_future_pct_winsor"] if c.endswith("_winsor")]
fontes = {c: c.removesuffix("_winsor") for c in w}
ok = {c: f for c, f in fontes.items() if f in d.columns}
print("sem original", set(fontes) - set(ok))
r = d.with_columns([pl.col(f).clip(pl.col(f).quantile(.01, "linear").over("formation_date"), pl.col(f).quantile(.99, "linear").over("formation_date")).alias(c) for c, f in ok.items()])
print("limites dentro do mercado", duplo(r, "return_future_pct_winsor", xs))
