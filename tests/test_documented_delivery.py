import json
from pathlib import Path
import polars as pl
import pytest
from marketdata.exporting.documented import build_payload
from marketdata.services import derived_regeneration as dr


def export_config(tmp_path,rows,columns=None,keys=None):
    pl.DataFrame(rows).write_parquet(tmp_path/'data.parquet')
    cfg={'workbook':'result.xlsx','sheets':[{'name':'Dados','source':'data.parquet',
        'columns':columns or [{'field':'id','label':'Identificador'},{'field':'value','label':'Valor'}], 'keys':keys or ['id']}]}
    path=tmp_path/'export.json';path.write_text(json.dumps(cfg));return path


def test_payload_preserves_ids_null_zero_negative_and_precision(tmp_path):
    path=export_config(tmp_path,{'id':['0001','0002','0003','0004'],'value':[None,0.,-42.5,1.23456789012345]})
    _,p,_=build_payload(path)
    assert p['sheets'][0]['rows']==[['0001',None],['0002',0.],['0003',-42.5],['0004',1.23456789012345]]


def test_export_rejects_duplicate_keys_labels_and_nonfinite(tmp_path):
    path=export_config(tmp_path,{'id':['A','A'],'value':[1.,2.]})
    with pytest.raises(ValueError,match='Duplicate delivery'):build_payload(path)
    path=export_config(tmp_path,{'id':['A'],'value':[1.]},[{'field':'id','label':'Same'},{'field':'value','label':'Same'}])
    with pytest.raises(ValueError,match='unique'):build_payload(path)
    path=export_config(tmp_path,{'id':['A'],'value':[float('nan')]})
    with pytest.raises(ValueError,match='Non-finite'):build_payload(path)


def test_reported_decimals_export_as_numbers_without_null_or_sign_changes(tmp_path):
    from decimal import Decimal
    path=export_config(tmp_path,{'id':['0001','0002','0003','0004'],
        'value':[Decimal('123456789.2500000000'),Decimal('-42.5000000000'),Decimal('0'),None]})
    _,payload,_=build_payload(path)
    assert payload['sheets'][0]['rows']==[['0001',123456789.25],['0002',-42.5],['0003',0.0],['0004',None]]
    assert json.loads(json.dumps(payload))['sheets'][0]['rows']==payload['sheets'][0]['rows']
    assert pl.read_parquet(tmp_path/'data.parquet')['value'][0]==Decimal('123456789.25')


def test_decimal_precision_loss_is_rejected_instead_of_hidden(tmp_path):
    from decimal import Decimal
    path=export_config(tmp_path,{'id':['0001'],'value':[Decimal('1.234567890123456789')]})
    with pytest.raises(ValueError,match='numeric export precision'):build_payload(path)


def test_documented_export_memory_limit_is_explicit_and_bounded(tmp_path):
    path=export_config(tmp_path,{'id':['0001'],'value':[1.]})
    cfg=json.loads(path.read_text());cfg['node_heap_mb']=12288;path.write_text(json.dumps(cfg))
    assert build_payload(path)[0]['node_heap_mb']==12288
    for invalid in [True,'12288',0,65536]:
        cfg['node_heap_mb']=invalid;path.write_text(json.dumps(cfg))
        with pytest.raises(ValueError,match='node_heap_mb'):build_payload(path)


def test_explicit_portable_streaming_preserves_values_formats_and_filters(tmp_path, monkeypatch):
    from marketdata.exporting.documented import export_documented
    from openpyxl import load_workbook
    columns=[{'field':'id','label':'Código','format':'@'}, {'field':'value','label':'Valor','format':'#,##0.00'}]
    path=export_config(tmp_path,{'id':['001','002','003'],'value':[None,0.,-1.25]},columns)
    cfg=json.loads(path.read_text());cfg['engine']='portable';path.write_text(json.dumps(cfg))
    def forbidden_probe(*args, **kwargs):
        raise PermissionError('Node is inaccessible; portable mode must not probe it')
    monkeypatch.setattr('marketdata.exporting.documented.subprocess.run',forbidden_probe)
    manifest=export_documented(path,node='nonexistent-node-executable')
    assert manifest['engine']=='openpyxl streaming (explicit portable mode)'
    wb=load_workbook(tmp_path/'result.xlsx');ws=wb['Dados']
    assert list(ws.values)==[('Código','Valor'),('001',None),('002',0),('003',-1.25)]
    assert ws['A2'].data_type=='s' and ws['B4'].number_format=='#,##0.00'
    assert ws.freeze_panes=='A2' and ws.tables['Delivery1'].autoFilter.ref=='A1:B4'
    wb.close()


