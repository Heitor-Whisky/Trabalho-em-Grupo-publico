"""Revisões contábeis já conhecidas na formação e não usadas pela convenção do primeiro divulgado (v15.2, resposta à auditoria da v15.1).

Executar da raiz: python data/audits/didatico_v15_2_20261026/revisoes_conhecidas_v15_2.py
A convenção da v15.1, que a v15.2 mantém: cada trimestre do TTM é o valor aceito no documento em que ele foi a observação (o primeiro
divulgado aceito). O documento da observação é sempre a versão mais recente entregue até a formação, mas um trimestre anterior pode vir de
uma versão que, na data da formação, já tinha uma versão posterior entregue. A alternativa, usar em cada formação a última versão
disponível, também só usa informação conhecida na data: é outra escolha metodológica, não uma correção de antecipação.

1. Por linha da formação v15.1: um documento citado na linhagem de uma regressora contábil (metadados_v15_1.parquet) é uma revisão
   conhecida e não usada quando há uma versão posterior do mesmo documento entregue até a data de formação e a mais recente delas não está
   também na linhagem (se estiver, o documento antigo foi só conferência). Marca revisao_conhecida_nao_usada.
2. Os 226 pares da auditoria (revisoes_posteriores_primeira_formacao_ja_conhecidas.csv): erro comprovado ou escolha metodológica. Erro
   comprovado é o que o próprio documento prova (o teste da v15.1, self_evident_quarter_errors: trimestre que não fecha com o próprio
   acumulado, corrigido pela versão seguinte com o mesmo acumulado; aplicável a ITR de 2T e 3T) ou a escala trocada (valores 1000 vezes
   fora, a regra da v15). Uma revisão que muda o acumulado, sem essa prova, é reapresentação: a escolha entre o primeiro divulgado e a
   última versão é metodológica.
Saídas nesta pasta: revisoes_conhecidas_por_linha_v15_2.csv, classificacao_226_pares_v15_2.csv e revisoes_conhecidas_v15_2.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
LINEAGE = ROOT / "data/audits/didatico_v15_1_20261026/metadados_v15_1.parquet"
DOCUMENTS = ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"
FORMATION = ROOT / "data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v15_1_20261026/base_principal.parquet"
PAIRS = ROOT / "data/audits/auditoria_independente_v15_1_20261026/revisoes_posteriores_primeira_formacao_ja_conhecidas.csv"
GONE = ROOT / "data/audits/v15_1_20261026/versoes_fora_v15_1.csv"
FK = ["company_id", "formation_date"]
# accounting regressors of the basic and expanded models and their TTM operands (balance sheet items cite only the observation document)
VARIABLES = ["net_income_total_ttm", "roa_ttm", "assets_average", "cfo_assets_ttm", "asset_turnover_ttm", "revenue_ttm_yoy",
             "revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]
PROFIT = {"net_income_total_ttm", "roa_ttm"}
SETS = ["complete_basico", "complete_ampliado", "complete_mercado"]


def documents():
    d = pl.read_parquet(DOCUMENTS).select("document_key", "company_id", "document_type",
                                           pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                                           "filing_version", pl.col("filing_date").cast(pl.String).str.slice(0, 10))
    return d, {r["document_key"]: r for r in d.iter_rows(named=True)}


def per_row():
    d, by_key = documents()
    versions = {}
    for r in d.sort("filing_version").iter_rows(named=True):
        versions.setdefault((r["company_id"], r["document_type"], r["reference_date"]), []).append(r)
    f = (pl.read_parquet(FORMATION, columns=FK + ["reference_date"])
         .with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10)))
    lin = (pl.read_parquet(LINEAGE, columns=["company_id", "reference_date", "variable", "component_documents"])
           .filter(pl.col("variable").is_in(VARIABLES)).with_columns(pl.col("reference_date").str.slice(0, 10)))
    j = f.join(lin, on=["company_id", "reference_date"], how="inner")
    out = []
    for r in j.iter_rows(named=True):
        cited = set(r["component_documents"] or [])
        for doc in sorted(cited):
            me = by_key.get(doc)
            if me is None:
                continue
            later = [v for v in versions.get((me["company_id"], me["document_type"], me["reference_date"]), [])
                     if v["filing_version"] > me["filing_version"] and v["filing_date"] <= r["formation_date"]]
            if later and later[-1]["document_key"] not in cited:
                out.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "reference_date": r["reference_date"],
                            "variable": r["variable"], "documento_usado": doc, "entrega_usado": me["filing_date"],
                            "versao_conhecida_na_formacao": later[-1]["document_key"], "entrega_da_versao_conhecida": later[-1]["filing_date"]})
    schema = {k: pl.String for k in ["company_id", "formation_date", "reference_date", "variable", "documento_usado", "entrega_usado",
                                     "versao_conhecida_na_formacao", "entrega_da_versao_conhecida"]}
    return f, pl.DataFrame(out, schema=schema)


def classify_pairs():
    p = pl.read_csv(PAIRS, separator=";", infer_schema_length=0)
    gone = set(pl.read_csv(GONE, infer_schema_length=0)["document_key"].to_list())
    _, by_key = documents()
    rows = []
    for r in p.iter_rows(named=True):
        a, b = float(r["valor_componente"]), float(r["valor_alternativo"])
        me = by_key.get(r["component_documents"], {})
        kind, ref = me.get("document_type"), (me.get("reference_date") or "")[5:10]
        applicable = kind == "ITR" and ref in ("06-30", "09-30")
        ratio = abs(a) / abs(b) if b else None
        scale = ratio is not None and (500 <= ratio <= 2000 or (ratio and 1 / 2000 <= ratio <= 1 / 500))
        proven = scale or r["component_documents"] in gone
        rows.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "name": r["name"],
                     "documento_usado": r["component_documents"], "entrega_usado": r["data_componente"],
                     "versao_conhecida_na_formacao": r["documento_alternativo"], "entrega_da_versao_conhecida": r["data_alternativa"],
                     "consolidado": r["consolidated"], "lucro_acumulado_usado": a, "lucro_acumulado_revisado": b,
                     "diferenca_relativa": abs(b - a) / max(abs(a), abs(b)) if max(abs(a), abs(b)) else 0.0, "sinal_trocado": (a > 0) != (b > 0),
                     "teste_do_trimestre_aplicavel": applicable,
                     "resultado_do_teste": ("sem_erro_evidenciado" if applicable else "nao_aplicavel_1T_ou_DFP"),
                     "escala_trocada": scale,
                     "classe": "erro_comprovado" if proven else "escolha_metodologica_reapresentacao"})
    return pl.DataFrame(rows)


def main():
    f, hits = per_row()
    hits.sort(FK + ["variable", "documento_usado"]).write_csv(O / "revisoes_conhecidas_por_linha_v15_2.csv")
    flagged = hits.select(FK).unique()
    pairs = classify_pairs()
    pairs.sort("company_id", "formation_date").write_csv(O / "classificacao_226_pares_v15_2.csv")
    base = pl.read_parquet(BASE, columns=FK + SETS).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    b = base.join(flagged.with_columns(pl.lit(True).alias("m")), on=FK, how="left").with_columns(pl.col("m").fill_null(False))
    profit = hits.filter(pl.col("variable").is_in(sorted(PROFIT))).select(FK).unique()
    pair_rows = pairs.select(FK).unique()
    res = {
        "convencao": "primeiro divulgado aceito por trimestre; o documento da observação é a versão mais recente entregue até a formação",
        "linhas_da_formacao": f.height,
        "linhas_marcadas_na_formacao": flagged.height,
        "base": {s: {"linhas": int(b[s].sum()), "marcadas": int(b.filter(pl.col(s))["m"].sum())} for s in SETS},
        "companhias_marcadas_na_base": b.filter(pl.col("m"))["company_id"].n_unique(),
        "marcadas_na_base_so_pelo_lucro": int(b.join(profit.with_columns(pl.lit(True).alias("p")), on=FK, how="left")["p"].fill_null(False).sum()),
        "por_variavel_na_formacao": dict(sorted(hits.select(FK + ["variable"]).unique().group_by("variable").len().iter_rows())),
        "pares_da_auditoria": pairs.height, "formacoes_dos_pares": pair_rows.height,
        "formacoes_dos_pares_marcadas": pair_rows.join(flagged, on=FK, how="semi").height,
        "pares_por_classe": dict(sorted(pairs["classe"].value_counts().iter_rows())),
        "pares_por_teste": dict(sorted(pairs["resultado_do_teste"].value_counts().iter_rows())),
        "pares_com_sinal_trocado": int(pairs["sinal_trocado"].sum()),
        "diferenca_relativa_mediana": round(float(pairs["diferenca_relativa"].median()), 4),
    }
    (O / "revisoes_conhecidas_v15_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
