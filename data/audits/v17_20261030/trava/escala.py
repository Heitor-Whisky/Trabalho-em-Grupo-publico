import json, os, sys, time
from pathlib import Path
import polars as pl
sys.argv = ["x", "nada"]
ns = {}
exec(Path(os.environ["TEMP"], "claude", "trava_mestra", "controle.py").read_text("utf8"), ns)
config, lock, W, ROOT, PIT = ns["config"], ns["lock"], ns["W"], ns["ROOT"], ns["PIT"]
FA = ROOT / "data/audits/formacao_v16_1_20261029/resultado"; FB = ROOT / "data/audits/formacao_v16_2_20261030/resultado"
PA = ROOT / "data/exports/v16_1_20261029"; PB = ROOT / "data/exports/v16_2_20261030"
def scale(name, a, b, file, key, causes, tol):
    cols = pl.read_parquet_schema(Path(b) / file)
    cm = {c: [c] for c in cols if c not in key}
    p = config(name, a=str(a), b=str(b), table={"file": file, "key": key}, column_map=cm, causes=causes, winsorization=None, history=None, dictionary=None, scenarios=None, tolerance=tol)
    t = time.time(); r = lock(p); e = time.time() - t
    j = json.loads((W / name / "trava_mestra.json").read_text("utf8"))
    c = [x for x in j["checagens"] if x["checagem"] == "celulas"][0]
    print(name, "exit", r.returncode, f"{e:.1f}s", j["entradas"], {k: v for k, v in c.items() if k in ("total", "por_situacao", "por_causa")}, [x["situacao"] for x in j["checagens"][:2]], {k:v for k,v in c["por_coluna"].items()} if c["total"]<200 else list(c["por_coluna"].items())[:5])
    return c
FORM = ROOT / "data/audits/formacao_v16_2_20261030/linhas_alteradas_formacao_v16_2.csv"
scale("escala_formacao", FA, FB, "painel_formacao.parquet", ["company_id", "formation_date"],
      [{"name": "formacao", "source": {"kind": "list", "path": str(FORM), "key": ["company_id", "formation_date"], "columns_field": "colunas", "where": {"tabela": "painel_formacao.parquet"}}, "max_relative_change": 1.0}], {"relative": 1e-12, "absolute": 1e-14})
c = scale("escala_painel", PA, PB, "painel_fundamentos.parquet", ["company_id", "reference_date"],
      [{"name": "pit", "source": {"kind": "long", "path": str(PIT), "key": ["company_id", "reference_date"], "column_field": "variable"}, "max_relative_change": 2.0}], {"relative": 1e-9, "absolute": 0})
