"""New companies, proposed and never added by themselves.

A proposal is a filer of the vintage that no earlier decision covers: not in the universe and not in the reference sheet of evaluated companies (which keeps the reason each one was left out),
with an active share registration (Categoria A) and outside the financial sectors of the CVM registry. The rule only proposes: the researcher confirms, and a confirmed company enters the selection,
which every company shares, so the next run is a full one.

Financial sectors are those of the registry, the same rule for every company, and none of the 429 companies of the universe is in one of them.
"""
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.live import download, vintage

UNIVERSE = Path("data/research/round19/universo_v16.parquet")
REFERENCE = Path("data/research/round19/companies_reference_v16.parquet")
REGISTRY_FALLBACK = Path("data/raw/cvm/cad/cad_cia_aberta.csv")
REGISTRY_IN_VINTAGE = Path("cad/cad_cia_aberta.csv")
FINANCIAL_SECTORS = ("Arrendamento Mercantil", "Bancos", "Bolsas de Valores/Mercadorias e Futuros", "Intermediação Financeira", "Securitização de Recebíveis", "Seguradoras e Corretoras",
                     "Emp. Adm. Part. - Bancos", "Emp. Adm. Part. - Crédito Imobiliário", "Emp. Adm. Part. - Intermediação Financeira", "Emp. Adm. Part. - Seguradoras e Corretoras")


def registry(path: Path) -> pl.DataFrame:
    """The CVM registry, one row per CVM code: the latest situation."""
    frame = pl.read_csv(path, separator=";", encoding="latin1", infer_schema_length=0)
    return frame.with_columns(pl.col("CD_CVM").str.zfill(6).alias("cd_cvm")).sort("DT_INI_SIT", nulls_last=False).unique("cd_cvm", keep="last")


def evaluated(root: Path) -> set:
    """CVM codes some earlier decision already covers: the universe and the reference sheet."""
    universe = pl.read_parquet(root / UNIVERSE, columns=["company_id"])["company_id"].str.slice(7).to_list()
    reference = pl.read_parquet(root / REFERENCE, columns=["resolved_cvm_code"])["resolved_cvm_code"].drop_nulls().str.zfill(6).to_list()
    return set(universe) | set(reference)


def propose(index: pl.DataFrame, cadastre: pl.DataFrame, known: set) -> pl.DataFrame:
    """Filers of ``index`` outside ``known``, with an active share registration and outside the financial sectors, those traded on the exchange first."""
    filers = (index.with_columns(pl.col("cd_cvm").str.zfill(6)).filter(~pl.col("cd_cvm").is_in(sorted(known)))
              .group_by("cd_cvm").agg(pl.len().alias("documentos"), pl.col("reference_date").min().alias("primeira_referencia"), pl.col("reference_date").max().alias("ultima_referencia")))
    joined = filers.join(cadastre.select("cd_cvm", pl.col("DENOM_SOCIAL").alias("nome"), pl.col("SETOR_ATIV").alias("setor"), pl.col("CATEG_REG").alias("categoria"),
                                         pl.col("SIT").alias("situacao"), pl.col("TP_MERC").alias("mercado"), pl.col("CNPJ_CIA").alias("cnpj")), on="cd_cvm", how="left")
    chosen = joined.filter((pl.col("categoria") == "Categoria A") & (pl.col("situacao") == "ATIVO") & ~pl.col("setor").is_in(FINANCIAL_SECTORS))
    return chosen.sort(pl.col("mercado") != "BOLSA", "setor", "nome", nulls_last=True)


def proposals(root: Path, folder: Path) -> tuple:
    """The proposals of a vintage folder, and the registry file they used: the vintage's own, or the stored one when the vintage has none."""
    index = pl.concat([download.archive_index(path, kind, year) for kind, year, path in vintage.archives(folder)])
    path: Optional[Path] = folder / REGISTRY_IN_VINTAGE if (folder / REGISTRY_IN_VINTAGE).exists() else root / REGISTRY_FALLBACK
    return propose(index, registry(path), evaluated(root)), path
