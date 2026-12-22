"""E5ax, itens (1) a (3): o que a rodada final do PR 147 (7db0bdce) muda nas tabelas do e02 e do e04 contra uma referência (_r52 ou _e5aw). Só leitura.
(1) acoes_docs_livrados_triagem: cada documento livrado, por passada (primeira = a do fre_fora, final) e corte, com o vizinho que sobrou e a razão;
(2) a lista para leitura (livrado_para_leitura) e as linhas da capitalização que usam âncora livrada (ancora_livrada_da_triagem_ON/PN, ancora_livrada_para_leitura_ON/PN);
(3) para cada tabela de dados/ presente nas duas: linhas só na _r52 e só na _e5ax (nas colunas comuns); nas tabelas com chave de documento, as colunas que mudam por chave.
Uso: e5ax_registro.py <pacote_referencia> <pacote_e5ax> <saida> [rótulo da referência, padrão r52]"""
import sys, os, hashlib, functools, builtins
print = functools.partial(builtins.print, flush=True)
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(120); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(330); pl.Config.set_fmt_str_lengths(70); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]); OUT.mkdir(parents=True, exist_ok=True)
REF = sys.argv[4] if len(sys.argv) > 4 else 'r52'
CH = ["company_id", "especie", "tipo_doc", "doc_id", "versao"]

print('### (1) documentos livrados da triagem (acoes_docs_livrados_triagem)')
L = pl.read_parquet(PB / 'dados/acoes_docs_livrados_triagem.parquet')
if 'passada' not in L.columns: L = L.with_columns(pl.lit('final').alias('passada'))  # E5ax: a tabela perdeu a coluna passada (a regra vale só na triagem final)
print('linhas:', L.height, '| por passada:', L.group_by('passada').len().sort('passada').rows())
D = L.group_by('passada', *CH).agg(c('corte').min().alias('primeiro_corte'), c('corte').max().alias('ultimo_corte'), c('corte').len().alias('n_cortes'),
                                   c('data_ref_efetiva').first(), c('data_pub').first(), c('emitidas').first(), c('livrado_do_documento').unique().sort().str.join(' ; '),
                                   c('livrado_ln_razao').first(), c('vizinho_restante').unique().drop_nulls().sort().str.join(' ; '), c('ln_razao_restante').first(),
                                   c('livrado_para_leitura').unique().drop_nulls().sort().str.join(' ; ')).sort('passada', *CH)
print('documentos livrados:', D.select(CH).unique().height, '| por passada:', D.group_by('passada').len().sort('passada').rows())
print(D.with_columns(pl.col('livrado_ln_razao').exp().alias('razao_livrado'), pl.col('ln_razao_restante').exp().alias('razao_restante')).drop('livrado_ln_razao', 'ln_razao_restante'))
D.write_csv(OUT / 'livrados_triagem.csv')

print('\n### (2) lista para leitura')
P_ = D.filter(c('livrado_para_leitura') != '')
print('documentos para leitura:', P_.select(CH).unique().height); print(P_.select('passada', *CH, 'data_ref_efetiva', 'emitidas', 'livrado_do_documento', 'vizinho_restante', 'livrado_para_leitura'))
A = pl.read_parquet(PA / 'dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB / 'dados/capitalizacao_documental.parquet')
K = ['company_id', 'ano_mes', 'finalidade']
liv_cols = [x for x in B.columns if x.startswith('ancora_livrada')]
print('colunas novas na capitalização:', [x for x in B.columns if x not in A.columns])
u = B.filter(pl.any_horizontal(c(x).is_not_null() for x in liv_cols)) if liv_cols else B.clear()
j = u.join(A.select(*K, c('me_documental').alias(f'me_{REF}')), on=K, how='left')
print('linhas com âncora livrada:', u.height, '| com âncora para leitura:', u.filter(pl.any_horizontal(c(x).is_not_null() for x in liv_cols if 'leitura' in x)).height if liv_cols else 0)
print(j.select(*K, *liv_cols, f'me_{REF}', 'me_documental', 'mktcap_serie_v2').sort(K))
j.select(*K, *liv_cols, f'me_{REF}', 'me_documental', 'mktcap_serie_v2').write_csv(OUT / 'linhas_com_ancora_livrada.csv')

print('\n### (3) tabelas de dados/: o que muda (colunas comuns)')
for f in sorted((PA / 'dados').glob('*.parquet')):
    g = PB / 'dados' / f.name
    if not g.exists(): print(f'  {f.name}: só na _{REF}'); continue
    if hashlib.sha256(f.read_bytes()).digest() == hashlib.sha256(g.read_bytes()).digest(): continue
    if f.stat().st_size > 20e6: print(f'  {f.name}: bytes diferentes ({f.stat().st_size/1e6:.0f} MB, grande: não comparado aqui)', flush=True); continue
    a, b = pl.read_parquet(f), pl.read_parquet(g)
    com = [x for x in a.columns if x in b.columns]
    novas = [x for x in b.columns if x not in a.columns]
    try:
        so_a = a.select(com).join(b.select(com), on=com, how='anti', nulls_equal=True); so_b = b.select(com).join(a.select(com), on=com, how='anti', nulls_equal=True)
    except Exception as ex:
        print(f'  {f.name}: não comparável por junção ({type(ex).__name__})'); continue
    if so_a.height == 0 and so_b.height == 0:
        if novas: print(f'  {f.name}: igual nas colunas comuns; colunas novas {novas}')
        continue
    print(f'\n  {f.name}: linhas {a.height} -> {b.height} | só na _{REF} {so_a.height} | só na _e5ax {so_b.height} | colunas novas {novas}')
    so_a.with_columns(pl.lit(f'so_{REF}').alias('_lado')).vstack(so_b.with_columns(pl.lit('so_e5ax').alias('_lado'))).write_csv(OUT / f'dif_{f.stem}.csv')
    ch_ = [k for k in CH if k in com]
    if len(ch_) == len(CH):
        kk = ch_ + (['data_ref'] if 'tesouraria' in f.stem and 'data_ref' in com else []) + (['estado_desde'] if 'temporal' in f.stem else [])
        docs = pl.concat([so_a.select(kk), so_b.select(kk)]).unique()
        x = a.select(com).join(docs, on=kk, how='semi').join(b.select(com).join(docs, on=kk, how='semi'), on=kk, how='full', suffix='_e5ax', coalesce=True)
        mud = [col for col in com if col not in kk and x.select((~c(col).eq_missing(c(col + '_e5ax'))).sum()).item()]
        print(f'    chave {kk}: documentos que mudam {docs.select(ch_).unique().height} | colunas que mudam {mud}')
        print(x.select(*kk, *[y for col in mud for y in (col, col + '_e5ax')]).sort(kk).head(60))
    else:
        print(so_a.head(20)); print(so_b.head(20))
