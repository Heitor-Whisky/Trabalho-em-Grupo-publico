"""E5t: composição do capital das 10 DFP do RAD, conferência com as emitidas dos documentos vizinhos (0,5%) e linhas NA da E5o/E5p que cada uma resolveria, com o valor estimado.
Não roda a cadeia. A regra é a do e04 (E5p): posição do FRE para leitura -> vale a tesouraria do ITR/DFP da MESMA data, já entregue na data de informação, se não estiver também em dúvida.
Estimativa do valor: preço e emitidas da linha na r3 (que tem valor nesses meses); se a referência da DFP é mais recente que a da âncora e não passa de d, emitidas da DFP. A tesouraria da DFP
leva o mesmo fator de eventos que a r3 aplicou entre 31/12 e d. Uso: e5t_dfp.py <e02> <pasta dos pacotes> <linhas_na.csv> <lista.csv> <raiz dos pacotes FF3> <saída>"""
import ast, csv, hashlib, sys; from datetime import date; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; src = open(sys.argv[1], encoding='utf-8').read(); D, NA, LI, B, O = [Path(x) for x in sys.argv[2:7]]; O.mkdir(parents=True, exist_ok=True)
ns = {}; exec('\n'.join(ast.get_source_segment(src, f) for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) and f.name in ('_xml_capital', '_capital_de_xml')), ns)      # leitor do e02, sem alteração
class Le: ler_bytes = staticmethod(lambda p: open(p, 'rb').read())
P5, P3 = B / 'ff3_pacote_v2_25_e5p/dados', B / 'ff3_pacote_v2_25_r3/dados'; em = pl.read_parquet(P5 / 'acoes_docs_emitidas.parquet').filter(c('emitidas').is_not_null() & ~c('descartado_por_inconsistencia').fill_null(False))
CAMPO = {'ON': ('QuantidadeAcaoOrdinariaCapitalIntegralizado', 'QuantidadeAcaoOrdinariaTesouraria'), 'PN': ('QuantidadeAcaoPreferencialCapitalIntegralizado', 'QuantidadeAcaoPreferencialTesouraria')}
num = lambda v: None if v in (None, '') else float(v); comp, viz = [], []
for r in csv.DictReader(open(LI, encoding='utf-8')):
    f = D / f"{r['id_rad']}.zip"
    if not f.exists(): print('FALTA', r['id_rad']); continue
    x = ns['_xml_capital'](Le, f); assert x['codigo_cvm'] and int(x['codigo_cvm']) == int(r['company_id'][-6:]) and x['data_ref'] == r['DT_REFER'], (r['id_rad'], x)
    ref = date.fromisoformat(r['DT_REFER']); pub = date.fromisoformat(r['data_entrega']); b = {'company_id': r['company_id'], 'id_rad': r['id_rad'], 'versao': int(r['versao']), 'data_ref': ref, 'data_pub': pub, 'sha256': hashlib.sha256(f.read_bytes()).hexdigest(), 'bytes': f.stat().st_size, 'escala_declarada': x['escala_declarada']}
    for esp, (qe, qt) in CAMPO.items():
        e, t = num(x.get(qe)), num(x.get(qt)); g = em.filter((c('company_id') == r['company_id']) & (c('especie') == esp) & (c('doc_id') != r['id_rad']))
        ant, pos = g.filter(c('data_ref') <= ref).sort('data_ref', 'data_pub').tail(1), g.filter(c('data_ref') > ref).sort('data_ref', 'data_pub').head(1); V = [(n, v.row(0, named=True)) for n, v in (('anterior', ant), ('posterior', pos)) if v.height]
        k = next((k for k in (1, 1000) if e and any(q['emitidas'] and abs(e * k / q['emitidas'] - 1) <= 0.005 for _n, q in V)), None); kk = k or 1
        for n, q in V: viz.append({'company_id': r['company_id'], 'id_rad': r['id_rad'], 'especie': esp, 'vizinho': n, 'tipo_doc': q['tipo_doc'], 'doc_id': q['doc_id'], 'ref_vizinho': q['data_ref'], 'emitidas_vizinho': q['emitidas'], 'emitidas_dfp': None if e is None else e * kk, 'dif_pct': None if e is None or not q['emitidas'] else (e * kk / q['emitidas'] - 1) * 100})
        comp.append(b | {'especie': esp, 'emitidas_lidas': e, 'tesouraria_lida': t, 'fator_escala': k, 'emitidas': None if e is None else e * kk, 'tesouraria': None if t is None else t * kk, 'emitidas_confere': (k is not None) if e else (e == 0 and all(not q['emitidas'] for _n, q in V)), 'tesouraria_possivel': None if t is None or e is None else (t == 0 or 0 <= t < 0.995 * e)})
