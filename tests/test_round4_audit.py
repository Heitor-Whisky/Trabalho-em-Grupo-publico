import polars as pl
from scripts.round4_audit import OLD, EXTRA, classify_group, classify_quote


def test_accounting_dimensions_and_decimal_equality():
    a = dict.fromkeys(OLD + EXTRA, 'x')
    a.update(value_original_text='1.00', account_name='Conta', fixed_account='S')
    b = {**a, 'value_original_text': '1.0'}
    assert classify_group(pl.DataFrame([a, b]))[0] == 'repeticao_identica'
    for dimension in EXTRA + ['equity_column', 'consolidated']:
        assert classify_group(pl.DataFrame([a, {**b, dimension: 'other'}]))[0] == 'dimensoes_legitimamente_distintas'
    assert classify_group(pl.DataFrame([a, {**b, 'value_original_text': '0'}]))[0] == 'conflito_real'
    assert classify_group(pl.DataFrame([a, {**b, 'account_name': 'Outra'}]))[0] == 'divergencia_metadados'


def test_quote_identity_date_and_selection():
    ref = dict(ticker='ABC3', isin='ISIN1', primeiro_pregao='2020-01-01', ultimo_pregao='2020-12-31', selected=True, internal_company_id='C1')
    q = dict(ticker='ABC3', isin='ISIN1', date='2019-12-31')
    assert classify_quote(q, [ref]) == ('data_fora_intervalo', ['C1'])
    q['date'] = '2020-06-01'
    assert classify_quote(q, [ref, ref])[0] == 'associacao_ambigua'
    assert classify_quote(q, [{**ref, 'selected': False}])[0] == 'instrumento_fora_selecao'
    q['isin'] = 'OTHER'
    assert classify_quote(q, [ref]) == ('isin_divergente', [])
    q['date'] = '2021-01-01'
    assert classify_quote(q, [ref]) == ('ocorrencia_historica_nao_contemplada', [])
