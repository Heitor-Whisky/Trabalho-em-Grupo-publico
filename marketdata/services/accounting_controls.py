"""Document-scoped checks and externally evidenced corrections over immutable rows.

No research formula or issuer exception belongs in this service. Every equation
uses explicit non-overlapping accounts; missing inputs never become zero.
"""
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import argparse, hashlib, json
import re
import unicodedata
import polars as pl
from marketdata.services.accounting_treatment import AccountingTreatment
from marketdata.utils.files import compute_file_sha256, atomic_write_bytes

GROUP = ['company_id','document_id','document_type','reference_date','filing_version',
         'consolidated','currency','scale','start_date','end_date','exercise_order']
SELECTORS = ['company_id','document_id','filing_version','statement_type','account_code',
             'consolidated','start_date','end_date','currency','scale','equity_column','exercise_order']
EQUATIONS = {
    'balance_assets_liabilities_equity': [('BPA','1',1),('BPP','2.01',-1),('BPP','2.02',-1),('BPP','2.03',-1)],
    'balance_totals': [('BPA','1',1),('BPP','2',-1)],
    'income_attribution': [('DRE','3.11',1),('DRE','3.11.01',-1),('DRE','3.11.02',-1)],
    'income_tax_discontinued': [('DRE','3.07',1),('DRE','3.08',1),('DRE','3.10',1),('DRE','3.11',-1)],
    'continuing_income': [('DRE','3.07',1),('DRE','3.08',1),('DRE','3.09',-1)],
    'total_income': [('DRE','3.09',1),('DRE','3.10',1),('DRE','3.11',-1)],
    'gross_profit': [('DRE','3.01',1),('DRE','3.02',1),('DRE','3.03',-1)],
}

# CVM uses some of the same codes for different statement templates. An
# industrial balance/income equation may only use its stated concepts, never
# arbitrary financial-template lines occupying the same numeric positions.
EQUATION_ACCOUNT_LABELS = {
    ('BPA','1'): {'Ativo Total', 'Ativo'},
    ('BPP','2'): {'Passivo Total'},
    ('BPP','2.01'): {'Passivo Circulante'},
    ('BPP','2.02'): {'Passivo Não Circulante'},
    ('BPP','2.03'): {'Patrimônio Líquido', 'Patrimônio Líquido Consolidado'},
    ('DRE','3.01'): {'Receita de Venda de Bens e/ou Serviços'},
    ('DRE','3.02'): {'Custo dos Bens e/ou Serviços Vendidos'},
    ('DRE','3.03'): {'Resultado Bruto'},
    ('DRE','3.07'): {'Resultado Antes dos Tributos sobre o Lucro'},
    ('DRE','3.08'): {'Imposto de Renda e Contribuição Social sobre o Lucro'},
    ('DRE','3.09'): {'Resultado Líquido das Operações Continuadas'},
    ('DRE','3.10'): {'Resultado Líquido de Operações Descontinuadas', 'Resultado Líquido das Operações Descontinuadas'},
    ('DRE','3.11'): {'Lucro/Prejuízo do Período', 'Lucro/Prejuízo Consolidado do Período',
                   'Lucro ou Prejuízo Líquido do Período', 'Lucro ou Prejuízo Líquido Consolidado do Período'},
    ('DRE','3.11.01'): {'Atribuído a Sócios da Empresa Controladora', 'Atribuído aos Sócios da Empresa Controladora'},
    ('DRE','3.11.02'): {'Atribuído a Sócios Não Controladores', 'Atribuído aos Sócios Não Controladores'},
    ('BPP','2.03.09'): {'Participação dos Acionistas Não Controladores'},
}
# v12 (policy key owners_total_without_nci): the same document's balance line proving the absence of non-controlling interests.
NCI_EQUITY = ('BPP', '2.03.09')
NCI_KEY = ['company_id', 'document_id', 'filing_version', 'consolidated', 'currency', 'end_date']
# v17 (D4, D11; policy key mechanical_zero_windows): rule ids of the mechanical zero-window rules. Keep the prefix apart from those of v16 and
# add it to prior_year_balance_zero_comparative_rules, or these rules switch the v14 individual-balance rule off for the balances they mark.
ZERO_WINDOW_RULE_PREFIX = 'MECHANICAL_ZERO_WINDOW_'
ZERO_WINDOW_STATEMENTS = frozenset({'DRE', 'DRA', 'DFC_MI', 'DFC_MD', 'DVA', 'BPA', 'BPP'})


