"""Freeze research methodology; exact-name rules are external to the engine."""
from pathlib import Path
import json

root=Path('data/research/round9');root.mkdir(parents=True,exist_ok=True)
source='CVM structured statements: exact code/description/hierarchy; round9 raw-CSV pilot'
components={}
def add(name,kind,statements,names,code=None,prefix=None,sign=1,**options):
    components[name]=dict(kind=kind,statements=statements,names=names,code=code,prefix=prefix,sign=sign,source=source,**options)
old=json.loads(Path('data/research/round6/indicator_dictionary_v1.json').read_text(encoding='utf8'))
for m in old['accounts']:
    if m['variable'] in ['revenue','ebit','cfo','equity_total']:
        add('equity' if m['variable']=='equity_total' else m['variable'],m['kind'],m['statements'],m['names'],code=m['code'])
add('profit_before_tax','flow',['DRE'],['Resultado Antes dos Tributos sobre o Lucro'],code='3.07')
add('income_tax','flow',['DRE'],['Imposto de Renda e Contribuição Social sobre o Lucro'],code='3.08')
add('discontinued_profit','flow',['DRE'],['Resultado Líquido de Operações Descontinuadas','Lucro/Prejuízo das Operações Descontinuadas'],code='3.10')
add('dda_dva','flow',['DVA'],['Depreciação, Amortização e Exaustão'],code='7.04.01',sign=-1,nonnegative=True)
components['dda_dva']['source']='CPC09 DVA retention expense/cost of period; https://www.cpc.org.br/Arquivos/Documentos/632_CPC%2009%20R1.pdf; cross-check WEG DF2023 EBITDA reconciliation. No later numeric restatement backfilled.'
add('dda_dfc_candidate','flow',['DFC_MI'],['Depreciação, Amortização e Exaustão','Depreciação, amortização e exaustão','Depreciação, depleção e amortização','Depreciação, Exaustão e Amortização','Despesas com depreciação e amortização','Depreciação e Amortização','Depreciação e amortização'],prefix='6.01.01.',nonnegative=True)
add('dda_rou_candidate','flow',['DFC_MI'],['Depreciação Direito de Uso - IFRS 16','Depreciação de direito de uso','Depreciação do Direito de Uso'],prefix='6.01.01.',nonnegative=True)
add('capex_ppe','flow',['DFC_MI','DFC_MD'],['Aquisição de Imobilizado','Aquisição de imobilizado','Aquisição de Ativo Imobilizado','Aquisições de imobilizado','Aquisição de Ativos Imobilizados','Adições ao Imobilizado','Adições de imobilizado','Adições ao imobilizado','Aquisições de ativos imobilizados'],prefix='6.02.',sign=-1,nonnegative=True)
add('capex_intangible','flow',['DFC_MI','DFC_MD'],['Aquisição de Intangível','Aquisição de intangível','Aquisição de Ativo Intangível','Aquisições de intangíveis','Adições ao intangível','Adições de outros ativos intangíveis','Aquisição de Ativos Intangíveis'],prefix='6.02.',sign=-1,nonnegative=True)
add('capex_combined','flow',['DFC_MI','DFC_MD'],['Aquisição de Imobilizado e Intangível','Aquisições de ativos imobilizados e intangíveis','Aquisição de imobilizado e intangível','Aquisição de Imobilizado e Intangíveis','Aquisição de imobilizado e intangíveis','Aquisição de Ativo Imobilizado e Intangível','Aquisição de Ativo Imobilizado e Intangíveis','Aquisição de Bens Imobilizados e Intangíveis'],prefix='6.02.',sign=-1,nonnegative=True)
add('cash','stock',['BPA'],['Caixa e Equivalentes de Caixa'],code='1.01.01',nonnegative=True)
for term,parent in [('short','2.01.04'),('long','2.02.01')]:
    add('debt_'+term,'stock',['BPP'],['Empréstimos e Financiamentos'],code=parent,nonnegative=True)
    add('loans_'+term,'stock',['BPP'],['Empréstimos e Financiamentos'],code=parent+'.01',nonnegative=True)
    add('debentures_'+term,'stock',['BPP'],['Debêntures'],code=parent+'.02',nonnegative=True)
    add('lease_inside_'+term,'stock',['BPP'],['Financiamento por Arrendamento'],code=parent+'.03',nonnegative=True)
add('lease_outside','stock',['BPP'],['Arrendamentos','Arrendamento mercantil a pagar','Passivo de arrendamento','Arrendamentos a pagar','Arrendamento Mercantil','Arrendamento mercantil','Passivos de Arrendamento','Passivos de arrendamento'],prefix='2.',nonnegative=True,sum_disjoint=True,exclude_prefixes=['2.01.04','2.02.01'])
dictionary=dict(version='round9-v1',accounts=[],ratios=[],components=components,
    overrides=[dict(company_id='BR_CVM_005410',component=component,start='2021-01-01',end='2023-12-31',
        rule=dict(code=code,names=[label],source='WEG DF2023, DFC consolidated p16, PPE cash/ intangible; historical meaning only, source values remain cutoff-limited'))
        for component,code,label in [('capex_ppe','6.02.02','Imobilizado'),('capex_intangible','6.02.03','Intangível')]],
    principal_debt_variant='with_leases',no_outside_leases=[],restricted_cash_words=['restrit','vinculad','bloquead'],
    policy=dict(EBITDA='EBIT + DVA result DDA corroborated against DFC profit reconciliation; explicit ROU component only if needed to reconcile; zero discontinued result required; not adjusted EBITDA',
        cash='Only reported cash/equivalents; other financial investments excluded by policy, restricted disclosures block pending composition',
        capex='positive cash PPE+intangibles or explicitly combined; no acquisitions, net disposals or generic investments',
        FCF='CFO minus cash capex; not FCFF or FCFE; financing lease principal not subtracted',
        ROIC='operating NOPAT / average current and t-12m invested capital; principal unavailable absent operating tax allocation',
        roic_proxy='EBIT_TTM*(1-(-income_tax_TTM/profit_before_tax_TTM))/average(equity+net_debt); require positive PBT and capital endpoints, rate in [0,1]; assumption, not operational tax',
        lease='principal includes separately identified leases; no missing-to-zero; variants exclude leases explicitly; reported EBITDA includes ROU D&A; no pre-IFRS16 reconstruction',
        temporal='Reuse KnowledgeQuarters cutoff, exact periods, four valid quarters, breaks and strict tolerance',
        missing='No zeros, annualization, implicit individual fallback or absolute-value repair',
        DVA_evidence='Later standard clarifies account nature only, never substitutes later numeric values; restrict discontinued scope',
        metadata='all/latest/as_of raw exports unchanged'))
(root/'indicator_dictionary_v1.json').write_text(json.dumps(dictionary,ensure_ascii=False,indent=2),encoding='utf8')
cfg=dict(input='data/research/round5',output='data/research/round9/analytics',dictionary=str(root/'indicator_dictionary_v1.json'),
    documents='data/research/round6/documents.parquet',accounting_breaks='data/research/round6/accounting_breaks_v1.json',
    consolidated=True,tolerance_brl='0.01',precision_evidence={})
(root/'research_config_v1.json').write_text(json.dumps(cfg,indent=2),encoding='utf8')
(root/'pilot_companies.json').write_text(json.dumps(['BR_CVM_005410','BR_CVM_009512','BR_CVM_004170','BR_CVM_010456','BR_CVM_013986','BR_CVM_003980','BR_CVM_020087'],indent=2),encoding='utf8')
