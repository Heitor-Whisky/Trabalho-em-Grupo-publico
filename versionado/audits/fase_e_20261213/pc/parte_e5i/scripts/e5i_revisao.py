import polars as pl,re; from pathlib import Path; c=pl.col
B='C:/motor_execucoes/'; E=B+'fase_e_20261214/e5i/r3/'; R=B+'ff3_pacote_v2_25_r3/dados/'; N=B+'ff3_pacote_v2_25_e5i_r3/dados/'
K=['company_id','finalidade','ano_mes']
J=pl.read_parquet(N+'capitalizacao_documental.parquet').join(pl.read_parquet(R+'capitalizacao_documental.parquet'),on=K,suffix='_0')
T=pl.read_parquet(N+'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(str)); T0=pl.read_parquet(R+'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(str))
EV=pl.read_parquet(N+'eventos_composicao.parquet')
L=pl.read_csv(E+'causas/linhas_com_causa.csv',infer_schema_length=None)
def linha(cid,fin,am,ks=('ON','PN')):
    r=J.filter((c('company_id')==cid)&(c('finalidade')==fin)&(c('ano_mes')==am)).to_dicts()[0]
    print('\n##',cid,fin,am,'d',r['d'],'a',r['a'],'me',r['me_documental_0'],r['me_documental'],'v2',r['mktcap_serie_v2'])
    for k in ks:
        print(' ',k,'emit',r['emitidas_'+k],'doc',r['doc_'+k],r['ref_'+k],'| tes',r[f'tes_{k}_0'],r[f'tes_doc_{k}_0'],r[f'tes_ref_original_{k}_0'],'->',r['tes_'+k],r['tes_doc_'+k],r['tes_ref_original_'+k],'ef',r['tes_ref_'+k],'pub',r['tes_pub_'+k])
        for n,t in(('r3',T0),('e5i',T)):
            for x in t.filter((c('company_id')==cid)&(c('especie')==k)&(c('doc_id')==str(r['tes_doc_'+k+('_0' if n=='r3' else '')]))&(c('data_ref')==r['tes_ref_original_'+k+('_0' if n=='r3' else '')])).iter_rows(named=True): print('     ',n,x['tipo_doc'],x['tesouraria'],x['base_tesouraria'],x['origem_base_tesouraria'],x['transformacoes_aplicadas'])
    print('  ev',[(str(e['data_ex']),e['classe'],round(e['razao_composta'],5),e['rotulos'],e['fontes']) for e in EV.filter(c('company_id')==cid).iter_rows(named=True)][:6])
D=L.filter((c('finalidade')=='dezembro_formacao')&(c('efeito_pct').abs()>=5))
for x in D.iter_rows(named=True): linha(x['company_id'],'dezembro_formacao',x['ano_mes'],('ON','PN') if x['company_id'][-6:] in('006173','011312') else ('ON',))
def xml(doc,kind):
    for p in Path(B+'fre_versoes_rad_20261207/trechos/'+str(doc)).glob('*'+kind+'*'):
        b=p.read_bytes().decode('utf8','replace')
        for bl in re.split(r'<%s\w*>'%kind,b)[1:6]: print('    ',dict(re.findall(r'<(DataFimExercicioSocial|CodigoEspecieAcao|QuantidadeFisicaSaldo\w+|QuantidadeAcoes\w+|DataAutorizacaoCapital|CodigoTipoCapital)>([^<]{1,30})<',bl)))
