"""v10d: censo de rótulos de Capex (DFC 6.02.*) e de arrendamentos (BPP 2.*) nas 277 companhias.

Executar da raiz: python data/audits/v10d_20261001/censo_rotulos.py
Somente leitura dos insumos; grava censo_capex.csv e censo_arrendamentos.csv nesta pasta.
A revisão manual dos rótulos (o que entra em cada lista) fica no dicionário v10d.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.analytics.account_labels import ACCENT_MODE, normalized_label, normalized_label_expression

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
RELEASED = [ROOT / "data/research/round5/accounting_released", ROOT / "data/research/round12/accounting_released"]
SELECTION = ROOT / "data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet"
DICTIONARY = ROOT / "data/audits/flexibilidade_fundamentos_B_20260926/current_dictionary.json"


def rows(predicate):
    companies = pl.read_parquet(SELECTION)["company_id"].to_list()
    frames = [pl.scan_parquet(str(p / "*.parquet")).filter(pl.col("company_id").is_in(companies) & predicate)
              .select("company_id", "document_id", "document_type", "reference_date", "statement_type", "consolidated",
                      "account_code", "account_name", "analytic_value") for p in RELEASED]
    return pl.concat([f.collect(engine="streaming") for f in frames]).with_columns(
        normalized_label_expression(pl.col("account_name"), ACCENT_MODE).alias("label"))


def census(frame, current):
    out = frame.group_by("label").agg(
        pl.col("account_name").mode().first().alias("exemplo"), pl.col("company_id").n_unique().alias("empresas"),
        pl.col("document_id").n_unique().alias("documentos"), pl.len().alias("linhas"),
        pl.col("consolidated").all().alias("so_consolidado"), pl.col("account_code").unique().sort().str.join(";").alias("codigos"),
        (pl.col("analytic_value") > 0).mean().alias("fracao_positiva"))
    return out.with_columns(pl.col("label").replace_strict(current, default="").alias("lista_atual")).sort("empresas", "documentos", descending=True)


def main():
    d = json.loads(DICTIONARY.read_text(encoding="utf8"))
    current = {}
    for concept in ["capex_ppe", "capex_intangible", "capex_combined", "lease_inside_short", "lease_outside"]:
        for name in d["components"][concept]["names"]:
            current[normalized_label(name, ACCENT_MODE)] = concept
    capex = rows(pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"]) & pl.col("account_code").str.starts_with("6.02."))
    census(capex, current).write_csv(OUT / "censo_capex.csv")
    lease = rows((pl.col("statement_type") == "BPP") & pl.col("account_code").str.starts_with("2.")
                 & normalized_label_expression(pl.col("account_name"), ACCENT_MODE).str.contains("arrendament|leasing|direito de uso"))
    census(lease, current).write_csv(OUT / "censo_arrendamentos.csv")
    print("capex:", capex.height, "linhas,", capex["label"].n_unique(), "rótulos; arrendamentos:", lease.height, "linhas,", lease["label"].n_unique(), "rótulos")


if __name__ == "__main__":
    main()
