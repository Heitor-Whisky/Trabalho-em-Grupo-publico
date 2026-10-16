"""Bounded external documentary findings; never a company-wide waiver.

The catalog is curated, not inferred. Exact source rows, operation and observation
are pinned. Evidence availability and retrospective review date are separate.
"""
from datetime import date
from decimal import Decimal
import hashlib
import json
from pathlib import Path

FIELDS = ('canonical_id', 'document_key', 'filing_version', 'filing_date',
          'start_date', 'end_date', 'statement_type', 'account_code', 'account_name',
          'consolidated', 'currency', 'analytical_scale', 'value')
CONCLUSIONS = {'supported', 'incompatible', 'inconclusive'}
SOFT_REASONS = {'accounting_basis_context_insufficient', 'accounting_basis_unproven_after_restatement'}


def source_identity(row):
    return {k: (str(row['analytic_value']) if k == 'value' else
                row.get('analytical_scale') or row['scale'] if k == 'analytical_scale' else row[k])
            for k in FIELDS}


def equivalent(a, b):
    return all((Decimal(str(a[k])) == Decimal(str(b[k])) if k == 'value' else a[k] == b[k]) for k in FIELDS)


class DocumentaryEvidence:
    def __init__(self, catalog):
        if catalog.get('schema_version') != 1 or not catalog.get('version'):
            raise ValueError('Evidência documental: schema_version=1 e version são obrigatórios')
        self.catalog = catalog
        self.digest = hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest()
        seen = set()
        for item in catalog.get('findings', []):
            required = ('id', 'company_id', 'concept', 'conclusion', 'operation', 'observation_document',
                        'period_start', 'period_end', 'available_date', 'reviewed_at', 'nature',
                        'rationale', 'limits', 'sources', 'operands', 'conflicts')
            if any(k not in item for k in required) or any(not item[k] for k in required if k != 'conflicts'):
                raise ValueError('Evidência documental incompleta: campos de escopo, fontes e conclusão obrigatórios')
            if item['id'] in seen or item['conclusion'] not in CONCLUSIONS:
                raise ValueError('ID duplicado ou conclusão documental inválida')
            seen.add(item['id'])
            for k in ('company_id', 'concept', 'operation', 'observation_document'):
                if '*' in item[k]: raise ValueError('Aprovação documental não admite curingas')
            for k in ('period_start', 'period_end', 'available_date', 'reviewed_at'):
                date.fromisoformat(item[k])
            if item['period_start'] > item['period_end'] or item['available_date'] > item['reviewed_at']:
                raise ValueError('Datas documentais inconsistentes')
            for source in item['sources']:
                if any(not source.get(k) for k in ('uri', 'locator', 'available_date', 'availability_basis')):
                    raise ValueError('Fonte exige localização e evidência da data de disponibilidade')
                date.fromisoformat(source['available_date'])
                if source['available_date'] > item['available_date']:
                    raise ValueError('Disponibilidade da conclusão antecede a fonte')
            for operand in item['operands']:
                if any(k not in operand for k in FIELDS): raise ValueError('Operando documental incompleto')
                if not Decimal(operand['value']).is_finite(): raise ValueError('Valor documental não finito')
                if operand['filing_date'] > item['available_date']:
                    raise ValueError('Disponibilidade da conclusão antecede o documento')
            if len({x['canonical_id'] for x in item['operands']}) != len(item['operands']):
                raise ValueError('Operandos documentais duplicados')
            for reconciliation in item.get('reconciled_revisions', []):
                if not reconciliation.get('rationale') or not reconciliation.get('source_indices'):
                    raise ValueError('Reapresentação exige justificativa e fontes específicas')
                revision = reconciliation.get('revision', {})
                if any(k not in revision for k in ('period', 'old_document', 'new_document', 'old_value', 'new_value', 'evidence')):
                    raise ValueError('Reconciliação exige identificação exata da revisão')
                if any(not isinstance(i, int) or i < 0 or i >= len(item['sources']) for i in reconciliation['source_indices']):
                    raise ValueError('Fonte da reconciliação inexistente')

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text(encoding='utf8')))

    def check(self, mapping, cells, result, engine, reasons, structured):
        concept = mapping.get('concept') or mapping['variable']
        origins = set().union(*(c.origins for c in cells))
        from marketdata.analytics.accounting_basis import rows_with_origins
        actual_rows = rows_with_origins(engine, 'history', origins)
        actual = {r['canonical_id']: source_identity(r) for r in actual_rows}
        # No aliasing of absent, restricted, or differently valued source rows.
        matches, ignored = [], []
        for item in self.catalog.get('findings', []):
            if item['company_id'] != engine.observation['company_id'] or item['concept'] != concept:
                continue
            why = None
            if item['operation'] != result.formula or item['observation_document'] != engine.observation['document_key']:
                why = 'operation_or_observation_out_of_scope'
            elif not engine.cutoff:
                why = 'observation_availability_unknown'
            elif item['available_date'] > engine.cutoff:
                why = 'evidence_not_available_at_cutoff'
            elif (item['period_start'], item['period_end']) != (result.calculation.get('window_start'), result.calculation.get('window_end')):
                why = 'window_out_of_scope'
            elif set(actual) != {o['canonical_id'] for o in item['operands']} or len(actual) != len(origins):
                why = 'source_rows_out_of_scope'
            elif any(not equivalent(o, actual[o['canonical_id']]) for o in item['operands']):
                why = 'document_version_dimensions_or_value_changed'
            if why: ignored.append({'id': item['id'], 'reason': why})
            else: matches.append(item)
        audit = {'catalog_version': self.catalog['version'], 'catalog_sha256': self.digest,
                 'matches': matches, 'ignored': ignored, 'structured_result': structured}
        if not matches: return reasons, structured | {'external_documentary_evidence': audit}
        conclusions = {m['conclusion'] for m in matches}
        if 'incompatible' in conclusions or any(m['conflicts'] for m in matches):
            reason = 'conflicting_external_documentary_evidence' if 'supported' in conclusions else 'external_documentary_incompatibility'
            return reasons | {reason}, structured | {'external_documentary_evidence': audit, 'compatibility': 'incompatible'}
        if 'inconclusive' in conclusions:
            # An unresolved competing review never acts as approval.
            return reasons, structured | {'external_documentary_evidence': audit}
        if (structured.get('compatibility') == 'incompatible' or reasons - SOFT_REASONS
                or any(c.value is None or c.reasons for c in cells)
                or any(r['quality_status'] != 'available' for r in actual_rows)
                or any(not any(r['revision'] == revision for m in matches for r in m.get('reconciled_revisions', []))
                       for revision in structured.get('revisions', []))):
            audit['approval_not_applied'] = 'known_conflict_or_restricted_component'
            return reasons, structured | {'external_documentary_evidence': audit}
        return set(), structured | {'status': 'externally_supported_exact_scope',
                    'compatibility': 'supported_by_documentary_review', 'external_documentary_evidence': audit}
