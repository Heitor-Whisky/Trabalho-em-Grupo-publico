"""Base v15: metadados de linhagem (PIT, painel contábil v15) das regressoras (inputs.lineage).

Executar da raiz, depois da cópia da rodada v15 (data/audits/v15_20261024/copiar_para_o_projeto.py) e do release-panel v15:
    python data/audits/didatico_v15_20261025/preparar_metadados_v15.py
O procedimento da v14.1 (data/audits/didatico_v14_1_20261019/preparar_metadados_v14_1.py), com a trilha PIT v15 e trava contra
metadados_v14_1.parquet. Diferença de regra da trava: na v15 o PIT foi refeito com as versões originais do RAD e a DFP 2026, e a trilha
tem chaves novas e ausentes (2.882.550 linhas contra 2.881.650 na v14.1). Chaves ausentes, novas e alteradas são aceitas só nas
companhias com mudança documentada no release-panel v15 (allowed_changes, do comparador v15 × v14.1 sem célula sem causa); fora delas,
a trava falha. (Os nomes chaves_v13* do resumo são os do script de origem: aqui designam a versão anterior, a v14.1.)
Saídas: metadados_v15.parquet e resumo_metadados_v15.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.estimation_preparation import lineage_dependencies

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PIT = ROOT / "data/audits/v15_20261024/pit/reintegrado/analytical_long.parquet"
PREVIOUS = ROOT / "data/audits/didatico_v14_1_20261019/metadados_v14_1.parquet"
RELEASE = ROOT / "data/audits/v15_20261024/painel/release_panel_v15.json"
KEY = ["company_id", "reference_date", "variable"]
MARKET = {"beta_capm", "market_value", "mom_12_1", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml"}


def main():
    previous = pl.read_parquet(PREVIOUS).sort(KEY)
    needed = set()
    # the v15 configuration adds no feature (it extends the v14.1 one); generated after this step, it is not read
    configs = (sorted(ROOT.glob("examples/prepare_didactic_panel_v9*.json")) + sorted(ROOT.glob("examples/prepare_didactic_panel_v11*.json"))
               + sorted(ROOT.glob("examples/prepare_didactic_panel_v12*.json")) + sorted(ROOT.glob("examples/prepare_didactic_panel_v1[34]*.json")))
    for config in configs:
        cfg = json.loads(config.read_text("utf8"))
        features = cfg.get("features", []) + [f for _, patch in cfg.get("sensitivity_scenarios", []) for f in patch.get("features", [])]
        needed |= {v for f in features for v in lineage_dependencies(f, cfg)}
    needed = sorted(needed | set(previous["variable"].unique().to_list()))
    meta = pl.scan_parquet(PIT).filter(pl.col("variable").is_in(needed)).select(previous.columns).collect(engine="streaming")
    # the market columns of the v12.x configurations come from the formation, not from the accounting lineage
    missing = sorted(set(needed) - set(meta["variable"].unique()) - MARKET)
    if missing:
        raise ValueError("Variáveis sem linhagem PIT: " + ", ".join(missing))
    if meta.select(KEY).is_duplicated().any():
        raise ValueError("Chave duplicada na linhagem")
    meta = meta.cast(previous.schema)
    lost = previous.join(meta.select(KEY), on=KEY, how="anti")
    new = meta.join(previous.select(KEY), on=KEY, how="anti")
    joined = previous.join(meta, on=KEY, suffix="__v15")
    compared = [c for c in previous.columns if c not in KEY]
    diff = joined.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "__v15")) for c in compared]))
    changed = {c: int(joined.filter(pl.col(c).ne_missing(pl.col(c + "__v15"))).height) for c in compared}
    allowed = json.loads(RELEASE.read_text("utf8"))["allowed_changes"]
    touched = pl.concat([diff.select("company_id", "variable").with_columns(pl.lit("alterada").alias("tipo")),
                         lost.select("company_id", "variable").with_columns(pl.lit("ausente").alias("tipo")),
                         new.select("company_id", "variable").with_columns(pl.lit("nova").alias("tipo"))])
    by_company = touched.group_by("company_id").agg(
        (pl.col("tipo") == "alterada").sum().alias("linhas"), (pl.col("tipo") == "ausente").sum().alias("ausentes"),
        (pl.col("tipo") == "nova").sum().alias("novas"), pl.col("variable").unique().sort().alias("variaveis")).sort("company_id")
    unexpected = by_company.filter(~pl.col("company_id").is_in(list(allowed)))
    meta.sort(KEY).write_parquet(O / "metadados_v15.parquet", compression="zstd")
    summary = {"variaveis": needed, "configuracoes": [str(p.relative_to(ROOT)) for p in configs], "linhas": meta.height,
               "chaves_v13": previous.height, "chaves_v13_ausentes": lost.height, "chaves_novas": new.height, "chaves_v13_alteradas": diff.height,
               "colunas_alteradas": {k: v for k, v in changed.items() if v},
               "alteradas_por_companhia": [dict(r, motivo=allowed.get(r["company_id"], "INESPERADA")) for r in by_company.to_dicts()],
               "companhias_inesperadas": unexpected["company_id"].to_list(),
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo_metadados_v15.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["linhas", "chaves_v13_ausentes", "chaves_novas", "chaves_v13_alteradas", "companhias_inesperadas",
                                              "colunas_alteradas"]}, ensure_ascii=False, default=str)[:3000])
    if unexpected.height:
        raise SystemExit("trava dos metadados: chave ausente, nova ou alterada fora das companhias documentadas no release-panel v15")


if __name__ == "__main__":
    main()
