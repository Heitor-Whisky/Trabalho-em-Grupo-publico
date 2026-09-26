import json
from decimal import Decimal

import polars as pl
import pytest

from marketdata.services.accounting_treatment import AccountingTreatment, price_policy
from marketdata.services.historical_identity import apply, attach, bindings
from marketdata.services.reference_service import ReferenceService
from marketdata.services.export_service import ExportService
from test_reference_service import workbook


def row(**updates):
    r = dict(company_id='BR_CVM_009512', cd_cvm='009512', cnpj='33000167000101', document_id='1', document_type='DFP',
             period_type='ANNUAL', reference_date='2023-12-31', filing_version=1, statement_type='DRE', consolidated=True,
             account_code='3.01', account_name='Receita', fixed_account='S', start_date='2023-01-01', end_date='2023-12-31',
             exercise_order='ÚLTIMO', equity_column=None, currency='REAL', scale='MIL', source_csv='source.csv',
             source_file='source.zip', source_row=2, source_sha256='sha', filing_date='2024-03-01', value_original_text='10.0000000000')
    return {**r, **updates}


def test_treatment_deduplicates_but_keeps_origins_and_zero():
    result = AccountingTreatment().transform(pl.DataFrame([row(), row(source_row=3), row(account_code='3.02', value_original_text='0')]))
    assert result['canonical'].height == 2 and result['lineage'].height == 3
    assert sorted(result['canonical']['analytic_value'].to_list()) == [Decimal(0), Decimal(10000)]
    assert result['canonical']['origin_count'].sum() == 3


def test_conflicts_metadata_nulls_and_units_are_unavailable():
    cases = [[row(), row(value_original_text='0')], [row(), row(account_name='Outra')], [row(value_original_text=None)], [row(currency='USD')]]
    for rows, expected in zip(cases, ['value_conflict', 'metadata_ambiguity', 'missing_value', 'unsupported_unit']):
        df = AccountingTreatment().transform(pl.DataFrame(rows, infer_schema_length=None))['canonical']
        assert df['quality_status'].to_list() == [expected]
        assert df['analytic_value'].to_list() == [None]


def test_dimensions_and_stock_flow():
    rows = [row(), row(filing_version=2), row(consolidated=False), row(currency='USD'), row(scale='UNIDADE'),
            row(statement_type='DFC_MI'), row(statement_type='DFC_MD'), row(statement_type='DMPL',equity_column='A'),
            row(statement_type='DMPL',equity_column='B'), row(statement_type='BPA',start_date=None)]
    df = AccountingTreatment().transform(pl.DataFrame(rows))['canonical']
    assert df.height == len(rows)
    assert df.filter(pl.col('statement_type')=='BPA')['flow_basis'][0]=='stock_position'


def test_versions_cut_before_treatment(md):
    df = pl.DataFrame([row(), row(filing_version=2, filing_date='2024-09-01'), row(filing_version=2, filing_date='2024-09-01', value_original_text='0')])
    svc=ExportService(md)
    early=svc.export_treated_statements(stored_frame=df,version_mode='as_of',as_of_date='2024-06-01')['canonical']
    assert early['analytic_value'][0] == Decimal(10000)
    latest=svc.export_treated_statements(stored_frame=df,version_mode='latest')['canonical']
    assert latest['quality_status'].to_list()==['value_conflict']
    assert svc.export_treated_statements(stored_frame=df,version_mode='all')['canonical'].height==2
    no_date=df.with_columns(pl.lit(None,dtype=pl.String).alias('filing_date'))
    assert svc.export_treated_statements(stored_frame=no_date,version_mode='as_of',as_of_date='2024-06-01')['canonical'].is_empty()


