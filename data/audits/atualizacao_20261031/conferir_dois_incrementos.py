"""Bloco 4: dois incrementos seguidos dão o mesmo que a v17, e quanto custa cada um.

Executar da raiz, com PYTHONPATH=., depois de `atualizar comparar` e `atualizar reescrita` nas duas rodadas: python data/audits/atualizacao_20261031/conferir_dois_incrementos.py
Do estado até 2026-07-31 ao corte de 2026-08-14 (meio_0814, 267 companhias mudam) e dali às entradas da v17 (replay_final, 11 companhias mudam). A célula aqui é valor, situação e origem.
Aprovação:
1. O fim da cadeia é igual à v17 em todas as células.
2. No estado intermediário, toda diferença contra a v17 está numa companhia com documento retido.
3. pit_no_rewrite limpo nos dois passos.
Saída: conferencia_dois_incrementos.json.
"""
import json
import re
from datetime import datetime
from pathlib import Path

import polars as pl

from marketdata.live import update

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
MID, FINAL = "meio_0814", "replay_final"
UNTIL = "2026-08-14"
KEY = ["company_id", "reference_date", "variable"]


def step_seconds(run: update.Run) -> dict:
    """Duration of each step, from the end of the one before. The first starts with the job."""
    job = Path((run.work / "job.txt").read_text("utf8"))
    log = (job / "log.txt").read_text("utf8")
    stamps = re.findall(r"^\[(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\]", log, flags=re.M)
    start, end = (datetime.fromisoformat(s) for s in (stamps[0], stamps[-1]))
    steps = {}
    previous = start
    for path in sorted(run.work.glob("*.t1.log"), key=lambda p: p.stat().st_mtime):
        moment = datetime.fromtimestamp(path.stat().st_mtime)
        steps[path.name.removesuffix(".t1.log")] = round((moment - previous).total_seconds())
        previous = moment
    return {"reaproveitamento": json.loads(log.splitlines()[1]), "total_segundos": round((end - start).total_seconds()), "etapas_segundos": steps}


def by_company(run: update.Run, variant: str) -> pl.DataFrame:
    """Differences against v17 per company, including cells on one side only."""
    new_path = run.work / variant / "reintegrado/analytical_long.parquet"
    old_path = run.base / variant / "reintegrado/analytical_long.parquet"
    companies = pl.scan_parquet(new_path).select("company_id").unique().collect()["company_id"].sort().to_list()
    frames = []
    for start in range(0, len(companies), update.COMPARE_BATCH):
        part = companies[start:start + update.COMPARE_BATCH]
        old, new = update._read_cells(old_path, part), update._read_cells(new_path, part)
        joined = old.join(new, on=KEY, how="full", suffix="@novo", coalesce=True, nulls_equal=True, validate="1:1")
        unpaired = pl.concat([old.join(new, on=KEY, how="anti", nulls_equal=True).select("company_id"), new.join(old, on=KEY, how="anti", nulls_equal=True).select("company_id")]).group_by("company_id").len(name="sem_par")
        counts = joined.group_by("company_id").agg(
            pl.len().alias("celulas"),
            (~pl.col("value").eq_missing(pl.col("value@novo"))).sum().alias("valores"),
            (~pl.col("status").eq_missing(pl.col("status@novo"))).sum().alias("situacoes"),
            pl.any_horizontal(~pl.col(c).eq_missing(pl.col(f"{c}@novo")) for c in update.ORIGIN).sum().alias("origens"),
        )
        frames.append(counts.join(unpaired, on="company_id", how="left").with_columns(pl.col("sem_par").fill_null(0)))
    return pl.concat(frames).sort("company_id")


def main():
    mid, final = update.Run(MID, ROOT), update.Run(FINAL, ROOT)
    held = update.held_documents(mid, UNTIL)
    documents = pl.read_parquet(ROOT / update.DOCUMENTS, columns=["company_id", "document_id", "filing_date"]).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_date").cast(pl.String).str.slice(0, 10))
    held_rows = documents.filter(pl.col("document_id").is_in(held)).sort("filing_date", "document_id")
    companies = held_rows["company_id"].unique().sort().to_list()
    report = {"corte_intermediario": UNTIL, "documentos_retidos": held_rows.to_dicts(), "companhias_retidas": companies, "estado_intermediario": {}}
    outside = 0
    for variant in update.VARIANTS:
        found = by_company(mid, variant)
        differs = pl.col("valores") + pl.col("situacoes") + pl.col("origens") + pl.col("sem_par") > 0
        beyond = found.filter(~pl.col("company_id").is_in(companies))
        outside += beyond.filter(differs).height
        report["estado_intermediario"][variant] = {"celulas_fora": beyond["celulas"].sum(), "companhias_fora": beyond.height, "companhias_fora_com_diferenca": beyond.filter(differs).height, "por_companhia_retida": found.filter(pl.col("company_id").is_in(companies)).to_dicts()}
    report["comparacao_final"] = json.loads((final.work / "comparacao_v17.json").read_text("utf8"))
    report["reescrita"] = {label: json.loads((update.Run(label, ROOT).work / "gate_pit_no_rewrite.json").read_text("utf8")) for label in (MID, FINAL)}
    report["tempo"] = {label: step_seconds(update.Run(label, ROOT)) for label in (MID, FINAL)}
    report["tudo_ok"] = report["comparacao_final"]["identicas"] and not outside and all(v["ok"] for v in report["reescrita"].values())
    (O / "conferencia_dois_incrementos.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k in ("tempo", "tudo_ok")}, ensure_ascii=False, indent=1), flush=True)


if __name__ == "__main__":
    main()
