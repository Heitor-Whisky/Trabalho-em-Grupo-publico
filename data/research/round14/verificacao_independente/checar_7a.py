import inspect, os, re
import polars as pl
from marketdata.utils import files
print([n for n in dir(files) if 'sha' in n.lower()])
from marketdata.sources.b3 import cotahist
src = inspect.getsource(cotahist)
print(sorted(set(re.findall(r"[\"'](\w+)[\"']\s*:", src)))[:120])
d = pl.read_parquet('data/research/round4_audit/cotacoes_classificadas.parquet')
print(d.schema); print(d.head(3))
for c in d.columns:
    if d[c].dtype == pl.String and d[c].n_unique() < 30:
        print(c, d[c].value_counts().sort('count', descending=True).to_dicts())
s = pl.read_parquet('data/research/round5/selection.parquet'); print(s.schema); print(s.head(2))
for p in ['data/audits/formacao_v8_20261002/resultado/calendario.parquet', 'data/exports/mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet',
          'data/exports/mestrado_didatico_v8_20261002/base_principal.parquet', 'Base_Referencia_B3_CVM_2011_2025_revisada.xlsx',
          'data/research/round5/companies_reference.parquet']:
    print(p, os.path.exists(p))
print(os.listdir('data/raw/b3/cotahist'))
print([f for f in os.listdir('data/research/round3/raw') if 'COTAHIST' in f.upper()])
