"""Base didática v8: metadados de linhagem (PIT, v10f) das regressoras usadas com datas de formação comuns.

Executar da raiz: python data/audits/didatico_v8_20261002/preparar_metadados.py
Mesmo procedimento da v5, sobre a linhagem PIT da v10f (com o ITR 2026): uma leitura em fluxo,
filtrada pelas variáveis das configurações v8 (principal e cenários). Nada é recalculado.
Confere que, nas chaves da v10d, a linhagem filtrada é idêntica à usada pela v5/v7 em todas as colunas
(valor, disponibilidade, conhecido no corte, escopo, rota, motivos), exceto a lista de documentos componentes,
que pode ganhar documentos de 2026 que republicam os mesmos comparativos; essas células são listadas.
Saída: metadados_v10f.parquet e resumo.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PIT = ROOT / "data/audits/v10f_20261002/pit_completo2/reintegrado/analytical_long.parquet"
PREVIOUS = ROOT / "data/audits/didatico_v5_20261002/metadados_v10d.parquet"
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
    previous = pl.read_parquet(PREVIOUS).filter(pl.col("variable").is_in(needed)).sort(KEY)
    old = meta.join(previous.select(KEY), on=KEY, how="semi").sort(KEY).select(previous.columns).cast(previous.schema)
    if old.height != previous.height:
        raise ValueError("Chaves da v10d ausentes da linhagem v10f")
    strict = [c for c in previous.columns if c != "component_documents"]
    same = old.select(strict).equals(previous.select(strict))
    if not same:
        raise ValueError("Linhagem das chaves anteriores difere da v10d")
    documents = (old.with_columns(pl.col("component_documents").list.join("|").alias("_new"))
                 .with_columns(previous["component_documents"].list.join("|").alias("_old"))
                 .filter(pl.col("_new").ne_missing(pl.col("_old")))
                 .select(*KEY, pl.col("component_documents").alias("component_documents_v10f"))
                 .join(previous.select(*KEY, pl.col("component_documents").alias("component_documents_v10d")), on=KEY))
    meta.write_parquet(O / "metadados_v10f.parquet", compression="zstd")
    summary = {"variaveis": needed, "linhas": meta.height, "linhas_2026": meta.filter(pl.col("reference_date").cast(pl.String) >= "2026-01-01").height,
               "chaves_anteriores_identicas_v10d_exceto_documentos": same,
               "celulas_com_documentos_componentes_diferentes": documents.with_columns(pl.col("reference_date").cast(pl.String)).to_dicts(),
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"variaveis": len(needed), "linhas": meta.height, "linhas_2026": summary["linhas_2026"], "identicas": same,
                      "documentos_componentes_diferentes": documents.height}))


if __name__ == "__main__":
    main()
