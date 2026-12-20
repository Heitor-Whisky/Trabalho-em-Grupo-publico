"""E5h (só diagnóstico): onde a cadeia FF3 2.25 (contemporânea, pacote marketdata/ff3, rodada definitiva de 14/12/2026 em C:/motor_execucoes/ff3_pacote_v2_25,
código de C:/motor_execucoes/ff3_fonte_20261213/repo 59017ea6) perde a posição de tesouraria que supera a da linha (E5g).

Para cada classe travada da E5g na 2.25: (1) a posição que supera (FRE do RAD, data pos_data) existe entre os documentos de tesouraria que o e04 recebe
(acoes_docs_tesouraria_temporal, que é o que o e04 usa na contemporânea)? (2) se existe, por que escolher() não a usou: reproduzo escolher() do e04 (cópia literal
da regra: estado contemporâneo, publicação <= a, distância <= LIM_REF_APOS, chave (preferir_doc, |dist|, dist > 0, -pub, ITR/DFP antes de FRE, -versão, doc_id))
e mostro a chave dos candidatos. A reprodução é conferida contra tes_doc_<k> da tabela. Só lê; não roda a cadeia.
Uso: python -I e5h_diagnostico.py <pasta de saída> <classes_e5g.csv> <pasta dados da 2.25> <lista.csv do RAD>"""
import json, random, sys
from datetime import date
from pathlib import Path
import polars as pl
c = pl.col
S = Path(sys.argv[1]); S.mkdir(parents=True, exist_ok=True)
E5G, DADOS, LISTA = Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
LIM_REF_APOS = 200
CASOS = {'B': ('BR_CVM_020451', '2017-06', 'ON'), 'G': ('BR_CVM_011312', '2016-06', 'ON'), 'H': ('BR_CVM_020575', '2011-07', 'ON'),
         'I': ('BR_CVM_014320', '2011-05', 'PN'), 'J': ('BR_CVM_017892', '2015-05', 'ON')}

trav = pl.read_csv(E5G, infer_schema_length=None).filter((c('tabela') == 'v2_25') & c('trava_ajustada'))
tab = pl.read_parquet(DADOS / 'capitalizacao_documental.parquet').filter(c('finalidade') == 'mensal')
cols = ['company_id', 'ano_mes', 'd', 'a'] + [f'{x}_{k}' for k in ('ON', 'PN') for x in ('doc', 'tipo_doc', 'tes_doc', 'tes_ref', 'tes_ref_original', 'tes_pub', 'tes')]
tab = tab.select([x for x in cols if x in tab.columns])
T = pl.read_parquet(DADOS / 'acoes_docs_tesouraria_temporal.parquet')
FRE = pl.read_parquet(DADOS / 'cadeia_entradas_tesouraria_fre.parquet')
lista = pl.read_csv(LISTA, infer_schema_length=0)
vrad = pl.read_parquet(DADOS / 'acoes_docs_versoes_rad.parquet')
docs = {}
for r in T.iter_rows(named=True):
    docs.setdefault((r['company_id'], r['especie']), []).append(r)


def chave(x, d, pref):
    dist = (x['data_ref'] - d).days
    k = (0 if (pref is not None and str(x['doc_id']) == str(pref) and abs(dist) <= 135) else 1, abs(dist), dist > 0, -x['data_pub'].toordinal(),
         0 if x['tipo_doc'] in ('ITR', 'DFP') else 1, -(x['versao'] or 0), str(x['doc_id']))
    return k if pref is not None else k[1:]


def filtro(x, a, d):
    if a < x['estado_desde'] or (x['estado_ate'] is not None and a >= x['estado_ate']):
        return 'estado_nao_vigente_em_a'
    if x['data_pub'] > a:
        return 'publicado_depois_de_a'
    if (x['data_ref'] - d).days > LIM_REF_APOS:
        return 'referencia_alem_de_LIM_REF_APOS'
    return None


def escolher(lst, a, d, pref):
    best = None
    for x in lst:
        if filtro(x, a, d):
            continue
        k = chave(x, d, pref)
        if best is None or k < best[0]:
            best = (k, x)
    return best