def test_historical_identity_sidecar_and_legacy(md,tmp_path):
    service=ReferenceService(md);path=workbook(tmp_path);legacy=service.load(path)
    assert len(bindings(legacy))==1
    link=dict(company_id='external-A',codigo_cvm='000123',cnpj_digits='33000167000101',fonte='official',status='validated_identity')
    sidecar=tmp_path/'history.json';sidecar.write_text(json.dumps({'identifiers':[link]}))
    ref=service.load(path,historical_path=sidecar)
    df=apply(pl.DataFrame([row(cd_cvm='000123',company_id='old')]),ref)
    assert df['company_id'][0]=='BR_CVM_009512' and df['source_company_id'][0]=='old' and df['cd_cvm'][0]=='000123'
    assert len(ref['Identificadores_CVM'])==1
    with pytest.raises(ValueError,match='CNPJ'):
        attach(legacy | {'Identificadores_CVM':[{**link,'cnpj_digits':'00000000000191'}]})
    with pytest.raises(ValueError,match='DT_REFER'):
        attach(legacy | {'Identificadores_CVM':[{**link,'valid_from':'2020-01-01'}]})
    ref=attach(legacy | {'Identificadores_CVM':[{**link,'valid_from':'2024-01-01','date_basis':'document_reference_date'}]})
    with pytest.raises(ValueError,match='vigência'):
        apply(pl.DataFrame([row(cd_cvm='000123')]),ref)


def test_price_policy_never_changes_identity_or_dates():
    df=pl.DataFrame({'ticker':['A3','A3','A3'],'isin':['isin']*3,'date':['2023-01-01']*3,'market_type_code':['010','010','020'],'bdi_code':['08','10','02']})
    policy={'markets':['010'],'bdi':{'08':{'decision':'allow'},'10':{'decision':'quarantine'},'02':{'decision':'allow'}}}
    result=price_policy(df,policy)
    assert result.select(df.columns).equals(df)
    assert result['research_price_status'].to_list()==['eligible_category','bdi_outside_policy','market_outside_policy']


def test_hash_batches_keep_conflicting_origins_together():
    base=pl.DataFrame([row()])
    df=pl.concat([base]*100_001 + [pl.DataFrame([row(value_original_text='0',source_row=100003)])])
    result=AccountingTreatment().transform(df)
    assert result['canonical'].height==1
    assert result['canonical']['quality_status'][0]=='value_conflict'
    assert result['canonical']['origin_count'][0]==100002
    assert result['lineage'].height==100002


def test_optional_sheet_and_pending_link(md,tmp_path):
    link=dict(company_id='external-A',codigo_cvm='000123',cnpj_digits='33000167000101',fonte='official',status='pending')
    service=ReferenceService(md)
    ref=service.load(workbook(tmp_path,extras={'Identificadores_CVM':[link]}))
    assert len(bindings(ref))==1
    out=service.export(ref,'2023-01-01','2023-12-31',treated=True,document_types=['DFP'])
    assert 'Identificadores_CVM' in out and 'Contabilidade_Tratada' in out
    assert set(out['Demonstracoes']['period_type']) <= {'ANNUAL'}


def test_local_manifest_export_integrity(md,tmp_path):
    from test_research_run import financial_zip
    from marketdata.utils.files import compute_file_sha256
    source=tmp_path/'snapshot/dfp_cia_aberta_2025.zip';financial_zip(source)
    manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'files':{'dfp_2025':{'path':str(source),'sha256':compute_file_sha256(source),'local_status':'valid'}},'partitions':{'full:dfp_2025':{'status':'complete'}}}))
    svc=ReferenceService(md);ref=svc.load(workbook(tmp_path),raw_manifest_path=manifest)
    assert svc.plan(ref,'2025-01-01','2025-12-31')['available_local_raw_years']['DFP']==[2025]
    data=svc.export(ref,'2025-01-01','2025-12-31',from_raw=True,treated=True,document_types=['DFP'])
    assert data['Demonstracoes'].height==8
    assert data['Contabilidade_Tratada'].height==8
    source.write_bytes(b'bad')
    with pytest.raises(ValueError,match='manifesto'):
        svc.extract_raw(ref,'2025-01-01','2025-12-31',document_types=['DFP'])
