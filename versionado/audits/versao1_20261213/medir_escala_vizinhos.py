"""Medição da escala da base inteira contra o trimestre vizinho (recomendação da revisão independente do PR 89, 14/12/2026), só leitura.

A revisão achou o ITR 2T11 guardado da 006815 mil vezes menor que o 1T11 e o 3T11: o documento diz unidade e os números estão em milhares.
Esta medição procura o mesmo padrão em todas as versões liberadas: o ativo total (conta 1, período atual) de cada versão contra o da última versão
do trimestre anterior e do seguinte da mesma companhia e do mesmo escopo. Marca a versão cuja razão fica perto de 1.000 ou de 1/1.000 (entre 500 e 2.000)
contra os dois vizinhos, ou contra o único que existe.

Uso, com MARKETDATA_ROOT na pasta do projeto, pelo `python -m marketdata conferir`:
    python versionado/audits/versao1_20261213/medir_escala_vizinhos.py <pasta de saída> [<rotulo da rodada preparada com --versao1>]

Lê os accounting_released (update.released_paths) e, com o rótulo, também as versões novas da rodada (versao1_liberado). Grava escala_vizinhos_base.csv
(as versões marcadas, com os vizinhos e as escalas) e escala_vizinhos_base.json (contagens).
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.live import update
from marketdata.utils.paths import project_root

LOW, HIGH = 500.0, 2000.0


def _assets(path: Path) -> pl.LazyFrame:
    lazy = pl.scan_parquet(path)
    names = lazy.collect_schema().names()
    filing = pl.col("filing_date").cast(pl.String).str.slice(0, 10) if "filing_date" in names else pl.lit(None, dtype=pl.String)
    return (lazy.filter((pl.col("statement_type") == "BPA") & (pl.col("account_code") == "1") & (pl.col("exercise_order") == "ÚLTIMO")
                        & (pl.col("end_date").cast(pl.String).str.slice(0, 10) == pl.col("reference_date").cast(pl.String).str.slice(0, 10)))
            .select(pl.col("company_id"), pl.col("document_id").cast(pl.String), pl.col("document_type"), pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                    pl.col("filing_version").cast(pl.Int64), filing.alias("filing_date"), pl.col("consolidated").cast(pl.String).str.to_lowercase().alias("consolidado"),
                    pl.col("scale").cast(pl.String), pl.col("analytic_value").cast(pl.Float64).alias("ativo")))


def _near_thousand(ratio):
    return (ratio.is_between(LOW, HIGH)) | (ratio.is_between(1 / HIGH, 1 / LOW))


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    root = project_root()
    paths = update.released_paths(root)
    if len(sys.argv) > 2:
        paths += sorted((update.Run(sys.argv[2], root).work / "versao1_liberado" / "accounting_released").glob("*.parquet"))
    rows = (pl.concat([_assets(p).collect() for p in paths], how="vertical_relaxed")
            .filter(pl.col("ativo").is_not_null() & (pl.col("ativo") != 0)).unique(["document_id", "consolidado"], keep="first"))
    # the neighbors: the last version of each quarter of the same company and scope
    last = rows.sort("filing_version").group_by("company_id", "consolidado", "reference_date").agg(pl.col("ativo").last().alias("ativo_vizinho"),
                                                                                                   pl.col("scale").last().alias("escala_vizinho"),
                                                                                                   pl.col("document_id").last().alias("documento_vizinho"))
    quarters = last.sort("reference_date").with_columns(
        pl.col("reference_date").shift(1).over("company_id", "consolidado").alias("anterior"),
        pl.col("reference_date").shift(-1).over("company_id", "consolidado").alias("seguinte")).select("company_id", "consolidado", "reference_date", "anterior", "seguinte")
    frame = rows.join(quarters, on=["company_id", "consolidado", "reference_date"], how="left")
    for side in ("anterior", "seguinte"):
        frame = frame.join(last.rename({"reference_date": side, "ativo_vizinho": f"ativo_{side}", "escala_vizinho": f"escala_{side}",
                                        "documento_vizinho": f"documento_{side}"}), on=["company_id", "consolidado", side], how="left")
        frame = frame.with_columns((pl.col("ativo") / pl.col(f"ativo_{side}")).alias(f"razao_{side}"))
    a, s = pl.col("razao_anterior"), pl.col("razao_seguinte")
    flag = (pl.when(a.is_not_null() & s.is_not_null()).then(_near_thousand(a) & _near_thousand(s))
            .when(a.is_not_null()).then(_near_thousand(a)).when(s.is_not_null()).then(_near_thousand(s)).otherwise(False))
    marked = frame.filter(flag).sort("company_id", "reference_date", "filing_version")
    marked.write_csv(out / "escala_vizinhos_base.csv")
    summary = {"versoes": rows.height, "companhias": rows["company_id"].n_unique(), "marcadas": marked.height,
               "companhias_marcadas": marked["company_id"].n_unique(), "por_escala": marked.group_by("scale").len().sort("scale").to_dicts(),
               "nota": "marcada: razão do ativo total entre 500 e 2.000 (ou o inverso) contra os dois trimestres vizinhos, ou contra o único que existe"}
    (out / "escala_vizinhos_base.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
