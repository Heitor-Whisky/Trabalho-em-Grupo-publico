"""Compara o efeito do módulo da rota única da DRE (conferir_rota_dre.py) com a medição de 08/12/2026, célula a célula, e classifica a causa
de cada diferença. Só leitura: relê a trilha em lotes, refaz para cada linha companhia × data o traçado da regra com as funções do próprio
módulo (rota atual, candidatos, valores fixos, rotas tentadas e o motivo de cada recusa) e o da medição (profit_identity.candidates, ordem
RQAS, estrita, conta vazia livre), aplica o módulo numa cópia para conferir que o traçado bate e classifica as diferenças.

Uso: python comparar_com_medicao.py <analytical_long.parquet> <celulas_efeito_modulo.csv> <celulas_efeito_medicao.csv>
        <base_principal.parquet> <saida_dir> [rota_dre.json]
"""
import json
import sys
from collections import Counter
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

from marketdata.services import dre_route, profit_identity as pi

trilha, mod_p, med_p, base_p, saida = sys.argv[1:6]
saida = Path(saida)
regra = Path(sys.argv[6]) if len(sys.argv) > 6 else Path(__file__).resolve().parents[4] / 'data/live/rota_dre.json'
S = dre_route.validate(json.loads(regra.read_text('utf8')))
CONTA = {'receita': 'revenue_ttm', 'ebit': 'ebit_ttm', 'lair': 'profit_before_tax_ttm', 'ir': 'income_tax_ttm', 'lucro': 'net_income_total_ttm',
         'descontinuadas': 'discontinued_profit_ttm', 'lucro_controladores': 'net_income_owners_ttm'}
CONTAS, COMP, SEG = list(S['accounts']), list(S['companions']), dict(S['followers'])
NOMES = CONTAS + COMP
POR_REGRA = hasattr(dre_route, 'EXCEPTION')
S_SEM_IRMA = hasattr(dre_route, '_accepted_metadata')  # a partir de 3e2ced2f a rota S leva os documentos dos próprios trimestres aceitos

mod = pl.read_csv(mod_p, infer_schema_length=0).with_columns(pl.col('antes', 'depois').cast(pl.Float64))
med = (pl.read_csv(med_p, infer_schema_length=0).filter(pl.col('conjunto').is_in(['dre', 'controladores_depois_dre']))
       .with_columns(variable=pl.col('conta').replace_strict(CONTA), antes=pl.col('antes').cast(pl.Float64), depois=pl.col('depois').cast(pl.Float64))
       .select('company_id', 'reference_date', 'variable', 'rota_depois', 'antes', 'depois', 'tipo', 'causa_na'))
base = set(pl.read_parquet(base_p).select('company_id', pl.col('reference_date').cast(pl.Utf8).str.slice(0, 10)).unique().iter_rows())

colunas = [c for c in ('company_id', 'reference_date', 'knowledge_date', 'variable', 'value', 'value_decimal', 'formula', 'calculation_route',
                       'canonical_components', 'component_documents', 'calculation_json', 'status', 'reasons', 'calculation_warnings')
           if c in pq.ParquetFile(trilha).schema_arrow.names]
todas = set(NOMES) | set(SEG)
linhas = {}
for lote in pq.ParquetFile(trilha).iter_batches(columns=colunas, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(sorted(todas))).iter_rows(named=True):
        linhas.setdefault((r['company_id'], str(r['reference_date'])[:10]), {})[r['variable']] = r


