"""Capital restitution inside windows, recomputed from the raw B3 cash events."""
import os
import polars as pl

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
os.chdir(ROOT)
OUT = os.path.dirname(os.path.abspath(__file__))
KEY = ["company_id", "formation_date"]
w = pl.read_parquet(os.path.join(OUT, "w.parquet"))
bars = pl.read_parquet(os.path.join(OUT, "bars.parquet"))
alerts = pl.read_parquet("data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet")
cal = pl.read_parquet("data/audits/formacao_v9_20261003/resultado_sem_correcoes/calendario.parquet").select("date").sort("date")
CAND = ["data/audits/formacao_v6_20261002/candidatos/candidatos.csv", "data/audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv"]
EV = ["data/research/eventos_b3_20261002", "data/research/eventos_b3_recuperadas_20261003"]


def codes(i):
    c = pl.read_csv(CAND[i], infer_schema_length=0)
    return pl.concat([c.select("company_id", pl.col("ticker").alias("t")),
                      c.filter(pl.col("predecessor_ticker").is_not_null()).select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                     ).select("company_id", pl.col("t").str.slice(0, 4).alias("code")).unique()


raw = []
for i in range(2):
    cash = pl.read_parquet(EV[i] + "/eventos_dinheiro.parquet").join(codes(i), on="code")
    raw.append(cash.with_columns(pl.lit(i).alias("build")))
raw = pl.concat(raw, how="diagonal_relaxed")
print("actions:", raw["corporateAction"].value_counts().to_dicts())
rest = raw.filter(pl.col("corporateAction") == "REST CAP DIN").select(
    "build", "company_id", pl.col("typeStock").alias("share_type"), pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com_date"), "code",
    "valueCash", "quotedPerShares").unique()
print("raw REST CAP DIN events:", rest.height)
sym = bars.select("provider_symbol", "company_id", "share_type", "build").unique()
print("symbols with >1 company/share:", sym.group_by("provider_symbol").len().filter(pl.col("len") > 1).height)
ws = w.join(sym.rename({"provider_symbol": "b3_symbol", "company_id": "sym_company"}), on="b3_symbol", how="inner")
print("windows whose B3 symbol is another company:", ws.filter(pl.col("company_id") != pl.col("sym_company")).height)
j = ws.join(rest.drop("code", "valueCash", "quotedPerShares").unique().rename({"company_id": "sym_company"}), on=["sym_company", "share_type", "build"], how="inner")
# calendar ex date = first calendar day after com date
j = j.sort("com_date").join_asof(cal.rename({"date": "ex_cal"}).with_columns(pl.col("ex_cal").alias("_k")), left_on="com_date", right_on="_k",
                                 strategy="forward", allow_exact_matches=False)
# bar ex date = first bar of the symbol after com date
bd = bars.select(pl.col("provider_symbol").alias("b3_symbol"), pl.col("date").alias("ex_bar")).sort("ex_bar")
j = j.sort("com_date").join_asof(bd.with_columns(pl.col("ex_bar").alias("_k2")), left_on="com_date", right_on="_k2", by="b3_symbol",
                                 strategy="forward", allow_exact_matches=False)
j = j.with_columns(((pl.col("ex_cal") > pl.col("entry")) & (pl.col("ex_cal") <= pl.col("exit"))).alias("in_cal"),
                   ((pl.col("ex_bar") > pl.col("entry")) & (pl.col("ex_bar") <= pl.col("exit"))).alias("in_bar"),
                   ((pl.col("com_date") >= pl.col("entry")) & (pl.col("com_date") < pl.col("exit"))).alias("in_com"))
flag_cal = j.filter(pl.col("in_cal")).select(KEY).unique()
flag_bar = j.filter(pl.col("in_bar")).select(KEY).unique()
flag_com = j.filter(pl.col("in_com")).select(KEY).unique()
mine = alerts.filter(pl.col("restituicao_capital_na_janela")).select(KEY)
for name, f in [("cal", flag_cal), ("bar", flag_bar), ("com", flag_com)]:
    print(name, f.height, "missing in alerts:", f.join(mine, on=KEY, how="anti").to_dicts(), "extra in alerts:", mine.join(f, on=KEY, how="anti").to_dicts())
det = j.filter(pl.col("in_cal") | pl.col("in_bar") | pl.col("in_com")).select(KEY + ["b3_symbol", "entry", "exit", "com_date", "ex_cal", "ex_bar", "in_cal", "in_bar"]).sort(KEY)
with pl.Config(tbl_rows=60, tbl_width_chars=200):
    print(det)
# near-boundary events: com date within 3 days of entry or exit
nb = j.filter(((pl.col("com_date") - pl.col("entry")).dt.total_days().abs() <= 4) | ((pl.col("com_date") - pl.col("exit")).dt.total_days().abs() <= 4))
with pl.Config(tbl_rows=60, tbl_width_chars=200):
    print("near boundary:", nb.select(KEY + ["b3_symbol", "entry", "exit", "com_date", "ex_cal", "ex_bar", "in_cal", "in_bar"]).sort(KEY))
