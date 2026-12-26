"""A dated vintage becomes the inputs of a run: new documents are found by the indexes, and only their rows are appended to the inputs of the earlier run.

Accumulative: a row enters and never leaves. A document CVM no longer publishes stays, and a new version does not erase the old one, because the vintages are the only record of what was known.
What this module does is what preparar_v16.py and preparar_v17.py did by hand for each version: the same order of steps, the same appends, with marketdata.live.ingest doing the work.
"""
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.live import download, ingest
from marketdata.utils.files import atomic_write_parquet, compute_file_sha256, replace_file
from marketdata.utils.insumos import insumo

CATALOG = Path(insumo("v17_catalogo_controles"))
LIVE_RULES = Path("versionado/live/regras_curadas.json")  # rules the researcher approved reading the curation queue of a live update; the v17 catalog never changes
EVIDENCE_DATES = Path("versionado/live/datas_de_prova.json")  # rules of the v17 catalog whose proof the researcher dated earlier: the catalog file never changes
APPLIED_RULES = "regras_curadas_aplicadas.json"
POLICY_PROOFS = Path("versionado/live/politica_controles_provas.json")  # documents a measurement showed unchanged by a change of the live control policy
# ingest.control_policy() when the ledger began (11/12/2026): the policy of every controls file written before it
POLICY_BEFORE_LEDGER = {"owners_total_without_nci": {"version": "owners-total-without-nci-v12-20261016"},
                        "equity_supported_by_subaccounts": {"version": "equity-supported-by-subaccounts-v15-20261024"},
                        "mechanical_zero_windows": {"version": "mechanical-zero-windows-v17-20261030"}}  # the curated rules a controls file was written with, next to it in the inputs of a vintage
REGISTRATION_YEARS = 4  # a CVM registration brings the statements of at most the three fiscal years before it


def evidence_dates(root: Path) -> list:
    """The entries of EVIDENCE_DATES, one per document: the rules of the v17 catalog that reach it take the date of an earlier proof."""
    path = Path(root) / EVIDENCE_DATES
    return json.loads(path.read_text("utf8"))["documentos"] if path.exists() else []


def with_evidence_dates(rules: list, entries: list) -> list:
    """``rules`` with evidence_available_date, reason and source_location of each entry in the rules it names (document, version and rule id prefix), as the
    v17 did for two documents of the same company: a second rule on the same row would be a conflict. Every named rule must have the date the entry
    replaces, and the new date must be earlier; an entry that names no rule stops. An entry with "valores" ({canonical_id: value in reais}) reaches only the
    rules of those rows, all of them, and puts the value in the place of the scale factor: the catalog's rule scaled a number the document itself
    contradicts, so the date may stay the same."""
    out = list(rules)
    for entry in entries:
        key, values = (str(entry["document_id"]), int(entry["filing_version"])), entry.get("valores")
        found = [i for i, r in enumerate(out) if r["rule_id"].startswith(entry["prefixo"]) and rule_document(r) == key
                 and (values is None or r["match"]["canonical_id"] in values)]
        in_time = entry["para"] < entry["de"] if values is None else entry["para"] <= entry["de"]
        if not found or {out[i]["evidence_available_date"] for i in found} != {entry["de"]} or not in_time:
            raise ValueError(f"{EVIDENCE_DATES}: {entry['document_id']} v{entry['filing_version']}: {len(found)} regras {entry['prefixo']} no catálogo, que "
                             f"precisam ter a data {entry['de']}, e a data nova tem de ser anterior")
        if values is not None and (sorted(out[i]["match"]["canonical_id"] for i in found) != sorted(values) or not all("factor" in out[i] for i in found)):
            raise ValueError(f"{EVIDENCE_DATES}: {entry['document_id']} v{entry['filing_version']}: cada linha de valores precisa de uma regra de escala no catálogo")
        for i in found:
            rule = out[i] | {"evidence_available_date": entry["para"], "reason": entry["reason"], "source_location": entry["source_location"]}
            if values is not None:
                rule = {k: v for k, v in rule.items() if k != "factor"} | {"corrected_value": values[rule["match"]["canonical_id"]]}
            out[i] = rule
    return out


def redated_documents(before: list, now: list, known: set) -> list:
    """Documents of a run whose entries of EVIDENCE_DATES differ from those its controls were written with."""
    def key(entry):
        return str(entry["document_id"]), int(entry["filing_version"])

    return sorted({key(e) for e in [*before, *now] if (e in before) != (e in now)} & known)


