"""Risco sacado mostrado no balanço, medido na base da v17. Não muda nada: só mede.

    python versionado/audits/risco_sacado_20261223/medir.py <pasta dos zips dfp_cia_aberta_AAAA.zip e itr_cia_aberta_AAAA.zip (dados abertos da CVM)>

Usa os nomes de ``politica.json``, os mesmos da leitura do motor (``supplier_finance``, marketdata/analytics/balance_evidence.py). Lê a última versão de cada documento no
balanço consolidado, ou no individual quando não há consolidado, e grava ``linhas.csv``: as linhas da base com alguma dessas contas. Conta também as linhas em que
a conta existe mas só aparece zerada: nelas a leitura do motor é ausente, com causa própria."""
import json
import sys
import zipfile
from pathlib import Path

import polars as pl

from marketdata.analytics.balance_evidence import is_supplier_finance

HERE = Path(__file__).resolve().parent
BASE = Path("versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet")
POLICY = json.loads((HERE / "politica.json").read_text("utf8"))
KEY = ["cvm", "DT_REFER", "tipo"]


def liabilities(folder):
    parts = []
    for path in sorted(Path(folder).glob("*_cia_aberta_20*.zip")):
        kind, year = path.name[:3], path.stem[-4:]
        with zipfile.ZipFile(path) as z:
            for scope in ("con", "ind"):
                name = f"{kind}_cia_aberta_BPP_{scope}_{year}.csv"
                if name not in z.namelist():
                    continue
                t = pl.read_csv(z.read(name).decode("latin1").encode(), separator=";", quote_char=None, infer_schema=False)
                code = pl.col("CD_CONTA")
                parts.append(t.filter(((code == "2") | code.str.starts_with("2.01.") | code.str.starts_with("2.02.")) & (pl.col("ORDEM_EXERC") == "ÚLTIMO")).select(
                    pl.col("CD_CVM").str.zfill(6).alias("cvm"), "DT_REFER", pl.lit(kind).alias("tipo"), pl.lit(scope).alias("escopo"), pl.col("VERSAO").cast(pl.Int64), "CD_CONTA", "DS_CONTA",
                    (pl.col("VL_CONTA").cast(pl.Float64) * pl.when(pl.col("ESCALA_MOEDA") == "MIL").then(1000).otherwise(1)).alias("valor")))
    t = pl.concat(parts)
    t = t.filter(pl.col("VERSAO") == pl.col("VERSAO").max().over(*KEY, "escopo"))
    return t.filter((pl.col("escopo") == "con") | ~(pl.col("escopo") == "con").any().over(KEY))


def named(t):
    """As linhas cujo nome a leitura do motor aceita na conta em que estão."""
    pairs = [r for r in t.select("CD_CONTA", "DS_CONTA").unique().iter_rows() if is_supplier_finance(*r, POLICY)]
    return t.join(pl.DataFrame(pairs, schema=["CD_CONTA", "DS_CONTA"], orient="row"), on=["CD_CONTA", "DS_CONTA"], how="semi")


def table(t):
    debt = pl.col("CD_CONTA").str.starts_with("2.01.04") | pl.col("CD_CONTA").str.starts_with("2.02.01")
    lines = named(t).filter((pl.col("valor") > 0) & ~debt)
    upper = lines.select(*KEY, pl.col("CD_CONTA").alias("mae"))
    below = lines.join(upper, on=KEY).filter(pl.col("CD_CONTA").str.starts_with(pl.col("mae") + ".")).select(*KEY, "CD_CONTA")
    lines = lines.join(below, on=[*KEY, "CD_CONTA"], how="anti")
    term = lambda code: pl.col("valor").filter(pl.col("CD_CONTA").str.starts_with(code)).sum()
    found = lines.group_by(*KEY, "escopo").agg(term("2.01").alias("curto"), term("2.02").alias("longo"), pl.concat_str("CD_CONTA", pl.lit(" "), "DS_CONTA").sort().str.join(" | ").alias("contas"))
    found = found.join(t.filter(pl.col("CD_CONTA") == "2").select(*KEY, pl.col("valor").alias("passivo_total")), on=KEY)
    base = pl.read_parquet(BASE).select("company_id", "ticker", pl.col("formation_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("DT_REFER"),
                                        "debt_assets_pct").with_columns(pl.col("company_id").str.slice(7).alias("cvm"))
    j = base.join(found, on=["cvm", "DT_REFER"]).with_columns((100 * (pl.col("curto") + pl.col("longo")) / pl.col("passivo_total")).round(4).alias("pct_ativo"))
    return j.select("company_id", "ticker", "formation_date", pl.col("DT_REFER").alias("reference_date"), "tipo", "escopo", pl.col("debt_assets_pct").round(4), "pct_ativo", "curto", "longo", "contas").sort("company_id", "formation_date")


def zeroed(t, filled):
    """As linhas da base em que alguma dessas contas existe e nenhuma tem valor."""
    shown = named(t).select(pl.concat_str(pl.lit("BR_CVM_"), "cvm").alias("company_id"), pl.col("DT_REFER").alias("reference_date")).unique()
    base = pl.read_parquet(BASE).select("company_id", "formation_date", pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    return base.join(shown, on=["company_id", "reference_date"], how="semi").join(filled, on=["company_id", "reference_date"], how="anti")


if __name__ == "__main__":
    liabilities_table = liabilities(sys.argv[1])
    j = table(liabilities_table)
    zero = zeroed(liabilities_table, j)
    j.write_csv(HERE / "linhas.csv")
    print({"linhas": j.height, "companhias": j["company_id"].n_unique(), "5% do ativo ou mais": j.filter(pl.col("pct_ativo") >= 5).height,
           "conta só zerada": (zero.height, zero["company_id"].n_unique()),
           "chaves repetidas": j.height - j.select("company_id", "formation_date").unique().height})
    with pl.Config(tbl_rows=90, fmt_str_lengths=70, tbl_width_chars=170):
        print(j.group_by("company_id").agg(pl.col("ticker").last(), pl.len().alias("linhas"), pl.col("pct_ativo").median(), pl.col("pct_ativo").max().alias("max"), pl.col("contas").str.replace_all(r"[\d.]+ ", "").unique().sort().first()).sort("max", descending=True))
