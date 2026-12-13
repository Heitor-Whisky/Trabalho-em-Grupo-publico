"""Documento da observação que não é a última versão entregue até a formação (v15.4, resposta à validação independente da v15.3, de
27/10/2026: data/audits/auditoria_independente_v15_3_20261027/RELATORIO_VALIDACAO_V15_3.md, seção 5).

Executar da raiz: python data/audits/didatico_v15_4_20261028/versoes_documento_observacao_v15_4.py
A regra do motor: o painel PIT tem uma observação por companhia e referência, a versão entregue primeiro entre as que ficam depois da
seleção de versões da v15.1 (marketdata/services/quarterly_research.py, observations; marketdata/sources/cvm/version_selection.py tira as
versões substituídas até a primeira formação depois da sua entrega). A formação escolhe, em cada data, a observação de referência mais
recente já conhecida (marketdata/services/formation_panel.py, select_statements). Na formação em que a referência aparece pela primeira
vez, a versão dela é a mais recente entregue. Se a companhia não entrega o período seguinte a tempo, a mesma referência volta a ser a
observação na formação seguinte, com a versão da primeira formação, mesmo que uma revisão tenha sido entregue entre as duas. É a convenção
do primeiro divulgado aplicada ao próprio documento da observação, a mesma que vale para os trimestres anteriores do TTM.

Por linha da formação v15.3 (painel_formacao.parquet): há uma versão posterior do documento da observação (mesma companhia, tipo e
referência) entregue até a data de formação? Para cada caso:
- padrão: a primeira formação em que o documento foi a observação, a entrega da versão posterior entre as duas formações e a primeira
  entrega (qualquer versão) do período seguinte, depois da formação;
- contas das regressoras no período da referência (1, 2.03, 3.01, 3.11 e 6.01; individual e consolidado), na versão usada e na posterior;
- classe: sem diferença nas contas das regressoras; erro comprovado (escala trocada, valores cerca de 1000 vezes fora, ou versão tirada
  por self_evident_quarter_errors, os critérios da v15.2); ou escolha metodológica (reapresentação, a escolha entre o primeiro divulgado
  e a última versão).
Trava (SystemExit): as linhas da base v15.3 alcançadas são exatamente as 4 da validação (EXPECTED_BASE, com os documentos), todas com
revisao_conhecida_nao_usada, e todas seguem o padrão. Nada aqui muda um valor ou uma marca.
Saídas nesta pasta: documento_observacao_versao_anterior_v15_4.csv (uma linha por formação), documento_observacao_contas_v15_4.csv (uma
linha por conta com diferença) e documento_observacao_versao_anterior_v15_4.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
DOCUMENTS = ROOT / "data/audits/v15_1_20261026/documents_v15_1.parquet"
GONE = ROOT / "data/audits/v15_1_20261026/versoes_fora_v15_1.csv"
ACCOUNTS = [ROOT / f"data/audits/v15_1_20261026/{t}_candidate_accounts_v15_1.parquet" for t in ("current", "basic", "legacy")]
FORMATION = ROOT / "data/audits/formacao_v15_3_20261027/resultado/painel_formacao.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v15_3_20261027/base_principal.parquet"
AUDIT = ROOT / "data/audits/auditoria_independente_v15_3_20261027/documento_observacao_nao_e_ultima_versao.csv"
FK = ["company_id", "formation_date"]
CODES = ["1", "2.03", "3.01", "3.11", "6.01"]
NAMES = {"1": "ativo total", "2.03": "patrimônio líquido", "3.01": "receita", "3.11": "lucro líquido", "6.01": "FCO"}
SETS = ["complete_basico", "complete_ampliado", "complete_mercado"]
# estimation_id: (documento usado, versão posterior conhecida na formação), as 4 linhas da validação de 27/10/2026
EXPECTED_BASE = {
    "BR_CVM_011207|2012Q2": ("BR_CVM_011207|DFP|2011-12-31|1|15860", "BR_CVM_011207|DFP|2011-12-31|2|16052"),
    "BR_CVM_012319|2018Q1": ("BR_CVM_012319|ITR|2017-09-30|1|70553", "BR_CVM_012319|ITR|2017-09-30|2|71636"),
    "BR_CVM_022055|2024Q2": ("BR_CVM_022055|DFP|2023-12-31|1|134807", "BR_CVM_022055|DFP|2023-12-31|2|135845"),
    "BR_CVM_025461|2026Q2": ("BR_CVM_025461|DFP|2025-12-31|1|155969", "BR_CVM_025461|DFP|2025-12-31|2|158838"),
}
s10 = lambda c: pl.col(c).cast(pl.String).str.slice(0, 10)


def next_quarter_end(day):
    y, m = int(day[:4]), int(day[5:7]) + 3
    y, m = (y + 1, m - 12) if m > 12 else (y, m)
    return f"{y:04d}-{m:02d}-{[31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1] + (m == 2 and y % 4 == 0):02d}"


def cases():
    d = pl.read_parquet(DOCUMENTS).select("document_key", "company_id", "document_type", s10("reference_date").alias("ref"),
                                           "filing_version", s10("filing_date").alias("filed"))
    f = pl.read_parquet(FORMATION, columns=FK + ["observation_document", "filing_version"]).with_columns(s10("formation_date"))
    used = f.join(d.select(pl.col("document_key").alias("observation_document"), "document_type", "ref", pl.col("filed").alias("filed_used")),
                  on="observation_document", how="left")
    if used["ref"].null_count():
        raise SystemExit("documento da observação fora do cadastro de documentos")
    later = (used.join(d.select("company_id", "document_type", "ref", pl.col("document_key").alias("later_document"),
                                pl.col("filing_version").alias("later_version"), pl.col("filed").alias("filed_later")),
                       on=["company_id", "document_type", "ref"])
             .filter((pl.col("later_version") > pl.col("filing_version")) & (pl.col("filed_later") <= pl.col("formation_date")))
             .sort("later_version").group_by(FK, maintain_order=True).last())
    first = f.group_by("observation_document").agg(pl.col("formation_date").min().alias("first_formation"))
    previous = f.sort(FK).with_columns(pl.col("formation_date").shift().over("company_id").alias("previous_formation"),
                                       pl.col("observation_document").shift().over("company_id").alias("previous_document")).select(
        FK + ["previous_formation", "previous_document"])
    out = later.join(first, on="observation_document").join(previous, on=FK, how="left")
    nxt = out.with_columns(pl.col("ref").map_elements(next_quarter_end, return_dtype=pl.String).alias("next_ref"))
    first_next = d.group_by("company_id", pl.col("ref").alias("next_ref")).agg(pl.col("filed").min().alias("next_ref_first_filing"))
    out = nxt.join(first_next, on=["company_id", "next_ref"], how="left").with_columns(
        ((pl.col("first_formation") < pl.col("formation_date")) & (pl.col("previous_document") == pl.col("observation_document"))
         & (pl.col("filed_later") > pl.col("first_formation"))
         & (pl.col("next_ref_first_filing").is_null() | (pl.col("next_ref_first_filing") > pl.col("formation_date")))).alias("padrao_referencia_repetida"))
    return out.sort(FK)


def account_values(keys):
    frames = [pl.scan_parquet(p).filter(pl.col("document_key").is_in(keys) & pl.col("account_code").is_in(CODES))
              .select("document_key", "consolidated", "account_code", "start_date", "end_date", pl.col("analytic_value").cast(pl.Float64))
              .collect() for p in ACCOUNTS]
    return pl.concat(frames).unique(["document_key", "consolidated", "account_code", "start_date", "end_date"], keep="first", maintain_order=True)


def compare(c):
    a = account_values(c["observation_document"].to_list() + c["later_document"].to_list())
    rows = []
    for r in c.iter_rows(named=True):
        u = a.filter((pl.col("document_key") == r["observation_document"]) & (pl.col("end_date") == r["ref"]))
        v = a.filter((pl.col("document_key") == r["later_document"]) & (pl.col("end_date") == r["ref"]))
        j = u.join(v, on=["consolidated", "account_code", "start_date", "end_date"], how="full", coalesce=True, suffix="_later", nulls_equal=True)
        for x in j.iter_rows(named=True):
            p, q = x["analytic_value"], x["analytic_value_later"]
            if p != q:
                rows.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "consolidated": x["consolidated"],
                             "account_code": x["account_code"], "conta": NAMES[x["account_code"]], "start_date": x["start_date"],
                             "end_date": x["end_date"], "valor_usado": p, "valor_versao_posterior": q,
                             "diferenca_relativa": (abs(q - p) / max(abs(p), abs(q))) if p is not None and q is not None else None,
                             "razao": (abs(p) / abs(q)) if p and q else None})
    schema = {"company_id": pl.String, "formation_date": pl.String, "consolidated": pl.Boolean, "account_code": pl.String, "conta": pl.String,
              "start_date": pl.String, "end_date": pl.String, "valor_usado": pl.Float64, "valor_versao_posterior": pl.Float64,
              "diferenca_relativa": pl.Float64, "razao": pl.Float64}
    return pl.DataFrame(rows, schema=schema)


def classify(c, diffs):
    gone = set(pl.read_csv(GONE, infer_schema_length=0).filter(pl.col("regra") != "substituida_antes_da_primeira_formacao")["document_key"])
    out = []
    for r in c.iter_rows(named=True):
        g = diffs.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"]))
        scale = g.filter(pl.col("razao").is_not_null() & (((pl.col("razao") >= 500) & (pl.col("razao") <= 2000))
                                                         | ((pl.col("razao") <= 1 / 500) & (pl.col("razao") >= 1 / 2000)))).height > 0
        proven = scale or r["observation_document"] in gone
        out.append("sem_diferenca_nas_contas_das_regressoras" if g.height == 0 else
                   "erro_comprovado" if proven else "escolha_metodologica_reapresentacao")
    return c.with_columns(pl.Series("classe", out), pl.Series("contas_alteradas", [
        ", ".join(sorted({x for x in diffs.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == r["formation_date"]))["conta"]}))
        for r in c.iter_rows(named=True)]))


def main():
    c = cases()
    base = pl.read_parquet(BASE, columns=["estimation_id"] + FK + SETS + ["revisao_conhecida_nao_usada", "name"]).with_columns(s10("formation_date"))
    c = c.join(base, on=FK, how="left").with_columns(pl.col("estimation_id").is_not_null().alias("na_base"),
                                                     *[pl.col(s).fill_null(False) for s in SETS])
    diffs = compare(c)
    c = classify(c, diffs)
    inb = c.filter(pl.col("na_base"))
    got = {r["estimation_id"]: (r["observation_document"], r["later_document"]) for r in inb.iter_rows(named=True)}
    if got != EXPECTED_BASE:
        raise SystemExit(f"linhas da base diferentes das 4 da validação: {got}")
    if not inb["revisao_conhecida_nao_usada"].all():
        raise SystemExit("linha da base sem a marca revisao_conhecida_nao_usada")
    if not c["padrao_referencia_repetida"].all():
        raise SystemExit(f"caso fora do padrão da referência repetida: {c.filter(~pl.col('padrao_referencia_repetida'))[FK].rows()}")
    if AUDIT.exists():
        a = pl.read_csv(AUDIT, separator=";", infer_schema_length=0)
        if {(r["estimation_id"], r["used_document"], r["latest_known_document"]) for r in a.iter_rows(named=True)} != {(k, *v) for k, v in EXPECTED_BASE.items()}:
            raise SystemExit("CSV da validação diferente de EXPECTED_BASE")
    cols = ["estimation_id", "company_id", "name", "formation_date", "na_base"] + SETS + ["revisao_conhecida_nao_usada", "observation_document",
            "filed_used", "first_formation", "later_document", "filed_later", "next_ref", "next_ref_first_filing", "padrao_referencia_repetida",
            "classe", "contas_alteradas"]
    c.select(cols).write_csv(O / "documento_observacao_versao_anterior_v15_4.csv")
    diffs.sort(FK + ["consolidated", "account_code", "start_date"]).write_csv(O / "documento_observacao_contas_v15_4.csv")
    res = {"regra": "uma observação por companhia e referência, a versão entregue primeiro entre as que ficam (quarterly_research.observations); "
                    "a referência repetida numa formação seguinte mantém essa versão",
           "linhas_da_formacao": int(pl.read_parquet(FORMATION, columns=["company_id"]).height), "casos_na_formacao": c.height,
           "casos_na_base": inb.height, "casos_na_base_por_conjunto": {s: int(inb[s].sum()) for s in SETS},
           "todos_no_padrao_da_referencia_repetida": bool(c["padrao_referencia_repetida"].all()),
           "classes_na_formacao": dict(sorted(c["classe"].value_counts().iter_rows())),
           "classes_na_base": dict(sorted(inb["classe"].value_counts().iter_rows())),
           "base": [{k: r[k] for k in ["estimation_id", "name", "formation_date", "observation_document", "first_formation", "later_document",
                                        "filed_later", "next_ref", "next_ref_first_filing", "classe", "contas_alteradas"] + SETS}
                    for r in inb.iter_rows(named=True)]}
    (O / "documento_observacao_versao_anterior_v15_4.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "base"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