def release_catalog(root: Path, dates: Optional[list] = None) -> dict:
    """The v17 catalog, with the proof dates of EVIDENCE_DATES (or of ``dates``, those an earlier run was written with), plus the curated rules of the live updates. A rule id already in the catalog stops the preparation: a curated rule adds, it never replaces.
    The catalog reaches the rows of new documents; a curated rule that reaches a document of the earlier run is applied by refreshed_controls."""
    catalog = json.loads((Path(root) / CATALOG).read_text("utf8"))
    dates = evidence_dates(root) if dates is None else dates
    if dates:
        catalog = catalog | {"rules": with_evidence_dates(catalog["rules"], dates)}
    path = Path(root) / LIVE_RULES
    if not path.exists():
        return catalog
    added = json.loads(path.read_text("utf8"))["rules"]
    ids = [r["rule_id"] for r in catalog["rules"]] + [r["rule_id"] for r in added]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{LIVE_RULES}: regra com o id de outra regra")
    if unread := [r["rule_id"] for r in added if r.get("review_status") != "approved"]:
        raise ValueError(f"{LIVE_RULES}: {len(unread)} regras sem aprovação, como {unread[0]}")
    return catalog | {"rules": catalog["rules"] + added}


FIRST_VERSION_RULES = "regras_copiadas_versao1.json"  # marketdata/live/versao1.py COPIED: control rules copied to the RAD first versions, next to the controls


def first_version_rules(controls: Path) -> list:
    """The control rules copied to RAD first versions (marketdata/live/versao1.py), next to the controls of a run; empty when the run has none.
    A vintage adds them to the catalog, so a control done again keeps them, and carries the file to its own inputs."""
    path = Path(controls).parent / FIRST_VERSION_RULES
    return json.loads(path.read_text("utf8"))["rules"] if path.exists() else []


def curated_rules(root: Path) -> list:
    path = Path(root) / LIVE_RULES
    return json.loads(path.read_text("utf8"))["rules"] if path.exists() else []


def rule_digest(rule: dict) -> str:
    return hashlib.sha256(json.dumps(rule, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def rule_document(rule: dict) -> tuple:
    """(document_id, filing_version) the rule reaches: every rule selects one row of one version of one document (accounting_controls.SELECTORS)."""
    return str(rule["match"]["document_id"]), int(rule["match"]["filing_version"])


def by_document(rules: list) -> dict:
    out = {}
    for rule in rules:
        out.setdefault(rule_document(rule), []).append(rule)
    return out


def known_documents(paths: list) -> set:
    """(document_id, filing_version) of the documents lists of a run, both views."""
    frame = pl.concat([pl.read_parquet(p, columns=["document_id", "filing_version"]).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64))
                       for p in paths])
    return set(frame.unique().iter_rows())


def applied_ledger(controls: Path) -> Optional[list]:
    """The curated rules the controls file next to it was written with (APPLIED_RULES), or None for a file from before the ledger: the v17 one, or that of a
    vintage prepared before 11/12/2026."""
    path = Path(controls).parent / APPLIED_RULES
    return json.loads(path.read_text("utf8"))["regras"] if path.exists() else None


def ledger_dates(controls: Path) -> list:
    """The entries of EVIDENCE_DATES the controls file next to it was written with; none for a ledger, or a file, from before 24/12/2026."""
    path = Path(controls).parent / APPLIED_RULES
    return json.loads(path.read_text("utf8")).get("datas_de_prova", []) if path.exists() else []


def documentary_keys(catalog: dict) -> set:
    """(document_id, filing_version) of every document a rule that takes a row out without a value reaches: the documents a live control policy can change."""
    return {rule_document(r) for r in catalog["rules"] if r.get("action", "correct") in ingest.DOCUMENTARY_ACTIONS}


def proven_unchanged(root: Path, before: dict, after: dict) -> set:
    """Documents POLICY_PROOFS shows unchanged when their controls go from the policy ``before`` to ``after``, done again whole from the released rows."""
    path = Path(root) / POLICY_PROOFS
    proofs = json.loads(path.read_text("utf8"))["provas"] if path.exists() else []
    out = set()
    for proof in proofs:
        if proof["de"] == before and proof["para"] == after:
            out |= {(d.rsplit(" v", 1)[0], int(d.rsplit(" v", 1)[1])) for d in proof["documentos_sem_mudanca"]}
    return out


def policy_stale(root: Path, catalog: dict, before: dict, known: set) -> list:
    """Documents of a run whose controls the change of policy from ``before`` to the current one may change and no proof shows unchanged. A change in the
    engine's keys (ingest.CONTROL_RULES) is not handled here: it stops."""
    after = ingest.control_policy()
    if before == after:
        return []
    if {k: v for k, v in before.items() if k not in ingest.LIVE_KEYS} != ingest.CONTROL_RULES:
        raise RuntimeError(f"os controles foram escritos com outras chaves do motor ({before} contra {after}): refaça os controles de todos os documentos")
    return sorted((documentary_keys(catalog) & known) - proven_unchanged(root, before, after))


def ledger_policy(controls: Path) -> dict:
    """The control policy (ingest.control_policy()) the controls file next to it was written with; for a file from before the ledger, POLICY_BEFORE_LEDGER."""
    path = Path(controls).parent / APPLIED_RULES
    return json.loads(path.read_text("utf8")).get("politica", POLICY_BEFORE_LEDGER) if path.exists() else POLICY_BEFORE_LEDGER


