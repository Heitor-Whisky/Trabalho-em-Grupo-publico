"""Bloco 2 do plano de atualização: a ingestão reproduz a v17 nos documentos entregues depois do corte?

Executar da raiz: python data/audits/atualizacao_20261031/conferir_ingestao.py [pit] [reapresentado]
Retira das candidatas v17 os documentos entregues depois de CUT, refaz esses documentos a partir dos ZIPs da CVM com marketdata.live.ingest e compara linha a linha, nos três estágios, e os controles contábeis.
Os documentos que vieram de pacotes do RAD ficam fora: a atualização lê os ZIPs, e versões originais do RAD foram uma coleta à parte.
Saída: conferencia_ingestao.json. Trabalho em C:/motor_execucoes/ingestao_20261031.
"""
import json
import shutil
import sys
from pathlib import Path

import polars as pl

from marketdata.live import ingest

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
WORK = Path("C:/motor_execucoes/ingestao_20261031")
CUT = "2026-07-31"
DOCUMENTS = ROOT / "data/audits/v16_20261028/documents_v16.parquet"
CONFIGS = {"pit": ROOT / "data/audits/v17_20261030/configs/run_pit_v17.json", "reapresentado": ROOT / "data/audits/v17_20261030/configs/run_restated_v17.json"}
V17 = ROOT / "data/audits/v17_20261030"
RAW = [ROOT / "data/research/round3/raw", ROOT / "data/raw/cvm/dfp", ROOT / "data/raw/cvm/itr"]


def held_documents():
    frame = pl.read_parquet(DOCUMENTS).with_columns(pl.col("filing_date").cast(pl.String).str.slice(0, 10).alias("entrega"), pl.col("source_file").list.first().alias("arquivo"))
    held = frame.filter(pl.col("entrega") > CUT)
    from_zip = held.filter(pl.col("arquivo").str.ends_with(".zip") & pl.col("arquivo").str.contains("cia_aberta"))
    return held, from_zip


def archives(from_zip):
    tasks = []
    for name in sorted(from_zip["arquivo"].unique().to_list()):
        file = Path(name).name
        kind, year = file.split("_")[0], int(file.split("_")[-1].removesuffix(".zip"))
        tasks.append((kind, year, next(f / file for f in RAW if (f / file).exists())))
    return tasks


def released(from_zip, targets):
    reference = ingest.load_reference(ROOT, targets)
    frames = {}
    wanted = from_zip["document_id"].unique().to_list()
    for kind, year, path in archives(from_zip):
        canonical = ingest.treat(path, kind, year, reference, f"{year}-01-01", f"{year}-12-31")
        part = canonical.filter(pl.col("document_id").cast(pl.String).is_in(wanted))
        frames[f"{kind}_{year}"] = part
        print(kind, year, canonical.height, part.height, flush=True)
    return frames


def compare(new, old_path, wanted, label):
    old = pl.scan_parquet(old_path).filter(pl.col("document_id").cast(pl.String).is_in(wanted)).collect()
    new = new.filter(pl.col("document_id").cast(pl.String).is_in(wanted)).select(old.columns)
    only_old, only_new = old.join(new, on="canonical_id", how="anti"), new.join(old, on="canonical_id", how="anti")
    both = old.join(new, on="canonical_id", suffix="@novo")
    changed = {}
    for column in old.columns:
        if column == "canonical_id":
            continue
        differs = both.filter(~pl.col(column).eq_missing(pl.col(column + "@novo"))).height
        if differs:
            changed[column] = differs
    result = {"v17": old.height, "refeitas": new.height, "so_v17": only_old.height, "so_refeitas": only_new.height, "colunas_diferentes": changed,
              "contas_so_v17": dict(only_old.group_by("account_code").len().sort("len", descending=True).head(6).iter_rows()), "contas_so_refeitas": dict(only_new.group_by("account_code").len().sort("len", descending=True).head(6).iter_rows())}
    result["identicas"] = not (result["so_v17"] or result["so_refeitas"] or changed)
    print(label, json.dumps(result, ensure_ascii=False), flush=True)
    return result


def controls(frames):
    """The reviewed rows of the held documents, redone with the catalog v8, against the controls of the v17. The file has no document column: rows meet by canonical_id, and it holds only part of a document."""
    old = pl.read_parquet(V17 / "account_controls_reviewed_v12.parquet")
    catalog = json.loads((V17 / "documentary_control_rules_v8.json").read_text("utf8"))
    basic = json.loads((V17 / "basic_config_v17.json").read_text("utf8"))
    allowance = json.loads((V17 / "policy_B_v17.json").read_text("utf8"))["comparison_allowance"]
    frame = pl.concat(frames.values(), how="diagonal_relaxed").with_columns(pl.col("document_id").cast(pl.String))
    new = ingest.accounting_controls(frame, catalog, basic, allowance).select(old.columns).cast(old.schema)
    both = new.join(old, on="canonical_id", suffix="@v17")
    changed = {c: both.filter(~pl.col(c).eq_missing(pl.col(c + "@v17"))).height for c in old.columns if c != "canonical_id"}
    changed = {c: n for c, n in changed.items() if n}
    extra = new.join(old, on="canonical_id", how="anti")
    result = {"refeitas": new.height, "na_v17": both.height, "fora_do_arquivo_v17": extra.height, "fora_com_tratamento": extra.filter(pl.col("treatment_timeline").is_not_null() & (pl.col("treatment_timeline") != "[]")).height,
              "colunas_diferentes": changed, "identicas": both.height > 0 and not changed}
    print("controles", json.dumps(result, ensure_ascii=False), flush=True)
    return result


def main():
    runs = [a for a in sys.argv[1:] if a in CONFIGS] or ["pit"]
    held, from_zip = held_documents()
    targets = set(pl.read_parquet(ROOT / ingest.SELECTION)["company_id"].to_list())
    report = {"corte": CUT, "documentos_retidos": held.height, "dos_zips": from_zip.height, "companhias": from_zip["company_id"].n_unique(), "do_rad": held.height - from_zip.height, "etapas": {}}
    if WORK.exists():
        shutil.rmtree(WORK)
    frames = released(from_zip, targets)
    folder = ingest.write_release_folder(WORK / "liberado", frames, ROOT)
    minority = ingest.minority_rows(list(frames.values()))
    wanted = from_zip["document_id"].unique().to_list()
    for run in runs:
        config = json.loads(CONFIGS[run].read_text("utf8"))
        for stage in config["stages"]:
            accounts, documents = ingest.project(folder, stage, WORK / "projecao" / run)
            report["etapas"][f"{run}_{stage['name']}"] = compare(ingest.with_minority(accounts, minority), stage["accounts"], wanted, f"{run} {stage['name']}")
    report["controles"] = controls(frames)
    report["tudo_ok"] = all(v["identicas"] for v in report["etapas"].values()) and report["controles"]["identicas"]
    (O / "conferencia_ingestao.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k != "etapas"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
