import polars as pl
c = pl.col
for n, p in {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
             'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}.items():
    t = pl.read_parquet(p).filter(c('finalidade') == 'mensal')
    ks = [k for k in ('ON', 'PN', 'PNA', 'PNB', 'PNC', 'PND') if f'p_{k}' in t.columns]
    semp = t.filter(pl.all_horizontal([c(f'p_{k}').is_null() for k in ks]) & (c('q_ON').fill_null(0) > 0))
    print(n, 'linhas sem preço em classe nenhuma e q_ON>0:', semp.height, semp['me_documental'].is_null().sum(), 'com me NA;', semp.filter(c('me_documental') == 0).height, 'com me 0')
    cg = t.filter(c('company_id') == 'BR_CVM_021393')
    print(cg.group_by(c('p_ON').is_null().alias('sem_preco')).agg(pl.len(), c('me_documental').is_null().sum().alias('me_na')))
