"""Reopen every saved sheet; compare all rows, values, nulls, types and formats."""
from pathlib import Path
import json,math,datetime,zipfile,xml.etree.ElementTree as ET
import openpyxl
import polars as pl
O=Path(__file__).resolve().parent
def main():
    cfg=json.loads((O/'exportacao_documentada.json').read_text('utf8'));path=Path(cfg['workbook'])
    book=openpyxl.load_workbook(path,read_only=True,data_only=False);checks=[];previews=[]
    for spec in cfg['sheets']:
        source=O/spec['source'];frame=pl.read_parquet(source) if source.suffix=='.parquet' else pl.DataFrame(json.loads(source.read_text('utf8')),infer_schema_length=None)
        frame=frame.select([c['field'] for c in spec['columns']]);sheet=book[spec['name']];rows=sheet.iter_rows();head=next(rows)
        assert [c.value for c in head]==[c['label'] for c in spec['columns']]
        count=0;nulls=0;negatives=0;preview=[]
        for row,expected in zip(rows,frame.iter_rows(),strict=True):
            count+=1
            for n,(cell,want) in enumerate(zip(row,expected,strict=True)):
                value=cell.value;fmt=spec['columns'][n].get('format','General')
                if want is None:
                    assert value is None,(spec['name'],count,n,'null changed');nulls+=1;continue
                if isinstance(want,(list,dict)):want=json.dumps(want,ensure_ascii=False)
                if hasattr(want,'isoformat'):want=want.isoformat()
                if 'yyyy' in fmt and isinstance(want,str):
                    assert isinstance(value,(datetime.date,datetime.datetime)),(spec['name'],count,n,type(value));assert value.isoformat()[:10]==want[:10]
                elif isinstance(want,bool):assert value is want
                elif isinstance(want,(int,float)):
                    assert isinstance(value,(int,float)) and not isinstance(value,bool)
                    assert math.isclose(value,want,rel_tol=2e-15,abs_tol=1e-12),(spec['name'],count,n,value,want)
                    if value<0:negatives+=1
                else:assert value==want or (want=='' and value is None),(spec['name'],count,n,value,want)
                assert cell.number_format==fmt,(spec['name'],count,n,cell.number_format,fmt)
            if count<=5:preview.append([c.value.isoformat()[:10] if isinstance(c.value,(datetime.date,datetime.datetime)) else c.value for c in row[:8]])
        assert count==frame.height
        checks.append(dict(sheet=spec['name'],rows=count,columns=frame.width,nulls_preserved=nulls,negatives_preserved=negatives,all_values_and_formats_checked=True))
        previews.append(dict(name=spec['name'],header=[c.value for c in head[:8]],rows=preview,widths=[c.get('width',25) for c in spec['columns'][:8]],wrap=spec.get('wrap',False),row_height=spec.get('row_height',20)))
        print(spec['name'],count,flush=True)
    book.close()
    with zipfile.ZipFile(path) as z:
        ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        for i,spec in enumerate(cfg['sheets'],1):
            tree=ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'))
            pane=tree.find('s:sheetViews/s:sheetView/s:pane',ns);assert pane is not None and pane.get('ySplit')=='1'
            if spec.get('table',True):assert tree.find('s:tableParts',ns) is not None
    (O/'excel_verified.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False),encoding='utf8')
    (O/'excel_preview_data.json').write_text(json.dumps(previews,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':main()
