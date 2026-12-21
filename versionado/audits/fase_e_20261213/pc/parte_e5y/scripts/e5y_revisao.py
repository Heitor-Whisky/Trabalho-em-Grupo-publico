"""E5y, revisão: (1) rótulo novo na tabela temporal da ligada; (2) 011258 e 016101 nas linhas mensais (base e data efetiva);
(3) fluxos (17.2) de 000094 2013 e 021091 2021-2022; (4) variante D da regra: como o código, mas não marca se algum documento pulado
já tem a quantidade do documento (1%), sobre o controle, incluindo o FRE 149426 da 016101 tratado como sem evento (estado do corte).
Uso: e5y_revisao.py <controle> <ligada> <saída>"""
import sys, math; from pathlib import Path; from datetime import timedelta as td
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
C, L, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]) / 'dados', Path(sys.argv[3])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(40)
def p(t, x): print('\n###', t); print(x)
TL, TC = pl.read_parquet(L / 'acoes_docs_emitidas_temporal.parquet'), pl.read_parquet(C / 'acoes_docs_emitidas_temporal.parquet')
nov = TL.filter(c('base_do_documento') == 'pos_evento_antecipado_pela_quantidade')
p(f'(1) rótulo novo na temporal da ligada: {nov.height} linhas, docs {nov.select("company_id","especie","doc_id").n_unique()}, cias {nov["company_id"].n_unique()}',
  nov.group_by('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao').agg(pl.len(), c('estado_desde').min(), c('estado_ate').max(), c('data_ref_efetiva').first()).sort('company_id', 'doc_id'))
k = [z for z in TC.columns]
p('(1) temporal: linhas só no controle / só na ligada', pl.concat([TC.join(TL, on=k, how='anti', nulls_equal=True).with_columns(pl.lit('so_controle').alias('lado')),
                                                       TL.join(TC, on=k, how='anti', nulls_equal=True).with_columns(pl.lit('so_ligada').alias('lado'))]).select(
    'lado', 'company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'estado_desde', 'estado_ate', 'emitidas', 'base_do_documento', 'data_ref_efetiva').sort('company_id', 'doc_id', 'lado'))
cap = pl.read_parquet(L / 'capitalizacao_documental.parquet')
for cid, a, b in (('BR_CVM_011258', '2010-11', '2011-03'), ('BR_CVM_016101', '2025-05', '2025-08')):
    p(f'(2) {cid} mensal', cap.filter(c('company_id') == cid, c('finalidade') == 'mensal', c('ano_mes') >= a, c('ano_mes') <= b).select(
        'ano_mes', 'me_documental', 'q_ON', 'emitidas_ON', 'doc_ON', 'ref_ON', 'ref_efetiva_ON', 'base_documento_ON', 'n_eventos_ON', 'q_PN', 'base_documento_PN').sort('ano_mes'))
fl = pl.read_parquet(L / 'acoes_docs_fluxos.parquet')
for cid, a, b in (('BR_CVM_000094', '2013-01-01', '2014-12-31'), ('BR_CVM_021091', '2021-01-01', '2023-06-30')):
    p(f'(3) fluxos {cid}', fl.filter(c('company_id') == cid, c('data') >= pl.lit(a).str.to_date(), c('data') <= pl.lit(b).str.to_date()).select(
        'especie', 'delta', 'data', 'publicado_em', 'doc_id', 'emitidas', 'razao_implicita', 'tipo_fluxo', 'ipe_divulgacao_data').sort('especie', 'data'))
# (4) variante D
comp = pl.read_parquet(C / 'eventos_composicao.parquet').with_columns(pl.when(c('classe') == 'ON').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('especie'))
ev = comp.group_by('company_id', 'especie', 'data_ex').agg(c('razao_composta').sort().mean().alias('razao')).sort('data_ex')
EVS = {}
for r in ev.iter_rows(named=True): EVS.setdefault((r['company_id'], r['especie']), []).append((r['data_ex'], r['razao']))
def cum(ch, d): return sum(math.log(z) for (dx, z) in EVS.get(ch, []) if dx <= d and z)
E = pl.read_parquet(C / 'acoes_docs_emitidas.parquet').sort('data_ref', 'data_pub', maintain_order=True)
E = E.with_columns(pl.when((c('company_id') == 'BR_CVM_016101') & (c('doc_id').cast(pl.String) == '149426') & (c('especie') == 'ON')).then(pl.lit('sem_evento_no_intervalo')).otherwise(c('base_do_documento')).alias('base_do_documento'),
                   pl.when((c('company_id') == 'BR_CVM_016101') & (c('doc_id').cast(pl.String) == '149426') & (c('especie') == 'ON')).then(c('emitidas_no_documento')).otherwise(c('emitidas')).alias('emitidas'))
out = []
for (cid, esp), g in E.group_by('company_id', 'especie', maintain_order=True):
    ch = (cid, esp); docs = g.to_dicts()
    if ch not in EVS: continue
    for i, x in enumerate(docs):
        if x['base_do_documento'] != 'sem_evento_no_intervalo' or not x['emitidas_no_documento'] or x['emitidas_no_documento'] <= 0: continue
        lim = max(x['data_pub'], x['data_ref'])
        win = [(dx, z) for (dx, z) in EVS[ch] if lim < dx <= lim + td(days=120) and z and abs(math.log(z)) > 0.005]
        if not win: continue
        q = x['emitidas_no_documento']; dx, z = win[0]
        cand = [y for y in docs[:i] if x['data_ref'] - td(days=400) <= y['data_ref'] < x['data_ref'] and y['data_pub'] <= x['data_pub'] and y['emitidas'] and y['emitidas'] > 0]
        pulados_iguais, achou = [], None
        for y in reversed(cand):
            v = y['emitidas'] * math.exp(cum(ch, dx - td(days=1)) - cum(ch, y['data_ref_efetiva'] or y['data_ref']))
            if abs(math.log(q / (v * z))) < 0.01 and abs(math.log(q / v)) >= 0.01: achou = y; break
            if abs(math.log(q / v)) < 0.01: pulados_iguais.append(f"{y['tipo_doc']} {y['doc_id']}")
        if achou:
            out.append(dict(company_id=cid, especie=esp, tipo_doc=x['tipo_doc'], doc_id=str(x['doc_id']), data_ref=x['data_ref'], data_pub=x['data_pub'], q=q, data_ex=dx, razao=z,
                            anterior=f"{achou['tipo_doc']} {achou['doc_id']}", pulados_com_a_mesma_quantidade=','.join(pulados_iguais), A=True, D=not pulados_iguais))
R = pl.DataFrame(out, infer_schema_length=None).sort('company_id', 'especie', 'data_ref'); R.write_csv(O / 'simulacao_variante_D.csv')
p(f"(4) variante D: A marca {R.height} docs/{R['company_id'].n_unique()} cias; D marca {R['D'].sum()} docs/{R.filter(c('D'))['company_id'].n_unique()} cias", R)
