"""Comparador da rodada contábil v16.2 contra a v16.1: cada célula diferente do painel largo com a causa lida das trilhas.

Executar da raiz, depois de copiar_para_o_projeto.py: python data/audits/v16_2_20261030/comparar_v16_2_v16_1.py [pit|icpc09|restated ...]
A: a v16.1 (data/audits/v16_1_20261029, as três rodadas). B: a v16.2 (esta pasta). O mecanismo é o da v13 (causas_v13.py: célula
direta, derivada, ano anterior e trimestre aceito, uma companhia por vez), como nos comparadores da v16 e da v16.1, com uma causa só:
- escopo_estendido_v16_2: um dos 8 documentos cujas entradas de equivalência a v16.2 estendeu aos fluxos ou criou (preparar_v16_2.EXTEND
  e NEW) está entre os documentos da trilha (componentes, documento da observação ou hipóteses), em A ou em B. A entrada nova da Raia
  1T16 (55338) troca a rota do TTM do 1T16 (ano anterior + acumulado corrente − acumulado anterior), com diferenças de arredondamento
  de 1 mil no EBIT, no lucro e derivados: a mesma causa;
- e "politica" nas colunas da política de escopo (a versão e o hash da política v16.2).
"outra" tem de ser zero, e nenhuma observação pode entrar ou sair. Saídas: comparacao_v16_2_v16_1.json, diferencas_v16_2_v16_1_<rodada>.csv
e companhias_com_causa_<rodada>.csv.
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
A_ROOT = ROOT / "data/audits/v16_1_20261029"
FLOOR_GB = 4.0


def references():
    scope = json.loads((HERE / "preparar_v16_2.json").read_text("utf8"))["politica_de_escopo"]
    return {"docs": set(scope["estendidas"]) | set(scope["novas"])}


def cell_cause(ra, rb, refs):
    ra, rb = ra or {}, rb or {}
    documents = set(ra.get("component_documents") or []) | set(rb.get("component_documents") or []) | {ra.get("observation_document"),
                                                                                                       rb.get("observation_document")}
    ids = {d.rsplit("|", 1)[-1] for d in documents if d}
    # a versão sobrevivente entregue depois do corte (operand_surviving_version_filed_after_cutoff) fica só nas hipóteses: sem componente
    # nem documento da observação (Unipar, cfo_ttm_prior_year_at_current_cutoff de 2016-12, pelo DFP 2016 v4)
    hypotheses = (ra.get("hypotheses_json") or "") + (rb.get("hypotheses_json") or "")
    ids |= {d for d in refs["docs"] if f"|{d}\"" in hypotheses}
    return ["escopo_estendido_v16_2"] if ids & refs["docs"] else []


C.cell_cause = cell_cause


def watchdog():
    while True:
        if psutil.virtual_memory().available / 2**30 < FLOOR_GB:
            print(f"memória livre abaixo de {FLOOR_GB} GB: interrompendo", flush=True)
            os._exit(3)
        threading.Event().wait(1.0)


def compare(run, refs):
    stage = "regeneracao" if run == "icpc09" else "reintegrado"
    a_dir, b_dir = A_ROOT / run / stage, HERE / run / stage
    a, b = pl.read_parquet(a_dir / "analytical_wide.parquet"), pl.read_parquet(b_dir / "analytical_wide.parquet")
    only_a, only_b = a.join(b, on=C.KEYS, how="anti"), b.join(a, on=C.KEYS, how="anti")
    d = C.classify(C.differences(a, b), a_dir / "analytical_long.parquet", b_dir / "analytical_long.parquet", refs)
    d.sort("company_id", "reference_date", "variable").write_csv(HERE / f"diferencas_v16_2_v16_1_{run}.csv")
    v = d.filter(pl.col("causa") != "politica")
    (v.with_columns(pl.col("causa").str.split("+").list.eval(pl.element().str.split(":").list.last())).explode("causa")
     .group_by("company_id").agg(pl.col("causa").unique().sort().str.join("+").alias("causas"), pl.len().alias("celulas"))
     .sort("company_id").write_csv(HERE / f"companhias_com_causa_{run}.csv"))
    return {"linhas_A": a.height, "linhas_B": b.height, "observacoes_so_em_A": only_a.height, "observacoes_so_em_B": only_b.height,
            "celulas_de_politica": d.height - v.height, "celulas_de_variavel": v.height,
            "por_sentido": dict(v.group_by("sentido").len().sort("sentido").iter_rows()),
            "por_causa": dict(v.group_by("causa").len().sort("len", descending=True).head(40).iter_rows()),
            "companhias": sorted(v["company_id"].unique().to_list()), "outra": v.filter(pl.col("causa") == "outra").height,
            "outras": v.filter(pl.col("causa") == "outra").head(30).to_dicts()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", default=["pit", "icpc09", "restated"])
    args = ap.parse_args()
    threading.Thread(target=watchdog, daemon=True).start()
    refs = references()
    out = HERE / "comparacao_v16_2_v16_1.json"
    record = json.loads(out.read_text("utf8")) if out.exists() else {}
    for run in args.runs:
        record[run] = compare(run, refs)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
        print(run, json.dumps({k: v for k, v in record[run].items() if k != "outras"}, ensure_ascii=False, indent=1, default=str), flush=True)
    if any(r["outra"] or r["observacoes_so_em_A"] or r["observacoes_so_em_B"] for r in record.values()):
        raise SystemExit("diferença sem causa: a rodada para até explicar")


if __name__ == "__main__":
    main()
