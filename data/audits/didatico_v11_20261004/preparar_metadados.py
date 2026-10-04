"""Base didática v11: metadados de linhagem (PIT, painel contábil v11) das regressoras (inputs.lineage).

Executar da raiz, depois da rodada contábil v11: python data/audits/didatico_v11_20261004/preparar_metadados.py
Mesmo procedimento da v9 (data/audits/didatico_v9_20261003/preparar_metadados.py), sobre a linhagem PIT da v11 (pasta "v11" de
data/audits/desempenho_20261003/locais.json): uma leitura em fluxo, filtrada pelas variáveis das configurações v9 e v11. Nada é
recalculado.
Trava contra a v10g (data/audits/didatico_v9_20261003/metadados_v10g.parquet): nas chaves da v10g, toda linha que muda tem de ser
de uma companhia com mudança contábil documentada na v11 (regras novas do catálogo v3, temas E05 e E07, de controles e de metadados de período; inventário e escopo
do E06). As companhias novas (32 da round15 e a Fictor) só têm chaves novas.
Saída: metadados_v11.parquet e resumo_metadados.json (linhas alteradas por companhia e por coluna).
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "data/audits/desempenho_20261003"))
from pastas import pasta  # noqa: E402

PIT = pasta("v11") / "pit/reintegrado/analytical_long.parquet"
PREVIOUS = ROOT / "data/audits/didatico_v9_20261003/metadados_v10g.parquet"
COLUMNS = ["company_id", "reference_date", "variable", "value", "result_available_from", "result_known_at_observation_cutoff",
           "accepted_series_source_scopes", "unit", "consolidated", "source_consolidated", "component_documents", "calculation_route", "reasons"]
KEY = ["company_id", "reference_date", "variable"]
CATALOG_V3 = ROOT / "data/audits/v11_20261004/documentary_control_rules_v3.json"
E06 = {"BR_CVM_024929": "TIM (escopo, E06 a)", "BR_CVM_018368": "Rio Paranapanema (escopo, E06 a)", "BR_CVM_021148": "Tenda (125703, E06 b)",
       "BR_CVM_020451": "RNI (economic_starts, E06 c)", "BR_CVM_014664": "Schulz (economic_starts, E06 c)"}


def dependencies(feature):
    return [feature["source"]] + ([feature["denominator"]] if "denominator" in feature else []) + feature.get("dependencies", [])


def metadata_rule_companies(root):
    """Companies with new documentary period rules in the metadata catalog v3 (E07; applied at each observation cutoff)."""
    old = {r["rule_id"] for r in json.loads((root / "data/audits/v10b_20260930/documentary_metadata_v2.json").read_text("utf8"))["rules"]}
    new = json.loads((root / "data/audits/v11_20261004/documentary_metadata_v3.json").read_text("utf8"))["rules"]
    return sorted({r["match"]["company_id"] for r in new if r["rule_id"] not in old})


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
    rules = sorted(json.loads(CATALOG_V3.read_text("utf8"))["v11_changed_companies"])
    allowed = {**{c: "regras novas do catálogo v3 (E05/E07)" for c in rules},
               **{c: "regras novas de metadados de período do catálogo v3 (E07)" for c in metadata_rule_companies(ROOT)}, **E06}
    by_company = diff.group_by("company_id").agg(pl.len().alias("linhas"), pl.col("variable").unique().sort().alias("variaveis")).sort("company_id")
    unexpected = by_company.filter(~pl.col("company_id").is_in(list(allowed)))
    new = meta.join(previous.select(KEY), on=KEY, how="anti")
    meta.write_parquet(O / "metadados_v11.parquet", compression="zstd")
    summary = {"variaveis": needed, "linhas": meta.height, "chaves_v10g": previous.height, "chaves_v10g_ausentes": lost.height,
               "chaves_v10g_alteradas": diff.height, "colunas_alteradas": {k: v for k, v in changed.items() if v},
               "alteradas_por_companhia": [dict(r, motivo=allowed.get(r["company_id"], "INESPERADA")) for r in by_company.to_dicts()],
               "companhias_inesperadas": unexpected["company_id"].to_list(), "linhas_novas": new.height, "companhias_novas": new["company_id"].n_unique(),
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo_metadados.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["linhas", "chaves_v10g_ausentes", "chaves_v10g_alteradas", "companhias_inesperadas", "linhas_novas",
                                              "companhias_novas", "colunas_alteradas"]}, ensure_ascii=False, default=str))
    if lost.height or unexpected.height:
        raise SystemExit("trava dos metadados: chave da v10g ausente ou companhia alterada sem causa documentada")


if __name__ == "__main__":
    main()
