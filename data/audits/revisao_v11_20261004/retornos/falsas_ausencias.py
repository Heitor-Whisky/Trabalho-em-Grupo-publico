"""v11: correções das 13 falsas ausências de negócio (o Yahoo marca volume zero numa ponta em que a B3 registra negócio).

Executar da raiz: python data/audits/revisao_v11_20261004/retornos/falsas_ausencias.py
Insumo: data/audits/revisao_periodos_v9_20261004/mercado/13_falsas_ausencias_negocio.csv (auditoria de 04/10). Decisão D4
do plano v11 (docs/pesquisa/PLANO_V11.md): corrigir só estas linhas, com o preço da série de retorno total da B3 de cada
companhia (política de BDI v1 para as 277, v2 para as recuperadas: as séries de data/research/serie_b3_*), mantendo o
retorno do Yahoo como original. Validação dos preços: o registro bruto da COTAHIST (negócio, quantidade e BDI no pregão
da ponta) e a série B3 no mesmo segmento de ajuste nas duas pontas. Mesma grade e mesma comparação da revisão v9
(data/audits/revisao_v9_20261003/comum.py e retornos/diagnosticar.py: série B3 preenchida no calendário da formação).
Saídas: correcoes_falsas_ausencias.parquet (esquema de apply_return_corrections, correction_type = b3_series) e
falsas_ausencias.csv (as 13, com os registros brutos da COTAHIST nas pontas e a decisão).
"""
import importlib.util
import sys
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import fill_calendar

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "data/audits/revisao_v9_20261003"))
import comum as C  # noqa: E402
spec = importlib.util.spec_from_file_location("diagnosticar", ROOT / "data/audits/revisao_v9_20261003/retornos/diagnosticar.py")
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)
AUDIT = ROOT / "data/audits/revisao_periodos_v9_20261004/mercado/13_falsas_ausencias_negocio.csv"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
KEY = ["company_id", "formation_date"]


def main():
    cases = pl.read_csv(AUDIT, infer_schema_length=0).with_columns(pl.col("formation_date").str.to_date())
    assert cases.height == 13 and not cases.select(KEY).is_duplicated().any()
    w = C.windows().join(cases.select(KEY), on=KEY, how="inner")
    assert w.height == 13
    bars = C.series(w["b3_symbol"].unique().to_list())
    grid = fill_calendar(bars.select("provider_symbol", "date", "close", "adjusted_close", "volume", "adjustment_segment", "price_source"),
                         C.calendar(), outside="drop")
    comp = D.compare(w, grid)
    # Raw COTAHIST at both ends (spot market, the ticker of the window): the evidence that the share traded.
    raw = pl.concat([pl.scan_parquet(p).filter(pl.col("ticker").is_in(comp["ticker"].unique().to_list()))
                     .select("ticker", "date", "bdi_code", "trades_count", "quantity", "close_raw", "quote_factor", "isin").collect()
                     for p in sorted(VISTA.glob("*.parquet"))]).with_columns(pl.col("date").str.to_date())
    for end in ["entry", "exit"]:
        comp = comp.join(raw.rename({c: f"cotahist_{end}_{c}" for c in raw.columns if c not in ("ticker", "date")}).rename({"date": end}),
                         on=["ticker", end], how="left")
    ok = ((pl.col("situacao_b3") == "comparavel") & (pl.col("b3_entry_volume") > 0) & (pl.col("b3_exit_volume") > 0)
          & (pl.col("cotahist_entry_trades_count") > 0) & (pl.col("cotahist_exit_trades_count") > 0)).fill_null(False)
    comp = comp.with_columns(ok.alias("corrigir"), ((pl.col("cotahist_entry_trades_count") == 1) | (pl.col("cotahist_exit_trades_count") == 1))
                             .fill_null(False).alias("ponta_com_um_negocio"))
    if not comp["corrigir"].all():
        raise SystemExit(f"falsa ausência sem validação: {comp.filter(~pl.col('corrigir')).select('ticker', 'formation_date').rows()}")
    evidence = pl.format("Falsa ausência de negócio: o Yahoo tem volume zero numa ponta, a COTAHIST registra {} e {} negócios (BDI {} e {}) na entrada "
                         "e na saída; retorno pela série B3 do papel no mesmo segmento (decisão D4 do plano v11; auditoria de 04/10).",
                         "cotahist_entry_trades_count", "cotahist_exit_trades_count", "cotahist_entry_bdi_code", "cotahist_exit_bdi_code")
    corr = comp.select(
        "company_id", "formation_date", "entry", "exit", pl.col("b3_entry_adjusted").alias("entry_adjusted"), pl.col("b3_exit_adjusted").alias("exit_adjusted"),
        pl.col("b3_entry_volume").cast(pl.Int64).alias("entry_volume"), pl.col("b3_exit_volume").cast(pl.Int64).alias("exit_volume"),
        pl.col("b3_entry_segment").cast(pl.Int64).alias("entry_segment"), pl.col("b3_exit_segment").cast(pl.Int64).alias("exit_segment"),
        evidence.alias("evidence"), (pl.col("b3_exit_adjusted") / pl.col("b3_entry_adjusted") - 1).alias("return"), "provider_symbol",
        pl.lit("b3_series").alias("correction_type")).sort(KEY)
    corr.write_parquet(O / "correcoes_falsas_ausencias.parquet")
    comp.drop([c for c in comp.columns if comp.schema[c] == pl.List]).sort(KEY).write_csv(O / "falsas_ausencias.csv")
    print(comp.sort(KEY).select("ticker", "formation_date", "return_yahoo_adj", "b3_return", "diff_pp", "ponta_com_um_negocio"))


if __name__ == "__main__":
    main()
