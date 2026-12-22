"""E5ae: grupos (company_id, especie, ref_tes, |delta|) do universo da E5ad (classe != contradita), protocolos do IPE candidatos e o que já está no PC.
Uso: e5ae_grupos.py <e5ad_saidas> <motor_execucoes> <saida>"""
import sys, glob, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(80)
c = pl.col
E5AD, M, OUT = sys.argv[1:4]
u = pl.read_csv(E5AD + '/e5ad_universo.csv', try_parse_dates=True, infer_schema_length=0).with_columns(
    c('delta').cast(pl.Float64), *[c(x).str.to_date(strict=False) for x in ('ref_tes', 'ref_anc', 'a')])
g = u.with_columns(q=c('delta').abs().round(0)).group_by('company_id', 'especie', 'ref_tes', 'q').agg(
    c('classe').unique().sort().str.join('/').alias('classes'), pl.len().alias('linhas'), c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'),
    c('ref_anc').max().alias('ref_anc_max'), c('ref_anc').min().alias('ref_anc_min'), c('a').min().alias('a_min'), c('a').max().alias('a_max'),
    (c('classe') == 'contradita').all().alias('so_contradita'), c('t3_n').is_not_null().any().alias('tem_ato'))
print('grupos (todas as classes):', g.height, '| só contradita:', g.filter(c('so_contradita')).height)
G = g.filter(~c('so_contradita')).sort('company_id', 'especie', 'ref_tes')
print('grupos sem contradita:', G.height, '| com ato no índice:', G.filter(c('tem_ato')).height, '| sem:', G.filter(~c('tem_ato')).select('company_id', 'ini', 'fim').rows())
G.write_csv(OUT + '/grupos.csv')
IP = pl.read_parquet(E5AD + '/f_ipe.parquet').with_columns(txt=pl.concat_str('Categoria', 'Tipo', 'Especie', 'Assunto', separator=' | ', ignore_nulls=True))
low = c('txt').str.to_lowercase()
canc = low.str.contains('cancel') & (low.str.contains('tesouraria') | low.str.contains(r'cancel\w*\s+(de\s+)?([\d\.]+\s+)?(\w+\s+)?a[cç][oõ]es'))
j = G.select('company_id', 'especie', 'ref_tes', 'q', 'ref_anc_max').join(IP, on='company_id').filter(
    (pl.coalesce('data_ref', 'entrega') > c('ref_tes')) & (pl.coalesce('data_ref', 'entrega') <= c('ref_anc_max')))
amplo = c('Categoria').is_in(['Assembleia', 'Fato Relevante', 'Comunicado ao Mercado', 'Reunião da Administração', 'Aviso aos Acionistas'])
j = j.with_columns(criterio=pl.when(canc).then(pl.lit('assunto_cancelamento')).when(c('Assunto').is_null() | (c('Assunto') == '')).then(pl.lit('assunto_em_branco'))
                   .when(amplo).then(pl.lit('outro_assunto')).otherwise(None)).filter(c('criterio').is_not_null())
sem = G.filter(~c('tem_ato')).select('company_id', 'ref_tes')
j = j.filter((c('criterio') != 'outro_assunto') | pl.struct('company_id', 'ref_tes').is_in(sem.to_struct()))
j = j.filter((c('criterio') == 'assunto_cancelamento') | ((c('criterio') == 'assunto_em_branco') & c('company_id').is_in(['BR_CVM_008672', 'BR_CVM_024295']) & amplo) | (c('criterio') == 'outro_assunto'))
print('pares grupo×ato:', j.height, '| protocolos únicos:', j['num_protocolo'].n_unique(), j.group_by('criterio').agg(pl.len(), c('num_protocolo').n_unique()).rows())
# o que já está no PC
loc = []
for f in glob.glob(M + '/**/indice.csv', recursive=True):
    if any(x in f.replace('\\', '/') for x in ('/wt_', '/repo_')):
        continue
    try:
        t = pl.read_csv(f, infer_schema_length=0)
    except Exception:
        continue
    if 'protocolo' in t.columns and 'arquivo' in t.columns:
        loc.append(t.select(c('protocolo').alias('num_protocolo'), 'arquivo', *[x for x in ('sha256', 'tipo') if x in t.columns]).with_columns(pasta=pl.lit(os.path.dirname(f))))
L = pl.concat(loc, how='diagonal').filter(c('arquivo').is_not_null()) if loc else pl.DataFrame()
print('arquivos do IPE indexados no PC:', L.height)
j = j.join(L.unique('num_protocolo'), on='num_protocolo', how='left').with_columns(no_pc=c('arquivo').is_not_null())
j.select('company_id', 'especie', 'ref_tes', 'q', 'num_protocolo', 'protocolo', 'entrega', 'data_ref', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'criterio', 'no_pc', 'pasta', 'arquivo').sort('company_id', 'ref_tes', 'entrega').write_csv(OUT + '/protocolos.csv')
print('protocolos já no PC:', j.filter(c('no_pc'))['num_protocolo'].n_unique(), 'de', j['num_protocolo'].n_unique())
print('grupos com algum ato já no PC:', j.filter(c('no_pc')).select('company_id', 'especie', 'ref_tes', 'q').n_unique())
print(j.filter(c('criterio') != 'assunto_cancelamento').select('company_id', 'num_protocolo', 'entrega', 'Categoria', 'Tipo', 'Assunto', 'criterio'))