print('--28444'); xml(28444,'MovimentacaoValoresMobiliariosMantidosTesouraria'); xml(28444,'CapitalSocial')
print(T.filter((c('company_id')=='BR_CVM_022365')&(c('especie')=='ON')).sort('data_pub').select('tipo_doc','doc_id','data_ref','data_pub','tesouraria','base_tesouraria').head(14).rows())
print(pl.read_parquet(N+'acoes_docs_emitidas.parquet').filter((c('company_id')=='BR_CVM_022365')&(c('especie')=='ON')).sort('data_pub').select('tipo_doc','doc_id','data_ref','data_pub',pl.col('^emitidas.*$')).head(10).rows())
# mesma referencia
m=L.filter((c('causa')=='mesma_referencia_outra_quantidade')&(c('finalidade')=='mensal'))
def muda(k): return (c(f'tes_{k}')-c(f'tes_{k}__n')).abs()>0.5
m=m.with_columns(doc=pl.any_horizontal([(muda(k)&(c(f'tes_doc_{k}')!=c(f'tes_doc_{k}__n'))).fill_null(False) for k in('ON','PN')]))
print('\nMESMA REF',m.group_by('doc').agg(pl.len(),c('company_id').n_unique().alias('cos'),c('efeito_rs').sum()/1e9,(c('efeito_pct').abs()>=1).sum().alias('ge1')).rows(named=True))
print(m.filter(~c('doc')).group_by('company_id').agg(pl.len(),c('ano_mes').min().alias('de'),c('ano_mes').max().alias('ate'),c('tes_ON').first(),c('tes_ON__n').first(),c('tes_PN').first(),c('tes_PN__n').first(),c('efeito_pct').min()).rows())
print('ge1',m.filter(c('efeito_pct').abs()>=1).group_by('company_id','doc').agg(pl.len(),c('ano_mes').min().alias('de'),c('ano_mes').max().alias('ate'),c('tes_ON').first(),c('tes_ON__n').first(),c('tes_PN').first(),c('tes_PN__n').first(),c('efeito_pct').min()).rows())
print('NEG',[(n,t.filter((c('tes_ON')<0)|(c('tes_PN')<0)).group_by('company_id','finalidade').agg(pl.len(),c('ano_mes').min().alias('de'),c('ano_mes').max().alias('ate'),c('tes_ON').first(),c('tes_doc_ON').first()).rows()) for n,t in(('r3',pl.read_parquet(R+'capitalizacao_documental.parquet')),('e5i',J))]); print('NEGDOC',T.filter(c('tesouraria')<0).group_by('company_id','tipo_doc').len().rows(),T0.filter(c('tesouraria')<0).height); linha('BR_CVM_021350','mensal','2013-05'); linha('BR_CVM_009342','mensal','2020-04'); print(m.filter(c('doc')).select((c('tes_doc_ON__n')>c('tes_doc_ON')).sum().alias('doc novo maior')).rows())
r=L.filter((c('causa')=='referencia_mais_recente')&(c('finalidade')=='mensal')&(c('efeito_pct').abs()>=1))
print('\nREF RECENTE ge1',r.group_by('company_id').agg(pl.len(),c('ano_mes').min().alias('de'),c('ano_mes').max().alias('ate'),c('efeito_pct').min().alias('mn'),(c('efeito_rs').sum()/1e9).alias('bi')).rows())
G=pl.read_csv(E+'e5g_r3/data/classes_e5g.csv',infer_schema_length=None).filter(c('tabela')=='v2_25')
for x in r.group_by('company_id').agg(c('ano_mes').first()).iter_rows(named=True):
    linha(x['company_id'],'mensal',x['ano_mes'])
    for g in G.filter((c('company_id')==x['company_id'])&(c('ano_mes')==x['ano_mes'])).to_dicts(): print('  E5g',{k:g[k] for k in('classe','caso','tesouraria_tabela','trava_e5f','trava_ajustada','trava_base_data','trava_base_entrega','trava_so_numa_hipotese_de_base','e5f_pos_documento','e5f_pos_quantidade','pos_documento','pos_fator','pos_quantidade')})
linha('BR_CVM_002429','mensal',m.filter(c('company_id')=='BR_CVM_002429')['ano_mes'][0])
t=G.filter(c('trava_ajustada')&c('efeito_t2').is_null()); print('sem efeito',t.group_by('classe','preco_origem',c('me_documental').is_null().alias('me_nulo')).len().rows())
KK=['company_id','especie','tipo_doc','doc_id','versao','data_ref']; n=T.join(T0,on=KK,how='anti'); g=pl.read_csv(E+'comparacao/tesouraria_do_rad_gerada.csv',infer_schema_length=None)
print('novas',n.height,'geradas',g.height,g.columns); g=g.with_columns(c('doc_id').cast(str),c('data_ref').cast(str)); o=g.join(T0.with_columns(c('data_ref').cast(str)),on=['company_id','especie','doc_id','data_ref'],how='semi'); print('geradas com chave já na r3',o.height)
