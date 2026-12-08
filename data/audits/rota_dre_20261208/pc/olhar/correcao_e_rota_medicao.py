"""Duas conferências, só em memória (o módulo não é editado):
1. a correção sugerida: current_route devolve None para a fórmula documented_value_across_presentation_break (valor provado por pessoa);
   aplica o módulo assim nas linhas que têm essa fórmula e mostra as mudanças e a rota;
2. a rota da medição refeita aqui (profit_identity.candidates, RQAS, conta vazia livre) contra a rota_depois do arquivo da medição."""
import json, sys
import polars as pl, pyarrow.parquet as pq
from marketdata.services import dre_route, profit_identity as pi
trilha, regra, med_p = sys.argv[1:4]
S = dre_route.validate(json.loads(open(regra, encoding='utf8').read()))
NOMES = list(S['accounts']) + list(S['companions'])
nomes = NOMES + list(S['followers'])
cols = [c for c in ['company_id','reference_date','variable','value','value_decimal','formula','calculation_route','calculation_json','evidence_class','reasons','status','canonical_components','component_documents','calculation_warnings','knowledge_date'] if c in pq.ParquetFile(trilha).schema_arrow.names]
g = {}
for lote in pq.ParquetFile(trilha).iter_batches(columns=cols, batch_size=20000):
    for r in pl.from_arrow(lote).filter(pl.col('variable').is_in(nomes)).iter_rows(named=True):
        g.setdefault((r['company_id'], str(r['reference_date'])[:10]), {})[r['variable']] = r
# 2. rota da medição
CONTAS = list(S['accounts'])
minha = {}
for k, rows in g.items():
    cd = {n: pi.candidates(rows[n], k[1]) for n in NOMES}
    restr = [n for n in CONTAS if cd[n]]
    disc = cd[S['companions'][0]]
    minha[k] = next((rt for rt in S['routes'] if restr and all(rt in cd[n] for n in restr) and (not disc or rt in disc)), None)
med = pl.read_csv(med_p, infer_schema_length=0).filter(pl.col('conjunto') == 'dre').select('company_id', 'reference_date', 'rota_depois').unique()
dif = [(r['company_id'], r['reference_date'], r['rota_depois'], minha.get((r['company_id'], r['reference_date']))) for r in med.iter_rows(named=True)
       if (r['rota_depois'] or None) != minha.get((r['company_id'], r['reference_date']))]
print('rota da medição: linhas com célula na medição', med.select('company_id', 'reference_date').unique().height, 'divergências', len(dif), dif[:10])
# 1. correção sugerida
original = pi.current_route
def corrigida(row, end):
    if row.get('formula') == 'documented_value_across_presentation_break':
        return None
    return original(row, end)
for k, rows in sorted(g.items()):
    if not any(rows[n].get('formula') == 'documented_value_across_presentation_break' for n in nomes):
        continue
    out = {}
    for nome, fn in (('atual', original), ('corrigida', corrigida)):
        pi.current_route = fn
        copia = {n: dict(r) for n, r in rows.items()}
        ch = dre_route.apply(k[0], k[1], copia, S, 'x')
        nota = next((json.loads(copia[n].get('calculation_json') or '{}').get(dre_route.KEY) for n in nomes
                     if (json.loads(copia[n].get('calculation_json') or '{}').get(dre_route.KEY) or {}).get('decision') in ('common_route', 'no_common_route_na')), None) or {}
        herdou = [n for n in nomes if copia[n].get('evidence_class') == 'documented_value_read_by_person' and rows[n].get('evidence_class') != 'documented_value_read_by_person']
        out[nome] = (nota.get('route'), [(c['variable'], c['previous_value'], c['value']) for c in ch], herdou)
    pi.current_route = original
    print(k)
    for nome, (rt, ch, h) in out.items():
        print(f'   {nome:9s} rota={rt} mudancas={ch} herdaram_evidencia_de_pessoa={h}')