def write_ledger(inputs: Path, rules: list, allowance: Optional[dict] = None, dates: Optional[list] = None) -> dict:
    """APPLIED_RULES next to the controls: the curated rules, the policy and the proof dates (EVIDENCE_DATES) they were written with, and, when given, the sha256 of the comparison
    allowance the controls read (revisão do PR 115, M3: a change of policy B would otherwise not be seen)."""
    target = Path(inputs) / APPLIED_RULES
    data = {"regras": rules, "politica": ingest.control_policy()}
    if allowance is not None:
        data["tolerancia_sha256"] = allowance_digest(allowance)
    if dates:
        data["datas_de_prova"] = dates
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    return {"arquivo": str(target), "regras": len(rules), "sha256": compute_file_sha256(target)}


def allowance_digest(allowance: dict) -> str:
    return hashlib.sha256(json.dumps(allowance, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def rules_in_run(rules: list, known: set) -> dict:
    """How many curated rules reach a document of the run, in how many documents, and the documents of rules the run does not have, with their rule
    count (revisão do PR 115, C2): the receipt and the guard say what was applied, not only how many rules exist."""
    docs = by_document(rules)
    outside = {f"{d} v{v}": len(r) for (d, v), r in sorted(docs.items()) if (d, v) not in known}
    inside = [k for k in docs if k in known]
    return {"regras_curadas": len(rules), "regras_na_rodada": sum(len(docs[k]) for k in inside), "documentos_na_rodada": len(inside),
            "documentos_de_regra_fora_da_rodada": outside}


def unapplied(rules: list, ledger: Optional[list], controls: Path, documents: list) -> list:
    """The curated rules that reach a document of a run and are not in its controls: missing from the row they select (applied_rule_ids), or, when the run has a
    ledger, written there with other content. A run that reads such controls would leave the rule out in silence, so update.py stops on any (brecha das PENDENCIAS, 11/12/2026)."""
    if not rules:
        return []
    known = known_documents(documents)
    reaching = [r for r in rules if rule_document(r) in known]
    if not reaching:
        return []
    ids = {r["match"]["canonical_id"] for r in reaching}
    missing = set(unapplied_in(pl.scan_parquet(controls).select("canonical_id", "treatment_timeline").filter(pl.col("canonical_id").is_in(ids)).collect(), reaching))
    written = {r["rule_id"]: rule_digest(r) for r in ledger} if ledger is not None else None
    return sorted(r["rule_id"] for r in reaching if r["rule_id"] in missing or (written is not None and written.get(r["rule_id"]) != rule_digest(r)))


def unapplied_in(controls: pl.DataFrame, rules: list) -> list:
    """The rules whose id is not among the rules the row they select shows, at any date of its timeline."""
    found = controls.filter(pl.col("canonical_id").is_in([r["match"]["canonical_id"] for r in rules]))
    present = {(row["canonical_id"], rule) for row in found.iter_rows(named=True) for rule in _row_ids(row)}
    return sorted(r["rule_id"] for r in rules if (r["match"]["canonical_id"], r["rule_id"]) not in present)


def _row_ids(row: dict) -> set:
    """The rule ids of one controls row. The controls file of a run keeps five columns (canonical_id, company_id, raw_analytic_value, raw_quality_status and
    treatment_timeline: conferência R1, 11/12/2026), so the ids come from the timeline; applied_rule_ids counts too when the frame has it."""
    ids = set(row.get("applied_rule_ids") or [])
    for step in json.loads(row.get("treatment_timeline") or "[]"):
        ids |= set(step.get("applied_rule_ids") or [])
    return ids


def stale_documents(rules: list, ledger: Optional[list], known: set) -> list:
    """Documents of the earlier run whose curated rules may differ from those its controls were written with. With a ledger, those whose rules (ids and content)
    differ from the ledger's; without one, every document a curated rule reaches, checked by refreshed_controls against the file itself."""
    now, before = by_document(rules), by_document(ledger or [])
    keys = sorted((set(now) | set(before)) & known)
    if ledger is None:
        return [k for k in keys if k in now]
    return [k for k in keys if sorted(map(rule_digest, now.get(k, []))) != sorted(map(rule_digest, before.get(k, [])))]


def _ids_in(frame: pl.DataFrame) -> set:
    """Every rule id a controls frame shows, at any date of its timelines."""
    return {i for row in frame.iter_rows(named=True) for i in _row_ids(row)}


VINTAGE_WAY_OUT = ("regra curada ou política dos controles nova ou mudada em documento que a rodada anterior já tem, sem prova de que a safra o refaz; "
                   "prepare a partir da rodada anterior à safra que trouxe o documento: ")
FULL_WAY_OUT = ("preparo completo: regra curada ou política dos controles nova em documento da v17 que as tabelas liberadas não refazem com prova; não há "
                "rodada anterior a usar: o caso vai ao pesquisador, com o documento, antes de preparar (revisão do PR 115, C3): ")


ENGINE_WARNINGS = {"owners_equal_total_no_nci_proven"}  # the only control warning the engine reads (knowledge_quarters); the others only go to the lineage


def warnings_only(existing: pl.DataFrame, again: pl.DataFrame) -> Optional[list]:
    """The rows of ``existing`` that ``again`` gives back except for warnings the engine does not read, each with the two lists of warnings; None when
    anything else differs (value, status, restriction, rule, scale, date, or a row). Both frames have the columns of the controls, in the order of canonical_id."""
    if existing.columns != again.columns or existing["canonical_id"].to_list() != again["canonical_id"].to_list():
        return None
    if not existing.drop("treatment_timeline").equals(again.drop("treatment_timeline")):
        return None
    out = []
    for name, a, b in zip(existing["canonical_id"], existing["treatment_timeline"], again["treatment_timeline"]):
        if a == b:
            continue
        steps = [json.loads(x or "[]") for x in (a, b)]
        warnings = [[sorted(step.pop("control_warnings", None) or []) for step in side] for side in steps]
        if steps[0] != steps[1] or any((set(x) ^ set(y)) & ENGINE_WARNINGS for x, y in zip(*warnings)):
            return None
        out.append({"canonical_id": name, "antes": warnings[0], "refeito": warnings[1]})
    return out


def _distinct_steps(text: Optional[str]) -> Optional[str]:
    """A treatment_timeline without the steps equal, in everything but the date, to the one just before: a step that goes back to an older state stays."""
    steps = json.loads(text or "[]")
    kept = [s for i, s in enumerate(steps) if not i or s | {"available_date": None} != steps[i - 1] | {"available_date": None}]
    return text if len(kept) == len(steps) else json.dumps(kept, ensure_ascii=False)


def without_repeated_steps(frame: pl.DataFrame) -> pl.DataFrame:
    """The controls with _distinct_steps in every history. The control of a document writes a step for all of its rows at the date of each rule, also in the
    rows the rule does not change: there, the step repeats the one before, and the row reads the same at any cutoff with it or without it. Only for the
    comparison: the file written keeps the history as the control wrote it."""
    return frame.with_columns(pl.col("treatment_timeline").map_elements(_distinct_steps, return_dtype=pl.String))


def repeated_steps(existing: pl.DataFrame, again: pl.DataFrame) -> list:
    """The rows whose two histories only agree without the repeated steps, each with the dates of the steps of both sides; ``antes`` is None for a row of
    ``again`` the file does not have. A row with the same history on both sides, repeated steps included, does not enter."""
    file = dict(existing.select("canonical_id", "treatment_timeline").iter_rows())

    def dates(text: Optional[str]) -> Optional[list]:
        return None if text is None else [step["available_date"] for step in json.loads(text)]

    return [{"canonical_id": name, "antes": dates(file.get(name)), "refeito": dates(text)} for name, text in again.select("canonical_id", "treatment_timeline").iter_rows()
            if dates(file.get(name)) != dates(text)]


def refreshed_controls(old: pl.DataFrame, rows: dict, catalog: dict, rules: list, ledger: Optional[list], basic_config: dict, allowance: dict,
                       before_live: Optional[dict] = None, way_out: str = VINTAGE_WAY_OUT, source: str = "a safra",
                       before_catalog: Optional[dict] = None, failed: Optional[list] = None) -> tuple:
    """The controls of documents of the earlier run done again with the current curated rules and control policy. ``rows`` holds the released rows of each
    document, from the vintage; ``before_live`` the live part of the policy the earlier controls were written with (ingest.LIVE_CONTROL_RULES then), None for
    the current one; ``before_catalog`` the catalog with the proof dates they were written with (EVIDENCE_DATES), None for ``catalog``.

    Before a document is replaced, its controls done again as the earlier run did them (the ledger's rules, or, without one, the current rules whose ids its
    rows show, and the earlier policy) must give back, column by column, every row the file has of it, and touch no row the file lacks: only then do the rows
    of the vintage prove to be those the file was written from, and only the rules or the policy change. The file of a run keeps the rows a control touched
    and the accounts of the equations; that of v17 keeps the sum of the rules since v12 (kept_controls), so the new rows are those the file had, done again,
    plus those a control now touches. A document whose rows differ only in a warning the engine does not read (warnings_only) is done again too, and its
    receipt lists each one in so_aviso_diferente (pesquisador, cartão de 23/12/2026). The proof reads the histories without the steps that repeat the one
    before (without_repeated_steps): v17 wrote some documents without them (115809 v2, BrasilAgro, in 24/12/2026), and the receipt lists each row
    that differs only by them, with the dates of both sides, in passo_repetido. A document already up to date stays. A document missing
    from the vintage, or one that does not give its rows back, stops the preparation; with ``failed``, a list, the problems go to it instead, for the caller that goes on to the next batch and stops
    after the last one. Returns the new frame and the receipt."""
    curated_ids = {r["rule_id"] for r in rules}
    v17 = [r for r in catalog["rules"] if r["rule_id"] not in curated_ids]
    v17_ids = {r["rule_id"] for r in v17}
    v17_before = v17 if before_catalog is None else [r for r in before_catalog["rules"] if r["rule_id"] in v17_ids]
    receipt, replaced, problems = {}, {}, []
    # every rule names its document and version, so a document's rows give the same result with its own rules as with the whole catalog, whose reading for each
    # document took most of the time of a full preparation (B1 of 25/12/2026: 1.104 documents, 77 minutes); the callers validate the whole catalog once
    of_now, of_v17_before, of_ledger = (by_document(x) for x in (v17 + rules, v17_before, ledger or []))

    def shaped(frame: pl.DataFrame) -> pl.DataFrame:
        return frame.select(old.columns).cast(old.schema).sort("canonical_id")

    for key, frame in sorted(rows.items()):
        name = f"{key[0]} v{key[1]}"
        if frame is None or not frame.height:
            mine = [r for r in rules if rule_document(r) == key]
            if ledger is None and before_live is None and mine and not unapplied_in(old, mine):  # a file from before the ledger: the rules are in the rows they select
                receipt[name] = {"estado": "em_dia_pela_marca", "regras": sorted(r["rule_id"] for r in mine)}
                continue
            problems.append(f"{name}: {source} não traz o documento")
            continue
        current = ingest.accounting_controls(frame, catalog | {"rules": of_now.get(key, [])}, basic_config, allowance)
        existing = old.filter(pl.col("canonical_id").is_in(current["canonical_id"].to_list())).sort("canonical_id")
        ids = existing["canonical_id"].to_list()
        inside = pl.col("canonical_id").is_in(ids)
        new = shaped(pl.concat([current.filter(inside), current.filter(touched() & ~inside)]))
        if new.equals(existing):
            receipt[name] = {"estado": "em_dia", "linhas": existing.height}
            continue
        shown = _ids_in(existing) - v17_ids
        if ledger is None:
            earlier = [r for r in rules if r["rule_id"] in shown and rule_document(r) == key]
            gone = sorted(shown - {r["rule_id"] for r in rules})
            if gone:
                problems.append(f"{name}: os controles trazem regra curada que não existe mais ({gone[:3]})")
                continue
        else:
            earlier = of_ledger.get(key, [])
        before = ingest.accounting_controls(frame, catalog | {"rules": of_v17_before.get(key, []) + earlier}, basic_config, allowance, live=before_live)
        again = shaped(before.filter(inside))
        outside, notices, repeated = before.filter(touched() & ~inside), [], []
        if not again.equals(existing) or outside.height:
            repeated = repeated_steps(existing, pl.concat([again, shaped(outside)]))
            existing, again, outside = (without_repeated_steps(f) for f in (existing, again, outside))
            outside = outside.filter(touched())
            notices = [] if again.equals(existing) else warnings_only(existing, again)
        if notices is None or outside.height:
            problems.append(f"{name}: as linhas lidas ({source}) não devolvem os controles da rodada anterior")
            continue
        replaced[key] = (ids, new)
        receipt[name] = {"estado": "refeito", "linhas": {"antes": existing.height, "depois": new.height},
                         "regras": sorted(r["rule_id"] for r in rules if rule_document(r) == key)} | ({"so_aviso_diferente": notices} if notices else {})
        if repeated:
            receipt[name]["passo_repetido"] = repeated
    if problems and failed is None:
        raise RuntimeError(way_out + "; ".join(problems))
    (failed if failed is not None else []).extend(problems)
    if not replaced:
        return old, receipt
    out = pl.concat([old.filter(~pl.col("canonical_id").is_in([i for ids, _ in replaced.values() for i in ids])), *[new for _, new in replaced.values()]]).sort("canonical_id")
    if out["canonical_id"].is_duplicated().any():
        raise ValueError("controles: linhas repetidas")
    return out, receipt


# what the controls read of a released row: two copies of a canonical_id that differ in any of these stop the full preparation (revisão do PR 115, C1)
RELEASED_CONTENT = ("raw_analytic_value", "analytic_value", "raw_quality_status", "quality_status", "account_code", "account_name", "statement_type",
                    "consolidated", "reference_date", "start_date", "end_date", "exercise_order", "equity_column", "scale", "currency")


def released_document_rows(paths: list, keys: list, shapes: Optional[list] = None) -> dict:
    """The released rows of each (document_id, filing_version) of ``keys`` in the released tables of v17 (accounting_released, which keep every version,
    marketdata/live/update.py RELEASED), for a full preparation. A vintage brings only the archives of its seven years, and the curated rules reach older
    documents (fase F, bloqueio B1, 19/12/2026). One row per canonical_id, as versao1.stored_rows; the same canonical_id in two tables with a different
    content (RELEASED_CONTENT, the columns all of them have) stops, as ingest.component_rows does: which copy comes first is not a rule. None for a key no
    table has: refreshed_controls stops on it. ``shapes``: empty frames of the tables, for a part of the keys to come with the columns and types of the whole."""
    keys = sorted(set(keys))
    if not keys:
        return {}
    ids = sorted({d for d, _ in keys})
    frames = []
    for path in paths:
        part = (pl.scan_parquet(path).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64))
                .filter(pl.col("document_id").is_in(ids)).collect())
        if part.height:
            frames.append(part)
    every = None
    if frames:
        frames = [*(shapes or []), *frames]
        every = pl.concat(frames, how="diagonal_relaxed")
        shared = [c for c in RELEASED_CONTENT if all(c in f.columns for f in frames)]
        content = every.select("canonical_id", *[pl.col(c).cast(pl.String) for c in shared]).unique()
        clash = content.filter(pl.col("canonical_id").is_duplicated())["canonical_id"].unique().sort().to_list()
        if clash:
            raise ValueError(f"tabelas liberadas: {len(clash)} canonical_id com conteúdo diferente entre arquivos ({clash[:5]}); "
                             "o preparo completo não escolhe uma cópia")
        every = every.unique("canonical_id", keep="first", maintain_order=True)
    out = {}
    for key in keys:
        part = every.filter((pl.col("document_id") == key[0]) & (pl.col("filing_version") == key[1])) if every is not None else None
        out[key] = part if part is not None and part.height else None
    return out


