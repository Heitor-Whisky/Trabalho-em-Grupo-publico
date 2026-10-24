"""Regression contracts for AUD-01/02/03, with isolated synthetic sources."""
from datetime import date
import io
import json
import math
from pathlib import Path
import zipfile
import httpx
import polars as pl
import pytest
from tests.test_knowledge_quarters import row, engine, docs, M
from tests.test_regressions import row as source_row, mock_http
from tests.test_extraction_service import cvm_archive, chart
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.statements import select_periods
from marketdata.sources.cvm.validation import validate_cvm_package, package_validator, CVMContentError
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.sources.base import BaseDownloader
from marketdata.sources.yahoo import normalize_chart, OPTIONS
from marketdata.validation.yahoo_quality import price_diagnostics
from marketdata.services.extraction_service import ExtractionService, ExtractionRequest, ExtractionBundle


def test_context_not_year_count_or_negative_filter():
    rows=[row(f'{y}-09-30',f'{y}-01-01',70) for y in range(2011,2023)]
    rows+=[row('2022-12-31','2022-01-01',65)]
    c=engine(rows).quarter(M,'2022-12-31')
    assert c.value is None and 'accounting_basis_context_insufficient' in c.reasons
    assert c.calculation['accounting_basis']['compatibility']=='insufficient_context'
    rows+=[row('2022-09-30','2022-01-01',70,ref='2022-12-31')]
    assert engine(rows).quarter(M,'2022-12-31').value==-5


def test_future_bridge_cannot_release_derived_cell():
    rows=[row('2023-03-31','2023-01-01',10,'2023-05-01'),row('2023-06-30','2023-01-01',30,'2023-08-01'),
          row('2023-03-31','2023-01-01',10,'2024-03-01',ref='2023-12-31'),
          row('2023-06-30','2023-01-01',30,'2024-03-01',ref='2023-12-31')]
    c=engine(rows,1).quarter(M,'2023-06-30')
    assert c.value is None and 'accounting_basis_context_insufficient' in c.reasons
    assert not c.calculation['accounting_basis']['revisions']


def test_restriction_propagates_to_ttm_ratio_not_independent_reported():
    from marketdata.services.quarterly_research import ratio
    from marketdata.analytics.knowledge_quarters import Cell
    from decimal import Decimal
    rows=[row('2023-03-31','2023-01-01',10),row('2023-06-30','2023-01-01',30),
          row('2023-09-30','2023-07-01',25),row('2023-12-31','2023-10-01',40)]
    e=engine(rows);bad=e.ttm(M,'2023-12-31')
    assert bad.value is None and 'accounting_basis_context_insufficient' in bad.reasons
    assert e.quarter(M,'2023-03-31').value==10
    assert e.reported(M,'2023-01-01','2023-03-31').value==10
    assert ratio(Cell(Decimal(3)),bad,'dependent_margin').value is None


def sql_rows(bridge=False):
    rows=[source_row('2023-09-30',70,filing_date='2023-11-01'),source_row('2023-12-31',65,filing_date='2024-03-01')]
    if bridge:
        # Independently reported identical prior period in current document.
        rows.append(source_row('2023-12-31',70,end_date='2023-09-30',filing_date='2024-03-01',exercise_order='PENÚLTIMO',source_row=3))
    return pl.DataFrame(rows)


def test_short_query_uses_explicit_local_history():
    short=sql_rows();history=sql_rows(True)
    assert select_periods(short,'quarterly').filter(pl.col('quarter')==4)['selected_value'][0] is None
    r=select_periods(short,'quarterly',basis_history=history).filter(pl.col('quarter')==4)
    assert r['selected_value'][0]==-5
    assert 'reconciled_period_bridges' in r['accounting_basis_evidence'][0]


@pytest.mark.parametrize('frequency',['annual','quarterly'])
def test_equity_columns_remain_independent(frequency):
    rows=[source_row('2023-12-31',100,statement_type='DMPL',account_code='5.01',equity_column='Capital'),
          source_row('2023-12-31',30,statement_type='DMPL',account_code='5.01',equity_column='Reservas',source_row=2)]
    if frequency=='quarterly':
        rows=[r|{'start_date':'2023-10-01'} for r in rows]
    out=select_periods(pl.DataFrame(rows),frequency)
    assert out.height==2
    assert dict(out.select('equity_column','selected_value').iter_rows())=={'Capital':100,'Reservas':30}


@pytest.mark.parametrize('bridge',[False,True])
def test_public_api_export_and_financial_service_share_context(md,bridge):
    from marketdata.services.export_service import ExportService
    from marketdata.services.financial_service import FinancialService
    sql_rows(bridge).write_parquet(md.config.storage.silver_dir/'financial_statements.parquet')
    result=md.income_statement('PETR4',frequency='quarterly',as_of_date='2024-03-01').data
    assert result.filter(pl.col('quarter')==4)['selected_value'][0]==(-5 if bridge else None)
    assert not md.income_statement('PETR4',frequency='quarterly',as_of_date='2023-12-31').data.filter(pl.col('quarter')==4).height
    tables=ExportService(market_data=md).export_statements_multi(tickers=['PETR4'],start_year=2023,end_year=2023,frequency='quarterly')
    exported=tables['DRE'].loc[tables['DRE']['quarter']==4,'selected_value'].iloc[0]
    assert exported==-5 if bridge else math.isnan(exported)
    service=FinancialService(market_data=md).get_statement_matrix('PETR4',frequency='quarterly',scale='units')
    assert not service.get('is_empty')
    lineage=service['lineage'];derived=lineage.loc[lineage['quarter']==4]
    assert derived['selected_value'].notna().all() if bridge else derived['selected_value'].isna().all()


