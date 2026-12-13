"""Aplica a regra da rota única da DRE (marketdata/services/dre_route.py, data/live/rota_dre.json) à trilha de uma rodada, só leitura.

Lê as células de doze meses da DRE de um analytical_long.parquet (pit/reintegrado da rodada), aplica a regra linha a linha em cópias e
grava o efeito célula a célula e um resumo. Nada da rodada é alterado. Serve para comparar o que o pacote faz com a medição de 08/12/2026
(branch claude/medicoes-dre-liquidez-20261208, variante RQAS, estrita, conta vazia livre).

Uso: python conferir_rota_dre.py <analytical_long.parquet> <saida_dir> [rota_dre.json]
"""
import json
import sys
from collections import Counter
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

from marketdata.services import dre_route

entrada, saida = sys.argv[1], Path(sys.argv[2])
regra = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).resolve().parents[3] / 'data/live/rota_dre.json'
settings = dre_route.validate(json.loads(regra.read_text('utf8')))
nomes = set(settings['accounts']) | set(settings['companions']) | set(settings['followers'])
colunas = [c for c in ('company_id', 'reference_date', 'knowledge_date', 'variable', 'value', 'value_decimal', 'formula', 'calculation_route',
                       'canonical_components', 'component_documents', 'calculation_json', 'status', 'reasons', 'calculation_warnings')
           if c in pq.ParquetFile(entrada).schema_arrow.names]
linhas = {}
for lote in pq.ParquetFile(entrada).iter_batches(columns=colunas, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(sorted(nomes))).iter_rows(named=True):
        linhas.setdefault((r['company_id'], str(r['reference_date'])[:10]), {})[r['variable']] = r

TOL_U, TOL_R = float(settings['tolerance_units']), float(settings['tolerance_relative'])


def tipo(antes, depois):
    if antes is None:
        return 'ganha_valor'
    if depois is None:
        return 'vira_na'
    dif = abs(antes - depois)
    return 'muda_material' if dif > TOL_U and dif > TOL_R * max(abs(antes), abs(depois)) else 'muda_arredondamento'


efeito, incompletas = [], 0
for (cia, fim), grupo in sorted(linhas.items()):
    if nomes - set(grupo):
        incompletas += 1
        continue
    for m in dre_route.apply(cia, fim, grupo, settings, 'conferencia'):
        nota = json.loads(grupo[m['variable']].get('calculation_json') or '{}').get(dre_route.KEY) or {}
        efeito.append({'company_id': cia, 'reference_date': fim, 'variable': m['variable'], 'antes': m['previous_value'], 'depois': m['value'],
                       'tipo': tipo(m['previous_value'], m['value']), 'decisao': nota.get('decision'), 'rota': nota.get('route'),
                       'causa': '|'.join(c for c in (grupo[m['variable']].get('reasons') or []) if c in dre_route.CAUSES)})
saida.mkdir(parents=True, exist_ok=True)
tabela = pl.DataFrame(efeito, schema={'company_id': pl.Utf8, 'reference_date': pl.Utf8, 'variable': pl.Utf8, 'antes': pl.Float64, 'depois': pl.Float64,
                                      'tipo': pl.Utf8, 'decisao': pl.Utf8, 'rota': pl.Utf8, 'causa': pl.Utf8})
tabela.write_csv(saida / 'celulas_efeito.csv')
resumo = {'regra': settings['version'], 'linhas': len(linhas), 'linhas_sem_todas_as_variaveis': incompletas,
          'linhas_com_mudanca': tabela.select('company_id', 'reference_date').unique().height,
          'celulas_por_tipo': dict(sorted(Counter(tabela['tipo']).items())),
          'celulas_por_variavel_e_tipo': {f'{v}|{t}': n for (v, t), n in sorted(Counter(zip(tabela['variable'], tabela['tipo'])).items())},
          'celulas_na_por_causa': dict(sorted(Counter(tabela.filter(pl.col('tipo') == 'vira_na')['causa']).items()))}
(saida / 'resumo.json').write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding='utf8')
print(json.dumps(resumo, ensure_ascii=False, indent=1))
