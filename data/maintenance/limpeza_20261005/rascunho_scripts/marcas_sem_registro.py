"""Marcas ex de provento em dinheiro na COTAHIST (D/J/R com mudança de distribuição) em janelas Yahoo sem registro B3."""
import sys
from pathlib import Path
import polars as pl

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo")
OUT = Path(__file__).resolve().parent
K = ["company_id", "formation_date"]
w = (pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet")
     .filter(pl.col("provider_symbol").str.ends_with(".SA")).select(K + ["provider_symbol", "entry", "exit"])
     .with_columns(pl.col("provider_symbol").str.replace(r"\.SA$", "").alias("ticker")))
tks = w["ticker"].unique().to_list()
bars = []
for yr in range(2010, 2027):
    f = ROOT / f"data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{yr}.parquet"
    bars.append(pl.scan_parquet(f).filter(pl.col("ticker").is_in(tks) & (pl.col("bdi_code") == "02"))
                .select("ticker", "date", "share_spec", "dist_number", "close_per_unit").collect())
b = pl.concat(bars).with_columns(pl.col("date").str.to_date()).unique(subset=["ticker", "date"]).sort(["ticker", "date"])
b = b.with_columns(pl.col("dist_number").shift(1).over("ticker").alias("prev_dist"), pl.col("date").shift(1).over("ticker").alias("prev_date"),
                   pl.col("close_per_unit").shift(1).over("ticker").alias("prev_close"),
                   pl.col("share_spec").str.extract(r"\bE([A-Z]{1,3})\b", 1).alias("marks"))
b = b.with_columns(pl.col("marks").shift(1).over("ticker").alias("prev_marks"))
b = b.with_columns(pl.struct("marks", "prev_marks").map_elements(lambda r: "".join(sorted(set(r["marks"] or "") - set(r["prev_marks"] or ""))), return_dtype=pl.String).alias("new_marks"))
m = b.filter((pl.col("dist_number") != pl.col("prev_dist")) & pl.col("new_marks").str.contains("[DJR]"))
print("marcas D/J/R com mudança de distribuição:", m.height)
mw = m.join(w, on="ticker", how="inner").filter((pl.col("date") > pl.col("entry")) & (pl.col("date") <= pl.col("exit")))
print("em janelas Yahoo:", mw.height)
cash = []
for d in ["eventos_b3_20261002", "eventos_b3_recuperadas_20261003"]:
    cash.append(pl.read_parquet(ROOT / f"data/research/{d}/eventos_dinheiro.parquet").select("code", "lastDatePriorEx"))
cash = pl.concat(cash).unique().with_columns(pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com"))
# registro B3 com data com entre o pregão anterior e o dia anterior ao ex (tolerância de calendário)
mw = mw.with_columns(pl.col("ticker").str.slice(0, 4).alias("code"))
reg = mw.join(cash, on="code", how="inner").filter((pl.col("com") >= pl.col("prev_date")) & (pl.col("com") < pl.col("date"))).select(K + ["date"]).unique()
sem = mw.join(reg, on=K + ["date"], how="anti")
print("marcas sem registro B3 (por código atual):", sem.height, "janelas:", sem.select(K).unique().height)
y = (pl.read_parquet(ROOT / "data/research/precos_yahoo_20261003/precos.parquet", columns=["provider_symbol", "date", "close", "adjusted_close"])
     .filter(pl.col("close").is_not_null() & pl.col("adjusted_close").is_not_null() & (pl.col("close") > 0))
     .unique(subset=["provider_symbol", "date"]).with_columns((pl.col("adjusted_close") / pl.col("close")).log().alias("f")))
sem = sem.join(y.select("provider_symbol", "date", pl.col("f").alias("f_ex")), on=["provider_symbol", "date"], how="left").join(
    y.select("provider_symbol", pl.col("date").alias("prev_date"), pl.col("f").alias("f_prev")), on=["provider_symbol", "prev_date"], how="left")
sem = sem.with_columns((pl.col("f_ex") - pl.col("f_prev")).alias("c_y"))
sem = sem.with_columns(pl.when(pl.col("c_y").is_null()).then(pl.lit("sem_barra_yahoo")).when(pl.col("c_y").abs() <= 1e-6)
                       .then(pl.lit("yahoo_sem_fator")).otherwise(pl.lit("yahoo_com_fator")).alias("yahoo"))
print(sem["yahoo"].value_counts())
sem.write_csv(OUT / "marcas_sem_registro.csv")
pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(250)
print(sem.filter(pl.col("yahoo") != "yahoo_com_fator").select(K + ["ticker", "date", "share_spec", "new_marks", "prev_dist", "dist_number", "prev_close", "close_per_unit", "c_y", "yahoo"]))
