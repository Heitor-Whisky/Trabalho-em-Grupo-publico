"""E5z2, segunda consulta: causa nas linhas (tesouraria_para_leitura_*), temporal por corte (NA só até o documento seguinte), contexto das companhias fora da lista.
Uso: e5z2_consulta2.py <controle _r27> <e5z2> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
A, N, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]) / 'dados', Path(sys.argv[3]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_tbl_rows(300); pl.Config.set_fmt_str_lengths(60)
def p(t, x): print('\n###', t); print(x)
KL = ['company_id', 'finalidade', 'ano_mes']
CA = pl.read_parquet(A / 'capitalizacao_documental.parquet'); CN = pl.read_parquet(N / 'capitalizacao_documental.parquet')
tl = [x for x in CN.columns if x.startswith('tesouraria_para_leitura')]
print('colunas de leitura:', tl, '| no controle:', [x for x in CA.columns if x.startswith('tesouraria_para_leitura')])
L = CA.select(*KL, 'me_documental', *tl).join(CN.select(*KL, 'me_documental', *tl), on=KL, how='full', suffix='_n', coalesce=True)
na = L.filter(c('me_documental').is_not_null() & c('me_documental_n').is_null())
p(f'linhas que viram NA ({na.height}) por causa de leitura na E5z2', na.group_by(*[x + '_n' for x in tl]).agg(pl.len(), c('company_id').n_unique().alias('cias'), c('company_id').unique().sort().str.join(' ').alias('lista')))
p('linhas que viram NA, por companhia e causa', na.group_by('company_id', *[x + '_n' for x in tl]).agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id'))
for t in tl:
    x = CN.filter(c(t).cast(pl.String).str.contains('acima_de_10pct'))
    p(f'linhas da E5z2 com a causa nova em {t}: {x.height}', x.select(*KL, 'me_documental', t).sort(*KL))
# temporal
TA = pl.read_parquet(A / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String))
TN = pl.read_parquet(N / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String))
print('colunas temporal:', TN.columns)
p('temporal: estados, controle', TA.group_by('estado_tesouraria').agg(pl.len()).sort('estado_tesouraria'))
p('temporal: estados, E5z2', TN.group_by('estado_tesouraria').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('estado_tesouraria'))
K = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
D = pl.read_parquet(N / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)).select(*K, c('estado_tesouraria').alias('estado_final'), c('tesouraria').alias('tes_final'))
ind = TN.filter(c('estado_tesouraria').str.starts_with('indeterminada_'))
pos = ind.select(*K).unique().join(D, on=K, how='left')
p(f'temporal E5z2: posições com algum corte indeterminado: {pos.height}, cias {pos["company_id"].n_unique()}; por estado final no documento', pos.group_by(c('estado_final').str.starts_with('indeterminada_').alias('final_indeterminada')).agg(pl.len(), c('company_id').n_unique().alias('cias')))
temp = pos.filter(~c('estado_final').str.starts_with('indeterminada_'))
TT = TN.join(temp.select(*K), on=K).select(*K, 'data_pub', 'estado_desde', 'estado_ate', 'tesouraria', 'estado_tesouraria').sort(*K, 'estado_desde')
TT.write_csv(O / 'temporal_na_ate_confirmar.csv')
p(f'posições NA só até um documento posterior (temporal indeterminada, final não): {temp.height}, cias {temp["company_id"].n_unique()}', TT)
p('causas temporais dessas posições', TN.join(temp.select(*K), on=K).filter(c('estado_tesouraria').str.starts_with('indeterminada_')).group_by('estado_tesouraria').agg(pl.len(), c('company_id').n_unique().alias('cias')))
# contexto das companhias fora da lista e dos casos
CTX = ['BR_CVM_004537', 'BR_CVM_011991', 'BR_CVM_016101', 'BR_CVM_016390', 'BR_CVM_016632', 'BR_CVM_021148', 'BR_CVM_021440', 'BR_CVM_022187', 'BR_CVM_016705', 'BR_CVM_003549', 'BR_CVM_004448', 'BR_CVM_011312', 'BR_CVM_006173', 'BR_CVM_019615']
DA = pl.read_parquet(A / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
EM = pl.read_parquet(A / 'acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
emk = [x for x in ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao'] if x in EM.columns]
emv = 'emitidas' if 'emitidas' in EM.columns else [x for x in EM.columns if 'emitid' in x or 'quantidade' in x][0]
FR = pl.read_parquet(A / 'acoes_docs_tesouraria_fre_para_leitura.parquet')
print('colunas fre_para_leitura:', FR.columns)
for cid in CTX:
    x = DA.filter(c('company_id') == cid).join(EM.select(*emk, c(emv).alias('emitidas')), on=emk, how='left')
    lines = L.filter(c('company_id') == cid, c('me_documental').is_not_null() & c('me_documental_n').is_null())
    if lines.height:
        lo, hi = lines['ano_mes'].min(), lines['ano_mes'].max()
    alvo = TN.filter(c('company_id') == cid, c('estado_tesouraria').str.starts_with('indeterminada_')).select('data_ref').unique()
    if alvo.height == 0 and x.filter(c('estado_tesouraria').str.starts_with('indeterminada_')).height == 0 and lines.height == 0:
        d0, d1 = None, None
    dr = pl.concat([alvo['data_ref'], DA.join(pl.read_parquet(N / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)).select(*K, c('tesouraria').alias('tn')), on=K).filter(c('company_id') == cid, ~c('tesouraria').eq_missing(c('tn')))['data_ref']])
    if dr.len():
        d0, d1 = dr.min(), dr.max()
        x = x.filter((c('data_ref') >= pl.lit(d0).dt.offset_by('-15mo')) & (c('data_ref') <= pl.lit(d1).dt.offset_by('15mo')))
    p(f'contexto {cid}: posições de todas as fontes no controle (janela ±15 meses das posições alteradas)' + (f'; linhas NA {lines.height} de {lo} a {hi}' if lines.height else ''),
      x.select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'escala_corrigida_x1000', 'estado_tesouraria', 'emitidas').sort('especie', 'data_ref', 'data_pub').head(60))
    p(f'contexto {cid}: temporal E5z2 (estados indeterminados por corte)', TN.filter(c('company_id') == cid, c('estado_tesouraria').str.starts_with('indeterminada_')).select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'estado_desde', 'estado_ate', 'tesouraria', 'estado_tesouraria').sort('data_ref', 'estado_desde'))
