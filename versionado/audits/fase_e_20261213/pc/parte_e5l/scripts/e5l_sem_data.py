"""E5l: as posições que na E5k tinham data 0001-01-01 e agora têm como referência a entrega do FRE: quantidade, choque com outro bloco de mesma chave, causa na lista e linhas que passam a usá-las.
Uso: e5l_sem_data.py <pacote r3> <pacote e5k> <pacote e5l> <posicoes_data_0001.csv da E5k> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
R, J, N, Z, E = [Path(x) for x in sys.argv[1:6]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; S = E / 'leitura'; res = {}
z = pl.read_csv(Z, infer_schema_length=None).select('company_id', 'especie', c('doc_id').cast(pl.String), c('data_pub').cast(pl.String).str.to_date(), c('tesouraria').alias('q_e5k'))
le = lambda p: pl.read_parquet(p / 'dados/acoes_docs_tesouraria.parquet').filter(c('tipo_doc') == 'FRE_tesouraria').with_columns(c('doc_id').cast(pl.String))
P, Q = le(N), le(J)
res['data_0001_restantes'] = P.filter(c('data_ref').dt.year() < 1900).height
k4 = ['company_id', 'especie', 'doc_id']
x = z.join(P.filter(c('data_ref') == c('data_pub')).select(*k4, c('tesouraria').alias('q_e5l')), on=k4, how='left')
ja = Q.filter(c('data_ref') == c('data_pub')).select(*k4, c('tesouraria').alias('q_mesma_chave_na_e5k'))
L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String)).filter(c('data_ref') == c('data_pub')).select(*k4, 'causa_leitura', 'leitura_desde')
x = x.join(ja, on=k4, how='left').join(L, on=k4, how='left')
T = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5k', J), ('e5l', N))}
u = []
for k in ('ON', 'PN'):
    t = T['e5l'].select(*K, 'a', c('me_documental').alias('me'), c(f'tes_{k}').alias('tes'), c(f'emitidas_{k}').alias('emitidas'), c(f'tesouraria_para_leitura_{k}').alias('marca'), c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_ref_original_{k}').cast(pl.Date, strict=False).alias('ref')).with_columns(especie=pl.lit(k))
    for n in ('r3', 'e5k'):
        t = t.join(T[n].select(*K, c('me_documental').alias(f'me_{n}'), c(f'tes_{k}').alias(f'tes_{n}'), c(f'tes_doc_{k}').cast(pl.String).alias(f'doc_{n}'), c(f'tes_ref_original_{k}').cast(pl.String).alias(f'ref_{n}')), on=K)
    u.append(t.join(z, on=k4).filter(c('ref') == c('data_pub')))
U = pl.concat(u).with_columns(ef_e5k=c('me') / c('me_e5k') - 1, ef_r3=c('me') / c('me_r3') - 1).sort(*K); U.write_csv(S / 'linhas_com_posicao_sem_data.csv')
n_ = U.group_by(k4).agg(linhas=pl.len())
x = x.join(n_, on=k4, how='left').with_columns(c('linhas').fill_null(0)).sort('company_id', 'data_pub'); x.write_csv(S / 'posicoes_sem_data_e5l.csv')
res['posicoes'] = {'total': x.height, 'achadas_com_ref_na_entrega': x['q_e5l'].is_not_null().sum(), 'mesma_quantidade': x.filter(c('q_e5l') == c('q_e5k')).height, 'ja_havia_a_chave': x['q_mesma_chave_na_e5k'].is_not_null().sum(), 'usadas': x.filter(c('linhas') > 0).height}
res['quantidade_diferente_ou_sumida'] = x.filter(c('q_e5l').ne_missing(c('q_e5k'))).to_dicts()
res['causas'] = x.group_by('causa_leitura').len().to_dicts()
d = c('me') - c('me_e5k')
res['linhas_por_companhia'] = U.group_by('finalidade', 'company_id', 'especie').agg(n=pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), marcadas=c('marca').is_not_null().sum(), mudam_tes=c('tes').ne_missing(c('tes_e5k')).sum(), mudam_me=c('me').ne_missing(c('me_e5k')).sum(), tes=c('tes').first(), tes_e5k=c('tes_e5k').first(), tes_r3=c('tes_r3').first(), emitidas=c('emitidas').first(), ef_max_e5k=c('ef_e5k').abs().max(), dif_bi_e5k=(d.sum() / 1e9).round(4)).sort('finalidade', 'company_id').to_dicts()
(S / 'resumo_sem_data.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for a, b in res.items():
    print('###', a); [print('  ', y) for y in (b if isinstance(b, list) else [b])]
