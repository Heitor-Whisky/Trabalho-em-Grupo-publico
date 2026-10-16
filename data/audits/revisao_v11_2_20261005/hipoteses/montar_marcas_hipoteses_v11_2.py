"""Marcas por linha das hipóteses contábeis e da janela após o cancelamento do registro (inputs.row_flags da base didática v11.2).

Executar da raiz, depois da formação v11.2 e das rodadas contábeis v11.2:
    python data/audits/revisao_v11_2_20261005/hipoteses/montar_marcas_hipoteses_v11_2.py
Como o construtor da v11.1 (data/audits/revisao_v11_1_20261004/hipoteses/montar_marcas_hipoteses.py): as hipóteses explícitas da linhagem
do painel (hypotheses_json e calculation_route de data/audits/v11_2_20261005/pit/reintegrado/analytical_long.parquet, uma linha por
demonstração e variável). São limitações declaradas, não erros; as marcas só alimentam cenários (scenario_flags):
- individual_presumido: alguma variável das regressoras configuradas usa o individual porque o inventário não tem consolidado
  (hipótese absence_of_consolidated_assumed_absence_of_subsidiaries: ausência de controladas presumida). Cenário sem_individual_presumido;
- individual_documentado: o individual é equivalente por documento (documented_absence_of_subsidiaries_individual_equivalent; regra
  documented_consolidated_absence da v11). Só marca, sem cenário; uma linha pode ter as duas;
- ttm_trimestres_aceitos: o lucro TTM do ROA soma quatro trimestres aceitos de cortes ou versões diferentes
  (calculation_route sum_four_accepted_observation_quarters). Cenário sem_ttm_trimestres_aceitos;
- continuidade_sem_ponte (novo na v11.2): o lucro TTM do ROA depende da hipótese de continuidade da base contábil entre documentos sem ponte
  (continuity_of_accounting_basis_between_unbridged_documents; 6.963 linhas na v11.1 pela auditoria independente de 05/10/2026). Cenário
  só de sensibilidade, sem_continuidade_sem_ponte. A hipótese é a de toda série TTM construída de documentos sucessivos, não um erro: excluir
  as linhas que a usam reduz muito a amostra e muda a sua composição, mas não a anula (a auditoria reconstrói cerca de 1.410 linhas e 224
  companhias depois da maturação); o número que vale é o do cenário, que o programa calcula;
- janela_apos_cancelamento_registro (novo na v11.2): a janela de retorno começa depois do cancelamento do registro do emissor na CVM com
  o papel seguindo negociado. Hoje só a Smiles S.A. (formação de 30/06/2017: registro cancelado em 01/07/2017 pela incorporação na Smiles
  Fidelidade, 1 ON por 1 ON, e o SMLE3 negociado até 20/10/2017; tema E21). Cenário sem_janela_apos_cancelamento.
Saídas: marcas_hipoteses_v11_2.csv (company_id, formation_date e as marcas, só as linhas da formação v11.2 com alguma marca) e resumo.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.estimation_preparation import feature_dependencies
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
LINEAGE = ROOT / "data/audits/v11_2_20261005/pit/reintegrado/analytical_long.parquet"
FORMATION = ROOT / "data/audits/formacao_v11_2_20261005/resultado/painel_formacao.parquet"
CONFIG = ROOT / "examples/prepare_didactic_panel_v11_1.json"
PRESUMED = "absence_of_consolidated_assumed_absence_of_subsidiaries"
DOCUMENTED = "documented_absence_of_subsidiaries_individual_equivalent"
CONTINUITY = "continuity_of_accounting_basis_between_unbridged_documents"
ACCEPTED_ROUTE = "sum_four_accepted_observation_quarters"
PROFIT = "net_income_total_ttm"
TTM = ["net_income_total_ttm", "cfo_ttm", "revenue_ttm"]
MARKS = ["individual_presumido", "individual_documentado", "ttm_trimestres_aceitos", "continuidade_sem_ponte", "janela_apos_cancelamento_registro"]
# Windows whose entry is after the issuer's registry was cancelled (E21): (company_id, formation_date, registry cancellation)
AFTER_CANCELLATION = [("BR_CVM_023140", "2017-06-30", "2017-07-01")]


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
    mark = lambda frame, name: frame.select(statement).unique().with_columns(pl.lit(True).alias(name))
    flags = (lineage.select(statement).unique()
             .join(mark(hyp.filter(pl.col("_h").list.contains(PRESUMED)), "individual_presumido"), on=statement, how="left")
             .join(mark(hyp.filter(pl.col("_h").list.contains(DOCUMENTED)), "individual_documentado"), on=statement, how="left")
             .join(mark(lineage.filter((pl.col("variable") == PROFIT) & (pl.col("calculation_route") == ACCEPTED_ROUTE) & pl.col("value").is_not_null()),
                        "ttm_trimestres_aceitos"), on=statement, how="left")
             .join(mark(hyp.filter((pl.col("variable") == PROFIT) & pl.col("_h").list.contains(CONTINUITY)), "continuidade_sem_ponte"), on=statement, how="left")
             .with_columns([pl.col(c).fill_null(False) for c in MARKS[:4]]))
    panel = pl.read_parquet(FORMATION, columns=["company_id", "formation_date", "reference_date"]).with_columns(pl.col("reference_date").cast(pl.String))
    rows = panel.join(flags.with_columns(pl.col("reference_date").cast(pl.String)), on=statement, how="left").with_columns(
        [pl.col(c).fill_null(False) for c in MARKS[:4]])
    if rows.height != panel.height:
        raise ValueError("demonstração repetida na junção")
    after = pl.DataFrame(AFTER_CANCELLATION, schema=["company_id", "_day", "_cancelamento"], orient="row")
    rows = rows.with_columns(pl.col("formation_date").cast(pl.String).alias("_day")).join(after.select("company_id", "_day", pl.lit(True).alias("janela_apos_cancelamento_registro")),
                                                                                           on=["company_id", "_day"], how="left").with_columns(
        pl.col("janela_apos_cancelamento_registro").fill_null(False)).drop("_day")
    if int(rows["janela_apos_cancelamento_registro"].sum()) != len(AFTER_CANCELLATION):
        raise ValueError("janela após o cancelamento sem linha na formação v11.2")
    out = rows.filter(pl.any_horizontal(MARKS)).select("company_id", pl.col("formation_date").cast(pl.String), *MARKS).sort("company_id", "formation_date")
    target = O / "marcas_hipoteses_v11_2.csv"
    out.write_csv(target)
    routes = (pl.scan_parquet(LINEAGE).filter(pl.col("variable").is_in(TTM) & (pl.col("calculation_route") == ACCEPTED_ROUTE) & pl.col("value").is_not_null())
              .select("company_id", pl.col("reference_date").cast(pl.String), "variable").collect())
    summary = {"variaveis": variables, "linhas_da_formacao": panel.height, "linhas_com_marca": out.height,
               "marcas_na_formacao": {c: int(rows[c].sum()) for c in MARKS},
               "presumido_e_documentado_na_mesma_linha": int((rows["individual_presumido"] & rows["individual_documentado"]).sum()),
               "rotas_trimestres_aceitos_na_formacao": {v: int(panel.join(routes.filter(pl.col("variable") == v).select(statement), on=statement).height) for v in TTM},
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [LINEAGE, FORMATION, CONFIG]},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
