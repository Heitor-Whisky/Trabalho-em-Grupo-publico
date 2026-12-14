"""Exact-period accounting transformations at an explicit knowledge cutoff.

No issuer names, tickers, account mappings or research ratios belong here.
Inputs are treated accounting rows; NULL/restricted candidates never win a tie.
Calendar-quarter outputs are deliberately conservative for irregular fiscal years.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from collections import defaultdict
import calendar
import json
from marketdata.analytics.normalized_dimensions import comparison_scale, normalize_dimension_rows
from marketdata.analytics.account_labels import enabled, label_matches, normalized_label, scope_account_names


# v13 stage key method_invariant_cash_flow_totals: the totals of the cash flow statement are the same economic quantity under the
# direct (DFC_MD) and the indirect (DFC_MI) method (the net operating, investing, financing cash and the net change in cash), so a
# company that publishes its annual DFC by one method and its ITRs by the other still has a comparable series. Only these codes.
CASH_FLOW_METHODS = frozenset({"DFC_MI", "DFC_MD"})
CASH_FLOW_TOTALS = frozenset({"6.01", "6.02", "6.03", "6.05"})


def cash_flow_family(statement, code):
    """'DFC' for a cash-flow total under either method, else the statement itself."""
    return "DFC" if statement in CASH_FLOW_METHODS and code in CASH_FLOW_TOTALS else statement


def method_invariance_for(setting, company_id, consolidated, allow_individual_fallback=False):
    """The stage key for one engine: true/false, or {"exclude": [{"company_id", "consolidated"}, ...]} with the scopes in which the
    company published some window under both methods with different totals (the methods are then not shown to be equivalent and
    the totals stay separated by method, as without the key). An excluded individual scope also excludes an engine that may fall
    back to it. With {"effective_scope": true} (v16, phase 1 fix 1) the engine evaluates the exclusion again on the scope it actually
    reads once the scope policy resolved it (an inherited individual scope), see KnowledgeQuarters.__init__."""
    if isinstance(setting, dict):
        scopes = {bool(consolidated)} | ({False} if allow_individual_fallback else set())
        return not any(e["company_id"] == company_id and bool(e["consolidated"]) in scopes for e in setting.get("exclude", []))
    return bool(setting)


def method_invariant_mapping(mapping, enabled_flag):
    """True for a flow mapping of one cash-flow total read from the DFC statements, when the stage key is on."""
    return bool(enabled_flag and mapping.get("kind") == "flow" and mapping.get("code") in CASH_FLOW_TOTALS
                and mapping.get("statements") and set(mapping["statements"]) <= CASH_FLOW_METHODS)


def quarter_end(end, offset=0):
    d = date.fromisoformat(end)
    n = d.year * 12 + d.month - 1 + offset * 3
    y, m = divmod(n, 12)
    return date(y, m + 1, calendar.monthrange(y, m + 1)[1]).isoformat()


def quarter_start(end):
    return (date.fromisoformat(quarter_end(end, -1)) + timedelta(days=1)).isoformat()


@dataclass
class Cell:
    value: Decimal | None = None
    reasons: set = field(default_factory=set)
    origins: set = field(default_factory=set)
    signatures: set = field(default_factory=set)
    formula: str = "unavailable"
    calculation: dict = field(default_factory=dict)


def combine(cells, weights, formula):
    if len(cells) != len(weights):
        raise ValueError('Each operand requires an explicit weight')
    active = [(c, w) for c, w in zip(cells, weights) if w != 0]
    reasons = set().union(*(c.reasons for c, _ in active))
    signatures = set().union(*(c.signatures for c, _ in active))
    if len(signatures) > 1:
        reasons.add("incompatible_account_regime_currency_scale_or_method")
    if any(c.value is None for c, _ in active):
        reasons.add("missing_or_restricted_component")
    value = None if reasons else sum((c.value * w for c, w in active), Decimal(0))
    return Cell(value, reasons, set().union(*(c.origins for c, _ in active)), signatures, formula,
                {"method": formula, "weights": weights, "inputs": [c.calculation for c in cells],
                 "operand_status": [{"selected": w != 0, "reasons": sorted(c.reasons),
                    "origins": sorted(c.origins), "value": str(c.value) if c.value is not None else None}
                    for c, w in zip(cells, weights)]})


class KnowledgeQuarters:
    """One company, one cutoff. All candidates must belong to supplied documents.

    Latest *available* document per reference/type replaces its earlier versions,
    including missing accounts. The observation's own document is pinned, rather
    than backdating a later filing. Comparatives compete only after this selection.
    """
    def __init__(self, rows, documents, observation, consolidated=True, tolerance="0.01", breaks=(), precision_evidence=None, documentary_evidence=None, comparability_policy=None, allow_individual_fallback=False, scope_policy=None, method_invariant=False,
                 contradicted_zero_rules=()):
        self.cutoff = observation["filing_date"]
        # stage key contradicted_zero_comparative_rules (rule-id prefixes; off when empty): see evaluate_reported
        self.contradicted_zero_rules = tuple(contradicted_zero_rules or ())
        # v13: cash-flow totals comparable across DFC_MI and DFC_MD (except in the excluded company scopes)
        self.method_invariant = method_invariance_for(method_invariant, observation.get("company_id"), consolidated, allow_individual_fallback)
        # As-restated variant: no document is pinned to the observation; at a
        # fixed snapshot cutoff the newest filing of each exact window wins,
        # including comparatives restated in later filings.
        self.latest_known = observation.get("vintage_mode") == "latest_known"
        if any(r.get('treatment_timeline') for r in rows):
            from marketdata.services.accounting_controls import AccountingControls
            rows = AccountingControls.at_cutoff(rows,self.cutoff)
        if any(r.get('documentary_metadata_rules_json') for r in rows):
            from marketdata.services.documentary_metadata import DocumentaryMetadata
            rows = DocumentaryMetadata.apply_at_cutoff(rows, self.cutoff)
        rows = [r for r in rows if not r.get('available_date') or (self.cutoff and r['available_date'] <= self.cutoff)]
        # v12 operand-level scope (policy key operand_level_individual_equivalent): before any scope filter, the listed
        # consolidated windows read the individual rows of the same document, labeled in each reported cell.
        self.scope_operand_log = []
        if scope_policy is not None and consolidated is True and getattr(scope_policy, 'operand_equivalents', None):
            rows, self.scope_operand_log = scope_policy.substitute_operands(rows, self.cutoff)
        # Only available rows establish a normalized comparison dimension.
        # Raw scale/value fields remain untouched for export and precision.
        # v17 declared_scale_guard (D14): compared on the rows known at the cutoff, so a later document cannot restrict an earlier observation.
        rows = normalize_dimension_rows([r for r in rows if r.get('filing_date') and self.cutoff and r['filing_date'] <= self.cutoff],
                                        (comparability_policy.settings.get('declared_scale_guard') if comparability_policy else None))
        self.observation = observation
        # Keep contemporaneous original filings for account-level reconciliation.
        # They never replace the pinned observation or contribute new values.
        concurrent = {d['document_key'] for d in documents
                      if d.get('has_original') and d.get('reference_date') == observation['reference_date']
                      and d.get('filing_date') == self.cutoff}
        effective_consolidated = consolidated
        self.scope_resolution = None
        if scope_policy is not None:
            self.scope_resolution = scope_policy.resolve(documents, observation, consolidated)
            effective_consolidated = self.scope_resolution['effective_consolidated']
        elif consolidated is True and allow_individual_fallback:
            has_consolidated = any(r.get("consolidated") is True for r in rows if r.get("document_key") == observation.get("document_key"))
            if not has_consolidated:
                has_consolidated = any(r.get("consolidated") is True for r in rows if r.get("reference_date") == observation.get("reference_date"))
            if not has_consolidated:
                has_individual = any(r.get("consolidated") is False for r in rows if r.get("reference_date") == observation.get("reference_date"))
                if has_individual:
                    effective_consolidated = False
        self.consolidated = effective_consolidated
        if isinstance(method_invariant, dict) and method_invariant.get("effective_scope") and effective_consolidated != consolidated:
            # v16: the excluded scopes are those of the rows read, not of the scope requested before the policy inherited another one
            self.method_invariant = method_invariance_for(method_invariant, observation.get("company_id"), effective_consolidated,
                                                          allow_individual_fallback)
        self.fallback_individual = (consolidated is True and effective_consolidated is False)
        self.concurrent_documents = concurrent
        self.document_metadata={d['document_key']:d for d in documents}
        self.concurrent_rows = [r for r in rows if r['document_key'] in concurrent
                                and r.get('filing_date') and self.cutoff and r['filing_date'] <= self.cutoff
                                and r['consolidated'] == self.consolidated]
        self.documentary_evidence = documentary_evidence
        from marketdata.analytics.comparability_policy import ComparabilityPolicy
        self.comparability_policy = comparability_policy or ComparabilityPolicy()
        self.tolerance = Decimal(tolerance)
        self.precision_evidence = precision_evidence or {}
        self.breaks = tuple(breaks)
        self.history = [r for r in rows if r['consolidated'] == self.consolidated and r.get('filing_date')
                        and self.cutoff and r['filing_date'] <= self.cutoff
                        and (self.latest_known or r['reference_date'] != observation['reference_date'] or
                             (r['filing_date'], r['filing_version']) <= (observation['filing_date'], observation['filing_version']))]
        self.basis_cache = {}
        self.history_by_origin = {r['canonical_id']: r for r in self.history}
        allowed = defaultdict(list)
        for d in documents:
            if d["filing_date"] and self.cutoff and d["filing_date"] <= self.cutoff:
                allowed[(d["reference_date"], d["document_type"])].append(d)
        # v14.1 (deferred_knowledge.same_reference_documents): in a deferred retry, later documents of the observation's
        # own reference may supply windows absent from the pinned document; the pinned document keeps precedence.
        self.supplement_docs = set()
        if observation.get("same_reference_supplement") and not self.latest_known:
            original = observation.get("original_filing_date") or observation["filing_date"]
            self.supplement_docs = {d["document_key"] for d in documents if d.get("reference_date") == observation["reference_date"]
                                    and d["document_key"] != observation["document_key"] and d.get("filing_date")
                                    and original < d["filing_date"] <= self.cutoff}
        ids = set()
        for key, candidates in allowed.items():
            if key[0] == observation["reference_date"] and not self.latest_known:
                extra = [d for d in candidates if d["document_key"] in self.supplement_docs]
                if extra:
                    rank = max((d["filing_date"], d["filing_version"]) for d in extra)
                    ids.update(d["document_key"] for d in extra if (d["filing_date"], d["filing_version"]) == rank)
                candidates = [d for d in candidates if d["document_key"] == observation["document_key"]]
            if candidates:
                rank = max((d["filing_date"], d["filing_version"]) for d in candidates)
                ids.update(d["document_key"] for d in candidates if (d["filing_date"], d["filing_version"]) == rank)
        self.rows = [r for r in rows if r["document_key"] in ids and r["consolidated"] == self.consolidated
                     and r["filing_date"] and r["filing_date"] <= self.cutoff]
        self.index = defaultdict(list)
        self.regular_annual_ids = set()
        for r in self.rows:
            self.index[(r["statement_type"], r["account_code"], r["start_date"], r["end_date"])].append(r)
            if r["document_type"] == "DFP" and r["end_date"] == r["reference_date"] and r["start_date"]:
                annual_start = (date.fromisoformat(quarter_end(r["end_date"], -4)) + timedelta(days=1)).isoformat()
                if r["start_date"] == annual_start:
                    self.regular_annual_ids.add(r["document_key"])
        self.cache = {}

    def pins(self, end):
        """Point-in-time pinning: the observation's own date comes only from its own document."""
        return end == self.observation["reference_date"] and not self.latest_known

    def pinned(self, rows, key=lambda r: r):
        """Rows of the pinned document; when it has none and a deferred retry admits later documents of the same
        reference (v14.1), the rows of those documents."""
        own = [x for x in rows if key(x)["document_key"] == self.observation["document_key"]]
        if own or not self.supplement_docs:
            return own
        return [x for x in rows if key(x)["document_key"] in self.supplement_docs]

    def candidate_rank(self, row):
        """Order between documents publishing the same window.

        Point-in-time: the latest filing known at the cutoff. As-restated: the
        latest statement (reference date) first, so a late refiling of an older
        statement does not displace the comparative of a later one.
        """
        if self.latest_known:
            return (row["reference_date"], row["filing_date"])
        return (row["filing_date"], row["reference_date"])

    def same_document(self, mapping, start, end):
        """Exact window published in the observation's own document (current or comparative column)."""
        if self.latest_known:
            return Cell(reasons={"same_document_growth_undefined_in_restated_mode"})
        doc = self.observation["document_key"]
        candidates = [r for statement in mapping["statements"]
                      for r in self.index.get((statement, mapping["code"], start, end), []) if r["document_key"] == doc]
        if not candidates:
            return Cell(reasons={"same_document_window_not_published"})
        cell = self.evaluate_reported(mapping, start, end, candidates)
        cell.calculation = {"method": "same_document_exact_window", "document": doc, "window": [start, end], "reported": cell.calculation}
        return cell

    def prior_document_window(self, mapping, start, end):
        """v15 (B11): the exact window [start, end] as published in its own period's document (reference date ``end``), filed by the
        cutoff; used only to replace a zero placeholder in the current document's comparative column."""
        if self.latest_known:
            return Cell(reasons={"same_document_growth_undefined_in_restated_mode"})
        doc = self.observation["document_key"]
        candidates = [r for statement in mapping["statements"]
                      for r in self.index.get((statement, mapping["code"], start, end), [])
                      if r["document_key"] != doc and r.get("reference_date") == end]
        if not candidates:
            return Cell(reasons={"prior_document_window_not_published"})
        cell = self.evaluate_reported(mapping, start, end, candidates)
        cell.calculation = {"method": "prior_document_exact_window", "documents": sorted({r["document_key"] for r in candidates}),
                            "window": [start, end], "reported": cell.calculation}
        return cell

    def apply_observation_restriction(self, cell):
        """A filing-level ambiguity is resolved only for equivalent selected rows.

        A second contemporaneous document cannot erase an independently identical
        position/report, but a missing, restricted or contradictory counterpart is
        not approval. No preferred filing is switched; the original cutoff/key and
        all alternatives remain visible. Dependent formulas inspect actual origins.
        """
        reason = self.observation.get('observation_restriction')
        if not reason:
            return cell
        if reason != 'ambiguous_original_documents' or cell.value is None or cell.reasons:
            cell.value = None
            cell.reasons.add(reason)
            return cell
        fields = ('company_id','statement_type','account_code','account_name','consolidated',
                  'start_date','end_date','currency','equity_column')
        def key(r):
            return tuple(r.get(k) or '' for k in fields)+(r.get('analytical_scale') or r.get('scale'),)
        current = [r for r in self.concurrent_rows if r['canonical_id'] in cell.origins
                   and r['document_key'] == self.observation['document_key']]
        comparisons=[]
        approved=bool(current) and len(self.concurrent_documents)>1
        for r in current:
            for doc in sorted(self.concurrent_documents-{r['document_key']}):
                alternatives=[a for a in self.concurrent_rows if a['document_key']==doc and key(a)==key(r)]
                statement_rows=[a for a in self.concurrent_rows if a['document_key']==doc
                    and a['statement_type']==r['statement_type']]
                window_rows=[a for a in statement_rows if a.get('start_date')==r.get('start_date')
                    and a['end_date']==r['end_date']]
                valid=bool(alternatives) and all(a.get('quality_status')=='available'
                    and a.get('analytic_value') is not None and a['analytic_value']==r['analytic_value'] for a in alternatives)
                # An annual form and an interim form may legitimately expose
                # different windows. A form that does not publish this window
                # is not a competing measurement of the selected reported row.
                # A missing account in an otherwise published window still fails.
                starts=self.document_metadata.get(doc,{}).get('economic_starts')
                noncompeting=bool(statement_rows) and not window_rows and starts is not None and r.get('start_date') not in starts
                # Equality is necessary here but not sufficient: the exact account,
                # period, scope, units and source quality must all match above.
                comparisons.append({'selected_origin':r['canonical_id'],'other_document':doc,
                    'other_origins':[a['canonical_id'] for a in alternatives],
                    'status':'exact_reported_account_equivalence' if valid else 'other_form_does_not_publish_this_window' if noncompeting else 'not_reconciled',
                    'selected_value':str(r['analytic_value']),
                    'other_values':[str(a['analytic_value']) for a in alternatives]})
                approved &= valid or noncompeting
        cell.calculation['concurrent_document_reconciliation']={
            'pinned_document':self.observation['document_key'],'cutoff':self.cutoff,
            'documents':sorted(self.concurrent_documents),'comparisons':comparisons,
            'status':'selected_components_reconciled' if approved else 'unresolved',
            'scope':'selected exact accounts only; no document-wide equivalence asserted'}
        if not approved:
            cell.value=None
            cell.reasons.add(reason)
        return cell

    def comparison_bound(self, cells):
        from marketdata.analytics.precision import configured_comparison_bound
        return configured_comparison_bound(cells, self.precision_evidence, self.cutoff,
            self.history_by_origin, self.comparability_policy.settings.get('comparison_allowance'),
            ordered=bool(self.comparability_policy.settings.get('deterministic_basis')))

    def operand_scope_dependent(self, cell):
        """True when the cell's selected evidence reads a v12 operand-scope (individual equivalent) row."""
        if not any(e['status'] == 'substituted' for e in self.scope_operand_log):
            return False
        from marketdata.analytics.comparability_policy import selected_evidence
        return any(n.get('scope_assumption', {}).get('hypothesis') == 'scope_operand_individual_equivalent'
                   for n in selected_evidence(cell.calculation))

    def routes_disagree(self, a, b):
        if a.signatures != b.signatures:
            return True
        diff = abs(a.value - b.value)
        if diff <= self.tolerance:
            return False
        bound, _, _ = self.comparison_bound([a, b])
        return bound is None or diff > max(self.tolerance, bound)

    def without_contradicted_operand_scope(self, cells):
        """Valid routes minus those resting on the operand-scope hypothesis that a consolidated-only route contradicts.

        Like a continuity hypothesis contradicted by a reported window, an individual-equivalent operand is not a second
        proven measurement that can invalidate a route built from consolidated rows only. Returns (kept, rejected)."""
        hypothetical = [c for c in cells if self.operand_scope_dependent(c)]
        proven = [c for c in cells if not any(c is h for h in hypothetical)]
        if not hypothetical or not proven:
            return cells, []
        rejected = [h for h in hypothetical if any(self.routes_disagree(p, h) for p in proven)]
        return [c for c in cells if not any(c is r for r in rejected)], rejected

    def relative_route_acceptance(self, cells, difference):
        """v12 route_relative_tolerance: the labeled assumption when an immaterial difference fits the explicit fraction."""
        policy = self.comparability_policy.settings.get('route_relative_tolerance')
        if not policy or any(c.value is None for c in cells):
            return None
        relative_bound = Decimal(str(policy['fraction'])) * max(abs(c.value) for c in cells)
        units_bound = None
        if policy.get('max_source_units') is not None:
            factors = {'UNIDADE': Decimal(1), 'MIL': Decimal(1000), 'MILHAO': Decimal(1000000)}
            def scale(row):  # use_analytical_scale (v17): the scale after the control rules, as in precision.configured_comparison_bound
                return (row.get('analytical_scale') or row.get('scale')) if policy.get('use_analytical_scale') else row.get('scale')
            scales = [factors.get(scale(self.history_by_origin[o])) for c in cells for o in c.origins if o in self.history_by_origin]
            if not scales or any(f is None for f in scales):
                return None
            units_bound = policy['max_source_units'] * max(scales)
        bound = relative_bound if units_bound is None else min(relative_bound, units_bound)
        if abs(difference) > bound:
            return None
        return {'hypothesis': 'immaterial_route_difference_accepted', 'version': policy['version'], 'fraction': str(policy['fraction']),
                'max_source_units': policy.get('max_source_units'), 'difference': str(difference), 'relative_bound': str(relative_bound),
                'units_bound': None if units_bound is None else str(units_bound), 'bound': str(bound), 'values': [str(c.value) for c in cells],
                'not_performed': ['identification_of_the_correct_figure', 'notes_review_of_the_difference']}

    def route_preference(self, kept, other, difference):
        """v15 route_disagreement_action: the labeled assumption keeping ``kept`` (the route of the current document) over ``other``."""
        policy = self.comparability_policy.settings.get('route_disagreement_action')
        if not policy or kept.value is None or other.value is None or kept.signatures != other.signatures:
            return None
        return {'hypothesis': 'current_document_route_preferred', 'version': policy['version'], 'kept_route': kept.formula,
                'other_route': other.formula, 'kept_value': str(kept.value), 'other_value': str(other.value), 'difference': str(difference),
                'not_performed': ['identification_of_the_revised_quarter', 'notes_review_of_the_difference']}

    def reconciliation_limit(self, cells):
        if not self.comparability_policy.settings.get('comparison_allowance'):
            return self.tolerance
        bound, _, _ = self.comparison_bound(cells)
        return max(self.tolerance, bound or self.tolerance)

    def check_basis(self, mapping, cells, result):
        """Require positive period-bridge evidence for multi-document flows."""
        if mapping['kind'] != 'flow':
            return result
        from marketdata.analytics.accounting_basis import AccountingBasis, matching_rows
        key = mapping['variable']
        if key not in self.basis_cache:
            # The basis keeps only the history rows that match the mapping, in order: give it those rows.
            basis_mapping = mapping | {'method_invariant': True} if method_invariant_mapping(mapping, self.method_invariant) else mapping
            self.basis_cache[key] = AccountingBasis(matching_rows(self, 'history', mapping), basis_mapping, self.tolerance,
                self.precision_evidence, self.cutoff, self.comparability_policy.settings.get('comparison_allowance'),
                statement_order=self.latest_known, rows_normalized=True,
                deterministic=bool(self.comparability_policy.settings.get('deterministic_basis')),
                evidence_scope=self.comparability_policy.settings.get('basis_evidence_scope', 'accumulated'))
        reasons, evidence = self.basis_cache[key].check(set().union(*(c.origins for c in cells)))
        if self.documentary_evidence is not None:
            reasons, evidence = self.documentary_evidence.check(mapping, cells, result, self, reasons, evidence)
        reasons, evidence = self.comparability_policy.check(mapping, cells, result, self, reasons, evidence)
        result.calculation['accounting_basis'] = evidence
        if reasons:
            result.value = None
            result.reasons |= reasons
        return result

    def reported(self, mapping, start, end):
        if mapping.get('source_variants'):
            return self.reported_source_variant(mapping, start, end)
        candidates = []
        for statement in mapping["statements"]:
            if mapping["kind"] == "stock":
                candidates += [r for r in self.rows if r["statement_type"] == statement and r["account_code"] == mapping["code"] and r["end_date"] == end]
            else:
                candidates += self.index.get((statement, mapping["code"], start, end), [])
        return self.evaluate_reported(mapping, start, end, candidates)

    def reported_source_variant(self, mapping, start, end):
        """Reviewed account-layout aliases, bounded to exact source documents.

        A layout rule changes the account locator, not the value, scope or
        historical availability. Competing rules cannot choose a preferred row.
        Source identities are retained before semantic projection.
        """
        candidates = []
        for row in self.rows:
            if row['end_date'] != end or (mapping['kind'] == 'flow' and row['start_date'] != start):
                continue
            rules = [v for v in mapping['source_variants']
                     if v['document_key'] == row['document_key']
                     and v['company_id'] == row['company_id']
                     and v['consolidated'] == row['consolidated']
                     and v['start'] <= end <= v['end']]
            if len(rules) > 1:
                return Cell(reasons={'conflicting_source_layout_mappings'})
            if rules:
                v = rules[0]
                if (row['statement_type'], row['account_code']) != (v['statement'], v['code']):
                    continue
                if (v.get('status') != 'validated' or not v.get('source_sha256') or
                    not v.get('source') or not v.get('id') or not v.get('available_date') or
                    not self.cutoff or v['available_date'] > self.cutoff):
                    return Cell(reasons={'source_layout_mapping_not_validated_at_cutoff'}, origins={row['canonical_id']})
                if row['account_name'] not in v['names']:
                    return Cell(reasons={'source_layout_description_not_verified'}, origins={row['canonical_id']})
                candidates.append(row | {'account_code': mapping['code'], 'account_name': mapping['names'][0],
                    'semantic_source': {'mapping_id': v['id'], 'mapping_version': v.get('version'),
                        'statement': row['statement_type'], 'account_code': row['account_code'],
                        'account_name': row['account_name'], 'canonical_id': row['canonical_id'], 'evidence': v}})
            elif (row['statement_type'] in mapping['statements'] and row['account_code'] == mapping['code']):
                candidates.append(row)
        return self.evaluate_reported(mapping, start, end, candidates)

    def evaluate_reported(self, mapping, start, end, candidates):
        """Shared quality/availability checks, also for explicitly curated concepts."""
        if self.pins(end):
            candidates = self.pinned(candidates)
        if not candidates:
            return Cell(reasons={"account_period_not_available_at_cutoff"})
        # Stage key contradicted_zero_comparative_rules (decision of 14/12/2026, "O valor do próprio período"): a comparative zero that a
        # control rule with one of these prefixes marked as contradicted by the document of its own period (marketdata/live/zero_comparativo.py)
        # leaves the competition, and the latest unmarked row known at the cutoff stands (the own period's document, or a later comparative of
        # the same window: in the proof E9j of 14/12/2026 no such row differed from the own period). Its value, or its zero when it confirms the
        # zero. Without another candidate the cell stays documented_window_not_reported, as before.
        replaced = []
        if self.contradicted_zero_rules:
            def contradicted(r):
                return (r['quality_status'] == 'documented_window_not_reported' and r.get('applied_rule_ids')
                        and all(str(i).startswith(self.contradicted_zero_rules) for i in r['applied_rule_ids']))
            rest = [r for r in candidates if not contradicted(r)]
            if rest and len(rest) < len(candidates):
                replaced = [{k: r.get(k) for k in ('canonical_id', 'document_key', 'start_date', 'end_date', 'applied_rule_ids')}
                            for r in candidates if contradicted(r)]
                candidates = rest
        # Never use ingestion order to choose between contemporaneous candidates.
        rank = max(self.candidate_rank(r) for r in candidates)
        candidates = [r for r in candidates if self.candidate_rank(r) == rank]
        # A reviewed source may explicitly lack a serialized placeholder
        # window. It is not a conflicting reported value. Keep its evidence,
        # without selecting an older document or treating a raw zero as absent
        # merely because it looks suspicious.
        excluded = [r for r in candidates if r['quality_status']=='documented_window_not_reported']
        candidates = [r for r in candidates if r['quality_status']!='documented_window_not_reported']
        excluded_evidence = [{k:r.get(k) for k in ('canonical_id','document_key','start_date','end_date','applied_rule_ids','control_restrictions')} for r in excluded]
        if not candidates:
            return Cell(reasons={'documented_window_not_reported'}, calculation={'method':'reported_window_absent_documented','excluded_source_placeholders':excluded_evidence})
        reasons, signatures, values = set(), set(), set()
        description_evidence = []
        for r in candidates:
            # Document type does not determine the duration of a reported row.
            # The caller requests exact start/end dates; a short fiscal DFP can
            # therefore report a valid calendar quarter without reporting TTM.
            # Twelve-month routes separately request a twelve-month interval.
            if mapping["kind"] == "flow" and r["start_date"] and any(r["start_date"] < b <= r["end_date"] for b in self.breaks):
                if self.comparability_policy.settings.get('mode') != 'continuity_hypothesis':
                    reasons.add("external_accounting_break_crossed")
                else:
                    description_evidence.append({'origin': r['canonical_id'], 'warning': 'external_accounting_break_crossed'})
            if r["quality_status"] != "available":
                reasons.add(r["quality_status"])
            # A v12 operand-scope row is the published individual line: its label is checked as individual and its
            # signature takes the mapping's canonical name, like the individual scope does.
            individual_label = not self.consolidated or bool(r.get('scope_operand_equivalence'))
            valid_names = scope_account_names(mapping, False if r.get('scope_operand_equivalence') else self.consolidated)
            if not label_matches(r['account_name'],valid_names,mapping):
                reasons.add("account_definition_not_verified")
            if r["analytic_value"] is None:
                reasons.add("null_analytical_value")
            else:
                values.add(r["analytic_value"])
            signature_name = mapping['names'][0] if (individual_label and r['account_name'] in valid_names) else r['account_name']
            if enabled(mapping):
                signature_name=normalized_label(signature_name, mapping['description_normalization'])
                description_evidence.append({'origin':r['canonical_id'],'original_description':r['account_name'],
                    'normalized_description':signature_name,'normalization':mapping['description_normalization'],
                    'scope':'configured orthography only; code, method, signs and economic meaning unchanged'})
            equivalence = mapping.get('description_equivalence')
            if equivalence and label_matches(r['account_name'], equivalence.get('aliases', []), mapping):
                known = (equivalence.get('status') == 'validated' and equivalence.get('id')
                         and equivalence.get('source_sha256') and equivalence.get('source_url')
                         and equivalence.get('available_date') and self.cutoff
                         and equivalence['available_date'] <= self.cutoff
                         and equivalence.get('canonical_description') in mapping['names'])
                if known:
                    signature_name = equivalence['canonical_description']
                    if enabled(mapping):
                        signature_name = normalized_label(signature_name, mapping['description_normalization'])
                    description_evidence.append({'origin':r['canonical_id'], 'original_description':r['account_name'],
                                                 'mapping_evidence':equivalence})
                else:
                    reasons.add('description_equivalence_not_validated_at_cutoff')
            statement_key = (cash_flow_family(r["statement_type"], r["account_code"]) if method_invariant_mapping(mapping, self.method_invariant)
                             else r["statement_type"])
            signatures.add((statement_key, r["account_code"], signature_name, r["consolidated"], r["currency"], comparison_scale(r)))
        candidate_reconciliation = None
        selected_candidates = candidates
        if len(values) > 1:
            # A reviewed annex can corroborate a structured value with its
            # documented publication precision. Retain the structured source,
            # not an average; a material conflict or missing precision still
            # restricts the value. This never adjudicates two conflicting CSVs.
            from marketdata.analytics.precision import select_structured_corroborated_by_annex
            selected, reconciliation = select_structured_corroborated_by_annex(candidates, self.precision_evidence, self.cutoff)
            if not reasons and selected:
                selected_candidates = selected
                values = {selected[0]['analytic_value']}
                candidate_reconciliation = reconciliation
            else:
                reasons.add("contemporaneous_candidates_disagree")
        if len(signatures) > 1:
            reasons.add("incompatible_account_regime_currency_scale_or_method")
        value = next(iter(values)) if not reasons and values else None
        origins = {r["canonical_id"] for r in selected_candidates}
        substituted = [r['scope_operand_equivalence'] for r in selected_candidates if r.get('scope_operand_equivalence')]
        scope_operand = ({'scope_assumption': {'hypothesis': 'scope_operand_individual_equivalent',
            'version': substituted[0]['policy_version'], 'origins': sorted(r['canonical_id'] for r in selected_candidates if r.get('scope_operand_equivalence')),
            'documents': sorted({s['document_key'] for s in substituted}),
            'windows': sorted({json.dumps(s['window'], sort_keys=True) for s in substituted}),
            'evidence': list({json.dumps(s, sort_keys=True): s for s in substituted}.values()),
            'not_performed': sorted({v for s in substituted for v in s['not_performed']})}} if substituted else {})
        owners_rule = [r for r in selected_candidates if 'owners_equal_total_no_nci_proven' in (r.get('control_warnings') or [])]
        if owners_rule:
            # v12 owners_total_without_nci: the zero attribution was resolved by the controls layer as owners = total.
            scope_operand = {**scope_operand, 'control_assumption': {'hypothesis': 'owners_equal_total_no_nci_proven',
                'origins': sorted(r['canonical_id'] for r in owners_rule), 'documents': sorted({r['document_key'] for r in owners_rule}),
                'evidence': 'income attribution reported as zero for owners and non-controlling interests; non-controlling equity of the same document reported as zero',
                'not_performed': ['attribution_reported_by_the_issuer', 'notes_review_of_non_controlling_interests']}}
        return Cell(value, reasons, origins, signatures, "reported", {"method": "reported", "equivalent_candidates": sorted(origins),
            **scope_operand,
            **({'normalized_dimension_evidence':[{ 'origin':r['canonical_id'], **r['dimension_normalization_evidence']} for r in selected_candidates if r.get('dimension_normalization_evidence')]} if any(r.get('dimension_normalization_evidence') for r in selected_candidates) else {}),
            **({'excluded_source_placeholders':excluded_evidence} if excluded_evidence else {}),
            **({'contradicted_zero_replaced_by_own_period':replaced} if replaced else {}),
            **({'declared_scale_contradiction':[{'origin':r['canonical_id'],**r['declared_scale_contradiction']} for r in candidates if r.get('declared_scale_contradiction')]} if any(r.get('declared_scale_contradiction') for r in candidates) else {}),
            **({'reported_candidate_reconciliation': candidate_reconciliation} if candidate_reconciliation else {}),
            **({'description_equivalence':description_evidence} if description_evidence else {}),
            **({'documentary_metadata':[{k:r.get(k) for k in ('canonical_id','source_original_start_date','source_original_end_date','start_date','end_date','metadata_applied_rule_ids','documentary_metadata_review_json')} for r in selected_candidates if r.get('documentary_metadata_rules_json')]} if any(r.get('documentary_metadata_rules_json') for r in selected_candidates) else {}),
            **({'documentary_reported_sources':[{k:r.get(k) for k in ('canonical_id','documentary_account_id','documentary_catalog_version','documentary_catalog_sha256','documentary_definition','documentary_source_json','available_date')} for r in candidates if r.get('source_kind')=='reviewed_documentary_reported']} if any(r.get('source_kind')=='reviewed_documentary_reported' for r in candidates) else {}),
            **({'account_controls':[{k:(str(r[k]) if k in {'raw_analytic_value','analytic_value'} and r.get(k) is not None else r.get(k)) for k in ['canonical_id','raw_analytic_value','analytic_value','control_restrictions','control_warnings','applied_rule_ids','available_date','analytical_scale']} for r in candidates]} if any(r.get('treatment_timeline') for r in candidates) else {}),
            **({"semantic_sources": [r["semantic_source"] for r in candidates]} if any("semantic_source" in r for r in candidates) else {})})

    def quarter(self, mapping, end):
        key = (mapping["variable"], end)
        if key in self.cache:
            return self.cache[key]
        if mapping["kind"] == "stock":
            result = self.reported(mapping, None, end)
            self.cache[key] = result
            return result
        d = date.fromisoformat(end)
        if d.month not in (3, 6, 9, 12) or d.day != calendar.monthrange(d.year, d.month)[1]:
            if (self.comparability_policy.settings.get('fiscal_calendar') == 'document_derived'
                    and d.day == calendar.monthrange(d.year, d.month)[1] and mapping["kind"] == "flow"):
                result = self.noncalendar_quarter(mapping, end)
                self.cache[key] = result
                return result
            return Cell(reasons={"non_calendar_or_irregular_period"})
        # flows only: a stock returned above
        start, fiscal = quarter_start(end), f"{d.year}-01-01"
        direct = self.reported(mapping, start, end)
        if d.month == 3:
            result = direct
        else:
            current = self.reported(mapping, fiscal, end)
            previous = self.reported(mapping, fiscal, quarter_end(end, -1))
            derived = combine([current, previous], [1, -1], "annual_minus_nine_months" if d.month == 12 else "compatible_ytd_difference")
            derived.calculation.update(window_start=start, window_end=end)
            derived = self.check_basis(mapping, [current, previous], derived)
            result = self.resolve_quarter(direct, current, previous, derived)
        # A fiscal year can start outside January while still publishing
        # accumulations whose difference is an exact calendar quarter. The
        # fallback is allowed only when the January *current* operand is
        # genuinely absent; it never bypasses a restricted report or a
        # conflicting January route.
        absent = {'account_period_not_available_at_cutoff', 'documented_window_not_reported'}
        january_current = direct if d.month == 3 else current
        if (result.value is None and not direct.origins and direct.reasons <= absent
                and not january_current.origins and january_current.reasons <= absent):
            result = self.fiscal_quarter_difference(mapping, end, result)
        if (mapping['kind']=='flow' and direct.calculation.get('excluded_source_placeholders')
                and result.calculation is not direct.calculation):
            result.calculation['unselected_direct_placeholder_evidence']=direct.calculation
        self.cache[key] = result
        return result

    def resolve_quarter(self, direct, current, previous, derived):
        """Choose between a directly reported quarter and its YTD difference."""
        # A restricted candidate is evidence, not an absent method to bypass.
        if direct.origins and derived.origins and current.origins and previous.origins:
            valid = [c for c in (direct, derived) if c.value is not None and not c.reasons]
            kept, rejected = self.without_contradicted_operand_scope(valid) if len(valid) == 2 else (valid, [])
            if rejected:
                # v12 operand scope: keep the route from consolidated rows only; the contradicted one stays in the lineage.
                chosen = kept[0]
                label = 'reported_operand_scope_derivation_rejected' if chosen is direct else 'derived_operand_scope_report_rejected'
                return Cell(chosen.value, set(chosen.reasons), set(chosen.origins), set(chosen.signatures), label,
                            {'selected': chosen.calculation, 'rejected_scope_operand_alternatives': [r.calculation for r in rejected]})
            if direct.value is not None and not direct.reasons and (derived.value is None or derived.reasons):
                # A coherent directly reported quarter remains usable;
                # a stale subtraction is not evidence against that row.
                result = Cell(direct.value, set(direct.reasons), set(direct.origins), set(direct.signatures),
                    'reported_with_incompatible_derivation_rejected', {'reported': direct.calculation, 'rejected_derivation': derived.calculation})
            elif direct.value is None or derived.value is None:
                result = combine([direct, derived], [1, 0], "direct_and_derived_restriction")
            elif direct.signatures != derived.signatures:
                result = Cell(None, {'valid_routes_incompatible_dimensions'}, direct.origins | derived.origins,
                    direct.signatures | derived.signatures, 'direct_versus_difference',
                    {'method': 'comparison_failed_dimensions', 'inputs': [direct.calculation, derived.calculation]})
            elif abs(direct.value - derived.value) > self.tolerance:
                from marketdata.analytics.precision import comparison_bound
                bound, reason, sources = self.comparison_bound([direct, current, previous])
                difference = direct.value - derived.value
                metadata = {"reported": str(direct.value), "derived": str(derived.value), "difference": str(difference), "tolerance": str(bound) if bound is not None else None, "precision_reason": reason, "precision_sources": sources}
                relative = None if bound is not None and abs(difference) <= bound else self.relative_route_acceptance([direct, derived], difference)
                if bound is not None and abs(difference) <= bound:
                    route = 'reported_accepted_research_allowance' if reason.startswith('research_source_scale_allowance:') else 'reported_accepted_documented_precision'
                    result = combine([direct, derived], [1, 0], route)
                    result.calculation.update(metadata)
                elif relative:
                    result = combine([direct, derived], [1, 0], 'reported_accepted_relative_immaterial')
                    result.calculation.update(metadata, tolerance_assumption=relative)
                else:
                    result = Cell(None, {"direct_derived_disagreement"}, direct.origins | derived.origins, direct.signatures | derived.signatures, "direct_versus_difference", {"method": "comparison_failed", "inputs": [direct.calculation, derived.calculation], **metadata})
            else:
                result = combine([direct, derived], [1, 0], "reported_checked_against_difference")
        elif direct.origins:
            result = direct
        else:
            result = derived
        return result

    def fiscal_year_end_month(self, end):
        """Month of the latest DFP known at the cutoff (fiscal years not ending in December)."""
        ends = [d['reference_date'] for d in self.document_metadata.values()
                if d.get('document_type') == 'DFP' and d.get('filing_date') and self.cutoff
                and d['filing_date'] <= self.cutoff and d['reference_date'] <= end]
        return int(max(ends)[5:7]) if ends else None

    @staticmethod
    def fiscal_start(end, year_end_month):
        d, first = date.fromisoformat(end), year_end_month % 12 + 1
        return date(d.year if d.month >= first else d.year - 1, first, 1).isoformat()

    def noncalendar_quarter(self, mapping, end):
        """Opt-in quarter for a fiscal year ending outside December (policy ``fiscal_calendar``).

        Same routes and controls as the calendar case, with the fiscal year
        start taken from the latest DFP reference month known at the cutoff.
        """
        d, year_end = date.fromisoformat(end), self.fiscal_year_end_month(end)
        if year_end is None or year_end in (3, 6, 9, 12) or (d.month - year_end) % 3:
            return Cell(reasons={"non_calendar_or_irregular_period"})
        start, fiscal = quarter_start(end), self.fiscal_start(end, year_end)
        direct = self.reported(mapping, start, end)
        if start == fiscal:
            result = direct
        else:
            current = self.reported(mapping, fiscal, end)
            previous = self.reported(mapping, fiscal, quarter_end(end, -1))
            formula = 'fiscal_annual_minus_nine_months_noncalendar' if d.month == year_end else 'fiscal_ytd_difference_noncalendar'
            derived = combine([current, previous], [1, -1], formula)
            derived.calculation.update(window_start=start, window_end=end, fiscal_start=fiscal)
            derived = self.check_basis(mapping, [current, previous], derived)
            result = self.resolve_quarter(direct, current, previous, derived)
        result.calculation['fiscal_calendar'] = {'mode': 'document_derived', 'fiscal_start': fiscal,
            'fiscal_year_end_month': year_end, 'source': 'latest DFP reference month known at cutoff'}
        return result

    def fiscal_quarter_difference(self, mapping, end, unavailable):
        """Subtract exact same-start fiscal accumulations, without re-basing them.

        This only changes the operand locator. Source, document, precision,
        temporal and comparability controls are the same as the January route.
        A restricted complete alternative is preserved and cannot be hidden by
        choosing another cumulative start with greater coverage.
        """
        finish = date.fromisoformat(end)
        first = quarter_start(end)
        previous_end = quarter_end(end, -1)
        lower = (date.fromisoformat(quarter_end(end, -4)) + timedelta(days=1)).isoformat()
        january = f'{finish.year}-01-01'
        starts = sorted({r['start_date'] for r in self.rows
                         if r.get('start_date') and r['end_date'] == end
                         and r['start_date'].endswith('-01')
                         and lower <= r['start_date'] < first
                         and r['start_date'] != january})
        attempted = []
        complete = []
        for start in starts:
            current = self.reported(mapping, start, end)
            previous = self.reported(mapping, start, previous_end)
            if not current.origins:
                continue
            cell = combine([current, previous], [1, -1], 'compatible_fiscal_ytd_difference')
            cell.calculation.update(window_start=first, window_end=end,
                                    fiscal_start=start,
                                    component_periods=[[start,end],[start,previous_end]])
            cell = self.check_basis(mapping, [current, previous], cell)
            attempted.append(cell)
            if previous.origins:
                complete.append(cell)
        if not attempted:
            return unavailable
        def audit(cell):
            return {'fiscal_start':cell.calculation['fiscal_start'],
                    'value':str(cell.value) if cell.value is not None else None,
                    'reasons':sorted(cell.reasons),'origins':sorted(cell.origins),
                    # Alternatives remain inspectable without contaminating the
                    # chosen route's inherited hypothesis/evidence traversal.
                    'calculation_json':json.dumps(cell.calculation,ensure_ascii=False)}
        valid = [c for c in complete if c.value is not None and not c.reasons]
        restricted = [c for c in complete if c.value is None or c.reasons]
        if not valid:
            result = Cell(None, unavailable.reasons | set().union(*(c.reasons for c in attempted)),
                          set().union(*(c.origins for c in attempted)),
                          set().union(*(c.signatures for c in attempted)),
                          'fiscal_quarter_difference_unavailable')
        elif restricted:
            result = Cell(None, {'fiscal_derivation_alternative_restricted'} | set().union(*(c.reasons for c in restricted)),
                          set().union(*(c.origins for c in complete)),
                          set().union(*(c.signatures for c in complete)),
                          'fiscal_quarter_difference_conflict')
        elif any(c.signatures != valid[0].signatures for c in valid[1:]) or any(abs(c.value-valid[0].value)>self.reconciliation_limit([c, valid[0]]) for c in valid[1:]):
            result = Cell(None, {'valid_fiscal_routes_disagree'},
                          set().union(*(c.origins for c in valid)),
                          set().union(*(c.signatures for c in valid)),
                          'fiscal_quarter_difference_conflict')
        else:
            from marketdata.analytics.comparability_policy import selected_evidence
            # Same exact quarter and dimensions; prefer the positively supported
            # route when equivalent hypothetical alternatives also exist.
            valid.sort(key=lambda c: any('continuity_assumption' in n for n in selected_evidence(c.calculation)))
            chosen = valid[0]
            result = Cell(chosen.value, set(chosen.reasons), set(chosen.origins),
                          set(chosen.signatures), chosen.formula, dict(chosen.calculation))
        result.calculation['fiscal_route_diagnostics'] = [audit(c) for c in attempted]
        result.calculation['rejected_january_route_json'] = json.dumps(unavailable.calculation,ensure_ascii=False)
        return result
    def ttm_accumulated(self, mapping, end):
        """Prior regular annual + current YTD - prior matching YTD.

        This identity is not evidence of accounting continuity. The exact-period
        documentary bridge check applies to all three reported components.
        Missing quarters are not operands of this route.
        """
        d = date.fromisoformat(end)
        prior_end = quarter_end(end, -4)
        fiscal_calendar = None
        if (mapping['kind'] == 'flow' and d.month not in (3, 6, 9, 12)
                and self.comparability_policy.settings.get('fiscal_calendar') == 'document_derived'):
            year_end = self.fiscal_year_end_month(end)
            if year_end is None or year_end in (3, 6, 9, 12) or (d.month - year_end) % 3 or d.month == year_end:
                return Cell(reasons={'accumulated_ttm_route_not_applicable'})
            fiscal = self.fiscal_start(end, year_end)
            prior_fiscal = str(int(fiscal[:4]) - 1) + fiscal[4:]
            annual_end = (date.fromisoformat(fiscal) - timedelta(days=1)).isoformat()
            periods = [(prior_fiscal, annual_end), (fiscal, end), (prior_fiscal, prior_end)]
            fiscal_calendar = {'mode': 'document_derived', 'fiscal_start': fiscal, 'fiscal_year_end_month': year_end}
        elif (mapping['kind'] == 'flow' and self.comparability_policy.settings.get('fiscal_quarter_end_years')
              and self.fiscal_year_end_month(end) in (3, 6, 9) and d.month != self.fiscal_year_end_month(end)):
            # v12 (E07): a fiscal year ending in March, June or September, at a calendar quarter end: prior fiscal annual +
            # current fiscal YTD - prior fiscal YTD (the January windows of the calendar route are never published).
            year_end = self.fiscal_year_end_month(end)
            fiscal = self.fiscal_start(end, year_end)
            prior_fiscal = str(int(fiscal[:4]) - 1) + fiscal[4:]
            annual_end = (date.fromisoformat(fiscal) - timedelta(days=1)).isoformat()
            periods = [(prior_fiscal, annual_end), (fiscal, end), (prior_fiscal, prior_end)]
            fiscal_calendar = {'mode': 'document_derived_quarter_end_year', 'fiscal_start': fiscal, 'fiscal_year_end_month': year_end}
        elif mapping['kind'] != 'flow' or d.month not in (3, 6, 9):
            return Cell(reasons={'accumulated_ttm_route_not_applicable'})
        else:
            annual_end = f'{d.year-1}-12-31'
            periods = [(f'{d.year-1}-01-01', annual_end),
                       (f'{d.year}-01-01', end), (f'{d.year-1}-01-01', prior_end)]
        cells = [self.reported(mapping, start, finish) for start, finish in periods]
        result = combine(cells, [1, 1, -1], 'prior_annual_plus_current_ytd_minus_prior_ytd')
        result.calculation['component_periods'] = [list(p) for p in periods]
        result.calculation['component_origins'] = [sorted(c.origins) for c in cells]
        result.calculation['component_values'] = [str(c.value) if c.value is not None else None for c in cells]
        result.calculation['window_start'] = (date.fromisoformat(prior_end)+timedelta(days=1)).isoformat()
        result.calculation['window_end'] = end
        if fiscal_calendar:
            result.calculation['fiscal_calendar'] = fiscal_calendar
        result = self.check_basis(mapping, cells, result)
        return result

    def ttm(self, mapping, end):
        # A reported exact twelve-month flow is a source observation in its own
        # right. It must not depend on whether Q4 (or another quarter) can be
        # reconstructed across different documents.
        d = date.fromisoformat(end)
        if d.day != calendar.monthrange(d.year, d.month)[1]:
            return Cell(reasons={"non_calendar_or_irregular_period"})
        start = (date.fromisoformat(quarter_end(end, -4)) + timedelta(days=1)).isoformat()
        direct = self.reported(mapping, start, end)
        quarters = [self.quarter(mapping, quarter_end(end, -i)) for i in range(4)]
        derived = combine(quarters, [1]*4, "sum_four_consecutive_quarters_at_current_cutoff")
        derived.calculation.update(window_start=start, window_end=end)
        derived = self.check_basis(mapping, quarters, derived)
        accumulated = self.ttm_accumulated(mapping, end)
        def evidence(cell):
            return {"value": str(cell.value) if cell.value is not None else None,
                    "reasons": sorted(cell.reasons), "origins": sorted(cell.origins),
                    "formula": cell.formula, "calculation": cell.calculation}
        selection = {"period_start": start, "period_end": end,
                     "reported_route": evidence(direct), "quarter_sum_route": evidence(derived),
                     "accumulated_route": evidence(accumulated)}
        alternatives = [c for c in (derived, accumulated) if c.value is not None]
        if direct.value is not None and not direct.reasons:
            alternatives, rejected_scope = self.without_contradicted_operand_scope(alternatives + [direct])
            alternatives = [c for c in alternatives if c is not direct]
            if rejected_scope and not any(r is direct for r in rejected_scope):
                selection['rejected_scope_operand_alternatives'] = [evidence(c) | {
                    'rejection': 'scope_operand_route_contradicted_by_consolidated_route'} for c in rejected_scope]
        elif len([c for c in alternatives if not c.reasons]) == 2:
            alternatives, rejected_scope = self.without_contradicted_operand_scope(alternatives)
            if rejected_scope:
                selection['rejected_scope_operand_alternatives'] = [evidence(c) | {
                    'rejection': 'scope_operand_route_contradicted_by_consolidated_route'} for c in rejected_scope]
        if direct.value is not None:
            from marketdata.analytics.comparability_policy import selected_evidence
            rejected = [c for c in alternatives
                        if any('continuity_assumption' in n for n in selected_evidence(c.calculation))
                        and (direct.signatures != c.signatures or abs(direct.value-c.value) > self.reconciliation_limit([direct,c]))]
            if rejected:
                # A hypothesis contradicted by the exact reported window is
                # not a second proven route that can invalidate that report.
                # Keep the attempted values/conflict visible, never average.
                selection['rejected_hypothetical_alternatives'] = [evidence(c) | {
                    'rejection': 'continuity_hypothesis_contradicted_by_valid_reported_window'} for c in rejected]
                alternatives = [c for c in alternatives if not any(c is r for r in rejected)]
        if direct.origins:
            # A restricted reported candidate is not absence and cannot be
            # bypassed with another version or a convenient derivation.
            reasons = set(direct.reasons)
            if direct.value is not None and alternatives:
                if any(direct.signatures != c.signatures for c in alternatives):
                    reasons.add("incompatible_account_regime_currency_scale_or_method")
                disagreements = []
                for c in alternatives:
                    diff = abs(direct.value - c.value)
                    if diff > self.tolerance:
                        from marketdata.analytics.precision import comparison_bound
                        b, reason, sources = self.comparison_bound([direct, c])
                        selection.setdefault('route_comparison_checks', []).append({'difference':str(diff),'bound':str(b) if b is not None else None,'reason':reason,'sources':sources})
                        effective_bound = max(self.tolerance, b or self.tolerance)
                        relative = self.relative_route_acceptance([direct, c], direct.value - c.value) if diff > effective_bound else None
                        if relative:
                            selection.setdefault('tolerance_assumption', relative)
                        elif diff > effective_bound:
                            disagreements.append(c)
                preferred = [self.route_preference(direct, c, direct.value - c.value) for c in disagreements]
                if disagreements and all(preferred):
                    selection['route_preference_assumption'] = preferred[0]
                    selection['comparison'] = 'conflict_current_document_preferred'
                elif disagreements:
                    reasons.add("direct_derived_disagreement")
                    selection['comparison'] = 'conflict'
                else:
                    selection['comparison'] = 'reconciled'
            else:
                selection['comparison'] = 'reported_restricted' if direct.value is None else 'alternative_unavailable'
            selection['selected_route'] = 'reported_exact_twelve_months'
            result = Cell(None if reasons else direct.value, reasons, set(direct.origins),
                          set(direct.signatures), 'reported_exact_twelve_months', selection)
        else:
            # Both candidates describe this exact mapping and twelve-month
            # window and have passed their own scope/availability controls.
            # Prefer positive evidence over an assumed bridge. Equality alone
            # is not evidence: dimension and value conflicts still block below.
            from marketdata.analytics.comparability_policy import selected_evidence
            alternatives.sort(key=lambda c: any(
                'continuity_assumption' in node for node in selected_evidence(c.calculation)))
            chosen = alternatives[0] if alternatives else derived
            reasons = set(chosen.reasons)
            # A failed numerical reconciliation is not missing context. An
            # alternative accumulated route must not hide a contradiction in
            # an exact constituent quarter of this same concept/window. This
            # applies only to actual selected quarter controls, not rejected
            # zero-weight alternatives or unrelated accounts. Reported exact
            # twelve-month values are handled separately above.
            conflicting_quarters = [
                {'period_end': quarter_end(end, -i), **evidence(c)}
                for i, c in enumerate(quarters)
                if c.reasons & {'direct_derived_disagreement', 'valid_routes_incompatible_dimensions'}
            ]
            # A rejected subtraction is not a second valid measurement. Its
            # unreconciled periods remain in quarter_sum_route, but cannot
            # invalidate the selected route by themselves. Only the quarter's
            # OWN conflict between valid candidates participates above.
            if alternatives and conflicting_quarters:
                reasons.add('ttm_constituent_reconciliation_conflict')
                selection['unresolved_constituent_conflicts'] = conflicting_quarters
            if not alternatives:
                reasons |= accumulated.reasons - {'accumulated_ttm_route_not_applicable'}
            if len(alternatives) == 2:
                if derived.signatures != accumulated.signatures:
                    reasons.add('incompatible_account_regime_currency_scale_or_method')
                diff = abs(derived.value - accumulated.value)
                if diff > self.tolerance:
                    from marketdata.analytics.precision import comparison_bound
                    bound, precision_reason, sources = self.comparison_bound([derived, accumulated])
                    selection['route_precision_check'] = {'difference': str(diff), 'bound': str(bound) if bound is not None else None,
                        'reason': precision_reason, 'sources': sources}
                    if bound is None or diff > max(self.tolerance, bound):
                        relative = self.relative_route_acceptance([derived, accumulated], derived.value - accumulated.value)
                        preferred = None if relative else self.route_preference(accumulated, derived, accumulated.value - derived.value)
                        if relative:
                            selection['tolerance_assumption'] = relative
                        elif preferred:
                            selection['route_preference_assumption'] = preferred
                            chosen = accumulated
                            reasons = set(accumulated.reasons) | (reasons - set(derived.reasons))
                        else:
                            reasons.add('valid_ttm_routes_disagree')
            selection['selected_route'] = chosen.formula
            selection['comparison'] = ('conflict' if reasons and alternatives else
                                       'conflict_current_document_preferred' if 'route_preference_assumption' in selection else
                                       'reconciled' if len(alternatives)==2 else 'single_valid_route' if alternatives else 'no_valid_route')
            origins = chosen.origins if not reasons or len(alternatives)<2 else derived.origins | accumulated.origins
            result = Cell(None if reasons else chosen.value, reasons, set(origins),
                          set(chosen.signatures), chosen.formula, selection)
        if any(quarter_start(quarter_end(end, -3)) < b <= end for b in self.breaks):
            if self.comparability_policy.settings.get('mode') != 'continuity_hypothesis':
                result.value = None
                result.reasons.add("external_accounting_break_crossed")
            else:
                result.calculation['break_warning'] = 'external_accounting_break_crossed'
        return result