def normalize_account_label(value):
    text = ''.join(ch for ch in unicodedata.normalize('NFKD', value or '') if not unicodedata.combining(ch))
    return re.sub(r'\s+', ' ', text.casefold()).strip()


def equation_account_is_applicable(row):
    """Positive recognition of the equation operand, not a company-wide layout flag."""
    labels = EQUATION_ACCOUNT_LABELS.get((row.get('statement_type'), row.get('account_code')), set())
    return normalize_account_label(row.get('account_name')) in {normalize_account_label(name) for name in labels}

def decimal(value):
    return None if value is None else Decimal(str(value))


def records_frame(rows):
    return pl.DataFrame(rows,infer_schema_length=None) if rows else pl.DataFrame({'status':pl.Series([],dtype=pl.String)})


def _per_share(code):
    return code == '3.99' or (code or '').startswith('3.99.')


def zero_consolidated_windows(rows, other_rows=(), ruled=()):
    """The windows of ``rows`` (of one document or more) whose consolidated block reads as zero while no consolidated figure exists.

    A block is one statement and one window (flows and balances, current and comparative columns) of one document. It is returned when all
    its consolidated amounts are zero, some individual amount of the same block is not, and no other document among ``rows`` and
    ``other_rows`` (rows of the company's other documents, whatever their period) has a non-zero consolidated amount in that statement and
    window. The per-share lines (3.99) stay out of both tests: they are not amounts of the block, and a non-zero one is what hid the
    Armac 1T21 DRE from the v16 scan. Another statement of the same document may be live (Rio Paranapanema, DFP 2023): that is reported in
    ``live_statements``, for the reviewer to tell a zero-filled template from a real extinction; nothing here decides that.
    ``rule_rows``: the rows a zero rule can match (raw value zero, available, not in ``ruled``, the canonical ids that already have a rule).
    """
    def amount(row):
        return decimal(row.get('analytic_value'))
    def monetary(row):
        return row.get('statement_type') in ZERO_WINDOW_STATEMENTS and not row.get('equity_column') and not _per_share(row.get('account_code'))
    rows = [r for r in rows if monetary(r) and type(r.get('consolidated')) is bool]
    blocks = defaultdict(lambda: {True: [], False: []})
    for r in rows:
        blocks[(r['company_id'], r['document_id'], r['statement_type'], r.get('start_date'), r['end_date'], r.get('exercise_order'))][r['consolidated']].append(r)
    published = defaultdict(set)
    for r in [*rows, *(o for o in other_rows if monetary(o) and o.get('consolidated') is True)]:
        if r['consolidated'] and amount(r):
            published[(r['company_id'], r['statement_type'], r.get('start_date'), r['end_date'])].add(r['document_id'])
    live = defaultdict(set)
    for (company, statement, start, end), documents in published.items():
        for document in documents:
            live[(company, document, end)].add(statement)
    ruled = set(ruled)
    output = []
    for (company, document, statement, start, end, order), scopes in sorted(blocks.items(), key=lambda item: tuple(str(k) for k in item[0])):
        consolidated, individual = scopes[True], scopes[False]
        amounts = [amount(r) for r in consolidated if r.get('analytic_value') is not None]
        if not amounts or any(amounts) or not any(amount(r) for r in individual if r.get('analytic_value') is not None):
            continue
        if published[(company, statement, start, end)] - {document}:
            continue
        zero = [r for r in consolidated if r.get('analytic_value') is not None and r.get('quality_status', 'available') == 'available']
        output.append({'company_id': company, 'document_id': document, 'statement_type': statement, 'start_date': start, 'end_date': end,
                       'exercise_order': order, 'consolidated_rows': len(consolidated), 'live_statements': sorted(live[(company, document, end)]),
                       'rule_rows': [r for r in zero if r.get('canonical_id') not in ruled],
                       'already_ruled': sorted(r['canonical_id'] for r in zero if r.get('canonical_id') in ruled)})
    return output


