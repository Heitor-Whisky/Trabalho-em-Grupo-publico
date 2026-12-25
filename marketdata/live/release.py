"""A run published as a release the reader opens, next to v17 and never over it.

    python -m marketdata atualizar publicar <rotulo> [--anterior <release>] [--regra <arquivo.json>] [--so-montar]

The panel comes from panel_release.deliver, the code that made v17, fed with a configuration written here from release_panel_v17.json. deliver is inside the code identity of every run
(incremental.CODE_MODULES), so it is used as it is: what changes per release is the configuration.
- previous release: v17 or the latest live one. deliver keeps every key and column of it, and fails on a change it was not told about.
- new companies: a company of the panel the previous release lacks gets its row of the companies table from the companies reference (company_sheet) and is flagged new for
  deliver (release_universe).
- companies with new or changed inputs, by the same per-company signature the incremental uses, compared with the inputs behind the previous release: their changes and new keys are expected. A
  new key of any other company stops the release.
- the gap lock against the previous release's gaps. The run computed it against the baseline in its own configuration (v16.2 for runs prepared from v17), which cannot change per update without
  changing the shared signature, so it is computed again here.
- a moved restated cutoff: a company with a document already among the inputs, filed after the previous release's restated cutoff and up to this run's, sees it in the restated panel
  only now. Its signature does not change, so it is not among the companies with a new input. Its changes are expected only in restated columns (RESTATED_FAMILY): any other column stops
  the release, because the point-in-time side of that company is the previous run's.
- pit_no_rewrite against the previous release itself (its lineage and documents), not against a run folder that may be gone: a first-reported cell the previous release published with a
  value only changes when the new value became available after its last document. allowed_changes lets a company with a new input change; this gate says how.
- a rule change (``rules``, marketdata/live/rules.py): every other company may change too, but only in the columns and variables a rule covers (rule_check), and pit_no_rewrite counts the
  cells a rule rewrote instead of failing on them. A company has a new input only when its documents (or its account controls) changed (input_changes): a new dictionary reads more
  rows of the same documents of every company, and that is the rules' to explain, not a new input. Without a rule, such a change stops the release.
- a version left out (marketdata/live/versions.py, run prepared with --versoes-fora): the cells that read it before, or read its restatement now, change because of it, and
  pit_no_rewrite counts them apart (update.VERSIONS_OUT) instead of failing on them. So are the cells that read a first version of the RAD that entered (update.FIRST_VERSIONS), and those read one by one (update.READ_FILE).
- the lineage cites some documents by number alone (the proven values of the revenue breaks, versionado/live/quebras_excecoes.json): the release lineage cites the full key, found in the
  run's documents (_slim_lineage), and stops when a number does not have exactly one. The CVM open data keep only the surviving version of a document, so the point-in-time list
  lacks a version filed and then replaced, which a proof may cite (BR_CVM_011207, DFP 2012 v1, 36116). A number absent from the point-in-time list is looked up in the restated
  list, which keeps every version, and taken only when it has exactly one key there and the point-in-time list has a later version (higher filing_version) of the same company,
  type and reference date: a replaced version, not a document the point-in-time run never saw. Its filing date counts in the date a cell is known (tables.known_later,
  ``extra``), and release.json lists it under versoes_substituidas_citadas (key, filing date, the later version). The same rule for every company.
- the lineage also cites the documents where a company printed its EBITDA (IPE), which are not statements and so are in no list of the run: their filing date comes from the
  run's own catalog of disclosed EBITDA (disclosed_documents) and counts in the date a cell is known. An IPE outside the catalog still stops the release.
- suspected scale is not fatal here, unlike in v17: rows nobody reviewed go to the curation queue (marketdata/live/curation.py) instead.
- the curation queue carries the previous release's open findings and leaves out the ones decided in versionado/live/curadoria_decisoes.json (curation.carry). The registry is checked before
  anything is built, and its sha256 goes to release.json. The previous queue is read, never rewritten; a previous release that lists one stops the release when the file is missing.
- a run whose view mixes two ttm_policy_sha256 (an --a-partir that reused companies under another TTM contract) is refused before anything is built (update.single_ttm_policy).
- the panel's ``ticker`` column leaves the live releases (DROPPED_COLUMNS, deliver's ``dropped_columns``): frozen since v12, null in a third of the rows and different from the
  formation's ticker where it has a value. The symbol of a company at a date comes from the reading (instruments.ticker_at, resolve); the guide's "Ticker" entry says so
  (TICKER_GUIDE). A previous release without the column is fine. The v17 and the preserved deliveries keep it.
The release is built and checked in the run folder, C:/motor_execucoes/vivo_<rotulo>/publicacao, and copied to data/live/<rotulo> only when every check passes. Then it is registered in
data/live/catalogo_live.json and becomes ``latest``. The lineage keeps every column but calculation_json (1.3 of its 1.9 GB): provenance answers without full=True, and the run folder or a new run
of the same inputs gives calculation_json back.
The reading's market files (instruments, ticker windows, symbol dates, successions) come from the previous release: a new accounting release never brings back older symbols. A new market
goes in with ``with_market`` (python -m marketdata atualizar mercado <rotulo> --mercado <pasta>): the previous release's files byte for byte, its panel included, and the market folder's files
(marketdata/live/symbols.py), checked by the same reading and catalog checks.
A live research base goes in with ``with_base`` (python -m marketdata atualizar base <rotulo> --base <pasta>): the previous release's files byte for byte, and the base's audited rows as
``formation_rows`` (the rows multiples reads). The base belongs to the panel and the market it was prepared on, so a release with a new panel (publish) or a new market (with_market) does
not inherit it.
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import ANCHOR, ANCHORS, LIVE_CATALOG, RELEASE_FILE, open_release, project_root
from marketdata.live import dictionary_texts, incremental, ingest, rules as rule_files, tables, update, versao, versions
from marketdata.live.symbols import MARKET, read_market
from marketdata.utils.files import atomic_write_bytes, compute_file_sha256
from marketdata.utils.insumos import insumo
from marketdata.utils.paths import localizar, localizar_texto, localizar_textos

LIVE = Path("data/live")
V17_CONFIG = Path(insumo("v17_config_release"))
V17_DELIVERY = Path(insumo("v17_entrega"))  # o painel da v17 (o que a release seguinte lê dela) está no git
V17_GAPS = Path(insumo("v17_lacunas"))
V17_SUBSTITUTED = ("BR_CVM_005410|ITR|2018-03-31|1|73346", "BR_CVM_004170|ITR|2019-06-30|2|85973")  # earlier ITR versions the lineage still cites, see gerar_colunas_e_conhecimento.py
LINEAGE_LEFT_OUT = ("calculation_json",)
REQUIRE_OK = ["chaves_painel", "dicionario_painel"]
KEY = ["company_id", "reference_date"]
RESERVED = {ANCHOR, "latest"}
DROPPED_COLUMNS = ["ticker"]  # PENDENCIAS_PROXIMA_VERSAO.md, 0i: decided on 29/11/2026, out from the first live panel release after the capitalização única
TICKER_GUIDE = ("A coluna ticker não está mais no painel: estava parada desde a v12, vazia em boa parte das linhas e diferente do ticker da formação onde tinha valor. "
                "Filtre por company_id. Para o símbolo de uma companhia numa data, use a leitura: Fundamentals(...).instruments.ticker_at(company_id, data) ou resolve, "
                "que datam cada símbolo pelo pregão. A base de pesquisa não é afetada.")
NEW_FLAG = "nova_no_release"
RESTATED_FAMILY = ("restated", "restatement", "single_basis")  # restated columns, and the growth on a single basis, which reads the restated comparative
V17_MARKET_NOTE = "Preços, tickers e sucessões são os da v17 até a renovação do mercado."


class PublishError(RuntimeError):
    """The release was not published; the staging folder keeps what was built."""


def v17_inputs(root: Path) -> dict:
    """The per-company inputs behind v17, from its own configurations, in the form update._inputs gives for a run."""
    base = root / update.BASE
    files = {}
    for name, label in (("run_pit", "pit"), ("run_restated", "restated")):
        config = localizar_textos(json.loads(localizar(base / "configs" / f"{name}_v17.json", root).read_text("utf8")), root)
        files[f"documentos_{label}"] = config["documents"]
        for stage in config["stages"]:
            files[f"{label}_{stage['name']}"] = stage["accounts"]
    files["controles"] = localizar_texto(json.loads(localizar(base / "basic_config_v17.json", root).read_text("utf8"))["account_controls"], root)
    return files


def previous_release(name: str, root: Path) -> dict:
    """What the next release reads from the previous one: the delivery folder, its gap cells, its companies, and the signatures of the inputs behind it."""
    release = open_release(name, root)
    if release.name == ANCHOR:
        cutoff = json.loads(localizar(root / update.BASE / "configs" / "run_restated_v17.json", root).read_text("utf8"))["snapshot_cutoff"]
        return {"nome": ANCHOR, "entrega": root / V17_DELIVERY, "lacunas": root / V17_GAPS, "empresas": release.path("companies"), "documentos": root / update.DOCUMENTS,
                "assinaturas": incremental.company_signatures(v17_inputs(root)), "corte_reapresentado": cutoff, "linhagem": root / ANCHORS[ANCHOR]["lineage"],
                "mercado": {key: ANCHORS[ANCHOR][key] for key in MARKET}, "mercado_de": ANCHOR, "curadoria": None}
    receipt = json.loads((release.path("panel").parent / RELEASE_FILE).read_text("utf8"))
    queue = release.path("curation") if "curation" in release.files else None  # a release before the queue has none; a queue file missing on disk stops (ReleaseError)
    return {"nome": release.name, "entrega": release.path("panel").parent, "lacunas": release.path("gap_cells"), "empresas": release.path("companies"), "documentos": release.path("documents"),
            "assinaturas": pl.read_parquet(release.path("signatures")), "corte_reapresentado": receipt["corte_reapresentado"], "linhagem": release.path("lineage"),
            "linhagem_reapresentado": release.path("lineage_restated") if "lineage_restated" in release.files else None,
            "mercado": {key: release.files[key] for key in MARKET}, "mercado_de": receipt.get("mercado_de", ANCHOR), "curadoria": queue}


def market_note(previous: dict) -> str:
    """What the guide of a release says about its market files: the v17 sentence while they are v17's."""
    if previous["mercado_de"] == ANCHOR:
        return V17_MARKET_NOTE
    return f"Os símbolos da leitura vêm de {previous['mercado_de']}; os preços e as sucessões da formação são os da v17 até a formação viva."


