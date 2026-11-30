"""5a: simula na trilha de uma rodada pronta o que a trava das quebras (preparar --quebras-receita) faria, sem rodar o motor.

    python -I simular_trava.py <pasta da rodada, ex. C:/motor_execucoes/vivo_bloco7_1> <trilha.parquet> <pasta de saída nova>

1. Acha as quebras com marketdata/live/breaks.py nas entradas da própria rodada (contas candidatas da etapa current, PIT, e documentos).
2. Lê na trilha o revenue_ttm (só as colunas necessárias, mais calculation_json das células da soma de quatro trimestres).
3. Para cada TTM somado cuja janela contém um trimestre com quebra, lê a rota do acumulado que o motor guardou (original_route.accumulated_route)
   e diz o que a regra faria: valor da rota do acumulado (com marca) ou vazio com causa.

Escreve quebras.csv, simulacao.csv (uma linha por célula afetada) e resumo.json. Não muda nada na rodada.
"""
import json
import sys
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from marketdata.live import breaks, curation  # noqa: E402
from marketdata.services.accepted_quarters import quarter_ends  # noqa: E402

run, trail, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=False)
config = json.loads((run / "configs" / "run_pit.json").read_text("utf8"))
current = next(s["accounts"] for s in config["stages"] if s["name"] == "current")
accounts = pl.read_parquet(current, columns=curation.ACCOUNT_COLUMNS)
documents = pl.read_parquet(config["documents"], columns=["document_id", "company_id", "document_type", "reference_date", "filing_version"])
found = breaks.presentation_breaks(accounts, documents)
found.write_csv(out / "quebras.csv")
keys = {(r["company_id"], r["consolidated"], r["reference_date"]) for r in found.iter_rows(named=True)}

names = pq.read_schema(trail).names
cols = [c for c in ["company_id", "reference_date", "variable", "value", "status", "reasons", "formula", "calculation_route", "consolidated", "calculation_json"] if c in names]
t = (pl.scan_parquet(trail).select(cols).filter((pl.col("variable") == "revenue_ttm") & (pl.col("formula") == "sum_four_accepted_observation_quarters"))
     .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).collect(engine="streaming"))  # calculation_json só das células da soma
rows = []
for r in t.iter_rows(named=True):
    if r.get("formula") != "sum_four_accepted_observation_quarters":
        continue
    hit = [d for d in quarter_ends(r["reference_date"]) if (r["company_id"], bool(r.get("consolidated", True)), d) in keys]
    if not hit:
        continue
    calc = json.loads(r.get("calculation_json") or "{}")
    original = calc.get("original_route", calc) if calc.get("method") == "accepted_quarters_route_selection" else calc
    acc = original.get("accumulated_route") or {}
    ok = acc.get("value") is not None and not acc.get("reasons")
    rows.append({"company_id": r["company_id"], "reference_date": r["reference_date"], "consolidated": r.get("consolidated"), "soma": r["value"],
                 "trimestres_com_quebra": ";".join(hit), "acumulado": float(acc["value"]) if acc.get("value") is not None else None,
                 "razoes_acumulado": ";".join(acc.get("reasons") or []), "regra": "rota_do_acumulado_marcada" if ok else "vazio_com_causa",
                 "novo_valor": float(acc["value"]) if ok else None})
sim = pl.DataFrame(rows, infer_schema_length=None)
sim.write_csv(out / "simulacao.csv")
summary = {"quebras": found.height, "quebras_consolidado": found.filter(pl.col("consolidated")).height, "companhias": found["company_id"].n_unique(),
           "ttm_somados_afetados": sim.height, "companhias_afetadas": sim["company_id"].n_unique() if sim.height else 0,
           "por_regra": dict(sim.group_by("regra").len().iter_rows()) if sim.height else {},
           "razoes_do_acumulado_quando_vazio": dict(sim.filter(pl.col("regra") == "vazio_com_causa").group_by("razoes_acumulado").len().iter_rows()) if sim.height else {}}
(out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
print(json.dumps(summary, ensure_ascii=False, indent=1))