def test_bridge_cannot_cross_units_or_regimes():
    from marketdata.analytics.accounting_basis import AccountingBasis
    from decimal import Decimal
    rows=[row('2023-03-31','2023-01-01',10),row('2023-06-30','2023-01-01',30),
          row('2023-03-31','2023-01-01',10,ref='2023-06-30')]
    rows[-1]['currency']='USD'
    reasons,evidence=AccountingBasis(rows,M,Decimal('.01')).check({r['canonical_id'] for r in rows[:2]})
    assert reasons and evidence['compatibility']=='incompatible'


def test_invalid_local_candidate_does_not_hide_valid_cache(tmp_path):
    bad=tmp_path/'bad';good=tmp_path/'good';bad.mkdir();good.mkdir()
    path=cvm_archive(bad);valid=cvm_archive(good);before=valid.read_bytes()
    rewrite(path,lambda m:m.update({'dfp_cia_aberta_DRE_con_2023.csv':b'html'}))
    b=ExtractionService(tmp_path/'out',[bad,good]).run(request(),offline=True)
    assert b.tables['statements'].height==6 and valid.read_bytes()==before
    assert b.manifest['diagnostics']['files'][0]['rejected_candidates']


def request():
    return ExtractionRequest(source='cvm',identifiers=['000123'],start='2023-01-01',end='2023-12-31',documents=['dfp'])


def rewrite(path, change):
    with zipfile.ZipFile(path) as z:members={n:z.read(n) for n in z.namelist()}
    change(members)
    with zipfile.ZipFile(path,'w') as z:
        for n,b in members.items():z.writestr(n,b)


@pytest.mark.parametrize('fault',['html','crc','schema','year','kind','zero','malformed'])
def test_invalid_content_is_not_company_absence(tmp_path,fault):
    path=cvm_archive(tmp_path)
    member='dfp_cia_aberta_DRE_con_2023.csv'
    if fault=='crc':
        b=path.read_bytes();assert b'Lucro total' in b;path.write_bytes(b.replace(b'Lucro total',b'Lucro xotal'))
    else:
        def mutate(m):
            if fault=='html':m.clear();m['error.html']=b'<html>Error</html>'
            elif fault=='schema':m[member]=b'CNPJ_CIA;DT_REFER\n1;2023-12-31\n'
            elif fault=='year':m[member]=m[member].replace(b'2023-12-31',b'2022-12-31')
            elif fault=='kind':m[member.replace('dfp','itr')]=m.pop(member)
            elif fault=='zero':m[member]=b''
            elif fault=='malformed':m[member]+=b'wrong;width;extra\n'
        rewrite(path,mutate)
    report=validate_cvm_package(path)
    assert report['status']=='invalid' and not report['usable']
    with pytest.raises(CVMContentError):FinancialStatementsParser().parse(path)
    b=ExtractionService(tmp_path/'out',[tmp_path]).run(request(),offline=True)
    assert b.tables['coverage']['status'][0]=='invalid_source_file'


def test_partial_keeps_valid_members_and_reports_rejection(tmp_path):
    path=cvm_archive(tmp_path)
    rewrite(path,lambda m:m.update({'dfp_cia_aberta_BPA_con_2023.csv':b'bad;schema\n'}))
    report=validate_cvm_package(path);assert report['status']=='partial'
    b=ExtractionService(tmp_path/'out',[tmp_path]).run(request(),offline=True)
    assert b.tables['statements'].height==6
    assert b.tables['coverage']['status'][0]=='content_partial'
    assert b.tables['statements']['source_content_status'].unique().to_list()==['partial']


def test_header_only_valid_empty_and_valid_without_company(tmp_path):
    path=cvm_archive(tmp_path)
    other=request().model_copy(update={'identifiers':['999999']})
    b=ExtractionService(tmp_path/'out',[tmp_path]).run(other,offline=True)
    assert b.tables['coverage']['status'][0]=='processed_without_matching_records'
    rewrite(path,lambda m:m.update({n:b.splitlines(keepends=True)[0] for n,b in m.items() if '_DRE_' in n}))
    report=validate_cvm_package(path)
    assert report['status']=='valid' and any(m['status']=='valid_empty' for m in report['members'])
    assert FinancialStatementsParser().parse(path).is_empty()


