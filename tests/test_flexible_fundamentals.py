from decimal import Decimal
from types import SimpleNamespace
from copy import deepcopy
import pytest
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from marketdata.analytics.precision import configured_comparison_bound
from marketdata.analytics.estimated_ebitda import estimate_dda
from marketdata.analytics.comparability_policy import ComparabilityPolicy, result_metadata
from test_knowledge_quarters import row, docs, M
from test_comparability_policy import policy

ALLOW={'mode':'source_scale_absolute','version':'test-v1','source_units':4}

@pytest.mark.parametrize('scale,limit',[('UNIDADE',4),('MIL',4000),('MILHAO',4000000)])
def test_explicit_scale_allowance_not_excel_display_or_percent(scale,limit):
    r=row('2023-03-31','2023-01-01',100,scale=scale)
    c=Cell(Decimal(100),origins={r['canonical_id']})
    b,why,_=configured_comparison_bound([c],{},'2023-12-31',[r],ALLOW)
    assert b==limit and why.startswith('research_source_scale_allowance:')
    assert c.value==100
    assert configured_comparison_bound([c],{},'2023-12-31',[r],{})[0] is None


def test_missing_source_scope_and_future_precision_do_not_get_waiver():
    r=row('2023-03-31','2023-01-01',100,scale='MIL')
    c=Cell(Decimal(100),origins={r['canonical_id']})
    ev={r['canonical_id']:{'display_unit_brl':1000000,'rounding':'nearest','quantum_brl':1000000,
        'source_sha256':'sha','source_url':'https://official.test','available_date':'2024-01-01'}}
    assert configured_comparison_bound([c],ev,'2023-12-31',[r],ALLOW)[0]==4000
    assert configured_comparison_bound([c],{},'2023-12-31',[],ALLOW)[0] is None
    assert configured_comparison_bound([Cell(None,origins=c.origins)],{},'2023-12-31',[r],ALLOW)[0] is None
    with pytest.raises(ValueError):configured_comparison_bound([c],{},'2023-12-31',[r],ALLOW|{'source_units':5})


def test_small_exact_overlap_reconciles_but_material_change_does_not():
    p=ComparabilityPolicy(policy().settings|{'comparison_allowance':ALLOW,'version':'scale-test'})
    for difference,allowed in [(4000,True),(4001,False)]:
        rows=[row('2023-03-31','2023-01-01',100000,'2023-05-01'),
              row('2023-03-31','2023-01-01',100000+difference,'2023-08-01',ref='2023-06-30'),
              row('2023-06-30','2023-01-01',220000,'2023-08-01')]
        dd=docs(rows);e=KnowledgeQuarters(rows,dd,dd[-1],comparability_policy=p)
        from marketdata.analytics.accounting_basis import AccountingBasis
        b=AccountingBasis(e.history,M,e.tolerance,{},e.cutoff,ALLOW)
        assert (not b.revisions)==allowed
        assert rows[1]['analytic_value']==100000+difference


def test_exact_matches_do_not_expand_allowance_diagnostics():
    from marketdata.analytics.accounting_basis import AccountingBasis
    r=row('2023-03-31','2023-01-01',100000,scale='MIL')
    b=AccountingBasis([r],M,Decimal('.01'),{},'2023-12-31',ALLOW)
    a=(Decimal(100000),{r['canonical_id']})
    for _ in range(100):assert b.comparison_tolerance(a,a)==Decimal('.01')
    assert b.precision_comparisons==[]
    assert b.comparison_tolerance(a,(Decimal(101000),a[1]))==4000
    assert len(b.precision_comparisons)==1


class CandidateCalculator:
    def __init__(self,values):
        self.values=values
        self.engine=SimpleNamespace(reconciliation_limit=lambda cells:Decimal(4))
    def component(self,name,end,ttm):
        value=self.values.get(name)
        return Cell(Decimal(value),origins={name},calculation={'method':'reported','equivalent_candidates':[name]}) if value is not None else Cell(reasons={'not_found'})


EST={'enabled':True,'version':'estimate-v1','source_priority':['dda_dva','dda_dfc_candidate']}

def test_estimate_is_separate_and_does_not_sum_dva_and_dfc():
    calc=CandidateCalculator({'dda_dva':10,'dda_dfc_candidate':12})
    original=Cell(None,{'own_construction_capitalized_DDA_scope_unresolved'})
    c=estimate_dda(calc,'2023-12-31',True,original,EST)
    assert c.value==10 and original.value is None and c.origins=={'dda_dva'}
    assert not c.calculation['estimation_assumption']['validated_result_scope']
    assert 'complete_capitalized_DDA_reconciliation' in c.calculation['estimation_assumption']['not_performed']
    conflict=Cell(None,{'known_YTD_DVA_DFC_scope_divergence'})
    assert estimate_dda(calc,'2023-12-31',True,conflict,EST).value is None


