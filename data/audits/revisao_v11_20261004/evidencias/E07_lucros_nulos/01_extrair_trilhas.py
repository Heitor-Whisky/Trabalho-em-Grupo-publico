# -*- coding: utf-8 -*-
"""E07 - lucros TTM nulos: universo e trilhas de cálculo (somente leitura).

Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos/01_extrair_trilhas.py

Grava somente nesta pasta:
    universo_71.csv            - as 71 formações (lucro TTM nulo e retorno observado), com tema
    trilhas_rotas.csv          - por célula (companhia x referência): rotas do TTM, valores e motivos
    trilhas_operandos.csv      - operandos-folha com problema (valor nulo ou motivos), ligados às contas candidatas
    trilhas_todos_operandos.parquet - todos os operandos-folha (com e sem problema)
"""
import json
import re
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = ROOT / "data/audits/revisao_v11_20261004/evidencias/E07_lucros_nulos"
BASE = ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
GAPS = ROOT / "data/audits/revisao_periodos_v9_20261004/contabilidade/lucro_ausente_ou_gap_todos.csv"
PART = ROOT / "data/audits/v10g_20261003/pit/reintegrado/partitions"
CAND = [ROOT / f"data/audits/v10g_20261003/{s}_candidate_accounts_v10g.parquet" for s in ("current", "legacy", "basic")]
CONTROLS = ROOT / "data/audits/v10g_20261003/account_controls_reviewed_v5.parquet"

OUTRO_TEMA = {"BR_CVM_023310": "CVC (tema próprio: PDFs da CVC)",
              "BR_CVM_018414": "Padtec (tema próprio: PDFs da Padtec)",
              "BR_CVM_024929": "TIM (tema próprio: escopo individual)"}
HEX = re.compile(r"^[0-9a-f]{64}$")


def universo():
    cols = ["company_id", "name", "reference_date", "formation_date", "signal_date", "observation_document",
            "document_type", "ticker", "net_income_total_ttm", "return_available", "return_future_pct",
            "return_known_date", "primary_exclusion", "exclusion_reasons", "feature_internal_gap_causes"]
    d = (pl.scan_parquet(BASE)
         .filter(pl.col("net_income_total_ttm").is_null() & (pl.col("return_available") == True))
         .select(cols).collect())
    d = d.with_columns([pl.col(c).cast(pl.Utf8).str.slice(0, 10) for c in
                        ("reference_date", "formation_date", "signal_date", "return_known_date")])
    g = pl.read_csv(GAPS, infer_schema_length=0).select(
        ["company_id", "reference_date", "signal_date", "net_income_total_ttm__gap",
         "net_income_total_ttm__gap_cause", "net_income_total_ttm__gap_operand", "calculation_route", "reasons"])
    d = d.join(g, on=["company_id", "reference_date", "signal_date"], how="left")
    d = d.with_columns(
        pl.col("company_id").replace_strict(OUTRO_TEMA, default="E07").alias("tema"),
        pl.col("exclusion_reasons").cast(pl.List(pl.Utf8)).list.join("|"),
        pl.col("feature_internal_gap_causes").cast(pl.Utf8),
    )
    return d.sort(["name", "formation_date"])


def walk_leaves(node, route, path, out):
    """Percorre um nó de cálculo e devolve as folhas (contas reportadas) com seu status."""
    if not isinstance(node, dict):
        return
    inputs = node.get("inputs")
    status = node.get("operand_status")
    method = node.get("method")
    if isinstance(inputs, list):
        for i, inp in enumerate(inputs):
            st = status[i] if isinstance(status, list) and i < len(status) else {}
            p = f"{path}/{method}[{i}]"
            if isinstance(inp, dict) and inp.get("method") == "reported":
                ctrls = {c.get("canonical_id"): c for c in inp.get("account_controls", []) or []}
                for cid in inp.get("equivalent_candidates", []) or []:
                    c = ctrls.get(cid, {})
                    out.append({
                        "route": route, "path": p, "parent_method": method,
                        "window_start": node.get("window_start"), "window_end": node.get("window_end"),
                        "weight": (node.get("weights") or [None] * (i + 1))[i] if node.get("weights") else None,
                        "canonical_id": cid, "operand_value": st.get("value"),
                        "operand_reasons": "|".join(st.get("reasons", []) or []),
                        "operand_selected": st.get("selected"),
                        "raw_analytic_value": c.get("raw_analytic_value"), "control_analytic_value": c.get("analytic_value"),
                        "control_restrictions": "|".join(c.get("control_restrictions", []) or []),
                        "control_warnings": "|".join(c.get("control_warnings", []) or []),
                        "applied_rule_ids": "|".join(c.get("applied_rule_ids", []) or []),
                    })
            elif isinstance(inp, dict):
                walk_leaves(inp, route, p, out)
                if isinstance(inp.get("calculation"), dict):
                    walk_leaves(inp["calculation"], route, p, out)
            if isinstance(inp, dict) and isinstance(inp.get("rejected_derivation"), dict):
                walk_leaves(inp["rejected_derivation"], route + ":rejected", p, out)


