"""Tabela da aba "Empresas" do Excel v10g: as 277 da tabela usada até a v10f mais as 58 recuperadas, com as observações da v10g.

Executar da raiz: python data/exports/v10g_20261003/empresas_v10g.py
As 277: nome, tickers, código CVM, CNPJ, setor e situação da tabela auxiliar usada pelos Excel anteriores
(data/audits/continuidade_fundamentos_B_20260918/excel_aux_mestrado/empresas_mestrado.parquet). As 58: os mesmos campos do
cadastro do round5 (companies_reference) e da seleção das 335; tickers das janelas revisadas da round14.
Observações: linhas de cada companhia no painel v10g (a tabela auxiliar trazia contagens de um painel anterior).
Saída: empresas_v10g.parquet.
"""
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
OLD = ROOT / "data/audits/continuidade_fundamentos_B_20260918/excel_aux_mestrado/empresas_mestrado.parquet"
SEL = ROOT / "data/research/round14/selecao_335.parquet"


def main():
    old = pl.read_parquet(OLD)
    sel = pl.read_parquet(SEL)
    ids58 = sel.filter(pl.col("reasons").list.contains("recovered_round14_boundary_review"))
    ref = pl.read_parquet(ROOT / "data/research/round5/companies_reference.parquet").filter(pl.col("internal_company_id").is_not_null()).select(
        pl.col("internal_company_id").alias("company_id"), pl.col("setor_atividade_cvm").alias("sector"), pl.col("situacao_registro_cvm").alias("situacao")).unique("company_id")
    tickers = (pl.read_parquet(ROOT / "data/research/round14/intervalos_revisados.parquet").group_by("company_id")
               .agg(pl.col("ticker").unique().sort().str.join(", ").alias("ticker")))
    new = (ids58.select("name", "company_id", pl.col("codigo_cvm"), pl.col("cnpj_digits").alias("cnpj"))
           .join(tickers, on="company_id", how="left").join(ref, on="company_id", how="left"))
    panel = pl.read_parquet(O / "painel_fundamentos.parquet", columns=["company_id"]).group_by("company_id").len("observations")
    table = (pl.concat([old.drop("observations"), new.select([c for c in old.columns if c != "observations"])], how="vertical")
             .join(panel, on="company_id", how="left").with_columns(pl.col("observations").fill_null(0).cast(old.schema["observations"]))
             .select(old.columns).sort("name"))
    if table["company_id"].is_duplicated().any() or table.height != 335 or table.select(pl.all().null_count()).sum_horizontal().item():
        raise ValueError("tabela de empresas inconsistente")
    table.write_parquet(O / "empresas_v10g.parquet")
    print(table.height, "companhias;", table["observations"].sum(), "observações")


if __name__ == "__main__":
    main()
