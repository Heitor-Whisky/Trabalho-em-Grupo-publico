from pathlib import Path
from decimal import Decimal
import csv,io,json,zipfile,subprocess,sys,os
import polars as pl
from marketdata.services.quarterly_research import dump
from marketdata.utils.files import compute_file_sha256
OUT=Path('data/exports/mestrado_20260916_200025/painel_corrigido_v2');BASE=OUT.parent/'painel_integrado_v1'

def main():
    m=json.loads((OUT/'reprocessamento_manifesto.json').read_text(encoding='utf8'))
    for path,h in m['inputs'].items():assert compute_file_sha256(Path(path))==h,path
    audit=json.loads((OUT/'auditoria_recebida.json').read_text(encoding='utf8'));checks=[];cache={}
    for line in audit['Evidencias CVM'][5:]:
        if not line[0]:continue
        case,code,company,ref,version,start,end,account,name,scale,raw,value,member,_,url=line
        filename=url.rsplit('/',1)[-1];key=(filename,member)
        if key not in cache:
            paths=list(Path('data/research/round3/raw').glob(filename))+list(Path('data/raw/cvm').glob('*/'+filename));assert paths,key
            with zipfile.ZipFile(paths[0]) as z:cache[key]=list(csv.DictReader(io.TextIOWrapper(z.open(member),encoding='latin1'),delimiter=';'))
        matched=[r for r in cache[key] if r['CD_CVM'].zfill(6)==str(code).zfill(6) and r['DT_REFER']==ref and int(r['VERSAO'])==int(version) and r['CD_CONTA']==account and r.get('DT_INI_EXERC','')==(start or '') and r['DT_FIM_EXERC']==end]
        assert len(matched)==1,(case,ref,account,len(matched))
        r=matched[0];v=Decimal(r['VL_CONTA'].replace(',','.'))*(1000 if r['ESCALA_MOEDA']=='MIL' else 1)
        checks.append(dict(case=case,company_id='BR_CVM_'+str(code).zfill(6),reference_date=ref,account=account,source_file=filename,source_csv=member,source_value=str(v),audit_value=value,equal=v==Decimal(str(value))))
    dump(OUT/'validacao_auditoria_csv.json',checks)
    assert all(r['equal'] for r in checks)
    new=pl.scan_parquet(OUT/'indicadores_restricoes_longos.parquet');keys=['company_id','reference_date','variable']
    assert new.select(keys).collect().is_duplicated().sum()==0
    sources=pl.concat([pl.scan_parquet(p).select('canonical_id','filing_date') for p in ['data/research/round6/candidate_accounts.parquet','data/research/round9/analytics/candidate_accounts.parquet','data/research/round10/analytics/candidate_accounts.parquet']]).unique()
    uses=new.select('company_id','reference_date','knowledge_date','variable','canonical_components').explode('canonical_components').filter(pl.col('canonical_components').is_not_null()).join(sources,left_on='canonical_components',right_on='canonical_id',how='left')
    future=uses.filter(pl.col('filing_date')>pl.col('knowledge_date')).collect();assert future.is_empty()
    missing_dates=uses.filter(pl.col('filing_date').is_null()).select('canonical_components').unique().collect().height
    assert missing_dates==0
    old=pl.read_parquet(BASE/'painel_integrado.parquet');panel=pl.read_parquet(OUT/'painel_integrado.parquet');variables=new.select('variable').unique().collect()['variable'].to_list()
    assert panel.height==14106 and panel['company_id'].n_unique()==277
    keep=[c for c in old.columns if c not in variables];assert old.select(keep).sort(keys[:2]).equals(panel.select(keep).sort(keys[:2]))
    assert compute_file_sha256(BASE/'retornos_por_horizonte.parquet')==compute_file_sha256(OUT/'retornos_por_horizonte.parquet')
    assert panel.filter((pl.col('company_id')=='BR_CVM_014826')&(pl.col('reference_date')=='2023-09-30'))['revenue_ttm_yoy'][0] is None
    assert panel.filter((pl.col('company_id')=='BR_CVM_014826')&(pl.col('reference_date')=='2022-12-31'))['revenue_quarter'][0] is None
    for cid,end,var in [('BR_CVM_012572','2017-09-30','net_margin_ttm'),('BR_CVM_019305','2017-09-30','net_margin_ttm'),('BR_CVM_008893','2022-09-30','ebit_margin_ttm'),('BR_CVM_001694','2014-06-30','net_debt_ebitda_identified')]:
        before=old.filter((pl.col('company_id')==cid)&(pl.col('reference_date')==end))[var][0];after=panel.filter((pl.col('company_id')==cid)&(pl.col('reference_date')==end))[var][0]
        checks.append(dict(case='extreme_control',company_id=cid,reference_date=end,variable=var,before=before,after=after,preserved=before==after))
    # Production CLI reads the actual corrected dataset, not a synthetic value.
    cli=OUT/'smoke_cli_gpa.csv'
    cmd=[sys.executable,'-m','marketdata.services.analytical_export',str(OUT/'indicadores_restricoes_longos.parquet'),str(cli),'--company','BR_CVM_014826','--variable','revenue_ttm_yoy','--start','2023-09-30','--end','2023-09-30','--format','csv']
    result=subprocess.run(cmd,capture_output=True,text=True,encoding='utf8');assert result.returncode==0,result.stderr
    exported=pl.read_csv(cli);assert exported.height==1 and exported['value'][0] is None and 'accounting_basis' in exported['reasons'][0]
    dump(OUT/'validacao_final.json',dict(passed=True,source_audit_rows=len(audit['Evidencias CVM'])-5,source_values_all_match=True,canonical_cutoffs_verified=True,future_origins=future.height,undated_origins=missing_dates,all_returns_and_liquidity_identical=True,companies=277,observations=14106,cli=dict(command=cmd,result=result.stdout),extreme_controls=checks[-4:]))
    print('Validation passed:',len(checks)-4,'original CSV rows; exact frozen returns, cutoffs and production CLI.')
if __name__=='__main__':main()
