"""Projeta a tesouraria de 002429, 014826 e 017892 com e sem as conversões propostas, usando o motor_quantidades do repo (83eecb52) e as posições que a E5o escolheu.
Não roda a cadeia. Primeiro confere que, sem as propostas, a conta repete a tesouraria da E5o. Uso: python -I simular_conversoes.py <repo> <pacote_e5o> <pacote_r3> <saida.csv>"""
import sys, glob, importlib.util, polars as pl
from datetime import date
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
repo, N, R, out = map(Path, sys.argv[1:5])
sp = importlib.util.spec_from_file_location('mq', repo / 'marketdata/ff3/etapas/motor_quantidades.py'); MQ = importlib.util.module_from_spec(sp); sp.loader.exec_module(MQ)
NOVAS = {'BR_CVM_002429': (date(2020, 12, 12), 'PN', 'ON', 1.0, None, date(2020, 12, 8)), 'BR_CVM_014826': (date(2020, 2, 29), 'PN', 'ON', 1.0, None, date(2020, 2, 21)),
         'BR_CVM_017892': (date(2016, 8, 20), 'PN', 'ON', 1.0, None, date(2016, 8, 16))}
K = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet'); K3 = pl.read_parquet(R / 'dados/capitalizacao_documental.parquet')
T = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
comp = pl.read_parquet(N / 'dados/eventos_composicao.parquet'); evc = pl.read_parquet(N / 'dados/eventos_comprovacao.parquet')
cv = pl.read_parquet(N / 'dados/conversoes_classe.parquet')
print('colunas d/a/ref:', [x for x in K.columns if x in ('d', 'a') or x.startswith(('data', 'ref_', 'ancora', 'anchor_ref', 'tes_ref', 'doc_')) or 'determin' in x])
dc = 'd' if 'd' in K.columns else next(x for x in K.columns if x.startswith('data_d') or x == 'data_determinacao'); ac = 'a' if 'a' in K.columns else next(x for x in K.columns if x.startswith(('data_a', 'data_inf')))
print('usa', dc, ac)
res = []
for cid, nova in NOVAS.items():
    ev = [(r['data_ex'], r['classe'], r['razao_composta'], r['data_ex']) for r in comp.filter(c('company_id') == cid).iter_rows(named=True)]
    ve = [(r['data_vigencia'], r['classe_origem'], r['classe_destino'], r['k'], None, r['data_vigencia']) for r in cv.filter((c('company_id') == cid) & (c('situacao_razao') == 'razao_documentada')).iter_rows(named=True)
          if MQ.especie_da_classe(r['classe_origem']) != MQ.especie_da_classe(r['classe_destino'])]
    E = {'sem': MQ.Empresa(ev, [], ve, [], []), 'com': MQ.Empresa(ev, [], ve + [nova], [], [])}
    j = K.filter(c('company_id') == cid).join(K3.filter(c('company_id') == cid).select('finalidade', 'ano_mes', c('me_documental').alias('me_r3')), on=['finalidade', 'ano_mes'], how='left')
    for r in j.sort('finalidade', 'ano_mes').iter_rows(named=True):
        d, a = r[dc], r[ac]; linha = {'company_id': cid, 'finalidade': r['finalidade'], 'ano_mes': r['ano_mes'], 'd': d, 'a': a}
        pos = {}
        for e in ('ON', 'PN'):
            q = T.filter((c('company_id') == cid) & (c('especie') == e) & (c('doc_id') == str(r[f'tes_doc_{e}'])) & (c('data_ref') == r[f'tes_ref_original_{e}'])) if r[f'tes_doc_{e}'] is not None and r[f'tes_ref_original_{e}'] is not None else None
            pos[e] = (q['tesouraria'][0], r[f'tes_ref_{e}']) if q is not None and q.height else None
            linha[f'tes_ref_{e}'] = r[f'tes_ref_{e}']
        for nome, em in E.items():
            tr, st, ind = {}, {}, {}
            for _ in (1, 2):
                for e in ('PN', 'ON'):
                    if pos[e] is None or pos[e][0] is None: st[e] = None; continue
                    s, i = MQ.projetar(em, e, pos[e][0], pos[e][1], d, a, 'tes', tr, prova=a); st[e] = sum(s.values()); ind[e] = i['indeterminado']
                    for (t, tipo, dst, q) in i['saidas']:
                        if q is not None: tr[(t, tipo, dst)] = q
            for e in ('ON', 'PN'): linha[f'tes_{e}_{nome}'] = st.get(e); linha[f'indet_{e}_{nome}'] = ind.get(e, False)
        for e in ('ON', 'PN'): linha[f'tes_{e}_e5o'] = r[f'tes_{e}']; linha[f'emitidas_{e}'] = r[f'emitidas_{e}']; linha[f'superada_{e}'] = r[f'tesouraria_superada_desconsiderada_{e}']
        linha['me_e5o'] = r['me_documental']; linha['me_r3'] = r['me_r3']
        # âncora das emitidas: atravessa a vigência?
        for e in ('ON', 'PN'):
            rf = next((r[x] for x in (f'ref_{e}', f'anchor_ref_{e}', f'data_ref_{e}') if x in r), None); linha[f'ref_emit_{e}'] = rf
            linha[f'emit_atravessa_{e}'] = None if rf is None else (min(rf, d) < nova[0] <= max(rf, d))
        linha['d55a'] = bool(pos['ON'] and pos['PN'] and pos['ON'][1] < nova[0] <= d and pos['PN'][1] >= nova[0])
        res.append(linha)
