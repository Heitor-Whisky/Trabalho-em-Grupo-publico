"""Tabela da aba "Empresas" do Excel v11: as 335 da v10g mais as 33 companhias novas da round15, com as observações da v11.

Executar da raiz, depois de entregar.py: python data/exports/v11_20261004/empresas_v11.py
As 335: a tabela da v10g (data/exports/v10g_20261003/empresas_v10g.parquet). As 33 (as 32 da round15 e a Atom/Fictor): nome, código
CVM e CNPJ da seleção v11 (data/research/round15/selecao_v11.parquet), setor e situação do cadastro do round5 (companies_reference),
tickers dos candidatos da formação v11. Observações: linhas de cada companhia no painel v11.
Saída: empresas_v11.parquet.
"""
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V10G = ROOT / "data/exports/v10g_20261003/empresas_v10g.parquet"
SEL = ROOT / "data/research/round15/selecao_v11.parquet"
CANDIDATES = ROOT / "data/audits/formacao_v11_20261004/candidatos/candidatos_formacao_v11.csv"


def main():
    old = pl.read_parquet(V10G)
    sel = pl.read_parquet(SEL)
    new = sel.filter(~pl.col("company_id").is_in(old["company_id"].implode()))
    ref = pl.read_parquet(ROOT / "data/research/round5/companies_reference.parquet").filter(pl.col("internal_company_id").is_not_null()).select(
        pl.col("internal_company_id").alias("company_id"), pl.col("setor_atividade_cvm").alias("sector"), pl.col("situacao_registro_cvm").alias("situacao")).unique("company_id")
    tickers = (pl.read_csv(CANDIDATES, infer_schema_length=0).group_by("company_id")
               .agg(pl.col("ticker").unique().sort().str.join(", ").alias("ticker")))
    # The selection row of Atom/Fictor (copied from the universe row of the round14) has no CVM code or CNPJ: from the reference.
    ids = pl.read_parquet(ROOT / "data/research/round5/companies_reference.parquet").filter(pl.col("internal_company_id").is_not_null()).select(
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
    table.write_parquet(O / "empresas_v11.parquet")
    print(table.height, "companhias;", table["observations"].sum(), "observações;", added.height, "novas")


if __name__ == "__main__":
    main()