def zero_window_rule(row, evidence):
    """A ``rule_rows`` row of ``zero_consolidated_windows`` as a catalog rule (same format as the v16 mechanical block); ``evidence`` holds
    source_url, source_sha256, source_location, evidence_available_date and review_date, and whatever else the catalog keeps."""
    return {'rule_id': f"{ZERO_WINDOW_RULE_PREFIX}{row['document_id']}_{row['canonical_id'][:18]}",
            'match': {k: row.get(k) for k in SELECTORS} | {'canonical_id': row['canonical_id']}, 'action': 'mark_not_reported_window',
            'review_status': 'approved', 'reason': 'mechanical_zero_consolidated_window_not_presented', 'category': 'mechanical_scope_review',
            'expected_normalized_value': '0', **evidence}

class AccountingControls:
    def __init__(self, rules=None, policy=None):
        self.policy={'absolute_tolerance_brl':'0.01','scale_ratio_min':500,'scale_ratio_max':2000,'scale_min_accounts':3}|(policy or {})
        self.rules=(rules or {}).get('rules',[])
        # v12 owners_total_without_nci ({'version': ...}): with 3.11.01 and 3.11.02 both reported as zero against a
        # non-zero 3.11, and the non-controlling equity of the same document at the window end reported as zero, the
        # attribution divergence is resolved as owners = total (hypothesis owners_equal_total_no_nci_proven, labeled on
        # the three rows). Without the key nothing changes. The NCI rows must be in the transformed source.
        rule=self.policy.get('owners_total_without_nci')
        if rule is not None and (not isinstance(rule,dict) or not rule.get('version')):raise ValueError('owners_total_without_nci requires a version')
        # v15 equity_supported_by_subaccounts ({'version': ...}): with Ativo = Passivo Total passing and Ativo = PC + PNC + PL failing,
        # an equity (2.03) equal to the sum of its own direct subaccounts (2.03.xx) of the same document is preserved: the divergence is
        # located in the liabilities (PC/PNC), which stay restricted (warning equity_supported_by_subaccounts). Without the key nothing changes.
        equity_rule=self.policy.get('equity_supported_by_subaccounts')
        if equity_rule is not None and (not isinstance(equity_rule,dict) or not equity_rule.get('version')):
            raise ValueError('equity_supported_by_subaccounts requires a version')
        # v17 mechanical_zero_windows ({'version': ...}, D4 and D11): the catalog rules with ZERO_WINDOW_RULE_PREFIX count only with this key;
        # without it they are validated and then left out, so the outputs and the treatment timelines are those of a catalog without them.
        zero_windows=self.policy.get('mechanical_zero_windows')
        if zero_windows is not None and (not isinstance(zero_windows,dict) or not zero_windows.get('version')):
            raise ValueError('mechanical_zero_windows requires a version')
        self._nci={}
        self.rules_by_key=defaultdict(list)
        ids=set()
        for rule in self.rules:
            if rule['rule_id'] in ids:raise ValueError('Duplicate correction rule_id')
            ids.add(rule['rule_id'])
            if set(SELECTORS)-set(rule.get('match',{})):raise ValueError('Correction requires exact document/account/scope/period selectors')
            for field in ['review_status','reason','source_url','source_sha256','source_location','review_date','evidence_available_date','category','expected_normalized_value']:
                if field not in rule or rule[field] in (None,''):raise ValueError('Missing correction evidence: '+field)
            from datetime import date
            date.fromisoformat(rule['evidence_available_date']);date.fromisoformat(rule['review_date'])
            if rule.get('action','correct') not in {'correct','restrict','mark_not_reported_window'}:raise ValueError('Unsupported correction action')
            if rule.get('action','correct')=='correct' and ('corrected_value' in rule)==('factor' in rule):raise ValueError('Choose corrected_value or factor, never both')
            if rule.get('factor') is not None and (decimal(rule['factor'])<=0 or not decimal(rule['factor']).is_finite()):raise ValueError('Invalid correction factor')
            if rule.get('corrected_value') is not None and not decimal(rule['corrected_value']).is_finite():raise ValueError('Invalid corrected value')
            if rule['rule_id'].startswith(ZERO_WINDOW_RULE_PREFIX) and not zero_windows:continue
            self.rules_by_key[tuple(rule['match'][k] for k in SELECTORS)].append(rule)

    def _rules(self,row,cutoff):
        return [r for r in self.rules_by_key.get(tuple(row.get(k) for k in SELECTORS),[]) if r['review_status']=='approved' and all(row.get(k)==v for k,v in r['match'].items())
                and r['evidence_available_date']<=cutoff]

    def _evaluate(self, group, cutoff):
        rows=[r.copy() for r in group];applications=[]
        for row in rows:
            row['control_restrictions']=[];row['applied_rule_ids']=[]
            row['control_warnings']=[]
            row['analytical_scale']=row['scale']
            row['analytic_value']=row['raw_analytic_value'];row['quality_status']=row['raw_quality_status']
            rules=self._rules(row,cutoff)
            if len(rules)>1:
                row['analytic_value']=None;row['quality_status']='correction_rule_conflict';row['control_restrictions']=['correction_rule_conflict']
            elif rules:
                rule=rules[0]
                if decimal(rule['expected_normalized_value'])!=row['raw_analytic_value'] or row['raw_quality_status']!='available':
                    row['analytic_value']=None;row['quality_status']='correction_precondition_conflict';row['control_restrictions']=['correction_precondition_conflict']
                elif rule.get('action')=='mark_not_reported_window':
                    row['analytic_value']=None;row['quality_status']='documented_window_not_reported';row['control_restrictions']=['documented_window_not_reported']
                elif rule.get('action')=='restrict':
                    row['analytic_value']=None;row['quality_status']='documentary_restriction';row['control_restrictions']=['documentary_restriction']
                else:
                    row['analytic_value']=decimal(rule['corrected_value']) if 'corrected_value' in rule else row['raw_analytic_value']*decimal(rule['factor'])
                    row['analytical_scale']=rule.get('corrected_scale',row['scale'])
                row['applied_rule_ids']=[rule['rule_id']]
                applications.append({'canonical_id':row['canonical_id'],'rule_id':rule['rule_id'],'available_date':rule['evidence_available_date'],'category':rule['category'],'source_url':rule['source_url'],'source_sha256':rule['source_sha256'],'source_location':rule['source_location'],'original':str(row['raw_analytic_value']),'treated':str(row['analytic_value']) if row['analytic_value'] is not None else None,'status':row['quality_status']})
        index=defaultdict(list)
        for row in rows:
            if not row.get('equity_column'):index[(row['statement_type'],row['account_code'])].append(row)
        checks=[];invalid=defaultdict(list)
        for name,terms in EQUATIONS.items():
            if not any(s in {r['statement_type'] for r in rows} for s,_,_ in terms):continue
            choices=[index[(s,c)] for s,c,w in terms]
            usable=all(len(x)==1 and x[0]['analytic_value'] is not None and x[0]['quality_status']=='available' for x in choices)
            components=[x[0] for x in choices if len(x)==1]
            missing=[s+':'+c for (s,c,w),x in zip(terms,choices) if len(x)!=1 or x[0]['analytic_value'] is None or x[0]['quality_status']!='available']
            incompatible_semantics=[{'canonical_id':r['canonical_id'],'statement_type':r['statement_type'],
                                    'account_code':r['account_code'],'account_name':r.get('account_name')}
                                   for r in components if not equation_account_is_applicable(r)]
            usable = usable and not incompatible_semantics
            # Source decimal precision, not MIL alone. Extra rounding evidence
            # may explicitly supply quantum_brl on a canonical row.
            quantum=[]
            for r in components:
                # The same version-specific precision contract used by the
                # temporal engine. MIL or a round-looking number is not proof.
                precision=self.policy.get('precision_evidence',{}).get(r['canonical_id'])
                documented_q=None
                if precision:
                    from marketdata.analytics.precision import comparison_bound
                    from types import SimpleNamespace
                    bound,_,_=comparison_bound([SimpleNamespace(value=r['analytic_value'],origins={r['canonical_id']})],
                        {r['canonical_id']:precision},cutoff)
                    if bound is not None:documented_q=bound*2
                q=decimal(r.get('quantum_brl')) if r.get('precision_source_sha256') and r.get('precision_available_date') and r['precision_available_date']<=cutoff else None
                if documented_q is not None: q=documented_q
                if q is None:
                    use_scale = self.policy.get('scale_rounding_tolerance') or self.policy.get('mode') == 'continuity_hypothesis'
                    if use_scale and r.get('scale') in ('MIL', 'MIL_REAIS'):
                        q = Decimal(1000)
                    elif use_scale and r.get('scale') in ('MILHAO', 'MILHOES'):
                        q = Decimal(1000000)
                    else:
                        original=decimal(r.get('value_original_canonical'))
                        q=(Decimal(10)**original.as_tuple().exponent)*decimal(r['normalization_factor']) if original is not None else Decimal(0)
                quantum.append(q/2)
            tolerance=max(decimal(self.policy['absolute_tolerance_brl']),sum(quantum,Decimal(0)))
            allowance_reason=None
            if self.policy.get('comparison_allowance') and usable:
                from marketdata.analytics.precision import configured_comparison_bound
                from types import SimpleNamespace
                cells=[SimpleNamespace(value=r['analytic_value'],origins={r['canonical_id']}) for r in components]
                bound,why,_=configured_comparison_bound(cells,self.policy.get('precision_evidence',{}),cutoff,
                    components,self.policy['comparison_allowance'])
                if bound is not None and bound>tolerance:
                    tolerance=bound;allowance_reason=why
            difference=sum((x[0]['analytic_value']*w for x,(_,_,w) in zip(choices,terms)),Decimal(0)) if usable else None
            status='not_verifiable' if not usable else 'passed' if abs(difference)<=tolerance else 'divergence'
            cid=hashlib.sha256(json.dumps([name,[rows[0].get(k) for k in GROUP]],default=str).encode()).hexdigest()
            checks.append({**{k:rows[0].get(k) for k in GROUP},'control_id':cid,'control':name,'status':status,'difference':str(difference) if difference is not None else None,'tolerance':str(tolerance),'missing_components':missing,'canonical_ids':[r['canonical_id'] for r in components],'available_date':cutoff,
                           'applicability_status':'account_semantics_not_verified' if incompatible_semantics else 'expected_account_concepts',
                           'unverified_account_semantics_json':json.dumps(incompatible_semantics,ensure_ascii=False),
                           'comparison_allowance_reason':allowance_reason})
            if status=='divergence':
                for r in components:invalid[r['canonical_id']].append(name)
        # A disagreement with the attribution does not identify the erroneous
        # participant. A reported total can have a separate, fully populated
        # DRE bridge. Scope the restriction instead of replacing any value.
        # These checks were evaluated BEFORE restrictions and within GROUP,
        # so neither a later version nor another window can supply evidence.
        by_check={c['control']:c for c in checks}
        attribution=by_check.get('income_attribution')
        rule=self.policy.get('owners_total_without_nci')
        if rule and attribution and attribution['status']=='divergence':
            owners,minority,total=index[('DRE','3.11.01')],index[('DRE','3.11.02')],index[('DRE','3.11')]
            zero_attribution=(len(owners)==len(minority)==len(total)==1 and owners[0]['analytic_value']==0 and minority[0]['analytic_value']==0
                              and total[0]['analytic_value'] is not None and total[0]['analytic_value']!=0)
            nci=[r for r in self._nci.get(tuple(rows[0].get(k) for k in NCI_KEY),[]) if (r.get('filing_date') or '')<=cutoff] if zero_attribution else []
            if len(nci)==1 and nci[0]['raw_quality_status']=='available' and nci[0]['raw_analytic_value']==0:
                for r in (total[0],owners[0],minority[0]):
                    invalid[r['canonical_id']]=[n for n in invalid[r['canonical_id']] if n!='income_attribution']
                    r['control_warnings'].append('owners_equal_total_no_nci_proven')
                owners[0]['analytic_value']=total[0]['analytic_value']
                attribution.update(resolution='owners_equal_total_no_nci_proven',hypothesis_version=rule['version'],
                                   supporting_canonical_ids=[nci[0]['canonical_id']],restriction_scope=[])
        if attribution and attribution['status']=='divergence' and not attribution.get('resolution'):
            bridge_names=['continuing_income','total_income','income_tax_discontinued']
            bridges=[by_check.get(n) for n in bridge_names]
            bridge_ids={cid for c in bridges if c for cid in c['canonical_ids']}
            bridge_passed=all(c and c['status']=='passed' for c in bridges)
            other_conflicts=any(set(invalid[cid])-{'income_attribution'} for cid in bridge_ids)
            total=index[('DRE','3.11')]
            supported=bridge_passed and not other_conflicts and len(total)==1
            attribution['resolution']='reported_total_supported_attribution_unresolved' if supported else 'inconclusive_participant_responsibility'
            attribution['supporting_control_ids']=[c['control_id'] for c in bridges if c and c['status']=='passed']
            if supported:
                cid=total[0]['canonical_id']
                invalid[cid]=[n for n in invalid[cid] if n!='income_attribution']
                total[0]['control_warnings'].append('income_attribution_unresolved_total_supported_by_same_document_dre')
            attribution['restriction_scope']=[cid for cid in attribution['canonical_ids'] if invalid[cid]]
        gross_profit = by_check.get('gross_profit')
        if gross_profit and gross_profit['status'] == 'divergence':
            rec = index.get(('DRE', '3.01'), [])
            if len(rec) == 1:
                cid = rec[0]['canonical_id']
                invalid[cid] = [n for n in invalid[cid] if n != 'gross_profit']
                rec[0]['control_warnings'].append('gross_profit_unresolved_revenue_preserved')
        balance_totals = by_check.get('balance_totals')
        balance_ale = by_check.get('balance_assets_liabilities_equity')
        if balance_totals and balance_totals['status'] == 'passed' and balance_ale and balance_ale['status'] == 'divergence':
            bpa = index.get(('BPA', '1'), [])
            bpp = index.get(('BPP', '2'), [])
            if len(bpa) == 1 and len(bpp) == 1:
                cid_a = bpa[0]['canonical_id']
                cid_p = bpp[0]['canonical_id']
                invalid[cid_a] = [n for n in invalid[cid_a] if n != 'balance_assets_liabilities_equity']
                invalid[cid_p] = [n for n in invalid[cid_p] if n != 'balance_assets_liabilities_equity']
                bpa[0]['control_warnings'].append('balance_subtotals_unresolved_totals_supported')
                bpp[0]['control_warnings'].append('balance_subtotals_unresolved_totals_supported')
        if (self.policy.get('equity_supported_by_subaccounts') and balance_totals and balance_totals['status'] == 'passed'
                and balance_ale and balance_ale['status'] == 'divergence'):
            equity = index.get(('BPP', '2.03'), [])
            children = [r for (st, code), found in index.items() if st == 'BPP' and re.fullmatch(r'2\.03\.\d+', code or '') for r in found]
            usable = (len(equity) == 1 and equity[0]['analytic_value'] is not None and equity[0]['quality_status'] == 'available' and children
                      and all(r['analytic_value'] is not None and r['quality_status'] == 'available' for r in children)
                      and len({r['account_code'] for r in children}) == len(children))
            if usable:
                quantum = {'MIL': Decimal(1000), 'MIL_REAIS': Decimal(1000), 'MILHAO': Decimal(1000000), 'MILHOES': Decimal(1000000)}
                half = sum((quantum.get(r.get('scale'), Decimal(1)) / 2 for r in [equity[0], *children]), Decimal(0))
                tolerance = max(decimal(self.policy['absolute_tolerance_brl']), half)
                gap = equity[0]['analytic_value'] - sum((r['analytic_value'] for r in children), Decimal(0))
                if abs(gap) <= tolerance:
                    cid = equity[0]['canonical_id']
                    invalid[cid] = [n for n in invalid[cid] if n != 'balance_assets_liabilities_equity']
                    equity[0]['control_warnings'].append('equity_supported_by_subaccounts')
                    balance_ale['resolution'] = 'equity_supported_by_subaccounts'
                    balance_ale['hypothesis_version'] = self.policy['equity_supported_by_subaccounts']['version']
                    balance_ale['supporting_canonical_ids'] = [r['canonical_id'] for r in children]
        if balance_ale and balance_ale['status'] == 'passed' and balance_totals and balance_totals['status'] == 'divergence':
            bpa = index.get(('BPA', '1'), [])
            if len(bpa) == 1:
                cid_a = bpa[0]['canonical_id']
                invalid[cid_a] = [n for n in invalid[cid_a] if n != 'balance_totals']
                bpa[0]['control_warnings'].append('balance_totals_unresolved_ale_supported')
        # No approval is inferred from missing components. Attribution values
        # remain untouched in the raw layer and restricted when unresolved.
        for r in rows:
            if invalid[r['canonical_id']]:
                r['analytic_value']=None;r['quality_status']='accounting_reconciliation_divergence'
                r['control_restrictions']+=invalid[r['canonical_id']]
        return rows,checks,applications

    def transform(self, source, mode='all', as_of_date=None):
        if mode not in {'all','latest','as_of'}:raise ValueError('Expected all/latest/as_of')
        if mode=='as_of' and not as_of_date:raise ValueError('as_of requires knowledge date')
        if 'canonical_id' not in source.columns:source=AccountingTreatment().transform(source)['canonical']
        if source.is_empty():return {'accounts':source,'controls':records_frame([]),'corrections':records_frame([])}
        if as_of_date:source=source.filter(pl.col('filing_date').is_not_null()&(pl.col('filing_date')<=as_of_date))
        if source.is_empty():return {'accounts':source,'controls':records_frame([]),'corrections':records_frame([])}
        if mode in {'latest','as_of'}:
            keys=['company_id','document_type','reference_date']
            source=source.filter(pl.col('filing_version')==pl.col('filing_version').max().over(keys))
        result=[];checks=[];applications=[]
        self._nci={}
        if self.policy.get('owners_total_without_nci'):
            nci=source.filter((pl.col('statement_type')==NCI_EQUITY[0])&(pl.col('account_code')==NCI_EQUITY[1])&pl.col('equity_column').is_null())
            for r in nci.to_dicts():
                if equation_account_is_applicable(r):
                    r['raw_analytic_value']=decimal(r.get('raw_analytic_value',r['analytic_value']));r['raw_quality_status']=r.get('raw_quality_status',r['quality_status'])
                    self._nci.setdefault(tuple(r.get(k) for k in NCI_KEY),[]).append(r)
        for group in source.partition_by(GROUP):
            originals=group.to_dicts()
            for r in originals:
                r['raw_analytic_value']=decimal(r.get('raw_analytic_value',r['analytic_value']))
                r['raw_quality_status']=r.get('raw_quality_status',r['quality_status'])
                r['normalization_factor']=str(1000 if r['scale']=='MIL' else 1)
                r['original_currency']=r['currency'];r['original_scale']=r['scale']
            filing=originals[0].get('filing_date')
            dates={filing or '0001-01-01'}
            for row in originals:
                precision=self.policy.get('precision_evidence',{}).get(row['canonical_id'])
                if precision and precision.get('available_date'):
                    dates.add(max(filing or '0001-01-01',precision['available_date']))
                for rule in self.rules_by_key.get(tuple(row.get(k) for k in SELECTORS),[]):
                    dates.add(max(filing or '0001-01-01',rule['evidence_available_date']))
            dates=sorted(d for d in dates if not as_of_date or d<=as_of_date)
            timelines=defaultdict(list)
            for when in dates:
                treated,cc,aa=self._evaluate(originals,when)
                checks+=cc;applications+=aa
                for r in treated:
                    timelines[r['canonical_id']].append({'available_date':when,'analytic_value':str(r['analytic_value']) if r['analytic_value'] is not None else None,'quality_status':r['quality_status'],'control_restrictions':r['control_restrictions'],'control_warnings':r['control_warnings'],'applied_rule_ids':r['applied_rule_ids'],'analytical_scale':r['analytical_scale']})
            for r in treated:
                r['treatment_timeline']=json.dumps(timelines[r['canonical_id']],ensure_ascii=False)
                r['value_treated']=r['analytic_value']
                r['effective_normalization_factor']=str(r['analytic_value']/r['value_original_canonical']) if r['analytic_value'] is not None and r['value_original_canonical'] not in (None,0) else None
                result.append(r)
        return {'accounts':records_frame(result),'controls':records_frame(checks),'corrections':records_frame(applications)}

    def scale_alerts(self, accounts):
        if accounts.is_empty():return records_frame([])
        frame=accounts.filter((pl.col('exercise_order')=='ÚLTIMO')&(pl.col('end_date')==pl.col('reference_date'))&pl.col('statement_type').is_in(['BPA','BPP'])&~pl.col('account_code').is_in(['1','2'])&pl.col('raw_analytic_value').is_not_null())
        grouped=defaultdict(list)
        for r in frame.to_dicts():grouped[(r['company_id'],r['consolidated'],r['currency'],r['statement_type'],r['account_code'])].append(r)
        transitions=defaultdict(list)
        for rows in grouped.values():
            rows.sort(key=lambda r:(r['reference_date'],r['filing_date'] or '',r['filing_version']))
            for a,b in zip(rows,rows[1:]):
                from datetime import date
                days=(date.fromisoformat(b['reference_date'])-date.fromisoformat(a['reference_date'])).days
                if not 1<=days<=400 or a['raw_analytic_value']==0 or not b.get('filing_date'):continue
                ratio=abs(b['raw_analytic_value']/a['raw_analytic_value']);lo=decimal(self.policy['scale_ratio_min']);hi=decimal(self.policy['scale_ratio_max'])
                if lo<=ratio<=hi or 1/hi<=ratio<=1/lo:
                    key=(b['company_id'],b['consolidated'],a['document_id'],b['document_id'])
                    transitions[key].append({'canonical_id':b['canonical_id'],'prior_canonical_id':a['canonical_id'],'account':b['statement_type']+':'+b['account_code'],'ratio':str(ratio),'from':a['reference_date'],'to':b['reference_date'],'prior_scale':a['scale'],'scale':b['scale'],'available_date':max(a.get('filing_date') or '',b['filing_date'])})
        out=[]
        for key,items in transitions.items():
            # Avoid counting a parent and all its children as independent support.
            roots=[]
            for item in sorted(items,key=lambda r:len(r['account'])):
                if not any(item['account'].startswith(x+'.') for x in roots):roots.append(item['account'])
            if len(roots)>=self.policy['scale_min_accounts']:
                out.append({'company_id':key[0],'consolidated':key[1],'prior_document_id':key[2],'document_id':key[3],'independent_accounts':len(roots),'status':'suspected_scale_change_not_corrected','evidence':json.dumps(items),'available_date':max(i['available_date'] for i in items)})
        return records_frame(out)

    @staticmethod
    def at_cutoff(rows,cutoff):
        output=[]
        for row in rows:
            r=row.copy()
            if row.get('treatment_timeline'):
                states=[x for x in json.loads(row['treatment_timeline']) if cutoff and x['available_date']<=cutoff]
                if states:
                    state=max(states,key=lambda x:x['available_date']);r.update(state);r['analytic_value']=decimal(state['analytic_value'])
                else:r['analytic_value']=row.get('raw_analytic_value');r['quality_status']=row.get('raw_quality_status',row['quality_status']);r['applied_rule_ids']=[];r['control_restrictions']=[]
            output.append(r)
        return output

