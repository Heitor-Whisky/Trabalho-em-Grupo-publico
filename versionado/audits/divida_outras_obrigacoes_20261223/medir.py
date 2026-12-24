"""Empréstimo, financiamento ou título de dívida lançado em "Outras obrigações" do balanço, medido na base da v17. Não muda nada: só mede.

    python versionado/audits/divida_outras_obrigacoes_20261223/medir.py <pasta dos zips dfp_cia_aberta_AAAA.zip e itr_cia_aberta_AAAA.zip (dados abertos da CVM)>

Usa os nomes de ``politica.json``, os mesmos da leitura do motor (``debt_in_other_obligations``, marketdata/analytics/balance_evidence.py). Lê a última versão de cada documento no
balanço consolidado, ou no individual quando não há consolidado, e grava ``linhas.csv``: as linhas da base com alguma dessas contas acima de 0,1% do ativo."""
import csv
import json
import re
import sys
import zipfile
from pathlib import Path

import polars as pl

from marketdata.analytics.balance_evidence import OTHER_PARENTS, _plain

HERE = Path(__file__).resolve().parent
BASE = Path("versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet")
DENIED = [(r["company_id"][7:], r["data"], r["conta"]) for r in csv.DictReader((HERE / "excecoes.csv").read_text("utf8").splitlines())]
POLICY = json.loads((HERE / "politica.json").read_text("utf8"))
PARENTS = [p for parents in OTHER_PARENTS.values() for p in parents]
KEY = ["cvm", "DT_REFER", "tipo"]


def counts(name):
    name = _plain(name)
    return any(re.search(w, name) for w in POLICY["words"]) and not any(re.search(w, name) for w in POLICY["exclude_words"])


def balance(folder, both=False):
    """Contas do passivo da data do documento: as da dívida, as de "Outras obrigações" e o total. ``both``: o individual também onde há consolidado."""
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
                wanted = code.is_in(["2", "2.01.04", "2.02.01"]) | pl.any_horizontal(code.str.starts_with(p + ".") for p in PARENTS + ["2.01.04", "2.02.01"])
                parts.append(t.filter(wanted & (pl.col("ORDEM_EXERC") == "ÚLTIMO")).select(
                    pl.col("CD_CVM").str.zfill(6).alias("cvm"), "DT_REFER", pl.lit(kind).alias("tipo"), pl.lit(scope).alias("escopo"), pl.col("VERSAO").cast(pl.Int64), "CD_CONTA", "DS_CONTA",
                    (pl.col("VL_CONTA").cast(pl.Float64) * pl.when(pl.col("ESCALA_MOEDA") == "MIL").then(1000).otherwise(1)).alias("valor")))
    t = pl.concat(parts)
    t = t.filter(pl.col("VERSAO") == pl.col("VERSAO").max().over(*KEY, "escopo"))
    return t if both else t.filter((pl.col("escopo") == "con") | ~(pl.col("escopo") == "con").any().over(KEY))


def found(t):
    """Uma linha por documento com a soma das contas que contam (``fora``), os nomes, a dívida lida hoje e o passivo total."""
    name = pl.col("DS_CONTA").map_elements(counts, return_dtype=pl.Boolean)
    other = t.filter(pl.any_horizontal(pl.col("CD_CONTA").str.starts_with(p + ".") for p in PARENTS) & (pl.col("valor") > 0)).filter(name)
    other = other.join(pl.DataFrame(DENIED, schema=["cvm", "DT_REFER", "CD_CONTA"], orient="row"), on=["cvm", "DT_REFER", "CD_CONTA"], how="anti")
    upper = other.select(*KEY, pl.col("CD_CONTA").alias("mae"))
    below = other.join(upper, on=KEY).filter(pl.col("CD_CONTA").str.starts_with(pl.col("mae") + ".")).select(*KEY, "CD_CONTA")
    other = other.join(below, on=[*KEY, "CD_CONTA"], how="anti")
    twice = t.filter(pl.any_horizontal(pl.col("CD_CONTA").str.starts_with(p) for p in ("2.01.04.", "2.02.01."))).select(*KEY, "valor", pl.col("CD_CONTA").str.slice(0, 4).alias("prazo")).unique()
    other = other.with_columns(pl.col("CD_CONTA").str.slice(0, 4).alias("prazo")).join(twice, on=[*KEY, "valor", "prazo"], how="anti")
    debt = t.filter(pl.col("CD_CONTA").is_in(["2.01.04", "2.02.01"])).group_by(KEY).agg(pl.col("valor").sum().alias("divida"))
    total = t.filter(pl.col("CD_CONTA") == "2").select(*KEY, pl.col("valor").alias("passivo_total"))
    lines = other.group_by(*KEY, "escopo").agg(pl.col("valor").sum().alias("fora"), pl.concat_str("CD_CONTA", pl.lit(" "), "DS_CONTA").sort().str.join(" | ").alias("contas"))
    return lines.join(debt, on=KEY, how="left").join(total, on=KEY)


