"""Investigação contábil das pendências individualizadas da v12.3 (preparação da v13): o motivo exato no painel longo PIT de cada componente.

Executar da raiz: python data/audits/contabilidade_v13_20261018/investigar.py
Lê, só para leitura e por companhia (leitura preguiçosa do painel longo de 1,8 GB):
- data/audits/ausencias_v12_3_20261018/PENDENCIAS_CASO_A_CASO.csv: os registros das variáveis contábeis (FCO, lucro/ROA, crescimento, giro e
  ativo médio/disponibilidade), prioridades P1 e P2;
- data/exports/mestrado_didatico_v12_3_20261018/observacoes_auditadas.parquet: a demonstração usada em cada formação (reference_date,
  observation_document, knowledge_date);
- data/audits/v12_20261016/pit/reintegrado/analytical_long.parquet: as linhas das variáveis e dos componentes dessa demonstração.
Saída: componentes.csv (uma linha por caso e variável: status, motivos, rota, documentos, disponibilidade) e resumo.json (motivos por variável).
"""
import json
from pathlib import Path

import pandas as pd
import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CAT = ROOT / "data/audits/ausencias_v12_3_20261018/PENDENCIAS_CASO_A_CASO.csv"
OBS = ROOT / "data/exports/mestrado_didatico_v12_3_20261018/observacoes_auditadas.parquet"
LONG = ROOT / "data/audits/v12_20261016/pit/reintegrado/analytical_long.parquet"
STEPS = {"cfo_assets_pct": ["cfo_ttm", "cfo_assets_ttm", "assets_average"],
         "lucro_ROA_obrigatorio": ["net_income_total_ttm", "roa_ttm", "assets_average"],
         "revenue_growth_pct": ["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc"],
         "asset_turnover": ["revenue_ttm", "asset_turnover_ttm", "assets_average"],
         "ativos_e_disponibilidade_ROA": ["assets", "assets_prior_year_at_current_cutoff", "assets_average", "net_income_total_ttm", "roa_ttm"]}
COLS = ["company_id", "reference_date", "observation_document", "knowledge_date", "variable", "value", "status", "reasons", "calculation_route",
        "component_documents", "result_available_from", "result_known_at_observation_cutoff", "consolidated", "accepted_series_source_scopes", "deferred_cutoff"]


def main():
    cat = pd.read_csv(CAT, sep=";", encoding="utf-8-sig")
    cat = cat[cat.variavel_ou_etapa.isin(list(STEPS)) & cat.prioridade.isin(["P1", "P2"])].copy()
    obs = pl.read_parquet(OBS, columns=["company_id", "formation_date", "reference_date", "observation_document", "knowledge_date"]).with_columns(
        pl.col("formation_date").cast(pl.Date).cast(pl.String))
    keys = pl.from_pandas(cat[["company_id", "formacao", "variavel_ou_etapa", "motivo_original", "prioridade", "empresa"]]).rename({"formacao": "formation_date"})
    keys = keys.join(obs, on=["company_id", "formation_date"], how="left")
    long = pl.scan_parquet(LONG)
    rows = []
    for (cid,), g in keys.partition_by("company_id", as_dict=True).items():
        docs = g["observation_document"].drop_nulls().unique().to_list()
        variables = sorted({v for s in g["variavel_ou_etapa"].unique().to_list() for v in STEPS[s]})
        part = long.filter((pl.col("company_id") == cid) & pl.col("observation_document").is_in(docs) & pl.col("variable").is_in(variables)).select(COLS).collect()
        part = part.with_columns(pl.col("reasons").list.join("|"), pl.col("component_documents").list.join("|"), pl.col("accepted_series_source_scopes").list.join("|"))
        for r in g.iter_rows(named=True):
            for v in STEPS[r["variavel_ou_etapa"]]:
                hit = part.filter((pl.col("observation_document") == r["observation_document"]) & (pl.col("variable") == v))
                base = {k: r[k] for k in ["company_id", "empresa", "formation_date", "variavel_ou_etapa", "motivo_original", "prioridade", "reference_date",
                                          "observation_document", "knowledge_date"]}
                if hit.height == 0:
                    rows.append({**base, "variable": v, "status": "sem_linha_no_painel_longo"})
                for h in hit.iter_rows(named=True):
                    rows.append({**base, **{k: h[k] for k in COLS if k not in ("company_id", "reference_date", "observation_document", "knowledge_date")}})
    out = pl.DataFrame(rows, infer_schema_length=None)
    out.write_csv(O / "componentes.csv")
    summary = {}
    for step in STEPS:
        sub = out.filter((pl.col("variavel_ou_etapa") == step) & (pl.col("status") != "ok"))
        summary[step] = {"casos": int(keys.filter(pl.col("variavel_ou_etapa") == step).height),
                         "motivos": dict(sub.group_by("variable", "reasons").len().sort("len", descending=True).head(25).with_columns(
                             pl.concat_str(["variable", "reasons"], separator=" :: ").alias("k")).select("k", "len").iter_rows())}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main()
