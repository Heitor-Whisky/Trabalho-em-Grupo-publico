"""Read-only verification of saved Excel against its complete source matrix."""
from pathlib import Path
import json,math,datetime
import openpyxl

OUT=Path('data/exports/mestrado_20260916_200025/painel_corrigido_v2')

def main():
    expected=json.loads((OUT/'excel_data.json').read_text(encoding='utf8'))
    book=openpyxl.load_workbook(OUT/'PAINEL_MESTRADO_CORRIGIDO.xlsx',read_only=True,data_only=False)
    result=[];cells=0
    for data in expected:
        ws=book[data['name']];rows=ws.iter_rows();heads=next(rows)
        assert [c.value for c in heads]==data['columns']
        count=0;nulls=0
        for row,values in zip(rows,data['rows'],strict=True):
            count+=1
            for i,(cell,value) in enumerate(zip(row,values,strict=True)):
                actual=cell.value;cells+=1
                assert cell.data_type not in {'f','e'},(data['name'],cell.coordinate,actual)
                if data['name']=='Painel' and actual is not None and data['formats'][i] not in {None,'General'}:
                    assert cell.number_format==data['formats'][i],(cell.coordinate,cell.number_format,data['formats'][i])
                if value is None or value=='':assert actual is None,(data['name'],cell.coordinate,actual);nulls+=1
                elif 'yyyy' in (data['formats'][i] or '') and isinstance(value,str) and len(value)>=10:
                    assert isinstance(actual,(datetime.date,datetime.datetime)) and actual.isoformat()[:10]==value[:10],(cell.coordinate,actual,value)
                elif isinstance(value,bool):assert type(actual) is bool and actual==value
                elif isinstance(value,(int,float)):assert isinstance(actual,(int,float)) and math.isclose(actual,value,rel_tol=1e-14,abs_tol=1e-8),(cell.coordinate,actual,value)
                else:assert actual==value,(data['name'],cell.coordinate,actual,value)
        assert count==len(data['rows'])
        result.append({'sheet':data['name'],'rows':count,'columns':len(data['columns']),'nulls_preserved':nulls})
    book.close()
    (OUT/'validacao_excel.json').write_text(json.dumps({'passed':True,'cells_checked':cells,'all_values_match':True,'formula_error_cells':0,'visual_review':'Rendered bounded ranges of every sheet; not every cell visually reviewed','sheets':result},ensure_ascii=False,indent=2),encoding='utf8')
    print('Saved Excel verified:',cells,'cells;',len(result),'sheets.')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=OUT)
    OUT=parser.parse_args().output;main()
