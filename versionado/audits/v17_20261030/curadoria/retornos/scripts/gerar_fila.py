"""Fila D8: barras de quebra B3 das janelas Yahoo nao corrigidas, na populacao inteira (nao muda dado).
Rodar da raiz do projeto com o P314. Escreve fila_barras.parquet/csv nesta pasta."""
import json, os, sys
from pathlib import Path
import polars as pl
ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT))
from marketdata.services import return_crosscheck as rc
from marketdata.utils.identifiers import b3_symbol_expr

F = ROOT / "data/audits/formacao_v16_2_20261030"
cfg = json.loads((F / "formacao_v16_2.json").read_text("utf8"))
paths = [(F / p).resolve() for p in cfg["inputs"]["signal_reference_series"]]
returns = pl.read_parquet(F / "resultado/retornos_formacao.parquet")
corr = pl.read_parquet(ROOT / "data/audits/formacao_v12_1_20261017/correcoes_retorno_v12_1.parquet")
w = rc.windows(returns, corr)
base = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet")
panel = pl.read_parquet(F / "resultado/painel_formacao.parquet")
symbols = w.filter(pl.col("provider_symbol").str.ends_with(".SA")).with_columns(b3_symbol_expr().alias("s"))["s"].unique().to_list()
cols = ["provider_symbol", "date", "close_raw", "close", "adjustment_segment", "break_reason", "events", "cash_per_share", "share_ratio", "ex_marks", "ratio_event", "cash_event", "adjusted_close", "volume"]
parts = []
owner = {}
for p in paths:
    x = pl.scan_parquet(p).filter(pl.col("provider_symbol").is_in(symbols)).select([c for c in cols]).collect().with_columns(pl.lit(str(p.relative_to(ROOT))).alias("arquivo"))
    parts.append(x)
    for s in x["provider_symbol"].unique().to_list():
        owner.setdefault(s, []).append(p.parent.name)
bars = pl.concat(parts)
dup = {k: v for k, v in owner.items() if len(v) > 1}
print("simbolos em mais de um arquivo:", len(dup), list(dup.items())[:10])
print("barras repetidas:", bars.select(pl.struct("provider_symbol", "date").is_duplicated().sum()).item())
bars = bars.unique(["provider_symbol", "date"], keep="first", maintain_order=True)
prices = pl.scan_parquet((F / cfg["inputs"]["prices"]).resolve()).filter(pl.col("provider_symbol").is_in(w["provider_symbol"].unique().to_list())).select("provider_symbol", "date", "adjusted_close", pl.col("close").alias("y_close")).collect()
q = rc.break_bar_queue(w, prices.select("provider_symbol", "date", "adjusted_close"), bars.select(cols))
print("linhas da fila", q.height, "janelas", q.select("company_id", "formation_date").unique().height, "barras", q.select("b3_symbol", "date").unique().height)
inb = base.with_columns(pl.col("formation_date").cast(pl.Date)).select("company_id", "formation_date", pl.lit(True).alias("na_base"), "return_future_pct", "return_cross_check", "complete_basico", "complete_ampliado", "complete_mercado", "ticker")
q = q.join(inb, on=["company_id", "formation_date"], how="left").with_columns(pl.col("na_base").fill_null(False))
w0 = w.filter(pl.col("provider_symbol").str.ends_with(".SA") & pl.col("correction_type").is_null())
print("janelas por base", q.select("company_id", "formation_date", "na_base").unique().group_by("na_base").len())
print(q.group_by("situacao").len(), q.group_by("break_reason").len())
print("fortes (|ln_yahoo|>0.10) janelas", q.filter(pl.col("ln_yahoo").abs() > 0.10).select("company_id", "formation_date").unique().height, "na base", q.filter((pl.col("ln_yahoo").abs() > 0.10) & pl.col("na_base")).select("company_id", "formation_date").unique().height, "barras", q.filter(pl.col("ln_yahoo").abs() > 0.10).select("b3_symbol", "date").unique().height)
print("diverge barras", q.filter("diverge").select("b3_symbol", "date").unique().height)
q.write_parquet(Path(__file__).resolve().parents[1] / "fila_barras.parquet")

# Segunda passada: razoes documentadas de decisoes.csv (mesma classe) pelo proprio modulo; CTSA3 2020 fica de fora, porque a bonificacao e em outra classe.
dec_path = Path(__file__).resolve().parents[1] / "decisoes.csv"
if dec_path.exists():
    d = pl.read_csv(dec_path, infer_schema_length=0).filter(pl.col("razao_documentada").is_not_null() & (pl.col("confianca") == "alta"))
    d = d.filter(~((pl.col("ticker") == "CTSA3") & (pl.col("data_barra") == "2020-07-02")))
    sym = q.select("company_id", pl.col("date").cast(pl.String).alias("data_barra"), pl.col("b3_symbol").alias("provider_symbol"), pl.col("date"))
    doc = d.join(sym, on=["company_id", "data_barra"]).select("provider_symbol", "date", pl.col("razao_documentada").cast(pl.Float64))
    q2 = rc.break_bar_queue(w, prices.select("provider_symbol", "date", "adjusted_close"), bars.select(cols), documented=doc)
    q2.write_parquet(Path(__file__).resolve().parents[1] / "fila_barras_com_razao.parquet")
    print("com razao:", q2.group_by("situacao", "diverge").len().sort("situacao"))
    print(q2.filter("diverge").select("b3_symbol", "date", "situacao", "ln_yahoo", "ln_esperado").sort("b3_symbol"))