tabd = {(r['company_id'], r['ano_mes']): r for r in tab.iter_rows(named=True)}
rad_lista = {r['id_rad']: r for r in lista.iter_rows(named=True)}
rad_dec = {r['id_rad']: r['decisao'] for r in vrad.iter_rows(named=True)}
out, det = [], []
for r in trav.iter_rows(named=True):
    cid, am, k = r['company_id'], r['ano_mes'], r['classe']
    L = tabd[(cid, am)]
    a, d = L['a'], L['d']
    lst = docs.get((cid, k), [])
    pref = L.get(f'doc_{k}')
    b = escolher(lst, a, d, pref)
    # um FRE traz várias datas de exercício com o mesmo doc_id: confere documento E data da quantidade (tes_ref_original; tes_ref é a efetiva)
    reproduz = b is not None and str(b[1]['doc_id']) == str(L.get(f'tes_doc_{k}')) and b[1]['data_ref'] == L.get(f'tes_ref_original_{k}')
    pdata = date.fromisoformat(r['pos_data'][:10])
    id_rad = r['pos_documento'].split()[2] if r['pos_documento'] and r['pos_documento'].startswith('FRE RAD') else None
    alvo = [x for x in lst if x['data_ref'] == pdata]
    alvo_fre = [x for x in alvo if x['tipo_doc'] == 'FRE_tesouraria']
    q_adj, q_bruta = r['pos_quantidade'], r['pos_quantidade_bruta']

    def igual(x):
        return x['tesouraria'] is not None and any(abs(x['tesouraria'] - q) <= 0.005 * max(abs(q), 1) for q in (q_adj, q_bruta) if q is not None)
    igual_post, pub_min, atraso = None, None, None
    if r['pos_fonte'] == 'composicao':
        causa, sub = 'composicao', 'posicao_de_composicao (ITR/DFP)'
    elif not alvo:
        causa = '1_ausente'
        sub = ('intra_ano: posição de trimestre do exercício em curso, só na versão do RAD (nos dados abertos o FRE daquele ano não traz a data)'
               if (pdata.month, pdata.day) != (12, 31) else 'fim_de_exercicio: nenhum documento de tesouraria da espécie com a data')
    else:
        usaveis = [x for x in alvo if not filtro(x, a, d)]
        if not usaveis:
            fs = sorted({filtro(x, a, d) for x in alvo})
            pub_min = min(x['data_pub'] for x in alvo)
            atraso = (pub_min - date.fromisoformat(r['pos_entregue'][:10])).days
            # a versão posterior (dados abertos) traz a mesma quantidade da versão do RAD vigente em a? (diferente = FRE reapresentado com outro número: leitura)
            igual_post = any(igual(x) for x in alvo)
            if pub_min > a and all(x['tipo_doc'] == 'FRE_tesouraria' for x in alvo):
                sub = 'so_versao_posterior: a data só existe em FRE dos dados abertos entregue depois de a (última versão do FRE ou FRE de ano seguinte)'
            else:
                sub = '+'.join(fs)
            causa = '1_ausente_em_a'
        elif not any(igual(x) for x in usaveis):
            causa, sub = '1_quantidade_diferente', 'documento usável em a com a data, mas outra quantidade'
        else:
            ok = [x for x in usaveis if igual(x)]
            kb = b[0] if b else None
            ka = min(chave(x, d, pref) for x in ok)
            if pref is not None and kb and kb[0] == 0 and ka[0] == 1:
                sub = 'preferir_doc (mesmo documento da âncora de emitidas, até 135 dias)'
            elif kb and ka[(1 if pref is not None else 0)] > kb[(1 if pref is not None else 0)]:
                sub = '|ref - d| maior (escolher prefere a referência mais próxima de d)'
            elif kb and ka > kb:
                sub = 'desempate (dist>0, publicação, tipo, versão)'
            else:
                sub = 'escolhido_igual_ou_reproducao_diferente'
            causa = '2_nao_escolhida'
    # a versão do RAD que traz a posição: está na lista do RAD da 2.25 e com que decisão (as versões do RAD só alimentam emitidas e ITR, não a tesouraria do FRE)
    lr = rad_lista.get(id_rad) if id_rad else None
    fre_ab = FRE.filter((c('company_id') == cid) & (c('especie') == k) & (c('data_ref') == pdata)).sort('data_pub')
    out.append({'company_id': cid, 'ano_mes': am, 'classe': k, 'a': a, 'd': d, 'tes_tabela': r['tesouraria_tabela'], 'tes_doc_tabela': L.get(f'tes_doc_{k}'),
                'tes_ref_tabela': L.get(f'tes_ref_{k}'), 'escolhido_reproduzido': str(b[1]['doc_id']) if b else None, 'reproduz': reproduz,
                'pos_fonte': r['pos_fonte'], 'pos_documento': r['pos_documento'], 'pos_data': r['pos_data'], 'pos_entregue': r['pos_entregue'],
                'pos_quantidade': q_adj, 'causa': causa, 'subcausa': sub, 'primeira_pub_nos_dados_abertos': pub_min, 'atraso_dias_apos_entrega_rad': atraso,
                'versao_posterior_mesma_quantidade': igual_post,
                'chave_escolhido': str(b[0]) if b else None,
                'fre_dados_abertos_com_a_data': '; '.join(f"{x['doc_id']} v{x['versao']} pub {x['data_pub']} ({x['tesouraria']:,.0f})" for x in fre_ab.iter_rows(named=True)) or None,
                'versao_rad_na_lista_2_25': None if lr is None else f"{lr.get('tipo_doc')} {lr.get('data_entrega')}", 'decisao_rad_2_25': rad_dec.get(id_rad) if id_rad else None})
    det.append({'chave': (cid, am, k), 'cands': [(str(x['doc_id']), x['tipo_doc'], x['versao'], str(x['data_ref']), str(x['data_pub']), str(x['estado_desde']),
                                                   str(x['estado_ate']), x['tesouraria'], filtro(x, a, d), str(chave(x, d, pref)) if not filtro(x, a, d) else None)
                                                  for x in sorted(lst, key=lambda z: (z['data_ref'], z['data_pub']))
                                                  if abs((x['data_ref'] - d).days) <= 1100]})
