"""E5aa: junta as posições indeterminadas da _e5aa2 (principal e temporal) com o item 15.1 lido (zips do RAD e dados abertos), a até 400 dias.
Uso: <pacote _e5aa2> <pasta RAD> <pasta de saídas (com p_15_1_dados_abertos.csv e p4_15_1_rad.csv)>"""
import sys, json, re, csv; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; csv.field_size_limit(10**9)
D = Path(sys.argv[1]) / 'dados'; RAD = Path(sys.argv[2]); O = Path(sys.argv[3])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(300); pl.Config.set_tbl_width_chars(320); pl.Config.set_tbl_cols(30); pl.Config.set_fmt_str_lengths(60)
EST = ['indeterminada_escala_sem_vizinha', 'indeterminada_acima_de_10pct_sem_documento_que_confirme']
K = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
t = pl.read_parquet(D / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
tq = pl.read_parquet(D / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String))
em = pl.read_parquet(D / 'acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
tqs = tq.filter(c('estado_tesouraria').is_in(EST)).group_by(K).agg(c('estado_tesouraria').first().alias('estado_temporal'), c('estado_desde').min(), c('estado_ate').max(), pl.len().alias('linhas_temporal'), c('tesouraria').first().alias('tes_temporal'), c('data_pub').first().alias('pub_temporal'))
pm = t.filter(c('estado_tesouraria').is_in(EST)).select(K)
pos = pl.concat([pm, tqs.select(K)]).unique().join(t.select(*K, 'data_pub', 'tesouraria', 'estado_tesouraria'), on=K, how='left').join(tqs, on=K, how='left')
pos = pos.with_columns(c('tesouraria').fill_null(c('tes_temporal')), c('data_pub').fill_null(c('pub_temporal'))).with_columns(onde=pl.when(c('estado_tesouraria').is_in(EST) & c('estado_temporal').is_not_null()).then(pl.lit('principal_e_temporal'))
                       .when(c('estado_tesouraria').is_in(EST)).then(pl.lit('so_principal')).otherwise(pl.lit('so_temporal')))
L = pl.read_parquet(D / 'capitalizacao_documental.parquet')
uso = pl.concat([L.filter(c(f'tesouraria_para_leitura_{e}').is_in(EST), c('me_documental').is_null()).select('company_id', 'finalidade', 'ano_mes', c(f'tes_doc_{e}').cast(pl.String).alias('doc_id'), pl.lit(e).alias('especie')) for e in ('ON', 'PN')])
cont = uso.group_by('company_id', 'especie', 'doc_id').agg((c('finalidade') == 'mensal').sum().alias('linhas_mensais_na'), (c('finalidade') != 'mensal').sum().alias('linhas_dezembro_na'))
ke = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
pos = (pos.join(em.select(*ke, c('emitidas').alias('emitidas_mesmo_doc')), on=ke, how='left').join(cont, on=['company_id', 'especie', 'doc_id'], how='left')
       .with_columns(c('linhas_mensais_na').fill_null(0), c('linhas_dezembro_na').fill_null(0)).sort('company_id', 'data_ref', 'especie'))
pos = pos.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', c('data_pub').alias('entrega'), c('tesouraria').alias('valor'), 'emitidas_mesmo_doc',
                 'estado_tesouraria', 'estado_temporal', 'onde', 'estado_desde', 'estado_ate', 'linhas_temporal', 'linhas_mensais_na', 'linhas_dezembro_na')
print(f'### passo 2: {pos.height} posições em {pos["company_id"].n_unique()} companhias'); print(pos.group_by('onde').len()); print(pos.drop('estado_tesouraria').with_columns(c('estado_temporal').str.replace('indeterminada_', '')))
print('linhas NA que usam as posições: mensais', pos['linhas_mensais_na'].sum(), 'dezembro', pos['linhas_dezembro_na'].sum(), '| linhas NA por essas duas causas no painel:', uso.select('company_id', 'finalidade', 'ano_mes').n_unique())
pos.write_csv(O / 'p2_posicoes.csv')
# passo 3: RAD
cv = {int(x[-6:]): x for x in pos['company_id'].unique()}; extra = {p.stem for p in Path('C:/motor_execucoes/fre_rad_rebaixar_20261214/baixados').glob('*.zip')}
rows = []
for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline='')):
    if r['tipo_doc'] != 'FRE': continue
    cds = {int(k[:6]) for k in json.loads(r['trechos_sha256'] or '{}') if re.match(r'^\d{18}\.', k)}
    for cd in cds & set(cv):
        rows.append({'company_id': cv[cd], 'id_rad': r['id_rad'], 'versao_fre': r['versao_lista'], 'entrega_fre': r['data_entrega_lista'], 'zip_bytes': int(r['zip_bytes'] or 0), 'zip_apagado': r['zip_apagado'],
                     'zip_no_pc': (RAD / f"{r['id_rad']}.zip").exists() or r['id_rad'] in extra})
