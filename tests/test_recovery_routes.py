from decimal import Decimal
from copy import deepcopy
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from test_knowledge_quarters import row, docs, M
from test_comparability_policy import policy
from test_research_conventions import member
from marketdata.analytics.research_indicators import ResearchIndicators
import json
from pathlib import Path
import pytest


def test_ttm_reported_quarters_do_not_use_rejected_historical_subtraction():
    rows=[row('2022-06-30','2022-01-01',100,'2022-08-01'),
          row('2022-09-30','2022-01-01',150,'2022-11-01'),
          row('2022-09-30','2022-07-01',50,'2022-11-01'),
          row('2022-12-31','2022-10-01',60,'2023-03-01'),
          row('2023-03-31','2023-01-01',70,'2023-05-01'),
          row('2023-06-30','2023-04-01',80,'2023-08-01'),
          row('2022-06-30','2022-01-01',105,'2023-08-01',ref='2023-06-30')]
    dd=docs(rows);e=KnowledgeQuarters(rows,dd,dd[-1],comparability_policy=policy())
    assert all(e.quarter(M,d).value is not None for d in ['2022-09-30','2022-12-31','2023-03-31','2023-06-30'])
    t=e.ttm(M,'2023-06-30')
    assert t.value==260
    assert t.calculation['quarter_sum_route']['calculation']['accounting_basis']['unselected_period_reconciliations']
    # The rejected subtraction itself is NOT released by this scope correction.
    q=e.quarter(M,'2022-09-30')
    assert q.value==50 and q.formula=='reported_with_incompatible_derivation_rejected'


def test_semantic_equivalent_approvals_are_lineage_not_duplicate_values():
    r=row('2023-03-31','2023-01-01',10,account_code='a',account_name='Old')
    a=member('a','Old');b=deepcopy(a);b.update(mapping_id='second',description='OLD',version='v2')
    m=dict(variable='semantic:capex',code='concept:capex',names=['capex'],kind='flow',
           semantic_members=[a,b],description_normalization='nfc_lower_whitespace_v1')
    e=SemanticKnowledgeQuarters([r],docs([r]),docs([r])[0])
    c=e.quarter(m,'2023-03-31');assert c.value==10 and len(c.origins)==1
    assert len(c.calculation['semantic_sources'][0]['equivalent_approvals'])==2
    b['sign']=-1
    e=SemanticKnowledgeQuarters([r],docs([r]),docs([r])[0])
    assert 'ambiguous_semantic_mapping' in e.quarter(m,'2023-03-31').reasons


@pytest.mark.parametrize('fault',[None,'construction','discontinued','structure','future'])
def test_dda_ttm_scope_follows_actual_annual_ytd_sources(fault):
    d=json.loads(Path('tests/fixtures/indicator_dictionary_round10_current.json').read_text('utf8'))
    d['dda_scope_validations']=[]
    rows=[]
    for start,end,ref,receipt,dda in [('2022-01-01','2022-12-31','2022-12-31','2023-03-01',10),
        ('2023-01-01','2023-09-30','2023-09-30','2023-11-01',9),
        ('2022-01-01','2022-09-30','2023-09-30','2023-11-01',6)]:
        vals={'dda_dva':-dda,'dva_own_construction':0,'dva_gross':100,'dva_retained':-dda,'dva_net':100-dda,
              'discontinued_profit':0,'net_profit':20,'continuing_profit':20}
        if end=='2022-12-31':
            if fault=='construction':vals['dva_own_construction']=1
            if fault=='discontinued':vals['discontinued_profit']=1
            if fault=='structure':vals['dva_net']=50
            if fault=='future':receipt='2024-03-01'
        for name,value in vals.items():
            rule=d['components'][name]
            r=row(end,start,value,receipt,ref=ref,account_code=rule['code'],account_name=rule['names'][0],statement_type=rule['statements'][0])
            r['canonical_id']+='|'+rule['code'];rows.append(r)
    dd=docs(rows);obs=next(x for x in dd if x['reference_date']=='2023-09-30')
    e=SemanticKnowledgeQuarters(rows,dd,obs,comparability_policy=policy());calc=ResearchIndicators(e,d)
    result=calc.result_dda('2023-09-30',True)
    if fault is None:
        assert result.value==13
        assert result.calculation['scope_route']=='actual_operand_source_windows'
        assert len(result.calculation['source_window_scope_checks'])==3
        assert calc.result_dda('2023-06-30',False).value is None
    else:assert result.value is None


