"""Comparador da rodada contábil v15 contra a v14.1: cada célula diferente do painel largo com a causa lida das trilhas (causas_v15.py).

Executar da raiz, depois de rodar_v15.sh e fora de qualquer rodada pesada:
    python data/audits/v15_20261024/comparar_v15_v14_1.py [pit|icpc09 ...] [--b <pasta da rodada v15>]
A: v14.1 (cópia conferida em data/audits/v14_1_20261019). B: v15 (C:/motor_execucoes/v15_20261024, ou a cópia do projeto com --b).
PIT pelo painel reintegrado; ICPC 09 pela regeneração. Trilhas lidas uma companhia por vez, com o vigia de memória de 4 GB. As colunas
da observação que não são variáveis (documento, recebimento, versão) mudam quando a observação passa a ser a versão do RAD: causa
versao_rad. "outra" tem de ser zero. Saídas: comparacao_v15_v14_1.json, diferencas_v15_v14_1_<rodada>.csv e
companhias_com_causa_<rodada>.csv (causas por companhia, para as mudanças permitidas do release-panel).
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
_spec = importlib.util.spec_from_file_location("causas_v15", HERE / "causas_v15.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
A_ROOT = ROOT / "data/audits/v14_1_20261019"
FLOOR_GB = 4.0
MODEL = ["net_income_total_ttm", "roa_ttm", "assets_average", "assets", "equity", "cfo_ttm", "cfo_assets_ttm", "revenue_ytd_yoy_same_doc",
         "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "asset_turnover_ttm"]


def watchdog():
    while True:
        if psutil.virtual_memory().available / 2**30 < FLOOR_GB:
            print(f"memória livre abaixo de {FLOOR_GB} GB: interrompendo", flush=True)
            os._exit(3)
        threading.Event().wait(1.0)


def compare(run, b_root, refs):
    stage = "regeneracao" if run == "icpc09" else "reintegrado"
    a_dir, b_dir = A_ROOT / run / stage, b_root / run / stage
    a, b = pl.read_parquet(a_dir / "analytical_wide.parquet"), pl.read_parquet(b_dir / "analytical_wide.parquet")
    only_a, only_b = a.join(b, on=C.KEYS, how="anti").height, b.join(a, on=C.KEYS, how="anti").height
    d = C.classify(C.differences(a, b), a_dir / "analytical_long.parquet", b_dir / "analytical_long.parquet", refs)
    variables = set(pl.scan_parquet(b_dir / "analytical_long.parquet").select("variable").unique().collect()["variable"].to_list())
    if "observation_document" in b.columns:
        moved = b.filter(pl.col("observation_document").is_in(sorted(refs["rad_docs"] | refs["dfp26_docs"]))).select(C.KEYS).with_columns(
            pl.lit(True).alias("_moved"))
        d = d.join(moved, on=C.KEYS, how="left").with_columns(
            pl.when((pl.col("causa") == "outra") & ~pl.col("variable").is_in(sorted(variables)) & pl.col("_moved").fill_null(False))
            .then(pl.lit("versao_rad")).otherwise(pl.col("causa")).alias("causa")).drop("_moved")
    d.sort("company_id", "reference_date", "variable").write_csv(HERE / f"diferencas_v15_v14_1_{run}.csv")
    v = d.filter(pl.col("causa") != "politica")
    (v.with_columns(pl.col("causa").str.split("+").list.eval(pl.element().str.split(":").list.last())).explode("causa")
     .group_by("company_id").agg(pl.col("causa").unique().sort().str.join("+").alias("causas"), pl.len().alias("celulas"))
     .sort("company_id").write_csv(HERE / f"companhias_com_causa_{run}.csv"))
    model = v.filter(pl.col("variable").is_in(MODEL))
    return {"linhas_A": a.height, "linhas_B": b.height, "observacoes_so_em_A": only_a, "observacoes_so_em_B": only_b,
            "celulas_de_politica": d.height - v.height, "celulas_de_variavel": v.height,
            "por_sentido": dict(v.group_by("sentido").len().sort("sentido").iter_rows()),
            "por_causa": dict(v.group_by("causa").len().sort("len", descending=True).head(40).iter_rows()),
            "variaveis_dos_modelos": {f"{x}|{s}": n for x, s, n in model.group_by("variable", "sentido").len().sort("variable", "sentido").iter_rows()},
            "companhias": v["company_id"].n_unique(), "outra": v.filter(pl.col("causa") == "outra").height,
            "outras": v.filter(pl.col("causa") == "outra").head(30).to_dicts()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", default=["pit", "icpc09"])
    ap.add_argument("--b", default="C:/motor_execucoes/v15_20261024")
    args = ap.parse_args()
    threading.Thread(target=watchdog, daemon=True).start()
    refs = C.references()
    out = HERE / "comparacao_v15_v14_1.json"
    record = json.loads(out.read_text("utf8")) if out.exists() else {}
    for run in args.runs:
        record[run] = compare(run, Path(args.b), refs)
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
        print(run, json.dumps({k: v for k, v in record[run].items() if k != "outras"}, ensure_ascii=False, indent=1, default=str), flush=True)
    if any(record[r]["outra"] for r in args.runs):
        raise SystemExit("diferença sem causa")


if __name__ == "__main__":
    main()