def test_legacy_missing_optional_columns_not_rejected(tmp_path):
    path=cvm_archive(tmp_path)
    def legacy(m):
        n='dfp_cia_aberta_DRE_con_2023.csv'
        lines=[x.split(';') for x in m[n].decode('latin1').splitlines()]
        remove={lines[0].index(c) for c in ['MOEDA','ESCALA_MOEDA','ORDEM_EXERC','DT_INI_EXERC','DT_FIM_EXERC']}
        m[n]=('\n'.join(';'.join(v for i,v in enumerate(row) if i not in remove) for row in lines)+'\n').encode('latin1')
    rewrite(path,legacy)
    assert validate_cvm_package(path)['status']=='valid'
    assert FinancialStatementsParser().parse(path).height==6


def test_rejected_download_preserves_valid_cache_and_evidence(tmp_path,monkeypatch):
    dest=cvm_archive(tmp_path);before=dest.read_bytes()
    bad=io.BytesIO()
    with zipfile.ZipFile(bad,'w') as z:z.writestr('error.html','error')
    mock_http(monkeypatch,lambda req:httpx.Response(200,content=bad.getvalue()))
    result=BaseDownloader(retries=1).download_file('https://example.test/dfp',dest,force=True,is_zip=True,content_validator=package_validator(dest.name))
    assert not result.success and dest.read_bytes()==before
    assert Path(result.rejected_path).read_bytes()==bad.getvalue()
    assert validate_cvm_package(dest)['status']=='valid'
    assert not list(tmp_path.glob('*.partial'))


def test_yahoo_field_quality_preserves_values_and_zero_volume():
    c=chart();c['indicators']['adjclose']=[{'adjclose':[0.,float('nan'),10.]}]
    c['indicators']['quote'][0]['close']=[1000.,11.,None]
    p,_=normalize_chart(c,'TEST.SA',date(2023,5,2),date(2023,5,4));before=p.clone()
    d,s=price_diagnostics(p)
    assert p.equals(before) and math.isnan(p['adjusted_close'][1])
    assert not d.filter((pl.col('field')=='volume')&(pl.col('original_value')=='0')).height
    assert d.filter(pl.col('reason')=='outside_reported_low_high_requires_evidence').height==1
    assert s['adjusted_close_invalid'][0]==2 and s['adjusted_close_valid'][0]==1
    assert OPTIONS['repair'] is False


def test_yahoo_legitimate_jump_is_not_repaired():
    c=chart();q=c['indicators']['quote'][0]
    for k in ['open','high','low','close']:q[k]=[10.,1000.,5.]
    c['indicators']['adjclose']=[{'adjclose':[10.,1000.,5.]}]
    p,_=normalize_chart(c,'TEST.SA',date(2023,5,2),date(2023,5,4))
    d,_=price_diagnostics(p)
    assert not d.filter(pl.col('classification')!='absence').height
    assert p['close'].to_list()==[10.,1000.,5.]


def test_old_yahoo_snapshot_export_cli_ui_idempotent(tmp_path,monkeypatch,capsys):
    from hashlib import sha256
    from marketdata.cli import main
    from streamlit.testing.v1 import AppTest
    p,e=normalize_chart(chart(),'TEST.SA',date(2023,5,2),date(2023,5,4))
    root=tmp_path/'legacy';root.mkdir()
    tables={'prices':p,'events':e,'coverage':pl.DataFrame({'provider_symbol':['TEST.SA'],'status':['observed_completeness_unknown'],'rows':[3]})}
    manifest={'query':{'source':'yahoo'},'query_id':'legacy','table_hashes':{},'counts':{k:v.height for k,v in tables.items()}}
    for name,frame in tables.items():
        frame.write_parquet(root/f'{name}.parquet');manifest['table_hashes'][name]=sha256((root/f'{name}.parquet').read_bytes()).hexdigest()
    (root/'manifest.json').write_text(json.dumps(manifest))
    original={x.name:x.read_bytes() for x in root.iterdir()}
    a=ExtractionBundle.load(root);b=ExtractionBundle.load(root)
    assert a.tables['prices'].equals(p) and a.tables['price_diagnostics'].equals(b.tables['price_diagnostics'])
    output=tmp_path/'export.zip';monkeypatch.setattr('sys.argv',['marketdata','export-snapshot',str(root),str(output)])
    main()
    assert json.loads(capsys.readouterr().out)['counts']['price_diagnostics']==a.tables['price_diagnostics'].height
    with zipfile.ZipFile(output) as z:
        assert 'price_diagnostics.parquet' in z.namelist()
        assert pl.read_parquet(io.BytesIO(z.read('prices.parquet'))).equals(p)
        reloaded=tmp_path/'reloaded';z.extractall(reloaded)
    assert ExtractionBundle.load(reloaded).tables['prices'].equals(p)
    at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'ui/app.py')).run()
    at.switch_page('app_pages/0_extrair.py').run()  # the default page is now Entrega atual
    at.radio(key='extract_mode').set_value('Snapshot local').run()
    at.text_input(key='extract_snapshot_path').set_value(str(root)).run();at.button[0].click().run()
    assert not at.exception
    assert at.session_state['extract_local'][1].tables['price_diagnostics'].equals(a.tables['price_diagnostics'])
    assert original=={x.name:x.read_bytes() for x in root.iterdir()}
