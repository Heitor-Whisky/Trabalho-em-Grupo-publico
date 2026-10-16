# -*- coding: utf-8 -*-
"""E07 - operandos nulos de cada rota do lucro TTM (somente leitura).

Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/03_operandos_ausentes.py

Para cada célula (companhia x referência) do tema E07, percorre o calculation_json da partição PIT v10g e lista cada
operando com valor nulo: rota, método do nó, janela do nó, posição, período do operando (quando o nó o informa),
motivos e se havia candidato (origins). Lista também o estado da base contábil (accounting_basis) de cada nó, com as
maiores diferenças de precisão rejeitadas. Grava operandos_nulos.csv e bases_contabeis.csv nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
PART = ROOT / "data/audits/v10g_20261003/pit/reintegrado/partitions"


def walk(node, route, path, nulls, bases):
    if isinstance(node, dict):
        ab = node.get("accounting_basis")
        if isinstance(ab, dict):
            pcs = ab.get("precision_comparisons") or []
            diffs = sorted({abs(float(p["difference"])) for p in pcs if not p.get("accepted")}, reverse=True)
            bases.append({"route": route, "path": path, "method": node.get("method"),
                          "window": f"{node.get('window_start')}..{node.get('window_end')}",
                          "compatibility": ab.get("compatibility"), "status": ab.get("status"),
                          "strict_status": ab.get("strict_status"),
                          "documents": "|".join(d.split("|", 1)[1] for d in ab.get("documents", []) or []),
                          "unconnected": "|".join(d.split("|", 1)[1] for d in ab.get("unconnected_documents", []) or []),
                          "rejected_diffs_mil": ";".join(f"{d / 1000:.0f}" for d in diffs[:4]),
                          "revisions": len(ab.get("revisions") or [])})
        st = node.get("operand_status")
        periods = node.get("component_periods")
        if isinstance(st, list):
            for i, s in enumerate(st):
                if s.get("value") is None:
                    per = periods[i] if isinstance(periods, list) and i < len(periods) else None
                    inp = (node.get("inputs") or [None] * (i + 1))[i] if node.get("inputs") else None
                    sub = inp.get("method") if isinstance(inp, dict) else None
                    if per is None and isinstance(inp, dict) and inp.get("window_start"):
                        per = [inp.get("window_start"), inp.get("window_end")]
                    nulls.append({"route": route, "path": path, "method": node.get("method"),
                                  "window": f"{node.get('window_start')}..{node.get('window_end')}", "pos": i,
                                  "weight": (node.get("weights") or [None] * (i + 1))[i] if node.get("weights") else None,
                                  "operand_period": "..".join(per) if per else None, "operand_method": sub,
                                  "reasons": "|".join(s.get("reasons") or []), "had_candidate": bool(s.get("origins"))})
        for k, v in node.items():
            if k in ("precision_comparisons", "external_documentary_evidence", "description_equivalence"):
                continue
            walk(v, route, f"{path}/{k}", nulls, bases)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, route, f"{path}[{i}]", nulls, bases)


def main():
    u = pl.read_csv(OUT / "universo_71.csv", infer_schema_length=0).filter(pl.col("tema") == "E07")
    cells = u.select("company_id", "ticker", "reference_date").unique().sort("company_id", "reference_date")
    nulls_all, bases_all = [], []
    for c in cells.iter_rows(named=True):
        x = (pl.scan_parquet(PART / f"{c['company_id']}.parquet")
             .filter((pl.col("reference_date") == c["reference_date"]) & (pl.col("variable") == "net_income_total_ttm"))
             .select("calculation_json").collect())
        j = json.loads(x["calculation_json"][0])
        for rk in ("reported_route", "accumulated_route", "quarter_sum_route"):
            n, b = [], []
            walk(j.get(rk) or {}, rk, "", n, b)
            for r in n + b:
                r.update(company_id=c["company_id"], ticker=c["ticker"], reference_date=c["reference_date"])
            nulls_all += n
            bases_all += b
    nulls = pl.DataFrame(nulls_all, infer_schema_length=None).unique(maintain_order=True)
    bases = pl.DataFrame(bases_all, infer_schema_length=None).unique(maintain_order=True)
    lead = ["company_id", "ticker", "reference_date"]
    nulls.select(lead + [c for c in nulls.columns if c not in lead]).write_csv(OUT / "operandos_nulos.csv")
    bases.select(lead + [c for c in bases.columns if c not in lead]).write_csv(OUT / "bases_contabeis.csv")
    print("células", cells.height, "| operandos nulos", nulls.height, "| nós de base", bases.height)


if __name__ == "__main__":
    main()
