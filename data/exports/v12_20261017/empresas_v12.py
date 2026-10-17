"""Tabela da aba "Empresas" do Excel do painel v12: as 369 da v11.2 mais as 59 companhias novas da v12, com as observações do painel v12.

Executar da raiz, depois do release-panel v12: python data/exports/v12_20261017/empresas_v12.py
Mesma regra da v11.2 (data/exports/v11_2_20261005/empresas_v11_2.py): as 369 vêm da tabela da v11.2; as novas, de nome, código CVM e CNPJ da
seleção v12 (data/research/round17/selecao_v12.parquet), com setor e situação do cadastro complementado (round17/companies_reference_v12.parquet)
e os tickers dos candidatos da formação v12 (vazio para as companhias sem candidato). Observações: linhas de cada companhia no painel v12.
Saída: empresas_v12.parquet.
"""
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PREVIOUS = ROOT / "data/exports/v11_2_20261005/empresas_v11_2.parquet"
SEL = ROOT / "data/research/round17/selecao_v12.parquet"
REFERENCE = ROOT / "data/research/round17/companies_reference_v12.parquet"
CANDIDATES = ROOT / "data/audits/formacao_v12_20261017/candidatos/candidatos_v12.csv"


def main():
    old = pl.read_parquet(PREVIOUS)
    sel = pl.read_parquet(SEL)
    new = sel.filter(~pl.col("company_id").is_in(old["company_id"].implode()))
    reference = pl.read_parquet(REFERENCE).filter(pl.col("internal_company_id").is_not_null())
    ref = reference.select(pl.col("internal_company_id").alias("company_id"), pl.col("setor_atividade_cvm").alias("sector"),
                           pl.col("situacao_registro_cvm").alias("situacao")).unique("company_id")
    ids = reference.select(pl.col("internal_company_id").alias("company_id"), pl.col("codigo_cvm").alias("_cvm"), pl.col("cnpj_digits").alias("_cnpj")).unique("company_id")
    tickers = (pl.read_csv(CANDIDATES, infer_schema_length=0).group_by("company_id")
               .agg(pl.col("ticker").unique().sort().str.join(", ").alias("ticker")))
    added = (new.select("name", "company_id", "codigo_cvm", pl.col("cnpj_digits").alias("cnpj")).join(ids, on="company_id", how="left")
             .with_columns(pl.coalesce("codigo_cvm", "_cvm").cast(pl.String).alias("codigo_cvm"), pl.coalesce("cnpj", "_cnpj").cast(pl.String).alias("cnpj"))
             .drop("_cvm", "_cnpj").join(tickers, on="company_id", how="left").join(ref, on="company_id", how="left")
             .with_columns(pl.col("ticker").fill_null("")))
    panel = pl.read_parquet(O / "painel_fundamentos.parquet", columns=["company_id"]).group_by("company_id").len("observations")
    base = old.drop("observations")
    table = (pl.concat([base, added.select(base.columns).cast(base.schema)], how="vertical")
             .join(panel, on="company_id", how="left").with_columns(pl.col("observations").fill_null(0).cast(old.schema["observations"]))
             .select(old.columns).sort("name"))
    nulls = table.select(pl.all().null_count()).sum_horizontal().item()
    if table["company_id"].is_duplicated().any() or table.height != sel.height or nulls:
        raise ValueError("tabela de empresas inconsistente: " + str(table.select(pl.all().null_count()).to_dicts()))
    table.write_parquet(O / "empresas_v12.parquet")
    print(table.height, "companhias;", table["observations"].sum(), "observações;", added.height, "novas;",
          int((added["ticker"] == "").sum()), "sem candidato")


if __name__ == "__main__":
    main()
