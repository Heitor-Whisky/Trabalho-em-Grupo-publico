"""E03: situação das janelas que entram na v11 (47 recuperações temporais e 13 falsas ausências) quanto a omissões de proventos.

Executar da raiz (P314), depois de varrer_omissoes.py:
    python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/listas_v11.py
Grava listas_v11_47_13.csv nesta pasta. Só lê.
"""
import sys
from pathlib import Path

import polars as pl

sys.stdout.reconfigure(encoding="utf-8")
O = Path(__file__).resolve().parent
ROOT = Path.cwd()
K = ["company_id", "formation_date"]
TEMPORAL = ROOT / "data/audits/revisao_exclusoes_v9_20261004/etapas_finais/temporal_linhas_adicionais_simuladas.csv"
FALSAS = ROOT / "data/audits/revisao_periodos_v9_20261004/mercado/13_falsas_ausencias_negocio.csv"
FORM = ROOT / "data/audits/formacao_v9_20261003/resultado"


def main():
    tem = pl.read_csv(TEMPORAL, infer_schema_length=0).select("company_id", pl.col("signal_date").str.to_date().alias("formation_date")).unique()
    fal = pl.read_csv(FALSAS, infer_schema_length=0).select("company_id", pl.col("formation_date").str.to_date()).unique()
    lst = pl.concat([tem.with_columns(pl.lit("temporal_47").alias("lista")), fal.with_columns(pl.lit("falsa_ausencia_13").alias("lista"))])
    r = pl.read_parquet(FORM / "retornos_formacao.parquet", columns=K + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "return_status"])
    p = pl.read_parquet(FORM / "painel_formacao.parquet", columns=K + ["name", "ticker"])
    m = pl.read_parquet(O / "tmp/janelas_metricas.parquet", columns=K + ["pregoes_com_provento", "retorno_yahoo", "retorno_b3", "entry_segment", "exit_segment",
                                                                         "entry_volume_b3", "exit_volume_b3"])
    w = pl.read_csv(O / "janelas_com_evento.csv", infer_schema_length=10000).with_columns(pl.col("formation_date").str.to_date()).select(
        K + ["acoes_na_janela", "omissao", "detalhe_omissao", "criterios_atendidos", "decisao", "motivo"])
    out = (lst.join(p, on=K, how="left").join(r, on=K, how="left").join(m, on=K, how="left").join(w, on=K, how="left")
           .with_columns(pl.col("provider_symbol").str.ends_with(".B3").alias("provedor_b3")))
    out = out.with_columns(
        pl.when(pl.col("provedor_b3")).then(pl.lit("NA: retorno já vem da série de retorno total da B3 (sem Yahoo)"))
        .when(pl.col("pregoes_com_provento").fill_null(0) == 0).then(pl.lit("NA: sem provento em dinheiro da B3 na janela"))
        .otherwise(pl.col("decisao")).alias("situacao_e03"),
        ((pl.col("retorno_b3") - pl.col("retorno_yahoo")) * 100).alias("dif_pp"))
    out = out.select("lista", *K, pl.col("name").alias("empresa"), "ticker", "provider_symbol", "return_status", "entry", "exit", "retorno_yahoo",
                     "retorno_b3", "dif_pp", "entry_volume_b3", "exit_volume_b3", "entry_segment", "exit_segment", "pregoes_com_provento",
                     "acoes_na_janela", "omissao", "detalhe_omissao", "criterios_atendidos", "situacao_e03", "motivo").sort("lista", *K)
    out.write_csv(O / "listas_v11_47_13.csv")
    print(out.group_by("lista", "situacao_e03").len().sort("lista", "situacao_e03"))


if __name__ == "__main__":
    main()
