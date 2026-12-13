"""Só leitura, em memória. (a) Linhas em que o módulo troca a rota de alguma conta, com ou sem mudança de valor. (b) As linhas cuja receita veio
do acumulado pela quebra de apresentação: o que o módulo faz e o que faria se essa receita ficasse fixa (current_route None para ela).
Uso: python causa3_e_trocas.py <trilha> <rota_dre.json> <diferencas_classificadas.csv> <saida_dir>"""
import json, sys
from collections import Counter
from pathlib import Path
import polars as pl, pyarrow.parquet as pq
from marketdata.services import dre_route, profit_identity as pi
trilha, regra, dif_p, saida = sys.argv[1:5]
saida = Path(saida)
S = dre_route.validate(json.loads(open(regra, encoding='utf8').read()))
CONTAS = list(S['accounts']); NOMES = CONTAS + list(S['companions']); nomes = NOMES + list(S['followers'])
BREAK = 'accumulated_route_across_presentation_break'
TOL_U, TOL_R = float(S['tolerance_units']), float(S['tolerance_relative'])
cols = [c for c in ['company_id','reference_date','variable','value','value_decimal','formula','calculation_route','calculation_json','evidence_class','reasons','status','canonical_components','component_documents','calculation_warnings','knowledge_date'] if c in pq.ParquetFile(trilha).schema_arrow.names]
g = {}
for lote in pq.ParquetFile(trilha).iter_batches(columns=cols, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(nomes)).iter_rows(named=True):
        g.setdefault((r['company_id'], str(r['reference_date'])[:10]), {})[r['variable']] = r
c3 = set(pl.read_csv(dif_p, infer_schema_length=None).filter(pl.col('causa') == 3).select('company_id', 'reference_date').unique().iter_rows())
quebra = {k for k, rows in g.items() if rows['revenue_ttm'].get('formula') == BREAK and rows['revenue_ttm'].get('value') is not None}

PELA_FORMULA = {v: k for k, v in pi.ROUTE_NAMES.items()}


def rota_final(row, end):
    """A rota de uma célula depois da regra: pela fórmula (uma célula trocada guarda embaixo a seleção antiga do motor)."""
    f = row.get('formula')
    if f in PELA_FORMULA:
        return PELA_FORMULA[f]
    if f in pi.ACCUMULATED_FORMULAS:
        return 'A'
    return original(row, end)


def material(a, b):
    return a is not None and b is not None and abs(a - b) > TOL_U and abs(a - b) > TOL_R * max(abs(a), abs(b))

original = pi.current_route
def receita_fixa(row, end):
    if row.get('variable') == 'revenue_ttm' and row.get('formula') == BREAK:
        return None
    return original(row, end)

def rodar(k, rows, fn):
    pi.current_route = fn
    try:
        copia = {n: dict(r) for n, r in rows.items()}
        dre_route.apply(k[0], k[1], copia, S, 'x')
    finally:
        pi.current_route = original
    return copia

troca_linhas, troca_celulas, troca_sem_valor = 0, Counter(), Counter()
res = {}
for k, rows in g.items():
    d = rodar(k, rows, original)
    t = [n for n in nomes if d[n].get('formula') != rows[n].get('formula') and d[n].get('value') is not None and rows[n].get('value') is not None]
    if t:
        troca_linhas += 1
        for n in t:
            troca_celulas[d[n]['formula']] += 1
            if d[n]['value'] == rows[n]['value']:
                troca_sem_valor[d[n]['formula']] += 1
    if k in quebra:
        res[k] = {'modulo': d, 'fixa': rodar(k, rows, receita_fixa), 'orig': rows}

def resumo(chaves, versao):
    out = {'linhas': len(chaves), 'linhas_inteiras_no_acumulado': 0, 'linhas_na_sem_rota_comum': 0, 'rota': Counter(),
           'materiais_por_conta': Counter(), 'vira_na_por_conta': Counter(), 'ganha_valor_por_conta': Counter()}
    var = {'net_income_total_ttm': [], 'ebit_ttm': []}
    for k in chaves:
        o, d = res[k]['orig'], res[k][versao]
        nota = next((json.loads(d[n].get('calculation_json') or '{}').get(dre_route.KEY) for n in nomes
                     if (json.loads(d[n].get('calculation_json') or '{}').get(dre_route.KEY) or {}).get('decision') in ('common_route', 'no_common_route_na')), None) or {}
        rotas = {rota_final(d[n], k[1]) for n in NOMES if d[n].get('value') is not None and not (n == 'revenue_ttm' and versao == 'fixa')}
        dec = nota.get('decision') or ('sem_mudanca')
        out['rota'][str(nota.get('route')) if nota else 'sem_mudanca:' + ','.join(sorted(map(str, rotas)))] += 1
        if dec == 'no_common_route_na':
            out['linhas_na_sem_rota_comum'] += 1
        elif all(rota_final(d[n], k[1]) == 'A' for n in NOMES if d[n].get('value') is not None):
            out['linhas_inteiras_no_acumulado'] += 1
        for n in NOMES + ['net_income_owners_ttm']:
            a, b = o[n].get('value'), d[n].get('value')
            if a is not None and b is None: out['vira_na_por_conta'][n] += 1
            if a is None and b is not None: out['ganha_valor_por_conta'][n] += 1
            if material(a, b): out['materiais_por_conta'][n] += 1
            if n in var and a not in (None, 0) and b is not None and a != b:
                var[n].append(abs(b - a) / abs(a) * 100)
    for n, v in var.items():
        s = pl.Series(v, dtype=pl.Float64)
        out['variacao_pct_' + n] = {'n_mudam': len(v), 'mediana': round(s.median(), 2) if len(v) else None,
                                    'q90': round(s.quantile(0.9, 'linear'), 2) if len(v) else None, 'max': round(s.max(), 2) if len(v) else None}
    return {x: (dict(sorted(y.items())) if isinstance(y, Counter) else y) for x, y in out.items()}

out = {'linhas_com_troca_de_rota': troca_linhas, 'celulas_com_troca_de_rota_por_rota_nova': dict(troca_celulas),
       'celulas_com_troca_de_rota_sem_mudar_valor': dict(troca_sem_valor),
       'linhas_com_receita_da_quebra': len(quebra), 'linhas_causa3': len(c3), 'causa3_sem_receita_da_quebra': len(c3 - quebra),
       'causa3_modulo': resumo(sorted(c3 & quebra), 'modulo'), 'causa3_receita_fixa': resumo(sorted(c3 & quebra), 'fixa'),
       'todas_quebra_modulo': resumo(sorted(quebra), 'modulo'), 'todas_quebra_receita_fixa': resumo(sorted(quebra), 'fixa')}
saida.mkdir(parents=True, exist_ok=True)
(saida / 'causa3_e_trocas.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf8')
print(json.dumps(out, ensure_ascii=False, indent=1))