def test_estimate_keeps_validated_route_ahead_of_redundant_candidate():
    original=Cell(Decimal(10),origins={'documented_income_DDA'},
                  calculation={'method':'reported','equivalent_candidates':['documented_income_DDA']})
    c=estimate_dda(CandidateCalculator({'dda_dva':99,'dda_dfc_candidate':300}),
                   '2023-12-31',True,original,EST)
    assert c.value==10 and c.origins==original.origins
    assert c.calculation['estimation_assumption']['validated_result_scope']
    assert c.calculation['estimation_assumption']['not_performed']==[]
    assert original.calculation['method']=='reported'
    meta=result_metadata(c,SimpleNamespace(history=[],comparability_policy=policy()))
    assert not meta['hypothesis_dependent'] and meta['evidence_class']!='estimated_DDA_scope'


@pytest.mark.parametrize('values,reason',[({'dda_dva':10,'dda_dfc_candidate':30},'known_DVA_DFC'),
    ({'dda_dva':-10},'negative_normalized'),({},'no_valid_period')])
def test_estimate_keeps_real_conflicts_missing_and_negative_sign(values,reason):
    c=estimate_dda(CandidateCalculator(values),'2023-12-31',False,Cell(None),EST)
    assert c.value is None and any(reason in r for r in c.reasons)


def test_explicit_zero_dda_and_separate_rou_are_not_added_twice():
    zero=estimate_dda(CandidateCalculator({'dda_dva':0}),'2023-12-31',False,Cell(None),EST)
    assert zero.value==0
    c=estimate_dda(CandidateCalculator({'dda_dva':30,'dda_dfc_candidate':10,'dda_rou_candidate':20}),
        '2023-12-31',False,Cell(None),EST)
    assert c.value==30 and c.origins=={'dda_dva'}


def test_estimated_scope_propagates_to_dependent_metadata_without_renaming_validated():
    from marketdata.analytics.advanced_indicators import arithmetic, ratio
    calc=CandidateCalculator({'dda_dva':10})
    dda=estimate_dda(calc,'2023-12-31',False,Cell(None),EST)
    ebit=Cell(Decimal(-4),origins={'ebit'})
    ebitda=arithmetic([ebit,dda],[1,1],'EBIT_plus_estimated_DDA')
    margin=ratio(ebitda,Cell(Decimal(100)), 'estimated_margin')
    eng=SimpleNamespace(history=[],comparability_policy=policy())
    meta=result_metadata(margin,eng)
    assert margin.value==Decimal('.06')
    assert meta['evidence_class']=='estimated_DDA_scope' and meta['hypothesis_dependent']
    assert 'complete_capitalized_DDA_reconciliation' in meta['pending_checks']


@pytest.mark.parametrize('delta,expected',[(4000,'passed'),(4001,'divergence')])
def test_statement_reconciliation_uses_same_explicit_scale_limit(delta,expected):
    import polars as pl
    from test_accounting_controls import attribution
    from marketdata.services.accounting_controls import AccountingControls
    rows=attribution(100000+delta,60000,40000)
    for r in rows:r['scale']='MIL'
    frame=pl.DataFrame(rows)
    result=AccountingControls(policy={'comparison_allowance':ALLOW}).transform(frame)
    check=result['controls'].filter(pl.col('control')=='income_attribution').row(0,named=True)
    assert check['status']==expected and Decimal(check['tolerance'])==4000
    assert check['comparison_allowance_reason'].startswith('research_source_scale_allowance')
    assert result['accounts']['raw_analytic_value'][0]==100000+delta
    assert AccountingControls().transform(frame)['controls'].filter(pl.col('control')=='income_attribution')['status'][0]=='divergence'


def test_variant_metadata_follows_actual_named_debt_variant(monkeypatch):
    from marketdata.services.research_conventions import ResearchConventions
    from marketdata.services.advanced_research import AdvancedResearch
    rows=[]
    for var in ['net_debt_ebitda_estimated_without_leases','net_debt_ebitda_without_leases','net_debt_ebitda_estimated_identified']:
        rows.append(dict(company_id='C',reference_date='2023-12-31',variable=var,value=2,
            formula='ratio',dictionary_version='v',lease_policy='with_leases',evidence_class='estimated_DDA_scope'))
    monkeypatch.setattr(AdvancedResearch,'transform',lambda *args:deepcopy(rows))
    svc=ResearchConventions.__new__(ResearchConventions);svc.preserved={}
    svc.dictionary={'version':'v','research_tax_policy':{'method':'effective_total'},'features':{}}
    result=svc.transform([],[],{})
    assert all(r['debt_definition']=='without_leases' and r['lease_policy']=='without_leases' for r in result[:2])
    assert result[2]['debt_definition']=='identified_financial_parents'


