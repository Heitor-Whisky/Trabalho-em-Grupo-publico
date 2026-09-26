"""Exact fiscal accumulations can yield a civil quarter without changing its dates."""
from decimal import Decimal
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.comparability_policy import ComparabilityPolicy, DEFAULT, result_metadata

M = {'variable':'flow','kind':'flow','statements':['DRE'],'code':'3.01','names':['Revenue']}

def row(start,end,value,ref,receipt='2024-04-30',quality='available',scope=True,version=1):
    key=f'C|ITR|{ref}|{version}|{receipt}'
    return dict(company_id='C',document_key=key,document_id=key,document_type='ITR',
        reference_date=ref,filing_date=receipt,filing_version=version,
        canonical_id=key+'|'+start+'|'+end,statement_type='DRE',account_code='3.01',
        account_name='Revenue',consolidated=scope,currency='REAL',scale='MIL',
        quality_status=quality,analytic_value=Decimal(str(value)) if value is not None else None,
        start_date=start,end_date=end,exercise_order='ÚLTIMO')

def engine(rows,observed=None,policy=None):
    documents=list({r['document_key']:{k:r[k] for k in ('document_key','company_id','reference_date','document_type','filing_date','filing_version')}|{'has_original':True} for r in rows}.values())
    observation=next(d for d in documents if d['document_key']==observed) if observed else documents[0]
    return KnowledgeQuarters(rows,documents,observation,comparability_policy=policy)

def test_july_ytd_difference_returns_exact_october_december_quarter():
    rows=[row('2023-07-01','2023-12-31',220,'2023-12-31'),row('2023-07-01','2023-09-30',100,'2023-12-31')]
    cell=engine(rows).quarter(M,'2023-12-31')
    assert cell.value==120
    assert cell.formula=='compatible_fiscal_ytd_difference'
    assert (cell.calculation['window_start'],cell.calculation['window_end'])==('2023-10-01','2023-12-31')
    assert cell.calculation['fiscal_start']=='2023-07-01'

def test_march_uses_nine_months_minus_six_months_and_preserves_negative():
    rows=[row('2023-07-01','2024-03-31',95,'2024-03-31'),row('2023-07-01','2023-12-31',100,'2024-03-31')]
    assert engine(rows).quarter(M,'2024-03-31').value==-5

def test_fiscal_previous_after_cutoff_cannot_fill_missing_operand():
    current=row('2023-07-01','2023-12-31',220,'2023-12-31',receipt='2024-02-01')
    future=row('2023-07-01','2023-09-30',100,'2023-09-30',receipt='2024-03-01',version=2)
    cell=engine([current,future]).quarter(M,'2023-12-31')
    assert cell.value is None
    assert future['canonical_id'] not in cell.origins

def test_strict_missing_bridge_remains_restricted_and_b_is_identified():
    current=row('2023-07-01','2023-12-31',220,'2023-12-31',receipt='2024-02-01')
    previous=row('2023-07-01','2023-09-30',100,'2023-09-30',receipt='2023-11-01')
    assert engine([current,previous]).quarter(M,'2023-12-31').value is None
    b=ComparabilityPolicy(DEFAULT|{'id':'B','version':'fixture-B','mode':'continuity_hypothesis'})
    e=engine([current,previous],policy=b);cell=e.quarter(M,'2023-12-31')
    assert cell.value==120
    assert result_metadata(cell,e)['evidence_class']=='continuity_hypothesis'

def test_observed_january_conflict_is_not_bypassed_by_fiscal_route():
    rows=[row('2023-01-01','2023-12-31',None,'2023-12-31',quality='value_conflict'),
          row('2023-01-01','2023-09-30',100,'2023-12-31'),
          row('2023-07-01','2023-12-31',220,'2023-12-31'),
          row('2023-07-01','2023-09-30',100,'2023-12-31')]
    cell=engine(rows).quarter(M,'2023-12-31')
    assert cell.value is None and 'value_conflict' in cell.reasons
    assert 'fiscal_route_diagnostics' not in cell.calculation

def test_restricted_direct_is_not_absence_and_cannot_be_bypassed():
    rows=[row('2023-10-01','2023-12-31',None,'2023-12-31',quality='documentary_restriction'),
          row('2023-07-01','2023-12-31',220,'2023-12-31'),row('2023-07-01','2023-09-30',100,'2023-12-31')]
    assert engine(rows).quarter(M,'2023-12-31').value is None

def test_reviewed_absent_placeholder_allows_same_start_fiscal_route():
    rows=[row('2023-10-01','2023-12-31',0,'2023-12-31',quality='documented_window_not_reported'),
          row('2023-07-01','2023-12-31',220,'2023-12-31'),row('2023-07-01','2023-09-30',100,'2023-12-31')]
    cell=engine(rows).quarter(M,'2023-12-31')
    assert cell.value==120 and rows[0]['canonical_id'] not in cell.origins
    assert cell.calculation['unselected_direct_placeholder_evidence']['excluded_source_placeholders']

def test_two_valid_fiscal_routes_diverge_and_are_not_arbitrarily_selected():
    rows=[row('2023-07-01','2023-12-31',220,'2023-12-31'),row('2023-07-01','2023-09-30',100,'2023-12-31'),
          row('2023-04-01','2023-12-31',330,'2023-12-31'),row('2023-04-01','2023-09-30',200,'2023-12-31')]
    cell=engine(rows).quarter(M,'2023-12-31')
    assert cell.value is None and 'valid_fiscal_routes_disagree' in cell.reasons

def test_fiscal_basis_conflict_preserved_and_individual_not_used():
    rows=[row('2023-07-01','2023-12-31',220,'2023-12-31'),row('2023-07-01','2023-09-30',100,'2023-12-31',scope=False)]
    assert engine(rows).quarter(M,'2023-12-31').value is None
    rows[1]['consolidated']=True;rows[1]['quality_status']='value_conflict';rows[1]['analytic_value']=None
    cell=engine(rows).quarter(M,'2023-12-31')
    assert cell.value is None and 'value_conflict' in cell.reasons

def test_noncalendar_end_remains_restricted():
    rows=[row('2023-06-01','2023-11-30',220,'2023-11-30'),row('2023-06-01','2023-08-31',100,'2023-11-30')]
    assert engine(rows).quarter(M,'2023-11-30').reasons=={'non_calendar_or_irregular_period'}