C = pl.DataFrame(comp, infer_schema_length=None)
# a espécie com emitidas zero não dá escala: usa a da outra espécie
C = C.with_columns(pl.when(c('emitidas_lidas') == 0).then(c('tesouraria_lida') * c('fator_escala').max().over('id_rad').fill_null(1)).otherwise(c('tesouraria')).alias('tesouraria')); C.write_csv(O / 'composicao_dfp.csv'); pl.DataFrame(viz, infer_schema_length=None).write_csv(O / 'vizinhos.csv')
print('### composição'); [print('  ', *r) for r in C.select(c('company_id').str.slice(-6), 'id_rad', 'versao', 'data_pub', 'especie', 'escala_declarada', 'fator_escala', 'emitidas', 'tesouraria', 'emitidas_confere', 'tesouraria_possivel').rows()]
print('### vizinhos'); [print('  ', *r) for r in pl.DataFrame(viz, infer_schema_length=None).select(c('company_id').str.slice(-6), 'id_rad', 'especie', 'vizinho', 'tipo_doc', 'doc_id', 'ref_vizinho', 'emitidas_vizinho', 'emitidas_dfp', 'dif_pct').rows()]
Q = {(r['id_rad'], r['especie']): r for r in C.iter_rows(named=True)}; K = ['company_id', 'finalidade', 'ano_mes']
L = pl.read_csv(NA, infer_schema_length=None).filter(c('dfp_vigente_id').cast(pl.String).is_in(C['id_rad'].unique().to_list())).with_columns(id_rad=c('dfp_vigente_id').cast(pl.String)).group_by(*K, 'id_rad').agg(c('classe').unique().sort().str.join('+'), pl.when(c('na_na_e5o').cast(pl.String).str.to_lowercase().first() == 'true').then(pl.lit('já NA na E5o')).otherwise(pl.lit('nova na E5p')).alias('lista'), c('causa').first())
t3 = pl.read_parquet(P3 / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)); A = L.join(pl.read_parquet(P3 / 'capitalizacao_documental.parquet'), on=K, how='left').sort(K); out = []
tl = pl.read_parquet(P5 / 'acoes_docs_tesouraria_fre_para_leitura.parquet')
for r in A.iter_rows(named=True):
    o = {k: r[k] for k in (*K, 'id_rad', 'classe', 'lista', 'causa', 'd', 'a')} | {'valor_r3': r['me_documental']}; val, motivo = 0.0, []; alt = 0.0; difere = []
    for esp in ('ON', 'PN'):
        q = Q[(r['id_rad'], esp)]; E3, T3, pr = r[f'emitidas_{esp}'], r[f'tes_{esp}'], r[f'p_{esp}']
        raw = t3.filter((c('company_id') == r['company_id']) & (c('especie') == esp) & (c('doc_id') == str(r[f'tes_doc_{esp}'])) & (c('data_ref') == r[f'tes_ref_original_{esp}']))['tesouraria'] if r[f'tes_doc_{esp}'] else pl.Series([], dtype=pl.Float64)
        fat = T3 / raw[0] if raw.len() and raw[0] and T3 else 1.0; usa = r[f'ref_{esp}'] is not None and r[f'ref_{esp}'] < q['data_ref'] <= r['d'] and q['emitidas'] is not None
        e = q['emitidas'] if usa else E3; t = None if q['tesouraria'] is None else q['tesouraria'] * fat
        o |= {f'emitidas_{esp}': e, f'emitidas_da_dfp_{esp}': usa, f'tesouraria_r3_{esp}': T3, f'tesouraria_dfp_{esp}': t, f'fator_eventos_{esp}': fat, f'preco_{esp}': pr}
        ed = None if q['emitidas'] is None else q['emitidas'] * fat; o[f'emitidas_dfp_ajustada_{esp}'] = ed
        if e and ed is not None and abs(ed / e - 1) > 0.005: difere.append(esp)
        if ed and t is not None and pr is not None: alt += (ed - t) * pr
        if not e: continue
        if t is None: motivo.append(f'{esp}: DFP sem tesouraria')
        elif t >= 0.995 * e: motivo.append(f'{esp}: tesouraria alcança as emitidas')
        elif pr is None and r['me_documental'] and E3 and T3 is not None and not r[f'emitidas_{'PN' if esp == 'ON' else 'ON'}']:
            val += r['me_documental'] * (e - t) / (E3 - T3); o[f'preco_{esp}'] = 'valor da r3 escalado'      # a r3 tem valor sem p_<espécie> (outro preço): escala pela circulação
        elif pr is None: motivo.append(f'{esp}: linha sem preço na r3')
        else: val += (e - t) * pr
    o |= {'emitidas_da_linha_diferem_da_dfp': '+'.join(difere) or None, 'valor_so_com_a_dfp': alt if difere and not motivo else None, 'resolve': not motivo, 'motivo': '; '.join(motivo), 'valor_estimado': None if motivo else val, 'variacao_contra_r3_pct': None if motivo or not r['me_documental'] else (val / r['me_documental'] - 1) * 100}; out.append(o)
R = pl.DataFrame(out, infer_schema_length=None); R.write_csv(O / 'linhas_na_resolvidas.csv')
print('### linhas NA por documento'); [print('  ', *r) for r in R.group_by('id_rad', 'company_id', 'finalidade', 'resolve', 'motivo').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('variacao_contra_r3_pct').min().round(3).alias('mn'), c('variacao_contra_r3_pct').max().round(3).alias('mx')).sort('company_id', 'id_rad', 'finalidade').rows()]
print('### emitidas da linha diferentes das da DFP'); [print('  ', *r) for r in R.filter(c('emitidas_da_linha_diferem_da_dfp').is_not_null()).select(c('company_id').str.slice(-6), 'finalidade', 'ano_mes', 'emitidas_ON', 'emitidas_dfp_ajustada_ON', 'valor_r3', 'valor_estimado', 'valor_so_com_a_dfp').rows()]
print('### linhas'); [print('  ', *r) for r in R.filter(c('company_id') != 'BR_CVM_021393').select(c('company_id').str.slice(-6), 'finalidade', 'ano_mes', 'id_rad', 'valor_r3', 'valor_estimado', 'variacao_contra_r3_pct', 'tesouraria_r3_ON', 'tesouraria_dfp_ON', 'tesouraria_r3_PN', 'tesouraria_dfp_PN', 'fator_eventos_ON', 'emitidas_da_dfp_ON').rows()]
print('### totais', R.height, 'linhas;', R.filter('resolve').height, 'resolvidas;', R.group_by('lista', 'finalidade', 'resolve').len().sort(pl.all()).rows())
