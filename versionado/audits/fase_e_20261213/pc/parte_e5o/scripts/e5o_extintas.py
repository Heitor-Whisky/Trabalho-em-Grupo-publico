import polars as pl
c=pl.col; B='C:/motor_execucoes/'; K=['company_id','finalidade','ano_mes']
Z=pl.read_csv(B+'fase_e_20261214/e5o/leitura/especie_sem_emissao_com_tesouraria.csv',infer_schema_length=None).filter(c('extinta_depois_da_posicao'))
T={n:pl.read_parquet(B+f'ff3_pacote_v2_25_{n}/dados/capitalizacao_documental.parquet') for n in('r3','e5o')}
for r in Z.iter_rows(named=True):
    g={n:t.filter((c('company_id')==r['company_id'])&(c('finalidade')==r['finalidade'])&(c('ano_mes')==r['ano_mes'])).to_dicts()[0] for n,t in T.items()}
    k=r['especie']; ou='ON' if k=='PN' else 'PN'; x=g['e5o']; y=g['r3']
    print(r['company_id'][-6:],r['finalidade'][:3],r['ano_mes'],k,'ref',r['tes_ref'],'saldo',r['saldo'],'| emit',x[f'emitidas_{k}'],x[f'estado_{k}'],'sup',x[f'tesouraria_superada_desconsiderada_{k}'],'leg',x['tesouraria_classe_extinta_reclassificada'],'| outra e5o',x[f'tes_{ou}'],str(x[f'tes_ref_original_{ou}']),x[f'emitidas_{ou}'],'r3',y[f'tes_{ou}'],'itr+',r['itr_seguinte'],r['itr_seguinte_na_outra'],'ef_r3',None if not y['me_documental'] else round(x['me_documental']/y['me_documental']-1,5))
