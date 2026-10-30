"""Export configured local tables and metadata using the optional Artifact Tool runtime."""
import argparse
import json
import math
from decimal import Decimal
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET

import polars as pl
from marketdata.utils.files import compute_file_sha256


def build_payload(config_path):
    config_path = Path(config_path)
    cfg = json.loads(config_path.read_text(encoding='utf8'))
    if cfg.get('engine','auto') not in {'auto','portable'}:
        raise ValueError('Export engine must be auto or portable')
    heap = cfg.get('node_heap_mb', 8192)
    if isinstance(heap, bool) or not isinstance(heap, int) or not 1024 <= heap <= 32768:
        raise ValueError('node_heap_mb must be an integer from 1024 to 32768; choose a limit compatible with available memory')
    base = config_path.parent
    sheets, sources = [], {}
    names = set()
    for spec in cfg['sheets']:
        name = spec['name']
        if name in names or len(name) > 31 or any(c in name for c in '[]:*?/\\'):
            raise ValueError(f'Invalid or duplicate worksheet name: {name}')
        names.add(name)
        if spec['source'] == '@metadata':
            from marketdata.exporting.metadata import load_catalog
            path = (base / cfg['metadata_catalog']).resolve()
            frame = pl.DataFrame(load_catalog(path)['indicators'], infer_schema_length=None)
        else:
            path = (base / spec['source']).resolve()
        if spec['source'] == '@metadata':
            pass
        elif path.suffix == '.parquet':
            frame = pl.read_parquet(path)
        elif path.suffix == '.json':
            frame = pl.DataFrame(json.loads(path.read_text(encoding='utf8')), infer_schema_length=None)
        else:
            raise ValueError('Documented export accepts Parquet or row-oriented JSON')
        columns = spec['columns']
        technical = [c['field'] for c in columns]
        labels = [c['label'] for c in columns]
        if len(set(technical)) != len(technical) or len(set(labels)) != len(labels):
            raise ValueError('Technical fields and friendly labels must be unique per sheet')
        if frame.height + 1 > 1048576 or len(columns) > 16384:
            raise ValueError(f'{name} exceeds Excel limits; use an auxiliary Parquet table')
        frame = frame.select(technical)
        if spec.get('keys') and frame.select(spec['keys']).is_duplicated().any():
            raise ValueError(f'Duplicate delivery key in {name}')
        rows = []
        for record in frame.iter_rows():
            row = []
            for v in record:
                if isinstance(v, Decimal):
                    # JSON/Excel need numeric scalars, while Parquet retains the
                    # exact decimal. Never silently stringify or round a value
                    # that cannot survive this numeric representation.
                    if not v.is_finite():
                        raise ValueError(f'Non-finite decimal requires source diagnostics: {name}')
                    converted = float(v)
                    if not math.isfinite(converted) or Decimal(str(converted)) != v:
                        raise ValueError(f'Decimal exceeds numeric export precision: {name}; retain it in Parquet')
                    v = converted
                if isinstance(v, float) and not math.isfinite(v):
                    raise ValueError(f'Non-finite value requires explicit source diagnostics: {name}')
                if isinstance(v, (list, dict)):
                    v = json.dumps(v, ensure_ascii=False)
                if hasattr(v, 'isoformat'):
                    v = v.isoformat()
                if isinstance(v, str) and len(v) > 32767:
                    raise ValueError(f'Cell exceeds Excel text limit: {name}; move lineage to an auxiliary table')
                row.append(v)
            rows.append(row)
        sheets.append({**spec, 'rows': rows, 'columns': labels,
            'technical': technical, 'formats': [c.get('format', 'General') for c in columns],
            'widths': [c.get('width', 25) for c in columns], 'groups': [c.get('group','') for c in columns]})
        sources[str(path)] = compute_file_sha256(path)
    return cfg, {'sheets': sheets}, sources


def _portable_xlsx(payload, output):
    """Python fallback when the optional Artifact Tool runtime is unavailable."""
    from datetime import datetime
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.table import Table, TableStyleInfo, TableColumn
    from openpyxl.utils import get_column_letter
    book = Workbook(write_only=True)
    body_font=Font(name='Arial',size=10)
    header_font=Font(name='Arial',size=10,bold=True,color='FFFFFF')
    header_fill=PatternFill('solid',fgColor='253D52')
    for n, spec in enumerate(payload['sheets'], 1):
        sheet = book.create_sheet(spec['name'])
        sheet.sheet_view.showGridLines=True
        if spec.get('freeze_rows',1):sheet.freeze_panes=f"{get_column_letter(spec.get('freeze_columns',0)+1)}2"
        for i,width in enumerate(spec['widths'],1):sheet.column_dimensions[get_column_letter(i)].width=width
        sheet.row_dimensions[1].height=spec.get('header_height',56)
        if spec.get('wrap'):
            for rownum in range(2,len(spec['rows'])+2):sheet.row_dimensions[rownum].height=spec.get('row_height',65)
        header=[]
        for label in spec['columns']:
            cell=WriteOnlyCell(sheet,value=label);cell.data_type='s';cell.font=header_font
            cell.fill=header_fill;cell.alignment=Alignment(wrap_text=True,vertical='center');header.append(cell)
        sheet.append(header)
        for source in spec['rows']:
            row=[]
            for i,value in enumerate(source):
                if 'yyyy' in spec['formats'][i] and isinstance(value,str):value=datetime.fromisoformat(value)
                cell=WriteOnlyCell(sheet,value=value)
                if isinstance(value,str):cell.data_type='s'
                cell.font=body_font;cell.number_format=spec['formats'][i]
                if spec.get('wrap'):cell.alignment=Alignment(wrap_text=True,vertical='top')
                row.append(cell)
            sheet.append(row)
        if spec.get('table',True) and spec['rows']:
            table=Table(displayName=f'Delivery{n}',ref=f"A1:{get_column_letter(len(spec['columns']))}{len(spec['rows'])+1}",
                tableColumns=[TableColumn(id=i,name=label) for i,label in enumerate(spec['columns'],1)])
            from openpyxl.worksheet.filters import AutoFilter
            table.autoFilter=AutoFilter(ref=table.ref)
            table.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True)
            sheet.add_table(table)
        print('Wrote portable',spec['name'],len(spec['rows']),flush=True)
    book.save(output)


