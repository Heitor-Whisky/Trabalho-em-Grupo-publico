"""E5ag, quarta leitura (revisão): varredura B por companhia×espécie, saltos das 7 companhias do A, fluxos de 025399 e 013765, FRE 77949 de 021636.
Uso: e5ag_ler4.py <pacote> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(260)
c = pl.col
PB, OUT = sys.argv[1:3]
r = lambda n: pl.read_parquet(f'{PB}/dados/{n}.parquet')
EM = r('acoes_docs_emitidas').with_columns(c('doc_id').cast(pl.Utf8))
FL = r('acoes_docs_fluxos').with_columns(c('doc_id').cast(pl.Utf8))
EV = r('eventos_ledger')
CD = r('capitalizacao_documental')
print('### fluxos 025399 2020-2021 e 013765 2010-2011')
print(FL.filter(((c('company_id') == 'BR_CVM_025399') & c('data').dt.year().is_between(2020, 2021)) | ((c('company_id') == 'BR_CVM_013765') & c('data').dt.year().is_between(2009, 2011)))
      .select('company_id', 'especie', 'data', 'delta', 'tipo_fluxo', 'doc_id', 'publicado_em', 'emitidas').sort('company_id', 'data'))
print('### FRE 77949 e 82431 de 021636 (todas as colunas)')
with pl.Config(tbl_cols=50, tbl_width_chars=400):
    print(EM.filter((c('company_id') == 'BR_CVM_021636') & c('doc_id').is_in(['77949', '82431'])).drop('company_id'))
# varredura B por companhia×espécie
emd = EM.filter(~c('descartado_por_inconsistencia')).sort('versao').group_by('company_id', 'especie', 'doc_id').last()
emd = emd.with_columns(c('data_ref_efetiva').fill_null(c('data_ref')).alias('base'))
fre = emd.filter((c('tipo_doc') == 'FRE') & (c('emitidas') > 0))
fl = FL.filter((c('tipo_fluxo') == 'aumento') & (c('delta') > 0)).select('company_id', 'especie', c('data').alias('dfl'), 'delta', c('doc_id').alias('doc_fluxo')).sort('dfl')
j = fre.sort('data_ref').join_asof(fl, left_on='data_ref', right_on='dfl', by=['company_id', 'especie'], strategy='backward')
cand = j.filter(((c('emitidas') - c('delta')).abs() <= 0.001 * c('emitidas')))
print('FRE com total = último aumento (qualquer documento):', cand.height)
seq = emd.filter(c('emitidas') > 0).sort('company_id', 'especie', 'base', 'data_pub').select('company_id', 'especie', 'doc_id', 'tipo_doc', 'base', 'emitidas')
seq = seq.with_columns(*[c(k).shift(s).over('company_id', 'especie').alias(f'{k}_{n}') for k in ('doc_id', 'emitidas', 'base') for s, n in ((1, 'a1'), (-1, 's1'), (-2, 's2'))])
cand = cand.join(seq.drop('tipo_doc', 'base', 'emitidas'), on=['company_id', 'especie', 'doc_id'], how='left')
ev = EV.select('company_id', c('esp_ev') if 'esp_ev' in EV.columns else c('especie').alias('esp_ev'), 'data_ex')
def sem_evento(df, lo, hi, nome):
    k = df.select('company_id', 'especie', 'doc_id', lo, hi).join(ev, on='company_id', how='left').filter(
        (c('esp_ev').is_null() | (c('esp_ev') == c('especie'))) & (c('data_ex') > pl.min_horizontal(c(lo), c(hi))) & (c('data_ex') <= pl.max_horizontal(c(lo), c(hi))))
    k = k.group_by('company_id', 'especie', 'doc_id').agg(pl.len().alias(nome))
    return df.join(k, on=['company_id', 'especie', 'doc_id'], how='left').with_columns(c(nome).fill_null(0))
cand = cand.with_columns(c('data_ref').alias('b0'))
cand = sem_evento(cand, 'base_a1', 'base_s1', 'ev_a1_s1')
cand = sem_evento(cand, 'b0', 'base_s2', 'ev_ate_s2')
dif = lambda x, y: ((x - y).abs() > 0.02 * y)
conc = lambda x, y: ((x - y).abs() <= 0.02 * y)
cand = cand.with_columns(
    (c('emitidas_a1').is_not_null() & c('emitidas_s1').is_not_null() & conc(c('emitidas_a1'), c('emitidas_s1')) & dif(c('emitidas'), c('emitidas_s1')) & (c('ev_a1_s1') == 0)).alias('crit_ant_seg'),
    (c('emitidas_a1').is_null() & c('emitidas_s1').is_not_null() & c('emitidas_s2').is_not_null() & conc(c('emitidas_s1'), c('emitidas_s2')) & dif(c('emitidas'), c('emitidas_s1')) & (c('ev_ate_s2') == 0)).alias('crit_dois_seg'))
cand = cand.with_columns((c('crit_ant_seg') | c('crit_dois_seg')).alias('pega'))
lin = []
for esp in ('ON', 'PN'):
    if f'doc_{esp}' in CD.columns:
        lin.append(CD.select('company_id', 'ano_mes', 'finalidade', c(f'doc_{esp}').cast(pl.Utf8).alias('doc_id'), c(f'estado_{esp}').alias('estado')).with_columns(pl.lit(esp).alias('especie')))
lin = pl.concat(lin)
nl = lin.group_by('company_id', 'especie', 'doc_id').agg(pl.len().alias('linhas'), (c('estado') == 'indeterminado').sum().alias('linhas_na'), c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'))
cand = cand.join(nl, on=['company_id', 'especie', 'doc_id'], how='left').with_columns(c('linhas').fill_null(0), c('linhas_na').fill_null(0))
cols = ['company_id', 'especie', 'doc_id', 'data_ref', 'emitidas', 'dfl', 'delta', 'doc_fluxo', 'doc_id_a1', 'emitidas_a1', 'doc_id_s1', 'emitidas_s1', 'doc_id_s2', 'emitidas_s2', 'crit_ant_seg', 'crit_dois_seg', 'linhas', 'linhas_na', 'ini', 'fim']
cand.select(cols).sort('company_id', 'data_ref').write_csv(OUT + '/B_varredura_v2.csv')
p = cand.filter(c('pega'))
print('pegos:', p.height, '| companhias:', p['company_id'].n_unique(), '| usados por linhas:', p.filter(c('linhas') > 0).height,
      '| linhas:', p['linhas'].sum(), '| linhas já NA:', p['linhas_na'].sum(), '| companhias com linhas:', p.filter(c('linhas') > 0)['company_id'].n_unique())
print(p.select(cols).sort('company_id', 'data_ref'))
print('021180 recuperado?', cand.filter(c('company_id') == 'BR_CVM_021180').select('especie', 'doc_id', 'emitidas', 'delta', 'doc_fluxo', 'pega'))
# saltos das 7 companhias
CA = ['BR_CVM_020060', 'BR_CVM_013854', 'BR_CVM_021636', 'BR_CVM_020028', 'BR_CVM_011320', 'BR_CVM_025399', 'BR_CVM_013765']
s = []
for esp in ('ON', 'PN'):
    s.append(CD.filter(c('company_id').is_in(CA) & (c('finalidade') == 'mensal')).select('company_id', 'ano_mes', 'd', c(f'doc_{esp}').cast(pl.Utf8).alias('doc'), c(f'emitidas_{esp}').alias('em')).with_columns(pl.lit(esp).alias('especie')))
s = pl.concat(s).filter(c('em') > 0).sort('company_id', 'especie', 'ano_mes')
s = s.with_columns(c('em').shift(1).over('company_id', 'especie').alias('em_ant'), c('d').shift(1).over('company_id', 'especie').alias('d_ant'), c('doc').shift(1).over('company_id', 'especie').alias('doc_ant'))
s = s.filter(c('em_ant').is_not_null()).with_columns((c('em') / c('em_ant')).alias('r'))
s = s.with_columns(c('doc').alias('doc_id'))
k = s.select('company_id', 'especie', 'ano_mes', 'd_ant', 'd').join(ev, on='company_id', how='left').filter((c('esp_ev').is_null() | (c('esp_ev') == c('especie'))) & (c('data_ex') > c('d_ant')) & (c('data_ex') <= c('d'))).group_by('company_id', 'especie', 'ano_mes').agg(pl.len().alias('eventos'))
s = s.join(k, on=['company_id', 'especie', 'ano_mes'], how='left').with_columns(c('eventos').fill_null(0))
sal = s.filter(((c('r') > 1.2) | (c('r') < 1 / 1.2)) & (c('eventos') == 0)).select('company_id', 'especie', 'ano_mes', 'doc_ant', 'em_ant', 'doc', 'em', 'r')
sal.write_csv(OUT + '/A_saltos_sem_evento.csv')
print('### saltos > 20% sem evento, linhas mensais das 7 companhias:', sal.height); print(sal)
