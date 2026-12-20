import polars as pl
c=pl.col; B='C:/motor_execucoes/ff3_pacote_v2_25_'; 
Q=pl.read_parquet(B+'e5o/dados/acoes_docs_emitidas.parquet')
t={n:pl.read_parquet(B+n+'/dados/capitalizacao_documental.parquet') for n in('r3','e5o')}
for cid,i,f in(('002429','2020-06-01','2021-04-01'),('014826','2019-09-01','2020-07-01'),('006211','2013-06-01','2014-04-01'),('017892','2015-06-01','2016-12-31'),('018465','2011-03-01','2011-12-31'),('019100','2014-12-01','2016-12-31'),('014320','2015-12-01','2016-12-31'),('024112','2025-09-01','2026-06-30')):
    q=Q.filter(c('company_id').str.ends_with(cid)&c('data_ref').cast(pl.String).is_between(pl.lit(i),pl.lit(f))).group_by('data_ref','tipo_doc',c('doc_id').cast(pl.String),'data_pub').agg(ON=c('emitidas').filter(c('especie')=='ON').first(),PN=c('emitidas').filter(c('especie')=='PN').first()).sort('data_ref','data_pub')
    print(cid); [print('  ',*map(str,r)) for r in q.rows()]
for cid,a,b in(('014320','2016-04','2016-11'),('024112','2025-12','2026-07'),('018465','2011-07','2011-12')):
    for n in t: print(cid,n,t[n].filter(c('company_id').str.ends_with(cid)&(c('finalidade')=='mensal')&c('ano_mes').is_between(pl.lit(a),pl.lit(b))).select('ano_mes','me_documental','emitidas_ON','emitidas_PN','doc_ON').sort('ano_mes').rows())
