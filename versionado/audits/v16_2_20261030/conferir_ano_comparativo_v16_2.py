"""v16.2, conferência só de leitura: para cada uma das 9 entradas restritas à DRE que a v16.1 não estendeu, os documentos do ano
comparativo publicados pela companhia (exercício ÚLTIMO na janela comparativa da entrada) têm o consolidado nas demonstrações de fluxo?

Executar da raiz: python data/audits/v16_2_20261030/conferir_ano_comparativo_v16_2.py
Critério de extensão aos fluxos: em todos os documentos do ano comparativo, DRE, DFC, DVA e DRA só no individual (o consolidado não
existia; o comparativo consolidado não apresentado é o próprio individual). Havendo os dois escopos, conta-se quantas contas diferem.
Saída: conferencia_ano_comparativo_v16_2.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
STATEMENTS = ["DRE", "DFC_MI", "DFC_MD", "DVA", "DRA"]
# entry document: (company, comparative window of the year-to-date flow block)
WINDOWS = {
    "60212": ("BR_CVM_005258", "2015-01-01", "2015-09-30"), "58482": ("BR_CVM_005258", "2015-01-01", "2015-06-30"),
    "67276": ("BR_CVM_022691", "2016-01-01", "2016-06-30"), "69260": ("BR_CVM_022691", "2016-01-01", "2016-09-30"),
    "72888": ("BR_CVM_022691", "2016-01-01", "2016-12-31"), "123456": ("BR_CVM_024929", "2021-01-01", "2021-12-31"),
    "99878": ("BR_CVM_025372", "2018-01-01", "2018-12-31"), "102392": ("BR_CVM_025500", "2019-01-01", "2019-12-31"),
    "124603": ("BR_CVM_025704", "2021-01-01", "2021-12-31"),
    # the new entry (Raia ITR 1T16) and the TIM 2021 interim documents, for the record
    "55338": ("BR_CVM_005258", "2015-01-01", "2015-03-31"),
    "123456_9m21": ("BR_CVM_024929", "2021-01-01", "2021-09-30"), "123456_6m21": ("BR_CVM_024929", "2021-01-01", "2021-06-30"),
    "123456_3m21": ("BR_CVM_024929", "2021-01-01", "2021-03-31"),
}


def released(companies):
    parts = []
    for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
        lf = pl.scan_parquet(path)
        if not {"canonical_id", "exercise_order", "account_code"} <= set(lf.collect_schema().names()):
            continue
        parts.append(lf.filter(pl.col("company_id").is_in(companies) & (pl.col("exercise_order") == "ÚLTIMO") & pl.col("statement_type").is_in(STATEMENTS))
                     .select("canonical_id", "company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated",
                             "start_date", "end_date", "analytic_value").collect()
                     .with_columns(pl.col("document_id").cast(pl.String), pl.col("start_date").cast(pl.String).str.slice(0, 10),
                                   pl.col("end_date").cast(pl.String).str.slice(0, 10), pl.col("analytic_value").cast(pl.Float64)))
    return pl.concat(parts, how="vertical_relaxed").unique("canonical_id")


def main():
    rows = released(sorted({c for c, _, _ in WINDOWS.values()}))
    res = {}
    for key, (company, start, end) in WINDOWS.items():
        x = rows.filter((pl.col("company_id") == company) & (pl.col("start_date") == start) & (pl.col("end_date") == end))
        docs = {}
        for (doc, version), g in sorted(x.group_by("document_id", "filing_version"), key=lambda t: t[0]):
            sts = {}
            for (st,), h in sorted(g.group_by("statement_type"), key=lambda t: t[0]):
                cons, ind = h.filter(pl.col("consolidated")), h.filter(~pl.col("consolidated"))
                if cons.is_empty() or cons["analytic_value"].abs().sum() == 0:
                    sts[st] = "so_individual"
                    continue
                j = cons.select("account_code", pl.col("analytic_value").alias("c")).join(
                    ind.select("account_code", pl.col("analytic_value").alias("i")), on="account_code", how="full", coalesce=True)
                d = j.filter((pl.col("c").fill_null(0) - pl.col("i").fill_null(0)).abs() > 0)
                totals = d.filter(pl.col("account_code").is_in(["6.01", "6.02", "6.03", "6.05"])).height
                sts[st] = {"dois_escopos": True, "contas": j.height, "contas_diferentes": d.height, "totais_do_dfc_diferentes": totals}
            docs[f"{doc}|v{version}"] = sts
        only_individual = bool(docs) and all(v == "so_individual" for sts in docs.values() for v in sts.values())
        res[key] = {"companhia": company, "janela": f"{start}..{end}", "documentos": docs,
                    "veredito": "so_individual" if only_individual else ("sem_documento" if not docs else "dois_escopos")}
    (OUT / "conferencia_ano_comparativo_v16_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v["veredito"] for k, v in res.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
