import polars as pl,re; from pathlib import Path; c=pl.col
B='C:/motor_execucoes/'; TR=Path(B+'fre_versoes_rad_20261207/trechos')
def blocos(doc):
    o=[]
    for p in sorted((TR/str(doc)).glob('*Tesouraria*')):
        b=p.read_bytes().decode('utf8','replace')
        for bl in re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria(?=[\s>])[^>]*>',b)[1:]:
            d=dict(re.findall(r'<(\w+)>([^<]{1,60})<',bl)); o.append({k:d.get(k) for k in('DataFimExercicioSocial','CodigoEspecieAcao','CodigoClasseAcaoPreferencial','DescricaoEspecie','QuantidadeFisicaSaldoInicial','QuantidadeFisicaAquisicao','QuantidadeFisicaAlienacao','QuantidadeFisicaCancelamento','QuantidadeFisicaSaldoFinal')})
    return o
for d in (8358,8927,29050):
    print(d,[p.name for p in (TR/str(d)).glob('*')][:8]); [print('  ',x) for x in blocos(d)]
# quantas linhas do RAD usadas na tabela vêm de mais de um bloco da mesma espécie e data
g=pl.read_csv('comparacao/tesouraria_do_rad_gerada.csv',infer_schema_length=None)
docs=g['doc_id'].unique().to_list(); rows=[]
for d in docs:
    z={}
    for x in blocos(d):
        e={'1':'ON','2':'PN'}.get(x['CodigoEspecieAcao']); q=x['QuantidadeFisicaSaldoFinal']
        if e and q and x['DataFimExercicioSocial']: z.setdefault((e,x['DataFimExercicioSocial'][:10]),[]).append((float(q),float(x['QuantidadeFisicaSaldoInicial'] or 0)))
    for (e,r),v in z.items():
        if len(v)>1: rows.append({'doc_id':d,'especie':e,'data_ref':r,'n':len(v),'saldos':str([a for a,_ in v]),'iniciais':str([b for _,b in v]),'soma':sum(a for a,_ in v),'ultimo':v[-1][0],'encadeia':any(v[i][0]==v[j][1] and v[i][0]>0 for i in range(len(v)) for j in range(len(v)) if i!=j)})
m=pl.DataFrame(rows).join(g.with_columns(c('data_ref').cast(str)).select('company_id','doc_id','especie','data_ref','tesouraria'),on=['doc_id','especie','data_ref'])
m=m.with_columns(soma_usada=(c('soma')-c('tesouraria')).abs()<1); m.write_csv('causas/rad_blocos_repetidos.csv')
print('linhas geradas com mais de um bloco',m.height,m.group_by('soma_usada','encadeia').agg(pl.len(),c('company_id').n_unique()).rows())
L=pl.read_csv('causas/linhas_com_causa.csv',infer_schema_length=None)
for k in('ON','PN'):
    u=L.join(m.filter((c('especie')==k)&c('soma_usada')&(c('ultimo')!=c('soma'))).select('company_id',c('doc_id').alias(f'tes_doc_{k}__n'),c('data_ref').alias(f'tes_ref_original_{k}__n'),'saldos','iniciais','encadeia','soma'),on=['company_id',f'tes_doc_{k}__n',f'tes_ref_original_{k}__n'])
    print(k,u.group_by('company_id','finalidade','encadeia').agg(pl.len(),c('ano_mes').min().alias('de'),c('ano_mes').max().alias('ate'),c('saldos').first(),c('iniciais').first(),c(f'tes_{k}').first(),c('efeito_pct').min().alias('mn'),c('efeito_pct').max().alias('mx')).sort('company_id').rows())
