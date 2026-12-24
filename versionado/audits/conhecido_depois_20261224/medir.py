"""Células da v17 que leem um documento entregue depois do demonstrativo: quantas, por qual documento e com que efeito na base.

Só leitura. Entradas: a entrega v17, a base didática v17, conhecimento_celulas_v17.parquet e os índices dos ITR/DFP dos dados abertos
da CVM (itr_cia_aberta_AAAA.zip e dfp_cia_aberta_AAAA.zip, baixados para PASTA).

Uso: python versionado/audits/conhecido_depois_20261224/medir.py PASTA
Saídas nesta pasta: demonstrativos.csv (uma linha por demonstrativo e data tardia), sem_data_no_motor.csv, celulas_da_base.csv, resumo.json.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
KEY = ["company_id", "reference_date"]


def index(folder):
    """One row per document kept in the CVM open data."""
    frames = []
    for path in sorted(folder.glob("*_*.zip")):
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if re.fullmatch(r"(itr|dfp)_cia_aberta_\d{4}\.csv", n))
            frames.append(pl.read_csv(z.read(name), separator=";", encoding="latin1", infer_schema=False)
                          .select(pl.lit(name[:3].upper()).alias("tipo"), ("BR_CVM_" + pl.col("CD_CVM").str.zfill(6)).alias("company_id"), pl.col("DT_REFER").alias("documento_de"),
                                  pl.col("VERSAO").cast(pl.Int64).alias("versao"), pl.col("ID_DOC").alias("id"), pl.col("DT_RECEB").alias("entrega")))
    if not frames:
        raise SystemExit(f"nenhum zip da CVM em {folder}")
    return pl.concat(frames)


def main(folder):
    late = pl.read_parquet(ROOT / "versionado/exports/v17_20261030/disponibilidade_temporal.parquet")
    known = pl.read_parquet(ROOT / "versionado/audits/instrumento_20261031/conhecimento_celulas_v17.parquet")
    statements = pl.read_parquet(ROOT / "versionado/exports/v17_20261030/painel_fundamentos.parquet", columns=KEY + ["name", "knowledge_date"])
    base = pl.read_parquet(ROOT / "versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet").with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))

    unmarked = known.join(late, on=KEY + ["variable"], how="anti")
    unmarked.sort(KEY + ["variable"]).write_csv(HERE / "sem_data_no_motor.csv")

    # the document delivered on the cell's date, among those of the same company up to the statement's own reference
    dates = late.group_by(KEY + ["knowledge_date", "result_available_from"]).agg(pl.len().alias("celulas"))
    documents = (dates.join(index(folder), on="company_id").filter((pl.col("entrega") == pl.col("result_available_from")) & (pl.col("documento_de") <= pl.col("reference_date")))
                 .group_by(KEY + ["result_available_from"]).agg(pl.col("versao").min().alias("menor_versao"),
                                                              pl.format("{} {} v{} ({})", "tipo", "documento_de", "versao", "id").sort().str.join("; ").alias("documentos")))
    table = (dates.join(documents, on=KEY + ["result_available_from"], how="left").join(statements.select(KEY + ["name"]), on=KEY, how="left")
             .with_columns(pl.when(pl.col("menor_versao") == 1).then(pl.lit("primeira entrega tardia")).when(pl.col("menor_versao") > 1).then(pl.lit("reapresentacao"))
                           .otherwise(pl.lit("versao fora dos dados abertos")).alias("motivo"),
                           (pl.col("result_available_from").str.to_date() - pl.col("knowledge_date").str.to_date()).dt.total_days().alias("dias")).sort(KEY + ["result_available_from"]))
    table.write_csv(HERE / "demonstrativos.csv")

    in_base = known.join(base.select(KEY + [pl.col("signal_date").cast(pl.String).str.slice(0, 10).alias("formacao")]), on=KEY).with_columns(
        (pl.col("known_from") <= pl.col("formacao")).alias("publica_na_formacao"))
    in_base.sort(KEY + ["formacao", "variable"]).write_csv(HERE / "celulas_da_base.csv")

    accounting = [c.removesuffix("_known_at_signal") for c in base.columns if c.endswith("_known_at_signal") and f"{c.removesuffix('_known_at_signal')}_available_from" in base.columns]
    accounting = [c for c in accounting if c not in ("mom_pct", "beta_capm", "ln_me", "bm", "ln_bm", "bm_pl_total")]  # dated by the market, not by a statement
    dated = base.join(statements.select(KEY + [pl.col("knowledge_date").alias("_entrega")]), on=KEY, how="left")
    regressors = {}
    for name in accounting:
        rows = dated.filter(pl.col(name).is_not_null() & (pl.col(f"{name}_available_from").cast(pl.String).str.slice(0, 10) > pl.col("_entrega").str.slice(0, 10)))
        if rows.height:
            regressors[name] = [{"company_id": r["company_id"], "reference_date": r["reference_date"], "usada": bool(r[f"{name}_known_at_signal"])} for r in rows.sort(KEY).to_dicts()]
    reasons = {r["motivo"]: {"celulas": r["celulas"], "companhias": r["companhias"]} for r in
               table.group_by("motivo").agg(pl.col("celulas").sum(), pl.col("company_id").n_unique().alias("companhias")).sort("motivo").to_dicts()}
    summary = {"celulas_marcadas": late.height, "companhias": late["company_id"].n_unique(), "motivos": reasons, "celulas_sem_data_no_motor": unmarked.height,
               "celulas_em_linhas_da_base": in_base.height, "ja_publicas_na_formacao": in_base["publica_na_formacao"].sum(),
               "ainda_nao_publicas_na_formacao": in_base.height - in_base["publica_na_formacao"].sum(), "regressores_com_data_tardia": regressors}
    (HERE / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
