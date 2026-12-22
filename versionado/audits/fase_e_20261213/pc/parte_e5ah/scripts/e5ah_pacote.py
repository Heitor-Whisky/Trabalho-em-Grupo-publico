"""E5ah, leitura do pacote e5af: ledger (pares iguais), documentos arquivados, emitidas, fluxos e IPE dos casos.
Uso: e5ah_pacote.py <pacote> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(300); pl.Config.set_tbl_cols(25); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(90)
c = pl.col
PB, OUT = sys.argv[1:3]
r = lambda n: pl.read_parquet(f'{PB}/dados/{n}.parquet')
LED, QD, CD = r('eventos_ledger'), r('eventos_quase_duplicatas'), r('capitalizacao_documental')
CIAS = ['BR_CVM_021636', 'BR_CVM_020028', 'BR_CVM_016101', 'BR_CVM_007870', 'BR_CVM_008672', 'BR_CVM_013765', 'BR_CVM_022365']
print('### 2. ledger de 021636'); print(LED.filter(c('company_id') == 'BR_CVM_021636').drop('company_id', 'isins'))
print(QD.filter(c('company_id') == 'BR_CVM_021636'))
for n in ('eventos_composicao', 'eventos_comprovacao'):
    print(n); print(r(n).filter(c('company_id') == 'BR_CVM_021636'))
# pares: mesma companhia e classe, data ex até 10 dias, razão igual a 1%
a = LED.select('evento_id', 'company_id', 'classe', 'especie', 'data_ex', 'label', 'razao', 'fontes', 'linhas_de_origem')
p = a.join(a, on=['company_id', 'classe'], suffix='_b').filter(c('evento_id') < c('evento_id_b'),
    (c('data_ex') - c('data_ex_b')).dt.total_days().abs() <= 10, ((c('razao') - c('razao_b')).abs() <= 0.01 * c('razao').abs()))
print('### pares no ledger:', p.height, '| companhias:', p['company_id'].n_unique())
# linhas que aplicam: linha cuja base do documento é anterior à data ex e d em/depois dela
lin = []
for esp in ('ON', 'PN'):
    lin.append(CD.select('company_id', 'ano_mes', 'finalidade', 'd', c(f'ref_efetiva_{esp}').alias('base'), c(f'doc_{esp}').cast(pl.Utf8).alias('doc'), c(f'estado_{esp}').alias('estado')).with_columns(pl.lit(esp).alias('especie')))
lin = pl.concat(lin).filter(c('base').is_not_null())
pe = p.with_columns(pl.min_horizontal('data_ex', 'data_ex_b').alias('dx0'), pl.max_horizontal('data_ex', 'data_ex_b').alias('dx1'), c('especie').fill_null(c('classe').str.slice(0, 2)).alias('esp'))
j = pe.select('evento_id', 'evento_id_b', 'company_id', 'esp', 'dx0', 'dx1').join(lin, left_on=['company_id', 'esp'], right_on=['company_id', 'especie'])
j = j.filter((c('base') < c('dx0')) & (c('d') >= c('dx1')))
k = j.group_by('evento_id', 'evento_id_b').agg(pl.len().alias('linhas_que_aplicam_os_dois'), (c('estado') == 'indeterminado').sum().alias('ja_NA'), c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'))
p = p.join(k, on=['evento_id', 'evento_id_b'], how='left').with_columns(c('linhas_que_aplicam_os_dois').fill_null(0))
p.sort('company_id', 'data_ex').write_csv(OUT + '/pares_ledger.csv')
print(p.sort('company_id', 'data_ex').select('company_id', 'classe', 'data_ex', 'data_ex_b', 'label', 'label_b', 'razao', 'razao_b', 'fontes', 'fontes_b', 'linhas_que_aplicam_os_dois', 'ja_NA', 'ini', 'fim'))
print('com linhas:', p.filter(c('linhas_que_aplicam_os_dois') > 0).height, '| linhas:', p['linhas_que_aplicam_os_dois'].sum())
print('### arquivados das companhias')
AR = r('acoes_docs_arquivados').with_columns(c('doc_id').cast(pl.Utf8))
print(AR.filter(c('company_id').is_in(CIAS)).select('company_id', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'especie', 'emitidas', 'tesouraria', 'origem_arquivo', 'arquivo').sort('company_id', 'data_ref'))
EM = r('acoes_docs_emitidas').with_columns(c('doc_id').cast(pl.Utf8))
JAN = {'BR_CVM_021636': (2010, 2021), 'BR_CVM_020028': (2010, 2011), 'BR_CVM_016101': (2024, 2025), 'BR_CVM_007870': (2009, 2011), 'BR_CVM_008672': (2021, 2022), 'BR_CVM_013765': (2010, 2011), 'BR_CVM_022365': (2010, 2013)}
for co, (y0, y1) in JAN.items():
    print('### emitidas', co)
    print(EM.filter((c('company_id') == co) & c('data_ref').dt.year().is_between(y0, y1)).sort('data_ref', 'data_pub').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'emitidas_no_documento', 'base_do_documento', 'descartado_por_inconsistencia', 'evidencia_exclusao'))
    print(r('acoes_docs_fluxos').filter((c('company_id') == co) & c('data').dt.year().is_between(y0 - 1, y1)).select('especie', 'data', 'delta', 'tipo_fluxo', 'doc_id', 'publicado_em', 'emitidas'))
print('### IPE capital')
IPE = r('ipe_divulgacoes_capital'); print(IPE.columns)
print(IPE.filter(c('company_id').is_in(CIAS)))
print(r('acoes_docs_descartados').filter(c('company_id').is_in(CIAS)))
print(r('conversoes_classe').filter(c('company_id').is_in(CIAS)))
