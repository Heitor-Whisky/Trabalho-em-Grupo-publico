"""E5af item 5: nas linhas do caso "ato maior que a queda", o que os FRE e os fluxos já no PC dizem sobre emissão de ações entre a tesouraria e a linha,
e as posições de tesouraria e de emitidas seguintes (emissão no meio ou cancelamento só parcial?).
Uso: e5af_emissao.py <pacote_e5af> <e5af_x.parquet> <e5ad_saidas> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(70)
c = pl.col
PB, XP, E5AD, OUT = sys.argv[1:5]
X = pl.read_parquet(XP).filter(c('caso') == 'ato_maior_que_a_queda')
print('linhas×espécie no caso maior:', X.height)
print(X.select('company_id', 'especie', 'finalidade', 'ano_mes', 'd', 'a', 'tes_ref', 'documento', 'queda_emitidas', 'q_csv_d', 'emitidas', 'emitidas_proprias'))
G = X.group_by('company_id', 'especie', 'tes_ref').agg(c('d').max().alias('d_max'), c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'), pl.len().alias('linhas'),
                                                       c('queda_emitidas').round(0).unique().sort().cast(pl.Int64).cast(pl.Utf8).str.join('/').alias('quedas'), c('q_csv_d').first().round(0).alias('q_ato'),
                                                       c('documento').first()).sort('company_id', 'tes_ref')
FL = pl.read_parquet(PB + '/dados/acoes_docs_fluxos.parquet')
print('colunas dos fluxos:', FL.columns)
EM = pl.read_parquet(PB + '/dados/acoes_docs_emitidas.parquet')
TE = pl.read_parquet(PB + '/dados/acoes_docs_tesouraria.parquet')
MV = pl.read_parquet(E5AD + '/f_movimentacao.parquet'); RD = pl.read_parquet(E5AD + '/f_reducoes.parquet')
lin = []
for g in G.iter_rows(named=True):
    co, es, r0, d1 = g['company_id'], g['especie'], g['tes_ref'], g['d_max']
    hi = d1.replace(year=d1.year + 1)
    print(f"\n======== {co} {es} tesouraria {r0} | linhas {g['ini']}..{g['fim']} ({g['linhas']}) | queda {g['quedas']} | ato {g['q_ato']:,.0f} ({g['documento']})")
    f = FL.filter((c('company_id') == co) & (c('especie') == es) & (c('data') > r0) & (c('data') <= hi)).sort('data')
    print('-- fluxos (data > tesouraria, até d+1 ano):'); print(f.select([x for x in ('data', 'tipo_fluxo', 'delta', 'delta_informado', 'publicado_em', 'doc_id', 'fonte', 'duplicata_de_bonificacao') if x in f.columns]))
    e = EM.filter((c('company_id') == co) & (c('especie') == es) & (c('data_ref') >= r0.replace(month=1, day=1)) & (c('data_ref') <= hi)) \
        .group_by('data_ref').agg(c('emitidas').unique().sort().cast(pl.Int64).cast(pl.Utf8).str.join('/').alias('emitidas'), c('doc_id').cast(pl.Utf8).unique().sort().str.join(' ').alias('docs')).sort('data_ref')
    print('-- emitidas por referência:'); print(e)
    t = TE.filter((c('company_id') == co) & (c('especie') == es) & (c('data_ref') >= r0.replace(month=1, day=1)) & (c('data_ref') <= hi)) \
        .group_by('data_ref').agg(c('tesouraria').unique().sort().cast(pl.Int64).cast(pl.Utf8).str.join('/').alias('tesouraria'), c('doc_id').cast(pl.Utf8).unique().sort().str.join(' ').alias('docs')).sort('data_ref')
    print('-- tesouraria por referência:'); print(t)
    m = MV.filter((c('company_id') == co) & (c('especie') == es) & (c('ex_fim') >= r0) & (c('ex_ini') <= hi)).sort('ex_ini', 'entrega')
    print('-- FRE: movimentação da tesouraria (item 19/15):'); print(m.select('classe', 'ex_ini', 'ex_fim', 'inicial', 'aquisicao', 'alienacao', 'cancelamento', 'final', 'doc', 'versao', 'entrega'))
    r = RD.filter((c('company_id') == co) & (pl.coalesce('data_reducao', 'deliberacao') > r0) & (pl.coalesce('data_reducao', 'deliberacao') <= hi)).sort('deliberacao')
    print('-- FRE: reduções de capital/cancelamentos (item 17.x):'); print(r)
    pos = f.filter((c('data') <= d1) & (c('delta') > 0))
    lin.append({'company_id': co, 'especie': es, 'tes_ref': r0, 'ini': g['ini'], 'fim': g['fim'], 'linhas': g['linhas'], 'quedas': g['quedas'], 'q_ato': g['q_ato'], 'documento': g['documento'],
                'fluxos_positivos_ate_d': float(pos['delta'].sum()) if pos.height else 0.0,
                'fluxos_positivos': ' | '.join(f"{x['data']} {x['tipo_fluxo']} {x['delta']:,.0f}" for x in pos.iter_rows(named=True)),
                'fluxos_negativos_ate_d': float(f.filter((c('data') <= d1) & (c('delta') < 0))['delta'].sum()) if f.height else 0.0})
R = pl.DataFrame(lin)
R.write_csv(OUT + '/e5af_emissao_no_meio.csv')
print('\n### resumo'); print(R)
