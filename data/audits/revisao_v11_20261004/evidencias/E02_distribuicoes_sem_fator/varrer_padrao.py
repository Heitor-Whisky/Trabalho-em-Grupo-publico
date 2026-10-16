# -*- coding: utf-8 -*-
"""Varredura: janelas incluídas na base v9 (included_main) atravessadas por evento de
distribuição sem fator utilizável (B3) ou por quebra da série B3 do mesmo tipo.

Somente leitura; grava apenas na pasta de evidências E02. Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator/varrer_padrao.py

Critério de "na janela": o evento vale no primeiro pregão depois da data com
(convenção da série B3); está na janela se esse pregão cair em (entry_date, exit_date].
Equivalente: data com em [entry_date, exit_date).
"""
from pathlib import Path
import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E02_distribuicoes_sem_fator"
BASE = ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
EV = [ROOT / "data/research/eventos_b3_20261002/eventos_acoes.parquet",
      ROOT / "data/research/eventos_b3_recuperadas_20261003/eventos_acoes.parquet"]
SER = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet",
       ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
LABELS = ["CIS RED CAP", "CIS RED CAP QTD", "REST CAP ACOES", "REST CAP C/ RED", "INCORPORACAO", "RESG TOTAL RV"]
LISTA_TAREFA = {("PCAR3", "2023-06-30"), ("VAMO3", "2024-09-30"), ("AZEV3", "2024-12-31"),
                ("AXIA3", "2025-09-30"), ("CYRE3", "2025-09-30"), ("OPCT3", "2026-06-30")}

cols = ["company_id", "formation_date", "ticker", "isin", "provider_symbol", "entry_date", "exit_date",
        "return_future_pct", "price_source", "return_cross_check", "janela_com_alerta", "included_main"]
base = (pl.scan_parquet(BASE).filter(pl.col("included_main")).select(cols).collect()
        .with_columns(pl.col("formation_date").cast(pl.Date), pl.col("entry_date").cast(pl.Date), pl.col("exit_date").cast(pl.Date),
                      pl.col("ticker").str.slice(0, 4).alias("code")))
print("linhas incluídas:", base.height)

# Calendário de pregões (datas da COTAHIST à vista, qualquer papel) para achar o pregão ex.
cal = pl.concat([pl.scan_parquet(str(p)).select("date").unique() for p in
                 sorted((ROOT / "data/research/cotahist_vista_v11_20261004/anos").glob("COTAHIST_VISTA_*.parquet"))]).collect()
cal = cal.with_columns(pl.col("date").str.to_date()).unique().sort("date")

# 1) Eventos em ações da B3 com rótulo de distribuição ou emitidos em outro papel.
ev = pl.concat([pl.read_parquet(p).with_columns(pl.lit(p.parent.name).alias("coleta")) for p in EV], how="diagonal")
ev = ev.with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y").alias("data_com"),
                     pl.col("approvedOn").str.to_date("%d/%m/%Y", strict=False).alias("aprovado_em"),
                     pl.col("factor").str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64).alias("fator"))
outro_papel = pl.col("assetIssued").fill_null("").ne("") & pl.col("assetIssued").ne(pl.col("isinCode"))
ev = ev.filter(pl.col("label").is_in(LABELS) | ((pl.col("label") == "BONIFICACAO") & outro_papel))
ev = ev.sort("data_com").join_asof(cal.rename({"date": "data_ex"}).with_columns((pl.col("data_ex") - pl.duration(days=1)).alias("_k")).sort("_k"),
                                   left_on="data_com", right_on="_k", strategy="forward").drop("_k")
ev = ev.with_columns(outro_papel.alias("ativo_em_outro_papel"))
m1 = base.join(ev.rename({"isinCode": "isin"}), on="isin", how="inner").filter(
    (pl.col("data_ex") > pl.col("entry_date")) & (pl.col("data_ex") <= pl.col("exit_date")))
