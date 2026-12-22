"""E5ax: contagens para o LEIA_ME. Só leitura. a) nomes das tabelas de dados/ só num dos pacotes (contra a _r52 e contra a _e5aw); b) os documentos livrados
da _e5ax; c) as linhas da livrados_triagem só na _e5aw, por documento e por passada (na _e5aw); d) linhas por passada na _e5aw.
Uso: e5ax_contagens.py <pacote_r52> <pacote_e5aw> <pacote_e5ax> <dif_acoes_docs_livrados_triagem.csv contra a _e5aw>"""
import sys
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(220); pl.Config.set_tbl_hide_dataframe_shape(True); pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_hide_column_data_types(True)
c = pl.col
R, W, X, DIF = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
nx = {f.name for f in (X / 'dados').glob('*.parquet')}
for nome, P in (('_r52', R), ('_e5aw', W)):
    n = {f.name for f in (P / 'dados').glob('*.parquet')}
    print(f'a) contra a {nome}: só na referência {sorted(n - nx)} | só na _e5ax {sorted(nx - n)}')
K = ['company_id', 'tipo_doc', 'doc_id', 'versao']
print('b) documentos livrados na _e5ax:'); print(pl.read_parquet(X / 'dados/acoes_docs_livrados_triagem.parquet').group_by(K).agg(c('especie').unique().sort().str.join('/'), pl.len().alias('linhas')).sort(K))
w = pl.read_parquet(W / 'dados/acoes_docs_livrados_triagem.parquet')
print('d) _e5aw, linhas por passada:', w.group_by('passada').len().sort('passada').rows())
d = pl.read_csv(DIF, infer_schema_length=0)
print('c) linhas só na _e5aw (diferença nas colunas comuns), por documento:'); print(d.group_by('company_id', 'tipo_doc', 'doc_id', '_lado').len().sort('company_id', 'doc_id'))
x = pl.read_parquet(X / 'dados/acoes_docs_livrados_triagem.parquet'); cols = [k for k in x.columns if k in w.columns]
wf = w.filter(c('passada') == 'final').select(cols)
print('e) passada final da _e5aw x _e5ax: linhas', wf.height, x.height, '| só na _e5aw', wf.join(x.select(cols), on=cols, how='anti', nulls_equal=True).height, '| só na _e5ax', x.select(cols).join(wf, on=cols, how='anti', nulls_equal=True).height)
wp = w.filter(c('passada') == 'primeira')
print('f) documentos da primeira passada da _e5aw que não são livrados na final:'); print(wp.join(wf.select(K).unique(), on=K, how='anti').group_by(K).len().sort(K))