def test_secondary_ytd_conflict_uses_same_accent_normalization():
    from marketdata.analytics.research_indicators import ResearchIndicators
    from marketdata.analytics.account_labels import ACCENT_MODE
    calc=ResearchIndicators.__new__(ResearchIndicators)
    calc.dictionary={'dda_policy_source':'fixture'}
    calc.unproved_readings={}
    calc.rules={name:{'code':code,'names':['Depreciação e Amortização'],'statements':[statement],
                    'sign':sign,'description_normalization':ACCENT_MODE}
                for name,code,statement,sign in [('dda_dva','7.04.01','DVA',-1),
                    ('dda_dfc_candidate','6.01.01','DFC_MI',1),('dda_rou_candidate','6.01.02','DFC_MI',1)]}
    rows=[]
    for name,value in [('dda_dva',-15),('dda_dfc_candidate',40)]:
        rule=calc.rules[name]
        rows.append(dict(start_date='2023-01-01',end_date='2023-06-30',statement_type=rule['statements'][0],
            account_name='depreciacao e amortizacao',account_code=rule['code'],document_key='D',
            reference_date='2023-06-30',filing_date='2023-08-01',quality_status='available',
            analytic_value=Decimal(value),canonical_id=name))
    calc.engine=SimpleNamespace(rows=rows,tolerance=Decimal('.01'),reconciliation_limit=lambda cells:Decimal(4),
        observation={'reference_date':'2023-06-30','document_key':'D'})
    values={'dda_dva':5,'dva_own_construction':0,'dva_gross':100,'dva_retained':-5,'dva_net':95,'discontinued_profit':0}
    calc.component=lambda name,*args,**kw:Cell(Decimal(values[name]),origins={name}) if name in values else Cell(None,origins={name})
    result=calc.result_dda('2023-06-30',False)
    assert result.value is None and 'known_YTD_DVA_DFC_scope_divergence' in result.reasons


def test_recomputed_cache_preserves_revenue_but_not_unlocated_cost_conflict():
    import polars as pl
    from test_accounting_controls import row
    from marketdata.services.accounting_controls import AccountingControls
    frame=pl.DataFrame([row('3.01',100),row('3.02',-70),row('3.03',20)])
    svc=AccountingControls()
    result=svc.transform(frame)
    accounts=result['accounts']
    revenue=accounts.filter(pl.col('account_code')=='3.01').row(0,named=True)
    assert revenue['analytic_value']==100
    assert 'gross_profit_unresolved_revenue_preserved' in revenue['control_warnings']
    assert accounts.filter(pl.col('account_code')=='3.02')['analytic_value'][0] is None
    assert result['controls'].filter(pl.col('control')=='gross_profit')['status'][0]=='divergence'
    again=svc.transform(accounts)['accounts']
    assert again['analytic_value'].to_list()==accounts['analytic_value'].to_list()


def test_four_valid_reported_quarters_with_distinct_receipts_produce_ttm():
    rows=[row('2022-09-30','2022-07-01',-10,'2022-11-03'),
          row('2022-12-31','2022-10-01',20,'2023-03-08'),
          row('2023-03-31','2023-01-01',0,'2023-05-11'),
          row('2023-06-30','2023-04-01',40,'2023-08-09')]
    dd=docs(rows)
    eng=KnowledgeQuarters(rows,dd,dd[-1],comparability_policy=policy())
    result=eng.ttm(M,'2023-06-30')
    assert result.value==50 and not result.reasons
    assert result.origins=={r['canonical_id'] for r in rows}
    # The last quarter is not yet known at the earlier observation cutoff.
    earlier=KnowledgeQuarters(rows,dd,dd[-2],comparability_policy=policy())
    assert earlier.ttm(M,'2023-06-30').value is None


def test_estimate_accepts_an_agreeing_alternative_dfc_reading():
    from marketdata.analytics.research_indicators import ResearchIndicators

    class WithAlternatives(CandidateCalculator):
        dictionary = {'dda_dfc_alternatives': ['single']}
        dfc_alternative_agrees = ResearchIndicators.dfc_alternative_agrees

    values = {'dda_dva': 10, 'dda_dfc_candidate': 30}
    assert estimate_dda(CandidateCalculator(values), '2023-12-31', False, Cell(None), EST).value is None
    c = estimate_dda(WithAlternatives(values | {'single': 11}), '2023-12-31', False, Cell(None), EST)
    assert c.value == 10 and c.calculation['secondary_source_checks'][0]['comparison'] == 'alternative_DFC_reading_within_limit'
    assert estimate_dda(WithAlternatives(values | {'single': 20}), '2023-12-31', False, Cell(None), EST).value is None