def _absolute(folder: Path, path: str) -> str:
    return str((folder / path).resolve())


def restated_cutoff(run: update.Run) -> str:
    return json.loads(run.config("run_restated").read_text("utf8"))["snapshot_cutoff"]


def seen_by_the_cutoff(documents: pl.DataFrame, before: str, after: str, changed: list) -> dict:
    """Companies outside ``changed`` with a restated input document filed after the previous cutoff and up to this one: {company: [document_id, ...]}."""
    filed = pl.col("filing_date").cast(pl.String).str.slice(0, 10)
    late = documents.filter((filed > before) & (filed <= after) & ~pl.col("company_id").is_in(changed)).sort("company_id", "document_id")
    return {company: group["document_id"].to_list() for (company,), group in late.group_by("company_id", maintain_order=True)}


def outside_restated(changes: pl.DataFrame, companies: list) -> pl.DataFrame:
    """Changes of the companies seen by the cutoff in a column that is not restated: the release stops on any."""
    family = pl.any_horizontal(pl.col("coluna").str.contains(word, literal=True) for word in RESTATED_FAMILY)
    return changes.filter(pl.col("company_id").is_in(companies) & ~family)


def company_sheet(previous_sheet: pl.DataFrame, counts: pl.DataFrame, reference: pl.DataFrame) -> pl.DataFrame:
    """The companies table of the release: the previous one with this panel's row counts, plus a row for each company of the panel the previous table lacks, read in the companies
    reference by internal_company_id, as v16 did for Rumo Logística (versionado/audits/v16_20261028/painel/gerar_config_release_v16.py). The reader finds a company, and the Ficha shows it, only
    through this table, so a new company without its reference row stops the release."""
    sheet = previous_sheet.drop("observations").join(counts, on="company_id", how="left").select(previous_sheet.columns).cast(previous_sheet.schema)
    new = sorted(set(counts["company_id"].to_list()) - set(previous_sheet["company_id"].to_list()))
    if not new:
        return sheet
    found = reference.filter(pl.col("internal_company_id").is_in(new))
    by_company = found.group_by("internal_company_id").len()
    missing, repeated = sorted(set(new) - set(found["internal_company_id"].to_list())), sorted(by_company.filter(pl.col("len") > 1)["internal_company_id"].to_list())
    if missing or repeated:
        raise PublishError(f"companhia nova sem uma linha única na referência de companhias ({ingest.REFERENCE}): faltam {missing}, repetidas {repeated}")
    rows = found.join(counts, left_on="internal_company_id", right_on="company_id", how="left").select(
        pl.col("nome_empresarial").alias("name"), pl.col("internal_company_id").alias("company_id"), pl.col("tickers_observados").alias("ticker"), "codigo_cvm",
        pl.col("cnpj_digits").alias("cnpj"), pl.col("setor_atividade_cvm").alias("sector"), pl.col("situacao_registro_cvm").alias("situacao"), "observations")
    return pl.concat([sheet, rows.select(previous_sheet.columns).cast(previous_sheet.schema)]).sort("name")


