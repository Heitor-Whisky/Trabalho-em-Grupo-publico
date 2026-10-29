"""Comparador da rodada contábil v16 contra a v15.1: cada célula diferente do painel largo com a causa lida das trilhas.

Executar da raiz, depois de copiar_para_o_projeto.py: python data/audits/v16_20261028/comparar_v16_v15_1.py [pit|icpc09|restated ...]
A: a entrega v15.1 (PIT e ICPC 09 de data/audits/v15_1_20261026; o reapresentado da v15, que a v15.1 manteve). B: v16 (esta pasta, as
três rodadas refeitas). O mecanismo é o da v13 (causas_v13.py: célula direta, derivada, ano
anterior e trimestre aceito, uma companhia por vez), com as causas da v16, na ordem:
- rumo_logistica: as observações da Rumo Logística (BR_CVM_023450), que só existem em B;
- curadoria_pdf e comparativo_zerado_mecanico: um componente de A ou de B é uma linha consolidada comparativa de um bloco todo zerado
  com regra nova do catálogo v7 (preparar_v16.curadoria: REVIEWED_COMPARATIVE_ lidas no PDF, inclusive a TIM 2026 da correção 4 e o
  crescimento da decisão 1; MECHANICAL_ZERO_COMPARATIVE_ pelo critério mecânico), ou um documento curado ou mecânico está entre os
  documentos da trilha (a equivalência pelo individual troca os operandos). As duas causas ficam separadas para que o bloco mecânico
  possa ser rejeitado inteiro;
- invariancia_escopo_efetivo (correção 1): companhia de um escopo excluído da invariância do DFC e componente que é total do DFC;
- janela_substituida (correção 3): JBS (BR_CVM_020575) em 2016-03-31, capex de imobilizado;
- as derivadas, o ano anterior e o trimestre aceito dessas causas, e "politica" nas colunas da política de escopo (a versão e o hash da
  política v16).
"outra" tem de ser zero. Saídas: comparacao_v16_v15_1.json, diferencas_v16_v15_1_<rodada>.csv e companhias_com_causa_<rodada>.csv.
O painel largo é lido inteiro; as trilhas, uma companhia por vez (lição de 17/10/2026: o painel longo inteiro chegou a 19 GB).
"""
import argparse
import importlib.util
import json
import os
import threading
from pathlib import Path

