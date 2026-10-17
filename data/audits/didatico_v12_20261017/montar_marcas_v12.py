"""Marcas por linha da base v12 (inputs.row_flags): hipóteses e correções contábeis, cenários de retorno e a marca da Fictor.

Executar da raiz, depois da formação v12, dos metadados v12 e de cenarios/montar_cenarios_v12.py:
    python data/audits/didatico_v12_20261017/montar_marcas_v12.py
Uma linha por observação da formação v12 com alguma marca (company_id, formation_date); as marcas só alimentam cenários (scenario_flags,
sensitivity_scenarios), a amostra principal não muda. Variáveis lidas: as dependências contábeis das regressoras da configuração v12.
1. As cinco marcas da v11.2 (data/audits/revisao_v11_2_20261005/hipoteses/montar_marcas_hipoteses_v11_2.py, mesmas regras), sobre a
   linhagem PIT da v12: individual_presumido, individual_documentado, ttm_trimestres_aceitos, continuidade_sem_ponte e
   janela_apos_cancelamento_registro (Smiles S.A., 30/06/2017).
2. Uma marca por hipótese ou correção da v12, pela presença na trilha de alguma variável das regressoras com valor (mesmas regras do
   comparador v12 × v11.2, comparar_piloto.cause): v12_escopo_operando, v12_mills, v12_controladores, v12_tolerancia, v12_rota_fiscal,
   v12_escala, v12_cemig, v12_camil e v12_datacao_e2. Critério de retirada dos cenários: presença da hipótese (recomendação D3 do plano,
   o mais conservador); para cada marca, o resumo conta as linhas marcadas cujas regressoras não mudaram de valor contra a v11.2.
3. ir_diferido_revertido (Fictor 30/06/2024 e seguintes; pendencias/fictor_20240630/marca_fictor_row_flags.csv).
4. ponta_sem_negocio_cotahist (regra completa do E14 na formação v12; cenarios/marcas_cenarios.csv) e direito_no_preco_minimo_ate_1pp
   (os 12 casos da ressalva b do E10 e do E17c).
Saídas: marcas_v12.csv e resumo_marcas_v12.json.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.services.estimation_preparation import lineage_dependencies
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("p", ROOT / "data/audits/v12_20261016/piloto/comparar_piloto.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
LINEAGE = ROOT / "data/audits/v12_20261016/pit/reintegrado/analytical_long.parquet"
FORMATION = ROOT / "data/audits/formacao_v12_20261017/resultado/painel_formacao.parquet"
CONFIG = ROOT / "examples/prepare_didactic_panel_v12.json"
META_V12 = O / "metadados_v12.parquet"
META_V11_2 = ROOT / "data/audits/didatico_v11_2_20261005/metadados_v11_2.parquet"
FICTOR = ROOT / "data/audits/formacao_v12_20261017/pendencias/fictor_20240630/marca_fictor_row_flags.csv"
SCENARIOS = O / "cenarios/marcas_cenarios.csv"
PRESUMED = "absence_of_consolidated_assumed_absence_of_subsidiaries"
DOCUMENTED = "documented_absence_of_subsidiaries_individual_equivalent"
CONTINUITY = "continuity_of_accounting_basis_between_unbridged_documents"
ACCEPTED_ROUTE = "sum_four_accepted_observation_quarters"
PROFIT = "net_income_total_ttm"
OLD = ["individual_presumido", "individual_documentado", "ttm_trimestres_aceitos", "continuidade_sem_ponte", "janela_apos_cancelamento_registro"]
CAUSES = {"escopo_operando": "v12_escopo_operando", "mills_consistencia": "v12_mills", "controladores": "v12_controladores",
          "tolerancia_relativa": "v12_tolerancia", "rota_fiscal_marco": "v12_rota_fiscal", "escala": "v12_escala", "cemig": "v12_cemig",
          "camil": "v12_camil", "datacao_e2": "v12_datacao_e2"}
OTHER = ["ir_diferido_revertido", "ponta_sem_negocio_cotahist", "direito_no_preco_minimo_ate_1pp"]
AFTER_CANCELLATION = [("BR_CVM_023140", "2017-06-30")]
STATEMENT = ["company_id", "reference_date"]
TRAIL = ["calculation_warnings", "hypotheses_json", "calculation_json", "component_documents", "canonical_components"]


def main():
    cfg = json.loads(CONFIG.read_text("utf8"))
    variables = sorted({v for f in cfg["features"] for v in lineage_dependencies(f, cfg)})
    formation = pl.read_parquet(FORMATION, columns=["company_id", "formation_date", "reference_date"]).with_columns(pl.col("reference_date").cast(pl.String))
    long = pl.scan_parquet(LINEAGE)
    parts = []
    for company in sorted(formation["company_id"].unique().to_list()):
        rows = long.filter((pl.col("company_id") == company) & pl.col("variable").is_in(variables) & pl.col("value").is_not_null()).select(
            STATEMENT + ["variable", "calculation_route"] + TRAIL).collect()
        if not rows.height:
            continue
        hyp = rows.with_columns(pl.col("hypotheses_json").fill_null("[]").str.json_decode(pl.List(pl.Struct({"hypothesis": pl.String}))).list.eval(
            pl.element().struct.field("hypothesis")).list.unique().alias("_h"))
        marks = {}
        for r in hyp.iter_rows(named=True):
            k = (r["company_id"], r["reference_date"])
            m = marks.setdefault(k, set())
            h = r["_h"] or []
            if PRESUMED in h:
                m.add("individual_presumido")
            if DOCUMENTED in h:
                m.add("individual_documentado")
            if r["variable"] == PROFIT and r["calculation_route"] == ACCEPTED_ROUTE:
                m.add("ttm_trimestres_aceitos")
            if r["variable"] == PROFIT and CONTINUITY in h:
                m.add("continuidade_sem_ponte")
            m.update(CAUSES[c] for c in P.cause(r) if c in CAUSES)
        parts.append(pl.DataFrame([{"company_id": c, "reference_date": d, **{n: n in s for n in OLD[:4] + list(CAUSES.values())}}
                                   for (c, d), s in marks.items()]))
    flags = pl.concat(parts)
    rows = formation.join(flags, on=STATEMENT, how="left").with_columns([pl.col(c).fill_null(False) for c in OLD[:4] + list(CAUSES.values())])
    if rows.height != formation.height:
        raise ValueError("demonstração repetida na junção")
    after = pl.DataFrame(AFTER_CANCELLATION, schema=["company_id", "_day"], orient="row").with_columns(pl.lit(True).alias("janela_apos_cancelamento_registro"))
    rows = rows.with_columns(pl.col("formation_date").cast(pl.String).alias("_day")).join(after, on=["company_id", "_day"], how="left").with_columns(
        pl.col("janela_apos_cancelamento_registro").fill_null(False)).drop("_day")
    key = ["company_id", "formation_date"]
    extra = pl.read_csv(FICTOR, infer_schema_length=0).join(pl.read_csv(SCENARIOS, infer_schema_length=0), on=key, how="full", coalesce=True)
    extra = extra.with_columns(pl.col("formation_date").str.to_date(), *[(pl.col(c).fill_null("false") == "true").alias(c) for c in OTHER])
    missing = extra.join(rows.select(key), on=key, how="anti")
    rows = rows.join(extra, on=key, how="left").with_columns([pl.col(c).fill_null(False) for c in OTHER])
    names = OLD + list(CAUSES.values()) + OTHER
    out = rows.filter(pl.any_horizontal(names)).select("company_id", pl.col("formation_date").cast(pl.String), *names).sort(key)
    target = O / "marcas_v12.csv"
    out.write_csv(target)
    # rows flagged by a v12 mark whose regressor values did not change against the v11.2 lineage (same statement and variable)
    m12 = pl.read_parquet(META_V12, columns=STATEMENT + ["variable", "value"]).filter(pl.col("variable").is_in(variables))
    m11 = pl.read_parquet(META_V11_2, columns=STATEMENT + ["variable", "value"]).filter(pl.col("variable").is_in(variables))
    changed = (m12.join(m11, on=STATEMENT + ["variable"], how="left", suffix="_v11_2")
               .with_columns((~pl.col("value").eq_missing(pl.col("value_v11_2"))).alias("_c")).group_by(STATEMENT).agg(pl.col("_c").any().alias("mudou")))
    marked = rows.join(changed, on=STATEMENT, how="left")
    unchanged = {n: int(marked.filter(pl.col(n) & ~pl.col("mudou").fill_null(True)).height) for n in CAUSES.values()}
    summary = {"variaveis": variables, "linhas_da_formacao": formation.height, "linhas_com_marca": out.height,
               "marcas_na_formacao": {c: int(rows[c].sum()) for c in names},
               "marcadas_sem_mudanca_de_valor_contra_v11_2": unchanged,
               "chaves_extras_fora_da_formacao": missing.select(key).with_columns(pl.col("formation_date").cast(pl.String)).to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [LINEAGE, FORMATION, CONFIG, META_V12, META_V11_2, FICTOR, SCENARIOS]},
               "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / "resumo_marcas_v12.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False, indent=1, default=str))
    if missing.height:
        raise SystemExit("marca extra sem linha na formação v12")


if __name__ == "__main__":
    main()