def release_universe(selection: pl.DataFrame, previous_companies: list) -> pl.DataFrame:
    """What deliver reads as the universe: the companies of the run's selection, flagged new when the previous release has none of their rows. The v17 universe would flag v16's new company."""
    return selection.select("company_id").unique().sort("company_id").with_columns(pl.col("company_id").is_in(previous_companies).not_().alias(NEW_FLAG))


def release_config(label: str, run: update.Run, previous: dict, staging: Path, gaps: Path, changed: list, new_keys: pl.DataFrame, universe: Path, by_cutoff: Optional[dict] = None) -> dict:
    """The v17 configuration with this run, this previous release and these expected changes. ``universe`` is release_universe's file: the v17 one would flag v16's new company.

    The configuration lives in ``<run>/publicacao`` and deliver reads its paths from there: the run's own files are written relative to that folder,
    so the manifest of the release does not carry the staging folder of one machine (12/12/2026). The previous release stays absolute: deliver
    is inside the code identity of every run, and only it could read a path relative to the project."""
    here = run.work / "publicacao"
    staged = lambda p: os.path.relpath(p, here).replace("\\", "/") if Path(p).resolve().is_relative_to(run.work.resolve()) else str(p)
    template = run.root / V17_CONFIG
    cfg = json.loads(template.read_text("utf8"))
    folder = template.parent
    pit = json.loads(run.config("run_pit").read_text("utf8"))
    previous_panel = pl.read_parquet(previous["entrega"] / "painel_fundamentos.parquet", columns=["company_id"])
    current_accounts = next(stage["accounts"] for stage in pit["stages"] if stage["name"] == "current")
    cfg.pop("dictionary_texts", None)
    cfg.pop("dictionary_supplement", None)  # its rows are in the v17 dictionary, which the previous release carries
    cfg.update({
        "release": label,
        "output": staged(staging),
        "previous_delivery": str(previous["entrega"]),
        "previous_gap_cells": str(previous["lacunas"]),
        "expected_previous": {"rows": previous_panel.height, "companies": previous_panel["company_id"].n_unique()},
        "runs": {"pit": staged(run.work / "pit/reintegrado"), "restated": staged(run.work / "restated/reintegrado"), "pit_gaps": staged(gaps),
                 "restated_gaps": staged(run.work / "restated/lacunas"), "icpc09": staged(run.work / "icpc09/regeneracao")},
        "documents": staged(pit["documents"]),
        "selection": staged(pit["selection"]),
        "universe": staged(universe),
        "new_flag": NEW_FLAG,
        "allowed_changes": {company: f"{label}: documentos novos ou reapresentados da companhia" for company in changed}
                           | {company: f"{label}: corte do reapresentado de {previous['corte_reapresentado']} para {restated_cutoff(run)}, documentos {', '.join(ids)}"
                              for company, ids in (by_cutoff or {}).items()},
        "allowed_new_keys": [{"company_id": c, "reference_date": d, "cause": f"{label}: documento novo"} for c, d in new_keys.select(KEY).iter_rows()],
        "allowed_columns": {},
        "renamed_keys": [],
        "labels": {"previous": previous["nome"].replace(".", "_"), "current": label, "previous_text": previous["nome"], "current_text": label,
                   "new_group": f"nova_{label}", "previous_group": f"{previous_panel['company_id'].n_unique()}_{previous['nome']}"},
        "workbook": None,
        "companies_sheet": f"empresas_{label}.parquet",
        "dropped_columns": list(DROPPED_COLUMNS),
        "guide": cfg["guide"] | {"assunto": f"Release vivo {label}", "drop_subject_prefixes": [*cfg["guide"].get("drop_subject_prefixes", []), "Release vivo "],
                                 "replace_subjects": {"Ticker": TICKER_GUIDE}, "orientacao": (
            f"Release vivo {label}, sobre {previous['nome']}: {{rows}} observações, {{companies}} companhias, {{new_rows}} novas. {len(changed)} companhias têm documento novo ou reapresentado, e "
            f"as linhas e células delas não passaram pela curadoria feita à mão: a fila está em curadoria_pendente.parquet. {market_note(previous)}")},
    })
    cfg["quality_gate"] = {**cfg["quality_gate"], "accounts": current_accounts, "controls": str(update._controls(run)), "scale_explanations": _absolute(folder, cfg["quality_gate"]["scale_explanations"]),
                           "require_ok": REQUIRE_OK}
    return cfg


def input_changes(earlier: pl.DataFrame, current: pl.DataFrame) -> tuple:
    """(companies whose documents or account controls changed, new and gone ones included; companies whose read rows changed with the same documents). The second kind is a
    change of what is read (the dictionary), equal for every company: a rule's to explain."""
    own = lambda frame: frame.filter(pl.col("fonte").str.starts_with("documentos_") | (pl.col("fonte") == "controles"))
    documents = incremental.changed_companies(own(earlier), own(current))
    return documents, sorted(set(incremental.changed_companies(earlier, current)) - set(documents))


def withdrawn_versions(run: update.Run) -> list:
    """The entries of versions.FILE the run left out of its inputs (preparo.json), or []."""
    path = run.work / "preparo.json"
    out = (json.loads(path.read_text("utf8")) if path.exists() else {}).get("versoes_fora")
    if not out:
        return []
    ids = {str(i) for i in (out["versoes"] if isinstance(out, dict) else out)}
    entries = [e for e in versions.load(run.root) if str(e["document_id"]) in ids]
    if len(entries) != len(ids):
        raise PublishError(f"versões fora da rodada sem entrada em {versions.FILE}: {sorted(ids - {str(e['document_id']) for e in entries})}")
    return entries


def first_versions(run: update.Run, previous_documents: Path) -> list:
    """The document_key of the first versions of the RAD the run added (preparo.json of ``preparar --versao1``: ``por_versao``) and the previous release did not have, or []. One that
    entered only the restated list counts too (34 of the 59 of the run of 13/12/2026): the engine weighs every version it knows, in both views. In that list, a version the
    preparation left out with a cause was already in the earlier run, or did not enter."""
    path = run.work / "preparo.json"
    listed = (json.loads(path.read_text("utf8")) if path.exists() else {}).get("por_versao") or {}
    if not listed:
        return []
    number = lambda k: k.rsplit("|", 1)[-1]
    keys = lambda source: set(pl.read_parquet(source, columns=["document_key"])["document_key"].to_list())
    added = {k for k in keys(pit_documents(run)) if number(k) in listed} | {k for k in keys(restated_documents(run)) if not listed.get(number(k), {"causa": True}).get("causa")}
    return sorted(added - keys(previous_documents))