O = pl.DataFrame(out, infer_schema_length=None)
O.write_csv(S / 'causas_classes.csv')
lin = O.group_by('company_id', 'ano_mes').agg(c('causa').unique().sort().str.join('+'), c('subcausa').unique().sort().str.join(' | '))
res = {'classes_travadas_2_25': O.height, 'linhas': lin.height, 'reproducao_de_escolher': dict(O.group_by('reproduz').len().iter_rows()),
       'causas_classes': {f'{a_} :: {b_}': n for a_, b_, n in O.group_by('causa', 'subcausa').len().sort('len', descending=True).iter_rows()},
       'causas_linhas': {f'{a_} :: {b_}': n for a_, b_, n in lin.group_by('causa', 'subcausa').len().sort('len', descending=True).iter_rows()},
       'versao_rad_na_lista': dict(O.group_by(c('versao_rad_na_lista_2_25').is_not_null()).len().iter_rows()),
       'decisoes_rad': dict(O.group_by('decisao_rad_2_25').len().iter_rows())}
# casos e amostra
random.seed(0)
chaves_l = sorted(set(lin.select('company_id', 'ano_mes').iter_rows()))
amostra = random.sample(chaves_l, min(30, len(chaves_l)))
sel = {(cid, am, k): nome for nome, (cid, am, k) in CASOS.items()}
for cid, am in amostra:
    for k in ('ON', 'PN'):
        if O.filter((c('company_id') == cid) & (c('ano_mes') == am) & (c('classe') == k)).height:
            sel.setdefault((cid, am, k), f'amostra_{cid}_{am}')
detd = {x['chave']: x['cands'] for x in det}
casos = []
for key, nome in sel.items():
    row = O.filter((c('company_id') == key[0]) & (c('ano_mes') == key[1]) & (c('classe') == key[2]))
    casos.append({'caso': nome, 'linha': row.to_dicts()[0] if row.height else None, 'candidatos (doc, tipo, versão, ref, pub, estado_desde, estado_ate, q, filtro, chave)':
                  detd.get(key)})
json.dump(casos, open(S / 'casos_e_amostra.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1, default=str)
am_df = O.join(pl.DataFrame([{'company_id': a_, 'ano_mes': b_} for a_, b_ in amostra]), on=['company_id', 'ano_mes'])
ae = O.filter(c('causa') == '1_ausente_em_a')
ae = ae.with_columns(c('versao_posterior_mesma_quantidade').cast(pl.Boolean), c('atraso_dias_apos_entrega_rad').cast(pl.Float64))   # E5i: colunas todas nulas quando nenhuma classe resta nesta causa
res['so_versao_posterior'] = {'mesma_quantidade_na_versao_posterior': ae.filter(c('versao_posterior_mesma_quantidade')).height,
                              'quantidade_diferente_na_versao_posterior': ae.filter(~c('versao_posterior_mesma_quantidade')).height,
                              'linhas_com_quantidade_diferente': ae.filter(~c('versao_posterior_mesma_quantidade')).select('company_id', 'ano_mes').unique().height,
                              'atraso_dias_mediana': ae['atraso_dias_apos_entrega_rad'].median(), 'atraso_dias_p25_p75': [ae['atraso_dias_apos_entrega_rad'].quantile(.25), ae['atraso_dias_apos_entrega_rad'].quantile(.75)]}
ia = O.filter(c('subcausa').str.starts_with('intra_ano'))
res['intra_ano_por_mes_dia'] = dict(ia.group_by(c('pos_data').str.slice(5)).len().sort('pos_data').iter_rows())
res['amostra_30_linhas_causas_classes'] = {f'{a_} :: {b_}': n for a_, b_, n in am_df.group_by('causa', 'subcausa').len().sort('len', descending=True).iter_rows()}
json.dump(res, open(S / 'resumo_e5h.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
