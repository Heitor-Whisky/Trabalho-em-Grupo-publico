"""The accounting run as one command, in place of the scripts of each version (preparar_v17.py, rodar_v17.sh).

    python -m marketdata atualizar preparar <rotulo> [--ate 2026-07-31]
    python -m marketdata atualizar rodar <rotulo> [--piloto]
    python -m marketdata atualizar comparar <rotulo> [--piloto]

preparar writes the inputs and configurations of a run under C:/motor_execucoes/vivo_<rotulo>: the v17 configurations with their paths replaced, each replacement counted. --ate takes out the documents filed
after that date, which gives the state an update starts from: this is how the replay against v17 works. rodar runs the steps of the run in order, one heavy step at a time, with the memory watchdog of
executar_limitado.py, and resumes from the engine's checkpoints. comparar reads the final cells of the run against the v17 ones.

A row of the run's identity changes with any input, so a run always recalculates every company: the incremental path is in Block 4 of docs/pesquisa/PLANO_ATUALIZACAO.md.
"""
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import project_root

ENGINE_ROOT = Path("C:/motor_execucoes")
BASE = Path("data/audits/v17_20261030")
BASE_RUN = r"C:\motor_execucoes\v17_20261030"
BASE_PILOT = r"C:\motor_execucoes\v17_piloto"
DOCUMENTS = Path("data/audits/v16_20261028/documents_v16.parquet")
LIMITED = Path("data/audits/v10d_20261001/executar_limitado.py")
STAGES = ("basic", "legacy", "current")
VARIANTS = {"pit": "", "restated": "_reapresentado"}
RUN_CONFIGS = ["run_pit", "run_restated", "run_icpc09", "reintegrar_pit", "reintegrar_restated", "lacunas_pit", "lacunas_restated", "lacunas_pit_final"]
PILOT_CONFIGS = ["run_pit_piloto", "run_restated_piloto", "reintegrar_pit_piloto", "reintegrar_restated_piloto"]
STEPS = [("pit_regeneracao", "regenerar", "run_pit", 2), ("pit_reintegracao", "reintegrar", "reintegrar_pit", 4), ("pit_lacunas", "lacunas", "lacunas_pit", 0),
         ("restated_regeneracao", "regenerar", "run_restated", 2), ("restated_reintegracao", "reintegrar", "reintegrar_restated", 4), ("restated_lacunas", "lacunas", "lacunas_restated", 0),
         ("icpc09_regeneracao", "regenerar", "run_icpc09", 2), ("pit_lacunas_final", "lacunas", "lacunas_pit_final", 0)]
PILOT_STEPS = [("pit_regeneracao", "regenerar", "run_pit_piloto", 2), ("pit_reintegracao", "reintegrar", "reintegrar_pit_piloto", 4),
               ("restated_regeneracao", "regenerar", "run_restated_piloto", 2), ("restated_reintegracao", "reintegrar", "reintegrar_restated_piloto", 4)]
MEMORY_FLOORS = {"regenerar": 4, "reintegrar": 2}
RETRIES = 15
MIN_FREE_GB = 52  # a run writes about 27 GB, and the plan keeps 25 GB free
COMPARED = ["company_id", "reference_date", "variable", "value", "status"]
COMPARE_BATCH = 40


@dataclass(frozen=True)
class Run:
    label: str
    root: Path

    @property
    def work(self) -> Path:
        return ENGINE_ROOT / f"vivo_{self.label}"

    @property
    def configs(self) -> Path:
        return self.work / "configs"

    @property
    def base(self) -> Path:
        return self.root / BASE

    def config(self, name: str) -> Path:
        return self.configs / f"{name}.json"


def replace_paths(value, table: dict, used: dict):
    """A copy of a JSON value with every string that holds a key of ``table`` rewritten, and the count of each replacement."""
    if isinstance(value, dict):
        return {k: replace_paths(v, table, used) for k, v in value.items()}
    if isinstance(value, list):
        return [replace_paths(v, table, used) for v in value]
    if isinstance(value, str):
        for old, new in table.items():
            if old in value:
                used[old] = used.get(old, 0) + 1
                value = value.replace(old, new)
    return value


