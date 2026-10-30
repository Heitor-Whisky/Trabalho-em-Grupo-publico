"""Medição (só leitura) do passo pesado da Fase 3: tempo e memória para levar a conta 2.03.09 às candidatas, e a sua cobertura."""
import json
import threading
import time
from pathlib import Path

import polars as pl
import psutil

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent / "medicao_2_03_09.json"
pico = [0.0]
parar = [False]
proc = psutil.Process()


def vigia():
    while not parar[0]:
        pico[0] = max(pico[0], proc.memory_info().rss / 2**30)
        if psutil.virtual_memory().available / 2**30 < 4:
            raise SystemExit("pouca memória")
        time.sleep(0.2)


threading.Thread(target=vigia, daemon=True).start()
t0 = time.time()
paths = sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet"))
partes, usados = [], 0
for path in paths:
    lf = pl.scan_parquet(path)
    nomes = lf.collect_schema().names()
    if not {"canonical_id", "account_code", "statement_type"} <= set(nomes):
        continue
    usados += 1
    partes.append(lf.filter((pl.col("account_code") == "2.03.09") & (pl.col("statement_type") == "BPP")).select(
        [c for c in ("canonical_id", "company_id", "document_id", "reference_date", "account_code", "account_label", "account_name", "consolidated", "exercise_order", "analytic_value", "scale") if c in nomes]).collect())
d = pl.concat(partes, how="diagonal_relaxed").unique("canonical_id")
t1 = time.time()
rot = next((c for c in ("account_label", "account_name") if c in d.columns), None)
res = {"arquivos": len(paths), "usados": usados, "segundos": round(t1 - t0, 1), "pico_rss_gb": round(pico[0], 2), "linhas": d.height,
       "companhias": d["company_id"].n_unique(), "documentos": d["document_id"].n_unique(),
       "rotulos": d.group_by(rot).len().sort("len", descending=True).head(6).rows() if rot else None}
a = pl.scan_parquet("data/audits/v16_20261028/current_candidate_accounts_v16.parquet")
print(a.collect_schema().names()[:30])
c = pl.read_parquet("data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["company_id"]).unique()
res["companhias_da_base_com_a_conta"] = c.join(d.select("company_id").unique(), on="company_id", how="inner").height
res["companhias_da_base"] = c.height
vals = d.filter(pl.col("exercise_order") == "ÚLTIMO").with_columns(pl.col("analytic_value").cast(pl.Float64))
res["linhas_ultimo"] = vals.height
res["nao_zero_ultimo"] = vals.filter(pl.col("analytic_value") != 0).height
parar[0] = True
OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
print(json.dumps(res, ensure_ascii=False, default=str))
