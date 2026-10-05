"""Varredura independente: proventos da B3 omitidos pelo Yahoo em todas as janelas Yahoo da formação v9."""
import math, sys
from pathlib import Path
import polars as pl

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo")
E03 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos"
OUT = Path(__file__).resolve().parent
K = ["company_id", "formation_date"]

w = (pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet")
     .filter(pl.col("provider_symbol").str.ends_with(".SA"))
     .select(K + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "return_status"]))
print("janelas Yahoo", w.height)
w = w.with_columns(pl.col("provider_symbol").str.replace(r"\.SA$", "").alias("tk")).with_columns(
    pl.col("tk").str.slice(0, 4).alias("code"), pl.col("tk").str.slice(4).alias("suf"))
TYPE = {"3": "ON", "4": "PN", "5": "PNA", "6": "PNB", "7": "PNC", "8": "PND", "11": "UNT"}
w = w.with_columns(pl.col("suf").replace_strict(TYPE, default=None).alias("typeStock"))

cash = []
for d in ["eventos_b3_20261002", "eventos_b3_recuperadas_20261003"]:
    e = pl.read_parquet(ROOT / f"data/research/{d}/eventos_dinheiro.parquet")
    cash.append(e.select("code", "typeStock", "valueCash", "corporateAction", "lastDatePriorEx", "closingPricePriorExDate", "dateApproval"))
num = lambda c: pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
cash = (pl.concat(cash).unique().with_columns(num("valueCash").alias("D"), num("closingPricePriorExDate").alias("P"),
                                               pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com")))
# soma por data com (regra das séries oficiais: P/(P - soma D))
cash_d = cash.group_by("code", "typeStock", "com").agg(pl.col("D").sum(), pl.col("P").first(),
                                                       pl.col("corporateAction").unique().sort().str.join("+").alias("acoes"))
ev = w.join(cash_d, on=["code", "typeStock"], how="inner").filter((pl.col("com") >= pl.col("entry")) & (pl.col("com") < pl.col("exit")))
ev = ev.with_columns((-(1 - pl.col("D") / pl.col("P")).log()).alias("c_b3"))
print("eventos B3 em janelas Yahoo", ev.height, "janelas com evento", ev.select(K).unique().height)

y = (pl.read_parquet(ROOT / "data/research/precos_yahoo_20261003/precos.parquet", columns=["provider_symbol", "date", "close", "adjusted_close"])
     .filter(pl.col("close").is_not_null() & pl.col("adjusted_close").is_not_null() & (pl.col("close") > 0))
     .unique(subset=["provider_symbol", "date"]).sort(["provider_symbol", "date"])
     .with_columns((pl.col("adjusted_close") / pl.col("close")).log().alias("f")))
# barra Yahoo <= com e primeira barra > com
evs = ev.sort("com")
before = evs.join_asof(y.select("provider_symbol", pl.col("date").alias("d_com"), pl.col("f").alias("f_com")).sort("d_com"),
                       left_on="com", right_on="d_com", by="provider_symbol", strategy="backward")
yy = y.select("provider_symbol", pl.col("date").alias("d_ex"), pl.col("f").alias("f_ex")).sort("d_ex")
after = before.with_columns((pl.col("com") + pl.duration(days=1)).alias("_n")).sort("_n").join_asof(
    yy, left_on="_n", right_on="d_ex", by="provider_symbol", strategy="forward")
after = after.with_columns((pl.col("f_ex") - pl.col("f_com")).alias("c_y")).with_columns(
    pl.when(pl.col("c_y").is_null()).then(pl.lit("sem_barra"))
    .when(pl.col("c_y").abs() <= 1e-6).then(pl.lit("omitido"))
    .when((pl.col("c_y") - pl.col("c_b3")).abs() <= pl.max_horizontal(pl.lit(1e-5), 0.02 * pl.col("c_b3"))).then(pl.lit("refletido"))
    .when(pl.col("c_y") > pl.col("c_b3")).then(pl.lit("excedente")).otherwise(pl.lit("parcial")).alias("sit"))
after.write_parquet(OUT / "sweep_eventos.parquet")
print(after["sit"].value_counts().sort("count", descending=True))
win = after.group_by(K + ["provider_symbol"]).agg(
    (pl.col("sit") == "omitido").sum().alias("n_omit"), (pl.col("sit") == "parcial").sum().alias("n_parc"),
    (pl.col("sit") == "excedente").sum().alias("n_exc"), pl.col("c_b3").filter(pl.col("sit") == "omitido").sum().alias("c_omit"),
    pl.col("c_b3").sum().alias("C_b3"), pl.col("c_y").sum().alias("C_y"))
flag = win.filter((pl.col("n_omit") > 0) | (pl.col("n_parc") > 0))
print("janelas com omitido ou parcial (minha varredura):", flag.height, " com omitido:", win.filter(pl.col("n_omit") > 0).height)

col = pl.read_csv(E03 / "janelas_com_evento.csv", infer_schema_length=0).with_columns(pl.col("formation_date").str.to_date())
print("coletor janelas com evento", col.height, col["omissao"].value_counts())
cmp = flag.join(col.select(K + ["omissao", "detalhe_omissao", "decisao", "trechos_omitidos", "trechos_parciais", "dif_pp"]), on=K, how="left")
print("minhas omissoes (omitido>0) sem omissao no coletor:")
miss = cmp.filter((pl.col("n_omit") > 0) & (pl.col("omissao").is_null() | (pl.col("omissao") == "nenhuma")))
print(miss.sort("c_omit", descending=True))
miss.write_csv(OUT / "sweep_miss_omit.csv")
miss2 = cmp.filter((pl.col("n_omit") == 0) & (pl.col("omissao").is_null() | (pl.col("omissao") == "nenhuma")))
print("parciais minhas sem omissao no coletor:", miss2.height)
miss2.write_csv(OUT / "sweep_miss_parc.csv")
# inverso: coletor total sem omitido na minha
tot = col.filter(pl.col("omissao") == "total").select(K + ["ticker", "decisao"]).join(win, on=K, how="left")
print("coletor total sem omitido na minha:")
print(tot.filter(pl.col("n_omit").is_null() | (pl.col("n_omit") == 0)))
# janelas com evento no coletor e não na minha
print("janelas com evento só no coletor:", col.join(win, on=K, how="anti").height, "só na minha:", win.join(col, on=K, how="anti").height)
win.join(col, on=K, how="anti").write_csv(OUT / "sweep_so_minha.csv")
col.join(win, on=K, how="anti").select(K + ["ticker", "omissao", "acoes_na_janela"]).write_csv(OUT / "sweep_so_coletor.csv")
