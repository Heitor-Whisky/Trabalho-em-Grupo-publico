"""The incremental run: a company whose inputs did not change takes its partitions from an earlier run, and the engine recalculates only the others.

derived_regeneration.py, analytical_export.py and reintegrate_panel.py are not edited and their signature logic is not repeated. All three hand their per-company work to
bounded_pool.run_bounded, which they import when they call it. This module replaces that function in the process of one step: for an unchanged company it links the earlier file and returns the receipt the
step expects, and it passes every other task to the real function. Each company's work reads only its own accounts and documents, so an unchanged company gives the same partition.

Anything shared by all companies (dictionary, policies, catalog, contracts, code) is out of this path: when the shared signature differs, update.py refuses and asks for a full run. The restated cutoff of a new
vintage is the one exception: it moves every restated row and no first-reported cell, so the restated steps run whole and the first-reported ones still reuse. Two results are not per company
although they look so, and each has its own check that falls back to the real function: the integration receives renames and a schema built from all companies, and the reintegration trusts only a source file
with the sha256 the earlier run read.
"""
import argparse
import contextlib
import hashlib
import json
import os
import re
import runpy
import shutil
import sys
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.services import analytical_export, bounded_pool
from marketdata.utils.code_identity import code_identity
from marketdata.utils.files import compute_file_sha256

COMPANY_SIGNATURES = "assinaturas_companhias.parquet"
SHARED_SIGNATURE = "assinatura_compartilhada.json"
CODE_MODULES = ("marketdata.services.derived_regeneration", "marketdata.services.reintegrate_panel", "marketdata.services.panel_release")
PER_COMPANY_KEYS = {"output", "input", "accounts", "documents", "account_controls", "preserve_from", "source_partitions", "partitions"}
SHARED_FILES = (".json", ".csv", ".parquet")
RESTATED_CUTOFF_KEY = "snapshot_cutoff"
# the restated copy of a contract in the run folder (update.RESTATED_SUFFIX) counts as the contract itself: what it holds is compared apart, per company
# (update._guard_companies), so a run before the copies and one after them share a signature
RESTATED_CONTRACT = r"(dependency_contract_[a-z0-9_]+?)_reapresentado\.json$"
RESTATED_CUTOFF = "corte_reapresentado"


def link(source: Path, target: Path) -> None:
    """A hard link, or a copy across volumes. The engine replaces files and never writes into one, so sharing is safe and a run costs only what changed."""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


class _Shape(Exception):
    """Carries what the engine was about to hand to the companies."""


def integration_shape(regeneration: Path) -> Optional[tuple]:
    """The renames and the schema a finished regeneration gave its companies. Both come from all companies together, so a new variable anywhere can change them. They are asked of the engine itself, which stops
    when it hands out the tasks, before writing any file. None when that run did not integrate from company files."""
    integration = json.loads((regeneration / "execution_identity.json").read_text("utf8"))["config"]["integration"]
    if not (integration.get("company_partitions_input") and integration.get("dependency_contract")):
        return None
    stages = {"current": integration["current"], **integration["additional"]}

    def stop(pool, function, tasks, *rest):
        raise _Shape(tasks[0][2], {name: str(kind) for name, kind in tasks[0][3].items()})

    previous = {label: regeneration / name / "full_fundamentals.parquet" for label, name in integration["additional"].items()}
    real, bounded_pool.run_bounded = bounded_pool.run_bounded, stop
    try:
        analytical_export.integrate_analytical(regeneration / integration["current"] / "full_fundamentals.parquet", previous, regeneration / "analytical_long.parquet", regeneration / "analytical_wide.parquet",
                                               integration["dependency_contract"], workers=2, executor=lambda max_workers: contextlib.nullcontext(),
                                               company_sources={label: regeneration / name / "companies" for label, name in stages.items()})
    except _Shape as shape:
        return shape.args
    finally:
        bounded_pool.run_bounded = real
    raise RuntimeError("a integração não chegou a distribuir as companhias")


class Reuse:
    """Results of the unchanged companies, from the folders of an earlier run: <earlier>/regeneracao and <earlier>/reintegrado."""

    def __init__(self, earlier: Path, unchanged: set):
        self.regeneration, self.reintegration = Path(earlier) / "regeneracao", Path(earlier) / "reintegrado"
        self.unchanged = unchanged
        self.linked = 0
        self._shape_matches = None
        self._recipes = None
        self._read = None

    def _same_shape(self, renames: dict, schema: dict) -> bool:
        if self._shape_matches is None:
            self._shape_matches = integration_shape(self.regeneration) == (renames, {name: str(kind) for name, kind in schema.items()})
            if not self._shape_matches:
                print("integração: renomeações ou colunas mudaram, todas as companhias serão recalculadas nesta etapa", flush=True)
        return self._shape_matches

    def _read_by_earlier_run(self) -> dict:
        if self._read is None:
            self._read = {Path(path).name: sha for path, sha in json.loads((self.reintegration / "manifest.json").read_text("utf8"))["inputs"].items()}
        return self._read

    def __call__(self, function, task):
        kind = getattr(self, "_" + function.__name__.strip("_"), None)
        return kind(task) if kind else None

    def _company_partition(self, task):
        company, destination, signature = task[4], Path(task[5]), task[6]
        if company not in self.unchanged:
            return None
        stage = destination.parent.parent.name
        link(self.regeneration / stage / "companies" / destination.name, destination)
        earlier = json.loads((self.regeneration / stage / "regeneration_checkpoints.json").read_text())[company]
        self.linked += 1
        return company, {**earlier, "signature": signature, "hash": compute_file_sha256(destination), "reused_from": str(self.regeneration)}

    def _integrate_company_from_parts(self, task):
        company, destination = task[1], Path(task[5])
        if company not in self.unchanged or not self._same_shape(task[2], task[3]):
            return None
        link(self.regeneration / "integration_partitions" / destination.name, destination)
        self.linked += 1
        if self._recipes is None:
            self._recipes = pl.read_parquet(self.regeneration / "integration_recipe_changes.parquet")
        return self._recipes.filter(pl.col("company_id") == company)

    def _one(self, task):
        source, output = Path(task[0]), Path(task[1])
        if source.stem not in self.unchanged or compute_file_sha256(source) != self._read_by_earlier_run().get(source.name):
            return None
        link(self.reintegration / "partitions" / output.name, output)
        earlier = json.loads((self.reintegration / "checkpoints.json").read_text("utf8"))["completed"][output.name]
        self.linked += 1
        return {**earlier, "path": str(output), "sha256": compute_file_sha256(output)}


