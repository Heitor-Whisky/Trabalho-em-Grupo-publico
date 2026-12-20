"""E5q: volume do que falta, já sem os documentos presentes no PC com composição; resumo das linhas NA e do exercício fora de dezembro.
Uso: e5q_volume.py <pacote E5p> <saída da e5q>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; N, O = Path(sys.argv[1]), Path(sys.argv[2])
D = pl.read_csv(O / 'documentos_a_buscar.csv', infer_schema_length=None); K = pl.read_csv(O / 'c_ja_no_pc.csv', infer_schema_length=None).filter(c('conteudo') == 'com composição')
D = D.join(K.select('ID_DOC', ja_no_pc=pl.lit(True)), on='ID_DOC', how='left').with_columns(c('ja_no_pc').fill_null(False)).sort('company_id', 'ano', 'versao')
D = D.with_columns(primeira=(c('versao') == c('versao').min().over('company_id', 'ano')), ultima=(c('versao') == c('versao').max().over('company_id', 'ano'))); D.write_csv(O / 'documentos_a_buscar.csv')
def t(n, f):
    x = D.filter(f & ~c('ja_no_pc')); print(f"{n}: {x.height} documentos, {x.select('company_id', 'ano').n_unique()} companhia-anos, {x['company_id'].n_unique()} companhias, {x['mb'].sum() / 1e3:.1f} GB")
u = c('usada'); t('linhas NA', c('afeta_linha_na')); t('primeira versão, com linha', u & c('primeira')); t('última versão, com linha', u & c('ultima')); t('primeira e última, com linha', u & (c('primeira') | c('ultima'))); t('todas as versões, com linha', u); t('todas, com e sem linha', pl.lit(True))
print('companhia-anos com linha sem nenhuma versão no PC', D.filter(u).group_by('company_id', 'ano').agg(c('ja_no_pc').any()).filter(~c('ja_no_pc')).height)
R = pl.read_csv('C:/motor_execucoes/fre_versoes_rad_20261207/trechos.csv', infer_schema_length=0).filter(c('tipo_doc') == 'DFP'); print('trecho guardado por DFP, KB médio', round(R['bytes_trechos'].cast(pl.Int64).mean() / 1e3))
G = pl.read_csv(O / 'grade_companhia_ano.csv', infer_schema_length=None, try_parse_dates=True).filter((c('situacao') == 'exercicio_em_outra_data') & c('usada'))
I = pl.read_parquet(N / 'dados/cadeia_entradas_itr.parquet').filter(c('tipo_doc') == 'DFP').select('company_id', outra_data='data_ref', dfp=pl.lit(True)).unique()
print('exercício fora de dezembro', G.join(I, on=['company_id', 'outra_data'], how='left').group_by('company_id').agg(c('ano').len().alias('anos'), c('dfp').is_not_null().sum().alias('com_dfp'), c('outra_data').max()).sort('company_id').rows())
