"""Whole-universe acceptance checks; does not alter any value."""
from pathlib import Path
import os
import json
import polars as pl
O=Path(__file__).resolve().parent;ROOT=O.parents[2];RUN=Path(os.environ.get('MARKETDATA_DELIVERY_RUN',str(O/'regenerated_v4')));KEY=['company_id','reference_date']
def main():
    f=pl.read_parquet(O/'painel_fundamentos.parquet');checks=[]
    def check(name,n,detail=''):
        checks.append(dict(check=name,failures=int(n),detail=detail))
    check('unique_keys',f.select(KEY).is_duplicated().sum())
    check('same_277_and_14106',int(f.height!=14106 or f['company_id'].n_unique()!=277))
    for out,a,b in [('assets_average','assets','assets_prior_year_at_current_cutoff'),('equity_total_average','equity_total','equity_total_prior_year_at_current_cutoff')]:
        bad=f.filter(pl.col(out).is_not_null() & (pl.col(a).is_null()|pl.col(b).is_null()|((pl.col(out)-(pl.col(a)+pl.col(b))/2).abs()>.01)))
        check(out,bad.height,'Média de posições no corte; ausência não substituída por saldo final.')
    contract=json.loads((O/'dependency_contract.json').read_text('utf8'))
    for r in contract['recipes']:
        a=r['components'];target=pl.col(r['variable']);expected=pl.col(a[0]) if len(a)==1 else (pl.col(a[0])+pl.col(a[1]))/2 if r['operation']=='mean' else pl.col(a[0])/pl.col(a[1])
        bad=f.filter(target.is_not_null() & (pl.any_horizontal(pl.col(c).is_null() for c in a)|((target-expected).abs()>1e-10)))
        check(r['variable'],bad.height)
    for r in contract.get('identities',[]):
        components=r['components'];weights=r.get('weights',[1]*len(components))
        expected=sum((pl.col(c)*w for c,w in zip(components,weights)),pl.lit(0.0))
        bad=f.filter(pl.col(r['variable']).is_not_null() & (pl.any_horizontal(pl.col(c).is_null() for c in components)|((pl.col(r['variable'])-expected).abs()>float(r.get('tolerance','.01')))))
        check('identity_'+r['variable'],bad.height)
    for var in ['gross_debt_with_leases','gross_debt_without_leases','net_debt_identified','net_debt_with_leases','net_debt_without_leases','net_debt_ebitda_with_leases','net_debt_ebitda_without_leases','roic_research','ebitda_margin']:
        # Same formula/component checks are independently applied to the final
        # public fields; no repair is performed when the check fails.
        recipes={'net_debt_identified':('financial_debt_identified','eligible_cash','difference'), 'net_debt_with_leases':('gross_debt_with_leases','eligible_cash','difference'), 'net_debt_without_leases':('gross_debt_without_leases','eligible_cash','difference'), 'net_debt_ebitda_with_leases':('net_debt_with_leases','ebitda_ttm','ratio'), 'net_debt_ebitda_without_leases':('net_debt_without_leases','ebitda_ttm','ratio'), 'roic_research':('nopat_research','invested_capital_research_average','ratio'), 'ebitda_margin':('ebitda_ttm','revenue_ttm','ratio')}
        if var not in recipes:continue
        a,b,op=recipes[var];expected=pl.col(a)-pl.col(b) if op=='difference' else pl.col(a)/pl.col(b)
        bad=f.filter(pl.col(var).is_not_null() & (pl.col(a).is_null()|pl.col(b).is_null()|((pl.col(var)-expected).abs()>(.01 if op=='difference' else 1e-10))))
        check(var,bad.height)
    gpa=f.filter((pl.col('company_id')=='BR_CVM_014826') & (pl.col('reference_date')=='2023-09-30'))
    for var,a,b in [('ebitda_margin_estimated','ebitda_estimated_ttm','revenue_ttm')]+[(f'net_debt_ebitda_estimated_{kind}',f'net_debt_{kind}','ebitda_estimated_ttm') for kind in ['identified','with_leases','without_leases']]:
        bad=f.filter(pl.col(var).is_not_null() & (pl.col(a).is_null()|pl.col(b).is_null()|(pl.col(b)<=0)|((pl.col(var)-pl.col(a)/pl.col(b)).abs()>1e-10)))
        check(var,bad.height,'Variante separada; denominador positivo e mesma definição.')
    check('GPA_growth_incompatible',gpa['revenue_ttm_yoy'].count())
    # Check origin availability independently from the formula engine.
    cfg=json.loads((O/'run.json').read_text('utf8'));maps=[]
    for stage in cfg['stages']:
        maps.append(pl.scan_parquet(stage['accounts']).select('canonical_id',pl.col('filing_date').alias('source_known')))
        # External documentary identifiers are content hashes, not CVM CSV IDs.
        import hashlib
        settings=json.loads(Path(stage['config']).read_text('utf8'))
        extra=[]
        for field in ['documentary_accounts','disclosed_values']:
            if not settings.get(field):continue
            for record in json.loads(Path(settings[field]).read_text('utf8'))['records']:
                cid='disclosed:'+record['id'] if field=='disclosed_values' else 'documentary:'+hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
                extra.append(dict(canonical_id=cid,source_known=record['available_date']))
        if extra:maps.append(pl.DataFrame(extra).lazy())
    documentary=O.parent/'continuidade_fundamentos_B_20260918/documentary_accounts_complete.parquet'
    maps.append(pl.scan_parquet(documentary).select('canonical_id',pl.col('available_date').alias('source_known')))
    source=pl.concat(maps).unique().group_by('canonical_id').agg(pl.col('source_known').min())
    values=pl.scan_parquet(RUN/'analytical_long.parquet')
    edges=values.filter(pl.col('value').is_not_null()).select(KEY+['variable','knowledge_date','canonical_components']).explode('canonical_components').filter(pl.col('canonical_components').is_not_null()).rename({'canonical_components':'canonical_id'}).join(source,on='canonical_id',how='left')
    late=edges.filter(pl.col('source_known')>pl.col('knowledge_date')).collect();late.write_parquet(O/'temporal_late_sources.parquet')
    check('component_after_cutoff',late.height)
    unknown=edges.filter(pl.col('source_known').is_null()).collect();unknown.write_parquet(O/'temporal_unknown_sources.parquet')
    checks.append(dict(check='unresolved_component_availability',failures=unknown.height,detail='Não equivale a fonte posterior; examinar identificadores documentais/normalização se não zero.'))
    pl.DataFrame(checks).write_csv(O/'whole_universe_checks.csv')
    (O/'whole_universe_checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8');print(checks)
    assert all(x['failures']==0 for x in checks if x['check']!='unresolved_component_availability'),checks
if __name__=='__main__':main()

