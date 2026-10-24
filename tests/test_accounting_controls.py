from decimal import Decimal
import json
import polars as pl
import pytest
from marketdata.services.accounting_controls import AccountingControls,export_bundle,SELECTORS

FIXTURE_LABELS={'1':'Ativo Total','2':'Passivo Total','2.01':'Passivo Circulante','2.02':'Passivo Não Circulante',
    '2.03':'Patrimônio Líquido Consolidado','3.01':'Receita de Venda de Bens e/ou Serviços',
    '3.02':'Custo dos Bens e/ou Serviços Vendidos','3.03':'Resultado Bruto',
    '3.07':'Resultado Antes dos Tributos sobre o Lucro','3.08':'Imposto de Renda e Contribuição Social sobre o Lucro',
    '3.09':'Resultado Líquido das Operações Continuadas','3.10':'Resultado Líquido de Operações Descontinuadas',
    '3.11':'Lucro/Prejuízo Consolidado do Período','3.11.01':'Atribuído a Sócios da Empresa Controladora',
    '3.11.02':'Atribuído a Sócios Não Controladores'}

def row(code,value,statement='DRE',**extra):
    label=FIXTURE_LABELS.get(code,code)
    return dict(canonical_id=statement+code,company_id='X',document_id='doc',document_type='ITR',reference_date='2021-06-30',filing_version=1,consolidated=True,currency='REAL',scale='UNIDADE',start_date='2021-01-01' if statement=='DRE' else None,end_date='2021-06-30',exercise_order='ÚLTIMO',equity_column=None,statement_type=statement,account_code=code,account_name=label,analytic_value=Decimal(str(value)) if value is not None else None,value_original_canonical=Decimal(str(value)+'.0000000000') if value is not None and isinstance(value,int) else Decimal(str(value)) if value is not None else None,quality_status='available' if value is not None else 'missing_value',filing_date='2021-08-01',**extra)

def attribution(total=10,owner=8,minor=2):return [row('3.11',total),row('3.11.01',owner),row('3.11.02',minor)]
def rule(r,**kw):return dict(rule_id='R1',match={k:r[k] for k in SELECTORS},review_status='approved',reason='Document corroborates original transcription error',source_url='https://example.org/official.pdf',source_sha256='a'*64,source_location='p5',review_date='2026-09-17',evidence_available_date='2021-08-01',category='documentary_correction',expected_normalized_value=str(r['analytic_value']),corrected_value='10',**kw)
def run(rows,rules=None,**kw):return AccountingControls(rules).transform(pl.DataFrame(rows),**kw)

def test_pass_missing_zero_and_no_parent_child_double_count():
    r=run(attribution(10,10,0));assert r['controls'].filter(pl.col('control')=='income_attribution')['status'][0]=='passed'
    r=run(attribution()[:2]);assert r['controls'].filter(pl.col('control')=='income_attribution')['status'][0]=='not_verifiable'
    assert r['accounts']['analytic_value'].null_count()==0

def test_divergence_restricts_participants_not_revenue():
    r=run(attribution(9)+[row('3.01',100)])
    assert r['accounts'].filter(pl.col('account_code')=='3.01')['analytic_value'][0]==100
    assert r['accounts'].filter(pl.col('account_code')=='3.11')['analytic_value'][0] is None

def test_document_version_scope_and_exact_period_do_not_cross():
    rows=attribution();rows[1]['consolidated']=False;rows[2]['filing_version']=2
    assert 'passed' not in run(rows)['controls']['status'].to_list()

def test_precision_not_universal_thousand_tolerance():
    rows=attribution(1001,600,400)
    for r in rows:r['scale']='MIL'
    assert run(rows)['accounts']['analytic_value'].null_count()==3
    for r in rows:r.update(quantum_brl='1',precision_source_sha256='x',precision_available_date='2021-08-01')
    assert run(rows)['accounts']['analytic_value'].null_count()==0

def test_signed_tax_and_discontinued_and_balance():
    rows=[row('3.07',100),row('3.08',-30),row('3.10',-5),row('3.11',65),row('1',100,'BPA'),row('2.01',30,'BPP'),row('2.02',20,'BPP'),row('2.03',50,'BPP')]
    c=run(rows)['controls'];assert c.filter(pl.col('control').is_in(['income_tax_discontinued','balance_assets_liabilities_equity']))['status'].to_list()==['passed','passed']

def test_documented_correction_is_idempotent_and_preserves_original():
    rows=attribution(9);rules={'rules':[rule(rows[0])]};svc=AccountingControls(rules)
    one=svc.transform(pl.DataFrame(rows));two=svc.transform(one['accounts'])
    assert one['accounts']['analytic_value'].to_list()==two['accounts']['analytic_value'].to_list()
    assert two['accounts']['raw_analytic_value'][0]==9 and two['accounts']['analytic_value'][0]==10

