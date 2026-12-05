"""A dated vintage becomes the inputs of a run: new documents are found by the indexes, and only their rows are appended to the inputs of the earlier run.

Accumulative: a row enters and never leaves. A document CVM no longer publishes stays, and a new version does not erase the old one, because the vintages are the only record of what was known.
What this module does is what preparar_v16.py and preparar_v17.py did by hand for each version: the same order of steps, the same appends, with marketdata.live.ingest doing the work.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.live import download, ingest
from marketdata.utils.files import atomic_write_parquet, compute_file_sha256

CATALOG = Path("data/audits/v17_20261030/documentary_control_rules_v8.json")
LIVE_RULES = Path("data/live/regras_curadas.json")  # rules the researcher approved reading the curation queue of a live update; the v17 catalog never changes
REGISTRATION_YEARS = 4  # a CVM registration brings the statements of at most the three fiscal years before it


def release_catalog(root: Path) -> dict:
    """The v17 catalog plus the curated rules of the live updates. They only reach the rows of new documents, as every rule of the catalog does here. A rule id
    already in the catalog stops the preparation: a curated rule adds, it never replaces."""
    catalog = json.loads((Path(root) / CATALOG).read_text("utf8"))
    path = Path(root) / LIVE_RULES
    if not path.exists():
        return catalog
    added = json.loads(path.read_text("utf8"))["rules"]
    ids = [r["rule_id"] for r in catalog["rules"]] + [r["rule_id"] for r in added]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{LIVE_RULES}: regra com o id de outra regra")
    return catalog | {"rules": catalog["rules"] + added}


def whole_history(root: Path, vintage: Path, years: set, codes: list) -> tuple:
    """Of the companies new to the selection, those whose whole history is inside the vintage, and the others. A company registered at the CVM at least REGISTRATION_YEARS after the first
    year of a vintage with no year missing has every ITR and DFP in it, so its rows come from the vintage as any new document does, with no full preparation. The registry is the vintage's own,
    or the stored one when the vintage has none."""
    from marketdata.live import companies

    if not codes:
        return [], []
    if set(range(min(years), max(years) + 1)) - set(years):
        return [], sorted(codes)
    path = Path(vintage) / companies.REGISTRY_IN_VINTAGE
    registry = companies.registry(path if path.exists() else Path(root) / companies.REGISTRY_FALLBACK).filter(pl.col("cd_cvm").is_in(codes))
    inside = sorted(registry.filter(pl.col("DT_REG") >= f"{min(years) + REGISTRATION_YEARS}-01-01")["cd_cvm"].to_list())
    return inside, sorted(set(codes) - set(inside))


def archives(vintage: Path) -> list:
    """(kind, year, path) of each DFP and ITR archive of a vintage, after checking every file of it, registry and FCA included, against the sha256 recorded when it was downloaded."""
    manifest = json.loads((Path(vintage) / "manifest.json").read_text("utf8"))
    found = []
    for name, sha in sorted(manifest["arquivos"].items()):
        path = Path(vintage) / name
        if compute_file_sha256(path) != sha:
            raise ValueError(f"{name}: arquivo diferente do que a safra registrou")
        kind, file = name.split("/")
        if kind in download.KINDS:
            found.append((kind, int(file.removesuffix(".zip").rsplit("_", 1)[-1]), path))
    return found


def control_codes() -> pl.Expr:
    """The accounts of the accounting equations, the totals they need and the equity lines. The rule of preparar_v16.controls_v11."""
    from marketdata.services.accounting_controls import EQUATIONS

    codes = sorted({code for terms in EQUATIONS.values() for _, code, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02", ingest.MINORITY})
    return pl.col("account_code").is_in(codes) | pl.col("account_code").str.contains(r"^2\.03\.\d+$")


def touched() -> pl.Expr:
    """Rows a control changes at some date: a rule, a restriction, a warning, another value or quality, or a history with more than one state."""
    marks = pl.any_horizontal(pl.col(name).list.len().gt(0) for name in ("applied_rule_ids", "control_restrictions", "control_warnings"))
    return marks | pl.col("quality_status").ne_missing(pl.col("raw_quality_status")) | pl.col("analytic_value").ne_missing(pl.col("raw_analytic_value")) | pl.col("treatment_timeline").str.count_matches('"available_date"').gt(1)


def kept_controls() -> pl.Expr:
    """What the controls file keeps of a new document. The file's row set is the sum of the rules of each version since v12 and no single filter gives it back. Every row a control touched is in it, and a row no
    control touched gives the engine the same cell, in the file or out of it: that is what data/audits/atualizacao_20261031/conferir_safra.py proves."""
    return control_codes() | touched()


def released(found: list, wanted: list, reference: dict) -> dict:
    """Released rows of the wanted documents, by archive."""
    frames = {}
    for kind, year, path in found:
        canonical = ingest.treat(path, kind, year, reference, f"{year}-01-01", f"{year}-12-31")
        if canonical is None:
            continue
        part = canonical.filter(pl.col("document_id").cast(pl.String).is_in(wanted))
        if part.height:
            frames[f"{kind}_{year}"] = part
    return frames


def appended_documents(source: Path, added: pl.DataFrame, target: Path) -> dict:
    old = pl.read_parquet(source)
    new = pl.concat([old, added.select(old.columns).cast(old.schema).sort("document_key", maintain_order=True)])  # the new ones in a fixed order, as ingest.append
    if new["document_key"].is_duplicated().any() or not new.head(old.height).equals(old):
        raise ValueError(f"{target.name}: documento repetido ou linha anterior alterada")
    atomic_write_parquet(target, new)
    return {"antes": old.height, "depois": new.height}


def appended_controls(source: Path, frames: dict, catalog: dict, basic_config: dict, allowance: dict, target: Path) -> dict:
    """The reviewed rows of the new documents after the earlier ones. The whole document is treated, as in the proof of the ingestion, and only then cut to what the file keeps."""
    old = pl.read_parquet(source)
    frame = pl.concat(list(frames.values()), how="diagonal_relaxed").with_columns(pl.col("document_id").cast(pl.String))
    added = ingest.accounting_controls(frame, catalog, basic_config, allowance).filter(kept_controls()).select(old.columns).cast(old.schema)
    new = pl.concat([old, added]).sort("canonical_id")
    if new["canonical_id"].is_duplicated().any():
        raise ValueError("controles: linhas repetidas")
    atomic_write_parquet(target, new)
    return {"antes": old.height, "depois": new.height}


def build(root: Path, vintage: Path, runs: dict, controls: Path, allowance: dict, inputs: Path, work: Path) -> dict:
    """Writes to ``inputs`` the accounts, documents and controls of a run: those of the earlier run plus the new documents of ``vintage``.

    ``runs`` holds the run configurations of the earlier run, {"pit": ..., "restated": ...}. Returns the receipt, with {old path: new path} under "trocas". The earlier files are not touched.
    """
    root, vintage, inputs, work = Path(root), Path(vintage), Path(inputs), Path(work)
    found = archives(vintage)
    known = pl.read_parquet(runs["pit"]["documents"])
    index = pl.concat([download.archive_index(path, kind, year) for kind, year, path in found])
    targets = set(pl.read_parquet(root / ingest.SELECTION)["company_id"].to_list())
    reference = ingest.load_reference(root, targets)
    selected = sorted({x["codigo_cvm"] for x in ingest.bindings(reference)})
    years = {year for _, year, _ in found}
    whole, without_history = whole_history(root, vintage, years, sorted(set(selected) - set(known["cd_cvm"].unique().to_list())))
    if without_history:  # a company new to the selection with history before the vintage: a vintage only brings recent archives, its history comes from a full preparation
        raise RuntimeError(f"companhias da seleção sem nenhum documento na rodada anterior e com história antes da safra, faça a preparação completa: {without_history[:10]}")
    detected = download.detect(index, known, selected)
    found_new = detected["novos"]["document_id"].cast(pl.String).unique().to_list()
    curated_out = sorted(set(found_new) & set(ingest.CURATED_OUT))  # a document the curation removed stays removed: a vintage that reaches its year finds it again
    wanted = sorted(set(found_new) - set(curated_out))
    receipt = {"novos": len(wanted), "reversionados": detected["reversionados"].height, "sumidos": detected["sumidos"]["document_id"].to_list(), "linhas": {}, "trocas": {},
               "anos_cobertos": sorted(years), "companhias_novas_inteiras_na_safra": whole,
               "retirados_pela_curadoria": {d: ingest.CURATED_OUT[d] for d in curated_out}}
    if not wanted:
        raise RuntimeError("a safra não traz documento novo das companhias selecionadas")
    frames = released(found, wanted, reference)
    arrived = {d for frame in frames.values() for d in frame["document_id"].cast(pl.String).unique().to_list()}
    receipt["sem_linhas"] = sorted(set(wanted) - arrived)
    folder = ingest.write_release_folder(work / "liberado", frames, root)
    minority = ingest.minority_rows(list(frames.values()))
    new_documents = None
    basic_config = None
    for variant, config in runs.items():
        for stage in config["stages"]:
            accounts, documents = ingest.project(folder, stage, work / "projecao" / variant)
            if stage["engine"] == "basic":
                new_documents = documents if new_documents is None else new_documents
                basic_config = basic_config or json.loads(Path(stage["config"]).read_text("utf8"))
            source = Path(stage["accounts"])
            frame = ingest.append(source, ingest.with_minority(accounts, minority), f"{variant} {stage['name']}")
            atomic_write_parquet(inputs / source.name, frame)
            receipt["linhas"][f"{variant}_{stage['name']}"] = frame.height
            receipt["trocas"][str(source)] = str(inputs / source.name)
    for variant, config in runs.items():
        source = Path(config["documents"])
        receipt["linhas"][f"documentos_{variant}"] = appended_documents(source, new_documents, inputs / source.name)
        receipt["trocas"][str(source)] = str(inputs / source.name)
    catalog = release_catalog(root)
    receipt["regras_curadas"] = len(json.loads((root / LIVE_RULES).read_text("utf8"))["rules"]) if (root / LIVE_RULES).exists() else 0
    receipt["linhas"]["controles"] = appended_controls(controls, frames, catalog, basic_config, allowance, inputs / Path(controls).name)
    receipt["trocas"][str(controls)] = str(inputs / Path(controls).name)
    return receipt
