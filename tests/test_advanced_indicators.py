from decimal import Decimal
from types import SimpleNamespace
import pytest
from marketdata.analytics.advanced_indicators import AdvancedIndicators, arithmetic, unavailable, nonnegative
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from marketdata.services.quarterly_research import ratio
from test_knowledge_quarters import row,docs


def c(value,code='a',scale='MIL'):
    return Cell(None if value is None else Decimal(str(value)),origins={code},signatures={('DRE',code,'name',True,'REAL',scale)})


def test_different_accounts_same_units_and_nulls():
    assert arithmetic([c(10),c(2,'b')],[1,1],'sum').value==12
    assert arithmetic([c(10),c(None,'b')],[1,1],'sum').value is None
    assert arithmetic([c(10),c(2,'b','UNIDADE')],[1,1],'sum').value is None


@pytest.mark.parametrize('ebitda',[0,-1,None])
def test_multiple_requires_positive_ebitda(ebitda):
    assert ratio(c(-10),c(ebitda),'net_debt/EBITDA').value is None


def test_net_cash_and_negative_fcf_preserved():
    assert ratio(c(-10),c(2),'multiple').value==-5
    assert arithmetic([c(2),c(5)],[1,-1],'FCF').value==-3
    assert nonnegative(c(-1),'bad_sign').value is None
    assert nonnegative(c(0),'bad_sign').value==0


def test_no_hierarchy_double_count_and_no_name_guess():
    rows=[row('2023-03-31','2023-01-01',1,account_code=code,account_name='Acquisition') for code in ['6.02.1','6.02.1.1']]
    e=KnowledgeQuarters(rows,docs(rows),docs(rows)[0])
    d=dict(components={'cap':dict(kind='flow',statements=['DRE'],names=['Acquisition'],prefix='6.02.',source='review',sum_disjoint=True)})
    a=AdvancedIndicators(e,d)
    assert a.component('cap','2023-03-31').value is None
    d['components']['cap']['names']=['Similar acquisition']
    assert a.component('cap','2023-03-31').value is None


def test_capex_total_not_added_to_parts():
    a=AdvancedIndicators(SimpleNamespace(rows=[],tolerance=Decimal('.01')),dict(components={}))
    values={'capex_ppe':c(2),'capex_intangible':c(3),'capex_combined':c(5)}
    a.component=lambda name,end,ttm:values[name]
    assert a.capex('2023-03-31',False)[0].value==5
    values['capex_combined']=c(6)
    assert a.capex('2023-03-31',False)[0].value is None
    values['capex_combined']=unavailable('absent');values['capex_intangible']=unavailable('absent')
    assert a.capex('2023-03-31',False)[0].value is None


def test_cutoff_and_versions_apply_to_custom_component():
    rows=[row('2023-03-31','2023-01-01',10,'2023-05-01'),row('2023-03-31','2023-01-01',99,'2024-01-01',2)]
    e=KnowledgeQuarters(rows,docs(rows),docs(rows)[0])
    a=AdvancedIndicators(e,dict(components={'x':dict(kind='flow',statements=['DRE'],code='x',names=['Defined total'],source='review')}))
    assert a.component('x','2023-03-31').value==10
    assert a.component('x','2023-03-31',True).value is None


def test_approved_synonyms_do_not_duplicate_a_stock():
    rows=[row('2022-12-31',None,2,account_name='Old'),row('2023-03-31',None,3,account_name='New')]
    e=KnowledgeQuarters(rows,docs(rows),docs(rows)[-1])
    a=AdvancedIndicators(e,dict(components={'x':dict(kind='stock',statements=['DRE'],code='x',names=['Old','New'],source='review')}))
    assert a.component('x','2023-03-31').value==3


def test_real_formulas_operating_roic_vs_proxy_and_negative_ebitda():
    e=SimpleNamespace(rows=[],breaks=(),tolerance=Decimal('.01'))
    a=AdvancedIndicators(e,dict(components={'operating_tax':{}},principal_debt_variant='with_leases'))
    values=dict(ebit=20,revenue=100,cfo=10,profit_before_tax=20,income_tax=-4,dda_dva=5,dda_dfc_candidate=5,
                dda_rou_candidate=None,discontinued_profit=0,operating_tax=6,capex_ppe=3,capex_intangible=2,capex_combined=None)
    a.component=lambda name,end,ttm=False:c(values[name]) if values[name] is not None else unavailable('missing')
    a.stocks=lambda end:dict(invested_capital=c(50),net_debt_with_leases=c(-10),net_debt_without_leases=c(-12))
    out=a.calculate('2023-12-31')
    assert out['ebitda'].value==25 and out['fcf'].value==5
    assert out['net_debt_ebitda'].value==Decimal('-.4')
    assert out['roic'].value==Decimal('.28') and out['roic_proxy'].value==Decimal('.32')
    values['ebit']=-20
    out=a.calculate('2023-12-31')
    assert out['ebitda'].value==-15 and out['net_debt_ebitda'].value is None


def test_ratio_unit_mismatch_is_restricted():
    from marketdata.analytics.advanced_indicators import ratio as safe_ratio
    assert safe_ratio(c(10),c(2,scale='UNIDADE'),'ratio').value is None


def test_dda_rule_of_the_new_dictionary_sums_leaves_and_leaves_financial_amortization_out():
    import json
    from pathlib import Path
    rule=json.loads((Path(__file__).resolve().parents[1]/'versionado/audits/ebitda_dfc_20261128/current_dictionary_20261128.json').read_text('utf8'))['components']['dda_dfc_candidate']
    lines=[('6.01.01.02','Depreciação do imobilizado',7),('6.01.01.03','Amortização do intangível',2),('6.01.01.04','Amortização de custo de captação',5)]
    rows=[row('2023-03-31','2023-01-01',v,account_code=code,account_name=name,statement_type='DFC_MD',canonical_id=code) for code,name,v in lines]
    e=KnowledgeQuarters(rows,docs(rows),docs(rows)[0])
    cell=AdvancedIndicators(e,dict(components={'dda_dfc_candidate':rule})).component('dda_dfc_candidate','2023-03-31',False)
    assert cell.value==9 and sorted(cell.calculation['codes'])==['6.01.01.02','6.01.01.03']
