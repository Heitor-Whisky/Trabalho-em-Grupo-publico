import sys, json, glob
from pathlib import Path
import polars as pl
from marketdata.live import update, rules
root = Path('/home/user/Trabalho-em-Grupo-publico')
tmp = Path('/tmp/aud_motor_preparos/gate'); tmp.mkdir(exist_ok=True)
sch = {"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "value": pl.Float64, "result_available_from": pl.String,
       "component_documents": pl.List(pl.String), "calculation_route": pl.String, "calculation_json": pl.String, "formula": pl.String}
def cells(rows): return pl.DataFrame(rows, schema=sch)
# rodada5: só a reapresentada (v2, 112433, entregue 2022-03-10); rodada6: a versão 1 do RAD (110029, entregue 2021-11-12), outro valor
old = cells([{"company_id": "BR_CVM_002461", "reference_date": "2021-09-30", "variable": "revenue_quarter", "value": 3603425.0, "result_available_from": "2022-03-10",
              "component_documents": ["BR_CVM_002461|ITR|2021-09-30|2|112433"], "calculation_route": "R", "calculation_json": "{}", "formula": "x"}])
new = cells([{"company_id": "BR_CVM_002461", "reference_date": "2021-09-30", "variable": "revenue_quarter", "value": 6127115.0, "result_available_from": "2021-11-12",
              "component_documents": ["BR_CVM_002461|ITR|2021-09-30|1|110029"], "calculation_route": "R", "calculation_json": "{}", "formula": "x"}])
old.write_parquet(tmp/'old.parquet'); new.write_parquet(tmp/'new.parquet')
pl.DataFrame({"filing_date": ["2026-11-24"]}).write_parquet(tmp/'docs.parquet')
conf = json.load(open(root/'config/fase_f/rodada6.json'))
for nome, lista in (("seis do rodada6.json", conf['f3_motor']['regras_release_novas']),
                    ("todos os arquivos de regras_release", sorted(str(Path(p).relative_to(root)) for p in glob.glob(str(root/'versionado/live/regras_release/*.json'))))):
    loaded = rules.load(lista, root)
    g = update.rewrite_gate(tmp/'old.parquet', str(tmp/'docs.parquet'), tmp/'new.parquet', rules=loaded, allowed_out=tmp/'a.parquet')
    print(nome, '->', {k: g[k] for k in ('ok','reescritas','reescritas_por_regra')})