def affected_indicators(analytics,accounts):
    """Report dependency matches, not replacement calculations or a new model."""
    ids=accounts.filter((pl.col('quality_status')!=pl.col('raw_quality_status'))|(pl.col('analytic_value')!=pl.col('raw_analytic_value')).fill_null(False)|pl.col('applied_rule_ids').list.len().gt(0)).select('canonical_id','quality_status','applied_rule_ids')
    return analytics.explode('canonical_components').join(ids,left_on='canonical_components',right_on='canonical_id',how='inner').with_columns(pl.lit('requires_recalculation_or_restriction_at_observation_cutoff').alias('dependency_status'))

def export_bundle(source,output,rules=None,policy=None,mode='all',as_of_date=None,analytics=None):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    df=pl.read_parquet(source) if isinstance(source,(str,Path)) else source
    svc=AccountingControls(rules,policy);result=svc.transform(df,mode,as_of_date)
    result['scale_alerts']=svc.scale_alerts(result['accounts']) if not df.is_empty() else pl.DataFrame()
    if analytics is not None:result['affected_indicators']=affected_indicators(analytics,result['accounts'])
    for name,frame in result.items():frame.write_parquet(output/(name+'.parquet'))
    df.write_parquet(output/'raw_accounts.parquet')
    manifest={'mode':mode,'as_of_date':as_of_date,'policy':svc.policy,'rules':rules or {'rules':[]},'outputs':{n:{'rows':d.height,'sha256':compute_file_sha256(output/(n+'.parquet'))} for n,d in result.items()},'raw_sha256':compute_file_sha256(output/'raw_accounts.parquet')}
    atomic_write_bytes(output/'manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2,default=str).encode())
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('output');p.add_argument('--rules');p.add_argument('--policy');p.add_argument('--analytics');p.add_argument('--mode',choices=['all','latest','as_of'],default='all');p.add_argument('--as-of');a=p.parse_args()
    read=lambda path:json.loads(Path(path).read_text(encoding='utf8')) if path else None
    result=export_bundle(a.source,a.output,read(a.rules),read(a.policy),a.mode,a.as_of,pl.read_parquet(a.analytics) if a.analytics else None)
    print(json.dumps({k:v.height for k,v in result.items()}))
if __name__=='__main__':main()