ROWS_PER_BATCH = 400_000  # released rows held at a time; the 2.597 documents of 26/12/2026 together took over 4 GB
ROWS_PER_PART = 200_000  # rows of the controls file sorted at a time


class ReleasedRows:
    """The released_document_rows of ``keys`` in batches of ROWS_PER_BATCH, in the order of the keys: iterating gives one dict per batch. Each document comes with the
    rows, columns and types it has when all are read at once."""

    def __init__(self, paths: list, keys: list, limit: int = ROWS_PER_BATCH):
        keys, ids = sorted(set(keys)), sorted({d for d, _ in keys})
        heights, self.tables, self.shapes = {}, {}, []
        for path in paths if ids else []:
            table = pl.scan_parquet(path).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64))
            found = table.select("document_id", "filing_version").filter(pl.col("document_id").is_in(ids)).group_by("document_id", "filing_version").len().collect()
            if not found.height:
                continue
            self.shapes.append(table.head(0).collect())
            self.tables[path] = {(d, v) for d, v, _ in found.iter_rows()}
            for d, v, n in found.iter_rows():
                heights[d, v] = heights.get((d, v), 0) + n
        self.present, self.batches, size = set(keys) & set(heights), [], 0
        for key in keys:
            if not self.batches or size + heights.get(key, 0) > limit:
                self.batches.append([])
                size = 0
            self.batches[-1].append(key)
            size += heights.get(key, 0)

    def __iter__(self):
        for keys in self.batches:
            yield released_document_rows([p for p, has in self.tables.items() if has & set(keys)], keys, self.shapes)

    def without_row(self, rules: list) -> list:
        """The rules that reach a document the tables have and select a row they lack in it."""
        mine = sorted((r for r in rules if rule_document(r) in self.present), key=rule_document)
        ids, found = [r["match"]["canonical_id"] for r in mine], set()
        for path in self.tables if ids else []:
            rows = pl.scan_parquet(path).select("canonical_id", pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64))
            found |= set(rows.filter(pl.col("canonical_id").is_in(ids)).collect().iter_rows())
        return [r for r in mine if (r["match"]["canonical_id"], *rule_document(r)) not in found]


