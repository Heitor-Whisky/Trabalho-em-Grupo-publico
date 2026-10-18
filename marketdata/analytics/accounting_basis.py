"""Document-basis evidence for flows, using only rows known at the cutoff.

Unchanged codes are not evidence against an observed restatement. Explicitly
reported exact-period overlaps bridge documents. A changed comparative with no
coherent bridge makes mixing unsafe.
This is a structured-data check, not a certification of accounting perimeter.
"""
from collections import defaultdict
from itertools import combinations
from marketdata.analytics.normalized_dimensions import comparison_scale, normalize_dimension_rows
from marketdata.analytics.account_labels import label_matches, normalized_label, enabled, scope_account_names


def _matches_key(mapping):
    """Everything ``AccountingBasis.matches`` reads from a mapping. Semantic members are
    the dictionary's own long-lived records, so their identities are stable keys."""
    members = mapping.get('semantic_members')
    return (None if members is None else tuple(id(m) for m in members), tuple(mapping.get('statements') or ()),
            mapping.get('code'), tuple(sorted(mapping.get('names') or ())), mapping.get('description_normalization'))


def _row_index(engine, attribute, field):
    """Positions of ``getattr(engine, attribute)`` grouped by ``field(row)``, built once per row list
    (same identity contract as ``matching_rows``)."""
    rows = getattr(engine, attribute)
    cache = engine.__dict__.setdefault('_basis_row_index', {})
    key = (attribute, field, id(rows))
    hit = cache.get(key)
    if hit is None or hit[0] is not rows:
        index = defaultdict(list)
        for i, r in enumerate(rows):
            index[field(r)].append(i)
        hit = cache[key] = (rows, index)
    return hit[1]


def _statement_code(row):
    return (row.get('statement_type'), row.get('account_code'))


def _origin(row):
    return row['canonical_id']


def _published_account(row):
    return (row.get('statement_type'), row.get('account_code'), row.get('account_name'), row.get('end_date'))


def row_keys(engine, attribute):
    """(statement, code, account name, end date) of every row of ``getattr(engine, attribute)``, for membership tests."""
    return _row_index(engine, attribute, _published_account)


def rows_with_origins(engine, attribute, origins):
    """``[r for r in getattr(engine, attribute) if r['canonical_id'] in origins]``, same rows in the same order."""
    rows = getattr(engine, attribute)
    if not rows:
        return []
    index = _row_index(engine, attribute, _origin)
    return [rows[i] for i in sorted(i for o in set(origins) for i in index.get(o, ()))]


def matching_rows(engine, attribute, mapping):
    """``[r for r in getattr(engine, attribute) if AccountingBasis.matches(r, mapping)]``,
    computed once per row list and mapping content.

    Engines only ever assign these lists (never modify them in place), and shallow
    copies that replace one (e.g. a document-scoped engine) get a new list: the cache is
    keyed by the list's identity, holding a reference so the identity cannot be reused,
    and by the mapping's content, since mappings are rebuilt on every call. Both branches
    of ``matches`` require the row's statement and account code, so only rows indexed under
    the mapping's (statement, code) pairs are tested, in their original order.
    """
    rows = getattr(engine, attribute)
    cache = engine.__dict__.setdefault('_basis_matching_rows', {})
    key = (attribute, id(rows), _matches_key(mapping))
    hit = cache.get(key)
    if hit is None or hit[0] is not rows:
        members = mapping.get('semantic_members')
        statements = mapping.get('statements')
        if rows and (members is not None or isinstance(statements, (list, tuple, set, frozenset))):
            pairs = ({(m.get('statement'), m.get('code')) for m in members} if members is not None
                     else {(s, mapping.get('code')) for s in statements})
            index = _row_index(engine, attribute, _statement_code)
            candidates = [rows[i] for i in sorted(i for p in pairs for i in index.get(p, ()))]
        else:
            candidates = rows
        hit = cache[key] = (rows, [r for r in candidates if AccountingBasis.matches(r, mapping)])
    return hit[1]


