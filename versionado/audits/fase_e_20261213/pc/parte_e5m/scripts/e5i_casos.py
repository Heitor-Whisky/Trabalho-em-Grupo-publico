"""E5i (passos 3 e 4): (a) das linhas travadas da E5g na 2.25 definitiva, quais deixam de travar na tabela e5i e por quê (cruza com as causas da E5h); linhas novas;
(b) casos B, G, H, I, J: tesouraria da definitiva, da e5i e posição que supera da E5g; (c) as 36 linhas da E5d (camada conferencia_e5d_20261214): a tesouraria nova bate com
a posição verdadeira do registro?; (d) controles negativos: D (020710), C (016101), A (006173 2014-08..2015-04) e as classes que na E5g só travavam numa hipótese de base
(se a tesouraria muda aí, a linha do RAD entrou na base errada).
Uso: python -I e5i_casos.py <classes_e5g.csv da E5g (definitiva)> <classes_e5g.csv refeita na e5i> <causas_classes.csv da E5h> <cap definitiva> <cap e5i>
     <posicoes_mes_a_mes.csv da E5d> <erro_provado_proposto_e5d.csv> <pasta de saída>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
G0, G1, H5, CO, CN, PM, ED, S = [Path(x) for x in sys.argv[1:9]]
S.mkdir(parents=True, exist_ok=True)
res = {}
k3 = ['company_id', 'ano_mes', 'classe']
g0 = pl.read_csv(G0, infer_schema_length=None).filter(c('tabela') == 'v2_25')
g1 = pl.read_csv(G1, infer_schema_length=None).filter(c('tabela') == 'v2_25')
h5 = pl.read_csv(H5, infer_schema_length=None).select(*k3, 'causa', 'subcausa', 'versao_posterior_mesma_quantidade')
t0 = g0.filter(c('trava_ajustada'))
t1 = g1.filter(c('trava_ajustada'))
x = t0.select(*k3, 'pos_quantidade', 'tesouraria_tabela').join(g1.select(*k3, c('trava_ajustada').alias('trava_e5i'), c('tesouraria_tabela').alias('tes_e5i')), on=k3, how='left') \
      .join(h5, on=k3, how='left')
x = x.with_columns(c('trava_e5i').fill_null(False),
                   pl.when(c('subcausa').str.starts_with('so_versao_posterior') & c('versao_posterior_mesma_quantidade')).then(pl.lit('versao_posterior_mesma_quantidade'))
                   .when(c('subcausa').str.starts_with('so_versao_posterior')).then(pl.lit('versao_posterior_quantidade_diferente'))
                   .when(c('subcausa').str.starts_with('intra_ano')).then(pl.lit('intra_ano'))
                   .when(c('subcausa').str.starts_with('fim_de_exercicio')).then(pl.lit('020788_especie'))
                   .when(c('causa') == 'composicao').then(pl.lit('IMC_composicao')).otherwise(c('subcausa')).alias('causa_e5h'))
x.write_csv(S / 'travadas_definitiva_na_e5i.csv')
lin0 = t0.select('company_id', 'ano_mes').unique()
lin1 = t1.select('company_id', 'ano_mes').unique()
res['travadas'] = {
    'linhas_definitiva': lin0.height, 'linhas_e5i': lin1.height,
    'linhas_que_deixam_de_travar': lin0.join(lin1, on=['company_id', 'ano_mes'], how='anti').height,
    'linhas_que_continuam': lin0.join(lin1, on=['company_id', 'ano_mes'], how='inner').height,
    'linhas_novas_travadas': lin1.join(lin0, on=['company_id', 'ano_mes'], how='anti').height,
    'classes_por_causa_e5h': {f'{a_} | continua={b_}': n for a_, b_, n in x.group_by('causa_e5h', 'trava_e5i').len().sort('causa_e5h', 'trava_e5i').iter_rows()}}
novas = t1.join(t0, on=k3, how='anti')
novas.write_csv(S / 'travadas_novas_e5i.csv')
res['travadas']['classes_novas'] = novas.height
res['travadas']['classes_novas_por_fonte'] = dict(novas.group_by('pos_fonte').len().iter_rows()) if novas.height else {}

cap0, cap1 = pl.read_parquet(CO), pl.read_parquet(CN)
cm = ['company_id', 'ano_mes', 'd', 'a'] + [f'{p}_{k}' for k in ('ON', 'PN') for p in ('tes', 'tes_doc', 'tes_ref_original', 'tes_pub', 'q')] + ['me_documental']
j = cap0.filter(c('finalidade') == 'mensal').select(cm).join(cap1.filter(c('finalidade') == 'mensal').select(cm), on=['company_id', 'ano_mes'], suffix='_e5i')


def linha(cid, am, k):
    r = j.filter((c('company_id') == cid) & (c('ano_mes') == am))
    if not r.height:
        return None
    r = r.to_dicts()[0]
    return {'tes_definitiva': r[f'tes_{k}'], 'doc_def': r[f'tes_doc_{k}'], 'ref_def': r[f'tes_ref_original_{k}'],
            'tes_e5i': r[f'tes_{k}_e5i'], 'doc_e5i': r[f'tes_doc_{k}_e5i'], 'ref_e5i': r[f'tes_ref_original_{k}_e5i'], 'pub_e5i': r[f'tes_pub_{k}_e5i'],
            'me_def': r['me_documental'], 'me_e5i': r['me_documental_e5i']}


CASOS = {'B': ('BR_CVM_020451', '2017-06', 'ON'), 'G': ('BR_CVM_011312', '2016-06', 'ON'), 'H': ('BR_CVM_020575', '2011-07', 'ON'),
         'I': ('BR_CVM_014320', '2011-05', 'PN'), 'J': ('BR_CVM_017892', '2015-05', 'ON')}
casos = {}
for n, (cid, am, k) in CASOS.items():
    p = g0.filter((c('company_id') == cid) & (c('ano_mes') == am) & (c('classe') == k))
    q = g1.filter((c('company_id') == cid) & (c('ano_mes') == am) & (c('classe') == k))
    casos[n] = {'linha': f'{cid} {am} {k}', **(linha(cid, am, k) or {}),
                'e5g_posicao_que_supera': p['pos_quantidade'][0] if p.height else None, 'e5g_documento': p['pos_documento'][0] if p.height else None,
                'trava_definitiva': bool(p['trava_ajustada'][0]) if p.height else None, 'trava_e5i': bool(q['trava_ajustada'][0]) if q.height else None}
res['casos'] = casos

# E5d: posição verdadeira (posicoes_mes_a_mes, situacao corrigir/certo) contra a tesouraria nova
pm = pl.read_csv(PM, infer_schema_length=None).filter(c('tabela') == 'v15_3')
ed = pl.read_csv(ED, infer_schema_length=None).select('company_id', 'ano_mes')
e = ed.join(pm, on=['company_id', 'ano_mes'], how='left')
out = []
for r in e.iter_rows(named=True):
    li = linha(r['company_id'], r['ano_mes'], r['classe']) or {}
    v = r['posicao_quantidade']
    ok = li.get('tes_e5i') is not None and v is not None and abs(li['tes_e5i'] - v) <= max(1.0, 0.005 * abs(v))
    out.append({'company_id': r['company_id'], 'ano_mes': r['ano_mes'], 'classe': r['classe'], 'posicao_verdadeira_e5d': v, 'documento_e5d': r['posicao_documento'],
                'tes_definitiva': li.get('tes_definitiva'), 'tes_e5i': li.get('tes_e5i'), 'doc_e5i': li.get('doc_e5i'), 'ref_e5i': li.get('ref_e5i'), 'bate': ok})
E5 = pl.DataFrame(out, infer_schema_length=None)
E5.write_csv(S / 'e5d_36_linhas_na_e5i.csv')
res['e5d_36'] = {'linhas': E5.height, 'bate_com_a_posicao_do_registro': E5.filter(c('bate')).height, 'nao_bate': E5.filter(~c('bate')).select('company_id', 'ano_mes').rows()}

# controles negativos
ctl = []
def muda(cid, am, k):
    li = linha(cid, am, k)
    return li, (li is not None and (li['tes_definitiva'] is None) != (li['tes_e5i'] is None) or (li is not None and li['tes_definitiva'] is not None and li['tes_e5i'] is not None
                and abs(li['tes_definitiva'] - li['tes_e5i']) > max(1.0, 0.005 * abs(li['tes_definitiva']))))
for nome, cid, ams, k in (('D', 'BR_CVM_020710', [f'2016-{m:02d}' for m in range(6, 13)], 'ON'), ('C', 'BR_CVM_016101', [f'2017-{m:02d}' for m in range(5, 13)], 'ON'),
                          ('A', 'BR_CVM_006173', [f'2014-{m:02d}' for m in range(8, 13)] + [f'2015-{m:02d}' for m in range(1, 5)], 'ON'),
                          ('A', 'BR_CVM_006173', [f'2014-{m:02d}' for m in range(8, 13)] + [f'2015-{m:02d}' for m in range(1, 5)], 'PN')):
    for am in ams:
        li, m = muda(cid, am, k)
        ctl.append({'controle': nome, 'company_id': cid, 'ano_mes': am, 'classe': k, 'muda': m, **(li or {})})
um = g0.filter(c('trava_so_numa_hipotese_de_base'))
for r in um.select(*k3).iter_rows(named=True):
    li, m = muda(r['company_id'], r['ano_mes'], r['classe'])
    ctl.append({'controle': 'so_uma_hipotese_de_base', **r, 'muda': m, **(li or {})})
CT = pl.DataFrame(ctl, infer_schema_length=None)
CT.write_csv(S / 'controles_negativos.csv')
res['controles_negativos'] = {f'{a_} | muda={b_}': n for a_, b_, n in CT.group_by('controle', 'muda').len().sort('controle', 'muda').iter_rows()}
json.dump(res, open(S / 'resumo_casos.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