def tracar(rows, fim):
    """O traçado do módulo, sem mudar nada: as mesmas funções e a mesma ordem de dre_route.apply."""
    atual = {n: pi.current_route(r, fim) for n, r in rows.items()}
    op = {n: dre_route._candidates(r, fim) for n, r in rows.items()}
    fixos = {n for n in NOMES if rows[n].get('value') is not None and atual[n] is None}
    if POR_REGRA:  # a partir de 92a5c3eb a célula posta no acumulado pela quebra ou pelo conflito fica fixa e não restringe
        fixos |= {n for n in NOMES if rows[n].get('value') is not None and rows[n].get('formula') in pi.ACCUMULATED_FORMULAS}
    vazias = [n for n in CONTAS if n not in fixos and not op[n] and rows[n].get('value') is not None]
    binding = [n for n in NOMES if n not in fixos and op[n]]

    def valor_em(n, rt):
        return pi._decimal(rows[n]) if atual[n] == rt and rows[n].get('value') is not None else op[n][rt][0]
    tentadas, escolhida = {}, None
    for rt in S['routes'] if binding else []:
        if any(rt not in op[n] for n in binding):
            tentadas[rt] = ('not_valid_for_every_account', [n for n in binding if rt not in op[n]])
            continue
        ni, pbt, tax, disc = S['identity']
        if all(n in binding for n in (ni, pbt, tax)):
            termos = [valor_em(n, rt) for n in (ni, pbt, tax)] + [valor_em(disc, rt) if disc in binding else pi._decimal(rows[disc]) if disc in fixos else None]
            if not pi.closes(termos, S):
                tentadas[rt] = ('does_not_close', [str(v) if v is not None else None for v in termos])
                continue
        if (not [n for n in binding if atual[n] == rt and rows[n].get('value') is not None] and not (rt == 'S' and S_SEM_IRMA)
                and any(atual[n] != rt for n in binding)):
            tentadas[rt] = ('no_member_on_route_documents_unknown', [])
            continue
        escolhida = rt
        break
    return {'atual': atual, 'op': op, 'fixos': fixos, 'vazias': vazias, 'binding': binding, 'tentadas': tentadas, 'rota': escolhida}


def rota_medicao(rows, fim):
    """A rota que a medição escolhe: candidates do profit_identity (com Q no acumulado), RQAS, conta vazia livre, descontinuado restringe só com candidato."""
    cd = {n: pi.candidates(rows[n], fim) for n in NOMES}
    restr = [n for n in CONTAS if cd[n]]
    disc = cd[COMP[0]]
    for rt in S['routes']:
        if restr and all(rt in cd[n] for n in restr) and (not disc or rt in disc):
            return rt, cd
    return None, cd


traco, divergencia_traco = {}, []
for (cia, fim), rows in linhas.items():
    tr = tracar(rows, fim)
    rm, cdm = rota_medicao(rows, fim)
    tr['rota_med'], tr['cand_med'] = rm, cdm
    copia = {n: dict(r) for n, r in rows.items()}
    dre_route.apply(cia, fim, copia, S, 'conferencia')
    nota = next((v for v in (json.loads(copia[n].get('calculation_json') or '{}').get(dre_route.KEY) for n in NOMES) if v and 'decision' in v
                 and v['decision'] in ('common_route', 'no_common_route_na')), None)
    if nota is not None and nota.get('route') != tr['rota']:
        divergencia_traco.append((cia, fim, nota.get('route'), tr['rota']))
    tr['formula'] = {n: r.get('formula') for n, r in rows.items()}
    traco[(cia, fim)] = tr


