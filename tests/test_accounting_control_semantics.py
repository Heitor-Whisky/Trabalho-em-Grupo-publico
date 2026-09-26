"""Different CVM templates reuse codes; presence of a number is not its meaning."""
from decimal import Decimal
import polars as pl
from marketdata.services.accounting_controls import AccountingControls
from test_accounting_controls import row, run


def financial_balance():
    labels = {'2.01':'Passivos Financeiros Avaliados ao Valor Justo através do Resultado',
              '2.02':'Passivos Financeiros ao Custo Amortizado','2.03':'Provisões','2.07':'Patrimônio Líquido Consolidado'}
    data = [row('1',100,'BPA'),row('2',100,'BPP')]
    for code,value in [('2.01',10),('2.02',20),('2.03',0),('2.07',70)]:
        data.append(row(code,value,'BPP') | {'account_name':labels[code]})
    return data


def test_financial_template_does_not_fail_industrial_balance_equation():
    result = run(financial_balance())
    check = result['controls'].filter(pl.col('control')=='balance_assets_liabilities_equity').row(0,named=True)
    assert check['status']=='not_verifiable'
    assert check['applicability_status']=='account_semantics_not_verified'
    assert check['difference'] is None
    assert result['accounts']['analytic_value'].null_count()==0
    assert result['controls'].filter(pl.col('control')=='balance_totals')['status'].to_list()==['passed']


def test_unknown_name_not_approved_even_if_arithmetic_happens_to_match():
    data = [row('1',100,'BPA'),row('2.01',30,'BPP'),row('2.02',20,'BPP'),row('2.03',50,'BPP')]
    data[-1]['account_name']='Unverified balance category'
    result = run(data)
    check = result['controls'].filter(pl.col('control')=='balance_assets_liabilities_equity').row(0,named=True)
    assert check['status']=='not_verifiable' and check['difference'] is None
    assert result['accounts']['analytic_value'].null_count()==0


def test_valid_industrial_equation_still_restricts_genuine_difference():
    data = [row('1',100,'BPA'),row('2.01',30,'BPP'),row('2.02',20,'BPP'),row('2.03',40,'BPP')]
    result = run(data)
    check = result['controls'].filter(pl.col('control')=='balance_assets_liabilities_equity').row(0,named=True)
    assert check['status']=='divergence' and Decimal(check['difference'])==10
    assert result['accounts']['analytic_value'].null_count()==4


def test_financial_dre_codes_do_not_impersonate_industrial_concepts():
    definitions = [('3.07',40,'Lucro ou Prejuízo das Operações Continuadas'),
        ('3.08',0,'Resultado Líquido das Operações Descontinuadas'),
        ('3.09',40,'Lucro ou Prejuízo antes das Participações e Contribuições Estatutárias'),
        ('3.10',0,'Participações nos Lucros e Contribuições Estatutárias'),
        ('3.11',40,'Lucro ou Prejuízo Líquido Consolidado do Período'),
        ('3.11.01',40,'Atribuído aos Sócios da Empresa Controladora'),
        ('3.11.02',0,'Atribuído aos Sócios não Controladores')]
    result = run([row(code,value)|{'account_name':label} for code,value,label in definitions])
    assert result['controls'].filter(pl.col('control').is_in(['income_tax_discontinued','continuing_income','total_income']))['status'].unique().to_list()==['not_verifiable']
    assert result['controls'].filter(pl.col('control')=='income_attribution')['status'].to_list()==['passed']
    assert result['accounts']['analytic_value'].null_count()==0


def test_semantics_guard_preserves_documentary_restriction_and_modes():
    from test_accounting_controls import rule
    data=financial_balance()
    correction=rule(data[0]);correction.pop('corrected_value');correction.update(action='restrict')
    service=AccountingControls({'rules':[correction]})
    result=service.transform(pl.DataFrame(data),'as_of','2021-08-01')
    assert result['accounts'].filter(pl.col('account_code')=='1')['quality_status'].to_list()==['documentary_restriction']
    assert result['accounts'].filter(pl.col('account_code')=='2.07')['analytic_value'].to_list()==[Decimal(70)]
    repeated=service.transform(result['accounts'],'all')
    assert repeated['accounts']['analytic_value'].to_list()==result['accounts']['analytic_value'].to_list()
