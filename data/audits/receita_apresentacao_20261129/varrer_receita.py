"""5a: troca de apresentação da receita (3.01) entre documentos do mesmo exercício. Só lê CSV dos ZIPs da CVM; rodar com python -I.

    python -I varrer_receita.py <raiz_do_projeto> <pasta_de_saida>

Para cada companhia, exercício e escopo (con, ind), junta o 3.01 e suas subcontas no ITR de 1T, 2T e 3T e na DFP, em ÚLTIMO e PENÚLTIMO.
Sinais de troca, conferidos depois caso a caso:
  rotulo      o DS_CONTA do 3.01 muda entre documentos do mesmo exercício;
  subcontas   o conjunto de subcontas 3.01.xx (código e rótulo) muda;
  trimestre   o maior trimestre do ano passa de 3 vezes o menor (trimestres positivos);
  comparativo o PENÚLTIMO do documento do ano seguinte difere mais de 5% do ÚLTIMO original da mesma janela.
"""
import glob, io, os, sys, unicodedata, zipfile
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
files = sorted(glob.glob(os.path.join(root, 'data/research/round3/raw/*.zip'))) + sorted(glob.glob(os.path.join(root, 'data/raw/safras/20261124/*/*.zip')))
COLS = ['CD_CVM', 'DENOM_CIA', 'DT_REFER', 'VERSAO', 'DT_INI_EXERC', 'DT_FIM_EXERC', 'ORDEM_EXERC', 'CD_CONTA', 'DS_CONTA', 'VL_CONTA', 'ESCALA_MOEDA']
parts = []
for f in files:
    b = os.path.basename(f).lower()
    kind, year = b[:3], b[-8:-4]
    if kind not in ('itr', 'dfp'):
        continue
    zf = zipfile.ZipFile(f)
    for scope in ('con', 'ind'):
        n = f'{kind}_cia_aberta_DRE_{scope}_{year}.csv'
        if n not in zf.namelist():
            print('ausente', f, n, file=sys.stderr); continue
        d = pd.read_csv(io.BytesIO(zf.read(n)), sep=';', encoding='latin-1', dtype=str, usecols=lambda c: c in COLS)
        d = d[d.CD_CONTA.str.match(r'^3\.01(\.\d+)?$')].copy()
        d['doc'] = kind.upper(); d['scope'] = scope; d['arquivo'] = os.path.basename(f)
        parts.append(d)
    print(os.path.basename(f), file=sys.stderr)
raw = pd.concat(parts, ignore_index=True)
raw['cvm'] = raw.CD_CVM.str.zfill(6)
raw['VL'] = pd.to_numeric(raw.VL_CONTA) * raw.ESCALA_MOEDA.map({'MIL': 1000.0, 'UNIDADE': 1.0})
raw['VERSAO'] = pd.to_numeric(raw.VERSAO)
# a mesma safra pode trazer o documento em mais de um ZIP: fica a maior versão por documento
raw = raw.sort_values('VERSAO').drop_duplicates(['cvm', 'doc', 'scope', 'DT_REFER', 'ORDEM_EXERC', 'DT_INI_EXERC', 'DT_FIM_EXERC', 'CD_CONTA'], keep='last')
raw.drop(columns=['VL_CONTA', 'CD_CVM']).to_parquet(os.path.join(out, 'receita_3_01.parquet'))

def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return ' '.join(s.replace('/', ' ').split())

cur = raw[raw.ORDEM_EXERC.str.startswith('Ú') | raw.ORDEM_EXERC.str.upper().str.startswith('U')].copy()
cur['ano'] = cur.DT_FIM_EXERC.str[:4]
cur['ytd'] = cur.DT_INI_EXERC.str[5:] == '01-01'
top = cur[cur.CD_CONTA == '3.01']
sub = cur[cur.CD_CONTA != '3.01'].assign(par=lambda x: x.CD_CONTA + ' ' + x.DS_CONTA.map(norm))
subsets = sub.groupby(['cvm', 'scope', 'DT_REFER', 'doc'])['par'].apply(lambda s: ' | '.join(sorted(set(s)))).rename('subcontas').reset_index()
docs = top[top.ytd | (top.doc == 'DFP')].groupby(['cvm', 'scope', 'DT_REFER', 'doc']).agg(nome=('DENOM_CIA', 'first'), rotulo=('DS_CONTA', 'first'),
        ytd=('VL', 'first')).reset_index().merge(subsets, how='left', on=['cvm', 'scope', 'DT_REFER', 'doc'])