def igual(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


k = ['company_id', 'reference_date', 'variable']
j = mod.rename({'antes': 'antes_mod', 'depois': 'depois_mod', 'tipo': 'tipo_mod'}).join(
    med.rename({'antes': 'antes_med', 'depois': 'depois_med', 'tipo': 'tipo_med'}), on=k, how='full', coalesce=True)
dif = []
for r in j.iter_rows(named=True):
    a = r['antes_mod'] if r['tipo_mod'] is not None else r['antes_med']
    dm = r['depois_mod'] if r['tipo_mod'] is not None else a
    dd = r['depois_med'] if r['tipo_med'] is not None else a
    if r['tipo_mod'] == r['tipo_med'] and igual(dm, dd):
        continue
    dif.append({**r, 'antes': a, 'depois_modulo': dm, 'depois_medicao': dd})


def classificar(d):
    cia, fim, var = d['company_id'], d['reference_date'], d['variable']
    if var.startswith('round7__'):
        return 6, 'cópia round7__ (seguidora de ' + SEG[var] + '; a medição não tinha)'
    tr = traco[(cia, fim)]
    conta = SEG.get(var, var)
    rm, rmod = tr['rota_med'], tr['rota']
    regra = [n for n in (var, conta) if n in tr['fixos'] and tr['formula'].get(n) in pi.ACCUMULATED_FORMULAS]
    if regra:
        return 3, 'célula posta no acumulado pela quebra ou pelo conflito fica fixa (exceção da regra)' + (' (o líder)' if regra[0] != var else '')
    if var in tr['fixos'] or conta in tr['fixos']:
        return 4, 'valor provado por pessoa (sem rota) fica fixo' + (' (o líder)' if conta != var else '')
    if POR_REGRA and rm != rmod and any(tr['formula'].get(n) in pi.ACCUMULATED_FORMULAS for n in tr['fixos']):
        return 3, 'a célula fixa no acumulado por regra sai da escolha da rota; módulo ' + str(rmod) + ', medição ' + str(rm)
    if tr['fixos'] and rm != rmod:
        return 4, 'valor fixo de ' + ','.join(sorted(tr['fixos'])) + f' sai da escolha da rota; módulo {rmod}, medição {rm}'
    acum = sorted(n for n in NOMES if tr['formula'].get(n) in pi.ACCUMULATED_FORMULAS)
    if rm != rmod:
        t = tr['tentadas'].get(rm)
        if t and t[0] == 'no_member_on_route_documents_unknown':
            return 1, f'rota {rm} sem membro, pulada (documentos desconhecidos); módulo {rmod}'
        if t and t[0] == 'does_not_close':
            return 5, f'rota {rm} não fecha a identidade do lucro {t[1]}; módulo {rmod}'
        if acum and (t is None or t[0] == 'not_valid_for_every_account'):
            return 3, f'célula do acumulado ({",".join(acum)}) sem candidato Q no módulo; módulo {rmod}, medição {rm}'
        return 7, f'rota diferente: módulo {rmod} (tentadas {tr["tentadas"]}), medição {rm}'
    # mesma rota
    if var in SEG:
        if tr['atual'].get(var) == rm and d['tipo_mod'] is None:
            return 2, f'seguidora já na rota {rm}: módulo mantém o publicado, medição usa o candidato'
        return 7, f'seguidora na mesma rota {rm}: módulo {d["tipo_mod"]} {d["depois_modulo"]}, medição {d["tipo_med"]} {d["depois_medicao"]}'
    if tr['atual'].get(var) == rm and d['tipo_mod'] is None:
        return 2, f'conta já na rota {rm}: módulo mantém o publicado, medição usa o candidato'
    if var in tr['vazias'] and acum:
        return 3, f'célula do acumulado ({",".join(acum)}) sem candidato Q: conta vazia no módulo'
    return 7, f'mesma rota {rm}: módulo {d["tipo_mod"]} {d["depois_modulo"]}, medição {d["tipo_med"]} {d["depois_medicao"]}'


saida.mkdir(parents=True, exist_ok=True)
tab = []
for d in dif:
    n, texto = classificar(d)
    tr = traco[(d['company_id'], d['reference_date'])]
    v = d['variable']
    tab.append({'company_id': d['company_id'], 'reference_date': d['reference_date'], 'variable': v,
                'na_base': (d['company_id'], d['reference_date']) in base, 'antes': d['antes'],
                'depois_modulo': d['depois_modulo'], 'tipo_modulo': d['tipo_mod'], 'rota_modulo': tr['rota'],
                'depois_medicao': d['depois_medicao'], 'tipo_medicao': d['tipo_med'], 'rota_medicao': tr['rota_med'],
                'causa': n, 'explicacao': texto, 'rota_atual': tr['atual'].get(v), 'formula': tr['formula'].get(v),
                'candidatos_modulo': json.dumps({k2: str(x[0]) for k2, x in (dre_route._candidates(linhas[(d['company_id'], d['reference_date'])][v], d['reference_date'])).items()}),
                'tentadas': json.dumps({k2: x[0] for k2, x in tr['tentadas'].items()})})
t = pl.DataFrame(tab, infer_schema_length=None).sort('causa', 'company_id', 'reference_date', 'variable')
t.write_csv(saida / 'diferencas_classificadas.csv')


def grupo(v):
    return 'contas_e_descontinuado' if v in NOMES else 'lucro_controladores' if v == 'net_income_owners_ttm' else 'round7'


def totais(m):
    out = {}
    for g in ('contas_e_descontinuado', 'lucro_controladores', 'round7'):
        x = m.filter(pl.col('grupo') == g)
        out[g] = {'celulas_por_tipo': dict(sorted(Counter(x['tipo']).items())),
                  'linhas_com_valor_mudado': x.filter(pl.col('tipo') == 'muda_material').select('company_id', 'reference_date').unique().height,
                  'cias_vira_na': x.filter(pl.col('tipo') == 'vira_na')['company_id'].n_unique()}
    return out


mg = mod.with_columns(grupo=pl.col('variable').map_elements(grupo, return_dtype=pl.Utf8))
mb = mg.filter(pl.struct('company_id', 'reference_date').map_elements(lambda s: (s['company_id'], s['reference_date']) in base, return_dtype=pl.Boolean))
sem_rota = sorted(kk for kk, tr in traco.items() if tr['rota'] is None and tr['binding']
                  and any(linhas[kk][n].get('value') is not None for n in NOMES if n not in tr['fixos']))
fixos = sorted((kk, sorted(tr['fixos'])) for kk, tr in traco.items() if tr['fixos'])
resumo = {
    'linhas_avaliadas': len(traco), 'divergencias_traco_x_modulo': divergencia_traco,
    'painel': totais(mg), 'base_viva_rodada4': totais(mb),
    'linhas_sem_rota_comum': {'painel': len(sem_rota), 'base': sum(kk in base for kk in sem_rota),
                              'cias_painel': len({c for c, _ in sem_rota}), 'cias_base': len({c for c, _ in sem_rota if (c, _) in base}),
                              'lista': [f'{c} {f}' for c, f in sem_rota]},
    'linhas_com_valor_fixo': {'n': len(fixos), 'lista': [f'{c} {f} {v}' for (c, f), v in fixos]},
    'linhas_rota_comum_sem_membro_puladas': sum(any(x[0] == 'no_member_on_route_documents_unknown' for x in tr['tentadas'].values()) for tr in traco.values()),
    'linhas_rota_nao_fecha': sum(any(x[0] == 'does_not_close' for x in tr['tentadas'].values()) for tr in traco.values()),
    'linhas_rota_modulo_diferente_da_medicao': sum(tr['rota'] != tr['rota_med'] for tr in traco.values()),
    'diferencas': {'celulas': dict(sorted(Counter(t['causa']).items())),
                   'linhas': dict(sorted(Counter(c for c, _ in {(r['causa'], (r['company_id'], r['reference_date'])) for r in t.iter_rows(named=True)}).items())),
                   'celulas_base': dict(sorted(Counter(t.filter(pl.col('na_base'))['causa']).items())),
                   'celulas_por_causa_e_variavel': {f'{c}|{v}': n for (c, v), n in sorted(Counter(zip(t['causa'], t['variable'])).items())}}}
(saida / 'comparacao_resumo.json').write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding='utf8')
print(json.dumps({x: y for x, y in resumo.items() if x not in ('linhas_sem_rota_comum', 'linhas_com_valor_fixo')}, ensure_ascii=False, indent=1))
print('sem rota comum:', resumo['linhas_sem_rota_comum'])
print('fixos:', resumo['linhas_com_valor_fixo']['n'])
