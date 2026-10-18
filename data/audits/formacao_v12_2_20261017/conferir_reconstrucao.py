"""Conferência da reconstrução pela série B3 dentro das janelas corrigidas (formação v12.2): a B3 é confiável onde substitui o Yahoo?

Executar da raiz: python data/audits/formacao_v12_2_20261017/conferir_reconstrucao.py
Para cada janela corrigida ou suspensa material (|ln k| > 1% ou k desconhecido) em que algum mês foi reconstruído pela série B3, compara o
retorno da própria série B3 entre a entrada e a saída da janela (pregões diários, num só segmento de ajuste) com o retorno corrigido da janela
(return_yahoo_adj_3m), por tipo de correção. Nas correções b3_series as duas medidas são a mesma série (conferência de consistência); nas
documentais, mostra se a B3 concorda com a reconstrução documental; nas suspensões não há retorno corrigido e só se conta a situação.
A comparação mensal composta não serve: as janelas terminam no primeiro pregão depois do trimestre e alcançam um quarto mês.
Saídas: conferencia_reconstrucao.csv e conferencia_reconstrucao.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services import market_signals as ms
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CFG = json.loads((O / "formacao_v12_2.json").read_text("utf8"))
resolve = lambda p: (O / p).resolve()
PANEL = O / "resultado/painel_formacao.parquet"


def main():
    panel = pl.read_parquet(PANEL)
    prices = pl.read_parquet(resolve(CFG["inputs"]["prices"]), columns=["provider_symbol", "date", "adjusted_close", "volume"])
    supp = pl.read_parquet(resolve(CFG["inputs"]["supplementary_prices"]), columns=["provider_symbol", "date", "adjusted_close", "volume", "adjustment_segment"])
    prices = pl.concat([prices.with_columns(pl.lit(0, pl.Int64).alias("adjustment_segment"), pl.col("volume").cast(pl.Float64)),
                        supp.with_columns(pl.col("adjustment_segment").cast(pl.Int64), pl.col("volume").cast(pl.Float64))], how="vertical_relaxed")
    ref = pl.concat([pl.read_parquet(resolve(p), columns=["provider_symbol", "date", "adjusted_close", "volume", "adjustment_segment"])
                     .with_columns(pl.col("adjustment_segment").cast(pl.Int64), pl.col("volume").cast(pl.Float64)) for p in CFG["inputs"]["signal_reference_series"]]
                    ).unique(["provider_symbol", "date"], keep="first", maintain_order=True)
    symbols = set(panel["provider_symbol"].drop_nulls().to_list())
    monthly = ms.monthly_prices(prices, symbols)
    b3 = {s.removesuffix(".SA") + ".B3" for s in symbols if s.endswith(".SA")}
    windows = ms.correction_windows(panel, CFG["market_signals"]["event_corrections"]["material_log"])
    r = ms.corrected_returns(ms.monthly_returns(monthly), ms.monthly_prices(ref, b3), windows, CFG["market_signals"]["event_corrections"]["divergence"])
    corr = panel.filter(pl.col("return_correction_type_3m").is_not_null()).select(
        "provider_symbol", pl.col("entry_3m").alias("w_entry"), pl.col("exit_3m").alias("w_exit"), pl.col("return_yahoo_adj_3m").alias("corrigido"))
    mat = windows.filter(pl.col("w_material")).join(corr, on=["provider_symbol", "w_entry", "w_exit"], how="left")
    daily = ref.select(pl.col("provider_symbol").alias("_b3"), "date", "adjusted_close", "adjustment_segment")
    m = (r.join(mat, on="provider_symbol", how="inner").filter((pl.col("w_entry") < pl.col("date")) & (pl.col("prev_date") < pl.col("w_exit")))
         .group_by("provider_symbol", "w_entry", "w_exit", "w_type", "corrigido", "w_k")
         .agg(pl.len().alias("meses"), pl.col("excluded").sum().alias("excluidos"), pl.col("replaced").sum().alias("reconstruidos"),
              ((1 + pl.col("ret_b3")).product() - 1).alias("b3_composto"), ((1 + pl.col("ret")).product() - 1).alias("provedor_composto")))
    m = m.with_columns(pl.col("provider_symbol").str.replace(r"\.SA$", ".B3").alias("_b3"))
    for end in ("w_entry", "w_exit"):
        m = m.join(daily.rename({"date": end, "adjusted_close": "_p_" + end, "adjustment_segment": "_s_" + end}), on=["_b3", end], how="left")
    m = m.with_columns(pl.when(pl.col("_s_w_entry") == pl.col("_s_w_exit")).then(pl.col("_p_w_exit") / pl.col("_p_w_entry") - 1).alias("b3_janela")).drop(
        "_b3", "_p_w_entry", "_p_w_exit", "_s_w_entry", "_s_w_exit")
    m = m.with_columns(pl.when(pl.col("excluidos") == 0).then(pl.lit("todos_reconstruidos")).when(pl.col("reconstruidos") > 0).then(pl.lit("misto"))
                       .otherwise(pl.lit("restrito")).alias("situacao"),
                       ((1 + pl.col("b3_janela")) / (1 + pl.col("corrigido"))).log().alias("dif_ln_b3_corrigido"))
    m.sort("w_type", "provider_symbol", "w_entry").write_csv(O / "conferencia_reconstrucao.csv")
    full = m.filter((pl.col("reconstruidos") > 0) & pl.col("corrigido").is_not_null() & pl.col("b3_janela").is_not_null())
    summary = {"janelas_materiais_com_meses_na_serie": m.height,
               "por_tipo_e_situacao": m.group_by("w_type", "situacao").len().sort("w_type", "situacao").to_dicts(),
               "com_mes_reconstruido_e_retorno_corrigido": full.group_by("w_type").agg(
                   pl.len().alias("janelas"), pl.col("dif_ln_b3_corrigido").abs().median().alias("mediana_abs"),
                   pl.col("dif_ln_b3_corrigido").abs().max().alias("max_abs"), (pl.col("dif_ln_b3_corrigido").abs() > 0.02).sum().alias("acima_2pct"),
                   (pl.col("dif_ln_b3_corrigido").abs() > 0.05).sum().alias("acima_5pct")).sort("w_type").to_dicts(),
               "inputs": {str(PANEL.relative_to(ROOT)): compute_file_sha256(PANEL)}, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "conferencia_reconstrucao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
