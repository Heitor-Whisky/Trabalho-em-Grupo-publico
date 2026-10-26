"""As 116 formações da triagem da auditoria independente da v15 (triagem_revisoes_lucro_conhecidas.csv), uma a uma, na v15.1.

Executar da raiz, depois da formação v15.1: python data/audits/v15_1_20261026/triagem_116_v15_1.py
Para cada par da triagem (documento componente do lucro na linhagem da v15 × versão posterior do mesmo documento), a classe vem das
regras de marketdata/sources/cvm/version_selection.py, lidas em versoes_fora_v15_1.csv, e das datas de entrega:
- substituida_antes_da_primeira_formacao: a versão posterior foi entregue até a primeira formação depois da entrega do componente;
  nenhuma formação viu o componente como a versão mais recente: erro de aproveitamento da v15, corrigido (o componente sai da v15.1);
- erro_evidenciado_no_proprio_documento: o trimestre do componente não fecha com o próprio acumulado e a versão seguinte o corrige com
  o mesmo acumulado: erro da fonte, corrigido;
- revisao_posterior_a_primeira_formacao: a versão posterior foi entregue depois da primeira formação do componente; o componente foi a
  informação das formações em que era a versão mais recente e, nas seguintes, a série segue a convenção do primeiro divulgado (o
  trimestre aceito no seu primeiro documento, como na v15): revisão legítima, o valor fica.
A formação é corrigida quando algum dos seus pares é corrigido; quando nenhum é, mas a linhagem do lucro TTM da v15 (ou o documento
da observação) cita outra versão que sai da v15.1, a formação também muda por essa outra versão (revisao_legitima_com_outra_versao_corrigida). O resultado é conferido na formação v15.1: o documento da observação,
o lucro TTM e o ROA da v15 e da v15.1, e se a linhagem do lucro TTM da v15.1 ainda cita o componente.
Saídas nesta pasta: triagem_116_v15_1.csv (uma linha por formação), triagem_116_pares_v15_1.csv (uma linha por par) e
triagem_116_v15_1.json (contagens).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.sources.cvm.version_selection import _first_formation, formation_calendar

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
TRIAGE = ROOT / "data/audits/auditoria_independente_v15_20261026/triagem_revisoes_lucro_conhecidas.csv"
GONE = O / "versoes_fora_v15_1.csv"
FORM = {"v15": ROOT / "data/audits/formacao_v15_20261024/resultado/painel_formacao.parquet",
        "v15_1": ROOT / "data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet"}
BASE = {"v15": ROOT / "data/exports/mestrado_didatico_v15_20261025/base_principal.parquet",
        "v15_1": ROOT / "data/exports/mestrado_didatico_v15_1_20261026/base_principal.parquet"}
LONG = O / "pit/reintegrado/analytical_long.parquet"
LONG_V15 = ROOT / "data/audits/v15_20261024/pit/reintegrado/analytical_long.parquet"
FK = ["company_id", "formation_date"]
CORRECTED = {"substituida_antes_da_primeira_formacao", "erro_evidenciado_no_proprio_documento"}


def formation(v, keys):
    s = lambda p: pl.read_parquet(p).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)).join(keys, on=FK, how="semi")
    f = s(FORM[v]).select(*FK, pl.col("reference_date").cast(pl.String).str.slice(0, 10), "observation_document", "net_income_total_ttm")
    b = s(BASE[v]).select(*FK, "roa_pct", "roa_pct_winsor", pl.lit(True).alias("na_base"))
    f = f.join(b, on=FK, how="left").with_columns(pl.col("na_base").fill_null(False))
    return f.rename({c: f"{c}_{v}" for c in f.columns if c not in FK})


def main():
    t = pl.read_csv(TRIAGE, infer_schema_length=0).with_columns(pl.col("formation_date").str.slice(0, 10))
    gone = pl.read_csv(GONE, infer_schema_length=0).select(pl.col("document_key").alias("component_documents"), pl.col("regra").alias("regra_v15_1"))
    cal = formation_calendar("2010-03-31", "2026-12-31")
    pairs = (t.select(*FK, "name", "component_documents", "data_componente", "documento_alternativo", "data_alternativa",
                      "valor_componente", "valor_alternativo", "consolidated")
             .unique(maintain_order=True)
             .join(gone, on="component_documents", how="left")
             .with_columns(pl.col("data_componente").map_elements(lambda d: _first_formation(d, cal), return_dtype=pl.String).alias("primeira_formacao_do_componente")))
    pairs = pairs.with_columns(
        pl.when(pl.col("regra_v15_1").is_not_null()).then(pl.col("regra_v15_1"))
        .when(pl.col("data_alternativa").str.slice(0, 10) > pl.col("primeira_formacao_do_componente")).then(pl.lit("revisao_posterior_a_primeira_formacao"))
        .otherwise(pl.lit("nao_classificado")).alias("classe"),
        (pl.col("data_alternativa").str.slice(0, 10) <= pl.col("formation_date")).alias("versao_posterior_conhecida_na_formacao"))
    keys = pairs.select(FK).unique()
    f = formation("v15", keys).join(formation("v15_1", keys), on=FK, how="full", coalesce=True)
    # the lineage of the TTM net income at the formation's observation, in each version: does the v15.1 one still cite the component,
    # and does the v15 one cite another version taken out of the v15.1?
    def cited(long, v):
        obs = f.select("company_id", pl.col(f"reference_date_{v}").alias("reference_date"), pl.col(f"observation_document_{v}").alias("observation_document")).drop_nulls().unique()
        lin = (pl.scan_parquet(long).filter(pl.col("variable") == "net_income_total_ttm").select("company_id", "reference_date", "observation_document", "component_documents")
               .collect().with_columns(pl.col("reference_date").str.slice(0, 10)).join(obs, on=["company_id", "reference_date", "observation_document"], how="semi"))
        return {(r["company_id"], r["reference_date"]): set(r["component_documents"] or []) | {r["observation_document"]} for r in lin.iter_rows(named=True)}
    cites, cites15 = cited(LONG, "v15_1"), cited(LONG_V15, "v15")
    gone_keys = set(gone["component_documents"].to_list())
    other = {(r["company_id"], r["formation_date"]): ";".join(sorted((cites15.get((r["company_id"], r["reference_date_v15"]), set()) | {r["observation_document_v15"]}) & gone_keys))
             for r in f.iter_rows(named=True)}
    ref = {(r["company_id"], r["formation_date"]): r["reference_date_v15_1"] for r in f.iter_rows(named=True)}
    pairs = pairs.with_columns(pl.struct("company_id", "formation_date", "component_documents").map_elements(
        lambda r: r["component_documents"] in cites.get((r["company_id"], ref.get((r["company_id"], r["formation_date"]))), set()),
        return_dtype=pl.Boolean).alias("linhagem_v15_1_cita_o_componente"))
    pairs = pairs.join(f.select(*FK, "observation_document_v15", "observation_document_v15_1"), on=FK, how="left")
    pairs.sort(FK).write_csv(O / "triagem_116_pares_v15_1.csv")
    per = (pairs.group_by(FK, maintain_order=True)
           .agg(pl.col("name").first(), pl.len().alias("pares"),
                pl.col("classe").is_in(list(CORRECTED)).any().alias("corrigida"),
                pl.col("classe").unique().sort().str.join("+").alias("classes"),
                pl.col("component_documents").unique().sort().str.join(";").alias("componentes"),
                pl.col("linhagem_v15_1_cita_o_componente").filter(pl.col("classe").is_in(list(CORRECTED))).any().alias("componente_corrigido_ainda_citado"))
           .join(f, on=FK, how="left")
           .with_columns(pl.struct(FK).map_elements(lambda r: other.get((r["company_id"], r["formation_date"])) or None, return_dtype=pl.String).alias("versoes_fora_citadas_na_v15"))
           .with_columns(pl.when(pl.col("corrigida")).then(pl.lit("erro_de_aproveitamento_corrigido"))
                         .when(pl.col("versoes_fora_citadas_na_v15").is_not_null()).then(pl.lit("revisao_legitima_com_outra_versao_corrigida"))
                         .otherwise(pl.lit("revisao_legitima_primeiro_divulgado")).alias("resultado"),
                         ((pl.col("net_income_total_ttm_v15_1") - pl.col("net_income_total_ttm_v15")).abs() > 0.5).fill_null(True).alias("lucro_ttm_mudou"))
           .sort(FK))
    per.write_csv(O / "triagem_116_v15_1.csv")
    summary = {
        "formacoes": per.height, "companhias": per["company_id"].n_unique(), "pares": pairs.height,
        "pares_por_classe": dict(sorted(pairs["classe"].value_counts().iter_rows())),
        "formacoes_por_resultado": dict(sorted(per["resultado"].value_counts().iter_rows())),
        "corrigidas_com_lucro_ttm_alterado": per.filter(pl.col("corrigida") & pl.col("lucro_ttm_mudou")).height,
        "corrigidas_sem_lucro_ttm_alterado": per.filter(pl.col("corrigida") & ~pl.col("lucro_ttm_mudou")).select(*FK, "componentes").rows(),
        "corrigidas_que_ainda_citam_o_componente": per.filter(pl.col("componente_corrigido_ainda_citado")).select(FK).rows(),
        "legitimas_com_lucro_ttm_alterado": per.filter(~pl.col("corrigida") & pl.col("lucro_ttm_mudou")).select(*FK, "resultado", "versoes_fora_citadas_na_v15").rows(),
        "nao_classificados": pairs.filter(pl.col("classe") == "nao_classificado").height,
        "na_base_v15": per["na_base_v15"].sum(), "na_base_v15_1": per["na_base_v15_1"].sum(),
    }
    (O / "triagem_116_v15_1.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
