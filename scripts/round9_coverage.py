"""Company-period coverage, explicitly separate from indicator-cell counts."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.quarterly_research import dump,save_table

root=Path('data/research/round9');f=pl.read_parquet(root/'analytics/full_fundamentals.parquet')
keys=['company_id','reference_date'];required=['roic','ebitda','ebitda_margin','net_debt_ebitda','capex','fcf']
assert f.select(*keys,'variable').is_duplicated().sum()==0
assert set(required)<=set(f['variable'])
wide=f.select(*keys,'variable','value').pivot(on='variable',index=keys,values='value').sort(keys)
save_table(root/'analytical_values_wide.parquet',wide)
# The long table remains authoritative: wide values are accompanied by status/restriction tables.
f.select(*keys,'variable','status','reasons','canonical_components').write_parquet(root/'restrictions_and_lineage.parquet',compression='zstd')
for dims,label in [(['variable','status'],'status'),(['variable','year','status'],'year_status'),(['company_id','variable','status'],'company_status')]:
    frame=f.with_columns(pl.col('reference_date').str.slice(0,4).alias('year')).group_by(dims).agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies')).sort(dims)
    frame.write_csv(root/f'coverage_{label}.csv')
f.filter(pl.col('value').is_null()).select(*keys,'variable','reasons').explode('reasons',empty_as_null=True).group_by('variable','reasons').len().sort('variable','len',descending=[False,True]).write_csv(root/'restriction_reason_counts.csv')
components=pl.read_parquet(root/'analytics/candidate_accounts.parquet')
components.group_by('statement_type','account_code','account_name','consolidated','currency','scale').agg(pl.len().alias('source_rows'),pl.col('company_id').n_unique().alias('companies')).sort('statement_type','account_code','account_name').write_csv(root/'mapped_account_definitions.csv')
sel=pl.read_parquet(root/'representative_instruments.parquet');cand=pl.read_parquet(root/'liquidity_candidates.parquet')
assert sel.select(keys).is_duplicated().sum()==0
selected=sel.join(cand.select(*keys,'instrument_id','presence','coverage_fraction','full_history','calculable'),on=keys+['instrument_id'],how='left')
assert selected.select(keys).is_duplicated().sum()==0
joined=wide.join(selected,on=keys,how='left');save_table(root/'analytical_with_liquidity.parquet',joined)
sets={'EBITDA_and_margin':['ebitda','ebitda_margin'],'margin_and_leverage':['ebitda_margin','net_debt_ebitda'],
      'Capex_and_FCF':['capex','fcf'],'ROIC_proxy_and_margin':['roic_proxy','ebitda_margin'],
      'six_principal_diagnostic_only':required,'five_plus_ROIC_proxy_diagnostic_only':['roic_proxy',*required[1:]]}
summary=[]
for name,variables in {**sets,**{v:[v] for v in required+['roic_proxy']}}.items():
    available=joined.filter(pl.all_horizontal(pl.col(v).is_not_null() for v in variables))
    for threshold in [None,0,.5,.8,.95]:
        frame=available if threshold is None else available.filter(pl.col('instrument_id').is_not_null() & pl.col('calculable').fill_null(False) & pl.col('full_history').fill_null(False) & (pl.col('presence')>=threshold))
        summary.append(dict(set=name,variables=';'.join(variables),minimum_presence=threshold,
            stage='fundamentals_only' if threshold is None else 'selected_instrument_full_prior_window',
            observations=frame.height,companies=frame['company_id'].n_unique()))
pl.DataFrame(summary).write_csv(root/'joint_coverage_liquidity.csv')
coverage=f.filter(pl.col('variable').is_in(required+['roic_proxy'])).group_by('variable').agg(
    pl.col('value').count().alias('observations_available'),pl.col('company_id').filter(pl.col('value').is_not_null()).n_unique().alias('companies_available')).sort('variable')
coverage.write_csv(root/'mandatory_indicator_coverage.csv')
diagnosis=[
 ('EBIT, receita, FCO, lucro antes dos tributos, IR/CS, patrimônio','1','Extraído e disponível; seleção semântica e temporal aplicada','Contas padronizadas DRE/BPP/DFC; versões e restrições preservadas'),
 ('Depreciação/amortização/exaustão DVA','1','Extraído; compatibilidade exige DFC e operações descontinuadas','CPC09 R1 p4; WEG2023 p5/16; não é EBITDA ajustado'),
 ('Depreciação DFC e direito de uso','3','Extraído, porém escopo agregado ou temporalmente incompatível em parte da base','Petrobras2023 DVA 76.020 milhões vs DFC 66.204 milhões; não forçar igualdade'),
 ('Empréstimos, financiamentos e debêntures CP/LP','1','Extraído; pais e filhos preservados sem adição dupla','2.01.04 / 2.02.01 e componentes'),
 ('Arrendamentos','3','Extraído quando discriminado; ausência fora dos pais não é zero','Variantes com/sem e flags IFRS16; principal com arrendamentos'),
 ('Caixa/equivalentes','1','Extraído; dedução limitada à conta aprovada','Outras aplicações não deduzidas; restrições identificadas impedem uso automático'),
 ('Aplicações elegíveis além de caixa','3','Extraído, mas liquidez/restrição não comprovadas','Excluídas da definição desta versão; não zeradas como dado de origem'),
 ('Capex imobilizado/intangível','1','Contas extraídas; mapeamento parcial por descrição/hierarquia/documento','WEG2023: códigos mudam no ITR; preservar restrição TTM até revisar mapeamento temporal'),
 ('Aquisições agregadas/investimentos','3','Extraído; composição insuficiente','Não usar fluxo total de investimentos nem aquisição de empresa como Capex'),
 ('Tributos operacionais/NOPAT principal','5','Não localizado nas fontes estruturadas e documentos do piloto consultados','Atribuição operacional requer documentação complementar, categoria4 quando identificada; taxa efetiva total somente proxy'),
 ('Documentação complementar de composição de Capex','4','WEG DF2023 p16 disponível e consultada','PPE/intangível separados de combinação de negócios e participação societária'),
 ('Falha de extração (categoria2)','2','Nenhuma detectada no piloto: 15.970/15.970 linhas preservadas','Não equivale a auditoria de todos os arquivos históricos; nenhuma partição bruta reextraída')]
pl.DataFrame([dict(component=a,category=b,diagnosis=c,evidence_or_limitation=d) for a,b,c,d in diagnosis]).write_csv(root/'extraction_mapping_diagnosis.csv')
dump(root/'coverage_summary.json',dict(companies=wide['company_id'].n_unique(),company_period_observations=wide.height,
    variable_cells=f.height,variables=f['variable'].n_unique(),duplicate_company_period_variable=0,
    indicators=coverage.to_dicts(),joint=summary,selection_policy='80% provisional; 50/95 sensitivity; no new sample exclusion'))
print(json.dumps(coverage.to_dicts()))
