"""Reopen the delivered workbook and compare every populated/blank cell to its source."""
import argparse,json,math,sys
from datetime import date,datetime
from pathlib import Path
import openpyxl
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.exporting.documented import build_payload
from marketdata.utils.files import compute_file_sha256


def verify(config):
    cfg,payload,sources=build_payload(config)
    output=config.parent/cfg['workbook']
    book=openpyxl.load_workbook(output,read_only=True,data_only=False)
    assert book.sheetnames==[s['name'] for s in payload['sheets']]
    checks=[]
    for spec in payload['sheets']:
        sheet=book[spec['name']]
        # OOXML dimension is optional; strict row iteration below checks actual extent.
        if sheet.max_row is not None: assert sheet.max_row==len(spec['rows'])+1
        if sheet.max_column is not None: assert sheet.max_column==len(spec['columns'])
        iterator=sheet.iter_rows();header=next(iterator)
        assert [c.value for c in header]==spec['columns']
        nnull=numeric=dates=0;max_error=0.
        for row,source in zip(iterator,spec['rows'],strict=True):
            for i,(cell,want) in enumerate(zip(row,source,strict=True)):
                got=cell.value
                if want is None:
                    assert got is None,(spec['name'],cell.coordinate,got);nnull+=1
                elif isinstance(want,bool):assert got==want and isinstance(got,bool)
                elif isinstance(want,(int,float)):
                    assert isinstance(got,(int,float)),(spec['name'],cell.coordinate,type(got))
                    # Excel serializes IEEE numbers to its numeric precision;
                    # no deliberate rounding or conversion to text is allowed.
                    err=abs(got-want);max_error=max(max_error,err)
                    assert math.isclose(got,want,rel_tol=1e-14,abs_tol=1e-12),(spec['name'],cell.coordinate,got,want)
                    numeric+=1
                elif 'yyyy' in spec['formats'][i]:
                    assert isinstance(got,(date,datetime)),(spec['name'],cell.coordinate,got)
                    assert got.isoformat()[:10]==want[:10];dates+=1
                else:
                    assert got==want or (want=='' and got is None),(spec['name'],cell.coordinate,str(got)[:100],str(want)[:100])
                if want is not None:
                    assert cell.number_format==spec['formats'][i],(spec['name'],cell.coordinate,cell.number_format,spec['formats'][i])
                assert cell.data_type!='f','No alternate Excel formulas should replace canonical results'
        checks.append({'sheet':spec['name'],'rows':len(spec['rows']),'columns':len(spec['columns']),
            'null_cells':nnull,'numeric_cells':numeric,'date_cells':dates,'max_numeric_serialization_error':max_error})
    book.close()
    # Read only workbook XML to verify panes/table filters without loading millions of cells again.
    import zipfile,xml.etree.ElementTree as ET
    ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    panes=[]
    with zipfile.ZipFile(output) as z:
        for n,spec in enumerate(payload['sheets'],1):
            root=ET.fromstring(z.read(f'xl/worksheets/sheet{n}.xml'))
            pane=root.find('s:sheetViews/s:sheetView/s:pane',ns)
            if spec.get('freeze_rows',1):assert pane is not None and float(pane.attrib.get('ySplit',0))==1
            if spec.get('freeze_columns'):assert float(pane.attrib.get('xSplit',0))==spec['freeze_columns']
            assert root.find('s:mergeCells',ns) is None
            if spec.get('table',True) and spec['rows']:assert root.find('s:tableParts',ns) is not None
            panes.append({'sheet':spec['name'],'pane':pane.attrib if pane is not None else None})
        tablefiles=[x for x in z.namelist() if x.startswith('xl/tables/') and x.endswith('.xml')]
        for name in tablefiles:assert ET.fromstring(z.read(name)).find('s:autoFilter',ns) is not None
    report={'workbook_hash':compute_file_sha256(output),'sources':sources,'sheets':checks,'panes':panes,
        'validation':'All source values and nulls reopened; numeric serialization compared at 1e-14 relative tolerance, not rounded on export',
        'tables_with_filters':len(tablefiles)}
    (output.parent/'validacao_excel.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(json.dumps({'sheets':len(checks),'rows':sum(c['rows'] for c in checks),'cells':sum(c['rows']*c['columns'] for c in checks)},ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('config',type=Path);verify(p.parse_args().config)