def expected_new_keys(run_keys: pl.DataFrame, previous_keys: pl.DataFrame, changed: list) -> pl.DataFrame:
    """Keys of the run the previous release lacks. Only a company with a new input can have one: anything else is a defect of the run, and stops the release."""
    new_keys = run_keys.join(previous_keys, on=KEY, how="anti").sort(KEY)
    stray = new_keys.filter(~pl.col("company_id").is_in(changed))
    if stray.height:
        raise PublishError(f"chave nova em companhia sem entrada nova: {stray.head(5).rows()}")
    return new_keys


def _day(column: str) -> pl.Expr:
    return pl.col(column).cast(pl.String).str.slice(0, 10)


def cited_documents(lineage: Path, documents: Path, fallback: Optional[Path] = None) -> tuple:
    """({number: key}, replaced) for the documents the lineage cites by number alone (no "|").

    A number with exactly one key in ``documents`` takes it. A number absent from ``documents`` is looked up in ``fallback`` (the restated list, which keeps every version): it takes
    the key found there only when there is exactly one and ``documents`` has a later version (higher filing_version) of the same company, document type and reference date.
    ``replaced`` lists those as {"chave", "entrega", "substituta"} (the latest later version in ``documents``). Any other number raises PublishError."""
    bare = (pl.scan_parquet(lineage).select(pl.col("component_documents").explode().alias("d")).filter(pl.col("d").is_not_null() & ~pl.col("d").str.contains("|", literal=True))
            .unique().collect()["d"].to_list())
    if not bare:
        return {}, []
    found = pl.read_parquet(documents, columns=["document_id", "document_key"]).with_columns(pl.col("document_id").cast(pl.String)).filter(pl.col("document_id").is_in(bare)).unique()
    keys = found.group_by("document_id").agg(pl.col("document_key"))
    resolved = {d: k[0] for d, k in keys.filter(pl.col("document_key").list.len() == 1).iter_rows()}
    absent = sorted(set(bare) - set(keys["document_id"].to_list()))
    replaced = []
    if absent and fallback is not None:
        columns = ["document_id", "document_key", "company_id", "document_type", "reference_date", "filing_version", "filing_date"]
        typed = lambda frame: frame.with_columns(pl.col("document_id").cast(pl.String), _day("reference_date").alias("reference_date"), pl.col("filing_version").cast(pl.Int64),
                                                 _day("filing_date").alias("filing_date"))
        spare = typed(pl.read_parquet(fallback, columns=columns).filter(pl.col("document_id").cast(pl.String).is_in(absent))).unique()
        once = spare.filter(pl.len().over("document_id") == 1)
        if once.height:
            pit = typed(pl.read_parquet(documents, columns=columns)).filter(pl.col("company_id").is_in(once["company_id"].unique().to_list()))
            for r in once.sort("document_id").iter_rows(named=True):
                later = pit.filter((pl.col("company_id") == r["company_id"]) & (pl.col("document_type") == r["document_type"])
                                   & (pl.col("reference_date") == r["reference_date"]) & (pl.col("filing_version") > r["filing_version"]))
                if later.height and r["filing_date"] is not None:  # a replaced version without a filing date cannot date its cell: it stays wrong
                    resolved[r["document_id"]] = r["document_key"]
                    replaced.append({"chave": r["document_key"], "entrega": r["filing_date"], "substituta": later.sort("filing_version")["document_key"][-1]})
    wrong = sorted(set(bare) - set(resolved))
    if wrong:
        where = " nem, como versão substituída, na lista do reapresentado" if fallback is not None else ""
        raise PublishError(f"documentos citados só pelo número na linhagem {lineage.name} sem exatamente uma chave na lista de documentos{where}: {wrong[:10]}")
    return resolved, replaced


def document_keys(lineage: Path, documents: Path, fallback: Optional[Path] = None) -> dict:
    """{number: key} for the documents the lineage cites by number alone (no "|"), each found in ``documents`` with exactly one key, or PublishError. With ``fallback`` (the
    restated list), a number absent from ``documents`` may be a replaced version (cited_documents)."""
    return cited_documents(lineage, documents, fallback)[0]


def _slim_lineage(source: Path, target: Path, documents: Optional[Path] = None, fallback: Optional[Path] = None) -> list:
    """The lineage of the release: every column but LINEAGE_LEFT_OUT, and the documents cited by number alone by their full key (cited_documents, with ``fallback`` for a replaced
    version). Returns the replaced versions it cites ({"chave", "entrega", "substituta"}), empty when none."""
    columns = [c for c in pl.read_parquet_schema(source) if c not in LINEAGE_LEFT_OUT]
    frame = pl.scan_parquet(source).select(columns)
    keys, replaced = cited_documents(source, documents, fallback) if documents is not None and "component_documents" in columns else ({}, [])
    if keys:
        bare = pl.col("component_documents").list.eval(pl.element().is_in(list(keys))).list.any()
        fixed = pl.col("component_documents").list.eval(pl.element().replace(keys)).list.unique().list.sort()
        frame = frame.with_columns(pl.when(bare).then(fixed).otherwise(pl.col("component_documents")).alias("component_documents"))
    frame.sink_parquet(target, compression="zstd")
    return replaced


