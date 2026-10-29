"""Varredura da v16 (fase 5): documentos cujo comparativo consolidado vem zerado na DRE enquanto o individual do mesmo documento não vem
(primeiro consolidado da companhia, ou comparativo não apresentado), em todas as linhas liberadas do painel contábil.

Executar da raiz: python data/audits/v16_20261028/varrer_comparativos_zerados_v16.py
Motivo: no piloto das correções, o TTM do ITR 1T21 a 3T21 da TIM S.A. somava o acumulado do ano anterior inteiro, porque a rota
"anual anterior + acumulado corrente − acumulado anterior" lia o comparativo consolidado zerado como um zero real (receita TTM de 30,5 bi
contra 17,9 bi). A regra documental mark_not_reported_window e a política de escopo (operand_level_individual_equivalent) tratam esses
documentos um a um; esta varredura lista todos, com o que já está tratado.
Para cada documento: a receita (3.01) consolidada e individual, corrente e comparativa, nas janelas do penúltimo exercício; se a DRE
consolidada comparativa está toda zerada; se o acumulado corrente é igual nos dois escopos (a tolerância da regra B3: 0,5% ou 4 unidades
da escala); e se o documento já era tratado antes da v16 (regra mark_not_reported_window no catálogo v6 ou entrada na política de escopo v15).
Saídas nesta pasta: comparativos_zerados_v16.csv e comparativos_zerados_v16.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
CATALOG = ROOT / "data/audits/v15_20261024/documentary_control_rules_v6.json"  # o que já estava tratado antes da v16
SCOPE = ROOT / "data/audits/v15_20261024/scope_policy_v15.json"
SELECTION = ROOT / "data/research/round19/selecao_v16.parquet"


STATEMENTS = ["DRE", "DRA", "DFC_MI", "DFC_MD", "DVA", "BPA", "BPP"]


def zero_blocks(rows):
    """The consolidated comparative blocks (document, statement, window) that are entirely zero while the individual block of the same
    document, statement and window has some non-zero value: "not presented" by construction (the mechanical evidence of the Sabesp
    precedent). ``rows``: released rows of the documents, exercise PENÚLTIMO, the statements above."""
    keys = ["company_id", "document_id", "statement_type", "start_date", "end_date"]
    by = rows.group_by(keys + ["consolidated"]).agg(pl.len().alias("n"), (pl.col("analytic_value").cast(pl.Float64).abs() > 0).sum().alias("nz"))
    cons = by.filter(pl.col("consolidated") & (pl.col("nz") == 0)).drop("consolidated", "nz")
    ind = by.filter(~pl.col("consolidated") & (pl.col("nz") > 0)).select(keys)
    return cons.join(ind, on=keys, how="semi", nulls_equal=True)


def released_rows(documents):
    """Released rows (exercise PENÚLTIMO, the statements above) of ``documents`` from every accounting_released file, each document once."""
    parts = []
    for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
        lf = pl.scan_parquet(path)
        if "canonical_id" not in lf.collect_schema().names():
            continue
        parts.append(lf.filter(pl.col("document_id").cast(pl.String).is_in(sorted(documents)) & (pl.col("exercise_order") == "PENÚLTIMO")
                               & pl.col("statement_type").is_in(STATEMENTS)).collect().with_columns(
            pl.col("document_id").cast(pl.String), pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10),
            pl.col("reference_date").cast(pl.String).str.slice(0, 10)))
    return pl.concat(parts, how="diagonal_relaxed").unique("canonical_id")


def main():
    selection = set(pl.read_parquet(SELECTION)["company_id"])
    cols = ["company_id", "document_id", "document_type", "reference_date", "filing_version", "filing_date", "statement_type", "account_code",
            "consolidated", "exercise_order", "start_date", "end_date", "analytic_value", "scale"]
    parts = []
    for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
        lf = pl.scan_parquet(path)
        names = lf.collect_schema().names()
        if not set(cols) <= set(names):
            continue
        parts.append(lf.filter((pl.col("statement_type") == "DRE") & pl.col("company_id").is_in(sorted(selection))).select(cols)
                     .with_columns(pl.col("document_id").cast(pl.String), pl.col("start_date").cast(pl.String).str.slice(0, 10),
                                   pl.col("end_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                                   pl.col("filing_date").cast(pl.String).str.slice(0, 10), pl.col("analytic_value").cast(pl.Float64))
                     .collect().with_columns(pl.lit(str(path.relative_to(ROOT))).alias("arquivo")))
    dre = pl.concat(parts, how="vertical_relaxed").unique(["company_id", "document_id", "statement_type", "account_code", "consolidated",
                                                          "exercise_order", "start_date", "end_date"])
    comp = dre.filter(pl.col("exercise_order") == "PENÚLTIMO")
    agg = comp.group_by("company_id", "document_id", "document_type", "reference_date", "filing_version", "filing_date", "start_date", "end_date").agg(
        (pl.col("consolidated") & (pl.col("analytic_value").abs() > 0)).sum().alias("consolidado_nao_zero"),
        pl.col("consolidated").sum().alias("linhas_consolidado"),
        pl.col("analytic_value").filter(pl.col("consolidated") & (pl.col("account_code") == "3.01")).first().alias("receita_comp_consolidada"),
        pl.col("analytic_value").filter(~pl.col("consolidated") & (pl.col("account_code") == "3.01")).first().alias("receita_comp_individual"),
        pl.col("scale").first())
    zero = agg.filter((pl.col("linhas_consolidado") > 0) & (pl.col("consolidado_nao_zero") == 0) & (pl.col("receita_comp_individual").abs() > 0))
    cur = dre.filter((pl.col("exercise_order") == "ÚLTIMO") & (pl.col("account_code") == "3.01")).group_by("document_id", "start_date").agg(
        pl.col("analytic_value").filter(pl.col("consolidated")).first().alias("receita_atual_consolidada"),
        pl.col("analytic_value").filter(~pl.col("consolidated")).first().alias("receita_atual_individual"))
    # the current window of a comparative window: the same span one year later
    zero = zero.with_columns((pl.col("start_date").str.slice(0, 4).cast(pl.Int32) + 1).cast(pl.String).alias("_y"))
    zero = zero.with_columns((pl.col("_y") + pl.col("start_date").str.slice(4)).alias("_start")).join(
        cur.rename({"start_date": "_start"}), on=["document_id", "_start"], how="left").drop("_y", "_start")
    unit = pl.when(pl.col("scale") == "MIL").then(1000.0).otherwise(1.0)
    c, i = pl.col("receita_atual_consolidada"), pl.col("receita_atual_individual")
    zero = zero.with_columns(((c - i).abs() <= pl.max_horizontal(0.005 * pl.max_horizontal(c.abs(), i.abs()), 4 * unit)).alias("atual_igual_b3"))
    rules = json.loads(CATALOG.read_text("utf8"))["rules"]
    ruled = {(r["match"].get("document_id"), r["match"].get("start_date"), r["match"].get("end_date")) for r in rules if r.get("action") == "mark_not_reported_window"}
    scope = json.loads(SCOPE.read_text("utf8"))
    equivalent = {e["document_key"].split("|")[-1] for e in scope["operand_level_individual_equivalent"]}
    zero = zero.with_columns(pl.struct("document_id", "start_date", "end_date").map_elements(
        lambda s: (s["document_id"], s["start_date"], s["end_date"]) in ruled, return_dtype=pl.Boolean).alias("tratado_antes_da_v16"),
        pl.col("document_id").is_in(sorted(equivalent)).alias("equivalencia_antes_da_v16")).sort("company_id", "reference_date", "start_date")
    zero.write_csv(HERE / "comparativos_zerados_v16.csv")
    docs = zero.unique("document_id")
    res = {"janelas": zero.height, "documentos": docs.height, "companhias": docs["company_id"].n_unique(),
           "documentos_tratados": int(docs.filter(pl.col("tratado_antes_da_v16"))["document_id"].n_unique()),
           "documentos_sem_regra": int(docs.filter(~pl.col("tratado_antes_da_v16")).height),
           "sem_regra_com_atual_igual": int(docs.filter(~pl.col("tratado_antes_da_v16") & pl.col("atual_igual_b3").fill_null(False)).height),
           "por_companhia": {c: n for c, n in docs.group_by("company_id").len().sort("company_id").iter_rows()}}
    (HERE / "comparativos_zerados_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "por_companhia"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
