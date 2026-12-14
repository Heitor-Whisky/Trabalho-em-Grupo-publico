"""Configured, resumable research layer over immutable treated accounting files.

Run with python -m marketdata.services.quarterly_research CONFIG [--companies ID ...].
Account definitions and ratio recipes are supplied externally, not issuer-specific.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import polars as pl

from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, Cell, quarter_end, quarter_start
from marketdata.utils.files import compute_file_sha256, atomic_write_bytes


def dump(path, obj):
    atomic_write_bytes(path, json.dumps(obj, ensure_ascii=False, indent=2, default=str).encode("utf8"))


def frame(rows):
    return pl.DataFrame(rows, infer_schema_length=None)


def save_table(path, df):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".partial.parquet")
    df.write_parquet(tmp, compression="zstd")
    tmp.replace(path)


def document_key_expr():
    return pl.concat_str([pl.col(c).cast(pl.String).fill_null("") for c in
        ("company_id", "document_type", "reference_date", "filing_version", "document_id")], separator="|").alias("document_key")


def ratio(numerator, denominator, formula, positive=True):
    reasons = numerator.reasons | denominator.reasons
    signatures = numerator.signatures | denominator.signatures
    if len({s[3:] for s in signatures}) > 1:
        reasons |= {"incompatible_units_or_regime"}
    if numerator.value is None or denominator.value is None:
        reasons |= {"missing_or_restricted_component"}
    elif (positive and denominator.value <= 0) or denominator.value == 0:
        reasons |= {"nonpositive_denominator"}
    value = None if reasons else numerator.value / denominator.value
    return Cell(value, reasons, numerator.origins | denominator.origins, signatures, formula,
                {"method": formula, "numerator": numerator.calculation, "denominator": denominator.calculation})


def restated_observations(observations, docs, cfg):
    """As-restated keys: point-in-time keys plus quarter-ends published only as comparatives.

    Every observation is evaluated at the fixed ``snapshot_cutoff`` with no
    pinned document; the original receipt stays in ``pit_knowledge_date``.
    """
    snapshot = cfg.get("snapshot_cutoff")
    if not snapshot:
        raise ValueError("vintage_mode latest_known requer snapshot_cutoff")
    out = [dict(o, pit_knowledge_date=o["filing_date"], filing_date=snapshot, vintage_mode="latest_known",
                observation_restriction="") for o in observations]
    start = cfg.get("restated_start")
    if start and observations:
        company = observations[0]["company_id"]
        first = min(o["reference_date"] for o in observations)
        ends = sorted({e for d in docs for e in (d.get("economic_ends") or [])
                       if start <= e < first and quarter_end(e) == e and d.get("filing_date") and d["filing_date"] <= snapshot})
        for end in ends:
            out.append({"document_key": f"{company}|COMPARATIVE|{end}|0|restated", "company_id": company, "reference_date": end,
                        "document_type": "DFP" if end[5:] == "12-31" else "ITR", "filing_version": 0, "filing_date": snapshot,
                        "pit_knowledge_date": None, "has_original": False, "first_version_missing": False,
                        "same_day_multiple_documents": False, "observation_restriction": "", "vintage_mode": "latest_known"})
    return sorted(out, key=lambda o: o["reference_date"])


def restated_fields(record, engine):
    """Per-value availability for as-restated rows: latest receipt among its documents."""
    if not getattr(engine, "latest_known", False):
        return {}
    dates = [engine.document_metadata.get(d, {}).get("filing_date") for d in record.get("component_documents") or []]
    dates = [d for d in dates if d]
    return {"vintage": "as_restated", "pit_knowledge_date": engine.observation.get("pit_knowledge_date"),
            "result_available_from": max(dates) if dates and record.get("value") is not None else None}


def drop_superseded_warmup(rows, cutoff, start, contradicted_zero_rules=()):
    """Rows of periods before ``start`` are history only until superseded.

    Once a document of the observation window (known at the cutoff) publishes
    the same account window, the warm-up row leaves the history: it neither
    competes as a candidate nor creates a restatement signal against it.
    With the stage key contradicted_zero_comparative_rules, a later row that a control rule with one of those prefixes marked at the cutoff
    (a comparative zero contradicted by its own period) does not supersede anything: the warm-up row is that own period (review of PR 107,
    proof E9j: the zeroed DFP 2011 of 020540 took the DFP 2010 out of the history before the key could act).
    """
    if not start:
        return rows
    window = lambda r: (r["statement_type"], r["account_code"], r["consolidated"], r.get("start_date"), r["end_date"])
    prefixes = tuple(contradicted_zero_rules or ())

    def marked(r):
        if not prefixes:
            return False
        if r.get("treatment_timeline"):
            from marketdata.services.accounting_controls import AccountingControls
            r = AccountingControls.at_cutoff([r], cutoff)[0]
        ids = r.get("applied_rule_ids") or []
        return (r.get("quality_status") == "documented_window_not_reported" and len(ids) > 0
                and all(str(i).startswith(prefixes) for i in ids))
    later = {window(r) for r in rows if r["reference_date"] >= start and r.get("filing_date") and cutoff and r["filing_date"] <= cutoff
             and not marked(r)}
    return [r for r in rows if r["reference_date"] >= start or window(r) not in later]


def mean_stock(a, b):
    reasons = a.reasons | b.reasons
    if a.value is None or b.value is None:
        reasons |= {"missing_stock_endpoint"}
    elif a.value <= 0 or b.value <= 0:
        reasons |= {"nonpositive_stock_endpoint"}
    if a.signatures != b.signatures:
        reasons |= {"incompatible_stock_endpoints"}
    return Cell(None if reasons else (a.value + b.value) / 2, reasons, a.origins | b.origins, a.signatures, "mean_current_and_twelve_month_earlier_stock", {"method": "mean", "inputs": [a.calculation, b.calculation]})


def mapping_source_paths(dictionary):
    """Validate preserved evidence before a layout mapping can enter a cache."""
    paths = set()
    rules = dictionary.get('accounts', []) + list(dictionary.get('components', {}).values())
    for rule in rules:
        for variant in rule.get('source_variants', []):
            path = Path(variant['source'])
            if not path.is_file() or compute_file_sha256(path) != variant.get('source_sha256'):
                raise ValueError('Source layout evidence missing or hash mismatch: '+str(path))
            paths.add(path)
    return sorted(paths)


class ControlIndex:
    """The reviewed account controls keyed by canonical_id, kept as a frame: ``for_ids`` gives the dict
    ``{canonical_id: row}`` of the asked ids, the same entries (the last row of a repeated id) that a dict of
    every row would give for them."""
    def __init__(self, frame):
        self.frame = frame

    def __bool__(self):
        return self.frame.height > 0

    def for_ids(self, ids):
        ids = set(ids)
        wanted = pl.col('canonical_id').is_in(sorted(i for i in ids if i is not None))
        if None in ids:
            wanted = wanted | pl.col('canonical_id').is_null()
        return {r['canonical_id']: r for r in self.frame.filter(wanted).to_dicts()}


class QuarterlyResearch:
    def __init__(self, config):
        self.path = Path(config)
        self.cfg = json.loads(self.path.read_text(encoding="utf8"))
        self.source, self.root = Path(self.cfg["input"]), Path(self.cfg["output"])
        if self.source.resolve() == self.root.resolve() or self.source.resolve() in self.root.resolve().parents:
            raise ValueError("A saída deve ficar separada da origem")
        self.dictionary_path = Path(self.cfg["dictionary"])
        self.dictionary = json.loads(self.dictionary_path.read_text(encoding="utf8"))
        self.breaks = json.loads(Path(self.cfg["accounting_breaks"]).read_text(encoding="utf8")) if self.cfg.get("accounting_breaks") else []
        self.maps = self.dictionary["accounts"]
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.root / "manifest.json"
        self.state = json.loads(self.manifest_path.read_text(encoding="utf8")) if self.manifest_path.exists() else {"partitions": {}}
        self.code = {str(p): compute_file_sha256(p) for p in [Path(__file__), Path(__file__).parents[1] / "analytics/knowledge_quarters.py", Path(__file__).parents[1] / "analytics/accounting_basis.py"]}
        self.code['precision_service'] = compute_file_sha256(Path(__file__).parents[1] / 'analytics/precision.py')
        self.code['account_labels'] = compute_file_sha256(Path(__file__).parents[1] / 'analytics/account_labels.py')
        for source in mapping_source_paths(self.dictionary):
            self.code['source_layout_evidence:'+str(source)] = compute_file_sha256(source)
        self.control_index = {}
        from marketdata.services.documentary_accounts import DocumentaryAccounts
        self.documentary_accounts=DocumentaryAccounts(self.cfg.get('documentary_accounts'))
        self.code['documentary_accounts_catalog']=self.documentary_accounts.digest
        self.code['documentary_accounts_service']=compute_file_sha256(Path(__file__).with_name('documentary_accounts.py'))
        from marketdata.services.documentary_metadata import DocumentaryMetadata
        self.documentary_metadata=DocumentaryMetadata(self.cfg.get('documentary_metadata_catalog'))
        self.code['documentary_metadata_catalog']=self.documentary_metadata.digest
        self.code['documentary_metadata_service']=compute_file_sha256(Path(__file__).with_name('documentary_metadata.py'))
        from marketdata.analytics.documentary_evidence import DocumentaryEvidence
        self.documentary_evidence = None
        from marketdata.analytics.comparability_policy import ComparabilityPolicy
        self.comparability_policy = ComparabilityPolicy.load(self.cfg.get('comparability_policy'))
        from marketdata.analytics.scope_policy import ScopePolicy
        self.scope_policy = ScopePolicy.load(self.cfg['scope_policy']) if self.cfg.get('scope_policy') else None
        self.scope_version_alerts = self.check_scope_versions()
        self.code['scope_policy_service'] = compute_file_sha256(Path(__file__).parents[1] / 'analytics/scope_policy.py')
        if self.scope_policy:self.code['scope_policy'] = self.scope_policy.digest
        self.code['comparability_policy'] = self.comparability_policy.digest
        self.code['comparability_policy_service'] = compute_file_sha256(Path(__file__).parents[1] / 'analytics/comparability_policy.py')
        from marketdata.analytics.disclosed_values import DisclosedValues
        self.disclosed_values = DisclosedValues.load(self.cfg.get('disclosed_values'))
        self.code['disclosed_values'] = self.disclosed_values.digest
        self.code['disclosed_values_service'] = compute_file_sha256(Path(__file__).parents[1] / 'analytics/disclosed_values.py')
        # Judge between DVA and DFC D&A (dictionary 'disclosed_ebitda_judge') and last resort column (dictionary 'disclosed_ebitda_last_resort'); a catalog of its own
        self.disclosed_judge = DisclosedValues.load(self.cfg['disclosed_ebitda_judge']) if self.cfg.get('disclosed_ebitda_judge') else None
        if self.disclosed_judge is not None:
            self.code['disclosed_ebitda_judge'] = self.disclosed_judge.digest
        self.code['documentary_evidence_service'] = compute_file_sha256(Path(__file__).parents[1] / 'analytics/documentary_evidence.py')
        if self.cfg.get('documentary_evidence'):
            evidence_path = Path(self.cfg['documentary_evidence'])
            self.documentary_evidence = DocumentaryEvidence.load(evidence_path)
            self.code['documentary_evidence:'+str(evidence_path)] = compute_file_sha256(evidence_path)
        if self.cfg.get('account_controls'):
            path=Path(self.cfg['account_controls'])
            self.code['account_controls:'+str(path)]=compute_file_sha256(path)
            self.code['account_controls_service']=compute_file_sha256(Path(__file__).with_name('accounting_controls.py'))
            columns=['canonical_id','raw_analytic_value','raw_quality_status','treatment_timeline']
            controlled=pl.read_parquet(path,columns=columns)
            # The rows of every company as a frame; a company's are turned into dicts only when its rows are controlled
            # (the whole index as dicts held 1.6 GB in each process of the current stage: memory conference of 10/12/2026).
            self.control_index=ControlIndex(controlled) if controlled.height else {}

    def check_scope_versions(self):
        """Warn at the load of the scope policy about equivalence entries on a version the observations do not fix (D12). Changes no value."""
        documents = Path(self.cfg.get('documents') or '')
        if not self.scope_policy or not self.scope_policy.operand_equivalents or not documents.is_file():
            return []
        companies = sorted({e['company_id'] for e in self.scope_policy.operand_equivalents.values()})
        docs = pl.read_parquet(documents).filter(pl.col('company_id').is_in(companies)).to_dicts()
        by_company = defaultdict(list)
        for d in docs:
            by_company[d['company_id']].append(d)
        alerts = self.scope_policy.later_version_alerts(docs, [o for found in by_company.values() for o in self.observations(found)])
        for alert in alerts:
            print('Aviso da política de escopo:', json.dumps(alert, ensure_ascii=False), flush=True)
        return alerts

    def controlled_rows(self, rows):
        # Every observation of a company passes the same row list: the controlled rows are built once per list
        # and each call gets fresh copies of them, as each call got fresh rows before (callers may modify their rows).
        cached=self.__dict__.get('_controlled_rows')
        if cached is None or cached[0] is not rows:
            index=self.control_index.for_ids(r['canonical_id'] for r in rows) if isinstance(self.control_index,ControlIndex) else self.control_index
            built=[r|index.get(r['canonical_id'],{}) for r in rows] if self.control_index else rows
            cached=self._controlled_rows=(rows,self.documentary_metadata.attach(self.documentary_accounts.augment(built)))
        return [r.copy() for r in cached[1]]

    def prepare(self):
        paths = sorted((self.source / "accounting_released").glob("*.parquet"))
        inputs = {str(p): compute_file_sha256(p) for p in paths}
        for p in [self.source / "included_companies.parquet", self.source / "delivery_manifest.json", self.path, self.dictionary_path]:
            inputs[str(p)] = compute_file_sha256(p)
        if self.cfg.get("accounting_breaks"):
            inputs[self.cfg["accounting_breaks"]] = compute_file_sha256(Path(self.cfg["accounting_breaks"]))
        self.signature = hashlib.sha256(json.dumps({"inputs": inputs, "code": self.code}, sort_keys=True).encode()).hexdigest()
        self.state.update(signature=self.signature, inputs=inputs, code=self.code, config=self.cfg,
                          dictionary=self.dictionary["version"], created_at=self.state.get("created_at", datetime.now(timezone.utc).isoformat()))
        cachekey = self.signature  # the same hash of inputs and code
        cache = self.root / "candidate_accounts.parquet"
        docs_path = self.root / "documents.parquet"
        if self.state.get("cachekey") != cachekey or not cache.exists() or not docs_path.exists() or self.state.get("cache_hash") != compute_file_sha256(cache) or self.state.get("documents_hash") != compute_file_sha256(docs_path):
            all_docs, all_accounts = [], []
            codes = [m["code"] for m in self.maps]
            codes += [v['code'] for m in self.maps for v in m.get('source_variants', [])]
            for p in paths:
                scan = pl.scan_parquet(p).with_columns(document_key_expr())
                docs = scan.group_by("document_key", "company_id", "cd_cvm", "cnpj", "document_type", "reference_date", "filing_version", "document_id").agg(
                    pl.col("filing_date").drop_nulls().unique().sort().alias("receipt_dates"),
                    pl.col("source_sha256").unique().sort(), pl.col("source_file").unique().sort(),
                    pl.col("statement_type").unique().sort().alias("statements"),
                    pl.col("consolidated").unique().sort().alias("regimes"),
                    pl.col("start_date").drop_nulls().unique().sort().alias("economic_starts"),
                    pl.col("end_date").drop_nulls().unique().sort().alias("economic_ends"),
                    ((pl.col("exercise_order") == "ÚLTIMO") & (pl.col("end_date") == pl.col("reference_date"))).any().alias("has_original"),
                    (pl.col("quality_status") != "available").sum().alias("restricted_accounts"), pl.len().alias("accounting_rows")
                ).collect()
                all_docs.append(docs)
                all_accounts.append(scan.filter(pl.col("account_code").is_in(codes) & pl.col("equity_column").fill_null("").eq("")).collect())
                print("Leitura", p.name, flush=True)
            docs = pl.concat(all_docs).unique("document_key").sort("company_id", "reference_date", "filing_version")
            docs = docs.with_columns(pl.when(pl.col("receipt_dates").list.len() == 1).then(pl.col("receipt_dates").list.first()).otherwise(None).alias("filing_date"))
            save_table(cache, pl.concat(all_accounts).unique("canonical_id"))
            save_table(docs_path, docs)
            self.state.update(cachekey=cachekey, cache_hash=compute_file_sha256(cache), documents_hash=compute_file_sha256(docs_path))
        dump(self.manifest_path, self.state)
        return pl.read_parquet(cache), pl.read_parquet(docs_path)

    def execute(self, company_ids=None):
        accounts, documents = self.prepare()
        selected = pl.read_parquet(self.source / "included_companies.parquet")["company_id"].to_list()
        if company_ids:
            unknown = set(company_ids) - set(selected)
            if unknown:
                raise ValueError(f"Companhias fora da seleção: {sorted(unknown)}")
            selected = sorted(set(company_ids))
        reused = 0
        for n, company in enumerate(selected):
            dest = self.root / "companies" / (company + ".parquet")
            state = self.state["partitions"].get(company, {})
            if state.get("signature") == self.signature and dest.exists() and state.get("sha256") == compute_file_sha256(dest):
                reused += 1
                continue
            rows = accounts.filter(pl.col("company_id") == company).to_dicts()
            docs = documents.filter(pl.col("company_id") == company).to_dicts()
            observations = self.select_observations(docs)
            output = []
            for obs in observations:
                output.extend(self.transform(rows, docs, obs))
            save_table(dest, frame(output))
            self.state["partitions"][company] = {"signature": self.signature, "sha256": compute_file_sha256(dest), "observations": len(observations), "variable_rows": len(output)}
            dump(self.manifest_path, self.state)
            print(f"Companhia {n+1}/{len(selected)} {company}: {len(observations)} divulgações", flush=True)
        # Aggregate only the explicitly requested run, never stale checkpoint files.
        result = pl.concat([pl.read_parquet(self.root / "companies" / (c + ".parquet")) for c in selected], how="diagonal_relaxed")
        scope = "pilot" if company_ids else "full"
        save_table(self.root / f"{scope}_fundamentals.parquet", result)
        restrictions = result.filter(pl.col("value").is_null())
        save_table(self.root / f"{scope}_restrictions.parquet", restrictions)
        for dims, label in [(["variable"], "indicator"), (["variable", "year"], "year"), (["company_id", "variable"], "company")]:
            coverage = result.with_columns(pl.col("reference_date").str.slice(0, 4).alias("year")).group_by(dims).agg(
                pl.len().alias("observations"), pl.col("value").is_not_null().sum().alias("available"),
                pl.col("company_id").filter(pl.col("value").is_not_null()).n_unique().alias("companies_available")
            ).sort(dims)
            save_table(self.root / f"{scope}_coverage_{label}.parquet", coverage)
            atomic_write_bytes(self.root / f"{scope}_coverage_{label}.csv", coverage.write_csv().encode("utf-8-sig"))
        self.state[scope] = {"companies": len(selected), "company_period_observations": result.select("company_id", "reference_date").unique().height, "variable_rows": result.height, "reused_partitions": reused}
        dump(self.manifest_path, self.state)
        print(json.dumps(self.state[scope]), flush=True)
        return result

    @staticmethod
    def observations(docs):
        groups = defaultdict(list)
        for d in docs:
            if d["has_original"]:
                groups[d["reference_date"]].append(d)
        output = []
        for end, candidates in sorted(groups.items()):
            dated = [d for d in candidates if d["filing_date"]]
            candidates = dated or candidates
            earliest = min((d["filing_date"] or "9999", d["filing_version"]) for d in candidates)
            first = [d for d in candidates if (d["filing_date"] or "9999", d["filing_version"]) == earliest]
            obs = dict(sorted(first, key=lambda d: d["document_key"])[0])
            obs["first_version_missing"] = obs["filing_version"] != 1
            same_date_types = {d["document_type"] for d in candidates if d["filing_date"] == obs["filing_date"]}
            obs["observation_restriction"] = "ambiguous_original_documents" if len(first) > 1 or len(same_date_types) > 1 else ("receipt_date_unavailable" if not dated else "")
            obs["same_day_multiple_documents"] = sum(d["filing_date"] == obs["filing_date"] for d in docs) > 1
            output.append(obs)
        return output

    def select_observations(self, docs):
        """Observations of the configured window; earlier documents remain history only."""
        if self.cfg.get("vintage_mode") == "latest_known":
            return restated_observations(self.observations(docs), docs, self.cfg)
        start = self.cfg.get("observation_start")
        return [o for o in self.observations(docs) if not start or o["reference_date"] >= start]

    def transform(self, rows, docs, obs):
        rows=self.controlled_rows(rows)
        docs=self.documentary_accounts.augment_documents(docs,obs['company_id'],obs['filing_date'])
        breaks = [b for b in self.breaks if b["company_id"] == obs["company_id"]]
        # Continuity is a cross-document hypothesis, never a change of regime.
        allow_fallback = self.cfg.get('allow_individual_fallback', False)
        def factory(rows, docs, obs):
            rows = drop_superseded_warmup(rows, obs.get("filing_date"), self.cfg.get("observation_start"),
                                          self.cfg.get("contradicted_zero_comparative_rules") or ())
            return KnowledgeQuarters(rows, docs, obs, self.cfg.get("consolidated", True), self.cfg.get("tolerance_brl", "0.01"), [b["date"] for b in breaks], self.cfg.get("precision_evidence", {}), self.documentary_evidence, self.comparability_policy, allow_individual_fallback=allow_fallback, scope_policy=getattr(self,'scope_policy',None), method_invariant=self.cfg.get("method_invariant_cash_flow_totals", False), contradicted_zero_rules=self.cfg.get("contradicted_zero_comparative_rules") or ())
        engine = factory(rows, docs, obs)
        end = obs["reference_date"]
        self._scope_transition_context = (rows, docs, breaks)  # v14 prior_year_balance_after_scope_transition
        compute = lambda e: self.basic_cells(e, end, breaks)
        cells = compute(engine)
        from marketdata.analytics.deferred_knowledge import recover, record_fields
        deferred = self.cfg.get("deferred_knowledge") or {}
        recovered, _ = recover(factory, compute, rows, docs, obs, engine, cells, deferred)
        for name, (cell, _, _) in recovered.items():
            cells[name] = cell
        output = []
        source_units = {r['canonical_id']: r.get('analytic_unit') for r in rows}
        ratio_names = {r['variable'] for r in self.dictionary['ratios']}
        for name, cell in cells.items():
            cell_engine = recovered[name][1] if name in recovered else engine
            cell = cell_engine.apply_observation_restriction(cell)
            units = {source_units.get(i) for i in cell.origins}
            unit = 'ratio' if name in ratio_names else (next(iter(units)) if len(units) == 1 else None)
            output.append({"company_id": obs["company_id"], "reference_date": end, "knowledge_date": obs["filing_date"],
                "observation_document": obs["document_key"], "document_type": obs["document_type"], "filing_version": obs["filing_version"],
                "first_version_missing": obs["first_version_missing"], "same_day_multiple_documents": obs["same_day_multiple_documents"],
                "temporal_resolution": "receipt_date_only_end_of_day", "historical_series": "latest_comparable_available_at_observation_cutoff",
                "consolidated": cell_engine.consolidated, "unit": unit, "variable": name, "value": float(cell.value) if cell.value is not None else None,
                "value_decimal": str(cell.value) if cell.value is not None else None,
                "status": "available" if cell.value is not None else "unavailable", "reasons": sorted(cell.reasons),
                "formula": cell.formula, "canonical_components": sorted(cell.origins),
                "calculation_json": json.dumps(cell.calculation, sort_keys=True),
                "external_break_event_ids": sorted(b["event_id"] for b in breaks if quarter_end(end, -8) < b["date"] <= end),
                "negative_value_flag": cell.value < 0 if cell.value is not None else None,
                "extreme_ratio_review_flag": abs(cell.value) > 10 if name in ratio_names and cell.value is not None else False,
                **record_fields(recovered, name, bool(deferred.get("enabled")))})
        from marketdata.analytics.comparability_policy import result_metadata
        for record in output:
            name = record['variable']
            record.update(result_metadata(cells[name], recovered[name][1] if name in recovered else engine))
            record.update(restated_fields(record, engine))
        return output

    def prior_year_individual_balance(self, engine, mapping, end, current, prior):
        """v14 stage key prior_year_balance_after_scope_transition = "individual_hypothesis": when the consolidated balance of twelve
        months earlier does not exist because the company only started to consolidate afterwards, the individual balance of the same
        period stands in for it in the average stock, labeled with the hypothesis prior_year_balance_individual_scope. "Does not exist":
        no consolidated row of the account and window filed by the cutoff, or only consolidated rows equal to zero (the comparative
        column of the first consolidated statement filled with 0, a placeholder: label zero_comparative_placeholder) while the
        individual balance of the period is not zero. Returns (prior cell, average cell) or None (rule not applicable).
        v16 stage key prior_year_balance_zero_comparative_rules (list of rule-id prefixes; off when absent): a consolidated comparative
        that a documentary control rule with one of these prefixes marked as a placeholder (reason documented_window_not_reported, every
        excluded source row by such a rule) counts as the zero placeholder above, with the same hypothesis; without the key the v16
        zero-comparative rules would switch this v14 rule off for exactly the balances it was written for."""
        if self.cfg.get("prior_year_balance_after_scope_transition") != "individual_hypothesis":
            return None
        if engine.consolidated is not True or current.value is None or current.reasons:
            return None
        absent = prior.value is None and "account_period_not_available_at_cutoff" in prior.reasons
        zero = prior.value is not None and prior.value == 0 and not prior.reasons
        prefixes = tuple(self.cfg.get("prior_year_balance_zero_comparative_rules") or ())
        placeholders = (prior.calculation or {}).get("excluded_source_placeholders") or []
        zero = zero or bool(prefixes and prior.value is None and prior.reasons == {"documented_window_not_reported"} and placeholders
                            and all(p.get("applied_rule_ids") and all(str(i).startswith(prefixes) for i in p["applied_rule_ids"])
                                    for p in placeholders))
        if not (absent or zero):
            return None
        rows, docs, breaks = getattr(self, "_scope_transition_context", (None, None, None))
        if rows is None:
            return None
        prior_end = quarter_end(end, -4)
        cutoff = engine.cutoff
        statements = set(mapping.get("statements") or [])
        same = lambda r: (r.get("account_code") == mapping.get("code") and r.get("end_date") == prior_end
                          and (not statements or r.get("statement_type") in statements) and r.get("filing_date") and r["filing_date"] <= cutoff)
        nonzero = lambda r: r.get("analytic_value") is not None and r["analytic_value"] != 0
        if (any(r.get("consolidated") is True and same(r) and (absent or nonzero(r)) for r in rows)
                or not any(r.get("consolidated") is False and same(r) and nonzero(r) for r in rows)):
            return None
        obs = engine.observation
        admitted = [r for r in rows if r.get("reference_date") and r["reference_date"] <= obs["reference_date"]]
        individual = KnowledgeQuarters(admitted, docs, obs, False, self.cfg.get("tolerance_brl", "0.01"), [b["date"] for b in breaks],
                                       self.cfg.get("precision_evidence", {}), self.documentary_evidence, self.comparability_policy,
                                       allow_individual_fallback=False, scope_policy=None,
                                       contradicted_zero_rules=self.cfg.get("contradicted_zero_comparative_rules") or ())
        ind = individual.quarter(mapping, prior_end)
        if ind.value is None or ind.reasons:
            return None
        hypothesis = {"hypothesis": "prior_year_balance_individual_scope", "period_end": prior_end,
                      "reason": ("consolidated comparative reported as zero (placeholder of the first consolidated statement)" if zero
                                 else "consolidated balance of the period not published (company consolidated only afterwards)"),
                      **({"zero_comparative_placeholder": True} if zero else {}),
                      "not_performed": ["proof_that_individual_and_consolidated_balances_coincide_at_period"]}
        ind_cell = Cell(ind.value, set(), set(ind.origins), set(ind.signatures), ind.formula, {**ind.calculation, "scope_assumption": hypothesis})
        reasons = set()
        if current.value <= 0 or ind.value <= 0:
            reasons.add("nonpositive_stock_endpoint")
        average = Cell(None if reasons else (current.value + ind.value) / 2, reasons, current.origins | ind.origins, current.signatures,
                       "mean_current_and_twelve_month_earlier_stock",
                       {"method": "mean", "inputs": [current.calculation, ind_cell.calculation], "scope_assumption": hypothesis})
        return ind_cell, average

    def zero_comparative_from_prior_document(self, engine, mapping, start, end, current, comparative):
        """v15 dictionary key same_document_growth.zero_comparative_from_prior_document ({"version": ...}; B11 of the v14.1 review): a
        prior-year comparative reported as zero in the current document, against a positive current column, is a placeholder when the
        prior period's own document published a non-zero value for the same window by the cutoff; that value replaces it, labeled with the
        hypothesis zero_comparative_replaced_by_prior_document. The external accounting breaks still null the growth across a break.
        Returns the replacement cell or None (rule not applicable)."""
        rule = (self.dictionary.get("same_document_growth") or {}).get("zero_comparative_from_prior_document")
        if not rule or comparative.value is None or comparative.value != 0 or comparative.reasons:
            return None
        if current.value is None or current.reasons or current.value <= 0:
            return None
        prior = engine.prior_document_window(mapping, start, end)
        if prior.value is None or prior.reasons or prior.value == 0:
            return None
        hypothesis = {"hypothesis": "zero_comparative_replaced_by_prior_document", "version": rule["version"], "window": [start, end],
                      "not_performed": ["proof_that_the_comparative_zero_is_a_placeholder_and_not_a_restatement"]}
        return Cell(prior.value, set(), set(prior.origins), set(prior.signatures), prior.formula,
                    {"method": "prior_document_window_for_zero_comparative", "replaced": comparative.calculation, "source": prior.calculation,
                     "control_assumption": hypothesis})

    def basic_cells(self, engine, end, breaks):
        cells = {}
        # Opt-in: growth inside the observation's own document (current column vs
        # its prior-year comparative), for the quarter and the fiscal year to date.
        same_document = set((self.dictionary.get("same_document_growth") or {}).get("variables", []))
        for m in self.maps:
            name = m["variable"]
            cells[name + ("_quarter" if m["kind"] == "flow" else "")] = engine.quarter(m, end)
            if m["kind"] == "flow":
                cells[name + "_ttm"] = engine.ttm(m, end)
                cells[name + "_ttm_prior_year_at_current_cutoff"] = engine.ttm(m, quarter_end(end, -4))
                if name in same_document:
                    prior = quarter_end(end, -4)
                    year_end = engine.fiscal_year_end_month(end) or 12
                    for label, start, prior_start in [("quarter", quarter_start(end), quarter_start(prior)),
                                                      ("ytd", engine.fiscal_start(end, year_end), engine.fiscal_start(prior, year_end))]:
                        cells[f"{name}_{label}_same_doc"] = engine.same_document(m, start, end)
                        cells[f"{name}_{label}_same_doc_prior_year"] = engine.same_document(m, prior_start, prior)
                        replaced = self.zero_comparative_from_prior_document(engine, m, prior_start, prior, cells[f"{name}_{label}_same_doc"],
                                                                             cells[f"{name}_{label}_same_doc_prior_year"])
                        if replaced is not None:
                            cells[f"{name}_{label}_same_doc_prior_year"] = replaced
            else:
                cells[name + "_prior_year_at_current_cutoff"] = engine.quarter(m, quarter_end(end, -4))
                cells[name + "_average"] = mean_stock(cells[name], cells[name + "_prior_year_at_current_cutoff"])
                transition = self.prior_year_individual_balance(engine, m, end, cells[name], cells[name + "_prior_year_at_current_cutoff"])
                if transition is not None:
                    cells[name + "_prior_year_at_current_cutoff"], cells[name + "_average"] = transition
                if any(quarter_end(end, -4) < b["date"] <= end for b in breaks):
                    if self.comparability_policy.settings.get('mode') != 'continuity_hypothesis':
                        cells[name + "_average"].value = None
                        cells[name + "_average"].reasons.add("external_accounting_break_crossed")
                    else:
                        cells[name + "_average"].calculation['break_warning'] = 'external_accounting_break_crossed'
        for recipe in self.dictionary["ratios"]:
            num, den = cells[recipe["numerator"]], cells[recipe["denominator"]]
            cell = ratio(num, den, recipe["formula"])
            if recipe.get('subtract_one'):
                mapping = next((m for m in self.maps if recipe['numerator'] == m['variable'] + '_ttm'), None)
                if mapping:
                    cell = engine.check_basis(mapping, [num, den], cell)
            if recipe.get("subtract_one") and cell.value is not None:
                cell.value -= 1
            if recipe.get("subtract_one") and any(quarter_end(end, -8) < b["date"] <= end for b in breaks):
                if self.comparability_policy.settings.get('mode') != 'continuity_hypothesis':
                    cell.value = None
                    cell.reasons.add("external_accounting_break_crossed")
                else:
                    cell.calculation['break_warning'] = 'external_accounting_break_crossed'
            cells[recipe["variable"]] = cell
        return cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    parser.add_argument("--companies", nargs="+")
    args = parser.parse_args()
    QuarterlyResearch(args.config).execute(args.companies)


if __name__ == "__main__":
    main()