class AccountingBasis:
    def __init__(self, rows, mapping, tolerance, precision_evidence=None, cutoff=None, comparison_allowance=None, statement_order=False,
                 rows_normalized=False, deterministic=False, evidence_scope='accumulated'):
        # Callers select the historical rows; cutoff governs documentary
        # precision here, as in the existing public contract.
        # statement_order (as-restated variant): documents are ordered by the
        # statement they belong to, then by filing, as in the value selector.
        # rows_normalized: the rows are a subset of normalize_dimension_rows output
        # (KnowledgeQuarters.history). Normalizing again yields rows of identical
        # content (a subset's scale groups are never more mixed, and converted rows
        # are recomputed from unchanged fields), and no row is modified here, so it
        # is skipped instead of being repeated for every flow variable.
        # deterministic (v12, policy key deterministic_basis): overlapping periods are compared in sorted order, one
        # comparison per unordered pair of origin sets, and precision bounds read origins in sorted order, so the lineage
        # no longer depends on PYTHONHASHSEED. evidence_scope (v12, policy key basis_evidence_scope = 'consulted'): each
        # check embeds only the comparisons it consulted and those about its documents, instead of the list accumulated by
        # every check of the variable (about half of the lineage bytes). Both default to the earlier behaviour.
        if evidence_scope not in ('accumulated', 'consulted'):
            raise ValueError('Unsupported basis evidence scope: ' + str(evidence_scope))
        self.deterministic = deterministic
        self.evidence_scope = evidence_scope
        self._comparison_items = []
        self._consulted = None
        if not rows_normalized:
            rows = normalize_dimension_rows(rows)
        self.tolerance = tolerance
        self.precision_evidence = precision_evidence or {}
        self.cutoff = cutoff
        self.comparison_allowance = comparison_allowance or {}
        self.precision_comparisons = []
        self.precision_cache = {}
        self.rows = {}
        self.profiles = defaultdict(dict)
        self.rank = {}
        self.dimensions = {}
        self.profile_dimensions = defaultdict(dict)
        for row in rows:
            if not self.matches(row, mapping) or row.get('analytic_value') is None:
                continue
            if row.get('quality_status') != 'available' or not row.get('start_date'):
                continue
            self.rows[row['canonical_id']] = row
            statement_key=row['statement_type']
            if mapping.get('method_invariant'):  # v13 method_invariant_cash_flow_totals: DFC_MI and DFC_MD totals share one dimension
                from marketdata.analytics.knowledge_quarters import cash_flow_family
                statement_key=cash_flow_family(row['statement_type'],row['account_code'])
            dimension=(row['company_id'],row['consolidated'],statement_key,row['currency'],
                comparison_scale(row),(normalized_label(row['account_name'], mapping['description_normalization']) if enabled(mapping) else row['account_name']) if mapping.get('require_same_description') else None,
                row.get('equity_column') or '')
            self.dimensions[row['canonical_id']]=dimension
            doc = row['document_key']
            self.rank[doc] = ((row['reference_date'], row['filing_date'], row['filing_version']) if statement_order
                              else (row['filing_date'], row['reference_date'], row['filing_version']))
            key = (row['start_date'], row['end_date'])
            self.profile_dimensions[doc].setdefault(key,set()).add(dimension)
            value = row['analytic_value']
            old = self.profiles[doc].get(key)
            if old and old[0] != value:
                self.profiles[doc][key] = (None, old[1] | {row['canonical_id']})
            else:
                self.profiles[doc][key] = (value, (old[1] if old else set()) | {row['canonical_id']})
        # Use the same bounded corroboration contract as the reported-value
        # selector. A rounded annex alternative must not destroy a valid
        # structured profile; real source conflicts remain profile=None.
        from marketdata.analytics.precision import select_structured_corroborated_by_annex
        self.reported_candidate_reconciliations=[]
        groups=defaultdict(list)
        for r in self.rows.values():groups[(r['document_key'],r['start_date'],r['end_date'])].append(r)
        for (doc,start,end), group in groups.items():
            if self.profiles[doc][(start,end)][0] is not None:continue
            chosen, proof=select_structured_corroborated_by_annex(group,self.precision_evidence,self.cutoff)
            if chosen:
                self.profiles[doc][(start,end)]=(chosen[0]['analytic_value'],{r['canonical_id'] for r in chosen})
                self.reported_candidate_reconciliations.append({'document':doc,'period':[start,end],**proof})
        # Only explicitly reported overlaps establish document bridges. Derived
        # alternatives must not certify their own compatibility circularly.
        self.revisions = []
        by_period = defaultdict(list)
        for doc, profile in self.profiles.items():
            for period, (value, origins) in profile.items():
                if value is not None:
                    by_period[period].append((doc, value, origins))
        for period, entries in by_period.items():
            ordered = sorted(entries, key=lambda x: self.rank[x[0]])
            for old, new in zip(ordered, ordered[1:]):
                if abs(old[1] - new[1]) > self.comparison_tolerance(old[1:], new[1:]):
                    self.revisions.append(dict(period=list(period), old_document=old[0], new_document=new[0],
                        old_value=str(old[1]), new_value=str(new[1]), evidence=sorted(old[2] | new[2])))

    def comparison_tolerance(self, a, b):
        """Use documented precision or the explicit, versioned research allowance."""
        if abs(a[0]-b[0]) <= self.tolerance:
            # Exact/already-accepted matches do not use an allowance. Recording
            # every identical overlap in every dependent result multiplies the
            # lineage without documenting any additional acceptance decision.
            return self.tolerance
        if not self.cutoff or not (self.precision_evidence or self.comparison_allowance):
            return self.tolerance
        key = (frozenset(a[1]), frozenset(b[1]))
        if self.deterministic:
            key = frozenset(key)  # the same pair compared in either direction is one comparison
        if self._consulted is not None:
            self._consulted.add(key)
        if key in self.precision_cache:
            return self.precision_cache[key]
        from marketdata.analytics.precision import configured_comparison_bound
        from types import SimpleNamespace
        cells = [SimpleNamespace(value=v, origins=ids) for v, ids in (a, b)]
        bound, reason, sources = configured_comparison_bound(cells, self.precision_evidence, self.cutoff, self.rows, self.comparison_allowance,
                                                             ordered=self.deterministic)
        if bound is None or bound <= self.tolerance:
            self.precision_cache[key] = self.tolerance
            return self.tolerance
        entry = {'origins': sorted(a[1] | b[1]),
            'difference': str(a[0]-b[0]), 'tolerance': str(bound),
            'reason': reason, 'sources': sources, 'accepted': abs(a[0]-b[0]) <= bound}
        self.precision_comparisons.append(entry)
        self._comparison_items.append((key, entry))
        self.precision_cache[key] = bound
        return bound

    @staticmethod
    def matches(row, mapping):
        members = mapping.get('semantic_members')
        if members is not None:
            return any(m['company_id'] in ('*', row['company_id']) and m['consolidated'] == row['consolidated']
                and m['statement'] == row['statement_type'] and m['code'] == row['account_code']
                and label_matches(row['account_name'],[m['description']],mapping) and m['start'] <= row['end_date'] <= m['end']
                and m['status'] == 'validated' and m.get('source') and m.get('justification') for m in members)
        scope = False if row.get('scope_operand_equivalence') else row['consolidated']  # v12 operand scope: published individual line
        return row['statement_type'] in mapping['statements'] and row['account_code'] == mapping['code'] and label_matches(row['account_name'],scope_account_names(mapping,scope),mapping)

    def check(self, origins):
        if self.evidence_scope == 'accumulated':
            return self._check(origins)
        self._consulted = set()
        try:
            reasons, evidence = self._check(origins)
        finally:
            consulted, self._consulted = self._consulted, None
        docs = set(evidence.get('documents', [])) | set(evidence.get('bridge_documents', [])) | set(evidence.get('unconnected_documents', []))
        about = lambda entry: {self.rows[o]['document_key'] for o in entry['origins'] if o in self.rows} & docs
        return reasons, {**evidence, 'basis_evidence_scope': 'consulted_comparisons_and_check_documents',
                         'precision_comparisons': [entry for key, entry in self._comparison_items if key in consulted or about(entry)],
                         'reported_candidate_reconciliations': [r for r in self.reported_candidate_reconciliations if r['document'] in docs]}

    def _check(self, origins):
        used = [self.rows[o] for o in origins if o in self.rows]
        docs = sorted({r['document_key'] for r in used})
        evidence = dict(documents=docs, scope='known_structured_periods_only', revisions=[],
                        precision_comparisons=self.precision_comparisons,
                        reported_candidate_reconciliations=self.reported_candidate_reconciliations)
        missing = sorted(set(origins) - self.rows.keys())
        if missing or not used:
            return {'accounting_basis_context_insufficient'}, evidence | {
                'status': 'missing_usable_origins', 'compatibility': 'insufficient_context',
                'missing_origins': missing, 'required_context': 'usable exact-period source rows at the knowledge cutoff'}
        if len({self.dimensions[r['canonical_id']] for r in used})>1:
            return {'incompatible_comparative_accounting_basis'}, evidence | {'status':'incompatible_dimensions','compatibility':'incompatible'}
        if len(docs) < 2:
            return set(), evidence | {'status': 'single_document', 'compatibility': 'proven_by_implemented_controls'}
        first = min(r['start_date'] for r in used)
        last = max(r['end_date'] for r in used)
        lower_rank = min(self.rank[d] for d in docs)
        upper_rank = max(self.rank[d] for d in docs)
        revisions = [r for r in self.revisions if r['period'][0][:4] <= last[:4] and int(r['period'][1][:4]) >= int(first[:4])-1
            and lower_rank <= self.rank[r['new_document']] <= upper_rank]
        evidence['revisions'] = revisions
        # Compare whole overlapping profiles, not one conveniently equal value.
        def relation(a, b):
            pa, pb = self.profiles[a], self.profiles[b]
            shared = pa.keys() & pb.keys()
            if not shared:
                return 'unknown'
            if self.deterministic:
                shared = sorted(shared)  # any() stops at the first conflict: the comparisons made must not follow the hash order
            if any(self.profile_dimensions[a][k]!=self.profile_dimensions[b][k] or len(self.profile_dimensions[a][k])!=1 for k in shared):
                return 'conflict'
            if any(pa[k][0] is None or pb[k][0] is None or abs(pa[k][0]-pb[k][0]) > self.comparison_tolerance(pa[k], pb[k]) for k in shared):
                return 'conflict'
            return 'bridge'
        if any(relation(a,b) == 'conflict' for a,b in combinations(docs,2)):
            return {'incompatible_comparative_accounting_basis'}, evidence | {'status': 'conflicting_overlapping_periods', 'compatibility': 'incompatible'}
        # Bridge nodes must not contradict ANY selected document. They can
        # establish compatibility, but their values never replace selected rows.
        allowed = [d for d in self.profiles if self.rank[d] <= upper_rank and all(relation(d,s) != 'conflict' for s in docs)]
        graph = defaultdict(set)
        for a,b in combinations(allowed,2):
            if relation(a,b) == 'bridge':graph[a].add(b);graph[b].add(a)
        reached = {docs[0]};pending = [docs[0]]
        while pending:
            for other in graph[pending.pop()] - reached:reached.add(other);pending.append(other)
        if not set(docs).issubset(reached):
            reason = 'accounting_basis_unproven_after_restatement' if revisions else 'accounting_basis_context_insufficient'
            return {reason}, evidence | {'status': 'restatement_without_period_bridge' if revisions else 'missing_exact_period_bridge',
                'compatibility': 'insufficient_context', 'unconnected_documents': sorted(set(docs)-reached),
                'required_context': 'matching reported exact-period overlaps, same analytical concept, without conflicting overlaps; known at cutoff'}
        return set(), evidence | {'status': 'reconciled_period_bridges', 'compatibility': 'proven_by_implemented_controls', 'bridge_documents': sorted(reached)}
