"""Exact-period externally reported measures. Never coalesce into calculated ones."""
from datetime import date, timedelta
from decimal import Decimal
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from marketdata.analytics.knowledge_quarters import Cell, quarter_end, quarter_start


# Proof that a disclosed value follows the CVM definition (FORMATO_COLETA of the 6a calibration): the company declares the norm,
# the printed reconciliation closes on its four lines, or the label is only "EBITDA". Optional field 'proof' of a record.
PROOFS = ('declarado', 'conciliacao', 'rotulo_sem_qualificador')


class DisclosedValues:
    def __init__(self, catalog=None):
        self.catalog = catalog or {'schema_version': 1, 'version': 'empty', 'records': []}
        c = self.catalog
        if c.get('schema_version') != 1 or not c.get('version'):
            raise ValueError('Disclosed values require schema_version=1 and version')
        seen = set()
        self.source_paths = []
        for r in c['records']:
            fields = ['id','company_id','document_key','filing_version','filing_date','period_start','period_end',
                      'measure','definition','consolidated','currency','scale','value_original','factor_to_brl',
                      'available_date','reviewed_at','status','source','limitations']
            if any(k not in r for k in fields) or r['id'] in seen:
                raise ValueError('Incomplete or duplicate disclosed value identifier')
            seen.add(r['id'])
            if not r['measure'].endswith('_disclosed'):
                raise ValueError('External measure must be explicitly named *_disclosed')
            for k in ['period_start','period_end','filing_date','available_date','reviewed_at']:
                date.fromisoformat(r[k])
            if r['period_start'] > r['period_end'] or not r['filing_date'] <= r['available_date'] <= r['reviewed_at']:
                raise ValueError('Disclosed value availability/period invalid')
            if r['currency'] != 'BRL' or r['scale'] not in {'MIL','UNIDADE'}:
                raise ValueError('Unsupported currency/scale; no implicit currency conversion')
            if Decimal(str(r['factor_to_brl'])) != (1000 if r['scale']=='MIL' else 1):
                raise ValueError('Source scale and conversion factor disagree')
            if not Decimal(str(r['value_original'])).is_finite() or not isinstance(r['consolidated'],bool):
                raise ValueError('Disclosed value must be finite, with explicit regime')
            if r.get('proof') is not None and r['proof'] not in PROOFS:
                raise ValueError('Unknown disclosed value proof')
            if any(not r['source'].get(k) for k in ['uri','locator','local_file','sha256','availability_basis']):
                raise ValueError('Documentary source and locator required')
            p=Path(r['source']['local_file'])
            with p.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=r['source']['sha256']:
                    raise ValueError('Disclosed source hash mismatch')
            self.source_paths.append(p)
        # Identity of the catalog (audit of 08/12/2026, finding 8): what it says, not where its PDFs sit on this machine. The file is
        # proven by source.sha256 above; source.local_file stays out of the digest and of the lineage, so the same catalog in another folder
        # or on another computer gives the same digest and the same cells.
        self.digest=hashlib.sha256(json.dumps(_portable(c),sort_keys=True).encode()).hexdigest()

    @classmethod
    def load(cls,path):
        return cls(json.loads(Path(path).read_text(encoding='utf8'))) if path else cls()

    def for_observation(self,engine,existing):
        obs=engine.observation;end=obs['reference_date'];out={}
        for suffix,start in [('quarter',quarter_start(end)),('ttm',(date.fromisoformat(quarter_end(end,-4))+timedelta(days=1)).isoformat())]:
            for measure in sorted({r['measure'] for r in self.catalog['records']}):
                name=measure+'_'+suffix
                rows=[r for r in self.catalog['records'] if r['company_id']==obs['company_id']
                      and r['document_key']==obs['document_key'] and r['filing_version']==obs['filing_version']
                      and r['filing_date']==obs['filing_date'] and r['consolidated']==engine.consolidated
                      and r['period_start']==start and r['period_end']==end and r['measure']==measure
                      and engine.cutoff and r['available_date']<=engine.cutoff]
                if not rows:
                    continue
                # only where this catalog has a record to write: the last resort of the dictionary may have filled the same name from its own catalog
                if name in existing and existing[name].value is not None:
                    raise ValueError('External disclosure must not overwrite an existing analytical value')
                reasons=set()
                if any(r['status']!='validated' for r in rows):reasons.add('external_disclosure_not_validated')
                if any(start<b<=end for b in engine.breaks):reasons.add('external_accounting_break_crossed')
                value,rounding=_agreed_value(rows)  # the same tolerance as for_period (researcher, 08/12/2026)
                if value is None or len({r['definition'] for r in rows})!=1:reasons.add('conflicting_external_disclosures')
                out[name]=Cell(None if reasons else value,reasons,
                    {'disclosed:'+r['id'] for r in rows},formula='externally_disclosed_exact_period',
                    calculation={'method':'externally_disclosed_exact_period','catalog_version':self.catalog['version'],
                        'catalog_sha256':self.digest,'sources':[_portable_record(r) for r in rows],'document':obs['document_key'],
                        'period_start':start,'period_end':end,'no_roll_forward_or_mixed_definitions':True}|({'rounding_agreement':rounding} if rounding else {}))
        return out

    def for_period(self,company_id,consolidated,start,end,cutoff,breaks=(),measure='ebitda_disclosed',proofs=None,latest_only=False):
        """The value disclosed for exactly [start, end], known at cutoff, whatever document carried it (a release is not the
        observation's document). None when there is no record; otherwise a Cell that is empty, with the reasons, when the records
        are not validated, carry a proof outside ``proofs``, cross an accounting break or disagree.
        ``latest_only`` (the as-restated view; researcher, card of 13/12/2026, "O mais recente, se não for anterior"): only the records
        of the most recent available_date known at cutoff count, so a later release that restates the figure replaces the earlier one;
        the caller then checks the statements it reads against that date (older_than_statements)."""
        rows=[r for r in self.catalog['records'] if r['company_id']==company_id and r['consolidated']==consolidated
              and r['measure']==measure and r['period_start']==start and r['period_end']==end
              and cutoff and r['available_date']<=cutoff]
        if not rows:
            return None
        if latest_only:
            newest=max(r['available_date'] for r in rows)
            rows=[r for r in rows if r['available_date']==newest]
        reasons=set()
        if any(r['status']!='validated' for r in rows):reasons.add('external_disclosure_not_validated')
        if proofs is not None and any(r.get('proof') not in proofs for r in rows):reasons.add('external_disclosure_proof_not_accepted')
        if any(start<b<=end for b in breaks):reasons.add('external_accounting_break_crossed')
        value,rounding=_agreed_value(rows)
        if value is None or len({r['definition'] for r in rows})!=1:reasons.add('conflicting_external_disclosures')  # as for_observation
        return Cell(None if reasons else value,reasons,{'disclosed:'+r['id'] for r in rows},
            formula='externally_disclosed_exact_period',
            calculation={'method':'externally_disclosed_exact_period','catalog_version':self.catalog['version'],
                'catalog_sha256':self.digest,'sources':[_portable_record(r) for r in rows],'document':';'.join(sorted({r['document_key'] for r in rows})),
                'period_start':start,'period_end':end,'cutoff':cutoff,'available_date':max(r['available_date'] for r in rows)}
                |({'rounding_agreement':rounding} if rounding else {})|({'latest_only':True} if latest_only else {}))


