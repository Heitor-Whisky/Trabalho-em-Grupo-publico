"""Controle positivo de comparar.py: a formação v16.1 contra a v16.2 tem de acusar as 37.506 células da trava da formação v16.2."""
import importlib.util
import json
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("comparar", O / "comparar.py")
c = importlib.util.module_from_spec(s)
s.loader.exec_module(c)
n = "painel_formacao.parquet"
a = pl.read_parquet(Path("data/audits/formacao_v16_1_20261029/resultado") / n)
b = pl.read_parquet(Path("data/audits/formacao_v16_2_20261030/resultado") / n)
r = c.tabela(a, b, ["company_id", "formation_date"], 1e-12, 1e-14)
total = sum(r["celulas_diferentes"].values())
(O / "controle_comparador.json").write_text(json.dumps({"celulas": total, "por_coluna": r["celulas_diferentes"]}, ensure_ascii=False, indent=1), encoding="utf8")
print(json.dumps({"celulas": total, "esperado": 37506, "ok": r["ok"], "scope": r["celulas_diferentes"].get("scope_policy_version")}))
if total != 37506:
    raise SystemExit("o comparador não achou as células esperadas")