fre = pl.DataFrame(rows).with_columns(c('entrega_fre').str.to_date())
print('\nFRE do RAD por companhia (todas as datas):'); print(fre.group_by('company_id').agg(pl.len(), c('zip_no_pc').sum(), c('entrega_fre').min().alias('primeira'), c('entrega_fre').max().alias('ultima')).sort('company_id'))
pf = pos.select('company_id', 'especie', 'doc_id', 'data_ref').join(fre, on='company_id').with_columns(dias=(c('entrega_fre') - c('data_ref')).dt.total_days()).filter(c('dias').abs() <= 400)
f3 = pf.group_by('company_id', 'id_rad', 'versao_fre', 'entrega_fre', 'zip_bytes', 'zip_apagado', 'zip_no_pc').agg(pl.len().alias('posicoes_a_400_dias')).sort('company_id', 'entrega_fre')
print(f'\n### passo 3: {f3.height} FRE do RAD a até 400 dias de alguma posição; zip no PC: {f3.filter(c("zip_no_pc")).height}'); print(f3); f3.write_csv(O / 'p3_fre_rad_400_dias.csv')
# passo 4: leituras
lr = pl.read_csv(O / 'p4_15_1_rad.csv', infer_schema_length=0) if (O / 'p4_15_1_rad.csv').exists() else None
da = pl.read_csv(O / 'p_15_1_dados_abertos.csv', infer_schema_length=0).with_columns(c('entregue').str.to_date(), c('quantidade').cast(pl.Float64, strict=False), c('percentual').cast(pl.Float64, strict=False),
                                                                                  c('total_classe').cast(pl.Float64), c('fracao_pct').cast(pl.Float64, strict=False))
print('\nRAD lido:', 0 if lr is None else lr.height, 'linhas')
lei = (pos.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'entrega', 'valor', 'emitidas_mesmo_doc').join(da.filter(c('situacao') == 'lido'), on=['company_id', 'especie'])
       .with_columns(dias=(c('entregue') - c('data_ref')).dt.total_days()).filter(c('dias').abs() <= 400)
       .with_columns(razao=c('valor') / c('quantidade'), razao_x1000=c('valor') * 1000 / c('quantidade'), razao_div1000=c('valor') / 1000 / c('quantidade'), entregue_ate_a_posicao=c('entregue') <= c('entrega')))
lei = lei.with_columns(bate=pl.when((c('razao') - 1).abs() <= 0.02).then(pl.lit('valor_do_documento'))
                       .when((c('razao_div1000') - 1).abs() <= 0.02).then(pl.lit('valor_dividido_por_1000'))
                       .when((c('razao_x1000') - 1).abs() <= 0.02).then(pl.lit('valor_vezes_1000')).when(c('quantidade') == 0).then(pl.lit('fre_zero')).otherwise(pl.lit('nao_bate')))
lei.sort('company_id', 'data_ref', 'especie', 'entregue').write_csv(O / 'p4_15_1_por_posicao.csv')
print(f'\n### passo 4 (dados abertos, última versão de cada FRE): {lei.height} pares posição × FRE a até 400 dias')
print(lei.select('company_id', 'especie', 'doc_id', 'data_ref', 'valor', 'emitidas_mesmo_doc', 'id_doc', 'versao', 'dt_refer', 'entregue', 'dias', 'quantidade', 'percentual', 'total_classe', 'fracao_pct', 'confere_0001', 'bate', 'entregue_ate_a_posicao').sort('company_id', 'data_ref', 'especie', 'entregue'))
print('\nnão conferem a 0,001 ponto:'); print(da.filter(c('situacao') == 'lido', c('confere_0001') != 'True').select('company_id', 'especie', 'id_doc', 'dt_refer', 'quantidade', 'percentual', 'total_classe', 'fracao_pct'))
res = pos.select('company_id', 'especie', 'doc_id', 'data_ref', 'valor', 'linhas_mensais_na', 'linhas_dezembro_na').join(
    lei.group_by('company_id', 'especie', 'doc_id').agg(pl.len().alias('fre_lidos_400d'), c('bate').unique().sort().str.join(';').alias('resultado'),
       c('quantidade').filter(c('entregue_ate_a_posicao')).last().alias('15_1_entregue_antes'), c('quantidade').last().alias('15_1_mais_recente')), on=['company_id', 'especie', 'doc_id'], how='left')
res = res.with_columns(causa=pl.when(c('fre_lidos_400d').is_null()).then(pl.lit('15.1 não lido')).otherwise(pl.lit('15.1 lido (dados abertos)')))
print('\n### resumo por posição'); print(res); res.write_csv(O / 'p_resumo_por_posicao.csv')
print(res.group_by('causa').agg(pl.len(), c('company_id').n_unique().alias('cias')))
nl = res.filter(c('causa') == '15.1 não lido').select('company_id', 'especie', 'doc_id', 'data_ref')
mais = pf.join(nl, on=['company_id', 'especie', 'doc_id', 'data_ref']).with_columns(ad=c('dias').abs()).sort('ad').group_by('company_id', 'especie', 'doc_id').first()
print(f'\n### passo 5: {nl.height} posições sem 15.1 lido; com FRE do RAD listado a 400 dias: {mais.height}; FRE distintos a baixar (o mais próximo de cada):', mais['id_rad'].n_unique(),
      '| MB:', round(mais.select('id_rad', 'zip_bytes').unique()['zip_bytes'].sum() / 1e6, 1)); print(mais.sort('company_id')); mais.write_csv(O / 'p5_a_baixar.csv')
print('\n### 002429, dados abertos 2019-2022'); print(da.filter(c('company_id') == 'BR_CVM_002429', c('dt_refer').str.slice(0, 4).is_in(['2019', '2020', '2021', '2022'])).drop('arquivo', 'sha256'))