def refreshed_file(controls: Path, batches, rules: list, target: Path, refresh) -> tuple:
    """refreshed_controls over the released rows of ReleasedRows, written to ``target``: the same rows in the same order as with the whole file and every document in
    memory. Each batch reads only its rows of ``controls`` and leaves the result on disk; the file is then sorted and written in parts. ``refresh(old, rows, failed)``
    is refreshed_controls with everything else set. Returns the receipt and the number of rows; the problems of every batch stop it together."""
    mine, receipt, failed, seen, written = by_document(rules), {}, [], [], []
    with tempfile.TemporaryDirectory(prefix="controles_", dir=target.parent) as folder:
        folder = Path(folder)
        for rows in batches:
            ids = {i for frame in rows.values() if frame is not None for i in frame["canonical_id"].to_list()}
            ids |= {r["match"]["canonical_id"] for key in rows for r in mine.get(key, [])}
            old = pl.scan_parquet(controls).filter(pl.col("canonical_id").is_in(sorted(ids))).collect()
            new, done = refresh(old, rows, failed)
            receipt |= done
            if any(d["estado"] == "refeito" for d in done.values()):
                seen += old["canonical_id"].to_list()
                written.append(folder / f"lote_{len(written)}.parquet")
                new.write_parquet(written[-1])
        if failed:
            raise RuntimeError(FULL_WAY_OUT + "; ".join(failed))
        if not written:
            old = pl.read_parquet(controls)
            atomic_write_parquet(target, old)
            return receipt, old.height
        kept, again = pl.scan_parquet(controls).filter(~pl.col("canonical_id").is_in(seen)), pl.scan_parquet(written)
        ids = pl.concat([kept.select("canonical_id").collect(), again.select("canonical_id").collect()])["canonical_id"].sort()
        if ids.is_duplicated().any():
            raise ValueError("controles: linhas repetidas")
        edges, parts = [*ids.gather_every(ROWS_PER_PART).to_list(), None], []
        for first, after in zip(edges, edges[1:]):
            inside = (pl.col("canonical_id") >= first) & (pl.lit(True) if after is None else pl.col("canonical_id") < after)
            parts.append(folder / f"parte_{len(parts):05d}.parquet")
            pl.concat([kept.filter(inside).collect(), again.filter(inside).collect()]).sort("canonical_id").write_parquet(parts[-1])
        pl.scan_parquet(parts).sink_parquet(folder / "inteiro.parquet", compression="zstd", row_group_size=100_000)
        replace_file(folder / "inteiro.parquet", target)
        return receipt, ids.len()


