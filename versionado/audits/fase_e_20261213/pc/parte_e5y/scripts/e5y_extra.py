"""E5y, acréscimo da revisão: para cada documento marcado pos_evento_antecipado_pela_quantidade na ligada:
evento usado (primeiro com data ex nos 120 dias depois de max(data_ref, data_pub)), razão, outros eventos na janela, data_aprovacao do razão e data do IPE do evento,
entregue antes da menor delas?, comparador refeito como no código (documento dos 400 dias anteriores, entregue até ele, quantidade na véspera da data ex × razão a 1%),
se está na lista M1 da E5x; linhas depois da data ex de 010456 e 012653; eventos 012653 e 011975.
Uso: e5y_extra.py <controle> <ligada> <m1_documentos_e5x.csv> <saída>"""
import sys, math; from pathlib import Path; from datetime import timedelta as td
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
C, L, M1, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]) / 'dados', Path(sys.argv[3]), Path(sys.argv[4])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(500); pl.Config.set_tbl_rows(150); pl.Config.set_fmt_str_lengths(45)
def p(t, x): print('\n###', t); print(x)
comp = pl.read_parquet(L / 'eventos_composicao.parquet').with_columns(pl.when(c('classe') == 'ON').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('especie'))
ev = comp.group_by('company_id', 'especie', 'data_ex').agg(c('razao_composta').sort().mean().alias('razao'), c('rotulos').first(), c('evento_ids').str.split(',').list.explode(keep_nulls=False, empty_as_null=False).unique().alias('ids'))
led = pl.read_parquet(L / 'eventos_ledger.parquet').select('evento_id', 'data_aprovacao', 'fontes')
cpv = pl.read_parquet(L / 'eventos_comprovacao.parquet').select('evento_id', 'ipe_evento_data')
evx = ev.explode('ids').join(led.join(cpv, on='evento_id', how='full', coalesce=True), left_on='ids', right_on='evento_id', how='left').group_by('company_id', 'especie', 'data_ex').agg(
    c('razao').first(), c('rotulos').first(), c('data_aprovacao').min(), c('ipe_evento_data').min(), c('fontes').drop_nulls().unique().sort().str.join('+'))
EVS = {}
for r in evx.sort('data_ex').iter_rows(named=True): EVS.setdefault((r['company_id'], r['especie']), []).append(r)
def cum(ch, d): return sum(math.log(e['razao']) for e in EVS.get(ch, []) if e['data_ex'] <= d and e['razao'])
EL = pl.read_parquet(L / 'acoes_docs_emitidas.parquet')
marc = EL.filter(c('base_do_documento') == 'pos_evento_antecipado_pela_quantidade')
DOCS = {}
for (cid, esp), g in EL.sort('data_ref', 'data_pub', maintain_order=True).group_by('company_id', 'especie', maintain_order=True): DOCS[(cid, esp)] = g.to_dicts()
m1 = pl.read_csv(M1, infer_schema_length=0).filter(c('cadeia_divide_pela_razao') == 'false')
m1k = {(r['company_id'], r['especie'], r['doc_id']) for r in m1.iter_rows(named=True)}
rows = []
for x in marc.iter_rows(named=True):
    ch = (x['company_id'], x['especie']); lim = max(x['data_pub'], x['data_ref'])
    win = [e for e in EVS.get(ch, []) if lim < e['data_ex'] <= lim + td(days=120) and e['razao'] and abs(math.log(e['razao'])) > 0.005]
    e = win[0] if win else None
    ad = min([d for d in (e and e['data_aprovacao'], e and e['ipe_evento_data']) if d is not None], default=None) if e else None
    docs = DOCS[ch]; i = next(k for k, d in enumerate(docs) if str(d['doc_id']) == str(x['doc_id']) and d['versao'] == x['versao'] and d['tipo_doc'] == x['tipo_doc'])
    yy = None
    if e:
        cv = cum(ch, e['data_ex'] - td(days=1))
        for y in reversed(docs[:i]):
            if not (x['data_ref'] - td(days=400) <= y['data_ref'] < x['data_ref'] and y['data_pub'] <= x['data_pub'] and y['emitidas_no_documento'] and y['emitidas_no_documento'] > 0) or y['base_do_documento'] == 'pos_evento_antecipado_pela_quantidade':
                continue
            yv = y['emitidas'] * math.exp(cv - cum(ch, y['data_ref_efetiva'] or y['data_ref']))
            if abs(math.log(x['emitidas_no_documento'] / (yv * e['razao']))) < 0.01 and abs(math.log(x['emitidas_no_documento'] / yv)) >= 0.01:
                yy = (y, yv); break
    rows.append(dict(company_id=x['company_id'], especie=x['especie'], tipo_doc=x['tipo_doc'], doc_id=str(x['doc_id']), versao=x['versao'], data_ref=x['data_ref'], data_pub=x['data_pub'],
                     q_doc=x['emitidas_no_documento'], data_ex=e and e['data_ex'], razao=e and e['razao'], ln_razao=e and math.log(e['razao']), rotulos=e and e['rotulos'], fontes_evento=e and e['fontes'],
                     eventos_na_janela=len(win), outros=','.join(f"{w['data_ex']}:{w['razao']:.4g}" for w in win[1:]),
                     data_aprovacao=e and e['data_aprovacao'], ipe_data=e and e['ipe_evento_data'], aprov_div=ad, entregue_antes_da_aprov_div=(ad is not None and x['data_pub'] < ad), sem_data_aprovacao=(e is not None and e['data_aprovacao'] is None),
                     anterior_tipo=yy and yy[0]['tipo_doc'], anterior_doc=yy and str(yy[0]['doc_id']), anterior_ref=yy and yy[0]['data_ref'], anterior_pub=yy and yy[0]['data_pub'], anterior_q_vespera=yy and yy[1],
                     ln_com_razao=yy and math.log(x['emitidas_no_documento'] / (yy[1] * e['razao'])), dias_ref_anterior=yy and (x['data_ref'] - yy[0]['data_ref']).days,
                     na_lista_m1_e5x=(x['company_id'], x['especie'], str(x['doc_id'])) in m1k))
