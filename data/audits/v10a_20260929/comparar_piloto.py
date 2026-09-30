"""Compara o piloto v10a: desligado x v9 (regressão) e adiado x desligado (ganho).

Executar da raiz do projeto: python data/audits/v10a_20260929/comparar_piloto.py [nome_do_run]
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.services.gap_diagnostics import CORE_VARIABLES, gate

R = Path(__file__).resolve().parent
V9 = Path("data/exports/ttm_integrado_20260926/run/partitions")
KEY = ["company_id", "reference_date", "variable"]
FIELDS = ["value_decimal", "reasons", "formula", "calculation_route", "status", "result_available_from", "evidence_class"]


def load(directory, companies):
    frames = []
    for company in companies:
        scan = pl.scan_parquet(directory / f"{company}.parquet")
        cols = [c for c in KEY + FIELDS + ["deferred_cutoff", "hypotheses_json"] if c in scan.collect_schema()]
        frames.append(scan.select(cols).collect())
    return pl.concat(frames, how="diagonal_relaxed").with_columns(pl.col("reasons").list.sort())


def differences(a, b, label_a, label_b):
    joined = a.join(b, on=KEY, how="full", coalesce=True, suffix="_b")
    out = {"linhas_" + label_a: a.height, "linhas_" + label_b: b.height,
           "chaves_so_em_" + label_a: joined.filter(pl.col("value_decimal_b").is_null() & pl.col("status_b").is_null()).height,
           "chaves_so_em_" + label_b: joined.filter(pl.col("value_decimal").is_null() & pl.col("status").is_null()).height}
    for field in FIELDS:
        if field in a.columns and field + "_b" in joined.columns:
            out["diferencas_" + field] = joined.filter(~pl.col(field).eq_missing(pl.col(field + "_b"))).height
    return out, joined


def main(name="piloto_adiado"):
    companies = sorted(pl.read_parquet(R / "piloto_empresas.parquet")["company_id"])
    off = load(R / "piloto_desligado/reintegrado/partitions", companies)
    on = load(R / name / "reintegrado/partitions", companies)
    v9 = load(V9, companies)
    report = {"empresas": companies}
    report["regressao_desligado_vs_v9"], joined = differences(off, v9, "desligado", "v9")
    diff = joined.filter(~pl.col("value_decimal").eq_missing(pl.col("value_decimal_b")))
    report["regressao_exemplos"] = diff.select(KEY + ["value_decimal", "value_decimal_b"]).head(10).to_dicts()
    report[name + "_vs_desligado"], joined = differences(on, off, name, "desligado")
    lost = joined.filter(pl.col("value_decimal_b").is_not_null() & ~pl.col("value_decimal").eq_missing(pl.col("value_decimal_b")))
    gained = joined.filter(pl.col("value_decimal").is_not_null() & pl.col("value_decimal_b").is_null())
    report["valores_alterados_ou_perdidos"] = lost.height
    report["valores_recuperados"] = gained.height
    report["recuperados_por_variavel_nucleo"] = {r["variable"]: r["len"] for r in gained.filter(pl.col("variable").is_in(CORE_VARIABLES)).group_by("variable").len().sort("variable").to_dicts()}
    report["recuperados_marcados_adiados"] = gained.filter(pl.col("deferred_cutoff").is_not_null() | pl.col("hypotheses_json").str.contains("operand_surviving_version_filed_after_cutoff")).height
    before = pl.read_parquet("data/audits/lacunas_v9_20260929/celulas.parquet").filter(pl.col("company_id").is_in(companies))
    for run in ["piloto_desligado", name]:
        after = pl.read_parquet(R / run / "lacunas/celulas.parquet")
        internal = lambda c: c.filter(pl.col("gap_state") == "internal")
        report[f"lacunas_internas_{run}"] = internal(after).height
        report[f"lacunas_internas_{run}_por_causa"] = {r["primary_cause"]: r["len"] for r in internal(after).group_by("primary_cause").len().sort("len", descending=True).to_dicts()}
        failures = gate(before, after)
        report[f"trava_{run}"] = {r["failure"]: r["len"] for r in failures.group_by("failure").len().to_dicts()}
        failures.write_parquet(R / run / "trava_vs_v9.parquet")
    report["lacunas_internas_v9_piloto"] = before.filter(pl.col("gap_state") == "internal").height
    (R / f"comparacao_{name}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
