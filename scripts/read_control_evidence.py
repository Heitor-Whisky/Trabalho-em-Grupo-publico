"""Read embedded official ITR attachments, retaining original bytes and hashes."""
from pathlib import Path
import zipfile,xml.etree.ElementTree as ET,base64,hashlib,json,io
from pypdf import PdfReader
OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v3/evidencias')
records=[]
for seq in ['109865','107648','106749']:
    with zipfile.ZipFile(OUT/(seq+'.download')) as z:
        name=next(n for n in z.namelist() if n.lower().endswith(('.xml','.itr')) and not n.startswith('Formulario'))
        body=z.read(name)  # ZipFile verifies CRC of this actual member.
        if body.startswith(b'PK'):
            with zipfile.ZipFile(io.BytesIO(body)) as inner:body=inner.read('AnexoDocumento.xml')
        (OUT/(seq+'.xml')).write_bytes(body)
        tree=ET.fromstring(body)
        for i,node in enumerate(tree.iter('ImagemObjetoArquivoPdf')):
            blob=base64.b64decode(node.text);path=OUT/f'{seq}_anexo{i}.pdf';path.write_bytes(blob)
            pdf=PdfReader(io.BytesIO(blob));pages=[]
            for n,page in enumerate(pdf.pages,1):pages.append(f'\n--- PAGE {n} ---\n'+page.extract_text())
            path.with_suffix('.txt').write_text(''.join(pages),encoding='utf8')
            records.append({'document_id':seq,'pdf':str(path),'sha256':hashlib.sha256(blob).hexdigest(),'pages':len(pages),'zip_xml_member':name,'member_crc_verified':True})
(OUT/'pdf_manifest.json').write_text(json.dumps(records,indent=2),encoding='utf8')
print(records)