import polars as pl
import psutil

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("causas_v13", ROOT / "data/audits/v13_20261018/causas_v13.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
C.LINEAGE = C.LINEAGE + ["observation_document", "hypotheses_json"]
A_ROOT = ROOT / "data/audits/v15_1_20261026"
A_RUNS = {"pit": A_ROOT, "icpc09": A_ROOT, "restated": ROOT / "data/audits/v15_20261024"}  # the v15.1 delivery kept the v15 restated run
RUMO = "BR_CVM_023450"
JBS = ("BR_CVM_020575", "2016-03-31")
FLOOR_GB = 4.0


def references():
    """Zero comparative rows with a v16 rule, the curated or mechanical documents, the DFC totals and the scopes excluded from the
    method invariance."""
    receipt = json.loads((HERE / "anexos_v16.json").read_text("utf8"))["curadoria"]
    curated, mechanical = set(receipt["curados"]), set(receipt["mecanicos"])
    catalog = json.loads((HERE / "documentary_control_rules_v7.json").read_text("utf8"))
    zero = {"curadoria_pdf": set(), "comparativo_zerado_mecanico": set()}
    for r in catalog["rules"]:
        if r["rule_id"].startswith("REVIEWED_COMPARATIVE_"):
            zero["curadoria_pdf"].add(r["match"]["canonical_id"])
        elif r["rule_id"].startswith("MECHANICAL_ZERO_COMPARATIVE_"):
            zero["comparativo_zerado_mecanico"].add(r["match"]["canonical_id"])
    del catalog
    stage = json.loads((HERE / "basic_config_v16.json").read_text("utf8"))
    excluded = {e["company_id"] for e in stage["method_invariant_cash_flow_totals"].get("exclude", [])}
    dfc = set(pl.concat([pl.scan_parquet(HERE / f"{s}_candidate_accounts_v16.parquet").filter(
        pl.col("statement_type").is_in(["DFC_MI", "DFC_MD"]) & pl.col("account_code").is_in(["6.01", "6.02", "6.03", "6.05"])
        & pl.col("company_id").is_in(sorted(excluded))).select("canonical_id").collect() for s in ("basic", "legacy", "current")])["canonical_id"])
    return {"zero": zero, "docs": {"curadoria_pdf": curated, "comparativo_zerado_mecanico": mechanical}, "excluded": excluded, "dfc": dfc}


def cell_cause(ra, rb, refs):
    ra, rb = ra or {}, rb or {}
    comps = set(ra.get("canonical_components") or []) | set(rb.get("canonical_components") or [])
    documents = set(ra.get("component_documents") or []) | set(rb.get("component_documents") or []) | {ra.get("observation_document"),
                                                                                                       rb.get("observation_document")}
    company = rb.get("company_id") or ra.get("company_id") or ""
    ids = {d.rsplit("|", 1)[-1] for d in documents if d}
    found = [cause for cause in ("curadoria_pdf", "comparativo_zerado_mecanico") if comps & refs["zero"][cause] or ids & refs["docs"][cause]]
    if company in refs["excluded"] and comps & refs["dfc"]:
        found.append("invariancia_escopo_efetivo")
    if (company, rb.get("reference_date") or ra.get("reference_date")) == JBS:
        found.append("janela_substituida")
    return found


C.cell_cause = cell_cause


def watchdog():
    while True:
        if psutil.virtual_memory().available / 2**30 < FLOOR_GB:
            print(f"memória livre abaixo de {FLOOR_GB} GB: interrompendo", flush=True)
            os._exit(3)
        threading.Event().wait(1.0)


def compare(run, refs):
    stage = "regeneracao" if run == "icpc09" else "reintegrado"
    a_dir, b_dir = A_RUNS[run] / run / stage, HERE / run / stage
    a, b = pl.read_parquet(a_dir / "analytical_wide.parquet"), pl.read_parquet(b_dir / "analytical_wide.parquet")
    only_a, only_b = a.join(b, on=C.KEYS, how="anti"), b.join(a, on=C.KEYS, how="anti")
    rumo_only = only_b.filter(pl.col("company_id") == RUMO).height
    a_cmp, b_cmp = a.filter(pl.col("company_id") != RUMO), b.filter(pl.col("company_id") != RUMO)
    d = C.classify(C.differences(a_cmp, b_cmp), a_dir / "analytical_long.parquet", b_dir / "analytical_long.parquet", refs)
    d.sort("company_id", "reference_date", "variable").write_csv(HERE / f"diferencas_v16_v15_1_{run}.csv")
    v = d.filter(pl.col("causa") != "politica")
    (v.with_columns(pl.col("causa").str.split("+").list.eval(pl.element().str.split(":").list.last())).explode("causa")
     .group_by("company_id").agg(pl.col("causa").unique().sort().str.join("+").alias("causas"), pl.len().alias("celulas"))
     .sort("company_id").write_csv(HERE / f"companhias_com_causa_{run}.csv"))
    return {"linhas_A": a.height, "linhas_B": b.height, "observacoes_so_em_A": only_a.height, "observacoes_so_em_B": only_b.height,
            "observacoes_rumo_logistica": rumo_only, "observacoes_so_em_B_fora_da_rumo": only_b.height - rumo_only,
            "celulas_de_politica": d.height - v.height, "celulas_de_variavel": v.height,
            "por_sentido": dict(v.group_by("sentido").len().sort("sentido").iter_rows()),
            "por_causa": dict(v.group_by("causa").len().sort("len", descending=True).head(40).iter_rows()),
            "companhias": v["company_id"].n_unique(), "outra": v.filter(pl.col("causa") == "outra").height,
            "outras": v.filter(pl.col("causa") == "outra").head(30).to_dicts()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", default=["pit", "icpc09", "restated"])
    args = ap.parse_args()
    threading.Thread(target=watchdog, daemon=True).start()
    refs = references()
    out = HERE / "comparacao_v16_v15_1.json"
    record = json.loads(out.read_text("utf8")) if out.exists() else {}
    for run in args.runs:
        record[run] = compare(run, refs)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
        print(run, json.dumps({k: v for k, v in record[run].items() if k != "outras"}, ensure_ascii=False, indent=1, default=str), flush=True)
    if any(r["outra"] or r["observacoes_so_em_A"] or r["observacoes_so_em_B_fora_da_rumo"] for r in record.values()):
        raise SystemExit("diferença sem causa: a rodada para até explicar")


if __name__ == "__main__":
    main()