def build(label: str, after: str = "latest", root: Optional[Path] = None, rules: Optional[list] = None, texts: Optional[Path] = None) -> dict:
    """The release in the staging folder, with release.json for the reader, before any check. Returns the receipt. ``rules`` are rule files (marketdata/live/rules.py);
    ``texts`` the file of the dictionary's new texts (marketdata/live/dictionary_texts.py, block ``painel``)."""
    root = Path(root or project_root())
    new_texts = dictionary_texts.read(root / texts, "painel")["substitui"] if texts else {}
    rules = rule_files.load(rules, root)
    if label in RESERVED or label in ANCHORS:
        raise PublishError(f"rótulo reservado: {label}")
    run = update.Run(label, root)
    for needed in ("pit/reintegrado/manifest.json", "restated/reintegrado/manifest.json", "icpc09/regeneracao/regeneration_manifest.json", "restated/lacunas/celulas.parquet", "pit/lacunas_final/celulas.parquet"):
        if not (run.work / needed).exists():
            raise PublishError(f"a rodada {label} não terminou: falta {needed}")
    try:
        update.single_ttm_policy(run)  # a run resumed with --a-partir may mix two TTM contracts in one view: such a run is not published
    except RuntimeError as error:
        raise PublishError(str(error)) from error
    if (root / LIVE / label).exists():
        raise PublishError(f"o release {label} já existe em {LIVE / label}")
    previous = previous_release(after, root)
    from marketdata.live import curation

    decisions = curation.load_decisions(root / curation.DECISIONS, root / curation.RULES)  # a bad registry stops the release before anything is built
    work = run.work / "publicacao"
    if work.exists():
        shutil.rmtree(work)
    staging = work / "release"
    staging.mkdir(parents=True)
    signatures = incremental.company_signatures({**update._inputs(run), "controles": update._controls(run)})
    changed, reading = input_changes(previous["assinaturas"], signatures)
    if reading and not rules:
        raise PublishError(f"{len(reading)} companhias leem linhas novas dos mesmos documentos (dicionário ou leitura mudou), por exemplo {reading[:5]}: isso é mudança de regra, passe --regra")
    withdrawn = withdrawn_versions(run)
    entered = first_versions(run, previous["documentos"])
    wide = pl.read_parquet(run.work / "pit/reintegrado/analytical_wide.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    old = pl.read_parquet(previous["entrega"] / "painel_fundamentos.parquet", columns=KEY).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    new_keys = expected_new_keys(wide, old, changed)
    gate = update.rewrite_gate(previous["linhagem"], str(previous["documentos"]), run.work / "pit/reintegrado/analytical_long.parquet", rules=rules,
                               allowed_out=work / "reescritas_por_regra.parquet", withdrawn=withdrawn, sources_out=work / "fontes_mudadas.parquet",
                               recipes=recipe_receipt(run), partitions=integration_partitions(run),
                               first_versions=entered, read_one_by_one=update.read_rewrites(root)) | {"contra": f"release {previous['nome']}"}
    (work / "gate_pit_no_rewrite.json").write_text(json.dumps(gate, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    if not gate["ok"]:
        raise PublishError(f"pit_no_rewrite contra {previous['nome']}: {gate['reescritas']} células reescritas, por exemplo {gate['exemplos'][:3]}")
    cutoff = restated_cutoff(run)
    if cutoff < previous["corte_reapresentado"]:
        raise PublishError(f"o corte do reapresentado voltou: {previous['corte_reapresentado']} no release anterior, {cutoff} na rodada")
    restated_rows = pl.read_parquet(restated_documents(run), columns=["company_id", "document_id", "filing_date"])
    by_cutoff = seen_by_the_cutoff(restated_rows, previous["corte_reapresentado"], cutoff, changed)
    gap_config = json.loads(run.config("lacunas_pit_final").read_text("utf8")) | {"baseline": str(previous["lacunas"])}
    (work / "lacunas.json").write_text(json.dumps(gap_config, ensure_ascii=False, indent=1), encoding="utf8")
    subprocess.run([sys.executable, "-m", "marketdata", "audit-gaps", str(work / "lacunas.json"), str(work / "lacunas")], check=True, cwd=root, stdout=subprocess.DEVNULL)
    selection = pl.read_parquet(json.loads(run.config("run_pit").read_text("utf8"))["selection"], columns=["company_id"])
    release_universe(selection, old["company_id"].unique().to_list()).write_parquet(work / "universo_release.parquet")
    cfg = release_config(label, run, previous, staging, work / "lacunas", changed, new_keys, work / "universo_release.parquet", by_cutoff)
    if rules:
        others = sorted(set(old["company_id"].unique().to_list()) - set(changed) - set(by_cutoff))
        cfg["allowed_changes"] |= {company: rule_files.cause(rules) for company in others}  # deliver's lock is by company; rule_check below holds them to the rules' columns
        supplement = rule_files.dictionary_supplement(rules, root, work / "dicionario_regras.csv")
        if supplement is not None:
            cfg["dictionary_supplement"] = os.path.relpath(supplement, work).replace("\\", "/")
        cfg["guide"]["orientacao"] += f" Mudança de regra para todas as companhias: {rule_files.cause(rules)}; veja regras em release.json."
    if new_texts:
        cfg["dictionary_texts"] = new_texts
    (work / "release_panel.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    counts = wide.group_by("company_id").agg(pl.len().cast(pl.UInt32).alias("observations"))  # the previous sheet counts the previous panel's rows
    company_sheet(pl.read_parquet(previous["empresas"]), counts, pl.read_parquet(root / ingest.REFERENCE)).write_parquet(staging / f"empresas_{label}.parquet")
    from marketdata.services import panel_release

    manifest = panel_release.deliver(work / "release_panel.json")
    changes = pl.read_parquet(staging / f"mudancas_vs_{cfg['labels']['previous']}.parquet")
    if rules:
        panels = [pl.read_parquet(path).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
                  for path in (previous["entrega"] / "painel_fundamentos.parquet", staging / "painel_fundamentos.parquet")]
        summary = rule_files.summary_changes(*panels, rules, KEY, changed_cells(work / "fontes_mudadas.parquet")).select("coluna", "company_id", pl.col("regra").alias("_resumo"))
        restated = update.marked_changes(previous.get("linhagem_reapresentado"), run.work / "restated/reintegrado/analytical_long.parquet", rules, suffix="_restated",
                                         partitions=integration_partitions(run, "restated"))
        restated.write_parquet(work / "fontes_mudadas_reapresentado.parquet")
        marked_cells = pl.concat([changed_cells(work / "fontes_mudadas.parquet"), restated], how="diagonal_relaxed")
        changes = (rule_files.attach_columns(changes, rules, *panels, KEY, cells=marked_cells).join(summary, on=["coluna", "company_id"], how="left")
                   .with_columns(pl.coalesce("regra", "_resumo").alias("regra")).drop("_resumo"))
        del panels
    stray = outside_restated(changes.filter(pl.col("regra").is_null()) if rules else changes, list(by_cutoff))
    if stray.height:
        raise PublishError(f"companhia vista só pelo corte do reapresentado mudou fora dele: {stray.head(5).rows()}")
    rule_receipt = rule_check(rules, changes, work / "lacunas", changed, by_cutoff, universe=work / "universo_release.parquet", rewrites=gate.get("reescritas_por_regra", {}),
                              sources=work / "fontes_mudadas.parquet") if rules else None
    restated_list = Path(restated_documents(run))
    # a replaced version a proof cites (absent from the point-in-time list, which keeps the surviving version only) comes from the restated list, and its filing date counts
    replaced = _slim_lineage(run.work / "pit/reintegrado/analytical_long.parquet", staging / "linhagem_pit.parquet", Path(pit_documents(run)), fallback=restated_list)
    _slim_lineage(run.work / "restated/reintegrado/analytical_long.parquet", staging / "linhagem_reapresentado.parquet", restated_list)
    shutil.copy2(work / "lacunas/celulas.parquet", staging / "lacunas_celulas.parquet")
    shutil.copy2(pit_documents(run), staging / "documentos.parquet")  # the run folder goes away, and the next release and the reading check need them
    signatures.write_parquet(staging / "assinaturas_companhias.parquet")
    tables.column_classes(staging / "linhagem_pit.parquet", staging / "painel_fundamentos.parquet").write_csv(staging / "colunas.csv")
    known, cells, missing = tables.known_later(staging / "linhagem_pit.parquet", staging / "documentos.parquet", V17_SUBSTITUTED,
                                               extra={r["chave"]: r["entrega"] for r in replaced} | disclosed_documents(run) or None)
    if missing.len():
        raise PublishError(f"{missing.len()} documentos da linhagem fora da lista de documentos da rodada: {missing.head(4).to_list()}")
    known.write_parquet(staging / "conhecimento_celulas.parquet")
    carried = {}
    queue = curation.queue(run, staging, changed, new_keys, previous["documentos"], Path(cfg["quality_gate"]["scale_explanations"]), previous_queue=previous["curadoria"],
                           decisions=decisions, label=label, previous_name=previous["nome"], receipt=carried)
    queue.write_parquet(staging / "curadoria_pendente.parquet")
    proposed = None
    prepared = json.loads((run.work / "preparo.json").read_text("utf8"))
    if prepared.get("safra"):
        from marketdata.live import companies

        found, sources = companies.proposals(root, root / prepared["safra"])
        found.write_csv(staging / "companhias_propostas.csv")
        proposed = {"companhias": found.height, "atendem_regra_do_universo": found.filter("atende_regra").height,
                    "motivos": dict(found.filter(~pl.col("atende_regra"))["motivo"].value_counts().iter_rows()), "fontes": sources}
    files = {"panel": "painel_fundamentos.parquet", "dictionary": "dicionario.parquet", "companies": f"empresas_{label}.parquet", "columns": "colunas.csv",
             "knowledge": "conhecimento_celulas.parquet", "restated_knowledge": "pit_vs_reapresentado.parquet", "lineage": "linhagem_pit.parquet",
             "lineage_restated": "linhagem_reapresentado.parquet", "gap_cells": "lacunas_celulas.parquet", "signatures": "assinaturas_companhias.parquet",
             "curation": "curadoria_pendente.parquet", "documents": "documentos.parquet"}
    receipt = {"nome": label, "anterior": previous["nome"], "rodada": run.label, "criado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "documentos_da_rodada": {"arquivo": "documentos.parquet", "sha256": compute_file_sha256(Path(pit_documents(run)))}, "companhias_com_entrada_nova": changed, "companhias_com_leitura_mudada": len(reading),
               "versoes_fora": {"versoes": [e["document_key"] for e in withdrawn], "reescritas_pit": gate.get("reescritas_versoes_fora", 0)} if withdrawn else None,
               "versao1": {"versoes": entered, "reescritas_pit": gate.get("reescritas_versao1", 0)} if entered else None,
               "versoes_substituidas_citadas": replaced or None, "corte_reapresentado": cutoff, "companhias_pelo_corte": by_cutoff,
               "pit_no_rewrite": {k: gate[k] for k in ("contra", "celulas_conferidas", "reescritas", "reescritas_por_regra", "reescritas_versoes_fora", "reescritas_versao1", "reescritas_lidas") if k in gate}, "regras": rule_receipt,
               "colunas_de_resumo": summary_receipt(changes, changed, by_cutoff) if rules else None,
               "chaves_novas": new_keys.height, "linhas": manifest["rows"], "companhias": manifest["companies"],
               "curadoria_pendente": queue.height, "curadoria": carried, "curadoria_decisoes": decisions_receipt(root, decisions), "companhias_propostas": proposed, "celulas_conhecidas_depois": known.height, "celulas_com_valor": cells.height,
               "arquivos": files, "mercado": previous["mercado"], "mercado_de": previous["mercado_de"]}
    if new_texts:
        receipt["textos_do_dicionario"] = {"arquivo": Path(texts).as_posix(), "sha256": compute_file_sha256(root / texts), "variaveis": sorted(new_texts)}
    receipt["versao"] = release_version(root, previous["nome"], "painel", versao.panel_method(run.work, root), [r["id"] for r in rule_receipt or []])
    _write_release_file(staging, receipt, absolute=True)
    return receipt


def release_version(root: Path, previous: str, kind: str, method: dict, new_rules: Optional[list] = None) -> dict:
    """A versão Base X.Y da release nova (marketdata/live/versao.py), contra as versões do catálogo; o commit entra no registro."""
    catalog_path = root / LIVE_CATALOG
    catalog = json.loads(catalog_path.read_text("utf8")) if catalog_path.exists() else {"releases": {}}
    try:
        return versao.next_version(versao.catalog_versions(catalog), previous, kind, method, new_rules)
    except versao.VersionError as error:
        raise PublishError(str(error)) from error


def rule_check(rules: list, changes: pl.DataFrame, gaps: Path, changed: list, by_cutoff: dict, universe: Path, rewrites: dict, sources: Optional[Path] = None) -> list:
    """A rule release: deliver let every company change (its lock is by company), so here a change of a company without a new input must be in a column a rule covers, and a gap-lock failure
    the companies with a new input do not explain must be in a variable a rule covers. Everything that is not stops the release, all listed. Returns the rules' part of the receipt."""
    from marketdata.services.panel_release import classify_gate

    explained = sorted(set(changed) | set(pl.read_parquet(universe).filter(pl.col(NEW_FLAG))["company_id"].to_list()))
    columns = changes.filter(~pl.col("company_id").is_in(explained) & ~pl.col("company_id").is_in(list(by_cutoff)))
    cells = pl.read_parquet(gaps / "celulas.parquet")
    moved = changed_cells(sources).filter("mudou_valor")
    gate = rule_files.attach_cells(classify_gate(pl.read_parquet(gaps / "trava.parquet"), explained, cells), rules, moved)
    # a rule may lose or gain values; an unmapped cause or a changed key universe is a defect whatever the rule
    gate = gate.with_columns(pl.when(pl.col("failure").is_in(rule_files.GAP_FAILURES)).then(pl.col("regra")).alias("regra"))
    gate = rule_files.neighbour_gaps(gate, rules, moved)
    unexplained = gate.filter(pl.col("classe") == "inesperada")
    problems = {"colunas_sem_regra": sorted(set(columns.filter(pl.col("regra").is_null())["coluna"].to_list())),
                "lacunas_sem_regra": unexplained.filter(pl.col("regra").is_null()).select("variable", "failure").unique().sort("variable", "failure").rows()}
    if any(problems.values()):
        raise PublishError(f"mudança fora das regras {[r['id'] for r in rules]}: {json.dumps(problems, ensure_ascii=False, default=str)[:3000]}")
    return rule_files.receipt(rules, rewrites, columns, unexplained)


def recipe_receipt(run) -> Optional[Path]:
    """The point-in-time integration receipt of a run (analytical_export: integration_recipe_changes.parquet beside the integrated lineage), where a rule's marks can be
    when the final cell lost them (a cell a rule emptied and the accepted quarters filled again), or None."""
    found = [run.work / "pit" / stage / "integration_recipe_changes.parquet" for stage in ("reintegrado", "regeneracao")]
    return next((f for f in found if f.exists()), None)


def integration_partitions(run, view: str = "pit") -> Optional[Path]:
    """The run's integration partitions of a view (one file per company), where the reason of a cell a rule emptied stays when the accepted quarters fill it again."""
    found = [run.work / view / stage / "integration_partitions" for stage in ("reintegrado", "regeneracao")]
    return next((f for f in found if f.is_dir()), None)


def changed_cells(path: Optional[Path]) -> pl.DataFrame:
    """The lineage cells update.rewrite_gate found changed (sources_out), or none."""
    if path is not None and Path(path).exists():
        return pl.read_parquet(path)
    return pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "mudou_valor": pl.Boolean})


def summary_receipt(changes: pl.DataFrame, changed: list, by_cutoff: dict) -> dict:
    """{column: rows} of the summary columns that followed the rules' variables (rules.summary_changes), in the companies without a new input."""
    own = changes.filter((pl.col("regra") == rule_files.SUMMARY_RULE) & ~pl.col("company_id").is_in(sorted(set(changed) | set(by_cutoff))))
    return {c: int(n) for c, n in own.group_by("coluna").agg(pl.col("linhas").sum()).sort("coluna").iter_rows()}


def decisions_receipt(root: Path, decisions: pl.DataFrame) -> Optional[dict]:
    """The registry of curation decisions the queue read: its path, sha256 and size. None when there is no registry."""
    from marketdata.live import curation

    path = root / curation.DECISIONS
    if not path.exists():
        return None
    return {"arquivo": curation.DECISIONS.as_posix(), "sha256": compute_file_sha256(path), "decisoes": decisions.height}


def pit_documents(run: update.Run) -> str:
    return json.loads(run.config("run_pit").read_text("utf8"))["documents"]


def disclosed_documents(run: update.Run) -> dict:
    """{document_key: filing date} of the documents where the companies printed the EBITDA the run read (update._disclosed_judge: the catalog its configuration names). They
    are IPE files, not statements, so no list of documents of the run has them; their filing date counts in the date a cell is known. Empty in a run without the catalog."""
    config = run.config("current_config_v17")
    catalog = json.loads(config.read_text("utf8")).get("disclosed_ebitda_judge") if config.exists() else None
    if not catalog:
        return {}
    dates = {}
    for r in json.loads(Path(catalog).read_text("utf8"))["records"]:
        if dates.setdefault(r["document_key"], r["filing_date"]) != r["filing_date"]:
            raise PublishError(f"duas datas de entrega para {r['document_key']} no catálogo do EBITDA divulgado")
    return dates


def restated_documents(run: update.Run) -> str:
    return json.loads(run.config("run_restated").read_text("utf8"))["documents"]


def _write_release_file(folder: Path, receipt: dict, absolute: bool) -> None:
    """release.json: the files of the release for the reader. In staging the paths are absolute; in data/live they are relative to the project, as in the catalog."""
    files = {key: str(folder / name) if absolute else (LIVE / receipt["nome"] / name).as_posix() for key, name in receipt["arquivos"].items()}
    files |= receipt["mercado"]
    files |= (receipt.get("base") or {}).get("arquivos", {})
    (folder / RELEASE_FILE).write_text(json.dumps({**receipt, "files": files}, ensure_ascii=False, indent=1), encoding="utf8")


def check(folder: Path, root: Path, output: Path) -> dict:
    """The reading and catalog checks over the release in ``folder``, each in its own process; their reports go to ``output``."""
    output.mkdir(parents=True, exist_ok=True)
    result = {}
    for name in ("conferir_leitura", "conferir_catalogo"):
        script = root / insumo("conferencias_instrumento") / f"{name}.py"
        report = output / f"{name.replace('conferir', 'conferencia')}.json"
        code = subprocess.run([sys.executable, str(script), "--release", str(folder), "--saida", str(report)], cwd=root, env={**update._environment(), "PYTHONPATH": str(root)},
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf8", errors="replace")
        result[name] = {"ok": code.returncode == 0, "relatorio": os.path.relpath(report, folder).replace("\\", "/"), "erro": code.stderr[-1500:] if code.returncode else None}
    return result


def register(label: str, root: Path) -> None:
    """The release enters the live catalog and becomes latest. The catalog is replaced whole, never edited in place."""
    catalog_path = root / LIVE_CATALOG
    catalog = json.loads(catalog_path.read_text("utf8")) if catalog_path.exists() else {"releases": {}}
    receipt = json.loads((root / LIVE / label / RELEASE_FILE).read_text("utf8"))
    catalog["releases"][label] = receipt["files"]
    if receipt.get("versao"):
        catalog.setdefault("versoes", {})[label] = receipt["versao"]
    catalog["latest"] = label
    atomic_write_bytes(catalog_path, json.dumps(catalog, ensure_ascii=False, indent=1).encode("utf8"))


def publish(label: str, after: str = "latest", root: Optional[Path] = None, only_build: bool = False, rules: Optional[list] = None,
            texts: Optional[Path] = None) -> dict:
    """build, check, copy to data/live and register. only_build stops after the checks, with nothing outside the run folder: this is how a release is tried."""
    root = Path(root or project_root())
    receipt = build(label, after, root, rules, texts)
    return _check_and_register(label, receipt, update.Run(label, root).work / "publicacao" / "release", root, only_build)


def _copy_previous(label: str, after: str, root: Path, what: str) -> tuple:
    """(release name, its receipt, staging folder): the previous live release's files byte for byte in the staging folder, each checked against the sha256 its release.json
    recorded, before and after the copy."""
    if label in RESERVED or label in ANCHORS:
        raise PublishError(f"rótulo reservado: {label}")
    if (root / LIVE / label).exists():
        raise PublishError(f"o release {label} já existe em {LIVE / label}")
    release = open_release(after, root)
    if release.name in ANCHORS:
        raise PublishError(f"{what} vai sobre um release vivo: a v17 não é copiada")
    source = root / LIVE / release.name
    previous = json.loads((source / RELEASE_FILE).read_text("utf8"))
    recorded = previous.get("sha256")
    if not recorded:
        raise PublishError(f"{release.name} sem o sha256 dos arquivos no release.json")
    work = update.Run(label, root).work / "publicacao"
    if work.exists():
        shutil.rmtree(work)
    staging = work / "release"
    staging.mkdir(parents=True)
    for name, digest in recorded.items():
        if name.startswith("conferencias/"):
            continue
        target = staging / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if compute_file_sha256(source / name) != digest:
            raise PublishError(f"{release.name}/{name} mudou depois de publicado")
        shutil.copy2(source / name, target)
        if compute_file_sha256(target) != digest:
            raise PublishError(f"a cópia de {name} difere do original")
    return release.name, previous, staging


def build_with_market(label: str, market: Path, after: str = "latest", root: Optional[Path] = None) -> dict:
    """A release with the previous live release's files byte for byte, its panel included, and the market files of ``market`` (a folder with mercado.json), in the staging folder.
    The receipt keeps the previous release's run, cutoff and companies, which the next accounting release reads, and says which release the panel came from; it drops the previous
    base, which belongs to the old market. The copied files are not edited: a sentence of the guide (orientacoes.json) about the market is corrected in release.json."""
    root = Path(root or project_root())
    files = read_market(root, market)
    name, previous, staging = _copy_previous(label, after, root, "o mercado novo")
    market_folder = Path(market) if Path(market).is_absolute() else root / market
    receipt = {key: value for key, value in previous.items() if key not in ("files", "sha256", "conferencias", "base")}
    receipt |= {"nome": label, "anterior": name, "criado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "painel_de": previous.get("painel_de", name),
                "mercado": files, "mercado_de": market_folder.resolve().relative_to(root.resolve()).as_posix(),
                "orientacao_do_mercado": (f"Os símbolos da leitura (instrumentos, janelas de ticker e datas dos símbolos) vêm de {market_folder.name}, não da v17; a frase do guia sobre o "
                                          "mercado, copiada do release anterior, vale só para os preços e as sucessões da formação.")}
    receipt["versao"] = release_version(root, name, "mercado", {"codigo_do_mercado": versao.digest({m: versao.code_identity(m) for m in versao.MARKET_CODE})})
    _write_release_file(staging, receipt, absolute=True)
    return receipt


BASE_FILES = {"formation_rows": "observacoes_auditadas.parquet"}
BASE_CHECKED = ("base_principal.parquet", "observacoes_auditadas.parquet", "config_used.json")


def build_with_base(label: str, base: Path, after: str = "latest", root: Optional[Path] = None, chain: Optional[Path] = None) -> dict:
    """A release with the previous live release's files byte for byte, market included, and the audited rows of the live base in ``base`` (a project folder written by
    prepare-estimation) as formation_rows, in the staging folder. The base must have been prepared on the previous release's panel: its configuration names that panel's file or a
    formation built on it is the caller's proof (versionado/audits/bloco8_20261126/base/trava.py). The receipt records the base folder and the sha256 of its main files; like the market
    files, they live outside the release folder, and nothing checks them again when the release is opened."""
    root = Path(root or project_root())
    folder = Path(base) if Path(base).is_absolute() else root / base
    try:
        relative = folder.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise PublishError(f"a base tem de estar dentro do projeto: {folder}") from None
    missing = [n for n in BASE_CHECKED if not (folder / n).exists()]
    if missing:
        raise PublishError(f"base sem {missing}: {folder}")
    name, previous, staging = _copy_previous(label, after, root, "a base viva")
    receipt = {key: value for key, value in previous.items() if key not in ("files", "sha256", "conferencias")}
    receipt |= {"nome": label, "anterior": name, "criado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "painel_de": previous.get("painel_de", name),
                "base": {"pasta": relative, "arquivos": {key: f"{relative}/{file}" for key, file in BASE_FILES.items()},
                         "sha256": {n: compute_file_sha256(folder / n) for n in BASE_CHECKED}}}
    if chain is not None:
        receipt["base"]["cadeia"] = {"arquivo": Path(chain).as_posix(), "sha256": compute_file_sha256(Path(chain))}
    receipt["versao"] = release_version(root, name, "base", versao.base_method(folder, chain, root))
    _write_release_file(staging, receipt, absolute=True)
    return receipt


def with_base(label: str, base: Path, after: str = "latest", root: Optional[Path] = None, only_build: bool = False, chain: Optional[Path] = None) -> dict:
    """build_with_base, check, copy to data/live and register, as publish does. ``chain``: the base chain configuration (config/cadeia_base/<rótulo>.json)
    that made the base; without it the base method is unknown and the version raises X (marketdata/live/versao.py)."""
    root = Path(root or project_root())
    receipt = build_with_base(label, base, after, root, chain)
    return _check_and_register(label, receipt, update.Run(label, root).work / "publicacao" / "release", root, only_build)


def with_market(label: str, market: Path, after: str = "latest", root: Optional[Path] = None, only_build: bool = False) -> dict:
    """build_with_market, check, copy to data/live and register, as publish does."""
    root = Path(root or project_root())
    receipt = build_with_market(label, market, after, root)
    return _check_and_register(label, receipt, update.Run(label, root).work / "publicacao" / "release", root, only_build)


def _check_and_register(label: str, receipt: dict, staging: Path, root: Path, only_build: bool) -> dict:
    receipt["conferencias"] = check(staging, root, staging / "conferencias")
    _write_release_file(staging, receipt, absolute=True)
    if not all(c["ok"] for c in receipt["conferencias"].values()):
        raise PublishError(f"conferência reprovada: {[k for k, c in receipt['conferencias'].items() if not c['ok']]}; veja {staging / 'conferencias'}")
    if only_build:
        return receipt
    if receipt.get("versao"):
        receipt["versao"] = versao.stamp(receipt["versao"])  # the commit of the code checkout at registration; the tag comes from atualizar versao --marcar
    target = root / LIVE / label
    shutil.copytree(staging, target)
    _write_release_file(target, receipt, absolute=False)
    receipt["sha256"] = {p.relative_to(target).as_posix(): compute_file_sha256(p) for p in sorted(target.rglob("*")) if p.is_file() and p.name != RELEASE_FILE}
    _write_release_file(target, receipt, absolute=False)
    register(label, root)
    return receipt
