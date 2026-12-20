"""E5o: dados abertos, exercício em curso já datado: linhas do fre_tesouraria cujo exercício termina no próprio ano do FRE (ano_fre), isto é, o exercício que estava em curso quando o FRE
do ano foi feito. Na mesma referência, outro documento (ITR/DFP ou FRE de outro ano) traz outra quantidade? Quantas linhas da r3 e da E5o usam a posição, e em quantas a diferença já era conhecida.
Uso: e5o_abertos_em_curso.py <pacote r3> <pacote e5o> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
R, N, E = [Path(x) for x in sys.argv[1:4]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; S = E / 'leitura'; res = {}
F = pl.read_parquet(N / 'camada_dados/dados/fre_tesouraria.parquet').filter(c('Valor_Mobiliario') == 'Ações').with_columns(c('ID_Documento').cast(pl.String).alias('doc_id'), fim=c('Data_Fim_Exercicio_Social').str.to_date(strict=False), ent=c('data_entrega').str.to_date(strict=False), ano=c('ano_fre').cast(pl.Int64), especie=pl.when(c('Especie_Acao') == 'Ordinária').then(pl.lit('ON')).otherwise(pl.lit('PN')))
res['17415'] = F.filter(c('doc_id') == '17415').select('company_id', 'ano', 'Versao', 'ent', 'fim', 'especie', 'Quantidade_Inicial', 'Quantidade_Final').rows(named=True)
u = F.group_by('doc_id').agg(c('fim').max().alias('ult'))
C = F.join(u, on='doc_id').filter((c('fim').dt.year() == c('ano')) | (c('fim') > c('ent')))
res['linhas'] = {'total': F.height, 'em_curso': C.height, 'docs': C['doc_id'].n_unique(), 'cias': C['company_id'].n_unique(), 'entregue_depois_do_fim': C.filter(c('ent') >= c('fim')).height, 'por_ano_fre': dict(C.group_by('ano').len().sort('ano').iter_rows())}
curso = C.select('company_id', 'especie', 'doc_id', c('fim').alias('data_ref'), 'ent').unique(['company_id', 'especie', 'doc_id', 'data_ref'])
T = {}
for n, p in (('r3', R), ('e5o', N)):
    P = pl.read_parquet(p / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)); t = pl.read_parquet(p / 'dados/capitalizacao_documental.parquet')
    X = curso.join(P.filter(c('tipo_doc') == 'FRE_tesouraria').select('company_id', 'especie', 'doc_id', 'data_ref', c('tesouraria').alias('q')), on=['company_id', 'especie', 'doc_id', 'data_ref'])
    L = pl.concat([t.select(*K, 'a', c('me_documental').alias('me'), pl.lit(k).alias('especie'), c(f'tes_{k}').alias('tes'), c(f'emitidas_{k}').alias('emitidas'), c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_ref_original_{k}').cast(pl.Date).alias('data_ref')) for k in ('ON', 'PN')]).join(X, on=['company_id', 'especie', 'doc_id', 'data_ref']).filter(c('emitidas') > 0)
    o = []
    for r in L.iter_rows(named=True):
        q = P.filter((c('company_id') == r['company_id']) & (c('especie') == r['especie']) & (c('data_ref') == r['data_ref']) & (c('doc_id') != r['doc_id']) & c('tesouraria').is_not_null()).join(curso.select('company_id', 'especie', 'doc_id', 'data_ref'), on=['company_id', 'especie', 'doc_id', 'data_ref'], how='anti').sort('data_pub').to_dicts()
        # quantidade que o ITR/DFP ou o FRE do ano seguinte dá à mesma referência
        seg = [x for x in q if x['tipo_doc'] in ('ITR', 'DFP') or x['data_pub'] > r['ent']]; con = [x for x in seg if x['data_pub'] <= r['a']]; v = (con or seg or [None])[-1]
        rel = abs(v['tesouraria'] - r['q']) / r['emitidas'] if v else None
        o.append(r | {'outro_doc': v and v['doc_id'], 'outro_tipo': v and v['tipo_doc'], 'outro_pub': v and v['data_pub'], 'outra_q': v and v['tesouraria'], 'ja_conhecida': bool(con), 'dif_pct_emitidas': 100 * rel if v else None, 'repete_anterior': P.filter((c('company_id') == r['company_id']) & (c('especie') == r['especie']) & (c('data_ref') < r['data_ref']) & (c('tesouraria') == r['q'])).height > 0})
    O = pl.DataFrame(o, infer_schema_length=None).with_columns(sit=pl.when(c('outra_q').is_null()).then(pl.lit('sem outro documento')).when(c('dif_pct_emitidas') <= 0.001).then(pl.lit('confere')).when(c('ja_conhecida')).then(pl.lit('difere, já conhecida')).otherwise(pl.lit('difere, só depois'))).sort(*K); O.write_csv(S / f'abertos_em_curso_{n}.csv'); T[n] = O
    res[f'{n}_situacao'] = O.group_by('finalidade', 'sit').agg(pl.struct(K).n_unique().alias('linhas'), c('company_id').n_unique().alias('cias'), c('dif_pct_emitidas').max().round(3), (c('dif_pct_emitidas') > 0.1).sum().alias('acima_0_1pct'), c('repete_anterior').sum()).sort('finalidade', 'sit').to_dicts()
    res[f'{n}_difere_acima_0_1pct'] = O.filter(c('dif_pct_emitidas') > 0.1).group_by('company_id', 'especie', 'finalidade', 'sit', 'doc_id', 'data_ref', 'q', 'outro_doc', 'outro_tipo', 'outra_q').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('dif_pct_emitidas').max().round(2), c('repete_anterior').first(), c('me').is_null().sum().alias('nulas')).sort('dif_pct_emitidas', descending=True).to_dicts()
(S / 'resumo_abertos_em_curso.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for a, b in res.items():
    print('###', a); [print('  ', x) for x in (b if isinstance(b, list) else [b])]
