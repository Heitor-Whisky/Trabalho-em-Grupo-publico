"""Preserve original XLSX parts, inserting only artifact-authored collection cells."""
import copy
import sys
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
import openpyxl

root=Path.cwd()
target=root/'data/audits/v10e_20261002/amostra_publica/coleta.xlsx'
stage=root/'.audit_coleta_work/coleta_staged.xlsx'
entries=json.loads((root/'.audit_coleta_work/entries.json').read_text(encoding='utf8'))
before=openpyxl.load_workbook(target)
authored=openpyxl.load_workbook(stage)
ws=before['coleta']; new=authored['coleta']
ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
ET.register_namespace('',ns)
with ZipFile(target) as z:
    parts={i.filename:(i,z.read(i.filename)) for i in z.infolist()}
xml=ET.fromstring(parts['xl/worksheets/sheet1.xml'][1])
changed=[]
for row in xml.find('{%s}sheetData'%ns):
    rn=int(row.attrib['r'])
    if rn==1 or str(ws.cell(rn,1).value) not in entries: continue
    if '--batch2' in sys.argv and not 11 <= int(ws.cell(rn,1).value) <= 20: continue
    if '--batch3' in sys.argv and not 21 <= int(ws.cell(rn,1).value) <= 30: continue
    if ws.cell(rn,8).value not in entries[str(ws.cell(rn,1).value)]['values']: continue
    for col in range(12,19):
        coord=ws.cell(rn,col).coordinate
        v=new[coord].value or None
        existing=next((c for c in row if c.attrib.get('r')==coord),None)
        if existing is not None: row.remove(existing)
        c=ET.Element('{%s}c'%ns,{'r':coord,'t':'inlineStr'})
        if existing is not None and 's' in existing.attrib: c.set('s',existing.attrib['s'])
        if v is not None:
            is_=ET.SubElement(c,'{%s}is'%ns)
            ET.SubElement(is_,'{%s}t'%ns).text=str(v)
        else:
            c.attrib.pop('t',None)
        row.append(c)
        changed.append(coord)
tmp=root/'.audit_coleta_work/coleta_preserved.xlsx'
with ZipFile(tmp,'w',ZIP_DEFLATED) as z:
    for name,(info,data) in parts.items():
        z.writestr(info,ET.tostring(xml,encoding='utf-8') if name=='xl/worksheets/sheet1.xml' else data)
check=openpyxl.load_workbook(tmp)
assert check.sheetnames==before.sheetnames
allowed=set(changed)
for row in ws:
    for cell in row:
        got=check['coleta'][cell.coordinate]
        assert got._style==cell._style,(cell.coordinate,'style changed')
        assert got.value==((new[cell.coordinate].value or None) if cell.coordinate in allowed else cell.value),(cell.coordinate,'value changed')
backup=root/'.audit_coleta_work/coleta_original.xlsx'
if not backup.exists(): backup.write_bytes(target.read_bytes())
target.write_bytes(tmp.read_bytes())
print('Verified and saved:',len(changed),'collection cells;',len(changed)//7,'records. All other values and formatting preserved.')
