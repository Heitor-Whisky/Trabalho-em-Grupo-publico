"""Independent CSV and Decimal checks of the bounded pilot, not a second calculator."""
import argparse,csv,io,json,sys,zipfile
from decimal import Decimal
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.utils.files import compute_file_sha256 as sha
from marketdata.services.research_conventions import ResearchConventions
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from marketdata.exporting.metadata import explain_restrictions

def dump(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False,default=str),encoding='utf8')

def validate(out):
    selection=pl.DataFrame(json.loads((out/'pilot_selection.json').read_text(encoding='utf8')));ids=selection['company_id'].unique().to_list()
    rows=pl.read_parquet('data/research/round10/analytics/candidate_accounts.parquet').filter(pl.col('company_id').is_in(ids))
    docs=pl.read_parquet('data/research/round6/documents.parquet').filter(pl.col('company_id').is_in(ids))
    service=ResearchConventions(out/'current_config.json')
    names=['ebit','dda_dva','dda_dfc_candidate','dva_own_construction','dva_gross','dva_retained','dva_net','discontinued_profit','continuing_profit','net_profit']
    records=[];origins=set()
    for cid in sorted(ids):
        raw=rows.filter(pl.col('company_id')==cid).to_dicts();dd=docs.filter(pl.col('company_id')==cid).to_dicts()
        for obs in service.observations(dd):
            if obs['reference_date'] not in {'2023-12-31','2018-12-31'} or not selection.filter((pl.col('company_id')==cid)&(pl.col('reference_date')==obs['reference_date'])).height:continue
            engine=SemanticKnowledgeQuarters(service.controlled_rows(raw),dd,obs,True,service.cfg.get('tolerance_brl','.01'),[b['date'] for b in service.breaks if b['company_id']==cid],service.cfg.get('precision_evidence',{}))
            calc=ResearchIndicators(engine,service.dictionary);end=obs['reference_date'];parts={n:calc.component(n,end,True) for n in names}
            dda=calc.result_dda(end,True)
            origins.update(set().union(*(c.origins for c in parts.values())))
            records.append({'company_id':cid,'reference_date':end,'document_key':obs['document_key'],'filing_date':obs['filing_date'],
                'components':{k:{'value':str(c.value) if c.value is not None else None,'origins':sorted(c.origins),'reasons':sorted(c.reasons)} for k,c in parts.items()},
                'dda_validated_value':str(dda.value) if dda.value is not None else None,'scope_restrictions':sorted(dda.reasons),'scope_evidence':dda.calculation})
    changed=pl.read_parquet(out/'comparison_cells.parquet').filter(pl.col('change')!='preservado')
    origins.update(x for group in changed['canonical_components'].to_list() for x in group)
    candidates=rows.filter(pl.col('canonical_id').is_in(origins)).to_dicts()
    groups={}
    for r in candidates:
        member=r['source_csv'][0] if isinstance(r['source_csv'],list) else r['source_csv']
        filename=f"{r['document_type'].lower()}_cia_aberta_{r['reference_date'][:4]}.zip"
        groups.setdefault((filename,member),[]).append(r)
    checks=[];csv_values={}
    for (filename,member),wanted in groups.items():
        paths=list(Path('data/research/round3/raw').glob(filename))+list(Path('data/raw/cvm').glob('*/'+filename))
        assert paths,(filename,'local source absent')
        archive=paths[0]
        def key(r,original=False):
            if original:return (r['CD_CVM'].zfill(6),r['DT_REFER'],int(r['VERSAO']),r['CD_CONTA'],r.get('DT_INI_EXERC') or None,r['DT_FIM_EXERC'],r['ORDEM_EXERC'])
            return (str(r['cd_cvm']).zfill(6),r['reference_date'],r['filing_version'],r['account_code'],r['start_date'],r['end_date'],r['exercise_order'])
        requested={key(r):r for r in wanted};found={k:[] for k in requested}
        with zipfile.ZipFile(archive) as z:
            for r in csv.DictReader(io.TextIOWrapper(z.open(member),encoding='latin1'),delimiter=';'):
                k=key(r,True)
                if k in found:found[k].append(r)
        filehash=sha(archive)
        for k,r in requested.items():
            original=found[k];assert original,(filename,member,k)
            rawvalues={Decimal(x['VL_CONTA'].replace(',','.')) for x in original}
            assert len(rawvalues)==1 and rawvalues=={Decimal(str(r['value_original_canonical']))},k
            rawvalue=next(iter(rawvalues));units={x['ESCALA_MOEDA'] for x in original};assert len(units)==1
            scale=next(iter(units));factor=Decimal(1000) if scale=='MIL' else Decimal(1) if scale=='UNIDADE' else None
            assert factor is not None,scale
            csv_values[r['canonical_id']]=rawvalue*factor
            checks.append({'canonical_id':r['canonical_id'],'archive':str(archive),'sha256':filehash,'member':member,'key':k,'raw_rows':original,
                'original_value':str(rawvalue),'factor':str(factor),'normalized_value':str(rawvalue*factor),'status':'raw_csv_value_matched'})
    # Reproduce all newly available values from the saved component results and
    # independent raw annual EBIT/D&A; no output is changed by these checks.
    analytic=pl.read_parquet(out/'analytical_long.parquet');independent=[]
    for r in changed.to_dicts():
        frame=analytic.filter((pl.col('company_id')==r['company_id'])&(pl.col('reference_date')==r['reference_date']))
        values={x['variable']:Decimal(x['value_decimal']) if x['value_decimal'] is not None else None for x in frame.to_dicts()}
        rec=next(x for x in records if x['company_id']==r['company_id'] and x['reference_date']==r['reference_date'])
        ebitids=rec['components']['ebit']['origins'];ddaids=rec['components']['dda_dva']['origins']
        assert len(ebitids)==len(ddaids)==1
        ebit=csv_values[ebitids[0]];dda=-csv_values[ddaids[0]];ebitda=ebit+dda
        v=r['variable']
        if v=='dda_income_ttm':answer=dda
        elif v in ('ebitda','ebitda_ttm'):answer=ebitda
        elif v=='ebitda_margin':answer=ebitda/values['revenue_ttm']
        elif v.startswith('net_debt_ebitda'):
            suffix=v.removeprefix('net_debt_ebitda');suffix=suffix or '_identified'
            assert ebitda>0;answer=values['net_debt'+suffix]/ebitda
        else:raise AssertionError(('Independent formula not specified',v))
        assert abs(answer-Decimal(r['value_decimal']))<Decimal('1e-20'),(v,answer,r['value_decimal'])
        independent.append({'company_id':r['company_id'],'reference_date':r['reference_date'],'variable':v,'independent_value':str(answer),
            'raw_ebit':str(ebit),'raw_dda':str(dda),'result':'matched','scope_validation':'preserved productive controls; source checks do not alone certify economic completeness'})
    dump(out/'company_scope_evidence.json',records);dump(out/'raw_csv_checks.json',checks);dump(out/'independent_recoveries.json',independent)
    print(json.dumps({'company_periods_reviewed':len(records),'companies':len(ids),'raw_csv_checks':len(checks),'recoveries_reproduced':len(independent)}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=Path('data/audits/revisao_cobertura_ttm_ebitda_20260917'));validate(p.parse_args().output)
