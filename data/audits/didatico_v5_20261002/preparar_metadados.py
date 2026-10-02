"""Base didática v5: metadados de linhagem (PIT, v10d) das regressoras usadas com datas de formação comuns.

Executar da raiz: python data/audits/didatico_v5_20261002/preparar_metadados.py
Uma leitura em fluxo da linhagem PIT da v10d, filtrada pelas variáveis das configurações v5
(principal e cenários). Nada é recalculado. Saída: metadados_v10d.parquet e resumo.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PIT = ROOT / "data/audits/v10d_20261001/pit_completo/reintegrado/analytical_long.parquet"
COLUMNS = ["company_id", "reference_date", "variable", "value", "result_available_from", "result_known_at_observation_cutoff",
           "accepted_series_source_scopes", "unit", "consolidated", "source_consolidated", "component_documents", "calculation_route", "reasons"]


def dependencies(feature):
    return [feature["source"]] + ([feature["denominator"]] if "denominator" in feature else []) + feature.get("dependencies", [])


def main():
    needed = set()
    for config in sorted(ROOT.glob("examples/prepare_didactic_panel_v5*.json")):
        cfg = json.loads(config.read_text("utf8"))
        features = cfg["features"] + [f for _, patch in cfg.get("sensitivity_scenarios", []) for f in patch.get("features", [])]
        needed |= {v for f in features for v in dependencies(f)}
    needed = sorted(needed)
    meta = pl.scan_parquet(PIT).filter(pl.col("variable").is_in(needed)).select(COLUMNS).collect(engine="streaming")
    missing = sorted(set(needed) - set(meta["variable"].unique()))
    if missing:
        raise ValueError("Variáveis sem linhagem PIT: " + ", ".join(missing))
    if meta.select("company_id", "reference_date", "variable").is_duplicated().any():
        raise ValueError("Chave duplicada na linhagem")
    meta.write_parquet(O / "metadados_v10d.parquet", compression="zstd")
    summary = {"variaveis": needed, "linhas": meta.height,
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"variaveis": len(needed), "linhas": meta.height}))


if __name__ == "__main__":
    main()
