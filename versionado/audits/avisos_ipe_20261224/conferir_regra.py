"""A regra que entra na cadeia (``return_rules.rights_corrections``) dá, nas janelas da v17, os retornos medidos em ``direitos_janelas.csv`` (direitos) e
``acoes_janelas.csv`` (ações de outra companhia). Não muda nada.

    python versionado/audits/avisos_ipe_20261224/conferir_regra.py <pasta das séries canônicas>"""
import sys
from pathlib import Path

import polars as pl

from marketdata.services.return_rules import KEY, rights_corrections

HERE = Path(__file__).resolve().parent
TABLE = HERE.parents[1] / "live/direitos_subscricao/direitos_subscricao.csv"

if __name__ == "__main__":
    day = lambda name: pl.col(name).str.to_date()
    windows = pl.read_csv(HERE.parent / "proventos_fras_le_20261224/direitos_fora_do_e10.csv", infer_schema_length=0).select(
        "company_id", day("formation_date"), (pl.col("ticker") + ".SA").alias("provider_symbol"), day("entry_date").alias("entry"), day("exit_date").alias("exit"),
        (pl.col("v17_pct").cast(pl.Float64) / 100).alias("return_yahoo_adj"))
    shares = pl.read_csv(HERE / "acoes_janelas.csv", infer_schema_length=0).with_columns(day("formation_date"), pl.col("com_a_acao_pct").alias("com_o_direito_pct"))
    windows = pl.concat([windows, shares.select("company_id", "formation_date", (pl.col("ticker") + ".SA").alias("provider_symbol"), day("entry"), day("exit"),
                                                (pl.col("v17_pct").cast(pl.Float64) / 100).alias("return_yahoo_adj"))])
    # a IFCM3 09/2024 não está nestes avisos: a leitura dela está em distribuicao_sem_marca_20261224
    table = pl.read_csv(TABLE, infer_schema_length=0).filter(pl.col("formation_date") < "2025")  # as janelas da v17; as de 2026 em diante não estão nela
    table = table.filter((pl.col("company_id") != "BR_CVM_025747") | (pl.col("formation_date") != "2024-09-30"))
    found = rights_corrections(table, windows, pl.read_parquet(Path(sys.argv[1]) / "series_b3.parquet"))
    measured = pl.read_csv(HERE / "direitos_janelas.csv", infer_schema_length=0).with_columns(day("formation_date"))
    used = [*KEY, "ticker", "decisao", "com_o_direito_pct"]
    measured = pl.concat([measured.select(used), shares.select(used)]).with_columns(pl.col("com_o_direito_pct").cast(pl.Float64))
    both = found.join(measured, on=KEY, how="left").with_columns((100 * pl.col("return") - pl.col("com_o_direito_pct")).abs().alias("distancia"))
    print(both.select("ticker", "formation_date", "correction_type", (100 * pl.col("return")).round(4).alias("retorno_pct"), "distancia"))
    if both["decisao"].to_list() != [{"documental": "corrigir", "suspend": "suspender"}[t] for t in both["correction_type"]] or both["distancia"].max() > 1e-4:
        raise SystemExit("a regra e a medição divergem")
