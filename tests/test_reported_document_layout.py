"""Reported discovery tags must respect explicitly evidenced document layouts."""
import hashlib
import json

import polars as pl
import pytest

from marketdata.services.reported_fundamentals import ReportedFundamentals


def catalog(tmp_path, *, status='validated', available='2021-05-19', **changes):
    source = tmp_path / 'reviewed-source.txt'
    source.write_text('Synthetic evidence: financial-layout account hierarchy', encoding='utf8')
    data = ReportedFundamentals().catalog
    data['version'] += '+exact-layout-test'
    data['document_layouts'] = [{
        'layout_id': 'layout-1', 'status': status,
        'match': {'company_id': 'C', 'document_key': 'C|ITR|2021-03-31|3|D', 'consolidated': True},
        'available_date': available, 'reviewed_at': '2026-09-19',
        'source': {'uri': 'https://example.invalid/fixture', 'local_file': str(source),
                   'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                   'locator': 'fixture table', 'availability_basis': 'same synthetic protocol'},
        'mappings': [
            {'statement_type': 'BPP', 'account_code': '2.07', 'account_names': ['Patrimônio Líquido'], 'concepts': ['equity_total']},
            {'statement_type': 'DRE', 'account_code': '3.05', 'concepts': ['profit_before_tax']},
        ],
    }]
    data['document_layouts'][0].update(changes)
    path = tmp_path / 'catalog.json'
    path.write_text(json.dumps(data), encoding='utf8')
    return path, data


def accounts():
    return pl.DataFrame({
        'company_id': ['C'] * 3, 'document_key': ['C|ITR|2021-03-31|3|D'] * 3,
        'filing_date': ['2021-05-19'] * 3, 'statement_type': ['BPP', 'BPP', 'DRE'],
        'account_code': ['2.03', '2.07', '3.05'],
        'account_name': ['Provisões', 'Patrimônio Líquido', 'Resultado Antes dos Tributos'],
        'consolidated': [True] * 3, 'end_date': ['2021-03-31'] * 3,
        'start_date': [None, None, '2021-01-01'], 'scale': ['MIL'] * 3,
        'value': [50., 100., -10.], 'quality_status': ['available'] * 3,
    })


def test_exact_layout_replaces_wrong_generic_tags_without_touching_values(tmp_path):
    path, _ = catalog(tmp_path)
    original = accounts()
    result = ReportedFundamentals(path).project(original)
    assert result.select(original.columns).equals(original)
    assert result['reported_generic_concepts'][0].to_list() == ['equity_total']
    assert result['reported_concepts'].to_list() == [[], ['equity_total'], ['profit_before_tax']]
    assert result['reported_layout_status'][0] == 'unmapped_in_document_layout'
    assert result['reported_layout_status'][2] == 'document_layout_validated'
    assert 'ebit' not in result['reported_concepts'][2]


@pytest.mark.parametrize('column,value', [('company_id', 'OTHER'), ('consolidated', False),
                                         ('document_key', 'C|ITR|2021-03-31|4|D')])
def test_layout_does_not_extend_to_company_scope_or_version(tmp_path, column, value):
    path, _ = catalog(tmp_path)
    original = accounts().with_columns(pl.lit(value).alias(column))
    result = ReportedFundamentals(path).project(original)
    assert result['reported_concepts'][0].to_list() == ['equity_total']
    assert result['reported_layout_id'].null_count() == original.height


def test_layout_not_known_at_cutoff_and_pending_do_not_infer_tags(tmp_path):
    path, _ = catalog(tmp_path, available='2021-05-20')
    result = ReportedFundamentals(path).project(accounts())
    assert result['reported_concepts'].to_list() == [[], [], []]
    assert result['value'].to_list() == [50., 100., -10.]
    assert set(result['reported_layout_status']) == {'document_layout_evidence_not_available_at_cutoff'}
    later = ReportedFundamentals(path).project(accounts().with_columns(pl.lit('2021-05-20').alias('knowledge_date')))
    assert later['reported_concepts'][1].to_list() == ['equity_total']
    path, _ = catalog(tmp_path, status='pending')
    assert set(ReportedFundamentals(path).project(accounts())['reported_layout_status']) == {'document_layout_pending_review'}


def test_exact_window_does_not_reinterpret_comparative_and_respects_cutoff(tmp_path):
    path, _ = catalog(tmp_path, window={'end_date': '2021-03-31'})
    comparative = accounts().with_columns(pl.lit('2020-03-31').alias('end_date'), pl.lit('2020-01-01').alias('start_date'))
    current = ReportedFundamentals(path).project(accounts())
    prior = ReportedFundamentals(path).project(comparative)
    assert current['reported_concepts'][2].to_list() == ['profit_before_tax']
    assert prior['reported_concepts'][2].to_list() == ['ebit']
    assert prior['reported_layout_id'].null_count() == prior.height
    path, _ = catalog(tmp_path, window={'end_date': '2021-03-31'}, available='2021-05-20')
    assert ReportedFundamentals(path).project(accounts())['reported_concepts'][2].to_list() == []
    assert ReportedFundamentals(path).project(comparative)['reported_concepts'][2].to_list() == ['ebit']


def test_exact_start_and_end_does_not_affect_different_flow_window(tmp_path):
    path, _ = catalog(tmp_path, window={'start_date': '2021-01-01', 'end_date': '2021-03-31'})
    result = ReportedFundamentals(path).project(accounts())
    assert result['reported_layout_id'][:2].null_count() == 2
    assert result['reported_concepts'][2].to_list() == ['profit_before_tax']


def test_overlapping_layout_windows_rejected(tmp_path):
    path, data = catalog(tmp_path, window={'end_date': '2021-03-31'})
    data['document_layouts'].append(data['document_layouts'][0] | {'layout_id':'overlap', 'window':{'start_date':'2021-01-01','end_date':'2021-03-31'}})
    path.write_text(json.dumps(data), encoding='utf8')
    with pytest.raises(ValueError, match='sobrepostas'):
        ReportedFundamentals(path)


def test_description_guard_zero_restriction_and_idempotence(tmp_path):
    path, _ = catalog(tmp_path)
    frame = accounts().with_columns(
        pl.when(pl.col('account_code') == '2.07').then(pl.lit('Outro agregado')).otherwise(pl.col('account_name')).alias('account_name'),
        pl.when(pl.col('account_code') == '3.05').then(pl.lit(0.)).otherwise(pl.col('value')).alias('value'),
        pl.when(pl.col('account_code') == '3.05').then(pl.lit('value_conflict')).otherwise(pl.col('quality_status')).alias('quality_status'))
    svc = ReportedFundamentals(path)
    once = svc.project(frame)
    assert once['reported_concepts'][1].to_list() == []
    assert once['value'][2] == 0 and once['reported_status'][2] == 'value_conflict'
    assert svc.project(once).equals(once)


def test_layout_conflict_and_missing_evidence_rejected(tmp_path):
    path, data = catalog(tmp_path)
    data['document_layouts'].append(data['document_layouts'][0] | {'layout_id': 'other'})
    path.write_text(json.dumps(data), encoding='utf8')
    with pytest.raises(ValueError, match='Conflito de layouts'):
        ReportedFundamentals(path)
    path, data = catalog(tmp_path)
    data['document_layouts'][0]['source']['sha256'] = '0' * 64
    path.write_text(json.dumps(data), encoding='utf8')
    with pytest.raises(ValueError, match='Hash'):
        ReportedFundamentals(path)