def held_documents(run: Run, until: str) -> list:
    documents = pl.read_parquet(run.root / DOCUMENTS, columns=["document_id", "filing_date"])
    return documents.filter(pl.col("filing_date").cast(pl.String).str.slice(0, 10) > until)["document_id"].cast(pl.String).unique().sort().to_list()


def _write_without(source: Path, target: Path, column: str, values: list) -> dict:
    frame = pl.read_parquet(source)
    kept = frame.filter(~pl.col(column).cast(pl.String).is_in(values))
    kept.write_parquet(target, compression="zstd")
    return {"antes": frame.height, "depois": kept.height}


def prepare(label: str, until: Optional[str] = None, root: Optional[Path] = None) -> dict:
    """Inputs and configurations of a run. Without ``until`` the inputs are those of v17 and only the output changes."""
    run = Run(label, Path(root or project_root()))
    if run.work.exists():
        raise FileExistsError(f"a rodada já existe: {run.work}")
    free = shutil.disk_usage(ENGINE_ROOT.anchor).free / 1e9
    if free < MIN_FREE_GB:
        raise RuntimeError(f"{free:.0f} GB livres: a rodada pede {MIN_FREE_GB} GB")
    inputs = run.work / "insumos"
    inputs.mkdir(parents=True)
    run.configs.mkdir()
    table = {BASE_RUN: str(run.work), BASE_PILOT: str(run.work / "piloto")}
    receipt = {"rotulo": label, "ate": until, "linhas": {}}
    if until:
        held = held_documents(run, until)
        receipt["documentos_retirados"] = len(held)
        for variant, suffix in VARIANTS.items():
            for stage in STAGES:
                name = f"{stage}_candidate_accounts_v17{suffix}.parquet"
                receipt["linhas"][f"{variant}_{stage}"] = _write_without(run.base / name, inputs / name, "document_id", held)
                table[str(run.base / name)] = str(inputs / name)
        target = inputs / DOCUMENTS.name
        receipt["linhas"]["documentos"] = _write_without(run.root / DOCUMENTS, target, "document_id", held)
        table[str(run.root / DOCUMENTS)] = str(target)
    stage_names = [f"{s}_config_v17{x}.json" for s in STAGES for x in VARIANTS.values()] + ["individual_config_icpc09_v17.json"]
    used = {}
    for name in stage_names:
        target = run.configs / name
        target.write_text(json.dumps(replace_paths(json.loads((run.base / name).read_text("utf8")), table, used), ensure_ascii=False, indent=1), encoding="utf8")
        table_key = str(run.base / name)
        table.setdefault(table_key, str(target))
    for name in RUN_CONFIGS + PILOT_CONFIGS:
        source = run.base / "configs" / ("lacunas_pit_v17_final.json" if name == "lacunas_pit_final" else f"{name}_v17.json")
        run.config(name).write_text(json.dumps(replace_paths(json.loads(source.read_text("utf8")), table, used), ensure_ascii=False, indent=1), encoding="utf8")
    receipt["trocas"] = {k.rsplit("\\", 1)[-1]: v for k, v in used.items()}
    if not used.get(BASE_RUN):
        raise ValueError("nenhuma configuração apontava para a saída da v17")
    (run.work / "preparo.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf8")
    return receipt


def _command(run: Run, kind: str, config: str, workers: int, log: Path, step: str) -> list:
    python = sys.executable
    if kind == "lacunas":
        output = run.work / {"pit_lacunas": "pit/lacunas", "restated_lacunas": "restated/lacunas", "pit_lacunas_final": "pit/lacunas_final"}[step]
        return [python, "-m", "marketdata", "audit-gaps", str(run.config(config)), str(output)]
    return [python, str(run.root / LIMITED), kind, str(run.config(config)), "--workers", str(workers), "--piso", str(MEMORY_FLOORS[kind]), "--log", str(log)]


