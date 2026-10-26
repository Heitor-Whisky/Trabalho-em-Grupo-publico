"""Comparador da rodada contábil v15.1 contra a v15: cada célula diferente do painel largo com a causa lida das trilhas.

Executar da raiz, depois de copiar_para_o_projeto.py: python data/audits/v15_1_20261026/comparar_v15_1_v15.py [pit|icpc09 ...]
A: v15 (data/audits/v15_20261024). B: v15.1 (esta pasta). O mecanismo é o da v13/v15 (causas_v13.py: célula direta, derivada, ano anterior
e trimestre aceito, uma companhia por vez), com uma causa só, a mudança da v15.1:
- versao_fora_v15_1: a trilha de A (ou de B) usa uma das versões do RAD que a v15.1 tira (versoes_fora_v15_1.csv), a cita na evidência
  da base contábil, ou usa um documento que tinha uma versão anterior tirada (mesma companhia, tipo e data de referência: a versão que
  fica muda a rota e o conhecimento do corte).
"outra" tem de ser zero. Saídas: comparacao_v15_1_v15.json, diferencas_v15_1_v15_<rodada>.csv e companhias_com_causa_<rodada>.csv.
"""
import argparse
import importlib.util
import json
import os
import re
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
A_ROOT = ROOT / "data/audits/v15_20261024"
DOCUMENT_KEY = re.compile(r"BR_CVM_\d{6}\|(?:DFP|ITR)\|\d{4}-\d{2}-\d{2}\|\d+\|\d+")
FLOOR_GB = 4.0


def references():
    gone = set(pl.read_csv(HERE / "versoes_fora_v15_1.csv", infer_schema_length=0)["document_key"])
    return {"gone": gone, "gone_documents": {k.rsplit("|", 2)[0] for k in gone}}


def cell_cause(ra, rb, refs):
    keys = set()
    for r in (ra or {}, rb or {}):
        keys |= set(r.get("component_documents") or []) | {r.get("observation_document")}
        keys |= set(DOCUMENT_KEY.findall((r.get("calculation_json") or "") + (r.get("hypotheses_json") or "")))
    keys.discard(None)
    if keys & refs["gone"] or {k.rsplit("|", 2)[0] for k in keys} & refs["gone_documents"]:
        return ["versao_fora_v15_1"]
    return []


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
    only_a, only_b = a.join(b, on=C.KEYS, how="anti").height, b.join(a, on=C.KEYS, how="anti").height
    d = C.classify(C.differences(a, b), a_dir / "analytical_long.parquet", b_dir / "analytical_long.parquet", refs)
    variables = set(pl.scan_parquet(b_dir / "analytical_long.parquet").select("variable").unique().collect()["variable"].to_list())
    if "observation_document" in b.columns:  # observation columns (document, receipt, version) of an observation moved to the version that stays
        moved = a.filter(pl.col("observation_document").is_in(sorted(refs["gone"]))).select(C.KEYS).with_columns(pl.lit(True).alias("_moved"))
        d = d.join(moved, on=C.KEYS, how="left").with_columns(
            pl.when((pl.col("causa") == "outra") & ~pl.col("variable").is_in(sorted(variables)) & pl.col("_moved").fill_null(False))
            .then(pl.lit("versao_fora_v15_1")).otherwise(pl.col("causa")).alias("causa")).drop("_moved")
    d.sort("company_id", "reference_date", "variable").write_csv(HERE / f"diferencas_v15_1_v15_{run}.csv")
    v = d.filter(pl.col("causa") != "politica")
    (v.with_columns(pl.col("causa").str.split("+").list.eval(pl.element().str.split(":").list.last())).explode("causa")
     .group_by("company_id").agg(pl.col("causa").unique().sort().str.join("+").alias("causas"), pl.len().alias("celulas"))
     .sort("company_id").write_csv(HERE / f"companhias_com_causa_{run}.csv"))
    return {"linhas_A": a.height, "linhas_B": b.height, "observacoes_so_em_A": only_a, "observacoes_so_em_B": only_b,
            "celulas_de_politica": d.height - v.height, "celulas_de_variavel": v.height,
            "por_sentido": dict(v.group_by("sentido").len().sort("sentido").iter_rows()),
            "por_causa": dict(v.group_by("causa").len().sort("len", descending=True).head(40).iter_rows()),
            "companhias": v["company_id"].n_unique(), "outra": v.filter(pl.col("causa") == "outra").height,
            "outras": v.filter(pl.col("causa") == "outra").head(30).to_dicts()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", default=["pit", "icpc09"])
    args = ap.parse_args()
    threading.Thread(target=watchdog, daemon=True).start()
    refs = references()
    out = HERE / "comparacao_v15_1_v15.json"
    record = json.loads(out.read_text("utf8")) if out.exists() else {}
    for run in args.runs:
        record[run] = compare(run, refs)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
        print(run, json.dumps({k: v for k, v in record[run].items() if k != "outras"}, ensure_ascii=False, indent=1, default=str), flush=True)


if __name__ == "__main__":
    main()
