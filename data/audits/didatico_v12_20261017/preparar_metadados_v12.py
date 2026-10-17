"""Base v12: metadados de linhagem (PIT, painel contábil v12) das regressoras (inputs.lineage).

Executar da raiz, depois da rodada contábil v12 (cópia em data/audits/v12_20261016): python data/audits/didatico_v12_20261017/preparar_metadados_v12.py
Mesmo procedimento da v11.2 (data/audits/didatico_v11_2_20261005/preparar_metadados_v11_2.py), sobre a linhagem PIT da v12: leitura em
fluxo filtrada pelas variáveis das configurações v9, v11, v11.x e v12 (as colunas de mercado da v12 não têm linhagem). Nada é recalculado.
Trava contra a v11.2 (data/audits/didatico_v11_2_20261005/metadados_v11_2.parquet):
- nenhuma chave da v11.2 pode faltar, salvo a da Camil de 28/02/2024, que passa a 29/02/2024 (data de referência corrigida no E07);
- chaves alteradas só nas companhias com mudança documentada no painel v12 (allowed_changes do release, causas provadas na trilha);
- chaves novas só das companhias novas da v12 (e a nova data da Camil).
Saídas: metadados_v12.parquet e resumo_metadados_v12.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.estimation_preparation import lineage_dependencies

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PIT = ROOT / "data/audits/v12_20261016/pit/reintegrado/analytical_long.parquet"
PREVIOUS = ROOT / "data/audits/didatico_v11_2_20261005/metadados_v11_2.parquet"
RELEASE = ROOT / "data/audits/v12_20261016/painel/release_panel_v12.json"
UNIVERSE = ROOT / "data/research/round17/universo_v12.parquet"
COLUMNS = ["company_id", "reference_date", "variable", "value", "result_available_from", "result_known_at_observation_cutoff",
           "accepted_series_source_scopes", "unit", "consolidated", "source_consolidated", "component_documents", "calculation_route", "reasons"]
KEY = ["company_id", "reference_date", "variable"]
CAMIL = ("BR_CVM_024228", "2024-02-28", "2024-02-29")


def main():
    needed = set()
    configs = (sorted(ROOT.glob("examples/prepare_didactic_panel_v9*.json")) + sorted(ROOT.glob("examples/prepare_didactic_panel_v11*.json"))
               + sorted(ROOT.glob("examples/prepare_didactic_panel_v12*.json")))
    for config in configs:
        cfg = json.loads(config.read_text("utf8"))
        features = cfg.get("features", []) + [f for _, patch in cfg.get("sensitivity_scenarios", []) for f in patch.get("features", [])]
        needed |= {v for f in features for v in lineage_dependencies(f, cfg)}
    needed = sorted(needed)
    meta = pl.scan_parquet(PIT).filter(pl.col("variable").is_in(needed)).select(COLUMNS).collect(engine="streaming")
    missing = sorted(set(needed) - set(meta["variable"].unique()))
    if missing:
        raise ValueError("Variáveis sem linhagem PIT: " + ", ".join(missing))
    if meta.select(KEY).is_duplicated().any():
        raise ValueError("Chave duplicada na linhagem")
    previous = pl.read_parquet(PREVIOUS).with_columns(
        pl.when((pl.col("company_id") == CAMIL[0]) & (pl.col("reference_date") == CAMIL[1])).then(pl.lit(CAMIL[2])).otherwise(pl.col("reference_date"))
        .alias("reference_date")).sort(KEY)
    old = meta.join(previous.select(KEY), on=KEY, how="semi").sort(KEY).select(previous.columns).cast(previous.schema)
    lost = previous.join(old.select(KEY), on=KEY, how="anti")
    joined = previous.join(old, on=KEY, suffix="__v12")
    compared = [c for c in previous.columns if c not in KEY]
    diff = joined.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "__v12")) for c in compared]))
    changed = {c: int(joined.filter(pl.col(c).ne_missing(pl.col(c + "__v12"))).height) for c in compared}
    allowed = json.loads(RELEASE.read_text("utf8"))["allowed_changes"]
    by_company = diff.group_by("company_id").agg(pl.len().alias("linhas"), pl.col("variable").unique().sort().alias("variaveis")).sort("company_id")
    unexpected = by_company.filter(~pl.col("company_id").is_in(list(allowed)))
    new = meta.join(previous.select(KEY), on=KEY, how="anti")
    new_ids = set(pl.read_parquet(UNIVERSE).filter(pl.col("new_v12"))["company_id"].to_list())
    new_old = new.filter(~pl.col("company_id").is_in(sorted(new_ids)))
    meta.write_parquet(O / "metadados_v12.parquet", compression="zstd")
    summary = {"variaveis": needed, "configuracoes": [str(p.relative_to(ROOT)) for p in configs], "linhas": meta.height,
               "chaves_v11_2": previous.height, "chaves_v11_2_ausentes": lost.height, "chaves_v11_2_alteradas": diff.height,
               "colunas_alteradas": {k: v for k, v in changed.items() if v},
               "alteradas_por_companhia": [dict(r, motivo=allowed.get(r["company_id"], "INESPERADA")) for r in by_company.to_dicts()],
               "companhias_inesperadas": unexpected["company_id"].to_list(), "linhas_novas": new.height,
               "companhias_novas": new.filter(pl.col("company_id").is_in(sorted(new_ids)))["company_id"].n_unique(),
               "linhas_novas_de_companhias_antigas": new_old.group_by("company_id", "reference_date").len().to_dicts(),
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo_metadados_v12.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["linhas", "chaves_v11_2_ausentes", "chaves_v11_2_alteradas", "companhias_inesperadas", "linhas_novas",
                                              "companhias_novas", "linhas_novas_de_companhias_antigas", "colunas_alteradas"]}, ensure_ascii=False, default=str)[:3000])
    if lost.height or unexpected.height or new_old.height:
        raise SystemExit("trava dos metadados: chave da v11.2 ausente, alteração fora das companhias documentadas ou chave nova de companhia antiga")


if __name__ == "__main__":
    main()
