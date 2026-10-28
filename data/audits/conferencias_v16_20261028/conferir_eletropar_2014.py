"""Conferência (a), Fase 1 da v16: "Referência ambígua da Eletropar 2014-06 (a conferir)".

Pergunta
    O que é ambíguo na Eletropar (Eletrobrás Participações, BR_CVM_015784) em 2014, se a ambiguidade é do motor ou da
    fonte, e se ela tira ou muda alguma linha da base v15.5.

Método (só leitura)
    1. Catálogo de documentos v15.1 (data/audits/v15_1_20261026/documents_v15_1.parquet): documentos da Eletropar em
       2013-2015 e todas as referências fora de fim de trimestre civil do catálogo inteiro (para achar os casos irmãos).
    2. Configuração da base v15.5 (config_used.json): a lista `ambiguous_references` e os limites de liquidez.
    3. Painel de formação v15.5 (painel_formacao.parquet): aplica a mesma lista sobre (company_id, reference_date), como
       marketdata/services/estimation_preparation.py faz no passo `ambiguous_reference`, e identifica a linha retirada
       (compara com filtros_perdas.parquet).
    4. Painel contábil v15.1 (painel_fundamentos.parquet): efeitos a jusante no motor (lacunas em 2014-03-30,
       2014-06-30 e 2015-03-31, com as causas).
    5. Base v15.5 (base_principal.parquet e cobertura_empresas.parquet): linhas da Eletropar e causa das perdas.

Saídas (nesta pasta)
    eletropar_2014_v15_5.json   resultado estruturado, com a classificação
    eletropar_2014_v15_5.csv    documentos e linhas do painel conferidos
    conferir_eletropar_2014.log saída da execução

Rodar da raiz do projeto:
    MKL_THREADING_LAYER=sequential PYTHONUTF8=1 C:/Users/hcarr/anaconda3/envs/P314/python.exe \
        data/audits/conferencias_v16_20261028/conferir_eletropar_2014.py
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
DOCS = ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"
PANEL = ROOT / "data/exports/v15_1_20261026/painel_fundamentos.parquet"
FORMATION = ROOT / "data/audits/formacao_v15_5_20261028/resultado/painel_formacao.parquet"
BASE_DIR = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
COMPANY = "BR_CVM_015784"
QUARTER_ENDS = ["03-31", "06-30", "09-30", "12-31"]

LOG = open(OUT / "conferir_eletropar_2014.log", "w", encoding="utf-8")


def log(*args):
    text = " ".join(str(a) for a in args)
    print(text)
    LOG.write(text + "\n")
    LOG.flush()


def main():
    cfg = json.loads((BASE_DIR / "config_used.json").read_text(encoding="utf-8"))
    ambiguous = cfg.get("ambiguous_references", [])
    log("ambiguous_references na configuração da base v15.5:", json.dumps(ambiguous, ensure_ascii=False))

    docs = pl.read_parquet(DOCS)
    off = (docs.filter(~pl.col("reference_date").str.slice(5, 5).is_in(QUARTER_ENDS))
           .group_by("company_id").agg(pl.col("reference_date").sort().alias("refs"), pl.len().alias("n")))
    log("Companhias com referência fora de fim de trimestre civil:", off.height)
    for r in off.iter_rows(named=True):
        log("  ", r["company_id"], r["n"], r["refs"][:4], "..." if r["n"] > 4 else "")

    # Documentos do primeiro trimestre de 2013-2015 da Eletropar e da companhia irmã da lista (BR_CVM_004863).
    sisters = sorted({a["company_id"] for a in ambiguous})
    q1 = (docs.filter(pl.col("company_id").is_in(sisters), pl.col("reference_date").str.slice(0, 4).is_in(["2013", "2014", "2015"]))
          .select("company_id", "document_key", "document_type", "reference_date", "filing_version", "filing_date",
                  pl.col("economic_starts").list.join(";").alias("economic_starts"),
                  pl.col("economic_ends").list.join(";").alias("economic_ends"))
          .sort("company_id", "reference_date", "filing_date"))
    for r in q1.iter_rows(named=True):
        log("  doc", r["company_id"], r["document_key"], r["filing_date"], "starts", r["economic_starts"], "ends", r["economic_ends"])

    elet_q1_2014 = q1.filter(pl.col("company_id") == COMPANY, pl.col("reference_date").str.starts_with("2014-03"))
    sister_q1_2014 = q1.filter(pl.col("company_id") != COMPANY, pl.col("reference_date").str.starts_with("2014-03"))
    elet_q2_2014 = q1.filter(pl.col("company_id") == COMPANY, pl.col("reference_date") == "2014-06-30")
    elet_q1_2015 = q1.filter(pl.col("company_id") == COMPANY, pl.col("reference_date") == "2015-03-31")

    # Painel de formação v15.5: a mesma regra do passo ambiguous_reference.
    keys = [(a["company_id"], a["reference_date"]) for a in ambiguous]
    form = (pl.scan_parquet(FORMATION).filter(pl.col("company_id").is_in(sisters))
            .select("company_id", "reference_date", "formation_date", "knowledge_date", "observation_document", "v10d_presence",
                    "v10d_coverage_fraction")
            .collect())
    hit = form.filter(pl.struct("company_id", "reference_date").map_elements(
        lambda s: (s["company_id"], s["reference_date"]) in keys, return_dtype=pl.Boolean))
    log("Linhas do painel de formação v15.5 que a lista retira:", hit.to_dicts())
    losses = pl.read_parquet(BASE_DIR / "filtros_perdas.parquet").filter(pl.col("step") == "ambiguous_reference")
    log("filtros_perdas, passo ambiguous_reference:", losses.to_dicts())
    sister_rows_2014q1 = form.filter(pl.col("company_id") != COMPANY, pl.col("reference_date").str.starts_with("2014-03"))
    log("Companhia irmã no painel de formação (1T14):", sister_rows_2014q1.to_dicts())

    # Painel contábil v15.1: efeitos a jusante.
    cols = ["company_id", "reference_date", "knowledge_date", "observation_document", "net_income_total_ttm", "revenue_ttm",
            "cfo_ttm", "cfo_quarter", "assets", "roa_ttm", "cfo_assets_ttm", "net_income_total_ttm_yoy", "core_internal_gap_count",
            "core_internal_gap_variables", "net_income_total_ttm__gap_cause", "cfo_quarter__gap_cause", "cfo_quarter__gap_operand",
            "cfo_ttm__gap_cause", "presence", "coverage_fraction"]
    panel = (pl.scan_parquet(PANEL).filter(pl.col("company_id") == COMPANY,
                                           pl.col("reference_date").is_in(["2013-12-31", "2014-03-30", "2014-06-30",
                                                                           "2014-09-30", "2015-03-31"]))
             .select(cols).collect().sort("reference_date"))
    for r in panel.iter_rows(named=True):
        log("  painel", r["reference_date"], "NI_ttm", r["net_income_total_ttm"], "cfo_q", r["cfo_quarter"], "lacunas",
            r["core_internal_gap_count"], r["core_internal_gap_variables"], "causas NI_ttm/cfo_q:", r["net_income_total_ttm__gap_cause"],
            r["cfo_quarter__gap_cause"], r["cfo_quarter__gap_operand"], "presença", r["presence"])

    # Base v15.5.
    base = pl.read_parquet(BASE_DIR / "base_principal.parquet")
    base_elet = base.filter(pl.col("company_id") == COMPANY)
    base_sister = base.filter(pl.col("company_id").is_in([s for s in sisters if s != COMPANY]),
                              pl.col("reference_date").str.starts_with("2014-03"))
    cov = pl.read_parquet(BASE_DIR / "cobertura_empresas.parquet").filter(pl.col("company_id").is_in(sisters))
    cov_cols = [c for c in cov.columns if c.startswith("losses_") or c in ("company_id", "final_rows", "statement_dates", "name")]
    cov_rows = cov.select(cov_cols).to_dicts()
    cov_rows = [{k: v for k, v in r.items() if not (k.startswith("losses_") and not v)} for r in cov_rows]
    log("Cobertura (perdas não nulas):", json.dumps(cov_rows, ensure_ascii=False))
    log("Linhas da Eletropar na base v15.5:", base_elet.height, "| linhas 1T14 da companhia irmã:", base_sister.height)

    min_presence = cfg["minimum_presence"]
    presences = form.filter(pl.col("company_id") == COMPANY)["v10d_presence"].drop_nulls()
    max_presence = float(presences.max()) if presences.len() else None

    result = {
        "item": "(a) Referência ambígua da Eletropar 2014-06",
        "company_id": COMPANY,
        "nome": "ELETROBRÁS PARTICIPAÇÕES S.A. - ELETROPAR (LIPR3)",
        "o_que_e_2014_06": "A data 2014-06 é a formation_date (2014-06-30) da linha cuja referência contábil é 2014-03-30; a lista da "
                           "configuração usa a referência (2014-03-30).",
        "o_que_e_ambiguo": "A Eletropar tem um único ITR do 1T14 (versão 1), com DT_REFER e fim de exercício 2014-03-30, não 2014-03-31. "
                           "O próprio documento traz o comparativo 2013-03-30, e o ITR do 2T14 começa o trimestre em 2014-04-01, o que deixa "
                           "o dia 31/03 sem janela. O ITR do 1T15 usa 2014-03-31 no comparativo. É erro de preenchimento na fonte (CVM), não "
                           "dois documentos nem envio no mesmo dia.",
        "documentos_1t14_eletropar": elet_q1_2014.to_dicts(),
        "documento_2t14_eletropar": elet_q2_2014.to_dicts(),
        "documento_1t15_eletropar": elet_q1_2015.to_dicts(),
        "companhia_irma": {
            "company_id": [s for s in sisters if s != COMPANY],
            "documentos_1t14": sister_q1_2014.to_dicts(),
            "linhas_formacao_1t14": sister_rows_2014q1.to_dicts(),
            "linhas_base_1t14": base_sister.height,
            "nota": "Correa Ribeiro: tem os dois ITR do 1T14 (2014-03-30 e 2014-03-31, este recebido dois dias depois, que o "
                    "corrige). O painel contábil v15.1 guarda as duas referências; o painel de formação v15.5 fica com a de 2014-03-31 "
                    "(a mais recente conhecida na formação 2014-06-30), e a entrada da lista não retira linha nenhuma. A companhia "
                    "não tem linha na base (sem candidato listado ou liquidez).",
        },
        "referencias_fora_de_trimestre_no_catalogo": off.select("company_id", "n").to_dicts(),
        "linhas_retiradas_pela_lista_na_formacao_v15_5": hit.with_columns(pl.col("formation_date").cast(pl.Utf8)).to_dicts(),
        "filtros_perdas_ambiguous_reference": losses.to_dicts(),
        "efeitos_no_painel_v15_1": panel.to_dicts(),
        "base_v15_5": {
            "linhas_eletropar": base_elet.height,
            "cobertura": cov_rows,
            "presenca_maxima_eletropar_na_formacao": max_presence,
            "presenca_minima_exigida": min_presence,
        },
        "impacto_linhas_base_v15_5": 0,
        "classificacao": "ausencia_justificada",
        "justificativa": "A ambiguidade é da fonte (data de 30/03 no único documento) e o motor e a base a tratam por recusa, sem deslocar "
                         "datas, como diz a nota da configuração. A Eletropar não tem linha na base v15.5 em data nenhuma: a presença em "
                         "pregões fica perto de 0,10 contra o mínimo de 0,90 (55 datas perdidas por liquidez). Mesmo com a data corrigida, "
                         "a linha da formação 2014-06-30 cairia no filtro de liquidez.",
        "para_v16_opcional": "Se o pesquisador quiser, uma correção de metadado do documento (reference_date e fim de exercício 2014-03-30 "
                             "para 2014-03-31, no precedente do E06 c, economic_starts da RNI e da Schulz) devolveria ao painel contábil os "
                             "fluxos de 2014-03, o cfo_quarter de 2014-06 e os crescimentos de 2015-03. É decisão do pesquisador (a regra "
                             "vigente é não deslocar datas) e não muda a base.",
    }
    (OUT / "eletropar_2014_v15_5.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    flat = pl.concat([
        q1.with_columns(pl.lit("documento").alias("tipo")),
    ], how="diagonal_relaxed")
    flat_panel = panel.select("company_id", "reference_date", "knowledge_date", "observation_document", "core_internal_gap_count",
                              pl.col("core_internal_gap_variables").list.join(";").alias("core_internal_gap_variables"),
                              "net_income_total_ttm__gap_cause", "cfo_quarter__gap_cause", "presence").with_columns(pl.lit("painel_v15_1").alias("tipo"))
    pl.concat([flat, flat_panel], how="diagonal_relaxed").write_csv(OUT / "eletropar_2014_v15_5.csv")
    log("Classificação:", result["classificacao"], "| linhas afetadas na base v15.5:", result["impacto_linhas_base_v15_5"])


if __name__ == "__main__":
    try:
        main()
    finally:
        LOG.close()
    sys.exit(0)