m1b = base.join(ev.rename({"isinCode": "isin_evento"}), on="code", how="inner").filter(
    (pl.col("data_ex") > pl.col("entry_date")) & (pl.col("data_ex") <= pl.col("exit_date")) & (pl.col("isin") != pl.col("isin_evento")))
m1 = m1.select(cols[:-1] + ["label", "assetIssued", "fator", "aprovado_em", "data_com", "data_ex", "ativo_em_outro_papel", "coleta"])
print("eventos B3 (por ISIN) em janelas incluídas:", m1.height)
print("eventos do mesmo emissor em outro ISIN (informativo):", m1b.height)

# 2) Quebras da série B3 dentro das janelas incluídas: sem fator, cisão (marca C) e troca de linhagem.
ser = pl.concat([pl.scan_parquet(str(p)).filter(pl.col("break_reason").is_not_null()).select(
    "provider_symbol", "source_ticker", "date", "isin", "break_reason", "events", "ex_marks", "cash_per_share", "log_gross").collect()
    .with_columns(pl.lit(p.parent.name).alias("serie")) for p in SER])
quebras = ser.filter((pl.col("break_reason") == "recorded_event_without_ratio") | (pl.col("break_reason") == "lineage_exchange")
                     | ((pl.col("break_reason") == "spinoff_or_subscription") & pl.col("ex_marks").str.contains("C")))
m2 = base.join(quebras.rename({"date": "data_quebra"}), left_on="ticker", right_on="source_ticker", how="inner").filter(
    (pl.col("data_quebra") > pl.col("entry_date")) & (pl.col("data_quebra") <= pl.col("exit_date")))
m2 = m2.select(cols[:-1] + ["provider_symbol_right", "serie", "data_quebra", "break_reason", "events", "ex_marks", "cash_per_share", "log_gross"])
print("quebras (sem fator / cisão C / linhagem) em janelas incluídas:", m2.height)

# União por janela
k = ["company_id", "formation_date", "ticker"]
j1 = m1.group_by(k).agg(pl.col("label").unique().sort().str.join("+").alias("rotulos_b3"),
                        pl.col("assetIssued").unique().sort().str.join("+").alias("ativos_emitidos"),
                        pl.col("data_ex").min().alias("data_ex_b3"))
j2 = m2.group_by(k).agg(pl.col("break_reason").unique().sort().str.join("+").alias("motivos_quebra"),
                        pl.col("events").unique().sort().str.join("|").alias("eventos_quebra"),
                        pl.col("ex_marks").unique().sort().str.join("|").alias("marcas_ex"),
                        pl.col("data_quebra").min().alias("data_quebra"))
jan = (base.join(j1, on=k, how="inner").join(j2, on=k, how="full", coalesce=True)
       if False else j1.join(j2, on=k, how="full", coalesce=True))
jan = jan.join(base.select(cols[:-1]), on=k, how="left").with_columns(
    pl.struct("ticker", "formation_date").map_elements(lambda s: (s["ticker"], str(s["formation_date"])) in LISTA_TAREFA,
                                                       return_dtype=pl.Boolean).alias("na_lista_da_tarefa"))
jan = jan.sort("formation_date", "ticker")
print("janelas incluídas com o padrão:", jan.height)
print(jan.select("ticker", "formation_date", "rotulos_b3", "ativos_emitidos", "data_ex_b3", "motivos_quebra", "eventos_quebra",
                 "marcas_ex", "data_quebra", "return_future_pct", "price_source", "na_lista_da_tarefa"))

m1.write_csv(OUT / "varredura_eventos_b3_em_janelas_incluidas.csv")
m2.write_csv(OUT / "varredura_quebras_b3_em_janelas_incluidas.csv")
jan.write_csv(OUT / "varredura_janelas_com_padrao.csv")
ev.write_csv(OUT / "eventos_b3_distribuicao_todos.csv")