def execute(label: str, pilot: bool = False, root: Optional[Path] = None) -> None:
    """The steps in order. A step interrupted by the memory watchdog is run again and resumes from the checkpoints; any other failure stops the run."""
    run = Run(label, Path(root or project_root()))
    log = run.work / "memoria.log"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1"}
    env.pop("PYTHONPATH", None)
    for step, kind, config, workers in (PILOT_STEPS if pilot else STEPS):
        for attempt in range(1, RETRIES + 1):
            print(f"== {step} tentativa {attempt}", flush=True)
            output = run.work / f"{step}.t{attempt}.log"
            with output.open("w", encoding="utf8") as stream:
                code = subprocess.run(_command(run, kind, config, workers, log, step), cwd=run.root, env=env, stdout=stream, stderr=subprocess.STDOUT).returncode
            if code == 0:
                print(f"== {step} concluída", flush=True)
                break
            if "interrompendo" not in output.read_text("utf8", errors="replace"):
                raise RuntimeError(f"{step} falhou: veja {output}")
        else:
            raise RuntimeError(f"{step}: desisti depois de {RETRIES} tentativas")


def _read_cells(path: Path, companies: list) -> pl.DataFrame:
    return pl.scan_parquet(path).select(COMPARED).filter(pl.col("company_id").is_in(companies)).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).collect()


def _compare_batch(old: pl.DataFrame, new: pl.DataFrame) -> dict:
    key = ["company_id", "reference_date", "variable"]
    joined = old.join(new, on=key, how="full", suffix="@novo", coalesce=True, nulls_equal=True, validate="1:1")
    only_new = old.join(new, on=key, how="anti", nulls_equal=True).height + new.join(old, on=key, how="anti", nulls_equal=True).height
    changed = joined.filter(~pl.col("value").eq_missing(pl.col("value@novo")))
    return {"v17": old.height, "rodada": new.height, "sem_par": only_new, "valores": changed.height, "situacoes": joined.filter(~pl.col("status").eq_missing(pl.col("status@novo"))).height,
            "exemplos": changed.select(*key, "value", "value@novo").head(3).rows()}


def compare(label: str, pilot: bool = False, root: Optional[Path] = None) -> dict:
    """Final cells of the run against the v17 ones, cell by cell, in the companies of the run, by batches of companies: a comparison of the whole panel at once has reached 19 GB."""
    run = Run(label, Path(root or project_root()))
    report = {}
    for variant in VARIANTS:
        path = (run.work / "piloto" if pilot else run.work) / variant / "reintegrado/analytical_long.parquet"
        companies = pl.scan_parquet(path).select("company_id").unique().collect()["company_id"].sort().to_list()
        total = {"companhias": len(companies), "celulas_v17": 0, "celulas_rodada": 0, "sem_par": 0, "valores_diferentes": 0, "situacoes_diferentes": 0, "exemplos": []}
        for start in range(0, len(companies), COMPARE_BATCH):
            part = companies[start:start + COMPARE_BATCH]
            batch = _compare_batch(_read_cells(run.base / variant / "reintegrado/analytical_long.parquet", part), _read_cells(path, part))
            total["celulas_v17"] += batch["v17"]
            total["celulas_rodada"] += batch["rodada"]
            total["sem_par"] += batch["sem_par"]
            total["valores_diferentes"] += batch["valores"]
            total["situacoes_diferentes"] += batch["situacoes"]
            total["exemplos"] = (total["exemplos"] + batch["exemplos"])[:6]
        report[variant] = total
        print(variant, json.dumps({k: v for k, v in total.items() if k != "exemplos"}), flush=True)
    report["identicas"] = all(not (v["valores_diferentes"] or v["situacoes_diferentes"] or v["sem_par"]) for k, v in report.items() if k in VARIANTS)
    (run.work / ("comparacao_piloto_v17.json" if pilot else "comparacao_v17.json")).write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    return report


def run(args) -> None:
    if args.acao == "preparar":
        print(json.dumps(prepare(args.rotulo, args.ate), ensure_ascii=False, indent=1))
    elif args.acao == "rodar":
        execute(args.rotulo, args.piloto)
    else:
        print(json.dumps(compare(args.rotulo, args.piloto), ensure_ascii=False, indent=1, default=str))
