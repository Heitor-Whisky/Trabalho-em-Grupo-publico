"""016705 PN no corte 2023-10-31: estado de cada documento (acoes_docs_emitidas_temporal) na ordem da triagem (ORDEM_DOCS do e02: data_pub, data_ref, tipo_doc, doc_id, versao),
com ln_razao_anterior/proximo recalculados como na triagem (q_normalizada = emitidas, pois a companhia não tem eventos) e a regra B2 do FRE.
O e02 não grava os ln por corte; o recálculo usa só documentos com emitidas > 0 e não descartados antes da triagem (evidencia_exclusao fora de interna_/posterior_/documental_)."""
import sys, math
from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(400)
c = pl.col; PB = sys.argv[1]; CID = 'BR_CVM_016705'; CORTE = date(2023, 10, 31)
te = pl.read_parquet(PB + '/dados/acoes_docs_emitidas_temporal.parquet').filter(c('company_id') == CID, c('especie') == 'PN')
t = te.filter(c('estado_desde') <= CORTE, c('estado_ate').is_null() | (c('estado_ate') > CORTE)).sort('data_pub', 'data_ref', 'tipo_doc', 'doc_id', 'versao')
print('estados que valem no corte', CORTE, ':', t.height)
ap = dict(pl.read_parquet(PB + '/dados/acoes_docs_emitidas.parquet').filter(c('company_id') == CID, c('especie') == 'PN').select('doc_id', 'data_autorizacao_17_1').iter_rows())
pre = t.filter(c('descartado_por_inconsistencia') & ~c('evidencia_exclusao').is_in(['contemporanea', 'posterior']))
print('saem antes da triagem (registro, não pela triagem):', pre.select('doc_id', 'versao', 'evidencia_exclusao').rows())
g = t.join(pre.select('doc_id', 'versao'), on=['doc_id', 'versao'], how='anti').filter(c('emitidas') > 0)
q = g['emitidas'].to_list(); n = len(q); L5, L50, L2 = math.log(5), math.log(50), math.log(2); calc = {}
for i in range(n):
    rp = math.log(q[i] / q[i - 1]) if i > 0 else None
    rn = math.log(q[i] / q[i + 1]) if i < n - 1 else None
    b2 = ''
    if rn is not None and g['tipo_doc'][i] == 'FRE' and ap.get(g['doc_id'][i]) and g['data_ref_efetiva'][i + 1] < ap[g['doc_id'][i]]:
        b2 = f"B2: o seguinte ({g['doc_id'][i+1]}, ref {g['data_ref_efetiva'][i+1]}) é anterior à aprovação {ap[g['doc_id'][i]]} e não conta; |rp|={abs(rp):.2f} contra x50={L50:.2f}"
    calc[(g['doc_id'][i], g['versao'][i])] = (rp, rn, b2)
out = t.with_columns(pl.struct('doc_id', 'versao').map_elements(lambda s: calc.get((s['doc_id'], s['versao']), (None, None, ''))[0], return_dtype=pl.Float64).alias('ln_razao_anterior'),
                     pl.struct('doc_id', 'versao').map_elements(lambda s: calc.get((s['doc_id'], s['versao']), (None, None, ''))[1], return_dtype=pl.Float64).alias('ln_razao_proximo'))
print(out.select('tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_ref_efetiva', 'data_pub', 'emitidas', 'descartado_por_inconsistencia', 'evidencia_exclusao',
                 'ln_razao_anterior', 'ln_razao_proximo', 'estado_desde', 'estado_ate', 'estado_emitidas'))
for k, v in calc.items():
    if v[2]: print(k, v[2])
print('\nconferência: os descartes recalculados batem com o temporal?')
for i in range(n):
    rp, rn, b2 = calc[(g['doc_id'][i], g['versao'][i])]
    if b2: rn = None
    if rp is not None and rn is not None:
        viz = abs(math.log(q[i - 1] / q[i + 1])); fl = abs(rp) > L5 and abs(rn) > L5 and viz <= L2
    elif rp is not None: fl = abs(rp) > L50
    elif rn is not None: fl = abs(rn) > L50
    else: fl = False
    print(g['doc_id'][i], g['versao'][i], 'recalculado', fl, '| temporal', g['descartado_por_inconsistencia'][i])
print('\ntodos os estados do FRE 128640 e do ITR 130588:')
print(te.filter(c('doc_id').is_in(['128640', '130588', '130585'])).select('doc_id', 'versao', 'estado_desde', 'estado_ate', 'data_ref', 'data_ref_efetiva', 'emitidas', 'descartado_por_inconsistencia', 'evidencia_exclusao').sort('doc_id', 'estado_desde'))
