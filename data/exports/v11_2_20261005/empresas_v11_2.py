"""Tabela da aba "Empresas" do Excel v11.2: as 368 da v11 mais a Smiles S.A. original (CVM 023140), com as observações da v11.2.

Executar da raiz, depois de entregar.py: python data/exports/v11_2_20261005/empresas_v11_2.py
As 368: a tabela da v11 (data/exports/v11_20261004/empresas_v11.parquet). A Smiles: nome, código CVM e CNPJ da seleção v11.2
(data/research/round16/selecao_v11_2.parquet), setor e situação do cadastro complementado (round16/companies_reference_v11_2.parquet, com o
registro da 023140 do tema E21), ticker SMLE3 do candidato da formação v11.2. Observações: linhas de cada companhia no painel v11.2.
Saída: empresas_v11_2.parquet.
"""
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V10G = ROOT / "data/exports/v11_20261004/empresas_v11.parquet"  # the previous table (name kept from the v11 code)
SEL = ROOT / "data/research/round16/selecao_v11_2.parquet"
REFERENCE = ROOT / "data/research/round16/companies_reference_v11_2.parquet"
CANDIDATES = ROOT / "data/audits/formacao_v11_2_20261005/candidatos_formacao_v11_2.csv"


def main():
    old = pl.read_parquet(V10G)
    sel = pl.read_parquet(SEL)
    new = sel.filter(~pl.col("company_id").is_in(old["company_id"].implode()))
    ref = pl.read_parquet(REFERENCE).filter(pl.col("internal_company_id").is_not_null()).select(
        pl.col("internal_company_id").alias("company_id"), pl.col("setor_atividade_cvm").alias("sector"), pl.col("situacao_registro_cvm").alias("situacao")).unique("company_id")
    tickers = (pl.read_csv(CANDIDATES, infer_schema_length=0).group_by("company_id")
               .agg(pl.col("ticker").unique().sort().str.join(", ").alias("ticker")))
    # CVM code and CNPJ: from the selection, otherwise from the supplemented reference.
    ids = pl.read_parquet(REFERENCE).filter(pl.col("internal_company_id").is_not_null()).select(
        pl.col("internal_company_id").alias("company_id"), pl.col("codigo_cvm").alias("_cvm"), pl.col("cnpj_digits").alias("_cnpj")).unique("company_id")
    added = (new.select("name", "company_id", "codigo_cvm", pl.col("cnpj_digits").alias("cnpj")).join(ids, on="company_id", how="left")
             .with_columns(pl.coalesce("codigo_cvm", "_cvm").alias("codigo_cvm"), pl.coalesce("cnpj", "_cnpj").alias("cnpj")).drop("_cvm", "_cnpj")
             .join(tickers, on="company_id", how="left").join(ref, on="company_id", how="left"))
    panel = pl.read_parquet(O / "painel_fundamentos.parquet", columns=["company_id"]).group_by("company_id").len("observations")
    table = (pl.concat([old.drop("observations"), added.select([c for c in old.columns if c != "observations"]).cast(old.drop("observations").schema)],
                       how="vertical")
             .join(panel, on="company_id", how="left").with_columns(pl.col("observations").fill_null(0).cast(old.schema["observations"]))
             .select(old.columns).sort("name"))
    if table["company_id"].is_duplicated().any() or table.height != sel.height or table.select(pl.all().null_count()).sum_horizontal().item():
        raise ValueError("tabela de empresas inconsistente: " + str(table.select(pl.all().null_count()).to_dicts()))
    table.write_parquet(O / "empresas_v11_2.parquet")
    print(table.height, "companhias;", table["observations"].sum(), "observações;", added.height, "nova(s)")


if __name__ == "__main__":
    main()
