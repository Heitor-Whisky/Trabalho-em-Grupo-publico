"""Independent original-CSV checks, without invoking analytical formulas."""
from pathlib import Path
from decimal import Decimal
from zipfile import ZipFile
import csv,io,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.sources.cvm.parser_statements import STATEMENT_TYPE_MAP
from marketdata.services.quarterly_research import dump

root=Path('data/research/round10');read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
manifest=read('data/research/round3/manifest.json');ids=read(root/'pilot_companies.json');codes={c.rsplit('_',1)[1] for c in ids}
data=[]
for typ in ['dfp','itr']:
    path=Path(manifest['files'][typ+'_2023']['path'])
    with ZipFile(path) as z:
        for name in z.namelist():
            key=next((k for k in STATEMENT_TYPE_MAP if '_'+k+'_' in name),None)
            if not key:continue
            statement,consolidated=STATEMENT_TYPE_MAP[key]
            if not consolidated:continue
            for n,r in enumerate(csv.DictReader(io.StringIO(z.read(name).decode('latin1')),delimiter=';'),2):
                if r['CD_CVM'].zfill(6) not in codes:continue
                data.append(r|dict(statement=statement,source=str(path),csv=name,line=n))
out=pl.read_parquet(root/'analytics/pilot_fundamentals.parquet');checks=[];lineage=[]
def amount(company,statement,code,end='2023-12-31',reference='2023-12-31'):
    rows=[r for r in data if r['CD_CVM'].zfill(6)==company.rsplit('_',1)[1] and r['statement']==statement and r['CD_CONTA']==code and r['DT_REFER']==reference and r['DT_FIM_EXERC']==end]
    values={Decimal(r['VL_CONTA'].replace(',','.'))*(1000 if r['ESCALA_MOEDA']=='MIL' else 1) for r in rows}
    assert len(values)==1,(company,statement,code,end,values)
    lineage.extend(dict(company_id=company,statement=statement,code=code,name=r['DS_CONTA'],reference=reference,end=end,version=r['VERSAO'],original=r['VL_CONTA'],scale=r['ESCALA_MOEDA'],source=r['source'],csv=r['csv'],line=r['line']) for r in rows)
    return next(iter(values))
def check(company,variable,expected,period='2023-12-31'):
    row=out.filter((pl.col('company_id')==company)&(pl.col('reference_date')==period)&(pl.col('variable')==variable)).row(0,named=True)
    observed=Decimal(row['value_decimal']) if row['value_decimal'] else None
    passed=observed is None if expected is None else observed is not None and abs(observed-expected)<Decimal('.000001')
    checks.append(dict(company_id=company,period=period,variable=variable,expected=str(expected) if expected is not None else None,observed=str(observed) if observed is not None else None,
        result='pass' if passed else 'FAIL',reasons=';'.join(row['reasons']),method='Original CSV Decimal arithmetic; no analytical engine'))
for company in ids:
    if company in ['BR_CVM_005410']:
        ebitda=amount(company,'DRE','3.05')-amount(company,'DVA','7.04.01');check(company,'ebitda',ebitda)
        check(company,'ebitda_margin',ebitda/amount(company,'DRE','3.01'))
        net=amount(company,'BPP','2.01.04')+amount(company,'BPP','2.02.01')-amount(company,'BPA','1.01.01')
        check(company,'net_debt_ebitda_identified',net/ebitda)
    if company in ['BR_CVM_009512','BR_CVM_003980','BR_CVM_013986','BR_CVM_004170','BR_CVM_020087']:check(company,'ebitda',None)
    if company in ['BR_CVM_004170','BR_CVM_020087']:
        assert amount(company,'DVA','7.01.03')>0
        reasons=out.filter((pl.col('company_id')==company)&(pl.col('reference_date')=='2023-12-31')&(pl.col('variable')=='ebitda'))['reasons'][0]
        assert 'own_construction_capitalized_DDA_scope_unresolved' in reasons
    cap_codes={'BR_CVM_005410':['6.02.02','6.02.03'],'BR_CVM_003980':['6.02.01','6.02.03'],'BR_CVM_020087':['6.02.01','6.02.03'],
               'BR_CVM_009512':['6.02.01'],'BR_CVM_010456':['6.02.01']}.get(company)
    if cap_codes:
        cap=-sum((amount(company,'DFC_MI',c) for c in cap_codes),Decimal(0))
        check(company,'capex',cap);check(company,'fcf',amount(company,'DFC_MI','6.01')-cap)
    if company in ['BR_CVM_005410','BR_CVM_003980','BR_CVM_009512','BR_CVM_004170']:
        def capital(end):return amount(company,'BPP','2.03',end)+amount(company,'BPP','2.01.04',end)+amount(company,'BPP','2.02.01',end)-amount(company,'BPA','1.01.01',end)
        rate=-amount(company,'DRE','3.08')/amount(company,'DRE','3.07')
        expected=amount(company,'DRE','3.05')*(1-rate)/((capital('2023-12-31')+capital('2022-12-31'))/2)
        check(company,'roic_research',expected)
    if company in ['BR_CVM_010456','BR_CVM_020087']:check(company,'roic_research',None)
# WEG's Q3 moved codes; independently subtract the actual source periods.
company='BR_CVM_005410'
periods={}
for end in ['2023-03-31','2023-06-30','2023-09-30','2023-12-31']:
    # Source labels and dates, never a forward-filled current code.
    candidates=[r for r in data if r['CD_CVM'].zfill(6)=='005410' and r['statement']=='DFC_MI' and r['DT_REFER']==end and r['DT_FIM_EXERC']==end and r['DS_CONTA'] in ('Imobilizado','Intangível')]
    selected={r['DS_CONTA']:r['CD_CONTA'] for r in candidates};assert set(selected)=={'Imobilizado','Intangível'}
    periods[end]=-sum((amount(company,'DFC_MI',code,end,end) for code in selected.values()),Decimal(0))
for current,previous in [('2023-06-30','2023-03-31'),('2023-09-30','2023-06-30'),('2023-12-31','2023-09-30')]:check(company,'capex_quarter',periods[current]-periods[previous],current)
pl.DataFrame(checks).write_csv(root/'pilot_independent_checks.csv');pl.DataFrame(lineage).unique().write_csv(root/'pilot_raw_lineage.csv')
fail=[c for c in checks if c['result']=='FAIL'];dump(root/'pilot_validation.json',dict(companies=7,checks=len(checks),failures=fail,passed=len(checks)-len(fail),raw_source_partitions=['dfp_2023','itr_2023']))
assert not fail,fail
print(json.dumps(dict(checks=len(checks),passed=len(checks))))
