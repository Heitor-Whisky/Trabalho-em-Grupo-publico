"""Bounded public downloads for the predeclared round8 investigation."""
import base64
from datetime import datetime,timezone
import hashlib,json,time
from pathlib import Path
from zipfile import ZipFile
import httpx

ROOT=Path('data/research/round8/sources')
URLS={
 'COTAHIST_A2025.ZIP':'https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_A2025.ZIP',
 'cotahist_layout.pdf':'https://www.b3.com.br/data/files/C8/F3/08/B4/297BE410F816C9E492D828A8/SeriesHistoricas_Layout.pdf',
 'cvm_ipe_catalog.html':'https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe',
 'cvm_ipe_index.html':'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/',
 'cvm_ipe_dictionary.txt':'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/META/meta_ipe_cia_aberta.txt',
 'b3_access.html':'https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/up2data/sobre-up2data/',
 'b3_available.html':'https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/up2data/dados-disponiveis/',
 'weg_dividends.html':'https://ri.weg.net/nossas-acoes/dividendos-e-jcp/',
 'petrobras_distributions.html':'https://www.investidorpetrobras.com.br/acoes-dividendos-e-dividas/dividendos-e-jcp/',
 'vale_dividends_corrected.html':'https://vale.com/pt/dividendos-dividas-e-debentures',
 'b3_corporate_action_sample.zip':'https://www.b3.com.br/data/files/1E/D3/89/4C/999E8810C7AB8988AC094EA8/Corporate_Action.zip',
}
for month in ['012025','062025','122025']:URLS[f'COTAHIST_M{month}.ZIP']=f'https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_M{month}.ZIP'
for year in [2017,2021,2023]:URLS[f'ipe_cia_aberta_{year}.zip']=f'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{year}.zip'
for name,cvm in [('weg','5410'),('petrobras','9512'),('vale','4170')]:
 payload=base64.b64encode(json.dumps(dict(codeCVM=cvm,language='pt-br')).encode()).decode()
 URLS[name+'_b3_supplement.json']='https://sistemaswebb3-listados.b3.com.br/listedCompaniesProxy/CompanyCall/GetListedSupplementCompany/'+payload

def main():
 ROOT.mkdir(parents=True,exist_ok=True);logpath=ROOT/'access_log.json'
 log=json.loads(logpath.read_text(encoding='utf8')) if logpath.exists() else []
 with httpx.Client(timeout=httpx.Timeout(60,connect=20),follow_redirects=True,headers={'User-Agent':'Mozilla/5.0'}) as client:
  for name,url in URLS.items():
   target=ROOT/name
   if any(x['name']==name and x['status']=='downloaded' and target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==x['sha256'] for x in log):continue
   entry=dict(name=name,url=url,queried_at=datetime.now(timezone.utc).isoformat(),attempts=[])
   for attempt in range(2):
    partial=target.with_suffix(target.suffix+'.partial')
    try:
     with client.stream('GET',url) as response:
      entry.update(http_status=response.status_code,headers=dict(response.headers),final_url=str(response.url))
      response.raise_for_status()
      with partial.open('wb') as handle:
       for chunk in response.iter_bytes():handle.write(chunk)
     size=partial.stat().st_size;entry['bytes']=size
     if not size:raise ValueError('Empty response is not evidence of no events')
     if name.lower().endswith('.zip'):
      with ZipFile(partial) as archive:
       bad=archive.testzip()
       if bad:raise ValueError('CRC failed: '+bad)
     elif name.endswith('.pdf') and not partial.read_bytes().startswith(b'%PDF'):raise ValueError('Not PDF')
     elif name.endswith('.json'):json.loads(partial.read_text(encoding='utf8'))
     partial.replace(target);entry.update(status='downloaded',sha256=hashlib.sha256(target.read_bytes()).hexdigest());break
    except Exception as exc:
     entry['attempts'].append(dict(attempt=attempt+1,error=str(exc)));entry['status']='access_unavailable'
     if partial.exists():entry['response_body_sha256']=hashlib.sha256(partial.read_bytes()).hexdigest()
     if attempt==0:time.sleep(1)
   log.append(entry);logpath.write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8');print(name,entry['status'],entry.get('bytes'),flush=True)

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--documents',action='store_true')
 args=parser.parse_args()
 if args.documents:
  plan=json.loads((ROOT.parent/'document_download_plan.json').read_text(encoding='utf8'))
  limit=json.loads((ROOT.parent/'scope_v1.json').read_text(encoding='utf8'))['maximum_document_downloads']
  if len(plan)>limit:raise ValueError('Plano documental excede o limite congelado')
  URLS={f'cvm_document_{i}.pdf':r['Link_Download'] for i,r in enumerate(plan,1)}
 main()
