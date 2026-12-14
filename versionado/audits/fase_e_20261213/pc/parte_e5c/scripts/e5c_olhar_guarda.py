import polars as pl, json, sys
c=pl.col; pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(30); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(30)
E=sys.argv[1]
g=pl.read_csv(E+'/data/sem_registro/guarda_posicao_superada.csv',infer_schema_length=0).with_columns((c('trava')=='true').alias('trava'))
conf=json.load(open('C:/motor_execucoes/wt_e5b_codigo/versionado/live/capitalizacao/conferidos.json',encoding='utf8'))['tesouraria_conferida']
cs={(x['company_id'],str(x['documento'])) for x in conf}
ep=pl.read_csv('C:/motor_execucoes/wt_e5b_codigo/versionado/live/capitalizacao/erro_provado.csv',infer_schema_length=0).filter(c('camada').is_in(['conferencia_t1_20261211','conferencia_t2_20261211']))
em={(r['company_id'],r['ano_mes']):r['motivo'][:60] for r in ep.iter_rows(named=True)}
t=g.filter(c('proposta')=='certa')
d=t.sort('ano_mes').group_by('company_id','documento','classe').agg(c('trava').sum().alias('m_trava'),pl.len().alias('m'),
  *[c(x).drop_nulls().first() for x in ('pos_fonte','pos_documento','pos_data','pos_entregue','pos_quantidade','pos_verdadeira','pos_ref','pos_unidade_mil','pos_ultima_posicao_difere')],
  c('ano_mes').min().alias('de'),c('ano_mes').max().alias('ate'))
d=d.with_columns(pl.Series('registro',['conferida' if (a,b) in cs else 'nao_conferida' for a,b in d.select('company_id','documento').iter_rows()]))
print(d.sort('company_id','documento'))
for r in d.iter_rows(named=True):
    ms=t.filter((c('company_id')==r['company_id'])&(c('documento')==r['documento']))['ano_mes'].unique().to_list()
    hit=[em[(r['company_id'],m)] for m in ms if (r['company_id'],m) in em]
    print(r['company_id'],r['documento'],'meses no erro provado T1/T2:',len(hit),'de',len(ms), set(hit))
d.write_csv(E+'/comparacao_guarda_docs.csv')
