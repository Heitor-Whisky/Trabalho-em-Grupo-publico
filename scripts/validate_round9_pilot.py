"""Independent CSV census and annual hand-formula checks for the fixed pilot."""
from pathlib import Path
import csv,io,json,sys
from decimal import Decimal
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser,STATEMENT_TYPE_MAP
from marketdata.services.quarterly_research import dump

root=Path('data/research/round9');ids=json.loads((root/'pilot_companies.json').read_text(encoding='utf8'))
codes={x.rsplit('_',1)[1] for x in ids};manifest=json.loads(Path('data/research/round3/manifest.json').read_text(encoding='utf8'))
path=Path(manifest['files']['dfp_2023']['path']);parsed=FinancialStatementsParser().parse(path,company_cvm_codes=codes)
stored=pl.read_parquet('data/research/round3/full/demonstracoes/dfp_2023.parquet').filter(pl.col('company_id').is_in(ids))
compare_fields=['source_csv','source_row','account_code','account_name','value_original_text','scale','currency','statement_type','consolidated','start_date','end_date','exercise_order','filing_version','equity_column']
assert stored.select(compare_fields).sort('source_csv','source_row').equals(parsed.select(compare_fields).sort('source_csv','source_row'))
raw=[];counts=[]
with ZipFile(path) as z:
    for name in z.namelist():
        typ=next((key for key in STATEMENT_TYPE_MAP if '_'+key+'_' in name),None)
        if not typ:continue
        rows=[r for r in csv.DictReader(io.StringIO(z.read(name).decode('latin1'),newline=None),delimiter=';') if r['CD_CVM'].zfill(6) in codes]
        actual=parsed.filter(pl.col('source_csv')==name)
        counts.append(dict(csv=name,raw_rows=len(rows),parsed_rows=actual.height,stored_round3_rows=stored.filter(pl.col('source_csv')==name).height,equal=len(rows)==actual.height))
        for r in rows:
            r['statement_type'],r['consolidated']=STATEMENT_TYPE_MAP[typ];raw.append(r)
pl.DataFrame(counts).write_csv(root/'raw_extraction_census.csv')
assert all(x['equal'] for x in counts),counts
assert {'DVA','DMPL','DRA','DFC_MI','BPA','BPP','DRE'}.issubset(set(parsed['statement_type']))
out=pl.read_parquet(root/'analytics/pilot_fundamentals.parquet');checks=[]
def amount(company,statement,code,end='2023-12-31'):
    r=[r for r in raw if r['CD_CVM'].zfill(6)==company.rsplit('_',1)[1] and r['statement_type']==statement and r['consolidated'] and r['CD_CONTA']==code and r['DT_FIM_EXERC']==end]
    values={Decimal(r['VL_CONTA'].replace(',','.'))*(1000 if r['ESCALA_MOEDA']=='MIL' else 1) for r in r}
    if len(values)!=1:return None
    return next(iter(values))
