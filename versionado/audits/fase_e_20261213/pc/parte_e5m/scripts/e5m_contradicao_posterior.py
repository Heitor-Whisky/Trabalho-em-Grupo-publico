"""E5m: linhas que usam posição da lista antes de a causa ser conhecida (leitura_desde > a), e os controles que mudam.
Uso: e5m_contradicao_posterior.py <pacote r3> <pacote e5m> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
R, N, E = [Path(x) for x in sys.argv[1:4]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']
L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String)).select('company_id', 'especie', 'doc_id', 'data_ref', 'causa_leitura', 'leitura_desde')
T = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet').join(pl.read_parquet(R / 'dados/capitalizacao_documental.parquet').select(K + [c('me_documental').alias('me_r3')]), on=K)
o = []
for k in ('ON', 'PN'):
    o.append(T.select(*K, 'a', 'me_documental', 'me_r3', c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_ref_original_{k}').cast(pl.Date).alias('data_ref'), c(f'tes_{k}').alias('tes'), c(f'emitidas_{k}').alias('emitidas')).with_columns(especie=pl.lit(k)).join(L, on=['company_id', 'especie', 'doc_id', 'data_ref']).filter(c('leitura_desde') > c('a')))
U = pl.concat(o).with_columns(efeito=c('me_documental') / c('me_r3') - 1).sort(K); U.write_csv(E / 'leitura/usa_posicao_contradita_depois.csv')
k = pl.read_csv(E / 'casos/controles_negativos.csv', infer_schema_length=None).filter(c('muda').cast(pl.String).str.to_lowercase() == 'true')
res = {'linhas': dict(U.group_by('finalidade').agg(pl.struct(K).n_unique()).iter_rows()), 'por_companhia': U.group_by('finalidade', 'company_id', 'especie', 'causa_leitura').agg(pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), tes=c('tes').first(), efeito_max_vs_r3=c('efeito').abs().max()).sort('finalidade', 'company_id').to_dicts(),
       'controles_que_mudam': k.group_by('controle', 'company_id', 'classe').agg(pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), r3=c('tes_definitiva').first(), e5m=c('tes_e5i').first(), doc=c('doc_e5i').first()).sort('controle', 'company_id').to_dicts()}
(E / 'leitura/resumo_contradicao_posterior.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for a, b in res.items():
    print('###', a); [print('  ', x) for x in (b if isinstance(b, list) else [b])]
