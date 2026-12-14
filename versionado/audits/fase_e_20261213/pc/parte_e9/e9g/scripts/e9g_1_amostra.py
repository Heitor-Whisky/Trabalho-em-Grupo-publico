"""E9g, passo 1: a linhagem (calculation_json) de algumas células de PL e ativo da 020540 e da 023140 nas duas visões, para ver por que
caminho o zero do comparativo entra. Uso: python e9g_1_amostra.py <trilha> <saida>"""
import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from celulas_longas import celulas  # noqa: E402
trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
out = []
for visao in ("pit", "restated"):
    t = celulas(trilha, visao, ["equity_total", "assets", "assets_average", "equity_average"], ["BR_CVM_020540", "BR_CVM_023140"])
    out.append(t.filter(pl.col("reference_date").is_in(["2010-12-31", "2011-12-31", "2012-12-31", "2013-12-31"])))
t = pl.concat(out, how="diagonal_relaxed").sort("visao", "company_id", "variable", "reference_date", "knowledge_date")
t.write_parquet(saida / "e9g_amostra.parquet")
for r in t.iter_rows(named=True):
    print(r["visao"], r["company_id"], r["reference_date"], r["knowledge_date"], r["variable"], r["value"], r["formula"], "|", r["component_documents"])
    print("   ", (r["calculation_json"] or "")[:900])