def test_precision_bound_follows_selected_linear_operands_not_one_ttm_measurement():
    from marketdata.analytics.knowledge_quarters import Cell,combine
    from marketdata.analytics.precision import comparison_bound
    cells=[Cell(Decimal(1000),origins={str(i)},calculation={'method':'reported','equivalent_candidates':[str(i)]}) for i in range(4)]
    ev={str(i):{'rounding':'nearest','quantum_brl':'1000','source_sha256':'sha','source_url':'https://official.test',
                'available_date':'2023-01-01'} for i in range(4)}
    total=combine(cells,[1,1,1,1],'sum_four')
    assert comparison_bound([total],ev,'2023-12-31')[0]==2000
    rejected=Cell(None,reasons={'invalid'},origins={'unknown'})
    direct=combine([cells[0],rejected],[1,0],'reported_checked_against_difference')
    assert comparison_bound([direct],ev,'2023-12-31')[0]==500
    del ev['3']
    assert comparison_bound([total],ev,'2023-12-31')[0] is None


@pytest.mark.parametrize('composite',[False,True])
def test_mixed_precision_is_validated_at_sources_not_against_derived_total(composite):
    from marketdata.analytics.knowledge_quarters import Cell,combine
    from marketdata.analytics.precision import comparison_bound
    first=Cell(Decimal(3000),origins={'a'},calculation={'method':'reported','equivalent_candidates':['a']})
    second=Cell(Decimal(2500),origins={'b'},calculation={'method':'reported','equivalent_candidates':['b']})
    common=dict(source_sha256='sha',source_url='https://official.test',available_date='2023-01-01')
    evidence={'a':dict(common,rounding='nearest',quantum_brl='1000',source_value_brl='3000'),
              'b':dict(common,rounding='nearest',quantum_brl='500',source_value_brl='2500')}
    if composite:
        evidence['a'].update(rounding='sum_of_rounded_components',rounding_components=[
            dict(canonical_id='p1',value='1000',quantum_brl='1000',weight=1),
            dict(canonical_id='p2',value='2000',quantum_brl='1000',weight=1)])
    total=combine([first,second],[1,1],'linear_sum')
    assert total.value==5500
    assert comparison_bound([total],evidence,'2023-12-31')[0]==(1250 if composite else 750)
    # A result off the combined source precision grid remains invalid.
    total.value=Decimal(5501)
    assert comparison_bound([total],evidence,'2023-12-31')[0] is None
    total.value=Decimal(5500);evidence['b']['available_date']='2024-01-01'
    assert comparison_bound([total],evidence,'2023-12-31')[0] is None


def test_precision_cancellation_does_not_bypass_evidence_availability():
    from marketdata.analytics.knowledge_quarters import Cell,combine
    from marketdata.analytics.precision import comparison_bound
    source=Cell(Decimal(1000),origins={'a'},calculation={'method':'reported','equivalent_candidates':['a']})
    canceled=combine([source,source],[1,-1],'canceled_measurement')
    assert comparison_bound([canceled],{},'2023-12-31')[0] is None
    ev={'a':dict(rounding='nearest',quantum_brl='1000',source_sha256='sha',source_url='https://official.test',available_date='2024-01-01')}
    assert comparison_bound([canceled],ev,'2023-12-31')[0] is None
    ev['a']['available_date']='2023-01-01'
    assert comparison_bound([canceled],ev,'2023-12-31')[0]==0