def full_controls(root: Path, controls: Path, documents: list, released_paths, basic_config: dict, allowance: dict, inputs: Path) -> Optional[dict]:
    """The controls of a full preparation (update.prepare, from the v17 inputs) with the curated rules and the current control policy. Before 19/12/2026
    the full preparation read the v17 file as it is and update.curated_rules_guard stopped it whenever a curated rule reached a v17 document, and the way out
    (a vintage from it) only had the rows of the vintage's seven years. Here the documents a curated rule or the change of policy reaches are done again
    from their released rows (released_document_rows), with the proof of refreshed_controls: done again as the file was written, they must give back its
    rows, column by column, and only then the rules change. The curated rules go to APPLIED_RULES next to the new file, as a vintage does.

    ``documents``: the documents lists of the run (both views); ``released_paths``: a callable that returns the released tables, called only when some
    document is reached. Returns None, and the preparation reads the v17 file as before, when there is no curated rule and the policy is that of the file."""
    controls, inputs = Path(controls), Path(inputs)
    rules = curated_rules(root)
    policy = ledger_policy(controls)
    dates, dates_before = evidence_dates(root), ledger_dates(controls)
    if not rules and policy == ingest.control_policy() and dates == dates_before:
        return None
    ledger = applied_ledger(controls)
    copied = first_version_rules(controls)
    catalog = release_catalog(root)
    catalog = catalog | {"rules": catalog["rules"] + copied}
    run_documents = known_documents(documents)
    by_policy = policy_stale(root, catalog, policy, run_documents)
    before_live = None if policy == ingest.control_policy() else {k: v for k, v in policy.items() if k in ingest.LIVE_KEYS}
    redated = redated_documents(dates_before, dates, run_documents)
    before_catalog = release_catalog(root, dates_before) if redated else None
    if redated and copied:
        before_catalog = before_catalog | {"rules": before_catalog["rules"] + copied}
    stale = sorted(set(stale_documents(rules, ledger, run_documents)) | set(by_policy) | set(redated))
    rows = ReleasedRows(released_paths() if stale else [], stale)
    absent = ["{} v{} ({}, {})".format(*rule_document(r), r["rule_id"], r["match"]["canonical_id"]) for r in rows.without_row(rules)]
    if absent:  # M1 of the review of PR 115: a rule whose row the released tables lack stops here, with its document, and not at the guard
        raise RuntimeError(f"preparo completo: {len(absent)} regras curadas selecionam linha que as tabelas liberadas da v17 não têm: {absent[:5]}")
    ingest.validated_rules(catalog)
    target = inputs / controls.name
    receipt, height = refreshed_file(controls, rows, rules, target, lambda old, part, failed: refreshed_controls(
        old, part, catalog, rules, ledger, basic_config, allowance, before_live, source="a v17 liberada", before_catalog=before_catalog, failed=failed))
    out = {"controles": str(target), "controles_refeitos": receipt, "regras_curadas": write_ledger(inputs, rules, allowance, dates),
           "datas_de_prova": {"antes": dates_before, "depois": dates},
           "regras_na_rodada": rules_in_run(rules, run_documents),
           "politica_dos_controles": {"antes": policy, "depois": ingest.control_policy(), "documentos_refeitos_pela_politica": [f"{d} v{v}" for d, v in by_policy],
                                      "tolerancia_sha256": allowance_digest(allowance)},
           "linhas": {"antes": pl.scan_parquet(controls).select(pl.len()).collect().item(), "depois": height}}
    if copied:
        (inputs / FIRST_VERSION_RULES).write_bytes((controls.parent / FIRST_VERSION_RULES).read_bytes())
        out["regras_copiadas_versao1"] = len(copied)
    return out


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
    control touched gives the engine the same cell, in the file or out of it: that is what versionado/audits/atualizacao_20261031/conferir_safra.py proves."""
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
    """Writes to ``inputs`` the accounts, documents and controls of a run: those of the earlier run plus the new documents of ``vintage``, and the controls of the
    earlier documents that a new or changed curated rule reaches done again (refreshed_controls). The curated rules the controls were written with go to
    APPLIED_RULES, next to them. A vintage with no new document is accepted when a curated rule changed: the run then differs from the earlier one only there.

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
    rules = curated_rules(root)
    dates, dates_before = evidence_dates(root), ledger_dates(controls)
    ledger = applied_ledger(controls)
    copied = first_version_rules(controls)
    catalog = release_catalog(root)
    catalog = catalog | {"rules": catalog["rules"] + copied}  # the curated rules copied to first versions of the RAD (marketdata/live/versao1.py) stay with their rows
    run_documents = known_documents([runs[v]["documents"] for v in runs])
    # a change of the live control policy reaches every document a documentary rule reaches, old ones too: those no proof shows unchanged are done again
    policy = ledger_policy(controls)
    by_policy = policy_stale(root, catalog, policy, run_documents)
    before_live = None if policy == ingest.control_policy() else {k: v for k, v in policy.items() if k in ingest.LIVE_KEYS}
    redated = redated_documents(dates_before, dates, run_documents)
    before_catalog = release_catalog(root, dates_before) if redated else None
    if redated and copied:
        before_catalog = before_catalog | {"rules": before_catalog["rules"] + copied}
    stale = sorted(set(stale_documents(rules, ledger, run_documents)) | set(by_policy) | set(redated))
    receipt["politica_dos_controles"] = {"antes": policy, "depois": ingest.control_policy(), "documentos_refeitos_pela_politica": [f"{d} v{v}" for d, v in by_policy]}
    if not wanted and not stale:
        raise RuntimeError("a safra não traz documento novo das companhias selecionadas, e nenhuma regra curada nem a política dos controles nem data de prova mudou em documento da rodada anterior")
    everything = released(found, sorted(set(wanted) | {d for d, _ in stale}), reference)
    frames = {name: part for name, frame in everything.items() if (part := frame.filter(pl.col("document_id").cast(pl.String).is_in(wanted))).height}
    arrived = {d for frame in frames.values() for d in frame["document_id"].cast(pl.String).unique().to_list()}
    receipt["sem_linhas"] = sorted(set(wanted) - arrived)
    basic_config = json.loads(Path(next(stage["config"] for config in runs.values() for stage in config["stages"] if stage["engine"] == "basic")).read_text("utf8"))
    if wanted:
        folder = ingest.write_release_folder(work / "liberado", frames, root)
        minority = ingest.minority_rows(list(frames.values()))
        new_documents = None
        for variant, config in runs.items():
            for stage in config["stages"]:
                accounts, documents = ingest.project(folder, stage, work / "projecao" / variant)
                if stage["engine"] == "basic":
                    new_documents = documents if new_documents is None else new_documents
                source = Path(stage["accounts"])
                frame = ingest.append(source, ingest.with_minority(accounts, minority), f"{variant} {stage['name']}")
                atomic_write_parquet(inputs / source.name, frame)
                receipt["linhas"][f"{variant}_{stage['name']}"] = frame.height
                receipt["trocas"][str(source)] = str(inputs / source.name)
        for variant, config in runs.items():
            source = Path(config["documents"])
            receipt["linhas"][f"documentos_{variant}"] = appended_documents(source, new_documents, inputs / source.name)
            receipt["trocas"][str(source)] = str(inputs / source.name)
    else:  # only the controls change: the other inputs are those of the earlier run, in the new folder, because its configurations point there
        for source in [Path(stage["accounts"]) for config in runs.values() for stage in config["stages"]] + [Path(config["documents"]) for config in runs.values()]:
            if str(source) not in receipt["trocas"]:
                shutil.copyfile(source, inputs / source.name)
                receipt["trocas"][str(source)] = str(inputs / source.name)
    target = inputs / Path(controls).name
    rows = {key: pl.concat([f.filter((pl.col("document_id").cast(pl.String) == key[0]) & (pl.col("filing_version").cast(pl.Int64) == key[1])) for f in everything.values()],
                           how="diagonal_relaxed").with_columns(pl.col("document_id").cast(pl.String)) if everything else None for key in stale}
    ingest.validated_rules(catalog)
    refreshed, receipt["controles_refeitos"] = refreshed_controls(pl.read_parquet(controls), rows, catalog, rules, ledger, basic_config, allowance, before_live,
                                                                           before_catalog=before_catalog)
    atomic_write_parquet(target, refreshed)
    receipt["linhas"]["controles"] = (appended_controls(target, frames, catalog, basic_config, allowance, target) if wanted
                                      else {"antes": pl.read_parquet(controls).height, "depois": refreshed.height})
    receipt["trocas"][str(controls)] = str(target)
    receipt["regras_curadas"] = write_ledger(inputs, rules, allowance, dates)
    receipt["datas_de_prova"] = {"antes": dates_before, "depois": dates}
    if copied:
        (inputs / FIRST_VERSION_RULES).write_bytes((Path(controls).parent / FIRST_VERSION_RULES).read_bytes())
        receipt["regras_copiadas_versao1"] = len(copied)
    return receipt
