"""External, versioned research choices; no return data consulted."""
from pathlib import Path
import json,hashlib,copy
import polars as pl

root=Path('data/research/round10');root.mkdir(exist_ok=True)
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
base=read('data/research/round9/indicator_dictionary_v1.json')
base['version']='round10-v1';base['features']=dict(semantic=True,dda_hierarchy=True,independent_financial_debt=True)
base['research_tax_policy']=dict(method='effective_total',source='https://pages.stern.nyu.edu/~adamodar/New_Home_Page/definitions.html; corporate finance notes cfemail10.html',
    scope='Uniform effective-total-tax estimate for all selected companies with positive PBT and rate in [0,1]; no fallback, no clipping',
    capital='Mean current and t-12m equity plus defined financial debt parents minus eligible cash',normative_scenario_enabled=False)
base['dda_policy_source']='CPC09 R1 pp4-6,17 (round9 preserved PDF); explicit zero own-construction revenue, reconciled DVA and continuing-result scope; known DFC differences remain restrictions'
base['dda_scope_validations']=[dict(company_id='BR_CVM_005410',document_key='BR_CVM_005410|DFP|2023-12-31|1|134151',
    period_end='2023-12-31',ttm=True,consolidated=True,dda='628042000',ebit='6462125000',status='validated',
    source='data/research/round9/sources/weg_df2023.pdf p5',retrospective_curating=True,
    justification='Reported non-adjusted EBITDA bridge explicitly uses the same D&A and EBIT as original DFP v1. Only validates annual scope, never substitutes amounts or fills quarterly values.')]
for name,code,label in [('dva_gross','7.03','Valor Adicionado Bruto'),('dva_retained','7.04','Retenções'),('dva_net','7.05','Valor Adicionado Líquido Produzido'),
                        ('dva_own_construction','7.01.03','Receitas refs. à Construção de Ativos Próprios'),('continuing_profit','3.09','Resultado Líquido das Operações Continuadas'),('net_profit','3.11','Lucro/Prejuízo Consolidado do Período')]:
    base['components'][name]=dict(kind='flow',statements=['DVA' if code.startswith('7') else 'DRE'],names=[label],code=code,sign=1,source='CVM structured statement hierarchy; exact fixed definition')
additional={
 'capex_ppe':['Aquisição de ativo imobilizado','Aquisição de bens do ativo imobilizado','Aquisição de Bens do Ativo Imobilizado','Aquisições de Imobilizado','Compras de imobilizado'],
 'capex_intangible':['Aquisição de ativo intangível','Aquisições de intangível','Aquisições de intangíveis'],
 'capex_combined':['Aquisição de ativo imobilizado e intangível','Aquisições de Imobilizado e Intangível','Aquisições de bens do ativo imobilizado e intangível']}
inventory=pl.read_parquet(root/'source_account_inventory.parquet');members=[]
for concept,labels in additional.items():
    approved={s.casefold() for s in base['components'][concept]['names']+labels}
    for r in inventory.filter(pl.col('statement_type').str.starts_with('DFC') & pl.col('account_code').str.starts_with('6.02.')).to_dicts():
        weg=r['company_id']=='BR_CVM_005410' and r['account_name']==('Imobilizado' if concept=='capex_ppe' else 'Intangível' if concept=='capex_intangible' else '')
        if r['account_name'].casefold() not in approved and not weg:continue
        start=max(r['first'],'2021-01-01') if weg else r['first'];end=min(r['last'],'2023-12-31') if weg else r['last']
        if start>end:continue
        member=dict(company_id=r['company_id'],consolidated=True,concept=concept,statement=r['statement_type'],code=r['account_code'],description=r['account_name'],
            start=start,end=end,status='validated',version='round10-v1',composition='single_total',sign=-1,retrospective_curating=True,
            source='round9 sources/weg_df2023.pdf p16 + raw ITR/DFP' if weg else 'CVM original cash-flow investing section 6.02; explicit acquisition description; original rows retained',
            justification='Cash-flow acquisition of PPE/intangible concept explicitly identified; no generic investments, acquisitions of companies, disposals or noncash notes; overlapping totals rejected')
        member['mapping_id']=hashlib.sha256(json.dumps(member,sort_keys=True).encode()).hexdigest();members.append(member)
base['semantic_mappings']=members
base['policy']['research_debt']='Uniform identified financial parents 2.01.04+2.02.01; completeness of leases not asserted. With/without leases remain independent variants.'
base['policy']['EBITDA']='DVA primary after internal reconciliation/continuing-scope validation; independent DFC confirmation optional; known discrepancies block.'
base['policy']['roic_research']=base['research_tax_policy']
cfg=read('data/research/round9/research_config_v1.json')
cfg.update(output=str(root/'analytics'),dictionary=str(root/'indicator_dictionary_v1.json'),
    preserve_from='data/research/round9/analytics/full_fundamentals.parquet',preserve_variables=['roic','roic_proxy'])
scenarios={'full':dict(semantic=True,dda_hierarchy=True,independent_financial_debt=True),
    'semantic_only':dict(semantic=True,dda_hierarchy=False,independent_financial_debt=False),
    'dda_only':dict(semantic=False,dda_hierarchy=True,independent_financial_debt=False),
    'debt_only':dict(semantic=False,dda_hierarchy=False,independent_financial_debt=True)}
for name,features in scenarios.items():
    d=copy.deepcopy(base);d['features']=features
    dictionary=root/('indicator_dictionary_v1.json' if name=='full' else f'dictionary_{name}.json')
    dictionary.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
    c=cfg|dict(dictionary=str(dictionary),output=str(root/('analytics' if name=='full' else 'ablation_'+name)))
    (root/('research_config_v1.json' if name=='full' else f'config_{name}.json')).write_text(json.dumps(c,indent=2),encoding='utf8')
pl.DataFrame(members).write_csv(root/'semantic_mappings.csv')
(root/'pilot_companies.json').write_text(Path('data/research/round9/pilot_companies.json').read_text(encoding='utf8'),encoding='utf8')
print(json.dumps(dict(mappings=len(members),companies=len({m['company_id'] for m in members}),scenarios=list(scenarios))))
