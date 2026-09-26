"""Local source reproduction of supplied audit; does not change research inputs."""
from pathlib import Path
from decimal import Decimal
import csv,io,json,zipfile,openpyxl
import polars as pl
from marketdata.utils.files import compute_file_sha256
ROOT=Path('data/exports/mestrado_20260916_200025/painel_corrigido_v2')

def main():
    ROOT.mkdir(exist_ok=True);book=Path('C:/Users/hcarr/Downloads/AUDITORIA_PAINEL.xlsx')
    w=openpyxl.load_workbook(book,read_only=True,data_only=True)
    audit={s.title:[list(r) for r in s.iter_rows(values_only=True)] for s in w};w.close()
    (ROOT/'auditoria_recebida.json').write_text(json.dumps(audit,ensure_ascii=False,default=str,indent=2),encoding='utf8')
    base=Path('data/exports/mestrado_20260916_200025/painel_integrado_v1')
    co=pl.read_parquet(base/'empresas_277.parquet');cid=co.filter(pl.col('name')=='CIA BRASILEIRA DE DISTRIBUICAO')['company_id'][0]
    a=pl.read_parquet('data/research/round6/candidate_accounts.parquet').filter((pl.col('company_id')==cid)&(pl.col('statement_type')=='DRE')&pl.col('consolidated')&(pl.col('account_code')=='3.01')&(pl.col('reference_date')>='2021-01-01')&(pl.col('reference_date')<='2023-12-31'))
    a.write_parquet(ROOT/'gpa_linhagem_contas.parquet');a.with_columns(pl.col('analytic_value').cast(pl.String)).write_csv(ROOT/'gpa_linhagem_contas.csv')
    sources={};verified=[]
    for name in a['source_file'].unique():
        paths=list(Path('data/research/round3/raw').glob(name))+list(Path('data/raw/cvm').glob('*/'+name));assert paths,name
        path=paths[0];sha=compute_file_sha256(path);sources[str(path)]=sha
        selected=a.filter(pl.col('source_file')==name)
        assert selected['source_sha256'].unique().to_list()==[sha]
        with zipfile.ZipFile(path) as z:
            for member in selected['source_csv'].unique():
                rows=list(csv.DictReader(io.TextIOWrapper(z.open(member),encoding='latin1'),delimiter=';'))
                for r in selected.filter(pl.col('source_csv')==member).to_dicts():
                    matches=[(i+2,x) for i,x in enumerate(rows) if x['CD_CVM'].zfill(6)==r['cd_cvm'].zfill(6) and x['DT_REFER']==r['reference_date'] and int(x['VERSAO'])==r['filing_version'] and x['CD_CONTA']==r['account_code'] and x['DT_INI_EXERC']==r['start_date'] and x['DT_FIM_EXERC']==r['end_date'] and x['ORDEM_EXERC']==r['exercise_order']]
                    assert len(matches)==1,(r,matches)
                    line,x=matches[0];raw=Decimal(x['VL_CONTA'].replace(',','.'));factor=1000 if x['ESCALA_MOEDA']=='MIL' else 1
                    assert raw*factor==r['analytic_value']
                    verified.append(dict(canonical_id=r['canonical_id'],file=str(path),sha256=sha,csv=member,line=line,value_original=str(raw),scale=x['ESCALA_MOEDA'],normalized=str(raw*factor),reference_date=r['reference_date'],start_date=r['start_date'],end_date=r['end_date'],filing_date=r['filing_date'],document_key=r['document_key']))
    long=pl.read_parquet(base/'indicadores_restricoes_longos.parquet');gpa=long.filter((pl.col('company_id')==cid)&pl.col('reference_date').is_in(['2022-12-31','2023-09-30'])&pl.col('variable').str.contains('revenue'))
    gpa.write_parquet(ROOT/'gpa_indicadores_antes.parquet')
    assert Decimal(16298000000)+Decimal(12420000000)-Decimal(28689000000)==29000000
    assert Decimal(17321000000)-Decimal(30636000000)==-13315000000
    assert gpa.filter((pl.col('variable')=='revenue_ttm_yoy')&(pl.col('reference_date')=='2023-09-30'))['value'][0]==650.5172413793103
    (ROOT/'reproducao_gpa.json').write_text(json.dumps(dict(company_id=cid,audit_hash=compute_file_sha256(book),source_files=sources,verified_csv_records=verified,prior_ttm=29000000,q4=-13315000000,growth_fraction=650.5172413793103),ensure_ascii=False,indent=2),encoding='utf8')
    print('Independently verified original CSV rows:',len(verified))
if __name__=='__main__':main()
