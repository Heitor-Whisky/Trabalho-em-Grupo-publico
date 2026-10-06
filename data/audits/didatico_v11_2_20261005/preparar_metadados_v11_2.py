"""Base didática v11.2: metadados de linhagem (PIT, painel contábil v11.2) das regressoras (inputs.lineage).

Executar da raiz, depois da rodada contábil v11.2: python data/audits/didatico_v11_2_20261005/preparar_metadados_v11_2.py
Mesmo procedimento da v11 (data/audits/didatico_v11_20261004/preparar_metadados.py), sobre a linhagem PIT da v11.2 (pasta "v11_2" de
data/audits/desempenho_20261003/locais.json): uma leitura em fluxo, filtrada pelas variáveis das configurações v9, v11 e v11.x. Nada é
recalculado.
Trava contra a v11 (data/audits/didatico_v11_20261004/metadados_v11.parquet): nenhuma chave da v11 pode faltar nem mudar, em companhia
alguma; a Smiles S.A. (BR_CVM_023140) só tem chaves novas.
Saída: metadados_v11_2.parquet e resumo_metadados_v11_2.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "data/audits/desempenho_20261003"))
from pastas import pasta  # noqa: E402

PIT = pasta("v11_2") / "pit/reintegrado/analytical_long.parquet"
PREVIOUS = ROOT / "data/audits/didatico_v11_20261004/metadados_v11.parquet"
COLUMNS = ["company_id", "reference_date", "variable", "value", "result_available_from", "result_known_at_observation_cutoff",
           "accepted_series_source_scopes", "unit", "consolidated", "source_consolidated", "component_documents", "calculation_route", "reasons"]
KEY = ["company_id", "reference_date", "variable"]
def dependencies(feature):
    return [feature["source"]] + ([feature["denominator"]] if "denominator" in feature else []) + feature.get("dependencies", [])


def main():
    needed = set()
    for config in sorted(ROOT.glob("examples/prepare_didactic_panel_v9*.json")) + sorted(ROOT.glob("examples/prepare_didactic_panel_v11*.json")):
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
    lost = previous.join(old.select(KEY), on=KEY, how="anti")
    joined = previous.join(old, on=KEY, suffix="__v11")
    compared = [c for c in previous.columns if c not in KEY]
    diff = joined.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "__v11")) for c in compared]))
    changed = {c: int(joined.filter(pl.col(c).ne_missing(pl.col(c + "__v11"))).height) for c in compared}
    allowed = {}  # nothing of the v11 may change
    by_company = diff.group_by("company_id").agg(pl.len().alias("linhas"), pl.col("variable").unique().sort().alias("variaveis")).sort("company_id")
    unexpected = by_company.filter(~pl.col("company_id").is_in(list(allowed)))
    new = meta.join(previous.select(KEY), on=KEY, how="anti")
    meta.write_parquet(O / "metadados_v11_2.parquet", compression="zstd")
    summary = {"variaveis": needed, "linhas": meta.height, "chaves_v10g": previous.height, "chaves_v10g_ausentes": lost.height,
               "chaves_v10g_alteradas": diff.height, "colunas_alteradas": {k: v for k, v in changed.items() if v},
               "alteradas_por_companhia": [dict(r, motivo=allowed.get(r["company_id"], "INESPERADA")) for r in by_company.to_dicts()],
               "companhias_inesperadas": unexpected["company_id"].to_list(), "linhas_novas": new.height, "companhias_novas": new["company_id"].n_unique(),
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo_metadados_v11_2.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["linhas", "chaves_v10g_ausentes", "chaves_v10g_alteradas", "companhias_inesperadas", "linhas_novas",
                                              "companhias_novas", "colunas_alteradas"]}, ensure_ascii=False, default=str))
    if lost.height or diff.height or set(new["company_id"].unique().to_list()) != {"BR_CVM_023140"}:
        raise SystemExit("trava dos metadados: chave da v11 ausente ou alterada, ou chave nova fora da Smiles")


if __name__ == "__main__":
    main()
