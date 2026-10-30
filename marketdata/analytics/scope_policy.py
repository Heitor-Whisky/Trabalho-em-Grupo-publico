"""Explicit scope inheritance from the known document inventory, not account gaps."""
import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path


def _iso_date(value):
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


class ScopePolicy:
    MODES = {'consolidated_only', 'individual_if_no_consolidated_at_period'}

    def __init__(self, settings=None):
        self.settings = settings or {'schema_version': 1, 'version': 'scope-default-v1', 'mode': 'consolidated_only'}
        if (self.settings.get('schema_version') != 1 or not self.settings.get('version')
                or self.settings.get('mode') not in self.MODES):
            raise ValueError('Invalid scope policy: schema_version=1, version and explicit mode required')
        # Documents whose consolidated statements exist only as zero-filled templates, with the absence of
        # subsidiaries documented in the filing itself; each counts as without consolidated from its
        # evidence_available_date on (reviewed list; individual equivalent to consolidated in the windows used).
        absence = self.settings.get('documented_consolidated_absence', [])
        if (not isinstance(absence, list) or any(not isinstance(a, dict) or not a.get('document_key')
                or not _iso_date(a.get('evidence_available_date')) for a in absence)
                or len({a['document_key'] for a in absence}) != len(absence)):
            raise ValueError('documented_consolidated_absence: unique document_key and evidence_available_date (YYYY-MM-DD) required')
        self.documented_absence = {a['document_key']: a['evidence_available_date'] for a in absence}
        # v12 (researcher decision, 2026-10-17): documents whose consolidated statements are real but immaterially different
        # from the individual ones, inside a series published only as individual; the observation reads the individual for
        # series consistency, from evidence_available_date on, labeled individual_equivalent_for_series_consistency.
        consistency = self.settings.get('individual_for_series_consistency', [])
        if (not isinstance(consistency, list) or any(not isinstance(a, dict) or not a.get('document_key') or not a.get('basis')
                or not _iso_date(a.get('evidence_available_date')) for a in consistency)
                or len({a['document_key'] for a in consistency}) != len(consistency)
                or {a['document_key'] for a in consistency} & set(self.documented_absence)):
            raise ValueError('individual_for_series_consistency: unique document_key (not also a documented absence), basis and evidence_available_date required')
        self.series_consistency = {a['document_key']: a['evidence_available_date'] for a in consistency}
        # v12 (operand level, revision v11 theme E06): documents whose consolidated comparative windows are zero-filled
        # templates, with the individual of the same document documented as equivalent (no subsidiaries in that window).
        # In the listed windows only, a consolidated observation reads the individual rows of the same document in place
        # of the restricted consolidated ones, labeled scope_operand_individual_equivalent. Absent key: nothing changes.
        operands = self.settings.get('operand_level_individual_equivalent', [])
        def window_ok(w):
            return (isinstance(w, dict) and _iso_date(w.get('end_date')) and (w.get('start_date') is None or _iso_date(w['start_date']))
                    and isinstance(w.get('exercise_order'), str) and isinstance(w.get('statements'), str)
                    and all(part.split(':')[0] for part in w['statements'].split(',')))
        if (not isinstance(operands, list) or any(not isinstance(o, dict) or not o.get('document_key') or not o.get('company_id')
                or not _iso_date(o.get('evidence_available_date')) or o.get('equivalence') != 'equivalente'
                or not isinstance(o.get('restricted_windows'), list) or not o['restricted_windows']
                or not all(window_ok(w) for w in o['restricted_windows']) for o in operands)
                or len({o['document_key'] for o in operands}) != len(operands)):
            raise ValueError('operand_level_individual_equivalent: unique document_key, company_id, evidence_available_date, '
                             "equivalence 'equivalente' and restricted_windows (exercise_order, start_date, end_date, statements) required")
        self.operand_equivalents = {o['document_key']: {**o, 'windows': [
            {**w, 'statement_types': frozenset(part.split(':')[0] for part in w['statements'].split(','))} for w in o['restricted_windows']]}
            for o in operands}
        self.digest = hashlib.sha256(json.dumps(self.settings, sort_keys=True).encode()).hexdigest()

    @classmethod
    def load(cls, source=None):
        return cls(json.loads(Path(source).read_text('utf8')) if source else None)

    def resolve(self, documents, observation, requested=True):
        cutoff = observation.get('filing_date')
        known = sorted([d for d in documents if d.get('company_id') == observation.get('company_id')
                 and d.get('reference_date') == observation.get('reference_date')
                 and d.get('filing_date') and cutoff and d['filing_date'] <= cutoff],key=lambda d:d['document_key'])
        resolution = {'policy_version': self.settings['version'], 'policy_sha256': self.digest,
            'mode': self.settings['mode'], 'company_id': observation.get('company_id'),
            'reference_date': observation.get('reference_date'), 'cutoff': cutoff,
            'requested_consolidated': requested, 'effective_consolidated': requested,
            'inherited': False, 'inventory_scope': 'known_local_CVM_document_metadata_for_exact_reference_date',
            'documents_consulted': [d['document_key'] for d in known],
            'not_performed': ['proof_of_absence_of_subsidiaries', 'exhaustive_official_filing_completeness_review']}
        if requested is not True or self.settings['mode'] == 'consolidated_only':
            resolution['reason'] = 'explicit_scope_preserved'
            return resolution
        # A missing mapped account is never evidence of missing consolidated filings.
        # Unknown inventory is not an empty, successfully checked inventory.
        documented = sorted(d['document_key'] for d in known if d['document_key'] in self.documented_absence
                            and self.documented_absence[d['document_key']] <= cutoff)
        consistent = sorted(d['document_key'] for d in known if d['document_key'] in self.series_consistency
                            and self.series_consistency[d['document_key']] <= cutoff)
        regimes = {d['document_key']: [s for s in d['regimes'] if s is not True] if d['document_key'] in documented + consistent else d['regimes']
                   for d in known if d.get('regimes')}
        if not known or any(not d.get('regimes') or any(type(s) is not bool for s in d['regimes']) for d in known):
            resolution['reason'] = 'scope_inventory_unavailable'
        elif any(True in regimes[d['document_key']] for d in known):
            resolution['reason'] = 'consolidated_present_at_period'
        else:
            selected = next((d for d in known if d['document_key'] == observation.get('document_key')), None)
            if not selected or False not in selected['regimes']:
                resolution['reason'] = 'selected_document_individual_not_available'
            elif consistent:
                resolution.update(effective_consolidated=False, inherited=True,
                    reason='individual_for_series_consistency_immaterial_consolidated_difference',
                    hypothesis='individual_equivalent_for_series_consistency',
                    individual_for_series_consistency={k: self.series_consistency[k] for k in consistent},
                    **({'documented_consolidated_absence': {k: self.documented_absence[k] for k in documented}} if documented else {}))
            elif documented:
                resolution.update(effective_consolidated=False, inherited=True,
                    reason='documented_consolidated_absence_individual_inherited',
                    hypothesis='documented_absence_of_subsidiaries_individual_equivalent',
                    documented_consolidated_absence={k: self.documented_absence[k] for k in documented})
            else:
                resolution.update(effective_consolidated=False, inherited=True,
                    reason='no_consolidated_in_known_inventory_individual_inherited',
                    hypothesis='absence_of_consolidated_assumed_absence_of_subsidiaries')
        return resolution


    def substitute_operands(self, rows, cutoff):
        """Rows of a consolidated observation with the listed windows read from the individual of the same document.

        Per (document, window) known at the cutoff: the consolidated rows are dropped and each individual row gets a
        consolidated copy (same canonical_id, so lineage and precision evidence point to the published individual row)
        carrying ``scope_operand_equivalence``. A window whose consolidated rows hold an available non-zero value, or that
        has no individual row, is left untouched and logged as refused. Original individual rows are kept.
        """
        known = {k: e for k, e in self.operand_equivalents.items() if cutoff and e['evidence_available_date'] <= cutoff}
        if not known:
            return rows, []
        def window(r):
            entry = known.get(r.get('document_key'))
            if entry is None or type(r.get('consolidated')) is not bool:
                return None
            for i, w in enumerate(entry['windows']):
                if (r.get('end_date') == w['end_date'] and r.get('start_date') == w['start_date']
                        and r.get('statement_type') in w['statement_types'] and r.get('exercise_order') == w['exercise_order']):
                    return i
            return None
        groups = defaultdict(lambda: {True: [], False: []})
        located = []
        for r in rows:
            i = window(r)
            located.append(i)
            if i is not None:
                groups[(r['document_key'], i)][r['consolidated']].append(r)
        accepted, log = {}, []
        for (key, i), part in sorted(groups.items()):
            entry = known[key]
            w = {k: entry['windows'][i][k] for k in ('exercise_order', 'start_date', 'end_date', 'statements')}
            live = sorted(r['canonical_id'] for r in part[True] if r.get('quality_status') == 'available'
                          and r.get('analytic_value') is not None and r['analytic_value'] != 0)
            if live or not part[False]:
                log.append({'document_key': key, 'window': w, 'status': 'refused',
                            'reason': 'consolidated_window_has_available_nonzero_value' if live else 'individual_window_absent',
                            **({'consolidated_origins': live} if live else {})})
                continue
            accepted[(key, i)] = {'hypothesis': 'scope_operand_individual_equivalent', 'policy_version': self.settings['version'],
                'policy_sha256': self.digest, 'document_key': key, 'window': w, 'source_consolidated': False,
                'evidence_available_date': entry['evidence_available_date'], 'basis': entry.get('basis'),
                'comparability_alert': entry.get('comparability_alert'),
                'source_url': (entry.get('evidence') or {}).get('source_url'), 'source_sha256': (entry.get('evidence') or {}).get('source_sha256'),
                'not_performed': ['consolidated_statement_for_the_window', 'independent_proof_of_absence_of_subsidiaries_beyond_the_listed_evidence']}
            log.append({'document_key': key, 'window': w, 'status': 'substituted',
                        'replaced_consolidated': len(part[True]), 'individual_rows': len(part[False])})
        if not accepted:
            return rows, log
        output = []
        for r, i in zip(rows, located):
            evidence = accepted.get((r.get('document_key'), i)) if i is not None else None
            if evidence is None:
                output.append(r)
            elif r['consolidated'] is False:
                output.append(r)
                output.append({**r, 'consolidated': True, 'scope_operand_equivalence': evidence})
        return output, log

    def later_version_alerts(self, documents, observations):
        """Equivalence entries that the pinned document never reads (D12): the entry's document is of a version later than the one the
        observation of its period fixes, so ``substitute_operands`` finds no such rows in the observation. ``documents``: the inventory;
        ``observations``: what the research service selects from it. An alert only: no value depends on this."""
        known = {d['document_key']: d for d in documents}
        pinned = {(o['company_id'], o['reference_date']): o for o in observations}
        rank = lambda d: (d.get('filing_date') or '', d.get('filing_version') or 0)
        alerts = []
        for key, entry in sorted(self.operand_equivalents.items()):
            document = known.get(key)
            observation = pinned.get((entry['company_id'], document['reference_date'])) if document else None
            if observation and observation['document_key'] != key and rank(document) > rank(observation):
                alerts.append({'status': 'operand_equivalent_on_later_version', 'document_key': key, 'observation_document': observation['document_key'],
                               'entry_filing_version': document.get('filing_version'), 'observation_filing_version': observation.get('filing_version')})
        return alerts


