"""Individual values must survive projection and accounting-basis checks alike."""
import json
from decimal import Decimal
import polars as pl
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.accounting_basis import AccountingBasis
from marketdata.services.advanced_research import AdvancedResearch
from tests.test_knowledge_quarters import row,docs


def test_prepare_keeps_individual_equity_and_profit(tmp_path):
    source=tmp_path/'source';root=tmp_path/'out';source.mkdir();root.mkdir()
    (source/'accounting_released').mkdir()
    rows=[row('2023-12-31','2023-01-01',value,consolidated=False,statement_type=statement,account_code=code,account_name=name,
              canonical_id=code,equity_column='') for statement,code,name,value in [('BPP','2.03','Patrimônio Líquido',100),('DRE','3.11','Lucro/Prejuízo do Período',-10),('BPP','2.03.01','Capital Social',80)]]
    pl.DataFrame(rows).write_parquet(source/'accounting_released/one.parquet')
    pl.DataFrame({'company_id':['C']}).write_parquet(source/'included_companies.parquet')
    document=tmp_path/'documents.parquet';pl.DataFrame(docs(rows)).write_parquet(document)
    breaks=tmp_path/'breaks.json';breaks.write_text('[]')
    cfg=tmp_path/'cfg.json';cfg.write_text('{}');dictionary=tmp_path/'dictionary.json';dictionary.write_text('{}')
    service=AdvancedResearch.__new__(AdvancedResearch)
    service.source=source;service.root=root;service.path=cfg;service.dictionary_path=dictionary
    service.cfg={'documents':str(document),'accounting_breaks':str(breaks)};service.code={};service.state={};service.manifest_path=root/'manifest.json'
    service.dictionary={'version':'test-v1','restricted_cash_words':['restrito'],'components':{
        'equity':{'kind':'stock','statements':['BPP'],'code':'2.03','names':['Patrimônio Líquido Consolidado']},
        'profit':{'kind':'flow','statements':['DRE'],'code':'3.11','names':['Lucro/Prejuízo Consolidado do Período']}}}
    result,_=service.prepare()
    assert set(result['account_code'])=={'2.03','3.11'}
    assert result.filter(pl.col('account_code')=='3.11')['analytic_value'][0]==-10
    # Repeated preparation uses the signed cache, without changing source rows.
    again,_=service.prepare();assert result.equals(again)


def test_individual_profit_bridge_uses_same_labels_as_reported_selection():
    mapping={'variable':'profit','kind':'flow','statements':['DRE'],'code':'3.11','names':['Lucro/Prejuízo Consolidado do Período']}
    rows=[row('2023-03-31','2023-01-01',10,'2023-05-01'),row('2023-06-30','2023-01-01',30,'2023-08-01'),
          row('2023-03-31','2023-01-01',10,'2023-08-01',ref='2023-06-30')]
    rows=[r|{'consolidated':False,'account_code':'3.11','account_name':'Lucro/Prejuízo do Período'} for r in rows]
    engine=KnowledgeQuarters(rows,docs(rows),docs(rows)[1],False)
    result=engine.quarter(mapping,'2023-06-30')
    assert result.value==20 and not result.reasons
    assert len(result.origins)==2
    assert all(AccountingBasis.matches(r,mapping) for r in rows)


def test_individual_alias_is_not_approved_in_consolidated_or_wrong_account():
    mapping={'variable':'profit','kind':'flow','statements':['DRE'],'code':'3.11','names':['Lucro/Prejuízo Consolidado do Período']}
    r=row('2023-03-31','2023-01-01',10,account_code='3.11',account_name='Lucro/Prejuízo do Período')
    assert not AccountingBasis.matches(r,mapping)
    assert not AccountingBasis.matches(r|{'consolidated':False,'account_code':'3.11.01'},mapping)
    assert not AccountingBasis.matches(r|{'consolidated':False,'account_name':'Lucro Ajustado'},mapping)
