"""Bounded acquisition and reading of the document IDs selected for scale review."""
from pathlib import Path
import argparse,json,hashlib,datetime,zipfile,io,time
import xml.etree.ElementTree as ET
import base64

DEFAULT=Path('data/exports/mestrado_20260916_200025/painel_validado_v4')
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=DEFAULT);p.add_argument('--download',action='store_true');p.add_argument('--read',action='store_true');a=p.parse_args()
    folder=a.output/'evidencias';folder.mkdir(parents=True,exist_ok=True)
    if a.download:
        import polars as pl,requests
        tasks=pl.read_parquet(a.output/'documentos_revisao.parquet').filter(pl.col('scale')=='UNIDADE')['document_id'].unique().sort().to_list()
        for seq in tasks:
            dest=folder/(seq+'.download');url=f'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={seq}'
            if dest.exists():print(seq,'cached',flush=True);continue
            record={'url':url,'document_id':seq,'retrieved':datetime.datetime.now(datetime.timezone.utc).isoformat()}
            for attempt in range(2):
                try:
                    r=requests.get(url,timeout=(20,90));r.raise_for_status()
                    if not zipfile.is_zipfile(io.BytesIO(r.content)) and not r.content.startswith(b'%PDF'):raise ValueError('Response is neither ZIP nor PDF')
                    temp=dest.with_suffix('.partial');temp.write_bytes(r.content);temp.replace(dest)
                    record.update(status='downloaded',http_status=r.status_code,headers=dict(r.headers),bytes=len(r.content),sha256=hashlib.sha256(r.content).hexdigest());break
                except Exception as exc:
                    record.update(status='unavailable',error=str(exc),attempt=attempt+1)
                    if attempt==0:time.sleep(2)
            dump(folder/(seq+'.headers.json'),record);print(seq,record['status'],flush=True)
    if a.read:
        from pypdf import PdfReader
        records=[]
        for source in sorted(folder.glob('*.download')):
            seq=source.stem
            try:
                with zipfile.ZipFile(source) as z:
                    names=[n for n in z.namelist() if n.lower().endswith(('.xml','.itr','.dfp')) and not n.startswith('Formulario')]
                    name=names[0];body=z.read(name)
                    if body.startswith(b'PK'):
                        with zipfile.ZipFile(io.BytesIO(body)) as inner:body=inner.read('AnexoDocumento.xml')
                (folder/(seq+'.xml')).write_bytes(body);tree=ET.fromstring(body)
                for i,node in enumerate(tree.iter('ImagemObjetoArquivoPdf')):
                    blob=base64.b64decode(node.text);path=folder/f'{seq}_anexo{i}.pdf';path.write_bytes(blob)
                    pdf=PdfReader(io.BytesIO(blob));pages=[f'\n--- PAGE {n} ---\n'+(page.extract_text() or '') for n,page in enumerate(pdf.pages,1)]
                    path.with_suffix('.txt').write_text(''.join(pages),encoding='utf8')
                    records.append({'document_id':seq,'pdf':str(path),'sha256':hashlib.sha256(blob).hexdigest(),'pages':len(pages),'zip_xml_member':name,'crc_member_verified':True,'status':'text_extracted'})
                print(seq,'read',flush=True)
            except Exception as exc:records.append({'document_id':seq,'status':'read_failed','error':str(exc)});print(seq,str(exc),flush=True)
        dump(folder/'pdf_manifest.json',records)
if __name__=='__main__':main()
