"""E5l: as opções para a posição sem data, por consulta (sem rodar a cadeia), nas linhas que mudam entre E5k e E5l.
Critério único de saldo antigo: a mesma quantidade já constava de posição com referência (ou 1ª entrega, se sem data) anterior à referência da posição que a E5k usava.
Opção 3: referência = min(entrega, fim do exercício em curso = último exercício datado + 1 ano); a posição datada vence o empate.
Uso: e5l_sem_data_opcoes.py <pacote r3> <pacote e5k> <pacote e5l> <blocos_data_0001.csv da E5k> <staging>"""
import json, sys
from datetime import date
from pathlib import Path
import polars as pl
R, J, N, BL, E = [Path(x) for x in sys.argv[1:6]]; c = pl.col; S = E / 'leitura'; K = ['company_id', 'finalidade', 'ano_mes']
d_ = lambda x: date.fromisoformat(str(x)[:10])
P = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
bl = {(str(r['doc_id']), 'ON' if str(r['especie']) == '1' else 'PN'): r for r in pl.read_csv(BL, infer_schema_length=None).iter_rows(named=True)}
t = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet').select(*K, *[c(f'p_{k}').alias(f'p_{k}') for k in ('ON',)], 'emitidas_ON', 'emitidas_PN', c('me_documental').alias('me_e5l')).join(pl.read_parquet(J / 'dados/capitalizacao_documental.parquet').select(*K, c('me_documental').alias('me_e5k')), on=K)
o = []
for r in pl.read_csv(S / 'sem_data_ordem.csv', infer_schema_length=None).with_columns(c('doc').cast(pl.String)).join(t, on=K).iter_rows(named=True):
    h = P.filter((c('company_id') == r['company_id']) & (c('especie') == r['especie']) & (c('tesouraria') == r['saldo_sem_data']) & (c('data_ref') <= d_(r['entrega'])) & (c('data_pub') <= d_(r['entrega'])))
    h = h.filter((pl.lit(d_(r['entrega'])) - c('data_ref')).dt.total_days() <= 730)
    pe, rk = h['data_ref'].min(), d_(r['ref_e5k'])
    ult = d_(bl[(r['doc'], r['especie'])]['ultimo_exercicio_datado']); fim = date(ult.year + 1, ult.month, ult.day); nova = min(d_(r['entrega']), fim)
    q = r['saldo_e5k']; arred = q is not None and abs(q - r['saldo_sem_data']) < 1000
    o.append({k: r[k] for k in K + ['especie', 'doc', 'entrega', 'saldo_sem_data', 'ref_e5k', 'saldo_e5k', 'me_e5k', 'me_e5l']} | {'saldo_desde': str(pe), 'antigo': pe < rk, 'so_arredondamento': arred, 'ref_opcao3': str(nova), 'opcao3_usa_sem_data': nova > rk, 'pct_emitidas': abs((r['tes_e5k'] or q or 0) - r['tes_e5l']) / (r[f"emitidas_{r['especie']}"] or 1) * 100, 'ef_rs_mi': None if r['me_e5k'] is None else (r['me_e5l'] - r['me_e5k']) / 1e6})
O = pl.DataFrame(o, infer_schema_length=None).sort(*K); O.write_csv(S / 'sem_data_opcoes.csv')
g = O.group_by('company_id', 'especie', 'finalidade', 'antigo', 'so_arredondamento', 'opcao3_usa_sem_data').agg(pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), pct=c('pct_emitidas').max().round(3), soma_mi=c('ef_rs_mi').sum().round(1), soma_abs_mi=c('ef_rs_mi').abs().sum().round(1), me_mi=(c('me_e5l').sum() / 1e6).round(0)).sort('company_id', 'de')
for x in g.iter_rows(named=True): print(x)
print(O.group_by('finalidade', 'antigo', 'opcao3_usa_sem_data').len().sort('finalidade', 'antigo').rows())
for k, e_ in (('004170', 'PN'), ('023221', 'ON')):
    for n, p in (('e5k', J), ('e5l', N)):
        L = pl.read_parquet(p / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').filter(c('company_id').str.ends_with(k) & (c('especie') == e_))
        print(k, n, L.select('causa_leitura', c('data_ref').cast(pl.String), 'tesouraria', 'emitidas_no_fre', 'emitidas_na_data').unique().rows()[:6])
    em = pl.read_parquet(N / 'dados/acoes_docs_emitidas.parquet').filter(c('company_id').str.ends_with(k) & (c('especie') == e_) & c('data_ref').is_between(date(2017, 8, 1), date(2019, 1, 31))); print('   emitidas', em.select(c('data_ref').cast(pl.String), 'tipo_doc', 'emitidas').unique().sort('data_ref').rows())
v = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5k', J), ('e5l', N))}
cols = ['classe_pn_fora_do_conjunto', 'motivo_incerteza_tesouraria', 'tesouraria_indeterminada_ON', 'tesouraria_classe_extinta_reclassificada', 'sucessao_docs_ON', 'estimada_ON', 'classe_sem_preco_valida', 'pn_sem_divisao_publicada']
w = v['e5k'].select(*K, *cols).join(v['e5l'].select(*K, *[c(x).alias(x + '_l') for x in cols], mar=c('tesouraria_para_leitura_ON').is_not_null() | c('tesouraria_para_leitura_PN').is_not_null()), on=K)
for x in cols: print('e5k x e5l', x, w.filter(c(x).cast(pl.String).ne_missing(c(x + '_l').cast(pl.String))).group_by('company_id', 'mar').len().rows())
