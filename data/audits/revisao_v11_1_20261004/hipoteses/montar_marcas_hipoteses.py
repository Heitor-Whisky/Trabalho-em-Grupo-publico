"""Marcas por linha das hipóteses contábeis documentadas (inputs.row_flags da base didática v11.1).

Executar da raiz, depois da formação v11.1:
    python data/audits/revisao_v11_1_20261004/hipoteses/montar_marcas_hipoteses.py
A auditoria independente de 04/10/2026 (contabilidade/hipoteses_categorias_resumo.csv) contou, na base v11, as hipóteses explícitas
da linhagem do painel v11 (hypotheses_json e calculation_route de data/audits/v11_20261004/pit/reintegrado/analytical_long.parquet,
uma linha por demonstração e variável). São limitações declaradas, não erros; as marcas só alimentam cenários (scenario_flags):
- individual_presumido: alguma variável das regressoras configuradas usa o individual porque o inventário não tem consolidado
  (hipótese absence_of_consolidated_assumed_absence_of_subsidiaries: ausência de controladas presumida). Cenário
  sem_individual_presumido;
- individual_documentado: o individual é equivalente por documento (documented_absence_of_subsidiaries_individual_equivalent; a
  regra documented_consolidated_absence da v11). Só marca, sem cenário; uma linha pode ter as duas (documento próprio documentado e
  componente, como o do ano anterior, presumido);
- ttm_trimestres_aceitos: o lucro TTM do ROA (net_income_total_ttm) soma quatro trimestres aceitos de cortes ou versões diferentes
  (calculation_route sum_four_accepted_observation_quarters). Cenário sem_ttm_trimestres_aceitos. A continuidade entre documentos
  sem ponte (continuity_of_accounting_basis_between_unbridged_documents) alcança quase todos os TTM e fica só no resumo. (Errata da v11.2: a afirmação
  de que um cenário sem ela não teria amostra estava errada; a v11.2 marca a hipótese, continuidade_sem_ponte, e o cenário sem ela
  tem 1.412 linhas e 224 companhias depois da maturação. Ver data/audits/revisao_v11_2_20261005/LEIA_ME.md.)
Saídas: marcas_hipoteses_v11_1.csv (company_id, formation_date e as três marcas, só as linhas da formação v11.1 com alguma marca) e
resumo.json (contagens por variável e hipótese nas linhas da formação).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.estimation_preparation import feature_dependencies
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
LINEAGE = ROOT / "data/audits/v11_20261004/pit/reintegrado/analytical_long.parquet"
FORMATION = ROOT / "data/audits/formacao_v11_1_20261004/resultado/painel_formacao.parquet"
CONFIG = ROOT / "examples/prepare_didactic_panel_v11.json"
PRESUMED = "absence_of_consolidated_assumed_absence_of_subsidiaries"
DOCUMENTED = "documented_absence_of_subsidiaries_individual_equivalent"
CONTINUITY = "continuity_of_accounting_basis_between_unbridged_documents"
ACCEPTED_ROUTE = "sum_four_accepted_observation_quarters"
PROFIT = "net_income_total_ttm"
TTM = ["net_income_total_ttm", "cfo_ttm", "revenue_ttm"]


def main():
    features = json.loads(CONFIG.read_text("utf8"))["features"]
    variables = sorted({v for f in features for v in feature_dependencies(f)})
    lineage = (pl.scan_parquet(LINEAGE).filter(pl.col("variable").is_in(variables))
               .select("company_id", "reference_date", "variable", "value", "calculation_route", "hypotheses_json").collect())
    if lineage.select("company_id", "reference_date", "variable").is_duplicated().any():
        raise ValueError("linhagem com mais de uma linha por demonstração e variável")
    hyp = (lineage.filter(pl.col("value").is_not_null() & pl.col("hypotheses_json").is_not_null())
           .with_columns(pl.col("hypotheses_json").str.json_decode(pl.List(pl.Struct({"hypothesis": pl.String}))).list.eval(
               pl.element().struct.field("hypothesis")).list.unique().alias("_h")))
    statement = ["company_id", "reference_date"]
    flags = (lineage.select(statement).unique()
             .join(hyp.filter(pl.col("_h").list.contains(PRESUMED)).select(statement).unique().with_columns(pl.lit(True).alias("individual_presumido")),
                   on=statement, how="left")
             .join(hyp.filter(pl.col("_h").list.contains(DOCUMENTED)).select(statement).unique().with_columns(pl.lit(True).alias("individual_documentado")),
                   on=statement, how="left")
             .join(lineage.filter((pl.col("variable") == PROFIT) & (pl.col("calculation_route") == ACCEPTED_ROUTE) & pl.col("value").is_not_null())
                   .select(statement).with_columns(pl.lit(True).alias("ttm_trimestres_aceitos")), on=statement, how="left")
             .with_columns([pl.col(c).fill_null(False) for c in ["individual_presumido", "individual_documentado", "ttm_trimestres_aceitos"]]))
    panel = pl.read_parquet(FORMATION, columns=["company_id", "formation_date", "reference_date"]).with_columns(pl.col("reference_date").cast(pl.String))
    rows = panel.join(flags.with_columns(pl.col("reference_date").cast(pl.String)), on=statement, how="left").with_columns(
        [pl.col(c).fill_null(False) for c in ["individual_presumido", "individual_documentado", "ttm_trimestres_aceitos"]])
    if rows.height != panel.height:
        raise ValueError("demonstração repetida na junção")
    out = rows.filter(pl.col("individual_presumido") | pl.col("individual_documentado") | pl.col("ttm_trimestres_aceitos")).select(
        "company_id", pl.col("formation_date").cast(pl.String), "individual_presumido", "individual_documentado", "ttm_trimestres_aceitos").sort(
        "company_id", "formation_date")
    target = O / "marcas_hipoteses_v11_1.csv"
    out.write_csv(target)
    routes = (pl.scan_parquet(LINEAGE).filter(pl.col("variable").is_in(TTM) & (pl.col("calculation_route") == ACCEPTED_ROUTE) & pl.col("value").is_not_null())
              .select("company_id", pl.col("reference_date").cast(pl.String), "variable").collect())
    used = panel.join(hyp.with_columns(pl.col("reference_date").cast(pl.String)), on=statement).explode("_h")
    summary = {"variaveis": variables, "linhas_da_formacao": panel.height, "linhas_com_marca": out.height,
               "marcas_na_formacao": {c: int(rows[c].sum()) for c in ["individual_presumido", "individual_documentado", "ttm_trimestres_aceitos"]},
               # A statement may use a documented equivalence in its own document and a presumed one in a component (e.g. the prior year).
               "presumido_e_documentado_na_mesma_linha": int((rows["individual_presumido"] & rows["individual_documentado"]).sum()),
               "hipoteses_por_variavel_na_formacao": [{"variable": r["variable"], "hypothesis": r["_h"], "rows": r["len"]}
                                                      for r in used.group_by("variable", "_h").len().sort("variable", "_h").iter_rows(named=True)],
               "rotas_trimestres_aceitos_na_formacao": {v: int(panel.join(routes.filter(pl.col("variable") == v).select(statement), on=statement).height)
                                                        for v in TTM},
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [LINEAGE, FORMATION, CONFIG]},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs", "hipoteses_por_variavel_na_formacao")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
