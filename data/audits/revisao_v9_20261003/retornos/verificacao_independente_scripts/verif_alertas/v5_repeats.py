"""Repeated cash events: raw counts per code, raw-move residuals from raw COTAHIST, and the test over all windows with a B3 return."""
import importlib.util
import math
import os
import sys
import polars as pl

ROOT = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
os.chdir(ROOT)
sys.path.insert(0, ROOT)
OUT = os.path.dirname(os.path.abspath(__file__))
KEY = ["company_id", "formation_date"]
spec = importlib.util.spec_from_file_location("classificar", ROOT + "/data/audits/revisao_v9_20261003/proventos/classificar.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
import comum as M  # noqa: E402  (loaded by classificar's sys.path insert)

csv = pl.read_csv("data/audits/revisao_v9_20261003/proventos/proventos_repetidos_janelas.csv", try_parse_dates=True)
# 1) raw counts per code for every listed event
EV = ["data/research/eventos_b3_20261002", "data/research/eventos_b3_recuperadas_20261003"]
raw = pl.concat([pl.read_parquet(e + "/eventos_dinheiro.parquet") for e in EV], how="diagonal_relaxed").unique()
raw = raw.with_columns(pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com"),
                       (pl.col("valueCash").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64) / pl.col("quotedPerShares").cast(pl.Float64)).alias("vps"))
print("NOTE: raw concatenation of both extractions deduplicated with unique(); counts below are per extraction file rows")
raws = [pl.read_parquet(e + "/eventos_dinheiro.parquet").with_columns(pl.lit(i).alias("ext")) for i, e in enumerate(EV)]
raw = pl.concat(raws, how="diagonal_relaxed").with_columns(pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com"),
                                                          (pl.col("valueCash").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64) / pl.col("quotedPerShares").cast(pl.Float64)).alias("vps"))
rows = []
for e in csv.iter_rows(named=True):
    codes = e["codes"].split("/")
    m = raw.filter(pl.col("code").is_in(codes) & (pl.col("corporateAction") == e["label"]) & (pl.col("com") == e["com_date"]) & ((pl.col("vps") - e["value_per_share"]).abs() < 1e-12))
    per = m.group_by("ext", "code", "typeStock", "dateApproval").len().sort("ext", "code")
    rows.append({"cid": e["company_id"], "fd": str(e["formation_date"]), "label": e["label"], "com": str(e["com_date"]), "classe": e["classe"], "k": e["k"],
                 "raw": per.select(pl.concat_str([pl.col("ext").cast(pl.String), "code", "typeStock", "dateApproval", pl.col("len").cast(pl.String)], separator=":")).to_series().to_list()})
for r in rows:
    print(r)

# 2) raw-move residuals from raw COTAHIST for the true repeats (independent of the series columns)
Q = ["data/research/cotahist_b3_20261002/cotacoes.parquet", "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]
q = pl.concat([pl.read_parquet(p, columns=["ticker", "date", "close_raw", "quote_factor", "bdi_code"]) for p in Q]).with_columns(pl.col("date").str.to_date()).unique()
ibov = pl.read_parquet("data/research/precos_yahoo_20261003/precos.parquet", columns=["provider_symbol", "date", "adjusted_close"]).filter(pl.col("provider_symbol") == "^BVSP").drop_nulls().sort("date")
alt = {}
w = pl.read_parquet(os.path.join(OUT, "w.parquet"))
for e in csv.filter(pl.col("classe") != "codigo_duplo").iter_rows(named=True):
    sym = w.filter((pl.col("company_id") == e["company_id"]) & (pl.col("formation_date") == e["formation_date"]))["b3_symbol"][0]
    tk = sym.replace(".B3", "")
    s = q.filter(pl.col("ticker") == tk).sort("date").with_columns((pl.col("close_raw") / pl.col("quote_factor")).alias("px"))
    i = s["date"].to_list().index(e["date"])
    p0, p1, d0, d1 = s["px"][i - 1], s["px"][i], s["date"][i - 1], s["date"][i]
    i0 = ibov.filter(pl.col("date") <= d0)["adjusted_close"][-1]
    i1 = ibov.filter(pl.col("date") <= d1)["adjusted_close"][-1]
    mk = math.log(i1 / i0)
    D = e["value_per_share"]
    e1 = math.log(p1 / (p0 - D)) - mk
    ek = math.log(p1 / (p0 - e["k"] * D)) - mk if p0 - e["k"] * D > 0 else None
    print(f"{tk} {e['date']} D={D:.5f} k={e['k']} prev={p0} close={p1} drop={p0 - p1:.4f} ({(p0 - p1) / D:.2f} x D)  e1={e1:.5f} (csv {e['e_uma']:.5f})  ek={ek:.5f} (csv {e['e_k']:.5f})  p95={e['p95']:.4f} => "
          f"{'|e1|-|ek|=' + format(abs(e1) - abs(ek), '.4f')}")

# 3) the same test on every window whose B3 return exists (Yahoo windows with a comparable B3 series included)
comp = pl.read_parquet("data/audits/revisao_v9_20261003/retornos/janelas_comparadas.parquet").select(KEY + ["situacao_b3"])
ww = M.windows().filter(pl.col("return_yahoo_adj").is_not_null()).join(comp, on=KEY, how="left").with_columns(
    pl.when(pl.col("provider_symbol").str.ends_with(".B3") | (pl.col("situacao_b3") == "comparavel")).then(pl.lit("somente_b3")).otherwise(pl.lit("x")).alias("return_cross_check"))
cal = M.calendar()
syms = ww["b3_symbol"].unique().to_list()
bars = M.with_benchmark_span(M.series(syms), M.benchmark())
bound = pl.concat([pl.read_parquet(p) for p in M.BOUND]).filter(pl.col("provider_symbol").is_in(syms))
ev = C.repeated_events(ww, bars, cal, bound, M.cash_repeats())
al = pl.read_parquet("data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet").select(KEY + ["return_cross_check"])
ev = ev.join(al, on=KEY, how="left").join(ww.select(KEY + ["ticker"]), on=KEY)
with pl.Config(tbl_rows=80, tbl_width_chars=250):
    print(ev.group_by("return_cross_check", "classe").len().sort("return_cross_check", "classe"))
    print(ev.filter(pl.col("classe") != "codigo_duplo").select(KEY + ["ticker", "return_cross_check", "date", "label", "value_per_share", "k", "classe", "e_uma", "e_k", "p95", "p99"]).sort("ticker", "date"))
ev.write_parquet(os.path.join(OUT, "repeats_all.parquet"))
