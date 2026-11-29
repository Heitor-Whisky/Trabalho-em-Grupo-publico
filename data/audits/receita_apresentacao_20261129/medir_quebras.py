"""5a, segunda parte: a receita trimestral direta contra a diferença dos acumulados, e o que a trilha do motor fez com o TTM nesses exercícios.

Mecanismo: um ITR traz o trimestre isolado (janela de 3 meses) e o acumulado do ano. Se a companhia mudou a apresentação da receita no meio do
exercício (Hapvida 2024-25: 1T e 2T líquidos da despesa de seguros, 3T e DFP brutos), o trimestre isolado do documento novo não bate com o
acumulado dele menos o acumulado do documento anterior. A quebra é provada pelos próprios documentos, sem olhar rótulo ou subconta.

    python -I medir_quebras.py <pasta_saida_varrer_receita> <trilha.parquet> <pasta_de_saida>

Lê receita_3_01.parquet (saída de varrer_receita.py) e, da trilha, só revenue_ttm. Escreve quebras.csv (uma linha por documento e escopo com
quebra), ttm_nas_quebras.csv (o revenue_ttm consolidado de cada data cuja janela de 12 meses cruza um trimestre com quebra) e resumo.csv.
"""
import os
import sys

import pandas as pd

src, trail, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
LIMIT, FLOOR = 0.05, 1_000_000.0  # 5% e R$ 1 mi: abaixo disso é arredondamento ou ajuste pequeno

r = pd.read_parquet(os.path.join(src, 'receita_3_01.parquet'))
r = r[(r.CD_CONTA == '3.01') & r.ORDEM_EXERC.str.upper().str.startswith(('Ú', 'U'))]
ini, fim = pd.to_datetime(r.DT_INI_EXERC), pd.to_datetime(r.DT_FIM_EXERC)
r = r.assign(meses=((fim.dt.year - ini.dt.year) * 12 + fim.dt.month - ini.dt.month + 1), ytd=r.DT_INI_EXERC.str[5:] == '01-01')
itr = r[(r.doc == 'ITR') & ~r.DT_REFER.str[5:7].eq('03')]
direct = itr[(itr.meses == 3) & ~itr.ytd][['cvm', 'scope', 'DT_REFER', 'DENOM_CIA', 'VL']].rename(columns={'VL': 'direto'})
ytd = r[r.ytd][['cvm', 'scope', 'DT_REFER', 'doc', 'VL']].rename(columns={'VL': 'acumulado'})
ytd = ytd.sort_values('doc').drop_duplicates(['cvm', 'scope', 'DT_REFER'], keep='first')  # DFP e ITR na mesma data: a DFP ('DFP' < 'ITR')
ytd['ref'] = pd.to_datetime(ytd.DT_REFER)
prev = ytd.assign(ref=ytd.ref + pd.offsets.MonthEnd(3))[['cvm', 'scope', 'ref', 'acumulado']].rename(columns={'acumulado': 'acumulado_anterior'})
d = direct.assign(ref=pd.to_datetime(direct.DT_REFER)).merge(ytd[['cvm', 'scope', 'ref', 'acumulado']], on=['cvm', 'scope', 'ref']).merge(prev, on=['cvm', 'scope', 'ref'])
d['diferenca'] = d.acumulado - d.acumulado_anterior
gap = (d.direto - d.diferenca).abs()
d['dif_rel'] = gap / d.direto.abs().clip(lower=1)
breaks = d[(d.dif_rel > LIMIT) & (gap > FLOOR)].sort_values(['cvm', 'scope', 'ref'])
breaks.drop(columns='ref').to_csv(os.path.join(out, 'quebras.csv'), index=False)

t = pd.read_parquet(trail, columns=[c for c in ['company_id', 'reference_date', 'variable', 'value', 'status', 'reasons', 'formula', 'calculation_route'] if c in __import__('pyarrow.parquet', fromlist=['x']).read_schema(trail).names], filters=[('variable', '==', 'revenue_ttm')])  # calculation_json fica de fora: a trilha tem 2 GB
t['cvm'] = t.company_id.astype(str).str[-6:]
t['ref'] = pd.to_datetime(t.reference_date.astype(str).str[:10])
cons = breaks[breaks.scope.astype(str).str.lower().str.startswith('con')]
hits = []
for _, b in cons.iterrows():
    for k in range(4):  # as quatro datas cuja janela de 12 meses contém o trimestre com quebra
        hits.append({'cvm': b.cvm, 'quebra': b.DT_REFER, 'ref': b.ref + pd.offsets.MonthEnd(3 * k)})
h = pd.DataFrame(hits).drop_duplicates(['cvm', 'ref'])
keep = [c for c in ['cvm', 'ref', 'value', 'status', 'reasons', 'formula', 'calculation_route'] if c in t.columns]
m = h.merge(t[keep], on=['cvm', 'ref'], how='left')
m['reasons'] = m.reasons.map(lambda x: ' | '.join(map(str, x)) if hasattr(x, '__iter__') and not isinstance(x, str) else x) if 'reasons' in m else None
m.to_csv(os.path.join(out, 'ttm_nas_quebras.csv'), index=False)
resumo = {'documentos_escopo_com_quebra': len(breaks), 'companhias': breaks.cvm.nunique(), 'consolidado': len(cons),
          'ttm_datas_cruzando': len(m), 'ttm_com_valor': int(m.value.notna().sum()) if 'value' in m else -1,
          'ttm_ausente_na_trilha': int(m.status.isna().sum()) if 'status' in m else -1}
pd.Series(resumo).to_csv(os.path.join(out, 'resumo.csv'))
print(resumo)
