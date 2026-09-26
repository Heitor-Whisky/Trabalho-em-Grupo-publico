"""Numerical contradictions cannot disappear through algebraic route selection."""
from decimal import Decimal
from marketdata.analytics.knowledge_quarters import Cell
from tests.test_knowledge_quarters import engine, M
from tests.test_ttm_reported_routes import intermediate_rows
from marketdata.analytics.accounting_basis import AccountingBasis
from tests.test_accounting_basis import restatement_rows


def test_accumulated_route_cannot_hide_quarter_reconciliation_conflict():
    e=engine(intermediate_rows()); original=e.quarter
    def quarter(mapping,end):
        if end=='2023-06-30':
            return Cell(reasons={'direct_derived_disagreement'},formula='direct_versus_difference',calculation={'difference':'50'})
        return original(mapping,end)
    e.quarter=quarter
    e.ttm_accumulated=lambda *args: Cell(Decimal(100),formula='prior_annual_plus_current_ytd_minus_prior_ytd')
    c=e.ttm(M,'2023-09-30')
    assert c.value is None and 'ttm_constituent_reconciliation_conflict' in c.reasons
    assert c.calculation['unresolved_constituent_conflicts'][0]['period_end']=='2023-06-30'


def test_reported_exact_window_survives_unavailable_quarter_route():
    e=engine(intermediate_rows(100)); original=e.quarter
    e.quarter=lambda m,end: Cell(reasons={'direct_derived_disagreement'}) if end=='2023-06-30' else original(m,end)
    c=e.ttm(M,'2023-09-30')
    assert c.value==100 and c.formula=='reported_exact_twelve_months'


def test_basis_precision_requires_documented_entries_at_cutoff():
    rows=restatement_rows(); rows[-1]['analytic_value']=Decimal('99')
    ids=[rows[0]['canonical_id'],rows[-1]['canonical_id']]
    evidence={i:{'rounding':'nearest','source_sha256':'source-hash','source_url':'https://official.example/document','available_date':'2023-03-01','quantum_brl':'1'} for i in ids}
    ordinary=AccountingBasis(rows,M,Decimal('.01'))
    assert ordinary.revisions
    rounded=AccountingBasis(rows,M,Decimal('.01'),evidence,'2023-03-01')
    assert not rounded.revisions
    assert rounded.precision_comparisons[0]['accepted']
    future=AccountingBasis(rows,M,Decimal('.01'),evidence,'2023-02-28')
    assert future.revisions
    rows[-1]['analytic_value']=Decimal('98')
    assert AccountingBasis(rows,M,Decimal('.01'),evidence,'2023-03-01').revisions


def test_rejected_unproven_quarter_subtraction_does_not_contaminate_accumulated_route():
    from tests.test_knowledge_quarters import row, docs
    from tests.test_comparability_policy import policy
    from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
    rows=[row('2022-12-31','2022-01-01',100,'2023-03-01'),
          row('2023-03-31','2023-01-01',20,'2023-05-01'),
          row('2023-06-30','2023-01-01',200,'2023-08-01'),
          row('2023-06-30','2023-04-01',30,'2023-08-01'),
          row('2022-06-30','2022-01-01',50,'2023-08-01',ref='2023-06-30')]
    e=KnowledgeQuarters(rows,docs(rows),docs(rows)[-1],comparability_policy=policy())
    t=e.ttm(M,'2023-06-30')
    assert t.value == 250
    assert 'ttm_constituent_reconciliation_conflict' not in t.reasons
    assert t.calculation['accumulated_route']['value']=='250'
    # Preserve the discrepancy and the unproved subtraction, not an approval
    # of its arithmetic as evidence of accounting comparability.
    import json
    assert 'period_reconciliation_conflicts' in json.dumps(t.calculation['quarter_sum_route'])
    assert t.calculation['comparison']=='single_valid_route'
    # An actual restriction on an operand is different and still blocks.
    rows[2]['quality_status']='documentary_restriction'
    blocked=KnowledgeQuarters(rows,docs(rows),docs(rows)[-1],comparability_policy=policy()).ttm(M,'2023-06-30')
    assert blocked.value is None


def test_documented_precision_controls_preserve_raw_and_temporal_cutoff():
    import polars as pl
    from tests.test_accounting_controls import attribution
    from marketdata.services.accounting_controls import AccountingControls
    rows=attribution(1000,1000,1000)
    evidence={r['canonical_id']:{'rounding':'nearest','source_sha256':'hash','source_url':'official',
        'available_date':'2022-01-01','quantum_brl':'1000'} for r in rows}
    svc=AccountingControls(policy={'precision_evidence':evidence})
    result=svc.transform(pl.DataFrame(rows))
    assert result['accounts']['analytic_value'].null_count()==0
    old=svc.at_cutoff(result['accounts'].to_dicts(),'2021-12-31')
    assert all(r['analytic_value'] is None for r in old)
    assert result['accounts']['raw_analytic_value'].to_list()==[Decimal(1000)]*3


def test_subtotal_precision_requires_exact_signed_component_reconciliation():
    from marketdata.analytics.precision import comparison_bound
    c=Cell(Decimal(3000),origins={'total'})
    ev={'total':{'rounding':'sum_of_rounded_components','source_sha256':'hash','source_url':'official','available_date':'2020-01-01','rounding_components':[{'canonical_id':'a','quantum_brl':'1000','value':'5000','weight':1},{'canonical_id':'b','quantum_brl':'1000','value':'-2000','weight':1}]}}
    assert comparison_bound([c],ev,'2021-01-01')[0]==1000
    ev['total']['rounding_components'][1]['value']='-1000'
    assert comparison_bound([c],ev,'2021-01-01')[0] is None


def test_reported_window_flags_do_not_derive_or_change_values():
    import polars as pl
    from marketdata.services.reported_fundamentals import ReportedFundamentals
    rows=[{'statement_type':'DRE','account_code':'3.11','account_name':'Lucro','consolidated':True,'start_date':s,'end_date':e,'analytic_value':v} for s,e,v in [('2023-01-01','2023-03-31',-1),('2023-01-01','2023-06-30',0),('2022-07-01','2023-06-30',2)]]
    rows.append({'statement_type':'BPA','account_code':'1','account_name':'Ativo','consolidated':False,'start_date':None,'end_date':'2023-02-28','analytic_value':3})
    out=ReportedFundamentals().query(pl.DataFrame(rows))
    assert out['analytic_value'].to_list()==[-1,0,2,3]
    assert out['reported_is_calendar_quarter'].to_list()==[True,False,False,False]
    assert out['reported_is_twelve_months'].to_list()==[False,False,True,False]
    assert out['reported_is_position'].to_list()==[False,False,False,True]
