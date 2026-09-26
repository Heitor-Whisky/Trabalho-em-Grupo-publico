"""Bounded audit inputs and official document acquisition for this delivery."""
from pathlib import Path
import argparse,json,hashlib,subprocess,datetime,zipfile,io
import polars as pl
import openpyxl

OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v3')
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def main():
    p=argparse.ArgumentParser();p.add_argument('--download',action='store_true');a=p.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    audit=Path(r'C:\Users\hcarr\Downloads\AUDITORIA_PAINEL_CORRIGIDO.xlsx')
    with audit.open('rb') as f:w=openpyxl.load_workbook(f,read_only=True,data_only=True);sheets={s.title:list(s.values) for s in w};w.close()
    save(OUT/'auditoria_recebida.json',sheets)
    save(OUT/'auditoria_hash.json',{'path':str(audit),'sha256':hashlib.sha256(audit.read_bytes()).hexdigest()})
    ids={r[0] for r in sheets['Escala'][5:]}|{'BR_CVM_002453'}
    df=pl.read_parquet('data/research/round6/candidate_accounts.parquet')
    cases=df.filter(pl.col('company_id').is_in(ids)&pl.col('account_code').is_in(['1','1.01.01','2.03','3.07','3.08','3.09','3.10','3.11','3.11.01','3.11.02']))
    cases.write_parquet(OUT/'contas_casos_auditoria.parquet')
    print('Cases',cases.height,sorted(ids),flush=True)
    if a.download:
        import requests
        folder=OUT/'evidencias';folder.mkdir(exist_ok=True)
        for seq in ['109865','107648','106749']:
            url=f'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={seq}'
            target=folder/(seq+'.download')
            if target.exists():continue
            r=requests.get(url,timeout=(20,90));r.raise_for_status();target.write_bytes(r.content)
            save(folder/(seq+'.headers.json'),{'url':url,'status':r.status_code,'headers':dict(r.headers),'retrieved':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sha256':hashlib.sha256(r.content).hexdigest(),'bytes':len(r.content)})
            print(seq,r.status_code,len(r.content),r.content[:30],flush=True)
if __name__=='__main__':main()