def test_correction_after_cutoff_does_not_backfill():
    rows=attribution(9);r=rule(rows[0]);r['evidence_available_date']='2021-09-01'
    svc=AccountingControls({'rules':[r]});out=svc.transform(pl.DataFrame(rows))
    before=svc.at_cutoff(out['accounts'].to_dicts(),'2021-08-01');after=svc.at_cutoff(out['accounts'].to_dicts(),'2021-09-01')
    assert before[0]['analytic_value'] is None and after[0]['analytic_value']==10
    assert svc.transform(pl.DataFrame(rows),'as_of','2021-08-02')['accounts']['analytic_value'].null_count()==3

def test_conflicts_and_wrong_precondition_explicit():
    rows=attribution(9);r=rule(rows[0]);other=r|{'rule_id':'R2'}
    out=run(rows,{'rules':[r,other]});assert out['accounts']['quality_status'][0]=='correction_rule_conflict'
    r['expected_normalized_value']='999';assert run(rows,{'rules':[r]})['accounts']['quality_status'][0]=='correction_precondition_conflict'

def test_scale_alert_never_changes_economic_values():
    rows=[]
    for date,factor,doc in [('2021-03-31',1,'a'),('2021-06-30',1000,'b')]:
        for code in ['2.01','2.02','2.03']:
            r=row(code,100*factor,'BPP');r.update(reference_date=date,end_date=date,document_id=doc,canonical_id=doc+code);rows.append(r)
    svc=AccountingControls();a=svc.transform(pl.DataFrame(rows))['accounts'];alerts=svc.scale_alerts(a)
    assert alerts.height==1 and a['analytic_value'].to_list()==[Decimal(100)]*3+[Decimal(100000)]*3

def test_export_modes_and_repeated_bundle(tmp_path):
    rows=attribution();svc=AccountingControls();f=pl.DataFrame(rows)
    a=export_bundle(f,tmp_path);b=export_bundle(f,tmp_path)
    assert a['accounts'].equals(b['accounts']) and pl.read_parquet(tmp_path/'raw_accounts.parquet').equals(f)
    with pytest.raises(ValueError):svc.transform(f,'as_of')

def test_dependency_report_does_not_block_unrelated_indicator():
    from marketdata.services.accounting_controls import affected_indicators
    accounts=run(attribution(9)+[row('3.01',100)])['accounts']
    analytics=pl.DataFrame({'variable':['profit','revenue'],'canonical_components':[['DRE3.11'],['DRE3.01']]})
    assert affected_indicators(analytics,accounts)['variable'].to_list()==['profit']

def test_corrected_value_enters_engine_only_when_public():
    from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
    rows=[row('3.11',9)];rows[0].update(start_date='2021-04-01',document_key='doc')
    r=rule(rows[0]);r['evidence_available_date']='2021-09-01'
    treated=run(rows,{'rules':[r]})['accounts'].to_dicts()
    d={k:rows[0][k] for k in ['company_id','document_key','reference_date','document_type','filing_date','filing_version']}
    mapping={'variable':'profit','kind':'flow','statements':['DRE'],'code':'3.11','names':[rows[0]['account_name']]}
    first=KnowledgeQuarters(treated,[d],d).quarter(mapping,'2021-06-30')
    later=d|{'filing_date':'2021-10-01'}
    assert first.value==9
    # A later observation may use the correction; the original cutoff cannot.
    assert KnowledgeQuarters(treated,[later],later).quarter(mapping,'2021-06-30').value==10
    import json
    json.dumps(first.calculation)

def test_all_latest_and_as_of_keep_versions_separate():
    old=attribution(10,8,2)
    new=[r|{'canonical_id':r['canonical_id']+'v2','document_id':'doc2','filing_version':2,'filing_date':'2021-10-01'} for r in attribution(20,18,2)]
    source=pl.DataFrame(old+new);svc=AccountingControls()
    assert svc.transform(source,'all')['accounts'].height==6
    assert svc.transform(source,'latest')['accounts']['filing_version'].unique().to_list()==[2]
    assert svc.transform(source,'as_of','2021-09-01')['accounts']['filing_version'].unique().to_list()==[1]
    assert svc.transform(source,'as_of','2021-01-01')['accounts'].is_empty()

@pytest.mark.parametrize('field,value',[('document_id','other'),('filing_version',2),('account_code','3.12'),('start_date','2021-04-01'),('end_date','2021-03-31'),('consolidated',False)])
def test_rule_does_not_leak_to_another_document_dimension(field,value):
    original=row('3.11',9);r=rule(original);other=original|{field:value}
    result=run([other],{'rules':[r]})['accounts']
    assert result['analytic_value'][0]==9 and result['applied_rule_ids'][0].to_list()==[]