def restore_literal_text(output, payload):
    """Keep source string types when the rendering runtime infers numbers/dates.

    Narrow OOXML serialization repair: no numeric values, styles, formulas or
    source datasets are recalculated. Data cells are written as literal text.
    """
    namespace='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    ET.register_namespace('',namespace)
    ET.register_namespace('r','http://schemas.openxmlformats.org/officeDocument/2006/relationships')
    tag=lambda name:'{'+namespace+'}'+name
    def column(n):
        text=''
        while n:
            n,rem=divmod(n-1,26);text=chr(65+rem)+text
        return text
    temporary=output.with_suffix('.typed.partial.xlsx')
    corrections=0
    with zipfile.ZipFile(output) as source,zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED) as dest:
        sheet_specs={f'xl/worksheets/sheet{i}.xml':spec for i,spec in enumerate(payload['sheets'],1)}
        for info in source.infolist():
            content=source.read(info.filename)
            if info.filename in sheet_specs:
                spec=sheet_specs[info.filename];root=ET.fromstring(content)
                for row in root.findall(tag('sheetData')+'/'+tag('row')):
                    n=int(row.attrib['r'])
                    values=spec['columns'] if n==1 else spec['rows'][n-2]
                    cells={c.attrib['r']:c for c in row.findall(tag('c'))}
                    for c,value in enumerate(values,1):
                        if not isinstance(value,str) or (n>1 and 'yyyy' in spec['formats'][c-1]):continue
                        cell=cells.get(column(c)+str(n))
                        if cell is None:
                            cell=ET.SubElement(row,tag('c'),{'r':column(c)+str(n)})
                        for child in list(cell):
                            if child.tag in {tag('v'),tag('is'),tag('f')}:cell.remove(child)
                        cell.set('t','inlineStr')
                        text=ET.SubElement(ET.SubElement(cell,tag('is')),tag('t'))
                        text.set('{http://www.w3.org/XML/1998/namespace}space','preserve');text.text=value
                        corrections+=1
                content=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            dest.writestr(info,content)
    temporary.replace(output)
    return corrections


def export_documented(config_path, node='node', modules=None, destination=None):
    config_path = Path(config_path).resolve()
    cfg, payload, sources = build_payload(config_path)
    output = Path(destination).resolve() if destination else (config_path.parent / cfg['workbook']).resolve()
    if str(output) in sources or output == config_path:
        raise ValueError('Workbook must not replace an input')
    if output.exists():
        raise FileExistsError(f'Workbook already exists; choose a new filename: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    source_builder = Path(__file__).with_name('documented.mjs')
    env = dict(os.environ)
    if modules:
        env['NODE_PATH'] = str(Path(modules).resolve())
    artifact_available=False
    if cfg.get('engine','auto') != 'portable':
        try:
            # Resolved from the temporary folder, as documented.mjs will be; NODE_PATH (--modules) reaches both.
            probe=subprocess.run([node,'-e',"require.resolve('@oai/artifact-tool')"],env=env,capture_output=True,cwd=tempfile.gettempdir())
            artifact_available=probe.returncode==0
        except FileNotFoundError:
            artifact_available=False
    if artifact_available and cfg.get('engine','auto') != 'portable':
        with tempfile.TemporaryDirectory(prefix='documented_export_') as work:
            data = Path(work) / 'tables.json'
            data.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding='utf8')
            builder = Path(work) / 'documented.mjs'
            shutil.copyfile(source_builder, builder)
            subprocess.run([node, f"--max-old-space-size={cfg.get('node_heap_mb',8192)}", str(builder), str(data), str(output)], env=env, check=True)
        text_cells=restore_literal_text(output,payload)
        engine='@oai/artifact-tool'
    else:
        _portable_xlsx(payload,output)
        text_cells=0
        engine='openpyxl streaming (explicit portable mode)' if cfg.get('engine')=='portable' else 'openpyxl streaming (optional Artifact Tool runtime unavailable)'
    for path, before in sources.items():
        if compute_file_sha256(Path(path)) != before:
            raise ValueError(f'Input changed during export: {path}')
    manifest = {'sources': sources, 'configuration_hash': compute_file_sha256(config_path),
        'output_hash': compute_file_sha256(output), 'rows': {s['name']: len(s['rows']) for s in payload['sheets']},
        'values': 'canonical service results; no spreadsheet recalculation or imputation',
        'builder_hash': compute_file_sha256(source_builder),'engine':engine,'literal_text_cells_preserved':text_cells}
    output.with_suffix('.manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf8')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--node', default='node')
    parser.add_argument('--modules', help='Optional installed node_modules containing @oai/artifact-tool')
    parser.add_argument('--output',type=Path,help='New workbook path; does not overwrite existing files')
    args = parser.parse_args()
    print(json.dumps(export_documented(args.config, args.node, args.modules, args.output), ensure_ascii=False))


if __name__ == '__main__':
    main()
