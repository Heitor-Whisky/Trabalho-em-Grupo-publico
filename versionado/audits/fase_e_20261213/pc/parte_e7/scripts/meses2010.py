import polars as pl, sys
c=pl.col
cot=pl.read_parquet('cotahist_2009_2026.parquet').filter(c('mercado')=='010')
def jan(ym):
  y,m=map(int,ym.split('-')); out=[]
  for i in range(11,0,-1):
    mm=m-i; yy=y
    while mm<=0: mm+=12; yy-=1
    out.append(f'{yy}-{mm:02d}')
  return out
rows=[]
for cid,ym,pre in [('BR_CVM_005207','2010-09','DOHLACNOR'),('BR_CVM_005207','2010-09','DOHLACNPR'),('BR_CVM_005207','2010-10','DOHLACNOR'),('BR_CVM_005207','2010-10','DOHLACNPR'),('BR_CVM_005207','2010-11','DOHLACNOR'),('BR_CVM_005207','2010-11','DOHLACNPR'),('BR_CVM_006629','2010-11','HETAACNOR'),('BR_CVM_006629','2010-11','HETAACNPR'),('BR_CVM_012262','2010-10','LFFEACNOR'),('BR_CVM_012262','2010-10','LFFEACNPR')]:
  d=cot.filter(c('codisi').str.slice(2,9)==pre).with_columns(mes=c('data').dt.strftime('%Y-%m'))
  j=jan(ym); com=sorted(set(d.filter(c('mes').is_in(j))['mes']))
  no=d.filter(c('mes')==ym).sort('data')
  rows.append({'company_id':cid,'ano_mes':ym,'serie':pre,'codigos':'+'.join(sorted(set(d['codneg']))),'janela':f'{j[0]} a {j[-1]}','meses_com_negocio_na_janela':len(com),
    'meses_de_2009_na_janela':sum(1 for m in com if m.startswith('2009')),'meses':' '.join(com),'negocios_no_mes':int(no['totneg'].sum()) if no.height else 0,
    'ultimo_pregao_no_mes':str(no['data'][-1]) if no.height else None,'ultimo_preco_no_mes':float(no['preult'][-1]) if no.height else None,
    'tem_9_de_11':len(com)>=9})
out=pl.DataFrame(rows); out.write_csv(sys.argv[1]); print(out.drop('meses'))