D = pl.DataFrame(res, infer_schema_length=None)
D = D.with_columns(mudou=(c('tes_ON_com').fill_null(-1) != c('tes_ON_sem').fill_null(-1)) | (c('indet_ON_com') != c('indet_ON_sem')) | (c('indet_PN_com') != c('indet_PN_sem')))
val = D.filter(c('tes_ON_e5o').is_not_null() & c('tes_ON_sem').is_not_null())
print('linhas', D.height, '| comparáveis', val.height, '| ON sem propostas = E5o:', val.filter((c('tes_ON_e5o') - c('tes_ON_sem')).abs() <= 1).height)
print(val.filter((c('tes_ON_e5o') - c('tes_ON_sem')).abs() > 1).select('company_id', 'finalidade', 'ano_mes', 'tes_ON_e5o', 'tes_ON_sem').head(10))
print('emitidas atravessam:', D.filter(c('emit_atravessa_ON').fill_null(False) | c('emit_atravessa_PN').fill_null(False)).select('company_id', 'finalidade', 'ano_mes', 'd', 'ref_emit_ON').rows(), '| D55a:', D.filter('d55a').select('company_id', 'finalidade', 'ano_mes').rows())
print('novas indeterminadas:', D.filter((c('indet_ON_com') & ~c('indet_ON_sem')) | (c('indet_PN_com') & ~c('indet_PN_sem'))).select('company_id', 'finalidade', 'ano_mes', 'd', 'tes_ref_ON', 'tes_ref_PN').rows())
M = D.filter('mudou').with_columns(efeito=-(c('tes_ON_com') - c('tes_ON_e5o').fill_null(0)) / (c('emitidas_ON') - c('tes_ON_e5o').fill_null(0)))
for r in M.iter_rows(named=True): print(r['company_id'][-6:], r['finalidade'], r['ano_mes'], 'ON', r['tes_ON_e5o'], '->', r['tes_ON_com'], 'PN ->', r['tes_PN_com'], 'ref', r['tes_ref_ON'], r['tes_ref_PN'], 'me', r['me_e5o'], 'r3', r['me_r3'], 'efeito %.5f' % r['efeito'])
M.write_csv(out)