def contradicted(t):
    """Linhas do consolidado com nome de dívida que o individual do mesmo documento, na mesma conta e com o mesmo valor, chama de outra coisa: ler a nota antes de contar."""
    other = t.filter(pl.any_horizontal(pl.col("CD_CONTA").str.starts_with(p + ".") for p in PARENTS) & (pl.col("valor") > 0)).with_columns(
        pl.col("DS_CONTA").map_elements(counts, return_dtype=pl.Boolean).alias("conta"))
    own = other.filter((pl.col("escopo") == "ind") & ~pl.col("conta")).select(*KEY, "CD_CONTA", "valor", pl.col("DS_CONTA").alias("no_individual"))
    return other.filter((pl.col("escopo") == "con") & pl.col("conta")).join(own, on=[*KEY, "CD_CONTA", "valor"]).select(*KEY, "CD_CONTA", "DS_CONTA", "no_individual", "valor").sort(KEY)


def table(t, small=False):
    """As linhas da base com 0,1% do ativo ou mais; ``small``: as que ficam abaixo disso, que o motor também soma."""
    base = pl.read_parquet(BASE).select("company_id", "ticker", pl.col("formation_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("DT_REFER"),
                                        "debt_assets_pct").with_columns(pl.col("company_id").str.slice(7).alias("cvm"))
    j = base.join(found(t), on=["cvm", "DT_REFER"]).with_columns((100 * pl.col("fora") / pl.col("passivo_total")).alias("falta_pct")).filter((pl.col("falta_pct") > 0.1) != small)
    return j.select("company_id", "ticker", "formation_date", pl.col("DT_REFER").alias("reference_date"), "tipo", "escopo", pl.col("debt_assets_pct").round(4), pl.col("falta_pct").round(4), "fora", "divida", "contas").sort("company_id", "formation_date")


if __name__ == "__main__":
    lines = balance(sys.argv[1])
    j = table(lines)
    j.write_csv(HERE / "linhas.csv")
    print({"linhas": j.height, "companhias": j["company_id"].n_unique(), "com dívida zero": j.filter(pl.col("debt_assets_pct") < 0.001).height,
           "falta 5% do ativo ou mais": j.filter(pl.col("falta_pct") >= 5).height, "chaves repetidas": j.height - j.select("company_id", "formation_date").unique().height})
    doubt = contradicted(balance(sys.argv[1], both=True))
    print("nome desmentido pelo balanço individual e ainda sem exceção:", [r for r in doubt.rows() if (r[0], r[1], r[3]) not in DENIED])
    print("abaixo de 0,1% do ativo:", sorted({(r["company_id"], r["contas"]) for r in table(lines, small=True).iter_rows(named=True)}))
    with pl.Config(tbl_rows=60, fmt_str_lengths=90, tbl_width_chars=190):
        print(j.group_by("company_id").agg(pl.col("ticker").last(), pl.len().alias("linhas"), pl.col("falta_pct").median(), pl.col("contas").str.replace_all(r"[\d.]+ ", "").unique().sort().first()).sort("linhas", descending=True))