def test_scale_conflict_blocks_ratios_as_well_as_sums():
    from marketdata.analytics.knowledge_quarters import Cell
    from marketdata.analytics.advanced_indicators import arithmetic
    from marketdata.services.quarterly_research import ratio
    cash=Cell(Decimal(1000),signatures={('BPA','1.01.01','cash',True,'REAL','MIL')})
    debt=Cell(Decimal(20),signatures={('BPP','2.01.04','debt',True,'REAL','UNIDADE')})
    assert arithmetic([debt,cash],[1,-1],'net_debt').value is None
    assert ratio(debt,cash,'debt/cash').value is None
    debt.signatures={('BPP','2.01.04','debt',True,'REAL','MIL')}
    assert ratio(debt,cash,'debt/cash').value==Decimal('.02')

def test_scale_factor_is_idempotent_and_original_metadata_remains():
    original=row('1.01.01',123,'BPA');r=rule(original)
    r.pop('corrected_value');r.update(factor='1000',corrected_scale='MIL')
    svc=AccountingControls({'rules':[r]});first=svc.transform(pl.DataFrame([original]))['accounts'];second=svc.transform(first)['accounts']
    assert second['analytic_value'][0]==Decimal(123000)
    assert second['value_original_canonical'][0]==123
    assert second['scale'][0]=='UNIDADE' and second['analytical_scale'][0]=='MIL'
    assert Decimal(second['effective_normalization_factor'][0])==1000


def test_scale_rounding_tolerance_preserves_balance_and_revenue():
    rows = [
        row('1', 1385365, 'BPA'),
        row('2', 1385366, 'BPP'),
        row('2.01', 58157, 'BPP'),
        row('2.02', 513116, 'BPP'),
        row('2.03', 814093, 'BPP'),
    ]
    for r in rows:
        r['scale'] = 'MIL'
        r['analytic_value'] = r['analytic_value'] * 1000
    r_strict = AccountingControls().transform(pl.DataFrame(rows))
    assert r_strict['accounts'].filter(pl.col('account_code') == '1')['analytic_value'][0] is None
    r_tol = AccountingControls(policy={'scale_rounding_tolerance': True}).transform(pl.DataFrame(rows))
    assert r_tol['accounts'].filter(pl.col('account_code') == '1')['analytic_value'][0] == Decimal('1385365000')


def test_equity_supported_by_its_subaccounts_survives_a_liabilities_divergence():
    """v15 equity_supported_by_subaccounts (B4 of the v14.1 review, e.g. BR_CVM_019909 2021-09-30): Ativo = Passivo Total passes,
    Ativo = PC + PNC + PL fails and the PL equals the sum of its 2.03.xx; the error is in the liabilities, so the PL is kept."""
    rows = [row('1', 1000, 'BPA'), row('2', 1000, 'BPP'), row('2.01', 300, 'BPP'), row('2.02', 250, 'BPP'), row('2.03', 400, 'BPP'),
            row('2.03.01', 350, 'BPP'), row('2.03.02', 50, 'BPP')]  # PC + PNC + PL = 950: the liabilities miss 50
    strict = run(rows)['accounts']
    assert strict.filter(pl.col('account_code') == '2.03')['analytic_value'][0] is None
    out = AccountingControls(policy={'equity_supported_by_subaccounts': {'version': 'v15'}}).transform(pl.DataFrame(rows))
    a = {r['account_code']: r for r in out['accounts'].to_dicts()}
    assert a['2.03']['analytic_value'] == 400 and 'equity_supported_by_subaccounts' in a['2.03']['control_warnings']
    assert a['2.01']['analytic_value'] is None and a['2.02']['analytic_value'] is None and a['1']['analytic_value'] == 1000
    check = out['controls'].filter(pl.col('control') == 'balance_assets_liabilities_equity').row(0, named=True)
    assert check['status'] == 'divergence' and check['resolution'] == 'equity_supported_by_subaccounts'
    wrong = [r for r in rows if r['account_code'] != '2.03.02'] + [row('2.03.02', 80, 'BPP')]  # the PL itself disagrees with its parts
    kept = AccountingControls(policy={'equity_supported_by_subaccounts': {'version': 'v15'}}).transform(pl.DataFrame(wrong))['accounts']
    assert kept.filter(pl.col('account_code') == '2.03')['analytic_value'][0] is None
    with pytest.raises(ValueError, match='requires a version'):
        AccountingControls(policy={'equity_supported_by_subaccounts': True})
