"""E5aj C (012653, tesouraria na bonificação de 07/05/2024) e D/D2/D3 (016101, aumento de 115.936.297 para 134.576 mil ON e o 17.1 dos FRE 146498 e 147220).
Fontes no PC: pacote (acoes_docs_*), camada (fre_tesouraria), zips do FRE da CVM (membro e sha256), trechos XML do RAD (InformacoesCapitalSocial_1, sha256 conferido
contra trechos.csv), composição do capital dos ITR e índice do IPE. Substitui e5aj_cd.py, que lia o RAD pelo formato antigo e filtrava mal a data.
Uso: e5aj_cd2.py <pacote> <rad> <dir_fre_zips> <dir_itr> <dir_ipe> <saida>"""
import sys, os, io, csv, json, zipfile, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import polars as pl
from e5aj_comum import trechos, literal
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(150); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(120)
c = pl.col
PK, RAD, FRE, ITR, IPE, OUT = sys.argv[1:7]
idx = pl.read_parquet(PK + '/dados/fre_indice_versoes.parquet')
def cnpj_fmt(cid):
    s = idx.filter(c('company_id') == cid)['cnpj14'][0]
    return f'{s[:2]}.{s[2:5]}.{s[5:8]}/{s[8:12]}-{s[12:]}', s
def zmembros(arq, filtro):
    z = zipfile.ZipFile(arq)
    for n in z.namelist():
        if filtro(n):
            b = z.read(n); yield n, hashlib.sha256(b).hexdigest(), b
def fre_csv(cid, anos, filtro, rot):
    cf, _ = cnpj_fmt(cid); out = []
    for a in anos:
        arq = f'{FRE}/fre_cia_aberta_{a}.zip'
        if not os.path.exists(arq): continue
        for n, s, b in zmembros(arq, filtro):
            x = pl.read_csv(io.BytesIO(b), separator=';', encoding='latin1', infer_schema_length=0)
            col = next((k for k in x.columns if k.startswith('CNPJ')), None)
            if col is None: continue
            y = x.filter(c(col) == cf)
            print(f'{a} {n} (sha256 {s}): {y.height} linhas da companhia')
            if y.height:
                print(y); out.append(y.with_columns(pl.lit(n).alias('membro_zip'), pl.lit(s).alias('sha256_membro')))
    if out:
        pl.concat(out, how='diagonal_relaxed').write_csv(f'{OUT}/{rot}.csv')
def zcsv(arq, membro):
    z = zipfile.ZipFile(arq); nome = next(n for n in z.namelist() if n.endswith(membro))
    return pl.read_csv(io.BytesIO(z.read(nome)), separator=';', encoding='latin1', infer_schema_length=0)
def itr_comp(cvm, anos, rot):
    out = []
    for a in anos:
        arq = f'{ITR}/itr_cia_aberta_{a}.zip'
        if not os.path.exists(arq): continue
        ix = zcsv(arq, f'itr_cia_aberta_{a}.csv').filter(c('CD_CVM').cast(pl.Int64) == cvm)
        out.append(zcsv(arq, f'itr_cia_aberta_composicao_capital_{a}.csv').join(ix.select('CNPJ_CIA', 'DT_REFER', 'VERSAO', 'ID_DOC', 'DT_RECEB'), on=['CNPJ_CIA', 'DT_REFER', 'VERSAO'], how='inner'))
    x = pl.concat(out, how='diagonal_relaxed').sort('DT_REFER', 'VERSAO')
    print(x.drop('CNPJ_CIA', 'DENOM_CIA')); x.write_csv(f'{OUT}/{rot}.csv')
