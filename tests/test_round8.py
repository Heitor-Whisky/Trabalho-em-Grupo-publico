import csv
import hashlib
import io
import json
from zipfile import ZipFile, ZipInfo

import httpx
import polars as pl
import pytest

from marketdata.services.cotahist_audit import audit, compare_fields, corroborate_sessions
from marketdata.services.cvm_event_catalog import read_archive, query_catalog, obtain_archive
from marketdata.services.structured_events import normalize_table


def cotahist(path, *, price='0000000000100', count=3, duplicate=False, reversed_order=False):
    head = b'00' + b' ' * 243
    row = bytearray(b'0' * 245)
    for a,b,v in [(0,2,'01'),(2,10,'20250102'),(10,12,'02'),(12,24,'TEST3       '),
                  (24,27,'010'),(56,69,price),(230,242,'BRTESTACNOR0')]:
        row[a:b] = v.encode()
    tail = bytearray(b'99' + b' ' * 243); tail[31:42] = f'{count:011d}'.encode()
    rows = [head, bytes(row), *([bytes(row)] if duplicate else []), bytes(tail)]
    if reversed_order: rows = [rows[1], rows[0], rows[-1]]
    with ZipFile(path,'w') as z: z.writestr('COTAHIST.TXT',b'\r\n'.join(rows)+b'\r\n')
    return path


def calendar(path):
    return pl.DataFrame(dict(date=['2025-01-02','2025-01-03'],source_complete=[False,False],
        source_status=['trailer_mismatch']*2,source_sha256=[hashlib.sha256(path.read_bytes()).hexdigest()]*2))


def test_totalization_and_separators(tmp_path):
    p=cotahist(tmp_path/'a.zip',count=1)
    r=audit(p)
    assert r['physical_records']==r['lf_separators']==3
    assert r['delta_vs_details']==0 and r['delta_vs_all']==2
    assert not calendar(p)['source_complete'].any()


def test_padding_only_promotes_matched_dates(tmp_path):
    a=cotahist(tmp_path/'a.zip',count=1)
    b=cotahist(tmp_path/'b.zip',price='          100')
    out,proof=corroborate_sessions(calendar(a),a,b)
    assert out['source_complete'].to_list()==[True,False]
    again,_=corroborate_sessions(out,a,b)
    assert out.equals(again) and proof['comparison']['field_differences']=={}


@pytest.mark.parametrize('change',[{'price':'0000000000101'},{'count':1},{'duplicate':True,'count':4},{'reversed_order':True}])
def test_unreliable_control_rejected(tmp_path,change):
    a=cotahist(tmp_path/'a.zip',count=1);b=cotahist(tmp_path/'b.zip',**change)
    with pytest.raises(ValueError):corroborate_sessions(calendar(a),a,b)


def test_blank_is_not_numeric_zero(tmp_path):
    a=cotahist(tmp_path/'a.zip',price='             ')
    b=cotahist(tmp_path/'b.zip',price='0000000000000')
    assert compare_fields(a,b)['field_differences']=={'open':1}


def ipe_bytes(rows=None):
    default=dict(Codigo_CVM='005410',CNPJ_Companhia='00.000.001/0001-00',Data_Referencia='2021-01-01',
       Data_Entrega='2021-01-02',Protocolo_Entrega='000001',Versao='1',Link_Download='https://www.rad.cvm.gov.br/doc',
       Assunto='Proventos',Categoria='Aviso aos Acionistas')
    records=[default|r for r in (rows if rows is not None else [{}])]
    text=io.StringIO(newline='');w=csv.DictWriter(text,fieldnames=default,delimiter=';');w.writeheader();w.writerows(records)
    buf=io.BytesIO()
    with ZipFile(buf,'w') as z:z.writestr(ZipInfo('ipe.csv',date_time=(2021,1,2,0,0,0)),text.getvalue().encode('latin1'))  # fixed time: the same rows give the same bytes
    return buf.getvalue()


def test_identifiers_versions_duplicates_cutoff(tmp_path):
    p=tmp_path/'ipe.zip';p.write_bytes(ipe_bytes([{}, {}, {'Versao':'2','Data_Entrega':'2021-02-01'}]))
    allrows=query_catalog(p,'5410',cnpj='00000001000100')
    assert allrows['exact_duplicates']==1 and len(allrows['documents'])==2
    first=allrows['documents'][0]
    assert first['codigo_cvm_original']=='005410' and first['protocol']=='000001'
    assert len(first['source_rows'])==2 and first['supersedes'] is None
    early=query_catalog(p,'005410',end='2021-01-31')
    assert len(early['documents'])==1 and early['coverage_status']=='partial'


def test_identity_conflict_not_joined_and_empty_not_census(tmp_path):
    p=tmp_path/'ipe.zip';p.write_bytes(ipe_bytes())
    r=query_catalog(p,'5410',cnpj='11111111000111')
    assert not r['documents'] and r['unresolved'][0]['reason']=='official_identifier_conflict'
    r=query_catalog(p,'1111')
    assert not r['documents'] and r['coverage_status']=='partial'


def test_conflicting_same_version_is_not_silently_selected(tmp_path):
    p=tmp_path/'ipe.zip';p.write_bytes(ipe_bytes([{}, {'Assunto':'Valor retificado'}]))
    result=query_catalog(p,'5410')
    assert len(result['documents'])==2 and len(result['unresolved'])==2
    assert all(r['status']=='metadata_conflict' for r in result['documents'])


def test_schema_and_date_validation(tmp_path):
    p=tmp_path/'ipe.zip'
    with ZipFile(p,'w') as z:z.writestr('x.csv','ticker;value\nX3;2')
    with pytest.raises(ValueError,match='colunas'):read_archive(p)
    p.write_bytes(ipe_bytes([{'Data_Entrega':'invalid'}]))
    assert query_catalog(p,'5410')['unresolved'][0]['reason']=='unparseable_date'
    with pytest.raises(ValueError):query_catalog(p,'5410',date_field='ex_date')


def test_cache_idempotence_refresh_versions_and_network_failure(tmp_path):
    calls=[]
    def handler(request):
        calls.append(str(request.url));return httpx.Response(200,content=ipe_bytes())
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        p,m=obtain_archive(2021,tmp_path,client=c)
        p2,m2=obtain_archive(2021,tmp_path,client=c)
        assert p==p2 and len(calls)==1 and m2['cache_reused']
        obtain_archive(2021,tmp_path,client=c,refresh=True)
        assert len(calls)==2 and len(list(tmp_path.glob('*.zip')))==1
    with httpx.Client(transport=httpx.MockTransport(lambda r:httpx.Response(200,content=b'<html>error</html>'))) as c:
        with pytest.raises(RuntimeError):obtain_archive(2022,tmp_path,client=c,attempts=1)
    assert not (tmp_path/'ipe_2022.json').exists() and (tmp_path/'ipe_2022_failure.json').exists()
    p.write_bytes(b'corrupt')
    with pytest.raises(ValueError,match='hash'):obtain_archive(2021,tmp_path)


def test_decimal_preserves_source_precision():
    result=dict(tables=[[['0,123456789123456789']]],url='https://official.example',sha256='a'*64,queried_at='2026-01-01')
    ok,bad=normalize_table(result,0,{'cash_per_unit':0},dict(instrument_id='I',company_id='C',isin='ISIN'))
    assert not bad and ok[0]['cash_per_unit']=='0.123456789123456789'
