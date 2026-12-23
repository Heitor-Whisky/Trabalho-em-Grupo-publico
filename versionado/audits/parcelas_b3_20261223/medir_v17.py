"""Gera janelas_v17.csv: as janelas de três meses da base v17 em que o retorno usado deixou de fora parte de um provento repetido pela B3.
Gera também pendentes_nos_sinais.csv: as repetições ainda sem prova que caem nos 61 meses que o beta de alguma linha da base lê (``linhas_beta``) ou nos 13 do
momento (``linhas_momento``), da mais pesada à mais leve: a fila de leitura.

    python versionado/audits/parcelas_b3_20261223/medir_v17.py

``devido_pct``: os proventos da data ex pela tabela das parcelas, em % do fechamento anterior; ``usado_pct``: o que a fonte do retorno pôs no mesmo dia (o passo
do ajuste do Yahoo, ou a série da B3 com cada repetição contada uma vez); ``falta_pct`` = devido - usado, cerca do que falta ao retorno, em pontos percentuais.
Fica de fora a janela já corrigida por documento na v17 (outra fonte de preço) e a diferença de até 3% do provento ou 0,05 ponto."""
from pathlib import Path

import polars as pl

from classificar import MAX_DIAS, REPEAT_KEY, REPEAT_UNREAD, SAIDA, TOL, _date, extract_share_class, grupos, localizar, passos

BASE = "versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet"
FONTES = {"yahoo_chart_adjusted_close": "yahoo", "b3_cotahist_total_return": "b3"}


def janelas() -> pl.DataFrame:
    tabela = pl.read_csv(localizar(SAIDA), infer_schema=False).select(REPEAT_KEY + [pl.col("conta").cast(pl.Int64), "prova"])
    e = grupos().join(tabela, on=REPEAT_KEY, how="left", nulls_equal=True).with_columns(pl.col("conta").fill_null(1))
    dias = e.group_by("company_id", "typeStock", "com").agg((pl.col("parte") * pl.col("conta")).sum().alias("devido"), pl.col("parte").sum().alias("uma_vez"),
                                                            pl.col("n").max().alias("n"), pl.col("prova").drop_nulls().unique().sort().str.join("+")).filter(pl.col("n") > 1)
    dia = lambda c: pl.col(c).cast(pl.String).str.slice(0, 10).str.to_date()
    base = pl.read_parquet(localizar(BASE)).select("company_id", "ticker", "price_source", dia("formation_date").alias("formation_date"), dia("entry_date").alias("entrada"),
                                                   dia("exit_date").alias("saida")).filter(pl.col("price_source").is_in(list(FONTES)))
    base = base.with_columns(pl.col("ticker").map_elements(extract_share_class, return_dtype=pl.String).alias("typeStock"), pl.col("price_source").replace_strict(FONTES).alias("fonte"))
    j = base.join(dias, on=["company_id", "typeStock"]).filter((pl.col("com") >= pl.col("entrada")) & (pl.col("com") < pl.col("saida")))
    distancia = pl.when(pl.col("antes") > pl.col("com")).then((pl.col("antes") - pl.col("com")).dt.total_days()).when(pl.col("dia") <= pl.col("com")).then((pl.col("com") - pl.col("dia")).dt.total_days() + 1).otherwise(0)
    y = (j.select("company_id", "typeStock", "com").unique().join(passos(), on=["company_id", "typeStock"]).with_columns(distancia.alias("dist")).filter(pl.col("dist") <= MAX_DIAS)
         .sort("dist", "foto").unique(["company_id", "typeStock", "com"], keep="first", maintain_order=True).select("company_id", "typeStock", "com", "passo"))
    j = j.join(y, on=["company_id", "typeStock", "com"], how="left").with_columns(pl.when(pl.col("fonte") == "b3").then("uma_vez").otherwise(pl.col("passo").fill_null(0.0)).alias("usado"))
    pct = lambda c: (100 * pl.col(c)).round(3).alias(c + "_pct")
    return j.with_columns((pl.col("devido") - pl.col("usado")).alias("falta")).filter(pl.col("falta") >= pl.max_horizontal(pl.lit(0.0005), TOL * pl.col("devido"))).sort("falta", descending=True).select(
        "company_id", "ticker", "formation_date", "fonte", pl.col("com").alias("data_com"), pct("devido"), pct("usado"), pct("falta"), "prova")


def pendentes() -> pl.DataFrame:
    p = pl.read_csv(localizar(SAIDA), infer_schema_length=2000).filter(pl.col("prova").is_in(REPEAT_UNREAD)).with_columns(_date("lastDatePriorEx").alias("com"))
    base = pl.read_parquet(localizar(BASE)).select("company_id", "ticker", pl.col("formation_date").cast(pl.String).str.slice(0, 10).str.to_date())
    base = base.with_columns(pl.col("ticker").map_elements(extract_share_class, return_dtype=pl.String).alias("typeStock"))
    j = p.join(base, on=["company_id", "typeStock"]).filter((pl.col("com") < pl.col("formation_date")) & (pl.col("com") >= pl.col("formation_date").dt.offset_by("-61mo")))
    return j.group_by(REPEAT_KEY + ["n", "peso_pct", "prova"]).agg(pl.len().alias("linhas_beta"), (pl.col("com") >= pl.col("formation_date").dt.offset_by("-13mo")).sum().alias("linhas_momento")).sort(
        "peso_pct", "company_id", "lastDatePriorEx", "typeStock", "valueCash", descending=[True] + [False] * 4, nulls_last=True)


if __name__ == "__main__":
    t = janelas()
    t.write_csv(Path(__file__).with_name("janelas_v17.csv"))
    with pl.Config(tbl_rows=80, tbl_cols=12):
        print(t.group_by("fonte").agg(pl.len(), pl.col("falta_pct").max(), pl.col("falta_pct").median().alias("mediana")), t)
        q = pendentes()
        q.write_csv(Path(__file__).with_name("pendentes_nos_sinais.csv"))
        print(q.drop("quotedPerShares", "dateApproval"))
