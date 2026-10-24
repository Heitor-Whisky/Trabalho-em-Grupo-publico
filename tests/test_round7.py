from decimal import Decimal
import json
import polars as pl
import pytest
from marketdata.services.liquidity import LiquidityService, year_before, passes
from marketdata.services.structured_events import import_events, active_events, Tables, normalize_table, collect_html
from marketdata.analytics.event_adjustments import adjust_window
from marketdata.analytics.precision import comparison_bound
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from test_knowledge_quarters import row, docs, M


INST=dict(instrument_id='I',company_id='C',ticker='X3',isin='ISIN',valid_from='2020-01-01',valid_to='2025-12-31',association_status='validated')
def liquidity(unknown=False, duplicates=False):
    sessions=pl.DataFrame({'date':['2023-01-02','2023-01-03','2023-01-04'],'source_complete':[True,not unknown,True]})
    q=pl.DataFrame([dict(instrument_id='I',date='2023-01-02',bdi_code='02',market_type_code='010',volume=100.,trades_count=2),dict(instrument_id='I',date='2023-01-04',bdi_code='02',market_type_code='010',volume=200.,trades_count=4)])
    if duplicates:q=pl.concat([q,q.head(1)])
    return LiquidityService(q,pl.DataFrame([INST]),sessions,'2022-01-01','2024-12-31',['02'])

def test_liquidity_legitimate_zeros_and_cutoff():
    r=liquidity().measure(INST,'2023-01-04')
    assert r['expected_sessions']==2 and r['total_volume']==100 and r['mean_daily_volume']==50
    assert r['median_daily_volume']==50 and r['max_no_trade_run']==1 and r['sessions_since_last_trade']==1
    assert r['presence']==.5 and r['total_trades']==2
    assert not passes(r,{'minimum_presence':.8})

@pytest.mark.parametrize('unknown,duplicate',[(True,False),(False,True)])
def test_unknown_is_not_zero(unknown,duplicate):
    r=liquidity(unknown,duplicate).measure(INST,'2023-01-04')
    assert not r['calculable'] and r['total_volume'] is None and r['presence'] is None

def test_partial_history_not_selected_and_leapday():
    assert year_before('2024-02-29')=='2023-02-28'
    inst=INST|{'valid_from':'2023-01-01'}
    assert not liquidity().measure(inst,'2023-01-04')['calculable']
    assert liquidity().measure(inst,'2023-01-04',True)['calculable']

def test_outside_life_and_calendar():
    assert not liquidity().measure(INST|{'valid_to':'2022-12-31'},'2023-01-04')['calculable']
    assert not liquidity().measure(INST,'2022-01-04')['calculable']

def test_representative_no_future_and_fixed():
    obs=pl.DataFrame([dict(company_id='C',reference_date='2022-12-31',knowledge_date='2023-01-04')])
    c,s=liquidity().select(obs,{})
    assert s['instrument_id'][0]=='I' and c['total_volume'][0]==100
    assert s.height==obs.height

def event(**kw):
    return dict(event_id='E',version=1,instrument_id='I',company_id='C',isin='ISIN',type='split',status='confirmed',
        source_url='https://official.example/doc',source_sha256='a'*64,collection_mode='documentary_import',
        ex_date='2023-01-03',quantity_ratio='2',ratio_orientation='new_per_old')|kw

def quotes(values=(100.,50.,51.)):
    return pl.DataFrame({'instrument_id':['I']*3,'date':['2023-01-02','2023-01-03','2023-01-04'],
        'close_per_unit':values,'price_basis':['raw_unadjusted']*3,'volume':[1000.]*3,'trades_count':[10]*3})

def test_split_direction_volume_and_index():
    q=quotes();r,status=adjust_window(q,[event()],'I',expected_sessions=q['date'].to_list())
    assert r['close_quantity_adjusted'].to_list()==[50,50,51]
    assert r['total_return_index'].to_list()==[100,100,102]
    assert r['volume'].to_list()==q['volume'].to_list() and status['status']=='experimental_incomplete'