RESTATED_OLDER_REASON='disclosed_EBITDA_older_than_statements_read_in_restated_view'
RESTATED_UNCHECKED_REASON='disclosed_EBITDA_statement_dates_unknown_in_restated_view'


def older_than_statements(disclosed,filed):
    """In the as-restated view (researcher, card of 13/12/2026, "O mais recente, se não for anterior"): the disclosed value is the most
    recent record known at the cutoff, unless the statements the cell reads were restated after it. ``filed``: (filing_date,
    filing_version) of the rows read (EBIT, D&A), or None for a row whose origin was not found. A row of a restatement (version above 1)
    filed after the record's available_date means the release and the statements may be on different bases: the disclosed cell becomes
    empty with RESTATED_OLDER_REASON. A first version filed after the release does not count (a release often precedes the DFP by days;
    independent review of PR 88, N1). A row read whose origin or date is not found makes the cell empty with RESTATED_UNCHECKED_REASON; a
    row without version counts as a restatement. With nothing read (no EBIT nor D&A with value) there is nothing to mix, and the record stands."""
    if disclosed is None or disclosed.value is None:
        return disclosed
    filed=list(filed)
    reason,extra=None,{}
    if any(x is None or not x[0] for x in filed):
        reason=RESTATED_UNCHECKED_REASON  # one row read without a date: the check cannot be done
    else:
        # a row without version counts as a restatement (the safe side)
        later=[str(f)[:10] for f,v in filed if (v is None or int(v)>1) and str(f)[:10]>disclosed.calculation['available_date'][:10]]
        if later:
            reason,extra=RESTATED_OLDER_REASON,{'restatement_filed_after_release':max(later)}
    if reason is None:
        return disclosed
    cell=deepcopy(disclosed)
    cell.value=None
    cell.reasons=set(cell.reasons)|{reason}
    cell.calculation=dict(cell.calculation,**extra)
    return cell


ROUNDING_TOLERANCE=Decimal('0.005')


def _portable_record(r):
    """A record without source.local_file, the path of the PDF on the machine that built the catalog."""
    return r|{'source':{k:v for k,v in r['source'].items() if k!='local_file'}} if isinstance(r.get('source'),dict) else r


def _portable(catalog):
    return catalog|{'records':[_portable_record(r) for r in catalog.get('records',[])]}


def _agreed_value(rows):
    """(value, record of the agreement) of the records of one period. Researcher, 08/12/2026 (card after the audit of the same day): two documents
    that print the same figure in different units differ by rounding, so values within ROUNDING_TOLERANCE (0.5%) of the largest count as the same
    and the one printed with the most significant digits is taken (ties: the largest absolute value, so the choice does not depend on the order).
    Beyond the tolerance the records conflict and the value is None."""
    values=sorted({Decimal(str(r['value_original']))*Decimal(str(r['factor_to_brl'])) for r in rows})
    if len(values)==1:return values[0],None
    largest=max(abs(v) for v in values)
    if values[-1]-values[0]>ROUNDING_TOLERANCE*largest:return None,None
    digits=lambda r:len(Decimal(str(r['value_original'])).normalize().as_tuple().digits)
    best=max(rows,key=lambda r:(digits(r),abs(Decimal(str(r['value_original']))*Decimal(str(r['factor_to_brl']))),r['id']))
    return Decimal(str(best['value_original']))*Decimal(str(best['factor_to_brl'])),{'tolerance_relative':str(ROUNDING_TOLERANCE),
        'values':[str(v) for v in values],'selected_record':best['id']}
