"""Bloco 4: a safra real inteira, com 429 companhias, contra a v17. A rodada não reproduz a v17 por inteiro, e aqui cada diferença sai com a causa.

Executar da raiz, depois de `atualizar rodar safra_inteira` e `atualizar comparar safra_inteira`: python data/audits/atualizacao_20261031/conferir_safra_inteira.py
A safra lê só os ZIPs da CVM, que guardam a última versão de cada documento. A v17 tem ainda 10 versões 1 de pacotes do RAD, baixadas antes de a versão 2 substituí-las.
A célula aqui é valor, situação e origem: data de conhecimento, documento, versão, data do resultado e documentos componentes.
Aprovação:
1. Toda diferença está numa companhia desses 10 documentos.
2. Tirados os 10 documentos das candidatas da v17, as linhas das 10 companhias são iguais às da safra nos seis estágios, em todas as colunas que os dois arquivos têm. O motor recebe a mesma
   coisa, então não há outra causa. Até 03/11/2026 esta conferência comparava só 8 colunas (COMPARED_ROWS); conferencia_safra_inteira.json é dessa versão, e a rodada safra_inteira já foi
   apagada, então a comparação com todas as colunas não foi refeita.
Saída: conferencia_safra_inteira.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.live import update

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V17 = ROOT / "data/audits/v17_20261030"
LABEL = "safra_inteira"
KEY = ["company_id", "reference_date", "variable"]
STAGES = ("basic", "legacy", "current")
ROW_KEY = "canonical_id"
CAUSES = {
    "BR_CVM_024260": "Smart Fit, PIT. Na versão 1 (160180, 05/08/2026) a companhia repetiu no consolidado a receita individual do trimestre, R$ 702,8 mi, e a versão 2 (160235, 06/08/2026) corrigiu para R$ 2.177,1 mi. A v17 lê a versão 1; a safra só vê a 2.",
    "BR_CVM_021636": "Renova, reapresentado. A versão 1 (160648) é de 13/08/2026 e a versão 2 (161125), de 28/08/2026, depois do corte de 24/08/2026 que esta prova fixou para comparar com a v17. Sem a versão 1, o 2T26 fica fora do corte. Numa safra real, o corte é a data do download.",
    "as 10 companhias": "No PIT, a referência 2026-06-30 passa a vir da versão 2, com first_version_missing verdadeiro, e a data de conhecimento anda em 9 das 10 companhias, de 1 a 15 dias. Fora a Smart Fit, nenhum valor muda.",
}


def rad_documents() -> pl.DataFrame:
    documents = pl.read_parquet(ROOT / update.DOCUMENTS)
    late = documents.filter(pl.col("filing_date").cast(pl.String).str.slice(0, 10) > "2026-07-31").with_columns(pl.col("source_file").list.first().alias("arquivo"))
    return late.filter(~(pl.col("arquivo").str.ends_with(".zip") & pl.col("arquivo").str.contains("cia_aberta"))).select("company_id", "document_id", "document_key", "filing_date")


def differences(run, variant: str) -> pl.DataFrame:
    old, new = run.base / variant / "reintegrado/analytical_long.parquet", run.work / variant / "reintegrado/analytical_long.parquet"
    companies = pl.scan_parquet(new).select("company_id").unique().collect()["company_id"].sort().to_list()
    parts = []
    for start in range(0, len(companies), 60):
        part = companies[start:start + 60]
        joined = update._read_cells(old, part).join(update._read_cells(new, part), on=KEY, how="full", suffix="@novo", coalesce=True, nulls_equal=True, validate="1:1")
        parts.append(joined.filter(pl.any_horizontal(~pl.col(c).eq_missing(pl.col(f"{c}@novo")) for c in ("value", "status", *update.ORIGIN))))
    return pl.concat(parts)


def same_inputs(run, rad: pl.DataFrame) -> dict:
    """V17 sem os 10 documentos contra a safra, nas 10 companhias e nos seis estágios."""
    companies, removed = rad["company_id"].to_list(), rad["document_id"].to_list()
    report = {}
    for stage in STAGES:
        for suffix in ("", "_reapresentado"):
            name = f"{stage}_candidate_accounts_v17{suffix}.parquet"
            scans = [pl.scan_parquet(folder / name) for folder in (V17, run.work / "insumos")]
            shared = [c for c in scans[0].collect_schema().names() if c in set(scans[1].collect_schema().names())]
            frames = [s.filter(pl.col("company_id").is_in(companies)).select(shared).with_columns(pl.col(c).cast(pl.String) for c in shared if c != ROW_KEY).collect() for s in scans]
            before = frames[0].filter(~pl.col("document_id").is_in(removed))
            both = before.join(frames[1], on=ROW_KEY, suffix="@safra")
            changed = {c: both.filter(~pl.col(c).eq_missing(pl.col(f"{c}@safra"))).height for c in shared if c != ROW_KEY}
            report[name] = {"v17": frames[0].height, "v17_sem_rad": before.height, "safra": frames[1].height, "colunas": len(shared), "so_v17": before.join(frames[1], on=ROW_KEY, how="anti").height,
                            "so_safra": frames[1].join(before, on=ROW_KEY, how="anti").height, "colunas_diferentes": {c: n for c, n in changed.items() if n}}
    return report


def scale_of_correction(rad: pl.DataFrame) -> list:
    """Receita da primeira versão contra a segunda, nas linhas consolidadas e individuais da 024260: mostra o que a segunda versão corrigiu."""
    name = "current_candidate_accounts_v17.parquet"
    rows = pl.scan_parquet(V17 / name).filter((pl.col("company_id") == "BR_CVM_024260") & pl.col("document_id").is_in(["160180", "160235"]) & (pl.col("account_code") == "3.01") & (pl.col("start_date") == "2026-04-01"))
    return rows.select("document_id", "consolidated", "start_date", "end_date", pl.col("analytic_value").cast(pl.Float64)).unique().sort("document_id", "consolidated").collect().to_dicts()


def main():
    run = update.Run(LABEL, ROOT)
    rad = rad_documents()
    report = {"documentos_rad": rad.to_dicts(), "variantes": {}, "comparacao": json.loads((run.work / "comparacao_v17.json").read_text("utf8")), "reescrita": None}
    companies = set(rad["company_id"].to_list())
    outside = 0
    for variant in update.VARIANTS:
        found = differences(run, variant)
        changed = (~pl.col("value").eq_missing(pl.col("value@novo"))).sum().alias("valores")
        status = (~pl.col("status").eq_missing(pl.col("status@novo"))).sum().alias("situacoes")
        groups = found.group_by("company_id", "reference_date").agg(pl.len().alias("celulas"), changed, status, pl.col("knowledge_date").first().alias("conhecida_v17"), pl.col("knowledge_date@novo").first().alias("conhecida_safra")).sort("company_id", "reference_date")
        report["variantes"][variant] = {"celulas": found.height, "por_companhia_e_data": groups.to_dicts()}
        outside += found.filter(~pl.col("company_id").is_in(list(companies))).height
    report["fora_dos_documentos_rad"] = outside
    report["entradas_sem_os_10_documentos"] = same_inputs(run, rad)
    report["receita_2t26_024260"] = scale_of_correction(rad)
    report["causas"] = CAUSES
    report["reescrita"] = json.loads((run.work / "gate_pit_no_rewrite.json").read_text("utf8"))
    report["tudo_ok"] = not outside and report["reescrita"]["ok"] and all(not (v["so_v17"] or v["so_safra"] or v["colunas_diferentes"]) for v in report["entradas_sem_os_10_documentos"].values())
    (O / "conferencia_safra_inteira.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("comparacao", "documentos_rad")}, ensure_ascii=False, indent=1, default=str)[:6000], flush=True)


if __name__ == "__main__":
    main()
