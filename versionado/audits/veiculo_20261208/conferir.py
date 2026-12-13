"""Conferência da regra do veículo nos casos do painel v17 (long sintético a partir do painel largo)."""
import json, sys
import polars as pl
from marketdata.services.analytical_contract import apply_contract
from marketdata.services import vehicle_stock
R = sys.argv[1]
p = pl.read_parquet(R + '/data/exports/v17_20261030/painel_fundamentos.parquet')
contract = json.loads(open(R + '/data/audits/v17_20261030/dependency_contract_integracao_v17.json', encoding='utf8').read())
contract.pop('accepted_quarters', None)
veh = json.loads(open(R + '/data/live/veiculo.json', encoding='utf8').read())
contract[vehicle_stock.KEY] = veh
names = set()
for r in contract['recipes']:
    names |= {r['variable'], *r['components']}
for s in veh['stocks']:
    names |= {s['average'], s['current'], *( [s['prior']] if s.get('prior') else [])}
names |= set(veh['dependents']) | {'nopat'}
from fnmatch import fnmatchcase
names |= {x for x in p.columns if p.schema[x].is_numeric() and '__' not in x and not x.endswith(('_restated', '_yoy_panel')) and 'single_basis' not in x
          and any(fnmatchcase(x, q) for q in veh.get('flows', []) + veh.get('growth', []))}
missing = sorted(n for n in names if n not in p.columns)
print('ausentes do painel largo:', missing)
names = sorted(n for n in names if n in p.columns)
c = pl.col
fire = p.filter((c('assets_prior_year_at_current_cutoff') > 0) & (c('assets_prior_year_at_current_cutoff') * 20 < c('assets')))
companies = set(fire['company_id']) | {e['predecessor_company_id'] for e in veh['successions']} | {e['company_id'] for e in veh['successions']}
sub = p.filter(c('company_id').is_in(sorted(companies)))
long = (sub.select('company_id', pl.col('reference_date').cast(pl.String), pl.col('knowledge_date').cast(pl.String),
                   pl.col('observation_document').cast(pl.String) if 'observation_document' in p.columns else pl.lit('d').alias('observation_document'),
                   *[pl.col(n).cast(pl.Float64) for n in names])
        .unpivot(index=['company_id', 'reference_date', 'knowledge_date', 'observation_document'], variable_name='variable', value_name='value')
        .with_columns(pl.lit(True).alias('consolidated'), pl.col('value').cast(pl.String).alias('value_decimal'), pl.lit([], dtype=pl.List(pl.String)).alias('reasons'),
                      pl.lit('stage').alias('formula'), pl.lit('{}').alias('calculation_json'), pl.lit('[]').alias('hypotheses_json'),
                      pl.lit([], dtype=pl.List(pl.String)).alias('canonical_components'), pl.lit([], dtype=pl.List(pl.String)).alias('component_documents'))
        .sort('company_id', 'reference_date'))
long = long.with_columns(pl.col('knowledge_date').str.slice(0, 10))
out, changes = apply_contract(long, contract)
w = out.filter(pl.col('variable').is_in(['assets', 'assets_prior_year_at_current_cutoff', 'assets_average', 'roa_ttm', 'roe_total_ttm', 'asset_turnover_ttm', 'roic_proxy', 'invested_capital_average', 'revenue_ttm', 'net_income_total_ttm'])) \
       .with_columns(pl.when(pl.col('value').is_null()).then(pl.col('reasons').list.join(',')).otherwise(pl.col('value').round(4).cast(pl.String)).alias('v')) \
       .pivot(on='variable', index=['company_id', 'reference_date'], values='v')
keys = fire.select('company_id', pl.col('reference_date').cast(pl.String))
res = keys.join(w, on=['company_id', 'reference_date'], how='left').sort('company_id', 'reference_date')
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(400); pl.Config.set_fmt_str_lengths(60)
print(res.select('company_id', 'reference_date', 'assets_average', 'roa_ttm', 'revenue_ttm', 'net_income_total_ttm'))
res.write_csv(sys.argv[2])
# fora dos casos: nenhuma outra linha mudou
others = out.join(keys, on=['company_id', 'reference_date'], how='anti')
base = long.join(keys, on=['company_id', 'reference_date'], how='anti')
j = others.select('company_id', 'reference_date', 'variable', pl.col('value').alias('novo')).join(
    base.select('company_id', 'reference_date', 'variable', 'value'), on=['company_id', 'reference_date', 'variable'])
diff = j.filter((pl.col('novo').is_null() != pl.col('value').is_null())
                | ((pl.col('novo') - pl.col('value')).abs() > 1e-9 * pl.col('value').abs().clip(1, None)).fill_null(False))
nextyear = keys.with_columns(pl.col('reference_date').str.to_date().dt.offset_by('12mo').dt.month_end().cast(pl.String))
growth = diff.join(nextyear, on=['company_id', 'reference_date'], how='semi')
print('células fora dos casos que mudam:', diff.height, '; delas, crescimento do ano seguinte com base na linha-veículo:', growth.height,
      'em', growth.select('company_id', 'reference_date').unique().height, 'linhas')
diff = diff.join(nextyear, on=['company_id', 'reference_date'], how='anti')
print(growth.group_by('variable').len().sort('len', descending=True))
print('células fora dos casos e fora do ano seguinte que mudam (tem de ser zero):', diff.height)
print(diff.group_by('variable').len().sort('len', descending=True).head(10))