def test_export_does_not_truncate_large_text(tmp_path):
    path=export_config(tmp_path,{'id':['A'],'value':['x'*32768]})
    with pytest.raises(ValueError,match='text limit'):build_payload(path)


def test_literal_text_serialization_preserves_identifiers_and_numeric_values(tmp_path):
    import zipfile,xml.etree.ElementTree as ET
    from marketdata.exporting.documented import restore_literal_text
    path=tmp_path/'types.xlsx'
    xml='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><v>0</v></c><c r="B1"><v>0</v></c></row><row r="2"><c r="A2" s="1"><v>94</v></c><c r="B2" s="2"><v>0.123456789</v></c></row></sheetData></worksheet>'
    with zipfile.ZipFile(path,'w') as z:z.writestr('xl/worksheets/sheet1.xml',xml)
    payload={'sheets':[{'columns':['Code','Value'],'rows':[['000094',0.123456789]],'formats':['@','0.00%']}]}
    restore_literal_text(path,payload)
    with zipfile.ZipFile(path) as z:root=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    cells={c.attrib['r']:c for c in root.findall('.//s:c',ns)}
    assert cells['A2'].attrib['t']=='inlineStr' and cells['A2'].find('s:is/s:t',ns).text=='000094'
    assert cells['B2'].find('s:v',ns).text=='0.123456789' and cells['B2'].attrib['s']=='2'


def test_full_scope_resume_and_fresh_preservation(tmp_path,monkeypatch):
    calls=[]
    class Engine:
        def __init__(self,path):
            self.cfg=json.loads(Path(path).read_text(encoding='utf-8'));self.preserved=self.cfg.get('preserve_from')
            if self.preserved:assert Path(self.preserved).is_file() and 'candidate' in self.preserved
        def observations(self,docs):return docs
        def transform(self,rows,docs,obs):
            calls.append((self.cfg['variable'],obs['company_id']))
            return [{**obs,'variable':self.cfg['variable'],'value':None if obs['company_id']=='B' else 7.,'status':'test','reasons':[]}]
    monkeypatch.setattr(dr,'ENGINES',{'fake':Engine})
    selection=tmp_path/'companies.parquet';pl.DataFrame({'company_id':['A','B']}).write_parquet(selection)
    docs=tmp_path/'docs.parquet';pl.DataFrame({'company_id':['A','B'],'reference_date':['2023-12-31']*2,
        'knowledge_date':['2024-03-01']*2,'observation_document':['D1','D2'],'consolidated':[True]*2}).write_parquet(docs)
    accounts=tmp_path/'accounts.parquet';pl.DataFrame({'company_id':['A','B']}).write_parquet(accounts)
    stages=[]
    for name in ['basic','legacy','current']:
        c=tmp_path/(name+'.json');settings={'variable':name}
        if name=='current':settings.update(preserve_variables=['legacy'],preserve_from='INVALID_OLD_PATH')
        c.write_text(json.dumps(settings));stages.append({'name':name,'engine':'fake','config':str(c),'accounts':str(accounts),**({'preserve_stage':'legacy'} if name=='current' else {})})
    cfg={'output':str(tmp_path/'candidate'),'selection':str(selection),'documents':str(docs),'stages':stages,
        'integration':{'current':'current','additional':{'baseline':'basic'}}}
    path=tmp_path/'run.json';path.write_text(json.dumps(cfg))
    first=dr.regenerate(path);assert len(calls)==6 and all(s['recomputed']==2 for s in first['stages'])
    second=dr.regenerate(path);assert len(calls)==6 and all(s['reused']==2 for s in second['stages'])
    from marketdata.analytics.comparability_policy import DEFAULT
    policy=tmp_path/'experimental_policy.json'
    policy.write_text(json.dumps(DEFAULT|{'id':'B','version':'test','mode':'continuity_hypothesis'}))
    with pytest.raises(ValueError,match='inputs/code changed'):dr.regenerate(path,policy)
    assert len(calls)==6  # Never resume A checkpoints as B.
    # Content corruption invalidates only that company checkpoint.
    (tmp_path/'candidate/basic/companies/A.parquet').write_bytes(b'incomplete')
    dr.regenerate(path);assert len(calls)==7
    accounts.write_bytes(b'changed input')
    with pytest.raises(ValueError,match='inputs/code changed'):dr.regenerate(path)
