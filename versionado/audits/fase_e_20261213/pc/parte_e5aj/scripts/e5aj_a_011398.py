"""E5aj A: por que o grupamento de 100 para 1 da 011398 (01/2015) não está em camada_dados/dados/eventos.parquet.
Mostra o 17.3 dos FRE da companhia (tabela da camada e XML do RAD), o que o v2_05 fez (casado, descartado, ex_nao_localizado, fora), a linha curada do e01,
a data ex documentada (eventos_data_ex_2_25) e os pregões em volta. Uso: e5aj_a_011398.py <pacote> <fontes_versao> <repo> <rad> <saida>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import polars as pl
from e5aj_comum import trechos, literal
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(80)
c = pl.col
PK, FON, REPO, RAD, OUT = sys.argv[1:6]
CID = 'BR_CVM_011398'
CAM = PK + '/camada_dados/dados'
for t in ('fre_desdobramento', 'fre_desdobramento_classe', 'eventos_fre_descartados', 'eventos', 'eventos_inferidos', 'eventos_outros'):
    try:
        x = pl.read_parquet(f'{CAM}/{t}.parquet').filter(c('company_id') == CID)
    except Exception as e:
        print(t, 'erro', e); continue
    print(f'\n### camada {t}: {x.height} linhas'); print(x)
    x.write_csv(f'{OUT}/A_camada_{t}.csv')
print('\n### e01: eventos_ledger e eventos_composicao (pacote)')
print(pl.read_parquet(PK + '/dados/eventos_ledger.parquet').filter(c('company_id') == CID).select('evento_id', 'classe', 'data_ex', 'label', 'razao', 'fontes', 'status_data_ex', 'data_aprovacao', 'data_ex_documentada'))
for arq in (FON + '/brpr3_2023/eventos_curados.csv', FON + '/recuperacoes_v25/aplicar/eventos_curados_v25.csv', PK + '/fontes/recuperacoes_v25/aplicar/eventos_curados_v25.csv'):
    if os.path.exists(arq):
        x = pl.read_csv(arq, infer_schema_length=0).filter(c('company_id') == CID)
        print('\n### curados', arq, x.height)
        for r in x.iter_rows(named=True):
            print(r)
dx = REPO + '/versionado/insumos/ff3/eventos_data_ex_2_25.csv'
x = pl.read_csv(dx, infer_schema_length=0)
print('\n### eventos_data_ex_2_25.csv: colunas', x.columns, '| linhas da 011398:', x.filter(c('company_id') == CID).height if 'company_id' in x.columns else 'sem company_id')
print(x.filter(c('company_id') == CID) if 'company_id' in x.columns else x.head(3))
idx = pl.read_parquet(PK + '/dados/fre_indice_versoes.parquet')
print('\nfre_indice_versoes colunas:', idx.columns)
ids = idx.filter(c('company_id') == CID)
print(ids.head(60))
col_id = next(k for k in ('doc_id', 'ID_DOC', 'id_doc', 'id_rad') if k in ids.columns)
lin = []
print('\n### 17.3 nos XML do RAD (FRE da 011398)')
for doc in sorted(set(ids[col_id].cast(pl.Utf8).to_list()), key=int):
    r = trechos(RAD, doc, 'fre__DesdobramentoGrupamentoBonificacao.xml')
    if r is None:
        print(doc, 'sem trecho no RAD'); continue
    for nome, sha, ent, regs in r:
        print(doc, ent, nome, len(regs), 'registros')
        for kv in regs:
            print('   ', literal(kv)[:400]); lin.append({'doc_id': doc, 'entrega': ent, 'arquivo': nome, 'sha256_xml': sha, 'trecho_literal': literal(kv)})
pl.DataFrame(lin, schema={'doc_id': pl.String, 'entrega': pl.String, 'arquivo': pl.String, 'sha256_xml': pl.String, 'trecho_literal': pl.String}).write_csv(OUT + '/A_fre_17_3_rad.csv')
print('\n### pregões da camada, 011398, 12/2014 a 02/2015')
p = pl.read_parquet(CAM + '/pregoes.parquet').filter(c('company_id') == CID, c('data').is_between(pl.date(2014, 12, 15), pl.date(2015, 2, 15)))
print(p.columns); print(p.sort('ticker', 'data').select([k for k in ('ticker', 'classe', 'data', 'close', 'close_per_unit', 'marca_ex', 'dist_number', 'trades_count') if k in p.columns]))
