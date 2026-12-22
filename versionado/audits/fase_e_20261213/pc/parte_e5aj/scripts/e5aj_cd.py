"""E5aj C (012653, tesouraria e a bonificação de 07/05/2024) e D (016101, aumento de 115.936.297 para 134.576 mil ON). Só o que está no PC.
Lê: acoes_docs_tesouraria e acoes_docs_fluxos do pacote, fre_tesouraria da camada, trechos XML do RAD (17.1, 17.2, 17.3 e tesouraria), composição do capital dos ITR
(ações em tesouraria) e o índice do IPE (protocolos). Uso: e5aj_cd.py <pacote> <rad> <dir_itr> <dir_ipe> <saida>"""
import sys, os, io, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import polars as pl
from e5aj_comum import trechos, literal
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(120); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(90)
c = pl.col
PK, RAD, ITR, IPE, OUT = sys.argv[1:6]
def zcsv(arq, membro):
    z = zipfile.ZipFile(arq)
    nome = next(n for n in z.namelist() if n.endswith(membro))
    return pl.read_csv(io.BytesIO(z.read(nome)), separator=';', encoding='latin1', infer_schema_length=0)
def itr_comp(cvm, anos):
    out = []
    for a in anos:
        arq = f'{ITR}/itr_cia_aberta_{a}.zip'
        if not os.path.exists(arq): continue
        ix = zcsv(arq, f'itr_cia_aberta_{a}.csv').filter(c('CD_CVM').cast(pl.Int64) == cvm)
        cp = zcsv(arq, f'itr_cia_aberta_composicao_capital_{a}.csv').join(ix.select('CNPJ_CIA', 'DT_REFER', 'VERSAO', 'ID_DOC', 'DT_RECEB'), on=['CNPJ_CIA', 'DT_REFER', 'VERSAO'], how='inner')
        out.append(cp)
    return pl.concat(out, how='diagonal_relaxed') if out else pl.DataFrame()
def ipe(cvm, de, ate):
    out = []
    for a in range(int(de[:4]), int(ate[:4]) + 1):
        arq = f'{IPE}/ipe_cia_aberta_{a}.zip'
        if os.path.exists(arq):
            out.append(zcsv(arq, f'ipe_cia_aberta_{a}.csv').filter(c('Codigo_CVM').cast(pl.Int64) == cvm))
    x = pl.concat(out, how='diagonal_relaxed')
    return x.filter(c('Data_Entrega').is_between(pl.lit(de), pl.lit(ate))).sort('Data_Entrega')
def rad_docs(cid, de, ate):
    idx = pl.read_parquet(PK + '/dados/fre_indice_versoes.parquet').filter(c('company_id') == cid)
    col = next(k for k in ('doc_id', 'ID_DOC', 'id_doc', 'id_rad') if k in idx.columns)
    dcol = next((k for k in ('data_entrega', 'DT_RECEB', 'data_pub', 'data_receb') if k in idx.columns), None)
    if dcol:
        idx = idx.filter(c(dcol).cast(pl.Utf8).is_between(pl.lit(de), pl.lit(ate)))
    return sorted(set(idx[col].cast(pl.Utf8).to_list()), key=int)
def mostra_rad(docs, sufixos, rot):
    lin = []
    for doc in docs:
        for suf in sufixos:
            r = trechos(RAD, doc, suf)
            if r is None:
                print(doc, suf, 'sem trecho no RAD'); continue
            for nome, sha, ent, regs in r:
                for kv in regs:
                    print(doc, ent, suf.replace('fre__', '').replace('.xml', ''), literal(kv)[:330])
                    lin.append({'doc_id': doc, 'entrega': ent, 'arquivo': nome, 'sha256_xml': sha, 'trecho_literal': literal(kv)})
    pl.DataFrame(lin, schema={'doc_id': pl.String, 'entrega': pl.String, 'arquivo': pl.String, 'sha256_xml': pl.String, 'trecho_literal': pl.String}).write_csv(f'{OUT}/{rot}_rad.csv')
# ---------------- C
print('######## C. 012653')
t = pl.read_parquet(PK + '/dados/acoes_docs_tesouraria.parquet').filter(c('company_id') == 'BR_CVM_012653', c('data_ref').cast(pl.Utf8).is_between(pl.lit('2023-09-01'), pl.lit('2025-06-30')))
print(t.select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'base_tesouraria').unique().sort('data_ref', 'especie'))
ft = pl.read_parquet(PK + '/camada_dados/dados/fre_tesouraria.parquet')
print('camada fre_tesouraria colunas:', ft.columns)
ft = ft.filter(c('company_id') == 'BR_CVM_012653'); print(ft.tail(40)); ft.write_csv(OUT + '/C_camada_fre_tesouraria.csv')
ci = itr_comp(12653, [2023, 2024, 2025])
print('ITR composição do capital (tesouraria):'); print(ci.sort('DT_REFER')); ci.write_csv(OUT + '/C_itr_composicao_012653.csv')
docs = rad_docs('BR_CVM_012653', '2023-06-01', '2025-12-31'); print('FRE no RAD (012653, 2023-06 a 2025):', docs)
mostra_rad(docs, ['Tesouraria.xml', 'fre__DesdobramentoGrupamentoBonificacao.xml'], 'C_012653')
ip = ipe(12653, '2024-02-01', '2024-09-30')
print('IPE 012653, 02 a 09/2024:'); print(ip.select('Data_Entrega', 'Data_Referencia', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Protocolo_Entrega', 'Versao'))
ip.write_csv(OUT + '/C_ipe_012653_2024.csv')
# ---------------- D
print('\n######## D. 016101')
docs = rad_docs('BR_CVM_016101', '2024-09-01', '2025-12-31'); print('FRE no RAD (016101):', docs)
mostra_rad(docs, ['fre__AumentoCapitalEmissor.xml', 'fre__CapitalSocial.xml', 'fre__DesdobramentoGrupamentoBonificacao.xml'], 'D_016101')
for t in ('acoes_docs_fluxos', 'reorganizacoes_fluxos_incorporacao', 'fluxos_conflitantes_entre_fre', 'fluxos_base_posterior_ao_evento'):
    try:
        x = pl.read_parquet(f'{PK}/dados/{t}.parquet').filter(c('company_id') == 'BR_CVM_016101')
        print(f'\n{t}: {x.height}'); print(x.tail(30)); x.write_csv(f'{OUT}/D_{t}.csv')
    except Exception as e:
        print(t, e)
ci = itr_comp(16101, [2024, 2025]); print('ITR composição 016101:'); print(ci.sort('DT_REFER')); ci.write_csv(OUT + '/D_itr_composicao_016101.csv')
ip = ipe(16101, '2024-09-01', '2025-09-30')
print('IPE 016101, 09/2024 a 09/2025:'); print(ip.select('Data_Entrega', 'Data_Referencia', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Protocolo_Entrega', 'Versao'))
ip.write_csv(OUT + '/D_ipe_016101.csv')