def scope_result_metadata(engine):
    resolution = getattr(engine, 'scope_resolution', None)
    if resolution is None:
        return {}
    return {'scope_policy_version': resolution['policy_version'], 'scope_policy_sha256': resolution['policy_sha256'],
        'requested_consolidated': resolution['requested_consolidated'],
        'source_consolidated': resolution['effective_consolidated'], 'scope_inherited': resolution['inherited'],
        'scope_reason': resolution['reason'], 'scope_resolution_json': json.dumps(resolution, sort_keys=True)}


def select_reported_scope(frame, policy, inventory=None, cutoff=None):
    """Select complete document scopes before filtering requested statements.

    Inventory must include every parsed statement, including unrequested ones.
    Individual rows remain individual and are never relabelled consolidated.
    """
    from types import SimpleNamespace
    import polars as pl
    fields = ['company_id','reference_date','document_type' if 'document_type' in frame.columns else 'period_type','filing_version','document_id']
    def keyed(data):
        return data.with_columns(pl.concat_str([pl.col(c).cast(pl.String).fill_null('') for c in fields],separator='|').alias('_scope_document'))
    original=keyed(frame);complete=keyed(inventory if inventory is not None else frame)
    docs=complete.group_by(fields+['_scope_document','filing_date']).agg(pl.col('consolidated').unique().alias('regimes')).to_dicts()
    for d in docs:d['document_key']=d.pop('_scope_document')
    by_company={}
    for d in docs:by_company.setdefault(d['company_id'],[]).append(d)
    output=[]
    for row in original.select(fields+['_scope_document','filing_date']).unique().to_dicts():
        key=row.pop('_scope_document');obs={**row,'document_key':key}
        if cutoff:obs['filing_date']=cutoff
        resolution=policy.resolve(by_company.get(row['company_id'],[]),obs,True)
        output.append({'_scope_document':key,**scope_result_metadata(SimpleNamespace(scope_resolution=resolution))})
    diagnostic=pl.DataFrame(output,infer_schema_length=None).sort('_scope_document')
    selected=original.join(diagnostic,on='_scope_document',validate='m:1',maintain_order='left').filter(pl.col('consolidated')==pl.col('source_consolidated')).drop('_scope_document')
    return selected,diagnostic.rename({'_scope_document':'scope_document_key'})
