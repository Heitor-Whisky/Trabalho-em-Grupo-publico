"""Base v14: metadados de linhagem (PIT, painel contábil v14) das regressoras (inputs.lineage).

Executar da raiz, depois da cópia da rodada v14 e do release-panel v14: python data/audits/didatico_v14_20261019/preparar_metadados_v14.py
Mesmo procedimento da v12 (data/audits/didatico_v12_20261017/preparar_metadados_v12.py): leitura em fluxo da linhagem PIT filtrada pelas
variáveis das configurações v9, v11, v11.x, v12, v13 e v14. Nada é recalculado. Trava contra a v13 (didatico_v13_20261018/metadados_v13.parquet):
- nenhuma chave da v13 pode faltar e não há chave nova (a v14 não muda o universo nem as observações);
- chaves alteradas só nas companhias com mudança documentada no painel v14 (allowed_changes do release, causas lidas na trilha).
Saídas: metadados_v14.parquet e resumo_metadados_v14.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.estimation_preparation import lineage_dependencies

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
PIT = ROOT / "data/audits/v14_20261019/pit/reintegrado/analytical_long.parquet"
PREVIOUS = ROOT / "data/audits/didatico_v13_20261018/metadados_v13.parquet"
RELEASE = ROOT / "data/audits/v14_20261019/painel/release_panel_v14.json"
KEY = ["company_id", "reference_date", "variable"]
MARKET = {"beta_capm", "market_value", "mom_12_1", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml"}


def main():
    previous = pl.read_parquet(PREVIOUS).sort(KEY)
    needed = set()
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
    joined = previous.join(meta, on=KEY, suffix="__v14")
    compared = [c for c in previous.columns if c not in KEY]
    diff = joined.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "__v14")) for c in compared]))
    changed = {c: int(joined.filter(pl.col(c).ne_missing(pl.col(c + "__v14"))).height) for c in compared}
    allowed = json.loads(RELEASE.read_text("utf8"))["allowed_changes"]
    by_company = diff.group_by("company_id").agg(pl.len().alias("linhas"), pl.col("variable").unique().sort().alias("variaveis")).sort("company_id")
    unexpected = by_company.filter(~pl.col("company_id").is_in(list(allowed)))
    meta.sort(KEY).write_parquet(O / "metadados_v14.parquet", compression="zstd")
    summary = {"variaveis": needed, "configuracoes": [str(p.relative_to(ROOT)) for p in configs], "linhas": meta.height,
               "chaves_v13": previous.height, "chaves_v13_ausentes": lost.height, "chaves_novas": new.height, "chaves_v13_alteradas": diff.height,
               "colunas_alteradas": {k: v for k, v in changed.items() if v},
               "alteradas_por_companhia": [dict(r, motivo=allowed.get(r["company_id"], "INESPERADA")) for r in by_company.to_dicts()],
               "companhias_inesperadas": unexpected["company_id"].to_list(),
               "com_valor": meta.group_by("variable").agg(pl.col("value").is_not_null().sum().alias("n")).sort("variable").to_dicts()}
    (O / "resumo_metadados_v14.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["linhas", "chaves_v13_ausentes", "chaves_novas", "chaves_v13_alteradas", "companhias_inesperadas",
                                              "colunas_alteradas"]}, ensure_ascii=False, default=str)[:3000])
    if lost.height or new.height or unexpected.height:
        raise SystemExit("trava dos metadados: chave da v13 ausente, chave nova ou alteração fora das companhias documentadas")


if __name__ == "__main__":
    main()
