"""E5k, conferências do relatório: (a) a chave da lista no e04 é E (ent), não company_id; (b) capitalização da r3 das linhas sem valor, por linha única; (c) materialidade da divergência
nas linhas com emissão; (d) o bloco com data 0001-01-01 é o exercício em curso? Uso: e5k_conferencias.py <pacote r3> <pacote e5k> <trechos> <staging>"""
import json, re, sys
from pathlib import Path
import polars as pl
R, N, TR, E = [Path(x) for x in sys.argv[1:5]]; c = pl.col; K = ['company_id', 'finalidade', 'ano_mes']; S = E / 'leitura'; res = {}
T = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet'); r3 = pl.read_parquet(R / 'dados/capitalizacao_documental.parquet')
L = pl.read_parquet(N / 'dados/acoes_docs_tesouraria_fre_para_leitura.parquet').with_columns(c('doc_id').cast(pl.String))
res['E_diferente_de_company_id'] = T.filter(c('E') != c('company_id')).group_by('company_id', 'E').len().sort('company_id').to_dicts()
ids = set(L['company_id'].to_list()); res['desses_com_E_na_lista'] = [x for x in res['E_diferente_de_company_id'] if x['E'] in ids]
esc = 0
for k in ('ON', 'PN'):
    esc += T.filter(c(f'tesouraria_para_leitura_{k}').is_null()).select('E', 'a', 'me_documental', c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_ref_original_{k}').cast(pl.Date).alias('data_ref')) \
        .join(L.filter(c('especie') == k).select(c('company_id').alias('E'), 'doc_id', 'data_ref', 'leitura_desde'), on=['E', 'doc_id', 'data_ref']).filter(c('leitura_desde') <= c('a')).height
res['escape_com_chave_E'] = esc
m = pl.read_csv(E / 'leitura/linhas_para_leitura.csv', infer_schema_length=None)
m = m.with_columns(pn0=(c('classe') == 'PN') & (c('emitidas').fill_null(0) == 0))
u = m.group_by(K).agg(c('me_documental_r3').first(), c('pn0').any())
res['me_r3_bi'] = {f'{f} | pn_sem_emissao={p}': [n, round((v or 0) / 1e9, 1)] for f, p, n, v in u.group_by('finalidade', 'pn0').agg(pl.len(), c('me_documental_r3').sum()).iter_rows()}
# materialidade: maior menos menor quantidade conhecida até a, sobre as emitidas
a_ = T.select(K + ['a']); w = []
P = pl.concat([pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').filter(c('tipo_doc') == 'FRE_tesouraria').select('company_id', 'especie', c('doc_id').cast(pl.String), 'data_ref', 'data_pub', 'tesouraria')])
for r in m.filter((c('causa') == 'fre_contraditorio_entre_versoes') & ~c('pn0')).join(a_, on=K).iter_rows(named=True):
    q = P.filter((c('company_id') == r['company_id']) & (c('especie') == r['classe']) & (c('data_ref').cast(pl.String) == str(r['ref'])) & (c('data_pub') <= r['a']))['tesouraria']
    w.append({k: r[k] for k in K} | {'classe': r['classe'], 'ref': r['ref'], 'min': q.min(), 'max': q.max(), 'emitidas': r['emitidas'], 'pct': 100 * (q.max() - q.min()) / r['emitidas'] if q.len() and r['emitidas'] else None, 'me_r3': r['me_documental_r3']})
W = pl.DataFrame(w, infer_schema_length=None); W.write_csv(S / 'materialidade_contradicao.csv')
res['materialidade'] = W.group_by('finalidade', 'company_id', 'classe').agg(linhas=pl.len(), minq=c('min').first(), maxq=c('max').first(), emitidas=c('emitidas').first(), pct=c('pct').max().round(4), me_r3_bi=(c('me_r3').max() / 1e9).round(2)).sort('finalidade', 'company_id').to_dicts()
Z = pl.read_csv(S / 'posicoes_data_0001.csv', infer_schema_length=None); o = []
for d, p in Z.select('doc_id', 'data_pub').unique().sort('data_pub').iter_rows():
    for f in sorted((TR / str(d)).glob('*MovimentacaoValoresMobiliariosMantidosTesouraria*')):
        b = f.read_bytes().decode('utf8', 'replace'); bl = re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>', b)[1:]
        g = lambda x, t: (z.group(1) if (z := re.search(rf'<{t}>([^<]*)<', x)) else None)
        v = [(g(x, 'DataFimExercicioSocial'), g(x, 'CodigoEspecieAcao'), g(x, 'QuantidadeFisicaSaldoInicial'), g(x, 'QuantidadeFisicaSaldoFinal')) for x in bl if g(x, 'CodigoValorMobiliario') == '1']
        norm = [x for x in v if x[0] and x[0][:4] != '0001']
        for x in v:
            if x[0] and x[0][:4] == '0001':
                ult = max((y[0][:10] for y in norm if y[1] == x[1]), default=None)
                fu = [y[3] for y in norm if y[1] == x[1] and y[0][:10] == ult]
                o.append({'doc_id': d, 'company_id': Z.filter(c('doc_id') == d)['company_id'][0], 'entrega': p, 'especie': x[1], 'inicial': x[2], 'final': x[3], 'ultimo_exercicio_datado': ult, 'final_do_ultimo': fu[0] if fu else None, 'continua_o_ultimo': bool(fu) and x[2] in fu, 'ordem': 'ultimo' if v.index(x) == len(v) - 1 else 'primeiro' if v.index(x) == 0 else 'meio'})
D = pl.DataFrame(o, infer_schema_length=None); D.write_csv(S / 'blocos_data_0001.csv')
res['data_0001'] = D.group_by('continua_o_ultimo', 'ordem').len().to_dicts(); res['data_0001_exemplos'] = D.unique('company_id', keep='first', maintain_order=True).to_dicts()
(S / 'resumo_conferencias.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for k, x in res.items():
    print('###', k); [print('  ', y) for y in (x if isinstance(x, list) else [x])]