docs['ano'] = docs.DT_REFER.str[:4]; docs['mes'] = docs.DT_REFER.str[5:7]
docs = docs[docs.mes.isin(['03', '06', '09', '12'])]
rows = []
for (cvm, scope, ano), g in docs.groupby(['cvm', 'scope', 'ano']):
    g = g.sort_values('mes')
    if g.mes.tolist() != ['03', '06', '09', '12']:
        continue
    y = g.ytd.tolist(); q = [y[0], y[1] - y[0], y[2] - y[1], y[3] - y[2]]
    pos = [v for v in q if v and v > 0]
    labels = sorted(set(g.rotulo.map(norm))); subs = sorted(set(g.subcontas.fillna('')))
    rows.append(dict(cvm=cvm, nome=g.nome.iloc[0], scope=scope, ano=ano, q1=q[0], q2=q[1], q3=q[2], q4=q[3], anual=y[3],
                     rotulo_muda=len(labels) > 1, rotulos=' || '.join(labels), subcontas_mudam=len(subs) > 1,
                     subcontas=' || '.join(f"{m}: {s}" for m, s in zip(g.mes, g.subcontas.fillna(''))),
                     razao_trimestres=(max(pos) / min(pos)) if len(pos) == 4 else None, trimestre_negativo=any(v < 0 for v in q if v is not None)))
anos = pd.DataFrame(rows)
# comparativo: PENÚLTIMO do ano seguinte contra o ÚLTIMO original da mesma janela
prev = raw[~raw.index.isin(cur.index) & (raw.CD_CONTA == '3.01')][['cvm', 'scope', 'doc', 'DT_INI_EXERC', 'DT_FIM_EXERC', 'VL']].rename(columns={'VL': 'comparativo'})
orig = top[['cvm', 'scope', 'doc', 'DT_INI_EXERC', 'DT_FIM_EXERC', 'VL']].rename(columns={'VL': 'original'})
comp = orig.merge(prev, on=['cvm', 'scope', 'doc', 'DT_INI_EXERC', 'DT_FIM_EXERC'])
comp['dif_rel'] = (comp.comparativo - comp.original).abs() / comp.original.abs().clip(lower=1)
comp.to_parquet(os.path.join(out, 'comparativos_3_01.parquet'))
big = comp[comp.dif_rel > 0.05].assign(ano=lambda x: x.DT_FIM_EXERC.str[:4]).groupby(['cvm', 'scope', 'ano']).size().rename('janelas_comparativo_5pct').reset_index()
anos = anos.merge(big, how='left', on=['cvm', 'scope', 'ano']).fillna({'janelas_comparativo_5pct': 0})
anos['sinal_trimestre'] = anos.razao_trimestres.fillna(0) > 3
anos.to_csv(os.path.join(out, 'anos_3_01.csv'), index=False)
flag = anos[anos.rotulo_muda | anos.subcontas_mudam | anos.sinal_trimestre | anos.trimestre_negativo]
flag.to_csv(os.path.join(out, 'sinais_3_01.csv'), index=False)
resumo = {k: int(v) for k, v in dict(anos_completos=len(anos), rotulo_muda=anos.rotulo_muda.sum(), subcontas_mudam=anos.subcontas_mudam.sum(),
          sinal_trimestre=anos.sinal_trimestre.sum(), trimestre_negativo=anos.trimestre_negativo.sum(),
          comparativo_5pct=(anos.janelas_comparativo_5pct > 0).sum(), algum_sinal=len(flag)).items()}
pd.Series(resumo).to_csv(os.path.join(out, 'resumo.csv'))
print(resumo)
print(anos[anos.cvm == '024392'][['scope', 'ano', 'q1', 'q2', 'q3', 'q4', 'rotulo_muda', 'subcontas_mudam', 'razao_trimestres', 'janelas_comparativo_5pct']].to_string())