def ipe(cvm, de, ate, rot):
    out = []
    for a in range(int(de[:4]), int(ate[:4]) + 1):
        arq = f'{IPE}/ipe_cia_aberta_{a}.zip'
        if os.path.exists(arq):
            z = zipfile.ZipFile(arq); txt = z.read(f'ipe_cia_aberta_{a}.csv').decode('latin1')
            rows = [r for r in csv.DictReader(io.StringIO(txt), delimiter=';') if r['Codigo_CVM'].strip().lstrip('0') == str(cvm)]
            out.append(pl.DataFrame(rows, schema={k: pl.String for k in rows[0]})) if rows else None
    x = pl.concat(out, how='diagonal_relaxed').filter(c('Data_Entrega').is_between(pl.lit(de), pl.lit(ate))).sort('Data_Entrega')
    print(x.select('Data_Entrega', 'Data_Referencia', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Protocolo_Entrega', 'Versao')); x.write_csv(f'{OUT}/{rot}.csv')
def rad_capital(cid, de, rot):
    pref = cid[-6:]; lin = []
    for r in csv.DictReader(open(f'{RAD}/trechos.csv', encoding='utf-8')):
        t = json.loads(r['trechos_sha256'] or '{}')
        if r['data_entrega_lista'] < de or not any(k.startswith(pref) for k in t): continue
        res = trechos(RAD, r['id_rad'], 'InformacoesCapitalSocial_1') or []
        for nome, sha, ent, regs in res:
            for kv in regs:
                L = literal(kv); print(r['id_rad'], ent, L[:400])
                lin.append({'doc_id': r['id_rad'], 'entrega': ent, 'arquivo': nome, 'sha256_xml': sha, 'trecho_literal': L})
    pl.DataFrame(lin, schema={k: pl.String for k in ('doc_id', 'entrega', 'arquivo', 'sha256_xml', 'trecho_literal')}).write_csv(f'{OUT}/{rot}.csv')
# ---------------- C
print('######## C. 012653')
t = pl.read_parquet(PK + '/dados/acoes_docs_tesouraria.parquet').filter(c('company_id') == 'BR_CVM_012653', c('data_ref').cast(pl.Utf8).is_between(pl.lit('2023-09-01'), pl.lit('2025-06-30')))
print(t.select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'base_tesouraria', 'data_ref_efetiva').unique().sort('data_ref', 'especie'))
ft = pl.read_parquet(PK + '/camada_dados/dados/fre_tesouraria.parquet'); print('camada fre_tesouraria colunas:', ft.columns)
ft = ft.filter(c('company_id') == 'BR_CVM_012653'); print('linhas:', ft.height, '| última Data_Referencia:', ft['Data_Referencia'].max()); ft.write_csv(OUT + '/C_camada_fre_tesouraria.csv')
print('\nFRE (zips da CVM), membros de tesouraria/valores mantidos:')
fre_csv('BR_CVM_012653', [2023, 2024, 2025], lambda n: 'tesour' in n.lower() or 'mantido' in n.lower(), 'C_fre_zip_tesouraria_012653')
print('\nITR, composição do capital 012653:'); itr_comp(12653, [2023, 2024, 2025], 'C_itr_composicao_012653')
print('\nIPE 012653, 02 a 12/2024:'); ipe(12653, '2024-02-01', '2024-12-31', 'C_ipe_012653_2024')
# ---------------- D
print('\n######## D. 016101')
print('RAD, InformacoesCapitalSocial_1 (17.1) desde 09/2024:'); rad_capital('BR_CVM_016101', '2024-09-01', 'D_rad_17_1_016101')
print('\nFRE (zips da CVM), capital social e aumentos:')
fre_csv('BR_CVM_016101', [2024, 2025], lambda n: 'capital_social' in n.lower() and 'desdobramento' not in n.lower(), 'D_fre_zip_capital_016101')
for tb in ('acoes_docs_fluxos', 'acoes_docs_emitidas'):
    x = pl.read_parquet(f'{PK}/dados/{tb}.parquet').filter(c('company_id') == 'BR_CVM_016101')
    if 'data_ref' in x.columns:
        x = x.filter(c('data_ref').cast(pl.Utf8) >= '2024-06-01')
    print(f'\n{tb}: {x.height}'); print(x); x.write_csv(f'{OUT}/D_{tb}.csv')
print('\nITR, composição 016101:'); itr_comp(16101, [2024, 2025], 'D_itr_composicao_016101')
print('\nIPE 016101, 09/2024 a 12/2025:'); ipe(16101, '2024-09-01', '2025-12-31', 'D_ipe_016101')