def reusing(real, reuse: Reuse):
    """run_bounded with the unchanged companies answered at once."""

    def run_bounded(executor, function, tasks, weights=None, budget=None):
        pending, pending_weights = [], []
        for position, task in enumerate(tasks):
            result = reuse(function, task)
            if result is None:
                pending.append(task)
                pending_weights.append(weights[position] if weights is not None else 0.0)
            else:
                yield task, result
        yield from real(executor, function, pending, pending_weights if weights is not None else None, budget)

    return run_bounded


def company_signatures(files: dict) -> pl.DataFrame:
    """(company_id, fonte, assinatura) of each input: every row of the company counts, in any order."""
    parts = []
    for label, path in files.items():
        frame = pl.read_parquet(path)
        hashed = frame.select("company_id", pl.struct(sorted(frame.columns)).hash(seed=0).alias("linha"))
        parts.append(hashed.group_by("company_id").agg(pl.col("linha").sort().hash(seed=0).sum().cast(pl.String).alias("assinatura"), pl.len().alias("linhas")).with_columns(pl.lit(label).alias("fonte")))
    return pl.concat(parts).select("company_id", "fonte", "assinatura", "linhas").sort("company_id", "fonte")


def changed_companies(earlier: pl.DataFrame, current: pl.DataFrame) -> list:
    """Companies with any input that differs, is new or is gone."""
    joined = earlier.join(current, on=["company_id", "fonte"], how="full", suffix="@novo", coalesce=True)
    return joined.filter(~pl.col("assinatura").eq_missing(pl.col("assinatura@novo")))["company_id"].unique().sort().to_list()


def _shared_part(value, work: str, root: Path, files: set):
    """A configuration without the per-company inputs and with the run's own folder made neutral. The shared files it names go to ``files``."""
    if isinstance(value, dict):
        return {key: _shared_part(inner, work, root, files) for key, inner in value.items() if key not in PER_COMPANY_KEYS and key != RESTATED_CUTOFF_KEY}
    if isinstance(value, list):
        return [_shared_part(inner, work, root, files) for inner in value]
    if not isinstance(value, str):
        return value
    text = value.replace("\\", "/")
    if work in text:
        return re.sub(RESTATED_CONTRACT, r"\1.json", text.replace(work, "<rodada>"))
    if text.endswith(SHARED_FILES) and (root / text).exists():
        files.add(text)
    return text


def shared_signature(configs: list, root: Path = Path(".")) -> dict:
    """sha256 of what every company reads: each configuration whole, rules written inside it included, the files they name, and the code of the run. Per-company inputs and the run's own folder do not count.
    The restated cutoff stays apart: it goes into every restated row, so it decides over that variant alone, and the first-reported cells do not read it."""
    files, settings, cutoffs = set(), {}, set()
    work = str(Path(configs[0]).parent.parent).replace("\\", "/")
    for path in sorted(configs):
        config = json.loads(Path(path).read_text("utf8"))
        settings[Path(path).name] = _shared_part(config, work, Path(root), files)
        cutoffs.add(config.get(RESTATED_CUTOFF_KEY))
    text = json.dumps(settings, sort_keys=True, ensure_ascii=False)
    return {"arquivos": {name: compute_file_sha256(Path(root) / name) for name in sorted(files)}, "configuracoes": hashlib.sha256(text.encode()).hexdigest(), "codigo": {m: code_identity(m) for m in CODE_MODULES},
            RESTATED_CUTOFF: sorted(cutoffs - {None})}


def main(argv: Optional[list] = None) -> None:
    """One step of limited.py with reuse: python -m marketdata.live.incremental <limited.py> <earlier run folder> <unchanged.json> <step arguments...>"""
    parser = argparse.ArgumentParser()
    parser.add_argument("limitado", type=Path)
    parser.add_argument("anterior", type=Path)
    parser.add_argument("sem_mudanca", type=Path)
    args, step = parser.parse_known_args(argv)
    reuse = Reuse(args.anterior, set(json.loads(args.sem_mudanca.read_text("utf8"))))
    bounded_pool.run_bounded = reusing(bounded_pool.run_bounded, reuse)
    sys.argv = [str(args.limitado), *step]
    try:
        runpy.run_path(str(args.limitado), run_name="__main__")
    finally:
        print(f"partições reaproveitadas: {reuse.linked}", flush=True)


if __name__ == "__main__":
    main()
