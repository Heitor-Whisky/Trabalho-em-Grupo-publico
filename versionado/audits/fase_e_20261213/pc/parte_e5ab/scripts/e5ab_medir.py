"""E5ab passos 1, 2 e 4, sobre um pacote (só leitura).
1. Em cada linha (mensal e dezembro) e espécie: Delta = emitidas da linha − emitidas do documento que dá a tesouraria, levadas pelos eventos de (ref da tesouraria, data da linha].
2. Assinatura da 011312: Delta > 0 e a posição de tesouraria seguinte (outro documento, estado não indeterminado) sobe entre 0,9 e 1,1 Delta; espelho: Delta < 0 e a seguinte cai entre 0,9 e 1,1 |Delta|.
4. Para essas linhas: o FRE que dá as emitidas tem 15.1 legível no PC (zip do RAD ou dados abertos) e resolveria?
Uso: <pacote> <pasta RAD> <p_15_1_dados_abertos.csv da E5aa> <saída>"""
import sys, math; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
D = Path(sys.argv[1]) / 'dados'; RAD = Path(sys.argv[2]); DA = Path(sys.argv[3]); O = Path(sys.argv[4]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(400); pl.Config.set_tbl_width_chars(330); pl.Config.set_tbl_cols(40); pl.Config.set_fmt_str_lengths(40)
L = pl.read_parquet(D / 'capitalizacao_documental.parquet')
em = pl.read_parquet(D / 'acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
te = pl.read_parquet(D / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
ev = pl.read_parquet(D / 'eventos_ledger.parquet').select('company_id', 'especie', 'data_ex', 'label', 'razao').filter(c('razao').is_not_null(), c('razao') > 0)
ME = {'ON': ['me_ON'], 'PN': ['me_PN', 'me_PNA', 'me_PNB', 'me_PNC', 'me_PND']}
partes = []
for e in ('ON', 'PN'):
    partes.append(L.select('company_id', 'finalidade', 'ano_mes', 'd', 'me_documental', pl.lit(e).alias('especie'),
        c(f'emitidas_{e}').alias('emitidas_linha'), c(f'doc_{e}').cast(pl.String).alias('doc_emitidas'), c(f'tipo_doc_{e}').alias('tipo_doc_emitidas'), c(f'ref_{e}').alias('ref_emitidas'), c(f'pub_{e}').alias('pub_emitidas'),
        c(f'tes_{e}').alias('tes_linha'), c(f'tes_doc_{e}').cast(pl.String).alias('doc_tes'), c(f'tes_ref_{e}').alias('ref_tes'), c(f'tes_pub_versao_{e}').alias('versao_tes'), c(f'circ_{e}').alias('circ_linha'),
        pl.sum_horizontal([c(x) for x in ME[e]]).alias('me_especie')))
X = pl.concat(partes).filter(c('emitidas_linha').is_not_null(), c('doc_tes').is_not_null(), c('ref_tes').is_not_null())
emd = em.filter(c('emitidas').is_not_null()).sort('versao').group_by('company_id', 'especie', 'doc_id').agg(c('emitidas').last().alias('emitidas_doc_tes'), c('tipo_doc').last().alias('tipo_doc_tes'))
X = X.join(emd, left_on=['company_id', 'especie', 'doc_tes'], right_on=['company_id', 'especie', 'doc_id'], how='left')
print('linhas×espécie com emitidas e tesouraria:', X.height, '| sem emitidas no documento da tesouraria:', X.filter(c('emitidas_doc_tes').is_null()).height)
# fator: o mesmo com que a linha levou a tesouraria do documento (tes_linha / tesouraria crua do documento); se a tesouraria é zero,
# o fator com que a linha levou as emitidas do seu próprio documento, e então os eventos entre a ref da tesouraria e a das emitidas ficam de fora (marcado).
tu0 = te.filter(c('tesouraria').is_not_null()).sort('versao').group_by('company_id', 'especie', 'doc_id').agg(c('tesouraria').last().alias('tes_doc_cru'))
emc = em.filter(c('emitidas').is_not_null()).sort('versao').group_by('company_id', 'especie', 'doc_id').agg(c('emitidas').last().alias('emitidas_doc_emit_cru'))
X = X.join(tu0, left_on=['company_id', 'especie', 'doc_tes'], right_on=['company_id', 'especie', 'doc_id'], how='left').join(
    emc, left_on=['company_id', 'especie', 'doc_emitidas'], right_on=['company_id', 'especie', 'doc_id'], how='left')
k = X.select('company_id', 'especie', 'ref_tes', 'd').unique().join(ev, on=['company_id', 'especie'], how='left').with_columns(
    dentro=c('data_ex').is_not_null() & (c('data_ex') > c('ref_tes')) & (c('data_ex') <= c('d')))
f = k.group_by('company_id', 'especie', 'ref_tes', 'd').agg(c('dentro').sum().alias('n_eventos'), c('label').filter(c('dentro')).str.join(';').alias('eventos'))
X = X.join(f, on=['company_id', 'especie', 'ref_tes', 'd'], how='left')
X = X.with_columns(fator=pl.when(c('tes_doc_cru') > 0).then(c('tes_linha') / c('tes_doc_cru')).when(c('emitidas_doc_emit_cru') > 0).then(c('emitidas_linha') / c('emitidas_doc_emit_cru')).when(c('n_eventos') == 0).then(pl.lit(1.0)),
                   origem_fator=pl.when(c('tes_doc_cru') > 0).then(pl.lit('tesouraria_da_linha')).when(c('emitidas_doc_emit_cru') > 0).then(pl.lit('emitidas_da_linha')).when(c('n_eventos') == 0).then(pl.lit('sem_eventos_no_intervalo')).otherwise(pl.lit('sem_fator')))
X = X.with_columns(emitidas_doc_tes_levada=c('emitidas_doc_tes') * c('fator')).with_columns(delta=c('emitidas_linha') - c('emitidas_doc_tes_levada'))
X = X.with_columns(delta_pct=(c('delta') / c('emitidas_doc_tes_levada') * 100), mesmo_doc=(c('doc_emitidas') == c('doc_tes')))
print('NaN/nulos: emitidas_linha', X.filter(c('emitidas_linha').is_nan()).height, '| emitidas_doc_tes', X.filter(c('emitidas_doc_tes').is_null() | c('emitidas_doc_tes').is_nan()).height,
      '| fator nulo', X.filter(c('fator').is_null() | c('fator').is_nan()).height, '| origem:', X.group_by('origem_fator').len().rows())
v = X.filter(c('emitidas_doc_tes').is_not_null(), ~c('emitidas_doc_tes').is_nan(), c('emitidas_doc_tes') > 0, c('fator').is_not_null(), ~c('fator').is_nan(), ~c('emitidas_linha').is_nan())
print('linhas×espécie medidas:', v.height)
sf = X.filter(c('origem_fator') == 'sem_fator'); print('sem fator: tes do doc nula', sf.filter(c('tes_doc_cru').is_null()).height, '| tes zero', sf.filter(c('tes_doc_cru') == 0).height, '| doc das emitidas fora da tabela', sf.filter(c('emitidas_doc_emit_cru').is_null()).height, '| tipo do doc das emitidas', sf.group_by('tipo_doc_emitidas').len().rows())
print('\n### passo 1: |Delta| sobre as emitidas do documento da tesouraria (levadas)')
for lim in (1, 5, 10):
    s = v.filter(c('delta_pct').abs() > lim)
    print(f'acima de {lim}%: linhas×espécie {s.height}, linhas {s.select("company_id", "finalidade", "ano_mes").n_unique()}, companhias {s["company_id"].n_unique()}',
          f'| mensais {s.filter(c("finalidade") == "mensal").height}, dezembro {s.filter(c("finalidade") != "mensal").height}',
          f'| com me_documental {s.filter(c("me_documental").is_not_null()).height}')
v.filter(c('delta_pct').abs() > 1).write_csv(O / 'p1_delta_acima_1pct.csv')
print('\nteste 011312 ON (as 9 linhas e o grupamento de 2023):')
print(v.filter(c('company_id') == 'BR_CVM_011312', c('especie') == 'ON', c('ano_mes').is_between(pl.lit('2021-04'), pl.lit('2023-03'))).select(
    'ano_mes', 'finalidade', 'emitidas_linha', 'doc_emitidas', 'tes_linha', 'doc_tes', 'ref_tes', 'emitidas_doc_tes', 'fator', 'origem_fator', 'eventos', 'delta', 'delta_pct').sort('finalidade', 'ano_mes'))
# passo 2
tp = te.filter(c('tesouraria').is_not_null(), ~c('estado_tesouraria').str.starts_with('indeterminada_'), c('data_ref').is_not_null()).select(
    'company_id', 'especie', c('doc_id').alias('doc_seg'), c('tipo_doc').alias('tipo_seg'), c('data_ref').alias('ref_seg'), c('data_pub').alias('pub_seg'), c('tesouraria').alias('tes_seg'))
tu = te.select('company_id', 'especie', c('doc_id').alias('doc_tes'), c('tesouraria').alias('tes_doc_cru')).group_by('company_id', 'especie', 'doc_tes').agg(c('tes_doc_cru').last())
s = v.filter(c('delta_pct').abs() > 1)
s2 = s.join(tp, on=['company_id', 'especie'], how='left').filter(c('ref_seg') > c('ref_tes'), c('doc_seg') != c('doc_tes')).sort('ref_seg', 'pub_seg').group_by(
    'company_id', 'especie', 'finalidade', 'ano_mes').first()
# eventos entre ref_tes e ref_seg, para comparar a tesouraria usada com a seguinte na mesma base
k2 = s2.select('company_id', 'especie', 'ref_tes', 'ref_seg').unique().join(ev, on=['company_id', 'especie'], how='left').with_columns(
    dentro=c('data_ex').is_not_null() & (c('data_ex') > c('ref_tes')) & (c('data_ex') <= c('ref_seg')))
f2 = k2.group_by('company_id', 'especie', 'ref_tes', 'ref_seg').agg(c('razao').filter(c('dentro')).product().alias('fator_ate_seg'))
s2 = s2.join(f2, on=['company_id', 'especie', 'ref_tes', 'ref_seg'], how='left').with_columns(c('fator_ate_seg').fill_null(1.0))
s2 = s2.with_columns(variacao_tes=(c('tes_seg') / c('fator_ate_seg') - c('tes_doc_cru')) * c('fator'))  # na base da linha
s2 = s2.with_columns(razao_var_delta=c('variacao_tes') / c('delta'))
sig = s2.filter(c('razao_var_delta').is_between(0.9, 1.1)).with_columns(
    tipo=pl.when(c('delta') > 0).then(pl.lit('sobe_junto (011312)')).otherwise(pl.lit('cai_junto (espelho)')),
    confirmacao_no_corte=pl.when(c('pub_seg') <= c('d')).then(pl.lit('entregue_ate_a_linha')).otherwise(pl.lit('so_depois')))
sig = sig.with_columns(circ_certa=c('emitidas_doc_tes_levada') - c('tes_linha')).with_columns(
    erro_qtd_pct=(c('circ_linha') - c('circ_certa')) / c('circ_certa') * 100).with_columns(
    me_certo=c('me_documental') - c('me_especie') + c('me_especie') * c('circ_certa') / c('circ_linha')).with_columns(erro_valor_pct=(c('me_documental') / c('me_certo') - 1) * 100)
print(f'\n### passo 2: linhas com |Delta| > 1% e a assinatura: {sig.height} linhas×espécie, {sig.select("company_id", "finalidade", "ano_mes").n_unique()} linhas, {sig["company_id"].n_unique()} companhias')
print(sig.group_by('company_id', 'especie', 'tipo').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('confirmacao_no_corte').unique().sort().str.join(';'),
                                                       c('erro_qtd_pct').mean().round(2).alias('erro_qtd_medio_pct'), c('erro_valor_pct').mean().round(2).alias('erro_valor_medio_pct')).sort('company_id'))
cols = ['company_id', 'especie', 'tipo', 'finalidade', 'ano_mes', 'doc_emitidas', 'tipo_doc_emitidas', 'emitidas_linha', 'doc_tes', 'ref_tes', 'tes_linha', 'emitidas_doc_tes_levada', 'delta', 'doc_seg', 'tipo_seg', 'ref_seg', 'pub_seg', 'tes_seg',
        'variacao_tes', 'razao_var_delta', 'confirmacao_no_corte', 'circ_linha', 'circ_certa', 'erro_qtd_pct', 'me_documental', 'me_certo', 'erro_valor_pct']
print(sig.select(cols).sort('company_id', 'especie', 'finalidade', 'ano_mes')); sig.select(cols).sort('company_id', 'especie', 'finalidade', 'ano_mes').write_csv(O / 'p2_assinatura.csv')
nsig = s2.filter(~c('razao_var_delta').is_between(0.9, 1.1)); print('\ncom |Delta| > 1% e sem a assinatura:', nsig.height, '| sem posição seguinte:', s.height - s2.height)
# passo 4
da = pl.read_csv(DA, infer_schema_length=0).filter(c('situacao') == 'lido').select('company_id', 'especie', c('id_doc').alias('doc_emitidas'), c('quantidade').cast(pl.Float64).alias('tes_15_1'), 'entregue')
z = sig.select('company_id', 'especie', 'finalidade', 'ano_mes', 'doc_emitidas', 'tipo_doc_emitidas', 'tes_linha', 'tes_seg', 'circ_certa').join(da, on=['company_id', 'especie', 'doc_emitidas'], how='left')
z = z.with_columns(zip_no_pc=c('doc_emitidas').map_elements(lambda x: (RAD / f'{x}.zip').exists(), return_dtype=pl.Boolean),
                   resolveria=pl.when(c('tes_15_1').is_null()).then(pl.lit('15.1 não legível')).when((c('tes_15_1') == 0) & (c('tes_seg') == 0)).then(pl.lit('sim: dá a tesouraria da série das emitidas')).when((c('tes_15_1') / c('tes_seg') - 1).abs() <= 0.02).then(pl.lit('sim: dá a tesouraria da série das emitidas'))
                   .otherwise(pl.lit('não bate com a seguinte')))
print('\n### passo 4:'); print(z.group_by('tipo_doc_emitidas', 'zip_no_pc', 'resolveria').len()); z.write_csv(O / 'p4_fre_das_emitidas.csv')
print(z.filter(c('tes_15_1').is_not_null()).select('company_id', 'especie', 'ano_mes', 'doc_emitidas', 'entregue', 'tes_15_1', 'tes_linha', 'tes_seg', 'resolveria'))