def test_simultaneous_cash_new_shares_no_double_count():
    e=event(event_id='D',type='dividend',cash_per_unit='1',cash_basis='new_share',cash_convention='gross',currency='BRL')
    q=quotes();r,_=adjust_window(q,[event(),e],'I',expected_sessions=q['date'].to_list())
    assert r['total_return_index'][1]==102 and r['cash_per_old_share'][1]==2

def test_gross_jcp_and_net_requires_document():
    e=event(type='jcp',cash_per_unit='2',cash_basis='old_share',cash_convention='gross',currency='BRL')
    q=quotes((100.,98.,99.));r,_=adjust_window(q,[e],'I',expected_sessions=q['date'].to_list())
    assert r['total_return_index'][1]==100
    with pytest.raises(ValueError):adjust_window(q,[e],'I',convention='net')

@pytest.mark.parametrize('factor',['0','-1','NaN','Infinity'])
def test_invalid_factor(factor):
    with pytest.raises(ValueError):adjust_window(quotes(),[event(quantity_ratio=factor)],'I')

def test_reverse_split():
    q=quotes((10.,100.,101.));r,_=adjust_window(q,[event(type='reverse_split',quantity_ratio='.1')],'I',expected_sessions=q['date'].to_list())
    assert r['close_quantity_adjusted'][0]==100 and r['total_return_index'][1]==100

@pytest.mark.parametrize('change',[{'type':'conversion'},{'ex_date':None},{'ex_date':'2023-01-03'}])
def test_unsupported_or_missing_quote_blocks_complete(change):
    q=quotes().filter(pl.col('date')!='2023-01-03')
    r,s=adjust_window(q,[event(**change)],'I',expected_sessions=['2023-01-02','2023-01-03','2023-01-04'])
    assert s['status']!='complete' and r['total_return_index'].null_count()==r.height

def test_event_idempotence_revision_and_conflict():
    one=event();two=event(version=2,supersedes_version=1,quantity_ratio='3')
    records=import_events([one,one,two],[INST]);assert len(records)==2 and active_events(records)[0]['quantity_ratio']=='3'
    with pytest.raises(ValueError):import_events([one,event(quantity_ratio='4')],[INST])
    with pytest.raises(ValueError):import_events([two],[INST])
    with pytest.raises(ValueError):import_events([event(isin='OTHER')],[INST])

def test_duplicate_economic_event_and_adjusted_input_rejected():
    with pytest.raises(ValueError):adjust_window(quotes(),[event(),event(event_id='OTHER')],'I')
    with pytest.raises(ValueError):adjust_window(quotes().with_columns(pl.lit('cash_adjusted').alias('price_basis')),[],'I')

def test_automatic_table_keeps_missing_ex_and_rejects_bad_row():
    parser=Tables();parser.feed('<table><tr><th>Date</th><th>Value</th></tr><tr><td>02/01/2023</td><td>1,20</td></tr></table>')
    collection=dict(tables=parser.tables,url='https://official',sha256='a'*64,queried_at='today')
    rows,rejected=normalize_table(collection,0,{'record_date':0,'cash_per_unit':1},INST)
    assert len(rows)==1 and len(rejected)==1 and not rows[0].get('ex_date')
    assert rows[0]['collection_mode']=='automatic_html_table'

def test_documented_precision_not_scale():
    cells=[Cell(Decimal(v),origins={str(i)}) for i,v in enumerate([21000,30000,10000])]
    assert comparison_bound(cells,{},'2023-12-31')[0] is None
    evidence={str(i):dict(quantum_brl='1000',rounding='nearest',source_url='https://official',source_sha256='a'*64,available_date='2023-01-01') for i in range(3)}
    assert comparison_bound(cells,evidence,'2023-12-31')[0]==1500
    evidence['0']['available_date']='2024-01-01'
    assert comparison_bound(cells,evidence,'2023-12-31')[0] is None

