"""Run using round9/pdf_env/Scripts/python.exe; native text, no OCR."""
from pathlib import Path
import hashlib,json
import pypdfium2 as pdf

root=Path('data/research/round9');out=root/'pdf_reading';out.mkdir(parents=True,exist_ok=True)
index=[]
for n in range(1,9):
 source=Path(f'data/research/round8/sources/cvm_document_{n}.pdf')
 with pdf.PdfDocument(source) as doc:
  for i in range(len(doc)):
   page=doc[i];stem=f'cvm_document_{n}_page_{i+1}';text=out/(stem+'.txt');image=out/(stem+'.png')
   text.write_text(page.get_textpage().get_text_range(),encoding='utf8');page.render(scale=1.5).to_pil().save(image)
   index.append(dict(source=str(source),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),page=i+1,text=str(text),image=str(image),ocr=False))
(out/'index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf8')
for name,prefix,render in [('cpc09_r1','cpc09_r1',{2,4,7,9}),('weg_df2023','weg_df2023',{5,16,17,31,40}),('petrobras_original_nov2023','petrobras_original',{1,2})]:
 with pdf.PdfDocument(root/'sources'/f'{name}.pdf') as doc:
  for i in range(len(doc)):
   page=doc[i];stem=f'{prefix}_page_{i+1}';(out/(stem+'.txt')).write_text(page.get_textpage().get_text_range(),encoding='utf8')
   if i+1 in render:page.render(scale=1.5).to_pil().save(out/(stem+'.png'))
print(json.dumps(dict(original_documents=8,original_pages=len(index),ocr=False,reader='pypdfium2')))
