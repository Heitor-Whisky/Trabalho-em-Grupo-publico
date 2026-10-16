"""Explicit scope inheritance from the known document inventory, not account gaps."""
import hashlib
import json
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
        regimes = {d['document_key']: [s for s in d['regimes'] if s is not True] if d['document_key'] in documented else d['regimes']
                   for d in known if d.get('regimes')}
        if not known or any(not d.get('regimes') or any(type(s) is not bool for s in d['regimes']) for d in known):
            resolution['reason'] = 'scope_inventory_unavailable'
        elif any(True in regimes[d['document_key']] for d in known):
            resolution['reason'] = 'consolidated_present_at_period'
        else:
            selected = next((d for d in known if d['document_key'] == observation.get('document_key')), None)
            if not selected or False not in selected['regimes']:
                resolution['reason'] = 'selected_document_individual_not_available'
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