@pytest.mark.parametrize('direct,expected',[(21000,21000),(22000,None)])
def test_precision_engine_preserves_direct_or_null(direct,expected):
    rows=[row('2023-03-31','2023-01-01',10000),row('2023-06-30','2023-01-01',30000),row('2023-06-30','2023-04-01',direct)]
    rows.append(row('2023-03-31','2023-01-01',10000,ref='2023-06-30'))
    evidence={r['canonical_id']:dict(quantum_brl='1000',rounding='nearest',source_url='https://official',source_sha256='a'*64,available_date='2023-01-01') for r in rows}
    documents=docs(rows);e=KnowledgeQuarters(rows,documents,documents[-1],precision_evidence=evidence)
    result=e.quarter(M,'2023-06-30');assert result.value==expected
    assert result.calculation['tolerance']=='1500'


def test_cli_ui_same_small_bundle(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    from marketdata.services.market_tools import calculate_liquidity
    bundle=tmp_path/'bundle';bundle.mkdir()
    inst=pl.DataFrame([INST]);inst.write_parquet(bundle/'instruments.parquet')
    obs=pl.DataFrame([dict(company_id='C',reference_date='2022-12-31',knowledge_date='2023-01-04')]);obs.write_parquet(bundle/'observations.parquet')
    sessions=pl.DataFrame({'date':['2023-01-02','2023-01-03'],'source_complete':[True,True]});sessions.write_parquet(bundle/'calendar.parquet')
    pl.DataFrame([dict(instrument_id='I',date='2023-01-02',bdi_code='02',market_type_code='010',volume=100.,trades_count=2)]).write_parquet(bundle/'raw_quotes.parquet')
    (bundle/'market_bundle.json').write_text(json.dumps(dict(coverage_start='2022-01-01',coverage_end='2024-12-31',allowed_bdi=['02'])))
    monkeypatch.setenv('MARKETDATA_MARKET_BUNDLE',str(bundle))
    from pathlib import Path
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'ui/app_pages/8_liquidez_eventos.py')).run(timeout=20)
    assert not app.exception
    app.button[0].click().run(timeout=20);assert not app.exception
    expected=calculate_liquidity(bundle,{},['C'])[1].to_pandas()
    assert app.dataframe[0].value['instrument_id'].tolist()==expected['instrument_id'].tolist()


def test_network_failure_does_not_promote_file(tmp_path,monkeypatch):
    import httpx
    class Client:
        def __init__(self,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,url):raise httpx.ConnectError('synthetic network outage')
    monkeypatch.setattr(httpx,'Client',Client)
    destination=tmp_path/'download.html'
    with pytest.raises(RuntimeError):collect_html('https://official',destination,attempts=1)
    assert not destination.exists()


@pytest.mark.parametrize('bad_count',[False,True])
def test_exchange_calendar_requires_complete_archive(tmp_path,bad_count):
    from zipfile import ZipFile
    from marketdata.services.trading_calendar import observed_calendar
    def line(kind,day='20230102'):
        data=bytearray(b' '*245);data[:2]=kind;data[2:10]=day.encode();data[24:27]=b'010';return data
    header=line(b'00');record=line(b'01');trailer=line(b'99');trailer[31:42]=f'{4 if bad_count else 3:011}'.encode()
    path=tmp_path/'annual.zip'
    with ZipFile(path,'w') as archive:archive.writestr('COTAHIST.TXT',b'\r\n'.join([header,record,trailer]))
    if bad_count:
        with pytest.raises(ValueError):observed_calendar(path)
        partial=observed_calendar(path,strict_trailer=False)
        assert not partial['source_complete'][0]
    else:
        frame=observed_calendar(path);assert frame['date'].to_list()==['2023-01-02'] and frame['source_complete'][0]


def test_daily_states_and_null_outside_life():
    frame=liquidity().daily_status(INST|{'valid_from':'2023-01-03'})
    assert frame['status'].to_list()==['outside_known_interval','no_trade_source_covered','traded']
    assert frame['volume'].to_list()==[None,0,200]
