"""5d: documentos da mesma pessoa jurídica sob outro código CVM, para todo o universo. Só lê CSV dos ZIPs e do cadastro; rodar com python -I.

    python -I varrer_codigos.py <raiz_do_projeto> <pasta_de_saida>

Uma companhia que troca de código CVM sem trocar de CNPJ é a mesma pessoa jurídica: os documentos do código antigo são dela (Serena Geração, 022110 de 2010
a 2013T2; PRIO Forte, ex-Dommo). A regra proposta, igual para todas: documento com o CNPJ de uma companhia da seleção, sob outro código, entra como dela.
Este script só mede: lista, por companhia da seleção, os documentos dos ZIPs ITR e DFP com o mesmo CNPJ e outro código, e quantos períodos o painel não tem.
Também procura MRS Logística e Equatorial Maranhão no cadastro e nos ZIPs.

Saída: outros_codigos.csv (um documento por linha), resumo_outros_codigos.csv (por companhia e código), procurados.csv.
"""
import glob, io, os, sys, zipfile
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
sel = pd.read_parquet(os.path.join(root, 'data/research/round20/selecao_20261103.parquet'))
sel = sel[sel.included.astype(bool)]
codes = set(sel.company_id.str[-6:])
cad = pd.read_csv(os.path.join(root, 'data/raw/cvm/cad/cad_cia_aberta.csv'), sep=';', encoding='latin-1', dtype=str)
cad['cvm'] = cad.CD_CVM.str.zfill(6); cad['cnpj'] = cad.CNPJ_CIA.str.replace(r'\D', '', regex=True)
files = sorted(glob.glob(os.path.join(root, 'data/research/round3/raw/*.zip'))) + sorted(glob.glob(os.path.join(root, 'data/raw/safras/20261124/*/*.zip')))
idx = []
for f in files:
    b = os.path.basename(f).lower(); kind, year = b[:3], b[-8:-4]
    if kind not in ('itr', 'dfp'):
        continue
    z = zipfile.ZipFile(f); n = f'{kind}_cia_aberta_{year}.csv'
    if n in z.namelist():
        d = pd.read_csv(io.BytesIO(z.read(n)), sep=';', encoding='latin-1', dtype=str)
        d['tipo'] = kind.upper(); idx.append(d)
ix = pd.concat(idx, ignore_index=True)
ix['cvm'] = ix.CD_CVM.str.zfill(6); ix['cnpj'] = ix.CNPJ_CIA.str.replace(r'\D', '', regex=True)
ix = ix.drop_duplicates(['cvm', 'tipo', 'DT_REFER', 'VERSAO', 'ID_DOC'])
own = ix[ix.cvm.isin(codes)][['cnpj', 'cvm']].drop_duplicates().rename(columns={'cvm': 'cvm_selecao'})
own = pd.concat([own, cad[cad.cvm.isin(codes)][['cnpj', 'cvm']].rename(columns={'cvm': 'cvm_selecao'}),
                 sel.assign(cvm_selecao=sel.company_id.str[-6:], cnpj=sel.cnpj_digits)[['cnpj', 'cvm_selecao']]]).drop_duplicates()
other = ix.merge(own, on='cnpj').query('cvm != cvm_selecao')
other = other[~other.cvm.isin(codes)]  # um código que é ele mesmo da seleção é outra companhia do universo (D1), não antecessora
panel = pd.read_parquet(os.path.join(root, 'data/exports/v17_20261030/painel_fundamentos.parquet'), columns=['company_id', 'reference_date'])
panel['cvm_selecao'] = panel.company_id.str[-6:]; panel['DT_REFER'] = panel.reference_date.astype(str).str[:10]; panel['no_painel'] = True
other = other.merge(panel[['cvm_selecao', 'DT_REFER', 'no_painel']], on=['cvm_selecao', 'DT_REFER'], how='left').fillna({'no_painel': False})
other = other.merge(cad[['cvm', 'DENOM_SOCIAL', 'SIT', 'DT_REG', 'DT_CANCEL']].drop_duplicates('cvm'), on='cvm', how='left')
other.sort_values(['cvm_selecao', 'cvm', 'DT_REFER', 'tipo']).to_csv(os.path.join(out, 'outros_codigos.csv'), index=False)
other['DENOM_SOCIAL'] = other.DENOM_SOCIAL.fillna(other.DENOM_CIA)  # código fora do cadastro (pré-registro, como o 902123 da Multilaser): nome do próprio documento
res = other.groupby(['cvm_selecao', 'cvm', 'DENOM_SOCIAL'], dropna=False).agg(
    documentos=('ID_DOC', 'nunique'), datas=('DT_REFER', 'nunique'), primeira=('DT_REFER', 'min'), ultima=('DT_REFER', 'max'),
    datas_fora_do_painel=('DT_REFER', lambda s: s[~other.loc[s.index, 'no_painel'].astype(bool)].nunique())).reset_index()
res.to_csv(os.path.join(out, 'resumo_outros_codigos.csv'), index=False)
look = cad[cad.DENOM_SOCIAL.str.contains('MRS LOG|EQUATORIAL MARANH|COMPANHIA ENERGETICA DO MARANH|CEMAR', case=False, na=False)]
look = look[['cvm', 'cnpj', 'DENOM_SOCIAL', 'SIT', 'CATEG_REG', 'TP_MERC', 'SETOR_ATIV']].drop_duplicates()
look['documentos_zip'] = look.cvm.map(ix.groupby('cvm').ID_DOC.nunique()).fillna(0).astype(int)
look['na_selecao'] = look.cvm.isin(codes)
look.to_csv(os.path.join(out, 'procurados.csv'), index=False)
print(res.to_string()); print(look.to_string())
