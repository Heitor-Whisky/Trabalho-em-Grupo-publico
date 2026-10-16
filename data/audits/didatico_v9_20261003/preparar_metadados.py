"""Base didática v9: metadados de linhagem (PIT, v10g) das regressoras usadas com datas de formação comuns.

Executar da raiz: python data/audits/didatico_v9_20261003/preparar_metadados.py
Mesmo procedimento da v8 (data/audits/didatico_v8_20261002/preparar_metadados.py), sobre a linhagem PIT da v10g
(as 277 mais as 58 recuperadas): uma leitura em fluxo, filtrada pelas variáveis das configurações v8 (principal e
cenários; a v9 usa as mesmas regressoras). Nada é recalculado.
Confere que, nas chaves da v10f, a linhagem filtrada é idêntica à da v8 em todas as colunas, inclusive os documentos
componentes (as 277 usam os mesmos insumos e o mesmo corte).
Saída: metadados_v10g.parquet e resumo_metadados.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "data/audits/desempenho_20261003"))
from pastas import pasta  # noqa: E402

PIT = pasta("v10g") / "pit/reintegrado/analytical_long.parquet"
PREVIOUS = ROOT / "data/audits/didatico_v8_20261002/metadados_v10f.parquet"
COLUMNS = ["company_id", "reference_date", "variable", "value", "result_available_from", "result_known_at_observation_cutoff",
           "accepted_series_source_scopes", "unit", "consolidated", "source_consolidated", "component_documents", "calculation_route", "reasons"]
KEY = ["company_id", "reference_date", "variable"]


def dependencies(feature):
    return [feature["source"]] + ([feature["denominator"]] if "denominator" in feature else []) + feature.get("dependencies", [])


def main():
    needed = set()
    for config in sorted(ROOT.glob("examples/prepare_didactic_panel_v8*.json")):
        cfg = json.loads(config.read_text("utf8"))
        features = cfg["features"] + [f for _, patch in cfg.get("sensitivity_scenarios", []) for f in patch.get("features", [])]
        needed |= {v for f in features for v in dependencies(f)}
    needed = sorted(needed)
    meta = pl.scan_parquet(PIT).filter(pl.col("variable").is_in(needed)).select(COLUMNS).collect(engine="streaming")
    missing = sorted(set(needed) - set(meta["variable"].unique()))
    if missing:
        raise ValueError("Variáveis sem linhagem PIT: " + ", ".join(missing))
    if meta.select(KEY).is_duplicated().any():
        raise ValueError("Chave duplicada na linhagem")
    previous = pl.read_parquet(PREVIOUS).sort(KEY)
    old = meta.join(previous.select(KEY), on=KEY, how="semi").sort(KEY).select(previous.columns).cast(previous.schema)
    if old.height != previous.height:
        raise ValueError("Chaves da v10f ausentes da linhagem v10g")
    same = old.equals(previous)
    if not same:
        raise ValueError("Linhagem das chaves da v10f difere da v8")
    new = meta.join(previous.select(KEY), on=KEY, how="anti")
    meta.write_parquet(O / "metadados_v10g.parquet", compression="zstd")
    summary = {"variaveis": needed, "linhas": meta.height, "linhas_v10f_identicas": same, "linhas_novas": new.height,
               "companhias_novas": new["company_id"].n_unique(),
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo_metadados.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["linhas", "linhas_v10f_identicas", "linhas_novas", "companhias_novas"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