R = pl.DataFrame(rows, infer_schema_length=None).sort('company_id', 'especie', 'data_pub'); R.write_csv(O / 'marcados_detalhe.csv')
p(f'marcados: {R.height}, cias {R["company_id"].n_unique()}; entregues antes da aprovação/divulgação: {R["entregue_antes_da_aprov_div"].sum()}; sem data_aprovacao no razão: {R["sem_data_aprovacao"].sum()}; sem nenhuma data: {R.filter(c("aprov_div").is_null()).height}; dois ou mais eventos na janela: {R.filter(c("eventos_na_janela") > 1).height}; na lista M1 da E5x: {R["na_lista_m1_e5x"].sum()}', R)
p('|ln razão| < 0,15', R.filter(c('ln_razao').abs() < 0.15))
p('lista M1 da E5x que a regra NÃO marcou', m1.filter(~pl.struct('company_id', 'especie', 'doc_id').map_elements(lambda s: (s['company_id'], s['especie'], s['doc_id']) in {(r['company_id'], r['especie'], r['doc_id']) for r in R.iter_rows(named=True)}, return_dtype=pl.Boolean)).select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'q', 'data_ex', 'razao', 'anterior_doc', 'anterior_pub'))
# pós-ex e eventos
K = ['company_id', 'finalidade', 'ano_mes']; f = 'capitalizacao_documental.parquet'
cc, cl = pl.read_parquet(C / f), pl.read_parquet(L / f)
sel = ['me_documental', 'q_ON', 'q_PN', 'p_ON', 'p_PN', 'doc_ON', 'doc_PN', 'emitidas_ON', 'emitidas_PN']
for cid, a, b in (('BR_CVM_010456', '2013-02', '2013-06'), ('BR_CVM_012653', '2013-12', '2014-05'), ('BR_CVM_011975', '2018-11', '2019-07'), ('BR_CVM_000094', '2014-03', '2014-06'), ('BR_CVM_021091', '2014-02', '2014-05')):
    g = lambda t: t.filter(c('company_id') == cid, c('ano_mes') >= a, c('ano_mes') <= b, c('finalidade') == 'mensal').select(*K, *sel)
    p(f'{cid} mensal (controle | ligada)', g(cc).join(g(cl), on=K, suffix='_lig').select(*K, *[z for s in sel for z in (s, s + '_lig')]).sort('ano_mes'))
    p(f'{cid} eventos', evx.filter(c('company_id') == cid, c('data_ex') >= pl.date(int(a[:4]) - 1, 1, 1), c('data_ex') <= pl.date(int(b[:4]) + 1, 12, 31)).sort('data_ex'))
    p(f'{cid} documentos de emitidas (ligada)', EL.filter(c('company_id') == cid, c('data_ref') >= pl.date(int(a[:4]) - 1, 6, 1), c('data_ref') <= pl.date(int(b[:4]), 12, 31)).select(
        'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas_no_documento', 'emitidas', 'base_do_documento', 'data_ref_efetiva', 'fator_para_base_anterior').sort('especie', 'data_ref', 'data_pub'))
