"""Bounded visual excerpts read from the SAVED workbook; canonical remains intact."""
from pathlib import Path
from copy import copy
import json
from openpyxl import load_workbook,Workbook
from openpyxl.utils import get_column_letter
O=Path(__file__).resolve().parent;cfg=json.loads((O/'exportacao_documentada.json').read_text('utf8'))
book=load_workbook(cfg['workbook'],read_only=True,data_only=True);out=Workbook();out.remove(out.active)
for spec in cfg['sheets']:
    if spec['name'] not in ['Comece aqui','Painel de Fundamentos','Dicionário','Cobertura por variável','Seleção','Retornos futuros','EBITDA validado e estimado']:continue
    source=book[spec['name']];target=out.create_sheet(spec['name']);n=min(len(spec['columns']),8)
    for row in source.iter_rows(min_row=1,max_row=6,max_col=n):
        for c in row:
            x=target.cell(c.row,c.column,c.value)
            for prop in ['font','fill','border','alignment','number_format','protection']:setattr(x,prop,copy(getattr(c,prop)))
    for i,c in enumerate(spec['columns'][:n],1):target.column_dimensions[get_column_letter(i)].width=c.get('width',25)
    target.row_dimensions[1].height=spec.get('header_height',56)
    for i in range(2,7):target.row_dimensions[i].height=spec.get('row_height',65) if spec.get('wrap') else 20
    target.freeze_panes='C2'
source=book['EBITDA validado e estimado'];target=out.create_sheet('Estimativas e valores')
spec=next(s for s in cfg['sheets'] if s['name']=='EBITDA validado e estimado')
indices=[2,3,6,8,10,12,14,16]
for row in source.iter_rows(min_row=1,max_row=6):
    for j,i in enumerate(indices,1):
        c=row[i];x=target.cell(c.row,j,c.value)
        for prop in ['font','fill','border','alignment','number_format','protection']:setattr(x,prop,copy(getattr(c,prop)))
for j,i in enumerate(indices,1):target.column_dimensions[get_column_letter(j)].width=spec['columns'][i].get('width',30)
target.row_dimensions[1].height=90
for i in range(2,7):target.row_dimensions[i].height=20
out.save(O/'visual_excerpt.xlsx');book.close()