for company in ids:
    ebit=amount(company,'DRE','3.05');dda=amount(company,'DVA','7.04.01');revenue=amount(company,'DRE','3.01')
    expected={'ebitda':ebit-dda,'ebitda_margin':(ebit-dda)/revenue}
    if company=='BR_CVM_009512':expected['capex']=-amount(company,'DFC_MI','6.02.01')
    if company=='BR_CVM_010456':expected['capex']=-amount(company,'DFC_MI','6.02.01')
    if 'capex' in expected:expected['fcf']=amount(company,'DFC_MI','6.01')-expected['capex']
    if company in ['BR_CVM_005410','BR_CVM_003980']:
        dictionary=json.loads((root/'indicator_dictionary_v1.json').read_text(encoding='utf8'))
        rule=dictionary['components']['lease_outside']
        def capital(end):
            codes={r['CD_CONTA'] for r in raw if r['CD_CVM'].zfill(6)==company.rsplit('_',1)[1]
                and r['consolidated'] and r['statement_type']=='BPP' and r['DT_FIM_EXERC']==end
                and r['DS_CONTA'] in rule['names'] and not any(r['CD_CONTA'].startswith(p) for p in rule['exclude_prefixes'])}
            assert codes, 'External leases must be explicitly present'
            leases=sum((amount(company,'BPP',c,end) for c in codes),Decimal(0))
            debt=amount(company,'BPP','2.01.04',end)+amount(company,'BPP','2.02.01',end)+leases
            net=debt-amount(company,'BPA','1.01.01',end)
            return net,amount(company,'BPP','2.03',end)+net
        net,current=capital('2023-12-31');_,prior=capital('2022-12-31')
        rate=-amount(company,'DRE','3.08')/amount(company,'DRE','3.07')
        expected.update(net_debt=net,invested_capital=current,invested_capital_prior_year=prior,
                        roic_proxy=ebit*(1-rate)/((current+prior)/2))
        if company=='BR_CVM_005410':expected['net_debt_ebitda']=net/(ebit-dda)
    for variable,value in expected.items():
        record=out.filter((pl.col('company_id')==company)&(pl.col('reference_date')=='2023-12-31')&(pl.col('variable')==variable)).row(0,named=True)
        observed=Decimal(record['value_decimal']) if record['value_decimal'] else None
        passed=abs(observed-value)<Decimal('.000001') if observed is not None else None
        checks.append(dict(company_id=company,period='2023-12-31',variable=variable,independent_value=str(value),program_value=str(observed) if observed is not None else None,
            result='pass' if passed else 'restricted_not_numerically_compared' if observed is None else 'FAIL',reasons=';'.join(record['reasons']),source=str(path),method='independent_csv_Decimal_annual_identity_no_engine'))
checks.append(dict(company_id='BR_CVM_005410',period='2023-12-31',variable='ebitda_disclosed',independent_value='7090167000',program_value=str(amount('BR_CVM_005410','DRE','3.05')-amount('BR_CVM_005410','DVA','7.04.01')),
    result='pass' if amount('BR_CVM_005410','DRE','3.05')-amount('BR_CVM_005410','DVA','7.04.01')==7090167000 else 'FAIL',reasons='',source='sources/weg_df2023.pdf page 5',method='company_disclosed_non_adjusted_EBITDA_reconciliation'))
negative_source=Path(manifest['files']['dfp_2015']['path'])
with ZipFile(negative_source) as z:
    for name in z.namelist():
        typ=next((key for key in STATEMENT_TYPE_MAP if '_'+key+'_' in name),None)
        if not typ:continue
        for r in csv.DictReader(io.StringIO(z.read(name).decode('latin1'),newline=None),delimiter=';'):
            if r['CD_CVM'].zfill(6) not in {'003980','004170'}:continue
            r['statement_type'],r['consolidated']=STATEMENT_TYPE_MAP[typ];raw.append(r)
for company in ['BR_CVM_003980','BR_CVM_004170']:
    expected=amount(company,'DRE','3.05','2015-12-31')-amount(company,'DVA','7.04.01','2015-12-31')
    record=out.filter((pl.col('company_id')==company)&(pl.col('reference_date')=='2015-12-31')&(pl.col('variable')=='ebitda')).row(0,named=True)
    observed=Decimal(record['value_decimal'])
    checks.append(dict(company_id=company,period='2015-12-31',variable='ebitda',independent_value=str(expected),program_value=str(observed),
        result='pass' if expected==observed and observed<0 else 'FAIL',reasons='',source=str(negative_source),method='independent_negative_EBITDA_from_original_CSV'))
    multiple=out.filter((pl.col('company_id')==company)&(pl.col('reference_date')=='2015-12-31')&(pl.col('variable')=='net_debt_ebitda')).row(0,named=True)
    assert multiple['value'] is None
pl.DataFrame(checks).write_csv(root/'pilot_independent_checks.csv')
assert not any(c['result']=='FAIL' for c in checks)
dump(root/'pilot_validation.json',dict(companies=len(ids),csv_members=len(counts),raw_rows=sum(c['raw_rows'] for c in counts),all_account_rows_preserved=True,
    stored_round3_equals_fresh_parser_on_original_dimensions=True,
    statements=sorted(set(parsed['statement_type'])),checks=len(checks),passed=sum(c['result']=='pass' for c in checks),restricted=sum(c['result']=='restricted_not_numerically_compared' for c in checks)))
print((root/'pilot_validation.json').read_text(encoding='utf8'))