def conflitos(j):
    """Lista conflitos de conciliação de períodos registrados em qualquer ponto da trilha."""
    found = []

    def rec(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "period_reconciliation_conflicts" and isinstance(v, list):
                    for c in v:
                        found.append({k2: c.get(k2) for k2 in ("period_end", "reported", "current_ytd", "previous_ytd",
                                                                "difference", "precision_bound")})
                else:
                    rec(v)
        elif isinstance(o, list):
            for v in o:
                rec(v)
    rec(j)
    uniq = []
    for c in found:
        if c not in uniq:
            uniq.append(c)
    return uniq


def main():
    u = universo()
    u.write_csv(OUT / "universo_71.csv")
    alvo = u.filter(pl.col("tema") == "E07")
    cells = alvo.select(["company_id", "reference_date"]).unique().sort(["company_id", "reference_date"])
    rotas, folhas = [], []
    for cid in cells["company_id"].unique().sort():
        refs = cells.filter(pl.col("company_id") == cid)["reference_date"].to_list()
        x = (pl.scan_parquet(PART / f"{cid}.parquet")
             .filter(pl.col("reference_date").is_in(refs) & (pl.col("variable") == "net_income_total_ttm"))
             .select(["company_id", "reference_date", "knowledge_date", "observation_document", "status", "reasons",
                      "calculation_route", "consolidated", "source_consolidated", "scope_reason", "calculation_json"])
             .collect())
        for r in x.iter_rows(named=True):
            j = json.loads(r["calculation_json"]) if r["calculation_json"] else {}
            rec = {k: r[k] for k in ("company_id", "reference_date", "knowledge_date", "observation_document", "status",
                                     "calculation_route", "consolidated", "source_consolidated", "scope_reason")}
            rec["reasons"] = "|".join(r["reasons"] or [])
            rec["comparison"] = j.get("comparison")
            rec["selected_route"] = j.get("selected_route")
            rec["period"] = f"{j.get('period_start')}..{j.get('period_end')}"
            for rk in ("reported_route", "accumulated_route", "quarter_sum_route"):
                rr = j.get(rk) or {}
                rec[f"{rk}__value"] = rr.get("value")
                rec[f"{rk}__formula"] = rr.get("formula")
                rec[f"{rk}__reasons"] = "|".join(rr.get("reasons", []) or [])
                calc = rr.get("calculation")
                if isinstance(calc, dict):
                    lv = []
                    walk_leaves(calc, rk, "", lv)
                    for f in lv:
                        f.update({"company_id": r["company_id"], "reference_date": r["reference_date"]})
                    folhas.extend(lv)
            rec["reconciliation_conflicts"] = json.dumps(conflitos(j), ensure_ascii=False)
            rotas.append(rec)
    rotas = pl.DataFrame(rotas, infer_schema_length=None)
    folhas = pl.DataFrame(folhas, infer_schema_length=None)
    ids = folhas["canonical_id"].unique().to_list()
    cand = []
    for f in CAND:
        cand.append(pl.scan_parquet(f).filter(pl.col("canonical_id").is_in(ids)).select(
            ["canonical_id", "document_key", "document_type", "reference_date", "filing_version", "filing_date",
             "statement_type", "consolidated", "account_code", "account_name", "start_date", "end_date",
             "exercise_order", "scale", "quality_status", "value_original_canonical", "analytic_value",
             "source_file", "source_row"]).collect().with_columns(pl.lit(f.name.split("_")[0]).alias("stage")))
    cand = pl.concat(cand, how="vertical_relaxed").unique(subset=["canonical_id"], keep="first")
    cand = cand.with_columns([pl.col(c).cast(pl.Utf8) for c in cand.columns])
    cand = cand.rename({"reference_date": "doc_reference_date", "consolidated": "acc_consolidated"})
    folhas = folhas.join(cand, on="canonical_id", how="left")
    folhas.write_parquet(OUT / "trilhas_todos_operandos.parquet")
    prob = folhas.filter((pl.col("operand_reasons") != "") | pl.col("operand_value").is_null()
                         | (pl.col("control_restrictions") != ""))
    prob = prob.unique(subset=["company_id", "reference_date", "route", "canonical_id", "operand_reasons"]).sort(
        ["company_id", "reference_date", "route", "start_date", "end_date"])
    prob.write_csv(OUT / "trilhas_operandos.csv")
    rotas.write_csv(OUT / "trilhas_rotas.csv")
    print("universo", u.height, u["company_id"].n_unique(), "| E07", alvo.height, alvo["company_id"].n_unique(),
          "| células", cells.height, "| folhas", folhas.height, "| com problema", prob.height)


if __name__ == "__main__":
    main()
