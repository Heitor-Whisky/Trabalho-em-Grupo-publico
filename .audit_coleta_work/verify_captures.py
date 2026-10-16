import json
from pathlib import Path
from html.parser import HTMLParser

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables=[]; self.table=None; self.row=None; self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='table': self.table=[]
        elif tag=='tr': self.row=[]
        elif tag in ('th','td'): self.cell=[]
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('th','td') and self.cell is not None:
            self.row.append(' '.join(' '.join(self.cell).split())); self.cell=None
        elif tag=='tr' and self.row is not None:
            self.table.append(self.row); self.row=None
        elif tag=='table' and self.table is not None:
            self.tables.append(self.table); self.table=None

root=Path.cwd()
entries=json.loads((root/'.audit_coleta_work/entries.json').read_text(encoding='utf8'))
original=json.loads((root/'.audit_coleta_work/original_values.json').read_text(encoding='utf8'))
labels={'cfo_ttm':'Caixa Líquido Atividades Operacionais','ebit_ttm':'EBIT -','ebitda_ttm':'EBITDA -','net_income_owners_ttm':'Lucro atribuído a Controladora','net_income_total_ttm':'Lucro Líquido -','revenue_ttm':'Receita Líquida -'}
checked=0
for key,entry in entries.items():
    year=str(next(r[6] for r in original[1:] if str(r[0])==key))
    parser=Tables();parser.feed((root/'data/audits/v10e_20261002/amostra_publica/capturas'/entry['capture']).read_text(encoding='utf8'))
    for var,value in entry['values'].items():
        table=parser.tables[1 if var=='cfo_ttm' else 0]
        idx=table[0].index(year)
        row=next(r for r in table[1:] if r and r[0].startswith(labels[var]))
        expected='-' if value is None else value+' M'
        assert row[idx]==expected,(key,var,year,row[idx],expected)
        checked+=1
print('Verified values and missing-data marks against saved HTML year columns:',checked)
