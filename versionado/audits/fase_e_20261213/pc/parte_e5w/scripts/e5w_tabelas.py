"""E5w: para cada tabela diferente (controle x e5u e ligada x controle), diz quais colunas diferem e quantas linhas, alinhando por todas as colunas comuns ordenadas.
Também conta companhias distintas nas linhas de capitalização que mudam e lista 004650 em volta do ITR 7087. Uso: e5w_tabelas.py <e5u> <controle> <ligada> <saidas>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
U, C, L, O = (Path(a) for a in sys.argv[1:5])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(25); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(60)
res = []
for rot, A, B, lista in (('controle_x_e5u', U, C, 'tabelas_controle_x_e5u.csv'), ('ligada_x_controle', C, L, 'tabelas_ligada_x_controle.csv')):
    t = pl.read_csv(O / lista).filter(~c('igual'))
    for nome in t['tabela']:
        fa, fb = A / nome, B / nome
        if not (fa.exists() and fb.exists()): res.append((rot, nome, 'só num lado', '', None)); continue
        a, b = pl.read_parquet(fa), pl.read_parquet(fb)
        so_a = sorted(set(a.columns) - set(b.columns)); so_b = sorted(set(b.columns) - set(a.columns))
        com = [k for k in a.columns if k in b.columns]
        difs = []
        for k in com:
            try:
                sa = a.select(c(k).cast(pl.String)).sort(k, nulls_last=True)[k]; sb = b.select(c(k).cast(pl.String)).sort(k, nulls_last=True)[k]
                if sa.len() != sb.len() or not sa.equals(sb, null_equal=True): difs.append(k)
            except Exception as e: difs.append(f'{k}(?{type(e).__name__})')
        # mesmas linhas em outra ordem?
        try:
            ord_ = a.select(com).sort(com, nulls_last=True).cast(pl.String).equals(b.select(com).sort(com, nulls_last=True).cast(pl.String))
        except Exception: ord_ = None
        res.append((rot, nome, f'colunas que diferem (multiconjunto): {difs}; só A: {so_a}; só B: {so_b}', 'iguais fora a ordem' if ord_ else 'conteúdo difere', len(difs)))
r = pl.DataFrame(res, schema=['comparacao', 'tabela', 'detalhe', 'ordem', 'n_cols'], orient='row'); r.write_csv(O / 'tabelas_detalhe.csv')
for row in r.iter_rows(named=True): print(row['comparacao'], '|', row['tabela'], '|', row['ordem'], '|', row['detalhe'][:600])
cx = pl.read_csv(O / 'capitalizacao_controle_x_e5u.csv', infer_schema_length=0)
print('\ncontrole x e5u: linhas', cx.height, 'companhias', cx['company_id'].n_unique())
cl = pl.read_csv(O / 'capitalizacao_ligada_x_controle.csv', infer_schema_length=0)
print('ligada x controle: linhas', cl.height, 'companhias', cl['company_id'].n_unique())
T = pl.read_parquet(L / 'dados/acoes_docs_tesouraria.parquet'); E = pl.read_parquet(L / 'dados/acoes_docs_emitidas.parquet')
f = (c('company_id') == 'BR_CVM_004650') & (c('data_ref').cast(pl.String) >= '2010-09-30') & (c('data_ref').cast(pl.String) <= '2011-09-30')
print('\n004650 tesouraria'); print(T.filter(f).select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva').sort('especie', 'data_ref', 'data_pub'))
print('004650 emitidas'); print(E.filter(f).select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'emitidas', 'base_do_documento', 'data_ref_efetiva', 'ln_base_pre', 'ln_base_pos').sort('especie', 'data_ref', 'data_pub'))
for nm in ('eventos_ledger.parquet',):
    x = pl.read_parquet(L / 'dados' / nm).filter(c('company_id') == 'BR_CVM_004650', c('data_ex').cast(pl.String) >= '2010-06-01', c('data_ex').cast(pl.String) <= '2012-01-01')
    print(nm); print(x.select('classe', 'data_ex', 'label', 'razao', 'fontes', 'data_aprovacao'))
