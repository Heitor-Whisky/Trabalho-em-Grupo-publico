"""E9g, passo 2: os zeros de coluna comparativa nos insumos da rodada5 e a confirmação pelo documento do próprio período.

Regra do pesquisador (14/12/2026, cartão "NA sem confirmação própria"): o zero lido na coluna comparativa de um documento vale só se um documento
do próprio período confirmar; senão, NA com causa. Aqui:
- linha comparativa = linha de um documento cuja data de referência é posterior ao fim da janela da linha (end_date);
- zero = analytic_value igual a 0 (contas monetárias; fora o 3.99 por ação e as colunas da DMPL);
- documento do próprio período = documento da mesma companhia com data de referência igual ao end_date, qualquer versão, com a mesma conta,
  demonstração, escopo (consolidado ou individual) e janela (start_date, end_date);
- confirmado = o próprio período tem a conta e ela é zero em alguma versão; desmentido = só valores diferentes de zero; sem_proprio = o próprio
  período não tem a conta nessa janela e escopo.
Insumos: basic, current e legacy_candidate_accounts_v17 (PIT) e os _reapresentado (visão reapresentada). Saídas: e9g_zeros_<visao>.parquet
(uma linha por canonical_id) e a contagem. As chaves de balanço têm start_date nulo: os joins usam nulls_equal=True. Uso: python e9g_2_zeros.py <trilha> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
COLS = ["canonical_id", "company_id", "document_id", "document_type", "reference_date", "filing_version", "filing_date", "statement_type",
        "consolidated", "account_code", "account_name", "start_date", "end_date", "exercise_order", "equity_column", "analytic_value", "quality_status"]
K = ["company_id", "statement_type", "account_code", "consolidated", "start_date", "end_date"]
res = {}
for visao, suf in (("pit", ""), ("restated", "_reapresentado")):
    scans = [pl.scan_parquet(trilha / "insumos" / f"{n}_candidate_accounts_v17{suf}.parquet").select(COLS) for n in ("basic", "current", "legacy")]
    base = (pl.concat(scans).filter(c("equity_column").is_null() | (c("equity_column") == ""))
            .filter(~c("account_code").str.starts_with("3.99")).unique("canonical_id"))
    comp = base.filter((c("reference_date") > c("end_date")) & (c("analytic_value") == 0)).collect()
    proprio = (base.filter(c("reference_date") == c("end_date")).join(comp.lazy().select(K).unique(), on=K, how="semi", nulls_equal=True)
               .group_by(K).agg((c("analytic_value") == 0).any().alias("proprio_tem_zero"), (c("analytic_value") != 0).any().alias("proprio_tem_valor"),
                                c("analytic_value").filter(c("analytic_value") != 0).first().alias("valor_proprio"),
                                c("document_id").sort().str.join(",").alias("documentos_proprios")).collect())
    z = comp.join(proprio, on=K, how="left", nulls_equal=True).with_columns(
        pl.when(c("proprio_tem_zero")).then(pl.lit("confirmado")).when(c("proprio_tem_valor")).then(pl.lit("desmentido"))
        .otherwise(pl.lit("sem_proprio")).alias("confirmacao"))
    z.write_parquet(saida / f"e9g_zeros_{visao}.parquet")
    r = {"zeros_comparativos": z.height, "por_confirmacao": dict(z.group_by("confirmacao").len().iter_rows()),
         "companhias_nao_confirmados": z.filter(c("confirmacao") != "confirmado")["company_id"].n_unique(),
         "nao_confirmados_por_demonstracao": dict(sorted(z.filter(c("confirmacao") != "confirmado").group_by("statement_type").len().iter_rows())),
         "nao_confirmados_consolidado": dict(z.filter(c("confirmacao") != "confirmado").group_by(c("consolidated").cast(pl.String)).len().iter_rows())}
    res[visao] = r
    print(visao, json.dumps(r, ensure_ascii=False))
(saida / "e9g_zeros.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
